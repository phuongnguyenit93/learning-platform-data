# Closing Dependencies and Collecting Logs When Runs Fail

A test run often depends on many components outside the test process: databases, message brokers, caches, mock servers, containers, API services, browser drivers, or temporary cloud resources. These dependencies must be started properly before tests run and released after tests finish. When a test fails, the team must also preserve enough logs and system state to diagnose the root cause before dependencies are stopped or deleted.

If teardown runs too early, critical evidence can vanish along with containers, volumes, or auxiliary processes. If cleanup is skipped, leftover resources can occupy ports, hold connections, incur costs, or interfere with subsequent runs. Therefore, operational procedures must coordinate three tasks: managing dependency lifecycles, collecting failure evidence, and ensuring cleanup does not mask the original failure.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, closing dependencies and collecting logs are part of test run reproducibility. Each dependency requires an owner, a run-bound identifier, readiness conditions, diagnostic capture procedures, and a cleanup strategy. Each failure must preserve links between test, worker, timestamp, dependency, and artifacts so others can continue investigating.

## 1. External dependencies in a test run

An external dependency is a component that tests call or use but that does not belong directly to a test method's own lifecycle. They can be categorized by management approach:

| Dependency type | Examples | Resources to manage |
|---|---|---|
| Database | PostgreSQL, MySQL, dedicated test DB | Container/service, schema, transactions, users |
| Message broker | Kafka, RabbitMQ | Broker, topics, queues, consumer groups |
| Cache | Redis, Memcached | Instance, key namespaces, database indexes |
| HTTP service | API sandbox, mock server, WireMock | Process/container, ports, stub mappings |
| Browser infrastructure | Selenium Grid, browser containers | Drivers, browser sessions, video/logs |
| Cloud resources | Buckets, queues, temporary databases | Resource IDs, permissions, TTLs, costs |
| Local processes | Fake SMTP, test server, sidecar | PIDs, ports, stdout/stderr, working directories |
| Files/resources | Temporary directories, mounted volumes | Paths, owners, data retained as evidence |

A test run can use multiple dependencies simultaneously. For example, an order-flow test may call the application API, read the database, publish messages to a broker, and inspect cache state. When the test fails, application logs alone are insufficient; the team needs to know whether the broker received the message, whether the database committed, and whether a container restarted.

Do not treat every error encountered while calling a dependency as a product defect. A dependency may not be ready, may exhaust its connection pool, hit resource limits, or suffer network errors. Collecting state and logs from involved components separates application bugs from environment or infrastructure failures.

## 2. Dependency lifecycle: create, verify, use, diagnose, and close

A safe operational lifecycle consists of these steps:

1. **Declare:** identify dependency, version, configuration, owner, and usage scope.
2. **Provision:** start containers/services or create temporary resources.
3. **Register cleanup:** immediately after provisioning succeeds, register how to stop and delete the resource.
4. **Readiness check:** wait for health checks or real readiness conditions.
5. **Execute:** run tests and attach run ID, test ID, and worker ID to logs.
6. **Diagnose:** on failure, capture logs, state, events, and required metadata.
7. **Teardown:** stop dependencies in reverse order of their dependency relationships.
8. **Verify and store:** confirm resources were released, publish artifacts, and record cleanup failures if any.

~~~mermaid
flowchart TD
    A["Declare dependency"] --> B["Provision resource"]
    B --> C["Register cleanup"]
    C --> D["Readiness / health check"]
    D --> E{"Ready?"}
    E -- "No" --> F["Collect startup diagnostics"]
    E -- "Yes" --> G["Execute tests"]
    G --> H{"Test failed?"}
    H -- "Yes" --> I["Capture logs and state"]
    H -- "No" --> J["Record result"]
    I --> K["Teardown in reverse order"]
    J --> K
    F --> K
    K --> L["Verify cleanup and store artifacts"]
~~~

The critical order is collecting evidence before stopping or deleting dependencies. If a test runner is killed abruptly, in-process hooks may not execute; in those cases, TTL mechanisms or independent cleanup jobs are needed.

## 3. Building an inventory and assigning ownership

Before running, list the dependencies required by the test suite. For each component, record at minimum:

- Logical name and dependency type.
- Image, binary, or service version.
- Configuration source and endpoint.
- Startup method and readiness conditions.
- Resource ID, container ID, PID, or project namespace.
- Authorized test runs and workers.
- How to retrieve logs, state, and metrics.
- How to stop, delete, or return resources to a pool.
- TTL or owner responsible for cleaning up orphaned resources.

Sample inventory:

| Dependency | Owner | Scope | Readiness | Diagnostics | Cleanup |
|---|---|---|---|---|---|
| Database container | Test fixture | Single test run | Health check and SQL connection | Container logs, inspect, DB logs | Stop/remove container and dedicated volume |
| Redis | Worker fixture | Single worker | Successful ping | Redis logs, memory, key namespace | Delete namespace or stop instance |
| Mock API | Test harness | Single test class | Health endpoint | Request journal, stdout/stderr | Stop process and release port |
| Cloud bucket | Test run | Single run | List/get API operational | Audit logs, object metadata | Delete objects under run prefix |

Shared resources must have platform-level or operations-team ownership. Tests should only delete resources they own. If multiple runs share a service, one run's teardown must never stop the service or delete volumes used by another run.

## 4. Registering cleanup immediately after allocation

If setup creates multiple dependencies and only registers teardown at the end, a failure midway can leave orphaned resources behind. Register cleanup immediately after each resource is successfully created.

For example, allocation order:

1. Start database.
2. Register database stop.
3. Start broker.
4. Register broker stop.
5. Start service depending on database and broker.
6. Register service stop.

During closing, reverse the order: stop the service first, then the broker and database. This keeps foundational dependencies running while dependent components close connections cleanly.

Java pattern managing resources in LIFO order:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

final class ResourceScope implements AutoCloseable {
    private final Deque<AutoCloseable> resources = new ArrayDeque<>();

    <T extends AutoCloseable> T own(T resource) {
        resources.push(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        Exception firstFailure = null;

        while (!resources.isEmpty()) {
            try {
                resources.pop().close();
            } catch (Exception cleanupFailure) {
                if (firstFailure == null) {
                    firstFailure = cleanupFailure;
                } else {
                    firstFailure.addSuppressed(cleanupFailure);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
~~~

Illustrative usage:

~~~java
try (ResourceScope scope = new ResourceScope()) {
    DatabaseHandle database = scope.own(startDatabase());
    BrokerHandle broker = scope.own(startBroker());
    ApplicationHandle app = scope.own(startApplication(database, broker));

    waitUntilReady(app);
    runIntegrationTests(app);
}
~~~

The `start...` methods and handles above represent project APIs. The key point is placing each handle into `ResourceScope` as soon as initialization succeeds. If starting the application fails, the registered broker and database still close when the scope exits.

Do not wait until the entire setup succeeds before registering cleanup. One dependency may start while the next fails due to ports, quotas, or readiness.

## 5. Teardown must be idempotent and time-bounded

Idempotent cleanup means it can be called repeatedly without corrupting state. This helps when cleanup is retried after timeouts or invoked concurrently by fixtures and recovery jobs.

Examples:

- Stopping an already stopped container counts as complete.
- Deleting a nonexistent namespace does not raise a fatal error.
- Revoking an already expired credential handles the provider's deterministic response cleanly.
- Closing an already closed connection does not break subsequent cleanup.

Every cleanup step needs a timeout. An unresponsive service during shutdown must not block a runner indefinitely. After a timeout, log the resource ID and state so a janitor or operator can handle it.

Do not use infinite retries for cleanup. A practical policy retries a few times with short backoff for transient errors, then records a cleanup failure and proceeds to release remaining resources.

If cleaning up one dependency fails, still attempt to close remaining dependencies. The `ResourceScope` example above continues walking the stack and attaches additional cleanup errors to the first exception.

## 6. Collecting evidence before closing dependencies

When a test fails, collection and teardown order directly affects investigability. Follow this sequence:

1. Record the test failure, exception, and timestamp.
2. Capture dependency state while components are still running.
3. Collect logs from the application and involved dependencies.
4. Capture metadata such as container inspect output, process status, health state, port mappings, and versions.
5. Record correlation IDs, request IDs, resource IDs, and worker IDs.
6. Sanitize sensitive data and verify artifacts are readable.
7. Stop services, containers, and release resources.
8. Publish artifacts and record cleanup outcomes.

Do not stop databases or brokers immediately upon assertion failure if logs are needed to check whether data was written or messages were processed. At the same time, do not hold dependencies too long, increasing cost or affecting other runs. Set a time budget for diagnostics and capture high-value evidence first.

Some logs remain accessible after a container stops, yet once a container or volume is removed, data can be lost. Procedures should rely on verified platform behavior rather than assuming logs always survive teardown.

## 7. Types of logs and metadata to collect

A useful diagnostics bundle combines multiple sources:

| Source | Data to collect | Investigative question |
|---|---|---|
| Test runner | Stack trace, test ID, attempt, worker, duration | Which test failed and at which step? |
| Application | Application logs, request logs, exceptions | How did the application receive and process requests? |
| Database | Error logs, connection counts, transaction state, sanitized query metadata | Did connections or transactions fail? |
| Message broker | Broker logs, topics/queues, consumer lag, dead-letter counts | Were messages published or consumed? |
| Container runtime | Container state, exit code, restart count, health status | Did the container restart or get killed? |
| Network | DNS results, connection errors, timeouts, TLS details | Did requests reach the dependency? |
| Host/runner | CPU, memory, disk, process list, disk pressure | Did the runner run out of resources? |
| Cloud provider | Resource events, audit events, throttling responses | Were resources altered or rate-limited? |

Not every test failure requires dumping everything. Collect according to the involved dependencies and failure type. For example, a connection refused error needs process status, ports, health checks, and startup logs; a data mismatch needs request IDs, database transaction metadata, and application logs.

## 8. Attaching correlation IDs and timestamps

Logs are only useful when events across multiple processes can be linked. Every test run should have a run ID; every test execution a test ID and attempt; every worker a worker ID; every request a correlation ID or trace ID if supported.

Record metadata consistently:

- `run_id`
- `test_case_id` and `execution_id`
- `attempt`
- `worker_id`
- `dependency_name` and `dependency_version`
- `build_id` or commit
- `environment`
- UTC timestamp
- `correlation_id` or `request_id`
- `resource_id` or `container_id`

Use ISO 8601 timestamps with explicit timezones, preferring UTC when storing artifacts. Synchronize clocks across runners and services where possible. If logs from multiple machines exhibit clock skew, record the offset to avoid misordering events.

Never put secrets or personal data inside correlation IDs. IDs should be random or non-sensitive, linked to test data through access-controlled execution records.

## 9. Streaming logs continuously instead of collecting only at the end

If logs are collected only after a test fails, processes may have crashed or runners may have stopped before retrieval. For critical dependencies, stream stdout/stderr and application logs to an artifact directory or centralized logging system throughout the test run.

Approach:

- Prefix with run ID and dependency name.
- Preserve original log timestamps.
- Use rolling files or size limits to prevent disk exhaustion.
- Flush final logs before teardown.
- Separate aggregated logs per dependency for easy filtering.
- Enforce retention policies based on sensitivity and cost.

Do not buffer massive logs in the test process's memory. Use file streams or an external log collector. If a worker JVM crashes, an independent collector still retains logs received so far.

## 10. Distinguishing logs, state snapshots, and artifacts

These three forms of evidence complement one another:

- **Log:** chronological sequence of events, typically with timestamps and severity levels.
- **State snapshot:** point-in-time status such as container inspect output, health status, process exit code, or queue message counts.
- **Artifact:** stored files or data for human inspection, such as screenshots, thread dumps, heap summaries, reports, log bundles, or sanitized configs.

A log might report a database connection timeout; a state snapshot reveals the database container was unhealthy; artifacts provide the test report and endpoint config. Combining all three prevents jumping to conclusions from a single log line.

Snapshots must be captured before resources are deleted. For containers, save inspect output, image digest, port mappings, exit code, and health status. For cloud resources, save IDs, statuses, regions, and relevant events without copying secrets or unauthorized data.

## 11. Example using Docker Compose with per-run project isolation

Docker Compose is frequently used to start multiple dependencies for integration tests. Each test run should use a unique project name to avoid colliding with another run's containers, networks, and volumes.

Operational command example:

~~~bash
export COMPOSE_PROJECT_NAME="qa-$RUN_ID"
export ARTIFACT_DIR="artifacts/$RUN_ID"

mkdir -p "$ARTIFACT_DIR"

docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml up -d --wait

# Run tests after dependencies are ready.
./mvnw verify
~~~

Depending on the Docker Compose version, `--wait` may not be available. In that case, define health checks in Compose and run a bounded-timeout readiness probe step.

After tests finish or fail, collect diagnostics before stopping:

~~~bash
docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml ps -a \
  > "$ARTIFACT_DIR/compose-ps.txt" 2>&1 || true

docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml logs \
  --no-color --timestamps \
  > "$ARTIFACT_DIR/dependency-logs.txt" 2>&1 || true

docker compose -p "$COMPOSE_PROJECT_NAME" -f compose.test.yml down \
  --remove-orphans --volumes
~~~

Use a dedicated project name to scope resources. `--volumes` deletes volumes belonging to the project; use it only when volumes are created specifically for the test run and contain no data needing preservation. For shared volumes or extended investigation, back up needed artifacts and follow an appropriate cleanup policy before deleting.

Never run teardown commands against a project name shared across multiple teams. That can stop services currently used by other test runs.

## 12. Collecting logs when the test runner fails

CI pipelines should include artifact collection steps that run even when the test step exits non-zero. Conceptual template:

~~~yaml
steps:
  - name: Start dependencies
    run: start-test-dependencies

  - name: Run tests
    run: ./mvnw verify

  - name: Collect diagnostics
    if: always()
    run: collect-test-diagnostics

  - name: Stop dependencies
    if: always()
    run: stop-test-dependencies

  - name: Publish artifacts
    if: always()
    run: publish-test-artifacts
~~~

This is an illustrative structure; always-run condition syntax varies by CI platform. The collect step must execute before stop so logs and inspect state can be captured. If the platform supports artifact upload on failed jobs, configure upload under `always` or equivalent.

Keep the test exit code as the primary outcome. If collect or cleanup steps also fail, record them as secondary errors or separate statuses. Never let a zero-exit collect command overwrite a failed test outcome, nor let a cleanup failure wipe out test reports.

## 13. Preserving original errors when diagnostics or cleanup also fail

A test can fail on an assertion, then the log collector fails to read a container, and cleanup times out as well. If the cleanup exception overwrites the assertion exception, the team loses the root cause.

Handling rules:

- Keep the test failure as the primary failure.
- Attach diagnostics and cleanup failures as suppressed/secondary errors.
- If the test passed but cleanup failed, flag the run with an operational or teardown failure.
- If diagnostics fail, still proceed with cleanup.
- If one cleanup step fails, continue closing remaining dependencies.
- Record clearly which step failed and which resources remain.

Illustrative Java example:

~~~java
Throwable primaryFailure = null;

try {
    runTestScenario();
} catch (Throwable testFailure) {
    primaryFailure = testFailure;

    try {
        collectDependencyDiagnostics();
    } catch (Exception diagnosticsFailure) {
        testFailure.addSuppressed(diagnosticsFailure);
    }

    throw testFailure;
} finally {
    try {
        closeAllDependencies();
    } catch (Exception cleanupFailure) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(cleanupFailure);
        } else {
            throw cleanupFailure;
        }
    }
}
~~~

This snippet illustrates orchestration principles. In real frameworks, place this logic in shared fixtures, extensions, or test-run listeners. If test setup can fail before the test method begins, diagnostics and cleanup must hook into the framework's setup/teardown lifecycle rather than wrapping only the test body.

Do not swallow errors silently. Attach secondary errors to the primary failure or emit separate events so reports never conceal incidents.

## 14. JUnit 5 example with a container dependency

With Testcontainers, you can launch databases or brokers for integration tests. When a test fails, capture container logs and state before stopping, or let the framework stop the container afterward.

Example illustrating a resource with explicit lifecycle control:

~~~java
GenericContainer<?> redis =
    new GenericContainer<>("redis:7-alpine")
        .withExposedPorts(6379);

Throwable primaryFailure = null;

try {
    redis.start();
    waitForRedis(redis);

    runScenario(redis.getHost(), redis.getMappedPort(6379));
} catch (Throwable failure) {
    primaryFailure = failure;
    try {
        String logs = redis.getLogs();
        saveArtifact("redis-container.log", logs);
        saveArtifact("redis-container-state.txt", inspectContainer(redis));
    } catch (Exception diagnosticsFailure) {
        failure.addSuppressed(diagnosticsFailure);
    }

    throw failure;
} finally {
    try {
        if (redis.isRunning()) {
            redis.stop();
        }
    } catch (Exception cleanupFailure) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(cleanupFailure);
        } else {
            throw cleanupFailure;
        }
    }
}
~~~

This is an illustrative pattern; `inspectContainer` and `saveArtifact` are project helpers, and the snippet sits in a method declaring `throws Throwable`. When the test fails, diagnostics and cleanup errors attach to the original failure. When the test passes but cleanup fails, the cleanup exception is thrown so the run does not falsely report clean success.

If a container fails to start, container logs alone may be empty or insufficient. Also capture Docker daemon events, image references, exit codes, inspect output, and pull/start step logs. Never call only `getLogs` and conclude the dependency had no error.

When using automatic container management annotations, verify which callbacks run before containers are stopped. Place diagnostic collection in the proper hook or use fixture-managed lifecycles when exact ordering control is required.

## 15. Database teardown and preserving data evidence

Databases may hold vital evidence regarding transactions, schemas, locks, or records after a test fails. Cleanup must separate shared resources from test-owned data.

Common cleanup approaches:

| Approach | Scope | When suitable |
|---|---|---|
| Transaction rollback | Single transaction | Tests can keep all operations inside one transaction |
| Delete records by test namespace | One test/run's data | Tests span multiple transactions or services |
| Drop dedicated schema | One schema created by the run | Shared database with isolated schemas |
| Destroy database container | Run-exclusive instance | Database serves only one run |
| Keep sanitized snapshot | Controlled evidence | Need to investigate complex data bugs |

Do not roll back before capturing evidence if actual committed state must be inspected. Capture record IDs, transaction outcomes, and relevant logs prior to rollback or dropping schemas.

Do not dump an entire database on test failure without justification and proper authorization. Prefer targeted queries scoped to test resource IDs or namespaces. Sanitize personal data and secrets before saving artifacts.

## 16. Message brokers, queues, and caches

Message brokers and caches often introduce asynchronous side effects. A test may finish before consumers finish processing messages, causing teardown to delete queues or topics before evidence is gathered.

During investigation:

- Record relevant topics, queues, partitions, or consumer groups.
- Save message IDs/correlation IDs and timestamps.
- Record pending message counts, consumer lag, or dead-letter counts.
- Collect producer and consumer logs.
- Snapshot state before deleting topics or namespaces.
- Never store raw sensitive payloads without authorization.

For caches, use key prefixes per run/test to avoid deleting another test's keys. Teardown removes only owner prefixes. If a cache instance is exclusive to the run, stop it after saving necessary logs and metrics.

Never purge an entire queue or flush an entire cache in a shared environment just to clean up after a test. Doing so destroys other teams' data and erases evidence.

## 17. Local processes and stdout/stderr

A dependency may be a process launched by the test harness, such as a mock server or fake SMTP daemon. When starting processes, record PID, sanitized command, working directory, ports, and log paths.

Do not keep stdout/stderr solely in an unbounded memory buffer. Redirect to files or stream through a size-bounded logger. When a process exits, record its exit code and termination timestamp.

Safe procedure:

1. Create a run-specific artifact directory.
2. Start the process with stdout/stderr redirected.
3. Save the PID and non-sensitive configuration.
4. Wait for readiness using a bounded-timeout probe.
5. On test failure, copy logs and process status.
6. Send a shutdown signal with a timeout.
7. If the process does not exit, terminate per policy and log the PID.
8. Verify the port is released.

On shared runners, never kill by generic process name such as `java` or `node`, as that can terminate another job's process. Use the exact PID created by the fixture and verify ownership before terminating.

## 18. Teardown when runners terminate abnormally

Fixtures, `finally` blocks, or CI post-steps cannot run in every scenario. Runner machines can die, processes can be forcibly killed, or jobs can be canceled. For cloud/container resources persisting outside the runner, independent recovery mechanisms are required:

- Attach labels for run ID, worker ID, and owner.
- Set TTL or expiration times at resource creation.
- Use time-bounded leases for exclusive resources.
- Persist resource IDs to run metadata immediately upon creation.
- Run a janitor that finds expired or ownerless resources.
- Scope janitor permissions to delete only resources inside managed namespaces.
- Emit audit events when cleaning up orphaned resources.
- Alert when cleanup exceeds time or quota thresholds.

A periodic cleanup job should not delete resources based solely on a test-like name prefix. Verify labels, age, lease status, and owner policy. If a resource is still used by an active run, the janitor must skip it.

TTL is a safety net when in-process cleanup fails to run; it does not replace normal diagnostic collection and teardown.

## 19. Artifact management and data protection

Logs and snapshots may contain access tokens, cookies, emails, personal information, queries with real data, or sensitive request/response payloads. Artifacts must be treated as controlled data.

Principles:

1. Collect only the data sources needed for investigation.
2. Redact secrets, `Authorization` headers, cookies, and sensitive fields before publishing.
3. Do not dump full environment variables or system properties.
4. Restrict artifact access permissions to groups needing investigation.
5. Set retention aligned with sensitivity and organizational policy.
6. Use paths containing run ID and execution ID without embedding personal data.
7. Record metadata linking artifacts to tests and dependencies.
8. Expire and delete old artifacts per policy while preserving required audit trails.

If raw logs must be kept for deep investigation, store them in restricted-access storage and produce a sanitized copy for broader sharing. Do not assume CI masking catches every secret; design logging to avoid printing secrets from the start.

## 20. Classifying failures from dependency evidence

After collecting diagnostics, classify the incident based on evidence:

| Category | Possible symptoms | Investigation direction |
|---|---|---|
| Test/product failure | Dependency healthy, requests reach service, actual differs from expected | Inspect application logs, requests/responses, data |
| Dependency startup failure | Health checks fail, process exits early | Image/version, startup logs, config, ports, quotas |
| Network/DNS/TLS | Connection refused, timeouts, name resolution or handshake errors | DNS, routing, certificates, firewalls, endpoints |
| Resource exhaustion | OOM, disk full, CPU throttling, exhausted connection pool | Runner metrics, container stats, heap, disk |
| Data collision | Duplicate keys, mutated records, shared namespaces | Run/worker IDs, data ownership, prior cleanup |
| Dependency regression | Identical test and config, yet dependency version changed | Image digest, service version, internal release notes |
| Teardown failure | Test completed, but stop/delete failed | Resource ID, cleanup permissions, timeouts, provider status |

Do not automatically retry every failed test. Retries can mask unstable dependencies or create duplicate side effects. Before retrying, check whether the operation is idempotent, inspect current data state, and confirm dependencies are healthy again.

## 21. Workflow for investigating a failed run

An investigation workflow can proceed in this order:

1. Open the test execution and identify test case, attempt, run ID, build, and worker.
2. Identify the first failing step and timestamp.
3. Check dependency readiness and health state at that timestamp.
4. Search logs by correlation ID, request ID, or resource ID.
5. Compare application logs against dependency logs and container/process state.
6. Check runner resources such as memory, CPU, disk, and network.
7. Cross-check dependency versions, configs, image digests, and endpoints.
8. Determine whether the fault lies in the test, product, dependency, or infrastructure.
9. Document the conclusion, evidence, and confidence level; note unknowns.
10. Rerun only after checking side effects and initial preconditions.

If logs are missing, state clearly which sources could not be collected, why, and how that affects the conclusion. Never guess root causes purely from the test runner's final error message.

## 22. Example artifact directory layout

A consistent layout helps others locate evidence quickly:

~~~text
artifacts/
  RUN-2026-041/
    run-metadata.json
    test-report/
      junit.xml
      summary.html
    dependencies/
      postgres/
        logs.txt
        inspect.json
        health.txt
      redis/
        logs.txt
        inspect.json
      mock-api/
        stdout.log
        stderr.log
        process-state.txt
    tests/
      TC-ORDER-014/
        ATTEMPT-02/
          failure.txt
          screenshot.png
          request-redacted.json
          application.log
    cleanup/
      cleanup-summary.json
      remaining-resources.txt
~~~

`run-metadata.json` should record build, commit, environment, config version, test suite revision, worker mapping, and dependency versions. Never store secrets in metadata.

`cleanup-summary.json` records which resources closed, timestamps, outcomes, errors, and remaining resource IDs. This is crucial evidence to determine whether the run left behind orphaned resources.

## 23. Monitoring teardown quality

Teardown is not just a final technical step. Teams can track cleanup quality with metrics:

| Metric | Meaning |
|---|---|
| Cleanup success rate | Percentage of dependencies released successfully |
| Orphan resource count | Number of expired or ownerless resources |
| Cleanup duration | Time from teardown start to completion |
| Diagnostics capture rate | Percentage of failures having all required artifacts |
| Missing artifact rate | Percentage of failed runs missing one or more evidence sources |
| Dependency startup failure rate | Rate of provisioning/readiness failures |
| Resource cost per run | Ephemeral resource cost per test run |

Define denominators clearly. For example, diagnostics capture rate counts only runs with failures needing investigation; an artifact absent because a dependency never started should be classified differently from a collector failure.

Tracking trends helps detect flaky cleanup fixtures, chronically under-resourced runners, or log collectors broken by pipeline changes.

## 24. Common mistakes

**Stopping dependencies immediately when a test fails:** logs and state are lost before collection. Capture diagnostics before teardown.

**Registering cleanup only after setup finishes:** mid-setup failures leak resources. Register cleanup immediately after each allocation.

**Cleaning up in creation order:** dependent services stop after databases or brokers. Close in reverse dependency-graph order.

**One cleanup failure halts all teardown:** other resources continue leaking. Collect errors and keep trying to close the rest.

**Cleanup exceptions masking test failures:** reports show only the container close error. Keep the test failure as primary and attach cleanup/diagnostics failures as suppressed errors.

**Collecting logs only when tests finish:** runner crashes lose unflushed logs. Stream logs continuously for critical dependencies.

**Sharing Compose project names:** one run's teardown stops containers belonging to another run. Create unique project namespaces.

**Deleting shared volumes:** causes data loss or disrupts other teams. Delete only volumes owned by and scoped to the run.

**Missing timeouts:** shutdowns or log collectors hang forever. Enforce timeouts and log unhandled resources.

**Retrying without checking state:** creates duplicate transactions or messages. Inspect side effects before rerunning.

**Unfiltered log collection:** artifacts leak tokens or personal data. Redact before publishing and restrict access permissions.

**No janitor:** killed runners leave long-lived cloud resources behind. Use TTLs, leases, and controlled cleanup jobs.

## 25. Checklist for closing dependencies and collecting logs

**Before running**

- [ ] List dependencies and assign an owner to each resource.
- [ ] Record versions, endpoints, resource IDs, and run namespaces.
- [ ] Configure bounded-timeout readiness checks.
- [ ] Register cleanup immediately after allocation.
- [ ] Identify logs, state snapshots, and artifacts to retain.
- [ ] Create dedicated artifact directories per run/worker.
- [ ] Define redaction rules and log access permissions.
- [ ] Set TTLs or janitor policies for resources outside the runner.

**When a test fails**

- [ ] Record test ID, attempt, worker ID, timestamp, and original exception.
- [ ] Collect dependency logs before stop/remove.
- [ ] Capture health state, exit codes, inspect output, and relevant metrics.
- [ ] Attach correlation IDs, request IDs, and resource IDs.
- [ ] Collect relevant application and test runner logs.
- [ ] Sanitize sensitive data before publishing.
- [ ] Explicitly note unavailable evidence sources and reasons.

**During teardown**

- [ ] Close in reverse order of the dependency graph.
- [ ] Use idempotent cleanup with bounded timeouts.
- [ ] Continue closing other resources if one cleanup fails.
- [ ] Preserve the original error and attach cleanup failures as secondary errors.
- [ ] Verify processes, containers, ports, volumes, and cloud resources were handled.
- [ ] Record leftover resource IDs for recovery.

**After running**

- [ ] Publish reports and artifacts even when tests fail.
- [ ] Save cleanup summaries and remaining resource lists.
- [ ] Verify logs were redacted and access-controlled properly.
- [ ] Correlate test failures with dependency states and versions.
- [ ] Retry only after evaluating side effects and initial preconditions.
- [ ] Monitor orphan resources and cleanup trends.

## 26. Operational principles

Closing dependencies and collecting logs when runs fail requires maintaining these principles:

1. **Every dependency has an owner:** know who creates, uses, and cleans it up.
2. **Register cleanup early:** record release logic right after allocation succeeds.
3. **Readiness before tests:** run only once dependencies pass verified readiness checks.
4. **Diagnostics before teardown:** save logs and state snapshots before stopping or removing resources.
5. **Close in reverse order:** dependent services stop before underlying dependencies.
6. **Idempotent and time-bounded cleanup:** prevent resource leaks and pipeline hangs.
7. **Preserve primary failures:** diagnostics or cleanup errors must never hide the initial test failure.
8. **Correlatable logs:** run ID, test ID, worker ID, timestamps, and correlation IDs tie events together.
9. **Safe artifacts:** redaction, access controls, and retention comply with data policy.
10. **Out-of-process recovery:** TTLs, leases, and janitors handle resources when runners exit abnormally.

When dependencies follow clear lifecycles and logs are captured at the right moment, teams can separate product defects from environment failures, reconstruct run state, and prevent ephemeral resources from impacting subsequent tests. This is the foundation for integration testing that is reproducible, investigable, and traceable with reliable evidence.
