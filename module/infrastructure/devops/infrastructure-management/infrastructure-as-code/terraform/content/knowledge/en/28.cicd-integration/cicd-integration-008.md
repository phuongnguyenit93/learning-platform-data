# Preventing Concurrent Runs with State Locking and Pipeline Orchestration

When multiple people or pipelines run Terraform against the same state simultaneously, operations can collide. Two jobs planning from an old state version, one job applying while another updates state, or two pipelines deploying the same root module concurrently can produce unpredictable results. Terraform uses state locking to protect operations on the same state when the backend supports locking. CI/CD must add orchestration so jobs queue cleanly per state scope.

Within module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, state is the record mapping resource addresses to real infrastructure. This lesson explains how state locks work, what scopes locks protect, how to configure wait timeouts, handle stale locks, design concurrency groups, and organize plan/apply pipelines to prevent competing deployments.

## Objectives

After this lesson, learners can:

- Explain race conditions that occur when multiple Terraform processes share a state.
- Describe state locking and backend requirements to support locking.
- Determine lock scope by backend, state key, and workspace.
- Distinguish state locks from CI concurrency, provider parallelism, and cloud resource locks.
- Use `-lock-timeout` to wait for locks for a bounded duration.
- Identify and resolve stale locks safely; understand the risks of `force-unlock` and `-lock=false`.
- Design pipeline groups keyed by state identity to serialize competing operations.
- Allow independent states to deploy in parallel while controlling shared dependencies.
- Structure plan, approval, and apply to avoid using outdated saved plans.

## 1. Why Prevent Concurrent Runs?

State holds the information Terraform uses to track which resources are managed, their real IDs, and the latest attributes recorded by providers. If two processes read the same state and update it under conflicting assumptions, they can introduce race conditions.

Example:

1. Pipeline A reads state version 10 and creates a plan.
2. Pipeline B also reads state version 10.
3. Pipeline A applies, creates a new resource, and writes state version 11.
4. Pipeline B proceeds using a plan generated from state version 10.
5. Without locking and validity checks, B may attempt to write incompatible data or fail because state already changed.

Potential consequences include:

- Overwritten state or lost updates if backend/tooling lacks proper protection.
- Plans no longer reflecting the latest state.
- Two jobs creating or replacing the same resource simultaneously.
- One job deleting a resource another job just modified.
- Pipelines failing mid-run and leaving states needing investigation.
- Operators struggling to tell which job owned a change.

State locking and pipeline orchestration reduce the risk of processes competing on the same state.

## 2. What Does State Lock Protect?

A state lock is a state access coordination mechanism supported by the backend. When a Terraform operation requires locking, Terraform asks the backend to grant a lock before executing the operation. If another process holds the lock, the new process must wait or exit with a lock contention error.

Locks prevent multiple Terraform processes from simultaneously running operations that may write or update state for the same state identity.

Key points:

- A lock applies to a specific state, not the entire repository.
- Locks are acquired and released over the operation's lifecycle.
- The backend must support locking for Terraform to use this mechanism.
- Locks do not replace backups, versioning, or state access control.
- Locks do not directly lock cloud APIs or prevent operators from changing resources outside Terraform.

Terraform automatically uses state locking for lock-requiring operations when supported by the backend. Operators do not manually create a lock file per run.

## 3. The Backend Determines the Locking Mechanism

The Terraform backend is responsible for storing state and, if supported, coordinating locks across clients. Implementation varies by backend:

- Some backends use a dedicated lock object or lock file.
- Some backends use leases or storage-system locking primitives.
- HCP Terraform/Terraform Enterprise orchestrates runs and state per workspace.
- Local backends or backends lacking locking support do not offer the same protection across multiple machines.

Never assume every backend supports locking. Before designing a pipeline, check backend documentation and verify locking is enabled in your actual configuration.

With remote backends, access permissions for state and lock metadata must be granted appropriately to the Terraform identity. If a pipeline has read/write rights to state but lacks rights to create or update lock metadata, operations may fail.

## 4. Lock Scope: Backend, Key, and Workspace

To coordinate accurately, identify the state identity. Typically, state identity is defined by backend configuration and specific state location, such as bucket/container, key/path, and workspace.

Example group of root modules with states:

| Root Module | Backend Key | Workspace | Orchestration Scope |
| --- | --- | --- | --- |
| `network-dev` | `terraform/network/dev.tfstate` | `default` | Separate lock group |
| `network-prod` | `terraform/network/prod.tfstate` | `default` | Separate lock group |
| `application-prod` | `terraform/application/prod.tfstate` | `default` | Separate lock group |

The pipeline must use the same concurrency key for every job capable of accessing the same state identity. If the key uses only repository name, independent environments get serialized needlessly. If the key uses only environment name without state path, distinct states in the same environment may get grouped together or matching states missed.

Build concurrency keys from components identifying the state, for example:

```text
<backend-id>/<state-key>/<workspace>
```

Never include secrets or credentials in concurrency keys. Use stable, non-sensitive logical identifiers.

## 5. Only One Write Operation per State at a Time

For the same state, plan/apply operations can contend for locks. Backend locking keeps Terraform from concurrently running lock-requiring operations. Pipeline orchestration should add explicit queuing so operators see which job is running and which is waiting.

Example:

```text
State: production/network

Job A: apply commit 1  -> RUNNING
Job B: apply commit 2  -> QUEUED
Job C: plan commit 3   -> QUEUED or runs afterward per policy
```

When A finishes, the pipeline can let B run. However, plans generated for B or C before A applied may already be outdated. Thus, subsequent jobs must generate a fresh plan against current state rather than blindly applying a previously generated plan.

State locks are normally held only while Terraform operations execute, not throughout human approval wait times. Pipeline queues and state locks are two separate layers: queues coordinate job order; backend locks protect state during actual operations.

## 6. Locking During Plan and Apply

Standard `terraform plan` also uses state locks when supported by the backend, because planning may read state and run refresh. The lock is released when the operation ends.

When creating a saved plan:

```bash
terraform plan -out=production.tfplan
```

Terraform does not hold the state lock while reviewers inspect the plan. When applying the saved plan:

```bash
terraform apply production.tfplan
```

Terraform acquires the appropriate lock during apply. If state changed since the plan was created, the saved plan may no longer be valid and Terraform may refuse apply. The pipeline must generate a new plan after resolving the state change rather than trying to bypass the check.

Do not confuse a saved plan existing with state being locked. A plan artifact is a stored calculation result; a lock is a temporary backend synchronization mechanism.

## 7. Waiting for Locks with -lock-timeout

If state is in use by another operation, Terraform can wait for a bounded time before failing. Use `-lock-timeout` to specify wait duration:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

`5m` is an example; choose a duration suited to operation runtimes and pipeline SLAs.

`-lock-timeout` is useful when:

- Another apply is running and expected to finish shortly.
- Multiple jobs target the same state with backend locks serving as a final safeguard.
- Short operations should queue briefly instead of failing immediately.

It does not:

- Create extra locks or expand pipeline permissions.
- Release an actively held lock.
- Guarantee the job succeeds once the wait finishes.
- Replace CI/CD concurrency groups or queues.

If a lock is held unusually long, investigate the job owner instead of increasing timeouts indefinitely.

## 8. Why Avoid Using -lock=false?

`-lock=false` tells Terraform to skip state locking for that operation:

```bash
terraform plan -lock=false
```

This is a risky option whenever multiple people or pipelines can access the same state. Two operations can read/write concurrently, causing state conflicts or inconsistent plan/apply results.

Do not use `-lock=false` to:

- Make pipelines run faster during lock contention.
- Bypass "state locked" errors.
- Allow multiple concurrent production applies.
- Avoid investigating a running or hung job.

If a backend lacks locking support, `-lock=false` provides no fallback protection; choose a backend or operational model with proper synchronization before letting multiple runners share state.

## 9. Handling Stale Locks and force-unlock

A lock can remain behind if a runner crashes, loses connectivity, or terminates abnormally. Before intervening, verify whether the lock is genuinely stale.

Investigation steps:

1. Read the lock ID, operation, user/identity, hostname, and timestamp reported by the backend.
2. Check CI/CD to see if the corresponding job is still running, waiting, or hung.
3. Inspect processes/runners and logs to confirm the operation has ended.
4. Ask the owner if automated logs are inconclusive.
5. Run `force-unlock` only when certain the lock-holding operation is no longer active.

Force-unlock command:

```bash
terraform force-unlock LOCK_ID
```

This command deletes the specified lock. If the old process is still running, unlocking can allow another operation to write state concurrently and corrupt data.

`force-unlock` is not a routine cleanup step. Never run it automatically in pipelines upon hitting lock contention. Only authorized operators should execute it after verifying the lock is stale and confirming the exact state.

## 10. A State Lock Is Not a Cloud Resource Lock

State locks protect Terraform state—they do not prevent users or external systems from modifying cloud resources.

Example:

- Terraform holds a state lock for `production/network`.
- An operator opens the cloud console and edits a route table.
- Cloud APIs still accept the manual change because a state lock does not lock the route table.
- Terraform can detect that change only on the next refresh/plan if the provider reads that attribute.

Combine state locking with IAM, change management, audit logs, and policies restricting manual changes. State locks prevent Terraform processes from racing on the same state; they do not replace change controls outside Terraform.

## 11. Orchestrating Pipelines by State Identity

CI/CD must prevent jobs capable of writing the same state from running concurrently. Use your CI platform's concurrency groups or resource queues.

Pseudocode YAML example—adjust property names to your CI platform:

```yaml
jobs:
  terraform_apply:
    concurrency:
      group: terraform-${BACKEND_ID}-${STATE_KEY}-${WORKSPACE}
      cancel-in-progress: false
    steps:
      - run: terraform init
      - run: terraform plan -lock-timeout=5m -out=tfplan
      - run: terraform apply -lock-timeout=5m tfplan
```

This illustrates structure, not literal YAML for every CI platform. Ensure the group key is derived from state identity and concurrency scope covers every workflow capable of writing that state.

Principles:

- Use the same group key for plan/apply jobs sharing a state when platform-supported.
- Do not cancel an active production apply just because a new commit arrived.
- If a job is canceled before Terraform finishes, inspect the runner and locks before rerunning.
- Serialize production applies; restrict who can bypass queues.
- Do not hold state locks while waiting for human approval.
- Subsequent jobs must create a fresh plan if state changed.

## 12. Separating Concurrency Across Independent States

Do not serialize all Terraform jobs in a repository if root modules use separate states with no shared resources needing coordination.

Example:

```text
terraform/network/development  -> state A
terraform/network/production   -> state B
terraform/application/dev      -> state C
terraform/application/prod     -> state D
```

Jobs A, B, C, and D can run in parallel if:

- Backend/state identities are truly independent.
- No two states manage the same remote resource.
- No operational dependencies dictate job ordering.
- Cloud API quotas and platform limits allow it.

If production application depends on updated production network, the pipeline must model a dependency between the two stages. Separate state locks do not automatically order deployments across states.

## 13. One Resource Should Not Be Managed by Multiple States

Two independent states have independent locks. If both manage the same remote resource, their locks do not protect each other because each backend state treats itself as sole owner.

Unsafe example:

- State A manages `aws_security_group.shared`.
- State B also imports that same security group.
- Pipelines A and B run in parallel, each locking only its own state.
- Two plans may propose conflicting changes to the same security group.

Establish a single Terraform state owner per remote resource. Other states should consume outputs or published data through explicit interfaces rather than importing the same resource.

## 14. Coordinating Dependencies Across Multiple States

When splitting infrastructure across multiple states, Terraform's dependency graph does not automatically span independent root modules. CI/CD must orchestrate order:

```mermaid
flowchart TD
    A[Network plan/apply] --> B[Publish network outputs]
    B --> C[Application plan/apply]
    C --> D[Smoke tests]
    D --> E[Monitoring plan/apply]
```

The pipeline should:

1. Apply foundational state first.
2. Publish required outputs through a controlled interface.
3. Run fresh plans for states consuming those outputs.
4. Apply in the reviewed order.
5. Halt the chain if an upstream stage fails or outputs are unready.

Never use a global concurrency group as a substitute for a dependency graph. A global group serializes jobs yet fails to prove proper dependency ordering.

## 15. HCP Terraform and Run Queues

HCP Terraform/Terraform Enterprise manages runs per workspace. Runs targeting the same workspace enter a queue and execute under the service's orchestration. This acts as an orchestration layer alongside state locking.

When using remote execution:

- Use separate workspaces for each state/environment with an independent lifecycle.
- Configure VCS triggers, run triggers, and workspace permissions per policy.
- Check runs that are pending, planning, awaiting approval, or applying before taking corrective action.
- Do not run external pipelines with backend write credentials targeting the same state without coordination.
- Rely on workspace run queues and policies instead of creating multiple uncoordinated apply paths.

Workspace queues do not solve improper ownership if two workspaces manage the same remote resource. State boundaries and ownership must still be cleanly designed.

## 16. Plan, Approval, and Apply Should Not Hold Locks Too Long

Production pipelines typically include manual review. Never hold a state lock while humans review a plan, as the lock would block other operations for minutes or hours.

Sensible flow:

1. Plan job acquires state lock, refreshes, and produces a saved plan.
2. Plan job finishes and releases the lock.
3. Reviewers inspect summary/plan artifact and approve.
4. Apply job enters the state's concurrency queue.
5. Terraform apply acquires a new lock and checks whether the saved plan still matches state.
6. If state changed and invalidated the plan, create a new plan and require re-review per policy.

A saved plan is not a reservation holding the state in place. Another pipeline can complete an operation between plan and apply. Apply must therefore respect saved plan validity and never bypass stale plan errors.

## 17. Retries and Lock Contention Error Handling

When a pipeline encounters a lock contention error, never retry infinitely or auto-run `force-unlock`.

A sensible retry policy:

- Set `-lock-timeout` to fit typical operation durations.
- Cap retry counts at the CI level.
- Add backoff if the platform queue does not manage waiting itself.
- Log state identity, lock ID, and job URL.
- When retries exhaust, transition to an investigation state rather than dropping the lock.
- If a lock is stale, require owner verification before `force-unlock`.

Never retry an old saved plan after state changed. Generate a new plan in the exact backend/workspace and re-review.

## 18. Lock Timeout Differs from Pipeline Timeout

These timeouts address different problems:

| Timeout | Controls | Example |
| --- | --- | --- |
| `-lock-timeout` | How long Terraform waits for the backend to grant a state lock | `-lock-timeout=5m` |
| CI job timeout | Maximum time a CI job may execute | 30 minutes per runner policy |
| Approval timeout | Wait window for reviewers | Per release policy |
| Backend/API timeout | Request timeout to storage/providers | Per backend/provider |

Increasing CI job timeout does not help acquire a state lock. Increasing lock timeout likewise cannot resolve a hung provider call or slow approval. Identify the right timeout layer before tuning.

## 19. Logging and Auditing State Locks

With multiple pipelines running, you must know who holds a lock and which operations are waiting.

Record:

- Repository and commit SHA.
- Root module directory.
- Backend ID, state key, and workspace (no credentials).
- CI run ID, job URL, and executing identity.
- Operation: plan, apply, refresh-only, or state operation.
- Start/end timestamps and lock timeout.
- Lock ID/metadata if provided by the backend.
- Approver and apply outcome.

Never log access keys, tokens, or secret contents. Use backend and CI logs to trace lock owners when needed.

## 20. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Error acquiring the state lock` | Another operation holds the lock | Check job owner; wait or configure reasonable lock timeout. |
| Pipeline waits for lock then times out | Prior job ran long or lock is stale | Inspect CI runs and backend metadata; do not force-unlock without verification. |
| Two applies on same state run simultaneously in CI | Missing concurrency group or inaccurate key | Serialize by backend/state key/workspace. |
| Dev and prod queue behind each other | Group key too broad, using only repo name | Separate groups by state identity. |
| Two jobs don't lock-conflict yet edit same resource | Resource managed by two states | Establish a single owner and migrate ownership safely. |
| `force-unlock` triggers state conflict | Old process still running when lock deleted | Halt operations; verify processes and recover via state recovery procedure. |
| Saved plan fails to apply | State changed since plan creation | Generate a new plan and re-review. |
| Locking inactive on backend | Backend lacks support or lock metadata permissions missing | Check backend docs, config, and IAM permissions. |
| `-lock=false` injected by wrapper | Script/alias/CI args accidentally disabled locking | Remove flag and inspect environment/wrappers. |
| Apply canceled mid-run | Runner timeout or cancel | Verify processes, locks, state, and remote objects before rerunning. |

## 21. CI/CD Concurrency Design Checklist

Before enabling a pipeline for a root module, verify:

- Backend supports state locking and locking is properly configured.
- Every job accessing the same state shares the same concurrency key.
- Key reflects backend, state path/key, and workspace.
- Production applies are not auto-canceled when a new commit arrives.
- `-lock-timeout` has an appropriate finite value.
- No wrappers or environment variables implicitly add `-lock=false`.
- Approvals do not hold backend locks while waiting.
- Saved plans are created and applied in the exact context.
- Stale plans are regenerated if state changes.
- Independent states can run concurrently when no shared dependencies exist.
- Each remote resource has only one state owner.
- `force-unlock` requires authorized operators and stale-lock verification.
- Logs provide sufficient traceability without containing secrets.

## 22. Hands-On Lab

The objective is to simulate two pipelines targeting the same state and design concurrency keys. No real cloud infrastructure is needed; you can use `terraform_data` and a local backend to observe structure, then describe how to deploy with a locking-capable remote backend.

Illustrative root module:

```hcl
variable "deployment_name" {
  type = string
}

resource "terraform_data" "deployment" {
  input = {
    name = var.deployment_name
  }
}

output "deployment_id" {
  value = terraform_data.deployment.id
}
```

Tasks:

1. Initialize an isolated lab state and run plan/apply once.
2. Describe two jobs A and B sharing that backend/state key/workspace.
3. Design a concurrency group key from backend ID, state key, and workspace.
4. Write pipeline pseudocode so B waits for A to finish before applying.
5. Add `-lock-timeout=5m` to plan/apply commands and explain what happens when the lock is not granted within that window.
6. Explain why `-lock=false` must not be used to bypass contention.
7. Create a second lab state with a different key and determine when parallel execution is allowed.
8. Document the stale-lock investigation process before running `terraform force-unlock`.
9. Explain what happens if state changes while reviewers await approval of a saved plan.
10. Run `terraform destroy` in the lab state to clean up test resources.

In your report, build a table per job listing backend, state key, workspace, concurrency group, operation, lock timeout, and parallel execution conditions.

## Self-Check

- Why can two Terraform processes sharing state cause a race condition?
- What does backend locking protect, and what does it not protect?
- Which components determine state identity?
- Why might `terraform plan` also require a state lock?
- How does `-lock-timeout` differ from CI job timeout?
- Why should `-lock=false` be avoided in production pipelines?
- When is `terraform force-unlock` permitted?
- Why does a state lock not prevent operators from editing resources in the cloud console?
- How do you allow dev/prod to run concurrently while serializing runs on the same state?
- Why must a saved plan be regenerated if state changes before apply?
- How do HCP Terraform run queues support orchestration, and what are their limitations?
