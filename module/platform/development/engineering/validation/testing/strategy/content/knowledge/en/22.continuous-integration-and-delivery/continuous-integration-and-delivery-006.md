# Running Tests in Parallel or Splitting Suites Within a Resource Budget

## Learning Objectives

After this lesson, learners can:

- Explain the differences among parallel execution, test sharding, and distributed execution in CI/CD.
- Identify CPU, memory, I/O, network, database, runner, and dependent-service limits for a pipeline.
- Estimate an appropriate concurrency level based on available resources and the consumption profile of each test group.
- Choose a suite-splitting strategy based on execution time, test type, risk, dependencies, and setup cost.
- Design tests that can run independently, isolate data, and avoid resource contention under concurrent execution.
- Manage global limits, quotas, rate limits, and shared services across multiple jobs.
- Monitor completion time, throughput, resource utilization, queueing, and flaky rate to tune schedules.
- Handle timeouts, lost workers, unbalanced shards, and incomplete results.
- Establish fast-run, full-run, and resource-allocation policies suited to each CI/CD stage.

## 1. Why Run Tests in Parallel or Split Test Suites?

Within the scope of **VALIDATION_TESTING_STRATEGY**, CI/CD must deliver feedback fast enough for the team to detect defects and decide whether a change can be merged or released. As a test suite grows, sequential runtime can climb until it slows down pull requests, stretches release lead times, and tempts teams to skip checks.

Running tests in parallel or splitting a suite into shards uses multiple resources concurrently to shorten completion time. However, adding workers does not automatically make a pipeline faster. If multiple workers contend for CPU, memory, disk, database, or a low-quota service, total duration can increase, tests turn flaky, and results become unreliable.

The goal is to optimize feedback time within a defined resource budget while ensuring every test runs under valid conditions with traceable results. Teams must balance:

- **Feedback time:** time from pipeline start until required results arrive.
- **Throughput:** number of tests or test groups completed per unit of time.
- **Resources:** CPU, memory, I/O, network, runners, databases, and dependent services.
- **Reliability:** accuracy rate, stability, and reproducibility of results.
- **Cost:** machine time, runners, cloud services, licenses, and operational effort.
- **Priority:** which tests must run early to give feedback on critical risks.

A well-designed pipeline does not necessarily run all tests concurrently. It allocates concurrency according to load profile, resource caps, and the value of each test group.

## 2. Distinguishing Parallel Execution, Sharding, and Distribution

These three concepts are often used together, yet carry distinct meanings.

- **Parallel execution:** multiple tests or test groups execute concurrently within the same time window, either on a single machine or across multiple machines.
- **Test sharding:** partitioning a test suite into relatively independent slices so separate workers handle each slice. Each shard is responsible for a defined subset of tests.
- **Distributed execution:** orchestrating work across multiple runners or nodes, typically requiring work distribution, result aggregation, and shared resource management.

For example, a suite of 600 tests may be split into 6 shards of roughly 100 tests each. Six workers can execute simultaneously on six runners. Inside each worker, the framework may also run multiple tests in parallel. That introduces two levels of concurrency: across shards and inside each shard.

### 2.1. At What Level Is Parallelism Applied?

| Level | Unit Executed Concurrently | Example | Risks to Watch |
|---|---|---|---|
| Test case | Multiple tests in the same process or JVM | Framework executes multiple methods concurrently | Shared data, static state, and shared fixtures. |
| Class/suite | Multiple classes or test groups | Each class runs on a separate worker | Setup/teardown, ports, and shared resources. |
| Shard | A slice of the suite per worker | Shard 1 through shard 8 | Uneven time distribution and missing/duplicate tests. |
| Job | Multiple CI jobs within one pipeline | Unit, contract, and integration run concurrently | Contention over runners, databases, and dependent services. |
| Pipeline | Multiple pipelines across branches or pull requests | Multiple builds running simultaneously | Exhausted global quotas and shared resources. |

Enabling parallelism across multiple layers multiplies total concurrency. With 8 shards each running 4 tests concurrently, up to 32 tests are active simultaneously—excluding other jobs. Calculate actual total concurrency rather than looking at a single worker setting in isolation.

## 3. Determining the Resource Budget

A resource budget is the usable capacity cap for a pipeline, job, or test group within a given timeframe. Budgets must account for both runner resources and the limits of external systems that tests call.

### 3.1. CPU

CPU is usually the most visible resource under parallel execution. Compilation, algorithms, serialization, browser automation, and image processing can consume heavy CPU.

Determine:

- Actual cores or vCPUs allocated to the runner.
- Container CPU quotas and throttling behavior.
- Average and peak CPU usage per test group.
- CPU reserved for the OS, CI agent, logging, and sidecar processes.
- Background load generated by other jobs or pipelines.

Do not set worker count equal to core count and assume every test runs efficiently. I/O-bound tests can run concurrently above the core count; CPU-bound tests rarely benefit once concurrency significantly exceeds available cores.

### 3.2. Memory

Each worker can spawn its own processes, JVMs, browsers, containers, or datasets. Total memory grows rapidly as worker count multiplies.

Memory budgets must account for:

- Baseline memory of the runner and CI agent.
- Heap or memory limits per process.
- Browsers, drivers, containers, and auxiliary services.
- Fixture data, caches, and artifacts held during execution.
- Peak memory when multiple tests initialize simultaneously.
- Headroom to avoid swapping, OOMs, or container kills.

If one worker averages 1.2 GB and peaks at 1.8 GB, 6 workers can require over 10 GB for workers alone, excluding the OS and supporting services. Plan from observed peaks plus headroom rather than averages alone.

### 3.3. I/O and Storage

Tests may concurrently read/write fixtures, spin up databases, save screenshots, upload artifacts, or write large logs. Saturated I/O forces workers to wait on each other and lengthens execution.

Check:

- Disk IOPS and throughput.
- Read/write latency and volume limits.
- Temporary disk capacity and log/artifact growth rate.
- Contention over shared files, directories, or sockets.
- Impact of launching multiple containers or database instances.

### 3.4. Network and Dependent Services

A runner may have spare CPU while the system stalls on networking, APIs, or external services. For instance, many tests hitting a payment sandbox simultaneously may hit rate limits; many workers pulling images or packages concurrently can saturate network links.

Identify:

- Runner bandwidth and connection limits.
- Rate limits per IP, token, account, tenant, or endpoint.
- Concurrent connection caps on databases, caches, and brokers.
- Cloud service and sandbox quotas.
- Dependency response times and stability.
- Retry and backoff policies when throttled.

### 3.5. Shared Business Resources

Beyond infrastructure, tests can contend for logical resources:

- A shared account or tenant.
- A unique phone number, email, or identifier.
- A single record updated by multiple tests.
- A queue or topic receiving events from multiple tests.
- A hardcoded port or shared temp directory.
- A global feature flag or configuration setting.
- A sandbox with capped transactions or accounts.

These resources must be partitioned, exclusively leased, or coordinated with locks. Otherwise, tests will fail randomly even though each passes in isolation.

## 4. Estimating the Right Concurrency Level

There is no single right worker count for every suite. Estimate from resource bounds and verify with measurements.

### 4.1. Estimating by CPU

For predominantly CPU-bound suites, start with workers not exceeding available cores, then measure utilization and completion time. If tests are largely I/O-bound, concurrency can go higher while verifying network, database, and dependency limits.

### 4.2. Estimating by Memory

If:

- $M_{total}$ is total memory available to the job,
- $M_{base}$ is baseline memory that must be reserved,
- $M_{worker,p95}$ is the p95 memory usage of a single worker,

then an initial cap can be estimated as:

\[
N_{memory} = \left\lfloor \frac{M_{total} - M_{base}}{M_{worker,p95}} \right\rfloor
\]

This is a planning estimate, not a safety guarantee. If peak memory is much higher than p95 or multiple workers peak simultaneously, reserve more headroom and monitor for OOMs.

### 4.3. Estimating by Dependencies

Suppose a database allows 40 connections for the pipeline and each worker holds up to 5 connections; database-bound workers should stay around 8 or fewer without pooling or other limits. In practice, subtract background, migration, monitoring, and other jobs' connections. An API rate-limited at 100 requests/second can likewise cap workers even when runners have idle CPU.

### 4.4. Choosing the Tightest Constraint

Initial concurrency can be bounded by the tightest limit across CPU, memory, I/O, network, and dependencies:

\[
N_{safe} \leq \min(N_{CPU}, N_{memory}, N_{IO}, N_{network}, N_{dependency})
\]

This model simplifies reality because tests have varying footprints and resources may be shared. It helps establish an initial cap, after which you measure, tune, and validate under real load.

### 4.5. Measure Instead of Guessing

Experiment across increasing concurrency levels, such as 1, 2, 4, and 6 workers. At each level, record:

- Full-suite completion time.
- Test completion throughput.
- CPU, memory, I/O, and network usage.
- Latency and error rates of databases or dependent APIs.
- Flaky, timeout, and retry rates.
- Runner cost or compute time.

If jumping from 4 to 6 workers shaves little time while sharply raising flakiness and cost, 4 workers may be the better choice. The goal is stable completion time within budget, not maximizing worker count.

## 5. Choosing a Suite-Splitting Strategy

Suite splitting should balance load across workers, minimize wait times, and preserve correctness. Splitting naively by test count creates unbalanced shards when individual test durations vary.

### 5.1. Splitting by Test Count

Divides total tests into roughly equal-sized groups.

Pros:

- Simple to understand and implement.
- Suitable when tests have fairly uniform durations.
- Easy to predict how many tests each worker handles.

Limitations:

- A few slow tests can make one shard run far longer than others.
- Heavy setup or differing dependencies can skew load.

### 5.2. Splitting by Historical Runtime

Record execution time of each test or test group from prior runs, then distribute so expected total times per shard are close.

A common approach sorts tests in descending duration and assigns each next test to the shard with the lowest current total (greedy longest-processing-time first). This typically balances better than test-count splitting when reliable timing data exists.

Example:

| Test | Historical Runtime |
|---|---:|
| E2E-01 | 180 seconds |
| E2E-02 | 150 seconds |
| E2E-03 | 90 seconds |
| E2E-04 | 80 seconds |
| E2E-05 | 60 seconds |
| E2E-06 | 40 seconds |

With 3 shards, tests can be assigned as E2E-01/E2E-06, E2E-02/E2E-05, and E2E-03/E2E-04, giving expected totals of 220, 210, and 170 seconds. Sequential slicing down the list would create a wider skew.

Historical timings must be refreshed periodically. New tests can use an initial group estimate or run in an exploratory shard before balancing.

### 5.3. Splitting by Test Type or Resource Profile

Suites can be separated into groups:

- CPU-bound unit tests.
- Database-heavy integration tests.
- Memory- and browser-heavy UI/E2E tests.
- Performance tests needing dedicated generators and environments.
- Tests tied to external sandboxes or rate limits.
- Migration tests or tests needing exclusive resources.

Each group can use tailored runner pools and concurrency limits. This helps when resource profiles differ sharply, though avoid creating too many tiny groups that complicate orchestration.

### 5.4. Splitting by Module or Business Boundary

Splitting by service, package, domain, or journey clarifies ownership and failure triage. However, module size may not correlate with runtime. Combine with historical timing to balance shards.

### 5.5. Dynamic Sharding

With dynamic sharding, each worker pulls the next test from a shared queue upon finishing its previous item. This minimizes idle time when test durations vary widely.

Pros:

- Self-balances when test durations differ.
- Faster workers absorb more work.
- Eliminates needing exact runtime predictions for static shards.

Limitations:

- Requires a coordinator and reliable locking/leasing.
- Must guarantee each test is dispatched exactly per policy.
- Hard to manage tests with ordering or cross-test dependencies.
- Requires tracking completion state to handle lost workers.

### 5.6. Splitting by Priority

Place critical tests in early-running groups for fast signal. For example, smoke tests, critical security checks, or revenue-path guards can run ahead of long, lower-risk tests.

Do not prioritize solely by speed. A high-risk slow test may still belong early if its outcome gates pipeline continuation. Suites can be tiered into priority levels: pre-merge mandatory, pre-release mandatory, and scheduled runs.

## 6. Designing Tests for Safe Parallel Execution

Parallel execution is only reliable when tests are independent or share resources under a controlled protocol.

### 6.1. Data Isolation

Give each test or worker its own namespace, tenant, schema, database, or data identifier where appropriate. Avoid multiple tests mutating the same record or sharing stateful accounts.

Common techniques:

- Generate unique IDs incorporating run ID, shard ID, and test ID.
- Provision separate databases/schemas per worker or test group.
- Use transaction rollbacks where suitable, noting transactions cannot isolate external side effects outside the database.
- Use immutable fixtures or snapshots for read-only cases.
- Clean up only data belonging to the current run.

### 6.2. OS Resource Isolation

Tests can collide on ports, files, temp directories, processes, or containers. Allocate dynamic ports, isolated directories, and namespaced resource identifiers. Never assume a fixed port is free when multiple workers share a runner.

### 6.3. Controlling Global State

Static variables, singletons, shared caches, global feature flags, and process-wide settings cause cross-test interference. Reset state, isolate into separate processes, or serialize groups that cannot be isolated.

### 6.4. Controlling Ordering and Dependencies

Tests must not assume a prior test already created data or mutated state. If a workflow demands sequence, model it explicitly as one scenario or a dedicated orchestrated group. Never split dependent steps of a single journey across workers without controlled state handoff.

### 6.5. External Side Effects

Emails, SMS, payments, webhooks, and partner API calls may not be reversible. Use controlled sandboxes, sinks, or fakes; assign unique test identifiers; avoid triggering real notifications or transactions outside authorized boundaries.

### 6.6. Never Use Retries to Mask Contention

If a test fails only in parallel runs, investigate race conditions, shared data, resource caps, or ordering. Retries can gather diagnostic evidence, yet must never turn an unstable failure into a clean Pass without recording the initial failure and root cause.

## 7. Managing Shared Resources and Quotas

Some resources are shared across multiple jobs or pipelines. Caps must be enforced at the proper scope.

### 7.1. Runner and Pool Limits

Runner pools can cap concurrent jobs based on CPU, memory, or machine class. Browser jobs may require high-memory runners; unit jobs run fine on smaller runners. Segregating pools prevents heavy tests from starving lightweight tests.

### 7.2. Global Limits for Dependencies

If a sandbox allows only 20 concurrent requests, individual pipelines cannot each permit 20 requests without a global coordinator. Enforce shared quotas, distributed semaphores, or bounded pools so aggregate traffic across all workers stays under limit.

### 7.3. Rate Limits and Backoff

When receiving rate-limit responses, tests should follow the service contract. Backoff eases pressure, though wait times must be measured and reported. If all workers retry in lockstep, they trigger thundering herds. Jitter helps spread retry attempts in appropriate systems.

### 7.4. Exclusive Accounts and Resources

If a test requires exclusive stateful accounts, use an account pool with checkout/checkin leases. Leases must expire so lost workers release resources instead of locking them permanently when jobs cancel.

### 7.5. Databases and Connection Pools

Total connections across all workers, jobs, and auxiliary services must fit within database limits. Cap integration workers, use connection pooling, split databases per shard, or serialize migrations. Avoid spinning up excessive database instances if storage or startup latency becomes the bottleneck.

## 8. Organizing Pipelines by Budget and Feedback Timing

A pipeline can group tests by required feedback timing and resource footprint.

### 8.1. Fast Per-Change Suite

Typically includes:

- Lint, static checks, and unit tests.
- Short component or contract tests.
- Smoke checks for core behaviors.
- High-risk guards needed before merge.

This tier needs predictable runtime and moderate resources so it does not slow the inner development loop.

### 8.2. Broad Integration Suite

Runs after integrated builds or under defined triggers:

- Integration tests with databases, queues, and internal services.
- Representative E2E flows.
- Cross-version compatibility checks.
- Migration and data tests.

These can be sharded in parallel, provided worker counts respect database, browser, and dependency limits.

### 8.3. Deep or Scheduled Suites

Performance, soak, stress, resilience, and security suites consume heavy resources or create side effects. They typically require dedicated pools, isolated environments, and controlled schedules. Avoid running concurrent stress tests against the same environment if results must reflect isolated component capacity.

### 8.4. Illustrative Pipeline Diagram

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Lint + Unit]
    B --> C[Contract / Component]
    C --> D[Build artifact]
    D --> E[Integration shards]
    D --> F[Security checks]
    E --> G[E2E representative shards]
    F --> H[Quality gate]
    G --> H
    H --> I[Deploy / Release]
    I --> J[Post-deploy smoke]
```

Branches can run in parallel when independent of each other's outputs. The quality gate must wait for all mandatory jobs and distinguish failed runs from incomplete runs or missing data.

## 9. Orchestrating Workers and Handling Failures

When distributing tests across workers, manage task lifecycles and results carefully.

### 9.1. Dispatching Work and Collecting Results

Each test or shard should have a stable identifier. The orchestrator should record:

- Assigned worker.
- Start timestamp and heartbeats, if supported.
- State: running, completed, failed, or cancelled.
- Results, logs, and artifacts.
- Code, config, and data versions.

If a worker disconnects, distinguish a truly terminated job from a transient heartbeat loss. Never blindly re-dispatch a test with side effects before knowing how far the previous attempt progressed.

### 9.2. Timeouts and Cancellation

Set timeouts hierarchically:

- Per-test timeout.
- Per-shard or worker timeout.
- Overall job and pipeline timeout.
- Cleanup and artifact-collection timeout.

On cancellation, terminate child processes, release leases, shut down browsers/containers, and capture available diagnostics. Overly tight timeouts cause false failures; overly loose ones leave pipelines hung. Base limits on historical timings and variance.

### 9.3. Failed Shards and Reruns

If one shard fails, rerun only that shard when safe and data allows. For non-idempotent tests or tests with side effects, clean up or verify state before rerunning. Reports must retain attempt 1 outcomes and rerun reasons.

### 9.4. Ensuring No Tests Are Dropped

When splitting suites, verify:

- Every in-scope test is assigned exactly once per policy.
- No tests are dropped due to bad filters, tags, or metadata.
- New tests enter default distribution automatically.
- Disabled tests have documented reasons and review deadlines.
- Aggregation waits for every mandatory shard to finish.

If a shard fails to report results, the pipeline must never mark the whole suite Pass merely because other shards passed.

## 10. Balancing Shards and Reducing Wait Time

Pipeline duration is usually governed by the slowest finishing shard (the straggler). Load balancing shrinks this tail wait.

### 10.1. Using Historical Runtimes

Store runtimes by test, class, or group. Use recent data matching the current version; environment or dataset shifts can invalidate stale timings.

### 10.2. Assigning Long Tests First

A simple greedy algorithm:

1. Sort tests in descending order of runtime.
2. Initialize shards with zero total duration.
3. Assign the next test to the shard with the smallest current total.
4. Update expected total duration and repeat.

This is a heuristic rather than an exact optimum guarantee, yet typically cuts skew far better than sequential splits across many suites.

### 10.3. Handling New and High-Variance Tests

New tests can be estimated by type or module. High-variance tests should be tracked by percentiles rather than averages alone. If a test relies heavily on environment or large datasets, split it into a separate group or run under tighter concurrency caps.

### 10.4. Accounting for Setup Overhead

Over-sharding inflates overhead for process boot, fixture loading, database creation, browser launch, and artifact collection. If each shard spends 90 seconds in setup, jumping from 4 to 16 shards adds substantial fixed overhead even if pure test execution stays constant.

Consider total pipeline time:

\[
T_{pipeline} \approx T_{queue} + T_{setup} + T_{execution} + T_{teardown} + T_{aggregation}
\]

In parallel pipelines, phases overlap; this expression categorizes cost drivers rather than serving as a strict sum in every case. Completion time is usually dominated by the slowest branch or shard plus final aggregation.

## 11. Measuring Parallelization Effectiveness

Do not only compare runtime before and after adding workers. Check whether faster execution came at the cost of higher spend or higher risk.

### 11.1. Timing Metrics

- Total wall-clock pipeline duration.
- Queue time before a runner picks up a job.
- Setup, execution, teardown, and aggregation durations.
- Duration of the slowest shard.
- Spread between fastest and slowest shards.
- Job p50/p90/p95 runtimes across runs.

### 11.2. Resource Metrics

- Average, p95, and peak CPU.
- Average, p95, peak memory, and OOM counts.
- Disk I/O, network traffic, and connection counts.
- Runner utilization and idle time.
- Throttling, rate-limit, and dependency timeout counts.
- Runner cost per pipeline or per build.

### 11.3. Quality Metrics

- Flaky rate in sequential vs. parallel runs.
- Test timeout and retry rates.
- Failures caused by data or resource contention.
- Counts of dropped, duplicate, or unreported tests.
- Product defect detection rate and detection stage.
- Rate of inconclusive outcomes caused by environment issues.

### 11.4. Comparing Speedup and Resource Efficiency

Speedup can be computed as:

\[
S(N) = \frac{T(1)}{T(N)}
\]

where $T(1)$ is single-worker runtime and $T(N)$ is runtime with $N$ workers. Parallel efficiency is:

\[
E(N) = \frac{S(N)}{N}
\]

For instance, if a sequential suite takes 40 minutes and 4 workers take 13 minutes, speedup is roughly 3.08 and efficiency is around 77%. This measures time alone; weigh stability, cost, and resource headroom alongside it to pick concurrency.

### 11.5. Evaluating Across Multiple Runs

One fast run may reflect warm caches or low background load. Compare multiple runs under equivalent conditions, checking percentiles and variance. When changing runners, dependencies, or data, establish a new baseline or document differences.

## 12. Responding When Parallelism Degrades Results

If duration fails to drop or flakiness climbs, isolate the bottleneck instead of adding more workers.

| Symptom | Likely Cause | Investigation Direction |
|---|---|---|
| CPU pinned high, runtime flat | CPU contention or throttling | Reduce workers, use higher-core runners, or split CPU-bound groups. |
| OOM or killed processes | Total memory exceeds budget | Cut concurrency, cap heap sizes, or provision higher-memory runners. |
| Database timeouts | Too many connections or lock contention | Cap DB workers, separate schemas/DBs, or optimize fixtures. |
| Rising rate limits | Multiple workers hitting shared dependency | Enforce global quotas, bounded pools, and backoff. |
| Tests fail only in parallel | Shared data, state, or resources | Hunt for shared state, ID collisions, ports, and ordering assumptions. |
| One shard consistently slow | Unbalanced split or giant test | Use historical runtimes, rebalance, or isolate heavy tests. |
| Runners idle yet pipeline slow | Queueing, dependencies, or sequential bottleneck | Measure wait times, setup, and the critical path. |
| Shard results missing | Lost worker or incomplete aggregation | Inspect orchestrator state and quality gate checks. |

### 12.1. Distinguishing Contention Bugs from Product Bugs

Re-running a single test alone gathers clues, yet cannot prove an issue is purely environmental. Try:

- Running the same test concurrently against itself.
- Running the test alongside its group using isolated data.
- Shuffling execution order or looping repeatedly.
- Inspecting shared IDs, ports, files, queues, and resources.
- Comparing data state before and after the test.
- Checking logs, traces, and timestamps for interactions.

If a test fails under contention for a resource that production can also contend over, it may be a genuine product concurrency bug rather than just a test issue.

## 13. End-to-End Example: Allocating CI Suites for an E-Commerce Service

Suppose a pipeline has 900 tests:

- 600 unit tests, very fast and mostly CPU-bound.
- 180 component/contract tests using databases or fake servers.
- 90 integration tests connecting to databases and queues.
- 30 E2E tests using browsers and multiple services.

Runners have 8 vCPUs and 16 GB RAM. Some E2E workers consume nearly 2 GB RAM with active browsers. The test database caps connections and the payment sandbox enforces rate limits.

### 13.1. Grouping by Characteristics

| Group | Strategy | Initial Concurrency Cap |
|---|---|---:|
| Unit | Split by historical runtime, run parallel on CPU runners | 6 workers |
| Component/Contract | Shard by runtime and dependency limits | 4 workers |
| Integration | Shard by service/schema, cap connections | 2 workers |
| E2E | Split by historical runtime, dedicated browser workers | 3 workers |

These caps are starting examples. If all groups share a single 8 vCPU/16 GB runner simultaneously, you cannot sum these numbers and assume resources suffice. Decide whether jobs run concurrently or in stages, and enforce shared pools or semaphores if sharing runners/databases.

### 13.2. Organizing the Pipeline

1. Lint and unit tests start immediately on commit.
2. Contract/component tests run once unit tests or prerequisite builds finish.
3. Integration tests run on a pool bounded by database and queue limits.
4. E2E smoke tests run after the integration environment is ready.
5. Deep security or performance suites run on schedule or on high-risk changes.
6. The quality gate aggregates statuses from all mandatory jobs.

Independent groups can run concurrently. Groups requiring migrations or environment deployments may need to run sequentially to avoid contention.

### 13.3. Balancing Shards

The team stores historical runtimes per test. Long E2E tests are scheduled first so one shard does not get stuck with every slow checkout flow. New tests receive group-level estimates and adjust after initial runs.

### 13.4. Tuning from Metrics

After one week, the team sees unit tests speed up when moving from 4 to 6 workers, whereas integration tests suffer timeouts at 4 workers due to database connections. They keep unit at 6, lower integration to 2, and isolate migration tests. Because E2E hits high memory peaks, it moves to higher-memory runners capped at 3 browser workers.

These choices stem from each workload's profile and bottlenecks rather than applying one uniform concurrency setting across the pipeline.

## 14. Common Pitfalls

- **Maxing out workers:** saturates CPU, memory, or dependencies. Measure and budget per group.
- **Splitting strictly by test count:** yields badly skewed shard durations. Use historical runtimes and schedule long tests first.
- **Enabling multi-level parallelism without totaling:** actual process counts exceed expectations. Sum concurrency across pipelines, jobs, shards, and test cases.
- **Sharing data or accounts:** tests overwrite each other's state. Isolate data or lease exclusively.
- **Assuming infinite databases and APIs:** connections and rate limits get exhausted. Enforce global quotas.
- **Watching only CPU:** memory, I/O, network, or dependencies may be the true bottleneck. Monitor all relevant resources.
- **Splitting order-dependent tests across workers:** produces non-deterministic results. Consolidate scenarios or model dependencies explicitly.
- **Using retries to hide flakiness:** erases attempt 1 signals. Preserve initial results and fix root causes.
- **Ignoring lost workers:** pipelines may drop tests while still reporting Pass. Require completion status from every mandatory shard.
- **Creating too many tiny shards:** setup, teardown, and aggregation eat up gains. Account for fixed per-shard overhead.
- **Never updating historical runtimes:** splits drift out of balance as suites evolve. Refresh timing data regularly.
- **Mixing stress tests into shared test environments:** overlapping load skews results. Use dedicated environments and schedules.

## 15. Budgeting and Parallel Optimization Process

Teams can follow this sequence:

1. **Classify tests:** group by CPU, memory, I/O, network, dependencies, duration, and risk.
2. **Measure baseline:** run sequentially or at current concurrency to capture time and footprint.
3. **Identify limits:** account for runners, quotas, database connections, rate limits, and shared resources.
4. **Set initial concurrency:** pick a safe level based on the tightest constraint plus headroom.
5. **Choose splitting strategy:** by historical time, test type, module, priority, or dynamic queue.
6. **Verify independence:** isolate data, ports, files, state, accounts, and side effects.
7. **Integrate orchestration:** dispatch, timeouts, heartbeats, controlled retries, and aggregation.
8. **Scale incrementally:** benchmark multiple worker levels under equivalent conditions.
9. **Evaluate holistically:** inspect duration, throughput, resources, flaky rate, cost, and completeness.
10. **Adjust and monitor:** update shards, quotas, and concurrency as suites or infrastructure evolve.

## 16. Self-Check

Before enabling or increasing parallelism, ask:

- Are the actual available runner and container resources known?
- Have CPU, memory, I/O, network, and dependency quotas been accounted for?
- Is total concurrency calculated across pipelines, jobs, shards, and test cases?
- Does the splitting strategy balance based on real runtimes?
- Are tests independent across data, state, ports, files, and accounts?
- Do shared dependencies have global caps or allocation mechanisms?
- Can tests be safely rerun after timeouts or lost workers?
- Does the pipeline detect missing, duplicate, or incomplete shards?
- Are speedup, resource efficiency, flaky rate, and cost tracked across runs?
- Are heavy or stress tests isolated from interfering workloads?
- Does current concurrency leave headroom and undergo periodic review?

## Conclusion

Parallel execution and test sharding reduce CI/CD feedback times when designed around resource budgets and each test group's profile. Teams must calculate total concurrency, measure CPU, memory, I/O, network, and dependency caps; select sharding strategies balanced by runtime or load type; and isolate data and shared resources to keep outcomes stable. Coordinating workers, detecting missing shards, tracking flakiness, and weighing speedup against cost reveal the right level of parallelism. When tuned with metrics and risk in mind, pipelines finish faster while delivering complete, trustworthy results.
