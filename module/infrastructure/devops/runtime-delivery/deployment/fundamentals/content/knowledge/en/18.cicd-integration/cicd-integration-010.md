# Managing Retries, Reruns, and Approval Accountability When Failures Occur

A CI/CD pipeline can fail for many reasons: flaky networking, temporary registry unavailability, disconnected runners, genuine test-detected bugs, misconfiguration, or a partially completed deployment operation. When failure strikes, teams must decide whether to retry a step, rerun a job, rerun the entire workflow, fix the root cause and start a new execution, or halt for an accountable person to evaluate.

Retrying is not simply running a command one more time. A step may have mutated the target system before the runner lost connectivity while waiting for the response. Rerunning without checking state can duplicate resources, send notifications twice, re-run migrations, or misroute traffic. For production operations, resuming also depends on approval scope and decision-maker accountability.

**Retry** means automatically or deliberately re-attempting a failed or indeterminate operation. **Rerun** means re-executing a job or workflow, potentially spanning multiple steps that already ran. **Approval** is the decision authorizing a specific action within a defined scope and set of conditions. All three concepts must be managed alongside execution records so it is clear what ran, what is permitted to run next, and who is accountable.

## 1. Distinguishing retry, rerun, and a new execution

CI/CD platforms may label re-execution actions differently. Operationally, identify the exact scope each action executes:

| Action | Scope | When appropriate | Risks to consider |
|---|---|---|---|
| Retry a request/command | One small operation inside a step | Recoverable transient error and operation is safe to repeat | Side effects may already have occurred despite client timeout |
| Retry a step | Re-execute a specific step in a job | Step is independent, inputs remain valid, and prior state is known | Step may depend on outputs or side effects of an earlier step |
| Rerun a job | Re-execute an entire job, usually multiple steps | Job can safely re-run from scratch or checks existing state | Earlier steps that already succeeded may run again |
| Rerun workflow | Re-run the whole pipeline or part of a workflow per platform | Faults span multiple jobs or validation flow must be replayed | Builds/deploys/notifications may repeat and inputs may have drifted |
| Create new execution | Start a fresh run with a defined revision or parameters | Code/config was fixed or a distinct execution record is needed | May produce a different artifact requiring re-testing/re-approval |

Never treat retry and rerun as equivalent. Retries are typically bounded around a single operation; reruns can repeat many actions that previously succeeded. Before clicking rerun, verify which jobs the platform will re-execute, which steps are skipped, which outputs persist, and whether approvals remain valid.

## 2. Classifying root causes before retrying

Retries work best for transient failures. If the cause is a logic defect, bad configuration, or unmet prerequisite, retrying with identical inputs usually repeats the failure and can add load.

| Error category | Examples | Handling approach |
|---|---|---|
| Transient errors | Brief DNS timeout, HTTP 503, registry throttling, connection reset | Bounded retries with backoff and jitter if operation is safe |
| Recoverable resource errors | Runner disconnect, node temporarily unavailable, lock contention | Inspect system state, then retry once conditions recover |
| Input/configuration errors | Wrong image tag, missing required variable, invalid manifest | Fix inputs and start a new execution; retrying same config does not help |
| Logic or test failures | Failing unit test, bad migration constraint, failed policy check | Stop and fix root cause; do not retry just to turn status green |
| Permission errors | Expired token, role missing permissions, missing approval | Restore identity/permissions properly; do not broaden privileges arbitrarily |
| Indeterminate outcomes | Client timeout after sending deploy command, runner disconnect after resource creation | Query target system state before deciding to retry |
| Partial failures | Some replicas updated while others did not; partial batch committed | Record state, find checkpoint, and resume under control |

An HTTP 500 is not always transient; it can be a deterministic application error. An HTTP 429 may require honoring `Retry-After`. A timeout does not prove the server never executed the action. Combine error codes, operation semantics, server logs, and target system state.

## 3. Designing a bounded retry policy

A retry policy should clearly define start conditions, retryable error types, maximum attempts, and wait intervals. Never retry indefinitely, as pipelines can tie up runners, overload dependencies, or delay incident detection.

Common components include:

- **Retryable errors:** list of recoverable faults, such as specific HTTP codes, connection errors, or transient lock errors.
- **Maximum attempts:** upper bound on attempts, clearly specifying whether the initial try counts toward the total.
- **Backoff:** increasing delay between attempts.
- **Jitter:** randomness added to wait times so multiple jobs do not retry in lockstep.
- **Overall deadline:** maximum total duration allowed for the operation or step.
- **Retry budget:** cap on retries within a time window or by failure ratio.
- **Stop conditions:** errors requiring immediate halt, such as validation, permission, or data incompatibility errors.
- **Observability:** recording attempt number, cause, wait duration, and outcome of every try.

Conceptual configuration example:

```yaml
retryPolicy:
  maxAttempts: 4
  initialDelaySeconds: 2
  backoffMultiplier: 2
  maxDelaySeconds: 20
  jitter: true
  retryOn:
    - connection_reset
    - http_503
    - rate_limited
  stopOn:
    - invalid_configuration
    - permission_denied
    - validation_failed
  overallTimeoutSeconds: 90
```

This illustrates structure, not a universal schema across CI/CD engines. Verify how your platform counts attempts, handles timeouts, and classifies exit codes. Total elapsed time must account for execution time per attempt, wait intervals, and runner startup overhead.

## 4. Exponential backoff and jitter

If many jobs retry immediately when a service recovers, they can trigger a new traffic spike. Exponential backoff lengthens wait intervals across attempts; jitter spreads retry timing across jobs.

A simple formula:

\[
delay_n = min(maxDelay, initialDelay \times multiplier^{n-1}) + jitter
\]

Where `n` is the next retry attempt index. Full jitter—picking a random delay between 0 and the computed backoff—or a library-appropriate variant can be used.

For example, with a 2-second initial delay and multiplier 2, base intervals are 2, 4, and 8 seconds before capping and jitter. If the server returns `Retry-After`, clients should honor it within configured policies and deadlines.

Backoff only eases retry pressure; it does not fix root causes. If a dependency suffers a prolonged outage, pipelines should exhaust their retry budget, record clear status, and escalate to incident handling instead of waiting indefinitely.

## 5. Idempotency: a prerequisite for repeating operations

An idempotent operation can be executed multiple times with the same inputs without altering final state beyond the first successful execution. For example, setting a resource to a desired configuration is often idempotent with declarative tools; creating a new resource without a stable identifying key may not be idempotent.

Examples:

- **Usually easy to make idempotent:** applying declarative desired-state manifests, syncing configuration by revision, updating a field by fixed ID.
- **Requires extra design:** creating databases, creating release records, creating users, creating buckets, running batch imports.
- **Often carries hard-to-repeat side effects:** sending email/SMS, charging payments, firing webhooks, publishing announcements, deleting data, or triggering external jobs.

Techniques supporting idempotency:

- Use a unique idempotency key or operation ID per logical action.
- Use stable resource names/IDs and check whether the resource exists before creating.
- Use upsert or desired-state reconciliation instead of blind create commands.
- Persist durable execution state before/after side effects.
- Use unique constraints or deduplication keys to block duplicate processing.
- Query target system state prior to retrying when the prior outcome is unknown.

Idempotency keys must stay identical across retries of the same logical action. Generating a new key on every attempt causes the receiving system to treat them as distinct operations and execute side effects multiple times.

## 6. Indeterminate outcomes after timeouts

One of the most dangerous cases occurs when a runner sends a command, the target system executes it, and the response fails to return. The pipeline sees a timeout and may assume failure while production state already changed.

For example, a job calls an API to create a release. The API creates release `rel-1042`, but the connection drops before returning the response. If the job retries with a fresh create request, a second release may be created.

Safe handling sequence:

1. Record the operation ID or request ID before sending the command.
2. On timeout, mark the outcome as `unknown` or `pending_reconciliation`, never automatically failed.
3. Query the target system by operation ID, resource ID, or deployment ID.
4. If the operation already completed, retrieve current status and proceed to verification.
5. If confirmed not to have occurred, retry with the same idempotency key.
6. If state is partial or indeterminable, halt automation and hand over to an operator.

Never treat missing output on a runner as proof that the target system stayed unchanged. Production operations need APIs or read mechanisms to reconcile state before repeating actions.

## 7. Which step to retry and where to rerun from?

Choose re-execution scope based on inter-step dependencies and side effects already produced.

A job may consist of:

1. Check out source.
2. Build artifact.
3. Run tests.
4. Publish artifact.
5. Deploy staging.
6. Verify staging.
7. Wait for production approval.
8. Deploy production.
9. Verify production.

If staging verification fails due to a temporary test endpoint timeout, retrying only the verification step can work after confirming staging remains in the right state. If build fails due to a compile error, retrying the same source helps nothing. If production deploy times out, query deployment state before rerunning. If source changed after the build, never reuse an approval tied to the old artifact digest for a new artifact.

Before rerunning, check:

- Which steps succeeded and whether their outputs remain valid?
- Which steps will re-execute under the platform's rerun behavior?
- Will any step create duplicate side effects or resources?
- Do artifact/config revisions still match the intended target?
- Are approvals, secrets, and permissions still valid?
- Is another execution already running against the same environment or release?

## 8. Retrying and rerunning data migrations

Migrations require strict controls because they modify schemas or data. Never rerun a migration merely because the job reported a timeout.

Before retrying a migration, determine:

- Is the migration atomically transactional or can it finish partially?
- Does the migration tool store version/checksum and applied status?
- Are there per-batch checkpoints?
- Is the script idempotent or guarded by preconditions before altering objects?
- Is a migration lock held by another execution?
- Was new live data written while the migration ran?
- Does a verified backup or recovery plan exist?

For batched migrations, persist checkpoints and processed record counts. On rerun, resume from the checkpoint or safely skip completed ranges per defined rules. For non-repeatable migrations, inspect actual schema/data and migration history before deciding to repair state or write a compensating migration.

Never manually edit migration history solely to make a pipeline turn green without verifying the database is actually in the expected state. Doing so causes different environments to believe the same migration ran while actual schemas diverge.

## 9. Retrying during deployments and rollouts

Deployments can leave partial state: some replicas updated while others remain on the old version; green receives partial traffic; migrations ran while verification remains incomplete.

When a deploy fails:

1. Determine desired state versus actual state of the workload.
2. Record artifact/config revisions across instance groups or regions.
3. Inspect traffic routing, readiness, and replica counts.
4. Identify which actions succeeded and which never ran.
5. Check related migrations, queues, jobs, and side effects.
6. Decide whether to continue rollout, halt, roll back, or roll forward based on current state.

If the deployment tool uses desired-state reconciliation, re-applying the same manifest may converge cleanly. However, hooks, migrations, notifications, or accompanying shell commands might not be idempotent. Evaluate the entire workflow, not solely the main deploy command.

Do not raise retry counts to force a rollout through when health checks keep failing. When signals indicate genuine defects, stop the rollout and preserve healthy capacity for investigation.

## 10. Retrying tests and controlling flaky tests

Tests can fail due to product defects or unstable test environments. A flaky test yields inconsistent outcomes across runs without meaningful changes to inputs or code.

Retrying tests helps distinguish transient glitches, yet can hide real bugs if a pipeline marks pass whenever one out of several tries succeeds.

Apply these practices:

- Record every attempt, not only the final outcome.
- Preserve the initial test failure and that attempt's logs/traces.
- Distinguish `passed_first_attempt` from `passed_after_retry`.
- Enforce a small retry budget limited to defined test suites and error classes.
- Never allow security, policy, or data-integrity tests to retry past a failure.
- Track flaky test rates and assign owners to fix unstable tests.
- For critical release gates, enforce pass/fail decisions per documented policy.

For example, if an integration test passes only on the third attempt after two timeouts, the pipeline should record the flaky/retry event and potentially require extra checks instead of reporting an unqualified `green` status.

## 11. Concurrency, locks, and concurrent reruns

Two executions deploying the same service or running the same migration can contend on resources. A manual rerun while an older execution is still active creates unpredictable state.

Control mechanisms include:

- **Concurrency groups:** allow only one execution per target group at a time, or enforce clear cancel/queue policies.
- **Environment locks:** lock an environment during operations requiring exclusivity.
- **Database advisory locks/migration locks:** block concurrent schema migrations.
- **Leases/leader election:** ensure only one worker executes an exclusive task.
- **Optimistic concurrency:** detect state changes since the execution's initial read.
- **Cancellation policies:** define whether newer executions cancel older ones or wait.

Locks need timeouts, owner tracking, and cleanup mechanisms when runners die. Never create infinite locks or clear locks manually without confirming the owning process has stopped. If an execution is cancelled mid-flight, inspect side effects before starting another execution.

## 12. Approvals are scoped decisions

An approval authorizes one action within a defined scope. It is not blanket authorization for every subsequent rerun.

An approval record should bind to:

- Service and release/deployment ID.
- Exact artifact digest or reviewed version.
- Environment, region, cluster, or resource scope.
- Permitted action type: deploy, migration, traffic switch, rollback, or destructive action.
- Approving person/role and timestamp.
- Accompanying conditions, limits, or exceptions.
- Validity duration or invalidation triggers.

If the artifact digest, config revision, migration plan, or environment scope changes significantly, re-evaluate approval. Staging approval does not automatically authorize production. Approval to deploy a new version does not automatically authorize destructive migrations or resource deletions.

## 13. Assigning accountability when pipelines fail

Accountability should be clear by role and impact level. A small organization may combine several roles, yet decisions and actions must still be recorded.

| Role | Primary responsibility |
|---|---|
| Change owner | Describes change, assesses risk, prepares tests and recovery plan |
| Pipeline maintainer | Designs retry policies, execution state, logs, and safe rerun mechanics |
| Release operator | Monitors rollout, verifies status, and documents exceptions |
| Approver | Evaluates evidence and authorizes actions within assigned scope |
| Service owner | Accountable for SLOs, business impact, and operational decisions per workflow |
| On-call/SRE | Investigates runtime signals, coordinates containment and incident recovery |
| Data owner/DBA | Assesses migrations, data integrity, backup/restore, and rollback feasibility |

The approver is not necessarily the person executing commands. Command executors must stay within the approved scope and record actual actions taken. When failures occur, define who can halt pipelines, who can trigger rollbacks, and who decides to proceed under exceptions.

## 14. Handling failures requiring additional approval

An execution can begin as planned yet encounter a situation outside its original approval scope. For example, a deployment needs extra permissions, a migration preview reveals unexpected data deletion, or a rollback requires shifting traffic to another region.

In such cases:

1. Pause before executing the unapproved impactful step.
2. Record current state and steps already executed.
3. Produce fresh evidence: plan, diff, impact scope, affected data, and recovery plan.
4. Identify the right owner/role authorized to decide.
5. Request approval for the new action and scope; link it to the active or subsequent execution.
6. Proceed only once approval conditions are satisfied.
7. Record the outcome and any deviations from the original plan.

Never reuse an old approval after changing the artifact, target, or operation merely because the pipeline shares a name. Likewise, never widen a service account's privileges to bypass permission failures without review.

## 15. Cancelling executions and handling partial state

Cancel is not synonymous with rollback. Cancelling a workflow usually tells the runner to stop executing subsequent steps; operations already sent to target systems may keep running.

After cancellation:

- Identify the active step and whether it supports safe cancellation.
- Query target system state to see whether operations finished or continue in the background.
- Inspect modified resources, replicas, traffic, migrations, and messages.
- Collect logs from the prior attempt and persist execution state.
- Release locks/leases owned by the cancelled run after verification.
- Start a rerun only after determining the resume point and idempotency preconditions.

For partial rollouts, you may need to complete the rollout or proactively roll back updated cohorts. Never leave a subset of new instances running indefinitely without knowing whether they take traffic or write version-sensitive data.

## 16. Example: deploy timeout after target system updated

Suppose a pipeline calls an API to deploy `orders-api:2.5.0` to production. The API updates 6 of 10 replicas and starts rolling out, but the runner times out before receiving the result. The job reports failed.

A safe handling path:

1. Do not immediately rerun the entire workflow.
2. Use the recorded deployment ID or operation ID to query the target system.
3. Confirm actual state: 6 new replicas, 4 old replicas; traffic served under active routing.
4. Check readiness, error rates, migrations, and data compatibility.
5. If the rollout is progressing healthily, resume tracking or call the deployment tool's idempotent resume action.
6. If health checks fail, halt rollout and evaluate rollback against data state.
7. Link the new execution or follow-up attempt to the original deployment rather than creating an unrelated release.
8. Update evidence with the final outcome and runner timeout cause.

In this case, the job status is failed while the deployment status is not necessarily failed. Separate pipeline control outcomes from actual target system state.

## 17. Example: retrying a notification job could duplicate side effects

Suppose a pipeline sends a release notification to a ticketing system. The system accepts the request and creates a ticket, yet the runner times out before receiving the ticket ID. Retrying with a fresh create call could create two tickets for the same release.

The solution should:

- Generate a deterministic operation ID from the release ID and notification type.
- Send that operation ID as an idempotency key if the API supports it.
- On timeout, query tickets by operation ID or external reference.
- If the ticket already exists, capture its ID and record success rather than creating another.
- If the API lacks idempotency or lookup support, transition to requiring manual reconciliation before retrying.

This example shows that auxiliary pipeline steps also carry side effects. Do not protect only the deploy step while neglecting notifications, tickets, cleanup, or inventory updates.

## 18. Tracking retry quality and operational effectiveness

Excessive retries can mask reliability problems. Track not only final pipeline success rates, but also retry counts and root causes.

Useful metrics:

- Retry count by step, error category, and service.
- First-attempt pass rate versus pass-after-retry rate.
- Manual rerun rate and rerun reasons.
- Number of executions entering `unknown` state or requiring reconciliation.
- Time from initial failure to recovery.
- Count of repeated operations or duplicate side effects.
- Count of supplemental, expired, or rejected approvals.
- Frequency of partial rollouts and duration spent in partial state.
- Flaky test rate and tests requiring frequent retries.

Dashboards should clarify whether retries help recover from transient glitches or merely delay surfacing systemic bugs. A pipeline boasting 99% final success while routinely needing five retries often signals underlying quality or infrastructure trouble.

## 19. Checklist before enabling retries or permitting reruns

**Error classification and policy**

- [ ] Transient, configuration, logic, permission, and indeterminate failures are classified.
- [ ] Retryable errors and immediate-stop errors are explicitly listed.
- [ ] Max attempts, backoff, jitter, timeouts, and retry budgets are configured.
- [ ] `Retry-After` headers or dependency rate limits are respected where applicable.

**Safety on repetition**

- [ ] Steps are idempotent or use operation IDs/idempotency keys.
- [ ] Target system state can be queried after timeouts.
- [ ] Long batches/migrations support checkpoints and resumption.
- [ ] Side effects, duplication risks, and compensation paths are identified.
- [ ] No other execution holds a lock or mutates the same environment.

**Reruns and approvals**

- [ ] Exactly which jobs/steps will rerun is known.
- [ ] Artifacts, configs, targets, and source revisions still match intended goals.
- [ ] Approvals bind to the exact artifact, environment, and action type.
- [ ] Scope or plan changes trigger re-approval as required.
- [ ] Roles authorized to halt, roll back, and approve are defined.

**Evidence and verification**

- [ ] Each attempt carries an execution/attempt ID and retry reason.
- [ ] Logs capture before/after states and target system outcomes.
- [ ] Partial success, timeouts, cancellations, and unknown states are distinguished.
- [ ] Post-rerun checks verify actual runtime state.
- [ ] Retry rates and flaky behaviors are tracked to resolve root causes.

## 20. Common mistakes

- **Retrying all errors:** repeating configuration or logic errors wastes resources and delays investigation.
- **Retrying immediately:** concurrent jobs can unleash retry storms onto recovering dependencies.
- **Unbounded retry counts:** pipelines wait indefinitely and hide prolonged outages.
- **Assuming timeout means nothing happened:** the target system may have finished while the response dropped.
- **Rerunning an entire workflow to fix one step:** builds, deploys, or notifications may execute again.
- **Skipping idempotency design:** duplicates resources, migrations, or transactions during retries.
- **Treating cancel as rollback:** submitted operations may keep running on target systems.
- **Retaining approvals after artifact changes:** approvers reviewed different contents from what deploys.
- **Allowing generic approvals:** unclear environment, resource scope, or permitted actions.
- **Checking only pipeline status:** ignores runtime state and partially altered data.
- **Retrying tests just to turn green:** conceals flaky tests and product bugs.
- **Failing to record decision makers:** obscures accountability when halting, continuing, or rolling back.

Retries and reruns must be grounded in error type, live state, and safe repeatability of each step. Bound attempts, apply jittered backoff, verify state after timeouts, bind approvals to exact artifacts and scopes, and persist evidence for every attempt. When a step can produce non-repeatable side effects, pipelines must reconcile before retrying; when failures exceed approved scope, pause and escalate to the rightful owner. Managed this way, CI/CD recovers cleanly from transient faults without turning a rerun into a fresh incident.
