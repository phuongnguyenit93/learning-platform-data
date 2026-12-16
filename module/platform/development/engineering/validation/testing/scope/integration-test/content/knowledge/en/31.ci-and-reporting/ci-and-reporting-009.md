# Managing Full-Job Timeouts and Cleanup on Cancellation

> **Chapter:** CI and Reporting  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep CI suites stable.

An integration test pipeline boots a Spring Boot app, PostgreSQL, Kafka, HTTP stubs, and dozens of JUnit tests. Most runs finish in 12 minutes, yet occasionally a test hangs waiting forever on a message or leaves a database connection open. At 30 minutes, CI cancels the job. At that point, stopping execution is only half the problem: **processes, containers, temporary data, connections, reports, and failure statuses must all be handled cleanly**. If cleanup stalls, the job hangs; if cleanup never runs, shared runners exhaust resources and later tests fail despite healthy code.

This lesson separates **full-job timeouts**, step/test/I/O timeouts, **cancellation** triggered by users or CI, and **cleanup** operating under its own deadline. We design a "time budget" reserving room for teardown and reporting; integrate with JUnit 5, Spring TestContext, Testcontainers, PostgreSQL, and messaging; build Bash and PowerShell runner wrappers, CI configurations, and cancellation reporting.

**Core principle:** A full-job timeout is the *last line of defense*, not the sole recovery mechanism. In-process cleanup triggered by cancellation signals is **best effort**—it cannot be guaranteed against `SIGKILL`, power loss, dead runners, or reclaimed VMs. Pair layered timeouts with explicit ownership, idempotent cleanup, and out-of-process reclamation.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish workflow/job, step, test method, HTTP client, DB statement, message poll, and shutdown timeouts.
2. Allocate an overall time budget so tests, teardown, log collection, and artifact uploads do not starve over one deadline.
3. Explain termination tiers: graceful requests, interruption/cancellation signals, process termination, and force kills.
4. Design cleanup sequences scoped by resource ownership rather than wiping shared resources.
5. Write Bash and PowerShell runner scripts that preserve original exit codes and execute cleanup inside `trap`/`finally`.
6. Apply JUnit 5 `@Timeout`, `@AfterEach`, `@AfterAll`, try-with-resources, and bounded waits properly.
7. Manage Spring application contexts, transactions, executors, HTTP clients, and Testcontainers when tests fail or cancel.
8. Handle PostgreSQL/Kafka/Testcontainers using dynamic ports, unique IDs, container lifecycles, and zero reliance on GC.
9. Configure job/step cleanup and reporting according to the real semantics of GitHub Actions, GitLab CI, or Jenkins.
10. Separate test failures, timeouts, manual cancellations, runner crashes, and cleanup errors in reports.
11. Design watchdogs, heartbeats, leak metrics, and cancellation chaos tests while runners remain alive.
12. Restrict cleanup permissions, safeguard data/secrets, and maintain stability across parallel jobs.

## 1. An integration test job spans multiple time boundaries

Visualize the execution path:

```mermaid
flowchart LR
    A["CI runner/job"] --> B["Setup/JDK/Docker"]
    B --> C["Start Testcontainers"]
    C --> D["Spring Context + Migration"]
    D --> E["JUnit Integration Tests"]
    E --> F["Teardown + Containers"]
    F --> G["JUnit XML/Logs/Artifacts"]
```

Any stage can block termination. A JUnit test can hang in `await()`; a REST client can wait forever without a read timeout; a PostgreSQL transaction can sit on a lock; a Docker cleanup call can freeze against an unresponsive daemon; eventually the CI job timeout kills everything.

### Deadlines are not interchangeable

| Layer | Times what? | Typically happens on expiry | What is **not** guaranteed automatically |
|---|---|---|---|
| **Workflow/pipeline** | Entire workflow or orchestration | Marks stop/fail per platform | Teardown of all external resources |
| **Job** | Work on a single runner | CI requests job cancellation/termination | All processes, children, or containers stopped |
| **Step/process** | Build/test command inside the job | Command stopped, step fails | Subsequent steps/reports still run |
| **Test method** | Single JUnit test | Timeout failure/interruption per JUnit mode | Underlying I/O/workers aborted and closed |
| **HTTP/database/broker** | Single call/query/poll | Dependency exception/timeout | Distributed business transaction rolled back |
| **Cleanup** | Closing resources, deleting fixtures, grabbing logs | Remaining cleanup steps abandoned | Zero orphans left after force kills |
| **Artifact/report** | Generating and uploading outputs | May be missing or un-uploaded | "0 tests" not mistaken for PASS |

Specify **when the clock starts**: many CI platforms start job timers once execution begins on the runner, while queueing/waiting follows different rules. Likewise, a "test step" deadline differs from the job deadline. Verify exact behavior for your CI platform version.

## 2. Timeout, cancellation, and shutdown are three different states

A timeout is a **condition**: elapsed time exceeded a limit. Cancellation is a **request to change behavior**: stop current work. Shutdown is the **process** of releasing resources and exiting.

```text
RUNNING
  ├─ tests completed ────────────> TEARDOWN ─> REPORT ─> SUCCESS/FAILED
  ├─ test/step timeout ──────────> CANCEL_REQUESTED
  ├─ manual CI cancellation ─────> CANCEL_REQUESTED
  └─ runner crash / hard kill ───> EXECUTION_LOST

CANCEL_REQUESTED
  └─ graceful stop ─> bounded cleanup ─> bounded report ─> CANCELLED/TIMED_OUT
       └─ grace exceeded ────────> FORCE_TERMINATED
```

When CI sends a cancel signal, not every thread, socket, or container reacts immediately. Java's `Future.cancel(true)` attempts to interrupt a task, yet neither tasks nor JDBC drivers stop instantly. Detached Docker containers outside the job's process tree can easily outlive the job.

### Levels of termination

1. **Cooperative:** tests/pollers observe a cancellation token or interrupted flag, exit cleanly, and close resources.
2. **Graceful process termination:** OS/container sends a signal (typically `SIGTERM` on Linux), letting runtimes invoke shutdown hooks.
3. **Forced termination:** grace expires → `SIGKILL`/process-tree kill/VM reclamation; in-process cleanup stops dead.
4. **Out-of-process recovery:** TTLs, lease expirations, external reapers, and periodic sweepers clean up when graceful teardown never ran.

**Never promise "`finally` always runs."** Java `finally` runs when execution unwinds inside a live process—never when the JVM is `SIGKILL`ed, power drops, or the runtime crashes. Shutdown hooks are equally best-effort and skipped on force kills.

## 3. Designing a full-job "time budget"

Suppose a job has a 30-minute hard limit. If tests consume all 30 minutes, cleanup and report uploads get zero time.

### Illustrative budget

| Phase | Expected maximum |
|---|---:|
| Checkout/setup/JDK | 3 minutes |
| Start PostgreSQL/Kafka, migrations, readiness | 4 minutes |
| JUnit integration test step | 17 minutes |
| Teardown/stop child processes/Testcontainers | 2 minutes |
| Collect/report/upload | 2 minutes |
| Safety margin | 2 minutes |
| **Total job** | **30 minutes** |

This is a **design budget**, not a fixed technical limit of any CI provider. Faster phases lend headroom to others, yet an **absolute deadline prior to the hard job timeout** must remain reserved for cleanup and reporting.

### Operational inequalities

```text
T_setup + T_test + T_cleanup + T_report + T_margin
    <= T_job_hard_limit

T_test_step_deadline < remaining_job_time
T_cleanup_deadline < remaining_job_time_after_test
```

On a 30-minute job, a 24-minute test-step timeout works if setup takes at most 4 minutes; if setup actually consumes 8 minutes, the test budget shrinks. **A fixed step timeout can still overrun** if unaware of prior consumption; orchestrators should track remaining job budget.

### Setting deadlines from data

- Pull P50/P95/P99 suite runtimes from multiple CI runs.
- Separate cold container-pull times from warm-cache runs.
- Measure startup, context init, test execution, teardown, and artifact uploads independently.
- Leave realistic margin for runner load and network jitter without raising timeouts infinitely to hide deadlocks.
- Split critical suites into separate jobs if slow Kafka-heavy groups stretch the entire suite.

## 4. Propagated deadlines must use monotonic time

`Clock.systemUTC()` and `Instant.now()` serve timestamping, yet wall clocks can jump due to NTP adjustments. Measure **remaining duration inside a process** using a monotonic clock (`System.nanoTime()` in Java; equivalent monotonic clocks elsewhere).

```java
long startedNanos = System.nanoTime();
long budgetNanos = java.time.Duration
    .ofMinutes(20).toNanos();

// After a step:
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos = Math.max(0L,
    budgetNanos - elapsedNanos);
```

Never persist `System.nanoTime()` to a database, send it to another container, or compare it across hosts. It measures elapsed time inside one runtime, not UTC wall time.

### Per-call deadline budgets

If an entire HTTP request must finish within 2 seconds, never give three sequential downstream calls **2 seconds each**. Recompute remaining budget before each call, cap each timeout at `min(remaining, dependencyLimit)`, and abort early when budget hits zero. In tests, keep JUnit/poll timeouts slightly above business deadlines to observe terminal states, while staying well under step/job limits.

## 5. Cancellation does not automatically mean a test failure

A user cancelling a run because a newer commit superseded it represents **job cancellation**, not a code defect. A failed assertion is a **test failure**. A dropped runner is **infrastructure/unknown**. An expired deadline is a **timeout failure**, which must be classified distinctly during triage.

| Outcome | Cause | What reports must keep |
|---|---|---|
| `SUCCESS` | All required tests passed, teardown/reporting valid | Executed tests, durations, artifact links |
| `TEST_FAILED` | Assertion or app exception | JUnit failures/stack traces, logs |
| `TEST_TIMED_OUT` | Test method or async wait exceeded deadline | Test name, thread dump, dependency state |
| `STEP_TIMED_OUT` | Test command exceeded step budget | Process logs, elapsed time, container state |
| `JOB_TIMED_OUT` | Job hard limit reached | Last heartbeat, incomplete results |
| `CANCELLED` | Manual or superseded run | Cancellation initiator/reason if known, partial results |
| `INFRA_FAILED` | Runner/daemon/network lost availability | Infra diagnostics and affected jobs |
| `CLEANUP_FAILED` | Resource cleanup failed | Resource IDs, retry/reaper actions |

Never lump all of these into "red = test regression." Equally, never turn a timeout into `SUCCESS` by catching exceptions inside the runner. If zero tests appear in reports because the process was stopped, the job must never claim verification succeeded.

## 6. Inventory resource ownership before writing cleanup

Cleanup is safe only when you know **which job created what**. Running `docker system prune -af --volumes` on a shared runner wipes containers, images, and volumes belonging to sibling jobs. Similarly, `TRUNCATE orders` on a shared database wrecks parallel tests.

### Ownership table

| Resource | Safe identifying key | Normal cleanup mechanism | When runner dies |
|---|---|---|---|
| JUnit fixture rows | Dedicated `testRunId`/tenant/UUID | `DELETE WHERE test_run_id = ?` or dedicated schema/test DB | Scheduled stale-run reaper, TTL |
| PostgreSQL Testcontainer | Container ID + run labels | `container.stop()` / Testcontainers extension | Docker/Testcontainers resource reaper, external TTL |
| Kafka test topic/group | Unique run prefix, topic/group owner | Delete/reset after consumer terminal state if allowed | Scoped periodic admin cleanup |
| HTTP stub server | Test-owned bound instance/port | `close()`/`stop()` | OS reclaims socket on process exit |
| Java executor | Test-created object/threads | `shutdown` → bounded await → `shutdownNow` | OS process termination |
| Spring application context | TestContext lifecycle | Context close, managed bean destroy | JVM exit; lifecycle hooks unguaranteed |
| Docker Compose stack | Unique project name per run | `docker compose -p <run> down` | Reaper by project label/TTL |
| Temporary files | Dedicated root in workspace/temp | `Files.deleteIfExists`, recursive delete within owned root | Workspace cleanup/TTL |
| S3 test objects | Per-run bucket/key prefix | Delete created prefix | Storage lifecycle/garbage collector |
| External provider sandbox | Test account + idempotency/run ref | Provider-specific cleanup/compensation | Expiry/reconciliation/manual action |
| Report artifacts | Path keyed by run ID | Upload before runner disappears | External artifact store; avoid premature deletion |

### Resource manifests

When tests allocate out-of-process resources (topics, buckets, sandbox reservations), record them in a per-run manifest or enforce naming conventions so reapers identify them precisely:

```json
{
  "runId": "integration-4812-attempt-2",
  "owner": "integration-ci",
  "createdAt": "2026-12-12T02:00:00Z",
  "resources": [
    {"type": "kafka-topic", "name": "it-integration-4812-2-events"},
    {"type": "object-prefix", "name": "it/integration-4812-2/"},
    {"type": "db-schema", "name": "it_4812_2"}
  ]
}
```

Manifests are **coordination tools**, not blank checks to delete anything prefixed `test`. Reapers must check owners, ages, and allowlists, reject arbitrary user paths, and avoid deleting resources owned by live jobs.

## 7. Cleanup sequence upon receiving a cancellation signal

When a cancellation or timeout signal arrives while the runner is still alive, an effective sequence is:

1. **Stop admitting new work.** Mark the test run stopping; halt schedulers, consumer polling, and new fixture creation.
2. **Request cooperative cancellation.** Deliver tokens, interrupts, or stop signals to active tasks; keep I/O timeouts below the shutdown budget.
3. **Wait with bounds.** Await terminal worker states via latches/`awaitTermination`, never indefinitely.
4. **Close clients, streams, and connection pools.** Close HTTP bodies, Kafka consumers/producers, JDBC pools, and file streams.
5. **Grab diagnostics while time remains.** Existing JUnit XML, logs, thread dumps, container exit codes, and resource inventories.
6. **Stop dependencies by ownership.** Stop owned Testcontainers/Compose stacks; clean up scoped DB/queue/object resources.
7. **Emit final status/reports.** Preserve the original error and record what cleanup completed vs. what awaits a reaper.

Systems do not have to follow this sequence rigidly. For example, keep HTTP stubs alive until the service shuts down to avoid spurious errors, and keep PostgreSQL up until teardown queries finish. What is mandatory is **matching dependency shutdown order to lifecycles and required oracles**.

### Grace periods are never infinite deadlines

```text
CI cancellation signal
  ├─ stop admission: <= 2 s
  ├─ cooperative worker stop: <= 15 s
  ├─ close/stop containers: <= 40 s
  ├─ collect report: <= 20 s
  └─ margin: 10 s

If phase exceeds its allotted budget:
  record partial cleanup; proceed or rely on external reaper.
```

**Milestones above are illustrative.** Never configure a cleanup timeout longer than the actual grace window provided by your CI platform. When platforms grant very brief cancellation grace, **stream incremental artifacts upfront** or rely on external monitors since post-steps may never finish.

### Cleanup must be idempotent

Cleanup routines may fire from `@AfterEach`, `@AfterAll`, shutdown hooks, and runner `finally` blocks. Make them safe to repeat:

- Calling `close()` twice must not fail or corrupt cleaned state.
- Deletions by key/ID must tolerate "not found."
- Stopping an already-stopped container is a no-op.
- Never share project names or bucket prefixes across jobs.
- Log cleanup errors while continuing to clean up independent resources.

## 8. When graceful cleanup never runs: hard kills and orphan recovery

In-process cleanup gets skipped during kernel OOM kills, reclaimed runner VMs, force-killed containers, daemon crashes, lost CI connections, or power outages. Therefore, **cancellation-safe tests** also depend on:

- **Leases/TTLs:** resources carry expiration times or link to run heartbeats.
- **External reapers:** sweep resources belonging to terminal runs past retention without live owners.
- **Fencing/ownership:** stale jobs cannot mutate state once a newer job takes over.
- **Idempotency:** reapers can retry safely without deleting active jobs' resources.
- **Quotas:** cap containers, topics, and keys to limit blast radius on hard kills.

### Safe stale-run inspection example

```text
For each resource with label owner=integration-ci:
  read run-id and created-at
  verify CI run is terminal OR heartbeat is stale beyond grace
  verify resource is older than retention policy
  verify no active owner/lease in coordinator
  delete only this resource, record audit event
```

Never delete based **solely** on "created over 30 minutes ago" when legitimate jobs can run 45 minutes. Require timestamp, owner, and terminal status/lease checks. In shared production-like environments, restrict and audit delete privileges tightly.

## 9. Bash runners: preserving original exit codes and cleaning up owned stacks

On Linux runners with GNU `timeout`, a wrapper can scope a Compose project name, run tests under an internal deadline, and run bounded cleanup. Use the pattern below **only if the CI job launches its own Docker Compose stack**—never to tear down containers owned by Testcontainers or sibling jobs.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Run ID must come from trusted CI metadata and be sanitized.
RUN_ID="${CI_RUN_ID:-local-$$}-${CI_ATTEMPT:-1}"
RUN_ID="$(printf '%s' "$RUN_ID" | tr -cd '[:alnum:]_-')"
if [[ -z "$RUN_ID" ]]; then
  printf 'invalid run id: refusing cleanup setup\n' >&2
  exit 64
fi
export COMPOSE_PROJECT_NAME="it_$RUN_ID"

cleanup() {
  local original_rc="$1"
  trap - EXIT INT TERM
  set +e

  printf 'cleanup_begin run=%s original_rc=%s\n' \
    "$RUN_ID" "$original_rc"

  # Stop only the Compose stack created by this wrapper.
  timeout --signal=TERM --kill-after=5s 45s \
    docker compose -p "$COMPOSE_PROJECT_NAME" down \
      --remove-orphans
  local cleanup_rc="$?"

  if (( cleanup_rc != 0 )); then
    printf 'cleanup_failed rc=%s project=%s\n' \
      "$cleanup_rc" "$COMPOSE_PROJECT_NAME" >&2
    # Never turn a test failure into success.
    if (( original_rc == 0 )); then
      original_rc=75
    fi
  fi

  printf 'cleanup_end run=%s exit=%s\n' \
    "$RUN_ID" "$original_rc"
  exit "$original_rc"
}

trap 'cleanup "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Skip Compose if tests manage Testcontainers directly.
docker compose -p "$COMPOSE_PROJECT_NAME" up -d

# Bound the test step below the overall job timeout.
timeout --signal=TERM --kill-after=10s 22m \
  ./gradlew --no-daemon integrationTest
```

### Wrapper breakdown

- `set -Eeuo pipefail` aborts main execution on test failure while still invoking the `EXIT` trap.
- `trap 'cleanup "$?"' EXIT` captures the initial exit code and returns it, unless tests succeeded while cleanup failed (assigned `75` so the job never falsely reports PASS).
- `INT` and `TERM` traps produce non-zero exits and route into the `EXIT` trap. On Linux, `SIGKILL` cannot be trapped.
- GNU `timeout` returns distinct codes on expiry (e.g., 124 or 137 depending on kill mode); do not assume identical codes across all platforms—log explicit reasons and elapsed times alongside codes.
- Per-run `COMPOSE_PROJECT_NAME` prevents tearing down sibling stacks; CI must still generate distinct run IDs across reruns/attempts to prevent collisions.
- `timeout 45s docker compose down` cleans up only Compose stacks; Testcontainers, HTTP sandboxes, and DB fixtures require their own cleanup.

**Limitations:** shell traps are best effort. If CI kills the entire process group or gives minimal grace, `EXIT` may not finish. If `docker compose up` failed to start, `down` against the project name should remain safe though it may error if the daemon is down. Never assume every CI runner provides GNU `timeout`, Docker Compose, or Gradle; swap `./gradlew integrationTest` for your module's real build command.

### Never fake reports with `|| true`

```bash
# Wrong: swallows test failure.
./gradlew integrationTest || true

# Right: let shell preserve non-zero while trap handles cleanup.
./gradlew integrationTest
```

To gather logs after a test failure, toggle `set +e` selectively around the capture step and preserve the original return code. Never put `exit 0` inside a cleanup trap just to allow artifact uploads to proceed.

## 10. PowerShell runners on Windows

Windows runners lack Unix signal and process-group semantics. In PowerShell 5.1, use `try/finally` to clean up on normal exit or exceptions:

```powershell
$ErrorActionPreference = 'Stop'
$runId = if ($env:CI_RUN_ID) {
    $env:CI_RUN_ID
} else {
    'local-' + [guid]::NewGuid().ToString('N')
}
$project = 'it_' + ($runId -replace '[^A-Za-z0-9_-]', '')
$originalCode = 0

try {
    docker compose -p $project up -d
    if ($LASTEXITCODE -ne 0) {
        throw 'Docker Compose setup failed'
    }

    # Step/job timeouts must be configured on the CI runner.
    # Replace this command with the project's actual build tool.
    .\gradlew.bat integrationTest
    $originalCode = $LASTEXITCODE
} catch {
    Write-Warning ("Integration command failed: " + $_.Exception.Message)
    if ($originalCode -eq 0) { $originalCode = 1 }
} finally {
    Write-Output "cleanup_begin project=$project"
    try {
        docker compose -p $project down --remove-orphans
        if ($LASTEXITCODE -ne 0 -and $originalCode -eq 0) {
            $originalCode = 75
        }
    } catch {
        Write-Warning "Cleanup failed: $_"
        if ($originalCode -eq 0) { $originalCode = 75 }
    }
}
exit $originalCode
```

**Warning:** `finally` is not guaranteed to run when CI runners hard-kill the process tree or reclaim the host. PowerShell's `$LASTEXITCODE` is reliable only immediately after the native executable of interest; cmdlets and exceptions behave differently. If cleanup itself can hang, wrap it in a bounded process timeout or CI step timeout; the snippet above does not enforce a 45-second cap on `docker compose down`. On Windows CI, job-level deadlines, cancellation protocols, and workspace cleanup must still be configured independently.

## 11. JUnit 5 `@Timeout`: a guard at the test-method level

JUnit `@Timeout` catches stalled test methods, yet **cannot replace job timeouts or dependency timeouts**. A test can time out in JUnit while background workers or HTTP requests keep running.

```java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class PricingIntegrationTest {
    @Test
    @Timeout(
        value = 45,
        unit = TimeUnit.SECONDS,
        threadMode = Timeout.ThreadMode.SAME_THREAD)
    void returnsResultWithinBound() throws Exception {
        // API call, assertions, bounded polling;
        // every underlying network/DB call also needs its own timeout.
    }
}
```

### Differences between `SAME_THREAD` and `SEPARATE_THREAD`

- With `SAME_THREAD`, JUnit interrupts the test thread on expiry; code stops promptly only if blocking calls respect interrupts or enforce their own timeouts.
- With `SEPARATE_THREAD`, JUnit executes the test method on a separate thread for preemptive timing. This **can break `ThreadLocal` contexts** and alter Spring TestContext transaction/security propagation.
- `@Timeout` applies to test and lifecycle methods per JUnit version and scope. Verify executed test reports against your project's JUnit config rather than assuming `@Timeout` force-stops the JVM.

### Avoid `assertTimeoutPreemptively` when testing Spring transactions

```java
// Exercise caution when combining with @Transactional test contexts:
assertTimeoutPreemptively(
    Duration.ofSeconds(5),
    () -> service.persistOrder(order));
```

Preemptive timeouts run the block on a **different thread** from the test thread, bypassing the test-managed transaction. The service may commit real rows on that worker thread even as JUnit rolls back the main test thread, causing fixture leaks and invalidating transaction-boundary tests. Prefer non-preemptive `assertTimeout` for fast code, `@Timeout(SAME_THREAD)` where suited, or explicit JDBC/HTTP/worker timeouts paired with terminal-state probes.

### Keep test timeouts well below step budgets

Never attach `@Timeout(30 MINUTES)` to individual tests inside a 30-minute job. One hung test will burn the entire budget, leaving zero time for teardown or reporting even when JUnit triggers. Size per-test timeouts tightly around expected latency, far shorter than suite deadlines.

## 12. Bounded waits for asynchronous assertions

Testing Kafka listeners, outbox workers, scheduled jobs, or async HTTP generally means awaiting a **terminal state** rather than asserting immediately after a call.

### Bounded Awaitility example

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
@Timeout(
    value = 30,
    unit = TimeUnit.SECONDS,
    threadMode = Timeout.ThreadMode.SAME_THREAD)
void outboxEventEventuallyProcessed() {
    UUID orderId = createOrderForThisTest();
    try {
        await()
            .pollInterval(Duration.ofMillis(200))
            .atMost(Duration.ofSeconds(12))
            .untilAsserted(() -> {
                Integer processed = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM processed_orders
                     WHERE order_id = ?
                    """, Integer.class, orderId);
                assertThat(processed).isEqualTo(1);
            });
    } finally {
        // Clean up only data owned by this test, after workers are safe.
        releaseTestResources(orderId);
    }
}
```

This is a **test skeleton**; `createOrderForThisTest`, `releaseTestResources`, and repository schemas depend on the application. `await().atMost(12s)` bounds polling; `@Timeout(30s)` bounds the method; step and job budgets sit higher still. Never replace this with `Thread.sleep(12_000)` assuming the consumer finished.

### Separating polling failures from resource shutdown

If `await` expires and throws, `finally` still runs while the JVM/test thread lives. Yet **never delete the order before the consumer stops** if late writes remain possible: signal/stop workers, await terminal latches, or isolate the entire schema/container per test.

### Latches to prove faults fire in the right phase

Testing job cancellation prior to DB commit needs two latches: `afterInsert` confirming the transaction inserted the row, and `releaseCommit` letting it proceed. Await `afterInsert` with a timeout before triggering cancel, and always release gates in `finally`. Using `sleep(100ms)` before cancelling leaves the phase unverified.

## 13. Real timeouts across HTTP, JDBC, and message polling

An outer JUnit `@Timeout` never substitutes for configuring timeouts on real clients.

| Dependency | Timeout to configure | Failure mode to test |
|---|---|---|
| HTTP connect | Connect timeout | Unreachable host/port |
| HTTP response/read | Read/response timeout | Server accepts request yet sends no body |
| HTTP connection pool | Acquire timeout | Exhausted client connection pool |
| Database connection pool | Connection acquisition timeout | Waiting too long for a JDBC connection |
| JDBC statement/query | Query/statement timeout | Lock waits / slow queries |
| PostgreSQL lock | Per-transaction `lock_timeout`/statement timeout | Lock contention |
| Kafka consumer | `poll(Duration)` + overall await deadline | Expected record never arrives |
| Kafka producer | Delivery/`max.block` timeout per client config | Unresponsive broker/network |
| Testcontainers startup | Readiness/startup timeout | Container fails health checks |
| Executor task | `Future.get(timeout)` + cooperative stop | Non-terminating worker |

### Illustrative Java HTTP client

```java
var client = java.net.http.HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

var request = java.net.http.HttpRequest.newBuilder()
    .uri(java.net.URI.create("http://127.0.0.1:12345/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

var response = client.send(
    request,
    java.net.http.HttpResponse.BodyHandlers.ofString());
```

Java's `HttpClient` configures connect and per-request timeouts, yet neither enforces job-wide deadlines. With Spring `RestClient`/`WebClient` or Apache/OkHttp clients, configure timeouts on the exact underlying connector/transport/version—never assume defaults are bounded at every layer.

### PostgreSQL: statement and lock timeouts

```sql
-- Scoped strictly to this test's transaction:
BEGIN;
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '2s';

SELECT * FROM orders WHERE id = '00000000-0000-0000-0000-000000000001'
FOR UPDATE;

COMMIT;
```

`SET LOCAL` limits scope to the transaction without mutating session timeouts for sibling tests. If a test hits a lock timeout, the transaction enters an aborted state and must roll back/close cleanly before returning the connection to the pool. In Spring, test `@Transactional(timeout = ...)` or `JdbcTemplate.setQueryTimeout` against real PostgreSQL rather than mocking a repository to throw `TimeoutException`.

### Kafka poll is one layer, not the whole pipeline

`consumer.poll(Duration.ofSeconds(1))` can return empty. It **does not** stop the test after 1 second if wrapped in an infinite loop. Bound the entire poll loop with a monotonic deadline/`Awaitility.atMost` and close the consumer inside `finally`. Never let consumer shutdown consume the rest of the job budget.

## 14. ExecutorService: cancelling tasks and awaiting bounded termination

Any test creating its own executor owns that executor's lifecycle. Java 17 pattern:

```java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

void exerciseAsyncWork() throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    Future<?> future = pool.submit(() -> {
        // Real work should check interrupt/cancellation tokens,
        // and enforce timeouts on every I/O operation.
        runApplicationWork();
    });
    try {
        future.get(5, TimeUnit.SECONDS);
    } finally {
        future.cancel(true); // Best effort: does not guarantee task stopped.
        pool.shutdown();
        if (!pool.awaitTermination(3, TimeUnit.SECONDS)) {
            pool.shutdownNow();
            if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                System.err.println(
                    "Worker still running; record leak/timeout");
            }
        }
    }
}
```

`ExecutorService.shutdownNow()` attempts to interrupt worker threads and returns queued unstarted tasks; it **cannot** stop tasks stuck in non-interruptible I/O. The second `awaitTermination` provides stronger evidence than `future.isCancelled()`, and if workers remain alive, log the leak, isolate the process, or escalate to recovery rather than returning PASS quietly.

### What if `awaitTermination` is interrupted?

If the cleanup thread itself gets interrupted by CI cancellation, follow a clear rule: issue a brief `shutdownNow`, log/emit metrics if still non-terminal, restore the interrupted flag where appropriate, and exit non-zero. Never loop forever trying to "finish cleanup completely" while the hard CI timeout runs out.

### Never share executors across independent tests

Calling `shutdownNow` on an application context's singleton executor breaks unrelated sibling tests unpredictably. When testing global executor shutdown, tie it to context/bean lifecycles and isolate with dedicated contexts or non-parallel execution. For per-test async tasks, allocate dedicated per-test pools with explicit ownership.

## 15. Spring TestContext, transactions, and teardown

Spring's test framework offers lifecycle hooks (`@BeforeEach`, `@AfterEach`, `@BeforeAll`, `@AfterAll`), context caching, and bean destruction. These help while JUnit runs, yet **are not guaranteed when CI kills the process**.

### Self-owned fixture test example

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationIT {
    @Autowired JdbcTemplate jdbc;

    private final java.util.List<java.util.UUID> orderIds =
        new java.util.ArrayList<>();

    @Test
    void createsOrderViaRealHttp() {
        // HTTP call to RANDOM_PORT: server handles on a separate thread.
        // Record orderId into orderIds upon receiving response.
    }

    @AfterEach
    void removeOwnedFixtures() {
        for (var id : orderIds) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE aggregate_id = ?", id);
            jdbc.update(
                "DELETE FROM order_lines WHERE order_id = ?", id);
            jdbc.update(
                "DELETE FROM orders WHERE id = ?", id);
        }
        orderIds.clear();
    }
}
```

This is illustrative, not universal teardown: if publishers/consumers are still running, immediate deletion races against them—await terminal worker states first. Also, if the JUnit process is killed right after HTTP 201 before `@AfterEach`, rows persist. Per-run IDs and external reapers provide the secondary defense.

### Test-managed transactions do not span HTTP threads

`@Transactional` on a JUnit test method binds the transaction to the JUnit thread. Under `RANDOM_PORT`, the server handles requests in separate threads/transactions, so JUnit rollbacks **never** undo server commits. With `MockMvc` (often running in-thread), semantics differ. To prove real commits and clean up reliably, query from independent connections and track fixture ownership explicitly.

### Context cache eviction is not database reset

`@DirtiesContext` closes and recreates the Spring context; it does not wipe PostgreSQL tables, Kafka topics, or S3 objects. Conversely, Testcontainers `@Container` fields can stop at class end while cached Spring contexts still point to the dead container. Align per-class containers using `@DirtiesContext(classMode = AFTER_CLASS)` or an intentionally managed shared container—never slap `@DirtiesContext` everywhere hoping for clean DB state.

## 16. Testcontainers: container lifecycles and hard cancellations

Testcontainers lets JUnit boot production-like databases/brokers on dynamic ports with lifecycle-managed cleanup. However, **automatic cleanup is not an unbreakable guarantee** when JVMs, daemons, or runners die hard.

### Per-class container

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class RepositoryPostgresIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url",
            postgres::getJdbcUrl);
        properties.add("spring.datasource.username",
            postgres::getUsername);
        properties.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void persistAndQuery() {
        // @Autowired repository + real PostgreSQL assertions.
    }
}
```

This skeleton requires JDBC/JPA, schema migrations, and test dependencies. Because `postgres` is `static @Container`, the extension starts/stops it per class, while `@DirtiesContext` prevents cached contexts from outliving the stopped container. `@DynamicPropertySource` supplies dynamic host ports rather than hardcoding `localhost:5432`.

### Ryuk and resource reaping

Testcontainers uses a resource reaper (commonly Ryuk in supported setups) to track and clean up containers it creates. Behavior depends on library versions, config, runtime/permissions, and CI environments. Never assume the reaper guarantees:

- Containers launched manually with `docker run` outside Testcontainers get cleaned up.
- Kafka topics or S3 keys in shared external services vanish automatically.
- Containers configured with `reusable=true` or external resources get wiped when the JVM dies.
- `@AfterAll` and custom close hooks survive `SIGKILL`.

Disable reusable containers on shared CI unless governed by strict ownership/lifecycle policies. Keeping containers alive across runs speeds up local dev yet defeats per-run CI isolation if applied indiscriminately.

### Startup timeouts differ from job timeouts

Example:

```java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .waitingFor(
            org.testcontainers.containers.wait.strategy
                .Wait.forListeningPort()
                .withStartupTimeout(Duration.ofSeconds(90)));
```

Bound container readiness finitely, remembering an open port does not prove schema migrations or app-level readiness finished. For databases, verify with SQL probes/proper wait strategies; for Kafka, confirm real clients can produce/consume before tests start. Speed up slow starts with Docker image caching rather than inflating job timeouts endlessly.

### Respect dependency ownership on stop

- When `@Container` manages lifecycle, never call `stop()` manually between test methods in the same class.
- When helpers call `start()` manually, pair them with `try/finally`/`close()` scoped to the owner.
- Never run `docker kill $(docker ps -q)` to "clean CI"—it destroys sibling jobs on shared daemons.
- When the resource reaper falls short, use cleanup labels, CI run IDs, and a least-privilege external garbage collector.

## 17. PostgreSQL/Kafka: cleanup must preserve evidence and prevent late writes

Consider a job cancelled mid-test:

```text
Test thread: POST /api/orders -> HTTP 202
Worker:       INSERT orders -> COMMIT
Outbox:       waiting to publish Kafka event
CI:           cancel signal
JUnit:        @AfterEach starts deleting order
Worker:       resumes and writes an event after deletion
```

Deleting fixtures before background workers reach terminal state leaves orphan events, FK violations, or flaky failures in the next test. Cleanup should perform a **coordinated shutdown**, not "truncate immediately inside `finally`."

### A testable shutdown sequence

1. Signal application workers to stop accepting new jobs.
2. Await active workers' completion/cancellation at a safe point (finite deadline).
3. For consumers, finish or abort active transactions and close the consumer per client API.
4. Flush/close producers or record pending items—closing does not automatically mean the broker finished downstream work.
5. Query final DB states and emit diagnostics for test-owned operations.
6. Delete fixtures strictly by run ownership without touching sibling suites.
7. Stop Spring contexts/containers only after DB/log oracles have been captured.

### Kafka offsets and business state

When a consumer cancels between a DB transaction and offset commit, the broker can redeliver the message. Cleanup must not tweak offsets or tables merely to make tests look clean while hiding idempotency bugs. In consumer tests, verify events apply **exactly once per business invariant** even across redelivery before resetting topics/groups.

### Transaction rollback on cancellation

Spring `@Transactional` does not roll back committed work just because a client disconnects or CI cancels. Once a transaction commits, test cleanup can only **delete run-owned test fixtures** after writers stop—it cannot erase business history as though the commit never happened. For payment or external mutations, handle compensation/reconciliation rather than deleting local rows and reporting success.

## 18. GitHub Actions: job timeouts, step timeouts, and post-failure reporting

**Reference workflow template** (not for execution in this lesson's workspace; adapt Java, Gradle tasks, and report paths to your project):

```yaml
name: Integration tests

on:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run integration tests
        timeout-minutes: 24
        run: ./gradlew --no-daemon integrationTest

      - name: Upload JUnit XML and logs
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: integration-results-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            build/test-results/integrationTest/**
            build/reports/tests/integrationTest/**
            build/ci-logs/**
          if-no-files-found: warn
```

### Practical behavior

- `timeout-minutes` at the job level sets the outer ceiling; at the step level, it sets a tighter limit leaving time for downstream steps.
- `if: ${{ always() }}` lets uploads run even after test failures per GitHub Actions semantics. It **never guarantees** uploads succeed if runners vanish, hard timeouts/kills strike, or artifact storage disconnects.
- When Testcontainers runs strictly inside the test process, cleanup belongs to Testcontainers and runner isolation. If workflows provision external resources directly, add an owner-scoped cleanup step—never wiping "every container" on a runner.
- Distinguish test failures from cancellations via job conclusions and logs; JUnit XML may be incomplete if the JVM died hard.

### Relationship between job and step timeouts

If the test step starts only after 10 minutes of setup, `timeout-minutes: 24` will **not** fire before the 30-minute job timeout. Size step limits below worst-case remaining budgets, or enforce an elapsed-time wrapper started at job entry. Never assume `24` guarantees 6 minutes left for uploads.

### Conditional cleanup steps

An `if: always()` step calling a cleanup script can sweep external workflow-created resources. However, on manual cancellation, whether downstream steps run, how much grace applies, and when force kills trigger depend on the platform. When cleanup is mandatory to protect environments, run an **external reaper** independent of workflow steps.

## 19. GitLab CI: script, after_script, and job deadlines

In GitLab CI, job timeouts come from project or runner settings, and certain versions support per-job timeouts or runner timeout variables. Verify your exact **GitLab and Runner versions** before copying configs.

Illustrative template:

```yaml
integration_tests:
  stage: test
  image: eclipse-temurin:21-jdk
  variables:
    RUNNER_SCRIPT_TIMEOUT: 24m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 3m
  script:
    - ./gradlew --no-daemon integrationTest
  after_script:
    - ./ci/cleanup-owned-integration-resources.sh
  artifacts:
    when: always
    expire_in: 7 days
    paths:
      - build/test-results/integrationTest/
      - build/ci-logs/
    reports:
      junit: build/test-results/integrationTest/*.xml
```

### What to verify in your real environment

- Do your runner and GitLab version support these timeout variables and duration formats?
- Does the job timeout exceed `script + after_script + artifact upload`?
- Does `after_script` run on cancelled jobs or lost runners in your version?
- Is the cleanup script restricted to **run-owned resources** rather than deleting arbitrary project resources?
- Do `when: always` artifacts actually upload on job cancellation, or only on `script` failure?

`after_script` suits diagnostics/cleanup **while runners stay alive**, yet cannot undo external effects on force kills. Certain cancellations or hard timeouts skip scripts and uploads entirely. Never write acceptance criteria claiming "`after_script` always runs" without verifying platform behavior.

## 20. Jenkins Pipelines: block timeouts and post cleanup

In Jenkins Declarative Pipelines, timeouts attach at pipeline or stage scope:

```groovy
pipeline {
  agent any

  options {
    timeout(time: 30, unit: 'MINUTES')
  }

  stages {
    stage('Integration tests') {
      steps {
        sh './gradlew --no-daemon integrationTest'
      }
    }
  }

  post {
    always {
      // Runs only while the Jenkins agent remains connected and active.
      archiveArtifacts(
        artifacts: 'build/test-results/integrationTest/**/*.xml',
        allowEmptyArchive: true
      )
      junit(
        testResults: 'build/test-results/integrationTest/*.xml',
        allowEmptyResults: true
      )
    }
  }
}
```

`post { always { ... } }` is a pipeline hook, yet lost agents, VMs, or connections prevent reporting. When setting `allowEmptyResults: true` so reporting doesn't mask earlier failures, add **explicit guards** failing the job if test count = 0 or the test command never completed. For external cleanup, run bounded `post`/cleanup scripts reporting failures alongside external reapers.

### Never treat all three platforms identically

| Concept | GitHub Actions | GitLab CI | Jenkins |
|---|---|---|---|
| Overall job timeout | `jobs.<id>.timeout-minutes` | Project/runner or job config per version | `timeout` option/step |
| Test step limit | `steps[].timeout-minutes` | Runner script timeout/related config | `timeout { ... }` around test stage |
| Post-failure hooks | `if: always()` | `after_script`, `artifacts: when: always` | `post { always { ... } }` |
| Hard cancellation | Runner/platform-specific | Runner/platform-specific | Agent/executor-specific |
| Cleanup guaranteed if host dies | No | No | No |

**Critical requirement:** read documentation for your exact platform and version—defaults, cancellation order, and artifact behavior evolve; examples above show patterns, not vendor guarantees.

## 21. JUnit XML and artifacts when jobs terminate incomplete

When a JVM or CI job is killed, the JUnit engine may not flush complete XML. Many tools write reports per test class/suite completion rather than per assertion. Thus **missing XML never implies zero failures**, and partial XML with fewer results than expected never proves the remainder passed.

### Three kinds of evidence to retain

1. **Structured test results:** JUnit XML/HTML, test counts, failures/errors/skipped, durations, test names.
2. **Execution diagnostics:** test stdout/stderr, container/app logs, last test started, thread dumps where possible, CI run/job/attempt IDs.
3. **Resource/teardown evidence:** surviving containers, DB connections, Kafka consumers, cleanup actions, resource manifests, and external reaper statuses.

### Minimal reporting contract

```json
{
  "runId": "integration-4812-attempt-2",
  "jobOutcome": "TEST_TIMED_OUT",
  "testCommandExitCode": 124,
  "testsExpected": 120,
  "testsReported": 87,
  "reportComplete": false,
  "lastTestStarted": "OrderKafkaIT.redeliveryDoesNotDuplicate",
  "cleanup": {
    "attempted": true,
    "complete": false,
    "outstandingResources": ["topic:it-integration-4812-2-events"]
  }
}
```

**This schema is illustrative**; build tools do not emit all these fields automatically. Exact `testsExpected` is hard when tests are dynamic or parameterized; capture initial discovered counts at startup instead. Where counts are unreliable, record `unknown`/`null` rather than guessing from XML.

### Never trust green builds with zero tests

`./gradlew integrationTest` can discover zero tests due to wrong source sets, filters, or naming. Check JUnit executed test counts, Gradle/Maven task outcomes, report freshness, and new run-scoped files. Never accept stale XML from workspace caches as evidence.

### Controlled artifact collection sequence

```text
1. Run starts: create run metadata + logging sink
2. Each test phase: flush important logs/heartbeat if needed
3. Test returns/fails: write test report + diagnostics
4. Cleanup: record attempted/completed/partial
5. Upload: include report + logs + resource manifest
6. External monitor: mark incomplete if upload/report never arrived
```

If a hard job timeout strikes at step 3, zero time remains for uploads. For high-risk suites, stream **progress/heartbeats to external storage** during execution rather than relying solely on one post-step upload.

## 22. Grabbing logs and thread dumps before force kills

When test steps approach their deadline, a live watchdog can collect diagnostics **before** runners kill the process—invaluable for deadlocks, connection leaks, and hung consumer polls.

### Recommended collection priority

| Diagnostic | Helpful insight | Caveat |
|---|---|---|
| Last test started + timestamp | Which test was waiting at timeout | Exclude tokens/PII |
| JVM thread dump | Deadlocks, blocked JDBC/HTTP, thread states | JVM must be alive; cap size |
| Hikari active/idle/pending | Pool starvation / connection leaks | Metric names vary by instrumentation |
| Kafka consumer group assignment/lag | Polls, rebalances, uncommitted offsets | Requires broker/API permissions |
| PostgreSQL `pg_stat_activity` | SQL blocked on locks/transactions | Never log literal secrets |
| Docker/container status | Crashes/OOMs/restarts, logs | Query run-owned containers only |
| Leased HTTP client connections | Unclosed response bodies / leaks | Client-transport specific |
| OOM/process memory | Memory pressure and forced kills | Never make sensitive logs public |

### Illustrative JVM thread dump

```bash
# Target only the test JVM PID owned by this run while alive.
jcmd "$TEST_JVM_PID" Thread.print > \
  "$CI_DIAGNOSTICS_DIR/thread-dump.txt"
```

`jcmd` requires a compatible JDK and attach permissions; hardened containers or CI environments may block attach. Avoid blindly sending `kill -QUIT` to shared processes, which alters global logging/behavior. Target strictly by ownership.

### Bounded diagnostics

Diagnostic commands themselves can hang if the Docker daemon or database stalls. Give each diagnostic command a short timeout well under remaining cleanup budget, and never let diagnostic errors obscure the primary exception or test failure.

## 23. Watchdogs, heartbeats, and detecting stuck jobs

Job-level timeouts are the backstop, whereas watchdogs detect "zero progress" much sooner:

- Runner/test processes emit `last_progress_at` or phase-tagged heartbeats.
- Watchdogs track monotonic elapsed time since the last progress update.
- Upon crossing thresholds, watchdogs gather diagnostics and request graceful stop.
- If non-terminal after grace, let CI hard timeouts or isolated supervisors force-stop.

### Heartbeats do not replace terminal-state oracles

A worker can emit heartbeats indefinitely while stuck on a DB transaction; "alive" does not mean "making progress." Alongside heartbeats, measure completed tests, processed events, active threads/connections, and current phase duration. Heartbeating inside an infinite loop can **mask logic deadlocks**.

### Distinguishing zero progress from legitimately slow phases

A large database migration might legitimately run 8 minutes without completing a single JUnit test. Heartbeats need phase-aware thresholds:

| Phase | Probe | Warning example |
|---|---|---|
| Docker image pull | Download/startup logs | Zero byte/log progress for several minutes |
| Spring context | Context startup status | Unready past startup deadline |
| JUnit execution | Last test started/completed | One test exceeds per-test budget |
| Kafka polling | Event lag/consumer state | Expected event missing past await deadline |
| Cleanup | Remaining resource count | Unchanged past cleanup budget |
| Upload | Artifact service progress | Upload incomplete before safety margin |

Tune thresholds from observed latency; otherwise watchdogs turn normal CI load into false cancellations.

### Where should the watchdog run?

An in-JVM watchdog can stall when the JVM deadlocks or hits OOM. A separate process on the runner observes better, yet still vanishes if the runner dies. External CI monitoring detecting lost job heartbeats and triggering reapers via run metadata forms the final layer.

## 24. Cleanup and Kubernetes/containers: orchestration limits

When CI launches ephemeral Kubernetes Jobs/Pods instead of local Testcontainers, cancellation semantics differ from local Docker:

- Kubernetes enforces grace termination via `terminationGracePeriodSeconds` per Pod before force-killing.
- `preStop` hooks and app `SIGTERM` handlers are best effort, sharing that same grace budget.
- Job TTL controllers (e.g., `ttlSecondsAfterFinished` when configured) delete finished Jobs/Pods, **without** deleting external database rows, bucket objects, or Kafka topics.
- Finalizers can block deletion if responsible controllers stall; cleanup must not block forever.

### Scoped ownership policy

```yaml
metadata:
  labels:
    app.kubernetes.io/managed-by: integration-ci
    integration.example.com/run-id: "4812-2"
spec:
  ttlSecondsAfterFinished: 1800
```

This YAML shows only labels and one sample Kubernetes Job field—**not a complete apply-able manifest**. In shared namespaces, cleanup should match label selectors combined with owner/namespace allowlists and terminal-run checks. Never wipe an entire namespace because one test cancelled.

### Application shutdown and databases

A Spring Boot container receiving `SIGTERM` can execute graceful web-server shutdown and close executors/JDBC pools when configured properly, yet Kubernetes kills processes once grace expires. For committed external mutations, rely on durable operation state and reconciliation rather than expecting termination callbacks to roll back all side effects.

## 25. Cleanup permissions and security

Cleanup scripts carry delete rights and typically run with CI credentials, making scoping mistakes a **security risk**.

### Best practices

1. Read CI run IDs from the platform and sanitize into safe project/topic/prefix names; never concatenate arbitrary strings into unquoted delete commands.
2. Restrict cleanup identities strictly to test namespaces, projects, and bucket prefixes—never grant production delete permissions.
3. Never run `docker system prune --volumes` on shared daemons.
4. Never run `TRUNCATE`/`DROP DATABASE` on shared DBs unless the entire database is owned by the run under tight permissions.
5. Keep raw secrets, `Authorization` headers, DB passwords, and provider tokens out of diagnostics.
6. Log audit trails for external reapers (run ID, resource ID, reason, deletion time, outcome).
7. Enforce retention windows and access controls on artifacts holding test data or PII.

### Fail closed on invalid targets

Cleanup commands must abort if the run ID is empty, the project name lacks the required prefix, or target paths escape the authorized workspace. Across PowerShell and Linux, base deletions on **validated paths**—rejecting `..` and arbitrary globs from untrusted inputs. A safe cleanup failure is far better than deleting real data.

### Keep diagnostics from leaking secrets

Thread dumps and HTTP logs can expose request bodies, JWTs, idempotency keys, emails, or stack traces holding credentials. Apply redaction/sampling alongside access-controlled artifact retention. Retain sufficient error codes/context to debug without publishing customer data.

## 26. Test matrix for full-job timeouts and cancellation

Use these cases to design smoke/chaos tests for **runners and test environments**—not all belong in every PR. Scenarios killing JVMs or containers must run on isolated runners, never shared machines.

| ID | Given | Fault/stimulus | Oracle |
|---|---|---|---|
| `CI-01` | Suite completes normally | No fault | Tests pass, cleanup complete, artifacts complete |
| `CI-02` | Assertion fails | Test exits non-zero | Cleanup still runs, CI stays red |
| `CI-03` | JUnit test hangs | `@Timeout` fires | Failure logged, workers/resources leak-free |
| `CI-04` | Awaitility awaits Kafka | Expected record absent | Await deadline fails, poll loop stops |
| `CI-05` | HTTP stub sends no response | Read timeout | Client/body/connections released |
| `CI-06` | PostgreSQL lock wait | Statement/lock timeout | Transaction rolls back, pool capacity recovers |
| `CI-07` | Container startup unready | Startup timeout | Setup fails with diagnostics, job never hangs |
| `CI-08` | Test step nears budget | Step timeout fires | Job retains room for cleanup/reporting |
| `CI-09` | Test step exhausts budget | GNU timeout sends TERM | Exit code reflects timeout; trap attempted |
| `CI-10` | User cancels job | CI cancellation signal | Best-effort cleanup/report; final `CANCELLED` |
| `CI-11` | New commit supersedes old | Old run cancelled | Old/new resources never share keys |
| `CI-12` | JVM ignores SIGTERM | Force kill after grace | External reaper sweeps orphans |
| `CI-13` | Java `Future.cancel(true)` | Task ignores interrupts | Never falsely marked `terminal=true` |
| `CI-14` | Runner loses VM/network | No cleanup hooks fire | External monitor catches lost heartbeat |
| `CI-15` | Docker daemon unresponsive | Cleanup times out | Job exits cleanly, orphans logged |
| `CI-16` | Test fails, cleanup succeeds | Test exit code != 0 | Exit code never overwritten to 0 |
| `CI-17` | Test passes, cleanup fails | Cleanup rc != 0 | Job never marked PASS if cleanup mandatory |
| `CI-18` | Test fails, cleanup fails | Two errors | Primary test failure preserved, cleanup failure logged separately |
| `CI-19` | JUnit XML unflushed | Hard kill JVM | Report marked incomplete, 0 tests never passes |
| `CI-20` | Stale XML from prior run | Workspace cache stale | Never passes using stale artifacts |
| `CI-21` | Spring context cache | Per-class container stops | No datasource left pointing at dead container |
| `CI-22` | `RANDOM_PORT` HTTP test | JUnit rollback | Server-committed rows cleaned up explicitly |
| `CI-23` | Background worker still writing | Teardown starts | Awaits terminal state before deleting fixtures |
| `CI-24` | Consumer killed mid-DB-commit | Kafka redelivery | Business effect stays idempotent |
| `CI-25` | Two CI jobs parallel | Same shared Docker daemon | Job A cleanup never stops Job B containers |
| `CI-26` | Two test classes parallel | Shared PostgreSQL | Class A cleanup never deletes Class B rows |
| `CI-27` | Repeated cleanup call | Same run resources | Idempotent, zero out-of-scope deletions |
| `CI-28` | External resources past TTL | Stale reaper | Deletes only unowned expired resources |
| `CI-29` | Test status cancelled | Artifact step skipped by hard stop | External monitor marks incomplete |
| `CI-30` | 100 concurrent slow tests | Cancel 50 | Pool/thread counts recover or leak reported |
| `CI-31` | Secret in HTTP log | Upload diagnostics | Redaction and access controls enforced |
| `CI-32` | Report created post-test | Upload interrupted | Incomplete state surfaced clearly |
| `CI-33` | Kubernetes Job finished | TTL cleanup | Jobs/Pods swept per policy; external data handled separately |
| `CI-34` | Scheduler enters graceful shutdown | SIGTERM | Stops new jobs; in-flight work completes or stays leased |
| `CI-35` | Zero tests discovered | Build exits 0 | Guard fails on executed count = 0 |
| `CI-36` | Suite has skipped tests | Bad test selection | Reports skipped vs. executed and guards regression |

### Where to run which tests

- **Regular PR/main CI:** `CI-01/02/03/04/05/06/07/16/17/21/22/35` (matching real dependencies in use).
- **Dedicated CI infrastructure checks:** `CI-08/09/10/15/18/19/20/25/26/27/29/32`.
- **Isolated chaos/operations:** `CI-11/12/13/14/23/24/28/30/33/34/36`.

Never crash shared runners or kill shared Docker daemons just to "test hard cancellation." Use disposable VMs/runners or scripted process fixtures inside isolated namespaces/containers.

## 27. Reporting residual risks and acceptance criteria

A well-run pipeline does more than show green or red: reports clarify **whether cleanup had a chance to finish**, and if not, which owner or service sweeps orphans.

### Sample report

```text
Run: integration-4812-attempt-2
Trigger: pull_request
Service: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
CI platform: GitHub Actions, runner Ubuntu
Job budget: 30m
Setup: 3m10s
Test step: timeout at 24m
Cleanup budget: 2m
Report budget: 2m
Test result:
  Executed: 87
  Failures: 1
  Skipped: 0
  XML complete: false (step timeout)
Termination:
  Reason: TEST_STEP_TIMEOUT
  Cancellation observed: true
Cleanup:
  Spring/JVM teardown: partial
  PostgreSQL Testcontainer: stopped
  Kafka test topic: pending external reaper
  Temporary files: removed
Artifacts:
  JUnit XML: partial
  JVM thread dump: available
  Container logs: available
Residual:
  Kafka topic may remain until reaper confirms deletion
Owner:
  Integration CI maintainers
```

This illustrates report content, not fields emitted automatically by GitHub Actions. In practice, statuses aggregate from CI metadata, test reports, runner logs, and resource manifests.

### Acceptance criteria must separate three layers

| Layer | PASS criterion | When unmet |
|---|---|---|
| **Test functionality** | All selected tests executed and passed | `TEST_FAILED`/`TIMED_OUT`/`INCOMPLETE` |
| **Cleanup safety** | Owned resources terminal or verified under reaper | `CLEANUP_FAILED`/`PARTIAL` |
| **Reporting evidence** | Reports capture executed/skipped/errors and exit reason | `REPORT_INCOMPLETE` |

A job whose tests pass while mandatory cleanup fails **must not pass cleanly as if trouble-free**. Conversely, a manually cancelled run must not be treated as a code assertion failure just because the CI UI marks non-success.

### When is cleanup considered "complete"?

Not merely when a script prints `cleanup_end`. Require at least one boundary oracle:

- Run-owned Docker container IDs are no longer running.
- JDBC pools and worker threads hold no leaks while the JVM lives.
- Run DB fixtures are gone (barring rows retained intentionally for debugging under retention).
- Kafka topic/group/consumer resources are deleted or tracked by queryable reaper state.
- External object prefixes are deleted or governed by verified lifecycle/TTL rules.

After hard kills, the killed process cannot observe anything—rely on an external observer.

## 28. When changing the pipeline, test the cancellation path too

Every edit to CI deadlines or teardown warrants a verification question:

| Change | Regression risk | Required test/inspection |
|---|---|---|
| Shortening job timeout | Loses teardown time | Compare budget against worst-case setup |
| Changing JUnit `@Timeout` | Alters thread contexts/transactions | Integration rollback + worker termination tests |
| Adding a Kafka worker | Consumer still running during fixture delete | Stop/close/rebalance tests |
| Raising parallelism | Shared clock/DB/topic/port collisions | Multi-job isolation test |
| Upgrading Testcontainers image/extension | Container lifecycle shifts | Start/stop, context cache, reaper behavior |
| Changing artifact uploads | XML lost or stale | Report freshness/count assertions |
| Changing Docker Compose cleanup | Deletes shared stacks by mistake | Unique project name + scope check |
| Changing external reaper | Leaves orphans or deletes active resources | Lease/owner/retention guard tests |
| Changing runner OS | Signal/PowerShell/Unix semantics differ | Platform-specific cancellation smoke |
| Reordering job steps | Reports dropped after hard timeout | Test step deadline and margin |

### Short review checklist

Reviewers should verify: **does the job hard deadline exceed test + cleanup + report budgets?**, **does manual cancellation get a cleanup window?**, **which reaper handles force kills?**, **can cleanup errors overwrite test exit codes?**, and **can incomplete reports be separated from passing tests?**

## 29. Guided practice exercises

**Shared context:** A Spring Boot project has three test groups: `ApiPostgresIT` (database), `OutboxKafkaIT` (messaging), and `PartnerHttpIT` (HTTP stub). The CI job has a 30-minute hard timeout and normally finishes in 13 minutes. When the Kafka consumer misses an expected event, a `while(true)` loop spins forever; users also cancel jobs mid-run while workers can still insert rows. The goal is not merely setting a 30-minute timeout, but designing **detection → cooperative cancellation → evidence capture → owned cleanup → accurate reporting**.

### Exercise 1 — Separating six deadlines

Given hypothetical settings:

```text
Job: 30 minutes
Test step: 26 minutes
JUnit @Timeout: 90 seconds
HTTP response timeout: 7 seconds
PostgreSQL statement_timeout: 5 seconds
Kafka Awaitility.atMost: 12 seconds
Cleanup/report: no explicit limit
```

Identify which layer risks exhausting the budget and how to fix it. If setup takes 7 minutes before the step starts, does a 26-minute test step fit a 30-minute job?

**Guided answer:** No—7 + 26 = 33 minutes exceeds the hard job limit before cleanup/reporting. Bound the step by remaining overall budget or set the step limit below worst-case remaining time. Give cleanup/reporting explicit caps. Per-test 90s does not stop underlying I/O automatically; HTTP/PostgreSQL/Kafka timeouts must be configured properly.

### Exercise 2 — Handling return codes in shell scripts

Given script:

```bash
./gradlew integrationTest
docker compose down
exit 0
```

Propose fixes so that:

1. Test failures never turn into success.
2. Cleanup runs even when the test command fails.
3. Cleanup stops only the run's Compose project.
4. Cleanup cannot block indefinitely.
5. Manual `TERM` exits non-zero.

**Guided answer:** Use `set -Eeuo pipefail`, `trap EXIT/INT/TERM`, preserve `$?`, use a unique project name, and wrap cleanup in GNU `timeout` where supported. Keep an external reaper for hard kills or runner loss.

### Exercise 3 — JUnit timeouts and transactions

A test uses:

```java
@Test
@Transactional
void createOrder() {
    assertTimeoutPreemptively(
        Duration.ofSeconds(5),
        () -> service.createOrder(request));
}
```

Why can committed rows remain despite the test-managed rollback?

**Guided answer:** Preemptive assertions can run the lambda on another thread lacking the thread-bound Spring test transaction. The service starts and commits an independent transaction. Use non-preemptive timeouts or cooperative I/O bounds, inspect committed DB state, and never rely on `@Transactional` test methods to prove HTTP-thread behavior.

### Exercise 4 — Bounded Kafka polling

Broken code:

```java
while (true) {
    var records = consumer.poll(Duration.ofSeconds(1));
    if (containsExpectedEvent(records, eventId)) break;
}
```

How do you stop after 12 seconds total, close the consumer, and log the event ID on timeout?

**Guided answer:** Wrap the loop in a monotonic elapsed budget or Awaitility `atMost(12s)`. Close the consumer in `finally`, use unique group/event IDs, and log the last poll status. `poll(1s)` bounds only each individual poll, not total loop duration.

### Exercise 5 — PostgreSQL locks hanging tests

Transaction A holds a row lock; Transaction B runs `SELECT ... FOR UPDATE` and blocks. Choose:

- `lock_timeout`/`statement_timeout`.
- Test-method bound.
- Connection release and rollback approach.
- How to verify Hikari active counts recover.

**Guided answer:** Test against real PostgreSQL Testcontainers using two latch-coordinated threads/transactions, both enforcing timeouts; release A and roll back B inside `finally`. Never mock a repository to throw `TimeoutException` and call it JDBC lock cancellation testing.

### Exercise 6 — Spring RANDOM_PORT and test-managed rollbacks

A `@Transactional` JUnit method calls a `RANDOM_PORT` server via HTTP. The server returns HTTP 201 and commits a DB row. After JUnit rolls back, the row stays.

**Guided answer:** The HTTP server executes in a separate thread/transaction; test rollback never touches server commits. Assign unique IDs, clean up by operation ownership, and await terminal workers before deleting. Use isolated Testcontainers schemas/containers when stronger isolation is needed.

### Exercise 7 — Container lifecycle out of sync with Spring context cache

`RepositoryPostgresIT` uses a per-class `static @Container`; the next class reuses the cached Spring context/`DataSource` after the first container stopped.

**Guided answer:** Align context and container lifecycles—e.g., `@DirtiesContext(AFTER_CLASS)` for per-class containers, or a shared container whose lifetime spans all cached contexts. Never crank up connection timeouts to hide stale `DataSource` errors.

### Exercise 8 — Workers ignoring interrupts

Create a test-only worker awaiting a latch while deliberately swallowing `InterruptedException`. JUnit calls `future.cancel(true)` and sees `isCancelled() == true`.

Prove the worker hasn't terminated using a `workerFinished` latch, then release the gate in `finally` and await with a deadline. Explain why infinite loops are forbidden in CI.

**Guided answer:** A cancelled `Future` reflects only the handle's state. Require completion latches/active-worker metrics, I/O timeouts, and resource shutdown. Always release gates inside `finally` so broken tests never hang runners.

### Exercise 9 — Manual cancellation and report status

A new PR triggers CI to cancel an older run after 3 of 100 tests. The runner uploads 3 XML results; 97 tests never ran.

**Guided answer:** The job is `CANCELLED`/`INCOMPLETE`, neither `TEST_FAILED` nor `PASS`. Report observed tests, superseded-run reason, cleanup status, resource IDs, and reaper details if applicable. Never count the 97 unexecuted tests as "skipped"; separate **not executed** from actual `@Disabled`/JUnit skips.

### Exercise 10 — Job A cleanup must not delete Job B resources

Two parallel CI runs A and B share one Docker daemon and PostgreSQL instance, creating orders, Kafka topics, and Compose stacks.

**Guided answer:** Use run IDs + ownership labels, unique Compose projects, topic/group prefixes, unique test tenant/order IDs, or dedicated schemas/containers. Write a test where A's cleanup runs while asserting B continues working with intact data. Never run daemon-wide Docker prunes or `TRUNCATE` shared tables.

### Exercise 11 — Force-killing the JVM

On a disposable runner/VM, start a test process creating a container/temporary external resource, then hard-kill it to simulate skipping `finally`.

Verify that `@AfterAll`/shutdown hooks cannot be sole cleanup owners, and describe a reaper using owner/lease/retention checks. Never run this drill on shared runners.

**Guided answer:** Hard kills bypass all in-JVM logic. External observers detect terminal runs or lost heartbeats, locate matching labels/prefixes, and sweep past grace. If the reaper fails, report orphan/cleanup failure rather than PASS.

### Exercise 12 — Partial JUnit XML on timeout

A job runs 120 test cases. Near timeout, 87 results flush to XML; the shell script still attempts artifact uploads. How do you distinguish unexecuted from skipped tests without losing failing stack traces?

**Guided answer:** Preserve run metadata, discovered counts, last-started markers, logs + partial XML, `reportComplete=false`, and exit reasons. Verify report freshness/run IDs and reject count=0 as success.

### Exercise 13 — Cleanup fails after a test already failed

JUnit exits non-zero from a test assertion, then `docker compose down` returns 1 because the Docker daemon disappeared.

**Guided answer:** Never flip the exit code to 0. Keep the primary test failure and log `CLEANUP_FAILED` separately; audit outstanding containers/topics for reaper sweep. If tests PASSED while mandatory cleanup FAILED, mark the job non-success or infrastructure failure per policy.

### Exercise 14 — Sizing CI timeout budgets

A suite has 4 min setup, 2 min DB migration, 13 min typical / 17 min P99 JUnit execution, 1 min P99 cleanup, and 2 min P99 report upload. The hard job limit is 25 minutes.

Propose step budgets and margin. Should the test step timeout be 22 minutes?

**Guided answer:** P99 totals 4 + 2 + 17 + 1 + 2 = 26 minutes, already over 25 minutes. Speed up startup, parallelize/split jobs, or raise the job limit with approval. Setting the test step to 22 minutes starves cleanup/uploads after setup without fixing the overrun.

### Exercise 15 — Writing a verification-scope report

Complete the template:

```text
Requirement: CI-CANCEL-009
Test: IntegrationJobCancellationSmokeIT
Real:
  CI runner cancellation, JUnit process,
  Spring TestContext, PostgreSQL Testcontainers
Test-only:
  Controlled long-running worker; run-specific resource labels
Stimulus:
  Graceful cancel during active integration test
Evidence:
  Nonzero terminal status; executor close; containers stopped;
  partial JUnit report labeled incomplete; no cross-run deletion
Excluded:
  SIGKILL cleanup, host power loss, external S3 sandbox side effects
Residual:
  Orphaned resources after hard kill handled by external reaper
```

**Passing criteria:** Reviewers can separate intentional cancellation, expired deadlines, and hard kills. A test checking only `Future.isCancelled()` without inspecting resource states is **insufficient**.

## 30. Acceptance checklist for full-job timeouts and cleanup

### A. Budgets and deadline types

- [ ] Overall workflow/job timeouts and enforcing owners are defined.
- [ ] Job, test step, JUnit, I/O, and cleanup timeouts are clearly separated.
- [ ] Job time budgets reserve setup, cleanup, artifact/reporting, and safety margins.
- [ ] Step/test deadlines stay strictly below remaining time before the hard job limit.
- [ ] No individual test sets `@Timeout` equal to the entire job limit.
- [ ] Poll loops enforce overall bounded deadlines, not just per-poll timeouts.
- [ ] JDBC locks/queries, HTTP connect/read/acquire, and Kafka poll/delivery enforce proper timeouts.
- [ ] Testcontainers startup/readiness is bounded so failures never hang CI.
- [ ] In-process elapsed deadlines use monotonic clocks rather than wall clocks.
- [ ] Setup, test, teardown, and upload durations are measured separately.
- [ ] Timeouts derive from latency/CI history and failure modes rather than endless inflation against flakes.

### B. Cancellation and process lifecycles

- [ ] Handling is planned for normal pass, test failure, timeout, manual cancel, and runner loss.
- [ ] Cancellation signals halt new work admission before cleanup starts.
- [ ] Workers/executors honor cooperative cancellation/interrupts at safe points.
- [ ] `Future.cancel(true)` is never mistaken for proof a thread stopped.
- [ ] `shutdownNow()` is never treated as proof all tasks terminated.
- [ ] `awaitTermination` enforces finite timeouts and logs remaining active workers.
- [ ] HTTP response streams, JDBC resources, and Kafka clients close/abort cleanly.
- [ ] Committed server-side transactions are never assumed rolled back upon client/CI cancel.
- [ ] Grace periods are bounded; overruns report partial cleanup and let runners exit.
- [ ] `finally`/shutdown hooks are never trusted to run after force kills, OOM kills, or runner loss.
- [ ] `Thread.stop()` and wiping all processes on shared runners are forbidden.

### C. Spring, JUnit, and Testcontainers

- [ ] JUnit `@Timeout` semantics/`threadMode` align with Spring TestContext.
- [ ] `assertTimeoutPreemptively` is avoided when preserving Spring transactions/`ThreadLocal`s.
- [ ] Test-managed `@Transactional` is never used to simulate cleaning up `RANDOM_PORT` HTTP writes.
- [ ] `@AfterEach`/`@AfterAll` delete only test-owned fixtures.
- [ ] Context caches never hold datasources pointing at stopped Testcontainers.
- [ ] `@Container` lifecycles and `@DirtiesContext` align properly.
- [ ] Shared Testcontainers are never stopped between test methods still using them.
- [ ] Dynamic ports inject via `@DynamicPropertySource` or equivalent.
- [ ] Reusable containers are disabled on shared CI unless governed by strict owner/lifecycle policies.
- [ ] Ryuk/reaper is never assumed to delete resources outside Testcontainers.
- [ ] Async latches/fixtures use `finally` gate releases and bounded waits.
- [ ] PostgreSQL/Kafka tests assert committed states/consumer effects rather than logs alone.

### D. Resource scope and safety

- [ ] Each CI run/attempt uses a unique, valid resource-naming key.
- [ ] Docker Compose project names, bucket prefixes, topics, and groups are scoped by run.
- [ ] `docker system prune --volumes` is never run on shared daemons.
- [ ] Shared databases are never `TRUNCATE`d/`DROP`ped outside resource ownership.
- [ ] Cleanup routines are idempotent and tolerate already-absent resources.
- [ ] Resource manifests/labels identify owners and resource IDs.
- [ ] External reapers verify terminal runs or expired leases past grace before deleting.
- [ ] Active owners/leases block reapers from deleting live resources.
- [ ] Cleanup identities hold least privilege without production delete rights.
- [ ] Arbitrary user-provided paths/globs are banned from destructive commands.
- [ ] Diagnostic collection and artifacts never leak secrets, PII, or `Authorization` headers.
- [ ] Cleanup failures are logged with owners/alerts when outstanding resources remain.

### E. CI providers and reporting

- [ ] Runner/platform versions match the exact timeout/cancellation semantics used.
- [ ] `always()`/`after_script`/`post { always }` hooks are not treated as guarantees after hard kills.
- [ ] Failing test exit codes survive cleanup rather than being overwritten by `exit 0`.
- [ ] When mandatory cleanup fails after passing tests, CI refuses a false green.
- [ ] `FAILED`, `TIMEOUT`, `CANCELLED`, and `INFRA_FAILED` are classified distinctly.
- [ ] JUnit XML uploads on normal failures whenever the runner stays alive.
- [ ] Missing JUnit XML or 0 executed tests never counts as PASS.
- [ ] Report freshness and run/attempt identifiers are verified.
- [ ] Partial XML is labeled incomplete rather than mixed with JUnit skipped tests.
- [ ] Last-test/phase heartbeats or traces pinpoint hung tasks.
- [ ] Diagnostic commands enforce timeouts and never hide primary failures.
- [ ] External monitors flag jobs losing heartbeats or reports as incomplete.
- [ ] Artifact retention and access controls match log data sensitivity.
- [ ] Cancellation paths have been tested on isolated runners for every supported platform.
- [ ] Regression tests confirm run A's cleanup never affects run B.
- [ ] Final reports list uncleaned resources, reasons, and external owners.

## 31. Summary

**Managing full-job timeouts and cancellation cleanup means designing a bounded termination protocol** for the entire integration pipeline—not merely typing a `timeout-minutes` number into CI YAML.

A trustworthy suite layers its defenses: HTTP/JDBC/Kafka deadlines prevent infinite waits, `@Timeout`/Awaitility catch stalled tests, test-step timeouts reserve teardown windows, and hard job limits protect runners. Every phase gets a clear budget; total setup, tests, cleanup, and reporting must stay below the hard ceiling. Measure in-process elapsed budgets with monotonic clocks while using UTC wall clocks for audit timestamps.

On test failures or CI cancellations, **stop new work → cancel tasks cooperatively → await terminal states with bounds → close resources → grab diagnostics → clean up owned resources by run → emit reports**. Never wipe shared daemons or databases indiscriminately. Never expect `finally`, `@AfterEach`, Testcontainers reapers, or CI `always`/`after_script`/`post` hooks to survive `SIGKILL` or dead runners: TTLs, external reapers, leases/fencing, and resource manifests form the final safety net.

Finally, separate **test assertion failures**, **test/step/job timeouts**, **manual cancellations**, **infrastructure failures**, and **partial cleanups/reports**. Zero tests or incomplete XML never qualify as PASS. Cancelled runs do not automatically indicate code bugs. Keeping CI stable rests on **exact timelines, observed terminal states, scoped cleanup records, and honest reporting of missing evidence**.

**Self-check question:** With a 30-minute hard job timeout, should the JUnit test step run for 30 minutes? If `future.cancel(true)` returns true while a worker still holds a JDBC connection, is cleanup done? If the runner dies and `finally` never fires, what cleans up the Kafka topic? If JUnit XML holds 87 results out of 120 tests, are 87 passing and 33 skipped? A solid cancellation design answers with **budgets, ownership, terminal-state oracles, residual risks, and reporting**—never hoping CI post-steps will always run.
