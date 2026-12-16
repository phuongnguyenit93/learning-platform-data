# Managing CPU, RAM, Storage, and Execution Duration Budgets

Every test run consumes resources from the runner and supporting services. When multiple jobs run concurrently, demand for CPU, RAM, storage, and time can spike rapidly, causing contention, timeouts, flaky tests, or slowing down the entire pipeline. Without a clear budget, a large suite or a hung test can monopolize resources for too long and impact other teams.

Resource budget management is the practice of defining allowed usage, measuring actual consumption, enforcing resource limits, and tracking deviations throughout the test run lifecycle. Budgets must align with testing goals and risk levels: critical suites must have sufficient resources to produce reliable results, while jobs that do not require fast feedback should not exhaust runners dedicated to pull requests.

## 1. What Is a Resource Budget in Testing?

A resource budget is an operational limit or target defined for a specific scope, such as a test case, a suite, a CI job, a runner, or an entire test environment.

Four primary budget groups:

| Budget | Controlled Aspects | Common Units |
| --- | --- | --- |
| CPU | Core/vCPU count, CPU time, throttling level, and average load | core, millicore, CPU-second, % |
| RAM | Active memory usage, peak working set, heap, and OOM risk | MiB, GiB, % |
| Storage | Workspace, temporary database, cache, logs, reports, and artifacts | MiB, GiB, file count |
| Execution duration | Queue wait, setup, test execution, and total feedback time | seconds, minutes |

A budget can be a hard limit for the system to block or terminate a job when thresholds are exceeded, or a soft target to trigger alerts and investigation. Distinguish clearly between the two. Hard limits protect runners from resource exhaustion; soft targets help teams detect upward trends before they impact the pipeline.

A budget must specify its scope, measurement timing, calculation method, and action when exceeded. For example, a RAM limit for a test container is not the same as the RAM limit for the entire runner, because databases and supporting services may run in separate containers.

## 2. Why Manage CPU, RAM, Disk, and Duration Together?

Resources are directly interrelated. Increasing the number of workers can reduce wall-clock time while simultaneously increasing CPU, RAM, and disk usage. Lowering memory limits can save runner capacity but cause the JVM or browser to hit OOM. Setting duration limits too low can produce false timeouts when runners are throttled.

Common risks:

- CPU contention causes inconsistent slowness in tests.
- CPU throttling extends execution time even when the runner still has available memory.
- RAM grows steadily due to leaks or tests failing to release browsers/processes.
- OOM causes jobs to be killed and produces incomplete reports.
- Workspaces or artifacts fill the disk, causing tests to fail on unrelated steps.
- Multiple concurrent temporary databases/containers exhaust storage.
- Hung tests hold onto workers, locks, or connection pools.
- Concurrency exceeding runner capacity slows down every job.
- Timeouts fail to distinguish slow tests from slow queueing or setup.

Therefore, do not optimize a single resource in isolation. Observe usage, duration, failure rate, and result quality simultaneously.

## 3. Defining Budget Scope

Before setting thresholds, determine where the budget applies:

| Scope | Example | Objective |
| --- | --- | --- |
| Test case | A UI test opening a browser | Detect abnormally resource-heavy tests |
| Test worker | A process or thread running tests | Limit per-worker consumption |
| Test suite/job | Integration suite in a CI job | Prevent a suite from holding a runner indefinitely |
| Runner | Machine or container host running multiple jobs | Protect shared resources |
| Test environment | Database, broker, browser grid, test service | Prevent dependencies from overloading |
| Pipeline | Entire workflow for a commit | Keep feedback time within target |

A job may have its own memory limit while still sharing a database or browser grid. Job-level budgets must account for dependency and runner quotas. Explicitly document whether resources are dedicated or shared to avoid double-counting or omissions.

## 4. Measuring a Baseline Before Setting Budgets

Do not choose limits based solely on intuition. Collect data from representative runs before setting a budget:

1. Select representative suites for unit, integration, API, and UI/E2E tests.
2. Run under both normal load and expected peak load conditions.
3. Record CPU usage, CPU time, throttling, and actual cores used.
4. Record average RAM, peak working set, and peak timing.
5. Record disk usage before, during, and after tests, including workspace, temp, and artifacts.
6. Record queue wait, setup, execution, and end-to-end duration.
7. Record concurrency, runner type, dataset, and environment fingerprint.
8. Repeat enough times to observe variance and outliers.
9. Classify runs into pass, assertion failure, infrastructure failure, timeout, or OOM.
10. Choose a budget with headroom appropriate for the observed variance.

Analyze P50, P90, and P95 rather than relying solely on averages. Peak RAM and peak disk are often more critical than averages because jobs can be killed if they hit a hard limit even briefly.

A baseline is only meaningful when test selection, data, configuration, and environment are relatively consistent. Re-measure when upgrading runtimes, browsers, or major dependencies.

## 5. Managing the CPU Budget

A CPU budget describes the compute capacity a test job is allowed to use and the actual CPU time consumed. Distinguish between:

- CPU capacity: number of cores/vCPUs allocatable to a job.
- CPU utilization: percentage of CPU capacity currently in use.
- CPU time: total time the CPU actually spends executing the process.
- CPU throttling: time a process is restricted due to hitting its quota.
- Wall-clock duration: real elapsed time from start to finish.

A test running for 60 wall-clock seconds on 2 cores can consume nearly 120 CPU-seconds if both cores are continuously busy. Conversely, a test waiting on network I/O for 60 seconds may consume very little CPU.

Practices:

- Set CPU requests/limits according to the suite's profile.
- Track throttling alongside wall-clock duration.
- Avoid allocating too many workers to sequentially dependent tests.
- Cap CPU for jobs that do not require fast feedback.
- Separate CPU-heavy jobs such as load generation from PR runners if they contend for resources.
- Check for CPU steal or noisy neighbors on shared runners.
- Monitor CPU usage of databases, browsers, and supporting services, not just the test process.

A CPU limit that is too low can prolong tests and cause timeouts. A CPU request that is too high can make it harder for the scheduler to place jobs even when they do not actually use all requested resources. Tune based on observed usage and target duration.

## 6. Managing the RAM Budget

RAM is often the limit that causes sudden disruptions. When a container or host exceeds its limit, the operating system may kill the process. A test runner may use memory for heap, native memory, browser processes, drivers, buffers, fixtures, and loaded data.

What to monitor:

- Process RSS/working set.
- Allocated heap and live heap used if the runtime uses garbage collection.
- Native/off-heap memory.
- Peak memory of the entire container/job.
- Memory of supporting services such as databases, brokers, and browsers.
- OOM events, swap, and memory pressure.

Practices:

- Set memory requests/limits sufficient for peak usage plus headroom.
- Configure runtime heap below the container limit to leave room for native memory and child processes.
- Close browsers, connections, streams, and executors after tests.
- Split large test data into batches when appropriate.
- Avoid holding entire large responses, screenshots, or fixtures in RAM if they can be streamed.
- Track memory over time to detect leaks.
- Use isolated worker processes for tests with risk of memory leaks or native crashes.

For example, if a container has a 2 GiB limit, do not configure the JVM heap to exactly 2 GiB. The JVM also requires metaspace, thread stacks, direct buffers, and native memory. Heap limits must be calculated alongside these allocations and measured under realistic workloads.

## 7. Managing the Storage Budget

Disk usage can grow from multiple sources:

- Source checkout and build outputs.
- Dependency caches and package caches.
- Database data directories and transaction logs.
- Browser profiles, downloads, and screenshots.
- Temporary files, test fixtures, and generated data.
- Raw logs, traces, videos, coverage, and reports.
- Artifacts retained after the job finishes.

Separate ephemeral storage used during execution from artifacts that must be persisted after completion. Workspaces can be deleted after a job; reports and evidence require retention according to policy.

Practices:

- Set quotas for workspaces, temp directories, and database volumes.
- Use dedicated namespaces or volumes per run.
- Clean up temporary data by lifecycle and ensure cleanup runs even when tests fail.
- Limit sizes of logs, videos, and screenshots.
- Compress artifacts before uploading when beneficial.
- Set retention based on artifact type and investigation needs.
- Monitor both disk space and file/inode counts if the filesystem has limits.
- Prevent caches and artifacts from filling disk space reserved for temporary databases.
- Alert when free space drops below a safe threshold.

Do not immediately delete raw evidence needed when a test fails. Different retention periods can apply to passes and failures, provided they meet traceability and defect investigation requirements.

## 8. Managing the Execution Duration Budget

Execution duration should be broken down into stages to avoid applying a single timeout to every type of issue.

| Duration Type | Meaning | Recommended Budget |
| --- | --- | --- |
| Queue wait | Waiting for a runner | CI capacity target |
| Checkout/setup | Preparing source, dependencies, services | Setup timeout or SLO |
| Test case timeout | Limit for a single hung test | Based on test characteristics |
| Suite timeout | Limit for the entire suite | Based on scope and tier |
| Job timeout | Limit for the CI job | Includes setup, test, and cleanup |
| Pipeline feedback time | From CI receiving commit to result | Developer experience SLO |

A test case timeout should be long enough for valid behavior yet short enough to catch hangs. Suite timeouts must account for test count, parallelism, setup, and cleanup. Job timeouts need headroom to upload artifacts and publish reports after tests finish.

Do not set timeouts equal to the exact observed P95 duration. Include reasonable headroom while tracking runs that exceed targets for investigation. If timeouts occur due to queueing or runner throttling, increasing test timeouts may mask the root cause.

## 9. Budgeting by Test Suite Type

Test tiers have different resource characteristics. Do not apply a single profile to all suites.

| Suite | Common Characteristics | Key Resources to Watch |
| --- | --- | --- |
| Unit | Many small tests, lightweight setup | CPU, worker count, JVM/process overhead |
| Component | Module initialization and fake dependencies | RAM, fixtures, parallelism |
| API integration | Services, databases, network | Service RAM, connection pools, data disk |
| UI/E2E | Browsers, drivers, screenshots/traces | RAM/browser, CPU, artifact disk, timeouts |
| Performance/load | Intentionally generates heavy load | CPU/network/runner isolation, duration |
| Full regression | Broad scope, multiple suites | Queue, concurrency, total duration, and artifacts |

Illustrative profile example only:

~~~yaml
profiles:
  unit:
    cpu_cores: 1
    memory_mib: 1024
    disk_gib: 2
    suite_timeout_minutes: 8
  api_integration:
    cpu_cores: 2
    memory_mib: 3072
    disk_gib: 5
    suite_timeout_minutes: 25
  ui_e2e:
    cpu_cores: 2
    memory_mib: 4096
    disk_gib: 8
    suite_timeout_minutes: 35
~~~

Values must be calibrated based on actual runners, runtimes, test data, and baselines. They are not universal standards. Profiles must also clarify whether CPU/RAM values represent requests, limits, or target consumption.

## 10. Calculating Concurrency from Available Resources

The number of concurrent jobs is constrained by the smallest resource limit across CPU, RAM, disk, and dependency quotas.

Reference formula:

~~~text
CPU capacity = floor(usable CPU cores / CPU budget per job)
RAM capacity = floor(usable RAM / RAM budget per job)
Disk capacity = floor(usable ephemeral disk / disk budget per job)

Safe concurrency =
    min(CPU capacity, RAM capacity, Disk capacity, dependency quota)
~~~

Do not allocate 100% of nominal resources. Reserve headroom for the operating system, CI agent, caches, log collectors, and workload fluctuations. Illustrative example: a runner has 4 CPU cores and 8 GiB RAM. If at most 80% is allocated to test jobs, usable capacity is 3.2 cores and 6.4 GiB. Each job is expected to need 1.5 cores and 2 GiB; CPU allows 2 jobs, RAM allows 3 jobs. If disk and dependencies also allow at least 2 jobs, the safe initial concurrency is 2.

This is only an initial estimate. Verify under real load because peak usage may not align across jobs, or jobs may have differing profiles. Monitor throttling, OOMs, disk pressure, and duration after increasing concurrency.

## 11. Resource Allocation and Job Isolation

To prevent one test from impacting others:

- Use container or process boundaries for each job.
- Set CPU, memory, and ephemeral storage requests/limits.
- Provision isolated databases/schemas/tenants per run when needed.
- Separate temp and artifact directories by run ID.
- Limit connection pools and workers in dependencies.
- Clean up child processes and services after completion.
- Use dedicated runner pools for special workloads.
- Avoid multiple jobs writing to the same file or test account.

Isolation limits the blast radius of a failing job, but does not completely eliminate resource contention at the host, network, or shared dependency level. Monitor host-level metrics and service-level quotas.

## 12. Resource Management in Parallel Test Execution

Parallelism can reduce wall-clock duration but increases total resource consumption. As the number of workers increases:

- Each worker may spawn its own runtime, browser, or database connection.
- RAM scales with the number of active processes and retained fixtures.
- CPU contention makes individual tests run slower.
- Test environment databases and APIs can become overloaded.
- Shared data can cause race conditions or flaky tests.
- Logs and artifacts grow proportionally with worker count.

Increase workers in small increments. Measure completion time, peak CPU/RAM, queueing, disk, failure rate, and resource saturation after each change. Do not pick worker counts based solely on CPU core count; consider RAM per worker and supporting service quotas.

For tests requiring isolation, prefer dedicated namespaces and data. If dependencies cannot be shared safely, reduce concurrency or use dedicated pools instead of letting tests contend over state.

## 13. Resource Limits in Containers and CI

Container/CI platforms provide different resource-limiting mechanisms. For example, Kubernetes offers CPU/memory requests and limits; Docker provides CPU quotas and memory limits; CI runners may enforce machine-level or job-level limits.

General principles:

- Requests describe the resources required for the scheduler to place a job.
- Limits set the maximum amount a container is allowed to use.
- CPU limits can cause throttling rather than killing the process.
- Memory limits can result in an OOM kill.
- Ephemeral storage limits protect shared disk space.
- Job timeouts bound execution duration at the CI layer.

Kubernetes example:

~~~yaml
resources:
  requests:
    cpu: "1000m"
    memory: "2Gi"
    ephemeral-storage: "3Gi"
  limits:
    cpu: "2"
    memory: "3Gi"
    ephemeral-storage: "5Gi"
~~~

The example above only illustrates declaration structure. Check the actual semantics and policies of your cluster/runner. Some systems do not enforce all limit types or reserve separate overhead for agents and sidecars.

## 14. Monitoring Usage and Alerting

A resource budget dashboard should record:

| Metric | Meaning |
| --- | --- |
| CPU utilization | Active CPU consumption |
| CPU throttled time | Time spent constrained by CPU limits |
| CPU seconds per test/job | Cumulative CPU time |
| Memory working set | Actual RAM actively occupied |
| Peak memory | Maximum RAM reached during the run |
| OOM events | Number of kills due to memory exhaustion |
| Disk used/free | Used and available storage capacity |
| Workspace/artifact size | Storage consumed per run |
| Job duration | Wall-clock execution time |
| Timeout count | Number of runs exceeding time limits |
| Concurrency | Number of simultaneously running jobs |
| Queue wait | Time spent waiting for resources |

Alerts should distinguish between warning and critical levels. For example, warn when peak RAM frequently exceeds 80% of the budget; alert critically when approaching hard limits or when OOM events occur. Percentage thresholds are examples only; define them based on actual runner headroom and behavior.

Tag metrics with run ID, suite, commit SHA, runner type, and attempt. For time-series systems, avoid using commit SHA or run ID as labels if cardinality becomes too high; store them in logs, traces, or event stores and link by reference.

## 15. Handling Budget Overruns

When a job exceeds its budget, first classify the root cause:

1. Legitimate workload growth due to changes in test scope or datasets.
2. Resource leaks in tests, browsers, or services.
3. Excessive concurrency or insufficient runner capacity.
4. Slow or unresponsive dependencies.
5. Cache misses, full disks, or oversized artifacts.
6. Hung tests, deadlocks, or unbounded retries.
7. Runtime, browser, or framework changes increasing resource usage.

Actions by resource type:

| Incident | Inspect | Action |
| --- | --- | --- |
| CPU throttling | CPU quota, host load, parallelism | Adjust requests/limits or concurrency |
| RAM near limit/OOM | Heap, native memory, child processes, peak | Find leaks, reduce workers, or justify a budget increase |
| Disk full | Workspace, temp, database, artifacts, cache | Clean up by lifecycle, enforce quotas and retention |
| Timeout | Queue/setup/execution, dependency latency | Split timeouts by stage, resolve bottlenecks |
| Runner overload | Concurrent jobs, host utilization | Throttle queue, scale runners, or partition pools |

Do not automatically retry indefinitely on budget overruns. Retries can increase load and mask the root cause. Retain sufficient logs, metrics, and artifacts for diagnosis; if a job is killed before reporting, explicitly record the result as incomplete or an infrastructure failure rather than mislabeling it as a test assertion failure.

## 16. Reproducible Timeouts and Execution Duration

For timeouts to be meaningful, explicitly state which stage they apply to and which clock they use. A test case timeout differs from a suite timeout or job timeout. When a timeout occurs, the report should include:

- Run ID, commit SHA, suite, and test ID.
- Start and end timestamps.
- Timeout limit and applicable stage.
- Queue wait, setup, and execution durations.
- CPU/RAM/disk usage near the time of timeout.
- Dependency health and network errors.
- Attempt history and retry reasons.
- Remaining artifacts after the job was terminated.

Propagate deadlines down to child operations to prevent a single request or polling loop from exceeding the total time budget. For asynchronous tests, polling should have an explicit deadline rather than sleeping indefinitely. Cleanup needs its own reserved time window so it is not aborted prematurely after a test timeout.

## 17. Protecting Artifacts and Storage

Artifacts serve as evidence for investigation, but they also consume disk space and storage costs. Categorize them:

- Raw test reports and summaries.
- Debug logs.
- Screenshots, browser traces, and videos.
- Database dumps or fixture snapshots.
- Coverage and profiling outputs.
- Temporary files and build caches.

Set retention based on diagnostic value, audit requirements, and storage volume. Failing runs or release gates may be retained longer, but this policy must not fill runner workspaces. Upload artifacts to appropriate storage and clean up local copies after confirming upload success.

Do not store secrets, tokens, or sensitive personal data in artifacts. Redact information prior to upload and restrict read permissions according to policy.

## 18. Integrating Budgets into CI/CD

Budgets should be declared and reviewed as part of pipeline configuration:

- Assign resource profiles per suite.
- Enforce CPU/RAM/disk limits at supported runner/container layers.
- Set timeouts per test, suite, and job.
- Limit concurrency based on capacity and dependency quotas.
- Collect resource metrics alongside test reports.
- Alert when usage approaches budget limits.
- Block or isolate jobs exceeding hard limits per policy.
- Track budget changes through pull requests.
- Measure before and after changing runtimes, browsers, or test frameworks.
- Report budget violations and responsible owners.

Do not allow individual tests to set arbitrary resource limits. Use standardized profiles with owners and reviewed exceptions. If a suite requires a higher budget, document the justification, expiration date, and supporting data.

## 19. Runner Budget Example

Assume a runner has 4 CPU cores, 8 GiB RAM, and 40 GiB ephemeral disk. The team reserves 20% for the host, agent, and load fluctuations. Each integration job is expected to require 1.5 cores, 2 GiB RAM, and 5 GiB disk.

| Resource | Total | Allocated to Tests (80%) | Per Job | Estimated Capacity |
| --- | ---: | ---: | ---: | ---: |
| CPU | 4 cores | 3.2 cores | 1.5 cores | 2 jobs |
| RAM | 8 GiB | 6.4 GiB | 2 GiB | 3 jobs |
| Disk | 40 GiB | 32 GiB | 5 GiB | 6 jobs |

CPU is the smallest bottleneck, so initial concurrency must not exceed 2 jobs. Before broad rollout, test at concurrency 1 and 2, measuring peak usage and duration. If CPU throttling or peak RAM increases sharply, recalibrate the profile or concurrency.

This example does not yet account for database, network, and supporting service quotas. If the database can only handle two concurrent integration jobs, dependency quotas also cap concurrency at 2. If the quota only allows one job, effective concurrency must be 1.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting RAM equal to heap size | Native memory and child processes trigger OOM | Leave headroom and measure container peaks |
| Using one timeout for all suites | Valid tests time out or hung tests hold runners | Set timeouts by tier and stage |
| Scaling workers based only on CPU count | RAM or dependencies get overloaded | Calculate capacity by the smallest bottleneck |
| Not measuring temporary disk | Jobs fail while writing reports or databases | Track workspace, temp, and artifacts |
| Retrying OOM jobs repeatedly | Increases load and leaves leaks unresolved | Investigate peak memory and processes |
| Using averages instead of peaks | Misses spikes that kill jobs | Track peaks and percentiles |
| Setting CPU limits too low | Throttling prolongs duration | Compare quotas, CPU time, and wall-clock time |
| Deleting all artifacts on job failure | Loses investigation evidence | Retain based on status and diagnostic value |
| Running load tests on shared PR runners | Skews metrics and impacts other jobs | Separate pools or schedules |
| Setting budgets without owners | Thresholds quickly become outdated | Assign owners and review periodically |

## 21. Resource Budget Management Checklist

- [ ] Define budgets at test, suite, job, runner, and dependency levels.
- [ ] Baseline CPU, RAM, disk, and duration on representative workloads.
- [ ] Track peak usage, percentiles, and variance across runs.
- [ ] Distinguish CPU time from wall-clock duration.
- [ ] Reserve RAM headroom for native memory and child processes.
- [ ] Enforce quotas for workspaces, temp, databases, and artifacts.
- [ ] Set separate timeouts for test cases, suites, jobs, and pipelines.
- [ ] Calculate concurrency based on CPU, RAM, disk, and dependency quotas.
- [ ] Isolate data, processes, volumes, and namespaces between runs.
- [ ] Measure the impact of parallelism on duration and flaky rate.
- [ ] Maintain dashboards and alerts for throttling, OOM, disk pressure, and timeouts.
- [ ] Classify budget violations by root cause.
- [ ] Retain needed artifacts and clean up temporary data according to lifecycle.
- [ ] Version budget profiles and review exceptions.
- [ ] Re-verify budgets after changing runtimes, frameworks, test data, or runners.

Managing CPU, RAM, storage, and execution duration budgets helps test suites use resources predictably, reduces contention, and produces stable results. When budgets are derived from baselines, allocated by suite characteristics, concurrency-capped by the smallest resource constraint, monitored via peak usage, and enforced with CI/CD guardrails, teams can keep feedback times on target without sacrificing test coverage or losing test evidence.