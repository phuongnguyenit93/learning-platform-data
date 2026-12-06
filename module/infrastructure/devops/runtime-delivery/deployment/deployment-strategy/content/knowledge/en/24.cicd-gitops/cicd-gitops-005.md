# Managing Cancellation, Resumption, and Reruns After Workflow Interruption

> **Lesson Scope:** CI/CD and GitOps within module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides controlling pipeline lifecycles when users cancel, workflows time out, runners disconnect, deployment steps are interrupted, or a new run supersedes an older run. The focus is distinguishing cancel, resume, and rerun; determining per-step state; ensuring operations can be safely retried; preserving artifact/release identity; and coordinating pipelines with GitOps controllers to avoid partial deployments or unintended state overwrites.

## 1. Why Do Pipelines Need Cancellation, Resumption, and Rerun Mechanisms?

A deployment pipeline has multiple steps and can take anywhere from several minutes to hours:

~~~text
Commit
  |
  v
Validate -> Test -> Build -> Scan -> Publish artifact
                                      |
                                      v
                              Approval / Change gate
                                      |
                                      v
                           Deploy candidate to staging
                                      |
                                      v
                              Integration tests
                                      |
                                      v
                         Production rollout / GitOps sync
                                      |
                                      v
                          Observe -> Promote / Complete
~~~

A pipeline can be interrupted at any point:

- A user clicks Cancel after discovering a bad commit.
- A new commit renders the old run unnecessary.
- A runner/agent disconnects or runs out of resources.
- A job exceeds its timeout.
- Registry, cluster, cloud API, or secret manager becomes temporarily unreachable.
- Approval is revoked or the change window closes.
- The deploy pipeline updated desired state but has not yet received a response from the controller.
- A migration or external operation succeeded, yet the job died before recording state.

Merely clicking Run again for the entire pipeline can build a different artifact, re-publish a tag, run migrations twice, or send a duplicate deploy command. Merely clicking Cancel may leave the deployment or GitOps reconciliation still running on the cluster side.

Therefore, pipelines must maintain durable per-step state—knowing which steps completed, which are running, which have indeterminate side effects, and what conditions permit resumption.

## 2. Distinguishing Cancel, Resume, Rerun, and Retry

These four operations serve different purposes:

| Operation | Meaning | Scope |
| --- | --- | --- |
| **Cancel** | Request stopping a running execution or task | Run, job, or deployment operation |
| **Resume** | Continue a workflow from a valid checkpoint after interruption | Remaining steps within the same release context |
| **Rerun** | Create a new execution for part or all of a workflow | Job, stage, or entire pipeline |
| **Retry** | Re-attempt an operation that failed due to a transient error | A specific operation, per policy |

For example:

- Unit tests fail because the runner temporarily cannot download dependencies: retrying the test job may be appropriate.
- Pipeline built and scanned the artifact and is awaiting approval: resume after approval is granted.
- A deploy job timed out, though the cluster may have received the manifest: reconcile cluster state before retrying deploy.
- A new commit supersedes an old commit before publish: cancel the old run and start a new run for the new commit.
- A migration committed, yet the runner disconnected: do not blindly re-run; inspect the migration ledger before resuming.

Cancel does not mean rollback. Resume does not mean skipping all prior checks. Rerun is not safe by default if earlier steps had side effects. Retry requires knowing whether the operation is idempotent.

## 3. Pipeline State Model

A pipeline should have explicit states at both the run level and the job/step level.

| State | Meaning | Common Action |
| --- | --- | --- |
| QUEUED | Waiting for runner or concurrency slot | Wait or cancel |
| RUNNING | Executing | Monitor, cancel per policy |
| WAITING_APPROVAL | Waiting for human approver | Approve, reject, or cancel |
| PAUSED | Intentionally paused at a checkpoint | Resume when conditions are met |
| SUCCEEDED | All mandatory gates completed | Save release record |
| FAILED | A step failed | Classify error and retry/rerun |
| CANCELED | Run was canceled | Inspect side effects and clean up |
| TIMED_OUT | Exceeded allowed time limit | Inspect interrupted operations |
| UNKNOWN | Unable to determine operation outcome | Reconcile before retrying |
| SUPERSEDED | Old run replaced by a newer revision | Close old run, start new run under control |

Not every CI engine uses these exact state names. This is a conceptual model for organizing workflows and dashboards.

### 3.1. Run-Level Status Alone Is Insufficient

A run may be marked FAILED even though the artifact published successfully, or CANCELED even though the deployment controller is still rolling out. Record per-step status:

~~~text
Run: release-482 / commit abc123

validate          SUCCEEDED
unit-test         SUCCEEDED
build             SUCCEEDED
security-scan     SUCCEEDED
publish-artifact  SUCCEEDED
approval          APPROVED
deploy-staging    SUCCEEDED
integration-test  SUCCEEDED
deploy-production UNKNOWN
post-deploy-check NOT_STARTED
~~~

In this example, do not immediately rebuild/republish. Check the cluster and GitOps controller to determine whether the production deploy has already been applied.

### 3.2. Terminal States and Resumable States

SUCCEEDED, FAILED, CANCELED, and TIMED_OUT are usually terminal states of a run. Resuming can create a continuation run referencing the original run, or use the workflow engine's resume mechanism. Do not arbitrarily overwrite historical status back to RUNNING; preserve the audit trail of the prior run and link the continuation to the original release identity.

## 4. Defining Checkpoint Boundaries

A checkpoint is a durable milestone proving a portion of work completed and can be reused.

A sound checkpoint should record:

- Pipeline run ID and workflow version.
- Commit SHA and source repository.
- Artifact digest or immutable artifact reference.
- Config/manifest revision.
- Environment, region, and target cluster.
- Completed jobs/steps.
- Validation results and test reports.
- Migration ID/ledger state if any.
- Approval identity, timestamp, and scope.
- External system side effect/reference IDs.
- Timestamp and reconciliation status.

Example:

~~~json
{
  "run_id": "release-482",
  "commit_sha": "abc123def456",
  "artifact": "registry.example.com/checkout@sha256:...",
  "config_revision": "checkout-config-v2",
  "environment": "production",
  "completed_stage": "deploy-staging",
  "test_report": "artifact://reports/release-482/integration.xml",
  "status": "SUCCEEDED"
}
~~~

This is illustrative data; real checkpoints must be stored in the CI platform, release database, or artifact metadata with appropriate access controls. Do not write secret values into checkpoints.

### 4.1. Checkpoints Must Be Durable

Runner logs or temporary filesystems are not reliable checkpoints. Runners can be deleted after a job finishes. Persist artifacts, test reports, deployment references, and operation ledgers in storage with appropriate retention.

### 4.2. Checkpoints Must Bind to the Exact Inputs

A test report can only be reused if it belongs to the exact commit, dependency lockfile, build configuration, and test suite version. An artifact can only be redeployed if its digest and provenance match the verified release.

Do not use an old commit's build output to represent a new commit merely because the branch name is the same.

## 5. Safe Cancellation: What to Stop and What to Keep

Cancel is a request to halt new or running work. Specific behavior depends on the job type.

| Job Type | Cancellation Behavior |
| --- | --- |
| Lint/unit tests | Can stop the process immediately after saving needed logs |
| Unpublished build | Can stop and clean up temporary workspace |
| Security scan | Stop scan; keep report if already completed |
| Publish artifact | Verify whether upload/tag committed; do not overwrite artifact |
| Approval wait | Cancel request or mark expired/rejected per policy |
| Database migration | Stop only at a safe boundary; inspect transaction/ledger |
| Kubernetes rollout | Pause/abort per controller and verify cluster state |
| GitOps sync | Stopping pipeline does not automatically cancel committed desired state |
| Traffic shift | Stop increasing traffic; shift back to stable only by explicit decision |
| Data repair | Stop at batch boundary with checkpoint and audit; do not assume rollback |
| External API call | Mark operation UNKNOWN if external execution outcome is unconfirmed |

### 5.1. Cooperative Cancellation

For long-running jobs, applications should receive cancellation signals and halt at safe points:

1. Stop accepting new work.
2. Finish or checkpoint the current unit of work.
3. Record operation status.
4. Close resources.
5. Return an exit code reflecting CANCELED.
6. Preserve completed artifacts/reports.

Not every process can stop instantaneously. A build can stop right away; a DDL migration or data repair may need to wait for a transaction to conclude.

### 5.2. Cancellation Timeouts Do Not Mean Operations Failed

If a pipeline calls a cloud API, database, or deployment controller and times out, the operation may have succeeded. Mark it UNKNOWN and query target state before retrying.

Do not turn "client did not receive a response" into "server did not execute."

### 5.3. Cleanup Must Be Bounded

Cleanup can delete temporary workspaces, session credentials, or run-specific test namespaces. Do not delete published artifacts, shared ConfigMaps/Secrets, database records, or production resources without confirming owner and release state.

## 6. Resume from Checkpoint or Rerun from Scratch?

Resuming is safe only when inputs and underlying state remain valid. If significant changes occurred, invalidate checkpoints and re-run dependent parts.

| Change After Interruption | Handling |
| --- | --- |
| Runner restart, commit and dependencies unchanged | Resume or retry the interrupted job |
| Source commit changed | Create a new run; do not resume old artifacts/tests for the new commit |
| Lockfile/dependencies changed | Re-run dependency install, tests, and relevant builds |
| Build config/toolchain changed | Rebuild and rescan |
| Artifact digest unknown | Check registry/provenance before publishing/deploying |
| Config revision changed | Revalidate compatibility and approvals |
| Target environment/cluster changed | Re-run preflight, policies, and approvals |
| Approval expired | Request new approval |
| Schema/database state changed | Check migration ledger and compatibility |
| Security policy/baseline changed | Re-run scans/gates against the new policy |

### 6.1. Rerunning a Failed Job

Rerunning a failed job saves time, yet you need to know whether the CI engine re-runs the entire job or resumes at the failing step. Many systems re-run the entire job from the start rather than continuing from the last instruction.

If a job has steps:

~~~text
1. Create cloud resource
2. Configure resource
3. Register endpoint
4. Verify endpoint
~~~

and fails at step 4, rerunning the job may re-execute step 1. If step 1 is not idempotent, duplicate resources can be created. Design jobs to query resources by a stable operation key or split checkpoints by stage.

### 6.2. Rerunning the Entire Pipeline

Rerun the entire pipeline only when:

- Input commit/release is clearly identified.
- Prior side effects have been inspected.
- Artifacts can be reused or new builds receive distinct digests.
- Migrations and external operations have idempotency/reconciliation.
- Concurrency locks and approvals are re-applied.
- Required gates are not bypassed.

Rerunning the entire pipeline is not the remedy for every transient failure. It can add load, duplicate publishes, or redeploy into an altered environment.

## 7. Idempotency for Each CI/CD Step

An idempotent step can execute repeatedly without producing invalid states or duplicate side effects. Pipelines need this for cloud resources, artifacts, migrations, and traffic alike.

### 7.1. Idempotent vs. Non-Idempotent Examples

| Operation | Less Safe Design | Safer Design |
| --- | --- | --- |
| Publish image | Overwrite mutable `latest` tag | Publish by immutable digest/tag |
| Create namespace | Create a new namespace with random ID each run | Use name tied to release/test run and check existence |
| Database migration | Run SQL without a ledger | Migration version + lock + transaction/checkpoint |
| Create cloud resource | Create fresh on each retry | Upsert/reconcile by stable resource ID |
| Traffic shift | Send relative weight increment commands repeatedly | Set absolute target weight |
| Send notification | Re-send on every job retry | Idempotency key per release/event |
| Write deployment record | Insert new record without checking | Upsert by release ID and environment |
| Promote artifact | Copy/overwrite without verification | Promote exact scanned and signed digest |

### 7.2. Using a Stable Operation Key

An operation key can be built from:

~~~text
operation_key =
  pipeline_run_id
  + environment
  + stage
  + target_resource
~~~

When rerunning an operation with the same intent, preserve the key so downstream deduplicates. If it is a new release or a new business action, intentionally generate a new operation ID.

Do not include secrets in the key. Keys must be stable without containing sensitive information.

### 7.3. Desired-State Operations

Prefer commands describing the target state:

- Set `replicas = 6` instead of "increment replicas by 1."
- Set `traffic weight = 10%` instead of "increase by 10%."
- Apply a specific manifest version instead of creating a new resource every time.
- Ensure migration version V is applied instead of unconditionally re-running SQL.

Desired-state operations are generally easier to retry and reconcile than imperative side effects.

## 8. Preserving Artifact and Release Identity Across Reruns

Pipelines should separate **build once, promote many**:

1. Build artifact from locked commit.
2. Scan/test that artifact.
3. Record immutable digest and provenance.
4. Publish once.
5. Promote the same digest through staging and production.
6. Record per-environment config/manifest revisions.

Example:

~~~text
Commit abc123
    |
    v
Build image
    |
    v
checkout@sha256:7f...
    |
    +--> Security scan PASS
    |
    +--> Staging deploy
    |
    +--> Approval
    |
    +--> Production deploy
             |
             v
        Same image digest
~~~

If rerunning merely to continue a production deploy, use the exact verified digest. If source changed, it is a new release input and must be rebuilt/rescanned.

### 8.1. Do Not Use Mutable Tags as Checkpoints

Tags like `latest`, `stable`, or `main` can point to different digests. Release records must store digests. Tags may assist humans, but are not unique artifact identifiers.

### 8.2. Provenance and Attestation

When a pipeline resumes or promotes an artifact, verify:

- Digest matches release record.
- Build originates from a trusted commit/repository.
- Scan/test reports bind to the exact digest.
- Signatures/attestations are valid if required by policy.
- Artifact has not been revoked or marked compromised.

Do not reuse another artifact's reports solely because the version string matches.

## 9. Cancellation and Resumption While Waiting for Approval

Approval is a stateful gate, not just an indefinite pause.

Record:

- Authorized approvers/groups.
- Release ID, commit SHA, and image digest.
- Approved environment/region.
- Config/manifest revision.
- Risk summary and test evidence.
- Request timestamp, expiry, and decision.
- Rejection/cancellation reason if applicable.

If a pipeline is canceled during WAITING_APPROVAL, the approval request should transition to canceled/expired per policy. Do not reuse old approvals for different artifacts, configs, or environments.

### 9.1. Approvals Must Bind to the Exact Release

If the digest or manifest changes after approval, the approval may become invalid. The pipeline must require re-review when changes affect the approved content.

### 9.2. Resuming After Approval

Once approval is granted, the workflow can resume from the pre-gate checkpoint. Before deploying, run a brief preflight:

- Release identity remains valid.
- Artifact exists and is not revoked.
- Approval has not expired.
- Environment remains within the change window.
- Concurrency lock is acquired.
- Cluster policies and health still pass.

Do not assume environment state remains identical to when the pipeline entered WAITING_APPROVAL.

## 10. Concurrency and Canceling Old Runs on New Runs

Two pipelines deploying to the same environment can overwrite each other. A lock or concurrency group per service/environment is needed.

### 10.1. Serializing Deployments

Example:

~~~text
lock_key = deployment:{service}:{environment}

Acquire lock
  |
  +-- If another deploy is active:
  |      wait / reject / require operator decision
  |
  +-- If lock is granted:
         verify release identity
         deploy
         verify health
         release lock
~~~

Locks need leases/expiries and handling for dead owners. Do not hold locks indefinitely if a runner vanishes; nor allow locks to expire prematurely while deployment is still underway.

### 10.2. Cancel-in-Progress Policy

Older runs can be canceled upon new commits, though not every job should be canceled:

- Unpublished lint/test/build: generally safe to cancel when superseded by a new run.
- Security scans: can cancel when the artifact is no longer a candidate, while preserving completed reports.
- Production migrations: do not cancel mid-transaction or mid-uncheckpointed batch.
- Production rollouts: require clear pause/abort policies and controller verification.
- Data repairs: stop only at defined batch boundaries.
- Approvals: can expire when a release is superseded.

A concurrency group controls only pipeline runners; it does not automatically halt already-initiated deployment controllers or cloud operations.

### 10.3. The Latest Commit Is Not Always the Release to Deploy

If a new commit only updates documentation or changes unrelated to the service, it does not necessarily require canceling an already-approved release. Supersession policies should rely on branch/ref, path filters, release trains, and dependency graphs.

## 11. GitOps: Canceling a Pipeline Does Not Automatically Cancel Reconciliation

In GitOps, pipelines typically update a Git repository or open a Pull Request; controllers like Argo CD/Flux observe desired state and reconcile the cluster independently.

~~~text
CI pipeline
    |
    v
Validate / Build / Scan
    |
    v
Update Git desired state
    |
    v
Commit / Merge
    |
    v
GitOps controller observes revision
    |
    v
Reconcile Kubernetes cluster
    |
    v
Health / sync status
~~~

If a pipeline is canceled after committing desired state, the GitOps controller may still continue syncing. Canceling the job stops only the runner; it does not erase the commit or guarantee the cluster returns to the previous revision.

### 11.1. Canceling Before Commit

If the pipeline has not merged/committed desired state yet, canceling usually just stops the job and closes the PR/draft per policy. Verify that no bot or other workflow already merged the change.

### 11.2. Canceling After Commit

If desired state was already committed:

- Check whether the commit/revision has been observed by the controller.
- Inspect sync/reconcile status.
- Identify which resources were applied.
- If rollback is needed, revert the commit or create a new commit restoring desired state.
- Wait for controller reconciliation and check health.
- Do not assume canceling the pipeline stops the cluster.

### 11.3. Reconciliation Is a Loop

A GitOps controller continuously compares actual state to desired state. If the cluster is fixed with imperative commands while Git still contains the faulty config, the controller can return the cluster to the faulty state. Durable rollbacks must update desired state in Git following proper procedures.

### 11.4. Sync Waves and Hooks

If a deployment uses sync waves or hooks:

- Identify which hooks already executed.
- Check whether Jobs/Hooks have side effects.
- Identify which resources applied before cancellation.
- Do not rerun non-idempotent hooks.
- Use appropriate hook deletion policies and operation IDs.
- Verify the state of each wave before resuming.

## 12. Resuming Deployments on Kubernetes

Kubernetes controllers can continue reconciling desired state after a client/pipeline disconnects. Distinguish rollout controllers from CI jobs.

### 12.1. Checking Before Resuming

~~~bash
kubectl -n production get deployment checkout
kubectl -n production rollout status deployment/checkout --timeout=30s
kubectl -n production rollout history deployment/checkout
kubectl -n production get replicasets -l app=checkout
kubectl -n production get pods -l app=checkout -L version
kubectl -n production get events --sort-by=.lastTimestamp
~~~

If the rollout is still progressing, the continuation pipeline can wait and verify rather than re-applying. If the rollout is stuck, read conditions, events, Pod readiness, and image pull errors before deciding.

### 12.2. Pausing and Resuming Deployments

In environments not directly managed by a GitOps controller, or when operations are coordinated via desired state:

~~~bash
kubectl -n staging rollout pause deployment/checkout
kubectl -n staging rollout status deployment/checkout --timeout=30s
kubectl -n staging rollout resume deployment/checkout
kubectl -n staging rollout status deployment/checkout --timeout=300s
~~~

Pause halts Deployment controller rollout progression; it does not stop in-flight requests, shift traffic back to the old version, or automatically roll back. Resume lets the controller continue progression based on the current Pod template.

If GitOps manages the Deployment, imperative pause/resume commands may be reconciled back by the controller. Execute via desired state or organization-approved procedures.

### 12.3. Rollback When Unable to Resume

~~~bash
kubectl -n production rollout history deployment/checkout
kubectl -n production rollout undo deployment/checkout --to-revision=12
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Revision 12 is an example only. Verify revision/image digest and compatibility before rolling back. Under GitOps, change desired state in Git rather than solely using `rollout undo` in the cluster.

### 12.4. Pipeline Status Must Reflect Cluster Status

If a deploy job times out yet the Deployment reached Available, the continuation should reconcile the outcome and mark the deployment stage SUCCEEDED with evidence. Do not rerun the deploy command merely to make the pipeline green if the target state is already correct.

## 13. Interrupted Database Migrations and Side-Effect Jobs

Migrations and data repairs require special rules.

### 13.1. Migration Ledger

Every migration needs an ID/version and durably stored status. When a pipeline is interrupted:

- Check the migration ledger.
- Inspect actual DDL/data state.
- Determine whether the transaction committed.
- Check for locks or still-running migration processes.
- Determine whether the migration can be retried or requires recovery.
- Resume only when preconditions/postconditions are clear.

Do not re-run SQL merely because the CI job was marked failed. The job may have executed the migration successfully before losing connectivity prior to receiving the result.

### 13.2. Batch Backfills

For long backfills:

- Split into checkpointed batches.
- Save last processed key/watermark.
- Use idempotent update conditions.
- Have rate limits and pause boundaries.
- Record succeeded/failed record counts.
- Reconcile after resuming.
- Do not skip a batch merely because a checkpoint was written if the transaction did not commit.

### 13.3. External Side Effects

If a job calls a payment provider, sends notifications, or publishes events:

- Use a stable idempotency key.
- Save operation state before/after the call.
- On timeout, mark UNKNOWN.
- Query the target system before retrying.
- Do not generate a new key for the same logical operation.
- Log audits for replays/manual recovery.

Cancellation cannot revoke side effects already accepted by external systems.

## 14. Retry Policies, Timeouts, and Backoff

Retries are intended only for likely transient errors. A sound policy specifies:

- Retryable error types.
- Maximum attempt count.
- Exponential backoff and jitter.
- Per-attempt and total operation timeouts.
- Idempotency requirements.
- Conditions to transition to FAILED/UNKNOWN.
- Alerting and intervention escalation.

Example:

~~~text
attempt = 1
while attempt <= max_attempts:
    result = execute_idempotent_operation()

    if result == SUCCESS:
        record_success()
        stop

    if result == PERMANENT_FAILURE:
        record_failure()
        stop

    if result == UNKNOWN:
        reconcile_target_state()
        if still_unknown:
            stop_and_escalate

    wait(min(max_delay, base_delay * 2^(attempt - 1)) + jitter)
    attempt += 1
~~~

Do not infinitely retry validation, permission denied, or schema mismatch errors. Such errors require fixing inputs/configs/policies before rerunning.

### 14.1. Multi-Layer Timeouts

Distinguish clearly:

- Step timeout.
- Job timeout.
- Workflow/run timeout.
- Deployment progress deadline.
- Cloud API request timeout.
- Database statement/transaction timeout.
- Approval expiry.
- Lock lease expiry.

If a job times out before an external operation finishes, state can be UNKNOWN. If a lock lease expires while deployment continues, another run can start concurrently. Timeouts must be designed together.

### 14.2. Do Not Confuse Retry with Rerun

Retry can re-execute with the same operation key and inputs. Rerun may create a new run ID, yet must still reference the old release ID if continuing a release. Keep logical operation identity stable across attempts.

## 15. Preserving Logs, Artifacts, and Evidence Upon Cancellation

When canceling, do not immediately delete everything associated with the run. Retain sufficient evidence for investigation and resumption.

Preserve:

- Run/job/step IDs and final states.
- Commit SHA and workflow definition revision.
- Artifact digest and provenance.
- Test/scan reports.
- Deployment revision and cluster events.
- Non-sensitive config/secret version references.
- Migration ledger/checkpoints.
- Approval records.
- Operation IDs and external references.
- Cancel reason, actor, and timestamp.

Temporary workspaces can be cleaned up after artifacts/reports are saved. Session secrets/credentials must be revoked or expired per policy. Do not keep credentials in logs or checkpoints.

## 16. Runbook for Interrupted Pipelines

### Step 1 — Classify the Cause

- User cancellation.
- Superseded by new commit/release.
- Runner/agent lost.
- Step/job/workflow timeout.
- Approval expired/rejected.
- Dependency outage.
- Deployment controller/GitOps reconcile still running.

Record run ID, commit SHA, release ID, environment, and last confirmed successful step.

### Step 2 — Identify Side Effects That Already Occurred

- Was the artifact built/published?
- Were configs/manifests committed?
- Did the GitOps controller sync?
- Did the migration commit?
- Did traffic shift?
- Did external APIs receive requests?
- Were jobs/messages ACKed?
- Is the approval still valid?

If the outcome cannot be determined, mark UNKNOWN and reconcile with the target system.

### Step 3 — Choose Cancel, Resume, or Rerun

- Cancel if the release is no longer valid or poses a safety risk.
- Resume if checkpoints/inputs/approvals remain valid and target state has been inspected.
- Retry if the error is transient and the operation is idempotent.
- Rerun dependent stages if source/config/toolchain changed.
- Create a new run if commit or release identity changed.

### Step 4 — Inspect the Target Environment

- Is the cluster/namespace/region healthy?
- Which version are Deployments/ReplicaSets/Pods running?
- What are the GitOps sync status and desired revision?
- What is the database migration ledger state?
- What are queue lag/DLQ and external operation states?
- Does the concurrency lock have a valid owner?

### Step 5 — Controlled Continuation

- Restore the exact artifact digest.
- Re-run preflight checks.
- Revalidate approvals and policies.
- Acquire the deployment lock.
- Resume from a valid checkpoint.
- Monitor health and record stage results.
- Release lock upon completion or hand over ownership safely.

### Step 6 — Close the Old Run

Record CANCELED/SUPERSEDED/FAILED/TIMED_OUT accurately with reasons. Link the continuation run to the original run. Do not erase history merely so the dashboard shows a green run.

## 17. Hands-On Exercise: Pipeline Interruption Between Publish and Production Deploy

### Objectives

- Cancel pipelines at different stages and observe states.
- Distinguish a canceled run from a stopped deployment.
- Resume from a checkpoint using the same artifact digest.
- Retry idempotent operations.
- Handle migrations/jobs in an UNKNOWN state.
- Coordinate GitOps desired state with continuation pipelines.

### Lab Prerequisites

- CI runner or pipeline simulator.
- Test Git repository and sandbox registry.
- Simulated Kubernetes staging/production namespaces.
- GitOps controller if available.
- Artifact image with an immutable digest.
- Sandbox database with a migration ledger.
- Deployment dashboard and release records.
- Do not use real credentials or production environments.

### Exercise A — Cancel Before Publish

1. Create a commit and run validate/test/build.
2. Cancel before the build finishes.
3. Confirm no artifact was published.
4. Rerun the build job with the same commit.
5. Record the new run ID and verify the artifact digest.
6. Do not reuse reports from a different build.

### Exercise B — Cancel After Publish, Before Deploy

1. Build, scan, and publish the image.
2. Record digest and provenance.
3. Cancel the pipeline before approval/deploy.
4. Resume continuation with the same release ID/digest.
5. Verify the artifact is not rebuilt or overwritten.
6. Request approval bound to the exact digest/environment.
7. Deploy staging and check health.

### Exercise C — Runner Disconnects After Applying Manifest

1. Pipeline updates desired state or applies the Deployment.
2. Simulate runner disconnect before receiving results.
3. Mark deploy step UNKNOWN.
4. Inspect GitOps sync or Kubernetes Deployment/ReplicaSet.
5. If desired state was applied and health passes, record stage success.
6. If rollout has not completed, wait/reconcile; do not blindly apply another release.
7. If cancellation is needed, revert desired state or abort per controller policy.

### Exercise D — Migration Job Timeout

1. Run a ledgered migration.
2. Simulate client timeout after the database commits.
3. Do not immediately re-run SQL.
4. Inspect the migration ledger and schema/data.
5. If complete, record checkpoint and proceed.
6. If incomplete, run recovery procedure or idempotent retry.
7. Verify no duplicate or partial state exists.

### Exercise E — Superseded by New Commit

1. Run pipeline for commit A.
2. Before production deploy, create commit B.
3. Apply concurrency/supersession policy.
4. Cancel run A if it has no side effects requiring completion.
5. If A already updated GitOps desired state, revert or handle per policy before B deploys.
6. Run pipeline B with the new artifact/digest.
7. Verify two deployments are not competing for the same environment.

### Lab Log

| Scenario | Run Status | Target Status | Action | Outcome |
| --- | --- | --- | --- | --- |
| Cancel before publish | CANCELED | No artifact yet | Rerun build | New build |
| Cancel after publish | CANCELED | Artifact exists | Resume same digest | No duplicate publish |
| Runner lost after apply | UNKNOWN | Cluster may have changed | Reconcile | Confirmed actual state |
| Migration timeout | TIMED_OUT | DB may have committed | Check ledger | No duplicate execution |
| New commit supersedes | SUPERSEDED | Old run may have committed desired state | Reconcile/revert then run B | Single release owner |
| Approval expired | WAITING/EXPIRED | Production not yet deployed | Re-approve exact release | Valid gate |

Statuses are examples. In the lab, record run ID, commit SHA, image digest, config revision, migration ID, deployment revision, actor, and timestamp.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating Cancel as deployment rollback | Controller continues reconciling | Check cluster/GitOps and revert desired state if needed |
| Rerunning full pipeline after timeout | Publish/migration/side effects repeat | Reconcile state and resume checkpoint |
| Not saving artifact digest | Rerun may deploy different binary | Build once, promote many, pin digest |
| Treating job failed as operation never ran | External operation may have succeeded | UNKNOWN state and query target system |
| Retrying without idempotency | Creates duplicate resources/events/transactions | Stable operation key and desired-state operations |
| Canceling migration mid-transaction | Schema/data left in unknown state | Migration ledger, lock, and recovery boundaries |
| Reusing approval for different digest | Deploys unapproved content | Approval binds to artifact/config/environment |
| Two runs deploying same environment | Releases overwrite each other | Concurrency locks/serialization |
| Canceling old run while GitOps commit remains | Controller keeps deploying old release | Revert/update desired state |
| Using mutable tag as checkpoint | Artifact not reproducible | Immutable digests and provenance |
| Cleanup deleting reports/checkpoints | Cannot audit or resume | Retention and cleanup policies |
| Using cache as sole checkpoint | Runner loss loses state | Persist durable checkpoints |
| Ignoring config/schema on resume | Candidate runs with incompatible contracts | Preflight and compatibility gates |
| Treating rollout status as business success | API may be Ready while business logic fails | Post-deploy smoke tests, SLIs, and business checks |

## 19. Knowledge Self-Check

1. Distinguish Cancel, Resume, Rerun, and Retry.
2. Why does a CANCELED run not prove a deployment has stopped?
3. Which inputs/release identities must a good checkpoint bind to?
4. When should you rerun a job versus create a new run?
5. Why does a CI job timing out after calling a cloud API need an UNKNOWN state?
6. How do you ensure retries do not create duplicate artifacts or resources?
7. Why must approvals bind to the image digest and config revision?
8. If GitOps desired state was already committed and the pipeline is canceled, what will the controller do?
9. Why can an imperative rollback in the cluster be overwritten by GitOps reconciliation?
10. When should an old run be canceled upon a new commit?
11. Why do migrations and data repairs need checkpoints/ledgers?
12. What must be verified before resuming a production deployment?

**Reference answers:** (1) cancel stops a run, resume continues from a checkpoint, rerun creates a new execution for a job/stage/run, retry re-attempts an operation; (2) deployment controllers/GitOps have independent lifecycles; (3) commit SHA, workflow version, artifact digest, config/manifest revision, environment, and gate results; (4) rerun when inputs remain valid and operations are safe, new run when release identity changes; (5) server may have executed while response was lost; (6) immutable digests, stable operation keys, and desired-state reconciliation; (7) avoid approving content different from what is actually deployed; (8) controller keeps reconciling the merged commit; (9) desired state in Git still requests the old state; (10) when the old run has no pending side effects to finish and the new commit actually replaces the release; (11) to know which steps committed and resume safely; (12) actual cluster state, GitOps revision, migration ledger, artifact/config identities, approvals, locks, and health.

---

**Operational principle:** canceling a pipeline does not equate to canceling every operation the pipeline initiated. Before retrying or resuming, reconcile target state, preserve release identity and artifact digest, verify checkpoints/approvals/concurrency, and resume only from steps provably safe. With GitOps, committed desired state continues to be reconciled by the controller until changed in Git.
