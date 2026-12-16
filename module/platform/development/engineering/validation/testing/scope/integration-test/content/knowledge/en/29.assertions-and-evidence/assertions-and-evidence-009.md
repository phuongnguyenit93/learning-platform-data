# Preserving Evidence Even When Setup or Cleanup Fails

## 1. Before a Test Starts or After It Finishes, Failures Can Still Destroy Evidence

An order-creation integration test typically must:

1. Start PostgreSQL Testcontainers, Kafka, and an HTTP provider stub.
2. Apply migrations, seed fixtures, and wait for the app and listeners to become ready.
3. Send an API request, read back committed rows, and observe processed events.
4. Collect HTTP responses, database state, broker metadata, and provider journals.
5. Clean up fixtures, stop consumers/containers, close clients, and release resources.

If **setup** fails while starting PostgreSQL, the `@Test` method may never run; the test gets no chance to snapshot responses or query the business DB. If the test fails because payment was called twice, yet `@AfterEach` runs `payment.resetAll()` before saving the request journal, the most critical evidence disappears. If cleanup throws another error, CI reports may highlight the cleanup exception instead of the double-payment assertion caught earlier.

In the **Assertions and Evidence** chapter of **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, we study integration test design verifying real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

This lesson solves a focused yet vital problem: **evidence must survive even when test fixtures fail to initialize or fail to clean up**. You do not need "every log for every failure": when a data source never started, you cannot query it. The goal is **never losing available evidence, never masking the primary failure, explicitly recording what could not be gathered, and preserving CI artifacts**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish failures in provisioning, setup, test body, assertion, snapshot, cleanup, and artifact upload.
- Design an **evidence contract** that applies even before entering `@Test`.
- Preserve the **primary failure**, recording cleanup/snapshot failures as secondary errors or suppressed exceptions.
- Collect responses, database readbacks, outboxes, Kafka, WireMock, and container logs **before** teardown destroys state.
- Structure JUnit 5 lifecycles, fixtures, and extensions so setup errors still clean up already-owned resources.
- Explain limitations of `TestWatcher` and JUnit callbacks when errors happen before test execution.
- Use `try/finally`, `try-with-resources`, `AutoCloseable`, and guarded cleanup safely.
- Retain CI artifacts when test commands exit non-zero without exposing secrets.
- Write failure-injection integration tests proving evidence preservation does not produce false greens.

## 2. What Does "Evidence" Include?

Evidence is more than a stack trace. An integration failure at distributed boundaries needs to answer: **how far did execution get, which results were confirmed, which resources were ready, and what state may have committed?**

| Evidence type | Examples | Diagnostic value |
|---|---|---|
| Test outcome | JUnit assertion failure, exception type, root cause | Why the test failed |
| Setup outcome | PostgreSQL/Kafka readiness, migration error, port allocation | Whether the environment could run at all |
| HTTP | Status, sanitized headers/body, correlation ID | What the API told the client |
| Database | Committed rows, idempotency/outbox/inbox state | Whether side effects are durable |
| Messaging | Topic/partition/offset, `eventId`, DLT, group assignment | How far publish/consume progressed |
| HTTP dependency | WireMock request journal, stub mappings, fake provider state | What the adapter sent and provider recorded |
| Runtime | Spring context failure, bounded thread dump, app/container logs | Deadlocks, pool leaks, startup issues |
| Cleanup | Which resources closed cleanly, which leaked | Helps subsequent runs and CI operations |
| CI | JUnit XML, console logs, sanitized evidence bundle, run metadata | Traceability after the runner shuts down |

Good artifacts state conclusions at **the right evidence level**. WireMock request journals verify an HTTP request reached the fake server; they do not prove a payment provider created an authorization. Kafka producer ACK does not prove a consumer wrote a projection. When only transport-level evidence exists, reports must say exactly that.

### Evidence Need Not Look Identical Across All Failures

When PostgreSQL never started, there is no valid database readback. When WireMock was never instantiated, there is no request journal. When the application context failed, there is no `@Autowired JdbcTemplate` to query. **Recording "unavailable: PostgreSQL did not become ready"** is far better than writing an empty file interpreted as "zero rows".

## 3. Lifecycle of an Integration Test and Where Trails Are Lost

```mermaid
flowchart TD
    A["CI job starts"] --> B["Provision containers / external stubs"]
    B --> C["Spring context + migrations"]
    C --> D["BeforeEach fixtures"]
    D --> E["Test action + assertions"]
    E --> F["Capture evidence snapshot"]
    F --> G["AfterEach cleanup"]
    G --> H["AfterAll / stop resources"]
    H --> I["CI artifact upload"]
    B -.-> X["Setup may fail here"]
    C -.-> X
    D -.-> X
    E -.-> Y["Test may fail here"]
    F -.-> Z["Snapshot may fail here"]
    G -.-> W["Cleanup may fail here"]
    H -.-> W
    I -.-> V["Upload may fail or job may be cancelled"]
```

An error at any milestone must not erase information already gathered from earlier milestones.

### Four Operational Principles

1. **Record ownership before use:** register a resource handle as soon as it is created/acquired so it can still be cleaned up if the next step fails.
2. **Snapshot before destructive cleanup:** capture state before deleting rows, resetting stubs, purging topics, or stopping containers.
3. **Preserve the primary failure:** capture/cleanup errors are secondary diagnostics and must never silently replace the assertion failure.
4. **Graceful degradation of evidence:** if the DB is down, still preserve application logs/stack traces, proxy status, and test run metadata.

These are ordering principles for harness operations—not a recommendation to hold a global mutex or keep DB transactions open just to "make sure logs are complete".

## 4. Classify Failures Before Deciding What to Record

| Failure point | Examples | What can be saved | What must not be inferred |
|---|---|---|---|
| Provision | Docker daemon unavailable | Startup exception, runtime versions, runner ID | App has a transaction bug |
| Container startup | Kafka unready, PostgreSQL crash | Container logs if handle valid, sanitized image/config | Kafka received events |
| Spring context | Bean cycle, migration failure | Root cause + Spring startup logs | HTTP service ran |
| `@BeforeEach` | Fixture seed error | Generated IDs, SQL error, tx state if queryable | Test body ran |
| Test action | API 500, broker timeout | HTTP details, JDBC, outbox, request journal | Side effects absent merely due to error response |
| Assertion | Expected 1 row, actual 2 | Expected/actual, rows by `operationId`, provider ledger | Cleanup succeeded |
| Snapshot | PostgreSQL diagnostic query timeout | Capture error + remaining HTTP/log evidence | Query "0 rows" |
| Cleanup | Fixture delete hit FK constraint | Cleanup cause, resource IDs, leftover state | Earlier assertion was unimportant |
| Upload | Storage/quota/network error | Remaining console/JUnit output | Artifact saved cleanly |

### Setup Failures Differ from Product Failures

If Docker isn't running, Testcontainers cannot start a DB: that is an **environment/setup blocker** for Docker-dependent tests, not proof of buggy business logic. If the app fails migrations on real PostgreSQL due to invalid SQL, that can be an **application integration defect**. Reports should retain the **raw cause** and classify using evidence rather than guessing solely from an exit or status code.

## 5. Evidence Contract: Know What to Keep Before Running

Define an explicit "evidence contract" per test class or scenario:

```text
Required always, if process reaches test runner:
  test class / display name / run ID
  phase reached and failure cause
  runner/JDK/test dependency versions
  sanitized console/JUnit XML

When application HTTP was started:
  requestId, operationId
  status + safe response excerpt
  application log correlation

When PostgreSQL is reachable:
  query results for this operationId
  orders/outbox/inbox/transaction status
  schema version if relevant

When Kafka is reachable:
  eventId, topic-partition-offset
  consumer group assignment and relevant DLT state

When HTTP provider stub is alive:
  sanitized request journal
  stub/provider fake state
  retry count and idempotency key scope

When cleanup starts:
  cleanup attempts and failures
  which resources remain allocated
```

Never let a "when reachable" clause throw a new exception that hides the primary failure. Evidence contracts must distinguish:

- `CAPTURED`: data collected intact.
- `UNAVAILABLE`: source does not exist or is down, with reason.
- `FAILED_TO_CAPTURE`: capture was attempted and threw an error.
- `NOT_APPLICABLE`: test does not exercise that boundary.
- `REDACTED`: source held data, with sensitive fields stripped per policy.

An absent file does not mean "checked and found zero rows". That distinction is critical for negative assertions.

## 6. Test Outcome and Evidence Outcome Are Two Independent Axes

| Test outcome | Evidence outcome | Meaningful report |
|---|---|---|
| PASS | CAPTURED | Met expectations, diagnostics recorded (if retained by policy) |
| FAIL | CAPTURED | Full boundary evidence ready for triage |
| FAIL | PARTIAL | Real failure, some evidence sources unavailable |
| SETUP_ERROR | PARTIAL | Test body didn't run, investigate setup |
| CLEANUP_ERROR | CAPTURED | Assertions passed, yet lifecycle left dirty state |
| FAIL + CLEANUP_ERROR | CAPTURED/PARTIAL | Preserves both primary failure and cleanup failure |
| UNKNOWN (job terminated) | MISSING/PARTIAL | Never fabricate PASS from missing artifacts |

**Never turn FAIL into PASS just because diagnostics saved cleanly.** Conversely, failing to save error evidence does not make a business test pass; it is an independent observability/operations issue to track.

## 7. Protecting the First Cause When Cleanup Throws

A common pitfall:

```java
@Test
void orderIsNotDuplicated() {
    try {
        assertThat(orderCount()).isEqualTo(1L);
    } finally {
        wireMock.stop(); // Throws an exception, potentially masking original assertion.
    }
}
```

If `assertThat(...)` fails because two orders exist, and `stop()` also throws, reports can surface only the cleanup exception unless code preserves the primary cause.

### Approach: Primary + Suppressed

In Java, `Throwable.addSuppressed(Throwable)` attaches secondary errors to the primary error. `try-with-resources` uses this automatically in key cases: when both the body and `close()` throw, the `close()` error is stored in `getSuppressed()` on the body's exception.

Sound rules:

1. The first test/action failure is primary, if one occurred.
2. Diagnostic/cleanup errors are recorded in evidence and attached to primary when applicable.
3. If the test body succeeded yet cleanup failed, **the cleanup failure must fail the test**.
4. Never swallow errors just to keep builds green.
5. With multiple cleanup failures, keep cleaning remaining resources and aggregate/record all causes.

### Avoid Mechanical "First Exception Wins" Dogmatism

The original failure is usually most critical, yet if an `OutOfMemoryError` or process kill hits, full snapshots or suppressed chains cannot be guaranteed. Never promise Java exception mechanics handle every fatal JVM failure; aim for maximum preservation within controllable failure windows.

## 8. Java `try-with-resources` and Suppressed Exceptions

A self-contained example:

```java
final class FaultyResource implements AutoCloseable {
    @Override
    public void close() throws Exception {
        throw new Exception("cleanup failed");
    }
}

@Test
void preservesPrimaryWithTryWithResources() {
    Exception result = assertThrows(Exception.class, () -> {
        try (FaultyResource resource = new FaultyResource()) {
            throw new Exception("business assertion simulation");
        }
    });

    assertThat(result.getMessage())
        .isEqualTo("business assertion simulation");
    assertThat(result.getSuppressed())
        .extracting(Throwable::getMessage)
        .contains("cleanup failed");
}
```

In real production/test suites, never deliberately catch exceptions and assert success when the failure should fail CI. The snippet above **only demonstrates exception ordering** via JUnit `assertThrows`. Real integration tests let errors propagate to JUnit with suppressed cleanup failures attached.

### Why Not Catch and Print?

```java
try {
    cleanup();
} catch (Exception e) {
    System.out.println(e);
}
```

This both risks leaking resources and keeps the test green despite mandatory cleanup failing. Printing loses cause chains, and CI may not retain stdout. Use structured logging, suppressed/aggregated exceptions, and policy-backed artifact retention.

## 9. A Cleanup Helper Preserving Primary Errors

An illustrative helper for a **test body directly controlling lifecycle**:

```java
@FunctionalInterface
interface CheckedAction {
    void run() throws Exception;
}

static void runCleanup(
        Throwable primary,
        CheckedAction action
) throws Exception {

    try {
        action.run();
    } catch (Exception cleanupError) {
        if (primary != null) {
            primary.addSuppressed(cleanupError);
        } else {
            throw cleanupError;
        }
    }
}
```

Usage example:

```java
@Test
void failureRetainsCleanupError() throws Throwable {
    Throwable primary = null;

    try {
        performBusinessRequestAndAssert();
    } catch (Throwable failure) {
        primary = failure;
        throw failure;
    } finally {
        runCleanup(primary, this::closeConsumerSafely);
    }
}
```

Here `catch (Throwable)` only **records and immediately rethrows** (including `AssertionError`); never use it to swallow fatal errors. If cleanup throws an `Error` instead of an `Exception`, this helper won't intercept it. Dedicated test harnesses can build aggregators handling `Throwable` at the outermost boundary, always rethrowing primary and respecting fatal error policies.

### Limitation of a Single-Action Helper

If there are three cleanup actions and the first throws while `primary == null`, throwing immediately skips the remaining two. With multiple resources, use a **collector** recording each action's error, continuing feasible cleanups, and throwing once at the end. Never leave remaining resources unclosed just because stopping one server threw.

## 10. Evidence Collection Must Run Before Destructive Cleanup

Wrong order:

```text
AfterEach:
  truncate orders/outbox
  reset WireMock journal
  stop Kafka consumer/container
  capture evidence
```

By capture time, the data is gone. Even if the test failed on duplicate payment, the journal reads 0 requests and misleads investigators.

Right order:

```text
AfterEach:
  1. Freeze scenario identity (testId, orderId, eventId).
  2. Stop new scenario work if policy permits (no destructive reset).
  3. Capture HTTP response and available runtime context.
  4. Capture DB/outbox/inbox, broker metadata and provider journal.
  5. Mark unavailable sources with reason.
  6. Cleanup resources in reverse acquisition order.
  7. Record cleanup result; attach secondary exceptions.
  8. Ensure JUnit/CI retains artifact path.
```

**Async note:** stopping a consumer **before** snapshotting can change state or halt in-flight work; pick a sensible evidence barrier, such as awaiting a terminal state or using a test-only pause for consistent snapshots. "Capture first" does not mean reading DB and Kafka in one atomic global transaction; timestamps and correlation IDs contextualize each boundary.

## 11. Designing `EvidenceCollector` Without Masking Product Bugs

A clear interface:

```java
interface EvidenceCollector {
    void capture(
        String testId,
        String phase,
        Throwable primary
    ) throws Exception;
}
```

This is not a built-in Spring/JUnit class. Implementations can inspect:

- In-memory captured HTTP requests/responses.
- PostgreSQL via `JdbcTemplate` when the datasource can open connections.
- Outbox/inbox state by `operationId`.
- WireMock `findAll(...)` if the server is still alive.
- Kafka record metadata, group assignments, or bounded DLT queries.
- Container logs if handles remain valid.
- Setup metadata, resource names, phase reached, and root cause chains.

### Collector Design Principles

| Requirement | Practice |
|---|---|
| Best-effort | Try each source independently; failure in A never blocks B |
| Bounded | Query timeouts, maximum rows and log bytes |
| Non-destructive | Never truncate/reset/ack or seek Kafka during capture |
| Scoped | Filter by `testId`/`operationId`/tenant instead of scanning entire DBs |
| Safe | Redact secrets, PII, and tokens |
| Explicit | State which sources were unavailable and why |
| Independent | Do not require Spring beans when context startup failed |
| Durable enough | Write to the CI artifact folder if the writer works |
| Honest | Never turn failure-to-capture into "no side effects" |

If a collector holds a long transaction creating lock contention with the application, it distorts what it measures. Prefer short, read-only queries with timeouts, limits, and correlation filters.

## 12. Evidence Bundle: Maintain a Manifest Even Before Tests Run

An **illustrative** CI artifact layout:

```text
build/
  test-results/
    integrationTest/TEST-...xml
  reports/
    tests/integrationTest/index.html
  evidence/
    <run-id>/
      manifest.json
      test-failures.jsonl
      setup-diagnostics.txt
      order-test-<test-id>/
        http-summary.json
        db-snapshot.json
        outbox-snapshot.json
        kafka-summary.json
        provider-requests.json
        container-logs.txt
        cleanup-summary.json
```

This illustrates structure a **future test harness** can emit—not a mandate to create extra files during this lesson.

### Minimal Manifest

```json
{
  "schemaVersion": 1,
  "runId": "ci-5287-attempt-2",
  "testId": "OrderIT.invalidPayment",
  "phaseReached": "ASSERTION",
  "outcome": "FAILED",
  "primaryFailure": {
    "type": "AssertionError",
    "message": "Expected 1 authorization but found 2"
  },
  "sources": {
    "http": "CAPTURED",
    "postgresql": "CAPTURED",
    "wiremock": "CAPTURED",
    "kafka": "UNAVAILABLE"
  },
  "cleanup": "FAILED",
  "redacted": true
}
```

Never put full SQL connection strings with passwords, authorization headers, or payment card contents in manifests. In real setups, `UNAVAILABLE` includes a reason such as "Kafka broker never started". If capture never ran due to an earlier process kill, manifests may be absent; runner-level console logs remain vital.

## 13. Use JUnit Lifecycles Within Their Real Limits

Common hooks in JUnit Jupiter:

| Hook | Main timing | Key caveats |
|---|---|---|
| `@BeforeAll` | Class-level setup | Can fail before test instance creation or DI |
| `@BeforeEach` | Per-test setup | Failures here prevent `@Test` from running |
| `@Test` | Actions/assertions | Skipped if setup aborts |
| `@AfterEach` | Per-test teardown | Never assume every resource initialized |
| `@AfterAll` | Class-level teardown | Must tolerate partial class setup |
| `BeforeEachCallback` | Extension setup | Has its own lifecycle and inter-extension ordering |
| `AfterEachCallback` | Extension teardown | Watch ordering relative to other extensions |
| `TestExecutionExceptionHandler` | Exceptions from test method | Does not cover setup/context failures |
| `LifecycleMethodExecutionExceptionHandler` | Exceptions from supported lifecycle methods | Handles `@BeforeEach`/`@AfterEach` errors; not every third-party extension error |
| `TestWatcher` | Observes test outcome at callback time | Insufficient for all setup/cleanup failures and version/lifecycle-dependent |

**Never assume "@AfterEach rescues every setup failure"**: if the JVM crashes, containers get killed, class init fails, the extension chain breaks, or the Spring context fails to build, many hooks never execute. Layer evidence at test, class, and CI-runner levels.

### Callback Ordering Matters

Jupiter defines wrapping rules for extension callbacks and lifecycles, yet real ordering also involves registration, Spring extensions, container extensions, and resource ownership. Never assume "TestWatcher runs before Testcontainers stops" without verifying. To snapshot state before teardown, **put the collector inside the resource owner** or an explicitly tested pre-cleanup stage.

## 14. `TestWatcher` Helps, Yet Is Not a Universal Safety Net

A simple extension:

```java
class FailureReporter implements TestWatcher {

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause) {

        String label = context.getDisplayName();
        System.err.println(
            "TEST FAILED " + label + ": "
                + cause.getClass().getSimpleName()
        );
    }
}
```

`TestWatcher` helps with metadata/reporting, yet do not rely solely on it to:

- Snapshot containers already stopped during teardown.
- Catch every `@BeforeAll`, `@BeforeEach`, or context-startup error.
- Flip FAIL to PASS/new FAIL by throwing exceptions inside the watcher.
- Depend on uninitialized DI fields.
- Guarantee the watcher always sees failures across arbitrary lifecycle or extension-ordering setups.

**A collector capturing setup failures needs hooks right at the setup boundary**, such as wrappers around resource startup or appropriate JUnit lifecycle exception handlers. `TestWatcher` is a **supplement**, never the sole insurance policy.

## 15. Partial Setup: Every Created Resource Must Have an Owner

Example setup:

```text
1. Start PostgreSQL: SUCCESS
2. Start Kafka: SUCCESS
3. Start WireMock: FAIL (port conflict)
4. Build Spring ApplicationContext: NOT RUN
5. Execute @Test: NOT RUN
```

If teardown is only registered after all three `start()` calls succeed, PostgreSQL and Kafka stay running, losing logs and leaking resources.

### Pattern: Partial-Ownership Resource Scope

```java
final class IntegrationRig implements AutoCloseable {

    private PostgreSQLContainer<?> postgres;
    private WireMockServer provider;

    static IntegrationRig start() throws Throwable {
        IntegrationRig rig = new IntegrationRig();
        Throwable primary = null;

        try {
            rig.postgres =
                new PostgreSQLContainer<>("postgres:16-alpine");
            rig.postgres.start();

            rig.provider = new WireMockServer(
                wireMockConfig().dynamicPort()
            );
            rig.provider.start();

            return rig;
        } catch (Throwable startupFailure) {
            primary = startupFailure;
            rig.captureAvailableEvidence(startupFailure);

            try {
                rig.close();
            } catch (Throwable cleanupFailure) {
                primary.addSuppressed(cleanupFailure);
            }
            throw primary;
        }
    }

    void captureAvailableEvidence(Throwable cause) {
        // Best effort. Catch/report errors per evidence source.
        // Do not throw and replace startupFailure.
    }

    @Override
    public void close() throws Exception {
        Exception cleanupFailure = null;

        if (provider != null) {
            try {
                provider.stop();
            } catch (Exception ex) {
                cleanupFailure = ex;
            }
        }

        if (postgres != null) {
            try {
                postgres.stop();
            } catch (Exception ex) {
                if (cleanupFailure == null) {
                    cleanupFailure = ex;
                } else {
                    cleanupFailure.addSuppressed(ex);
                }
            }
        }

        if (cleanupFailure != null) {
            throw cleanupFailure;
        }
    }
}
```

This is an **illustrative skeleton**: imports, `wireMockConfig`, lifecycle, and capture implementation remain to be wired. A container's `start()` can throw before its handle is fully ready; `captureAvailableEvidence` must tolerate missing IDs/logs. Resources close in **reverse acquisition order** here: provider, then postgres. If `stop()` throws an `Error` instead of `Exception`, this helper won't catch it; production harnesses should apply fatal-error policies without hiding them.

### Key Details in This Pattern

- Assign resource handles to fields before/during `start()`.
- Capture before calling `stop()`.
- Attempt to close already-started/created resources even if a later step fails.
- Keep startup failure as primary and cleanup failures as suppressed.
- Never touch `ApplicationContext` if it wasn't created.

## 16. When `@BeforeEach` Fails, Fixtures Must Handle Uninitialized State

An `@AfterEach` like:

```java
@AfterEach
void tearDown() {
    consumer.stop();
    provider.resetAll();
    jdbc.execute("TRUNCATE TABLE orders");
}
```

throws `NullPointerException` if `consumer` wasn't created, or executes JDBC when the datasource never connected. It also wipes evidence prior to capture.

### A Safer Fixture Holder

```java
final class ScenarioResources {

    private AutoCloseable consumerHandle;
    private WireMockServer payment;
    private UUID operationId;

    void setConsumerHandle(AutoCloseable handle) {
        this.consumerHandle = handle;
    }

    void setPayment(WireMockServer server) {
        this.payment = server;
    }

    void setOperationId(UUID id) {
        this.operationId = id;
    }

    void snapshotBeforeCleanup() {
        // Check resource availability, capture each source safely.
    }

    void cleanup() throws Exception {
        Exception failure = null;

        if (consumerHandle != null) {
            try {
                consumerHandle.close();
            } catch (Exception ex) {
                failure = ex;
            }
        }

        if (payment != null) {
            try {
                payment.stop();
            } catch (Exception ex) {
                if (failure == null) failure = ex;
                else failure.addSuppressed(ex);
            }
        }

        if (failure != null) throw failure;
    }
}
```

Add state ownership/ordering per app. **Never treat `null` as "not applicable" when setup was supposed to create the resource**: reports must flag which phase failed to create it. Null checks prevent cascading NPEs during cleanup—never let them turn incomplete setups into passing tests.

## 17. A Test Can Record Primary Failures Without JUnit Masking Them

When a test method owns all test-specific resources, `try-with-resources` works directly:

```java
@Test
void orderCreationPreservesEvidenceOnFailure()
        throws Exception {

    try (ScenarioHarness scenario = ScenarioHarness.open()) {
        scenario.seedCommittedFixture();
        scenario.executeOrderApi();

        try {
            scenario.assertOrderAndOutbox();
        } finally {
            scenario.snapshotSafely();
        }
    }
}
```

`ScenarioHarness` is a custom test abstraction. `snapshotSafely()` must **never throw and overwrite the primary assertion**; it records capture errors inside the collector. When `AutoCloseable.close()` throws, Java attaches it as suppressed onto any body exception under `try-with-resources`.

### Important Caveat

If `ScenarioHarness.open()` throws before returning an instance, `try-with-resources` does not own it yet and never calls `close()`. Therefore `open()` itself needs `try/catch` to capture evidence and clean up partially initialized components, just like `IntegrationRig.start()` earlier.

If `snapshotSafely()` actually throws from `finally`, it masks the assertion; naming it "safely" does not substitute for proper implementation.

## 18. Guarding Evidence Capture: Try Everything, Never Abort on the First Failing Source

A strong report collector iterates over sources independently:

```java
@FunctionalInterface
interface EvidenceProbe {
    void capture() throws Exception;
}

static void collectProbe(
        String name,
        EvidenceProbe probe,
        List<String> diagnostics) {

    try {
        probe.capture();
        diagnostics.add(name + "=CAPTURED");
    } catch (Exception error) {
        diagnostics.add(
            name + "=FAILED_TO_CAPTURE:"
                + error.getClass().getSimpleName()
        );
    }
}
```

`collectProbe` records status, yet **status strings alone aren't enough**: save sanitized exception/cause details into the artifact too (not just the simple class name). Then invoke independently:

```java
List<String> diagnostics = new ArrayList<>();

collectProbe(
    "http", () -> evidence.captureHttp(), diagnostics
);
collectProbe(
    "postgresql", () -> evidence.captureDatabase(), diagnostics
);
collectProbe(
    "wiremock", () -> evidence.captureProvider(), diagnostics
);
collectProbe(
    "kafka", () -> evidence.captureKafka(), diagnostics
);
collectProbe(
    "container", () -> evidence.captureContainerLogs(), diagnostics
);
```

If the database is down, `captureDatabase()` fails fast on its timeout while HTTP/provider/container evidence still gets recorded. Never wrap all probes in one transaction that might hang and lose the entire bundle.

### Write Artifacts Atomically Where Possible

When writing artifact files in a test harness, write to a temp file **in the same directory** and use atomic move/replace where supported so readers never see half-written JSON. Do not assume `ATOMIC_MOVE` works on every CI filesystem; record fallback failures explicitly. If the runner is killed right before flush/sync, file durability isn't guaranteed; CI stdout remains the backup.

## 19. PostgreSQL: Capture Operation-Scoped Data Before Deletion

For a checkout test with `operationId=R`, SQL snapshots filter strictly to scope:

```sql
SELECT order_id, tenant_id, request_id,
       status, total_amount, created_at
FROM orders
WHERE request_id = :operationId;

SELECT event_id, aggregate_id, event_type,
       created_at, published_at
FROM outbox_event
WHERE payload->>'operationId' = :operationId;

SELECT event_id, consumer_name, processed_at
FROM consumed_event
WHERE event_id IN (
    SELECT event_id FROM outbox_event
    WHERE payload->>'operationId' = :operationId
);
```

Table/column names are design examples, not existing project schemas. Real queries need prepared parameters, matching schemas, read-only permissions, and bounded data. If `outbox_event.payload` lacks `operationId`, query by actual stored aggregate ID/correlation key rather than adding production data solely for snapshots if privacy policies forbid it.

### Never Confuse Query Failure with Zero Rows

If PostgreSQL refuses connections, the outcome is `FAILED_TO_CAPTURE`. Never write:

```java
long count;
try {
    count = queryOrderCount();
} catch (SQLException ex) {
    count = 0; // WRONG: turns an outage into "no order".
}
```

Instead record the connection error and keep the primary assertion intact. When a test asserts "zero orders after rollback", a DB outage makes the assertion **unverifiable**, never PASS.

### Read After Commit

In `@SpringBootTest(RANDOM_PORT)` tests, the HTTP server handles requests on another thread/transaction. `@Transactional` on the test thread does not roll back server writes. Post-response queries must use connections seeing committed state. Never read only from JPA's first-level cache, which can reflect unflushed/uncommitted changes.

## 20. Reconstructing Transaction Boundaries After Setup Failure

When migrations fail before startup, tests have no injected repositories. You can still preserve:

- Flyway/Liquibase migration name/version and sanitized SQLSTATE.
- PostgreSQL container startup/error logs.
- Spring bean creation exception chain.
- Config profile, container image/tag, and driver version.
- Phase: `DATABASE_STARTED` yet `SCHEMA_NOT_READY`.
- IDs of created resources requiring cleanup.

Never try calling `jdbc.query(...)` in `@AfterEach` if `@Autowired JdbcTemplate` was never injected. Setup evidence belongs to the Spring context/test runtime/CI owner—not an uncreated bean.

### When Migrations Partially Altered the Schema

Migration/DDL tools differ in transaction semantics, so never assume every failed migration rolled back cleanly. Query schema state only while a connection works, distinguishing unready schemas from "empty business data". Never drop a failing schema needed for investigation before saving migration version history logs.

## 21. WireMock: Save Journals and Stub State Before `resetAll()`

WireMock simulates HTTP dependencies over real sockets. Two evidence sources:

1. **Request journal:** which requests arrived, headers/body per redaction policy.
2. **Stub mappings/scenario state:** configured responses and triggered 503s/timeouts/sequences.

```java
List<ServeEvent> events = payment.getAllServeEvents();

List<String> paths = events.stream()
    .map(e -> e.getRequest().getUrl())
    .toList();

assertThat(paths)
    .contains("/authorizations");
```

This snippet shows WireMock APIs on versions supporting `getAllServeEvents()`; property/method access varies across versions. When exporting journals, never dump raw Authorization headers or card payloads; write sanitized summaries containing event ID, method, URL path, status/timing, and hashed idempotency keys if needed.

### Proper Cleanup Sequence

```text
1. Snapshot request journal and scenario mappings.
2. Snapshot fake provider ledger if stateful.
3. Restore proxy faults if any.
4. Reset journal/stubs.
5. Stop fake server when owner lifecycle requires.
```

If `resetAll()` fails, still try `stop()` and record both errors separately. If a collector snapshots only after `resetAll()`, concluding "zero calls" is meaningless.

### Shared WireMock Across Parallel Tests

Never reset global journals belonging to other tests. Use per-test/per-class servers or filter by correlation/idempotency keys with controlled lifecycles. Evidence capture/resetting must never race against concurrently running tests.

## 22. Kafka: Evidence Easily Lost During Cleanup

Kafka integration tests typically track:

- Topic/partition/offset of published events.
- Producer ACK/`RecordMetadata` if received.
- Consumer group assignments and committed offsets.
- Consumer-committed inbox/projection rows.
- Dead-letter topics or retry topics.
- Consumer error-handler logs/rebalance status.

A hasty cleanup:

```text
delete test topic
close consumer
truncate projection
collect evidence
```

destroys all observation sources. Instead:

- Capture relevant `eventId`/`operationId`.
- Query projection/inbox after commit, before truncate.
- To inspect broker records, use an isolated consumer/assignment; never commit offsets on the business group solely for capture.
- Record relevant DLT/retry state.
- Only then close consumers and delete test-owned topics.

### Distinguish Delivery from Effect

An event E may be published twice due to outbox relay retries. Valid evidence looks like:

```text
outbox intention E:          1
Kafka transport records E:   2
consumer attempts:           2
inbox marker E:              1
business projection effect:  1
```

Never treat broker event count `2` as a bug under at-least-once contracts. Conversely, advancing Kafka committed offsets does not prove projections committed. Snapshot both event identities and business rows.

### Broker Never Started

When the Kafka container fails during setup, consumer lag and DLTs cannot be queried. Preserve Testcontainers exceptions, startup logs, and sanitized images/ports/advertised listeners; mark broker state `UNAVAILABLE`, and keep JUnit XML showing the setup failure.

## 23. Spring TestContext: When Context Fails to Initialize, Avoid Bean Dependencies

Pre-`@Test` failures include:

- Missing bean or circular bean dependencies.
- `DataSource` unable to acquire connections.
- Flyway migration syntax errors.
- Misconfigured security/client beans.
- Dynamic test properties pointing at closed container ports.
- Bean initialization making remote calls before dependencies are ready.

If an evidence extension relies on `@Autowired OrderRepository`, it won't even run when the context fails. Design **two layers**:

1. **Outside-context evidence:** runner metadata, exception/cause chains, Testcontainers logs, static test harness status.
2. **Inside-context evidence:** `JdbcTemplate`, repositories, Micrometer metrics, HTTP clients, and Kafka listeners once the context is up.

Never attempt to spin up a second Spring context during cleanup just to grab logs for the broken context; that mutates resource state, triggers port conflicts, and slows CI without recovering the lost state.

### Dynamic Properties and Context Cache

`@DynamicPropertySource` must point to resources alive throughout the context's lifetime. If WireMock/Kafka stops after class A while Spring's context cache reuses that context for class B, clients retain dead URLs. Where lifecycles differ, use `@DirtiesContext` intentionally or align shared container lifecycles with context caching. Record property names and masked host/ports for diagnosis without logging URLs with credentials.

## 24. Testcontainers: Startup Evidence and Container Logs

`@Container` manages startup/shutdown, yet containers sometimes fail readiness and `@Test` never executes. To preserve evidence:

- Pin image/tag versions compatible with your build.
- Record Docker availability/environment status.
- Record logical container names and container IDs when available.
- Preserve startup exception/cause chains and wait-strategy messages.
- Capture logs while handles are valid, before removing containers.
- Distinguish container-ID-never-created from container-started-yet-unready.
- Never read unbounded logs; enforce bounded tails, max bytes, and secret redaction.
- When caused by Docker/permission issues, report a setup blocker rather than a business failure.
- Never reuse container state across unisolated tests.

### Real Readiness

`container.isRunning()` on a database container does not prove migrations ran, datasources connected, or business writes work. If setup fails at schema initialization, distinguish `CONTAINER_RUNNING` from `SCHEMA_FAILED`. Never snapshot "container green" and declare the harness ready.

## 25. Races Between Snapshots and In-Flight Systems

A consumer may still be processing event E when an assertion fails. Snapshots taken across moments see:

```text
T0 HTTP 201
T1 Outbox event E committed
T2 Projection assertion fails (too early)
T3 DB snapshot: projection missing
T4 Consumer commits projection E
T5 Kafka group snapshot: offset advanced
```

This is not necessarily a data-consistency bug; the test may simply have asserted prematurely relative to the eventual consistency contract.

### Strategies to Avoid Wrong Inferences

1. Record `captureAt` and `observedPhase` per source.
2. Assert synchronous DB state immediately after response only when contracted.
3. For async effects, await terminal state with Awaitility before failing.
4. On timeout, snapshot state **at deadline** alongside `eventId` and pending queues.
5. When a synchronized point-in-time snapshot is required, use controlled test-only pauses/barriers rather than "stopping all containers" mid-transaction.
6. Never merge multiple sources into a fake "exact global snapshot"; DB, Kafka, and providers do not share one transaction.

Evidence reflects observations at specific points. Reports must never turn "projection absent at T3" into "event permanently lost".

## 26. Timeouts and Budgets for Evidence Collection

If a test already failed from a PostgreSQL timeout and the collector runs an unbounded DB query, the suite can hang until CI kills the job before uploading artifacts.

### Illustrative Budget Allocation

| Probe | Example deadline | Fallback if exceeded |
|---|---|---|
| HTTP response snapshot | 0.5 seconds | Keep already-held in-memory fields |
| JDBC read-only query | 2 seconds | Record query timeout, never default to zero rows |
| WireMock journal | 1 second | Container/app logs |
| Kafka metadata/group | 2 seconds | Producer/consumer logs and event IDs |
| Container logs | 2 seconds or byte cap | Last known startup logs |
| Per-resource cleanup | 3 seconds | Report leaking resource, escalate |
| Artifact flush | Per CI policy | Console fallback |

These are **illustrative values**, not universal defaults. Tune budgets to real environments, probe counts, and CI deadlines. Bound total capture + cleanup time, avoiding ultra-short timeouts that cause false negatives on loaded CI runners.

### Never Put One Global Lock Around the Entire Evidence Collector

When one query blocks on a connection pool, independent sources like in-memory HTTP snapshots must still be recorded. Independent probes and bounded timeouts preserve whatever evidence remains reachable.

## 27. Cleanup Can Also Mutate Product State

Cleanup is not a harmless formality:

- Deleting an order while the Kafka consumer is writing its projection → orphaned row.
- Resetting WireMock while an in-flight retry hits it → 404 breaks another test.
- Stopping a Kafka consumer before offset commit → record replay.
- Improperly cancelling a future → background thread keeps writing the DB post-test.
- Truncating a table shared by concurrent tests → data loss.
- Dropping containers/schemas while Spring context remains cached → connection errors in later classes.

### Cleanup Needs Its Own Contract

- Which test owns the resource?
- When is cleanup permitted?
- Have async workers reached terminal/quiescent state?
- Does reverse acquisition order make sense?
- Is cleanup idempotent (safe if called twice)?
- How does cleanup failure impact other tests?
- Was evidence captured **before** destructive cleanup?
- Are any leaks left after cleanup to report?

Never run `DELETE ALL FROM orders` in shared integration environments. Scope by test/UUID/schema/container; when cleanup fails, record remaining resources so higher-level pipeline steps can reclaim them.

## 28. A `CleanupReport` Separating Product Failures from Teardown Failures

Illustrative record types:

```java
record CleanupStep(
    String resource,
    String action,
    boolean succeeded,
    String failureType
) {}

record CleanupReport(
    String testId,
    List<CleanupStep> steps,
    boolean complete
) {}
```

Report output:

```json
{
  "testId": "OrderIT.sameKeyRetries",
  "complete": false,
  "steps": [
    {
      "resource": "kafka-consumer-evidence-it",
      "action": "close",
      "succeeded": true,
      "failureType": null
    },
    {
      "resource": "wiremock-payment",
      "action": "stop",
      "succeeded": false,
      "failureType": "IOException"
    },
    {
      "resource": "postgres-evidence-it",
      "action": "stop",
      "succeeded": true,
      "failureType": null
    }
  ]
}
```

On cleanup errors, keep full exception stacks in restricted artifacts while reporting only sanitized failure types in public summaries. A failed cleanup report **must never** overwrite an initial assertion failure into "cleanup error only" on dashboards.

## 29. CI: Retain Artifacts Even When the Test Task Exits Non-Zero

Illustrative GitHub Actions workflow:

```yaml
name: integration-tests
on:
  pull_request:
  workflow_dispatch:

jobs:
  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run integration tests
        run: ./gradlew integrationTest

      - name: Upload test reports and evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-evidence
          path: |
            **/build/test-results/**
            **/build/reports/tests/**
            **/build/evidence/**
          if-no-files-found: warn
          retention-days: 7
```

This example assumes **the project defines a Gradle `integrationTest` task**. If only `test` or Maven Failsafe exists, update commands and paths to match the real build. Do not execute this workflow during documentation authoring.

### Why `if: always()` Matters

When the test command fails, subsequent upload steps are skipped by default unless conditioned appropriately. `if: always()` runs uploads across most failure cases. It **cannot guarantee** artifacts when jobs are cancelled prior to upload, runners crash, upload permissions fail, or files were never written.

### Reliable CI Rules

- Test commands must exit non-zero on assertion/setup/cleanup failures.
- Artifact uploads should run even when tests fail.
- Never use `continue-on-error: true` to mask test failures just to keep workflows green.
- Use conditions on the **upload step**, never turn test outcomes into passes.
- Enforce retention/size caps and access permissions per policy.
- Include run + attempt IDs so reruns never overwrite earlier attempts' artifacts.
- If upload fails, keep the failing test exit code and warn clearly that artifacts are unavailable.
- Verify JUnit XML discovered and ran real test cases; never count empty reports as green.

## 30. JUnit XML and Lifecycle Failure Reporting

JUnit XML produced by Gradle/Maven runners is vital evidence because runner-level setup failures are usually recorded there. Exact representations of `@BeforeAll`, aborted tests, setup errors, and suppressed exceptions vary across runners and versions.

### What to Check

- Did the task actually discover and execute the tests?
- Do `tests`, `failures`, `errors`, and `skipped` counts make sense?
- Do setup/cleanup errors appear with full cause chains?
- Are suppressed cleanup failures visible in stack traces or separate artifacts?
- When the JVM/process dies abruptly, can XML be missing or truncated?
- Do console/task logs report the process exit code and total executed tests?

Avoid brittle CI parsers assuming every setup failure renders identically as `<error>` inside a testcase; JUnit Platform, Gradle, and Maven differ. When guarding against "zero required ITs ran", check task discovery and actual counts.

## 31. Data Security When Capture Fails

Integration tests exercising auth, payments, and databases can encounter sensitive data:

| Source | Risk | Safeguard |
|---|---|---|
| HTTP headers | Bearer tokens, session cookies | Mask or omit entirely |
| JSON bodies | PII, card data, addresses | Allowlist fields, minimal samples |
| JDBC rows | Customer names/emails/payment refs | Query by ID, redact columns |
| Connection URLs | DB passwords, user/pass query params | Sanitize before writing |
| Kafka payloads | PII/other tests' events | Filter by event ID, redact payloads |
| Container env | Secrets in environment variables | Never dump full env |
| Exceptions/logs | Stack traces embedding URLs/tokens | Sanitized copies in public artifacts |
| CI artifacts | Long retention, broad view access | Restricted access and expiration |

**Never dump secrets in the name of "keeping all evidence".** Keep IDs, event types, counts, status codes, and non-sensitive business fields; store private details (if strictly needed) in restricted policy-compliant storage.

### Prevent Broken Redaction from Leaking Raw Data

If the sanitizer fails, never upload the raw payload thinking "better than losing evidence". Record status `REDACTION_FAILED`, preserve safe metadata and failure cause, and block raw output. Secret leaks are security incidents independent of test failures.

## 32. When Processes Are Killed: Not Every Hook Will Run

Scenarios:

- JVM `System.exit(...)` or native crashes.
- Severe out-of-memory conditions.
- Runner/cgroup OOMKill.
- CI job timeout terminating the process.
- Docker daemon disconnecting.
- User cancelling a job mid-setup.

Under those conditions, `@AfterEach`, `@AfterAll`, shutdown hooks, and reporter extensions **may never execute**. Design fallback lines of defense:

1. Emit structured console checkpoints from the very start of the run.
2. Create manifests early once writers initialize.
3. Flush incremental evidence at key boundaries if overhead is acceptable.
4. Let runners/platforms capture stdout/stderr and exit reasons.
5. Configure "always" CI upload steps while the job remains alive.
6. Set sensible timeouts/caps so process kills don't wipe all logs.
7. When artifacts are missing, report `MISSING_DUE_TO_PROCESS_TERMINATION` if evidence confirms it, rather than guessing test results.

You cannot guarantee every piece of evidence survives a hard kill; the aim is **shrinking blind spots** and being transparent about limits.

## 33. Distinguishing Cleanup Failures from Flaky Tests

A test passing business assertions whose `WireMockServer.stop()` fails can leave ports bound and break the next test. Therefore:

- Cleanup failures are real test-harness failures—never dismiss them as warnings when they threaten isolation.
- You may retry **idempotent cleanup** within a finite deadline on transient errors if policy allows.
- Never retry unsafe data-deletion commands or clean outside owned resource scopes.
- Record both initial cleanup errors and final status without erasing traces simply because a retry succeeded.
- If a resource leak can pollute other tests, quarantine the fixture/container or halt the suite rather than proceeding on dirty state.
- If a cleanup error is an accepted idempotent "already stopped" case per contract, classify it as expected/no-op while keeping diagnostics if needed.

**Never treat passing automatic reruns as proof the first run had no bug.** Reruns execute under different state; preserve artifacts from every attempt, distinguishing `runId` and `attemptId`.

## 34. Failure-Injection Testing of the Test Harness Itself

An evidence preservation system should be verified, not merely "assumed to work".

### Fault-Injection Matrix

| Fault injected where | Expected test outcome | Minimum evidence | Cleanup |
|---|---|---|---|
| PostgreSQL startup | `SETUP_ERROR` | Startup cause + container/runner logs | Stop partial resources |
| Kafka readiness | `SETUP_ERROR` | Listener/broker diagnostics | Close created resources |
| Spring context bean creation | `SETUP_ERROR` | Context exception chain | Container owner cleans up |
| `@BeforeEach` fixture insert | `SETUP_ERROR` | SQL/fixture IDs, phase reached | Partial cleanup without NPE |
| Test assertion | `FAIL` | Expected/actual + DB/provider snapshot | Scoped cleanup |
| JDBC evidence query | `FAIL + PARTIAL_EVIDENCE` | Query error and remaining sources | Continue cleanup |
| WireMock journal capture | `FAIL + PARTIAL_EVIDENCE` | Capture failure, remaining DB/HTTP | Never mask primary |
| `@AfterEach` cleanup | `CLEANUP_ERROR` | Cleanup exception + prior evidence | Still clean other resources |
| `@AfterAll` container stop | `CLEANUP_ERROR` | Container failure metadata | Report leak / ownership |
| CI upload | `FAILED/UNKNOWN` evidence | Console/test XML if present | Never flip test to PASS |
| Abrupt JVM kill | Process failure | Runner exit/log checkpoints | Hooks not guaranteed |

### Run Harness Tests Separately

Not every pull request needs to crash Kafka processes in every test method. Split heavy resilience/harness-verification checks onto scheduled or dedicated pipelines, while keeping **at least** unit/integration tests for collector/cleanup aggregators and critical setup/teardown failure windows.

## 35. End-to-End Example: Assertion Fails and Cleanup Also Fails

Assume a checkout test:

- API returns 201, yet the fake provider ledger records **two** authorizations for the same `operationId`.
- Assertion catches expected 1, actual 2.
- Evidence collector queries DB/outbox and request journal.
- `payment.stop()` throws `IOException` due to a socket error.

### Right Outcome

```text
PRIMARY FAILURE:
  AssertionError: expected 1 authorization, found 2
  testId: checkout-idempotency-IT
  operationId: K

EVIDENCE:
  http.status=201
  orders.rows=1
  outbox.events=1
  provider.httpAttempts=2
  provider.ledgerAuthorizations=2
  kafka.capture=UNAVAILABLE (broker not in scenario)

SECONDARY FAILURE:
  IOException: payment fake-server cleanup failed
  attached as suppressed or reported separately

FINAL RESULT:
  TEST=FAIL
  CLEANUP=FAILED
  EVIDENCE=PARTIAL/CAPTURED according to probes
```

**Wrong:** reporting only cleanup `IOException` with an empty ledger because reset ran early. **Wrong:** catching both assertion and `IOException` and returning PASS. **Right:** preserving both errors, independent-source evidence, and CI failure status.

## 36. A Small Collector: API and Transaction Boundaries (Skeleton)

Example components to build in **project test code**, not drop-in config replacements:

```java
record EvidenceIdentity(
    String testId,
    UUID operationId,
    UUID eventId
) {}

record ProbeResult(
    String source,
    String status,
    String detail
) {}

interface EvidenceSink {
    void write(
        EvidenceIdentity identity,
        ProbeResult probe
    ) throws Exception;
}
```

Database probe:

```java
ProbeResult captureOrders(
        JdbcTemplate jdbc,
        EvidenceIdentity identity) {

    try {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
              FROM orders
             WHERE operation_id = ?
            """,
            Long.class,
            identity.operationId()
        );

        return new ProbeResult(
            "postgres.orders",
            "CAPTURED",
            "rowCount=" + count
        );
    } catch (DataAccessException error) {
        return new ProbeResult(
            "postgres.orders",
            "FAILED_TO_CAPTURE",
            error.getClass().getSimpleName()
        );
    }
}
```

`JdbcTemplate`, `DataAccessException`, DTOs, schema, and sink lifecycle are assumed; add imports, parameter binding, and redaction/structured error handling in real implementations. When the database query fails, returning `FAILED_TO_CAPTURE` is right; returning `CAPTURED: rowCount=0` is wrong.

### Sinks Must Never Make Tests Pass Falsely

If `EvidenceSink.write` fails due to a full disk, report the capture failure and preserve the primary failure. If the business test passed yet policy mandates artifacts, the harness can flag an infrastructure failure instead of PASS. Define this rule upfront rather than silently swallowing file-write failures.

## 37. Reproducing Failures with Metadata Instead of Saving All Raw Data

A reproducible artifact includes:

- Test class/method, code revision/build version.
- JDK, framework, and PostgreSQL/Kafka container image tags.
- Random seed if fixtures use ordered random data.
- Test run ID/attempt and tenant/test namespace.
- Sanitized operation ID, order ID, event ID, and provider reference.
- Relevant feature flags and non-sensitive configuration.
- Fault injection type and activation time.
- Synchronous vs. asynchronous completion deadlines.
- Detailed expected/actual assertion data.
- Cleanup outcome and remaining resources.

You do not need a full DB dump to reproduce a double charge; business IDs, sanitized data, schema versions, and request timelines work better. Oversized artifacts risk failing upload and losing vital clues.

### Avoid Hardcoding Unreliable Clocks

Use `Instant`/UTC for capture timestamps and monotonic timers for latencies. Never rely on clocks across two machines to prove absolute ordering without guaranteed clock sync. Correlation IDs and sequence/event metadata are far more reliable for establishing flow order.

## 38. Practice Lab A: Setup Fails Before `@Test`

**Context:** `OrderEvidenceIT` uses PostgreSQL Testcontainers and Spring Boot migrations.

**Given:** an intentionally invalid migration enabled only in a special test profile, or controlled fault injection on PostgreSQL startup.

**When:** Spring context fails to initialize.

**Then:**

1. Test task returns non-zero/`SETUP_ERROR`, never PASS.
2. JUnit/runner logs preserve the bean/migration root cause chain.
3. Evidence manifest records phase reached and PostgreSQL ready/unavailable status.
4. Container startup logs saved if handles are valid.
5. Uncreated repository beans are never called.
6. Already-initialized resources close cleanly; if cleanup fails, record secondary failure.
7. CI still attempts uploading JUnit XML/console/evidence per policy.

**Invalid evidence:** writing `orders-empty.json` simply because the DB couldn't be queried.

## 39. Practice Lab B: Assertion Fails, Then Provider Cleanup Fails

**Given:** checkout API has a bug causing the fake provider to write two authorizations while HTTP returns 201.

**When:** JUnit assertion `authorizationCount == 1` fails, and test-only provider `close()` throws an error.

**Then:**

1. Primary failure remains the `AssertionError` on authorization count.
2. Provider ledger/journal captured before reset/stop.
3. PostgreSQL order/outbox snapshot captured if DB is alive.
4. Cleanup failure attached as suppressed or recorded as secondary.
5. Other independent resources still attempted to close.
6. Final test failure and cleanup failure clearly distinguished.
7. CI artifact upload still attempted on non-zero exit.

**Extension task:** write a unit test for `CleanupCollector` verifying the order `snapshot → close provider → close PostgreSQL` even when closing the provider throws.

## 40. Practice Lab C: Kafka Consumer Unready and Timeout

**Given:** Kafka container started, yet the listener has not received partition assignments.

**When:** the test sends event E and awaits projection until deadline expires.

**Then:**

- Error report exposes listener assignment/group state if probeable.
- Does not claim "consumer code dropped the record" when topics/listeners were unready.
- Bounded Kafka broker logs + available offsets/metadata captured.
- DB projection/inbox queried by `eventId` E; if unqueryable, record `FAILED_TO_CAPTURE`.
- Cleanup awaits or stops listeners per lifecycle without truncating before evidence capture.
- If the test requires "listener assigned before action" as a precondition, fail immediately at the readiness barrier instead of running the test body under broken setup.

**Lesson:** evidence must separate **test setup races** from **consumer business-logic bugs**.

## 41. Practice Lab D: Negative Side Effects and Cleanup Races

**Given:** invalid payloads must be rejected before enqueueing events.

**When:** API returns 400 while a worker queue may still be processing an event from an earlier run.

**Then:**

- Assertions filter strictly by the new `operationId`, never counting whole topics/tables.
- Zero order/outbox/provider effects exist for this `operationId` past the rejection boundary.
- Snapshot before cleanup; never let queue purging falsely create "no event" appearance.
- Where async work can happen post-response, wait for terminal/no-work states or use-case barriers before concluding absence.
- Cleanup never disrupts parallel tests.

## 42. Evidence Sheet for Code Reviews

| Boundary | Expected | Evidence source | When source fails | When cleanup fails |
|---|---|---|---|---|
| Runner/setup | Test suite discovered | JUnit XML, setup cause | Report `SETUP_ERROR` | Preserve root cause |
| Spring context | Beans/migrations ready | Startup logs/context status | Log exception chain | Never force creating a new context |
| HTTP | Contract status/body | Client snapshot | Record transport exception | Keep response before reset |
| PostgreSQL | Expected rows committed | JDBC query by `operationId` | `FAILED_TO_CAPTURE`, never `count=0` | Query before truncate/stop |
| Outbox | Durable publish intent | Outbox row/`eventId` | Snapshot unavailable | Do not delete before capture |
| Kafka | Proper publish/consume | Record metadata, group, inbox | Broker logs + source status | Snapshot before deleting topic |
| Payment | Proper auth/void | Fake provider ledger/journal | Provider unreachable + request info | Save journal before stop |
| Retry/idempotency | One logical effect | DB unique + ledger | Reconciliation pending | Never generate new key |
| Cleanup | Resources closed | Cleanup report | Leak details | Continue independent actions |
| CI retention | Traceable artifacts | Upload result/URL | Upload failure | Keep accurate test exit code |

Before merging, every required evidence source needs a clear fallback and defined cleanup owner.

## 43. Pre-Merge Review Checklist

- [ ] Evidence contract defined across setup, test, cleanup, and CI?
- [ ] `runId`, `testId`, `operationId`, or `eventId` included for correlation?
- [ ] Primary failure protected from cleanup/snapshot exceptions?
- [ ] Cleanup errors stored as suppressed/aggregated or clear secondary reports?
- [ ] When test body passes yet mandatory cleanup fails, JUnit still fails?
- [ ] Resource ownership registered immediately upon acquisition, including partial setup?
- [ ] Setup failure capture/logs independent of injected Spring beans?
- [ ] Not assuming `TestWatcher` catches every `@BeforeAll`/context failure?
- [ ] Snapshot runs before `resetAll`/TRUNCATE/stop/delete topic?
- [ ] When one evidence probe fails, independent probes still execute?
- [ ] Deadlines, row limits, and log byte caps enforced on diagnostic probes?
- [ ] PostgreSQL queried by `operationId` and marked `FAILED_TO_CAPTURE` properly?
- [ ] Inaccessible DBs never reported as "zero rows" or test PASS?
- [ ] Response evidence separated from invocation, transport, and business effects?
- [ ] WireMock request journal saved before reset, with redaction?
- [ ] Kafka `eventId`, offset, inbox, and projection properly distinguished?
- [ ] Outbox intent never mistaken for consumer completion?
- [ ] HTTP server/Kafka transactions not mistakenly expected to roll back with JUnit?
- [ ] Async work reaches terminal boundary/barrier before cleanup?
- [ ] Cleanup is idempotent or handles partial cleanup explicitly?
- [ ] Never deletes/stops resources belonging to parallel tests?
- [ ] Docker/Testcontainers setup errors distinguished from product assertion errors?
- [ ] CI still attempts artifact upload when test tasks fail?
- [ ] Test exit codes never forced to PASS just to upload logs?
- [ ] JUnit XML/console fallback available when application context fails?
- [ ] Hard process kills acknowledged as a boundary where hooks aren't guaranteed?
- [ ] Evidence manifest records `CAPTURED`/`UNAVAILABLE`/`FAILED_TO_CAPTURE` per source?
- [ ] Redaction blocks bearer tokens, secrets, payment data, and PII?
- [ ] Dedicated fault-injection tests cover setup, snapshot, and cleanup errors?
- [ ] Failing cases reproducible from sanitized metadata and IDs?
- [ ] Test harness retries never overwrite artifacts from the initial attempt?
- [ ] CI retains evidence under appropriate retention and access controls?

## 44. Self-Check Questions

**1. Why can a JUnit assertion failure vanish from reports?** Because cleanup in `finally`/`@AfterEach` threw another error or evidence was reset before writing; preserve primary and attach secondary errors.

**2. Can you always query the DB when `@BeforeAll` fails?** No. Spring context/datasource may not exist yet; use runner/container-level evidence.

**3. Why is `TestWatcher` insufficient?** It does not guarantee catching every setup/context/teardown failure or running before resource teardown; owner-level capture and lifecycle exception handling are needed.

**4. When should WireMock journals be captured?** Before reset/stop and before another test sharing a server alters the journal.

**5. When a PostgreSQL snapshot query times out, what should `rowCount` be?** There is no valid observed count; record `FAILED_TO_CAPTURE`, never `0`.

**6. Should a cleanup error fail the test if business assertions passed?** Yes, if cleanup is a mandatory lifecycle step and resource leaks/teardown failures are not explicitly tolerated by policy.

**7. What does `try-with-resources` do when both body and `close` throw?** Typically keeps the body's exception as primary and attaches the `close` exception under suppressed.

**8. Why must resources be registered before `start()`?** Because `start()` can fail after partially creating resources that must still be cleaned up and have logs saved.

**9. Should you reset WireMock before capturing to keep tests clean?** No. Resetting erases the very requests proving the bug.

**10. Does a Kafka producer ACK prove the consumer committed DB state?** No. Verify projection/inbox/offset assertions at the downstream boundary.

**11. Why should an evidence collector not rely solely on `@Autowired`?** Because context startup failures make bean injection unavailable.

**12. How can CI upload run after Gradle test failures?** Use an upload step condition like `if: always()` without masking the test exit code.

**13. Does `if: always()` guarantee artifacts survive a hard-killed job?** No. The runner can die before upload, files may not exist yet, or upload itself may fail.

**14. Why use bounded capture?** So the collector cannot hang against dead dependencies and get CI killed before saving other sources.

**15. What should cleanup do if stopping WireMock fails while PostgreSQL still needs stopping?** Record the WireMock error, proceed to stop PostgreSQL if safe, and aggregate/report both.

**16. When a test rolls back the database while external payment remains authorized, what is needed?** Provider evidence and compensation/reconciliation; DB rollback does not undo remote effects.

**17. Is a negative assertion "no row" right after 202 sufficient?** Not while async workers haven't run; terminal boundaries, outbox/job states, or valid observation windows are required.

**18. When the JVM crashes, does `@AfterEach` always run?** No. Rely on CI/runner logs and checkpoints flushed before the crash as fallbacks.

**19. Why avoid dumping entire databases and HTTP headers?** It risks leaking secrets/PII, exceeding artifact limits, and losing key evidence to failed oversized uploads.

**20. What is the most important question when designing evidence retention?** **If a test fails at any milestone, can we still tell the root cause, the last phase reached, which side effects were confirmed, and which sources could not be collected?**

**Conclusion:** Integration test evidence must survive failures in the test harness itself, not just product bugs. To achieve this, preserve primary failures, snapshot before destructive cleanup, track resource ownership from partial setup, report unavailable sources honestly instead of faking empty results, retain cleanup errors as suppressed/secondary reports, and configure CI to keep JUnit XML/console/evidence even when tests exit non-zero. JUnit, Spring TestContext, Testcontainers, WireMock, PostgreSQL, and Kafka all have distinct lifecycles, so no single `@AfterEach` or `TestWatcher` covers every case. Layered, time- and size-bounded, correlated, redacted evidence lets you pinpoint and reproduce real bugs even when setup or cleanup fails too.
