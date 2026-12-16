# Collecting XML, HTML, Log, and Diagnostic Reports

## 1. When an integration test fails in CI, what evidence must be preserved?

A learning platform test pipeline runs 800 integration tests. Locally, the suite is green. In CI, an enrollment test occasionally times out waiting for PostgreSQL; a Kafka listener sometimes misses events; another test fails only under parallel execution.

If the pipeline prints `Tests failed` and wipes the workspace, the team cannot tell:

- Which tests failed, which skipped, and which never ran?
- Did an assertion fail, or did the Spring context fail to boot?
- Did the PostgreSQL container start, and did migrations finish?
- Did the Hikari pool run out of connections, or was SQL waiting on a row lock?
- Was the Kafka consumer assigned a partition, and was the event appended?
- At which step did the test time out, how long did it take, and did it retry?
- Did the failure happen on one shard, one JVM fork, or every runner?
- Is this failure flaky or a deterministic regression?

A sound reporting system preserves **correlatable evidence**: XML for structured test results, HTML for human inspection, logs for event timelines, and diagnostics for dependency/runtime state. These artifacts must be collected even when tests fail, tagged with the exact build/shard/fork, and protected against leaking secrets or personal data.

This lesson belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish test result XML, HTML reports, application logs, and diagnostic artifacts.
2. Locate Maven Surefire/Failsafe and Gradle Test report outputs.
3. Configure CI to archive artifacts even when tests or builds fail.
4. Correlate test results, logs, Testcontainers output, and CI metadata via build/run/shard IDs.
5. Collect Spring context, PostgreSQL, HikariCP, Kafka, RabbitMQ, and HTTP stub state on failure.
6. Separate test assertion failures, test errors, skipped tests, and infrastructure/build failures.
7. Protect logs and artifacts against leaking credentials, tokens, PII, and sensitive data.
8. Design appropriate retention windows, naming conventions, size caps, and artifact access controls.
9. Diagnose flaky tests using evidence rather than rerunning until green.
10. Build a reliable CI integration-reporting checklist.

## 2. Four complementary types of evidence

| Artifact | Question answered | Common format | Consumer |
| --- | --- | --- | --- |
| **Test result report** | Which tests passed/failed/errored/skipped and why? | JUnit XML or compatible XML format | CI test publishers, IDEs, dashboards |
| **Human-readable report** | Suite overview, timings, stack traces, failing packages/classes? | HTML | Developers, reviewers, QA |
| **Logs** | What did the system do over time? | Plain text or structured JSON | Developers, log search |
| **Diagnostic bundle** | What state were dependencies/processes in at failure? | Text/JSON, container logs, metrics snapshots, filtered configs | Incident investigators |

No single type replaces the others:

- XML structures data well for CI, yet rarely explains why a DB container was unready.
- HTML is easy to browse, yet not every CI tool parses HTML for analytics.
- Logs tell the story chronologically, yet are unreliable for test counts when output truncates.
- Diagnostics reveal runtime state, yet post-failure snapshots may differ slightly from the exact moment of failure.

### Test results differ from build results

A pipeline can fail due to:

1. Test assertion failures.
2. Unhandled exceptions outside assertions (test errors).
3. Conditional skips/aborts.
4. Compile, packaging, checkstyle, or lint failures before tests run.
5. Killed test JVMs, full runner disks/OOMs, or Docker daemon errors.
6. CI artifact upload/publish failures after tests finish.

**Never treat every build failure as a test failure.** Reports must preserve exit codes, failing stages/jobs, and the exact number of tests executed.

## 3. JUnit XML: a machine-readable format

"JUnit XML" refers to a family of XML report formats rather than a single rigid schema emitted identically by every runner. Maven Surefire, Gradle, JUnit Platform listeners, and CI publishers can differ in root elements, attributes, nesting, timestamps, and metadata.

### Abbreviated example

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite
    name="com.example.EnrollmentServiceIT"
    tests="3"
    failures="1"
    errors="0"
    skipped="1"
    time="2.417">
  <testcase
      classname="com.example.EnrollmentServiceIT"
      name="rejectsDuplicateEnrollment"
      time="0.221"/>
  <testcase
      classname="com.example.EnrollmentServiceIT"
      name="createsEnrollmentAndOutboxEvent"
      time="0.496"/>
  <testcase
      classname="com.example.EnrollmentServiceIT"
      name="waitsForProjection"
      time="1.700">
    <failure
        message="Expected projection row to exist"
        type="org.opentest4j.AssertionFailedError">
      expected row was absent after deadline
    </failure>
  </testcase>
</testsuite>
```

This illustrates structure only. Real XML may wrap multiple `<testsuite>` elements inside `<testsuites>`, and include `<properties>`, `<system-out>`, `<system-err>`, `<error>`, or `<skipped>`. Never write parsers assuming every report shares one exact root or attribute layout.

### Common fields

| Field | Meaning |
| --- | --- |
| `tests` | Number of test cases recorded in the suite |
| `failures` | Test cases with assertion failures |
| `errors` | Test cases ending in exceptions/errors per runner mapping |
| `skipped` | Skipped test cases |
| `time` | Reported execution duration, typically in seconds |
| `classname` | Test class or group identifier |
| `name` | Test case name |
| `failure` | Assertion failure message/stack trace |
| `error` | Non-assertion exception/error per report provider |
| `system-out` / `system-err` | Captured suite/test output depending on runner |
| `properties` | Runner metadata embedded in the report |

Test engines and CI tools may map aborted tests, assumptions, retries, or parameterized invocations differently. Inspect reports generated by the **exact plugin/provider/version** in your build.

### Why XML matters in CI

- CI aggregates pass/fail/skip counts without scraping console logs.
- Pipeline UIs render test names, failure messages, and stack traces.
- Builds can compare test durations over time.
- New tests, vanished tests, or sudden drops in test counts become visible.
- Flakiness history can be tracked when supported by the reporting system.

### XML does not guarantee completeness

If the JVM is killed abruptly or crashes before flushing reports, XML files may be absent or incomplete. CI must distinguish **missing reports** from "0 tests failed." When a build aborts abnormally, rely on console/build logs and runner diagnostics to explain missing reports.

## 4. Maven Surefire and Failsafe

Maven typically uses:

- **Surefire** for unit tests in the `test` phase.
- **Failsafe** for integration tests in phases/goals like `integration-test` and `verify`.

Default naming conventions typically match `*Test` for Surefire and `*IT` for Failsafe, though patterns are configurable. Never assume every `*IT` class ran just because a Maven build passed; check Failsafe execution logs and test counts.

### Common default report paths

```text
target/
  surefire-reports/
    TEST-com.example.SomeUnitTest.xml
    com.example.SomeUnitTest.txt
  failsafe-reports/
    TEST-com.example.EnrollmentApiIT.xml
    com.example.EnrollmentApiIT.txt
```

These common defaults can change via plugin configuration or multi-module layouts. CI should collect both `target/surefire-reports` and `target/failsafe-reports` when running both suites.

### Illustrative Failsafe configuration

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.2</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <reportsDirectory>
          ${project.build.directory}/failsafe-reports
        </reportsDirectory>
        <trimStackTrace>false</trimStackTrace>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Version `3.5.2` is illustrative; use the version pinned/managed by your project. `trimStackTrace=false` keeps fuller stack traces in reports while increasing artifact size; redaction before publishing remains essential if output may carry sensitive values.

### Invoke the right lifecycle

```bash
mvn -B clean verify
```

`verify` runs earlier phases in the lifecycle, including `integration-test` and Failsafe `verify` when bound properly. Invoking only `mvn integration-test` can bypass `verify`, where Failsafe evaluates results and fails the build. In multi-module builds, verify which modules/aggregators actually execute integration tests.

### Failures vs. errors in Failsafe

Failsafe defers failing the build until the `verify` phase so post-`integration-test` teardown steps still execute. Consequently, the console shows integration failures during `integration-test`, while Maven exits non-zero only at `verify`. This is intentional—never skip `verify` in CI.

### Text reports and XML

`.txt` files enable quick human scanning; XML feeds CI parsers. Keep text files alongside XML when console diagnostics help, and never count tests from text files when structured XML exists.

## 5. Gradle Test reports

Gradle's `Test` task typically produces:

```text
build/
  test-results/
    test/
      TEST-com.example.EnrollmentApiIT.xml
      binary/
  reports/
    tests/
      test/
        index.html
```

For custom tasks such as `integrationTest`, directories usually match the task name:

```text
build/test-results/integrationTest/
build/reports/tests/integrationTest/
```

Exact paths depend on task names, Gradle versions, project layout, and report configuration.

### Illustrative integrationTest task setup

```kotlin
val integrationTest by tasks.registering(Test::class) {
    description = "Runs integration tests."
    group = "verification"

    testClassesDirs = sourceSets["integrationTest"].output.classesDirs
    classpath = sourceSets["integrationTest"].runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTest)
}
```

This Gradle Kotlin DSL pattern assumes the `integrationTest` source set and its dependencies are already declared. Some projects use custom convention plugins for source sets and tasks. Ensure CI runs `check` or calls the integration task directly rather than running only `test`.

### Report configuration

```kotlin
tasks.withType<Test>().configureEach {
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

Property names vary slightly across Gradle APIs/versions; this snippet enables XML and HTML across `Test` tasks. Check your pinned Gradle version and inspect outputs after a real run.

### Gradle test logging

```kotlin
tasks.withType<Test>().configureEach {
    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging
            .TestExceptionFormat.FULL
        showStandardStreams = false
    }
}
```

`showStandardStreams=false` prevents flooding the console with all test stdout/stderr; log files can still be captured separately. If enabling streams to debug, enforce redaction and volume caps.

### Multi-project builds

Each subproject may emit reports under `subproject/build/...`. CI artifact globs must cover every module without picking up stale outputs from reused caches/workspaces. Running `clean` before builds or isolating output directories per build prevents stale reports.

## 6. Choosing the right report publisher for CI

CI pipelines usually pair a "publish test results" step reading JUnit XML with an "upload artifacts" step saving HTML, logs, and diagnostics.

| CI platform | Typical test result ingestion | Artifact storage |
| --- | --- | --- |
| GitHub Actions | Action/step parsing JUnit XML or test reporter | `upload-artifact` |
| GitLab CI | `artifacts:reports:junit` | `artifacts:paths` |
| Jenkins | `junit` pipeline step/plugin | `archiveArtifacts` |
| Azure Pipelines | `PublishTestResults` | `PublishBuildArtifacts`/Pipeline Artifacts |
| Buildkite | Test analytics/plugin or JUnit upload | Job artifacts |

Action/plugin names and syntax depend on CI versions. Never assume uploading XML as a generic artifact automatically populates test-result UIs; configure a dedicated **test result publisher**.

### Two distinct steps

1. **Publish test results:** CI parses XML to summarize outcomes.
2. **Upload artifacts:** CI stores XML, HTML, logs, and diagnostics for download and forensics.

Even if a publisher retains parsed results, keep raw files for forensics and debugging per retention policy.

## 7. GitHub Actions: publish XML and upload artifacts even when tests fail

A workflow typically runs:

1. Check out source.
2. Set up Java/build tool and dependency caches.
3. Execute unit and integration tests.
4. Publish JUnit XML.
5. Upload HTML, XML, logs, and diagnostics.

### Maven workflow example

```yaml
name: integration-tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  integration:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run verification
        run: mvn -B clean verify

      - name: Publish Surefire and Failsafe XML
        if: always()
        uses: dorny/test-reporter@v1
        with:
          name: Maven test results
          path: |
            **/target/surefire-reports/TEST-*.xml
            **/target/failsafe-reports/TEST-*.xml
          reporter: java-junit

      - name: Upload test reports and diagnostics
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-reports-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
            **/target/diagnostics/**
            **/target/test-logs/**
          if-no-files-found: warn
          retention-days: 14
```

This workflow is illustrative; adjust action versions per organizational security policy. `if: always()` lets publish/upload run after normal test step failures; however, if the workflow is force-cancelled or the runner dies, artifact creation/upload is not guaranteed. If `always()` risks delaying cancelled runs unnecessarily, adjust conditions to skip on cancellation where policy requires.

### Why put publishers after test steps?

Publishers must run after XML reports are written. Placing them earlier yields missing-file errors. `if: always()` cannot conjure reports from a crashed test process; it merely allows downstream steps to execute after a non-zero exit code.

### Never share one artifact name across matrix jobs

When workflows use Java/DB/shard matrices, give each job a unique artifact name (e.g., embedding matrix labels) or use an intentional merge strategy. Writing all jobs to the same artifact name causes collisions or mixes results untraceably.

## 8. GitLab CI: test reports and artifact paths

GitLab separates `artifacts:reports:junit` (for displaying test results) from `artifacts:paths` (for downloadable files).

### Example

```yaml
integration-tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn -B clean verify
  artifacts:
    when: always
    expire_in: 14 days
    reports:
      junit:
        - "**/target/surefire-reports/TEST-*.xml"
        - "**/target/failsafe-reports/TEST-*.xml"
    paths:
      - "**/target/surefire-reports/"
      - "**/target/failsafe-reports/"
      - "**/target/diagnostics/"
      - "**/target/test-logs/"
```

Exact glob and report behavior varies by GitLab version and runner. Verify nested multi-module paths are captured in live pipelines. `when: always` retains artifacts when scripts fail, provided the runner stays alive.

### Gradle projects

Switch the image/command to Gradle and adjust paths:

```yaml
script:
  - ./gradlew clean check
artifacts:
  when: always
  reports:
    junit:
      - "**/build/test-results/**/*.xml"
  paths:
    - "**/build/reports/tests/"
    - "**/build/test-results/"
    - "**/build/diagnostics/"
```

When unit and integration tests use separate Gradle tasks, outputs sit in separate directories. Globs must cover both without gathering stale reports from reused workspaces.

## 9. Jenkins: JUnit publisher and archive artifacts

In a Jenkins Pipeline:

```groovy
pipeline {
    agent any
    stages {
        stage('Verify') {
            steps {
                sh 'mvn -B clean verify'
            }
        }
    }
    post {
        always {
            junit(
                testResults: '**/target/surefire-reports/TEST-*.xml,**/target/failsafe-reports/TEST-*.xml',
                allowEmptyResults: false
            )
            archiveArtifacts(
                artifacts: '**/target/diagnostics/**,**/target/test-logs/**,**/target/failsafe-reports/**',
                allowEmptyArchive: true
            )
        }
    }
}
```

This requires Jenkins Pipeline/JUnit plugins and a compatible agent shell. Setting `allowEmptyResults: false` flags missing XML explicitly instead of silently reporting zero errors. For pipelines with stages intentionally skipping tests, configure publishers per stage rather than allowing empty results everywhere.

`post { always { ... } }` executes whenever the pipeline reaches `post`, yet cannot collect artifacts if the agent/container dies or loses its workspace beforehand.

## 10. Rules for artifact paths and filenames

Every artifact should answer **which build, which task, and which test execution produced it**.

### Suggested structure

```text
artifacts/
  <run-id>/
    <commit-sha>/
      <module>/
        <task>/
          <shard>/
            junit/
            html/
            logs/
            diagnostics/
```

You do not need to move Maven/Gradle outputs physically into this layout. You can keep native workspace paths and encode equivalent identifiers into artifact names and metadata.

### Metadata to attach

| Metadata | Example | Purpose |
| --- | --- | --- |
| Build/run ID | `ci-94821` | Correlate jobs and artifacts |
| Commit SHA | `a1b2c3d` | Pin exact source |
| Branch/PR | `feature/enrollment` | Identify change context |
| Module | `integration-test` | Pin project/subproject |
| Task/phase | `failsafe` / `integrationTest` | Distinguish suites |
| Shard/fork | `shard-2`, `fork-1` | Trace concurrency scope |
| Runner image | `ubuntu-24.04`, JDK 21 | Capture runtime environment |
| Database/broker image | PostgreSQL/Kafka tag | Reproduce dependencies |
| Test tags/profile | `integration`, `postgres` | Know which subset executed |
| Start/end timestamps | UTC ISO-8601 | Compute durations and timelines |

Place metadata in CI environments, test report properties, or small manifests. Never record environment secrets or raw environment dumps inside manifests.

### Prevent report overwrites

Two JVM forks can run the same class or test method. If a custom extension writes to a static path like `diagnostics/EnrollmentApiIT.txt`, one fork overwrites the other. Generate unique filenames using run ID, fork ID, and test invocation ID, or assign each process its own output directory. Never rely solely on low-resolution timestamps as unique keys.

### Prevent stale reports

When workspaces are reused and a new run skips a test task, globs can accidentally upload leftover XML from the prior run. Run `clean`, isolate output directories per build, or wipe report folders before execution. CI must distinguish fresh reports from cached or restored ones.

## 11. Logs: telling the story chronologically

Logs should help answer:

- Which requests/tests started and finished?
- Which dependencies did the service call?
- Were containers, listeners, and connection pools ready?
- At which step did timeouts hit?
- Where were exceptions thrown, translated, retried, or swallowed?
- Did test cleanup finish?

### Structured logging

Illustrative JSON log event:

```json
{
  "timestamp": "2026-12-12T08:14:22.483Z",
  "level": "ERROR",
  "service": "enrollment-api",
  "event": "projection_wait_timeout",
  "testRunId": "ci-94821",
  "testId": "EnrollmentProjectionIT.waitsForProjection",
  "correlationId": "it-7f3d",
  "eventId": "event-3a91",
  "dependency": "postgres",
  "durationMs": 5000,
  "exception": "ConditionTimeoutException"
}
```

This schema is illustrative, not mandatory. Important fields:

- Timezone-aware timestamps (usually UTC) for aligning timelines across services.
- Level and event name for filtering.
- Test/build/run identities to pinpoint executions.
- Correlation/event IDs linking HTTP → service → DB/outbox → broker → consumer.
- Dependency and duration to narrow scope.
- Sanitized exception types and messages.

### MDC and correlation IDs

SLF4J MDC can attach `testRunId`, `testId`, and `correlationId` to every log line on the active thread. With async executors, MDC does not automatically propagate to workers; configure an appropriate `TaskDecorator`/context propagator and clear MDC afterward so subsequent tests do not inherit stale IDs.

Never stuff full test inputs or tokens into MDC. Stick to non-sensitive identifiers safe for logs/traces (though not necessarily suited as metric labels due to high cardinality).

### Log levels

| Level | Use for |
| --- | --- |
| ERROR | Unhandled failures, test/runtime errors |
| WARN | Retries, near-threshold timeouts, degraded dependencies |
| INFO | Key lifecycle milestones: container ready, migrations done, test workflow steps |
| DEBUG | SQL categories, sanitized request/response metadata, detailed test flow |
| TRACE | Deep diagnostics, enabled selectively due to extreme volume |

In CI, `DEBUG`/`TRACE` can bloat logs and expose payloads. Enable them per module/test during investigations rather than suite-wide by default.

### Console logs and file logs

Console output suits stage-level progress and failure summaries. Log files capture module/test detail, provided files are flushed, closed, and uploaded on failure. When logs live only inside a container's filesystem, copy them to the workspace before the container is destroyed.

### Do not rely on test stdout alone

Test runners capture stdout/stderr per suite into XML/HTML, whereas application logs flow through dedicated logging frameworks. Configure both as needed without duplicating identical output across multiple files and inflating artifact sizes.

## 12. Diagnostic bundles: capturing dependency and runtime state

When an integration test times out, stack traces alone rarely suffice. A solid diagnostic bundle preserves **a selective snapshot** of dependencies right around failure.

### Components to consider

| Component | Useful data | Avoid collecting |
| --- | --- | --- |
| Test JVM | Java version, heap usage, thread dumps when needed | Default heap dumps on every failure |
| Spring TestContext | Context ID, active profiles, startup exception/cause | Full environment/property sources containing secrets |
| PostgreSQL | `pg_stat_activity`, `pg_locks`, version, container logs | Full production-like table dumps |
| HikariCP | Active/idle/total/waiting counts, pool name, filtered config | JDBC URLs containing credentials |
| Kafka | Topic partitions, group assignment/lag, broker logs | Payloads containing personal data |
| RabbitMQ | Ready/unacked queue depth, consumer count, broker logs | Unnecessary message bodies |
| Redis | Filtered ping/info, test-scoped key namespaces | `DUMP` of all keys or entire caches |
| WireMock | Filtered request journal, stub/scenario IDs | `Authorization` headers or body secrets |
| HTTP client | Acquire/connect/response timeouts, pool metrics | Raw auth tokens and full request headers |
| CI runner | OS/image, CPU/memory/disk, exit code, shard/fork | Host credentials or environment secrets |

Do not capture everything on every run. Collect lightweight diagnostics on every failure; pull thread dumps, broker admin snapshots, or detailed queries only when signals warrant them.

### Run manifest

```json
{
  "schemaVersion": 1,
  "runId": "ci-94821",
  "commit": "a1b2c3d",
  "module": "integration-test",
  "task": "failsafe",
  "shard": "2-of-4",
  "fork": "1",
  "javaVersion": "21",
  "runner": "ubuntu-24.04",
  "database": "postgres:16-alpine",
  "startedAt": "2026-12-12T08:00:00Z",
  "finishedAt": "2026-12-12T08:06:12Z",
  "result": "failed",
  "failedTests": 1,
  "diagnostics": [
    "postgres/pg-stat-activity.txt",
    "hikari/pool-metrics.json",
    "containers/postgres.log"
  ]
}
```

A manifest is a small index linking artifacts. Use UTC timestamps and a schema version so the format can evolve. Avoid embedding entire runtime configs/environments; image/tag names, profiles, and key IDs usually suffice.

## 13. PostgreSQL and HikariCP: timeout diagnostics

When a repository call times out, distinguish:

- Failure to borrow a connection from the Hikari pool.
- Connection acquired yet blocked on a row/table lock.
- Slow query due to query plan or data volume.
- Unready or disconnected PostgreSQL container.
- Rolled-back transaction or closed connection.

### Hikari pool metrics

Capture a snapshot via MXBean:

```java
HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();

Map<String, Object> snapshot = Map.of(
    "poolName", dataSource.getPoolName(),
    "active", pool.getActiveConnections(),
    "idle", pool.getIdleConnections(),
    "total", pool.getTotalConnections(),
    "awaiting", pool.getThreadsAwaitingConnection()
);
```

This snapshot works only when the datasource is genuinely Hikari and initialized. Counters can shift immediately after reading; include a timestamp and never treat the snapshot as transactionally consistent.

### Active PostgreSQL sessions and locks

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    left(query, 500) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
```

This query illustrates inspecting session state in test environments. `pg_stat_activity` visibility depends on database roles/permissions; `query` can expose literals or sensitive fields, so keep filtered excerpts or omit query text if unneeded.

You can inspect lock waits via `pg_locks` joined with `pg_stat_activity`, without assuming every lock row is a blocker. Tailor PostgreSQL diagnostics to your version and permissions.

### While the container is still alive

Testcontainers exposes container logs via its API only while the resource exists. Capture logs before stopping/removing containers, or attach a streaming log consumer from startup. Once extensions stop the container, calling `getLogs()` may fail.

### Minimal PostgreSQL bundle

```text
diagnostics/
  postgres/
    version.txt
    pg-stat-activity.txt
    pg-locks.txt
    container.log
  hikari/
    pool-metrics.json
```

Never export the entire database. When schema/data dumps are needed to reproduce issues, produce **test-only** dumps bounded in size, scrubbed of PII/secrets, and short-lived.

## 14. Kafka and RabbitMQ diagnostics

### Kafka

When a consumer misses events, useful questions include:

1. Did producer `send` succeed and get acknowledged?
2. To which topic, partition, and offset was the event written?
3. How many partitions and what retention/config does the topic have?
4. Did the consumer group join, and which member owns which partition?
5. What are the committed offset and current lag?
6. Is the consumer paused, timing out polls, hitting deserialization errors, or throwing handler exceptions?

Diagnostics can save:

```text
kafka/
  topic-description.json
  consumer-group-description.json
  consumer-lag.json
  broker.log
  test-probe-events.json
```

Save only event IDs, keys, partitions, offsets, and masked payloads where needed. Consumer group metadata can vanish once consumers leave the group, so snapshot while containers and clients remain active.

### RabbitMQ

In RabbitMQ, distinguish:

- Ready messages sitting in the queue.
- Unacknowledged/in-flight messages.
- Consumer counts and prefetch limits.
- Publisher confirms/nacks.
- Redelivery and dead-letter routing.
- Channel/connection closures and broker alarms.

```text
rabbitmq/
  queue-stats.json
  consumer-stats.json
  broker.log
  topology.json
```

Zero queue depth does not prove consumers finished processing if messages sit unacknowledged. Record ready counts, unacked counts, consumer states, and the business DB oracle.

### When to grab broker logs

Capture broker logs when startup, topology setup, auth/connections, resource alarms, or protocol errors are implicated. Avoid dumping full broker logs on passing runs; on failures, cap file size/time window to prevent bloated artifacts.

## 15. Testcontainers: capture logs and metadata before resources vanish

Testcontainers brings real dependencies to CI, yet container lifecycles often terminate when a test, class, or suite closes. Capturing diagnostics only after the whole suite ends may find containers already deleted.

### Selective container log capture

Illustrative helper:

```java
static void writeContainerDiagnostics(
        GenericContainer<?> container,
        Path output
) throws IOException {
    Files.createDirectories(output.getParent());
    Files.writeString(
        output,
        "containerId=" + container.getContainerId() + System.lineSeparator()
            + "image=" + container.getDockerImageName()
            + System.lineSeparator()
            + container.getLogs()
    );
}
```

Invoke this while the container is running and before stop. `getLogs()` can return lengthy output; bound by time or bytes, or stream to files for verbose containers. Never dump env vars or full container inspect metadata containing passwords or tokens.

### Capturing on test failure

Integrate the helper with JUnit `TestWatcher`, extension callbacks, or `@AfterEach` aligned with container lifetimes. Check callback ordering against the Testcontainers extension and container scopes:

- Method-scoped containers may already be stopped before other callbacks depending on extension ordering.
- Static class-scoped containers usually survive until class end, not suite end.
- Singleton containers have dedicated lifecycles whose owner must never let random tests stop them.

To guarantee log capture before shutdown, coordinate lifecycle/extension ordering explicitly or attach log consumers at container startup.

### Diagnostics must never alter test outcomes

If `getLogs()` or writing diagnostic files fails, record it as a **secondary diagnostic failure** while preserving the original test failure. Never let logging/upload errors mask the primary assertion failure. Log clearly that the diagnostic collector failed and which file could not be created.

## 16. JUnit extensions: capturing details on test failure

JUnit Jupiter provides `TestWatcher` to observe test outcomes. An extension can invoke a diagnostic collector whenever a test fails.

```java
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.TestWatcher;

class FailureDiagnosticsExtension implements TestWatcher {

    private final DiagnosticCollector collector;

    FailureDiagnosticsExtension(DiagnosticCollector collector) {
        this.collector = collector;
    }

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause
    ) {
        try {
            collector.capture(
                context.getUniqueId(),
                context.getDisplayName(),
                cause
            );
        } catch (Exception diagnosticFailure) {
            // Never replace the original failure with a diagnostic capture error.
            System.err.println(
                "Could not capture test diagnostics: "
                    + diagnosticFailure.getClass().getSimpleName()
            );
        }
    }
}
```

`DiagnosticCollector` is a project-defined test/app helper. This example does not assume every diagnostic remains accessible inside the callback: dependencies or contexts may already have closed. For data that must be captured prior to teardown, use appropriate lifecycle callbacks or streaming log consumers.

### Registering the extension

When an extension needs a `DiagnosticCollector` configured per CI run, register an instance via `@RegisterExtension` as shown in Section 17. If using `@ExtendWith`, the extension needs a constructor JUnit can invoke or an explicit parameter resolver/extension store—never assume JUnit injects arbitrary constructors automatically.

Never spin up a second Spring context inside a watcher just to read metrics; that invites new errors and skews diagnostics.

### TestWatcher does not replace test result XML

`TestWatcher` enriches context, while the JUnit engine and build plugin remain responsible for standard result reports. Never write a custom non-standard XML report expecting CI to treat it as official JUnit XML. Emit diagnostic files alongside standard reports.

## 17. Writing per-invocation diagnostic files

If multiple tests or forks write to one file, data overwrites or interleaves. Derive filenames from sanitized run IDs, shards/forks, and test unique IDs.

### Naming convention

```text
diagnostics/
  run-ci-94821/
    shard-2/
      fork-1/
        EnrollmentProjectionIT-waitsForProjection-<id>.json
        EnrollmentProjectionIT-waitsForProjection-<id>.log
```

Never drop raw JUnit unique IDs directly into filesystem paths: they contain separators, long display names, and parameter values. Use a short hash of the unique ID as a suffix paired with sanitized class/method names for readability.

### Structured collector

```java
record TestFailureDiagnostic(
    String runId,
    String testUniqueId,
    String displayName,
    String exceptionType,
    String message,
    Instant capturedAt
) {}

final class DiagnosticCollector {
    private final Path root;
    private final String runId;

    DiagnosticCollector(Path root, String runId) {
        this.root = root;
        this.runId = runId;
    }

    void capture(
            String uniqueId,
            String displayName,
            Throwable failure
    ) throws IOException {
        String safeName = sanitize(displayName);
        String suffix = shortHash(uniqueId);
        String shard = System.getenv().getOrDefault("CI_SHARD", "local");
        String fork = System.getenv().getOrDefault("CI_FORK", "0");
        Path target = root.resolve(runId)
            .resolve(sanitize(shard))
            .resolve(sanitize(fork))
            .resolve(safeName + "-" + suffix + ".json");

        Files.createDirectories(target.getParent());
        TestFailureDiagnostic diagnostic =
            new TestFailureDiagnostic(
                runId,
                uniqueId,
                displayName,
                failure.getClass().getName(),
                redact(failure.getMessage()),
                Instant.now()
            );
        writeJsonAtomically(target, diagnostic);
    }
}
```

`sanitize`, `shortHash`, `redact`, and `writeJsonAtomically` are illustrative helpers to implement with your project's JSON/IO libraries. Writing atomically (temporary file followed by atomic move) prevents half-written artifacts if the process dies mid-write. Avoid serializing entire `Throwable` graphs or arbitrary stack frames if they might embed sensitive tokens/URLs; sanitized stack traces belong in standard test reports.

### Proper instance registration

```java
class EnrollmentProjectionIT {
    @RegisterExtension
    final FailureDiagnosticsExtension diagnostics =
        new FailureDiagnosticsExtension(
            new DiagnosticCollector(
                Path.of("target", "diagnostics"),
                System.getenv().getOrDefault("CI_RUN_ID", "local")
            )
        );
}
```

Ensure `@RegisterExtension` is imported and the matching constructor exists. When multiple test instances of a class are created, choose static vs. instance extension lifecycle intentionally and ensure thread safety if callbacks run concurrently. Separate output directories by fork/shard to prevent cross-process collisions.

## 18. Aggregating reports across modules, forks, and shards

A distributed build can generate many XML reports:

```text
Shard 1:
  module-api/target/failsafe-reports/*.xml
  module-persistence/target/failsafe-reports/*.xml

Shard 2:
  module-api/target/failsafe-reports/*.xml
  module-messaging/target/failsafe-reports/*.xml
```

Never copy all files into one flat folder assuming filenames are unique. Two forks can emit identically named `TEST-com.example.SomeIT.xml` files; a flat copy overwrites one with the other.

### Preserve namespaces before merging

```text
merged-input/
  shard-1/
    module-api/
      TEST-com.example.SomeIT.xml
  shard-2/
    module-api/
      TEST-com.example.SomeIT.xml
```

Keep original relative paths inside artifacts or prefix shard/module identifiers before merging. If the CI publisher accepts multiple globs/paths, point it at every namespace. If merging into a single report is required, use tooling aware of the exact XML schema and verify no test identifiers collide.

### Duplicate test names

JUnit XML may use `classname` + `name` or provider-specific IDs. Parameterized tests, repeated tests, and retries can produce identical or differently encoded names. When aggregating:

- Retain shard/fork metadata for traceability.
- Never deduplicate solely by display name.
- Distinguish a retried test execution from two valid distinct invocations.
- Explicitly document whether aggregated reports show the union across shards or only the latest attempt.

### Aggregation must preserve failures

If one shard fails while three pass, the aggregate report must preserve the failure. Never merge with "last writer wins" or keep only the greenest report. If a shard is missing its report, surface it as incomplete/unknown rather than counting it as a pass.

## 19. Test timing and flaky-test reporting

Test durations help catch regressions and slow tests, yet a slow run must not be confused with a logic error.

### Metrics to track

| Metric | Meaning | How it is used |
| --- | --- | --- |
| Suite duration | Total job/task elapsed time | Track CI throughput |
| Test duration | Time per invocation | Spot abnormally slow tests |
| Queue/wait duration | Waiting on executors, DB pools, or brokers | Separate wait time from execution |
| Container startup duration | Time until dependencies are ready | Distinguish Docker startup from test logic |
| Retry count | Reruns triggered by failure | Spot flaky candidates |
| Failure rate | Historical failure ratio | Prioritize investigations |
| Missing report rate | Jobs producing no XML | Catch process/infra crashes |

### Flaky tests are never ignorable tests

A test passing on retry must still be recorded as **flaky/retried**, never rewritten into a clean pass. Reruns help confirm intermittent failures, yet can mask:

- Race conditions.
- Shared fixture contamination.
- Dependency startup/readiness races.
- Clock/timing assumptions.
- Cumulative resource leaks.
- Data races surfacing only under parallel load.

### Controlled retry workflow

1. Preserve the first-attempt result and failure details.
2. If policy permits, rerun only the failing test/shard within a strict retry cap.
3. Link retry results to the exact run ID and attempt number.
4. If the retry passes, flag the test as a flaky candidate and open an investigation.
5. If the retry fails, preserve the second failure and its artifacts.
6. Never retry indefinitely until the pipeline turns green.

Policy may allow merging when a known flake is formally quarantined/tracked, yet must never erase the original failure evidence.

### Duration analysis

Compare test durations across builds using the same runner class, JDK, and dependency images. Never compare a cold-start runner against a warm-cache runner and claim a regression. Track p50/p95 across runs instead of single samples.

### Never use absolute timing as a correctness oracle

Integration tests should assert timeouts/deadlines per contract and observable state—never "must finish under 100 ms" on shared CI runners. Performance budgets belong in dedicated benchmark/load tests inside controlled environments.

## 20. Protecting secrets and personal data in artifacts

JUnit XML, stack traces, application logs, and container logs can expose sensitive information:

- JDBC URLs/usernames/passwords or Redis/Kafka credentials.
- `Authorization` headers, bearer tokens, cookies, session IDs.
- Request/response payloads containing emails, names, grades, or learner records.
- SQL bind values and exception messages echoing user details.
- Environment variables, Docker inspect output, or command lines carrying secrets.

**Artifacts persist and may be downloaded by many team members.** Treat them as access-controlled data, not harmless scratch files.

### Redaction rules

1. Avoid logging credentials/tokens in the first place unless essential.
2. Mask headers such as `Authorization`, `Cookie`, and `Set-Cookie` before writing request/response logs.
3. Use synthetic data in integration tests; never copy production learner data into CI.
4. Mask emails, phones, and IDs if they could identify real individuals.
5. Filter JDBC URLs, env vars, and Docker inspect outputs.
6. Keep useful stack traces while scrubbing exception messages and SQL parameters.
7. Scan artifacts with secret scanners when available in your pipeline.

### Example sanitized request log

```text
POST /api/enrollments
Authorization: [REDACTED]
Cookie: [REDACTED]
X-Correlation-Id: it-7f3d
Content-Type: application/json

{"userId":"test-user-42","courseId":"test-course-9"}
```

This payload uses synthetic IDs. When tests must handle sensitive payloads, omit request bodies or log a summary containing only non-sensitive diagnostic fields.

### CI masking alone is insufficient

CI log masking filters console output yet rarely catches encoded, split, or serialized secrets inside XML, HTML, or container logs. Apply redaction **before writing or uploading artifacts**, backed by access controls and retention limits.

### Never upload heap dumps by default

Heap dumps can hold credentials, tokens, request bodies, and sensitive object graphs. Capture them only for targeted investigations with restricted access, encryption if supported, and short retention—never in standard PR artifacts.

## 21. Artifact retention, size limits, and access controls

Keeping artifacts forever inflates storage costs, expands leak surfaces, and buries useful signals. Deleting them too quickly destroys evidence needed to debug flaky failures.

### Retention by artifact type

| Artifact | Suggested retention | Rationale |
| --- | --- | --- |
| JUnit XML | Per CI policy, long enough to trace regressions | Small, needed for test history |
| HTML report | Same as XML or shorter | Easily regenerated from XML/builds |
| Application logs | Short/medium based on sensitivity and cost | Can grow large |
| Container logs | Keep for failed/retried runs; shorter on success | Crucial for dependency bugs |
| Thread dumps | Only on failures/timeouts needing triage | May expose sensitive state |
| DB snapshots/dumps | Shortest, restricted access | Can hold bulky data |
| Heap dumps | Only when approved for investigation | Huge and highly sensitive |

Exact day counts depend on organizational compliance, budgets, and CI platform—no universal number applies everywhere.

### Size caps

- Cap log megabytes per test/run.
- Tail container logs around failure windows instead of archiving full history.
- Keep stack traces in standard reports rather than repeating them across files.
- Enable `DEBUG`/`TRACE` only on targeted suites/tests.
- Compress text/JSON/HTML where artifact storage supports it.
- Emit a summary noting which diagnostics were truncated.

### Artifact access

Restrict artifact downloads to users authorized to view source/test data. Untrusted fork PRs must never receive secrets just to upload logs. Never execute scripts embedded inside untrusted artifacts or test payloads in privileged CI jobs.

### Manifests must disclose missing data

If size caps truncate container logs, record it in the manifest:

```json
{
  "path": "containers/postgres.log",
  "captured": true,
  "truncated": true,
  "maxBytes": 1048576
}
```

Missing diagnostics due to permission or disk errors must also be noted clearly—never emit fake empty files claiming capture succeeded.

## 22. Diagnosing by failure type

### Assertion failure

Signals: XML contains `<failure>` and an assertion message. Inspect expected vs. actual values, fixtures, SQL/broker oracles, and contracts. HTML reports jump quickly to stack traces; logs and diagnostics supply state at that moment.

### Test error/exception

Signals: XML contains `<error>` or provider-mapped exceptions. Inspect the exception chain, Spring context startup, dependency clients, setup/teardown, and suppressed exceptions.

### Skipped/aborted

Signals: `<skipped>` or test engine assumption/abort records. Check conditions, tags, profiles, and platform assumptions to verify critical tests were not skipped accidentally in CI.

### Infrastructure failure

Signals:

- Missing XML or incomplete reports.
- Container startup or health-check timeouts.
- Docker daemon or resource-limit failures.
- Runner OOM, full disk, or killed processes.
- Artifact upload or test publisher failures.

Inspect CI job logs, runner metadata, container startup logs, and exit codes. Never rewrite test assertions if the test never ran.

### Test timeout

Locate the last logged progress marker or correlation ID:

```text
08:14:17.100 test started
08:14:17.220 request accepted
08:14:17.310 transaction began
08:14:17.350 outbox row committed
08:14:17.410 Kafka send acknowledged
08:14:17.520 consumer assigned partition 1
08:14:22.520 projection wait timed out
```

This timeline narrows the search across producer, broker, and consumer. Where markers are missing, add targeted boundary logs instead of flipping `TRACE` on globally.

### Missing report files

Never assume "the suite had zero failures." Check:

1. Was the test task actually invoked?
2. Did test discovery match classes?
3. Did the JVM crash or get killed before flushing?
4. Did the output directory change per task/module?
5. Did an unexpected `clean` wipe outputs before upload?
6. Do artifact globs match exact paths and casing?
7. Did the publisher run after the test step rather than before?

## 23. CI failure triage workflow

```mermaid
flowchart TD
    A["CI job failed"] --> B{"JUnit XML exists?"}
    B -->|No| C["Inspect build/runner/container startup logs"]
    B -->|Yes| D["Read suite + testcase failure/error/skip"]
    D --> E["Open HTML report and stack trace"]
    E --> F["Find testRunId / correlationId in logs"]
    F --> G["Read diagnostics: DB, pool, broker, containers"]
    G --> H{"Infrastructure, product, or test isolation?"}
    H -->|Infrastructure| I["Fix runner/dependency readiness; retain evidence"]
    H -->|Product| J["Reproduce with exact test and committed state"]
    H -->|Test isolation/flaky| K["Inspect shared fixtures, timing, parallelism"]
    I --> L["Run targeted verification"]
    J --> L
    K --> L
    L --> M["Keep original and retry reports linked"]
```

### Order for reading artifacts

1. Open the job summary and exit code to see which stage failed.
2. Read the test publisher summary for failed/error/skipped counts and missing suites.
3. Open raw XML for failing testcases, messages, stack traces, and durations.
4. Open the HTML report for class/suite context and execution details.
5. Search logs by test ID and correlation ID.
6. Inspect diagnostics for the specific dependency instead of reading the whole bundle blindly.
7. Compare against the latest green build, runner/JDK/container image, and shard.
8. If retried, link the new attempt back to the first failure.

### Never fix bugs based on a single artifact

For example, Hikari `active=max` in a snapshot is often a symptom, not the root cause. A timeline is needed to see which transaction holds connections and whether a row lock or remote call blocks it. Likewise, a Kafka lag snapshot of 0 does not prove events were processed if the consumer group just left or offset metadata shifted.

## 24. Build logs and test diagnostics need shared correlation

A helpful convention:

```text
CI_RUN_ID       = ci-94821
CI_JOB_ID       = integration-2
CI_SHARD        = 2-of-4
TEST_RUN_ID     = ci-94821-integration-2
TEST_UNIQUE_ID  = [engine unique id, stored in report/log]
CORRELATION_ID  = it-7f3d
EVENT_ID        = event-3a91
```

Each ID plays a distinct role:

- `CI_RUN_ID`: overall build/pipeline run.
- `CI_JOB_ID`: specific job or task.
- `CI_SHARD`: partitioned slice of the suite.
- `TEST_RUN_ID`: specific test execution instance.
- `TEST_UNIQUE_ID`: JUnit invocation identity.
- `CORRELATION_ID`: links request and service logs.
- `EVENT_ID`: links producer, outbox, broker, and consumer side effects.

Never collapse all of these into one ID if it erases invocation granularity. Never use unbounded correlation IDs as metric labels.

### Manifest files and report properties

If build plugins support embedding report properties, attach stable metadata like build ID, Java version, module, and shard—or use a separate manifest. Either way, keep secret environment variables out. Preserve original JUnit XML untouched rather than post-editing plugin output in ways that risk breaking schemas or CI parsers.

## 25. HTML reports: reading results as a human

HTML reports let investigators view the whole suite and drill from summaries down to individual testcases. Gradle's `Test` task generates HTML reports by default. In Maven, use the Surefire/Failsafe report plugin or a CI test reporter configured for your project lifecycle.

### What a good HTML report shows

- Total tests, failures, errors, and skipped/aborted counts.
- Specific packages, classes, test methods, or invocations.
- Per-test and total suite durations.
- Failure messages and stack traces.
- Associated output when supported by the runner.
- Links back to module/task/source context when integrated with CI.

### HTML does not replace XML

HTML excels for human browsing; XML excels for machine parsing and CI aggregation. Uploading only HTML leaves CI test summaries blank. Keeping only XML leaves engineers with a rougher experience exploring large suites.

### Maven HTML reports

The Maven Surefire Report Plugin builds HTML from previously generated XML reports (e.g., running its `report-only` goal post-test or binding to the `site` lifecycle). Ensure it reads both Surefire and Failsafe directories so a unit-only HTML report isn't mistaken for the full integration suite.

### Gradle HTML reports

In Gradle, each `Test` task emits its own HTML report. `test` and `integrationTest` produce two reports in separate directories. Upload both and label artifacts/summaries clearly by task.

## 26. Verifying report completeness

A pipeline must verify that reports were generated and accurately reflect the suite—an upload glob alone is insufficient.

### Minimum checks

1. Do XML files exist after the test task runs?
2. Do the XMLs parse cleanly and contain suites/testcases?
3. Does the executed test count match expectations for the suite/tag/module?
4. Did any expected suite vanish compared to prior builds?
5. Were stale reports from workspace reuse/caching uploaded by mistake?
6. Does the publisher show accurate failure, skip, and error counts?
7. Do HTML reports match the right tasks and modules?
8. If a shard fails before emitting XML, does CI explicitly report missing reports?

### Avoid brittle repository-wide fixed test counts

Test counts shift as parameterized inputs or tags change. To guard against empty discovery, verify **minimum thresholds per suite/module/tag** and review deliberate changes. Avoid hardcoding a single global repo count that breaks PRs whenever someone validly adds or removes a test.

### Empty reports vs. missing reports

Valid XML containing zero test cases indicates test discovery found nothing. Absent XML indicates the task never ran, the process crashed, report paths changed, or the publisher ran prematurely. Distinguish both clearly in CI summaries.

### Never parse XML with regex

XML features nested elements, escaping, CDATA, multiple suites, and provider-specific formats. Use a real XML parser or publisher, handle malformed inputs, and disable XXE/external entity resolution in custom aggregators; test against large and truncated XMLs.

## 27. Logs when test processes crash or time out

When a test process crashes, `@AfterEach`, `TestWatcher`, and shutdown hooks may never run. Collecting diagnostics solely at test end loses vital evidence.

### Log progress markers at boundaries

In complex flows, emit concise markers:

```text
test.started
container.postgres.ready
spring.context.ready
fixture.committed
http.request.sent
outbox.row.visible
kafka.publish.acknowledged
consumer.partition.assigned
projection.committed
test.completed
```

Use structured logs, span events, or test diagnostics. Avoid logging every SQL query or full request body; include run/test/correlation IDs and timestamps on each marker.

### Thread dumps for timeouts

Thread dumps help diagnose:

- JUnit threads blocked on `Future`s or latches.
- Saturated executor thread pools.
- Slow Hikari connection acquisitions.
- Spring context startup deadlocks.
- Blocked Reactor event loops.

Capture bounded thread dumps and protect the files, since stack frames and local state can leak sensitive details. Capturing a couple of spaced snapshots shows whether threads are progressing or stuck; never use `sleep` inside test logic for this—diagnostics stay outside assertions.

### Runner/OS diagnostics

If a process is `OOMKilled` or the runner runs out of disk, XML may remain unflushed. Collect:

- Exit codes/signals and CI cancellation reasons if available.
- Memory and disk usage summaries.
- Docker daemon/container exit states.
- JVM crash files (`hs_err`) if present.
- Build daemon/test worker logs.

Never upload whole filesystems or arbitrary host logs by default; extract only needed, authorized data.

## 28. Distinguishing test logs, application logs, and dependency logs

| Source | Examples | Owner | How collected |
| --- | --- | --- | --- |
| JUnit/build logs | Test started, assertion failed | Test runner/build tool | XML, HTML, console, worker logs |
| Application logs | Controller, service, consumer | Spring Boot app | Logback/Log4j2 output |
| Database logs | SQL errors, startup, locks | PostgreSQL container | Container logs + selected SQL diagnostics |
| Broker logs | Kafka/Rabbit protocol, startup | Broker container | Container logs/admin metadata |
| Mock server logs | WireMock request matching | Test fixture | Request journal/stub IDs |
| CI runner logs | Job lifecycle, cancellation | CI platform | Job logs/runner metadata |

During a failure, one source can stay silent while another holds the smoking gun. For instance, app logs show the producer called `send`, Kafka broker metadata shows which partition received it, and consumer DB state proves whether the business effect committed.

### Synchronized timestamps

Prefer UTC ISO-8601 with millisecond/microsecond precision. When containers and runners have differing clocks, log timestamps from a single host clock where possible or lean on sequence/correlation metadata. Never infer strict causal order across separate machines solely from wall-clock timestamps if clock skew is possible.

## 29. CI summaries: turning artifacts into clear next actions

A good CI job does more than attach dozens of zip files—it renders a concise summary pointing developers straight to the right files.

### Illustrative summary

```text
Integration test results
-----------------------
Run:       ci-94821 / attempt 2
Commit:    a1b2c3d
Shard:     2 of 4
Task:      Maven Failsafe

Tests:     418
Passed:    414
Failed:      2
Errors:      1
Skipped:     1
Duration:  06m 12s

Failed:
  EnrollmentApiIT.rejectsDuplicateEnrollment
  KafkaProjectionIT.appliesEventAfterCommit

Error:
  SpringContextIT.startsPostgresBackedContext

Artifacts:
  junit/       XML source reports
  html/        human-readable report
  logs/        test + application logs
  diagnostics/ postgres, hikari, kafka, containers
```

Compute numbers strictly from the run/shards' actual reports—never from ad-hoc log lines that disappear on crashes. When publishers merge error/skip categories differently, document the provider mapping without mis-summing.

### Summaries should classify failures

Group by preliminary cause when evidence supports it:

- Assertion failures.
- Test exceptions/errors.
- Test discovery/skips.
- Spring context/dependency startup.
- Container/runner/infrastructure.
- Report/artifact publishing.

Never blindly tag every `TimeoutException` an infrastructure failure; timeouts also stem from deadlocks, resource starvation, or business code missing deadlines.

### Link directly to matching artifacts

From each failed test, link straight to its XML/HTML testcase and the log bundle sharing its run/test IDs. When logs sit in separate artifacts, add a manifest/link index so developers don't hunt manually across zip files.

## 30. Sample diagnostic index file

A small index lists artifacts and whether capture succeeded:

```json
{
  "runId": "ci-94821",
  "attempt": 2,
  "shard": "2-of-4",
  "testUniqueId": "[engine:junit-jupiter]/[class:...]/[method:...]",
  "result": "failed",
  "artifacts": [
    {
      "path": "junit/TEST-EnrollmentApiIT.xml",
      "kind": "junit-xml",
      "captured": true
    },
    {
      "path": "html/index.html",
      "kind": "html-report",
      "captured": true
    },
    {
      "path": "diagnostics/postgres/pg-stat-activity.txt",
      "kind": "database-snapshot",
      "captured": false,
      "reason": "container-stopped-before-capture"
    }
  ]
}
```

An index clarifies which files exist or failed to capture and why. It acts as an artifact map rather than replacing actual reports. Omit absolute host paths, credentials, and raw environment values.

### Paths relative to the artifact root

Relative paths keep artifacts portable between runners and CI storage. Avoid storing local runner paths like `D:\agent\_work\...` or `/home/runner/...` as sole links; store runner path metadata separately if filesystem debugging is needed.

## 31. Testing the reporting system itself

The reporting pipeline is part of the test system and must itself be verified. Broken XML globs let tests fail while CI summaries look green or blank.

### Useful smoke checks

1. Run a passing test and confirm XML/HTML generation.
2. Run an intentional failure in an isolated test job and confirm the publisher surfaces it.
3. Run a skipped/aborted test and confirm it is never counted as pass.
4. Simulate a task finding zero tests and confirm CI flags discovery/empty reports.
5. Simulate a non-zero test process exit and confirm artifact upload runs.
6. Verify multi-module paths and Gradle task directories.
7. Verify two shards emitting identically named suite files do not overwrite each other.
8. Scan sample artifacts to confirm secrets are masked.
9. Confirm current reports contain no stale XML from workspace reuse.
10. Verify artifact retention and access permissions.

Never commit intentionally failing tests into normal PR pipelines. Run report-publisher smoke tests in isolated workflows or fixture pipelines decoupled from main build statuses.

### Report pipeline contract

A concise contract might read:

```text
If test task ran:
  at least one current-run JUnit XML report exists
  report is parseable
  publisher receives all module/shard reports
  HTML is archived

If test task failed:
  result report and available diagnostics are still uploaded
  original non-zero exit status remains visible

If task did not run:
  pipeline explains why no report is expected
```

The contract separates intentionally skipped tasks from tasks dropped by misconfiguration.

## 32. Practical exercise: reporting for Enrollment API and Kafka projection

### Context

A Spring Boot module uses:

- Maven Surefire for unit tests.
- Maven Failsafe for integration tests.
- PostgreSQL and Kafka Testcontainers.
- Spring Boot application logs.
- JUnit 5 parallel execution.
- CI sharding the integration suite into four shards.

One test fails intermittently while awaiting a projection row; occasionally the PostgreSQL container stops before logs are copied.

### Tasks

1. Run `mvn -B clean verify` and locate both Surefire and Failsafe output paths.
2. Configure CI to publish both XML directories and upload HTML/text/diagnostics on failure.
3. Generate run IDs, shard IDs, and test correlation IDs.
4. Propagate correlation IDs into HTTP requests and event headers.
5. Capture Hikari active/idle/total/waiting metrics when projection waits time out.
6. Capture filtered PostgreSQL `pg_stat_activity`/`pg_locks` and container logs before container stop.
7. Capture Kafka topic/partition/offset/group assignment and required broker logs.
8. Generate a diagnostics manifest listing successful and failed captures.
9. Isolate reports per shard so matching XML filenames never overwrite.
10. Enable `always` artifact uploads using your CI provider's syntax.
11. Run a report-publisher smoke test to verify the CI test results tab.
12. Audit artifacts for tokens, credentials, and real learner data.
13. Run a bounded retry preserving both first and subsequent attempt results.
14. Write a CI summary separating test failures from infrastructure and reporting failures.

### Given–When–Then

| Test/Job | Given | When | Then |
| --- | --- | --- | --- |
| `publishesJUnitXmlForIntegrationTests` | Failsafe runs integration suite | Build finishes | XML appears in the expected report directory |
| `uploadsArtifactsAfterTestFailure` | A test fails | Job reaches post/`always` step | XML/HTML/logs remain available if runner stays alive |
| `keepsShardReportsSeparate` | Two shards run the same test class | Both upload XML | Neither file is overwritten |
| `capturesDatabaseDiagnostics` | Projection wait times out | Diagnostic hook runs before container stop | Hikari/DB snapshots and container logs are indexed |
| `linksLogsByCorrelationId` | HTTP request emits an event | Consumer processes it | Same correlation/event ID links all log sources |
| `doesNotPublishSecrets` | Logs include test authorization headers | Redaction runs | Artifact holds placeholders, never raw tokens |
| `reportsMissingXmlAsIncomplete` | Test process crashes before XML flush | CI publish stage runs | Job flags missing reports, never 0 failures |
| `preservesFirstFailureOnRetry` | Attempt 1 fails, attempt 2 passes | Retry policy runs | Flaky candidate preserves the initial failure |

### Intentional failure drills

On an isolated test branch, test one by one:

- Point report globs at the wrong directory.
- Run only `integration-test` without `verify`.
- Break test discovery via a wrong filter.
- Throw an assertion failure in a test.
- Throw an exception during test setup.
- Prevent PostgreSQL container startup.
- Restrict artifact paths so a diagnostics file goes missing.
- Have two shards write identical filenames into a shared merge directory.
- Inject a fake token into a request header and verify redaction.

Each scenario must yield a distinct, accurate report state. Revert test edits/configs after finishing the drills.

## 33. Self-assessment questions

1. How do JUnit XML, HTML reports, application logs, and diagnostic bundles differ?
2. Why is JUnit XML described as a family of formats rather than one strict schema?
3. What do `tests`, `failures`, `errors`, `skipped`, and `time` represent?
4. Why does absent XML not mean zero test failures?
5. How do Surefire and Failsafe differ in the Maven lifecycle?
6. Why should CI invoke `mvn verify` when using Failsafe?
7. Where do Gradle `Test` tasks write reports by default?
8. Why does uploading artifacts not automatically publish test results?
9. What do `if: always()`/`when: always` help with, and what can they never guarantee?
10. Why does each shard/fork require an isolated artifact namespace?
11. How do you prevent uploading stale XML from reused workspaces?
12. Which metadata links reports to the exact commit, task, and runner?
13. Which boundaries do correlation IDs connect across an integration workflow?
14. Why does MDC fail to propagate automatically across async executors?
15. Which Hikari metrics help diagnose repository timeouts?
16. Which failures do `pg_stat_activity` and `pg_locks` help separate?
17. Why must container logs be captured before Testcontainers stops?
18. What questions do Kafka partition, offset, group assignment, and lag diagnostics answer?
19. How do RabbitMQ ready messages differ from unacknowledged messages?
20. Why does `TestWatcher` not replace a JUnit XML publisher?
21. When should thread dumps be collected?
22. Why must diagnostic collector errors never mask original failures?
23. Why avoid serializing full `Throwable` objects or environment variables?
24. Which items commonly leak secrets inside artifacts?
25. Why is CI console masking insufficient to protect XML and container logs?
26. Why do heap dumps demand stricter access and shorter retention?
27. Which tradeoffs govern artifact retention policies?
28. How do you separate assertion failures, test errors, skipped tests, and infrastructure failures?
29. Does a passing retry erase the initial failure?
30. How do you verify XML reports are both generated and parseable?
31. Why never parse XML with regular expressions?
32. How do you avoid wrongly deduplicating parameterized tests or retries during shard merges?
33. Why do HTML reports not replace XML?
34. When should you emit progress markers and periodic diagnostics?
35. What details must a CI summary surface so developers can start investigating immediately?

## 34. Review checklist for CI reports and diagnostics

- [ ] Every test task requiring reporting emits JUnit XML.
- [ ] XML is parsed by the CI platform's test publisher.
- [ ] Original XML is retained in artifacts per policy.
- [ ] HTML reports are generated and saved for suites needing human investigation.
- [ ] Both Surefire and Failsafe directories are collected when Maven runs unit and integration tests.
- [ ] Custom Gradle tasks collect their exact report paths rather than only `test`.
- [ ] CI clearly separates publishing test results from uploading artifacts.
- [ ] Publishing/uploading runs after tests and triggers on test failure.
- [ ] Pipelines distinguish missing reports, empty reports, and XML parse failures.
- [ ] Exit codes and stage failures are never overwritten with success after upload.
- [ ] Artifact paths cover multi-module outputs without scooping up stale reports.
- [ ] Shards, forks, modules, and tasks carry namespaces or metadata for traceability.
- [ ] XMLs are never merged via flat file copies that overwrite colliding filenames.
- [ ] Aggregate reports preserve every failure, error, and skip across shards.
- [ ] Parameterized, repeated, and retried invocations are never wrongly deduplicated.
- [ ] Manifests link run ID, commit, module, task, shard, fork, and environment versions.
- [ ] Logs include timestamps, levels, test/run IDs, and needed correlation/event IDs.
- [ ] Async MDC/context propagation and cleanup are handled properly when used.
- [ ] Test logs, application logs, and database/broker logs are clearly separated.
- [ ] Hikari active/idle/total/waiting metrics are captured when pool starvation is suspected.
- [ ] PostgreSQL sessions/locks are captured selectively under proper permissions.
- [ ] Kafka topic/partition/offset/group assignment/lag are observable on consumer failures.
- [ ] RabbitMQ ready/unacked/consumer/prefetch states are distinguished.
- [ ] Testcontainers logs are captured before containers stop.
- [ ] Diagnostic collectors never hide the primary failure if capture errors occur.
- [ ] `TestWatcher`/extension lifecycles align with Testcontainers/Spring teardown.
- [ ] Diagnostic filenames stay unique across test invocations and forks.
- [ ] Thread dumps are captured only when needed and access-controlled.
- [ ] Secrets, tokens, cookies, JDBC URLs, and PII are redacted before upload.
- [ ] Heap dumps and full DB dumps are never uploaded by default.
- [ ] Artifact retention, size caps, and access permissions are defined.
- [ ] Manifests explicitly disclose missing or truncated diagnostics.
- [ ] Retries are capped and retain first-attempt results.
- [ ] Flaky tests are logged for investigation instead of quietly turning into clean passes.
- [ ] CI summaries separate test failures, infrastructure failures, and reporting failures.
- [ ] Smoke tests verify report publisher and artifact paths.
- [ ] XML parsing uses safe XML parsers, never regex or XXE-enabled parsers.
- [ ] Absolute wall-clock timings on shared runners are never used as correctness oracles.

## 35. Summary

**CI reporting has value when it turns a test run into traceable, reproducible evidence.** JUnit XML lets machines and CI publishers read passes, failures, errors, and skips; HTML lets humans navigate suites and stack traces; logs chronicle execution across APIs, services, databases, and brokers; diagnostic bundles expose runtime, pool, container, and runner state.

In Maven, collect both Surefire and Failsafe reports and run through the `verify` lifecycle. In Gradle, each `Test` task emits XML/HTML into its own directory. CI must publish test results and upload artifacts even on failure, using isolated namespaces per shard/fork to prevent overwrites. With Testcontainers, capture logs and dependency metadata before containers stop, and tie reports, logs, and side effects together using run, test, correlation, and event IDs.

Artifacts are sensitive data that require protection. Redact credentials, tokens, and PII before writing or uploading; cap file sizes, retention, and access; explicitly disclose missing or truncated diagnostics. When failures occur, separate assertion failures, exceptions, skipped tests, infrastructure crashes, and report-publishing errors. Retries help expose flakiness without ever erasing first-failure evidence.

A strong pipeline answers not only **"Did tests pass?"** but **"Which tests ran, where did they fail, what state were dependencies in, what evidence remains, and who may access it?"** With clear answers to those questions, teams diagnose faster, curb flakiness, and keep CI integration suites reliable.
