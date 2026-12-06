# Handling Interrupted Runs and Verifying Before Unlocking State

A Terraform run can be interrupted mid-execution because a CI/CD runner is cancelled, the execution host loses connectivity, a process is terminated, or a platform API responds slowly. Some resources may already have been created or updated while remaining steps have not completed. A state lock may still be held, or the backend may show a lock when the operator does not yet know whether a process is still active.

In this situation, unlocking state too early can allow another pipeline to modify the same state while the old run is still interacting with the cloud. That raises the risk of conflicts, lost updates, or state no longer reflecting actual resources. You must verify process status, backend, state, and actual infrastructure before deciding to unlock or re-run.

In the **DEVOPS_IAC_FUNDAMENTALS** module, state links resource addresses in code to actual objects. State locking protects state from concurrent write operations when supported by the backend. When an incident occurs, the goal is to regain control based on evidence, determine exactly what work completed, and bring state and infrastructure back into consistency.

## Understanding What Happens When an Apply Is Interrupted

Terraform executes a plan consisting of multiple operations on resources. Operations run according to a dependency graph, and independent operations may run in parallel. An entire apply is not an atomic transaction that rolls everything back if one step fails.

For instance, an apply needs to create a VPC, subnet, security group, database, and supporting settings. If the runner is stopped after the VPC and subnet are created, those resources may still exist on the cloud. The database may still be provisioning or not yet created. Terraform may have recorded partial results into state before the process stopped.

Consequently, multiple states can exist after an interrupted run:

- A resource was created and its binding was recorded in state.
- A resource was created yet its binding was not recorded or fully saved.
- The API accepted the request and an asynchronous operation continues on the platform.
- A resource was updated yet the response was lost before Terraform confirmed the result.
- Some resources never started processing.
- The state lock remains even though the process that acquired it has terminated.

You cannot infer actual state merely from messages like "job cancelled", "runner lost", or "apply failed". Check logs, process status, state, and platform APIs.

## What Does a State Lock Protect?

Terraform uses a state lock to prevent multiple processes from executing operations that can write state in the same scope when the backend supports locking. When a command requires locking state, Terraform asks the backend to create a lock. If state is already locked, another process typically waits or exits with a message indicating the lock is held.

Locks prevent two applies from updating a state at the same time. They do not lock cloud resources globally and do not stop users from altering resources via the console or another tool. Nor do they turn apply into an atomic transaction or automatically roll back resources when a process stops.

Some read commands may not require a lock or offer options to skip locking; for state-writing operations, do not disable locking to dodge errors. Different backends implement locking differently. Rely only on information and procedures supported by the backend in use.

### Distinguishing State Lock from `.terraform.lock.hcl`

Two similar-sounding concepts serve different purposes:

| Component | Purpose | Example |
| --- | --- | --- |
| State lock | Prevents concurrent conflicting state operations on a locking-capable backend | Lock ID and session metadata |
| `.terraform.lock.hcl` | Pins provider versions and checksums selected for configuration | Provider source, version, and hashes |

Deleting or editing `.terraform.lock.hcl` does not release a state lock. Conversely, unlocking state does not change provider versions recorded in the dependency lock file.

## Signs of an Interrupted Run

Common signs include:

- Pipeline reports timeout, cancellation, runner disconnected, or process terminated.
- Terraform reports that the state lock is currently held, with a lock ID and creator/process metadata if provided by the backend.
- A new `plan` or `apply` fails to acquire the lock.
- The end of the log shows a resource being created/updated with no completion result.
- Cloud APIs show an operation still in `PENDING`, `CREATING`, `UPDATING`, or equivalent status.
- State and actual resources show signs of divergence.

These signs are a starting point for investigation, not sufficient proof to `force-unlock`. For example, a pipeline may have lost UI connectivity while the Terraform process on the runner is still executing. Or the Terraform process ended while the cloud API continues completing an asynchronous operation.

## Incident Handling Principles

Before running any state operations:

1. **Halt new changes:** pause pipelines/jobs that could apply against the same state.
2. **Identify scope:** confirm backend, workspace, state key, account/project, and region.
3. **Verify process status:** locate the run ID, runner, process, and start/end times of the old run.
4. **Protect evidence:** save logs, lock metadata, and a copy of state per security policy.
5. **Inspect actual resources:** query APIs/providers to learn which operations completed or are still running.
6. **Reconcile state:** determine which bindings were recorded and what needs reconciliation.
7. **Unlock only when qualified:** ensure no valid process is using the lock and confirm the exact lock ID.
8. **Generate a new plan and review:** verify Terraform proposes actions matching actual state before proceeding.

Do not use `force-unlock` as the first step just because a pipeline errored. Unlocking modifies state synchronization controls; there must be evidence the lock is stale and no authorized process continues using it.

## Investigation Workflow Before Unlocking

### Step 1: Identify the Exact State and Environment

Record:

- Repository and commit SHA of the run.
- Working directory and backend configuration.
- Workspace or state key.
- Account/project/subscription and region.
- Terraform version and provider versions.
- CI/CD run ID, job ID, runner, and execution identity.
- Start time, interruption time, and last operation in logs.

This step is critical because an operator may work across multiple workspaces or backends. Unlocking the wrong state can disrupt another normally operating environment.

### Step 2: Verify the Old Process Has Terminated

Check job status in CI/CD and the corresponding runner. A "cancel requested" status does not necessarily mean the process has stopped. Wait for the system to confirm job completion/cancellation and verify the runner no longer hosts the related Terraform process.

If using self-managed runners, operators must check processes on the exact runner that executed the command. If using ephemeral runners, confirm the instance/VM was destroyed or the job process exited per platform mechanics. Do not rely solely on UI status if the backend or runner can continue executing.

If the process is still running, do not unlock. Allow it to finish or stop it via controlled procedures, then re-verify. If process status cannot be determined, treat it as insufficient evidence and keep investigating.

### Step 3: Inspect Lock Information

Terraform lock messages typically provide details such as ID, operation, creator, version, creation timestamp, and state path. The backend may offer additional metadata.

Cross-check lock metadata against:

- CI/CD run ID and job ID.
- Service account or operator identity.
- Workspace and state key.
- Job start/end timestamps.
- Runner and backend logs.

Lock age alone does not prove a lock is stale. A valid operation can run long due to slow resource provisioning or sluggish APIs. Conclude a lock is stale only with proof that the lock-creating process terminated and no valid operation remains active against that state.

### Step 4: Protect a Copy of State

Before intervening on state, perform a backup via mechanisms supported by the backend and organizational procedure. On an appropriate backend, `terraform state pull` can export a snapshot of current state:

```bash
terraform state pull > state-before-recovery.json
```

State files can contain sensitive values such as connection details, resource attributes, or secrets. Do not commit this file to Git, send it over public channels, or leave it in an unprotected shared workspace. Store the copy in an encrypted, access-restricted location with an appropriate retention period.

If the backend supports built-in versioning or snapshots, note the state version prior to recovery. Do not overwrite state with an older copy just to clear a lock; old state can drop bindings recorded afterward.

## Verifying Infrastructure and State After an Interrupted Run

After confirming no old process is still executing, determine how much work finished.

### Inspect State

Common read commands:

```bash
terraform state list
terraform state show aws_vpc.main
```

`state list` shows addresses currently managed by state. `state show` displays attributes of a specific address. Outputs may contain sensitive data; protect logs and terminal captures.

### Inspect Resources on the Platform

Use APIs, CLIs, or the console under control to verify:

- Whether the resource exists.
- Whether resource ID and account/region are right.
- Current provisioning status.
- Whether key attributes were updated.
- Whether associations, routes, policies, DNS, or endpoints are correct.
- Whether any asynchronous operations are still running.

If the API accepted a request and the operation is still progressing, do not blindly resend a new creation request. Monitor the existing operation or verify final status before retrying.

### Reconcile with a New Plan

After verifying the old process stopped and handling the lock per procedure, generate a new plan from current state and configuration:

```bash
terraform plan -input=false -out=recovery.tfplan
terraform show -no-color recovery.tfplan
```

A normal plan refreshes data from providers and compares configuration with state and remote state. Read every create, update, replace, and destroy action. Pay special attention to resources created during the interrupted run that lack a state binding.

Do not assume a new plan can automatically solve every situation. If a resource already exists without being managed in state, Terraform may propose creating a duplicate or fail on an already-used name/ID. In that case, verify the object and use an appropriate import once certain it belongs to this configuration.

## When Is `terraform force-unlock` Permitted?

`terraform force-unlock` removes the state lock by lock ID. It does not fix configuration, modify cloud resources, or recover an interrupted apply. It simply clears the lock so another operation can acquire it.

Consider using it only when all of the following conditions are confirmed:

- The Terraform process that created the lock has terminated or definitely cannot continue.
- The corresponding CI/CD job has ended and the runner has no remaining related processes.
- No other person or pipeline is operating on the same backend/workspace/state.
- The lock ID matches the held lock exactly.
- Backend, workspace, and state key are confirmed.
- Required evidence, logs, and state backups are preserved.
- The operator is authorized to run the command per incident procedures.

Command example:

```bash
terraform force-unlock LOCK_ID
```

Where `LOCK_ID` must be replaced with the exact ID from the lock message or verified backend metadata. Terraform may prompt for interactive confirmation; use the `-force` flag only when operational procedures explicitly require it and the operator has verified all conditions.

If it cannot be confirmed that the old process stopped, do not `force-unlock`. Continue inspecting the runner, job, backend, and operators. If the lock belongs to a still-active run, removing the lock can allow another process to write state concurrently.

## Why Shouldn't You Use `-lock=false` to Continue?

Terraform provides `-lock=false` on some commands to skip locking mechanisms. Using this flag while state is locked can allow operations to run concurrently with another process. Results can include overwritten state, broken bindings, or lost updates.

Do not use `-lock=false` as a workaround for state locked errors in production. Identify the lock owner and resolve via controlled stale-lock procedures. If a backend does not support locking, external coordination is required to ensure only one state-writing operation runs at a time.

## Recovering When a Resource Was Created Yet Not Recorded in State

A difficult situation occurs when the API creates a resource successfully yet Terraform is interrupted before saving the binding. Once the lock is resolved, a plan may propose recreating the resource. If the name or identifier is already taken, creation can fail.

Handling workflow:

1. Verify resource ID, resource type, account/project, region, and attributes of the actual object.
2. Confirm the object was created by the interrupted run and belongs to the right configuration to manage.
3. Check that no other state or tool owns the resource.
4. Identify the exact resource address in code.
5. Check the import ID format in provider documentation.
6. Use an `import` block or `terraform import` per reviewed workflow.
7. Run plan to align configuration with actual state.

Do not import a resource merely because its name matches. A same-named resource in another account or region may fall outside the management scope. Never delete actual resources just to make a plan turn green before evaluating data and impact.

## Recovering When a Resource Was Partially Updated

If a resource exists in state yet some attributes have not reached desired configuration, a new plan may propose continuing the update. Before applying, verify:

- Is the provider reading current state accurately?
- Has the prior API operation finished?
- Did any out-of-band changes occur during the interruption?
- Are input values stable and identical to the previous run?
- Is the update action safe to re-run?
- Do any replacement or destroy actions arise from the intermediate state?

If the plan shows operations safe to resume, reviewers can approve the new apply. If the plan proposes deleting or replacing critical resources, investigate why and prepare a recovery plan before proceeding.

Do not assume all providers/APIs share identical idempotent behavior. Some operations can repeat safely; some resource creations or auxiliary triggers require checking state before retrying.

## Distinguishing Unlock, Reconcile, and Rollback

These three actions solve three distinct problems:

| Action | Goal | What it does not do |
| --- | --- | --- |
| Unlock | Allows another operation to acquire the state lock | Does not fix state or cloud resources |
| Reconcile | Brings state, code, and actual resources into a consistent relationship | Does not inherently restore pre-incident state |
| Rollback/restore | Restores configuration, data, or service per recovery plan | Is not simply removing a state lock |

An interrupted run usually requires investigation, unlocking if the lock is genuinely stale, and then reconciling with a new plan. Rollback is only needed when changes caused impact requiring reversal and an appropriate recovery plan exists. Do not use an old state backup as a way to roll back infrastructure without understanding current bindings and resource state.

## Complete Incident Handling Workflow

```mermaid
flowchart TD
    A[Terraform run interrupted or lock held] --> B[Pause pipelines writing same state]
    B --> C[Identify backend, workspace, state key, and run ID]
    C --> D[Check job, runner, and Terraform process]
    D --> E{Process still capable of acting?}
    E -- Yes --> F[Do not unlock; wait or stop under control]
    F --> D
    E -- No --> G[Save logs, lock metadata, and state backup]
    G --> H[Inspect API and actual resources]
    H --> I{Lock still stale and ID verified?}
    I -- No --> J[Continue investigation; do not force-unlock]
    I -- Yes --> K[Force-unlock per approved procedure]
    K --> L[Generate new plan and review actions]
    L --> M{State and resources aligned?}
    M -- No --> N[Controlled import/reconcile or recovery]
    N --> L
    M -- Yes --> O[Apply approved plan if needed]
    O --> P[Verify post-apply and re-enable pipeline]
```

This sequence may need repeating if cloud APIs are still processing asynchronously or additional divergence is discovered. Every state operation must be tied to the right workspace and backend.

## Example: Runner Terminated Mid-Database Creation

Suppose a pipeline is running `terraform apply` to create a production database. Logs show the VPC and subnet completed; the database resource is in the creation step. The runner is terminated, and the next run reports the state lock is held.

Do not immediately run `terraform force-unlock` and apply again. A safer workflow:

1. Pause other pipelines that could write to production state.
2. Look up the run ID and confirm the runner ended with no Terraform process remaining.
3. Cross-check lock ID, workspace, backend key, and lock creator identity.
4. Save logs and back up current state in a protected location.
5. Query the database API to determine whether the resource was created, is provisioning, or does not exist.
6. If the operation is still running, monitor until terminal state; do not send a new creation request.
7. Once the lock is confirmed stale, unlock the exact lock ID per procedure.
8. Run `terraform state list` and `terraform state show` to inspect existing bindings.
9. Generate a new plan and verify whether Terraform recognizes the database or proposes creating a duplicate.
10. If the database exists without a binding, verify owner and import into the exact resource address; if a binding exists, check whether the plan can resume updates safely.
11. Review the plan, apply if approved, and verify endpoints, networking, encryption, backups, and application connectivity.
12. Re-enable state-writing pipelines only after state is verified and a single clear coordinator exists.

If the database was created successfully and has a state binding, the next apply may only need to finish remaining changes or show no changes. If the database does not exist, the plan can propose creating it anew. If the API is still processing, wait and verify before deciding.

## Preventing Hard-to-Recover Interrupted Runs

Risk can be lowered through proper pipeline and execution environment design:

- Use stable runners with sensible timeouts and logs stored outside runner lifecycles.
- Set `-lock-timeout` so Terraform waits for locks over a bounded period instead of failing immediately during short active runs.
- Never run multiple concurrent applies on the same state; enforce concurrency groups by backend/workspace/state key.
- Split state along clear ownership and lifecycle boundaries, avoiding overly large states.
- Use backends with locking, versioning/backups, and organizationally supported recovery.
- Keep provider versions stable via `.terraform.lock.hcl`.
- Design resources and scripts to be safely repeatable where appropriate.
- Monitor asynchronous operations using waiters/polling with timeouts.
- Record run ID, commit, plan artifact, apply status, and resource IDs for investigation.
- Maintain runbooks for stale locks, interrupted applies, imports, and state recovery.
- Practice recovery in test environments to confirm permissions, backups, and steps actually work.

`-lock-timeout=5m` is an example of configuring lock wait duration:

```bash
terraform plan -lock-timeout=5m
```

Appropriate duration depends on apply runtimes and orchestration workflows. Increasing timeout only makes the process wait longer; it does not fix a stale lock or resolve two pipelines constantly competing.

## Checklist Before Unlocking State

| Question | Evidence required |
| --- | --- |
| Right backend and workspace? | Backend config, workspace/state key, and environment |
| Which job did the old run belong to? | Run ID, commit SHA, runner, and logs |
| Has the old Terraform process ended? | Job terminal state and runner/process verification |
| Are other pipelines or people touching state? | Concurrency status and owner confirmation |
| Does lock ID match the held lock? | Lock metadata and error message |
| Is the state backup protected? | Snapshot/version or backup per procedure |
| Have actual resources been inspected? | API response, resource ID, and provisioning status |
| Are asynchronous cloud operations still running? | Operation status or provider verification |
| Has state been reconciled? | State list/show and new plan |
| Is it clear whether to import, reconcile, or roll back? | Reviewed recovery plan |
| Who is authorized to unlock? | Incident owner/approval per policy |

If any critical question remains unanswered, there is not yet enough basis to `force-unlock`. Continue investigating or ask backend/CI runner owners for help.

## Common Mistakes

- **Force-unlocking immediately upon seeing a state locked message.** The lock may belong to a still-running process.
- **Relying on lock age to declare it stale.** Valid applies can take a long time; verify processes and operations.
- **Using `-lock=false` to bypass locks.** Can cause concurrent writes and corrupt state consistency.
- **Assuming cancelling a pipeline stops the API.** Cloud operations can continue after a runner is cancelled.
- **Re-applying immediately without checking resources.** Can create duplicates or conflict with existing objects.
- **Blindly restoring an old state.** Can drop bindings for resources created or updated after the snapshot.
- **Using `state rm` for every state mismatch.** Removing bindings does not delete resources and can cause Terraform to propose recreation.
- **Importing resources based solely on name.** Verify account, region, resource ID, and owner.
- **Failing to protect backups/logs.** State and plans may contain sensitive data.
- **Re-enabling pipelines before reconciliation finishes.** Another job may alter state while the incident remains unresolved.

## Self-Check Exercise

A production apply has its runner terminated. The last log lines show Terraform sent a load balancer creation request without recording the result. A new pipeline reports the state lock is held. The cloud API shows the load balancer has an ID and is in provisioning status.

Determine:

1. Why shouldn't you `force-unlock` immediately upon seeing the lock?
2. What details must be checked to confirm the old runner is no longer active?
3. Why does an API operation in provisioning status mean you should not send a new load balancer creation request?
4. Which artifacts must be protected before performing state operations?
5. After confirming the lock is stale and unlocking, how should state and plan be inspected?
6. If the load balancer exists without a binding in state, what must be verified before importing?
7. What evidence permits re-enabling the state-writing pipeline?

Hint: confirm the old job and process terminated; identify the right backend, workspace, and lock ID; save logs and state backups; track the operation to its terminal state; then inspect state and generate a new plan. If the resource exists yet is unmanaged by state, verify account, region, ID, and owner before importing. Proceed only when the new plan reflects the right resources and no competing state-writing processes remain.

When an IaC run is interrupted, **verify processes first, protect state, check actual resources, and only then decide to unlock and reconcile**. State locking prevents concurrent writes; `force-unlock` only clears verified stale locks. Evidence-based handling prevents state conflicts, duplicate resources, and turning a pipeline interruption into a major infrastructure incident.
