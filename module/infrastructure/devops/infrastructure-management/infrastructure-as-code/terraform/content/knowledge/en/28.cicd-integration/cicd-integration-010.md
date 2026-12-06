# Handling Stale Plans, Canceled Jobs, and Mid-Run Apply Failures

In a Terraform pipeline, an apply run can be interrupted by state changes from another pipeline, a canceled job, a disconnected runner, provider timeouts, or cloud APIs completing only part of an operation. When that happens, the old saved plan may no longer be valid and the real infrastructure state may differ from what the pipeline last recorded.

Safe recovery requires verifying three sources of truth: the Terraform configuration in the deployed commit, the current state in the backend, and the actual resource status in the cloud/API. Never automatically rerun apply simply because the prior job failed. Before generating a new plan, confirm the old process has stopped, handle state locks properly, and identify any partially completed operations.

## 1. Understanding the Lifecycle of a Saved Plan

When running `terraform plan -out=tfplan`, Terraform reads configuration, refreshes readable resources via providers, compares with state, and creates a plan artifact. The saved plan holds the data needed to apply the computed actions within that context.

When running `terraform apply tfplan`, Terraform acquires the state lock, verifies the saved plan still applies to the current state, and executes the stored actions. If state changed since the plan was created, Terraform may reject the apply because the plan is stale.

A plan is not an indefinitely reusable deployment command. It is a change decision grounded in one state version and one specific input set. Once another apply updates state, the old saved plan can become invalid even if the plan file still exists in the artifact store.

## 2. Distinguishing Failure Types

Not every pipeline failure has the same remediation:

| Failure Type | Symptoms | What to Verify |
|---|---|---|
| Stale plan | Terraform reports the saved plan is no longer valid | Which operation updated state |
| Lock conflict | Unable to acquire state lock | Which process holds the lock and whether it is still running |
| Job canceled | CI marks job canceled or runner terminated | Whether the Terraform process fully stopped and whether cloud actions started |
| Provider/API timeout | Request timed out or connection dropped | Whether the cloud already performed the operation |
| Partial apply | Some resources changed, a later step failed | Which resources finished and what state recorded |
| State/backend error | Cannot read or write state | Backend availability and version/lock consistency |
| Configuration error | Validation, provider schema, or dependency failure | Which commit and configuration need fixing |

Proper classification prevents applying dangerous fixes to the wrong cause. For example, a lock conflict does not mean state is corrupted; a provider timeout likewise does not prove the cloud operation never happened.

## 3. Why Does a Saved Plan Become Stale?

Common causes:

- Another pipeline applied to the same backend key/workspace and updated state.
- An operator modified resources or ran Terraform from another machine.
- An import, state move, state removal, or refresh-only apply altered state.
- An earlier operation partially succeeded and wrote a checkpoint to state.
- Another deployment managing the same resource updated its state.
- A state recovery procedure changed lineage or serial.

Terraform uses state metadata to check whether a saved plan still rests on the exact state version. Once state has changed, the old plan must be regenerated against current state. Never edit the plan file to bypass stale checks, and never reuse an artifact merely because it was approved earlier.

## 4. Recognizing Stale Plans

When applying an invalid saved plan, Terraform normally outputs an error indicating the plan file is stale or state changed since the plan was created. The pipeline should preserve:

- Complete error text and exit code.
- Pipeline run ID, job ID, and execution timestamp.
- Commit SHA, root module, and environment.
- Backend key/workspace and Terraform version.
- Plan artifact ID or checksum.
- State version/serial details if provided by the backend.
- Other pipelines or operational actions targeting the same state around that time.

Do not open or edit the binary structure of a saved plan. Use the Terraform CLI and pipeline metadata to investigate; plan artifacts must remain protected under security policies because they can contain sensitive data.

## 5. A Canceled Job Does Not Mean Operations Rolled Back

CI platforms may mark a job as canceled when a user clicks Cancel, a pipeline times out, a runner loses heartbeat, or a newer job supersedes an older one. That status describes only CI orchestration state; it does not prove the cloud reverted to pre-apply state.

Depending on when cancellation occurred:

- Terraform may not have started calling cloud APIs yet.
- Providers may have been awaiting an API response.
- The cloud may have completed the operation before the runner received the response.
- Some resources may already be created/updated and recorded in state.
- The Terraform process may still be cleaning up or releasing the state lock.
- The runner may have terminated abruptly before writing the final checkpoint.

Therefore, never rely solely on CI's canceled status to decide on rerunning. Verify the old process and actual resource state first.

## 6. What State Can a Mid-Run Apply Failure Leave Behind?

Terraform executes resource operations along the dependency graph. An apply can complete several operations and fail on a later one. State is typically updated at checkpoints during execution, so post-failure state may reflect partially completed changes.

Scenarios to distinguish:

1. **No cloud operations succeeded:** state and remote infrastructure may remain unchanged; a new plan verifies this.
2. **Some resources completed:** state may already record those resources; a new plan computes the remainder.
3. **Cloud created a resource but provider timed out before Terraform recorded it:** the resource may exist in the cloud without a corresponding address in state.
4. **An update occurred but response or checkpoint is unclear:** read real state and refresh before planning further.
5. **Destroy occurred partially:** the resource may be gone from the cloud, while state or related dependencies need reconciliation.

Never assume apply is fully transactional. Terraform does not automatically roll back already modified resources when another resource fails.

## 7. First Actions When a Job Is Canceled or Apply Fails

A runbook should begin with safe steps:

1. Pause new jobs capable of writing to the same state.
2. Record run ID, commit SHA, environment, backend key/workspace, and cancellation/failure time.
3. Confirm the old runner and Terraform process have stopped completely.
4. Preserve logs, plan artifacts, provider diagnostics, and approval records under proper access control.
5. Check the state lock and identify owner/lock ID if provided by the backend.
6. Capture a state snapshot/version backup before any repair operations.
7. Reconcile state against remote infrastructure via provider/API or cloud tools.
8. Generate a new plan only after understanding the current state.

Never start a new apply while the old process remains active. Two processes can fight over the state lock, mutate the same resource simultaneously, or obscure investigation results.

## 8. Checking Terraform Processes and Runners

Before handling locks, confirm the old job truly stopped:

- Check job and runner status in the CI platform.
- Check whether any Terraform process is still running on the runner or worker node.
- Verify the job is no longer in shutdown/graceful termination.
- Check whether provider child processes or wrapper scripts are still active.
- Determine whether the runner was reused for another job or destroyed.

If CI merely sent a cancel signal while the process is still gracefully shutting down, wait according to the system's operational timeout and monitor logs. Never force-unlock while a process could still write state.

With ephemeral runners, confirm the VM/container actually stopped. A closed job status in the CI UI does not necessarily synchronize instantaneously with process status on the execution host.

## 9. Handling State Locks Safely

Remote backends with locking prevent multiple writers from updating a state concurrently. When an operation finishes normally, Terraform releases the lock. If a runner is killed or disconnected, a lock may remain depending on the backend and failure timing.

Never use `-lock=false` to bypass lock conflicts. This option disables concurrency protection and can let two operations write state simultaneously.

If a lock remains:

1. Read lock metadata from the backend or error message.
2. Identify the lock ID, operation, creator user/job, and timestamp.
3. Confirm the lock-holding process has stopped completely.
4. Check audit logs/backend versions to ensure no operation is still progressing.
5. Execute an approved `force-unlock` procedure only after confirming the lock is genuinely orphaned.

Example command syntax:

~~~bash
terraform force-unlock LOCK_ID
~~~

`force-unlock` removes protection if the original operation is still running. Use only the lock ID for the exact state and only after confirming the old process is no longer active. Never manually delete lock records directly inside storage backends.

## 10. Preserving State Before Deep Investigation

State is the critical data linking configured resources to cloud resources. Before running state commands or performing import/move/remove operations, preserve a snapshot per backend procedures.

With remote backends, prefer backend-supported versioning/snapshots and record the version ID. With local state, back up the state file and backups to a protected location with restricted access.

Never paste raw state into tickets or public logs. State can contain passwords, tokens, endpoints, and sensitive attributes. State inspection commands must run in authorized environments with protected output.

Never edit JSON state by hand just to unblock a pipeline. A flawed manual edit can break resource mappings or cause Terraform to manage the wrong objects.

## 11. Reconciling State with Remote Infrastructure

Once the old process has stopped and locks are resolved, compare:

- Resource addresses in state.
- Current IDs and attributes returned by providers/APIs.
- Whether actual resources exist.
- Tags/names identifying resources created by the job.
- Creation/modification timestamps in cloud audit logs.
- The last operation reported as succeeded or failed by the provider.

You can use state inspection commands in an authenticated working directory:

~~~bash
terraform state list
terraform state show aws_subnet.private_a
~~~

These commands can expose sensitive data. Retain only minimal necessary output and never dump raw output into public CI logs.

After inspecting state, generate a new plan so Terraform refreshes readable status and computes differences. If the goal is updating state to match remote without changing configuration, consider `terraform plan -refresh-only`, review the result, and only then apply the refresh-only plan. Never use refresh-only to mask an unresolved configuration change.

## 12. Resource Created in Cloud but Missing from State

A tricky scenario occurs when cloud APIs create a resource, yet the response times out or the runner dies before Terraform records the ID. In that case:

- Check cloud audit logs and query resources by tag/name/creation time.
- Verify the resource belongs to the right environment and pipeline run.
- Check whether another state already manages the resource.
- Never blindly re-run create, as it can duplicate resources or incur costs.
- If Terraform should manage the resource, use an import block or `terraform import` with the exact address and ID after verification.
- Generate a new plan and review the actions Terraform proposes post-import.

If the resource is temporary and unneeded, deletion must follow operational procedures with verified owner/dependency checks. Never delete solely by guessing from names or tags.

## 13. Resource Updated but State Does Not Fully Reflect It

If a provider reports a timeout after the cloud already updated attributes, state may not reflect the final values. Do not assume Terraform reverted the update.

Procedure:

1. Read actual attributes from the cloud API.
2. Check audit logs to confirm the request executed.
3. Run a new plan to refresh the resource and compare against configuration.
4. If state must update to match remote, review a refresh-only plan.
5. If configuration must be adjusted to match intent, update HCL in a new commit.
6. Review the new plan before applying.

Never manually edit state just to force a desired value. State must reflect real resources; configuration is where desired state belongs.

## 14. Interrupted Destroy or Replacement

Destroy/replacement requires extra caution because it can affect data or endpoints:

- Verify whether the old resource still exists or was deleted.
- Check whether the replacement resource was already created.
- Check whether dependencies still reference the old ID.
- Verify snapshots/backups and data recoverability.
- Verify which endpoint load balancers, DNS, routes, and applications point to.
- Generate a new plan and inspect remaining create/destroy actions carefully.

If a database or storage volume was deleted, never auto-apply again to create an empty resource. Evaluate backup/snapshot restoration and confirm with the data owner before deploying.

## 15. Re-Planning After a Stale Plan

Once confirmed that no old process remains and state/backend operate normally:

1. Check out the exact deployable commit; if source changed, create a new change review.
2. Initialize the exact Terraform version, provider lock file, backend, and workspace.
3. Verify provider identity and account/project/subscription.
4. Run a new plan with confirmed input variables and var-files.
5. Inspect summaries and check destroy/replacement actions.
6. Run policy checks and re-review all changes.
7. Request new approval for the new plan artifact.
8. Apply that exact newly approved saved plan.

Old approvals apply only to old artifacts. When a plan is regenerated, even if summaries look similar, bind the approval decision to the new artifact per policy.

## 16. Recovery Workflow After Partial Apply

For mid-run apply failures, never start with a retry. Follow this order:

1. **Freeze:** pause other pipelines targeting the same state.
2. **Confirm stop:** verify old Terraform processes and provider operations stopped.
3. **Preserve:** save logs, plans, approval metadata, and state snapshots/versions.
4. **Inspect lock:** verify lock owner; release orphaned locks via an approved procedure.
5. **Reconcile:** compare state resources against cloud APIs and audit logs.
6. **Resolve unknowns:** import missed resources, handle unintended resources, or update state from remote after review.
7. **Re-plan:** generate a new plan to reveal all remaining actions.
8. **Review:** inspect dependencies, destroys/replacements, data, and costs.
9. **Approve:** obtain fresh approval for the new plan.
10. **Apply:** execute the approved saved plan and monitor to completion.
11. **Verify:** run post-apply checks and record results.

Every import, state move, state removal, or refresh-only apply must be recorded in the change record. These modify management state and are not casual cleanup steps.

## 17. Do Not Auto-Retry Apply After Job Failure

CI platforms commonly support job retries. For Terraform apply, automatic retries can be dangerous because the prior operation may have succeeded in the cloud, state may have been partially written, resources may exist unrecorded in state, saved plans may be stale, and API timeouts do not reveal whether requests executed.

By default, apply failures should require operator evaluation. Low-impact steps like fetching dependencies or read-only queries may auto-retry per policy, whereas apply must go through state verification and re-planning if status is uncertain.

Never retry based solely on exit code. Combine error class, operation status, backend locks, provider diagnostics, and cloud audit logs.

## 18. Designing Overlap-Resistant Pipelines

Pipelines should serialize operations capable of writing the same backend key/workspace. Concurrency groups can be named by environment and state identity, for example:

~~~text
terraform:production:network-state
terraform:staging:application-state
~~~

These are illustrative concurrency lock keys. Use your CI platform's equivalent feature so only one apply job executes for the same state at a time.

When a new pipeline triggers, avoid auto-canceling an active apply job that may be altering infrastructure. If the organization requires `cancel-in-progress`, establish procedures to verify remote/state status and handle locks post-cancellation.

Backend state locking and CI concurrency controls complement each other. Backend locks protect state operations; CI concurrency avoids queues of pipelines generating plans that sequentially turn stale.

## 19. Controlling Timeouts and Cancellation Signals

CI timeouts should exceed normal provider/resource runtimes while providing a grace period for Terraform to finish and release locks.

Runner design should:

- Give Terraform an opportunity to catch stop signals and finish operations.
- Avoid killing processes immediately upon job timeout if the platform supports graceful shutdown.
- Log when cancel was sent and when the process actually terminated.
- Preserve backend lock metadata for investigation.
- Never start a new apply job before verifying the old process.
- Set separate timeouts for providers/APIs and the overall job.

No timeout guarantees the cloud API canceled an in-flight request. After the runner stops, still inspect actual resource status.

## 20. Keeping Plan Artifacts and Approvals Time-Bounded

Plan artifacts should not be retained or reused indefinitely. Set short lifetimes per release process and invalidate approvals if state changes after planning, source commits or module dependencies change, provider lock files or Terraform versions change, backend/workspace/environment changes, the plan exceeds the allowed review window, or the plan/apply job is canceled in an indeterminate state.

Binary plans and JSON plans can contain state, input values, and secrets. Artifact stores must restrict read access, encrypt at rest/in transit, audit, and enforce proper retention. Never dump sensitive artifacts into logs or repositories.

## 21. Monitoring and Alerting

| Metric | Meaning |
|---|---|
| Stale plan rate | Frequency of plans becoming stale before apply |
| Apply failure rate | Percentage of failed applies |
| Canceled apply count | Number of canceled apply jobs |
| Lock wait duration | Time spent waiting on state locks |
| Orphan resource count | Resources existing in cloud but absent from state |
| Recovery duration | Time from failure until state/infrastructure is verified |
| Re-plan count | Number of times plans had to be regenerated before deployment |
| Approval age | Elapsed time from plan to approval/apply |

If stale plans spike, pipelines may be generating plans too early, running too many jobs concurrently, or failing to coordinate out-of-pipeline actions. If canceled applies rise, examine timeouts, runner stability, and `cancel-in-progress` rules.

## 22. Scenario Example: Provider Timeout After Creating a Subnet

A plan includes creating a subnet, route table, and association. Apply logs show the subnet was created, yet the provider timed out before recording the result; the job was marked failed.

Do not immediately rerun the saved plan. First confirm the runner stopped, inspect state, and query cloud APIs by VPC, CIDR, tags, and creation time. If the subnet exists outside state, confirm it was created by that exact run and is not managed by another state. Import it into the exact resource address if management should continue, generate a new plan so Terraform computes the missing route table and association, review, and re-approve.

If the subnet does not exist, a new plan will propose creating it again. If the subnet exists and state already recorded it, the new plan will propose only the remaining dependencies. Decisions must rely on verified state and remote infrastructure.

## 23. Scenario Example: Job Canceled During Database Replacement

An apply begins replacing a database due to an attribute change that cannot update in place. An operator cancels the job upon realizing the change window is about to end.

Do not assume the old database remained intact or the new database was not created. Confirm the Terraform process stopped; inspect state, cloud resources, snapshots, replication, endpoints, and audit logs. If the new database was created, evaluate data and application connectivity before deciding how to proceed. If the old database was deleted, halt any automatic recreation and shift to data recovery procedures with the owner.

Once status is established, generate a new plan, review remaining replacements/destroys, and obtain approval for a new change window. Never reuse the old approval if actions or data conditions changed.

## 24. Common Recovery Mistakes

| Wrong Action | Risk | Right Action |
|---|---|---|
| Immediately retrying apply job | Duplicates resources or applies stale plan | Verify state and cloud, generate a new plan |
| Using `-lock=false` | Two processes write the same state | Identify lock owner and follow proper procedure |
| Force-unlocking while process is running | Loses concurrency protection | Unlock only after confirming old process stopped |
| Deleting lock records directly in backend | Corrupts metadata or hides active operations | Use supported Terraform/backend mechanisms |
| Hand-editing state JSON | Breaks resource mappings or corrupts state | Use supported state/import commands and review |
| Deleting suspected orphan resources immediately | Data loss or broken dependencies | Verify owner, ID, and impact first |
| Reusing old approval for new plan | New actions go unreviewed | Approval must bind to the new artifact |
| Assuming canceled means rolled back | Cloud may already have changed | Reconcile audit logs and remote state |

## 25. On-Call Operator Checklist

When alerted to a stale plan, canceled job, or partial apply:

- [ ] Identify exact module, environment, backend key, and workspace.
- [ ] Record pipeline run ID, commit SHA, job ID, and failure timestamp.
- [ ] Confirm old Terraform/provider processes stopped completely.
- [ ] Confirm no other pipeline is applying to the same state.
- [ ] Save required logs and artifacts in a protected location.
- [ ] Check lock owner and lock ID.
- [ ] Snapshot/version-backup state before recovery operations.
- [ ] Reconcile resources in state against cloud APIs.
- [ ] Identify resources possibly created/updated/deleted yet unrecorded.
- [ ] Handle orphans or imports under change records.
- [ ] Generate a new plan and review actions.
- [ ] Obtain fresh approval before apply.
- [ ] Apply the exact new saved plan and perform post-apply verification.

## 26. Pipeline Design Checklist

Before putting a Terraform workflow into production:

- [ ] Concurrency groups keyed by backend key/workspace exist.
- [ ] Active applies are not auto-canceled without recovery procedures.
- [ ] Timeouts and graceful termination are configured properly.
- [ ] Apply jobs never auto-retry blindly.
- [ ] Saved plans bind to commit, environment, and state identity.
- [ ] Approvals expire whenever plans or state require regeneration.
- [ ] State backend has versioning/backups, locking, and auditing.
- [ ] Runners log enough to identify the last process and operation.
- [ ] Runbooks exist for stale plans, orphan resources, and partial applies.
- [ ] Plan/state artifacts are protected with retention limits.
- [ ] Post-apply verification checks both Terraform and real services.

## 27. Best Practices

When a plan is stale, generate a new plan after verifying state. When a job is canceled, confirm the old process stopped and reconcile cloud operations. When an apply fails mid-run, preserve state, inspect locks, compare state resources against remote infrastructure, and only then decide on imports, refresh-only updates, or continuing deployment.

Never automatically retry apply when operation outcomes are uncertain. Use backend locking, concurrency controls, per-job identities, time-bounded plan artifacts, and approvals bound to exact artifacts. All state repair actions must be logged, reviewed, and verified.

A reliable recovery process always starts from verified state. Only when the team knows exactly which processes are running, which version state sits at, and which resources truly exist in the cloud can it safely generate a new plan and continue deployment without increasing infrastructure risk.
