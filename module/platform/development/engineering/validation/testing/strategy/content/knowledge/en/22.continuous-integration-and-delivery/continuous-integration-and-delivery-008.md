# Designing Timeout, Cancellation, and Resource Cleanup Policies

A CI/CD pipeline can launch numerous tasks: building, testing, packaging, deploying, running migrations, provisioning temporary environments, and calling external services. A step may hang, run longer than expected, or become obsolete once another step fails. Without clear timeout and cancellation policies, runners stay occupied, child processes linger, temporary environments get abandoned, and subsequent runs suffer from leftover resources. Conversely, cancelling too early or cleaning up resources still in active use can corrupt data, leave inconsistent deployment states, or obscure failure root causes.

Within **VALIDATION_TESTING_STRATEGY**, designing timeout, cancellation, and resource cleanup policies is part of pipeline validation and operations strategy. The goal is to bound wait times, propagate cancellation signals properly, ensure safe task termination, and reclaim resources within authorized boundaries. Policies must span from individual test commands up to entire workflows, covering runners, child processes, containers, temporary environments, data, queues, and external services.

## 1. Distinguishing Timeouts, Cancellation, and Cleanup

### Timeout Is a Time Limit

A timeout defines the maximum duration an operation, step, or workflow may wait or execute before the system triggers a defined action. Timeouts can apply to:

- Service connections.
- Response wait times.
- A single command or test case.
- A pipeline job or stage.
- An entire workflow.
- A deployment or migration operation.
- Waiting for an asynchronous task to reach a terminal state.

A timeout is a bounding mechanism, not an automatic fix for partial states. Upon expiration, the system must decide whether to emit a cancellation signal, wait for graceful shutdown, force-kill, or hand off to recovery.

### Cancellation Is a Request to Stop Work

Cancellation instructs a task to stop continuing its work. Cancellation signals can originate from:

- A user or operator clicking Cancel.
- Failure of a dependent step.
- A workflow being superseded by a newer run.
- Failing a quality condition.
- Timeout expiration.
- Triggering a resource or safety policy.

Cancellation must typically propagate from workflow to job, process, thread, container, and subtasks. A cancellation signal does not guarantee every component halts instantaneously; components need cancellation checkpoints and proper shutdown behavior.

### Cleanup Is Resource Reclamation

Cleanup releases or returns resources to a managed state after work finishes, fails, or is cancelled. Resources can include:

- Runners, processes, and containers.
- Workspaces, temp files, and unneeded artifacts.
- Temporary databases, schemas, tenants, or namespaces.
- Queues, messages, workers, and subscriptions.
- Cloud resources, VMs, or preview environments.
- Locks, leases, ports, and temporary credentials.
- Sandbox transactions, webhooks, and external provider data.

Cleanup may run after success, failure, timeout, or cancellation. Some resources must be retained for investigation, so cleanup must separate temporary resources from evidence governed by retention policies.

### Three Related Activities That Do Not Replace Each Other

| Activity | Core Question | Desired Outcome |
|---|---|---|
| Timeout | How long is work allowed to run or wait? | No infinite waits; defined action on expiration |
| Cancellation | How is work instructed to stop? | Work halts safely or is recorded as unstoppable |
| Cleanup | How are resources reclaimed afterward? | No temporary resources remain outside retention policy |

Setting a timeout without handling cancellation leaves background processes running. Cancelling without cleanup strands databases or containers. Running cleanup before confirming tasks stopped deletes resources still actively in use.

## 2. Defining Timeout Scope and Targets

### Hierarchical Timeouts

Never rely on one global timeout for the entire pipeline. Layer timeouts along work boundaries:

| Level | Example | Objective |
|---|---|---|
| Connection | Connecting to database, registry, or API | Avoid hanging indefinitely on connects |
| Request | Calling an API or external provider | Bound response wait times |
| Activity | Build, test, migration, or upload | Bound a specific operation |
| Job | Single job on a runner | Reclaim hung runners |
| Stage | Group of related jobs | Prevent one stage from blocking the workflow |
| Workflow | Entire pipeline | Guarantee overall completion bound |
| Cleanup | Reclaiming containers, schemas, or environments | Bound cleanup while logging leftovers |

Lower-level timeouts should be shorter than or fit within higher-level budgets. If a request allows 10 minutes while the job has only 2 minutes left, clear rules are needed so the request is not abruptly severed without saving results.

### Choosing Timeouts from Targets and Historical Data

Base timeouts on:

- Normal runtimes and p95/p99 percentiles.
- Variance across runners and environments.
- Initialization, dependency download, and setup times.
- Dataset size and test count.
- Dependent service latency.
- Time needed to complete an operation safely.
- Stage and workflow time budgets.
- Consequences of interrupting work at each phase.

Avoid setting timeouts too tight around p50 where normal jitter triggers false cancellations. Also avoid inflating timeouts merely to mask hung jobs. Track timeout rates and actual runtimes to tune limits.

### Separating Execution Time from Wait Time

A step spends time across several phases:

- Waiting for a runner.
- Provisioning the environment.
- Pulling images or dependencies.
- Executing commands.
- Waiting on asynchronous jobs.
- Collecting artifacts.
- Cleanup.

Measuring command runtime alone hides runner queue wait or provisioning time. Timestamp every boundary to pinpoint where budget is spent.

### Defining Expiration Behavior

For every timeout, specify:

1. Which signal or timer detects expiration?
2. What state is the task currently in?
3. Can it stop gracefully or must it be force-killed?
4. Must open transactions commit, roll back, or save checkpoints?
5. Which evidence must be preserved?
6. Which cleanup steps are permitted to run?
7. If cleanup itself times out, who or what handles leftovers?
8. What terminal status does the pipeline report?

Never let individual scripts handle timeouts ad hoc without shared conventions.

## 3. Designing Timeouts by Workload Type

### Connection and Request Timeouts

For network calls, distinguish:

- **Connect timeout:** max time to establish a connection.
- **Read timeout:** max time waiting for response bytes.
- **Write timeout:** max time sending request bytes.
- **Overall deadline:** total end-to-end budget including retries and sub-calls.

A request with a short read timeout can still blow the budget across multiple retries. Enforce an overall deadline and propagate deadlines or remaining time budgets downstream whenever possible.

### Test and Test Suite Timeouts

Test timeouts must reflect verification goals. Unit tests need short bounds; multi-service E2E tests need larger yet still bounded limits.

Define:

- Default timeouts per test layer.
- Explicit per-test overrides with rationale.
- Timeouts for individual asynchronous awaits.
- Overall suite timeout.
- Terminal status details on expiration.
- Retry rules and preservation of first-attempt results.

Never raise the whole suite timeout just to accommodate one sluggish test. Investigate the specific test or dependency first.

### Migration and Deployment Timeouts

Migrations and deployments mutate long-lived state. When sizing timeouts, account for:

- Lock acquisition or wait times.
- Data volume and backfill duration.
- Compatibility between old and new versions.
- Resumability from checkpoints.
- Rollback or compensating step capability.
- Mid-flight interruption state.

Never assume a timeout means a migration rolled back. Partial changes may have committed or external tasks may have completed. Inspect actual state before re-running.

### Cleanup Timeouts

Cleanup needs a budget too. Without a timeout, cleanup can lock up runners long after tests finish. Too short a timeout abandons resources untracked.

When cleanup expires:

- Record remaining resources.
- Log the cause and last executed cleanup step.
- Flag the run as needing follow-up cleanup.
- Hand leftovers off to a janitor or operational workflow.
- Never report the environment clean without verification.

## 4. Propagating and Handling Cancellation Signals

### Cascading Cancellation

A workflow forms a work tree: workflow spawns stages, stages spawn jobs, jobs launch processes, and processes spawn child processes or containers. Cancellation must cascade down relevant layers.

~~~mermaid
flowchart TD
    A["Cancel workflow"] --> B["Cancel incomplete stages"]
    B --> C["Cancel running jobs"]
    C --> D["Send stop signal to processes"]
    D --> E["Stop child tasks and containers"]
    E --> F["Wait within grace period"]
    F --> G{"Stopped?"}
    G -->|Yes| H["Run cleanup and preserve evidence"]
    G -->|No| I["Force-terminate per policy"]
    I --> J["Log leftover resources and hand off to janitor"]
~~~

This diagram shows a general model. CI platforms vary in cancellation mechanics, so verify how your runner actually forwards signals to child processes and containers.

### Graceful vs. Forced Cancellation

Graceful cancellation requests tasks to stop at a safe boundary. Tasks can:

- Stop accepting new work.
- Finish or roll back in-flight work if feasible.
- Flush logs and necessary state.
- Close connections cleanly.
- Release locks or leases.
- Record a `cancelled` status.

Forced cancellation terminates processes once the grace period expires or tasks stop responding. It is a last resort because it risks leaving partial state. After forced termination, inspect resources and business state before continuing.

### Grace Periods

A grace period gives tasks time to shut down safely after receiving cancellation. Size it to cover essential shutdown steps without nullifying the overall timeout.

Specify clearly:

- Which operations may finish during the grace period.
- Whether new work stops immediately.
- Whether open transactions commit or roll back.
- How received-but-unprocessed messages are handled.
- Which logs and artifacts must flush.
- What action triggers when the grace period expires.

### Cancelling Child Processes

A build or test command can spawn shells, browsers, drivers, servers, workers, and containers. Killing only the parent process does not guarantee child processes exit.

Verify:

- Does the runner track process trees?
- Do child processes receive the cancellation signal?
- Are spawned containers stopped and removed?
- Are browsers or drivers left orphaned?
- Do background services expose PIDs or handles to terminate?
- Is there verification that processes actually exited?

Avoid broad process-name kills that could disrupt unrelated jobs on the same host. Target by process group, job object, container ID, or run-scoped identifiers.

### Cancelling Asynchronous Tasks

A job may already be enqueued when a runner receives cancellation. Stopping the runner does not automatically recall queued messages or stop remote workers. Determine:

- Can the job be cancelled by job ID?
- Once consumed, do workers check cancellation tokens?
- Is the task idempotent if re-dispatched?
- Must `cancelled` status be recorded in the authoritative store?
- Do committed side effects need compensation or reconciliation?
- If unstoppable, can the task finish and get cleaned up afterward?

Cancelling a request does not undo side effects. A timed-out payment request may still succeed at the provider. Query or reconcile state before retrying or cleaning up related records.

## 5. Designing Safe Shutdown Across Workload Types

### Builds and Tests

When builds or tests cancel:

- Stop dispatching new tests or tasks.
- Save results of completed tests.
- Mark in-flight tests explicitly as cancelled.
- Collect useful logs and artifacts.
- Terminate child processes, browsers, and containers.
- Clean up data scoped by run ID.
- Never mark a partially cancelled suite as passed.

Keep `cancelled` distinct from `passed`, `failed`, and `skipped`. Reports must state clearly which scope never executed.

### Database Migrations

When a migration times out or cancels:

1. Block starting new migrations on the same scope.
2. Inspect which step the migration reached.
3. Check for active transactions or lingering locks.
4. Inspect actual schema and data state.
5. Resume, roll back, or run recovery steps per design.
6. Record the migration version and checkpoint.
7. Release the environment only once state is clear.

Long migrations should support resumable steps or expand-and-contract patterns where appropriate. Never wipe test databases immediately if evidence is needed to diagnose partial migration state.

### Deployments and Ephemeral Environments

When a deployment cancels:

- Halt steps that have not started.
- Identify which version is currently serving traffic.
- Inspect created or modified resources.
- Complete a safe state transition or roll back per runbook.
- Never delete resources actively serving traffic.
- Log release status and incomplete steps.
- Clean up preview environments only after confirming zero active dependencies.

Cancelling a deploy command does not guarantee the environment reverted cleanly. Verify health, routing, database compatibility, and rollout state.

### Performance and Resilience Tests

Load or fault-injection tests can leave lasting impacts. When cancelled:

- Halt new load generation.
- Stop fault injectors and chaos agents.
- Allow in-flight requests to drain within bounds.
- Restore altered configs or dependencies.
- Verify the system returns to baseline.
- Collect metrics and traces before resetting.
- Clean up test data and resources once safe.

If you cannot confirm the system returned to normal, do not automatically start the next test on that environment.

## 6. Designing Reliable Cleanup

### Registering Resources Upon Creation

Cleanup can only reclaim resources accurately when it knows what belongs to the run. Immediately upon creating a resource, record:

- Run ID and job ID.
- Resource type and identifier.
- Environment and namespace.
- Creating owner or suite.
- Creation and expiration timestamps.
- Current state.
- Dependency relationships, if needed.

Store resource registries where both runners and janitors have authorized access. Keep secrets and sensitive payloads out of registries.

### Dependency-Ordered Cleanup

Resources with parent-child links generally require reverse-order or rule-based cleanup, such as:

- Stopping workers before deleting queue namespaces.
- Cancelling jobs or confirming completion before deleting input data.
- Revoking tokens and sessions before deleting accounts.
- Deleting files or objects before deleting referencing metadata if required by contract.
- Deleting child records before parent records when safe cascades are absent.

Follow your actual architecture rather than a generic order when audit, retention, or irreversible side effects apply.

### Cleanup Must Be Idempotent

Idempotent cleanup can run multiple times and converge on the intended state. This matters when:

- A runner interrupts mid-cleanup.
- A delete API times out even though deletion succeeded.
- A janitor sweeps older resources.
- Multiple teardown hooks detect the same resource.

Verify ownership and scope before deleting. If a resource is already gone, handle gracefully instead of throwing a critical error. If it belongs to another run, halt and raise an error.

### Separating Mandatory vs. Best-Effort Cleanup

Some cleanup steps are mandatory for safety—revoking temporary credentials or stopping load generators. Others are best-effort—deleting expired temporary screenshots.

Classify clearly:

- **Mandatory:** failures must surface as `cleanup failed` and may block environment reuse.
- **Best-effort:** can defer to a janitor if governed by TTL and posing no immediate risk.
- **Intentionally retained:** artifacts or data preserved for investigation per retention policy.
- **Non-deletable:** provider resources governed by process or natural expiration.

Never lump all cleanup failures into ignorable warnings. An unrevoked credential or runaway load generator carries far higher risk than a leftover temp file.

### Cleanup After Partial Setup

Setup might create a tenant successfully yet fail creating a user or queue. Update the registry incrementally so cleanup knows what already exists.

Each setup step should:

1. Create one resource.
2. Record its ID and state in the registry.
3. Verify the resource is reachable.
4. Proceed to the next dependency.

If registry writes fail after creation, rely on ownership markers and TTLs to locate and reconcile orphaned resources.

## 7. Guaranteeing Cleanup When Runners or Workflows Crash

### Never Rely Solely on `finally` or Teardown Hooks

`finally` blocks, teardown hooks, and `always` steps help when processes exit normally. However, they fail to run when:

- A runner loses power or gets preempted.
- A container is force-killed.
- The workflow is cancelled at the platform layer.
- A process crashes or hits OOM.
- Connectivity drops before cleanup commands send.
- The CI platform terminates a job exceeding hard limits.

Combine in-line cleanup with independent safeguards: TTLs, janitors, leases, and resource registries.

### Leases and Heartbeats

A lease grants time-bounded resource ownership. An active run renews its lease via heartbeats. If heartbeats cease and the lease expires, a janitor marks the resource eligible for cleanup after checking ownership and state.

Specify:

- Lease duration and heartbeat interval.
- Renewal logic and renewal failure handling.
- How slow runs are distinguished from dead runs.
- Safety preconditions before reclaiming resources.
- Safeguards preventing janitors from deleting resources used by valid active runs.

Never delete critical resources based purely on a brief heartbeat gap. Combine leases, run statuses, and live state verification.

### Janitors or Sweepers

An independent process scans expired resources or resources tied to finished runs. A janitor should:

- Touch only resources bearing valid ownership markers and registry entries.
- Verify environment and owner.
- Confirm the run is inactive or its lease expired.
- Follow dependency-ordered cleanup.
- Retry transient errors with bounded limits.
- Emit audit logs and outcomes.
- Route ambiguous-ownership cases to an investigation queue.
- Respect retention locks on preserved evidence.

Test the janitor independently—a bug here can wipe out active or out-of-scope resources.

### TTL as a Last Line of Defense

Every temporary resource should carry an appropriate maximum TTL. TTL prevents orphaned resources from living forever if runners vanish. Yet TTL never replaces immediate post-run cleanup and must not purge resources held by valid running jobs.

Distinguish logical expiration from physical deletion. Investigation artifacts may carry retention periods exceeding the test environment TTL while still remaining bounded.

## 8. Handling Retries, Reruns, and Concurrent Cancellation

### Retrying After Timeouts

Before retrying, check whether the prior attempt might have succeeded. This is vital for:

- Creating orders or financial transactions.
- Sending emails or webhooks.
- Provisioning cloud environments.
- Applying migrations.
- Publishing messages or spawning jobs.
- Modifying routing or deployments.

Use idempotency keys, operation IDs, or state queries to prevent duplicate side effects. When outcomes are indeterminable, transition to reconciliation instead of blind retries.

### Retrying Cleanup

Cleanup can retry when operations are idempotent and within authorized scope. Ensure:

- Bounded retry counts and backoff intervals.
- Recorded outcomes per attempt.
- Distinction between transient failures and permission or not-found errors.
- No infinite retries.
- Unreclaimed resources logged back into the registry or follow-up queue.
- Alerts triggered when cleanup deadlines breach.

### Duplicate or Concurrent Cancellation

A user may click Cancel right as a timeout fires or a stage fails. Handle duplicate signals without triggering conflicting cleanups.

Enforce:

- One authoritative terminal state for the run.
- Atomic state transitions or concurrency locks.
- Single cleanup owner via leases or locks.
- Idempotent handling of repeated cancel signals.
- Logging of the initial cancel reason alongside subsequent signals.
- Never flipping a confirmed completed run to `cancelled`.

### Distinguishing `cancelled`, `timed out`, and `failed`

These states carry distinct meanings:

| Status | Meaning | Next Action |
|---|---|---|
| Passed | Mandatory steps completed and met criteria | Store evidence, clean up |
| Failed | Execution step violated criteria or hit unhandled error | Preserve error, clean up, and investigate |
| Timed out | A deadline expired before terminal state | Send cancel, verify state, clean up |
| Cancelled | Explicit user or workflow stop request | Halt work and clean up |
| Cleanup failed | Primary work ended yet resource reclamation did not complete | Hand off to janitor, alert, retain state |
| Incomplete/Unknown | Outcome indeterminable due to lost runner or system | Reconcile before retrying or deleting |

A run can have a primary outcome of `timed out` alongside a teardown outcome of `cleanup failed`. Never overwrite the primary failure cause with a secondary cleanup error.

## 9. Designing Pipeline States and Reporting

### Using a Clear State Model

A workflow can track states such as:

- Queued.
- Running.
- Cancelling.
- Timed out.
- Cancelled.
- Failed.
- Succeeded.
- Cleaning up.
- Cleanup failed.
- Completed with retained artifacts.

Not every CI platform exposes these exact labels natively. Represent them via a primary status plus a dedicated cleanup result field so reporting never drops information.

### Reporting Deadlines and Timed-Out Steps

On timeout, reports should capture:

- Workflow, stage, job, and step IDs.
- Configured deadline.
- Start and expiration timestamps.
- Execution time vs. wait time.
- Last observed task state.
- Emitted cancel signals and grace period elapsed.
- Surviving processes or resources.
- Relevant log/trace evidence.
- Cleanup status and next action.

Avoid merely printing "job timed out". Investigators need to see where execution stalled and which resources remain active.

### Saving Evidence Before Cleanup

Cleanup can wipe data needed for debugging. Before deleting, capture required artifacts:

- Logs and traces spanning the relevant window.
- Test reports and per-test outcomes.
- Seeds, fixture IDs, and run metadata.
- Screenshots/videos when helpful.
- Migration or deployment state.
- Transaction or message IDs needing reconciliation.

Scrub sensitive data from artifacts and govern them by retention. Never preserve entire environment dumps just in case.

## 10. Testing Timeout, Cancellation, and Cleanup Policies

### Testing Timeouts

Simulate controlled scenarios:

- Unresponsive requests.
- Tests exceeding deadlines.
- Asynchronous jobs never reaching terminal state.
- Slow cleanup execution.
- Runners dropping heartbeats.
- Migrations blocked on locks past threshold.

Verify timeouts trigger at the intended level, reports log deadlines and final states, cancellations fire properly, and blind retries do not occur.

### Testing Graceful and Forced Cancellation

Verify:

- Cancel signals propagate to child processes.
- Tasks stop accepting new work.
- Transactions or messages follow defined rules.
- Grace periods are honored.
- Unresponsive processes terminate per policy.
- No orphaned containers or workers remain.
- Run status accurately reflects unexecuted scope.

Run tests in controlled environments to prevent impacting external users or resources.

### Testing Cleanup and Janitors

Cover scenarios including:

- Cleanup after pass.
- Cleanup after fail.
- Cleanup after timeout.
- Cleanup after cancel.
- Runner killed prior to teardown.
- Setup completes only partially.
- Delete API times out after resource already vanished.
- Resources belonging to another run.
- Lease expires while a run is still active.
- Janitor hits permission or dependency errors.

Verify zero cross-run deletions, safe retries, and complete tracking of leftovers.

### Testing Race Conditions

Races can occur between:

- Job completion and user clicking Cancel.
- Timeout firing simultaneously with a success response.
- Cleanup running while a worker is still processing.
- Janitor sweeping while an active run renews its lease.
- Retry firing while original request state is uncertain.

Define authoritative state ownership and exercise concurrent transitions. Replay scenarios across varied event schedules to surface race bugs.

## 11. Example: CI/CD Pipeline Deploying Ephemeral Preview Environments

Suppose pull requests spin up preview environments comprising an app, temp database, queue, worker, and dedicated domain. The pipeline runs migrations, smoke tests, and E2E tests, then tears down the environment.

### Timeout Rules

- Provisioning carries a dedicated deadline.
- Migrations carry deadlines scaled to data size and step count.
- Smoke and E2E suites carry separate timeouts.
- The workflow enforces an overall deadline.
- Cleanup carries its own budget and bounded retries.

Base numbers on real metrics. The workflow deadline must include required cleanup time or explicitly delegate continuation to a janitor.

### Cancellation Rules

When a pull request closes or a user clicks Cancel:

1. Mark the run `Cancelling`.
2. Prevent unstarted stages from launching.
3. Send cancellation to the test runner.
4. Stop child processes, browsers, and temporary workers.
5. Wait through the grace period.
6. Inspect migration and deployment state.
7. If unstopped, force-terminate per policy and log undetermined state.
8. Transition to cleanup.

If a deployment already shifted traffic or a migration committed, run recovery steps or preserve the environment for investigation per runbook. Never wipe a database blindly merely because the pipeline cancelled.

### Cleanup Rules

Every resource carries `runId` and `expiresAt`:

- Domain and routing records.
- Application deployment.
- Database/schema.
- Queues and workers.
- Temporary secrets or credentials.
- Object storage and artifacts.
- Test accounts and E2E data.

Cleanup stops workers first, drains or cancels pending queues/tasks, revokes secrets, and tears down data and infrastructure following the dependency graph. Investigation artifacts remain stored under retention.

### Verifying Outcomes

The pipeline reports cleanup success only when:

- Run-scoped resources are deleted or intentionally retained.
- No preview workers or processes remain active.
- Temporary credentials are revoked.
- Routing no longer points to deleted environments.
- The resource registry is updated.
- Unreclaimed resources are handed to the janitor with alerts.

If cleanup fails, report `Cleanup failed` or equivalent; never mark the environment clean.

## 12. Common Pitfalls

- **Setting timeouts only at the workflow level:** individual requests or child processes hang indefinitely.
- **Timing out without sending cancellation:** background work keeps running after the job finishes.
- **Killing only the parent process:** child browsers, workers, or containers survive.
- **Cancelling immediately with zero grace period:** leaves transactions or deployments half-baked.
- **Cleaning up before tasks stop:** active workers operate against deleted data.
- **Relying solely on `finally` or teardown hooks:** killed runners skip cleanup.
- **Skipping a resource registry:** no exact inventory of what must be reclaimed.
- **Cleaning up by broad name or wildcard patterns:** risks wiping another run's resources.
- **Retrying after timeout without reconciliation:** triggers duplicate transactions or side effects.
- **Inflating timeouts to mask hung jobs:** hogs runners and delays defect detection.
- **Setting timeouts too tight:** causes false cancellations under normal jitter.
- **Conflating primary errors with cleanup errors:** obscures root causes.
- **Lacking TTLs or janitors:** orphaned resources persist forever.
- **Deleting artifacts before capturing evidence:** destroys investigation data.
- **Treating best-effort cleanup as always succeeding:** misses leaked credentials or stray workers.
- **Failing to test races between timeout and completion:** corrupts terminal run states.

## 13. Deliverables Required Before Finalizing Policies

A complete design should include:

1. **Timeout matrix:** connect, request, activity, job, stage, workflow, and cleanup.
2. **Time budgets:** baselines, percentiles, grace periods, and overall deadlines.
3. **Cancellation model:** signal sources, propagation, graceful vs. forced termination, and final states.
4. **Workload-specific rules:** build, test, migration, deploy, performance, and resilience.
5. **Resource catalog:** owners, run IDs, namespaces, TTLs, and dependencies.
6. **Resource registry:** how created resources are logged, updated, and queried.
7. **Cleanup strategy:** ordering, idempotency, mandatory vs. best-effort split, and error handling.
8. **Fallback mechanisms:** leases, heartbeats, TTLs, and janitors for interrupted runners.
9. **Retry policy:** idempotency, reconciliation, and post-timeout retry caps.
10. **State and reporting model:** distinguishing `failed`, `timed out`, `cancelled`, and `cleanup failed`.
11. **Evidence rules:** required artifacts, sensitive data scrubbing, and retention.
12. **Verification plan:** testing timeouts, cancellation, cleanup, runner interruption, and race conditions.

Before rolling out to pipelines, review:

- Does every operation have an appropriate timeout and overall deadline?
- Is expiration behavior explicitly defined?
- Do cancellation signals reach child processes, containers, and async tasks?
- Are grace periods and forced-termination policies defined?
- Are migration or deploy states verified before cleanup?
- Are all resources tagged with `runId` and owner?
- Is cleanup idempotent, tightly scoped, and safely re-runnable?
- Are runner kills or skipped teardowns handled?
- Can TTLs and janitors safely reclaim orphaned resources?
- Do retries check prior operation outcomes to avoid duplicate side effects?
- Do reports separate primary failures, timeouts, cancellations, and cleanup failures?
- Is investigation evidence retained per policy without leaking sensitive data?

Designing timeouts, cancellation, and cleanup allows pipelines to terminate predictably even when tasks lag, fail, or stop mid-flight. With clear deadlines, layered cancellation propagation, reconciled partial states, and ownership-driven reclamation, teams keep CI/CD environments stable and validation results trustworthy. Revisit policies whenever runtimes, pipeline topology, resource types, or operational requirements change.
