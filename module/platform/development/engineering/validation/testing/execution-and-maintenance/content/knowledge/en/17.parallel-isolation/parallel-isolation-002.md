# Choosing Parallelism Levels by Resource and Test Type

Running tests in parallel can shorten feedback time, increase runner utilization, and allow pipelines to complete more checks within the same window. However, adding workers does not proportionally reduce runtime. Once CPU, memory, database connection pools, browser slots, or shared services saturate, adding workers can slow the entire suite down and increase flaky tests.

**Choosing parallelism levels by resource and test type** means deciding how many tests execute concurrently, how work is partitioned, and how resources are isolated based on each test group's characteristics. The right parallelism level balances throughput, completion time, stability, runner cost, and failure diagnosability.

This lesson explains how to classify tests by resource consumption, determine concurrency limits, select parallelism levels in Maven, Gradle, and browser automation, isolate shared data and resources, and tune worker counts from real metrics.

After this lesson, learners can:

- Distinguish parallelism at the test method, class, process, module, shard, and browser worker levels.
- Estimate concurrency limits from CPU, RAM, connection pools, browser slots, and rate limits.
- Choose tailored strategies for unit, integration, API, UI, and async tests.
- Configure parallelism levels in Maven Surefire/Failsafe, Gradle, JUnit, and Playwright.
- Avoid multiplying worker counts unintentionally across build tools, test frameworks, and CI.
- Isolate test data, databases, files, ports, queues, and shared accounts.
- Identify contention, race conditions, deadlocks, and concurrency-induced flaky tests.
- Scale workers incrementally while measuring throughput, latency, and failure rates.
- Identify tests that must run sequentially and manage controlled serial groups.
- Persist configurations, metadata, and evidence to reproduce CI outcomes.

## 1. What Is Parallelism in a Test Suite?

Parallelism is the ability to execute multiple units of work at the same time. In a test suite, a unit may be a test method, test class, JVM process, module, browser worker, or CI shard.

The goal is usually to reduce wall-clock time: the real elapsed time from when the suite starts until it finishes. Total CPU time may not decrease; sometimes it rises due to context switching, process startup, and contention.

### 1.1. Distinguishing Parallelism and Concurrency

These two terms are often used side by side:

- **Concurrency:** multiple tasks making progress over a time period; they may alternate on the same CPU.
- **Parallelism:** multiple tasks genuinely executing simultaneously on different cores or workers.

A test suite can be concurrent without running truly in parallel if the runner is allocated only one CPU core. For I/O-bound tests, multiple workers can still make good progress because some workers wait on networks or databases while others continue.

### 1.2. Parallelism Does Not Automatically Create Isolation

Running two tests concurrently is only safe when they do not collide on shared state or have proper synchronization mechanisms in place.

For example:

- Test A creates order `ORD-100`.
- Test B also uses `ORD-100`.
- Test A cleans up the order while Test B is still asserting on it.
- Test B fails even though product logic is correct.

The problem here is shared data, not worker count. Before increasing parallelism, determine which tests are independent and which resources need isolation.

### 1.3. Wall-Clock Time and Throughput

Suppose 100 tests each take 10 seconds:

- Ideal sequential time: roughly 1,000 seconds.
- Ideal 4-worker time: roughly 250 seconds.
- Ideal 8-worker time: roughly 125 seconds.

These are theoretical bounds assuming equal test durations and zero overhead or contention. Reality can be slower due to startup, database locks, networks, queues, and shared resources.

## 2. Levels of Parallel Execution

Not every build system controls parallelism at the same layer. You need to know how many workers each layer adds.

| Level | Concurrent execution unit | Example | Key considerations |
|---|---|---|---|
| Test method | Multiple methods in the same test class | JUnit parallel execution | Shared fields and lifecycles can collide |
| Test class | Multiple classes running concurrently | JUnit/TestNG class parallelism | Static state and shared fixtures |
| Test process | Multiple JVMs or worker processes | Maven forks, Gradle Test workers | Consumes RAM and startup time |
| Module/project | Multiple modules built together | Maven reactor, Gradle parallel projects | Shared dependencies and resources |
| CI shard | Suite split across multiple jobs | 4 CI jobs running subsets of tests | Requires duration balancing and environment isolation |
| Browser worker | Multiple browser contexts/sessions | Playwright workers, Selenium Grid | Browsers consume CPU/RAM and session slots |
| Distributed worker | Multiple runners or agents | Test farm | Requires managing shared data and infrastructure |

### 2.1. In-Process Parallelism

Frameworks can run multiple test methods or classes on threads within the same JVM. This avoids spawning multiple JVMs, but requires thread-safe test code and fixtures.

Examine:

- Static mutable fields.
- Mutable singleton beans.
- Shared mocks or test servers.
- Fixed file paths.
- Shared in-memory databases.
- Test lifecycles creating and deleting the same fixtures.

### 2.2. Multi-Process Parallelism

Build tools can launch multiple JVMs/processes to execute tests. Each process has its own heap and static state, reducing some in-memory conflicts. However, they can still share databases, filesystems, ports, queues, browser grids, and external APIs.

Separating processes does not equal isolating the entire environment.

### 2.3. CI Shard-Level Parallelism

CI can split a suite into multiple independent jobs. Each job receives a subset of tests based on tags, file lists, packages, or historical durations.

Sharding helps when a single runner lacks CPU/RAM or the suite is too large. Yet if jobs share one database or account, shards can still collide. Namespace data by run and shard.

### 2.4. Nested Parallelism

A pipeline might simultaneously enable:

- 3 CI jobs.
- Each job running 2 Maven forks.
- Each fork running 4 test threads.

The total number of potentially concurrent tests can reach 24, excluding module/task parallelism. If each test also opens a browser or fires multiple API calls, actual load is even higher.

Map out every worker layer before raising any number.

## 3. Classifying Tests by Resource Profile

Test groups have distinct resource profiles. A worker count suited for unit tests may be far too high for browser tests or integration tests sharing a database.

| Test type | Primary resources | Characteristics | Typical strategy |
|---|---|---|---|
| Pure unit tests | CPU, small heap | Fast, minimal I/O, minimal external state | High parallelism if tests are independent |
| Component tests | CPU, processes, local services | Uses fixtures and mocked dependencies | Parallel by class/process after fixture isolation |
| Database integration | DB connections, locks, I/O | Subject to contention and transactions | Moderate parallelism, dedicated data/schemas |
| API integration | Network, DB pool, service quota | I/O-bound, may call downstream dependencies | Parallel within rate limits and connection budgets |
| Browser UI | CPU, RAM, browser sessions | Heavy, slow startup | Workers bounded by runner/Grid capacity |
| Async/message tests | Queues, workers, DB, timing | Eventual consistency, shared consumers | Parallel by queue/namespace and correlation ID |
| Performance/load tests | CPU, network, target capacity | Intentionally generates load | Controlled via dedicated load profiles, not default suite workers |
| Global-state-dependent tests | Shared accounts, singletons, global config | Highly prone to conflicts | Serial or clearly scoped locks |

### 3.1. Unit Tests

Pure unit tests usually tolerate high parallelism because they need no database or browser. Still, unit tests can be non-thread-safe if they:

- Modify system properties.
- Change default locale/timezone.
- Write to fixed files.
- Use static mutable caches.
- Share mock objects across tests.
- Mutate a global clock or environment abstraction.

Do not judge safety purely from the label "unit test." Inspect actual side effects.

### 3.2. Database Integration Tests

Database tests can be constrained by:

- Connection pools.
- Database max connections.
- Row/table locks.
- Transaction duration.
- Disk I/O.
- Concurrent migrations or cleanups.
- Duplicate fixture data.

They can run in parallel if tests use unique IDs and do not hold locks on the same resources for long. If multiple tests update the same row or truncate the same table, adding workers usually increases contention.

### 3.3. API Integration Tests

API tests often wait on network and service responses, making them good candidates for concurrency. However, account for:

- API rate limits.
- Service connection pools.
- Server-side thread pools.
- Underlying databases.
- External sandbox quotas.
- Retries/backoff.
- Queue backlogs if the API enqueues work.

Worker counts must fit within both the runner's budget and the target system's budget. A beefy runner does not mean the staging API can handle matching load.

### 3.4. Browser UI Tests

Browser tests consume substantial CPU and RAM. Each browser session can spawn multiple processes, tabs, renderers, and GPU-related resources. Suitable worker counts depend on browser choice, page complexity, video/trace recording, and viewport dimensions.

With Selenium Grid, limits also depend on available slots on nodes. Do not configure 10 workers if the Grid has only 4 session slots and tests end up waiting in a queue.

### 3.5. Async and Message Tests

Async tests may publish a message and wait for a worker to process it. When running in parallel, isolate:

- Queues/topics or routing keys if the test harness supports it.
- Correlation IDs and job IDs.
- Test data namespaces.
- Consumer groups or subscriptions.
- Owner-based cleanup.

If a test pops the first message off a shared queue, it can consume another test's message. That is an isolation bug even if workers do not share threads.

## 4. Determining Resource Limits

Do not pick worker counts by guesswork or CPU count alone. Safe parallelism is usually bounded by the tightest resource in the chain.

### 4.1. Limits to Measure

Record at least:

- CPU cores allocated to the runner/container.
- Available RAM and peak usage.
- Browser session/slot count.
- Database max connections and pool sizes.
- Connections opened per test worker.
- API rate limits and quotas.
- Queue throughput and consumer capacity.
- Allocatable ports, file locks, and other resources.
- Artifact upload bandwidth and storage capacity.

### 4.2. Initial Worker Estimation Formula

You can estimate the bound per resource:

\[
W_{safe} \leq \min(W_{CPU}, W_{RAM}, W_{DB}, W_{Browser}, W_{API}, W_{Other})
\]

Where:

- \(W_{CPU}\): workers supported by the CPU budget.
- \(W_{RAM}\): workers supported by the RAM budget.
- \(W_{DB}\): workers supported by the connection/lock budget.
- \(W_{Browser}\): available browser sessions.
- \(W_{API}\): workers that stay under rate limits.
- \(W_{Other}\): limits from queues, ports, filesystems, or other dependencies.

For resources with measurable per-worker consumption:

\[
W_{RAM} = \left\lfloor \frac{M_{available}-M_{reserve}}{M_{worker,peak}} \right\rfloor
\]

\[
W_{CPU} = \left\lfloor \frac{C_{available}-C_{reserve}}{C_{worker,peak}} \right\rfloor
\]

These are starting estimates. Consumption is not always linear; benchmark and observe as load increases.

### 4.3. Example: Calculating Browser Worker Limits

Suppose a runner has:

- 8 vCPUs.
- 16 GB RAM.
- 2 vCPUs and 4 GB RAM reserved for OS, runner, and artifact processing.
- One browser worker peaks around 1.5 vCPUs and 2.5 GB RAM.
- Selenium Grid has 3 free slots allocated to this job.

Estimates:

- Remaining CPU budget is 6 vCPUs, allowing up to 4 workers under assumptions.
- Remaining RAM budget is 12 GB, allowing up to 4 workers.
- Grid provides only 3 slots.

The initial cap is 3 workers because Grid is the bottleneck. Start at 2 or 3 workers, measure duration, CPU/RAM, and failure rates, then adjust.

### 4.4. Example: Calculating Database Workers

Suppose a database allows at most 40 connections, other services reserve 10 connections, and each integration worker can hold 2 connections simultaneously.

Remaining budget is 30 connections:

\[
W_{DB} = \left\lfloor \frac{40-10}{2} \right\rfloor = 15
\]

15 is merely a raw connection cap. If tests update the same tables or hold long transactions, lock contention can lower safe worker counts substantially. Also distinguish the application-under-test connection pool from the test runner's own database connections.

### 4.5. Reserving Headroom for the System

Never allocate 100% of resources to test workers. The runner also needs capacity for:

- OS and CI agent.
- Build tool daemons.
- Browser drivers or Grid clients.
- Log/trace/video encoding.
- Artifact uploads.
- Local databases/queues if running in containers.
- Auxiliary processes.

If CPU/RAM hits limits continuously, tests can time out due to runner starvation rather than application defects.

## 5. Understanding Saturation Points and Diminishing Returns

As workers increase, throughput initially rises. Beyond a threshold, shared resources saturate and diminishing returns set in.

### 5.1. Throughput Curve

A qualitative illustration:

~~~text
Throughput
  ^
  |                         ________
  |                    ____/
  |                ___/
  |            ___/
  |        ___/
  |    ___/
  |___/________________________________> Worker count
       good gain   saturation  contention
~~~

In the initial region, adding workers utilizes idle CPU and I/O. In the saturation region, workers wait on the same database, locks, or browser slots. In the overload region, throughput can drop due to retries, timeouts, and context switching.

### 5.2. Signals That You Have Passed the Threshold

- CPU stays pinned high while test duration increases.
- RAM nears limits, triggering GC pressure or OOM process kills.
- Database pool shows connection waits, lock waits, or deadlocks.
- API `429`/`503` responses increase.
- Browser launch/session timeouts occur.
- Queue backlog grows faster than consumers drain it.
- Test flakiness rises with worker count.
- Total suite duration stops decreasing even as workers increase.

Do not look at average CPU alone. Inspect peaks, p95/p99, and wait times for every dependency.

### 5.3. Comparing Multiple Worker Levels

Benchmark across several levels such as 1, 2, 4, and 6 workers. Keep commit, data, runner size, and test selection identical. Compare:

- Wall-clock duration.
- Test throughput.
- p50/p95 test duration.
- Failure and retry rates.
- Peak CPU/RAM.
- DB connection waits and locks.
- Browser session waits.
- Queue lag and API rate limits.
- Artifact size and upload duration.

Pick a point with strong duration savings and acceptable stability—not necessarily the highest worker count.

## 6. Choosing Parallelism Levels by Test Type

Start with a baseline matrix per suite, then tune using real metrics.

| Group | Suggested starting point | Preferred level | Prerequisite before scaling up |
|---|---:|---|---|
| Pure unit tests | 4–8 workers on an 8-vCPU runner | Method/class or process | No global mutable state |
| Component tests | 2–4 | Class/process | Independent fixtures and mock servers |
| DB integration | 2–4 | Process or class | Data namespaces, pools, and locks controlled |
| API integration | 2–6 | Process/shard | Rate limits and downstream capacity confirmed |
| Browser UI | 1–3 sessions on a medium runner | Browser worker | Sufficient RAM, CPU, and Grid slots |
| Async/message | 1–4 | Workers by namespace/queue | Correlation IDs and consumer isolation |
| Global/serial tests | 1 | Sequential | Locks or isolated environments not yet feasible |

These numbers are illustrative starting points, not universal defaults. An 8-vCPU runner can run more unit tests but perhaps only one browser test if each browser is heavy or slots are scarce.

### 6.1. Unit Tests: Optimizing Throughput

When unit tests are independent and touch no external resources, parallelism can be fairly high. However, if tests mutate system properties or static state:

- Use per-test fixtures.
- Restore global state in teardown.
- Avoid order dependencies.
- Never use fixed filenames.
- Inject clocks/configuration instead of mutating global defaults.

### 6.2. Database Integration: Prioritize Isolation Before Workers

Before adding workers:

- Use unique keys per test/run.
- Create separate schemas/databases per worker if feasible.
- Avoid truncating whole tables mid-suite.
- Limit long-running transactions.
- Never run migrations concurrently against the same schema.
- Inspect connection pools and lock wait times.

If multiple tests require the same account or row, provision separate accounts or serialize that specific group of operations.

### 6.3. API Integration: Bound by the Target System

API tests can run with many workers when requests are independent. However, third-party sandboxes often enforce rate limits lower than runner capacity. Do the following:

- Check quotas and retry policies.
- Separate tenants or resource IDs.
- Use mock servers for tests not requiring live integration.
- Prevent all workers from retrying simultaneously after `429`.
- Use jittered backoff where appropriate.
- Monitor rate-limit responses.

### 6.4. Browser UI: Bound by Sessions

Each worker should own a dedicated browser context/session. Never share a single WebDriver instance across threads. With Playwright, each worker/test needs an independent context via fixtures. With Selenium Grid, worker counts should not exceed available slots unless queue waits are intentionally accepted.

If video/trace recording is enabled for all tests, factor in additional CPU, RAM, disk, and upload bandwidth.

### 6.5. Async Tests: Separate Namespaces and Correlation

Each test should have its own:

- Job ID or operation ID.
- Correlation ID.
- Message key.
- Test data.
- Filtered consumer/test subscription.
- Owner-based cleanup.

Never read from a shared queue by blindly taking the first message. Never purge an entire queue when one test ends if other tests are still using it.

## 7. Calculating Total Worker Budget for CI

Worker count inside one process is not the pipeline's total worker count. Account for every orchestration layer.

### 7.1. Nested Worker Formula

A simple upper-bound estimate:

\[
W_{total} = W_{CI} \times W_{process} \times W_{thread}
\]

If each worker also launches a browser session, active browser sessions can approach the number of concurrently running UI tests. For tests fanning out multiple requests, request load is higher still.

This formula estimates an upper bound. Actual concurrency may be lower due to test schedulers, worker pools, and resource limits.

### 7.2. Worker Budget Example

A pipeline has:

- 2 CI shards.
- Each shard runs 2 JVM forks.
- Each JVM enables 3 test threads.

The upper bound is 12 concurrent tests. If each test opens a browser session, up to 12 browser slots are needed. If the Grid has only 6 slots, some tests wait and wall-clock time can increase.

Options include:

- Reducing thread count per JVM.
- Reducing fork count.
- Reducing shard count.
- Splitting browser tests into a dedicated pipeline with a smaller worker budget.
- Scaling up the runner/Grid pool if the cost is acceptable.

### 7.3. Avoid Multiplying Parallelism Unintentionally

Prefer a single primary control layer per suite whenever possible. For example:

- Unit suite: JUnit method parallelism, single JVM fork.
- DB integration: a few JVM forks, test methods running sequentially within each fork.
- Browser suite: Playwright worker count or Selenium Grid slots.
- Multi-module build: cap module parallelism if modules already spawn multiple test workers.

Multi-layer configurations are not inherently wrong, provided you calculate the total budget and verify with metrics.

## 8. Configuring Parallelism with Maven Surefire and Failsafe

Maven Surefire runs unit tests; Maven Failsafe is typically used for integration tests. Fork and parallel execution settings must match the test provider and framework.

### 8.1. Controlling JVM Forks

Surefire example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
  </configuration>
</plugin>
~~~

- `forkCount`: number of JVM forks running tests concurrently.
- `reuseForks`: whether forks are reused across multiple test classes.

Core-based expressions are possible, but remember that cores allocated to a CI container may differ from a local machine. Do not rely on host CPU expressions when runners are CPU-quota constrained.

### 8.2. Distinguishing Forks from Parallel Test Execution

`forkCount` controls the number of JVM processes. JUnit or TestNG parallel settings control how the framework executes tests inside each process.

Setting 2 forks with 4 threads per fork can run roughly 8 tests concurrently. Account for both.

### 8.3. JUnit 5 Parallel Execution

JUnit Jupiter parallel execution can be enabled via `junit-platform.properties` in test resources:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
junit.jupiter.execution.parallel.config.fixed.max-pool-size=4
~~~

These properties configure the JUnit Jupiter scheduler. If tests are not thread-safe, set default modes to `same_thread` or enable concurrency only for groups confirmed to be independent.

Use `@Execution(ExecutionMode.SAME_THREAD)` on classes/methods requiring sequential runs and `@ResourceLock` to protect shared resources within JUnit Jupiter. Verify your JUnit version and supported lock scopes.

### 8.4. TestNG Parallelism

TestNG controls parallelism by suite, test, class, method, or instance via suite configuration. Choose the narrowest level compatible with your fixtures.

When using parallel data providers, every invocation must receive independent data. Never share mutable objects across concurrent invocations.

### 8.5. Failsafe Integration Tests

Failsafe configures forks similarly to Surefire:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
  </configuration>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Do not apply the same worker count to integration suites if databases or external environments lack capacity. Use dedicated CI profiles for separate configurations.

### 8.6. Maven Reactor Parallelism

Maven supports building modules in parallel with `-T`, for example:

~~~bash
./mvnw -T 2C verify
~~~

`-T` controls module-level reactor parallelism. If each module also spawns multiple forks, total workers multiply. Never blindly combine `-T 2C` with `forkCount=1C` and high JUnit parallelism without calculating the worker budget.

## 9. Configuring Parallelism with Gradle

Gradle has multiple worker layers: parallel project execution, worker leases, and test process forks.

### 9.1. `maxParallelForks`

In the build script:

~~~kotlin
tasks.withType<Test>().configureEach {
    maxParallelForks = 2
}
~~~

`maxParallelForks` caps concurrent test processes for a `Test` task. Each process runs its own JVM. Appropriate values depend on RAM, CPU, test data, and external resources.

### 9.2. `forkEvery`

`forkEvery` sets the maximum number of test classes run in one test process before Gradle spawns a new process. The default `0` means unlimited classes per fork.

Use `forkEvery` to limit the impact of state leaked between classes or known memory leaks, though frequent process restarts increase runtime and resource overhead. It is no substitute for fixing tests with shared state.

### 9.3. JUnit Platform Parallel Execution in Gradle

When Gradle uses JUnit Platform, parallel execution can be enabled via `junit-platform.properties` just as in Maven. Gradle's `maxParallelForks` and JUnit's thread parallelism are two distinct layers.

Example:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

If each fork permits 4 JUnit threads, a single `Test` task can run up to roughly 8 tests concurrently. Set a combined cap suited to the runner.

### 9.4. Gradle Worker Budgets and Project Parallelism

Gradle supports `--max-workers` to cap worker leases across the build and `--parallel` to enable parallel project execution when appropriate.

Example:

~~~bash
./gradlew --max-workers=4 --parallel test
~~~

`--max-workers` is a build-level limit and should not be conflated with test thread count. Test tasks still have `maxParallelForks`, and test frameworks have their own schedulers. Observe actual execution rather than assuming one flag controls every layer.

### 9.5. Separating Configuration by Task

Apply different worker counts for unit and integration tests:

~~~kotlin
tasks.named<Test>("test") {
    maxParallelForks = 4
}

tasks.named<Test>("integrationTest") {
    maxParallelForks = 2
}
~~~

The `integrationTest` task must already exist in the build. If the project uses a different custom task name, substitute the declared task name.

## 10. Configuring Browser Automation

### 10.1. Playwright Workers

Playwright Test uses worker processes to run tests. Example configuration:

~~~typescript
import { defineConfig } from "@playwright/test";

export default defineConfig({
  workers: process.env.CI ? 2 : undefined,
  fullyParallel: true,
  use: {
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure"
  }
});
~~~

`workers` caps worker count. `fullyParallel` distributes tests at a finer granularity per runner configuration. Worker counts must match runner CPU/RAM and browser capacity.

Do not default to many workers in CI just because a local machine has many cores. CI containers often have tighter quotas.

### 10.2. Playwright Isolation

Playwright Test typically creates a separate browser context per test via fixtures, isolating cookies and sessions. However, tests can still share backend data, accounts, queues, and external services.

Every test needs its own resource IDs and data namespace. Independent browser contexts do not mean isolated server data.

### 10.3. Selenium Grid Session Capacity

With Selenium Grid, concurrent tests are bounded by node slots/capacity. Monitor:

- Total and available slots.
- Browser/version/platform capabilities.
- Session queue times.
- Node CPU/RAM.
- Session startup times.
- Session timeouts and orphaned sessions.

Each test worker should own its own WebDriver instance. Never share a single driver across threads, as WebDriver is not designed for concurrent control of one session from multiple threads.

### 10.4. Video and Tracing Alter Resource Profiles

Recording video, screenshots, and traces increases CPU, disk I/O, and upload time. When benchmarking worker counts, keep recording policies identical across trials. If a policy changes, document it because it changes the workload.

## 11. Isolating Test Data in Parallel Runs

Data isolation is the foundational requirement for running tests concurrently without interference.

### 11.1. Unique Identifiers per Run and Test

Use namespaced IDs:

~~~text
run-1842-shard-02-test-create-order-01
~~~

Construct IDs from run ID, shard ID, test ID, and a random suffix. Never reuse a single fixed email, username, or order number across the entire suite.

### 11.2. Dedicated Schemas or Databases

Options:

- Separate database/container per CI job.
- Separate schema per shard.
- Separate tenant per worker.
- Separate test data prefix.
- Transaction rollback where appropriate for in-process tests.

Choose according to infrastructure capabilities. Separate schemas reduce collisions while adding migration and connection overhead. Separate databases per worker can consume substantial resources.

### 11.3. Never Perform Global Data Cleanup

Avoid full-table truncates or deletes in teardown while multiple tests are running. Test A can wipe out Test B's data.

Cleanup must delete only resources created by that test, keyed by owner ID or namespace. If cleanup fails, log the orphaned resource and run a TTL-based janitor job.

### 11.4. Repeatable Data Seeding

Fixture setup must be idempotent with clear ownership. If multiple workers seed the same key, duplicate key errors or races can occur. You can:

- Create fixtures under separate namespaces.
- Use upserts only when semantics are well defined.
- Seed once at the shard level and share read-only data.
- Use a migration/setup lock when a global operation is genuinely required.

Never share a mutable fixture if tests can update it.

### 11.5. Transactions Do Not Automatically Isolate All Side Effects

Test transaction rollbacks may not undo separate transactions, committed HTTP calls, published messages, or work executed on another thread. In parallel tests, verify side effects by resource ID and perform explicit cleanup. Never rely on a transaction annotation to assume all test data disappears.

## 12. Isolating Resources Outside the Database

### 12.1. Files and Directories

Never have all tests write to the same path like `result.json` or `download.csv`. Create directories by run/test/attempt. Use temporary directories and delete only directories owned by the test.

### 12.2. Ports and Local Servers

Tests starting local HTTP servers must not hardcode the same port. Use OS-assigned ports or dynamic port mechanisms. After the test, shut down the server and verify the process has exited.

If an old process keeps holding a port, later tests can connect to the wrong server or fail to bind.

### 12.3. Accounts and Sessions

If tests share an account, one test changing a password/role or logging out can break other tests. Provision per-worker accounts or use locked fixture resets.

Separate browser sessions isolate cookies and local storage; they do not isolate server-side account state.

### 12.4. Queues and Message Brokers

Use separate routing keys, topics, subscriptions, or correlation IDs. Each test should consume only its own messages. Never purge a shared queue in teardown.

If a consumer group is shared, tests can steal each other's messages unintentionally. Create groups per run/test or use a test harness supporting message filtering.

### 12.5. Caches and Singletons

Caches can retain colliding keys across tests. Use namespaces/prefixes or separate cache instances. For stateful singleton services, reset state properly or instantiate per test context.

### 12.6. External APIs and Sandboxes

Sandboxes often have shared quotas, accounts, and data. Use unique idempotency keys, separate test accounts, mock servers where live integration isn't required, and cap concurrency within quotas.

Never let all workers retry simultaneously on `429`; use backoff and worker limits.

## 13. Tests That Must Run Sequentially

Not every test should run in parallel. Sequential execution may be necessary when tests depend on global state or unpartitionable resources.

### 13.1. Signals That Serial Execution Is Needed

- Tests mutating system properties or default locale/timezone.
- Tests sharing an account with mutable state.
- Tests migrating or resetting a shared database schema.
- Tests controlling a singleton server or fixed port.
- Tests depending on execution order or state created by a prior test.
- Tests interacting with hardware or a single-session sandbox.
- Tests performing destructive operations on a shared environment.

### 13.2. Serial Execution Must Not Hide Isolation Bugs

If a test only passes when run alone, locate the shared state and fix it if possible. Mark a test serial only when there is a clear technical reason and isolation is not yet practical.

Record:

- Test/class/group name.
- Conflicting resource.
- Reason serial execution is needed.
- Owner/team.
- Criteria for removing the serial constraint.
- Review date.

### 13.3. Scoped Resource Locks

Use framework resource locks or distributed locks for shared resources. Locks must:

- Have a key describing the resource.
- Have appropriate timeouts and leases.
- Release when the test finishes.
- Not be held longer than necessary.
- Log when waiting on acquisition.

Overly broad locks serialize almost the entire suite. Overly narrow locks fail to protect the resource.

## 14. Sharding and Duration Balancing

### 14.1. Equal Test Counts Do Not Equal Balanced Durations

A shard with 100 unit tests taking 100 ms each finishes far faster than a shard with 10 UI tests taking 2 minutes each. Splitting shards by test count creates skewed durations.

Prefer historical durations or grouping tests by cost.

### 14.2. Sharding Strategies

- **Round-robin:** alternates tests across shards; simple, but unbalanced when durations differ.
- **Duration-based:** uses historical timing to balance workloads evenly.
- **By suite/tag:** separates unit, integration, UI, or smoke tests.
- **By module/package:** easy ownership, though durations may skew.
- **Dynamic scheduling:** workers pull the next test from a queue until exhausted.

### 14.3. Ensuring Shard Independence

Each shard must have:

- Non-overlapping test selection unless intentional.
- Its own data namespace.
- Its own artifact path.
- Its own correlation ID and run metadata.
- Cleanup scoped strictly to shard-owned resources.
- Results aggregated by run ID.

If a test is retried in a different shard, preserve the attempt and source run for traceability.

## 15. Detecting Parallelism-Induced Flaky Tests

### 15.1. Comparing Serial and Parallel Runs

If a test passes serially but fails in parallel, suspect:

- Shared data.
- Race conditions.
- Resource contention.
- Test order dependencies.
- Timeouts from an overloaded runner.
- Shared accounts, caches, or queues.
- Global state or static fields.

Serial re-runs help triage but do not prove the root cause on their own. Compare traces/logs and resource state.

### 15.2. Distinguishing Product Bugs from Test Environment Issues

A failure appearing only at high concurrency could be:

- A real race condition in the product.
- Database locks or deadlocks under valid load.
- Shared test fixtures.
- Runner resource starvation.
- External sandbox rate limits.
- Timeouts set too aggressively for CI environments.

Inspect stack traces, request timings, DB waits, worker metrics, and test data before labeling a failure flaky.

### 15.3. Never Mask Failures with Retries

Retries help collect extra evidence, not produce fake passes. Store results of every attempt, the initial failure, and worker count conditions.

If a test passes only after retry, log it as a flaky candidate and track it. Never erase failure history or treat a final pass as proof of stability.

## 16. Measuring and Tuning Worker Counts

### 16.1. Establishing a Serial Baseline

Run the suite at 1 worker to establish a baseline:

- Per-test duration.
- Total wall-clock time.
- CPU/RAM usage.
- DB connections and locks.
- Browser startup/session times.
- Queue latency.
- Failure rate.

The baseline separates inherent overhead from parallelism effects.

### 16.2. Scaling Workers Incrementally

A practical workflow:

1. Run at 1 worker.
2. Increase to 2 workers.
3. Compare duration and failures.
4. Increase to 4 if throughput improves and headroom remains.
5. Continue in small increments.
6. Stop when throughput plateaus or failure/resource pressure climbs.
7. Pick a level below saturation with safety reserve.

Do not change worker count, runner size, test selection, and recording policy simultaneously if you want to isolate causes.

### 16.3. Metrics to Monitor

| Metric | Meaning | Warning signal |
|---|---|---|
| Wall-clock duration | Total suite time | Stops dropping when workers are added |
| Throughput | Tests completed per minute | Drops after adding workers |
| p50/p95 duration | Test duration distribution | p95 spikes sharply |
| Failure and retry rate | Stability | Failures appear only in parallel |
| Peak CPU/RAM | Peak resource usage | OOM or GC pressure |
| DB pool wait | Connection acquisition wait | Pool exhaustion |
| Lock wait/deadlock | Database contention | Rises with worker count |
| Browser session queue | Waiting for slots | Workers sit idle waiting on Grid |
| API `429`/`5xx` | Load exceeds quota or capacity | Rises with concurrency |
| Queue lag | Message processing delay | Rises with worker count |
| Artifact upload time | Cost of persisting evidence | Pipeline stalls at the end |

### 16.4. Selecting the Optimum by Goal

You can optimize for:

- Maximum allowed pipeline duration.
- Runner cost.
- Failure/flaky rate.
- Dependency stability.
- Defect triage time.
- Feedback SLA.

No single worker count fits every branch and suite. Smoke tests may prioritize latency; nightly regressions may prioritize throughput and coverage.

## 17. Configuration Examples by Test Type

A repository can split tasks or profiles to apply distinct parallelism levels.

### 17.1. Maven: Fast Unit Tests, Moderate Integration Tests

~~~xml
<profiles>
  <profile>
    <id>unit-ci</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <configuration>
            <forkCount>2</forkCount>
            <reuseForks>true</reuseForks>
          </configuration>
        </plugin>
      </plugins>
    </build>
  </profile>

  <profile>
    <id>integration-ci</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-failsafe-plugin</artifactId>
          <configuration>
            <forkCount>1</forkCount>
            <reuseForks>true</reuseForks>
          </configuration>
        </plugin>
      </plugins>
    </build>
  </profile>
</profiles>
~~~

This illustrates profile structure. Merge with existing repository plugin executions to avoid duplicate declarations or unintended overrides.

### 17.2. Gradle: Separate Workers for Unit and Integration Tests

~~~kotlin
tasks.named<Test>("test") {
    maxParallelForks = 4
}

tasks.named<Test>("integrationTest") {
    maxParallelForks = 2
}
~~~

The `integrationTest` task must be declared beforehand. If integration tests share a database or service quota, start low and scale after measuring.

### 17.3. Playwright: Limiting Browser Workers in CI

~~~typescript
export default defineConfig({
  workers: process.env.CI ? 2 : undefined,
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0
});
~~~

Retries gather data on unstable tests rather than replacing isolation. Preserve first-attempt reports and monitor flaky rates.

### 17.4. JUnit: Marking Protected Resources

JUnit Jupiter can lock global resources:

~~~java
@ResourceLock(value = "system-properties")
class LocaleSensitiveTest {
    @Test
    void formatsDateUsingConfiguredLocale() {
        // Test operates on global locale.
    }
}
~~~

Resource locks apply only within that JUnit scheduler's scope. They are not distributed locks across multiple JVMs, CI shards, or runners. When resources are shared across processes, use infrastructure-level coordination or separate namespaces.

## 18. Workflow for Choosing Parallelism Levels

Apply this workflow to each test suite:

1. **Classify tests:** unit, component, DB, API, UI, async, and serial.
2. **Inventory resources:** CPU, RAM, DB pools, browser slots, queues, API quotas, ports, and files.
3. **Define isolation:** data, accounts, schemas, queues, caches, and filesystems.
4. **Select control layers:** method, class, process, module, shard, or browser worker.
5. **Calculate worker budget:** account for every nested layer.
6. **Run baseline:** measure the suite at 1 worker.
7. **Scale in steps:** 2, 4, 6... within capacity.
8. **Monitor contention:** CPU/RAM, DB waits, queue lag, session waits, and API limits.
9. **Verify stability:** compare failures and retries at each worker count.
10. **Mark serial tests with rationale:** record owners and review criteria.
11. **Lock in configuration:** persist config, runner size, and worker count.
12. **Review periodically:** re-measure when suite size, data, or infrastructure changes.

## 19. Evidence and Reproducibility for Parallel Configurations

When a test fails only in parallel environments, capture enough context to reproduce the exact concurrency.

### 19.1. Metadata to Persist

| Category | Information |
|---|---|
| Run | Run ID, shard ID, attempt, timestamp |
| Source | Commit, branch, build |
| Runner | CPU quota, RAM limit, OS, container size |
| Scheduler | Worker counts in CI, build tool, framework |
| Test | Test ID, class, tags, test type |
| Resource | DB pool, browser slots, API quota, queues |
| Isolation | Namespace, schema, tenant, account reference |
| Timing | Start/end, queue wait, duration |
| Result | Status, retries, failure category |
| Evidence | Logs, screenshots, traces, DB waits, artifact references |

### 19.2. Manifest Example

~~~yaml
run_id: PARALLEL-CI-1842
shard_id: shard-02
commit: 7f3a2c1
suite: database-integration
runner:
  cpu_quota: 8
  memory_limit_gb: 16
parallelism:
  ci_shards: 2
  maven_forks: 2
  junit_threads: 1
  effective_test_workers: 4
resources:
  database_pool_per_worker: 4
  data_namespace: run-1842-shard-02
  external_api_mode: sandbox
result:
  status: FAILED
  test_id: OrderRepositoryTest.concurrentUpdate
  attempt: 1
  failure_category: lock-timeout
evidence:
  test_report: surefire-report.xml
  log_ref: parallel-run-1842-shard-02
  db_wait_ref: db-metrics-1842
~~~

This is an illustrative structure. Actual worker count should be derived from configured schedulers and tests genuinely running concurrently—not merely copied from config values.

### 19.3. Recording Effective Concurrency

Configured values can differ from actual active workers because:

- Test selection contains fewer tests than workers.
- Workers wait on browser slots or database connections.
- Build tools limit worker leases.
- Some tests are serialized by locks.
- CI shards have uneven durations.

Record both configured concurrency and observed peak concurrency when measurable.

## 20. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Scaling workers by CPU count alone | DB, RAM, or APIs overload | Calculate limits across all resources |
| Enabling parallel layers without summing them | Oversubscription | Sum nested workers |
| Running tests with the same IDs | Duplicate keys and cleanup races | Namespace by run/test |
| Sharing a WebDriver instance | Cross-test interference | Dedicated session per worker |
| Truncating whole tables in cleanup | Deletes other tests' data | Clean up by owner/namespace |
| Sharding by test count | One shard runs far longer | Use duration history |
| Masking races with retries | Hides failure signals | Store all attempts and investigate isolation |
| Marking every failing test serial | Slows suite and masks root causes | Mark serial only with explicit justification |
| Sharing queues without filtering | Consuming wrong messages | Dedicated correlation IDs and subscriptions |
| Sharing mutable accounts | Colliding sessions or state | Dedicated accounts or locks |
| Ignoring video/trace overhead | Skewed worker benchmarks | Keep recording policies consistent |
| Ignoring p95 and resource waits | Averages hide tail latency | Track distributions and wait metrics |

## 21. Parallel Configuration Review Checklist

### Resources and worker budget

- [ ] Recorded actual runner CPU quota and RAM limit.
- [ ] Calculated browser slot and database connection budgets.
- [ ] Accounted for API quotas, queue capacity, and external dependencies.
- [ ] Summed workers across all CI/build tool/framework layers.
- [ ] Reserved headroom for OS, build daemons, browsers, and artifact uploads.
- [ ] Benchmarked worker counts across incremental levels.

### Isolation

- [ ] Test data uses unique IDs/namespaces.
- [ ] Cleanup removes only test-owned data.
- [ ] Database schemas/tenants or fixtures do not collide.
- [ ] File paths and ports are not shared unintentionally.
- [ ] Browser sessions are dedicated per worker.
- [ ] Queues/messages are filtered by correlation or test ID.
- [ ] Accounts, caches, and global state are isolated or locked.

### Stability and observability

- [ ] Serial baseline available for comparison.
- [ ] Wall-clock, throughput, and p95 tracked.
- [ ] Peak CPU/RAM, DB waits, and API rate limits tracked.
- [ ] Failures and retries recorded per attempt.
- [ ] Serial tests have documented reasons, owners, and review dates.
- [ ] Configured and observed concurrency stored in manifests.
- [ ] Artifacts and logs linkable to shard/test/run.

## 22. Operational Metrics for Parallel Test Quality

| Metric | Meaning | How to use |
|---|---|---|
| Suite wall-clock time | Total time to complete the suite | Evaluate feedback speed |
| Test throughput | Tests completed per minute | Gauge gains from adding workers |
| Parallel efficiency | Actual throughput vs. ideal worker scaling | Spot diminishing returns |
| p95 test duration | Duration of slower test percentiles | Detect contention and tail latency |
| Flaky rate by worker count | Flakiness per parallelism level | Identify instability thresholds |
| Peak CPU/RAM | Maximum resource consumption | Detect oversubscription |
| DB pool/lock wait | Database wait overhead | Tune DB integration workers |
| Browser slot wait | Time waiting for browser sessions | Tune UI workers or Grid capacity |
| API throttle rate | Rate-limited request ratio | Cap API concurrency |
| Queue lag | Message processing delay | Tune workers/consumers |
| Cleanup residue | Leftover test data | Improve namespaces and cleanup |
| Serial test share | Portion of suite forced sequential | Find opportunities for safe isolation |

Never measure success solely by faster suite completion. If throughput rises alongside flaky rates, retries, cleanup residue, or triage overhead, that parallelism level may not be operationally effective.

## 23. Operating Principles to Remember

- Select parallelism by test type and actual resource bottlenecks.
- Distinguish method/thread, process, module, shard, and browser workers.
- Sum workers across every nested layer.
- Reserve capacity for the runner, browsers, logging, and artifact uploads.
- Isolate data and side effects before scaling workers.
- Bound DB/API/queue/browser load to target system capacity.
- Mark tests serial only with documented reasons and review plans.
- Scale workers incrementally while measuring throughput, p95, and failure rates.
- Preserve per-attempt artifacts and outcomes separately.
- Record configured and observed concurrency to reproduce failures.
- Never mask races and contention with retries or inflated timeouts.

A good parallelism level finishes suites faster while preserving test independence, reproducibility, and result trustworthiness. When teams classify tests, budget workers across the entire pipeline, isolate resources, and tune using metrics, parallel execution accelerates feedback without turning contention into a new source of flaky tests.
