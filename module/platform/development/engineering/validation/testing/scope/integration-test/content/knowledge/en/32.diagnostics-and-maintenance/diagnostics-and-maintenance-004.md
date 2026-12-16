# Controlled Reruns and Preserving First-Failure Evidence

## 1. The Problem: Test Fails on First Run, Passes on Rerun

An integration test pipeline for Order Service uses JUnit 5, Spring Boot, PostgreSQL Testcontainers, Kafka, and WireMock. The test `paymentShouldCommitBeforeEventIsPublished` fails because the `payment.completed` event is not observed within 5 seconds. An engineer reruns the test; the next run PASSES. If CI overwrites the logs and turns green, the team no longer knows:

- Did the Kafka consumer fail to subscribe in time, or did the producer actually fail to send the event?
- Did PostgreSQL commit while the outbox publisher had not run yet?
- Did Kafka have the record while the test's consumer group/offset was wrong?
- Did another parallel test clean up the fixture or reset WireMock?
- Did the Docker container start slowly, or is there a real production race condition?

**Rerunning is a diagnostic measure, not proof that the bug has been fixed.** In CI, uncontrolled reruns can hide an intermittent regression or erase the initial state needed for investigation.

This lesson belongs to the **Diagnostics and Maintenance** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module teaches integration test design that verifies real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable tests in CI.

After this lesson, you can distinguish types of retries/reruns; configure bounds on scope, attempts, and elapsed time; preserve original failure state; capture logs, traces, and committed state before teardown; reproduce failures with controlled seeds, time, and scheduling; classify PASS, FAIL, FLAKY, and infrastructure errors; and govern artifacts, quarantine, and CI quality.

## 2. Distinguishing Business Retries, Awaits, and Test Reruns

| Mechanism | Unit Repeated | Why Repeat | Risk |
| --- | --- | --- | --- |
| Application retry | HTTP call, database transaction, message handler | Recover from transient failures | Duplicate side effects, retry storms |
| Await/poll in test | Reading a committed invariant | Wait for eventual consistency | Masks defects if waiting on the wrong condition |
| JUnit test method rerun | Test invocation | Check failure reproducibility | Unclean fixtures, overwritten evidence |
| Test class rerun | Entire JUnit class | Investigate lifecycle, shared setup | Affects more tests |
| Suite rerun | Module/entire pipeline | Investigate multi-test interactions | Alters interleaving, consumes resources |
| CI job retry | A new runner/job | Investigate runner outage or process crash | Loses old attempt artifacts if not separated |

Three-layer example:

~~~text
Application: POST /payments -> HTTP 503 -> retry same idempotency key
Test:        POST /payments -> await committed DB state within 10s
CI:          run PaymentFlowIT -> FAIL -> capture evidence -> rerun -> PASS/FAIL
~~~

Only the last case is the focus of this lesson. Business retries require their own limits and idempotency; Awaitility uses bounded polling and is not equivalent to rerunning the whole test.

### 2.1. One FAIL Followed by PASS Is Still an Observed Failure

~~~text
attempt-01  FAIL   Kafka event missing within 5 seconds
attempt-02  PASS
classification  FLAKY / NON_DETERMINISTIC
~~~

CI may be configured to allow merging on pass-after-rerun, but that is a **release policy decision**—you cannot automatically infer that the first failure was harmless. A test that does not always reproduce may be catching a serious production race condition.

## 3. Identifying the Exact First Failure

In parallel CI runs, at least three IDs are required:

~~~text
pipelineRunId = ci-4831
logicalTestId = PaymentFlowIT#paymentShouldCommitBeforePublish[arg=case03]
attemptId     = ci-4831/shard03/fork01/attempt01
~~~

- **Logical test ID:** method and parameterized invocation/JUnit unique ID, linking corresponding attempts.
- **Pipeline run ID:** CI execution identifier, never confused with yesterday's run.
- **Attempt ID:** each execution of a logical test within a run, numbered 1, 2, 3...

For parameterized tests, using only the method name can conflate different cases. Record a sanitized invocation ID or parameter fingerprint—without logging PII—to distinguish them.

### 3.1. Ordering and Terminology

**Initial attempt** is the first execution; **rerun #1** is attempt 2; **rerun #2** is attempt 3. If a tool uses `maxRetries` or `rerunFailingTestsCount`, verify whether it counts additional retries or total attempts according to the exact tool version.

**First failure** here means the first failure of a logical test **within the current pipeline run**, not the first failure across all pipelines. Outcomes `SKIPPED`, `ABORTED`, and `CANCELLED` must be classified separately, never silently folded into FAIL or PASS.

### 3.2. Reruns Must Never Overwrite the First Attempt

~~~text
artifacts/
  ci-4831/
    payment-flow-case03/
      attempt-01/
        failure.json
        stacktrace.txt
        test.log
        app.log
        context.json
        cleanup.json
      attempt-02/
        result.json
        test.log
      summary.json
~~~

`attempt-01` is immutable evidence; do not share a single `latest.log` or `test-results.xml` across attempts and overwrite it. If a CI tool emits only one final summary file, save first-attempt artifacts **before** rerunning and append attempt-level reports.

## 4. Proper Rerun Flow Order

~~~mermaid
flowchart TD
  A["Execute first attempt"] --> B{"Outcome?"}
  B -->|PASS| C["Report PASS"]
  B -->|FAIL| D["Freeze first-failure metadata"]
  D --> E["Capture live evidence before teardown"]
  E --> F["Persist immutable attempt-01 bundle"]
  F --> G["Quiesce and scoped cleanup"]
  G --> H{"Bounded rerun allowed?"}
  H -->|No| I["Report first failure"]
  H -->|Yes| J["Prepare isolated attempt-02"]
  J --> K["Execute and capture result"]
  K --> L["Link all attempts, classify final state"]
~~~

### 4.1. Capture **Before** Deleting

A test failure callback may run after `@AfterEach` depending on framework/extension lifecycle ordering. If `@AfterEach` already stopped WireMock, closed the DB, reset mocks, or cleared Kafka, in-memory logs, request journals, or rows may be lost. Therefore, place a hook at the failure boundary before destructive teardown, or design teardown to wait until capture completes.

### 4.2. Stop Writers Before Capturing Steady State

A barrier may be needed: stop accepting new jobs, mark the test FAILED, snapshot request/trace checkpoints, and drain background threads. Do not destroy needed evidence sources before capture. If the application is still executing asynchronously, record it as a **snapshot at time T**, rather than claiming it is the final state.

### 4.3. Preserve Capture Failures Too

If logging or artifact upload fails, preserve the original exception and also record `EVIDENCE_CAPTURE_FAILED`. Never let a capture error erase the existing stack trace; never report a green rerun as though first-failure evidence was preserved.

## 5. Layers of Evidence to Collect

| Layer | Artifacts | Question Answered |
| --- | --- | --- |
| Assertion | Expected/actual diff, root cause, suppressed exceptions | What failed? |
| Execution metadata | Git SHA, JDK/OS, timezone, flags, profiles, seed | Under what conditions did it run? |
| System state | PostgreSQL committed data, HTTP journal, Kafka record/offset | What did real dependencies do? |
| Runtime | Thread dump, active requests, pool state, container logs | Was there a deadlock/timeout/race? |
| Rerun lineage | Attempt ID, time, mode, results, artifact URLs | Did the error reproduce? |

**Not every FAIL needs everything collected.** For a simple assertion, the diff and stack trace may suffice; for a timeout between DB and Kafka, DB/outbox/Kafka evidence is needed. Always retain minimum metadata for every failure and supplement according to the test's real boundaries.

### 5.1. Do Not Log Secrets

Redact bearer tokens, API keys, JDBC passwords, sensitive payment payloads, customer data, and user identifiers. Use allowlisting/redaction when building the bundle rather than uploading raw logs to CI and trying to delete them later.

### 5.2. Correlation IDs

Record `testRunId`, `testAttemptId`, `orderId`/`operationId`, and trace IDs across HTTP requests, DB records, outbox, and Kafka events. Count events by correlation ID rather than taking topic-global counts shared with other tests.

### 5.3. Timestamps and Clocks

Store UTC timestamps to correlate logs across processes, keeping in mind that clocks across hosts can skew. Measure elapsed time with a monotonic ticker within the **same process**; never subtract raw `System.nanoTime()` values from two JVMs. Record business `Clock`/cutoffs, timezone, and DB clock policies when they affect results.

## 6. Rerun Policy: Scope, Attempt Count, and Total Time

An illustrative policy:

~~~text
initial attempts: 1
extra reruns: at most 2
total rerun window: 3 minutes
scope: failed logical JUnit test invocations only
data: isolated fixtures for each attempt
publish: all attempts, never overwrite first failure
gate: pass-after-fail is FLAKY and requires explicit policy
~~~

Three attempts could be `FAIL, FAIL, PASS`; do not keep rerunning endlessly to chase a PASS. Alongside max attempts, enforce deadlines, quotas, and resource limits. A test taking 20 minutes per attempt can still blow past the CI budget even with "only 2 retries."

### 6.1. Choosing Which Failures to Rerun

| Failure | Diagnostic Rerun? | Assessment |
| --- | --- | --- |
| Deterministic business assertion failure | Optional, but never to hide failure | Must fix product/test |
| Transient Kafka/DB Testcontainer unavailability | Yes, bounded | Must preserve startup/container logs |
| Timeout under CI contention | Yes, bounded | Could be a performance regression |
| JVM crash/OOM | Allowed after keeping dump | Must investigate memory/runtime |
| Compile/schema migration error | Do not rerun single test | Systematic build/config defect |
| Suspected race condition | Rerun with seed/checkpoint/interleaving plan | A later PASS does not resolve the race |
| Missing first-attempt evidence | Allowed, but mark INCONCLUSIVE evidence | Rerunning cannot restore prior state |

### 6.2. Do Not Change Everything at Once

A rerun that simultaneously changes JDK, database version, parallelism, and fixtures may PASS without revealing which variable changed the outcome. Every rerun should have a clear purpose and record all differences from the initial attempt.

## 7. Clean-Room Rerun vs Deterministic Replay

- **Clean-room rerun:** runs the same logic with fresh fixtures/resources under equivalent configuration; useful for detecting state leakage.
- **Controlled replay:** preserves seeds, fake clocks, inputs, event ordering, fault schedules, and snapshots to reproduce.
- **Stress rerun:** deliberately varies concurrency or schedulers/checkpoints to increase the odds of hitting a race.

Merely re-invoking a method that uses `UUID.randomUUID()`, `Instant.now()`, and a different Kafka topic is a rerun, **not deterministic replay**. You cannot replay every OS thread interleaving from logs alone without instrumentation/checkpoints.

### 7.1. Illustrative Context Metadata

~~~json
{
  "pipelineRunId": "ci-4831",
  "testId": "PaymentFlowIT#paymentShouldCommitBeforePublish",
  "attempt": 1,
  "randomSeed": 184293,
  "clockInstant": "2026-12-12T10:00:00Z",
  "fixtureVersion": "payment-v3",
  "gitCommit": "abc1234",
  "jdkVersion": "21",
  "springProfiles": ["integration"],
  "namespace": "it-ci-4831-shard03-a1",
  "parallelMode": "classes"
}
~~~

Values are examples. If fixture generation mixes seeded randomness with unseeded UUIDs, database defaults, or real wall-clock time, record those extra inputs; the seed alone is insufficient. Schema migrations, image digests, and test stub versions can also affect replay.

## 8. Recording the Original Failure in Structured Form

Instead of just a single line "FAIL", keep a structured record:

~~~json
{
  "schemaVersion": 1,
  "pipelineRunId": "ci-4831",
  "logicalTestId": "PaymentFlowIT#paymentShouldCommitBeforePublish",
  "attemptIndex": 1,
  "outcome": "FAIL",
  "failureKind": "ASSERTION_TIMEOUT",
  "exceptionType": "org.opentest4j.AssertionFailedError",
  "message": "Expected committed payment event was not found",
  "startedAt": "2026-12-12T10:00:00Z",
  "finishedAt": "2026-12-12T10:00:05Z",
  "elapsedMillis": 5010,
  "traceId": "trace-test-82",
  "artifactManifest": "attempt-01/manifest.json"
}
~~~

The `message` field should be sanitized. `failureKind` is a triage taxonomy category, not proof of root cause by itself. Record the full stack trace, causes and suppressed exceptions, and expected/actual diffs; if very large, store them in a separate file with restricted access.

### 8.1. Capturing Evidence at the Right Boundary

For "expected Kafka event but got none," include at minimum the event ID, topic/partition/key, consumer group assignment/offset, outbox row ID, publisher acknowledgement state, when the test started waiting, and the await condition. If the consumer has no partition assignment yet, a zero consumer count does not reflect whether the producer sent the record.

### 8.2. Manifest with Digests and Capture Status

~~~json
{
  "attemptIndex": 1,
  "captureStatus": "COMPLETE",
  "artifacts": [
    {"name":"stacktrace.txt","sha256":"<digest>","sizeBytes":12045},
    {"name":"app.log","sha256":"<digest>","sizeBytes":85321},
    {"name":"context.json","sha256":"<digest>","sizeBytes":1634}
  ]
}
~~~

Digests and sizes are illustrative. SHA-256 helps detect file tampering or truncation, but does not prove the logs are complete or genuine. If a container crashed before logs could be fetched, mark `PARTIAL`; never mark `COMPLETE`.

## 9. Capturing Evidence Before JUnit Teardown

If `@AfterEach` calls `deleteAll()`, `WireMock.resetAll()`, or stops containers, a failure callback running afterwards may find no live state left. You need a **capture-before-destructive-cleanup** boundary.

### 9.1. In-Test Skeleton

~~~java
@Test
void paymentShouldCommitBeforePublish() throws Throwable {
    TestAttemptContext attempt = newAttemptContext();
    try {
        exercisePaymentFlow(attempt);
        assertCommittedPaymentEvent(attempt);
    } catch (Throwable failure) {
        evidenceCollector.captureSafely(attempt, failure);
        throw failure; // Preserve the original failure
    } finally {
        resourceOwner.quiesceAndCleanup(attempt);
    }
}
~~~

This is a teaching skeleton; helpers must be implemented for your application. `captureSafely` must never throw an exception that replaces `failure`. If capture fails, attach it as a secondary error. Method-level try/catch misses failures occurring in `@BeforeEach`/`@AfterEach` or JVM crashes; the suite needs extensions/CI collectors covering those paths.

### 9.2. `TestWatcher` Is Not Always Enough

`TestWatcher.testFailed` is useful for recording outcomes, but you cannot assume it runs before every `@AfterEach` or Spring context cleanup. To capture live DB/journal state, use a callback positioned appropriately in the JUnit lifecycle or a coordinator that completes capture before cleanup. Verify callback ordering with a focused test using log markers.

### 9.3. `TestExecutionExceptionHandler` (Part of the Solution)

~~~java
final class EvidenceOnFailureExtension
        implements TestExecutionExceptionHandler {

    @Override
    public void handleTestExecutionException(
            ExtensionContext context,
            Throwable failure) throws Throwable {
        try {
            findCollector(context).capture(context, failure);
        } catch (Exception captureFailure) {
            failure.addSuppressed(captureFailure);
        }
        throw failure;
    }
}
~~~

`findCollector` is an assumed helper. This handler covers test method execution exceptions; it does not cover lifecycle errors, OOM/process kills, or engine errors. Pair it with lifecycle exception handlers, platform listeners, or CI wrappers to cover the remaining paths.

### 9.4. Do Not Mask Failures with Cleanup Errors

When an assertion fails and cleanup also fails, keep the assertion failure as primary and attach the cleanup failure as suppressed/secondary. If the assertion PASSES yet cleanup FAILS, CI must report the cleanup failure rather than turning green and leaving dangling resources.

## 10. CI Artifacts Must Be Published Before Rerunning

Recommended flow:

1. Run the initial attempt; always save raw stdout/stderr and JUnit XML/reports.
2. On FAIL, snapshot live evidence and write `attempt-01` under a dedicated directory/object key.
3. Publish or flush artifacts under a unique ID, verifying at least the manifest exists.
4. Stop writers and clean up resources belonging to the owner namespace.
5. If policy permits, selectively rerun failed invocations.
6. Write `attempt-02`/`attempt-03` independently; aggregate the final gate and link back to the first attempt.

### 10.1. Illustrative CI Pseudo-Workflow

~~~yaml
steps:
  - run: ./gradlew integrationTest
    continueOnFailureForCapture: true
  - capture:
      when: always
      name: first-attempt-evidence
      files:
        - build/test-results/integrationTest/
        - build/reports/tests/integrationTest/
        - build/first-failure/
  - run: ./scripts/controlled-rerun-and-gate.sh
~~~

This is a **workflow pseudocode** (not the YAML schema of a specific CI provider). The build scripts, tasks, and capture implementation must actually exist. Ensure the final gate step returns an exit code reflecting policy: `continueOnFailureForCapture` **must never** let CI report false success after a FAIL.

### 10.2. When the Runner Crashes Before Post-Steps

A JVM OOM, host crash, or killed CI container may prevent callbacks or upload steps from executing. For crash-investigatable suites, configure external log collectors, JVM dump handling, or durable log streaming; record `CAPTURE_INCOMPLETE` when first-attempt artifacts cannot be retrieved. Never claim "evidence was saved" without verifying the files exist.

### 10.3. One Artifact Path per Attempt/Shard

Do not let parallel forks upload to the same `results/latest.xml`. Include pipeline/shard/fork/testHash/attempt IDs. On artifact storage with overwrite/reject semantics, use unique keys and conditional creation; never overwrite during reruns.

## 11. Gradle: Selecting the Right Test and Understanding the Retry Plugin

For a project with a configured `integrationTest` task:

~~~bash
./gradlew integrationTest --tests 'com.acme.PaymentFlowIT.paymentShouldCommitBeforePublish'
~~~

`--tests` filters by test name (with nuances for parameterized/dynamic tests); it **does not** reproduce seeds, the same fork, schemas, or Kafka offsets. Save original invocation IDs/arguments and cross-check which invocations actually reran.

### 11.1. Retry Plugin vs Gradle Core

A Test Retry plugin may expose a DSL like this (illustrative for supported versions):

~~~kotlin
tasks.named<Test>("integrationTest") {
    retry {
        maxRetries.set(2)
        failOnPassedAfterRetry.set(true)
    }
}
~~~

The plugin must be declared and applied at a compatible version; the `retry` block is not a built-in property on every Gradle `Test` task. Verify config semantics, test framework support, failed invocation selection, and how the plugin reports each attempt. `failOnPassedAfterRetry` gates flaky events; even if an organization permits pass-after-retry, keep the first-failure signal and triage workflow.

### 11.2. Gradle Task Cache and Reruns

If a task reports `UP-TO-DATE` or `FROM-CACHE`, it is not a new test observation. You can pass `--rerun-tasks` to force Gradle to execute tasks per your Gradle version's semantics, though it does not guarantee fixtures were reset or JUnit invocations were isolated. Inspect process/task start logs and attempt metadata.

## 12. Maven Surefire/Failsafe: Reruns and Reporting

Some Maven Surefire/Failsafe versions/providers support `rerunFailingTestsCount`. Illustrative plugin configuration snippet:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <configuration>
    <rerunFailingTestsCount>2</rerunFailingTestsCount>
  </configuration>
</plugin>
~~~

Verify the plugin version, JUnit Platform provider, and project lifecycle. `2` is the number of extra reruns for this feature; do not misread it as 2 total attempts. Reports may record flaky failures/errors in formats varying by version and provider.

### 12.1. Preserve XML Before a New Invocation

Reports usually reside under `target/surefire-reports` or `target/failsafe-reports` (depending on plugin and config). A new Maven invocation can replace or wipe reports. Copy or upload first-attempt reports to an immutable attempt path **before** rerunning, and save raw logs.

### 12.2. Failsafe Lifecycle

When using Failsafe, the `integration-test` and `verify` phases serve different roles in the lifecycle. Reruns and gates must not ignore failures by running the wrong phase or passing test-skip flags. Verify that tests actually ran under the expected plugin and task.

### 12.3. `@RepeatedTest` Is Not Rerun-on-Failure

`@RepeatedTest(20)` executes 20 repetitions by test design, which differs from retrying **only failed invocations**. It is helpful for stressing races, provided each repetition gets its own attempt ID, fixture isolation, and first-failure capture—never treat "19 pass, 1 fail" as PASS.

## 13. JUnit Platform: Callbacks and Evidence Capture Scope

| Hook/Mechanism | Evidence | Limitations |
| --- | --- | --- |
| Assertion/exception | Expected/actual, stack trace | Does not automatically record DB/provider state |
| `TestExecutionExceptionHandler` | Exceptions during test method execution | Excludes setup/teardown |
| `AfterTestExecutionCallback` | Callback right after test body | Ordering across multiple extensions needs verification |
| `TestWatcher` | Test outcome notification | Can run after destructive cleanup |
| Platform listener | Test plan, unique IDs, outcomes | Must be wired to per-attempt resources |
| CI process wrapper | Exit code, stdout/stderr, process failure | Cannot capture in-memory state after crash |

On `@BeforeEach` failure, a method-body collector does not run. On `@AfterEach` failure, capture cleanup errors separately. No framework hook can guarantee capture if the JVM dies unexpectedly; external logs, heap dumps, and thread dumps need CI/runtime ownership.

## 14. Reruns in a Parallel Suite

A test that FAILS only in the full suite may suffer from shared static state, cached Spring Contexts, singleton mocks, Redis namespaces, consumer group IDs, or reset WireMock mappings. Rerunning the method alone may PASS simply because interactions with other tests are absent.

### 14.1. Metadata to Capture When Concurrency Is Present

- JUnit parallel mode, thread count, and test order if known.
- Gradle forks/process reuse, CI shard, and CPU/memory limits.
- Spring TestContext cache key, active profiles/properties.
- Kafka consumer group/assignment, Redis prefixes, PostgreSQL schema.
- Active scheduled jobs/async workers, thread-pool sizes.
- Random seed, Clock instant, network proxy/toxic settings.

### 14.2. Single Rerun vs Interference Rerun

A **single rerun** asks "does this test FAIL on its own in an isolated environment?". An **interference rerun** asks "does A FAIL when B runs concurrently because of which shared resource?". If the error happens only when A+B run concurrently, you cannot draw conclusions from running A alone.

### 14.3. Checkpoints Instead of Sleeps to Reproduce

~~~text
T1 fixture committed
T2 background worker starts
T3 payment DB transaction commits
T4 outbox row visible
T5 Kafka producer acknowledged
T6 consumer assigned and reads event
T7 assertion reads committed state
~~~

If you suspect a race between T3 and T7, use barriers/latches on local threads or test endpoints/IPC across processes; read the DB via an independent connection; release checkpoints in `finally`. Never use `Thread.sleep(500)` to guess ordering.

## 15. PostgreSQL: Reading Committed Evidence Instead of Same-Transaction State

When a test reports "payment was not written," distinguish:

1. `repository.save()` was called.
2. JPA called `flush()` to the database, yet the transaction has not committed.
3. The DB transaction committed and the result is visible to another connection.
4. A concurrent transaction updated or cleaned up the row.

### 15.1. Read-Only Snapshot Over an Independent Connection

~~~sql
SELECT payment_id, order_id, status, created_at, updated_at
FROM payments
WHERE order_id = :orderId;

SELECT event_id, aggregate_id, event_type, published_at
FROM outbox_events
WHERE aggregate_id = :orderId
ORDER BY created_at;
~~~

Use a fresh connection/transaction with appropriate isolation to read **committed state**. Inside a JUnit `@Transactional` test, the current persistence context can read the test's own uncommitted data; such reads do not prove workers or Kafka publishers saw the row.

### 15.2. Record Enough Detail Without Dumping the Whole DB

Save rows scoped by `testRunId`/`orderId`/event ID, version, and transaction status. Never dump entire customer or payment tables: doing so violates data scope and slows triage. When snapshotting SQL, parameterize IDs and sanitize JSON payloads.

### 15.3. Faults at COMMIT

If the connection drops while sending COMMIT, the client may not know whether the transaction committed or rolled back. First-failure evidence must include the operation key, SQLSTATE/root cause, connection failure phase, and committed DB state read over a new connection. Rerunning the same operation with a **stable idempotency key** can reconcile the state; creating a brand new order and PASSing does not prove the ambiguous commit was safe.

### 15.4. Spring Test-Managed Transactions

A `@Transactional` test method usually rolls back when finished per Spring TestContext; however, server threads, scheduled tasks, `@Async` workers, Kafka listeners, and HTTP server threads run in their own transactions. After a test failure, teardown must not assume JUnit rollback cleaned up background worker commits. Snapshot state before cleanup and delete scoped IDs afterwards.

## 16. Kafka: Separating Producer Ack, Broker Record, and Consumer Outcome

A "missing event" failure can occur at multiple boundaries:

~~~mermaid
flowchart LR
    S["Service commit"] --> O[("Outbox row")]
    O --> P["Publisher send"]
    P --> B[("Kafka topic")]
    B --> C["Consumer poll"]
    C --> D[("Consumer DB effect")]
~~~

### 16.1. Minimum Capture

- Expected `eventId` and aggregate ID.
- Outbox row existence/`published_at`, publisher exception/ack state.
- Topic name, partition, key, and offset if known.
- Consumer group ID, assignments, committed offsets.
- Message headers/correlation IDs and consumer processing logs.
- Consumer-side inbox/idempotency ledger, committed outcome.

Producer future success/ack means the broker acknowledged the record per producer settings; it does **not** prove the consumer committed the business effect. Never infer backwards from a zero consumer count that the broker lacks the record.

### 16.2. Do Not Blindly Reuse Consumer Groups Across Reruns

If a rerun reuses an old group ID, offsets may already have advanced past the event; the new consumer misses the record even though it sits on the topic. Conversely, a new group reading from earliest may consume events from a prior attempt. Use a unique group per attempt or explicitly reset state on an isolated topic, and record effective `auto.offset.reset`/seek policy.

### 16.3. Retry and DLT

An event may move to a retry topic or dead-letter topic. Rerunning without cleaning or scoping retry records can observe a late event from attempt 1 and produce a false PASS. Use distinct `testAttemptId`/`eventId` values, wait for quiescence, and assert only events belonging to the current attempt. Before cleanup, snapshot relevant retry/DLT metadata to protect evidence.

### 16.4. Testcontainers Startup Does Not Mean Consumer Ready

A "started" Kafka container only indicates the broker satisfied Testcontainers' readiness check. Consumer groups may not have joined or received partition assignments yet. Trigger publishes/tests after an appropriate readiness checkpoint rather than `Thread.sleep(1000)`. If a test fails before consumer readiness, save startup and assignment evidence.

## 17. HTTP and WireMock: Request Journal Before Reset

An HTTP dependency test can fail because:

- No request reached the stub (wrong base URL, proxy bypass, connect timeout).
- Request arrived, yet method/path/header/body differed from expectations.
- Stub did not match and returned a fallback response.
- Request arrived and provider-side effects ran, yet the response was delayed or dropped.
- Another test called `resetAll()` on a shared server.

### 17.1. Snapshot the Request Journal

Before teardown, capture:

~~~json
{
  "attemptId": "ci-4831/a01",
  "stubServerId": "wm-01",
  "requests": [
    {
      "method": "POST",
      "path": "/charges",
      "correlationId": "pay-op-82",
      "responseStatus": 503
    }
  ],
  "unmatchedRequestCount": 0
}
~~~

This example is redacted. With WireMock, use version-appropriate request journal APIs, retaining mappings and scenario states when needed. On a shared server, never call `resetAll()` before saving evidence, and never wipe mappings belonging to test B.

### 17.2. Observed Request Differs from Provider Effect

Stateless WireMock proves only that a request reached the test server and received a stubbed response; it does not prove a real provider committed a charge. When investigating ambiguous outcomes after HTTP timeouts, use a stateful test provider with a ledger/idempotency check and snapshot committed state before rerunning.

### 17.3. Toxiproxy

When a test intentionally injects network latency or packet drops, record the proxy endpoint, active toxics, injection timestamp, and phase. A rerun that PASSES after the proxy auto-reset is not comparable if the first attempt ran under different fault conditions.

## 18. Testcontainers: Preserving Logs, Identity, and Configuration

Testcontainers brings real dependencies, yet container startup/teardown lifecycles differ from mocks.

### 18.1. Useful Metadata

| Component | Metadata |
| --- | --- |
| PostgreSQL | Image tag/digest, mapped port, schema/migrations, connection failures |
| Kafka | Image/digest, bootstrap endpoints, topic/partition/consumer group |
| Redis | Image/digest, port, key prefix, memory/eviction settings |
| Application | Image/build SHA, active profile, JVM args, service ports |
| Toxiproxy | Proxy endpoint, toxic names/latency/rate settings |

Never log database passwords, auth tokens, or cloud secrets. Ports and endpoints may be internal; store them under your access policy.

### 18.2. Capture Docker Logs Before Stopping

If a container is stopped/removed in `@AfterAll` or test-managed teardown, fetching stdout/stderr afterwards is unreliable. Register a log consumer/collector or snapshot logs before stopping. When using shared static containers, scope evidence by `testAttemptId`/correlation rather than stopping the container for a single test method.

### 18.3. Dynamic Ports and the Spring Context Cache

On rerun, a new container receives a different mapped port. If the Spring TestContext cache reuses an `ApplicationContext` holding an old connection URL, the rerun may FAIL or PASS with unexpected state. Record sanitized effective `spring.datasource.url`/bootstrap servers and the lifecycle owner; do not assume `@DirtiesContext` suffices when resource lifecycles are misaligned.

### 18.4. Do Not Let Reruns Destroy the Prior Attempt's Failed Container Before Capture

If a container crashes, prioritize saving logs, crash status, and metadata before recreating it. If infrastructure auto-recovers and deletes containers immediately, use external log shipping or an artifact collector instead.

## 19. Distinguishing Product Regressions, Flaky Tests, and Infrastructure Failures

| Symptom | Could Be | Evidence Needed |
| --- | --- | --- |
| Same assertion fails on all attempts with same data | Product regression or wrong test expectation | Business invariant, expected contract |
| Fails 1/20 under high concurrency | Product race or test interference | Checkpoints, DB state, parallel metadata |
| Broker startup connection refused | Infra readiness, config, or low timeout | Container logs/readiness timeline |
| Test FAILS only after test B | Shared-state pollution | Namespace, context cache, B's cleanup |
| Fails when HTTP response lost after provider commit | Retry/idempotency bug | Provider ledger, stable operation key |
| Failure disappears on rerun | Non-deterministic symptom | First evidence, rerun differences |
| Runner OOM/killed | Resource/infra failure | OOM diagnostics, memory quota, dumps |
| Assertion waits on wrong consumer group | Test harness bug | Group assignment/offset config |

### 19.1. "Flaky" Describes the Outcome, Not the Root Cause

Saying `FLAKY` means the same logical test had varying outcomes under supposedly equivalent conditions. The root cause could be a production race, a test bug, resource leakage, or infrastructure. Only once evidence is established should you assign `ROOT_CAUSE_TEST`, `ROOT_CAUSE_PRODUCT`, or `ROOT_CAUSE_INFRA`.

### 19.2. "Infrastructure Failure" Also Needs Evidence

A timeout reaching PostgreSQL can result from slow container startup, resource exhaustion from application code, a connection-pool leak, or a retry storm. Never label a failure `INFRA` merely because "connection" appears in the exception.

### 19.3. When `INCONCLUSIVE` Applies

If the initial attempt lost its logs, data was cleaned up before snapshotting, and the rerun ran in a different environment, all you know is that the test failed and then passed; there is not enough data to classify the root cause. Record `INCONCLUSIVE_ROOT_CAUSE`, file an action item, and improve capture quality for future runs.

## 20. Aggregated Status: Avoid Ambiguous Green

A pipeline summary should reflect at least:

| Attempt Sequence | Initial Evidence | Diagnostic Classification | Suggested Release Gate |
| --- | --- | --- | --- |
| PASS | Metadata present | PASS | Pass |
| FAIL | Present | FAIL | Fail |
| FAIL → FAIL | Present | REPRODUCIBLE_FAILURE | Fail |
| FAIL → PASS | Present | FLAKY / PASS_AFTER_RERUN | Per policy, typically requires triage |
| FAIL → timeout/crash | Partial | FAIL_WITH_RERUN_ERROR | Fail |
| INFRA_FAIL → PASS | Infra evidence present | INFRA_RECOVERED, still incident | Per infra policy |
| FAIL → PASS, evidence lost | Incomplete | INCONCLUSIVE_EVIDENCE | Do not treat as clean |
| SKIPPED | Reason recorded | SKIPPED | Per policy |

### 20.1. Do Not Collapse Everything into a Boolean

Whether the rerun passed, what happened on the initial attempt, and confidence in the root cause are three distinct dimensions. A dashboard showing only a green checkmark discards vital information. Link directly to the first failure and rerun count.

### 20.2. Gate by Criticality

For payment, security, or transaction consistency tests, a first-attempt failure may need to block immediately even if a rerun passes. For an infrastructure smoke test with an identified transient cause, an organization may permit pass-after-rerun with a linked issue and bounds. This is a governance decision, not a built-in framework property.

## 21. Quarantine: Conditional Isolation Without Erasing Accountability

A test may be quarantined so the main pipeline is not blocked continuously while the team fixes the root cause. Quarantine never means abandoning the test:

- Record owner/issue, reason, and start timestamp.
- Run the test in a separate lane with artifact retention.
- Track failure rate, first failure, and last successful reproduction.
- Set a review/expiry date and exit criteria to return to the gate.
- Never bulk-quarantine tests just to turn a build artificially green.

### 21.1. Levels of Quarantine

You can move the test to a nightly/stress lane, mark it **time-bounded** non-blocking, or substitute a deterministic focused test in PRs while keeping the flaky reproduction lane running. Never delete test code or swallow exceptions unrecorded.

### 21.2. Who Owns It?

The owner may be the service team, test infrastructure team, or integration module owner. Classification must drive concrete action: fix the race, add a readiness checkpoint, isolate cleanup, scale CI resources with metrics, or improve evidence capture.

## 22. Using Rerun Statistics Properly

Observing 1 FAIL in 100 runs shows a 1% observed failure rate in that setup; it does **not** guarantee the true failure probability is 1% or that production is safe.

### 22.1. Higher Rerun Counts Raise Detection Odds

If each run has an approximately independent failure probability p, the probability of observing no failures across n runs is:

\[
P(\text{no failure})=(1-p)^n
\]

Independence usually **does not hold completely** when tests share caches, CI load, and container lifecycles. Use this formula only to understand why passing many times does not prove "not flaky."

### 22.2. Green Reruns Distort Quality Metrics If Initial Failures Are Dropped

Dashboards need separate metrics:

~~~text
first_attempt_failure_rate
pass_after_rerun_rate
reproducible_failure_rate
evidence_capture_success_rate
cleanup_failure_rate
median/p95 test duration per attempt
~~~

Never score a `FAIL→PASS` as 100% PASS and erase the failure count. Report by module, test ID, and dependency; avoid high-cardinality metric labels like per-attempt UUIDs.

### 22.3. Compare Results Only Under Equivalent Conditions

Failing under 16 parallel threads and PASSing serially is evidence of concurrency sensitivity, not two samples from identical conditions. Save environment fingerprints and group results by JDK, image, shard, seed, config, and parallelism.

## 23. Avoiding False Self-Healing from Fixtures and Teardown

### 23.1. Rerunning on Mutated Data

Attempt 1 creates an Order and fails before cleanup. Attempt 2 reuses the same order ID and finds status `PAID`, making the assertion PASS even though the transition logic never ran again; or a unique constraint triggers a different FAIL. Each attempt needs a unique namespace/fixture or verified rollback/recreation.

### 23.2. JUnit Transaction Rollback Does Not Clean Background Commits

A `@Transactional` test may roll back the test thread, yet Kafka listeners, HTTP servers, and async jobs commit on separate transactions. On failure, snapshot side effects, stop workers, and clean up only rows/events owned by that attempt. Never `TRUNCATE` shared tables.

### 23.3. Topics, Queues, and Redis Keys

Attempt 2 may read leftover events from attempt 1 or stale cache entries. Per-attempt namespaces, correlation IDs, and test-owned topics/consumer groups prevent false PASSes. If a shared topic must be used, filter event IDs by attempt and record offset windows; never reset shared offsets.

### 23.4. Testcontainers Reuse

Reusable containers retain state across runs; rerun PASS/FAIL results may come from stale DB/cache state. Record reuse configuration, data namespaces, and cleanup verification. Sometimes diagnostics demand a fresh container; other times you need to preserve the failed container before cleanup to snapshot state. Handle those two goals intentionally.

## 24. Preserving First Failures Across Multiple Forks and Shards

When CI splits 200 test classes across 8 workers, you may see:

~~~text
pipeline ci-4831
  shard-01: PASS
  shard-02: PaymentFlowIT FAIL attempt-01
  shard-03: InventoryFlowIT FAIL attempt-01
  shard-04: PASS
  ...
~~~

### 24.1. One Manifest per Worker

Each shard writes its own manifest with `pipelineRunId`, `shardId`, `forkId`, `testCaseId`, and `attemptIndex`. The collector aggregates in **append-only** fashion by unique keys; never write to a single shared writable `failure.json` across 8 processes.

### 24.2. Completion Order Is Not Attempt Order

Attempt 2 may finish uploading before a slow writer finishes uploading attempt 1. Key off `attemptIndex` and stable UUIDs/tokens—not upload timestamps—to pick the first failure. If attempt 1's record has not arrived yet, the summary must wait up to a bounded window or mark evidence missing rather than treating attempt 2 as "first."

### 24.3. Job Retries by the CI Platform

A CI platform may retry an **entire job** after an infrastructure outage and create a new job execution. If a job retry keeps the same pipeline ID under a new run attempt, record `ciJobAttempt`/execution ID; never mix two JUnit XML sets together. Each job attempt can contain its own method-level attempts.

### 24.4. Do Not Use Artifact Storage as an Implicit Resource Lock

If multiple writers emit files, use conditional creation, atomic renames, or compare-and-set registries. Unsynchronized open-write calls to the same path can corrupt artifacts even when test execution itself succeeded.

## 25. Managing Resources Before Reruns: Ownership and Evidence

A failure bundle may need DB rows or container logs preserved for a few minutes, whereas a rerun needs a clean environment. Solution:

1. **Snapshot minimal relevant state** into durable artifacts with proper access controls.
2. Close new write paths and wait for background workers to quiesce if needed.
3. Clean up only attempt-01 resources using run/attempt IDs.
4. Provision a fresh attempt-02 namespace, fixture, and external stub state.
5. Rerun under a bounded deadline and record new attempt metadata.

Do not conflate "keep the old container alive" with "run cleanly again": you can save container/image identities, logs, and DB snapshots and spin up a fresh container for the rerun, or intentionally clone snapshots.

### 25.1. File, Redis, Kafka, and Database Cleanup

| Resource | Pre-Cleanup Evidence | Scoped Cleanup |
| --- | --- | --- |
| PostgreSQL | Committed rows, outbox, SQLSTATE, tx log | Delete by attempt-owned IDs/schema |
| Redis | Keys/values/TTLs in namespace, lock tokens | Owner prefix/key compare-and-delete |
| Kafka | Topic/partition/offset/event ID/group state | Stop consumers, delete owned topic/group |
| RabbitMQ | Queue depth/unacked/correlation IDs | Stop consumers, delete owned queue |
| WireMock | Request journal, unmatched requests, mappings | Reset only test-owned server/mappings |
| Object storage | Key/version/upload ID/metadata | Delete owned keys/versions/multiparts |
| Filesystem | Logs/fixtures/temp paths | Close streams, delete exact owned directory |
| Containers | Logs, exit code, image, mapped ports | Stop only containers owned by the controller |

### 25.2. Evidence Retention Is Not a Resource Leak

Keeping raw PII-containing DBs or containers alive indefinitely for debugging is improper. Retain **sanitized artifacts under a retention policy** and tear down runtime resources after snapshotting. If an environment must be frozen for debugging, assign an owner, TTL, access control, cost tracking, and approval policy.

### 25.3. Cleanup Failures Are Evidence Too

If attempt-01 FAILS on an assertion and cleanup afterwards hits `Permission denied` in Redis, record both—never turn a subsequent cleanup error into the cause of the assertion failure. Attempt-02 needs a separate namespace so attempt 1's failed cleanup cannot break the rerun.

## 26. Fault Injection and Plans for Reproducing Non-Determinism

To turn an intermittent symptom into a reproducible test, inject faults at boundaries:

~~~text
checkpoint A: request accepted by server
checkpoint B: DB transaction committed
checkpoint C: outbox publisher picked event
checkpoint D: Kafka broker acknowledged
checkpoint E: consumer applied DB effect
checkpoint F: test performed assertion
~~~

### 26.1. Pausing at the Right Point

If you suspect an event is published before commit, place a checkpoint after outbox insert and before DB commit; let the publisher run and assert it **cannot** see the uncommitted outbox row. Then release the commit and observe the event. To test after-commit callbacks, the checkpoint must sit after the real transaction commit, not merely after `saveAndFlush()`.

### 26.2. Reproducing Network Ambiguity

A stateful HTTP test provider can:

1. Receive POST charge with operation key K.
2. Commit the charge in the provider ledger.
3. Signal checkpoint `charge-committed`.
4. Have the test drop or delay the response via a proxy.
5. Have the client time out and optionally retry with the same K.
6. Assert a single provider effect; save request/ledger evidence from the first failure.

A WireMock stub returning 503 **is not equivalent** to losing a response after provider commit.

### 26.3. Do Not Add Test-Only Behavior That Alters Business Logic

Checkpoints/barriers are seams for scheduling control; never put test-only logic that changes production decisions. Use safely configured instrumentation/callbacks or an isolated test server process; the test must reflect identical transaction and protocol semantics.

## 27. Practical Investigation Exercise: Test FAILS Only in Full Suite

Suppose `OrderWorkflowIT` PASSES alone yet FAILS 5% of the time in CI.

**Steps:**

1. Capture first-attempt JUnit unique ID, stack trace, random seed, shard/fork, and active profiles.
2. Snapshot `testRunId` across DB/Redis/Kafka, Spring context cache key, and the list of active jobs.
3. Correlate the failure timestamp with other tests running in the same JVM/container.
4. Build a pairwise rerun with `OrderWorkflowIT` and the suspected `PurgeJobIT`.
5. Use a barrier so Purge Job runs between fixture commit and assertion.
6. Inspect whether Purge Job's cleanup query filters properly by test namespace.
7. Fix isolation by owner; rerun pairwise stress with fixed seed/fork settings.
8. Verify the first-failure bundle remains preserved and close the linked issue after fixing.

**Acceptance criteria:** reproduce the race under explicit conditions and fix the root cause rather than merely raising the Awaitility timeout.

## 28. Writing a Triage Report Useful to Maintainers

A concise report should answer:

~~~text
Test: PaymentFlowIT#paymentShouldCommitBeforePublish
Build: ci-4831 / git abc1234 / shard03
Initial: FAIL at 10:00:05Z, assertion timeout 5 s
Rerun: PASS, attempt02, isolated schema/topic
Classification: FLAKY (root cause under investigation)
Evidence: attempt01 bundle immutable; manifest sha256...
Observations:
  outbox row committed = YES
  Kafka producer ack = YES
  consumer partition assignment = NOT YET
  last consumer poll timestamp = 10:00:07Z
Hypothesis: consumer readiness race
Next check: readiness checkpoint before request
Owner: integration-test team / issue ID
~~~

Values are illustrative. Observing "consumer unassigned before test deadline expired" suggests a readiness race without ruling out other causes yet. Triage should separate **observations** from **hypotheses** and **verified fixes**.

### 28.1. Do Not Blame by Log Keywords

"Connection reset" can be an infrastructure fault, a server-side restart, or the application closing a connection. "Timeout" can be an undispatched request, a pool queue, Kafka assignment, a DB lock, or a code deadlock. Focus on evidence at the boundary.

### 28.2. Failure Fingerprints

Group failures by normalized exception type, assertion location, root cause chain, and dependency category. Avoid grouping by raw messages containing UUIDs or timestamps; the same defect can spawn thousands of distinct fingerprints.

### 28.3. Grouping Must Not Sever Per-Case Links

A "Kafka Timeout" group may contain multiple root causes. Every occurrence still needs its own first-attempt artifact, config, and correlation ID for individual inspection.

## 29. Observability and Maintenance Metrics

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| First-attempt failure rate | Frequency of initial test FAILS | Never let rerun PASS hide it |
| Pass-after-rerun rate | Signal of non-determinism | Not "% of harmless bugs" |
| Evidence capture success | Ability to investigate FAILS | A green upload step is insufficient |
| Reproduction rate | Reproducibility under equivalent conditions | Different environments skew samples |
| Mean time to triage | Diagnostic efficiency | Never trade away evidence capture |
| Cleanup failure rate | Resource isolation quality | Reruns can create orphans |
| Quarantine age | Test quality debt | Permanent quarantine erodes coverage |
| Test elapsed p95 | CI duration stability | Never raise timeouts blindly |

### 29.1. SLOs for the Harness Itself

You can target that every FAIL includes summary + stack trace + context, critical tests capture logs and dependency snapshots, cleanup finishes within a bounded deadline, and reruns stay within a budget. If capture rate drops, treat it as a test infrastructure bug to fix.

### 29.2. Avoid High-Cardinality Labels

A metric `test_failure_total{test_class,dependency,failure_kind}` is reasonable. Never put every UUID, order ID, or trace ID into metric labels; keep per-occurrence detail in logs, traces, and artifacts.

## 30. Access Control, Sensitive Data, and Retention

A first-failure bundle may contain database records, request headers, application logs, thread dumps, and endpoint addresses. Therefore:

- Minimize to test scope.
- Redact secrets and PII before uploading.
- Restrict IAM/access on CI artifacts/object storage.
- Set retention periods per data classification and compliance rules.
- Never publish internal test artifacts publicly just to debug a test.
- Audit access if sensitive data is present.
- Enforce deletion policies for expired artifacts and orphaned debug environments.

### 30.1. "Keep Forever" Is Not Good Preservation

Once a first failure is fingerprinted/hashed and its artifacts sit under retention long enough for triage, you do not need to keep every container or DB clone forever. Choose the minimum evidence sufficient for reproduction; what matters is **not overwriting it on later runs**, not keeping it indefinitely.

### 30.2. Never Write Passwords into Context Dumps

Record sanitized effective properties: profiles, feature flags, dependency host aliases, timeouts, retry counts, and image tags. Never dump the raw Spring Environment if it holds credentials/secrets; use allowlisted fields.

## 31. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| "Green rerun = PASS, discard red logs" | Loses regression/race signal | Retain first FAIL, classify FLAKY |
| Retry entire suite indefinitely | Masks bugs and burns CI | Bounded attempts + elapsed budget |
| Use `Thread.sleep` to "reduce flakiness" | Inflates CI time, does not fix races | Deterministic checkpoints/readiness |
| Rerun against the same unclean DB | False PASS/FAIL from stale state | Scoped cleanup + fresh namespace |
| Clean up before capturing evidence | Loses outbox/HTTP journals | Capture-first lifecycle |
| `WireMock.resetAll()` on shared server | Breaks other tests' mappings | Per-test stubs or namespaces |
| Delete shared Kafka topic/group | Breaks parallel tests | Owned topics/groups or event filtering |
| Stop shared container from `@AfterEach` | Whole suite fails | Container owner manages lifecycle |
| Inspect only final summary report | Hides intermediate FAILS | Per-attempt reports |
| Write artifacts to same path per attempt | Overwrites/corruption | Unique immutable attempt paths |
| Log raw secrets to debug | Security breach | Redaction/allowlists |
| Quarantine without owner/expiry | Test loses effectiveness permanently | Issue, deadline, dedicated lane |
| Raise timeouts indiscriminately | Hides performance regressions | Inspect boundaries/queues/locks |
| Call a different-env rerun a "replay" | Root cause obscured | Manifest environment deltas |

## 32. Rerun and First-Failure Preservation Test Matrix

| Code | Given | When | Then / Evidence |
| --- | --- | --- | --- |
| `ATT01` | Initial PASS | CI collects results | No rerun, PASS |
| `ATT02` | Initial FAIL | Rerun PASS | First FAIL preserved, classified FLAKY |
| `ATT03` | FAIL twice | Budget exhausted | REPRODUCIBLE_FAILURE |
| `ATT04` | maxReruns=2 | Third attempt still FAILS | No fourth attempt |
| `ATT05` | Rerun elapsed deadline exceeded | Attempt scheduler | Stops and reports budget |
| `ATT06` | Initial FAIL with capture error | Rerun PASS | Evidence incomplete flag retained |
| `ATT07` | Initial ABORTED | Result aggregation | Not silently PASS |
| `ATT08` | Parameterized test case 2 fails | Rerun selected | Case identity preserved |
| `ART01` | Two attempts same test | Upload artifacts | Immutable attempt-01 path |
| `ART02` | Two shards finish out of order | Aggregate | First by attempt index, not upload time |
| `ART03` | Disk upload fails | Capture | First exception retained, capture failure recorded |
| `ART04` | JVM crash | External collector | Partial logs/exit code accessible |
| `ART05` | Artifact has secret header | Redact/upload | Sensitive value absent |
| `ART06` | Digest mismatch | Verify | Corruption/overwrite detected |
| `JUNIT01` | Test body throws | Extension capture | Original throwable rethrown |
| `JUNIT02` | `@BeforeEach` fails | CI collects | Setup failure captured |
| `JUNIT03` | `@AfterEach` fails | CI gate | Cleanup failure not ignored |
| `JUNIT04` | Watcher after cleanup | Snapshot test | Need earlier capture hook |
| `GRADLE01` | TestRetry enabled | First fails, second passes | Report initial failure |
| `GRADLE02` | Cached test task | Rerun requested | Actual invocation verified |
| `MAVEN01` | Failsafe rerun count 2 | Initial fails | At most 2 extra reruns |
| `MAVEN02` | Reports overwritten by next invocation | Pre-upload | First XML saved |
| `DB01` | JPA save but uncommitted | Snapshot | Committed read distinguishes state |
| `DB02` | Background worker commits | Test rollback | Evidence still contains worker commit |
| `DB03` | Commit connection lost | Reconcile | Operation ID resolves unknown outcome |
| `DB04` | Cleanup uses scoped rows | Rerun | Other attempt rows unaffected |
| `KAFKA01` | Broker record exists | Consumer not assigned | Failure evidence distinguishes cause |
| `KAFKA02` | Producer ack yes | Consumer effect missing | Separate boundaries recorded |
| `KAFKA03` | Attempt 1 retry-topic event arrives late | Attempt 2 | Event ID prevents false PASS |
| `KAFKA04` | Consumer group offset old | Rerun | Effective seek/group state captured |
| `HTTP01` | WireMock unmatched request | Fail | Request journal saved before reset |
| `HTTP02` | Same idempotency key retry | Provider effect | One effect, request count separate |
| `HTTP03` | Response lost after provider commit | Rerun | Ledger snapshot and reconciliation |
| `TC01` | Container crash before test | Rerun | Startup/exit logs saved |
| `TC02` | New container port | Cached Spring context | No stale port reuse |
| `TC03` | Static container shared | Test method cleanup | Container not stopped |
| `PAR01` | Test A alone PASS | Test A+B parallel | Interference hypothesis checked |
| `PAR02` | Fixed seed and clock | Controlled replay | Same inputs documented |
| `PAR03` | Different parallelism | Rerun PASS | Not reported as same-condition replay |
| `PAR04` | Two forks write artifacts | Capture | Unique paths, no overwrite |
| `CI01` | Quarantined test | Nightly lane | Still runs, owner/expiry tracked |
| `CI02` | Failure rate calculated | Rerun PASS | First failure counted |
| `CI03` | Cleanup fails after PASS | Gate | FAIL cleanup, no silent success |
| `CI04` | Process killed | Test resources orphan | Owner manifest/janitor handles |
| `CI05` | Initial failure on critical payment test | Rerun PASS | Critical gate policy applied |

### 32.1. Choosing Appropriate Test Cost

- **Fast unit/policy tests:** attempt counts, stop conditions, status classification, artifact naming.
- **JUnit extension tests:** exception preservation, lifecycle ordering, cleanup errors.
- **Spring/Testcontainers IT:** DB commit reads, Kafka readiness, request journals.
- **Concurrent/stress lane:** paired tests, race reproduction, repeatability across forks.
- **CI job-level smoke:** artifact upload, runner crash, failing gate, orphan janitor.

Do not run every stress scenario on every pull request if budget does not allow it, yet critical-path tests must have an appropriate evidence strategy.

## 33. Practice Labs: From an Intermittent FAIL to Reproducible Evidence

### Lab A — Immutable First Failure Storage

**Goal:** after two reruns, the first attempt remains retrievable.

1. Write a JUnit test that intentionally fails initially and then PASSES against a fake dependency on attempt 2.
2. Assign each execution its own `attemptId` and path.
3. On FAIL, save exception type, stack trace, expected/actual, UTC timestamp, and context.
4. Run at most 2 reruns per policy.
5. Assert attempt-01 artifacts still exist with unchanged hashes.
6. Assert the summary reports `FAIL → PASS` as `FLAKY`, not `PASS_FIRST_TRY`.

**Acceptance:** no attempt 1 file is overwritten by subsequent attempts.

### Lab B — Verifying JUnit Callback Order Before Teardown

**Goal:** pinpoint exactly when the evidence collector can still see live resources.

- Create a test server with a request journal and a DB fixture.
- Record an event timeline for `@BeforeEach`, test body, exception handler, `@AfterTestExecution`, `@AfterEach`, and `TestWatcher`.
- Fail the test mid-body and capture journal/DB state via the collector.
- Only after snapshotting completes, reset/stop the stub and clean up fixtures.
- Trigger separate setup failures and teardown failures to check collector limitations.
- Assert the original error is not replaced by capture/cleanup exceptions.

**Acceptance:** callback ordering is measured by test, not guessed from annotations.

### Lab C — PostgreSQL and Transaction Commit

**Goal:** distinguish flush from commit on first failure.

1. Start a PostgreSQL Testcontainer and apply migrations.
2. Seed an order with `testAttemptId`.
3. Service updates the order and inserts an outbox row inside a Spring transaction.
4. Inject failures before and after commit in two separate scenarios.
5. When assertions fail, snapshot using an independent committed read.
6. Clean up owner-scoped rows without using `TRUNCATE`.
7. Rerun in a new schema/namespace; compare DB snapshots across attempts.

**Acceptance:** evidence accurately states whether commit happened, rather than relying on `saveAndFlush()`.

### Lab D — Delayed Kafka Event or Unready Consumer

**Goal:** avoid blaming the producer when the issue is consumer assignment.

- Use a Kafka Testcontainer with dedicated topic/group per attempt.
- Simulate delayed consumer assignment so the first attempt times out on assertion.
- Before teardown, capture outbox, producer ack, topic/partition/offset, consumer assignment, and last poll.
- Rerun with a readiness barrier/controlled group setup and assert PASS when the flow is sound.
- Keep attempt-01 evidence intact and record the root-cause hypothesis.
- Send a late attempt-01 event to verify attempt-02 does not falsely accept it.

**Acceptance:** event ownership is proven via correlation IDs and offsets.

### Lab E — HTTP Failure and WireMock Journal

**Goal:** preserve request evidence before `resetAll()`.

1. Use WireMock on a dynamic port, stubbing a request requiring an `Idempotency-Key` header.
2. Intentionally send the wrong header so the test FAILS.
3. Snapshot unmatched requests and mappings for that attempt.
4. Teardown resets only that test server.
5. Rerun with the correct header and assert PASS.
6. Verify the first-failure journal still records the header mismatch (with secret values redacted).

**Acceptance:** a passing rerun does not erase the original reason for failure.

### Lab F — Two Tests Interfering in Parallel

**Goal:** locate shared-state interference.

- Test A creates an order in namespace A; test B is a scheduled purge job.
- Use latches/checkpoints so B runs after A commits and before A asserts.
- Deterministically reproduce A's failure.
- Check whether B's cleanup query lacks proper tenant/namespace predicates.
- Fix cleanup by run owner and run A+B in parallel.
- Assert B does not delete A's order and pre-fix failure artifacts remain available for review.

**Acceptance:** fix the shared-state root cause rather than merely running A alone.

### Lab G — CI Quality Gate on FAIL→PASS

**Goal:** report flaky events accurately.

1. Write a fake test with outcome FAIL on attempt 1 and PASS on attempt 2.
2. CI saves attempt-01 reports before rerunning.
3. Enforce policy: critical tests fail the gate on pass-after-rerun; noncritical ones require an issue/owner.
4. Aggregate summary showing initial outcome, final attempt outcome, and diagnostic classification.
5. Prove the job exit code reflects the gate rather than being masked by `continue-on-error`.
6. Simulate disabling the artifact uploader and verify `CAPTURE_INCOMPLETE` is reported.

**Acceptance:** no lost original failures, no false green builds.

### Lab H — Reproducing a Race with Same Seed and Controlled Schedule

**Goal:** turn a non-deterministic symptom into a reproducible bug.

- Record random seed and business clock.
- Run two workers sharing PostgreSQL/Kafka.
- Use barriers to coordinate contention between payment update and expiry/publish.
- Stress-test 50 repetitions in a fresh namespace each time.
- Preserve artifacts of the **first FAIL**, not just logs from the last repetition.
- Add a deterministic checkpoint test as a regression guard after fixing.

**Acceptance:** the test proves the invariant at the race boundary rather than merely "lowering failure odds."

### Self-Check Questions

1. Why must FAIL→PASS still be recorded as flaky/non-deterministic?
2. How does a service's HTTP retry differ from rerunning a JUnit test?
3. How many total attempts does `maxRetries=2` typically produce if the initial attempt FAILS?
4. Why is a total rerun deadline needed alongside an attempt count?
5. How is "first failure" identified across multiple CI shards?
6. Why is the method name alone insufficient to distinguish all parameterized invocations?
7. What information can a first-failure stack trace lose after teardown?
8. Does `TestWatcher` always run before `@AfterEach`?
9. What must an exception handler do after saving evidence?
10. If evidence upload fails, what should the final report record?
11. How do a clean-room rerun and a same-seed replay differ?
12. Why does the same seed still fail to reproduce exact thread scheduling?
13. Does Gradle's `--tests` guarantee fresh container/DB state?
14. Does a Gradle `FROM-CACHE` task provide a new observation of flakiness?
15. What does a PASS on rerun mean when the first failure already recorded a producer ack?
16. Why can an old Kafka consumer group cause a false FAIL or PASS on rerun?
17. Why is reading from the same-transaction JPA persistence context insufficient to prove commit?
18. Does a "started" Testcontainers container guarantee the Kafka consumer is assigned?
19. What owner and expiry does quarantine require?
20. When is a timeout an infrastructure error vs a product defect?
21. Why track first-attempt failure rate instead of only final pass rate?
22. How do you prevent uploading secrets in a failure bundle?
23. Should resources be cleaned up before or after evidence capture, and why?
24. How do you verify a passing rerun was not caused by leftover events from attempt 1?

## 34. Checklist Before Allowing Reruns in CI

### 34.1. Rerun Policy

- [ ] Distinguish test reruns from application retries and assertion polling.
- [ ] Define initial attempt, max reruns, total attempts, and total elapsed budget.
- [ ] Rerun only the failed test invocation, or document explicitly when rerunning a class/job.
- [ ] Never rerun indefinitely to hunt for a PASS.
- [ ] Have clear policies for deterministic failures, infrastructure outages, and crashes.
- [ ] Classify PASS-after-FAIL separately without erasing first-failure counts.
- [ ] Critical test gates have explicit pass-after-rerun rules.

### 34.2. First-Failure Evidence

- [ ] Record pipeline ID, test ID, invocation ID, shard/fork, and attempt index.
- [ ] Save raw exception, stack trace, and cause chain before rerunning.
- [ ] Record UTC timestamp, random seed, Clock, timezone, flags, build SHA, and image versions as needed.
- [ ] Capture logs, request journals, DB, and event state **before destructive cleanup**.
- [ ] Every attempt-1 artifact uses a unique immutable path.
- [ ] Include manifest, capture status, and checksums where needed.
- [ ] Capture errors never swallow assertion failures.
- [ ] Runner crashes have external logs or report PARTIAL/CAPTURE_INCOMPLETE.
- [ ] No passwords, tokens, PII, or raw payment payloads in artifacts.

### 34.3. Boundary Evidence

- [ ] Database snapshots read committed rows over an independent connection/transaction.
- [ ] Distinguish save, flush, commit, and unknown COMMIT outcomes.
- [ ] Kafka evidence separates outbox, producer acknowledgement, broker record, and consumer effect.
- [ ] Consumer group assignment, offset, and seek policy are recorded when relevant.
- [ ] WireMock unmatched requests and scenario state are saved before reset.
- [ ] Testcontainers logs and exit codes are saved before stop/remove.
- [ ] Timeout/network fault proxy settings and fault phase are recorded when injected.
- [ ] All evidence carries correlation IDs to filter by attempt instead of global counts.

### 34.4. Isolation and Teardown

- [ ] Each attempt gets its own namespace/fixture/resources or verified clean reset.
- [ ] Never wipe shared DB tables, Redis DBs, Kafka topics/groups, or Docker containers.
- [ ] Stop producers/consumers/schedules before cleanup and wait for in-flight work.
- [ ] Cleanup failures are preserved and never mask the first failure.
- [ ] Never reuse stale Spring contexts/mapped ports unchecked.
- [ ] Attempt-1 artifacts remain accessible after attempts 2/3 and cleanup.
- [ ] If external resources must stay up temporarily for debugging, assign owner, TTL, and retention.

### 34.5. CI and Maintenance

- [ ] JUnit lifecycle/callback ordering is verified by focused tests.
- [ ] Gradle/Maven retry plugin versions/configs are verified and report all attempts.
- [ ] Test tasks actually execute rather than returning cached/up-to-date results.
- [ ] Job-level retries and method-level attempts are not conflated.
- [ ] Parallel artifacts never overwrite each other.
- [ ] Quarantine records have an issue, owner, review deadline, and dedicated execution.
- [ ] Dashboards track first-failure rate, pass-after-rerun, and evidence capture rate.
- [ ] Triage separates observations, hypotheses, and verified root causes.
- [ ] Final CI exit status enforces policy rather than an ambiguous PASS.

## 35. Summary

**Controlled reruns and preserving first-failure evidence** are two practices that must be designed together. Bounded reruns assess reproducibility; first-failure artifacts reveal root causes. If a rerun wipes out logs, DB state, Kafka offsets, request journals, or original exceptions, the team trades away its most valuable evidence for a pass that may be sheer chance.

Establish **logical test ID + attempt ID**, immutable attempt-01 paths, preserve exceptions/causes/context, and capture dependency state **before teardown**. Then clean up resources by owner, provision an isolated environment, rerun within count/time budgets, and aggregate meaningful outcomes: PASS, FAIL, REPRODUCIBLE_FAILURE, FLAKY, INFRA_RECOVERED, or INCONCLUSIVE. Clean-room reruns, same-seed replays, and stress-concurrency reruns answer different questions; record actual conditions to draw sound conclusions.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, use **JUnit Platform, Spring TestContext, Gradle/Maven test reporting, Testcontainers, PostgreSQL, Kafka, WireMock, and fixtures with correlation IDs** to preserve evidence across API, service, DB, messaging, and third-party boundaries. Whenever a test flips from red to green, the first question is not "can we merge yet?", but: **what did the first run prove, is its evidence intact, what differed in the rerun, did the outcome reproduce, and can we turn this symptom into a deterministic regression test?**
