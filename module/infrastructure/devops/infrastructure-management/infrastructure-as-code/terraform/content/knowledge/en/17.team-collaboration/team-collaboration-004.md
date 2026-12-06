# Preventing Two People from Applying to the Same Infrastructure Scope Simultaneously

When multiple engineers or pipelines operate Terraform, two processes can read the same state and then attempt to modify infrastructure around the same time. Without coordination mechanisms, one process can mutate state while another is planning or executing. The result can be stale saved plans, overwritten changes, duplicate resources, or a state that no longer accurately reflects infrastructure.

Terraform state locking serializes operations on the same state when the backend supports locking. However, state locking only protects a specific state scope; it is not a lock on the entire cloud account, does not prevent manual out-of-band changes outside Terraform, and does not automatically coordinate different states managing the same resource. Therefore, teams must combine a locking-capable remote backend, CI/CD concurrency rules, clear ownership boundaries, and a workflow for handling stale plans.

After this lesson, you will be able to:

- Explain the risks when two Terraform processes apply to the same state scope concurrently.
- Distinguish state locking, the dependency graph, and CI/CD concurrency control.
- Configure a backend with state locking and use `-lock-timeout` appropriately.
- Design concurrency keys based on backend, state key, and workspace.
- Recognize the limitations of locking when multiple states manage the same resource.
- Handle stale saved plans and stuck locks safely.
- Design coordination workflows for local development, CI/CD, and production environments.

## 1. Why Are Concurrent Applies Dangerous?

Terraform computes changes from the configuration, state, and provider data read at plan time. Suppose two engineers, A and B, start from the same state at serial S:

1. A runs plan and determines a security group needs to be created.
2. B also runs plan from the same state S and sees a different plan.
3. A applies successfully, creating the resource and updating state to a new serial.
4. B proceeds to apply a plan based on the old state.

Without locking and plan validity checks, B could execute operations based on outdated information. Some backends/providers may reject the operation or detect a conflict, but you should not rely on cloud APIs to protect state consistency.

Common risks include:

- Two processes simultaneously creating similar resources, causing duplicates or name collisions.
- One process updating a resource while another replaces or destroys it.
- Saved plans created from an old state becoming invalid at apply time.
- One process writing a new state while another prepares to write an outdated state.
- Operators confusing the outputs of two applies and struggling to determine the final state.
- Resources getting created successfully while state fails to update properly due to interference from another process.

Especially with databases, networking, IAM, storage, or shared resources, concurrent operations can cause broader disruption than a typical application deployment.

## 2. What Does State Locking Protect?

State locking is a mechanism backends use to prevent multiple Terraform operations from concurrently writing or performing unsafe operations on a single state. When a command requires locking state, Terraform requests a lock from the backend. If the state is already locked by another process, the new command waits or fails with a lock error depending on the configured timeout.

When the operation finishes, Terraform releases the lock. If the process terminates abnormally, the backend may retain lock information for operators to investigate.

```mermaid
sequenceDiagram
    participant A as Terraform A
    participant B as Terraform B
    participant S as Remote backend/state
    A->>S: Request lock
    S-->>A: Grant lock
    B->>S: Request lock
    S-->>B: State is locked
    A->>S: Read/write state and complete
    A->>S: Release lock
    S-->>B: Lock available
    B->>S: Continue operation after acquiring lock
```

State locking takes effect for processes using the same backend and the same state identity. When a backend does not support locking, Terraform cannot provide an equivalent coordination mechanism across multiple machines or pipelines on its own.

### A Lock Is Not a Lock on the Entire Infrastructure

A state lock protects the state managed by the backend. It does not prevent:

- Users editing resources directly through the cloud console or provider CLI.
- Another tool calling cloud APIs without using that Terraform state.
- Two Terraform root modules using two different states while managing the same remote resource.
- Two independent states creating resources with overlapping names or blast radius.
- A process modifying a different state, backend, or workspace.

Therefore, state locking must be paired with IAM permissions, change management workflows, audit logs, and resource ownership rules.

## 3. A Remote Backend Is the Foundation for Team Coordination

When each engineer keeps a separate local state file, each workstation can plan from a different state. Local file locks only protect processes accessing that exact local file; they do not provide a shared lock across copies on other machines.

In a team environment, use an appropriate remote backend so team members and pipelines operate on a central state. The backend should support:

- Centralized state storage and permission-based access.
- State locking for operations requiring protection.
- Encryption at rest and in transit per service configuration.
- Versioning or backups for state recovery.
- Audit logs or operation history when supported by the platform.
- State separation by environment and management scope.

Illustrative backend configuration example:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

This is an example for the AWS S3 backend using its native lock file mechanism, supported from Terraform 1.10 onward; check the backend documentation and the Terraform version in use. Other backends have their own locking mechanisms and parameters. Do not copy this configuration blindly to another backend or an unsupported version.

A remote backend does not automatically guarantee the entire workflow is safe. Teams still need to configure bucket/container permissions, protect credentials, verify state keys, configure workspaces, and test actual backup and locking behavior.

### Only the Same State Identity Shares a Lock

A backend location is typically identified by backend type, storage configuration, state key or path, and workspace. If two people use the same bucket with different keys, they are operating on two distinct states and do not share a state lock.

Examples:

| Configuration | State identity | Is the lock shared? |
| --- | --- | --- |
| Same backend, same key, same workspace | One state | Yes, if the backend supports locking. |
| Same backend, different key | Two states | No. |
| Same key, different workspace | Two independent states | No. |
| Same workspace name, different backend | Two state locations | No. |

Do not check only the bucket name or workspace name to conclude two commands share a state. Verify the complete backend configuration, key/path, and workspace mapping.

## 4. Locking in Terraform Commands

Terraform automatically requests a state lock for operations that need state protection if the backend supports it. When encountering a held lock, you can instruct it to wait for a duration:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

`-lock-timeout` sets how long to wait to acquire the lock. If the timeout expires before acquiring it, the command fails with an error. Choose a timeout matching deployment duration and pipeline policy; a long timeout will not resolve a hung process or a stale lock.

Do not disable locking to force a command through:

```bash
# Do not use as a routine way to handle conflicts
terraform apply -lock=false
```

With `-lock=false`, Terraform bypasses state locking. If another process is operating on the same state, both processes can collide and cause inconsistency. Consider it only in thoroughly assessed exceptional situations, never in routine team deployment pipelines.

### Does Plan Hold the Lock While Waiting for Approval?

No. `terraform plan` may acquire a lock while reading/refreshing state and building the plan, then release the lock when the command finishes. While the plan is sent to reviewers and awaiting approval, the lock is not held throughout that waiting period.

This allows other operations to continue using the state. If another apply updates the state before the saved plan is applied, Terraform may reject the old saved plan because it no longer matches the current state. The pipeline must generate a new plan and review it again.

## 5. How Does State Locking Differ from the Dependency Graph and Concurrency Control?

Three mechanisms are frequently confused:

| Mechanism | Protection scope | Purpose |
| --- | --- | --- |
| Dependency graph | Resources/modules within a single Terraform run | Orders operations and enables parallel execution. |
| State locking | One state identity in the backend | Prevents conflicting Terraform operations on the same state. |
| CI/CD concurrency control | Jobs within the scope managed by the CI platform | Serializes or limits jobs affecting the same environment/state. |

`depends_on` does not lock state and does not prevent two pipelines from running concurrently. `-parallelism` limits concurrent operations inside a single Terraform process, not across multiple independent processes. CI concurrency groups also do not replace backend locks because users might run Terraform outside the pipeline.

A sound design uses all three layers for their intended purposes: the dependency graph for resource ordering, backend locking for state, and CI concurrency to coordinate team deployments.

## 6. Designing Concurrency Keys by State Scope

Pipelines must identify which jobs cannot run `apply` simultaneously. A concurrency key should represent the exact state identity, typically including:

- Managing module or stack.
- Environment.
- Backend or state storage location.
- State key/path.
- Workspace, if the backend uses workspaces.

Example logical key value:

```text
terraform:aws:company-state:platform/production/network.tfstate:default
```

Every workflow that can modify this state must use the same concurrency key. If each workflow adds its own workflow name to the key, two different workflows could accidentally run in parallel even though they modify the same state.

Conversely, avoid using a single overly broad key for the entire Terraform repository if states are truly independent and safe to deploy in parallel. The lock scope should reflect state boundaries and resource risk.

### GitHub Actions Example

```yaml
name: Terraform production apply

on:
  workflow_dispatch:

concurrency:
  group: terraform-${{ vars.TF_STATE_SCOPE }}
  cancel-in-progress: false

jobs:
  apply:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4

      - name: Terraform init
        run: terraform init -lockfile=readonly

      - name: Apply approved plan
        run: terraform apply -input=false production.tfplan
```

`TF_STATE_SCOPE` must be set to the same value for every workflow that can apply to the same state. `cancel-in-progress: false` avoids requesting cancellation of an active job when a new job enters the same concurrency group. GitHub Actions concurrency groups limit concurrent runs within a group, but they are not an unbounded FIFO queue; a waiting job can be superseded by a newer pending job. If an organization requires preserving every deployment request in order, use an appropriate run queue mechanism.

This example illustrates only the concurrency mechanism; a production workflow also needs plan generation, an approval gate, fetching the exact saved plan, revision verification, credentials, and post-deployment checks. Backend locking must remain enabled to protect state even against operations outside this workflow.

### Do Not Create Different Keys for the Same State

Conceptually flawed example:

```yaml
concurrency:
  group: terraform-${{ github.workflow }}-${{ vars.TF_STATE_SCOPE }}
```

If two workflows have different names but share the same state scope, their groups also differ and both jobs can still run in parallel. Only include the workflow name when the goal is to isolate that workflow and you have proven no other workflow affects the same state.

## 7. Multiple States Managing the Same Infrastructure Scope

Backend locks only coordinate processes sharing the same state identity. If two root modules use separate states yet manage the same remote resource, each state has its own lock. Two processes can still modify that resource simultaneously.

Example:

- The `network` stack manages security group `application-sg` in `network.tfstate`.
- The `application` stack also declares a resource for the same security group in `application.tfstate`.

The two states do not share a lock. One pipeline could modify the security group while the other replaces or deletes it. This is an ownership and state-splitting defect that cannot be solved merely by increasing lock timeouts.

### One Remote Resource Should Have One State Owner

Teams should designate which state is the authoritative manager for each resource. Other stacks needing information should consume it via module outputs, remote state outputs, or an explicitly designed data interface; do not redeclare the same resource to “co-manage” it.

When transferring ownership between states, follow a controlled migration process:

1. Identify the old address, new address, and remote ID.
2. Pause pipelines that can modify either state.
3. Back up both states and verify backend/workspace.
4. Perform the state move or remove/import following the appropriate procedure.
5. Run plan on both stacks to confirm no resource is duplicated or unintentionally destroyed.
6. Resume pipelines only after new ownership is clear.

Do not arbitrarily run `terraform state rm` in the old state and then apply in the new state without a handoff plan. The unmapped gap can cause another pipeline to recreate the resource.

## 8. Saved Plans and Conflicts Between Two Pull Requests

Saved plans ensure reviewers and executors use the same plan. However, they do not lock state for the entire time awaiting approval.

Suppose PR A and PR B both generate saved plans from state serial 20:

1. A creates `plan-A` from serial 20.
2. B creates `plan-B` from serial 20.
3. A is approved and applied; state updates to serial 21.
4. B is approved afterward, but `plan-B` is still based on serial 20.
5. Terraform detects the saved plan is no longer valid and rejects the apply.

This is protective behavior. Do not attempt to bypass it using `-lock=false`, `state push -force`, or manual state editing.

Remediation workflow:

1. Keep PR B open and report that the old plan is stale.
2. Pull the latest branch/commit state according to repository policy.
3. Generate a new plan from the current state and the same target variable set.
4. Compare the new changes with PR B's intent.
5. Ask reviewers to inspect the new plan and re-approve.
6. Apply the exact new saved plan after approval.

If PR A modified the same resources PR B intends to change, rebasing or design coordination may be needed before regenerating the plan.

## 9. Run Queues in Terraform Management Platforms

Some Terraform management platforms provide per-workspace run queues. With Terraform Cloud or HCP Terraform, runs in the same workspace are queued to avoid concurrent execution on the same workspace state. This workflow can integrate policy checks, approvals, and remote execution.

A run queue saves teams from building all orchestration logic for that workspace themselves. Still, understand its scope:

- The queue is tied to the platform's workspace/state.
- Two different workspaces do not automatically share a queue merely because they target the same cloud account.
- If multiple workspaces manage the same resource, cross-workspace ownership and coordination are still required.
- Direct out-of-band actions or cloud API changes fall outside the run queue.

If using the Terraform CLI with a standard remote backend, verify the locking capabilities and limits of that specific backend. Do not assume every remote backend provides a run queue, policy approvals, or remote execution.

## 10. Stuck Locks and How to Handle Them

A lock can remain behind if a Terraform process crashes, a runner loses connectivity, or a job terminates abnormally. Subsequent commands may then report that state is locked and display the lock ID and holder information.

Before intervening, verify:

- Whether the job or process holding the lock is still running.
- Whether the runner is waiting on an API call or retrying.
- Whether another apply session is actively making changes.
- Whether the lock ID belongs to the exact backend, workspace, and state under investigation.
- Whether logs and start/end timestamps exist for the lock-holding process.

### Do Not Force-Unlock Without Verification

`terraform force-unlock LOCK_ID` releases the lock matching the supplied ID. This command can be dangerous if the original process is still running: another process could acquire the lock and operate on the same state.

Only use `force-unlock` after verifying the lock is stale, the lock-holding process is no longer active, and the operator is authorized under procedure. Take the exact lock ID from the Terraform/backend message; do not guess the ID and do not use this command merely because a job is taking a long time.

```bash
terraform force-unlock 12345678-90ab-cdef-1234-567890abcdef
```

After releasing the lock, inspect state and generate a new plan. Do not continue using a saved plan created before the incident if state or execution changed.

### If the Lock-Holding Process Cannot Be Identified

Do not delete the lock record directly from storage. Gather lock metadata, check runners, audit logs, and backend status. If needed, ask backend administrators to verify according to operational procedures. Deleting a lock improperly can strip protection from an active apply.

## 11. Role of `-parallelism`

Terraform can execute multiple independent operations within a single run based on the dependency graph. The `-parallelism` option limits concurrent operations inside that process:

```bash
terraform apply -parallelism=5
```

This limit is useful when provider APIs enforce rate limits or a system needs reduced load. However, it does not prevent another person from running a second Terraform command on the same state. Two processes can each run with `-parallelism=1` and still collide without state locking.

Do not use `-parallelism=1` in place of backend locking or CI concurrency. These are different control layers.

## 12. Out-of-Band Changes and Emergency Operations

State locks cannot stop operators from modifying resources via the cloud console, custom scripts, or other tools. If multiple teams have permission to edit the same resource, define the authoritative source of change and how changes sync back to Terraform.

During an emergency incident:

1. Log the incident, responsible person, and resource scope.
2. Check whether any Terraform pipeline holds a lock or is about to apply.
3. If direct changes are unavoidable, notify the state-owning team and pause relevant pipelines.
4. Record remote IDs, actions, timestamps, and the executing identity.
5. Once stable, run plan to detect drift.
6. Update HCL or use refresh-only/import depending on management intent.
7. Require independent review before resuming normal applies.

Do not run `terraform apply` concurrently with manual operations modifying the same resources. If overlap cannot be avoided, assign a coordinator and verify state before proceeding.

## 13. Practical Example: Two Pipelines Deploying the Network Stack

Suppose two workflows can modify `platform/production/network.tfstate`: one triggers when a pull request is merged, and the other is triggered manually for production hotfixes.

If each workflow has its own concurrency group, both can run simultaneously. Backend state locking may serialize actual operations on the same state, yet the second job still has to handle its old plan becoming invalid.

Redesigned setup:

- Both workflows use the same concurrency key `terraform-platform-production-network`.
- Both use the same backend key and workspace.
- Backend locking remains enabled.
- Plans are generated and reviewed for the exact commit and variable set.
- Applies use only approved saved plans.
- If state changes before apply, the pipeline generates a new plan and requires re-review.
- The emergency workflow uses the same state scope while recording the incident and audit trail.

If another workflow manages a security group inside the network stack using a different state, a shared concurrency key alone will not protect that security group from cross-state changes. The team must consolidate to one owning state or establish higher-level coordination across overlapping stacks.

## 14. Common Errors and Remedies

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Error acquiring the state lock` | Another process is operating on the same state, or an old lock was not released. | Identify the process and wait; only force-unlock after verifying the lock is stale. |
| Two workflows still run in parallel | Different concurrency keys for the same state. | Use one unified key based on state identity across all workflows. |
| Saved plan rejected during apply | State changed after the plan was created. | Generate a new plan, re-review, and re-approve. |
| Two stacks edit the same resource | Resource is managed by multiple independent states. | Designate one owning state and migrate ownership in a controlled manner. |
| Job waits on lock too long | Prior apply is long-running, runner hung, or lock is stale. | Check logs, backend metadata, and processes; never disable locks carelessly. |
| Conflicts occur even with `-parallelism=1` | Option only limits parallelism inside a single process. | Enable backend locking and CI concurrency. |
| Local states out of sync across machines | Each workstation holds a separate state copy. | Move to a shared remote backend with locking and backups. |
| Manual changes made while Terraform runs | Changes occur outside state locks. | Coordinate change windows, cloud permissions, and drift reconciliation. |
| Force-unlock causes new conflicts | Original process was still active when the lock was deleted. | Only force-unlock after confirming no lock-holding process remains. |

## 15. Operational Workflow to Prevent Concurrent Applies

1. **Define state scope:** document the backend, key/path, workspace, and stack owner.
2. **Use a shared remote backend:** all team members and stack pipelines access the exact same state location.
3. **Enable state locking:** verify the backend supports it and Terraform actually acquires locks during operations.
4. **Standardize CI concurrency:** every workflow that can apply to the same state must share the same concurrency key.
5. **Use saved plans:** bind plans to commits, workspaces, variables, and reviewed artifacts.
6. **Check for stale plans:** if state changes while awaiting approval, generate a new plan and re-review.
7. **Keep resource ownership clear:** never let multiple independent states co-manage a single remote resource.
8. **Restrict apply permissions:** use dedicated executor identities and protected environments for production.
9. **Coordinate manual changes:** require notifications, change windows, and audits for out-of-band actions.
10. **Monitor locks and run queues:** detect hung jobs, stale locks, and queued deployments waiting too long.
11. **Reconcile post-apply:** verify state, remote resources, and service health.

## 16. Review Checklist

Before allowing multiple people or pipelines to work on a stack:

- Do all processes use the exact same backend, key/path, and workspace?
- Does the backend provide state locking and appropriate backup/versioning?
- Does any workflow use a different concurrency key for the same state?
- Does the concurrency group accidentally include the workflow name, preventing serialization across pipelines on the same state?
- Are saved plans tied to the current commit and state?
- Does the pipeline regenerate plans and require re-review when plans go stale?
- Does any other state co-manage a remote resource?
- Is there a controlled procedure for handling stale locks and `force-unlock`?
- Can anyone or any tool modify cloud resources outside Terraform?
- Are plan, apply, backend, and cloud API permissions separated according to least privilege?
- Are logs, plan artifacts, and state protected?
- Is there an audit record tracking the plan creator, approver, and executor?

## Conclusion

To prevent two people from applying to the same infrastructure scope concurrently, teams must accurately define state identity and use a backend that supports state locking. CI/CD must share a common concurrency key across all workflows able to modify the same state, and saved plans must be regenerated and re-reviewed if state changes while awaiting approval. Locks do not protect separate states, manual changes, or resources managed by multiple stacks; therefore, clear ownership, access controls, and change coordination workflows are essential control layers alongside state locking.
