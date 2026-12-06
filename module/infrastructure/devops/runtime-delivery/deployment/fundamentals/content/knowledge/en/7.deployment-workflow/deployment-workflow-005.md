# Executing Changes in Trackable Steps

## 1. Why break a deployment change into steps?

A single deployment often modifies multiple components at once: artifact versions, configurations, infrastructure, data, application processes, and traffic flows. If everything is executed in one large command, the operations team struggles to know which steps completed, which step is failing, and what state the system is currently in. During an incident, re-running the entire workflow may repeat actions that already succeeded or further complicate the situation.

Stepwise, observable change execution breaks a deployment into ordered work units with clear start conditions, expected outcomes, and completion evidence. Each step maintains its own state. The system records who or which component executed it, which target was affected, which version was used, how long it took, and what the verification result was.

For example, when releasing a new API version, a workflow might validate the artifact, verify configuration, check the database, deploy one canary replica, confirm readiness, gradually scale replicas, shift traffic, and monitor post-release metrics. If the canary replica fails readiness, the workflow halts at that checkpoint. Operations can inspect logs and state to determine the cause before deciding whether to continue, fix the issue, or revert to the stable version.

A well-structured stepwise change answers five questions:

- **What is changing?** Scope of services, environments, artifacts, configurations, and affected resources.
- **What conditions allow starting?** Permissions, approvals, system health, capacity, and required dependencies.
- **What action does this step perform?** Specific command or operation, target, and dependency order.
- **How do we know the step succeeded?** Expected state, health checks, metrics, logs, or business checks.
- **How do we handle failure?** Stop, safely retry, revert the previous step, or switch to a forward-fix plan.

Step-by-step tracking limits the blast radius of errors, supports investigation and auditing, and allows resuming the workflow from a verified state.

## 2. Model of an observable deployment step

A deployment step should not be just a shell command. It must describe enough metadata for the orchestration system and operators to understand intent, preconditions, and outcomes.

| Element | What to define |
|---|---|
| Step ID | Unique identifier within the deployment |
| Target | Resource or service to be modified |
| Action | Command, API call, or operation to execute |
| Precondition | State that must be true before starting |
| Postcondition | State that must be reached after the action completes |
| Timeout | Maximum time to wait for the step to finish |
| Retry policy | Conditions and safe retry count |
| Evidence | Logs, metrics, status, or check results serving as proof |
| Owner | Accountable team or identity |
| Failure action | How to stop, recover, or escalate upon failure |

For example, a step deploying one API replica might have preconditions that the artifact is verified, required configuration exists, and the cluster has sufficient resources. The action creates a new replica from the selected digest. The postcondition is that the replica starts cleanly, passes readiness, and can connect to the database. Evidence can include deployment ID, workload status, startup logs, and health endpoint results.

Distinguish **action completion** from **change achieving its goal**. A Pod creation command returning success only proves the API server accepted the request; it does not prove the container is running or the application is ready. A step should only be marked successful once its postcondition has been verified.

### Preconditions and postconditions

Preconditions protect the system from starting in an inappropriate state. Examples:

- Correct environment and target host scope.
- Artifact exists, matches digest, and is authorized for release.
- Required configuration and secrets are accessible.
- Databases and dependent services are responsive.
- Sufficient CPU, RAM, disk, and quotas are available.
- No conflicting deployment is modifying the same target.

Postconditions prove the action achieved its intended result. Examples:

- The new version is running on the right group of hosts.
- Readiness and functional checks pass.
- Connectivity to dependencies works.
- Old/new replica counts match the rollout stage.
- Traffic is shifted according to plan.
- Defined error or latency thresholds are not exceeded.

If a postcondition cannot be measured automatically, the workflow must specify the manual evidence, verifier, and how it is recorded. Never mark a step complete merely because no error message was received.

## 3. Planning the change before execution

Before running the pipeline, create a change record to align scope and goals. The record should contain:

- Unique change ID and link to the request or release.
- Target service, environment, region, and resources.
- Artifact version and digest.
- Configuration revision or secret identifiers to use.
- Owner or owning team, approver, and operational communication channel.
- Planned start time, duration, and impact limits.
- Dependencies, execution order, and blocking conditions.
- Known risks, stop criteria, and recovery plan.
- Post-release success criteria.

The change record must link to a versioned execution plan. If the plan changes after approval, the system should record the diff and require re-approval per policy. This avoids a team executing a different plan from the one that was reviewed.

### Dependency and ordering analysis

A deployment workflow is often a directed acyclic graph (DAG), not always a linear list. Some steps must run sequentially; independent steps can run in parallel.

Examples:

- Artifact verification and permission checks can run in parallel if independent.
- Database preparation must finish before a new application version using the new schema starts.
- Readiness checks must happen after the process starts.
- Shifting traffic is allowed only after the new version meets serving conditions.
- Cleaning up the old version occurs only after verification and the observation window ends.

Parallel steps must have separate targets and resources. Do not run two operations in parallel that modify the same configuration, migrate the same schema, or mutate a shared stateful resource without coordination.

~~~mermaid
flowchart TD
    A[Register change and confirm scope] --> B[Verify artifact]
    A --> C[Check permissions and environment]
    A --> D[Check capacity and dependencies]
    B --> E[Preflight checkpoint]
    C --> E
    D --> E
    E --> F[Deploy first batch]
    F --> G[Check process and business metrics]
    G --> H{Within thresholds?}
    H -->|No| X[Stop and diagnose]
    H -->|Yes| I[Deploy subsequent batches]
    I --> J[Shift traffic]
    J --> K[Post-release monitoring]
    K --> L[Close change and store evidence]
~~~

### Sizing steps

Steps that are too large make pinpointing root causes difficult; steps that are too small create excessive orchestration overhead and log noise. Choose step sizes along verifiable boundaries and recovery capabilities. For instance, deploying in batches of 2 or 3 hosts may make more sense than replacing the entire cluster in one step if each batch has independent health checks. For a small, instantly verifiable config change, one step may suffice.

Each step should have one primary objective. If a single step alters the database, rotates secrets, updates the image, and shifts traffic, a failure makes it hard to tell which element broke and hard to revert partially.

## 4. Checkpoints in the deployment lifecycle

A checkpoint is a verification point that the workflow must evaluate before advancing to the next stage. Checkpoints prevent small errors from escalating into system-wide outages.

### Checkpoint 1: Input verification

Before modifying the environment, verify:

- Artifact matches name, version, digest, and build source.
- Signatures or provenance are valid per policy.
- Configuration matches the environment, includes required values, and contains no wrong secrets.
- Migration plan is compatible with currently running versions.
- Deployment target matches cluster, namespace, host, or region.
- Execution identity has least-privilege required permissions.

Checkpoint results should record each check, pass/fail, timestamp, and evidence source. If a mandatory check fails, the workflow must not automatically proceed to deployment.

### Checkpoint 2: Pre-change health and capacity check

Record a pre-deployment baseline: error rate, latency, request rate, CPU, memory, disk space, queue depth, and status of critical dependencies. The baseline indicates whether the system already had issues or an incident appeared after the change.

Check capacity to ensure the system has enough resources for the transition phase. During rolling deployments, old and new versions coexist, requiring capacity for both. If a cluster is already near CPU or RAM limits, creating new replicas can trigger eviction or performance degradation on other workloads.

### Checkpoint 3: Post-batch verification

After each batch, check:

- New processes started and reached readiness.
- Liveness is stable without continuous restarts.
- Required connections operate properly.
- Error rate, latency, and business metrics stay within thresholds.
- Ready replica count meets requirements.
- Logs show no abnormal initialization or configuration errors.

Proceed to the next batch only when conditions pass. If stabilization time is needed, set an observation window aligned with traffic and application processing cycles.

### Checkpoint 4: Traffic shift verification

After the new version is ready, inspect routing, load balancers, service discovery, or ingress. Confirm real traffic reaches the right version rather than only checking that configuration was updated. Synthetic requests or a controlled test transaction can confirm the end-to-end path.

### Checkpoint 5: Post-release verification

After rollout completes, continue monitoring for an appropriate period. Compare metrics against baseline and release criteria. Confirm logs, metrics, tracing, alerts, dashboards, and operational documentation reflect the new version. Close the change only when post-release conditions are satisfied.

## 5. Tracking progress with states and evidence

A workflow can use states such as:

| State | Meaning |
|---|---|
| PLANNED | Plan has been created |
| APPROVED | Approval requirements met |
| READY | Pre-execution conditions pass |
| RUNNING | Executing one or more steps |
| PAUSED | Paused at a checkpoint or by operational request |
| FAILED | A step failed and requires handling |
| SUCCEEDED | All steps and final verifications passed |
| ROLLED_BACK | Defined recovery plan has been executed |
| CANCELLED | Change cancelled before completion |

State names may vary across CI/CD tools or orchestration platforms. What matters is that the state reflects actual reality. For example, a workflow that finished running but still has an unpassed verification step should not be marked SUCCEEDED.

### Execution logs

Each event should include fields such as:

- Change ID and Step ID.
- Service, environment, target, and batch.
- Artifact version/digest or configuration revision.
- Executing actor or service identity.
- Start time, end time, and duration.
- Before/after state, outcome, and error code.
- Links to logs, metrics, traces, or test reports.
- Retry count and retry reason if applicable.

Do not log secrets, tokens, or sensitive data. Use non-sensitive secret version IDs or key IDs to correlate events. Logs should have consistent timestamps and controlled edit/delete permissions for auditing.

### Progress is more than a percentage

A progress percentage is only useful when steps have clear weights and completion criteria. A workflow showing 90% while stuck on a critical traffic-shift step can be riskier than one at 50% whose remaining steps are independent and low-impact.

Dashboards should display:

- Current step and completed steps.
- Steps waiting on conditions or approvals.
- Deployed batches and ready replica count.
- Checkpoint pass/fail status and check timestamp.
- Most recent error, retry count, and owner.
- Key metrics compared to baseline and stop thresholds.
- Rollback or recovery step status if triggered.

## 6. Retries, idempotency, and resuming from checkpoints

A step can fail due to timeouts, dropped connections, or slow target responses. It is not always obvious whether the action actually took place. For instance, a client sends a create-resource request, the server creates it, and the response is lost. If the client retries without checking state, duplicate resources may be created.

**Idempotency** is the property where executing the same operation multiple times produces the same final state as executing it once, within defined scope and conditions. For example, declaring the desired state of a deployment and letting a controller reconcile is usually safer than sending an imperative command to add another replica on every retry.

For each step, determine:

1. Is the action idempotent?
2. If the response is lost, how do we check whether the action occurred?
3. Is there an idempotency key or step execution ID to prevent duplication?
4. Does retrying create side effects, costs, or duplicate data?
5. Are there limits on retry count, timeout, backoff, and jitter?

Some operations are not idempotent by default, such as incrementing a balance, sending notifications, creating orders, running data migrations, or issuing a new credential. These steps require transactions, idempotency keys, processed-record tables, preconditions, or state-checking mechanisms before re-running.

### Resuming after a pause

The workflow must persist durable checkpoints after each verified step. Upon resuming, the system reads the actual target state, compares it against recorded outcomes, and runs only the missing steps. Never rely solely on in-memory state from a lost runner.

For example, a runner crashes after creating three new replicas but before updating the completion log. When resuming, the workflow should query cluster state, determine whether those three replicas already exist and are ready, and then decide whether to continue or re-execute. This reconciliation avoids duplicating resources and keeps workflow state aligned with the real system.

### Retry conditions

Retries suit transient errors such as timeouts or HTTP 503s if the action is safely repeatable or its outcome can be verified. Configuration errors, HTTP 403 permission errors, missing artifacts, or checksum mismatches require fixing the root cause rather than retrying indefinitely.

Exponential backoff and jitter prevent multiple runners from retrying simultaneously. After reaching the maximum retry limit, the step should transition to FAILED or PAUSED and require diagnosis under policy.

## 7. Coordinating concurrent changes and controlling scope

Two workflows modifying the same service or resource can overwrite each other's state. For example, one pipeline updates the image while another changes deployment configuration. The result can be the new image running with old configuration, or a later deployment accidentally overwriting an earlier one.

Control concurrency using one or more mechanisms:

- Locks scoped by service, environment, namespace, or resource.
- Deployment queues to serialize changes to the same target.
- Optimistic concurrency/version checks to detect state changes since planning.
- Time-bounded leases with renewal to prevent permanent locks.
- Rules separating independent changes so safe parallelism remains possible.

Locks must be released when a workflow finishes, fails, or is cancelled. If a runner disconnects, leases or timeouts help the system reclaim coordination control. However, before granting access to another workflow, verify whether the old task is still executing on the target system.

Deployment scope should be constrained via explicit target lists or reviewed selectors. Avoid overly broad selectors, such as every host carrying a generic label, as they can affect the wrong environment or service group. Before execution, the workflow should preview the expected target count and list to catch scope errors.

## 8. Stopping, recovering, and handling mid-flight failures

When a checkpoint fails, the workflow should transition to PAUSED or FAILED depending on severity. Do not proceed with steps that depend on an unfulfilled outcome. Independent steps may continue only if they do not increase risk and policy permits.

Distinguish three recovery approaches:

- **Retry:** re-run the same step after confirming a transient error and operation safety.
- **Compensation:** perform a compensating action to bring the system to an acceptable state, such as deleting a newly created resource not yet receiving traffic.
- **Rollback:** restore the prior version or configuration following a defined procedure.

Not all changes can be rolled back completely. Data migrations, sent notifications, external side effects, or permission changes may be irreversible. For these cases, design forward-fix steps or compensating actions in advance. For example, if a schema was expanded and the new version wrote data in the new format, reverting to the old application is safe only if the schema remains compatible with the old version.

### Recovery record

When a workflow halts midway, the record should show:

- Last step verified as successful.
- Failing step and whether the action may have occurred.
- Resources modified and their current state.
- Which version is currently receiving traffic.
- Compensation or rollback steps already executed.
- Residual risks and accountable owner.
- Conditions required to resume or close the incident.

Before rolling back, verify actual state and data dependencies. Rollback should not be triggered simply because a pipeline exited non-zero; determine whether the service is affected, which changes were applied, and which recovery option is safe.

## 9. Example: deploying an API version in checkpointed batches

A team needs to release `orders-api` version 2.5.0 to a production cluster currently running six replicas. The plan sets batch size to two replicas. The artifact has been tested and stored in the registry by digest; production configuration has its own version.

| Step | Action | Completion condition |
|---|---|---|
| 1 | Verify change record, approval, and six-replica scope | Correct service, environment, and accountable owner |
| 2 | Check artifact digest, signature, and configuration | All inputs valid |
| 3 | Check baseline, capacity, and dependencies | No blocking thresholds; sufficient resources for batch |
| 4 | Deploy first two replicas | Two new replicas start and pass readiness |
| 5 | Check API and metrics | No error spike; latency within bounds |
| 6 | Deploy next two replicas | Four new replicas pass readiness |
| 7 | Repeat checks and deploy final two replicas | Six new replicas ready |
| 8 | Complete traffic shift per plan | Routing and synthetic requests confirm new version |
| 9 | Monitor post-release | Metrics stable through observation window |
| 10 | Close change and save evidence | Logs, metrics, digest, and verification results stored |

If step 4 fails, the workflow halts before replacing the next batch. The team checks startup logs, configuration, and database connectivity. If the two new replicas are not receiving traffic and the old version remains healthy, the team can remove or keep the failed replicas for diagnosis, fix the cause, and resume from the verified checkpoint. If step 8 drives up the error rate, the team halts traffic shifting and triggers the defined recovery plan.

In this example, per-batch status matters far more than a pipeline reporting an overall percentage. Operators can see whether two, four, or six replicas are ready and know the exact next checkpoint.

## 10. Common workflow design mistakes

| Issue | Consequence | Improvement |
|---|---|---|
| One step performs too many changes | Hard to find root cause and hard to recover partially | Split by single goal and verification boundary |
| Checking exit codes only | Command succeeds while application is not yet ready | Define postconditions and health checks |
| No durable checkpoints | Runner crash forces re-running everything | Persist per-step state and reconcile targets |
| Unbounded retries | Increases load, repeats side effects, or masks errors | Limit retries, add backoff, and classify errors |
| Two pipelines edit the same resource | Overwrites configuration or creates inconsistent state | Locks, queues, or version checks |
| No baseline | Hard to tell if errors pre-existed or followed deploy | Collect pre-change metrics |
| Not verifying traffic | Routing config looks right but requests still hit old version | Synthetic requests and actual backend checks |
| Closing changes too early | Misses post-release errors | Clear observation window and close criteria |
| Logs missing change/step IDs | Hard to correlate events between pipeline and target system | Structured logging with correlation IDs |
| Overly broad selector scope | Impacts wrong hosts or environments | Preview targets and confirm count before running |

## 11. Checklist before, during, and after execution

**Before running:**

- [ ] Change record identifies service, environment, target, and owner.
- [ ] Execution plan is versioned and approved under policy.
- [ ] Each step defines precondition, action, postcondition, timeout, and failure action.
- [ ] Dependencies and step ordering are defined.
- [ ] Artifact, digest, configuration, and secrets are verified.
- [ ] Baseline, capacity, and dependency health are recorded.
- [ ] Batch size, stop thresholds, and observation window are set.
- [ ] Locks or concurrency protections are ready.

**During execution:**

- [ ] Each step records status, timestamps, actor, and evidence.
- [ ] Checkpoints are evaluated before advancing steps.
- [ ] Retries apply only when operations are safe and errors are recoverable.
- [ ] Workflow halts when mandatory conditions fail.
- [ ] Target state is reconciled when a runner resumes after interruption.
- [ ] Dashboard displays batches, health, metrics, and latest errors.
- [ ] No secrets or tokens appear in logs.

**After execution:**

- [ ] Actual version and configuration match the approved plan.
- [ ] Traffic reaches the right version and critical business flows work.
- [ ] Post-release metrics pass thresholds within the observation window.
- [ ] No unhandled cleanup or recovery steps remain.
- [ ] Evidence and audit logs are stored with the Change ID.
- [ ] Locks are released and the change status is closed accurately.
- [ ] Lessons from incidents or deviations are updated in runbooks.

## 12. Connecting to deployment automation

CI/CD tools and orchestration systems can automate many steps: verifying artifacts, calling deployment APIs, waiting for readiness, collecting metrics, pausing on threshold breaches, and recording state. However, automation is only reliable when each step has a clear input/output contract, controllable actions, and verifiable evidence.

Workflows can be expressed as pipeline YAML, runbooks, state machines, or DAGs. Regardless of tooling, the design must still manage identities, least privilege, secrets, timeouts, retries, concurrency, checkpoints, and auditing. For steps with high impact or low reversibility, manual approval at checkpoints may be required before proceeding.

When changes are broken into small, observable steps, operations teams know where the system stands, what changed, and which conditions remain unmet. The ability to pause, reconcile, and resume from verified checkpoints makes deployments easier to control, reduces duplicated work, and generates clear evidence for post-release evaluation.
