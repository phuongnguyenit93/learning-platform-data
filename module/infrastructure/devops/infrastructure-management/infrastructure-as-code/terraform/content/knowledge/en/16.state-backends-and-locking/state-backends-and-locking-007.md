# Using force-unlock Only After Verifying No Owning Process Remains

## 1. Why Does Terraform Lock State?

Terraform state is data used to map configuration to real-world resources. When two processes simultaneously read and write state during deployment, one process can overwrite information the other just updated. Consequences can include state no longer accurately reflecting resources, the next plan proposing to recreate or accidentally delete objects, or the operations team losing management control over part of the infrastructure.

To reduce that risk, backends that support locking allow Terraform to lock state during operations requiring protection. When one process holds the lock, another process must wait or be rejected rather than writing state concurrently.

Under normal conditions, Terraform acquires the lock automatically when needed and releases it after the operation finishes. If a process terminates abnormally, the runner loses connectivity, or lock release fails to complete, state may retain a lock record even though no process is actually working. In such cases, `terraform force-unlock` can be used to clear an abandoned lock.

This is a sensitive administrative operation. Perform it only after verifying with certainty that no Terraform process owns the lock. If the old process is still running, removing the lock can allow another process to write state concurrently and corrupt the consistency of management data.

## 2. How Does the State Locking Mechanism Work?

When a backend supports state locking, Terraform asks the backend to grant a lock before executing an operation needing protection. The backend stores or manages lock details so other processes know state is in use.

A lock record typically contains fields such as:

- Lock ID: unique identifier of the lock acquisition.
- Operation: type of operation running, such as plan or apply.
- Who: information about the process or user that acquired the lock.
- Created: timestamp when the lock was created.
- Path: state location or related backend object.
- Version: Terraform CLI version that created the lock.

Specific fields and how backends store them may vary. Lock details usually appear in the error message when another process cannot acquire the lock. Save the complete Lock ID and related details for investigation.

For example, a held-lock message may indicate the operation, owner, creation timestamp, and Lock ID. This information identifies which process must be inspected. A long lock age does not prove the lock was abandoned; a legitimate apply may run long due to cloud APIs or time-consuming resource creation.

## 3. When Is force-unlock Appropriate?

`terraform force-unlock LOCK_ID` clears the state lock identified by the Lock ID in the current backend configuration. Appropriate situations typically include:

- The Terraform process terminated abnormally and is no longer active.
- The machine or runner owning the lock was stopped, lost, or terminated.
- The CI job ended, yet the backend still holds a lock record.
- Operators verified no plan/apply/state operations are still running against the same state.
- The target backend and workspace have been confirmed accurately.

For example, a CI runner is forcibly terminated mid-apply. After verifying the job ended, the runner no longer has a Terraform process, and no operator is continuing operations on state, the lock record remains. In that case, `force-unlock` may be required to restore usability.

Force-unlock is not the default response for every lock error. If a process is still running, if the owner has not been identified, or if you only encountered a timeout warning, keep investigating and wait rather than clearing the lock.

## 4. When Must You Absolutely Not force-unlock?

Do not remove a lock when there is evidence or reasonable possibility that the owning process is still active:

- The apply pipeline is still in a running state or waiting for cloud operations to complete.
- Another terminal or operator workstation is running Terraform against the same backend/workspace.
- Logs show the operation is still sending requests to providers.
- The lock owner has not confirmed that the process stopped.
- Merely because the lock has existed for a long time without checking the process.
- You do not yet know which backend, workspace, or state the lock belongs to.

Do not use `force-unlock` to resolve conflicts caused by multiple people deploying concurrently. Coordinate to identify the process holding the lock, wait for it to finish, or ask the owner to stop it through proper procedures. To run a new operation, wait for the lock to be released automatically by the current process.

## 5. Procedure for Verifying the Lock Owner

Before running the unlock command, gather evidence from multiple sources. Do not rely solely on the age of the lock record or the machine name printed in the message.

### 5.1. Confirm the Exact Backend Configuration and Workspace

In the intended root module directory, inspect the backend configuration, environment, and workspace:

```bash
terraform workspace show
terraform workspace list
```

Cross-check the workspace against the target environment and the team's backend conventions. A single repository may have multiple backends or workspaces; running `force-unlock` under the wrong configuration can affect a different state or fail to find the right lock.

Do not change the backend or workspace while investigating a lock. First identify which state is locked and inspect it using that exact configuration.

### 5.2. Inspect the Pipeline and Runner

If the lock was created by CI/CD, inspect the corresponding pipeline run:

- Is the job that created the lock running, pending, canceled, failed, or completed?
- Is the runner still executing Terraform commands?
- Is the job in apply, refresh, state migration, or post-processing?
- Is a retry or another job operating on the same state?
- Do the latest logs show the process exited or merely stopped emitting output?

A `canceled` or `failed` job status is a cue to investigate, but you must still verify that the runner and child processes have exited. A job can show as canceled in the UI while the process or runner is still finishing cleanup.

### 5.3. Inspect the Machine or Terminal Running Terraform

If the lock was created from an operator's machine, contact the owner or inspect the corresponding session:

- Does the terminal still have a Terraform command running?
- Does the Terraform process still exist on the machine/runner?
- Did the machine temporarily lose connectivity or go to sleep?
- Is a remote shell session, agent, or another automated task still running?

Do not conclude a process stopped merely because the terminal stopped showing new output. Terraform may be waiting for a provider or API response.

### 5.4. Cross-Check Lock Metadata and Logs

Compare the Lock ID, owner, operation, creation timestamp, and backend path against the identified pipeline/terminal. Use backend logs or audit systems if needed. If metadata points to a runner that no longer exists, still confirm that runner was terminated and no replacement process resumed the same operation.

Lock creation time is only supporting evidence. An operation can run longer than expected; lock age is never the sole criterion for `force-unlock`.

## 6. The terraform force-unlock Command

Basic syntax:

```bash
terraform force-unlock LOCK_ID
```

Replace `LOCK_ID` with the exact identifier taken from the lock message or verified metadata. Terraform normally prompts for interactive confirmation before releasing the lock.

Illustrative example:

```bash
terraform force-unlock 4f2a7b19-8c31-4c22-ae60-123456789abc
```

Do not invent a Lock ID and do not copy an ID from another state or environment. The Lock ID identifies the specific lock Terraform is instructed to remove.

The `-force` option skips the interactive confirmation step:

```bash
terraform force-unlock -force LOCK_ID
```

`-force` does not make the operation safer and does not replace owner verification. It only skips the confirmation prompt. Use it only when controlled automation workflows require it and all verification criteria have been met; for manual operations, keep the confirmation step to reduce typing mistakes.

This command only removes the state lock. It does not fix configuration, restore state, or create/delete cloud resources. After unlocking, a new Terraform process can acquire a lock and resume state operations.

## 7. Understanding Lock ID and Protecting the Right Lock

The Lock ID is the identifier of the lock acquisition, not the ID of the workspace, resource, or backend. Terraform requires the Lock ID to avoid accidentally unlocking a different lock. If the supplied ID does not match the current lock, the command may be rejected.

When receiving a lock message, record:

| Detail | Purpose |
| --- | --- |
| Lock ID | Selects the exact lock to verify/release |
| Backend and state path | Identifies the state object |
| Workspace | Identifies the environment scope |
| Operation | Reveals what kind of operation the process is executing |
| Who | Locates the machine, runner, or owner |
| Created | Correlates time with pipeline/terminal history |
| Version | Assists investigating the CLI version that created the lock |

Do not share backend credentials or sensitive data when pasting lock metadata into a ticket. Store only the fields needed for traceability per internal policy.

## 8. What Happens If You Unlock While a Process Is Still Running?

Suppose process A is applying and holds the lock. Operator B sees the lock message, assumes the lock is old, and runs `force-unlock`. The backend releases the lock even though A is still active. Then B runs another Terraform operation and acquires a new lock.

Now A and B can both affect the same state or read/write resources concurrently. One process might write state based on a stale snapshot while the other already updated state. That creates the risk of:

- State being overwritten or losing recent updates.
- Terraform losing accurate mappings between resource addresses and actual resources.
- The next plan proposing to recreate or delete resources unintentionally.
- Two applies modifying the same resource toward different goals.
- The operations team being unable to determine which operation produced the current state.

This is why you must verify no owning process remains before removing a lock. Force-unlock does not stop the old process and does not serialize state writes automatically.

## 9. Distinguishing force-unlock from Other Responses

| Situation | Appropriate Response | Why |
| --- | --- | --- |
| Terraform process is still running | Wait for completion or coordinate with owner | The lock is valid and actively protecting state |
| Temporary lock contention | Wait or use `-lock-timeout` for subsequent runs | No need to remove a valid lock |
| Runner stopped, process ended, lock record remains | Verify, then run `terraform force-unlock LOCK_ID` | Abandoned lock with no remaining owner |
| Unsure of backend/workspace | Stop and verify configuration | Avoid removing a lock in another environment |
| State appears inconsistent after incident | Back up, inspect state/plan, and follow recovery workflow | Removing a lock does not repair state contents |
| Multiple people running apply simultaneously | Coordinate deployment schedule and permissions | Force-unlock does not solve operational conflicts |

If you only want to wait for a lock to be released, you can use `-lock-timeout` on Terraform commands that support it, for example:

```bash
terraform plan -lock-timeout=5m
```

This option tells Terraform to wait up to the specified duration to acquire the lock. It does not remove the lock and does not terminate the lock-holding process.

Do not use `-lock=false` as a way to dodge lock contention. Disabling locking can allow competing operations to write to the same state, removing an essential safeguard.

## 10. Safe Workflow Before, During, and After force-unlock

### Before Unlocking

1. Stop new Terraform runs targeting the same state.
2. Confirm the exact root module, backend, state path, and workspace.
3. Capture the Lock ID and metadata from the message or backend logs.
4. Identify the pipeline run, runner, terminal, or lock owner.
5. Confirm the Terraform process has exited completely.
6. Confirm no retry process or other process is operating on the same state.
7. Document the reason unlocking is needed and the verification evidence.

### During Unlocking

1. Use the verified backend/workspace.
2. Run `terraform force-unlock LOCK_ID`.
3. Check that the Lock ID is entered accurately and read the confirmation prompt.
4. Confirm only after double-checking evidence that no owning process remains.
5. Record the operator, timestamp, Lock ID, and outcome.

### After Unlocking

1. Confirm the `force-unlock` operation completed and the lock is no longer held.
2. Check that no other pipeline or user has started an unplanned operation on the same state.
3. Run `terraform plan` to evaluate the current state and configuration.
4. Review any unusual changes before allowing apply.
5. If state problems are discovered, halt deployment and follow appropriate backup/recovery procedures.
6. Document the outcome in the ticket or audit log.

Successfully removing a lock does not mean state is healthy. A subsequent plan is a necessary check to assess what Terraform will do with the current state.

## 11. Scenario Example: CI Runner Terminated Mid-Apply

A production pipeline runs `terraform apply`. The backend grants Lock ID `4f2a...` to runner `deploy-prod-17`. During the apply, the runner machine is lost due to a CI infrastructure outage. Another pipeline is triggered and receives a message that the state is locked.

Do not run `force-unlock` as soon as the error appears. The operator must:

1. Open the pipeline run that created the lock and confirm its final status.
2. Verify that runner `deploy-prod-17` has been completely stopped or terminated.
3. Confirm no child Terraform processes remain running on the runner or orchestrator host.
4. Check backend logs and confirm the Lock ID matches the locked production state/workspace.
5. Confirm no operator is continuing the apply from another terminal session.
6. Record evidence and obtain approval per operational procedures if the environment requires sign-off.
7. Run `terraform force-unlock 4f2a...` under the right backend/workspace configuration.
8. Run a plan to inspect infrastructure status after the interrupted apply.

If the runner only lost connectivity temporarily and may resume the operation, wait or coordinate runner recovery rather than removing the lock. If it cannot be determined whether the process is still active, there is insufficient evidence to `force-unlock`.

## 12. Audit Trail for force-unlock Operations

`force-unlock` should be treated as a state administration operation that can affect the entire deployment workflow. An audit record should include:

- Ticket or incident ID and reason for unlocking.
- Verified backend, state path, and workspace.
- Lock ID, operation, owner, and lock creation timestamp.
- Pipeline run/runner or terminal inspected.
- Evidence that the owning process exited.
- Identity of approver if policy requires it.
- Identity of operator, timestamp, and `force-unlock` result.
- Post-unlock plan outcome and any subsequent recovery steps taken.

Do not record credentials or state contents in audit records. If logs must be attached, inspect and scrub secrets before storing them in widely accessible ticketing systems.

## 13. Common Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Force-unlocking solely because a lock lasted a long time | Can break the lock of an apply still running | Verify the process and runner first |
| Looking only at a canceled pipeline status | The runner or child process may still be active | Check actual processes and latest logs |
| Using a Lock ID from an old message | May target the wrong lock acquisition or different state | Retrieve and verify the current Lock ID |
| Running in the wrong workspace/backend | Impacts the wrong environment or fails to find the lock | Confirm backend, path, and workspace |
| Using `-force` to skip verification | Skips prompt without making the operation safer | Retain confirmation step and follow procedure |
| Using `-lock=false` to keep running | Can cause concurrent writes to state | Wait for lock or handle stale lock properly |
| Assuming force-unlock fixes state | State can still be inconsistent after an incident | Run plan, check backups, and recover if needed |
| Not recording who performed the action | Loses administrative traceability | Log audit trail alongside ticket/incident |

## 14. Decision Checklist: Is force-unlock Permitted?

- [ ] Confirmed exact backend and state path.
- [ ] Confirmed exact workspace and environment.
- [ ] Obtained exact Lock ID of the current lock.
- [ ] Identified the operation and owning person/runner.
- [ ] Pipeline run has ended and the runner is no longer executing.
- [ ] No Terraform processes remain on the relevant machine/terminal/agent.
- [ ] No retry process or other user is operating on the same state.
- [ ] Strong evidence confirms the lock record was abandoned.
- [ ] Ticket or record exists documenting reason and accountable owner.
- [ ] Understood that `force-unlock` only removes the lock and does not fix state.
- [ ] Prepared to run a plan check after removing the lock.

If any critical condition cannot be verified, do not proceed with `force-unlock`. Leave the lock intact, coordinate with the owner, and investigate further.

## 15. Conclusion

`terraform force-unlock LOCK_ID` is used to remove an abandoned state lock after its owning process terminated abnormally. This command does not stop Terraform processes, restore state, or alter cloud resources. If a lock is removed while the old process is still running, other operations can write state concurrently and break consistency.

Before using `force-unlock`, verify the exact backend, state path, workspace, and Lock ID; inspect the pipeline, runner, terminal, and live processes; and document evidence that no owner remains. After unlocking, run a plan to evaluate state and save an audit trail. Whenever it cannot be proven that the process has ended, wait and investigate rather than clearing the lock.
