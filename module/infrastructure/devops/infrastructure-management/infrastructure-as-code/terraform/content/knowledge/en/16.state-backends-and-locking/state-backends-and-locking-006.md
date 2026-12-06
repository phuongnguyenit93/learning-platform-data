# Handling Lock Contention, Timeouts, and Active Processes

Terraform state is data shared across CLI runs, operators, and deployment pipelines. If two processes write to the same state at the same time, one process's changes can overwrite or corrupt the other's results. State locking lets Terraform serialize operations that need state protection, while the timeout option allows a process to wait its turn instead of failing immediately when state is locked.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, the backend determines where state is stored and what locking mechanism Terraform can use. This lesson focuses on identifying lock contention, reading lock info, configuring timeouts, determining whether a process is still active or hung, and handling stale locks without disrupting a legitimate deployment.

## Objectives

After this lesson, learners can:

- Explain why Terraform needs state locking when multiple processes share state.
- Identify details of the lock-holding process from a lock acquisition error.
- Use `-lock-timeout` to wait for an appropriate duration.
- Distinguish an active lock from a stale lock left after an abnormally terminated process.
- Coordinate concurrency in CI/CD to prevent multiple jobs from writing to the same state simultaneously.
- Use `terraform force-unlock` under proper conditions and understand the risks of releasing a lock prematurely.
- Establish a lock contention handling procedure tailored to a specific backend and workspace.

## 1. Why Does Terraform Lock State?

State is the shared data source recording relationships between resource addresses and actual resources. When multiple processes concurrently read, refresh, or write state, they can operate on different state versions.

Example of two pipelines deploying to the same workspace:

1. Pipeline A reads state and begins updating network resources.
2. Pipeline B reads the same state before A finishes.
3. A writes the new state after applying.
4. B continues operating based on stale data and can create conflicts or overwrite the recently updated state.

State locking ensures Terraform allows only one appropriate operation to hold modification rights for state at a time. Once one process acquires the lock, others must wait or receive an error indicating the lock could not be acquired.

```mermaid
sequenceDiagram
    participant A as Pipeline A
    participant B as Pipeline B
    participant S as State backend
    A->>S: Acquire lock
    S-->>A: Lock granted
    B->>S: Acquire lock
    S-->>B: Lock held by A
    A->>S: Read/refresh/apply and write state
    A->>S: Release lock
    S-->>B: Lock available
    B->>S: Acquire lock
    S-->>B: Lock granted
```

Locking is not a mechanism that locks an entire cloud account or entire backend. It typically protects a specific state, identified by backend, workspace, and state key/path. Two root modules using two independent states can run concurrently if they do not share the same state.

## 2. When Does Terraform Use a State Lock?

Terraform automatically requests a state lock for operations that need state protection when the backend supports locking. Operations such as plan with refresh, apply, and state-modifying commands generally coordinate with the backend to avoid conflicts. Commands that only read local information or display data do not necessarily require a lock.

Whether locking is used depends on the backend and its configuration. If the backend does not support locking, Terraform cannot provide the same level of protection against concurrent writes at the backend layer.

Some backend examples:

- The local backend has a locking mechanism suited for processes sharing state on a filesystem.
- The S3 backend supports locking via a lock file when `use_lockfile` is enabled in compatible Terraform versions.
- HCP Terraform/Terraform Cloud manages state and coordinates workspace activity using the service's own mechanisms.
- Other backends may use leases, conditional writes, or locking mechanisms provided by the storage service.

Read the backend documentation for your exact version before designing concurrency workflows. Do not assume all backends use the same lock format or the same unlocking method.

## 3. Identifying Lock Acquisition Failures

When another process holds the lock, Terraform may report an error like:

```text
Error: Error acquiring the state lock

Error message: state blob is already locked

Lock Info:
  ID:        8f3a...example-lock-id
  Path:      platform/dev/terraform.tfstate
  Operation: OperationTypeApply
  Who:       runner@build-agent-01
  Version:   1.x
  Created:   2026-11-30 08:30:00.000000000 UTC
  Info:
```

This is an illustrative example. Specific field names and error messages vary by backend, but lock information usually helps identify:

- **ID:** unique identifier of the lock. This value is required if `terraform force-unlock` must be used later.
- **Path:** the state key or location protected by the lock.
- **Operation:** the type of operation holding the lock, such as apply or plan.
- **Who:** the user, machine, or runner that created the lock.
- **Version:** the Terraform version of the lock-holding process, if supplied by the backend.
- **Created:** the timestamp when the lock was created.
- **Info:** additional information supplied by the process or backend.

Do not rely solely on the `Created` timestamp to conclude a lock is stale. An apply can legitimately run for a long time because a provider is waiting on APIs, provisioning large resources, or waiting for services to converge. Verify the process and logs before removing a lock.

## 4. Distinguishing Lock Contention from a Hung Process

Lock contention occurs when a legitimate process holds the lock and another process wants to use the same state. This can be a normal state when multiple people or jobs deploy concurrently.

A process may genuinely still be active if:

- The pipeline is still in a running state.
- The runner still exists and has recent logs.
- Terraform is waiting for a provider or API to complete an operation.
- The cloud console/API shows resources are actively being created, updated, or deleted.
- The job has a long execution time but is still making progress.

A lock may be stale if:

- The runner or machine running Terraform terminated abnormally.
- The job was canceled or timed out before Terraform could release the lock.
- The Terraform process no longer exists, yet the backend still records the lock.
- Logs show the process died, while the state backend still retains lock metadata.
- No other job is operating on the same workspace/state key.

There is no single fixed time threshold for identifying stale locks across all systems. Combine pipeline status, process state, logs, lock timestamp, API status, and backend details. If the owning process cannot be determined, ask the backend operator or workspace-owning team to verify before modifying the lock.

## 5. Using -lock-timeout to Wait for a Lock

By default, when Terraform cannot acquire a lock, the command usually fails immediately instead of waiting indefinitely. You can specify a wait duration using the `-lock-timeout` option:

```bash
# Wait up to 2 minutes to acquire the state lock
terraform plan -lock-timeout=2m

# Wait up to 5 minutes during apply
terraform apply -lock-timeout=5m
```

The value is a duration using duration syntax, such as `30s`, `2m`, or `1m30s`. If the lock is released within the wait window, Terraform continues the operation. If time expires and the lock still cannot be acquired, the command exits with a lock acquisition error.

### Choosing an Appropriate Timeout

The timeout should reflect typical operation durations and pipeline SLAs:

| Scenario | How to Choose Timeout |
| --- | --- |
| Personal lab, short operations | Can use a short or default timeout to detect conflicts early. |
| Multiple jobs sharing state | Choose a timeout long enough for a typical job to finish. |
| Apply with long-provisioning resources | Base it on actual deployment duration and pipeline timeout limits. |
| Production pipeline with dedicated queue | Use a concurrency queue first; lock timeout serves as an extra safety layer. |
| Old process with unclear status | Do not extend waits indefinitely; investigate the owner and backend. |

A long timeout does not fix a stale lock, nor does it make the lock-holding process run faster. If a process is hung or the backend lost connectivity, diagnose the root cause rather than merely increasing the timeout.

## 6. Why Avoid -lock=false in Normal Operations?

Terraform provides the `-lock=false` option to skip requesting a state lock on commands that support it:

```bash
terraform plan -lock=false
```

This option can be useful in very specific read/diagnostic operations when the operator thoroughly understands the backend state, but it removes concurrency protection for that command. If another process is applying or writing state, an unlocked command can read inconsistent data or contribute to conflicts.

Do not use `-lock=false` to bypass lock errors in normal deployment pipelines. Wait for the legitimate process to complete, coordinate jobs, or handle stale locks according to procedure.

`-lock=false` also does not mean Terraform ignores state. The command still reads state and interacts with providers; only the locking mechanism is disabled.

## 7. Inspecting the Process Holding the Lock

When receiving a lock error, inspect in order:

1. Read Lock Info to get the ID, path, operation, owner, and creation timestamp.
2. Confirm the backend, workspace, and state key that the current command is using.
3. Check whether the pipeline or job matching that owner is still running.
4. Open runner logs to determine which step Terraform is currently in.
5. Check processes on the runner if you have access.
6. Check the platform API or console to see if resources are actively being created/updated.
7. Communicate with the owner before canceling or releasing the lock if the process could still be active.

Commands to confirm context:

```bash
terraform workspace show
terraform workspace list
terraform version
```

In CI/CD systems, locate the job by commit, branch, pipeline ID, or runner name from Lock Info. For centrally managed backends, inspect operation history and lock status via the official UI or API.

## 8. Handling a Legitimate Active Process

If the process owning the lock is still active, the proper action is usually to let it finish and allow the waiting process to retry acquiring the lock.

Actions to take:

1. Confirm the owning job is running against the intended workspace and state key.
2. Monitor the job's logs and progress.
3. Do not run another apply against the same state.
4. Do not use `terraform force-unlock` while the process is still active.
5. If the job is stuck on a provider operation, investigate provider timeouts or API errors first.
6. After the job finishes, verify the lock is released and state is readable.
7. Re-run plan from the latest configuration; do not use an old saved plan if state has changed.

If a job must be canceled, prefer canceling through the CI/CD system so Terraform has a chance to exit and release the lock cleanly. Force-killing a process or runner can leave lock metadata in the backend; afterward, inspect state and locks before re-running.

## 9. Stale Locks and When force-unlock Is Needed

A stale lock is a lock that persists in the backend even though the process that created it is no longer active. This can occur when a runner shuts down, a process is killed, a runner loses connectivity, or an operation is aborted unexpectedly.

Terraform provides:

```bash
terraform force-unlock LOCK_ID
```

This command instructs the backend to release the lock with the specified ID. It does not fix resources, restore state, or cancel an active cloud operation. Therefore, only use it after verifying that the lock-holding process is no longer active and no state-writing operations are underway.

Before force-unlocking, confirm:

- You are in the exact root module, backend, workspace, and state key.
- The Lock ID matches the lock being handled exactly.
- The owning job/process has ended and cannot resume writing state.
- No other apply, import, or state mutation is running.
- Current state has been inspected or an appropriate backup plan is ready.
- The person accountable for the state/backend approves the action if the environment requires approval.

Do not use `force-unlock` merely because you have waited a long time or because a lock error is blocking a pipeline. Removing an active lock can allow two processes to write to the same state and corrupt resource mappings.

## 10. Safe force-unlock Procedure

Once a stale lock is verified, follow this workflow:

1. Stop or disable the old job so it cannot restart and continue writing state.
2. Confirm lock metadata one final time, especially the ID and state path.
3. Ensure no Terraform processes remain accessing that state.
4. If state is readable, save a copy following security procedures.
5. Run the force-unlock command in the right root module/backend/workspace:

```bash
terraform force-unlock 8f3a...example-lock-id
```

6. Confirm the unlock operation succeeded from Terraform/backend output.
7. Inspect state using appropriate commands and confirm the backend functions normally.
8. Run a new plan, review all actions, and only continue applying after confirming actual status.
9. Document the incident, the cause of the stale lock, and measures to prevent recurrence.

Terraform may prompt for interactive confirmation before releasing the lock. The `-force` option skips that confirmation:

```bash
terraform force-unlock -force LOCK_ID
```

Only use `-force` in automated workflows with solid verification and appropriate authorization. It does not make the operation safer; it only skips the interactive confirmation step.

## 11. Do Not Manually Delete Lock Files or Lock Records

Some backends use lock files, objects, leases, or records in the storage service. Do not delete those objects via the cloud console, CLI, or filesystem operations just because a filename looks like a lock.

Manual deletion can:

- Bypass Terraform's owner verification checks.
- Accidentally delete an active process's lock.
- Lose metadata needed by the backend to verify ownership.
- Cause discrepancies between client and backend lock states.
- Increase the risk of concurrent writes to state.

Prefer `terraform force-unlock` when the lock is genuinely stale and the backend supports this operation. For managed state services with dedicated unlock workflows, use the service's official UI or API and follow vendor guidance.

## 12. Differences Between Locks, State Versions, and State Serials

State locks, state versioning, and state version metadata are related but solve different problems:

| Mechanism | Purpose | Not a Replacement For |
| --- | --- | --- |
| Lock | Coordinates concurrent operations on the same state. | Backups or version history. |
| State versioning | Retains state versions for inspection/restoration. | Locking an active writer. |
| State serial/lineage | Helps Terraform identify state version and lineage during write/restore checks. | Runtime locking. |
| Backend conditional write/lease | Prevents invalid overwrites using service mechanisms. | Review workflows and backups. |

A backend can combine multiple mechanisms. Even when state has versioning, two processes still need locking or concurrency control to coordinate. Conversely, releasing a lock does not mean the previous state was backed up.

## 13. Coordinating Concurrency in CI/CD

If multiple pipelines can deploy to the same environment, limit concurrency by state key or workspace. For example, jobs for the same production environment are placed into one queue group; independent dev environments can run concurrently if they use separate states.

Recommended practices:

- Scope concurrency groups by environment and state key, not merely by repository.
- Never run two applies in parallel against the same workspace.
- Partition state along appropriate ownership and lifecycle boundaries.
- Use queues or deployment environments in CI/CD if supported by the platform.
- Configure `-lock-timeout` long enough for expected queues while remaining bounded.
- Ensure canceled jobs perform cleanup steps and handle locks per runner guidance.
- Log commit, workspace, backend, pipeline ID, and approver in deployment logs.

Plans may also require a lock depending on refresh operations and the backend. Consequently, if multiple plans run in parallel against the same state, they can still contend for the lock even without applying together. You can queue state-requiring operations or optimize workflows to shorten lock hold times, rather than disabling locking just to increase concurrency.

## 14. Backend-Specific Locking

Each backend has its own locking mechanism and diagnostic tools. For example, with the modern S3 backend, you can enable a lock file:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

With the S3 backend, the lock file is created alongside the state object per backend conventions. Ensure the IAM policy allows necessary operations on both state and lock objects, and enable bucket versioning if state history is needed. Do not manually edit or delete the lock object to resolve contention.

Some legacy configurations use a DynamoDB table for S3 backend locking. DynamoDB locking has been marked deprecated in current Terraform documentation; for existing systems, check your Terraform version, migration guides, and organizational policies before changing the backend. Do not swap production locking mechanisms merely to clear a temporary lock.

With HCP Terraform/Terraform Cloud, inspect which operation the workspace is running and use the service's official queue/cancel/unlock mechanisms. With other backends, inspect leases, lock records, or concurrency policies per provider documentation.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Error acquiring the state lock` | Another process holds the same state | Read Lock Info and verify owner before waiting or intervening. |
| `-lock-timeout` expired | Lock-holding job ran longer than wait time | Inspect the process; adjust timeout to realistic durations if appropriate. |
| Lock remains after runner termination | Process exited abnormally before releasing lock | Verify runner stopped, then handle stale lock per procedure. |
| Lock ID not found or force-unlock failed | Wrong backend/workspace, lock already released, or ID mismatch | Confirm current state path and lock metadata. |
| Permission denied acquiring/releasing | IAM/ACL lacks permissions on state or lock object | Inspect backend permissions and audit logs. |
| Backend does not support locking | Backend type or configuration lacks locking mechanism | Use a backend with concurrency control or coordinate writers externally. |
| Pipelines repeatedly contend for locks | CI/CD does not limit concurrency per state | Create queues/concurrency groups and separate state appropriately. |
| Operator wants to delete lock file directly | Unfamiliar with backend lock protocol | Use official unlock mechanism after verifying stale lock. |
| Plan proposes many changes after force-unlock | State may be out of sync after an interrupted run | Inspect actual resources, state, and generate a new plan to review. |

## 16. Lock Contention Handling Workflow

When a Terraform command cannot acquire a lock, proceed in order:

1. Stop continuous retries to avoid putting extra pressure on the backend.
2. Read the full Lock Info and record ID, path, operation, owner, and creation timestamp.
3. Confirm the backend, workspace, and state key of the running command.
4. Locate the owning pipeline/process and determine whether it is active, waiting, or finished.
5. If the process is still active, wait for it to complete or coordinate cancellation via CI/CD.
6. If the process has ended and the lock persists, verify no writers remain and handle the stale lock per backend.
7. Use a reasonable `-lock-timeout` for subsequent runs.
8. Inspect state, run a new plan, and review any unusual actions.
9. Document the cause, lock hold duration, and concurrency improvements if needed.

Do not remove a lock without identifying the owner. If there is doubt about state status or active processes, halt apply and escalate to the backend/state administrator for verification.

## 17. Lab Exercise

The objective is to simulate lock contention on a local backend in a dedicated lab directory. Do not perform this on production state and do not run `force-unlock` against state used by another team.

Create a minimal configuration:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

resource "terraform_data" "lab" {
  input = {
    purpose = "state-lock-lab"
  }
}
```

Complete the following steps:

1. Run `terraform init` and create the lab state with `terraform apply`.
2. Open two terminals in the same lab directory and confirm they use the same backend/workspace.
3. In terminal A, run a Terraform operation long enough in the lab environment to observe the lock; do not add sleeps/scripts to shared repositories.
4. In terminal B, run `terraform plan` and observe behavior while state is locked.
5. Try `terraform plan -lock-timeout=30s` and record the wait duration as well as the result.
6. Read Lock Info and identify ID, path, operation, owner, and creation timestamp.
7. Allow terminal A to finish normally, verify the lock is released, and confirm terminal B can run again.
8. Explain why `-lock=false` or force-unlock should not be used while A is still active.
9. Run `terraform destroy` in the lab directory to clean up test resources.

In your report, describe a stale lock scenario after a runner terminates abruptly and write a verification checklist before using `terraform force-unlock LOCK_ID`. You do not need to create an actual stale lock to complete the exercise.

## Self-Check

- What does state locking protect when multiple processes share a backend?
- Why can a plan command also encounter lock contention?
- What information does Lock Info provide about the owning process?
- What is the effect of `-lock-timeout=5m` when a lock is released before the deadline?
- When should you wait for a process, and when can a lock be considered stale?
- Why can `-lock=false` pose risks to state?
- Which conditions must be verified before using `terraform force-unlock`?
- Why should lock files or lock records not be deleted manually?
- How does locking differ from versioning and state serials?
- How should CI/CD coordinate concurrency by workspace/state key?
