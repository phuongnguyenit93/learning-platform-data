# Measuring Build, Test, Analysis, Data Transfer, and Wait Times

Continuous quality assessment needs to provide feedback fast enough for developers to fix issues while working. A pipeline may build very fast yet spend many minutes running tests; a scanner may finish analyzing on the runner while the report waits to be uploaded to the server; the server may receive the report quickly yet queue it for a long time before evaluating the Quality Gate. If a team only looks at total pipeline duration, they will not know which stage is slowing down feedback.

To improve performance, you need to separately measure build, test, analysis, data transfer, and wait times; distinguish execution time from wait time; then identify the critical path and optimize bottlenecks based on data. The goal is to shorten feedback time while preserving the reliability of tests, findings, coverage, and the Quality Gate.

## 1. Understanding Pipeline Time Properly

Pipeline time is not simply the sum of command durations. A CI run can include time waiting for a runner, job execution time, artifact transfer time, server processing wait time, and time waiting for the SCM system to update status.

Key concepts to distinguish:

- **Queue time:** time a job/pipeline spends waiting for a runner or execution resources.
- **Execution time:** time a job or tool is actually running.
- **Wall-clock duration:** actual elapsed time from start to finish, including waiting.
- **CPU time:** actual CPU time used by the process; this can be lower than wall-clock time if the process waits on I/O or resources.
- **Transfer time:** time spent packaging, uploading, downloading, and extracting artifacts/reports.
- **Server processing time:** time the platform spends receiving and processing the report, computing measures, and evaluating the Quality Gate.
- **End-to-end feedback time:** time from when a commit/PR is submitted until the developer receives the final result.

For example, a scanner job has a wall-clock duration of 7 minutes but a CPU time of only 2 minutes. The remainder may be JVM startup, plugin downloads, network waits, report uploads, or waiting on the server. Simply adding more CPU to the runner will not necessarily improve all of this time.

## 2. Dividing the Pipeline into Measurable Stages

Consistent measurement milestones should be defined so that every run can be compared.

| Stage | Start/End Points | Data to Collect |
|---|---|---|
| Checkout/prepare | Start of checkout until source and toolchain are ready | Queue time, clone/fetch time, cache restore, JDK setup |
| Build | Start of compile/package until build completes | Wall-clock, CPU, cache hit/miss, compiler task duration |
| Test | Start of test runner until tests finish | Unit/integration duration, test count, retries, flaky/failure |
| Coverage/report generation | Start of instrumentation/aggregation until report is generated | Report generation time, size, file/line count |
| Static analysis | Scanner starts processing source until local analysis completes | Scanner duration, source files, rules, memory, CPU |
| Data transfer | Start of packaging/upload until server receives report | Payload size, upload/download duration, retries, network errors |
| Server processing | Server receives task until analysis completes | Queue duration, compute duration, task status |
| Quality Gate wait | CI starts waiting until final result is received | Wait time, poll count, webhook delay, timeout |
| PR feedback | Commit/PR is updated until check/annotation appears | End-to-end feedback duration |

Not every pipeline has separate steps for all of these. For example, a scanner may generate and upload the report within the same process; in that case, use log timestamps, scanner reports, or server telemetry to separate the times if the tool provides them.

### Measurement Milestones Diagram

```mermaid
flowchart TD
    A[Commit/PR updated] --> B[Queue and checkout]
    B --> C[Build]
    C --> D[Test]
    D --> E[Coverage and report]
    E --> F[Static analysis]
    F --> G[Package and upload]
    G --> H[Server queue]
    H --> I[Server processing]
    I --> J[Quality Gate]
    J --> K[PR check/feedback]
```

In real pipelines, build, lint, unit tests, and some scans can run in parallel. The diagram above illustrates the high-level data relationships; it does not mean every step must always run sequentially.

## 3. Measuring Time Properly

### Use Common Timestamps and Identifiers

Each run should have identifiers to correlate metrics:

- Pipeline/run ID.
- Job ID and stage.
- Repository/project.
- Commit SHA, branch, and PR ID.
- Analysis ID or task ID of the quality platform if available.
- Tool name and version.
- Start time, end time, and status.

Timestamps should be recorded in UTC or a timezone-aware format. When measuring durations within the same process, prefer a monotonic clock provided by the system or measurement tool, because the system clock may be synchronized or adjusted during execution.

Do not join logs solely by line order if jobs run in parallel or logs arrive late. Use run ID, job ID, commit SHA, and timestamps to correlate data.

### Measure Wall-Clock Instead of Only Summing CPU Time

Developers perceive waiting time from push to feedback. Therefore, wall-clock duration and end-to-end feedback time are usually more important than total CPU time. CPU time is still useful for finding resource-intensive steps, but it does not tell you whether the pipeline is waiting on runners, the network, or the server.

### Do Not Mix Timings from Different Runs

Do not take the build duration from one run, the test duration from another run, and the server processing time from another analysis and add them together into a hypothetical pipeline. Milestones must share the same run ID and revision. If a job is retried, keep both the initial run duration and the retry duration to understand the total experience.

## 4. Measuring Specific Stages

### 4.1. Checkout and Environment Preparation

Preparation time can include:

- Waiting for a runner.
- Cloning the repository and fetching Git history.
- Downloading or restoring dependency caches.
- Installing the JDK, SDK, build tool, or scanner.
- Pulling container images.
- Starting auxiliary services for integration tests.

If checkout accounts for most of the time, inspect repository size, shallow/full history, number of submodules, network, and caching. However, do not truncate Git history arbitrarily if the scanner requires blame, merge base, or PR analysis. Sufficient metadata must be preserved for accurate results.

### 4.2. Build

Measure compile, resource processing, code generation, packaging, and build tasks/plugins separately. Slow builds can be caused by:

- Dependency resolution or artifact downloads.
- Ineffective build cache.
- Compiling multiple modules even when only one module changed.
- Code generation or annotation processing.
- Plugins running multiple times or being misconfigured.
- CPU/RAM limits or excessive GC.
- Builds depending on the network or external services.

With Maven, you can use build/plugin timing logs or an appropriate profiler. With Gradle, Build Scan and task execution reports can help identify time-consuming tasks. Only enable profiling tools that comply with your organization's data policy; build scans may contain project metadata.

### 4.3. Testing

Tests are often a significant portion of feedback time. Separate:

- Unit tests.
- Integration tests.
- End-to-end tests.
- Tests that start services/containers.
- Retried tests or flaky tests.

Measure duration by suite, module, or class to find slow test groups. Also track test count, retry count, and flaky rate. A fast test suite that has to retry frequently can degrade p90 feedback time and reduce reliability.

Do not optimize by removing important tests from the required pipeline. You can split tests into a fast-feedback group and a deeper group, but keep the appropriate required conditions before merge/release.

### 4.4. Coverage and Report Generation

Coverage may require bytecode instrumentation, merging data from multiple test tasks, generating XML/HTML, and filtering sources. Measure test execution time separately from report generation time to pinpoint where the cost lies.

Check:

- Is the report being generated multiple times?
- Can multiple modules merge reports in parallel?
- Is a large HTML report being generated when CI only needs XML?
- Is the scanner accidentally reading a stale report from cache?
- Does the report match the commit SHA and source paths?

Do not skip required reports to save time if the Quality Gate needs coverage. If possible, generate only the format needed for CI and store detailed reports according to policy.

### 4.5. Static Analysis and Scanner

Analysis time depends on:

- Number of source files and codebase size.
- Languages, rule sets, and analyzer complexity.
- Bytecode or build metadata analysis.
- Number of enabled plugins and analyzers.
- Analyzer cache and warm/cold state.
- CPU, memory, I/O, and GC.
- Source/test/exclusion scope.

Record the scanner, analyzer, and Quality Profile versions for fair comparisons. Upgrading an analyzer can change execution time; it can also detect more issues, so an upgrade should not be evaluated by duration alone.

### 4.6. Data Transfer and Report Upload

Measure packaging, compression, upload, retry, and server receipt confirmation times. Large payloads may result from:

- Unnecessary HTML reports or logs.
- Artifacts uploaded repeatedly across multiple jobs.
- Too many generated or source files included in the report.
- The scanner re-uploading due to retries or connection errors.
- High latency or low bandwidth between runner and server.

Only strip data not needed for analysis and auditing. Do not drop findings, coverage, or required revision metadata just to make the payload smaller.

### 4.7. Server Processing and Quality Gate Wait

After the report is sent, the quality platform may place the analysis task into a queue and process it asynchronously. Wait time can include:

- Time the report waits in the queue.
- Time the Compute Engine or worker takes to process it.
- Time to update the database/measures/issues.
- Webhook delay or time between CI polling intervals.
- Time CI waits for the final Quality Gate status.

If the scanner finishes uploading quickly but the pipeline keeps waiting for a long time, analyze server queue and processing time instead of continuing to optimize the build. When multiple projects send reports to the server simultaneously, the queue can grow even if each individual analysis is lightweight.

## 5. Distinguishing Processing Time from Wait Time

A stage with high duration does not necessarily use a lot of CPU. Break time down into categories when tooling provides them:

| Time Type | Symptoms | Investigation Direction |
|---|---|---|
| Queue wait | Job or analysis task waits for resource allocation | Runner capacity, server worker concurrency, run schedule |
| CPU processing | High CPU usage while running | Algorithms, file count, rules, worker count, resources |
| I/O wait | Low CPU yet job is slow | Disk, filesystem, cache, artifact read/write |
| Network wait | Slow upload/download or retries | Bandwidth, DNS, proxy, TLS, registry/server location |
| Polling delay | Server finishes yet CI receives result late | Poll interval, webhook delivery, integration |
| Resource contention | Duration increases when many jobs run concurrently | CPU/RAM/IO contention, concurrency limit |

For example, if the server finishes analysis in 40 seconds but CI checks status only every 30 seconds, CI may detect the result late by nearly a full polling cycle. Adding server resources will not solve polling delay; use webhooks or an appropriate interval based on platform capabilities.

## 6. Computing the Critical Path When Jobs Run in Parallel

Pipelines often have multiple jobs running concurrently. Total pipeline time is not the sum of every job's duration.

Example:

```text
Checkout (1 minute)
    |
    +--> Build (4 minutes) --> Static analysis (3 minutes) --+
    |                                                        |
    +--> Unit tests (6 minutes) --> Coverage report (1 min)  +--> Upload (1 minute)
                                                             |
                                                             +--> Server wait (2 minutes)
```

In this example, build and unit tests run in parallel. The unit tests + coverage branch is longer than the build + analysis branch, so it governs when upload begins. Improving static analysis from 3 minutes to 2 minutes may not reduce end-to-end time if unit tests remain the longest branch.

### How to Identify the Critical Path

1. Collect the start/end time of each job and task.
2. Obtain the dependency relationships between jobs, not just their display order in the UI.
3. Calculate the duration along each dependency path.
4. Identify the path with the longest total duration to the final result.
5. Prioritize optimizing tasks on the critical path or reducing resource wait time.
6. Re-measure after changes because the critical path may shift to another branch.

If a job is waiting for a runner, optimizing code inside the job may not reduce pipeline time. If many independent jobs run sequentially due to unnecessary dependency configuration, changing the graph can yield much greater improvements than upgrading CPU.

## 7. Establishing a Baseline and Performance Metrics

You should not conclude a pipeline is "slow" from a single run. Builds can vary with cache state, runner load, PR size, test count, and server load.

Track:

- **Median (p50):** typical duration.
- **p90/p95:** experience on slower runs.
- **Maximum:** useful for spotting outliers, though sensitive to isolated incidents.
- **Queue time:** runner/server wait time.
- **Stage duration:** durations of build, test, analysis, upload, and gate wait.
- **End-to-end feedback time:** from push to final result on the PR.
- **Failure/retry rate:** rate of jobs that must rerun or fail due to infrastructure.
- **Resource usage:** CPU, memory, disk I/O, network, and GC when measurable.

### Baselines Must Compare Under Equivalent Conditions

When comparing before and after optimization, control or record:

- Same pipeline type (PR, main branch, release).
- Same module/source scope or adjusted for change size.
- Same JDK, build tool, scanner, and rule profile versions.
- Warm or cold cache state.
- Same runner type or explicitly note resource differences.
- Number of tests and reports.
- Server load and queue at run time.

If all conditions cannot be kept identical, collect enough samples and group them to avoid flawed comparisons.

### Example Baseline Table

The figures below only illustrate how to record metrics:

| Stage | p50 Before | p90 Before | p50 After | Notes |
|---|---:|---:|---:|---|
| Checkout/prepare | 1m 20s | 2m 10s | 1m 05s | Dependency cache more stable |
| Build | 3m 40s | 5m 00s | 3m 35s | No significant change |
| Unit test | 5m 10s | 7m 30s | 4m 20s | Split suite by module and ran in parallel |
| Coverage report | 55s | 1m 20s | 48s | Reduced unnecessary intermediate reports |
| Static analysis | 2m 30s | 3m 20s | 2m 25s | Analyzer cache kept stable |
| Upload | 35s | 1m 10s | 25s | Reduced redundant artifacts |
| Server queue/compute | 1m 40s | 4m 00s | 1m 30s | Queue decreased during peak hours |

Do not directly sum stage p50/p90 values if they run in parallel. End-to-end duration must be measured separately on each run.

## 8. Optimizing Checkout, Build, and Dependency Resolution

Measures to consider:

- Use Maven/Gradle Wrapper to avoid downloading different build tools each time.
- Cache dependencies by a key containing the wrapper, lockfile, and relevant configuration.
- Use a repository manager close to runners to reduce network latency.
- Avoid resolving dependencies repeatedly across multiple jobs if artifacts can be safely reused.
- Use a build cache when tasks are properly cacheable and cache keys reflect inputs.
- Build only necessary modules for fast feedback if dependency relationships are well understood.
- Separate code generation or heavy tasks so their durations can be observed independently.
- Allocate runner resources matching the actual workload profile.

### Cache Must Be Controlled

Stale caches or wrong keys can make results inconsistent. Cache keys should reflect influencing factors such as JDK, wrapper version, lockfile, plugin config, and OS when needed. Separate caches between trusted branches and fork PR pipelines if there is a risk of untrusted cache writes.

Caching is a speedup mechanism, not a guarantee of correct dependencies. Version pinning, dependency verification, and the ability to perform a clean build when the cache is cleared are still required.

## 9. Optimizing Testing Without Reducing Reliability

Tests are vital to protect changes. Optimization directions:

- Categorize unit, integration, and end-to-end tests.
- Run independent tests in parallel.
- Split large suites into balanced shards based on historical runtime.
- Eliminate redundant setup/teardown and reuse fixtures safely.
- Start test containers/services only as needed, avoiding unnecessary restarts.
- Find and fix flaky tests instead of retrying indefinitely.
- Run only relevant tests during fast feedback if dependency mapping is reliable enough.
- Still run full required tests at mandatory stages before merge/release.

Do not lower coverage thresholds, skip regression tests, or mark tests skipped just to shave minutes off the pipeline. Optimization must preserve or raise evidence quality.

## 10. Optimizing Static Analysis and Scanners

Approaches to try:

- Use a stable scanner/plugin version compatible with the build tool.
- Avoid analyzing the same source revision multiple times in the same pipeline if unnecessary.
- Ensure required bytecode and reports are generated before the scanner runs.
- Configure source/test/generated directories and exclusions accurately.
- Exclude auto-generated files or vendor code according to policy; do not exclude business code just because it has many findings.
- Leverage analyzer caching when supported by the product and properly managed.
- Run independent scans in parallel with tests if there is no dependency, but aggregate only after all required reports are ready.
- Track duration by language, module, or analyzer to spot expensive rules/plugins.

### Full Analysis vs. PR Analysis

There can be differences between analyzing an entire branch and analyzing a PR/new code. Some platforms optimize PR analysis by focusing on changes while still needing history or baseline data from the main branch.

Do not disable periodic full analysis just because PR analysis is faster. Full analysis helps catch configuration changes, historical findings, and issues outside the diff. Design an appropriate schedule: fast feedback for PRs and full analysis periodically or before release.

## 11. Optimizing Report and Artifact Transfer

Measure payload size alongside upload duration to see whether the issue is data size or network.

Measures:

- Generate only the report formats needed by the scanner and audit.
- Avoid re-uploading the same artifacts across multiple stages.
- Compress large files if supported by the platform and compression cost is lower than transfer savings.
- Use storage/artifact registries close to runners and the server.
- Check DNS, proxy, TLS, and retries when uploads behave abnormally.
- Limit unnecessary debug logs, while keeping enough logs for diagnosis.
- Set retention policies for artifacts by purpose instead of keeping temporary files indefinitely.

Never shrink payloads by dropping required reports, findings, coverage, or revision metadata. If reports are missing, the Quality Gate becomes unreliable even if the pipeline runs faster.

## 12. Optimizing Server-Side Queues and Processing Time

When many pipelines submit reports concurrently, the quality platform may build up a queue. Distinguish queue time from compute time.

### If Queue Time Is High

- Check the number of analyses submitted concurrently.
- Review peak hours and pipeline schedules.
- Consider staggering periodic full analysis schedules.
- Check worker or concurrency limits by product/edition.
- Avoid submitting duplicate analyses for the same commit due to retries or duplicate job configs.

### If Compute Time Is High

- Check project size, file count, and enabled rules/analyzers.
- Inspect server logs or telemetry to identify expensive tasks.
- Check CPU, memory, garbage collection, and database according to deployment architecture.
- Evaluate plugins or new analyzer versions that alter the workload.
- Tune server configuration according to product documentation and actual load.

Do not add workers or server resources based on guesswork. Monitor queue depth, task duration, CPU/RAM, and errors before and after changes. A server with more workers but insufficient CPU or database capacity can increase contention.

## 13. Polling, Webhooks, and Waiting for the Quality Gate

If CI must wait for the analysis server to finish, the result-retrieval mechanism affects end-to-end time.

- **Polling:** CI periodically asks for status. Too long an interval delays feedback; too short creates unnecessary requests.
- **Webhook:** server notifies CI when the task completes. Endpoints must be secured, sources verified, and duplicate or out-of-order events handled.
- **Scanner wait mode:** scanner or integration waits for the Quality Gate via built-in mechanisms. Appropriate timeouts and compatible versions must be configured.

When choosing a mechanism, consider reliability, security, latency, and retryability. A timeout must not automatically become a pass. If the server has not returned a result, status should be displayed as pending/unknown or failure according to required check policy.

## 14. Example of Measuring Pipeline Stages

The following example illustrates recording timestamps and identifiers for each step. Specific variable syntax and commands must be adapted to your CI platform:

```bash
set -eu

echo "run_id=${CI_PIPELINE_ID:-local}"
echo "commit_sha=$(git rev-parse HEAD)"

date -u +"checkout_ready_at=%Y-%m-%dT%H:%M:%SZ"
./mvnw -B -DskipTests compile
date -u +"build_finished_at=%Y-%m-%dT%H:%M:%SZ"

./mvnw -B test
date -u +"tests_finished_at=%Y-%m-%dT%H:%M:%SZ"

./mvnw -B jacoco:report
date -u +"coverage_report_ready_at=%Y-%m-%dT%H:%M:%SZ"

./mvnw -B sonar:sonar
date -u +"scanner_command_finished_at=%Y-%m-%dT%H:%M:%SZ"
```

This is an illustrative example of raw timestamps, not the most accurate measurement method for all operating systems. `date` only records UTC milestones; to compute reliable durations, use CI timing or a monotonic clock in scripts. The example also splits compile/test/report commands for illustration, whereas real projects should avoid redundant builds and can use a single properly configured `verify` invocation.

### Example Metric Record

```json
{
  "run_id": "ci-4812",
  "commit_sha": "4a9c21e",
  "stages": {
    "checkout_seconds": 42,
    "build_seconds": 185,
    "unit_test_seconds": 310,
    "coverage_report_seconds": 18,
    "scanner_seconds": 146,
    "upload_seconds": 21,
    "server_queue_seconds": 35,
    "server_compute_seconds": 54,
    "quality_gate_wait_seconds": 12
  },
  "end_to_end_seconds": 487
}
```

These numbers are illustrative only. In practice, stages can run in parallel, so summing individual stage durations does not necessarily equal `end_to_end_seconds`. Record start/end timestamps and the dependency graph to compute the critical path.

## 15. Bottleneck Analysis Example

Suppose p90 end-to-end feedback time increased from 9 minutes to 15 minutes over two weeks. The team should not immediately increase runner size. Break it down:

| Stage | Before | Current | Observations |
|---|---:|---:|---|
| Runner queue | 30s | 2m 40s | Runners lack capacity at peak hours |
| Checkout/build | 2m 10s | 2m 20s | Relatively stable |
| Unit tests | 3m 30s | 4m 00s | Slight increase due to new tests |
| Scanner/upload | 1m 40s | 1m 55s | Slight increase |
| Server queue/compute | 1m 10s | 3m 20s | Server queue increased noticeably |
| PR status update | 40s | 45s | Stable |

The two main bottlenecks are the runner queue and the server queue. The team can analyze run schedules, concurrency, number of concurrently submitted jobs, and server load. Optimizing tests by 30 seconds may help, but it will not address most of the 6-minute increase.

After tuning, re-measure the same pipeline group and monitor p50/p90, queue depth, failure rate, and result quality. If duration drops while reports are missing or the gate is no longer awaited, that is not a valid improvement.

## 16. Mistakes When Optimizing Inspection Performance

| Mistake | Consequence | Proper Approach |
|---|---|---|
| Looking only at total pipeline time | Cannot tell which stage causes the slowdown | Measure each stage and queue/wait separately |
| Summing durations of parallel jobs | Misestimates end-to-end time | Use dependency graph and critical path |
| Measuring only once | Skewed by cache, runner load, and outliers | Track p50/p90 across multiple runs |
| Increasing CPU before measuring | Raises cost without solving network/queue issues | Classify CPU, I/O, network, and wait times |
| Disabling tests or rules to run fast | Loses evidence and degrades quality | Safely optimize execution, caching, and concurrency |
| Using uncontrolled caching | May use stale artifacts or wrong revisions | Clear cache keys, verification, and clean builds |
| Shrinking reports by dropping coverage/findings | Quality Gate lacks data | Cut redundant files while keeping required reports |
| Polling the server too frequently | Increases load without noticeably reducing latency | Use webhooks or reasonable intervals |
| Adding server workers without measuring load | May create CPU/database contention | Measure queue depth and compute resources first |
| Comparing runs under different conditions | Wrong optimization conclusions | Standardize runner, tool versions, scope, and cache state |

## 17. Pipeline Measurement and Optimization Checklist

- [ ] Have run ID, commit SHA, branch/PR, and analysis ID to correlate data.
- [ ] Measure queue time and execution time separately.
- [ ] Measure build, test, coverage/report generation, and scanner separately.
- [ ] Measure upload/transfer time, payload size, and retries.
- [ ] Measure server queue, processing time, and Quality Gate wait.
- [ ] Measure end-to-end feedback time from push to final PR check.
- [ ] Use timezone-aware timestamps and appropriate clocks to compute durations.
- [ ] Maintain p50/p90 baselines by pipeline type and change size.
- [ ] Identify the critical path when jobs run in parallel.
- [ ] Verify cache keys and correctness of reused artifacts.
- [ ] Preserve required tests, coverage, findings, and metadata during optimization.
- [ ] Distinguish polling delay from server processing delay.
- [ ] Measure queue depth and server resources before increasing concurrency.
- [ ] Re-run multiple times after changes and compare under equivalent conditions.
- [ ] Monitor failure rate, flaky tests, and report completeness alongside duration.

## Conclusion

To shorten Continuous Inspection feedback time, teams need to view the pipeline as a chain of measurable stages: prepare/checkout, build, test, coverage, static analysis, report transfer, server queue/processing, and Quality Gate wait. Separating wall-clock, CPU, queue, and network time helps pinpoint the true bottleneck; a dependency graph helps identify the critical path when jobs run in parallel. Once p50/p90 baselines and per-run/commit metadata are in place, teams can optimize caching, builds, tests, scanners, uploads, or server capacity based on evidence. Performance only truly improves when feedback time decreases while reports remain complete, results stay bound to the right revision, and mandatory quality checks continue to run.
