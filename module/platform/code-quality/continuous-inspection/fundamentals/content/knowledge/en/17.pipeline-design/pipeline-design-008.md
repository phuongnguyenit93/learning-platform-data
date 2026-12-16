# Timeouts, Cancelling Obsolete Runs, and Concurrency Control

Continuous inspection pipelines often trigger repeatedly as developers push new commits, update pull requests, or rerun jobs. If every trigger runs to completion, analyses can overlap and waste runners and scanner capacity. An older run can also finish after a newer run and update the pull request with status that no longer corresponds to the current commit.

Pipeline design needs to control three related concerns:

- **Timeout:** bounding wait and execution times so a hung step does not consume resources indefinitely.
- **Cancellation/supersession:** stopping a run that is no longer needed, such as an older run on the same pull request when a new commit arrives.
- **Concurrency control:** deciding which runs may execute in parallel, which must queue, or which require locks to protect shared resources.

These mechanisms must work together. Timeouts alone do not fix race conditions; cancelling a run does not guarantee every child process stopped; concurrency limits do not ensure older results will not overwrite newer ones. Well-designed pipelines manage run lifecycles, isolate data, and verify revisions before publishing results.

## 1. Understanding the Core Concepts

| Concept | Meaning | Example in Continuous Inspection |
|---|---|---|
| Timeout | Time limit for a step, job, or entire pipeline. | Abort the scanner step if it fails to return results within budget. |
| Cancellation | Request to stop an active run. | User cancels a run or a pipeline is superseded by a newer run. |
| Supersession | A newer run renders an older run no longer authoritative. | A new commit is pushed to the same pull request. |
| Concurrency | Number of runs/jobs permitted to execute simultaneously. | Running independent tests and analyses across multiple runners. |
| Serialization | Queueing so only one run in a resource group executes at a time. | Two jobs prevented from writing to a shared analysis environment concurrently. |
| Stale result | Result belonging to an old revision or no longer reflecting current state. | Analysis of commit A finishes after the pull request moved to commit B. |
| Idempotency | Repeating the same operation causes no unintended duplicate effects. | Uploading a report keyed by project and commit. |

A timeout is a time bound, not an error-fixing mechanism. Cancellation is a stop request, not a guarantee that prior side effects are rolled back. Concurrency limits regulate load; they do not guarantee completion order. Stale-result protection must be implemented explicitly at the publishing step.

## 2. Why Pipelines Must Control Obsolete Runs and Concurrency

A pull request can receive rapid updates. Suppose commit A starts tests and scanning; meanwhile the developer pushes commit B, then commit C. If all three runs continue executing:

- Three runners build and instrument the same project concurrently, increasing queue waits and costs.
- The scanner receives multiple reports for the same pull request, confusing status displays.
- Run A can finish after run C and post outdated status onto the pull request.
- Jobs can overwrite report files, caches, or build directories if they share paths.
- A job holding a lock too long blocks newer jobs.
- Operations like deploying, updating quality profiles, or modifying shared configs can collide.

Not every old run should be cancelled. Release runs, nightly scans, or compliance checks may need to finish even if new commits arrive. Cancellation policies must distinguish replaceable runs from runs that must be preserved.

## 3. Designing Budget-Based Timeouts

Do not pick arbitrary timeouts just to fail jobs quickly. Estimate stage durations from pipeline history, project size, runner load, and external service latency.

### 3.1. Distinguishing Timeout Layers

| Timeout Layer | Scope | Example |
|---|---|---|
| Queue timeout | Time a run waits for a runner or resource. | Job waits too long for an available runner. |
| Step timeout | A single command or step. | Dependency download or scanner command hangs. |
| Job timeout | All steps within a job. | Build, test, and reporting inside a quality job. |
| Pipeline/workflow timeout | Entire chain of jobs and dependencies. | Pull request checks fail to finish within the team's limit. |
| External operation timeout | Calls to external systems. | Waiting for the scanner server to process an analysis or API response. |
| Lock acquisition timeout | Time spent waiting to acquire a resource lock. | Waiting for a shared integration test environment held by another job. |

An overall limit must accommodate step execution, runner startup, and headroom for report collection. If a job's timeout is shorter than a mandatory step, the run will fail even if the overall pipeline still has budget.

### 3.2. Allocating Budgets by Stage

For example, a quality pipeline might divide its budget into:

| Stage | Activities | How to Set Limit |
|---|---|---|
| Checkout and setup | Fetch exact revision, install tools, restore cache. | Based on normal repository and dependency download times. |
| Build | Compile source and generated code. | Based on module size and build variance. |
| Tests | Unit/integration tests and coverage generation. | Based on historical test runtime with buffer for slow tests. |
| Static analysis | Scanner reading source, bytecode, and reports. | Based on project size, language, and scanner runtime. |
| Wait for server | Wait for server analysis and quality gate response. | Use a dedicated timeout for polling operations. |
| Publish status | Update checks/reports for the exact commit. | Short, with bounded retries and revision verification. |

Illustrative budget: 8 min build, 12 min tests, 7 min scan, 4 min server wait, and 4 min headroom. These numbers only demonstrate allocation; projects must calibrate using real metrics.

### 3.3. Adding Headroom to Timeouts

If a job normally finishes in 10 minutes, setting a 10-minute timeout turns normal variance into false failures. Inspect runtime percentiles such as p90 or p95 and add reasonable headroom. Track queue time separately from execution time to know whether delays stem from runner scarcity or longer workloads.

Overly long timeouts also carry costs: runners stay occupied, pull requests wait longer, and hung runs go unnoticed. Consider alerting when duration exceeds normal baselines before hitting the hard timeout.

### 3.4. Timeouts on Asynchronous Operations

Some scanners upload reports first and process on the server afterward. A successful upload command does not mean analysis finished or the quality gate was computed. The pipeline must:

1. Capture the analysis/task ID returned by the scanner.
2. Poll that exact task ID with bounded intervals.
3. Stop polling when the task completes, fails, or times out.
4. Distinguish connection errors, processing states, and gate results.
5. Avoid creating duplicate analyses just because waiting timed out.

If waiting times out, record an unresolved result and surface the task ID for investigation. Never treat a timeout as a gate pass.

## 4. Cancelling Runs Properly

Cancellation typically starts from an event: a user clicks cancel, a pull request closes, a new commit supersedes an old one, or a pipeline hits a stop condition. A proper cancellation sequence should:

1. Mark the run as no longer continuing.
2. Stop scheduling new jobs and skip downstream dependent steps.
3. Send termination signals to the main process and child processes.
4. Allow bounded time for cleanup.
5. Force-terminate lingering processes per runner mechanism.
6. Record cancelled/superseded status and release resources.

### 4.1. Stopping Child Processes

A build or test command can spawn many child processes. Killing only the parent shell can leave compilers, test runners, or scanners running. Runners and scripts should manage process trees or process groups as supported by the platform.

On Unix-like systems, termination typically sends SIGTERM first, allows cleanup, and follows with SIGKILL if processes ignore it. On Windows, process-tree termination differs and depends on the runner and shell. Do not assume identical signal semantics across all operating systems.

Scripts handling cancellation signals should:

- Stop writing new files or artifacts.
- Close file handles and network connections.
- Terminate child processes.
- Log the termination reason.
- Clean temporary directories belonging solely to the current run.

Cleanup must be time-bounded. If cleanup hangs, the runner must still terminate the job under the overall timeout.

### 4.2. Cancellation Is Not Rollback

If a run already uploaded reports to the scanner server, posted comments, updated external statuses, or modified shared environments, killing local processes does not undo those side effects. Design operations to be inspectable and compensatable:

- Tag every side effect with run ID and commit SHA.
- Use conditional update APIs where supported.
- Avoid publishing results before confirming analysis completion.
- Provide explicit cleanup/compensation steps for temporary resources.
- Keep audit logs showing which effects occurred before cancellation.

For instance, run A may have uploaded its report right before being cancelled. The server might still complete analysis A. Newer run B must be recorded as the authoritative revision; cancelling A does not guarantee the server deletes A's results.

## 5. Cancelling Older Runs on New Commits

For pull request checks, a common strategy is "latest commit wins": only the latest commit's run is authoritative for current status. When a new commit arrives, older runs on the same pull request can be cancelled to save resources.

### 5.1. Choosing the Right Concurrency Group

Concurrency groups should scope replaceable runs, usually by pull request ID or branch/workflow. Never put all branches into one global group if that forces unrelated pull requests to queue behind one another.

Conceptual example:

~~~yaml
concurrency:
  group: quality-check-PULL_REQUEST_ID
  cancel-superseded: true
~~~

This is illustrative configuration, not portable syntax across CI providers. Platforms variously call this feature concurrency groups, cancel-in-progress, or auto-cancel redundant runs. Verify your platform's exact semantics.

### 5.2. When Not to Use Latest-Wins

Do not auto-cancel when each run represents independent work whose outputs must be retained:

- Nightly scans measuring trends that must finish on schedule.
- Release candidates needing version-bound artifacts and test evidence.
- Compliance or audit checks requiring complete records for every run.
- Migrations or environment-mutating tasks that cannot safely abort mid-way.
- Benchmark aggregation jobs needing data across every revision in a test set.

Separate concurrency groups by workflow type: pull request checks can use latest-wins, while release, scheduled, and audit runs follow dedicated policies.

### 5.3. Closing Pull Requests and Deleting Branches

When a pull request closes or a branch is deleted, active runs often lose their target. Pipelines should halt unnecessary jobs and avoid publishing checks onto non-existent targets. However, if a run is tearing down temporary environments, let cleanup complete within bounded time.

## 6. Preventing Stale Results from Overwriting Newer Results

Cancelling old runs reduces wasted work, yet it is not sufficient to guarantee accurate status. An older run can still finish on the server after cancellation was requested. Therefore, the publishing step must verify whether the run is still authorized to update status.

### 6.1. Binding Results to the Revision

Each analysis should carry at least:

- Project and branch/pull request.
- Analyzed commit SHA.
- Run ID or workflow execution ID.
- Scanner analysis/task ID.
- Start and completion timestamps.
- Scanner/profile version and source scope.
- Build, test, scan, and quality gate statuses.

When publishing results, read the current head SHA of the pull request or branch from SCM and compare it with the analyzed SHA. If they differ, mark the result stale or superseded and do not set it as the current status for the new revision.

### 6.2. Using Controlled Conditional Writes

If the status/check target supports conditional updates, publish only when the revision still matches and the run ID remains valid. Version numbers, generation counters, or fencing tokens can prevent old runs from writing after new runs.

Conceptual logic:

~~~text
When run starts:
  record commit_sha and run_generation

When analysis completes:
  read current head_sha
  read current generation of pull request

  if commit_sha != head_sha:
      mark run as stale
      do not publish result as current status

  if run_generation != current_generation:
      mark run as superseded
      do not publish

  if both still match:
      publish check for exact commit
~~~

Not every SCM or scanner API offers compare-and-set or fencing tokens. When unavailable, mitigate risk by publishing checks bound directly to the commit SHA and configuring branch protection to require checks for the current SHA. Verify the branch protection behavior of your platform.

### 6.3. Separating Run Status from Pull Request Status

An old run may finish cleanly on technical grounds yet no longer be the current result. Reports should distinguish:

- **Succeeded:** run finished and results are valid for the analyzed revision.
- **Failed:** a required step failed.
- **Timed out:** run exceeded its time budget.
- **Cancelled:** run was asked to stop.
- **Superseded/stale:** revision was replaced.
- **Skipped:** run did not need to execute per pipeline conditions.

Do not collapse cancelled, stale, and failed into a single status if the system can represent them separately. This tells reviewers whether a pull request needs a rerun or is simply awaiting a newer run.

## 7. Selecting a Concurrency Strategy

Not every job should be serial, nor should everything run in parallel. Classify jobs by dependencies and shared resources.

| Strategy | When to Use | Example |
|---|---|---|
| Serial | Jobs depend on prior outputs or require exclusive resource access. | Build first, then run scanner needing class files. |
| Parallel | Independent jobs that do not write to shared resources. | Unit tests for module A and module B in isolated workspaces. |
| Bounded parallel | Multiple jobs can run, but runners or services have capacity limits. | Run test matrix with at most N workers. |
| Queued by group | Runs share a single environment or resource. | Integration tests against a shared database instance. |
| Latest-wins | Newer run replaces older runs in the same scope. | New commit pushed to the same pull request. |
| Deduplication | Multiple triggers request identical work on the same revision. | Push and duplicate webhook for the same SHA need only one analysis. |

### 7.1. Splitting Jobs by Dependency

Example:

~~~text
Checkout
   |
   v
Build
   |
   +------------------+
   |                  |
   v                  v
Unit tests        Static checks
   |                  |
   v                  |
Coverage report ------+
          |
          v
   Full analysis
          |
          v
   Quality gate
          |
          v
   Publish result
~~~

In practice, some static checks can run in parallel with build or tests if they do not need outputs from those steps. Scanners needing bytecode or coverage reports must wait for those artifacts. Never parallelize blindly just for speed; verify inputs and outputs of every job.

### 7.2. Limiting Concurrent Jobs

Concurrency limits can be enforced at several levels:

- Organization or runner pool.
- Repository.
- Workflow.
- Job or matrix.
- Scanner service or database.
- Integration test environment.

If many pull requests run concurrently, use queues or job limits. Monitor queue time to ensure limits do not excessively slow feedback. Increasing concurrency does not always increase throughput if jobs contend for CPU, memory, I/O, or scanner capacity.

## 8. Locking Shared Resources and Avoiding Race Conditions

Some steps require exclusive access to a resource:

- A shared integration test database.
- A staging or sandbox environment.
- A shared build/output directory.
- A project key or rate-limited scanner analysis slot.
- A cache whose updates are unsafe under concurrent writers.
- A deployment or quality profile update operation.

In these cases, use appropriate locks or queues. Locks must track an owner, expiration time, and release mechanism when runs are cancelled or runners disconnect.

### 8.1. Leases and Fencing on Locks

A lease lock automatically expires after a set duration if the owner fails to renew it. Heartbeats help prove the owner is alive. However, lease expiration does not guarantee the old process stopped; a stalled process can wake up after losing connectivity.

A fencing token is a monotonically increasing version number granted upon acquiring the lock. The protected resource accepts requests only with the latest token, preventing a late-waking old owner from overwriting a new owner's work. This requires support from the resource guard itself; merely logging a token is insufficient.

### 8.2. Avoid Holding Locks Too Long

Lock only the critical section requiring exclusive access. Never hold a lock while downloading dependencies, waiting on a scanner, or running unrelated tests. If a job waits extensively, acquire the lock right before the critical section and release it immediately after.

Always implement cleanup on normal exit, failure, or cancellation. Locks must also have a TTL/lease to avoid permanent deadlocks if a runner crashes.

### 8.3. Never Share One Output Directory Across Runs

Every run should use an isolated workspace and artifact directory—for example, keyed by run ID and commit SHA. If multiple jobs write to the same `coverage.xml` or build directory, reports get mixed or overwritten.

Merge artifacts only inside a controlled aggregation step after verifying all artifacts belong to the same revision and configuration.

## 9. Isolating Artifacts, Caches, and Analysis State

Safe concurrency relies on keeping data from separate runs strictly isolated.

### 9.1. Artifacts

Artifacts should carry metadata:

- Repository/project.
- Commit SHA.
- Run ID.
- Job and artifact type.
- Tool version and relevant configuration.
- Creation timestamp.

Never rely on fixed filenames as unique identifiers when multiple runs can upload concurrently. Upon downloading an artifact, verify it belongs to the exact run and revision.

### 9.2. Caches

Caches reduce dependency download and build times, but must never serve as storage for analysis results that another run could overwrite. Cache keys should factor in OS, runtime/toolchain, lockfiles, and configurations that alter cached contents.

If a cache allows concurrent writers, understand its update and consistency semantics. Consider read-only caches for parallel jobs, updating caches only in a single controlled step. Never substitute a stale cache for a mandatory current-revision artifact.

### 9.3. Scanner Tasks and Project State

A scanner server may process multiple asynchronous analyses for the same project. Attach task ID, commit SHA, and branch/pull request metadata for traceability. If the server retains only a single "latest" state per project, verify processing order and branch-analysis isolation before enabling concurrent runs.

Never assume the last uploaded task will always finish or display last. Asynchronous processing durations vary. Publishing must rely on revision and task identity rather than upload order.

## 10. Safe Retries on Timeouts or Transient Errors

Retries help recover from network glitches, temporary runner unavailability, or transient external service errors. Yet retries are not a cure-all.

### 10.1. Retry Only Recoverable Errors

| Error Type | Recommended Policy |
|---|---|
| Transient network error, HTTP 5xx, or service unavailable | Bounded retry with backoff. |
| Rate limit | Honor service-provided retry window if present. |
| Runner lost before producing side effects | Safe to rerun job if inputs reproduce cleanly. |
| Deterministic compile or test error | Do not keep retrying; fix code or configuration. |
| Quality gate fail | Do not retry as an infrastructure error; fix findings or gate conditions. |
| Cancelled due to newer superseding run | Do not automatically retry the old run. |
| Timeout after a side-effecting call | Verify operation status before retrying. |

### 10.2. Using Backoff and Attempt Limits

Retries need a maximum count and increasing wait delays (exponential backoff), ideally with jitter so concurrent jobs do not retry in lockstep. Respect `Retry-After` or service guidance when provided.

Total retry duration must fit inside the timeout budget. If each attempt has a timeout longer than the job's remaining time, the pipeline will overshoot limits or be abruptly killed by the runner.

### 10.3. Ensuring Idempotency

If an upload or publish step can produce duplicate effects, supply an idempotency key derived from project, commit SHA, and operation type if supported by the API. Otherwise, check current state before resending.

For example, a report upload request times out after the server already received the payload. Blindly retrying creates a duplicate analysis. Query the task ID or upload status before resending.

## 11. Conceptual Pipeline Example

The example below illustrates combining timeouts, concurrency, cancellation, and stale-result guards. This is not runnable syntax for any specific CI provider; translate field names and semantics to your platform.

~~~yaml
workflow:
  name: continuous-inspection

  concurrency:
    group: pr-quality-PULL_REQUEST_ID
    cancel-superseded-runs: true
    max-parallel: 1

  timeout:
    workflow-minutes: 40
    cleanup-grace-minutes: 2

  jobs:
    build:
      timeout-minutes: 10
      workspace: isolated-by-run

    tests:
      needs: [build]
      timeout-minutes: 15
      parallel-matrix:
        max-workers: 3
      artifact:
        name: coverage-RUN_ID-COMMIT_SHA

    analysis:
      needs: [build, tests]
      timeout-minutes: 8
      input-revision: COMMIT_SHA
      wait-for-server:
        timeout-minutes: 4
        poll-interval-seconds: 10

    publish:
      needs: [analysis]
      timeout-minutes: 2
      guard:
        current-pull-request-head-must-equal: COMMIT_SHA
        run-must-not-be-superseded: true
~~~

Key takeaways from this example:

- Runs on the same pull request supersede older runs.
- Individual jobs have dedicated timeouts and the workflow has an overall cap.
- Test matrix caps maximum parallel workers.
- Workspaces and artifacts are isolated per run/revision.
- Analysis waits on the server with a bounded timeout.
- Publish checks both current commit and superseded state.

Not every platform supports run cancellation, concurrency groups, matrices, or publish conditions identically. When a CI provider lacks native support, implement guards via scripts/APIs or move publishing into a final revision-checking job.

## 12. Observing and Measuring Effectiveness

To verify whether timeouts and concurrency controls help or hinder, track:

- Total pipeline duration and per-job duration.
- Queue wait time vs. actual execution time.
- Timeout rate by step.
- Count of runs cancelled due to supersession.
- Count of manually cancelled runs.
- Count of stale results detected and blocked from publishing.
- Retry count and post-retry success rate.
- Lock wait duration and lock timeout count.
- Job failure rate due to resource exhaustion.
- Missing or revision-mismatched artifacts.

Categorize timeout causes: scarce runners, slow dependency downloads, hung tests, slow scanner processing, or overly short server polling limits. Raising timeouts without diagnosing root causes hides hangs and performance regressions.

Each run's log should include run ID, commit SHA, branch/pull request, job ID, start/end timestamps, timeout limits, cancellation reason, and external task ID. When superseded, log which newer run replaced it if available.

## 13. Common Design Mistakes

**Setting only a workflow-level timeout:** one hung step consumes the entire budget without clear bounds. Set timeouts per critical step and job.

**Setting timeouts too close to average runtime:** normal variance triggers random failures. Use runtime percentiles plus headroom.

**Killing parent shell while leaving child processes running:** compilers or scanners keep burning runner resources. Manage process trees and cleanup.

**Assuming cancellation rolls back side effects:** uploaded reports or published statuses may persist. Bind operations to run IDs and design compensations.

**Cancelling all runs on every new commit:** nightly, release, or audit runs lose required evidence. Apply latest-wins only to replaceable run groups.

**Skipping revision checks before publishing:** an older run writes stale status onto a newer pull request head. Use commit SHA and run-generation guards.

**Running all jobs in parallel:** jobs contend for resources or overwrite shared artifacts. Map dependencies, cap concurrency, and isolate workspaces.

**Using locks without leases:** a crashed runner leaves a resource locked forever. Use TTL/leases, cleanup, and fencing where supported.

**Retrying logic or quality gate errors:** rerunning produces identical failures and wastes capacity. Retry only transient failures.

**Retrying non-idempotent operations:** uploads or publishes create duplicate records. Check state and use idempotency keys.

**Sharing artifacts/caches across concurrent runs:** reports get mixed or overwritten. Key artifacts by run and revision.

**Treating successful upload as gate passed:** the scanner server may still be processing or the gate may fail. Wait for the exact analysis task and read its terminal status.

## 14. Checklist for Timeouts, Cancellation, and Concurrency

- [ ] Separate timeouts configured for queue, steps, jobs, and workflow as needed.
- [ ] Timeout budgets reflect actual durations with headroom.
- [ ] Asynchronous operations use task IDs, polling intervals, and wait limits.
- [ ] Timeouts are distinguished from build/test failures and quality gate failures.
- [ ] Cancellation terminates child processes and performs bounded cleanup.
- [ ] External side effects triggered prior to cancellation are traceable.
- [ ] Latest-wins applies only to replaceable runs within the same scope.
- [ ] Release, scheduled, and audit runs have dedicated concurrency policies.
- [ ] Each run uses an isolated workspace and artifacts keyed by run ID/commit SHA.
- [ ] Parallel jobs share data only via identified artifacts and explicit aggregation.
- [ ] Exclusive resources are protected by appropriate queues/locks.
- [ ] Locks include leases/TTL and mechanisms preventing stale owners from overwriting newer owners when needed.
- [ ] Publish verifies commit SHA and run validity.
- [ ] Stale results cannot become the final status of a newer pull request.
- [ ] Retries target only transient errors with bounded counts and backoff.
- [ ] Side-effecting operations have idempotency or pre-retry state checks.
- [ ] Logs and metrics capture timeouts, cancellations, supersessions, and lock waits.

Timeouts bound execution duration; cancellation halts unneeded work; concurrency control regulates capacity and protects shared state. Combined with isolated workspaces, safe retries, and pre-publish revision checks, a continuous inspection pipeline delivers rapid feedback while keeping results accurately tied to the commit under evaluation.
