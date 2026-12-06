# Measuring Runner Queue Time, Execution Duration, and Critical Path Length

## Objectives

After this lesson, you will be able to measure runner queue time, job execution time, and pipeline completion time separately. You will know how to retrieve metrics from the UI or the Jobs API, read dependency graphs, calculate the critical path on a `needs` graph, and choose optimization actions based on the actual bottleneck.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Performance measurement helps answer three distinct questions: whether runners have enough capacity to pick up jobs, whether the build/test commands themselves run fast or slow, and which dependency chain determines when the pipeline finishes. If you lump these quantities into a single number, teams tend to add runners when the issue is in a script, or optimize a job that is not on the critical path.

## Three Time Intervals to Distinguish

For each job, distinguish between:

- **Runner queue time (`queued_duration`):** how long a job remains queued waiting to be picked up by a runner. This signals runner capacity, concurrent job count, runner tags, and load at execution time.
- **Execution time (job `duration`):** how long the runner actually executes the job, typically represented by `duration` or calculated from `started_at` to `finished_at`. This is where script overhead, dependency downloads, builds, tests, and artifact uploads show up.
- **Pipeline elapsed time:** the time from when the pipeline is created until it finishes. It is affected by job dependencies, runner queues, execution time, manual approvals, resource locks, and other wait steps.

```mermaid
flowchart LR
    A[Job is queued] -->|queued_duration| B[Runner picks up job]
    B -->|duration| C[Job finishes]
    C --> D[Dependent job can start]
```

`queued_duration` is not the entire time a pipeline waits on an earlier stage. A job may not yet be eligible to run because a dependency or stage has not finished; that orchestration wait is different from the time the job spends queued waiting for a runner. Therefore, also inspect `created_at`, `started_at`, job status, and the pipeline graph when analyzing.

For example: a job is created at 10:00, starts at 10:05, and finishes at 10:08. The API records `queued_duration` as 60 seconds and `duration` as 180 seconds. You should not conclude that the entire 5 minutes before start was runner queue time: the remainder may include waiting for dependencies or the moment the job became eligible to enter the queue.

## Reading Metrics in GitLab

In the project UI, open the pipeline you want to analyze, then inspect the pipeline graph and individual jobs. Depending on your GitLab version, the job page displays execution time, the selected runner, status, and logs. You can use pipeline details to identify:

- Which jobs run in parallel and which have to wait.
- Which jobs stay pending for a long time before starting.
- Which runner picked up each job.
- Which jobs have a long runtime or retry multiple times.
- Which manual jobs, blocked states, or deployment steps extend completion time.

Do not compare two pipelines solely by total duration if they differ in commit, pipeline source, runner, cache state, or job count. Compare runs with similar workloads and record the execution conditions.

## Retrieving Queued Duration and Duration via the Jobs API

GitLab's Jobs API returns useful fields such as `created_at`, `started_at`, `finished_at`, `duration`, `queued_duration`, `status`, `stage`, and runner information. The endpoint to list jobs for a pipeline looks like:

```text
GET /projects/:id/pipelines/:pipeline_id/jobs
```

Example of fetching the job list for the current pipeline using a read-only API token:

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${GITLAB_READ_API_TOKEN}" \
  "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/pipelines/${CI_PIPELINE_ID}/jobs?include_retried=true&per_page=100" \
  --output jobs.json
```

`GITLAB_READ_API_TOKEN` should be stored in an appropriate CI/CD variable with minimal read-API scope and must never be printed to logs. Do not run this token-collection example in pipelines from forks or untrusted code. For pipelines with more than 100 jobs, fetch subsequent pages following GitLab's pagination mechanism.

You can extract the key fields using `jq`:

```sh
jq -r '.[] | [
  .name,
  .stage,
  .status,
  (.queued_duration // 0),
  (.duration // 0),
  (.runner.description // "-"),
  ((.runner.tag_list // []) | join(","))
] | @tsv' jobs.json
```

The unit of `queued_duration` and `duration` in the Jobs API is seconds. Values may be null for jobs that have not started or have no completion time; do not replace null with 0 in statistical calculations if doing so skews the results. The `// 0` in the example above is only to keep table display tidy; for formal analysis, keep missing data separate.

The `include_retried=true` parameter retrieves retried attempts as well when supported by the API version. If you ignore retries, you may underestimate the actual time and resources consumed. Separate first job attempts from retry attempts in your reports.

## Measuring and Comparing Runner Wait

Do not look only at the average. Some jobs may usually start immediately but occasionally wait a long time when runners are busy. Track at least:

- Median (P50): typical queue time.
- P90/P95: queue time during slower runs.
- Maximum: worst case, which should be reviewed but may be skewed by an isolated incident.
- Percentage of jobs whose `queued_duration` exceeds a target threshold.
- Number of concurrently pending jobs and number of online/available runners during the same window.

Group metrics by runner description/tag, executor, job type, project, pipeline source, and time of day. If all jobs using the `linux-small` tag wait a long time during peak hours, that runner pool may lack capacity. If only one job waits a long time while others start immediately, check that job's tags or runner restrictions before scaling the entire pool.

### Example Metric Reading

| Job | Runner tag | Queue (seconds) | Run (seconds) | Initial assessment |
| --- | --- | ---: | ---: | --- |
| `lint` | `linux-small` | 8 | 35 | Low queue, short script duration. |
| `unit_tests` | `linux-small` | 95 | 210 | Significant runner wait; tests also take considerable time. |
| `integration_tests` | `docker-medium` | 18 | 420 | Main bottleneck is in test execution. |
| `package` | `linux-small` | 12 | 75 | Not the slowest job. |

In this example, scaling up `linux-small` alone may reduce queue time for unit tests, but it will not solve the 420 seconds spent in integration tests. You need to look at both queue and execution times to choose the right remedy.

## Measuring Job Execution Time

Job execution time consists of several activities: preparing the executor, pulling the image, checking out source, restoring cache, downloading artifacts, installing dependencies, running commands, and uploading artifacts. `duration` tells you the total job duration, while the job trace shows which step consumes the time.

To find the root cause:

1. Split scripts into steps that log start/end timestamps.
2. Measure image pull, dependency installation, build, test, and upload separately.
3. Compare cache-hit runs against cache-miss runs.
4. Check whether artifacts are too large or uploaded/downloaded repeatedly.
5. Check retries, timeouts, and supporting services such as databases or registries.
6. Compare on the same runner/executor and the same workload type.

Example of timing steps in a shell script:

```sh
set -eu
date -u +"%Y-%m-%dT%H:%M:%SZ"
mvn --batch-mode -DskipTests dependency:go-offline
date -u +"%Y-%m-%dT%H:%M:%SZ"
mvn --batch-mode test
date -u +"%Y-%m-%dT%H:%M:%SZ"
```

These are simple log markers for cross-referencing the trace. In larger systems, use structured logs or timestamped metrics to aggregate across many pipelines. Avoid enabling shell tracing (`set -x`) when a job has access to secrets.

## What Is Critical Path Length?

A pipeline has jobs running in parallel as well as dependency relationships. The critical path is the dependency chain with the longest total duration, which determines the earliest time the pipeline can complete if not constrained by other resources.

Example pipeline with a DAG:

```mermaid
flowchart LR
    A[Build 3m] --> B[Lint 2m]
    A --> C[Integration tests 6m]
    B --> D[Package 2m]
    C --> D
    D --> E[Deploy 3m]
```

Build takes 3 minutes. Then lint and integration tests can run in parallel. Package starts only after both complete; deploy runs after package.

We have two paths:

- Build → Lint → Package → Deploy: 3 + 2 + 2 + 3 = 10 minutes.
- Build → Integration tests → Package → Deploy: 3 + 6 + 2 + 3 = 14 minutes.

The second path is the longest, so the critical path is 14 minutes. Reducing lint from 2 to 1 minute does not shorten the ideal pipeline duration because lint already finishes before integration tests. Reducing integration tests from 6 to 3 minutes brings the critical path down to 11 minutes, assuming other factors remain unchanged.

## Calculating the Critical Path on a `needs` DAG

For an acyclic dependency graph, you can compute the earliest finish time of each job in topological order:

1. For a job with no dependencies, the earliest start time is 0.
2. For a job with dependencies, the earliest start time equals the maximum earliest finish time among its dependencies.
3. The earliest finish time equals the earliest start time plus the job's duration.
4. The pipeline critical path is the maximum earliest finish time among the jobs required to complete the flow.

Formula:

\[
ES(j) = \max_{p \in pred(j)} EF(p), \qquad EF(j) = ES(j) + d(j)
\]

For initial jobs with no predecessors, by convention `ES = 0`. `d(j)` is the execution duration used to compute the ideal critical path; to model closer to actual wall-clock time, also analyze queue times and observed wait intervals.

### Stage Barriers and DAGs Using `needs`

By default, GitLab runs stages sequentially: jobs in a later stage wait for the entire previous stage to complete. This creates stage barriers that can slow down the pipeline even when a job only depends on one small job.

`needs` lets you declare direct dependencies and form a DAG so a job starts as soon as its required dependencies finish, rather than waiting for the whole previous stage. Example:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

lint:
  stage: test
  needs:
    - job: build_app
      artifacts: false
  script:
    - ./ci/lint.sh

unit_tests:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./ci/unit-tests.sh

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - ./ci/package.sh dist/
```

`lint` and `unit_tests` can run in parallel after `build_app`. `package_app` only needs to wait for build and unit tests; it does not need to wait for lint if project policy allows. If lint is a required quality gate, add it to `package_app`'s `needs` or ensure another stage/rule still blocks release when lint fails. Do not drop dependencies just to shorten the pipeline if doing so bypasses mandatory checks.

`needs:artifacts` controls downloading artifacts from a declared job. A job that only needs an ordering relationship can set `artifacts: false`; a job that needs output files sets `artifacts: true`. DAG design needs to express both control dependencies and data dependencies.

## Actual Critical Path Can Differ from the Ideal Critical Path

Summing durations on a DAG assumes resources are always available and jobs start immediately once dependencies finish. In practice:

- Runner queues can delay the start of a job on the critical path.
- Two parallel jobs can contend for CPU, memory, disk, or network.
- `resource_group` can make a deployment wait on another job using the same resource.
- Manual jobs or approvals introduce wait time outside execution duration.
- Stage barriers can force jobs to wait on jobs outside their minimal dependencies.
- Retries or flaky tests can lengthen a branch of the DAG.

Therefore, keep two perspectives:

- **Critical path by job duration:** shows which work is longest if resources are available.
- **Critical chain by actual elapsed time:** inspect start/finish timestamps, queue times, and wait intervals to see what actually makes the pipeline finish late.

If a job on the critical path has high `duration`, optimize the script/tests. If `queued_duration` is high, address runner capacity or scheduling. If jobs have low duration and low queue time yet the pipeline still drags on, check dependencies, stage barriers, manual gates, and resource locks.

## Distinguishing Pipeline Elapsed Time from Total Runner Time

Pipeline elapsed time is the wall-clock time from when the pipeline starts until it finishes. Total runner time is typically the sum of execution times across jobs, potentially including retries depending on how the reporting system calculates it.

The two quantities are not equal:

- Parallel jobs make total runner time greater than pipeline elapsed time.
- A pipeline can have long elapsed time due to dependency waits or manual approvals, even when total CPU time is small.
- Queue duration is time waiting for a runner; it is not CPU time.
- Retried jobs increase resource consumption, even if the pipeline ultimately shows a success status.

For example, three jobs running in parallel at 4 minutes each consume about 12 runner-minutes in total, yet take only about 4 wall-clock minutes if runner capacity is sufficient. Conversely, a 2-minute job waiting 20 minutes for manual approval can stretch the pipeline to roughly 22 minutes even though the runner only executes for 2 minutes.

## Estimating Runner Cost

Cost depends on your GitLab SaaS plan, compute minutes, runner types, machine configurations, and organizational billing model. Do not use a single unit price across all GitLab instances.

For self-managed runners, you can estimate resource consumption as:

\[
Runner\ usage \approx \sum_j (vCPU_j \times duration_j)
\]

and

\[
Memory\ usage \approx \sum_j (GiB_j \times duration_j)
\]

These are cumulative resource metrics, not an exact invoice. You must also factor in idle machine costs, autoscaling, storage, network, registry, and runner operations. For GitLab-hosted runners, check actual usage and limits against your instance's plan.

To reduce cost while maintaining quality:

- Avoid creating unnecessary jobs for changes that do not affect a component.
- Use cache for reusable dependencies, but do not use cache as the sole source of truth.
- Pass only the artifacts that downstream jobs need.
- Split tests into shards when the workload is large enough and can run independently.
- Choose small, version-pinned images and avoid reinstalling unnecessary tools.
- Tune runner autoscaling and concurrency to actual load.
- Avoid broad retries for script or test failures; retries increase both time and resource usage.

## Choosing Optimization Actions Based on Metrics

| Symptom | Possible bottleneck | Action to try |
| --- | --- | --- |
| High P95 queue across multiple jobs sharing a runner tag | Insufficient runner capacity or concurrency. | Increase concurrency in a controlled way, add runners/autoscaling, or allocate pools by workload. |
| Only one job has a high queue time | Overly restrictive tags, unsuitable runners, or job requires a special runner. | Check runner assignment, protected status, tags, and availability. |
| Low queue time but high job duration | Slow script, dependency download, tests, or artifacts. | Time each step, cache dependencies, remove redundant operations, optimize tests. |
| One test job dominates the critical path | Long or sequential test suite. | Shard tests, run in parallel, eliminate repeated setup while preserving required coverage. |
| Optimizing a job off the critical path does not speed up the pipeline | That work does not determine pipeline completion time. | Focus on the longest branch or actual wait intervals. |
| Later stage waits on unrelated jobs | Overly broad stage barrier. | Design an accurate `needs` DAG while keeping all required gates. |
| High pipeline elapsed time but low total runner time | Manual gates, dependency waits, or resource locks. | Measure wait time outside runners and inspect pipeline/job states. |
| Runner time increases due to many retries | Infrastructure errors, flaky tests, or overly broad retry policies. | Classify failure reasons, fix root causes, and limit retries. |

Do not optimize every job at once. Pick one bottleneck backed by data, change one factor, and re-compare on an equivalent workload. If you increase runner concurrency, monitor queue time, execution time, and CPU/memory utilization together to avoid shifting the bottleneck onto host resources.

## Establishing a Baseline and Tracking Trends

To evaluate whether changes are effective, record a baseline before modifying the pipeline:

- Pipeline ID, commit SHA, pipeline source, and branch/tag.
- Total elapsed time and pipeline status.
- `queued_duration`, `duration`, runner tag, and executor for each job.
- Job attempts, retries, canceled jobs, and manual waits.
- Cache hit/miss, artifact size, and image/dependency download counts if measurable.
- Critical path based on the DAG and job durations.

Compare P50/P95 across multiple runs of the same workload type rather than picking a single pipeline. Separate cold-cache and warm-cache pipelines; separate MR, branch, scheduled, and release pipelines; and separate runner pools so metrics do not get mixed together.

If possible, feed metrics into a time-series dashboard. Alert when P95 queue time or pipeline elapsed time exceeds agreed SLOs, setting thresholds based on the project's actual baseline.

## Hands-on Exercise

1. Choose a pipeline that includes build, lint, unit tests, integration tests, and packaging.
2. Record the pipeline elapsed time, each job's `queued_duration`, `duration`, runner tag, and retry count.
3. Use the Jobs API to fetch `jobs.json`; extract job name, stage, status, queue time, duration, and runner.
4. Draw the dependency DAG from stages and `needs`; identify parallel branches.
5. Sum the durations along each dependency path and find the critical path.
6. Compare the ideal critical path with actual timestamps; note queue times, manual gates, and resource waits.
7. If queue time is high, try adding capacity or adjusting runner tags; if execution time is high, measure and optimize scripts/tests.
8. If stage barriers slow down the pipeline, design `needs` so jobs start earlier while keeping required quality gates.
9. Re-run an equivalent workload and compare P50/P95 queue time, job duration, pipeline elapsed time, and runner time.
10. Document the changes, results, and cost trade-offs so the team can decide whether to keep the optimization.

Once complete, you will be able to pinpoint whether a pipeline is slow because of runners, execution work, or the dependency chain. Measuring each interval accurately and computing the critical path helps teams focus on what actually determines completion time while balancing speed against runner cost.
