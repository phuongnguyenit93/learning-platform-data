# Distinguishing Infrastructure Failures from Test Failures in Pipeline Status

> **Chapter:** CI and Reporting  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep CI suites stable.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **infrastructure failures**, **test harness failures**, **product failures**, **data/fixture failures**, **dependency contract failures**, and **execution-environment resource failures** in an integration test pipeline.
2. Pinpoint which lifecycle phase failed: checkout/build, runtime provisioning, container startup, readiness, migrations, Spring context, test execution, teardown, or report publishing.
3. Use sourced, timestamped evidence: exit codes, exception chains, container logs/health, DB readiness, Spring context diagnostics, JUnit XML, HTTP statuses, SQLSTATE, Kafka state, and CI runner metrics.
4. Avoid labeling generic timeouts "infra" or "product bugs" before identifying which boundary timed out.
5. Design preflight/readiness checks with deadlines and specific messages for Docker, PostgreSQL, Kafka, Redis, HTTP providers, and Testcontainers.
6. Separate failed test assertions from unexecuted tests caused by provisioning, compilation, discovery, process crashes, or report collection.
7. Apply controlled retries to investigate transience without turning retries into a cover for deterministic bugs or false green pipelines.
8. Capture artifacts at the right moment: JUnit XML, test stdout/stderr, container logs, migration logs, request IDs, thread dumps, and useful resource metrics.
9. Author CI reports separating test results, environment status, evidence status, and triage confidence—stating clearly what was checked, unchecked, and inconclusive.
10. Structure tiered pipelines so integration tests stay stable, diagnosable, and within resource budgets.

## 1. Why is "red pipeline" not a diagnosis?

An integration test pipeline involves many moving parts:

```text
CI scheduler / runner
  -> checkout source
  -> install JDK / build tools
  -> compile / test discovery
  -> Docker daemon / Testcontainers
  -> PostgreSQL, Kafka, Redis containers
  -> wait for readiness
  -> apply Flyway/Liquibase migrations
  -> start Spring ApplicationContext
  -> execute JUnit tests
  -> stop workers / containers
  -> collect JUnit XML and logs
  -> publish report
```

A red pipeline tells you only that **a step or aggregate condition failed**. It does not identify whether the culprit lies in application code, test code, dependencies, Docker, the CI runner, or the report publisher.

For instance, the exact same final line:

```text
Execution failed for task ':integrationTest'.
There were failing tests.
```

can occur because:

- An assertion expected `201 Created` yet got `500` due to an error-mapping bug.
- The PostgreSQL container failed to start because the Docker daemon was down.
- The image registry returned `429 Too Many Requests` while pulling.
- The Spring context failed to build a `DataSource` due to an invalid URL.
- A migration referenced a nonexistent column.
- A test fixture remained uncommitted, leaving it invisible to the HTTP server.
- A Kafka consumer group had not been assigned partitions before the event published.
- The JVM was OOM-killed before JUnit flushed XML.
- Tests passed yet CI could not find the report file, failing the publish step.

Each cause demands a different fix. **Never classify root causes from the task name or the last log line alone.**

## 2. Taxonomy: six common root-cause groups

### 2.1. Infrastructure failure

Underlying resources were unavailable or unable to provide configured services:

- CI runner lost connectivity, ran out of disk/memory, or was terminated.
- Docker daemon stopped or was unreachable.
- Registry failed image pulls due to outage, quotas, DNS, or authentication.
- Port allocation failed.
- Network/DNS between runner and container broke.
- PostgreSQL/Kafka/Redis container failed to start or was OOM-killed.
- Shared service restarted or underwent maintenance.

Typical signs: **failure hits before any business assertion runs**, unrelated tests fail simultaneously on the same dependency, or logs/health/runner metrics confirm the service never existed.

Not every `Connection refused` is infrastructure: the app might misconfigure ports, the container might still be unready from migrations/setup, or the test might hold a stale endpoint.

### 2.2. Test harness failure (test infrastructure/code)

Test code or resource orchestration created the failure:

- `@DynamicPropertySource` pointed to a stale endpoint.
- Testcontainers container lifecycle clashed with Spring context caching.
- A gate/latch waited for two arrivals while the server thread pool had only one thread.
- An executor was never shut down or a `Future` never awaited.
- Cleanup ran while background workers were still writing.
- Parallel JUnit tests shared a static mutable fixture.
- WireMock `resetAll()` wiped another test's stubs.
- Kafka consumer subscribed/assigned at the wrong point in time.
- Awaitility ignored too many exceptions, leaving only a vague timeout.
- The test read uncommitted data or queried inside the wrong transaction.

Signs: failures depend on test order or parallelism, pass in isolation yet fail in the suite, or stack traces implicate test helpers/lifecycles.

### 2.3. Product/application failure

The application violated its defined contract or invariant:

- API returned the wrong status, body, or headers.
- Service omitted a transaction or rolled back improperly.
- Database constraints were missing or mapped incorrectly.
- Outbox rows were not written atomically with business transactions.
- Consumer processed duplicate events and created double effects.
- Authorization allowed cross-tenant reads/writes.
- Retries duplicated external side effects.
- Application failed to recover per contract after dependency restarts.

Signs: dependencies were ready, the test reached the business operation, concrete actual responses/states contradicted expected oracles, and the failure reproduces in comparable environments.

### 2.4. Fixture/test-data failure

Inputs or test state violated scenario preconditions:

- Fixed UUIDs/usernames collided across test methods or CI shards.
- Courses/orders were missing or capacity was depleted by a prior run.
- Fixtures used timestamps expired against wall-clock time.
- Wrong tenant IDs, permissions, or test accounts.
- Migration seed data diverged from expectations.
- Cleanup deleted another test's fixtures.
- Shared external sandbox accounts/quotas were consumed by another test.

Signs: tests depend on leftover data, fail only after specific prior tests, or actual state mismatches fixture setup. Bad fixtures can fall under test harness errors, though tagging the subtype helps locate owners.

### 2.5. Dependency/contract integration failure

The dependency responded incompatibly with app or test assumptions:

- Provider API altered schemas, fields, or statuses.
- Kafka topic, ACL, or schema registry configs differed.
- Database engine, version, or extension incompatibilities.
- WireMock stubs drifted from real responses.
- OAuth/token endpoints changed policy.
- Providers returned 429/503 under quotas/rate limits.
- Tests mocked behavior diverging from published contracts.

This may stem from provider contract drift, environment misconfiguration, or application adapter bugs. Preserve redacted raw evidence, versions/schemas, and endpoints rather than blaming third parties automatically.

### 2.6. Resource pressure/performance failure

The test harness or application exceeded CPU, memory, thread, connection, disk, or queue budgets:

- JVM heap or native memory exhausted.
- Docker containers OOM-killed.
- Hikari pool pending/acquisition timeouts.
- Rising PostgreSQL `max_connections` hits or lock waits.
- Growing Kafka lag as consumers fall behind.
- CI runner noisy neighbors or CPU throttling.
- Excessive concurrent JUnit workers or Gradle forks.

Depending on scope, this points to **infrastructure**, **test config**, or **product capacity**. If an integration suite spins up 40 containers at once, trimming suite parallelism is proper; if the product breaches workload SLAs on controlled environments, investigate product capacity.

## 3. Distinguishing by pipeline lifecycle

| Phase | Failure sign | Investigate first | Priority evidence |
| --- | --- | --- | --- |
| Checkout | Unable to fetch source/submodules | CI/network/permissions | Git exit code, remote status |
| Toolchain | Incompatible JDK/Gradle | Build environment/config | `java -version`, wrapper, build log |
| Compile | Java/Kotlin compile errors | Source/build configuration | Compiler diagnostics |
| Test discovery | No tests/engines found | Build/test configuration | JUnit platform, test filters |
| Docker preflight | Unable to connect to daemon | Infrastructure | `docker info`, socket/daemon logs |
| Image pull | Registry timeout/429/unauthorized | Registry/network/auth | Pull errors, image digests |
| Container startup | Non-zero exit/OOM | Container/config/resources | Container state/logs/exit code |
| Readiness | Port open yet service unready | Service startup/config/harness | Health/readiness probes, startup logs |
| Migration | SQL/permission/schema errors | Migration/product/environment | Migration version, SQLSTATE, DB logs |
| Spring context | Bean/DataSource/security config failure | Product config/test config | Root cause exception chain |
| JUnit execution | Assertion failure/uncaught exception | Product/test/data/dependency | JUnit XML, stack traces, actual values |
| Teardown | Workers/containers fail to stop | Test lifecycle/resource leaks | Thread dumps, container states |
| Report collection | XML missing/corrupt | CI/report config or JVM crash | Filesystem, task exit, OOM evidence |
| Publish | Artifact upload/permission failure | CI artifact service/config | Upload response, artifact paths |

Later-phase failures often trace back to earlier phases: Spring context fails because PostgreSQL was unready; migrations fail because app config targeted the wrong schema; reports go missing because a forked JVM crashed with OOM.

### 3.1. Use the "first meaningful failure," not only the "last error"

Logs frequently end with wrapper exceptions. Locate:

1. The **earliest specific failure** prior to cascading errors.
2. Root causes deep in exception chains.
3. Timing relative to lifecycle milestones (container start, readiness, migration, test method).
4. Which errors are mere consequences of the first failed dependency.

Example:

```text
PostgreSQL container exited with code 137
Spring context: Failed to configure DataSource
42 tests: ApplicationContext failure threshold exceeded
JUnit reports: 42 tests skipped/failed during context load
```

Do not count those 42 tests as 42 product bugs. The earliest evidence points to a likely container OOM-kill; inspect container/runner memory and resource pressure first.

## 4. Evidence-based diagnostic model

Good triage proceeds in order:

1. **Did the test actually start?** Are there JUnit test-start events or XML testcases?
2. **Were required dependencies ready?** Were containers running/healthy and readiness queries passing?
3. **Did the application context initialize?** Bean graph, `DataSource`, migrations?
4. **Did the test reach the business action?** Are `requestId`/trace/DB queries present?
5. **Which oracle failed?** HTTP, committed DB, Kafka, provider, or resource metrics?
6. **Were concurrent harness/fixture flaws present?** Parallelism, cleanup, transactions, stale endpoints?
7. **Does the failure reproduce under identical conditions?** Never rely solely on reruns.
8. **What evidence is missing?** Mark `UNKNOWN`/`NOT_EVALUATED` instead of guessing.

### 4.1. Evidence hierarchy by question

| Question | Direct evidence | Insufficient evidence |
| --- | --- | --- |
| Is the Docker daemon available? | Docker client connects and retrieves server info | `docker` binary exists on `PATH` |
| Is PostgreSQL ready? | `pg_isready`/query succeeds post-startup | Container state is `running` |
| Did migrations finish? | Migration tool reports version applied + schema query | Port 5432 is open |
| Did the Spring context load? | Context startup finishes and beans/`DataSource` work | Only `"Starting Application"` logged |
| Did the HTTP request reach the app? | Server access/trace/test response carries correlation ID | Client `Future` was created |
| Did the DB transaction commit? | Authoritative post-tx query on a separate connection | `repository.save()` returned an entity |
| Did the Kafka broker receive the event? | Test consumer reads record matching event ID/key | `KafkaTemplate.send()` was invoked |
| Did the consumer apply the effect? | Consumer DB inbox + post-commit business effect | Kafka offset advanced |
| Did the fake provider receive the request? | WireMock request journal | Mockito `verify` on mock method |
| Did a real provider create side effects? | Provider ledger/status API or contract evidence | HTTP request was sent |

## 5. Preflight: verifying the foundation before running tests

### 5.1. Toolchain

Before running tests, log versions:

```bash
java -version
./gradlew --version
docker version
docker info
```

These commands suit Linux/macOS runners; use equivalent commands on Windows runners. No need to run them before every test method—once per CI job suffices. Never dump credential environment variables or full Docker auth configs.

### 5.2. Docker daemon

`docker version` can print client info even when the server daemon is unreachable. Verify both the Server section and socket/pipe permissions. On pre-Testcontainers failures, capture:

- Docker client version.
- Server version (if reachable).
- Runner OS/architecture.
- Container runtime context.
- Error category (permission denied, cannot connect, timeout).
- Never dump environments holding registry credentials.

**Having the Docker CLI does not mean Testcontainers can run.**

### 5.3. Registry/image pulls

When image pulls fail:

- Record requested image name/tag/digest.
- Separate 401/403, 429, DNS, TLS, connection timeouts, and manifest-not-found.
- Check registry mirror, proxy, and credential policies.
- Remember an image cached on one runner guarantees nothing about versions on another runner.
- Use managed image tags/digests; avoid `latest`, which causes uncontrolled drift.

### 5.4. Runner capacity

Collect relevant metrics:

- Available/peak memory and OOM events if exposed by the runner.
- CPU usage and throttling.
- Free disk, inodes, and Docker volumes.
- Concurrent container counts.
- JVM heap and native memory.
- Test fork/worker counts.
- PostgreSQL connections and Hikari active/pending counts.
- Kafka consumer lag and queue depths.

Never raise timeouts blindly when runners hit OOM. If containers die from memory pressure, waiting 30 extra seconds fixes nothing.

## 6. Testcontainers: separating start, readiness, and test assertions

### 6.1. Distinct lifecycle states

```text
Container created
    != process running
    != service ready
    != application configured
    != test scenario successful
```

- **Created:** runtime allocated container metadata.
- **Running:** container process has not exited; the database may still be replaying WAL.
- **Ready:** readiness strategy/health probe confirmed the service accepts real operations.
- **Configured:** Spring `DataSource`/clients point to valid hosts, ports, credentials, and schemas.
- **Scenario success:** business assertions pass.

### 6.2. PostgreSQL readiness

A PostgreSQL container can be `running` before accepting connections. Use Testcontainers wait strategies and verify with a real connection:

```java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");

postgres.start();

try (Connection connection =
        DriverManager.getConnection(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword())) {

    assertThat(connection.isValid(2))
        .as("PostgreSQL JDBC readiness at %s",
            postgres.getJdbcUrl())
        .isTrue();
}
```

This illustrates standalone preflight checks; Spring Boot `@ServiceConnection`/Testcontainers lifecycles manage containers automatically in suites. Avoid manually calling `start()` on a container already managed by JUnit/Spring. Reports must separate **readiness probe failures** from **JDBC business assertion failures**.

### 6.3. Kafka readiness is more than an open port

Kafka can open its listener before metadata, topics, and partitions are ready. Preflights should:

- Connect to the real bootstrap endpoint from the test process.
- Fetch cluster metadata.
- Create/verify required topics.
- Confirm consumer partition assignment when tests expect events.
- Check schema registries/ACLs if in scope.
- Capture broker/container logs on startup failure.

An open port 9092 does not prove producers can publish or consumers have processed records.

### 6.4. Readiness never replaces business assertions

Green readiness confirms only that a service accepts basic requests. It proves nothing about migration constraints, API responses, or transaction commits. Keep readiness and test assertions as separate evidence layers.

## 7. Migrations and Spring ApplicationContext

### 7.1. Migration failure: SQL or environment?

A migration error report should record:

- Migration ID/version and description.
- Actual database engine and version.
- Target schema/database.
- SQLSTATE and error type (syntax, missing relation/column, permissions, duplicate object, lock timeout).
- Which migrations applied prior to failure.
- Whether container readiness and JDBC connections succeeded.

Example:

```text
phase=migration
database=PostgreSQL 16
migration=V042__add_enrollment_status.sql
expected=all migrations applied
actual=SQLSTATE 42703 (undefined_column)
source=Flyway migration log
classification=candidate schema/migration incompatibility
```

SQLSTATE `42703` typically denotes a missing column; out-of-order migrations strongly indicate schema/migration defects. If the endpoint points to the wrong instance or schema search path, the root cause may be environment configuration. Inspect migration history and schemas before assigning owners.

### 7.2. Spring context failures are wrappers, not final causes

A context failure can stem from:

- Missing or ambiguous beans.
- Wrong or missing configuration properties.
- Unreachable `DataSource`.
- Migrations failing during startup.
- Missing security filter or secret configs.
- Beans initializing schedulers/HTTP clients before dependencies are ready.
- Context caches holding endpoints from stopped containers.

Triage must inspect the **root cause chain**, context customizers/profiles, and container start/stop timestamps. Never label every `Failed to load ApplicationContext` a "Spring error" or "application bug."

### 7.3. Verify the exact endpoint Spring actually uses

When Testcontainers assigns dynamic ports:

- Print sanitized host/port/database names if needed—never passwords.
- Compare the endpoint against the container's current mapped port.
- Verify `@ServiceConnection` or `@DynamicPropertySource` registration.
- Confirm context caching isn't reusing an old container's `DataSource`.
- Check for multiple containers of the same type causing connection details to pick the wrong bean.

A healthy container does not guarantee Spring is actually talking to it.

### 7.4. When context failures cascade across dozens of tests

Spring TestContext enforces a failure threshold and stops retrying context loads repeatedly. Many test reports may fail from one initial context error. Group reports by **context configuration key / failure cause** where CI tooling supports it, avoiding counting 30 wrapper failures as 30 independent product defects.

## 8. Classifying JUnit results: failure, error, aborted, skipped, not executed

Not every non-PASS testcase means the same thing.

| Outcome | Typical meaning | Triage action |
| --- | --- | --- |
| **Assertion failure** | Test ran and expected disagreed with actual | Check oracle, product behavior, fixtures |
| **Unexpected error/exception** | Test or setup threw an unhandled exception | Find root cause: product, harness, dependency, or infra |
| **Aborted** | Test deliberately aborted / failed assumption | Check if assumption is valid or hides missing env |
| **Skipped/disabled** | Test skipped via condition/annotation | Check test selection and policy |
| **Not discovered** | Engine/filter/build config omitted the testcase | Fix test discovery/build config |
| **Process crashed/terminated** | JVM/fork exited before writing complete results | Check OOM, kill signals, runner/agent |
| **Report missing/corrupt** | No valid XML despite task execution | Check report paths, cleanup, process crashes |
| **Publish failure** | Test results may exist yet artifact upload failed | Check CI storage, permissions, networking |

JUnit XML schemas and runners represent statuses differently by engine/plugin. Never interpret a single field without reading surrounding reports and build-tool context.

### 8.1. Assertion failures have concrete actuals

Example:

```text
testcase=EnrollmentApiIT.createEnrollment
expectedStatus=201
actualStatus=500
requestId=<synthetic UUID>
source=HTTP response
rootCause=not yet established
```

Here **execution reached the HTTP boundary**. It could be a product mapping bug, DB exception, bad fixture, or provider failure. Gather server exceptions and SQLSTATE before classifying; HTTP 500 alone is inconclusive.

### 8.2. Errors before the test method runs

Example:

```text
testcase=EnrollmentApiIT.createEnrollment
phase=Spring context initialization
exception=BeanCreationException
rootCause=Connection refused to configured JDBC endpoint
businessRequestStarted=false
```

Zero business requests executed. Inspect readiness, endpoint injection, and context lifecycles before investigating business assertions.

### 8.3. Aborted is not equivalent to "pass"

A test guarded by an assumption:

```java
assumeTrue(dockerAvailable,
    "Docker is required for this integration test");
```

aborts when Docker is missing. CI must separate "skipped due to missing dependency" from "PASSED." If mandatory integration gates require these tests before merging, widespread aborts should fail the **environment gate**, even without JUnit assertion failures.

Avoid broad assumptions that silently skip tests when providers are slow; define clear policies for local vs. CI environments.

## 9. JUnit XML and artifacts: preserving evidence

### 9.1. What does JUnit XML answer?

JUnit XML typically logs:

- Suite/testcase names, classes, and durations.
- Failure/error types and messages.
- Stack traces and associated output.
- Skipped/aborted tags per plugin conventions.
- Total tests/failures/errors/skipped counts.

It is generally **insufficient** to diagnose Docker OOMs, registry outages, Kafka readiness, or CI runner throttling. Pair XML with logs and infrastructure metadata.

### 9.2. Ensure test reports are written even on test failures

Gradle's `Test` task emits XML reports by default. Reference configuration:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }

    // Do not halt at the first test task if the pipeline
    // runs independent groups that should report separately.
    // Decide this per build/release policy.
}
```

Never set `ignoreFailures=true` unconditionally just to make build tasks green; if used to let subsequent groups execute, the pipeline must still aggregate failures and fail overall per policy.

### 9.3. Artifacts to collect

| Artifact | When useful | What to retain |
| --- | --- | --- |
| JUnit XML | Every test task | Testcases, durations, failures/errors |
| HTML test report | Interactive triage | Test trees, stack traces |
| Build log | Compile/test tasks | Task lifecycles, command exit codes |
| Test stdout/stderr | Failures/timeouts | IDs, safe diagnostics |
| Container logs | Startup/readiness/exit failures | Redacted DB/broker logs |
| Docker state | Container exits/OOMs | Exit codes, health, restarts |
| Migration logs | Schema failures | Versions, SQLSTATE, failed statement categories |
| Thread dumps | Hangs/deadlocks | Threads, waits, stack traces |
| Resource metrics | OOMs/starvation | CPU/memory/disk/connections |
| CI metadata | Runner-level issues | OS/image/versions/region/job ID |

**Capture while observable.** Once containers stop and vanish at the end of a JUnit task, logs may disappear. Attach Testcontainers log consumers or pre-teardown capture hooks on failure; skip archiving bulky logs for passing runs when cost outweighs value.

### 9.4. Keep secrets out of artifacts

Before uploading:

- Redact `Authorization` headers, cookies, access/refresh tokens, passwords, and API keys.
- Never attach production database dumps or PII.
- Enforce bounded retention and download permissions.
- Bound file sizes and file counts.
- Retain synthetic correlation IDs to link logs.
- Check provider/DB exception messages too, as they often echo request parameters.

## 10. Retries: for investigation, never for erasing traces

### 10.1. Three distinct kinds of retry

1. **Infrastructure retry:** retrying image pulls or registry connections on classified transient errors.
2. **Test retry/rerun:** re-executing a testcase to evaluate flakiness and reproducibility.
3. **Application retry:** retrying HTTP/database/Kafka operations per business policy.

Never conflate these three. Test retries do not fix product retry semantics; application retries must not blindly retry every error; image pull retries cannot turn registry outages into product successes.

### 10.2. When are retries helpful?

- Registries returning 429/503 or verified transient network resets.
- CI runners hitting transient provisioning blips.
- Single test failures needing deterministic vs. flaky classification.
- Test dependencies with documented transient startup behavior.

Cap retries, apply backoff/jitter where appropriate, log every attempt, and **preserve the first-attempt result** in reports.

### 10.3. When must you never retry blindly?

- Deterministic business assertion failures.
- SQL syntax, constraint, or migration failures.
- HTTP 401/403 from wrong credentials/configs.
- Duplicate side effects from non-idempotent retries.
- Test harness deadlocks caused by gate/lock bugs.
- OOMs caused by undersized resource budgets—retrying likely fails again.
- Fixed fixture ID collisions—reruns may pass by luck and hide contamination.

### 10.4. A passing rerun does not prove an infrastructure fault

A test failing on run 1 and passing on run 2 could be:

- Transient infrastructure.
- An application race condition.
- A test fixture/cleanup race.
- A non-deterministic test oracle.
- External provider fluctuations.
- Shifting resource pressure.

The accurate label until further evidence arrives is **flaky / not reproduced on rerun**. Never auto-classify it as infrastructure.

### 10.5. Reporting initial and retry attempts

```text
firstAttempt:
  result=FAIL
  category=UNCLASSIFIED
  evidence=HTTP 500, SQLSTATE 23505

retryAttempt:
  result=PASS
  evidence=HTTP 201

overall:
  result=FLAKY
  firstFailurePreserved=true
  retryPassDoesNotEraseFailure=true
  triage=investigate fixture collision or idempotency
```

This example points toward a potential fixture collision/duplicate key without jumping straight to conclusions. Keep evidence from both attempts.

## 11. Decision-tree triage workflow

```mermaid
flowchart TD
    A["Pipeline step failed"] --> B{"Did JUnit test method start?"}
    B -->|No| C{"Which lifecycle phase?"}
    C --> D["Checkout / toolchain / compile / discovery"]
    C --> E["Docker / image / container / readiness"]
    C --> F["Migration / Spring context"]
    C --> G["JVM crash / report / publish"]
    B -->|Yes| H{"Was dependency ready at call time?"}
    H -->|No| I["Infrastructure, readiness or harness config"]
    H -->|Yes| J{"Did actual violate business oracle?"}
    J -->|Yes| K["Product, fixture or contract mismatch"]
    J -->|No / unknown| L["Collect boundary evidence and test harness state"]
    L --> M["Classify with confidence; preserve unknowns"]
    K --> N["Fix owner + regression test"]
    I --> O["Fix provisioning/config/resource lifecycle"]
    M --> P["Rerun under controlled conditions"]
```

Decision trees guide investigation, though failures often combine **multiple concurrent causes**—for example, product code opening excessive connections, overly aggressive suite parallelism, and tight CI runner memory. Reports should capture a primary cause alongside contributing factors instead of forcing one oversimplified label.

### 11.1. Primary causes and contributing factors

Example:

```text
primaryCause=TEST_HARNESS_SHARED_FIXTURE
evidence=two test methods use same fixed requestId; unique constraint collision
contributingFactor=JUNIT_PARALLEL
evidence=failure appears only with concurrent execution
productDefect=NOT_ESTABLISHED
confidence=HIGH
```

Or:

```text
primaryCause=INFRASTRUCTURE_DOCKER_UNAVAILABLE
evidence=daemon socket permission denied before Testcontainers startup
businessTestsStarted=false
productDefect=NOT_EVALUATED
confidence=HIGH
```

Separating cause from factor directs fixes properly: lowering parallelism relieves symptoms, yet shared fixture keys leave the underlying defect unresolved.

## 12. Evidence and confidence classification matrix

### 12.1. Use confidence levels instead of premature certainty

| Confidence | When to apply | How to report |
| --- | --- | --- |
| **High** | Direct boundary evidence with clear root cause | Report primary cause + evidence |
| **Medium** | Multiple consistent signals yet missing one decisive piece | Report candidate cause + missing evidence |
| **Low** | Generic symptoms only (timeout/500) | Report `UNCLASSIFIED`, do not assign defect owner |
| **Unknown** | Process crash, lost reports, or absent logs | Report evidence unavailable, improve instrumentation |

An `HTTP 500` alone is merely an **actual symptom**. If stack traces show `PSQLException` SQLSTATE `23505` from duplicate fixture request IDs, confidence is high for fixture collision. Without server logs, keep classification low or unknown.

### 12.2. Primary cause vs. contributing factor

Failures often span layers:

```text
primaryCause=TEST_HARNESS_SHARED_FIXTURE
evidence=duplicate requestId across two parallel test classes
contributingFactor=JUNIT_PARALLEL_ENABLED
evidence=collision only observed when classes overlap
productDefect=NOT_ESTABLISHED
confidence=HIGH
```

Never cite `JUNIT_PARALLEL_ENABLED` as the primary cause when fixture identity itself is flawed; parallelism merely exposed it. Fixing fixture isolation is the real fix, while dialing down parallelism is temporary mitigation.

### 12.3. Separating test errors from product defects

| Evidence | Classification candidate | Next question |
| --- | --- | --- |
| Expected 201, actual 500; dependency ready | Product/fixture/dependency candidate | What are the root exception and SQLSTATE? |
| Setup throws before HTTP request | Harness/infra/config candidate | Were context and containers ready? |
| Same testcase fails alone and repeats identically | Deterministic product/test candidate | Are oracle and fixtures valid? |
| Fails only under parallelism | Shared-state/harness/resource candidate | Which key, lock, or cleanup is shared? |
| Docker daemon inaccessible | Infrastructure | Runner policy, socket, or daemon issue? |
| Container running yet JDBC refuses connections | Readiness/config/DB startup | Logs, mapped port, credentials, readiness? |
| JUnit XML missing and JVM exited 137 | Resource/process candidate | OOM evidence, fork/runner memory? |
| Valid XML yet publish step returns 403 | CI artifact permissions | Token, retention, or path policy? |
| Retry passes after first attempt failed | Flaky/unclassified | Preserve first failure; correlate evidence |
| Provider returned 429 with quota header | External dependency/environment | Sandbox quota or rate policy? |

### 12.4. Never assign ownership from a single metric

High CPU, for example, can result from:

- Product code spinning in loops or firing excessive queries.
- Tests running more workers than runner budgets permit.
- Containers replaying WAL or compacting data.
- JVM JIT/GC during cold startup.
- Stress/load tests deliberately generating load.

High CPU indicates resource pressure, not a self-sufficient root cause. Combine timestamps, process/container identities, workloads, and test phases.

## 13. Playbooks for common CI failures

### 13.1. Docker daemon unreachable

**Symptom:** Testcontainers reports no valid Docker environment prior to creating any container.

Check:

1. Was the runner provisioned with a Docker service/runtime?
2. Can the Docker client reach the Server?
3. Does the job user/process have socket/pipe permissions?
4. Is the CI job running inside a container without mounting the Docker socket or remote context?
5. Does the Docker context target the right host?

Report:

```text
phase=Testcontainers discovery
dockerClient=available
dockerServer=unreachable
rootError=permission denied on daemon socket
testMethodsStarted=0
classification=INFRASTRUCTURE_OR_RUNNER_CONFIGURATION
confidence=HIGH
```

If CI policy intentionally omits Docker, this is a **job configuration/capability mismatch**, not an application bug.

### 13.2. PostgreSQL container running yet DataSource fails

Check in order:

- Container state, exit code, and logs.
- Readiness query from the runner.
- Host and mapped port returned by Testcontainers.
- Database, username, and password (never log secrets).
- Spring bean connection details.
- Migration startup logs.
- Context cache lifecycle.

Report separately:

```text
container=RUNNING
jdbcReadiness=PASS
springDatasourceConnection=FAIL
configuredHostPort=<redacted-safe endpoint>
businessTestsStarted=false
candidate=SPRING_DATASOURCE_CONFIGURATION_OR_STALE_CONTEXT
```

When JDBC preflight PASSES yet Spring `DataSource` FAILS, app/test config, context caching, credentials, or schema settings are likely culprits—never label the whole incident "PostgreSQL down."

### 13.3. Migration failures

- Bad syntax, columns, or ordering against the right DB engine: migration/product schema defect.
- Missing permissions on the CI role: environment/database provisioning.
- Uninstalled extensions: image/database provisioning or bad migration assumption.
- Migrations running twice on a shared schema: test isolation/lifecycle bug.
- Lock timeouts from parallel tests sharing a schema: concurrency/resource design.

Preserve the migration version and SQLSTATE instead of only capturing `Migration failed`.

### 13.4. Kafka timeouts

Distinguish:

- Broker container not ready yet.
- Bootstrap server advertising unreachable listeners.
- Missing topic or ACL denial.
- Consumer group not yet assigned partitions.
- Offset reset semantics dropping the event.
- Outbox relay not running or pending.
- Producer sent record with wrong key/schema.
- Consumer received event yet business transaction failed.
- Test filtered by the wrong `eventId`.

`Kafka poll timed out` without topic, group, `eventId`, and readiness evidence never proves a broker outage.

### 13.5. WireMock receives no requests

Check:

- Does the Spring context's client base URL use the dynamic port?
- Did the context cache an old WireMock instance's endpoint?
- Do stub matchers align on path, headers, and body?
- Does the request journal show unmatched requests?
- Did another test call `resetAll` concurrently?
- Did an active profile/property switch the HTTP client to a different provider adapter?

Passing Mockito `verify` while WireMock's journal stays empty merely shows a mock method ran on another path—never that an HTTP socket request hit the stub server.

### 13.6. Hikari acquisition timeouts

Distinguish:

- Pool sized too small for test concurrency.
- Test holding a transaction/connection open while waiting on a latch.
- Connection leak in application code.
- Low PostgreSQL `max_connections`.
- Multiple Spring contexts/pools running concurrently.
- Container/DB genuinely unresponsive.

Record Hikari active/idle/pending counts, acquisition timeout, pool size, test thread states, and DB connections. Never raise pool sizes blindly; verify PostgreSQL capacity and runner resources.

### 13.7. JUnit timeout with low CPU

Often signals deadlocks or waits:

- Barriers waiting for arrivals while a handler wasn't scheduled.
- Uncompleted `Future`s stuck in executor queues.
- Threads blocked on row locks.
- Kafka consumer polls waiting for assignment.
- Bad Awaitility poll intervals or ignored exceptions.
- HTTP client timeouts longer than test deadlines.

Capture thread dumps **before process termination** where supported. Identify which resource threads wait on rather than assuming "slow infra" from low CPU.

### 13.8. Missing JUnit XML

Possible causes:

- Gradle/Maven test process was killed or crashed before flushing.
- Test task never ran due to compile/discovery failures.
- Report path configured differently from collector globs.
- XML cleanup ran before upload.
- Forked JVM died from OOM or native crashes.
- CI glob missed subproject/report folders.

Inspect test task exit codes, JVM crash logs, exit signals, and the filesystem **before publishing**. Never synthesize blank XML files to fake a report.

## 14. Designing CI pipelines so failures are classifiable

### 14.1. Separate stages

An integration test pipeline should define explicit stages:

```mermaid
flowchart TD
    A["Checkout + toolchain"] --> B["Compile + test discovery"]
    B --> C["Environment preflight"]
    C --> D["Provision Testcontainers / dependencies"]
    D --> E["Readiness + migrations"]
    E --> F["Integration tests"]
    F --> G["Capture reports + diagnostics"]
    G --> H["Publish artifacts"]
    H --> I["Aggregate status / triage"]
```

Each stage emits its own exit status and artifacts. When preflight fails, reports state **tests not executed due to environment gate** rather than reporting a test suite failure.

### 14.2. Avoid redundant preflight checks

- Verify the Docker daemon once per job.
- Boot dependencies according to chosen lifecycles.
- Run readiness checks before Spring contexts or test methods connect.
- Avoid pinging the DB hundreds of times inside every test method once startup is confirmed.
- Enforce an aggregate timeout instead of letting layered 2-minute waits hang CI indefinitely.

### 14.3. Always collect reports after test failures

Run report/artifact steps via your CI provider's **`always`/`finally`/post-job** hook:

- Collect JUnit XML and HTML if generated.
- Collect build logs.
- Collect container logs/states while containers still exist.
- Collect runner metrics or crash evidence where available.
- Upload under retention and access policies.
- Aggregate statuses without overwriting test task exit codes.

If publishing fails, preserve **test task result** and **artifact publish result** separately.

### 14.4. Provider-neutral pipeline example

```yaml
stages:
  - name: build
    run:
      - java -version
      - ./gradlew --version
      - ./gradlew compileJava compileTestJava

  - name: environment_preflight
    run:
      - docker version
      - docker info

  - name: integration_test
    run:
      - ./gradlew integrationTest
    always:
      - collect: build/reports/tests/integrationTest/
      - collect: build/test-results/integrationTest/
      - collect: test-diagnostics/
    preserve_exit_code: true

  - name: publish
    run:
      - upload junit and diagnostic artifacts
    always: true
```

This is **pseudoconfiguration**, not directly executable syntax for GitHub Actions, GitLab, or Jenkins. Translate `always`, artifact paths, environment gates, and exit-code preservation into your CI provider's syntax. Never hardcode secrets in YAML; use your CI secret store or workload identity.

### 14.5. Gradle task separation

Sample setup separating two test groups:

```kotlin
tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"

    useJUnitPlatform {
        includeTags("integration")
    }

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }

    shouldRunAfter(tasks.test)
}
```

Ensure source sets and tags match your build. Never register duplicate tasks if the project already uses an `integrationTest` plugin or source set. Preserve failing exit codes; if running multiple suites after one fails, aggregate results so the overall pipeline reflects all failures.

### 14.6. Fail-fast vs. collect-all are two distinct policies

- **Fail-fast:** abort early when key prerequisites like Docker are absent, avoiding dozens of guaranteed failures.
- **Collect-all:** keep independent groups running to gather fuller evidence—useful when unit tests fail while integration tests still yield signal.

Never use collect-all to run tests against dependencies known to be unavailable. Never use fail-fast to discard artifacts/diagnostics from failures that already occurred.

## 15. Reports should separate test results from environment state

### 15.1. Do not collapse into a single boolean

A report can track four axes:

| Axis | Example values | Meaning |
| --- | --- | --- |
| `testResult` | `PASS` / `FAIL` / `ABORTED` / `NOT_EXECUTED` | JUnit/build task outcome |
| `environmentStatus` | `READY` / `DEGRADED` / `UNAVAILABLE` / `UNKNOWN` | Docker/DB/Kafka/runner state |
| `evidenceStatus` | `COMPLETE` / `PARTIAL` / `MISSING` | Whether XML/logs/metrics suffice to triage |
| `triage` | `PRODUCT` / `TEST_HARNESS` / `FIXTURE` / `INFRA` / `DEPENDENCY` / `UNCLASSIFIED` | Root-cause classification with confidence |

Example when tests never ran due to an unavailable Docker daemon:

```yaml
testResult: NOT_EXECUTED
environmentStatus: UNAVAILABLE
evidenceStatus: COMPLETE
triage:
  primaryCause: INFRASTRUCTURE
  confidence: HIGH
  evidence:
    - Docker server endpoint unreachable
    - Testcontainers discovery failed before container creation
businessAssertions: NOT_EVALUATED
```

Example when tests ran and received a wrong HTTP response:

```yaml
testResult: FAIL
environmentStatus: READY
evidenceStatus: COMPLETE
triage:
  primaryCause: UNCLASSIFIED
  confidence: LOW
  evidence:
    - HTTP expected 201, actual 500
    - server root cause not captured
businessAssertions: FAILED
```

The second case lacks proof of a product bug; capture server exceptions or DB evidence first.

### 15.2. Distinguishing NOT_EXECUTED, NOT_EVALUATED, and NOT_IN_SCOPE

- **`NOT_EXECUTED`:** testcase never started due to build, discovery, or environment gates.
- **`NOT_EVALUATED`:** testcase started yet stopped before a specific assertion (e.g., timed out before querying artifacts).
- **`NOT_IN_SCOPE`:** boundary lies outside the test's design (e.g., HTTP + PostgreSQL test does not check consumer projections).
- **`UNKNOWN`:** signals exist yet evidence is missing to verify actuals or causes.
- **`ABORTED`:** test framework intentionally halted via assumptions; never equates to PASS.

Avoid collapsing all of these into `null` or `"skipped"` when reports drive root-cause analysis.

### 15.3. Separating primary cause from symptom

Example:

```yaml
failure:
  symptom: "HTTP 500 from POST /enrollments"
  primaryCause: "FIXTURE_COLLISION"
  confidence: HIGH
  evidence:
    - "SQLSTATE 23505"
    - "same requestId found in two parallel test classes"
  contributingFactors:
    - "JUnit parallel enabled"
  productDefect: NOT_ESTABLISHED
  firstFailurePreserved: true
```

`HTTP 500` is the symptom; the root cause is proved by the unique-constraint violation and duplicate `requestId`. Seeing `500` alone does not justify populating this cause.

### 15.4. Confidence reflects evidence quality, not an arbitrary probability

- `HIGH`: direct evidence cleanly linked to the failure.
- `MEDIUM`: multiple supporting signals yet missing verification at one boundary.
- `LOW`: symptom/timeout observed only; root cause unclear.
- `UNKNOWN`: key artifacts absent or process died before writing.

Never turn confidence into made-up percentages like `87%`. Explicitly state what missing evidence would raise confidence.

## 16. Sample complete CI report

### 16.1. Pipeline-level summary

```yaml
pipeline:
  runId: "ci-<synthetic-run-id>"
  commit: "<short-sha>"
  suite: "integrationTest"
  runner:
    os: "linux"
    architecture: "amd64"
    java: "21"
    dockerServer: "available"
  result: FAIL

stages:
  compile:
    result: PASS
  environmentPreflight:
    result: PASS
  postgres:
    container: RUNNING
    readiness: PASS
  migrations:
    result: PASS
  springContext:
    result: PASS
  junit:
    discovered: 126
    started: 126
    passed: 124
    failed: 2
    aborted: 0
  artifacts:
    junitXml: PRESENT
    containerLogs: PRESENT
    runnerMetrics: PARTIAL
  publish:
    result: PASS
```

This uses synthetic data to illustrate structure. Do not assume every JUnit provider counts skipped/aborted identically; normalize from your exact runner/plugin output.

### 16.2. A failing testcase

```yaml
test:
  class: "EnrollmentConcurrencyIT"
  method: "twoRequestsCannotOversell"
  result: FAIL
  durationMs: 1820
  identity:
    courseId: "<synthetic-course-id>"
    requestIds:
      - "<synthetic-request-a>"
      - "<synthetic-request-b>"
  expected:
    httpStatuses: ["201", "409"]
    committedRemaining: 0
    committedEnrollmentCount: 1
  actual:
    httpStatuses: ["201", "201"]
    committedRemaining: 0
    committedEnrollmentCount: 2
  evidence:
    httpResponses: PRESENT
    postgresQueriesAfterCommit: PRESENT
    containerReadiness: PASS
  triage:
    primaryCause: PRODUCT_CONCURRENCY_INVARIANT
    confidence: HIGH
    note: "Two business rows committed for capacity=1"
```

This constitutes strong evidence of a business invariant failure once fixtures and query ownership are verified. It is not a performance test; draw no throughput or p95 conclusions from it.

### 16.3. An environment error preventing tests from running

```yaml
pipeline:
  result: FAIL
  failedStage: environmentPreflight
  testExecution: NOT_EXECUTED
  environment:
    dockerClient: PRESENT
    dockerServer: UNAVAILABLE
    rootError: "permission denied on Docker socket"
  evidence:
    junitXml: NOT_CREATED
    dockerInfo: FAILED
    buildLog: PRESENT
  triage:
    primaryCause: INFRASTRUCTURE_OR_RUNNER_CONFIGURATION
    confidence: HIGH
    businessAssertions: NOT_EVALUATED
```

Never file a product bug from this report. Owners must fix runner permissions or daemon services and re-run once provisioned.

### 16.4. A publish error never alters test results

```yaml
pipeline:
  testTask:
    exitCode: 1
    result: FAIL
    junitXml: PRESENT
  artifactUpload:
    result: FAIL
    statusCode: 403
  overall:
    result: FAIL
  triage:
    primaryCause: CI_ARTIFACT_PERMISSION
    testFailuresRemain: true
```

Never call this "just an upload issue" when the test task also failed. Keep both statuses distinct; a publish error never clears a test failure.

## 17. CI and Gradle examples: preserving both exit codes and artifacts

### 17.1. Orchestration rules

A well-behaved job must:

- Return the real test task exit code.
- Run artifact collection even when the test task fails.
- Record publish failures separately.
- Fail the overall pipeline when required test tasks fail.
- Report missing reports as missing rather than fabricating dummy reports.
- Grab container diagnostics before resource teardown where possible.
- Always run cleanup on failure without letting cleanup mask the root failure.

### 17.2. Shell pseudocode for a Linux runner

```bash
set +e

./gradlew integrationTest
TEST_EXIT=$?

mkdir -p test-diagnostics

if [ -d build/test-results/integrationTest ]; then
  cp -R build/test-results/integrationTest test-diagnostics/junit-xml
fi

if [ -d build/reports/tests/integrationTest ]; then
  cp -R build/reports/tests/integrationTest test-diagnostics/html
fi

# Collect only safe, explicitly selected diagnostics.
# Do not copy env dumps, credentials or Docker auth config.
if [ -f build/logs/integration-test.log ]; then
  cp build/logs/integration-test.log test-diagnostics/
fi

# The artifact upload command belongs to the CI provider.
# Preserve TEST_EXIT when deciding the final job result.
exit "$TEST_EXIT"
```

This is shell-runner pseudocode, not a provider-specific pipeline file. In Windows PowerShell, syntax and preserving `$LASTEXITCODE` differ—never copy Bash verbatim onto Windows. Copying logs works only when configured in the build; never generate empty placeholder files when logs don't exist.

### 17.3. Gradle test logging and reports

Example config:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
        showCauses = true
        showStackTraces = true
    }

    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

`FULL` stack traces help with synthetic test data, yet verify logging policies before enabling them on suites holding sensitive request/response payloads. Redact where necessary rather than trusting formatters to strip secrets automatically.

### 17.4. Never swallow errors just to keep uploading

If configuring:

```kotlin
ignoreFailures = true
```

the task itself no longer fails normally. Use this only when an outer orchestration layer **parses test results and explicitly determines overall status**. Without exact aggregation, pipelines can turn green despite JUnit failures.

### 17.5. Keep test failures and cleanup failures separate

When a testcase assertion fails and container stop subsequently fails:

```text
testFailure=HTTP expected 201, actual 500
cleanupFailure=container stop timed out
overall=FAIL
primaryEvidence=test assertion + server exception
secondaryEvidence=container teardown timeout
```

Never let cleanup exceptions overwrite the initial failure; preserve both. Cleanup failures leaking containers across CI jobs also indicate a resource-lifecycle issue requiring attention.

## 18. Classifying failures for retry policies and release gates

### 18.1. Suggested policy

| Category | Retry? | Merge/release decision |
| --- | --- | --- |
| Deterministic product assertion failure | Do not retry to "get green"; diagnostic rerun allowed | Fail gate |
| Deterministic compile/config failure | Do not retry | Fail gate |
| Verified transient Docker/registry error | Bounded provisioning retry | Proceed only once preflight passes |
| CI runner interruption | Rerun job per policy | Record interrupted run |
| Flaky/unclassified test | Diagnostic rerun preserving first failure | Passing rerun never counts as a fix |
| Test harness shared-state bug | Do not rely on retries | Fix isolation/lifecycle |
| External provider 429/503 | Per contract/quota; bounded retry | Evaluate dependency/SLO |
| Missing artifacts/reports | Retry publish if upload transient; never fake reports | Pipeline still reflects test outcome |
| Product capacity failure | Do not retry until green | Fail performance/release criterion |

### 18.2. Flaky tests require owners and deadlines

Flaky tests must not be ignored indefinitely:

- Keep both initial failure and retry evidence.
- Assign an owner by module/test boundary.
- Track failure frequency and conditions (parallelism, runner, containers).
- Set a deadline to fix or deliberately disable.
- If temporarily quarantined, keep status visible and never mark PASS.
- Never drop critical tests from release gates without formal risk acceptance.

### 18.3. Test quarantine

Quarantine is risk management, not a bug fix:

- Record reason, issue/owner, and expiration date.
- Run separately if possible to preserve signal.
- Never silently remove tags/filters.
- Never display quarantined tests as PASS.
- Maintain coverage/invariants in another suite where needed.
- Review regularly to restore tests to merge gates.

### 18.4. Avoid accidental duplicate side effects on retries

When rerunning an integration test after a timeout, the first run may have committed a transaction or triggered a provider side effect. Ensure:

- Unique synthetic IDs/run namespaces per attempt for fresh scenarios.
- Stable idempotency keys only when intentionally testing replay.
- Querying/cleaning up old IDs before rerunning where safe.
- Never reusing shared provider accounts/global resources with unreconciled state.
- Never auto-rerunning destructive tests on shared environments.

## 19. Hands-on exercises: triaging a red pipeline

### 19.1. Scenario A — Docker

```text
Gradle task: integrationTest
First error: Could not find a valid Docker environment
Docker CLI: installed
Docker server: permission denied
JUnit tests started: 0
```

Questions:
1. Did any test methods run?
2. Is this a product failure?
3. Which evidence should be collected?
4. Would retrying business tests help?
5. How should the pipeline report `testResult` and `environmentStatus`?

**Guided solution:** zero test methods ran; root cause lies in Docker runtime permissions/runner config. `testResult` is `NOT_EXECUTED`, `environmentStatus` is `UNAVAILABLE`, and `businessAssertions` are `NOT_EVALUATED`. Do not file a product defect; fix runner permissions/service and rerun.

### 19.2. Scenario B — HTTP 500 and unique constraint

```text
PostgreSQL readiness: PASS
Spring context: PASS
HTTP request reached application: YES
HTTP expected: 201
HTTP actual: 500
Server root: SQLSTATE 23505 unique violation
Parallel run only: YES
Fixture requestId: fixed literal shared by two test classes
```

**Guided solution:** HTTP 500 is the symptom; evidence proves a fixture collision from test harness/fixture identity. Make `requestId` unique per test/run, while still verifying the API maps real duplicate-intent conflicts per contract. Do not simply turn off parallelism.

### 19.3. Scenario C — Kafka timeout

```text
PostgreSQL outbox row: PRESENT
Kafka container: RUNNING
Kafka bootstrap metadata: PASS
Topic: PRESENT
Consumer assignment: NOT_CONFIRMED
Event read: NONE
```

**Guided solution:** insufficient evidence for a broker outage. Check consumer assignment/offsets, relay publish attempts, broker logs, `eventId` filters, and outbox state. Classify provisionally as `UNCLASSIFIED` or test harness/consumer readiness candidate rather than blaming the product producer.

### 19.4. Scenario D — JUnit XML missing, exit 137

```text
Gradle fork exit: 137
JUnit XML: MISSING
Docker containers: several exited
Runner memory: exhausted
Last test log: incomplete
```

**Guided solution:** process/resource termination is the leading candidate. Missing JUnit XML never means zero tests or zero failures. Reduce forks/containers, increase runner resources if warranted, capture OOM evidence, and rerun under control while keeping the first run marked interrupted/unknown.

### 19.5. Scenario E — JUnit XML fails, artifact upload returns 403

```text
integrationTest exit: 1
JUnit XML: PRESENT, one assertion failure
artifact upload: HTTP 403
```

**Guided solution:** two distinct failures exist. Test assertions still failed, while publishing failed on permissions. Fix both the test/product issue per evidence and CI artifact permissions—never classify overall as "upload issue only."

### 19.6. Authoring a report for a real failure

Pick one scenario and complete:

```yaml
testResult: FAIL
environmentStatus: READY
evidenceStatus: COMPLETE
triage:
  primaryCause: <classified-or-unclassified>
  confidence: <HIGH|MEDIUM|LOW|UNKNOWN>
  contributingFactors: []
  evidence:
    - <source + actual observation>
  missingEvidence: []
businessAssertions: <FAILED|NOT_EVALUATED|NOT_IN_SCOPE>
firstFailurePreserved: true
recommendedNextAction: <one concrete action>
```

Record only directly observed facts. If the root cause remains unclear, mark `UNCLASSIFIED` and list missing evidence.

## 20. Checklist for operating and reporting integration tests

### 20.1. Before running

- [ ] JDK and build-tool toolchain versions are recorded.
- [ ] CI runners have sufficient CPU, RAM, disk, and permissions.
- [ ] Both Docker client **and server** are reachable when using Testcontainers.
- [ ] Registries/images/versions are pinned and pullable.
- [ ] Parallelism fits Docker, DB, and broker connection budgets.
- [ ] Testcontainers readiness is verified at the service level, not just container state.
- [ ] Dynamic PostgreSQL/Kafka/Redis endpoints reach the Spring context accurately.
- [ ] Migrations run against the exact expected database, schema, and version.
- [ ] Fixture IDs, tenants, topics/groups, and external sandbox resources are namespaced.
- [ ] Test discovery finds all integration tests; suites cannot be skipped silently.

### 20.2. During test execution

- [ ] JUnit XML/HTML reporting is enabled with known paths.
- [ ] Test output records actual HTTP/status/error codes and synthetic request IDs.
- [ ] Assertions check real boundaries: HTTP, committed DB, Kafka records, consumer effects.
- [ ] JUnit `@Transactional` is never used to simulate rolling back server threads or workers.
- [ ] Awaitility, latches, and `Future`s enforce deadlines and emit diagnostics.
- [ ] Tests never ignore broad exceptions or swallow root causes.
- [ ] Retries apply strictly to defined failure classes.
- [ ] Initial failures stay preserved even when reruns pass.
- [ ] Cleanup follows resource ownership and awaits async workers/futures.
- [ ] Destructive, chaos, or performance tests do not run beside incompatible shared suites.

### 20.3. When pipelines fail

- [ ] Verify whether test methods ever started.
- [ ] Identify the earliest failing lifecycle stage.
- [ ] Find the first meaningful failure/root cause before wrapper/cascade errors.
- [ ] Check container states, logs, exit codes, and readiness.
- [ ] Inspect migration and Spring context root causes.
- [ ] Read JUnit XML rather than only the final Gradle task line.
- [ ] Check runner OOMs, CPU, disk, fork, thread, and connection pressure.
- [ ] Record primary cause, contributing factors, and confidence.
- [ ] Separate `FAIL`, `ABORTED`, `NOT_EXECUTED`, `NOT_EVALUATED`, and `NOT_IN_SCOPE`.
- [ ] When evidence is missing, mark `UNKNOWN`/`UNCLASSIFIED` rather than guessing.
- [ ] Never declare a product bug solely from `HTTP 500` or timeouts without root-cause evidence.
- [ ] Never declare an infrastructure failure solely because a second retry passed.

### 20.4. Artifacts and security

- [ ] JUnit XML/HTML, build logs, and test stdout/stderr are collected on failure.
- [ ] Container logs/states are grabbed before teardown where needed.
- [ ] Migration SQLSTATE/versions, Kafka topics/groups/event IDs, and WireMock journals are saved when relevant.
- [ ] Thread dumps/resource metrics are collected for hangs/OOMs where supported.
- [ ] Publish steps run even on test failure without hiding test exit codes.
- [ ] Missing or corrupt reports are reported accurately without fabricating fake reports.
- [ ] Secrets, `Authorization` headers, cookies, tokens, credentials, and PII are redacted.
- [ ] Artifact retention and access fit sensitivity; sizes are bounded.
- [ ] Reports embed synthetic run/test/resource IDs and the source of each observation.
- [ ] Overall pipeline status reflects both test gates and artifact/environment stage policies.

### 20.5. After triage

- [ ] Primary cause has an assigned owner.
- [ ] Root fix is identified; temporary mitigations are clearly labeled.
- [ ] Regression tests or preflight checks prevent recurrence.
- [ ] Quarantines carry reasons, owners, expirations, and replacement coverage.
- [ ] Reruns execute under controlled conditions and preserve first-failure evidence.
- [ ] Pipeline duration, resource costs, and flaky rates are monitored post-change.
- [ ] Lowering parallelism or raising timeouts is never used to hide unresolved contamination.

## 21. Key Takeaways

A red pipeline is a **symptom at a lifecycle stage**, never automatically a product bug or an infrastructure outage. Confirm whether tests started, dependencies were ready, application contexts and migrations finished, which boundaries business operations crossed, and which oracle actually failed. **Infrastructure failures** cluster around provisioning, readiness, and runners; **test harness failures** stem from lifecycles, fixtures, transactions, parallelism, or cleanup; **product defects** require evidence of actual behavior violating business contracts; **dependency/contract failures** require provider, broker, or schema evidence; and **resource pressure** must be weighed against suite vs. product budgets.

JUnit XML illuminates testcases; container logs and health clarify dependencies; post-commit PostgreSQL queries, Kafka records, WireMock journals, and consumer states expose distinct boundaries. Preserve initial failures across retries, separate test results from environment and publishing statuses, assign honest confidence levels, and mark `NOT_EVALUATED`/`NOT_IN_SCOPE` whenever evidence is absent. A strong CI report never guesses root causes from a timeout—it states **what happened, where it was observed, what remains unknown, and the next investigative step** so integration tests remain a trustworthy signal in CI.
