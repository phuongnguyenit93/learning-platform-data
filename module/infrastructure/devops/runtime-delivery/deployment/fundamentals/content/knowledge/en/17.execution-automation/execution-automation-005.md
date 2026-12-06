# Exit Codes, Timeouts, and Tracking Asynchronous Tasks

Deployment pipelines frequently invoke external commands and systems: building artifacts, running migrations, updating infrastructure, creating workloads, waiting for health checks, or shifting traffic. A command returning to the shell prompt does not mean the work succeeded; a job creation request returning HTTP 202 does not mean the job finished. If automation only checks that a command ran or an API responded, the pipeline may proceed to the next step while the actual task is still running or has already failed.

For reliable orchestration, distinguish between **process exit codes**, **task states**, **timeouts**, and **verified outcomes**. Exit codes indicate how a process terminated according to its contract. Timeouts indicate a time limit was exceeded. Asynchronous tasks require dedicated identifiers and states to track work after the initial request finishes.

## 1. What Do Exit Codes Indicate?

An exit code (or exit status) is the value returned by a process upon termination. The calling shell, runner, or parent process reads this value to decide the next step.

The common convention on Unix-like systems is:

- Code 0: process reports successful completion.
- Non-zero code: process reports an error or a special outcome for the caller to handle.

However, the meaning of specific non-zero codes depends on the program. One tool may use 1 for general errors, 2 for syntax errors, 3 for no-changes status, or a custom code for validation failures. Never assume every program shares the same code table.

Exit codes should be treated as part of the interface between automation and the invoked tool. Documentation or wrappers must define:

- Which values mean success.
- Which values indicate retryable errors.
- Which values indicate configuration or unrecoverable errors.
- Whether any code means “ran with no changes” or “already in desired state.”
- How codes are represented when a process is killed by a signal or the OS.
- Which additional outputs or external system states the caller must read.

For example, a deploy command might return 0 after submitting a deployment request to an orchestrator. If the tool only confirms request acceptance, exit code 0 proves submission succeeded; it does not prove all replicas are Ready. Check the command's contract to know which stage “success” refers to.

## 2. Distinguishing Process Results from Task Results

There are at least three layers of results in automation:

| Layer | Question | Example |
|---|---|---|
| Process result | Did the command or process exit per its contract? | Exit code equals 0 |
| Task result | Did the initiated job complete? | Deployment job in `Succeeded` state |
| Outcome verification | Did the target system reach desired state afterward? | Replicas Ready, smoke tests pass, data consistent |

These three layers do not substitute for one another.

A `kubectl apply` command may return 0 because the API server accepted the manifest. That does not guarantee Pods start successfully. A backup API may return a job ID and exit 0, yet the backup may fail minutes later. A migration runner may report success, yet the application remains incompatible with the new schema if the wrong migration version ran.

Pipelines should place gates at the right layers:

1. Check process result to confirm the initiation command or operation was accepted.
2. Track task result if work continues asynchronously.
3. Verify outcome via runtime state and required tests before promotion.

Never use a single exit code to represent the entire deployment lifecycle if the command actually only initiates a remote task.

## 3. Preserving Exit Codes Across Shells and Wrappers

A common bug occurs when a wrapper masks the exit code of the main command. For example, a script runs a failing deploy command and then runs an `echo` or logging command that succeeds. If the wrapper returns the exit code of the last command, the pipeline receives 0 even though the deploy failed.

Shell example preserving exit codes:

~~~bash
#!/usr/bin/env bash

deploy-command
rc=$?

if [ "$rc" -ne 0 ]; then
  echo "Deployment command failed with exit code $rc" >&2
  exit "$rc"
fi

echo "Deployment command completed"
exit 0
~~~

`set -e` can be used to instruct the shell to stop when a command fails, but its semantics have exceptions inside `if`, `while`, `&&`, `||`, pipelines, and functions. When scripts have multiple branches or pipelines, handle exit codes explicitly and consider `set -o pipefail` so a failure in the middle of a pipeline is not hidden by the final command.

Example:

~~~bash
set -o pipefail
build-command 2>&1 | tee build.log
rc=$?
exit "$rc"
~~~

In PowerShell, distinguish between cmdlet status and native program exit codes. The automatic variable `$?` indicates whether the last statement succeeded; `$LASTEXITCODE` holds the exit code of the most recent native program. Wrappers invoking native tools should inspect and propagate `$LASTEXITCODE` deliberately.

~~~powershell
& deploy-tool apply
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Deployment failed with exit code $rc"
    exit $rc
}

exit 0
~~~

Never assume a shell or runner automatically propagates exit codes across every layer. Verify the contracts of the shell, task runner, container entrypoint, and pipeline actions in use.

## 4. Pipelines, Commands, and Multi-Status Exit Codes

Some tools use different exit codes to indicate multiple outcomes. For example, a check command may return one code when drift is found, another when there is no drift, and a third when the system is unreachable.

This is not necessarily an error. What matters is that the pipeline interprets the contract accurately.

A result mapping table can be defined per tool:

| Outcome | Meaning | Pipeline Action |
|---|---|---|
| Success | Operation completed as requested | Advance after gates pass |
| No-op | State already matches, no changes needed | Treat as success if that is the desired outcome |
| Retryable failure | Transient error, safe to retry | Retry per budget and backoff |
| Permanent failure | Invalid configuration, permissions, or inputs | Stop and require fix |
| Partial/unknown | Unclear how far the operation applied | Block next step and reconcile |
| Cancelled | Work was cancelled per contract | Do not treat as success |

Do not lump every non-zero code into “retryable.” Syntax or permission errors will not resolve by retrying. Conversely, a special code might simply mean “no changes” and should be treated as a valid state.

For tools lacking a clear exit code contract, build a wrapper that inspects structured output, API status, or query results. Avoid parsing free-form text logs for words like `error` or `success` if the tool provides JSON or stable status fields.

## 5. Timeouts Are Wait Limits, Not Proof Work Stopped

A timeout occurs when an activity fails to finish within an allotted timeframe. However, timing out may only stop the caller from waiting, without stopping the remote process or task.

Example:

1. Pipeline sends a request to create a deployment.
2. Control plane accepts and begins processing.
3. Pipeline waits 60 seconds and times out.
4. Runner closes the connection or marks the step failed.
5. The deployment continues running in the cluster.

If the pipeline automatically resends the deployment request, it may create duplicate jobs or operations. Therefore, after a timeout, determine whether the operation was accepted and whether work is still running.

Distinguish between:

- **Connect timeout:** failed to establish a connection to the target within the limit.
- **Request timeout:** request failed to transmit or complete processing within the limit.
- **Read/response timeout:** caller did not receive a response on time.
- **Execution timeout:** process or execution engine enforces a maximum runtime.
- **Idle timeout:** no activity observed for a configured period.
- **Overall deadline:** maximum total time for the entire sequence, including retries and polling.
- **Task TTL:** how long a task is allowed to exist before being reclaimed or expired by policy.

Names and semantics vary by tool. Operational documentation must specify which timeout is configured and which component enforces it.

## 6. Designing Layered Timeouts

A deployment workflow may traverse pipeline runners, API gateways, deployment controllers, orchestrators, container processes, and dependencies. Each layer needs appropriate time limits.

For instance, if the overall deadline for a deploy step is 15 minutes, the pipeline must budget part of that for job submission, part for rollout progression, and the remainder for smoke tests. Do not configure every polling call with a 15-minute timeout, as multiple polls could exceed the workflow deadline.

Design considerations:

- Short connect timeouts to detect unreachable endpoints quickly.
- Request timeouts suited to truly synchronous operations.
- An overall deadline covering submission, tracking, and verification.
- Poll intervals that avoid creating unnecessary load on APIs.
- Separate timeouts for startup, readiness, migrations, drains, and smoke tests.
- Buffer time to persist state, collect logs, and run cleanup.

Timeouts should be grounded in operational metrics. For example, if 99% of deployments reach Ready within 4 minutes but certain workloads need 8 minutes to warm up, set deadlines based on service objectives and actual distributions, paired with explicit stop conditions. Do not increase timeouts indefinitely to mask hung rollouts.

When a step exceeds its deadline, the pipeline should transition cleanly: stop waiting, request cancellation if possible, query remote state, preserve logs, and block promotion. Never assume a timeout implies rollback occurred.

## 7. Tracking Asynchronous Tasks with Task IDs

An asynchronous API typically responds immediately after accepting work, before the work completes. The response may include a task ID, operation ID, or status URL.

Example:

~~~http
POST /deployments
Content-Type: application/json

{
  "release": "orders-api-4.8.0",
  "environment": "staging"
}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-8421
Content-Type: application/json

{
  "operationId": "op-8421",
  "state": "queued"
}
~~~

HTTP `202 Accepted` indicates the request was accepted for processing. The caller must store the operation ID and track status via the provided endpoint or event mechanism.

A state machine might include:

~~~text
QUEUED -> RUNNING -> SUCCEEDED
                  -> FAILED
                  -> CANCELLATION_REQUESTED -> CANCELLED
                  -> TIMED_OUT
                  -> UNKNOWN / NEEDS_RECONCILIATION
~~~

Specific states depend on the platform. Some systems add `PENDING`, `RETRYING`, `PARTIALLY_SUCCEEDED`, or `CANCELLED_WITH_SIDE_EFFECTS`.

Every task needs a stable identifier and enough metadata for traceability:

- Task/operation ID.
- Release ID or pipeline run ID.
- Artifact digest and config revision.
- Environment, service, and scope.
- Created, started, updated, and finished timestamps.
- Current state and terminal state.
- Failure reason or safely shareable error details.
- Links to logs, events, or execution details.

Never rely on job display names if names can be reused. Unique IDs distinguish new runs from old tasks or retries.

## 8. Tracking via Polling, Callbacks, and Events

There are three common ways to detect state changes in asynchronous tasks.

### Polling

The caller periodically queries the operation ID:

~~~text
submit task
save operation ID

repeat until deadline:
    read task state
    if succeeded: verify outcome
    if failed: stop with failure
    if cancelled: stop with cancelled state
    wait before next poll
~~~

Polling is simple and easy to integrate into pipelines. However, polling too frequently puts load on the control plane, especially during concurrent releases. Use bounded intervals, backoff, and jitter; respect `Retry-After` headers if provided by the API.

### Callbacks or Webhooks

The execution system sends a callback when the task changes state. This reduces continuous querying but requires a reliable receiver endpoint, sender authentication, retry handling, and duplicate event protection.

Webhooks can be redelivered if the receiver fails to respond. Receivers should be idempotent and store processed event IDs. Never trust a payload merely because it arrives at the right URL; verify signatures, identities, or platform authentication mechanisms.

### Event Streams or Messages

A system can publish events to a queue or event stream. Consumers watch events by operation ID and update state. This suits systems with many workflows or audit needs, but requires handling delayed, duplicate, and out-of-order events.

Whether using polling, callbacks, or events, maintain an authoritative state source for reconciliation. Never let a pipeline depend solely on a callback; callbacks can be lost or arrive after the pipeline already timed out.

## 9. Handling Duplicate, Delayed, and Out-of-Order States

Asynchronous systems can deliver an event multiple times or deliver an older event after a newer one. For instance, a receiver may process `SUCCEEDED` and later receive a `RUNNING` callback delayed in the network or queue.

Define:

- Event ID to identify duplicate events.
- Operation ID to correlate events to tasks.
- Version or sequence number to determine which state is newer.
- Timestamp issued by a trusted state source.
- Valid state transition rules.
- Handling for unknown or unverifiable events.

Do not rely solely on sender machine timestamps because clock skew can scramble ordering. If the system provides a revision or sequence number, prefer that.

State machines should reject backward transitions from terminal states to running states. When receiving conflicting events, query the operation's authoritative state instead of guessing. A task that already `SUCCEEDED` should not be marked `FAILED` simply due to a stale callback, unless the platform explicitly defines mutable post-processing states.

## 10. Timeouts, Cancellation, and Still-Running Tasks

Timeout and cancellation are distinct concepts:

- Timeout means the caller or system ran out of waiting time.
- Cancellation is a request sent to the execution component to stop a task.
- Cancelled is the confirmed state indicating the task stopped per system semantics.
- Cancellation requested only means the cancel request was accepted, not that the work has stopped.

When a pipeline times out, decide whether to send a cancellation. Some tasks cannot be stopped mid-flight, such as committed DDL, cloud resource creations, or provider-accepted transactions. The system may mark cancellation requested and allow the task to finish its current safe step.

Handling procedure:

1. Record the operation ID and timeout timestamp.
2. Query task status from the authoritative source.
3. If still running and cancellation is supported, send an identified cancel request.
4. Track cancellation state until confirmed or deadline expires.
5. If unconfirmable, mark `unknown/needs reconciliation`.
6. Do not re-initiate resource-creating or side-effecting operations until the first attempt's state is resolved.
7. After the task ends, verify actual resources and data.

Do not delete job or operation records immediately upon timeout. Records are vital evidence to determine how far work progressed and aid investigation.

## 11. Safely Retrying Asynchronous Tasks

Retrying a task-creation request can spawn multiple operations if the API lacks idempotency. For example, a pipeline sends `POST /deployments`, times out before receiving the operation ID, and resends. The server may have created the first operation; the second request spawns another.

Mitigate this risk with idempotency keys or client request IDs:

- The caller generates a unique ID for the deployment intent.
- Sends the ID with the initiation request.
- The server ensures repeated requests with the same ID return the existing operation or equivalent result.
- Reusing the same ID with a different payload must be rejected or handled per explicit contract.
- The caller persists the operation ID as soon as it is received.

If the API does not support idempotency, query by release ID, request correlation ID, or metadata after a timeout before resending. Never automatically retry when the first operation's state is unknown.

Retrying polls differs from retrying submissions. Polling reads state and is generally safer, though it still needs backoff and deadlines. Submission can create side effects and requires idempotency or reconciliation.

## 12. Orchestration Gates for Long-Running Tasks

A deployment workflow can include multiple synchronous and asynchronous steps:

~~~mermaid
flowchart TD
    A["Validate release inputs"] --> B["Submit migration operation"]
    B --> C["Save operation ID"]
    C --> D["Track migration"]
    D --> E{"Migration succeeded?"}
    E -- "No" --> X["Block deployment and investigate"]
    E -- "Yes" --> F["Submit application rollout"]
    F --> G["Track rollout operation"]
    G --> H{"Rollout succeeded?"}
    H -- "No" --> Y["Stop or recover per policy"]
    H -- "Yes" --> I["Smoke test and outcome verification"]
    I --> J{"Outcome passed?"}
    J -- "No" --> Y
    J -- "Yes" --> K["Allow promotion"]
~~~

Each gate must define:

- Entry conditions.
- Invoked task and returned identifier.
- Deadline and polling policy.
- Allowed state transitions.
- Actions upon failed, cancelled, timed out, or unknown states.
- Evidence to record.
- Person or system authorized to advance the workflow.

Never allow downstream steps to start simply because the upstream step submitted successfully. For instance, the migration operation must reach a terminal success state and schema verification must pass before application rollout begins. Application rollout must complete and smoke tests must pass before traffic is expanded.

For long workflows, persist state durably so pipelines can resume after runner restarts. Never hold all state solely in environment variables or process memory.

## 13. Persisting State and Resuming After Runner Loss

Pipeline runners may restart, workers may be reclaimed, or CI/CD sessions may expire while remote tasks continue running. Therefore, workflows must save operation IDs and necessary metadata before waiting.

A workflow record might include:

~~~yaml
workflow_id: release-orders-staging-842
release_id: orders-api-4.8.0
environment: staging
steps:
  migration:
    operation_id: op-migrate-842
    state: succeeded
  rollout:
    operation_id: op-rollout-842
    state: running
deadline: "2026-12-02T10:00:00Z"
~~~

This is illustrative data, not a mandatory format. Real systems should store standardized timestamps with explicit timezones, normalized states, and paths to logs/evidence. Never store secrets in workflow records.

When a new runner takes over:

1. Read the workflow record.
2. Query current operation state from the control plane.
3. Compare with persisted state.
4. Update the record from the authoritative state source.
5. Continue polling or proceed to the next step if gates pass.
6. Never resubmit the operation merely because the old runner disappeared.

Establish rules for records abandoned too long, operations no longer queryable, or state sources past retention. When state cannot be verified, transition to `needs reconciliation` and require human or automated reconciliation rather than assuming success.

## 14. Error Classification and Retry Policies

A solid workflow classifies errors before deciding whether to retry:

| Error Type | Example | Action |
|---|---|---|
| Input/configuration | Invalid manifest, missing required variable | Stop; fix input |
| Authentication/authorization | Expired token, insufficient permissions | Stop or refresh credentials per policy |
| Transient infrastructure | Temporary API 503, network reset | Bounded retry if operation is safe |
| Capacity/quota | Out of quota, Pod unschedulable | Wait or adjust capacity per policy |
| Application failure | Crash loop, failing health checks | Stop rollout and investigate |
| Deadline exceeded | Wait time exceeded | Query task, cancel if safe, reconcile |
| Unknown outcome | Caller lost connection after submission | Find existing operation before retrying |
| Partial completion | Some resources updated | Reconcile state and run controlled recovery |

Retry policies should specify maximum attempts, backoff, jitter, and an overall deadline. For resource creation or side-effecting operations, retries require idempotency keys or mechanisms to detect existing operations. Never retry a non-idempotent migration or payment command solely because the pipeline observed a timeout.

## 15. Observing and Auditing Automated Tasks

To investigate workflows, connect pipeline runs, commands, operations, resources, and releases. A task record should show:

- Workflow ID and pipeline run ID.
- Invoked command/action and tool version.
- Exit code and stdout/stderr location.
- Operation ID and state transitions.
- Deadlines, timeouts, cancellation requests, and outcomes.
- Artifact digest, config revision, and target environment.
- Created or modified resources.
- Retry counts, retry reasons, and idempotency key references.
- Smoke tests, health checks, and outcome verification.
- Executing actor or service identity.

Key metrics to track:

| Metric | Purpose |
|---|---|
| Command failure rate | Spot commands or wrappers failing frequently |
| Exit code distribution | Detect unusual spikes in specific error codes |
| Operation duration | Measure execution time of asynchronous tasks |
| Queue wait duration | Separate resource wait time from actual execution time |
| Timeout count | Identify misconfigured deadlines or slow systems |
| Cancellation completion time | Measure duration from cancel request to stop |
| Unknown operation count | Track tasks requiring reconciliation |
| Retry count per workflow | Spot retry storms or unstable operations |

Stdout and stderr should be captured separately or clearly labeled. Never log tokens, passwords, private keys, or sensitive payloads. Use correlation IDs to link logs between the pipeline and execution systems.

## 16. Example: Pipeline Waiting for Asynchronous Migration and Rollout

Suppose a pipeline releasing Orders API must run a migration job before deploying the application. The migration API returns an operation ID and runs for several minutes.

Process:

1. The pipeline submits a migration request with a release ID and stable idempotency key.
2. The API returns operation ID `op-migrate-842`.
3. The pipeline persists the ID in the workflow record.
4. The pipeline polls status with increasing intervals, jitter, and an overall deadline.
5. Once status reaches `SUCCEEDED`, the pipeline reads the migration ledger and verifies the schema.
6. If status is `FAILED`, the pipeline records the error and blocks the rollout.
7. On timeout, the pipeline queries the operation ID. If still `RUNNING`, it may keep waiting within limits or issue a cancellation if policy permits; it does not submit a new migration.
8. When the migration gate passes, the pipeline submits the rollout and saves a separate operation ID.
9. The pipeline waits for rollout completion, then verifies Ready replicas, matching image digest, and smoke tests.
10. Only when outcome verification passes does the pipeline allow promotion.

If the CI runner restarts after step 4, the new runner reads the workflow record and resumes tracking `op-migrate-842`. It does not spawn a second migration. This is why operation IDs and workflow states must be persisted durably.

## 17. Checklist for Exit Codes, Timeouts, and Asynchronous Tasks

Before automating a deployment step, verify:

- [ ] Success exit codes and special codes are defined per the tool's contract.
- [ ] Wrappers, shells, pipeline actions, and container entrypoints preserve the main command's exit code.
- [ ] Stdout and stderr are captured, separated, and scrubbed of sensitive data.
- [ ] Process results are distinguished from task results and outcome verification.
- [ ] Timeout types and the components enforcing each timeout are defined.
- [ ] Overall deadlines cover submission, polling, retries, and verification.
- [ ] Timeouts are not mistaken for remote task termination.
- [ ] Asynchronous tasks have operation IDs and explicit state machines.
- [ ] Polling uses backoff, jitter, limits, and respects `Retry-After`.
- [ ] Callbacks/events are authenticated and handle duplicates or out-of-order delivery.
- [ ] `Cancellation requested` is distinguished from `cancelled`.
- [ ] Submission retries use idempotency or look up existing operations.
- [ ] Workflow state is persisted durably to resume after runner loss.
- [ ] Unknown or partial completion states trigger reconciliation.
- [ ] Release gates open only when tasks reach terminal success and outcome verification passes.
- [ ] Logs, metrics, audits, and operation records are traceable by release ID.

Exit codes tell you what a process reported; timeouts tell you the caller stopped waiting; task IDs and state machines let you track work that continues after the initial request returns. When automation preserves exit codes, persists operation IDs, separates timeouts from cancellations, and verifies final state, pipelines can orchestrate long-running steps without confusing request acceptance with completion.
