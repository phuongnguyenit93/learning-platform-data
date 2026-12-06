# Simulating a Mid-Run Failure and Designing a Safe Re-run Plan

An Infrastructure as Code (IaC) deployment can fail after some operations have already completed. For instance, Terraform might create a bucket yet fail to enable versioning due to an API permission denial; or the cloud creates a resource yet the response drops before the provider updates state. At that point, actual infrastructure, Terraform state, and desired configuration may be out of sync.

Immediately re-running the old apply command or deleting state to start over can make things worse: creating duplicate resources, replacing the wrong resource, breaking state mappings, or impacting another environment. Safe recovery means halting competing runs, verifying identity and scope, reconciling logs/state/API, fixing the root cause, generating a new plan, and only then resuming.

This lab simulates a controlled failure in a sandbox, analyzes states that may remain after a failed apply, and constructs a verifiable re-run procedure. The focus is preserving state, identifying completed operations, handling resources missing from state, and retrying only when conditions are safe.

## 1. Lab Objectives

After this lesson, learners can:

- Distinguish errors occurring before apply, during apply, and after the API has already modified resources.
- Explain why a failed apply can still leave created or updated resources behind.
- Check backend, workspace, locks, and identity before recovering.
- Reconcile Terraform state with actual state via APIs and audit logs.
- Identify resources that exist yet remain unmanaged in state.
- Fix the root cause before re-running.
- Generate a new plan and verify only necessary operations remain.
- Use bounded retries for transient errors and avoid repeating non-idempotent side effects.
- Record evidence so subsequent deployments remain traceable.

## 2. State Model When Apply Is Interrupted

An apply is not always an atomic transaction that rolls back completely. Terraform orchestrates multiple operations through providers and APIs; some operations can succeed before another fails.

After an error, distinguish at least four states:

| Status | Terraform state | Actual infrastructure | Next action |
|---|---|---|---|
| Resource not created | No resource address | Resource does not exist | Fix root cause and generate new plan |
| Resource created and recorded in state | Address and ID present | Resource exists | Refresh/plan to see remaining steps |
| Resource created yet missing from state | No matching address | Resource exists | Verify ID and import into proper address |
| Resource partially updated | May hold old or new state | Some attributes changed | Re-read API, refresh, and evaluate plan |

Terraform generally saves state as operations finish so later runs can continue from known status. However, process crashes, dropped connections, or backend write failures can leave results incompletely recorded. Never assume state reflects every successful operation, and never assume a failed apply means nothing changed.

## 3. Common Root Causes

Mid-run failures can originate from multiple layers:

| Cause category | Example | Initial handling |
|---|---|---|
| Access permissions | `AccessDenied` on update API call | Check principal and policies; grant exact needed permissions |
| Quota/capacity | Exceeded vCPU quota or zone capacity exhausted | Check quotas, scale down demand, or pick approved alternative |
| Rate limiting | API returns throttling | Reduce concurrency, retry with backoff and jitter |
| Network/timeout | Connection lost after sending request | Query API/audit logs to verify whether request executed |
| Configuration error | Invalid value or unsupported attribute | Fix configuration and re-run validate/plan |
| Dependency/readiness | Dependent resource not ready yet | Check graph, readiness, and wait conditions |
| State/backend | Lock, state write failure, or unreachable backend | Inspect backend and lock; preserve state before continuing |
| Provider/API | Provider bug, API 5xx, or async error | Verify real status, provider version, and retry safety |

Not every error is solved by retrying. `AccessDenied`, invalid configuration, or exhausted quotas continue failing until the underlying cause is fixed.

## 4. Preparing the Sandbox for Simulation

Execute only in a dedicated test account/project. Prepare:

- An approved sandbox and permitted region.
- A lab-specific role with zero permissions on production.
- A dedicated backend and state key.
- Pinned Terraform CLI, provider versions, and lock file.
- A disposable test resource containing no real data.
- Pipeline logs or terminal output and audit event visibility.

Before starting, verify identity:

~~~bash
aws sts get-caller-identity
terraform version
terraform workspace show
~~~

Cross-check account ID, role, region, backend, and workspace against sandbox scope. Stop if any value mismatches. Never treat workspace names as the sole security boundary.

## 5. Controlled Failure Scenario

The illustrative scenario uses an S3 bucket and versioning configuration. The test role is pre-configured to allow bucket creation while temporarily lacking permission to call the versioning API. Because of the clear dependency, Terraform creates the bucket first and then errors when configuring versioning.

This is a sandbox simulation using a test policy prepared by an administrator. Never alter shared or production role permissions just to induce an error.

Configuration example:

~~~hcl
variable "bucket_name" {
  description = "Unique bucket name for sandbox"
  type        = string
}

resource "aws_s3_bucket" "lab" {
  bucket = var.bucket_name

  tags = {
    Environment = "sandbox"
    ManagedBy   = "terraform"
    Exercise    = "partial-apply-recovery"
  }
}

resource "aws_s3_bucket_versioning" "lab" {
  bucket = aws_s3_bucket.lab.id

  versioning_configuration {
    status = "Enabled"
  }

  depends_on = [aws_s3_bucket.lab]
}
~~~

Initially, the role has permissions to create buckets, attach tags, and read required status, but lacks permission to update versioning. The bucket name must be globally unique across S3 and unused by any other account. During apply:

1. Terraform creates the bucket.
2. Provider records bucket creation in state if the operation and state write finish.
3. Terraform calls the API to enable versioning.
4. API returns `AccessDenied`.
5. Apply exits with an error; the bucket may still exist.

Once the error is confirmed, do not immediately re-run apply. First inspect state and the actual bucket. Then the sandbox administrator adds the minimal permission for versioning via an approved workflow.

## 6. Recording Evidence Immediately Upon Failure

When apply fails:

- Preserve terminal output and pipeline logs.
- Record timestamp, commit SHA, run ID, command, exit code, and identity.
- Record backend, workspace, account/project, region, and resource address.
- Capture the full error message while stripping tokens, secrets, and sensitive data.
- Save the plan artifact if policy allows; mark the old plan ineligible for apply.
- Query audit events by principal, time, and resource to identify which API calls succeeded or failed.

Do not wipe logs or workspaces immediately after failure. This evidence distinguishes requests never sent, requests denied, and requests that succeeded yet dropped responses.

## 7. Halting Competing Runs and Checking State Locks

Before investigating, ensure no other pipeline or operator is touching the same state:

1. Pause automatic retry jobs if they could run concurrently.
2. Check active pipeline runs and running Terraform processes.
3. Identify the active backend and state key.
4. Check lock owner, lock ID, and creation timestamp if provided by the backend.
5. Proceed only after prior runs have stopped and no other process is updating state.

Terraform backends provide state locking mechanisms varying by backend type. If a process crashed leaving a stale lock, use `force-unlock` only after confirming with certainty that the lock belongs to a terminated run and zero processes hold state.

Never delete locks directly inside the backend and never pass flags disabling locking merely to bypass an error. Doing so can let two processes write state concurrently.

## 8. Re-confirming Scope and Identity

Before any state read or write command, re-confirm:

- Account/subscription/project.
- Region and endpoint.
- Active role/principal.
- Backend and state key.
- Workspace.
- Commit and working directory.

Example:

~~~bash
aws sts get-caller-identity
terraform workspace show
terraform state list
~~~

If the account or backend is wrong, stop immediately. Do not run state pull, import, plan, or apply until scope is confirmed. Log identifiers in the report, never credentials.

## 9. Reconciling State with Actual Resources

Read state before modifying anything:

~~~bash
terraform state list
terraform state show aws_s3_bucket.lab
~~~

If the bucket appears in state, inspect its ID and attributes. If the resource address is absent from state, do not conclude the bucket does not exist; check via API:

~~~bash
aws s3api head-bucket --bucket "$BUCKET_NAME"
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
~~~

Combine with audit events to determine whether bucket creation and versioning updates occurred. Do not rely solely on Terraform output or the final error message.

Before executing state recovery operations, create a state backup per policy and protect the file because state may contain secrets:

~~~bash
terraform state pull > state-before-recovery.json
~~~

Store the file in an encrypted location with restricted access and never commit it to Git. If the backend supports versioning or snapshots, record the matching state version for cross-reference.

## 10. Classifying the Situation After Reconciliation

After inspecting state and APIs, choose the proper case:

### Case A: Resource Exists in State and Cloud

Here, the bucket was created and Terraform recorded its address and ID. Fix the missing permission, generate a new plan to refresh status, and confirm only the versioning step remains.

### Case B: Resource Exists in Cloud Yet Not in State

This occurs when the API created the resource yet the response or state write was interrupted. Verify the exact resource ID, account, region, and configuration address. If it is the right resource, import it into the corresponding Terraform address instead of trying to recreate it.

Example:

~~~bash
terraform import aws_s3_bucket.lab "$BUCKET_NAME"
~~~

Import only adds the resource mapping to state; it does not alter cloud configuration. After importing, run plan to check configuration against actual attributes. Never import a resource merely because its name matches; confirm ID and ownership.

### Case C: Resource Exists in State Yet Not in Cloud

The resource may have been deleted outside Terraform, or the API finished a deletion before the process errored. Run a plan with refresh to see whether Terraform proposes recreation or something else. Investigate why the resource disappeared before applying.

### Case D: Resource Exists Yet Only Partially Configured

An API call may have updated certain attributes before another step failed. Read all relevant attributes via API, then run a new plan. Never assume a resource sits cleanly in either its completely old or completely new state.

## 11. Fixing the Root Cause Before Retrying

Only re-run once the cause is resolved and verified:

| Error | Condition required before re-running |
|---|---|
| `AccessDenied` | Role has exact needed actions/resources; principal and policies verified |
| `QuotaExceeded` | Quota raised or config adjusted within limits |
| Throttling | Backoff, concurrency limits, and spacing configured |
| Timeout/connection reset | Queried API/audit to verify whether prior request completed |
| `InvalidParameter` | Config fixed and validate/plan re-run |
| Dependency not ready | Readiness verified and bounded timeout set |
| Backend/lock error | Backend healthy, lock resolved safely, and state preserved |
| Provider defect | Evaluated version, changelog, and tested upgrade/workaround |

Never turn permission or configuration errors into infinite retries. Never grant permissions broader than needed just to make a pipeline green.

## 12. Generating a New Plan After Failure

Never reuse an old saved plan once an apply has started and failed. State, actual resources, or inputs may have changed. Generate a new plan so the provider refreshes status and calculates remaining work:

~~~bash
terraform plan -var-file="sandbox.tfvars" -out="recovery.tfplan"
terraform show recovery.tfplan
~~~

Read the plan resource by resource:

- Which resources are already created and need no recreation?
- Which attributes still need updating?
- Are there any replace or delete actions?
- Are any out-of-scope resources affected?
- Does the plan target the right backend, workspace, account, and commit?
- Does the plan accurately reflect API status after the failed run?

If the plan proposes recreating an already existing bucket, stop and investigate why the resource lacks a state mapping. If the plan attempts unwanted deletions or replacements, do not apply.

Once reviewed and confirmed, apply the new saved plan:

~~~bash
terraform apply recovery.tfplan
~~~

If state or resources change after generating the recovery plan, regenerate and review again. Never rely on an old plan merely because it was approved before the failed apply.

## 13. Bounded Retries for Transient Errors

Retries fit transient issues like throttling, certain 5xx errors, or flaky connections after confirming prior request status. Apply:

- Maximum attempt limit.
- Exponential backoff to space out attempts.
- Jitter so multiple clients do not retry simultaneously.
- Overall timeout.
- Immediate halt on non-recoverable errors.
- Logging for every attempt and outcome.

Pseudocode example:

~~~text
attempt = 0
while attempt < max_attempts:
    result = call_api()
    if result.success:
        stop
    if result is not transient:
        fail_without_retry
    wait(backoff(attempt) + jitter())
    attempt = attempt + 1
fail_after_limit
~~~

Never blindly retry a resource creation request without checking whether the previous request succeeded. For APIs supporting idempotency tokens, supply a stable token per logical operation. If unsupported, query status before resending.

## 14. Handling Non-Idempotent Side Effects

Terraform manages resources declaratively, yet external operations outside providers can trigger unsafe side effects if repeated:

- Sending notifications or emails.
- Creating tickets or billing entries.
- Running data migrations.
- Invoking scripts that create users or grant permissions externally.
- Executing provisioner commands or calling external APIs.

If a run errors after a side effect occurred, the next run may create duplicate entries or execute the action twice.

Mitigations:

- Prefer resources/providers capable of reading back real status.
- Use idempotency keys or unique operation IDs when supported by APIs.
- Write durable checkpoints for steps carrying side effects.
- Before repeating, query whether the prior operation completed.
- Separate migrations or data tasks from resource lifecycles where appropriate.
- Avoid provisioners if declarative solutions or dedicated configuration tools exist.

If a creation-time provisioner fails, Terraform may mark the resource for replacement in state/plan. Inspect the plan and actual status before re-running; never rely on replace or taint as an automatic reflex.

## 15. When to Reduce Parallelism

Terraform executes independent resources in parallel per the dependency graph. When errors stem from rate limits, race conditions, or unready services, test reducing concurrency in the sandbox:

~~~bash
terraform plan -parallelism=1 -out="serial-recovery.tfplan"
terraform show serial-recovery.tfplan
~~~

After review, apply that plan if appropriate. Lowering parallelism eases ordering observation and reduces API load, yet does not fix wrong dependencies, missing permissions, or invalid configurations. Avoid defaulting to `parallelism=1` for all deployments, as it increases runtime without fixing root causes.

## 16. Handling State Locks and Backend Errors

If Terraform reports state is locked:

1. Check which job or operator holds the state.
2. Confirm whether that process is still active.
3. Read lock owner, ID, and timestamp if supplied by the backend.
4. Wait for valid processes to complete.
5. Run `force-unlock` only when certain the lock is orphaned and zero operations are running.
6. After unlocking, read state and generate a new plan.

`force-unlock` does not fix state contents and does not roll back cloud operations. It solely releases the lock. Misusing it while another apply is still running lets two processes write state concurrently.

If the backend loses connection while writing state, inspect the latest state version or object and cross-check resources via API. Never overwrite state from an old backup merely to clear an error. Restoring state from backup is an exceptional operation requiring clear timestamp, resource, and approved procedure verification.

## 17. Post-Re-run Verification

After the recovery apply, verify across multiple layers:

### Terraform State

~~~bash
terraform state list
terraform state show aws_s3_bucket.lab
terraform state show aws_s3_bucket_versioning.lab
~~~

### Cloud Status

~~~bash
aws s3api head-bucket --bucket "$BUCKET_NAME"
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
~~~

### Convergence

~~~bash
terraform plan -detailed-exitcode
~~~

Expected results: the resource exists, versioning is enabled, state holds all addresses, and a subsequent plan proposes no unexpected changes. Exit code `0` confirms zero changes based on provider-readable state; it does not replace application or operational checks.

Cross-check API audit logs as well to confirm the recovery run executed only anticipated actions. If out-of-pipeline actions appear, investigate before closing.

## 18. Safe Re-run Workflow Template

~~~mermaid
flowchart TD
    A["Apply failed"] --> B["Halt retries and competing pipelines"]
    B --> C["Verify identity, backend, workspace, and lock"]
    C --> D["Preserve logs and back up state"]
    D --> E["Reconcile state with API/audit"]
    E --> F{"Resource exists?"}
    F -->|"Yes, in state"| G["Refresh and analyze attributes"]
    F -->|"Yes, missing from state"| H["Verify ID then import"]
    F -->|"Does not exist"| I["Fix cause and re-plan"]
    G --> J["Fix root cause"]
    H --> J
    I --> J
    J --> K["Generate new recovery plan"]
    K --> L{"Plan within scope?"}
    L -->|"No"| M["Stop and investigate"]
    L -->|"Yes"| N["Review and apply new saved plan"]
    N --> O["API, state, and convergence checks"]
    O --> P["Store evidence and close incident"]
~~~

This sequence avoids re-running before knowing real status. Import is used only when a resource exists without a state mapping; if the resource is already in state, do not import it again.

## 19. Simulation Exercise

Execute in a sandbox with pre-configured role and test resources:

1. Initialize a dedicated backend/state key and verify the account.
2. Use the bucket and versioning configuration from section 5.
3. Generate a plan and confirm both bucket and versioning are in scope.
4. Apply using a role lacking versioning update permission to induce a controlled error.
5. Save execution logs, error output, and timestamp.
6. Check state to see whether the bucket was recorded.
7. Check via API whether the bucket exists and what its versioning status is.
8. Cross-check audit events to confirm the create API succeeded and versioning API was denied.
9. Restore minimal permissions to the sandbox role per governance procedure.
10. Generate a new recovery plan and confirm it does not recreate the bucket.
11. Apply the recovery plan.
12. Verify state, versioning API, and run a second plan.
13. Generate a destroy plan, review scope, and tear down lab resources.
14. Verify the bucket is deleted and save the report.

If your environment lacks permissions to modify roles, simulate the error using a mock provider or controlled test harness. Never induce errors by revoking permissions on a shared role.

## 20. Evaluation Criteria

| Criterion | Passed when |
|---|---|
| Scope | Account, region, backend, and workspace verified |
| Evidence | Logs, timestamp, run ID, actor, and error captured |
| State | Recorded resources identified and backup secured |
| Actual infrastructure | Verified via API, not inferred from apply messages |
| Root cause | Classified transient vs. config/permission/quota error |
| Recovery plan | Regenerated after status and inputs became clear |
| Safety | Zero duplicates, wrong deletions, or lock bypasses |
| Verification | API, state, and second plan align |
| Cleanup | Only sandbox resources removed and deletion confirmed |
| Traceability | Commit, actor, plan, apply, and recovery outcome logged |

## 21. Practices to Avoid

- Re-running apply repeatedly without checking APIs and state.
- Reusing an old saved plan after a failed apply.
- Deleting state or using `state rm` to hide hard-to-manage resources.
- Importing resources without confirming exact ID and ownership.
- Running `force-unlock` before confirming the prior process stopped.
- Disabling state locking just to bypass errors.
- Granting broad admin permissions instead of identifying missing actions.
- Retrying infinitely on `AccessDenied`, invalid configuration, or `quota exceeded`.
- Repeating non-idempotent side effects without checking previous outcomes.
- Deleting resources or state backups before confirming recovery evidence.

## 22. Safe Recovery Principles

- Treat a failed apply as a state that may have produced partial changes.
- Halt competing runs and preserve evidence.
- Verify the right identity, backend, workspace, and state lock.
- Reconcile state against APIs and audit logs before taking recovery actions.
- Back up state and protect it as sensitive data.
- Distinguish resources in state, existing outside state, deleted, or partially updated.
- Fix the root cause before retrying.
- Generate a new plan after errors; apply only when reviewed and scoped.
- Use bounded retries for transient errors and control non-idempotent side effects.
- Verify APIs, state, convergence, and cleanup after recovery.

Simulating mid-run failures teaches operators that a failed apply does not mean the system rolled back to its starting state. Knowing how to preserve state, inspect real resources, and build a new recovery plan enables teams to resume controlled deployments without creating duplicates or losing track of changes already made.
