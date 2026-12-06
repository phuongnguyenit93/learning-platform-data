# Handling Stale Locks After Abnormal Process Termination

**Chapter: Backup and Recovery**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and dependency graphs. When multiple people or pipelines collaborate on a single Terraform state, the backend can use state locking to prevent concurrent write operations. Locking helps avoid two processes updating a state snapshot at the same time and overwriting each other's changes.

A Terraform process can terminate abnormally due to runner termination, machine power loss, killed processes, network disruption, or canceled CI/CD jobs. If the backend does not release the lock after the process ends, the next run may fail to acquire the state lock. This situation is commonly referred to as a stale lock or leftover lock.

Not every lock error is a stale lock. Another process might still be running plan/apply, a remote run might be queued or executing, or a workspace might be intentionally locked. Force-unlocking while an operation is still active can corrupt state consistency. This lesson covers distinguishing active locks from stale locks, verifying the backend and owner, releasing locks properly, inspecting state after an interrupted apply, and designing CI/CD to reduce recurrence.

## 1. What Problem Does State Locking Solve?

Terraform state maps resource addresses in configuration to real infrastructure objects. When an operation needs to update state, Terraform must prevent multiple processes from reading the same version and overwriting each other's results.

For example, two pipelines working on one state:

1. Pipeline A reads state serial 18.
2. Pipeline B also reads state serial 18.
3. A creates a new resource and writes state serial 19.
4. B modifies a different resource but writes based on state serial 18.
5. If the backend does not protect concurrent updates, A's changes can be lost from the latest state.

State locking requires a process to acquire a lock before executing a protected operation. While the lock is held, other processes typically must wait or fail until the lock is released.

Locking protects the state backend within the scope supported by that backend. It does not lock all cloud APIs, does not stop administrators from modifying resources directly, and does not turn an apply run into an atomic transaction across the entire infrastructure.

## 2. Distinguishing State Locks from Other Lock Types

The word "lock" can refer to several different mechanisms. Identify the exact type before acting.

| Lock type | Scope | Examples |
|---|---|---|
| Terraform state lock | Prevents multiple Terraform operations from writing the same state concurrently | S3 lock file, backend locking |
| Workspace lock | Prevents or restricts runs on a workspace per platform policy | Workspace lock in HCP Terraform/Enterprise |
| Cloud resource lock | Protects a resource from deletion or modification | Azure resource lock, deletion protection |
| Provider/API operation lock | Target service is currently executing an operation | Cloud API returning operation in progress |
| Distributed application lock | Coordinates application processes | Database advisory lock, application lease |

Terraform's `force-unlock` only handles the Terraform state lock for the current backend and context. It does not remove an Azure resource lock, does not cancel a cloud operation, and does not replace unlocking a workspace on a collaboration platform.

If the error message comes from a cloud provider or target service, handle it using that service's mechanism. Do not use Terraform `force-unlock` to solve a different type of lock.

## 3. How Do Active Locks and Stale Locks Differ?

An **active lock** is held by a process or run capable of continuing to read/write state. Examples:

- A developer running `terraform apply`.
- A CI job still active on another runner.
- A remote run executing on HCP Terraform or Terraform Enterprise.
- An operation waiting for a provider API to complete.

A **stale lock** is a lock remaining in the backend whose owning process has stopped and will not resume the operation. Examples:

- Runner terminated mid-apply.
- Machine lost power after acquiring the lock.
- Process was killed without running cleanup steps.
- Network dropped right as the client disconnected before the backend released the lock.

A long-lived lock does not automatically prove it is stale. An apply can take a long time due to provider APIs, resource replacements, or slow cloud services. You must verify the owner and run status before releasing it.

## 4. Why Can Locks Be Left Behind?

Common causes:

- CI runner canceled or runner VM reclaimed.
- Terraform process forcibly killed.
- Machine encountered an OS error or rebooted.
- Network between Terraform CLI and backend disrupted.
- Job timed out while provider was still processing resources.
- Container deleted before the process exited normally.
- A wrapper script or orchestration tool exited without handling child processes.
- Backend or storage service experienced a transient error.

In many backends, locks are stored as separate metadata or objects. If the client cannot execute the unlock step upon exit, that metadata can persist until released via a backend-supported mechanism.

A leftover lock does not necessarily mean state is corrupted. It only indicates the backend currently disallows subsequent operations from acquiring the lock. State health must be checked separately, especially if the process stopped mid-apply.

## 5. Symptoms of a Lock Error

Terraform typically returns a message similar to:

~~~text
Error acquiring the state lock

Error message: state is already locked
Lock Info:
  ID:        <lock-id>
  Path:      <state-path>
  Operation: OperationTypeApply
  Who:       runner@example
  Version:   <terraform-version>
  Created:   <timestamp>
~~~

Key fields:

| Field | Meaning |
|---|---|
| ID | Lock identifier required if `force-unlock` is needed |
| Path | State path or workspace/state identity |
| Operation | Type of operation that acquired the lock |
| Who | Principal or machine/runner that acquired the lock |
| Version | Terraform version recorded in lock metadata |
| Created | Timestamp when the backend recorded the lock |

Message format can vary by backend. Save the exact lock ID from the error or backend tool; never construct an ID based on workspace name or timestamp.

## 6. Safety Principles Before Acting

Before intervening:

1. Stop launching additional plans/applies against the same state.
2. Confirm the exact root module, backend, workspace, and state path.
3. Identify the process or run that acquired the lock.
4. Check CI jobs, remote runs, and processes on runners.
5. Distinguish an active lock from a stale lock.
6. Preserve the state version or backup via the backend's mechanism.
7. Only run unlock operations after confirming no active writers remain.
8. After unlocking, run `plan` to reconcile state with infrastructure before continuing applies.

Do not delete state files, edit state JSON manually, or delete lock objects in storage just to clear the error message. Such actions can destroy evidence and break concurrency protection.

## 7. Procedure for Verifying an Active Lock

Use lock metadata to locate the owner:

- User or service identity name.
- Hostname/runner ID.
- CI job ID or pipeline URL if present.
- Workspace and state path.
- Operation type.
- Start timestamp.
- Terraform version.

Then check:

| Where to check | Question |
|---|---|
| CI/CD platform | Is the job still queued, running, cancelling, or retrying? |
| Runner/agent | Does the Terraform process or child process still exist? |
| HCP Terraform/Enterprise | Does the workspace have a run planning/applying? |
| Developer workstation | Is the lock owner still running the command? |
| Backend | Does the lock metadata still exist and match the state path? |
| Cloud provider | Is an API operation still processing resources? |

If the owner is unclear, ask the workspace operator or platform team. Do not treat lock age alone as sole proof.

## 8. When the Lock Is Still Active

If the process is still active:

- Do not `force-unlock`.
- Do not launch another apply on the same state.
- Monitor the process and logs.
- Wait for provider operations to finish if running normally.
- If stopping is necessary, use controlled cancel/interrupt mechanisms.
- Wait for the process to exit and the backend to release the lock naturally.

If a CI job appears hung, first check whether the Terraform process is actively making API calls. Canceling a job may stop the client without guaranteeing all cloud operations halt immediately.

If using remote runs, use the platform's coordination mechanism to cancel or manage the run. Do not delete underlying lock objects to bypass an active run.

## 9. When Is a Lock Considered Stale?

Treat a lock as stale only with sufficient evidence:

- The lock-owning process has terminated.
- The CI job or remote run is no longer executing.
- No retry/parallel jobs will continue writing to the same state.
- The backend still reports the lock exists.
- The workspace and state path have been verified.
- The responsible operator agrees with the recovery action.

If any of these conditions cannot be confirmed, continue investigating or waiting. When the owner cannot be verified, escalate to the platform/backend administrator instead of deleting the lock yourself.

## 10. Using Lock Timeout to Wait for a Lock

Terraform supports a lock timeout option on commands with that parameter. For example:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

Lock timeout tells Terraform to wait for the specified duration to acquire the lock. It is useful when another valid operation is running and expected to finish soon.

Lock timeout does not:

- Remove an old lock.
- Automatically determine whether a lock is stale.
- Terminate the process holding the lock.
- Repair corrupted state.
- Guarantee the operation will succeed after the wait expires.

If the timeout expires, return to verifying the owner. Do not raise the timeout indefinitely to mask a stuck lock or let pipelines wait without alerting.

## 11. Do Not Use lock=false to Bypass Locks

Terraform has a `-lock=false` flag to disable acquiring state locks on commands supporting it.

~~~bash
terraform plan -lock=false
~~~

In shared-state environments, this is not how to handle a stale lock. Disabling locking lets a process proceed without concurrency protection. If another writer is still active, two processes can read/write state competitively and lose changes.

Only use this option in isolated situations with clear understanding of the backend and zero other writers; never make it a default workaround in CI/CD.

## 12. Force-Unlocking Once a Stale Lock Is Confirmed

Once a lock is verified to be genuinely stale, Terraform provides the `force-unlock` command:

~~~bash
terraform force-unlock <LOCK_ID>
~~~

The command requires the exact lock ID. Terraform usually prompts for confirmation before releasing the lock. The `-force` option skips interactive confirmation; use it only in automation that already includes independent verification and approval steps.

Force-unlock:

- Releases the specified Terraform state lock in the current backend context.
- Does not repair cloud resources.
- Does not roll back an apply that stopped partway through.
- Does not restore an older state version.
- Does not guarantee infrastructure and state are in sync.

After `force-unlock`, subsequent operations can acquire the lock and proceed. Therefore, ensure the previous writer has completely stopped before running it.

## 13. Example of Controlled Lock Error Handling

Suppose an apply pipeline terminates abnormally and the next run receives a lock ID displayed in the error message.

Procedure:

1. Stop automatic pipeline retries for that workspace.
2. Identify the CI job ID from the `Who` metadata or logs.
3. Verify the job has ended and the runner has no remaining Terraform processes.
4. Verify the remote run/backend has no active operations.
5. Confirm the lock path matches the intended environment's state.
6. Save the current state version or backup via the backend.
7. Have an authorized reviewer approve the unlock decision if required by process.
8. Run `force-unlock` with the lock ID from the error message.
9. Run `terraform plan` and review the full diff.
10. Apply only after verifying resource and state status.

Example command:

~~~bash
terraform force-unlock "LOCK-ID-FROM-ERROR"
~~~

The string `LOCK-ID-FROM-ERROR` is a placeholder. Do not copy it verbatim into a real environment; replace it with the actual verified lock ID.

## 14. S3 Backend and Lock Files

With the Terraform S3 backend, state is stored in object storage. Terraform versions supporting native S3 lock files can configure `use_lockfile` to store separate lock metadata for state.

Example:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

This example illustrates configuration only; bucket, key, region, IAM permissions, and Terraform CLI version must match the real environment. Confirm your Terraform version supports the backend options in use.

With the S3 backend, check:

- State object in the right bucket/key.
- Corresponding lock file for the state key.
- IAM permissions required to read/write state and create/delete lock objects.
- Bucket versioning and encryption.
- Lifecycle rules not deleting state/lock objects unexpectedly.
- CloudTrail or audit logs if tracing is needed.

Do not manually delete the lock object in S3 without verifying the owner and using a backend-supported procedure. Mistakenly deleting a lock object while an old process is still running can allow a second writer to start.

## 15. DynamoDB Locking in Legacy S3 Configurations

Some existing S3 backend setups use a DynamoDB table to coordinate state locking. Understand which mechanism the backend currently uses before changing configuration.

When investigating:

- Identify the state key and corresponding lock item.
- Check lock metadata and owner.
- Check CloudTrail/CloudWatch or DynamoDB audit logs if available.
- Do not delete items based solely on creation timestamp.
- Use Terraform/backend-supported procedures to release the lock.

Do not switch from DynamoDB locking to lock files while runs are active. Plan a separate migration, pin the Terraform version, verify S3 permissions, and test on a non-critical workspace first.

## 16. Backends Without Locking Support

Not every backend supports state locking. If a backend lacks locking, Terraform cannot offer the same level of protection against concurrent writers.

In that case, you must:

- Use a single state writer.
- Configure concurrency groups or mutexes in CI/CD.
- Disallow multiple developers from applying concurrently.
- Split state by ownership and lifecycle.
- Move to a backend with locking if the workload requires coordinating multiple writers.
- Verify state versioning and backups.

An external mutex in a pipeline only protects processes going through that pipeline. It does not prevent someone from running Terraform locally directly if backend access permissions still permit it.

## 17. HCP Terraform and Terraform Enterprise

With HCP Terraform or Terraform Enterprise, distinguish:

- State lock while a run is executing.
- The workspace's run queue.
- Workspace locks set by operators to block new runs.

A run currently planning/applying may hold operational access to state. Check run status, run ID, actor, and workspace in the platform UI/API.

If a run is still active, use the appropriate cancel mechanism and wait for the platform to finish releasing the lock. If the workspace was locked intentionally, an authorized user must unlock it via administrative procedures. Do not attempt to delete state lock files or modify backend storage underneath an HCP Terraform/Terraform Enterprise workspace.

If the run has finished but the workspace still disallows operations, determine whether it is a workspace lock, run state, or backend issue before acting. Specific procedures depend on platform version and configuration.

## 18. Local Backend and Local Lock Files

The local backend also has a mechanism to protect state within the scope of the machine and filesystem. If a process stops abnormally, operators may see a lock-related metadata file or a message that state is locked.

Before intervening:

- Verify no Terraform process remains in another terminal.
- Check IDE tasks, terminal sessions, and wrapper scripts.
- Confirm the right working directory and workspace.
- Check which state the lock file belongs to.
- Back up state safely before recovery operations if needed.

Do not delete a lock file simply because it exists. If the backend/CLI provides an appropriate `force-unlock` command, prefer that mechanism over editing files directly.

## 19. State Locks Are Not Backups

Locking only coordinates operational access. It does not store recovery copies and does not guarantee state remains accurate after a process stops.

Distinction:

| Mechanism | Purpose |
|---|---|
| State locking | Prevents concurrent state operations |
| State versioning | Retains state versions per backend |
| State backup | Stores copies usable for recovery |
| Plan artifact | Stores a generated change plan |
| Resource backup/snapshot | Protects actual workload data |

A good state version does not replace a database snapshot. Nor does a database snapshot restore Terraform state. Protect both layers according to RPO/RTO targets.

## 20. Risks When Apply Is Interrupted Mid-Run

`terraform apply` can execute multiple provider API operations following the dependency graph. If the process stops partway through:

- Some resources may have already been created or updated.
- Other operations may not have started yet.
- Cloud APIs may still be processing requests already received.
- State may have been partially written based on update progress.
- State may not yet reflect changes that already occurred in the cloud.
- A resource may exist without yet being recorded in state.

Do not assume an interrupted apply means all changes rolled back. Nor assume state is corrupted solely because a lock remains.

After handling the lock, reconcile state against actual infrastructure using `plan` and appropriate data sources. If a resource exists but is unmanaged, consider importing via procedure. If state contains incorrect mappings, perform state recovery with backups and review.

## 21. Backing Up State Before Recovery

Before performing recovery operations that could affect state:

1. Identify the exact backend, workspace, and state key.
2. Check backend versioning or state history.
3. Save a copy of current state using a supported mechanism.
4. Protect the backup file because state can contain secrets.
5. Record `serial`, `lineage`, and snapshot timestamp if available.
6. Do not manually edit state JSON without a specialized procedure.

Example pulling state via CLI:

~~~bash
terraform state pull > state-before-recovery.json
~~~

This command exports state to a file. Use only in a secure environment, restrict file permissions, and delete/archive according to policy. Do not attach state to tickets or public logs.

If the backend has state version history, note the current version before unlocking or continuing apply. Do not restore an older version merely because of a lock error; restoring state is a separate decision, used only when evidence shows a state snapshot needs restoration.

## 22. Recovery Workflow After force-unlock

After releasing a stale lock:

1. Verify Terraform can acquire a new lock.
2. Run `plan` in the right workspace/backend.
3. Read all create/update/replace/destroy actions.
4. Cross-check notable resources against the cloud console/API.
5. Check resources created before the process stopped.
6. Check replaced resources or incomplete provider operations.
7. Identify which resources need importing, reconciling, or retrying.
8. Apply only after `plan` reflects the desired status.
9. Monitor logs and confirm the new state was saved.
10. Close the incident and record lock metadata, run ID, and recovery evidence.

Never apply immediately after `force-unlock` without reviewing the plan. A new apply could continue creating or replacing resources based on existing state; understand the diff first.

## 23. Distinguishing force-unlock from State Recovery

These two operations have different goals:

- `force-unlock` releases the lock hold so subsequent operations can proceed.
- State recovery restores or adjusts a state snapshot when evidence shows state is missing, wrong, or corrupted.

Do not use `state push`, `state rm`, `state mv`, or `import` to resolve a simple lock. Those commands alter state mappings and can introduce greater risk than the original lock.

If Terraform reports a state lineage/serial conflict or invalid backend state, stop and switch to a state recovery workflow with backups, an identified authoritative source, and independent review. Do not combine `force-unlock` with state restoration in an uncontrolled single step.

## 24. Things to Avoid

| Action | Why it is dangerous | Appropriate practice |
|---|---|---|
| Force-unlocking before finding the owner | May unlock while the old writer is still running | Check CI, processes, and remote runs |
| Deleting the lock object directly | Bypasses backend controls and metadata | Use backend/CLI-supported unlock |
| Deleting the state file | Loses mappings between resources and state | Use procedural backup and recovery |
| Running apply with `lock=false` | Can create concurrent writers | Wait or handle stale locks properly |
| Deleting DynamoDB lock items by timestamp | Does not prove the owner stopped | Verify lock metadata and runs |
| Restoring old state right after a lock error | Can move state behind infrastructure | Plan and reconcile first |
| Retrying apply indefinitely | Creates load and masks incidents | Stop retries, investigate lock owner |
| Changing backend mid-run | Loses state/locking context | Plan a separate migration |
| Mistaking a workspace lock for a state lock | Fails to solve the right lock type | Distinguish run locks and workspace locks |

## 25. Preventing Stale Locks in CI/CD

Pipelines should:

- Use concurrency groups keyed by backend state key or workspace.
- Allow only one apply writer active on the same state.
- Set reasonable timeouts without killing processes mid-operation without cleanup.
- On cancel, wait for runners and child processes to terminate.
- Send alerts if a job exits abnormally after starting apply.
- Never auto-retry apply on unclassified lock errors.
- Log run ID, workspace, state key, and actor.
- Use a backend with locking when multiple people/pipelines collaborate.
- Protect backend credentials and state artifacts.
- Maintain a stale lock runbook and escalation owner.

Concurrency groups must use the same identifier across all pipelines managing the same state. If two repositories write the same state using two different concurrency keys, pipeline locks will not prevent contention between them.

## 26. Designing Timeouts and Cancellation

Timeouts must balance real provider API durations against the ability to detect hung jobs.

Define:

- Wait duration to acquire a state lock.
- CI job timeout.
- Provider/resource operation timeouts.
- Grace period during cancellation.
- Procedure to check processes after a runner reports canceled.
- Alerting when a lock persists after a job has ended.

Do not set job timeouts shorter than valid operation durations without proper cancellation handling. A pipeline killed too early increases stale lock occurrences.

## 27. Monitoring and Alerting on Locks

Signals to track:

- Lock age exceeding operational thresholds.
- Runs remaining in planning/applying status too long.
- CI jobs exiting abnormally after acquiring a lock.
- Multiple consecutive lock acquisition failures.
- Lock owner no longer present in runner inventory.
- Backend permission errors during unlock.
- State version unchanged after an apply reported as successful.

Lock age is only an investigation signal, not a trigger for automatic `force-unlock`. Alerts should include workspace, state path, lock ID, owner, operation, and run URL if available.

## 28. Stale Lock Runbook

~~~text
When receiving a state lock error:
  1. Stop retries and freeze additional pipelines on the same state.
  2. Verify workspace, backend, and state path.
  3. Collect lock ID and lock metadata.
  4. Locate the CI job, remote run, or process owning the lock.
  5. If the process is still active:
       wait or cancel under control; do not force-unlock.
  6. If the process has stopped and the lock persists:
       save state version/backup;
       review permissions and confirm stale lock;
       force-unlock with the exact lock ID via supported mechanism.
  7. Run plan and compare against infrastructure.
  8. Reconcile resources/state if apply was interrupted.
  9. Apply only after the plan is reviewed.
 10. Record incident, root cause, and preventive measures.
~~~

This runbook is a general operational sequence. Specific backends or platforms may require different steps; always follow the procedure matching the identified lock type.

## 29. Scenario Decision Examples

| Scenario | Initial assessment | Action |
|---|---|---|
| Newly created lock, CI job running | Likely active | Monitor job; do not unlock |
| Old lock, runner still has Terraform process | Active or undetermined | Check logs and provider operations |
| CI job canceled but remote run still applying | Still active | Handle run on platform; wait for completion |
| Runner deleted, no active run, backend still locked | Potentially stale | Save state version, verify owner, then `force-unlock` |
| Lock error comes from Azure resource lock | Not a Terraform state lock | Handle Azure resource lock per policy |
| Workspace locked by admin for maintenance | Intentional workspace lock | Contact workspace owner/admin |
| Backend does not support locking | No reliable state lock | Use single writer and external concurrency control |
| Apply interrupted after creating some resources | Infrastructure may be partially applied | Unlock after verification, plan/reconcile before next apply |

## 30. Checklist Before force-unlock

- [ ] Exact root module, backend, workspace, and state key verified.
- [ ] Lock ID obtained from reliable error output or backend metadata.
- [ ] Lock owner and operation identified.
- [ ] CI job, remote run, and Terraform process have terminated.
- [ ] No retries or other writers will continue operating.
- [ ] Running cloud API operations checked.
- [ ] Current state version/backup preserved per procedure.
- [ ] Authorized reviewer approved if required by policy.
- [ ] Correct unlock mechanism for the backend selected.
- [ ] Plan in place to run `plan` and reconcile after unlocking.

## 31. Post-Unlock Checklist

- [ ] Terraform can acquire a new lock.
- [ ] Plan runs in the right workspace and backend.
- [ ] Every resource create/update/replace/destroy reviewed.
- [ ] Real infrastructure reconciled with state.
- [ ] Partially created resources identified.
- [ ] No arbitrary `state push`/`import`/`state rm` performed.
- [ ] Subsequent apply approved.
- [ ] New state version and run logs saved.
- [ ] Incident record contains root cause and recovery duration.
- [ ] Pipeline concurrency/timeouts adjusted if needed.

## 32. Conclusion

State locking helps Terraform prevent multiple processes from writing the same state concurrently. When a process terminates abnormally, a lock may remain, yet a lock error does not automatically prove the lock is stale. Confirm the exact backend, workspace, state path, lock ID, and owner; inspect CI jobs, remote runs, processes, and cloud operations before deciding.

If the writer is still active, wait or perform a controlled cancellation. Once a stale lock is confirmed, save the state version/backup and use the backend-supported unlock mechanism, usually `terraform force-unlock` with the exact lock ID. Never delete lock objects, edit state manually, or disable locking to bypass the error.

After unlocking, state and infrastructure still require reconciliation because an apply may have executed partial changes before the process stopped. Run `plan`, review the diff, reconcile resources, and proceed with apply only once the state is clear. Combining backend locking, CI concurrency controls, graceful cancellation, sensible timeouts, auditing, and runbooks reduces stale lock incidents and protects Terraform state consistency.
