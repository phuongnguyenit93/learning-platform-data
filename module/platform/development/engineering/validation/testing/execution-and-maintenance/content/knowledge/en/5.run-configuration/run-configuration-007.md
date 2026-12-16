# Managing Seeds, Timeouts, and Parallelism as Traceable Parameters

A test campaign can yield different results even when source code is unchanged because initial data differs, the random data generator uses a different seed, wait timeouts are unsuitable, or the number of tests running concurrently changes. Seeds, timeouts, and parallelism levels must therefore be treated as run parameters, each with an effective value, provenance, limits, and accompanying evidence.

Managing these three parameter groups well helps teams reproduce bugs, distinguish product defects from data or resource issues, control pipeline duration, and reduce flaky tests. The goal is not to freeze everything under every circumstance. The goal is to know which conditions a run used, understand why they were chosen, and be able to recreate those conditions when needed.

## 1. The Three Parameter Groups and Their Role in Testing Operations

### 1.1. Seed: Determining Data or Random Sequences

The term "seed" is used in two senses that must be distinguished:

- **Data seed:** an identifier or version used to generate the initial state of a database, fixtures, tenant, or test dataset.
- **Random seed:** an initial value for a pseudo-random number generator (PRNG) so that a generated sequence of data or random choices can be reproduced.

Both seed types are related yet not interchangeable. One run may use the same dataset seed with a different random seed to create varied inputs. Conversely, the same random seed against a different initial dataset can still produce different outcomes.

### 1.2. Timeout: Time Limit for an Operation

Timeouts govern the maximum duration an operation or phase is permitted to wait. Timeouts can apply to connections, requests, action steps, test cases, setup, teardown, artifact collection, or an entire job.

Too short a timeout creates false failures when the system is simply slower; too long a timeout leaves pipelines hanging, masks issues, and ties up resources needlessly. Every timeout requires a scope, unit, value, rationale, and expiration behavior.

### 1.3. Parallelism Level: Amount of Concurrent Work

Parallelism can refer to the number of workers, processes, threads, browser sessions, shards, or concurrent requests. Increasing parallelism generally shortens total completion time, yet also increases resource contention, load on dependent services, and data conflict risk.

A configuration with 8 workers does not necessarily mean only 8 requests are in flight. One test may open multiple requests or multiple browser contexts. Therefore, distinguish test worker count from concurrency limits on underlying resources.

### 1.4. Why Record All Three?

These three parameter groups interact with each other. The same random seed with a different execution order caused by parallelism can make tests sharing state produce different results. A 30-second timeout may suffice with one worker yet prove insufficient when 12 workers contend for the database. The same dataset seed does not guarantee data isolation if multiple tests update the same record.

Accordingly, a run record must capture at least:

- Data seed and version of the data creation process.
- Random seed, PRNG algorithm, and library version if used.
- Per-scope timeouts and overall deadline.
- Worker count, shard count, concurrency limits, and test distribution method.
- Source code, test suite, runtime, and environment versions.
- Run ID, attempt ID, and result of each attempt.

## 2. Designing Reproducible Data Seeds

A data seed describes how to create or restore initial input state. A useful seed must lead to an identifiable, verifiable, and reproducible data state.

### 2.1. Distinguishing Seed, Fixture, and Snapshot

These terms are often conflated:

| Concept | Role | Examples |
|---|---|---|
| Seed ID | Identifier for a dataset or initialization run. | `checkout-smoke-v4` |
| Seed script revision | Version of the data generation logic. | Commit or version of the script |
| Fixture | Structured input records or files with defined content. | Sample customers, products, orders |
| Snapshot | Point-in-time state capture. | Sanitized database snapshot |
| Migration/schema revision | Version of the data structure. | Service schema revision |
| Run namespace | Dedicated data scope for a single run. | `qa-run-8421` |

A Seed ID is merely a label. To reproduce, you need the script or fixture revision, compatible schema, data generation parameters, and how the seed is applied. Snapshots restore quickly, but you must know which version produced them and whether they contain sensitive data.

### 2.2. Prefer Synthetic Data with Clear Provenance

Use synthetic data or repository-controlled fixtures whenever possible. Each dataset should specify:

- Test purpose and scope.
- Seed ID and version.
- Compatible schema or migration revision.
- Initialization and verification steps.
- Cleanup or reset conditions.
- Isolation rules across runs.
- Owner responsible for updates.

Do not copy production data into test environments without an approved process for sanitization, anonymization, and access control. Test data must be representative enough for the behavior under test without carrying unnecessary personal information or secrets.

### 2.3. Making Seeding Repeatable

A good seeding process should be runnable multiple times to reach the same expected state. Choose among these strategies:

- **Reset then seed:** bring the namespace or database to a clean state, then generate data from scratch.
- **Create a dedicated namespace:** create a tenant, schema, or record set keyed by run ID.
- **Restore snapshot:** restore a verified snapshot and apply incremental steps.
- **Controlled upsert:** create or update records by stable key, with clear rules for leftover data.

Avoid depending on data left behind by prior runs. If a seed script only inserts data without handling old records, repeated runs can create duplicates and alter results.

### 2.4. Isolating Data Across Tests

Each test should prepare the data it needs or receive a clearly managed fixture. Avoid having test B depend on test A having run and created a record beforehand, unless that is an intentional end-to-end scenario.

When running in parallel, attach namespaces to runs, workers, or test cases. Example:

~~~text
run_id: qa-8421
worker_id: worker-03
test_id: checkout-refund-014
namespace: qa-8421-worker-03-checkout-refund-014
~~~

Namespaces prevent two tests from editing the same account or order. If the system does not support namespaces, use dedicated data keys, transaction rollbacks, immutable fixtures, or appropriate locking mechanisms.

### 2.5. Verifying the Seed After Initialization

Do not treat a seed script exiting with code 0 as sufficient proof. Add a post-initialization verification step, such as:

- Required entities exist.
- Record counts fall within expected ranges.
- Foreign-key relationships and business states are valid.
- Dataset revision and schema revision are compatible.
- Test accounts have the right roles or scopes.
- No leftover data remains from previous runs.
- The namespace matches the current run ID.

Save verification results and link them to the run. If seeding fails, block tests and classify it as a data or setup error; do not mark unexecuted tests as Failed.

## 3. Managing Random Seeds for Randomized Data

Random seeds are valuable when tests generate randomized data, pick execution orders, synthesize strings, build graphs, simulate events, or run property-based testing. Recording the seed enables regenerating pseudo-random sequences under matching conditions.

### 3.1. Capturing Enough Information to Reproduce

Recording only a seed number is sometimes insufficient. Consider storing:

- Exact random seed value, unrounded.
- PRNG algorithm or type.
- Runtime and data generation library versions.
- Versions of test code and data generators.
- Generator input parameters.
- Call order to the generator if meaningful.
- Worker or test ID assigned that seed.

For instance, the same seed number with different PRNG algorithms produces different sequences. Changing library versions or random call order can also alter generated input sequences.

### 3.2. Using Fixed Seeds and Varying Seeds Appropriately

Two modes are commonly used:

| Mode | Usage | Pros | Limitations |
|---|---|---|---|
| Fixed seed | Use a known seed for critical smoke or regression runs. | Easy to reproduce and compare. | May miss some randomized edge cases. |
| Varying seed | Generate a fresh seed per run or on schedule. | Explores diverse input combinations. | Must save the seed and evidence of every failure to reproduce. |

Both modes can be combined: use fixed seeds for stable pull-request tests while running varied seeds on a schedule or in fuzzing campaigns. When a varying seed uncovers a defect, save the failing seed and promote it into a repeatable regression case.

### 3.3. Deriving Stable Seeds per Test Case

If all workers share one global random generator, outcomes may depend on scheduling order. When tests run concurrently, which worker draws the next random number varies by timing.

One way to reduce order dependence is deriving deterministic sub-seeds from a master seed and a stable test case identifier:

~~~text
master_seed = 481516
test_seed = derive(master_seed, stable_test_id)
rng = PRNG(test_seed)
~~~

The `derive` function must be deterministic and versioned. Avoid hashes that vary across runtimes or processes if cross-environment reproducibility is desired. Giving each test its own generator makes results far less sensitive to other tests' execution order.

If a test contains multiple independent random streams, derive sub-seeds per purpose—such as customer data, event ordering, and API payloads. Record the sub-seeds or enough information to recompute them.

### 3.4. Reproducing Random-Seed Failures

When a test fails under a varying seed, record:

1. Master seed and test sub-seed.
2. Test ID and test code revision.
3. Generator algorithm and version.
4. Dataset seed and initial data state.
5. Configuration, timeouts, workers, and shard.
6. Logs, traces, generated inputs, and the failing assertion step.

Then rerun the single test with the same data and random seed. If it still does not reproduce, compare runtime, generator versions, execution order, clocks, external data, and dependency states.

### 3.5. Seeds Do Not Eliminate All Non-Determinism

A fixed random seed does not guarantee an entire run behaves identically. Outcomes can still depend on:

- Race conditions and thread/process scheduling order.
- Current timestamps, timezones, or expiring data.
- External APIs and time-varying data.
- System-generated IDs with unguaranteed return ordering.
- Resource levels, load, and response timing.
- Generators or libraries not sharing algorithms.

Thus, a random seed is one piece of the reproducibility record. It must accompany data, versions, configuration, execution order, and evidence.

## 4. Designing Scoped Timeouts

Timeouts should reflect the bounds of a specific operation and the overall time budget of the run. Setting one large global timeout for everything usually makes diagnosis difficult.

### 4.1. Timeout Layers

| Scope | What It Bounds | Examples |
|---|---|---|
| Connect timeout | Time to establish a connection. | Connecting to a database or API |
| Read/response timeout | Time waiting for a response after connecting. | HTTP request |
| Step/action timeout | Time for one step within a test. | Clicking, waiting for an element, querying |
| Setup/seed timeout | Time to prepare environment and data. | Migrations, snapshot restoration |
| Test-case timeout | Total time for a single test case. | An order creation and refund flow |
| Teardown timeout | Time to clean up data and release resources. | Deleting a namespace |
| Artifact timeout | Time to save reports, traces, or videos. | Uploading artifacts |
| Suite/job deadline | Total budget for the whole test set or pipeline stage. | Regression job |

Each layer must define what happens upon expiration: cancel the request, stop the test case, signal worker cancellation, save artifacts, run cleanup, or mark the job timed out.

### 4.2. Relationships Between Timeouts

Lower-level timeouts should generally be smaller than higher-level timeouts so the system has time to handle and report errors cleanly. Example:

~~~text
HTTP read timeout
       <
Step timeout
       <
Test-case timeout
       <
Suite/job deadline
~~~

This is a reference hierarchy; connect and read timeouts may both sit inside a single request's budget. Calculate total actual duration, including retries, backoff, and cleanup.

For example, a test case with a 90-second budget may allocate up to 10 seconds for setup, 60 seconds for actions, 10 seconds for final assertions, and 10 seconds for cleanup. If an inner request retries three times, total request plus backoff time must still fit within the test case budget.

Do not set child timeouts longer than parent deadlines if the operation cannot complete before the parent cancels. When a parent deadline expires, propagate cancellation down to child requests and workers.

### 4.3. Choosing Values from Measured Data

Timeouts should be grounded in observed system durations:

- Collect durations across multiple representative runs.
- Examine p50, p90, p95, or p99 percentiles as appropriate.
- Separate slow runs under normal load from incident outliers.
- Add safety margins matching variability and dependency SLAs.
- Re-evaluate when environments, data, or parallelism change.

Do not rely solely on a simple average, as a few very slow runs can skew it. Conversely, picking p99 for every operation can make timeouts needlessly long. Critical request timeouts can differ from UI wait or data setup timeouts.

### 4.4. Use Condition Waits Instead of Fixed Sleeps

For UI or asynchronous testing, waiting a fixed duration commonly produces flaky tests. Instead, wait for an observable condition within a timeout:

- An element appears or reaches the expected state.
- A job transitions to completed.
- A record is written and readable.
- An event or message arrives.
- An API returns a terminal business state.

Condition waits need a reasonable polling interval, explicit timeout, and informative message upon expiration. Polling too aggressively adds load to the system; polling too sparsely increases response latency.

### 4.5. Timeouts Must Support Cancellation and Cleanup

Expiring does not automatically mean work stopped. Requests may continue executing on servers, browsers may stay open, transactions may hold locks, and workers may fail to release resources.

Design cancellation and cleanup:

1. Mark the test or job as timed out.
2. Send cancellation signals to active operations.
3. Wait for a grace period.
4. Collect necessary logs and state.
5. Perform safe teardown.
6. Release browsers, processes, connections, and namespaces.
7. Explicitly record whether cleanup succeeded or left residual resources.

Cleanup needs its own budget. If cleanup fails, record it to handle leftover data or resources; never silently treat the test as cleanly finished.

## 5. Retries, Backoff, and Time Budgets

Retries can smooth over certain transient failures, yet can also mask defects and lengthen pipelines. Timeouts and retries must be designed together.

### 5.1. Retry Only With Justification

Cases suitable for retry consideration include transient network errors, rate limits with retry guidance, or classified infrastructure incidents. Do not automatically retry every assertion failure, data error, or product logic error.

Before retrying, verify whether the operation is safe to repeat. A payment or order creation request may have succeeded on the server despite a client timeout. Retrying without an idempotency key can create duplicate transactions.

### 5.2. Record Every Attempt

Reports must preserve results for each attempt:

| Attempt | Result | Duration | Notes |
|---|---|---:|---|
| 1 | Timeout | 30s | Request received no response |
| 2 | Passed | 12s | Retry attempt succeeded |

Final status can follow runner policy, but initial failure state must not be erased. A test that passes after retry must still be identifiable as having failed previously.

### 5.3. Calculating Retry Budgets

Suppose each attempt has max timeout `T`, there are `R` retries, and backoff delays between attempts are `B1, B2, ...`. Approximate max budget is:

~~~text
total_budget = (R + 1) * T + sum(backoff)
~~~

This formula excludes setup, teardown, queue wait, and artifact upload. Job deadlines must exceed the sum of component budgets plus buffer, or runners must stop early at the deadline and record unexecuted work.

Use exponential backoff and jitter when multiple workers may retry simultaneously, avoiding synchronized request storms. Backoff must have an upper cap and honor `retry-after` headers when services provide them.

## 6. Choosing Parallelism Based on System Capacity

Parallelism balances speed against stability. Optimal worker count depends on test type, runner resources, dependency services, and how tests use data.

### 6.1. Distinguishing Parallelism Levels

- **Pipeline-level parallelism:** multiple pipelines or jobs running concurrently.
- **Shard-level parallelism:** a test suite split across multiple independent jobs.
- **Worker-level parallelism:** one job executing multiple test cases concurrently.
- **Intra-test parallelism:** multiple requests, threads, or async tasks spawned within one test.

For instance, 3 pipelines with 4 workers each, where each test spawns 2 concurrent requests, can generate far more load than "4 workers" suggests on a dashboard. Understand total concurrency hitting shared resources.

### 6.2. Identifying Resource Limits

Before raising worker counts, evaluate:

- Runner CPU and memory.
- Number of browser processes and contexts.
- Database connections and connection pool size.
- Request throughput capacity of services under test.
- External API rate limits.
- Disk, I/O, network, and artifact uploads.
- Number of isolatable tenants, accounts, and data records.
- Other pipelines sharing the same environment.

A safe limit is typically the minimum of critical resource capacities after reserving headroom for baseline system load and other tasks.

A simple estimation model:

~~~text
effective_workers =
    min(
        configured_workers,
        cpu_capacity,
        memory_capacity,
        database_capacity,
        dependency_capacity,
        isolated_data_capacity
    )
~~~

This is a mental model, not an exact capacity formula. Benchmark and observe real load to determine suitable limits.

### 6.3. Scaling Parallelism Incrementally

Do not jump from 2 to 32 workers based solely on CPU count. Test in small increments such as 1, 2, 4, 6, 8, and measure:

- Total suite duration.
- Test completion throughput per minute.
- Pass/fail and flaky rates.
- CPU, memory, I/O, and network utilization.
- Connection pools, queue depths, and dependency response times.
- Setup, seeding, cleanup, and artifact upload durations.

If increasing workers fails to reduce total duration, the system may be saturated or tests may be serialized waiting on a shared dependency. If flakiness rises, inspect shared data and race conditions before raising timeouts.

### 6.4. Limiting Concurrency per Dependency

Separate concurrency limits can be enforced per resource. For example, 8 test workers yet at most 3 concurrent requests to the payment sandbox. A semaphore or rate limiter can enforce this cap.

Do not use one global limit to substitute for all resource limits. Databases, partner APIs, and browser grids have different capacities. Record concurrency limits in snapshots so investigators know how load was bounded.

## 7. Safe Parallel Execution with Independent Data and Tests

Raising worker counts is safe only when tests do not interfere with each other unpredictably.

### 7.1. Common Conflict Patterns

- Two tests update the same account or order simultaneously.
- One test deletes data another test is reading.
- Tests share a browser session or temporary file.
- Concurrent seed scripts reset another worker's data.
- Tests depend on execution order or global state.
- Multiple workers call external APIs and exceed rate limits.

### 7.2. Isolation Measures

Prefer these measures:

- Create separate data per run ID, worker ID, or test ID.
- Use dedicated tenants/schemas/databases when cost allows.
- Use immutable fixtures for read-only data.
- Use transactions or rollbacks if supported and non-distorting to tested behavior.
- Lock shared resources when isolation is impossible.
- Make setup and teardown idempotent.
- Ensure tests run independently in any order.

Locks should be used only when genuinely needed. Broad locks negate parallelism benefits and risk deadlocks. If locking, require timeouts, owners, leases, and release handling when workers crash.

### 7.3. Distributing Tests Across Shards

Sharding splits a test suite into parts executed across multiple jobs. Splitting can be by:

- Test case count.
- Historical duration.
- Module or component.
- Tag or test layer.
- Groups with special dependencies.

Equal test counts rarely yield equal execution times. If one shard gets several long end-to-end tests, other shards finish early and sit idle. Use historical durations for balancing, while keeping the distribution algorithm reproducible and recording shard assignments in the run record.

## 8. Combining Seeds, Timeouts, and Parallelism in One Configuration

Parameters should be centrally managed, schema-validated, and resolved into effective values after merging configuration sources. Example:

~~~yaml
run:
  run_id: "<run-id>"
  attempt_id: "<attempt-id>"
  environment: "staging"

data:
  dataset_seed_id: "checkout-fixture-v4"
  seed_script_revision: "<seed-script-revision>"
  random_master_seed: 481516
  prng_algorithm: "PCG64"
  prng_library_version: "<library-version>"
  namespace_strategy: "per-test"

timeouts:
  connect_seconds: 5
  request_seconds: 15
  step_seconds: 20
  setup_seconds: 60
  test_case_seconds: 120
  teardown_seconds: 20
  artifact_seconds: 30
  job_deadline_seconds: 1800

parallelism:
  workers: 4
  shards: 2
  max_database_connections: 8
  max_payment_api_requests: 2
  distribution: "duration-balanced"

retry:
  count: 0
  backoff: "exponential-with-jitter"
  preserve_attempt_results: true
~~~

These values are illustrative. Key names, units, and bounds must be standardized in the project. Do not copy example timeouts or worker counts without measuring environment capacity.

### 8.1. Recording Provenance and Effective Values

For each critical parameter, store:

- Parsed and validated value.
- Winning source: `default`, `file`, `environment`, or `CLI`.
- Version of configuration file or resolver.
- Run ID, attempt ID, and shard.
- Snapshot timestamp.
- Reason or ticket if an exceptional override was applied.

If CLI raises workers from 4 to 8 for a benchmark run, the report must show it as an intentional override. If CI injects a different timeout from local, provenance immediately explains why.

### 8.2. Run Manifest

A manifest can link parameters to outcomes:

~~~yaml
run_id: "qa-8421"
attempt_id: "attempt-01"
commit: "<commit-sha>"
test_suite_revision: "<suite-revision>"
environment: "staging"

data:
  dataset_seed_id: "checkout-fixture-v4"
  dataset_revision: "<dataset-revision>"
  random_master_seed: 481516
  prng_algorithm: "PCG64"
  namespace: "qa-8421"

execution:
  worker_count: 4
  shard_count: 2
  shard_id: 1
  timeout_profile: "ci-regression-v2"
  test_case_timeout_seconds: 120
  job_deadline_seconds: 1800
  retry_count: 0

runtime:
  runner_image: "<runner-image-digest>"
  runtime_version: "<runtime-version>"
  test_framework_version: "<framework-version>"

artifacts:
  effective_config_uri: "<config-snapshot-uri>"
  seed_verification_uri: "<seed-report-uri>"
  test_report_uri: "<test-report-uri>"
  logs_uri: "<logs-uri>"
~~~

Do not place credentials or sensitive data into manifests. If a random seed or input data could expose security-sensitive details, apply appropriate retention and access-control policies.

## 9. Reproducing a Failed Run

When tests fail, the aim is recreating relevant conditions and narrowing differences. Do not merely rerun the same test name hoping the failure reappears.

### 9.1. Package to Collect

A reproduction package should contain:

- Commit, build, test suite revision, and test ID.
- Dataset seed ID, seed script revision, and schema revision.
- Random seed, PRNG algorithm, and generator version.
- Generated inputs or how to regenerate inputs.
- Scoped timeouts, deadlines, and retry history.
- Worker count, shard ID, concurrency limits, and test assignment.
- Runner image, runtime, browser, and framework versions.
- Environment, config revision, and relevant feature flags.
- Logs, traces, request correlation IDs, and assertion outcomes.

### 9.2. Replay Procedure

1. Select the failing test ID and attempt.
2. Restore the exact input dataset or namespace.
3. Use the same random seed and generator version.
4. Restore the configuration snapshot and timeout profile.
5. Select the same worker/shard if concurrency might be involved.
6. Run isolated to verify whether the failure reproduces alone.
7. Rerun under equivalent parallel conditions if a race condition is suspected.
8. Compare logs and traces between the original run and replay.

If isolated replay passes while parallel execution fails, prioritize investigating shared data, scheduling order, and resource limits. If both fail with the same inputs, investigate product logic, test assertions, or environment conditions.

### 9.3. When Exact Reproduction Fails

Exact reproduction may fail if external dependencies changed, data expired, snapshots are gone, runtimes were upgraded, or the system exhibits non-determinism. In such cases, document the unrecoverable factors and confidence level of the replay result.

Never declare a bug gone just because one rerun passed. Identify root cause, inspect related conditions, and add regression cases when appropriate.

## 10. Diagnosing Timeouts and Flaky Tests

Timeouts and flaky tests often share symptoms while having distinct root causes. A test may time out due to slow product code, resource-starved runners, overloaded dependencies, or poorly designed wait conditions.

### 10.1. Distinguishing Timeout Types

| Symptom | Possibilities to Check |
|---|---|
| Connect timeout | DNS, network, firewall, endpoint, or unready service. |
| Read timeout | Slow server, deep queues, throttled dependencies, or hung response. |
| Step timeout | UI/API condition unmet, wrong locator, or broken synchronization. |
| Test-case timeout | Too many steps, hung operation, or overly long child timeouts. |
| Setup timeout | Slow seeding, migration, restore, or environment initialization. |
| Teardown timeout | Cleanup blocked on locks, resources still in use, or slow deletions. |
| Job deadline | Total suite duration, queue wait, retries, or artifacts exceeding budget. |

Record timeout scope and the awaited operation in reports. Stating only "timeout after 120s" cannot tell whether a request, test case, or entire job expired.

### 10.2. Reading Timeouts Alongside Telemetry

When a timeout occurs, compare:

- Operation durations and historical percentiles.
- Runner CPU, memory, disk, and network.
- Dependency queue depths, connection pools, and response times.
- Worker count and concurrent requests.
- Application logs and traces by correlation ID.
- Retry counts, backoff, and queue wait time.
- Cleanup status after cancellation.

If timeouts appear only as worker counts increase, runners or dependencies may be saturated. If a timeout occurs in one test regardless of parallelism, inspect wait logic, data, or product defects.

### 10.3. Do Not Fix Flaky Tests with Infinite Timeouts

Increasing timeouts can be valid when evidence shows legitimate processing time grew. However, if the root cause is a race condition, shared data, or waiting on the wrong condition, larger timeouts only delay failure detection.

Every timeout adjustment must record the reason, old/new values, applied scope, and measured evidence. Monitor timeout rates and durations afterward to confirm improved reliability without needlessly lengthening pipelines.

## 11. Measuring Effectiveness of Seeds, Timeouts, and Parallelism

Do not evaluate these three parameters by total duration alone. Track speed, stability, and reproducibility together.

| Metric | Meaning | Usage |
|---|---|---|
| Seed setup duration | Time to initialize data. | Find slow seed scripts or snapshots. |
| Seed verification failure | Rate of seeds failing post-init checks. | Detect bad data or unstable setup flows. |
| Replay success rate | Rate of bugs reproduced under restored conditions. | Assess quality of metadata and evidence. |
| Timeout rate by scope | Timeout rates at connect, step, test, or job level. | Pinpoint bottleneck layers. |
| p50/p95/p99 duration | Distribution of test and operation durations. | Tune timeouts and spot performance regressions. |
| Throughput | Tests completed per unit time. | Measure gains from scaling workers. |
| Flaky rate | Instability across equivalent runs. | Surface race conditions or hidden dependencies. |
| Resource saturation | Utilization of CPU, memory, DB connections, I/O. | Identify saturation points. |
| Cleanup failure rate | Rate of runs failing to release resources completely. | Prevent leftover data and leaked resources. |

Always record denominators, time windows, and calculation formulas. For instance, timeout rate should be calculated over operations with that timeout active, and runner timeouts should be separated from API client timeouts.

### 11.1. Finding Optimal Parallelism

Benchmark the same test set across multiple worker counts and plot worker count against wall-clock duration, throughput, and flaky rate. The optimal point usually sits just before resources or dependencies saturate.

Never optimize duration by skipping critical tests, weakening assertions, or adding uncontrolled retries. A fast pipeline that no longer reflects product quality is not an operational improvement.

## 12. Practical Example: Replaying an Order Creation Failure

Suppose an order creation test occasionally fails during regression with 8 workers. The test uses randomly generated customer data and has a 30-second timeout.

**Collection:** The report logs dataset seed ID, random seed, PRNG version, test ID, worker ID, shard, timeout profile, and traces. Failing traces show two tests using the same customer account.

**Isolated replay:** An engineer restores the fixture and random seed and runs the test alone with 1 worker. The test passes consistently.

**Parallel replay:** Re-running with 8 workers and the original namespace reproduces the failure when one test mutates the account state while the other creates an order.

**Analysis:** Evidence indicates a parallel data collision, not an order-service timeout. Increasing the timeout would not resolve the root cause.

**Remediation:** Create per-test or per-namespace accounts, ensure independent setup/cleanup, and maintain appropriate concurrency limits. Rerun across worker levels to verify.

**Maintenance:** Save the failing random seed and add a regression case for concurrent order creation on separate accounts. Monitor flaky rate and cleanup to detect recurrence.

This example demonstrates why seeds, timeouts, and worker counts belong in the same record. A seed value alone cannot explain collisions from shared data; worker count alone cannot tell which tests touched the same account.

## 13. Operational Checklist

### Before Running

- [ ] Select dataset seed ID and seed script revision.
- [ ] Determine random seed, PRNG, and generator version if using random data.
- [ ] Confirm data can be reset or isolated per run/test.
- [ ] Configure timeouts per scope and job deadline.
- [ ] Budget time for retries, backoff, setup, teardown, and artifacts.
- [ ] Choose workers, shards, and concurrency limits based on capacity.
- [ ] Verify test independence and absence of unintended shared data.
- [ ] Check API, database, and runner resource limits.

### During the Run

- [ ] Record run ID, attempt ID, seeds, and worker/shard assignments.
- [ ] Track durations and timeouts at the right scopes.
- [ ] Preserve outcomes for every attempt if retries occur.
- [ ] Collect sufficient logs, traces, and telemetry for replay.
- [ ] Monitor resource usage and dependency concurrency.
- [ ] Perform cancellation and cleanup upon timeout.

### After the Run

- [ ] Save effective configuration and provenance.
- [ ] Record data seed, random seed, and generator version.
- [ ] Save timeout profile, worker count, shards, and concurrency limits.
- [ ] Verify cleanup and check for residual data.
- [ ] Save failing seeds to reproduce and create regression cases when appropriate.
- [ ] Evaluate timeout rate, throughput, flaky rate, and resource saturation.

## 14. Common Mistakes and How to Avoid Them

**Saving random seed without algorithm or generator version.** The same seed can yield different sequences after runtime or library upgrades. Save full generator metadata.

**Sharing one global PRNG across parallel tests.** Scheduling order alters random number streams. Create per-test or per-worker generators and derive stable seeds.

**Using one database seed for all workers without record isolation.** Tests can update or delete each other's data. Use namespaces or dedicated data and verify cleanup.

**Setting huge timeouts to reduce failure counts.** Huge timeouts can mask hung operations. Measure durations, classify scopes, and fix root causes before adjusting.

**Setting request timeouts without an overall deadline.** A test may retry repeatedly and drag out indefinitely from the pipeline's perspective. Set test- and job-level budgets including backoff and cleanup.

**Scaling workers past dependency capacity.** Pipelines can become slower and flakier. Benchmark incrementally, measure resource saturation, and cap concurrency per service.

**Retrying non-idempotent operations.** Can create duplicate transactions or records if the server processed the request before client timeout. Use idempotency keys or check state before retrying.

**Omitting shard assignment and worker ID.** Race conditions become hard to reproduce. Record test assignment, worker, shard, and concurrency limits.

**Skipping cleanup on timeout.** Residual resources and data corrupt subsequent runs. Design cancellation, teardown, and post-cleanup verification.

## 15. Maturity Roadmap

Adoption can progress in stages:

1. **Level 1 — Recording:** store data seed, random seed, timeouts, and worker count per run.
2. **Level 2 — Reproducibility:** version seed scripts, generators, timeout profiles, and test distribution; support replay by run/attempt ID.
3. **Level 3 — Isolation:** create per-run/test namespaces, make setup/teardown idempotent, and eliminate order dependencies.
4. **Level 4 — Measured Optimization:** benchmark workers, track capacities, duration percentiles, timeouts, and flaky rates.
5. **Level 5 — Continuous Operation:** automatically save manifests, retain retry history, detect drift, and feed reproduced bugs into regression suites.

Each level requires completion evidence, such as a reproducible random failure, tests running independently across multiple workers, or a benchmark report showing throughput and flaky rates.

## Conclusion

Seeds, timeouts, and parallelism are parameters capable of altering the outcomes, duration, and stability of a test run. Reliable operation requires distinguishing data seeds from random seeds, scoping timeouts within budgets, sizing parallelism to capacity, and isolating data across tests.

Every run should store effective values, provenance, tool versions, run/attempt IDs, worker and shard assignments, and related evidence. When failures occur, teams can restore data, regenerate random sequences, replay under equivalent conditions, and determine whether the root cause lies in the product, data, wait times, or resource contention.
