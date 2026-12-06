# Managing Run Lifecycle, Approvals, Cancellation, and Concurrency

## Objectives

In HCP Terraform and Terraform Enterprise, an infrastructure change is organized as a run. A run takes a configuration version, pulls the workspace's state and inputs, creates a plan, executes validation steps, waits for approval if required, and then applies. Managing runs properly lets teams know which changes are pending, who is authorized to apply, when to cancel, and how to prevent multiple pipelines from mutating the same state simultaneously.

A run is not merely a `terraform apply` command running on a personal machine. It is a workflow with state transitions, access control, queuing, policies, approvals, and an audit trail. When multiple people or pipelines submit changes, HCP Terraform coordinates runs per workspace and state; however, queuing does not automatically resolve every conflict between separate workspaces acting on the same cloud resource.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `HCP Terraform and Enterprise` chapter, this lesson focuses on the run lifecycle, approval mechanisms, safe run cancellation, and handling concurrency scenarios.

After completing this lesson, you can:

- Describe the main stages of an HCP Terraform run from creation to completion.
- Distinguish speculative plans from apply-capable runs.
- Explain the roles of policy checks, cost estimation, manual confirmation, and auto-apply.
- Choose when to discard, cancel, or force-cancel based on run status.
- Understand run queues and workspace-scoped orchestration.
- Handle concurrent run submissions from multiple PRs, pipelines, or operators.
- Identify stale plans, state locks, stuck runs, and cross-workspace conflicts.
- Design CI/CD concurrency controls combined with HCP Terraform's queue.
- Use permissions, approvals, and audit trails to control production changes.

## What is a run?

A run is a single Terraform execution of the planning or applying workflow within a workspace. A run is associated with details such as:

- The workspace and state used by the run.
- The configuration version or source commit.
- Terraform CLI version and provider dependencies.
- Input variables, variable sets, and workspace settings.
- The generated plan and resource actions.
- Policy check, cost estimation, or run task results if configured.
- The user or token that initiated the run, the approver, and the apply timestamp.

A workspace usually represents a state boundary and management environment. Runs in that workspace read/write the corresponding state and are coordinated by HCP Terraform inside that workspace's queue. Different workspaces have separate queues; therefore, two runs in two different workspaces can still affect the same cloud resource if ownership is not clearly designed.

## Ways to create a run

HCP Terraform supports multiple ways to initiate a run:

| Creation method | Description | Common use case |
|---|---|---|
| VCS-driven workflow | Commit/branch/PR changes in a connected repository create runs per workspace settings | Infrastructure review workflow via pull requests and merges |
| CLI-driven workflow | Terraform CLI connects to the HCP Terraform remote backend to initiate plan/apply from a machine or pipeline | Developers and CI/CD wanting Terraform commands with remote execution |
| API/UI | Users or integrated systems create runs via the UI/API | Operational orchestration, automation, or controlled manual runs |
| Run trigger | One workspace triggers a dependent workspace according to configured relationships | Deployment chains across states with dependencies |

Regardless of how it is created, a run must still adhere to workspace permissions, policies, queues, and approval rules. Do not let a pipeline create runs and bypass the approval workflow simply because it uses the API or CLI.

## Main lifecycle of a run

Exact status names may differ across the UI, API, and versions of HCP Terraform/Terraform Enterprise. Operationally, the lifecycle can be divided into these stages:

```mermaid
flowchart TD
    A[Run created] --> B[Queued]
    B --> C[Prepare and plan]
    C --> D[Cost estimation and policy checks]
    D --> E{Plan accepted?}
    E -->|No| F[Errored or policy failed]
    E -->|Yes, approval needed| G[Awaiting confirmation]
    E -->|Yes, auto-apply| H[Applying]
    G -->|Confirm| H
    G -->|Discard or cancel| I[Ended without apply]
    H --> J{Apply succeeded?}
    J -->|Yes| K[Applied]
    J -->|No| L[Errored]
```

### 1. Creation and queuing

When a change arrives from VCS, CLI, API, or UI, HCP Terraform creates a run and places it in the workspace queue. The run may have to wait for an earlier run to finish, be canceled, or be processed according to workspace policy.

At this stage, verify the workspace, commit, actor, trigger, and run type. If the run was created from a PR, check whether it is a speculative plan or an apply-capable run. Do not confuse a queued run with a run that has already started modifying infrastructure.

### 2. Preparation and planning

HCP Terraform fetches the configuration, Terraform version, provider dependencies, variables, and required state. Terraform refreshes resources against providers and generates a plan describing proposed actions.

A plan may include create, update, delete, replace, or no changes. Carefully inspect resource addresses, actions, and sensitive attributes. A plan is a proposed set of changes; it neither proves the apply will succeed nor means real resources have been modified yet.

### 3. Cost estimation and policy checks

If the workspace/organization enables the corresponding features, the run can go through cost estimation, Sentinel policy checks, policy-as-code, or run tasks. These checks detect cost overruns, security standard violations, or unmet integration prerequisites.

Policies can be configured in advisory or mandatory mode. Advisory usually lets the run continue while recording warnings; mandatory can prevent the run from being confirmed/applied until violations are resolved or an exception is approved under policy.

Do not assume every policy failure can be overridden. Who can override and how it works depend on enforcement level, organization permissions, and policy configuration. Every production exception requires justification and an audit trail.

### 4. Awaiting approval or auto-apply

After the plan and check steps finish, a run may:

- Wait for an authorized user to confirm the apply.
- Automatically proceed to apply if the workspace has auto-apply enabled and the run meets conditions.
- Finish without applying if it is a speculative plan or plan-only run.
- Stop in an errored/policy-failure state requiring remediation.

Manual confirmation creates a control point before infrastructure changes. Reviewers should inspect the plan, policy results, cost estimate, source commit, and environment. Auto-apply fits low-risk environments or pipelines with sufficiently strong upstream gates; avoid enabling it broadly for production when manual approval is required.

### 5. Apply and completion

Once confirmed, Terraform executes the actions in the plan and updates state. Apply can take time, make many API calls, and fail partway through if a provider/API returns an error.

On success, the run finishes in the applied state and a new state version is saved. On failure, read the logs and inspect current state before retrying; never assume every resource rolled back. Terraform apply is not an atomic transaction across an entire cloud.

## Speculative plans and apply-capable runs

A speculative plan is commonly used to inspect the impact of a PR without applying. It lets reviewers see resource actions before merging. A speculative plan is not an approved plan for production deployment.

| Criterion | Speculative plan | Apply-capable run |
|---|---|---|
| Purpose | Review change impact | Execute infrastructure changes |
| Typical trigger | Pull request or plan-only request | Merged commit or run initiated with apply capability |
| Apply | Does not apply | Can apply after confirmation or auto-apply |
| Data | Plan reflects configuration/state at run time | Plan is used for the run's apply phase |
| Approval value | Supports review; does not replace apply approval | Can pass through policy and approval gates |

After a PR is merged, the pipeline typically creates a new run on the merged commit. Do not treat a pre-merge speculative plan as sufficient proof to apply post-merge, because configuration, state, variables, or dependencies may have changed.

## Manual confirmation and auto-apply

### Manual confirmation

Manual confirmation requires an authorized user to review the plan and confirm the apply. This is appropriate for high-risk changes, such as:

- Deleting or replacing databases, network gateways, or stateful storage.
- Changing IAM, security groups, public access, or encryption.
- Changing production capacity or availability-zone architecture.
- Modifying state ownership, backends, or workspace boundaries.
- Changes with large cost estimates or policy exceptions.

Approvers should verify:

1. Does the run target the right workspace and environment?
2. Is the commit/branch the reviewed version?
3. Does the plan include any resource destroys/replaces?
4. Are there changes to permissions, networking, secrets, or data?
5. Have policy/cost checks passed or received an approved exception?
6. Is the run still fresh, or has state changed since planning?
7. Are an appropriate change window, backup, and rollback/restore plan in place?

Approval does not replace reading the plan. A Confirm button should never be clicked simply because a pipeline turned green.

### Auto-apply

Auto-apply lets a run apply after workspace and policy conditions are met without requiring a user to click confirm per run. This speeds up delivery but requires guardrails:

- Enable only on workspaces aligned with the risk level.
- Enforce branch protection and required reviews before merge.
- Enforce mandatory policies for critical security conditions.
- Use concurrency controls to prevent multiple simultaneous change sources.
- Maintain run notifications, auditing, and the ability to halt workflows.
- Never grant broad apply rights to unreviewed PRs.

Auto-apply does not bypass policy checks or other controls. It only alters the confirmation step of a run according to workspace settings.

## Discard, cancel, and force-cancel

These operations are not the same. Choose the action based on the run's state and whether Terraform has started applying.

| Action | Purpose | When appropriate |
|---|---|---|
| Discard | Drop a generated plan that you do not want to apply | Plan is awaiting confirmation and is stale or no longer approved |
| Cancel | Request stopping a queued or running run at a cancelable stage | Run was started by mistake, is no longer needed, or next steps must be halted |
| Force-cancel | Forcibly terminate a run when normal cancellation fails to resolve a stuck state | Special operational cases after assessing impact and coordinating with owner |

Exact action names and availability vary by version or run type. Always inspect current status and official guidance before force-canceling.

### When to discard?

Use discard when a plan is ready but no longer appropriate to apply—for example, a newer PR superseded an older one, a reviewer caught out-of-scope changes, or a deployment window closed.

Discard does not revert real resources because the plan was never applied. It closes that run/plan so the team can create a new run when ready. Once a plan has applied, discard cannot undo changes.

### When to cancel?

Cancel fits when a run has not started applying or is at a stage where it can stop safely—for example, an accidentally triggered run or duplicate pipeline run. When a run is actively applying, canceling may halt the process without rolling back operations already performed.

Before canceling an actively applying run:

- Identify which resources have already been created/updated/deleted.
- Read the logs to see which operation is in progress.
- Coordinate with the owner if the run affects production.
- After the run stops, inspect state and remote reality.
- Create a new plan to determine the remaining state.

Do not cancel merely because a run is taking a long time without knowing what the provider/API is doing. A cloud operation may have already succeeded even before the runner receives the response.

### Force-cancel and its risks

Force-cancel is a special operational measure when a run is unresponsive or normal cancellation does not finish. Forcibly killing the process can leave the team unsure which API calls succeeded and how far state was updated.

After a force-cancel:

1. Do not immediately start another apply on the same state.
2. Inspect run status, state version, and locks.
3. Reconcile real resources via APIs/cloud console or reliable inventory.
4. Determine which resources completed and which remain incomplete.
5. Run a new plan so Terraform refreshes and evaluates differences.
6. Re-enable deployments only after state and remote reality are understood.

Do not manually clear locks or edit state just to "unlock quickly." If a lock remains, investigate the owner/run ID and use documented recovery procedures.

## Run queue and state locking

HCP Terraform coordinates runs per workspace. Runs needing the same state must not apply concurrently. The queue serializes workflows and prevents two runs from reading stale state and overwriting each other's results.

State locking and the run queue are related but not identical:

- The run queue orders runs within a workspace.
- State locking protects state read/write operations from competing processes at the backend layer.
- Cloud API/resource locks (where the platform offers them) protect specific resources, not state locking.
- CI concurrency groups reduce duplicate runs sent to HCP Terraform, but do not replace HCP Terraform's own queue.

A workspace can have one active run and other queued runs waiting. Speculative plans behave differently from apply-capable runs; do not assume every run type occupies the queue or locks identically. Use run statuses and HCP Terraform documentation to see what is blocking the queue.

## Multiple users or pipelines submitting runs

Suppose two pull requests both modify the network module and two pipelines submit runs to workspace `network-prod` nearly simultaneously.

1. Run A starts planning against state version N.
2. Run B is placed in the workspace queue.
3. Run A is confirmed and applied, updating state to version N+1.
4. Run B is processed through the queue and must re-evaluate current configuration/state.
5. Reviewers must inspect Run B's latest plan before applying.

Never apply an old saved plan after state has changed. A plan depends on the state snapshot and inputs at creation time; if state changed, Terraform may refuse to apply because the plan is no longer valid. Create a new run and review the new diff.

### New PR commits superseding older ones

When a new commit is pushed to a PR, an older speculative plan may no longer reflect the current commit. Use cancellation/discarding or workflow rules to reduce redundant runs; always bind plans to commit SHAs. Do not use a plan from an older commit to represent a newer commit.

### Pipeline retries creating duplicate runs

A job retrying after a timeout may not know whether the previous request already created a run. Resending the API request without checking can create duplicate runs. Automation should record run IDs, check request status before retrying, and use idempotency mechanisms if supported by the API/workflow.

### One person confirms while another pipeline updates

Approvals must be tied to the exact reviewed run and plan. If another run modifies state or source, do not apply an old approval to a new plan. Systems should require re-review when the run/plan changes.

## Concurrency across multiple workspaces

Per-workspace queues do not stop two different workspaces from managing the same cloud resource. For example:

- Workspace `network-prod` creates a VPC.
- Workspace `application-prod` also declares or modifies the same VPC.
- Two independent runs can both execute because they use different states.

This is an ownership and state architecture problem, not merely a queue problem. Each resource should have one clear state owner. Other workspaces should consume outputs/references via remote state or a service catalog rather than re-declaring resources owned elsewhere.

For multiple dependent states, orchestrate in sequence:

1. Apply foundation states first, such as networking or shared services.
2. Verify published outputs/contracts.
3. Trigger runs for consumer states.
4. When a foundation state changes, re-evaluate consumers per dependency policy.

Run triggers can assist workspace chaining, yet they do not replace ownership controls, output versioning, or handling circular dependencies.

## Combining HCP Terraform queues with CI concurrency

CI/CD can emit multiple events for the same workspace: multiple commits, rapid pushes, manual dispatches, or retries. Use concurrency groups keyed by state identity to cut duplicate runs.

GitHub Actions example:

```yaml
name: Terraform production

on:
  push:
    branches: [main]

concurrency:
  group: terraform-network-production
  cancel-in-progress: false

jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>
      - name: Create HCP Terraform run
        run: ./scripts/create-hcp-run.sh
```

`<PINNED_FULL_COMMIT_SHA>` and the script are illustrative placeholders. Real workflows must use pinned actions and reviewed scripts/APIs. For apply jobs, avoid setting `cancel-in-progress: true` carelessly: a new commit could cancel an active apply job and leave a state requiring investigation. Choose queue/cancel policies based on job type and environment risk.

Concurrency groups must reflect state identity—such as organization/project/workspace or backend key. If two different workflows use different group names for the same workspace, CI concurrency will not serialize them; HCP Terraform's queue remains the final coordination layer.

### When is parallel execution safe?

Parallel runs are safe when runs touch independent states and share no resource ownership. For instance, `dev` and `staging` with separate states, separate resources, and adequate quotas can run in parallel. However, if two workspaces modify the same DNS zone, IAM policy, or shared network resource, establish a single owner or shared orchestration workflow.

Do not optimize speed by increasing concurrency before understanding state/resource boundaries. A fast pipeline that overwrites or destroys resources creates far higher operational cost.

## Stuck runs, timeouts, or failures

A run can stall due to provider APIs, resource creation, policy services, run tasks, or unresponsive runners. Before retrying/canceling:

1. Check the current status and active step.
2. Read the latest logs and see which provider/resource address is executing.
3. Check cloud APIs to see whether the operation completed or is still pending.
4. Check whether the run queue is blocked by another run.
5. Check whether a policy check or run task is waiting or failed.
6. Coordinate with the owner to decide whether to continue, discard, cancel, or force-cancel.

If a run errors during apply, never assume state and remote resources rolled back. Terraform may have created some resources and written partial state. When safe to proceed, create a new run to refresh and evaluate current state.

### Controlled retries

Retries are appropriate for transient, identifiable errors such as API rate limits or network interruptions. Before retrying:

- Verify the previous run has finished rather than remaining active.
- Do not submit duplicate applies against the same state.
- Check state lock and queue status.
- Determine whether a fresh plan is needed.
- Apply exponential backoff for transient service errors when automation calls the API.
- Retain run IDs and logs for auditing.

Do not repeatedly retry policy failures, invalid configurations, or permission-denied errors. Those require fixing the root cause or obtaining an approved exception.

## Permissions and roles in the run lifecycle

Separate permissions for creating, viewing, confirming, discarding/canceling, and applying according to organizational responsibilities. Exact role/permission names depend on HCP Terraform/Terraform Enterprise edition and organization policy, though the principles are:

| Role | Responsibilities |
|---|---|
| Developer | Open PRs, view speculative plans, and edit configurations |
| Reviewer | Review source, plans, and change impact |
| Workspace operator | Manage workspace settings, variables, and run queue |
| Approver | Confirm applies or approve policy exceptions |
| Platform administrator | Manage organization, projects, workspaces, policies, and permissions |
| Automation identity | Create runs within granted scope; does not implicitly hold policy override rights |

Production should require qualified reviewers/approvers and avoid letting the same identity both author and self-approve changes where policy requires separation of duties. Automation tokens should hold least privilege and follow rotation/expiry rules.

## Audit trail and traceability

For every critical run, you should be able to answer:

- Who or which system created the run?
- Which commit, branch, PR, or API request did the run come from?
- Which workspace/state was affected?
- Which Terraform CLI/provider versions were used?
- Which resource actions were in the plan?
- What were the policy/cost/run task results?
- Who confirmed, discarded, or canceled?
- When did the run finish and which state version was created?
- If it failed or was force-canceled, who handled it and how was remote reality verified?

Do not post raw state, secrets, or plan JSON into public audit comments. Store run metadata, commit SHAs, resource addresses, and sanitized results; keep plan artifacts in an access-protected location.

## Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Run stays pending for a long time | Another run holds the workspace queue or workspace concurrency limit reached | Identify the active run, inspect the queue, and cancel redundant runs only after evaluation |
| Old plan cannot be applied | State/configuration changed or plan is no longer valid | Create a new run/plan and re-review changes |
| Speculative plan mistaken for production plan | Failure to distinguish PR plans from apply-capable runs | Verify run type, source commit, and workspace workflow |
| Run awaits confirmation with no approver | No approver assigned, reviewer lacks permission, or change window not open | Verify approver/permissions and expiry; discard if plan becomes stale |
| Auto-apply changes infrastructure unexpectedly | Workspace enabled auto-apply without restricted triggers | Review auto-apply setting, branch protection, and trigger conditions |
| Apply run canceled but resources still exist | Some API calls completed before stopping | Inspect state and remote reality; run a fresh plan before proceeding |
| State unclear after force-cancel | Run terminated forcibly mid-operation | Halt other applies, inspect locks/state versions/real resources, and perform controlled recovery |
| Two workspaces alter the same resource | Overlapping resource ownership across states | Pick one owner, move state/ownership, and use output contracts for consumers |
| CI creates multiple identical runs | Duplicate retries/events or missing concurrency group | Record run ID, check status before retrying, and key concurrency by state identity |
| Workflow cancels an apply job on new commit | `cancel-in-progress: true` applied to infrastructure-mutating jobs | Separate concurrency policies for plan and apply; never blindly cancel applies |
| Policy failure overridden without justification | Overly broad override permissions or missing audit | Restrict permissions, require justification and approval, review policy enforcement |

## Production run operations checklist

- [ ] Run is bound to the correct workspace and state owner.
- [ ] Source commit/branch has been reviewed and protected.
- [ ] Speculative plans are distinguished from apply-capable runs.
- [ ] Plan reviewed for resource actions, destroys/replaces, and sensitive data.
- [ ] Cost estimation and policy checks have been addressed.
- [ ] Manual confirmation/auto-apply matches risk level.
- [ ] Approver has proper permissions and accountability.
- [ ] Run queue and concurrency policy prevent concurrent applies on the same state.
- [ ] No other workspace shares ownership of resources being changed.
- [ ] Saved plan remains valid against current state/configuration.
- [ ] Cancel/discard used appropriately for state; force-cancel has a runbook.
- [ ] After failure/cancellation, state and remote reality are checked before retrying.
- [ ] CI retries have run ID tracking, backoff, and idempotency strategy.
- [ ] Approvals, policy exceptions, and apply outcomes have an audit trail.
- [ ] State, plans, and logs are protected as sensitive data.

## Self-assessment

1. What are the main stages of an HCP Terraform run?
2. How does a speculative plan differ from an apply-capable run in purpose and lifecycle?
3. Which environments suit manual confirmation vs. auto-apply?
4. When should a plan awaiting confirmation be discarded?
5. Why does canceling an actively applying run not guarantee resource rollback?
6. What situations can a force-cancel leave behind that require investigation?
7. How do the run queue and state locking differ in protection scope?
8. Why can two different workspaces still modify the same resource?
9. What identifier should a CI concurrency group be keyed on?
10. When a pipeline retries after a timeout, what must be checked to avoid creating duplicate runs?

You complete this lesson when you can trace a run from creation through apply, select the right discard/cancel action, handle failed or stuck runs, and design concurrency controls around workspace/state ownership rather than solely CI job counts.

In HCP Terraform and Terraform Enterprise, the run lifecycle is a workflow governed by states, permissions, and auditing. Review plans before confirming, restrict auto-apply by risk, cancel/force-cancel only after understanding operation status, and ensure every resource has one state owner. Combine workspace queues with CI concurrency, approvals, and run IDs so deployments remain traceable even when multiple people or pipelines operate concurrently.

## References

- [HCP Terraform: Runs](https://developer.hashicorp.com/terraform/cloud-docs/run)
- [HCP Terraform: Run states](https://developer.hashicorp.com/terraform/cloud-docs/run/states)
- [HCP Terraform: Run queue](https://developer.hashicorp.com/terraform/cloud-docs/run/queue)
- [HCP Terraform: Workspace settings](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings)
