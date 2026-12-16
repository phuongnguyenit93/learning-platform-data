# Session-Wide Timeouts and Cleanup on Job Cancellation

A reliability test job typically creates resources and side effects that outlive a single request: runners, containers, namespaces, temporary databases, test data, queues, network rules, fault injections, credentials, and background processes. If a job runs too long, is canceled by a user, or loses its CI runner connection, these resources can linger after the test session ends. An unremoved fault injection can affect the next run; an unreleased lock can block other pipelines; orphaned data and containers can exhaust environment capacity.

Therefore, test automation needs two paired mechanisms: **session-wide timeouts** to bound total time a job may run, and **controlled cleanup** to return the environment to a safe state when a job finishes, fails, times out, or is canceled. Cleanup must have its own time budget, be safe to re-run repeatedly, and have a fallback mechanism when the primary process can no longer execute.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLI/SLO, long-running testing, fault injection, failover, and post-incident recovery. In the Automation and CI chapter, it emphasizes designing job lifecycles, propagating deadlines and cancellations, handling race conditions, collecting evidence before tearing down resources, and verifying no residual effects remain after job cancellation.

## 1. What Is a Session-Wide Timeout?

A session-wide timeout limits the total duration of a run or job lifecycle, measured between a defined start marker and end condition. Upon expiration, the orchestrator signals the job to stop, transitions to cancellation and cleanup procedures, and records the final state.

Session-wide timeouts differ from per-operation timeouts:

- **Request timeout:** caps waiting time for a single request or dependency call.
- **Step timeout:** caps one pipeline step, such as building, deploying a test environment, or running a test suite.
- **Test-case timeout:** caps how long a single test case may execute.
- **Idle timeout:** cancels a session after a period of inactivity.
- **Session/job timeout:** caps total duration of a job or session across all declared lifecycle stages.

Individual test cases might stay within their own timeouts while the overall job still drags on due to queuing, setup, retries, waiting on dependencies, artifact uploads, or cleanup. A session-wide timeout prevents slow steps from accumulating into an unbounded session.

### 1.1. Defining Exact Start and End Markers

Before picking a timeout number, define which stages belong to "the entire session". A CI job may go through:

1. Creation and waiting for a runner.
2. Runner claiming the job and initializing the environment.
3. Checking out source, installing dependencies, and loading fixtures.
4. Starting dependent services and test data.
5. Running tests, fault injection, or workloads.
6. Executing permitted retries.
7. Collecting logs, metrics, traces, and artifacts.
8. Stopping processes, removing faults, deleting temporary resources, and releasing locks.
9. Recording final status and closing the session.

If the timeout starts only when tests begin, runner wait or setup delays escape the budget. If the timeout stops the moment the test process exits, cleanup escapes control. Explicitly state whether the timeout covers queue time, active execution, and teardown; CI systems define job duration differently.

A total time model can be expressed as:

\[
T_{session} = T_{queue} + T_{setup} + T_{execution} + T_{retry} + T_{artifact} + T_{cleanup}
\]

This is a budgeting breakdown. In practice, some stages overlap; reports must use actual timestamps and avoid double-counting parallel stages.

### 1.2. Distinguishing Deadlines from Per-Step Timeouts

A per-step timeout is usually a standalone maximum duration for that step. A session-wide deadline is a shared cutoff timestamp. If each step starts a fresh independent timeout without consulting the shared deadline, the chain can exceed total intended duration.

Example: a job has 6 steps, each with a 10-minute timeout. If each step takes 9 minutes, the job runs nearly 54 minutes despite a 30-minute session target. Each step must receive its own budget and check remaining session time before proceeding.

## 2. Budgeting Time for a Session

A reasonable timeout reflects workload and job goals rather than arbitrary guesses. Measure historical run durations, distinguish normal times from slow outliers, and reserve budget for mandatory stages.

Illustrative budget for a reliability job:

| Stage | Example Budget | Contents |
|---|---:|---|
| Queue/runner allocation | 3 minutes | Waiting for runner and resource allocation |
| Setup | 5 minutes | Checkout, fixture build, service startup |
| Test execution | 25 minutes | Workload, assertions, and fault injection |
| Retry/settlement | 4 minutes | Waiting for final outcomes and permitted retries |
| Evidence collection | 3 minutes | Collecting logs, metrics, traces, and manifests |
| Cleanup | 5 minutes | Removing faults, stopping processes, deleting resources, releasing locks |
| **Total** | **45 minutes** | Reference limit for illustrative session |

These numbers illustrate budget allocation only. Real durations depend on workload shape, dataset size, environment speed, and RTO/RPO targets under test.

### 2.1. Reserving a Dedicated Cleanup Budget

Never let test execution consume the entire budget before starting cleanup. With a 45-minute session deadline, set the execution deadline earlier to reserve teardown room. For instance, stop accepting new tests at minute 40, transition to cleanup, and allow up to 5 minutes to finish.

Cleanup also needs its own deadline. Unbounded cleanup hangs forever if an external service stops responding. Conversely, if cleanup is killed instantly when the session timeout fires, faults or orphaned resources stay behind. Therefore, orchestration must separate:

- Deadline for primary work.
- Grace period for cooperative shutdown and evidence capture.
- Bounded cleanup deadline.
- Independent janitor/reaper mechanism for resources left behind after job exit.

### 2.2. Propagating Deadlines to Child Steps

When a session starts, establish one shared deadline. Each step computes remaining time instead of resetting a full timeout. With 90 seconds left, a step should not start an operation requiring 3 minutes to finish.

Across multi-service systems, propagate deadlines or remaining time via request context. Subtract time already spent at prior hops and apply local bounds. Never inject a brand-new fixed timeout at each hop, as total duration multiplies across tiers.

Handle deadlines using a monotonic clock within a process so wall-clock jumps do not distort elapsed time. Over the network, pass absolute UTC deadlines or remaining budgets per contract; receivers must account for clock skew and never extend past the caller's deadline.

## 3. Session Timeouts and Cancellation Are Distinct Mechanisms

A timeout triggers shutdown when time budget expires. Cancellation is an explicit signal asking running work to stop early—triggered by a user clicking Cancel, a pipeline abort, a failed upstream stage, or a runner shutdown signal.

A job can be canceled before timing out. A job can also time out and have the system send a cancellation signal. Either way, execution code must follow a unified shutdown flow while preserving the true termination cause for reporting.

| Situation | Cause | Status to Record |
|---|---|---|
| Goal achieved and cleanup succeeded | Normal completion | `SUCCEEDED` |
| Assertion or test step failed | Test or system failure | `FAILED` |
| User/CI actively stopped run | Cancellation request | `CANCELLED` |
| Session deadline exceeded | Time budget exhausted | `TIMED_OUT` |
| Cleanup failed within grace period | Teardown error | Preserve primary cause and record `CLEANUP_FAILED` separately |
| Runner lost abruptly | Worker or host loss | `ABORTED/LOST` per platform convention, requires reconciliation |

Never turn `TIMED_OUT` into `CANCELLED` merely because the system enforces timeouts via cancellation signals. Termination cause must be stored separately from cleanup status so reliability dashboards and reports distinguish test failures, timeouts, manual cancellations, and uncleaned resources.

## 4. Cancellation Must Be Cooperative

Many runtimes cannot safely kill arbitrary work instantaneously. Cancellation is usually a signal checked by running code so it can exit at safe points.

Common mechanisms:

- Cancellation tokens or contexts passed to child tasks.
- Abort signals for requests, streams, or asynchronous APIs.
- Interrupts or process termination signals.
- Task cancellation within structured concurrency/task groups.
- Shutdown signals from CI runners or container orchestrators.

Code must check cancellation at sensible boundaries: before starting a new step, between batches, before retries, after a dependency returns, and before triggering the next side effect. A loop that ignores cancellation keeps running even after the session is canceled.

### 4.1. Propagating Cancellation to Child Tasks

If a job spawns multiple workers, processes, or parallel requests, cancellation must reach every task in the session. Do not stop only the parent process while child workers keep mutating data.

Structured concurrency binds child lifecycles to parent tasks: canceling the parent signals children and waits within a bounded window for them to finish. For external processes or remote services, use explicit signal propagation, credential revocation, or janitor resource tagging.

### 4.2. No Retries After Cancellation or Deadline

Retries help with transient errors, yet retrying after cancellation or deadline expiration prolongs the session and adds side effects. Before every retry, check:

- Has cancellation been requested?
- Is sufficient deadline remaining for the attempt and outcome handling?
- Is the operation idempotent or guarded by an idempotency key?
- Is the error in a retryable class?
- Could retrying pile load onto an already failing dependency?

If budget is exhausted, end the attempt and move to cleanup. Never start a new retry simply because an underlying client library auto-retries unaware of the session deadline.

## 5. Job Lifecycle Under Cancellation

A clear state model helps every component agree when to stop accepting new work and when cleanup finishes.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Runner claims job
    RUNNING --> SUCCEEDED: Work completed
    RUNNING --> FAILED: Unrecoverable failure
    RUNNING --> CANCEL_REQUESTED: User/CI requests cancel
    RUNNING --> TIMED_OUT: Session deadline expired
    CANCEL_REQUESTED --> CANCELLING: Stop accepting new work
    TIMED_OUT --> CANCELLING: Emit stop signal
    CANCELLING --> CLEANING: Primary tasks stopped or grace period expired
    SUCCEEDED --> CLEANING: Normal teardown
    FAILED --> CLEANING: Post-failure teardown
    CLEANING --> CANCELLED: Cancel and cleanup complete
    CLEANING --> TIMED_OUT: Timeout and cleanup complete
    CLEANING --> FINISHED: Success/failure and cleanup complete
    CLEANING --> CLEANUP_FAILED: Cleanup incomplete
    CLEANUP_FAILED --> RECONCILIATION: Queue resources for janitor
    RECONCILIATION --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
    FINISHED --> [*]
```

This diagram is a conceptual model. CI platforms may name states differently, yet primary work status and cleanup status must remain distinct. A canceled job does not mean all resources are freed.

### 5.1. Stopping Acceptance of New Work

Immediately upon receiving cancellation or timeout, the job should:

1. Mark the session stopping so no new test cases or batches start.
2. Stop scheduling new workers and retries.
3. Propagate cancellation to child tasks, requests, and processes.
4. Wait up to the grace period for in-flight operations to stop at safe points.
5. Record pending or unknown-state operations.
6. Collect minimal diagnostic evidence before teardown destroys it.

If the job is injecting faults, the first cleanup step is usually removing faults or triggering auto-expiration. Never leave network impairments, proxy rules, or dependency overrides active simply because the test process exited.

### 5.2. Handling In-Flight Transactions

Cancellation can arrive mid-commit or after a client timed out while the server kept processing. Never assume an operation failed just because the job was canceled. Query operation IDs / idempotency keys, await final states within bounds, or mark unresolved for reconciliation.

For operations with side effects, prefer:

- Explicit transaction boundaries.
- Idempotency keys and deduplication.
- Business compensation/rollback when distributed transactions crossed multiple steps.
- Persisted operation markers for reconciliation after runner loss.

Never wipe data during cleanup while operations may still be writing. Stop producers, wait for or fence workers, verify transaction state, and only then reset namespaces.

## 6. Cleanup Must Be Independent of Primary Work Cancellation

A common implementation bug is sharing the same cancellation context between test execution and cleanup. When timeout fires, the context cancels; cleanup operations using that context immediately fail with cancellation errors and never run.

Good design separates lifecycles:

- **Work context:** expires on job cancellation or timeout.
- **Cleanup context:** created upon entering teardown, with a short bounded deadline independent of work-context cancellation.
- **Janitor context:** run independently by a resource management service to handle leftover cleanup after runner loss.

The cleanup context must still be bounded. Never create a timeout-free context or allow infinite cleanup loops. If cleanup cannot complete within the grace period, record the failure and hand resources to supervised reconciliation.

Pseudocode example:

```text
function run_job(session_deadline, cancel_signal):
    work_context = context(deadline=session_deadline,
                           cancellation=cancel_signal)
    result = run_tests(work_context)

    // Decouple cleanup from work_context cancellation.
    cleanup_context = context(timeout=cleanup_budget)
    cleanup_result = cleanup_resources(cleanup_context)

    persist_job_result(result, cleanup_result)
```

This pseudocode illustrates lifecycle separation, not a specific API. In practice, ensure cleanup executes across every exit path—exceptions, panics, signals, and timeouts—paired with an external supervisor or orchestrator for hard process kills.

## 7. Designing Idempotent, Resumable Cleanup

Cleanup may be invoked multiple times: teardown retries, double-clicked Cancel, repeated signals, or a janitor reprocessing a resource. Cleanup must therefore be safe to repeat.

Idempotent cleanup can:

- Check whether a resource still exists before deleting it.
- Remove rules only if owned by the current run ID.
- Release locks by owner token without touching another job's lock.
- Terminate processes by recorded PID/container ID after verifying ownership.
- Revoke credentials by session ID.
- Record per-step status so cleanup can resume from unfinished steps.
- Treat "already cleaned" as a valid success state on re-run.

For example, deleting the namespace for run `reliability-20261210-42` can return either "deleted" or "not found"; both count as cleanup success. Never delete shared namespaces using insufficiently unique name prefixes.

### 7.1. Cleanup Journal

For jobs creating many resources, persist a manifest or cleanup journal listing resource IDs, owner/run IDs, creation state, and cleanup state. When a runner vanishes, the janitor finds unreleased resources immediately.

Example manifest:

```yaml
run_id: reliability-20261210-42
resources:
  - type: namespace
    id: test-run-42
    owner: reliability-20261210-42
    cleanup: pending
  - type: network_rule
    id: fault-rule-42
    owner: reliability-20261210-42
    cleanup: pending
  - type: credential
    id: test-credential-42
    owner: reliability-20261210-42
    cleanup: pending
```

This is a structural example. The manifest must live outside the ephemeral runner filesystem so it survives runner deletion.

### 7.2. Cleanup Ordering

Exact ordering depends on architecture, though a standard sequence is:

1. Stop load generation and new request/job creation.
2. Remove fault injections or restore control-plane settings.
3. Stop workers and child processes; prevent further writes.
4. Reconcile in-flight operations, commits, and pending messages.
5. Collect logs, metrics, traces, and required artifacts.
6. Delete run-specific data and namespaces per policy.
7. Revoke temporary credentials, tokens, certificates, and network rules.
8. Release locks, quota reservations, and runner resources.
9. Verify zero orphaned resources; record cleanup outcome.

In some fault-injection tests, capture logs and snapshots before removing the fault to preserve evidence. However, if the fault risks cascading impact, restore safety first and gather remaining data afterward. Ordering must balance blast-radius safety and evidence preservation.

## 8. Handling SIGTERM, SIGKILL, and Abrupt Runner Loss

In CI/container environments, jobs receive stop signals before forced termination. Typically `SIGTERM` grants a chance for cooperative shutdown; after a grace period, the platform sends `SIGKILL` or destroys the container/VM.

You cannot rely on a `SIGKILL` handler for cleanup because processes cannot catch or handle it. Moreover, runners can lose power, hosts crash, networks partition, or control planes drop final status updates.

Defense in depth requires multiple layers:

- Cooperative shutdown handlers for catchable signals.
- Supervisors tracking process groups and stopping child processes.
- Resource leases/TTLs so external resources self-expire when owners disappear.
- Off-runner manifests enabling janitors to locate orphans.
- Cleanup services independent of job lifecycles.
- Periodic reconciliation scanning resources by owner tag and expiration.

### 8.1. Process Groups and Child Processes

A test runner may launch browsers, load generators, proxies, database containers, or helper scripts. Killing the parent does not guarantee child processes exit. Manage process groups, job objects, or container scopes so shutdown signals reach every process in the session.

After sending shutdown signals, wait through the grace period and verify whether processes remain alive. If forced termination is required, log PID/resource IDs and outcomes. Never kill by generic process name if doing so could hit other jobs.

### 8.2. TTLs and Leases for External Resources

Cloud resources or external services outlive vanished runners. Attach owner ID, run ID, creation time, and expiration/lease to every resource. A janitor deletes expired resources after confirming the owner is inactive.

TTL is only a safety net. Not all resource types natively support TTLs, and expiration may lag. For high-impact fault rules or permissions, enforce self-expiration inside the control plane where available, paired with independent post-cleanup checks.

## 9. Timeouts in Reliability and CI Pipelines

Reliability pipelines coordinate multiple services, sustained loads, or intentional dependency degradation. Timeouts and cleanup must therefore reflect test type.

### 9.1. Build and Setup

Builds can hang on dependency registries, compilation, or subprocesses. Setup may provision namespaces, volumes, databases, and credentials. Every step needs a local timeout while honoring the session deadline. If setup fails partway, cleanup must remove partially created resources.

### 9.2. Soak/Endurance Tests

Soak tests run long enough to expose memory leaks, queue growth, or gradual degradation. Session timeouts must allow observing the phenomenon while remaining strictly bounded. On timeout, persist full time-series data, workload markers, and queue states before teardown.

Never automatically mark a timed-out soak test as passing simply because it completed most of its duration. Record `TIMED_OUT` or equivalent alongside actual elapsed duration and uncompleted goals.

### 9.3. Fault Injection and Chaos Tests

Jobs may install network impairments, stop nodes, alter routing, or inject dependency latency. When cancellation hits, prioritize removing faults and verifying the system returns to a safe state. Fault controllers need TTLs/leases so rules auto-expire if runners cannot clean up.

A test achieves verified cleanup only after confirming at the control point that rules are removed and traffic/health returned to expected states. Simply logging "called remove command" is insufficient.

### 9.4. Failover and Restore Tests

Jobs may promote replicas, change write permissions, or launch database restores. If canceled mid-flight, cleanup must never arbitrarily re-promote nodes or wipe data awaiting reconciliation. Determine cluster state, fencing, current primary, and in-flight transactions before taking compensating actions.

For stateful operations, cleanup can transition to `NEEDS_RECONCILIATION` so an authorized operator or specialized controller takes over. Never force a job to green while environment safety remains unverified.

## 10. Example: Canceled CI Fault-Injection Job

Suppose a pipeline creates a private namespace, runs a load generator, injects 90-second network latency on the payment dependency, and measures order-creation SLIs. The job has a 30-minute session timeout and a 4-minute cleanup budget.

### 10.1. Preparation

Before execution, the pipeline mints a unique run ID and saves a manifest listing namespace, network rule, credentials, process IDs, dataset markers, and dashboard links. All resources carry the run ID owner tag. Fault rules carry a TTL to self-remove if the controller disconnects.

### 10.2. Receiving Cancellation

At minute 12, a user cancels the pipeline. The orchestrator records `CANCEL_REQUESTED` and sends cancellation to the runner. The runner:

1. Stops issuing new requests.
2. Halts retries and tells workers to stop.
3. Logs pending or unknown-outcome operations.
4. Removes the network impairment and verifies the rule is inactive.
5. Collects logs, metrics, traces, and the fault timeline.
6. Stops child processes and deletes the private namespace.
7. Revokes credentials, releases locks, and records the cleanup result.

### 10.3. Runner Loss Before Cleanup Completes

Suppose the runner is forcibly terminated after removing the fault but before deleting the namespace. The independent janitor reads the manifest, confirms the lease expired and the runner is inactive, and completes namespace and credential cleanup. If transaction markers remain unresolved, the janitor preserves reconciliation data within retention rather than wiping it blindly.

### 10.4. Final Outcome

The job records `CANCELLED` and `cleanup_status=COMPLETED` once all resources are verified clean. If the namespace remains, the job stays `CANCELLED` while cleanup status records `PENDING_RECONCILIATION` or `FAILED`. Reports preserve the cancellation cause and list remaining resources.

## 11. Pseudocode Example for Timeouts and Cleanup

The pattern below separates work deadlines from cleanup and ensures cleanup runs on every exit path:

```text
function execute_session(config):
    run_id = create_run_id()
    manifest = create_external_manifest(run_id)
    work_deadline = monotonic_now() + config.session_budget
    primary_result = UNKNOWN
    cleanup_result = NOT_STARTED

    try:
        work_context = new_context(deadline=work_deadline)
        resources = provision_resources(work_context, manifest)
        run_tests(work_context, resources)
        primary_result = SUCCEEDED
    catch Timeout:
        primary_result = TIMED_OUT
    catch Cancellation:
        primary_result = CANCELLED
    catch Error as error:
        primary_result = FAILED(error)
    finally:
        stop_accepting_new_work()
        cleanup_context = new_context(timeout=config.cleanup_budget)
        cleanup_result = cleanup_idempotently(cleanup_context, manifest)
        persist_final_state(run_id, primary_result, cleanup_result)

    return primary_result, cleanup_result
```

This is pseudocode and must be adapted to your runtime. In languages with exception or cancellation propagation, ensure cleanup is never skipped when cancellation is thrown. Where processes can be hard-killed, `finally` is no guarantee; external manifests, TTLs, and janitors handle leftovers.

### 11.1. Stateful Step-by-Step Cleanup

Instead of one monolithic teardown command with opaque progress, track individual steps:

```text
cleanup:
  stop_load_generator: completed
  remove_fault_rule: completed
  stop_child_processes: completed
  reconcile_operations: pending
  collect_artifacts: completed
  delete_namespace: pending
  revoke_credentials: pending
  release_lock: completed
```

If the runner vanishes, the janitor resumes unfinished items. Each step must be safely re-runnable and verify outcomes. Never mark `completed` solely on command exit code 0 without checking actual resource state.

## 12. Designing Guardrails for Timeouts and Cleanup

Guardrails keep jobs bounded and prevent out-of-scope cleanup damage:

- **Maximum session duration:** absolute cap for the job.
- **Phase deadlines:** individual caps for setup, execution, evidence, and cleanup.
- **Cancellation grace period:** window for cooperative task shutdown.
- **Cleanup budget:** maximum teardown duration.
- **Resource TTL/lease:** lifetime caps for off-runner resources.
- **Owner/run tags:** precise identification of session-owned resources.
- **Kill switch:** immediate halt of workloads or fault injection upon anomalies.
- **Retry budget:** caps on retry counts and total retry duration.
- **Artifact retention:** keep evidence long enough for triage without retaining sensitive data past policy.
- **Janitor/reconciliation:** detect and resolve orphaned resources.

Tune thresholds to blast radius. Fault injection in shared environments requires stricter tenant and duration limits than isolated unit tests. Cleanup must never delete untagged resources or resources owned by other jobs.

## 13. Testing the Timeout and Cleanup Mechanisms

Never assume framework teardown callbacks just work. Trigger cancellations at multiple points and verify post-cancellation state.

| Scenario | Trigger Point | What to Verify |
|---|---|---|
| Cancel during setup | After partial resource creation | Created resources cleaned; uncreated ones cause no errors |
| Cancel mid-test case | While requests or transactions run | No duplicate side effects; unknown states reconciled |
| Session deadline hit | While workload is active | New work blocked, retries stopped, cleanup uses dedicated budget |
| Cancel during fault injection | While network rule or dependency override is active | Fault removed or TTL expires; system returns to expected state |
| Double cancellation | Two close cancellations | Idempotent cleanup; no accidental deletions |
| Cleanup timeout | Cleanup dependency unresponsive | Job reports cleanup failure; resources queued for reconciliation |
| SIGTERM then SIGKILL | Runner ignores grace period | Janitor locates and cleans remaining resources |
| Runner network loss | Control plane loses heartbeats | Lease expires; out-of-process cleanup proceeds |
| Test passes, cleanup fails | Test passes, teardown errors | Test and cleanup results reported separately |
| Timeout during artifact upload | Expires in upload/teardown | Critical artifacts preserved; no false pass reported |
| Pipeline rerun | Retry pipeline after cancellation | New Run ID isolates resources; old resources reconciled |

### 13.1. Verifying Zero Residual Effects

After cleanup, verify:

- No fault rules, proxy overrides, or network impairments remain for the run ID.
- No processes, containers, pods, or workers remain for the session.
- No unnecessary locks, leases, or quota reservations linger.
- Temporary namespaces, volumes, databases, and queues are deleted or intentionally retained for triage.
- Temporary credentials, tokens, and certificates are revoked or expired.
- No background operations can still write into cleaned data.
- Environment probes and SLIs return to baseline criteria.
- Manifest accurately reflects remaining resources and cleanup states.

If a resource cannot be cleaned, log owner, reason, age, impact, and resolution deadline. Never bury cleanup errors in unmonitored debug logs.

## 14. Metrics to Track

| Group | Metric/Event | Meaning |
|---|---|---|
| Session | Session duration, queue time, phase duration | Where does the session spend time? |
| Deadline | Deadline remaining, timeout count, timeout reason | Which cap stopped the job? |
| Cancellation | Cancel requested, cancel-to-stop latency, remaining child tasks | How fast do cancellations propagate and take effect? |
| Cleanup | Cleanup duration, cleanup success/failure, retry count | Does teardown finish within budget? |
| Resource | Orphan resource count/age, active leases, process/container count | Are resources leaking after sessions? |
| Fault injection | Active fault count, remaining fault TTL, removal verification | Are faults lingering unintended? |
| Reconciliation | Pending cleanup items, janitor age, reconcile success | How are orphans handled? |
| Evidence | Artifact upload duration, missing logs/traces, retention results | Is evidence saved before deletion? |
| Reliability | SLI during test, recovery time, data integrity | Does cleanup restore a safe state? |

Break metrics down by job type, runner pool, environment, resource type, and termination cause. Never track only job pass rate; a pipeline can pass tests while leaking orphans everywhere.

## 15. Common Mistakes

- **Setting timeouts only per step:** total session duration can still grow unbounded.
- **Excluding queue/setup/cleanup:** job reports omit true end-to-end lifecycle duration.
- **Using a canceled context for cleanup:** teardown aborts alongside primary work.
- **Assuming `finally` always runs:** processes suffer `SIGKILL`, host crashes, or sudden runner loss.
- **Not propagating cancellation to child processes:** workers and load generators keep running after the parent exits.
- **Retrying after deadline expiry:** adds load and delays cleanup.
- **Non-idempotent cleanup:** repeated cancellations crash on missing resources or delete wrong items.
- **Deleting resources before transaction reconciliation:** destroys evidence or lets active writers hit deleted targets.
- **Not removing fault injections first:** environments stay degraded after pipeline cancellation.
- **Logging only the cleanup command:** never verifying actual resource state.
- **Lacking TTL/lease/janitor:** lost runners create permanent orphan resources.
- **Using shared resource names:** cleanup breaks concurrent sessions.
- **Merging cleanup failures into job status indistinguishably:** hides whether tests failed or teardown failed.
- **Reporting timeouts as passes after running most of the duration:** masks unfinished verification.

## 16. Implementation Process for Timeouts and Cleanup

1. **Define session lifecycle:** specify start markers, end markers, and timeout-covered stages.
2. **Allocate time budget:** budget queue, setup, execution, retries, evidence, and cleanup; reserve grace periods.
3. **Establish shared deadline:** use monotonic clocks in-process and propagate remaining budget to child tasks.
4. **Design cancellation:** define signals, check boundaries, child-process shutdown, and mid-transaction cancellation behavior.
5. **Design resource ownership:** attach run ID/owner tags, manifests, TTLs, or leases to all off-runner resources.
6. **Build idempotent cleanup:** isolate the cleanup context with its own deadline and step-by-step journal.
7. **Deploy a janitor:** store manifests off-runner, detect expired leases, and reconcile safely.
8. **Preserve evidence:** capture logs, metrics, traces, and operation markers before deleting investigation data.
9. **Test cancellation paths:** timeouts, cancels, SIGTERM, runner loss, cleanup timeouts, and repeated cancellations.
10. **Verify final state:** inspect faults, processes, namespaces, locks, credentials, and pending operations; report job and cleanup results separately.

Overall flow:

```mermaid
flowchart TD
    A[Initialize run ID and manifest] --> B[Set session deadline]
    B --> C[Setup and run workload]
    C --> D{Completed or canceled/timed out?}
    D -->|Completed| E[Collect evidence]
    D -->|Canceled/timed out| F[Stop new work and propagate cancellation]
    F --> G[Wait grace period]
    G --> H[Reconcile in-flight operations]
    H --> I[Remove faults and run idempotent cleanup]
    E --> I
    I --> J{Cleanup verified?}
    J -->|Yes| K[Persist final state]
    J -->|No| L[Send to janitor/reconciliation]
    L --> K
```

## 17. Completion Criteria and Reporting

Reliable timeout and cleanup automation must record:

- Session start/end definitions and timeout scope.
- Overall timeout, phase timeouts, grace period, and cleanup budget.
- Deadline creation/propagation method and clock type used for durations.
- Termination cause: success, failure, cancellation, timeout, or runner loss.
- Cancellation signals, propagation time to child tasks/processes, and stop outcomes.
- Run ID, manifest, owner tags, resource IDs, TTLs/leases, and cleanup journal.
- Status of in-flight operations, unknown transactions, and reconciliation method.
- Per-step cleanup outcomes, cleanup duration, and leftover resources.
- Proof that faults are removed, processes stopped, credentials revoked, and environment returned to baseline.
- Retained artifacts/logs/metrics/traces and retention bounds.
- Janitor/reconciliation outcomes if the runner failed to finish cleanup.

Never conclude cleanup succeeded just because a teardown function ran. Verify actual resource state in the authoritative control plane. If a runner was hard-killed, report what the janitor cleaned and what remains pending. If tests passed while cleanup failed, report both outcomes separately so operators know whether the environment is safe for the next run.

Session-wide timeouts bound duration and stop jobs from exceeding budgets. Cancellation cleanup removes temporary impacts, reconciles critical data, and frees resources. Combined with shared deadlines, cooperative cancellation, bounded independent cleanup, durable manifests, and janitors, reliability pipelines can terminate safely even when runners or environments fail.
