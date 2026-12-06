# Distinguishing Normal Plan from Refresh-Only Plan

Terraform manages infrastructure by comparing HCL configuration against information stored in state and the actual state read by the provider from the target system. When someone modifies a resource directly in the cloud console, provider CLI, or another tool, the actual state can diverge from the configuration and state. This discrepancy is commonly called drift.

When drift is detected, the team must decide what they want Terraform to do. Sometimes infrastructure needs to be brought back to the approved HCL configuration. Other times, the out-of-band change is intentional and the team wants to record the new state before updating the configuration. These two goals correspond to two different planning modes.

A normal plan refreshes resources and then computes the actions needed to bring infrastructure to the desired configuration. A refresh-only plan only plans updates to Terraform state and outputs according to the actual state read by the provider; it does not propose changing remote resources. Understanding the difference helps teams choose the right operation, avoiding accidental reversion of an emergency change or accepting drift into state without updating HCL.

## 1. Three states to distinguish

When investigating drift, separate three sources of truth:

| Component | Role | Question to answer |
| --- | --- | --- |
| HCL configuration | Describes the desired state | Which attributes does the team want the resource to have? |
| Terraform state | Stores bindings and recorded attributes | Which address is Terraform mapping to which object, and what values were recorded? |
| Real infrastructure | Current state on the cloud or target system | What configuration does the resource have right now? |

When Terraform creates or manages a resource, state stores the configuration address, provider ID, and attributes returned by the provider. If a user modifies the resource outside Terraform, real infrastructure changes first; state may still hold the old value until Terraform refreshes and writes the new state.

For example, HCL declares the environment tag as `production`, and state records `production`, but an operator changes the tag directly in the cloud to `prod`. At this point:

- HCL describes `production`.
- State may still record `production`.
- Real infrastructure has `prod`.

Terraform needs to refresh to read the actual value before determining the appropriate plan against HCL.

## 2. What is drift and where does it come from?

Drift is the difference between the desired configuration and the actual state of resources managed by Terraform. Drift can be caused by:

- Operators modifying attributes directly in the cloud console.
- Another script or automated system updating resources.
- Another team using a separate tool to adjust the same infrastructure.
- The cloud provider changing default values or service-managed attributes.
- Resources being deleted, replaced, or modified outside Terraform.
- Incident recovery procedures creating temporary configurations.

Not every observed discrepancy is an error. It could be an approved emergency exception, a change that needs to be incorporated into HCL, or an out-of-process operation that should be reverted. Before applying any plan, the team must identify the origin and intent of the change.

## 3. Normal plan refreshes by default

The command:

```bash
terraform plan
```

normally refreshes managed resources before comparing the configuration with the state updated during planning. Terraform calls the provider to read remote state, then calculates the actions needed to bring infrastructure to the state described by HCL.

Therefore, a normal plan can detect drift and simultaneously propose how to fix it. For example:

- If the actual tag differs from HCL, the plan may propose updating the tag.
- If a modified attribute requires replacing the resource, the plan may propose destroy/create.
- If the resource was deleted externally, the plan may propose recreating it because HCL still declares that resource.
- If the actual value already matches HCL, the plan may need no resource changes.

Refreshing during a plan does not mean the `plan` command writes a new state to the backend. `plan` only generates a plan and displays the read information; state changes are saved when the plan is successfully applied.

## 4. Example of a normal plan handling drift

Suppose HCL declares:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = "production"
    ManagedBy   = "terraform"
  }
}
```

An operator changes the tag directly on AWS:

```text
Environment = "prod"
ManagedBy   = "terraform"
```

When running:

```bash
terraform plan
```

Terraform refreshes the bucket, observes that the actual tag is `prod`, and compares it with HCL requiring `production`. A normal plan can propose updating the tag back to the value in the configuration.

If the team confirms the out-of-band change was unauthorized and wants to restore the standard configuration, this is the desired behavior. After reviewing the plan, the team can apply so Terraform corrects the remote infrastructure.

## 5. What does a refresh-only plan do?

Refresh-only is a planning mode supported since Terraform 0.15.4. It uses the provider to refresh managed resources, then only proposes updating state and outputs to reflect the actual state read.

Command:

```bash
terraform plan -refresh-only
```

In this mode:

- Terraform re-reads current attributes of resources whose refresh is supported by the provider.
- The plan shows how state would change to reflect the new values.
- Outputs may change if they depend on refreshed attributes.
- Terraform does not propose updating, creating, or destroying remote resources in a refresh-only plan.
- Running `plan` alone does not write state changes to the backend.

Refresh-only is useful when the team wants to inspect drift that occurred and consider accepting the current state into Terraform state. This is an observation and review step before recording a new state.

## 6. Refresh-only example with the same tag change

Continuing the bucket example:

- HCL still requires the tag `Environment = production`.
- Real infrastructure currently has the tag `Environment = prod`.
- State has not yet recorded the `prod` value.

Running:

```bash
terraform plan -refresh-only
```

Terraform reads the actual tag and shows that state would be updated to record `prod`. This plan does not modify the tag on AWS back to `production`.

If the team applies refresh-only, state will reflect the `prod` value. However, HCL still requires `production`. The next normal plan will compare the two values and may propose updating the tag on AWS back to `production`.

This is a key point: refresh-only synchronizes state with what exists, but does not automatically turn that change into the long-term desired configuration.

## 7. Comparing the two modes

| Criterion | Normal plan | Refresh-only plan |
| --- | --- | --- |
| Refreshes resources from provider | Yes, by default | Yes |
| Planning goal | Bring infrastructure to HCL configuration | Align state/outputs with observed actual state |
| Proposes remote resource changes | May include create/update/replace/destroy | No |
| Can detect drift | Yes | Yes |
| Can update state on apply | Yes | Yes |
| Does plan alone write state? | No | No |
| Useful when | Fixing drift to match desired configuration | Reviewing and recording drift into state |

The two modes are not mutually exclusive. In an investigation workflow, a team can generate a refresh-only plan to understand actual changes, decide to update HCL, and then generate a normal plan to verify the final state.

## 8. Creating a refresh-only plan for review

To save the plan to a file and review before applying:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

The first command creates a plan artifact in refresh-only mode. The second command displays the contents of the saved plan so reviewers can inspect proposed state/output changes.

When reviewing, check:

- Which resources had actual attributes changed?
- Which attributes will be updated in state?
- Are any resources no longer present on the target system?
- Which outputs will change based on refreshed data?
- Do changes match incident/change records or evidence from the target system?
- Are there signs of unexpected or unattributed changes?

Plan artifacts can contain sensitive values from state or providers. Store, transmit, and delete files according to your organization's artifact protection policy.

## 9. Applying refresh-only to write state

After reviewing and approving state changes, you can apply the saved plan:

```bash
terraform apply refresh.tfplan
```

Because the plan file already encapsulates refresh-only mode, there is no need to pass the refresh-only flag again when applying that file. Terraform updates state and outputs according to the approved plan; it does not modify remote resources in this mode.

If you want to run directly without saving a plan artifact:

```bash
terraform apply -refresh-only
```

The direct command creates a refresh-only plan and prompts for confirmation before writing state, unless auto-approve is set. For critical environments, separate the plan, review, and apply steps to preserve decision evidence.

Do not use `-auto-approve` as a way to skip drift review. Updating state can affect subsequent plans, especially when HCL has not yet been adjusted.

## 10. Refresh-only does not edit HCL

A common misconception is thinking that applying refresh-only will also update `.tf` files. Terraform does not edit source configuration on its own. It only updates state and outputs based on data read by the provider.

After applying refresh-only:

- State may have recorded the new value from infrastructure.
- HCL still retains the previous desired value.
- The next normal plan may still propose infrastructure changes so HCL and reality match.

If the team decides to keep the out-of-band change, HCL must be updated via pull request, reviewed, and checked with `plan`. If the team wants to revert the change, keep HCL as the standard configuration and use a normal plan to see how Terraform will fix the resource.

Do not update HCL just to clear drift from a plan unless there has been a decision that the change is an approved desired state.

## 11. When should a normal plan be used?

Choose a normal plan when the goal is to inspect the actions required to reach the desired HCL state.

Common scenarios:

- Someone changed configuration outside Terraform and the team wants to revert it.
- HCL was updated via pull request and the team wants to deploy the new state.
- A resource was accidentally deleted and needs to be recreated.
- The team needs to know whether drift causes an in-place update or a resource replacement.
- The team wants to check the overall set of proposed changes before applying.

A normal plan fits the decision "what state should infrastructure return to according to approved configuration?" It does not mean every proposed change is safe; create, update, replace, and destroy actions must still be reviewed.

## 12. When should refresh-only be used?

Choose refresh-only when the goal is to observe or accept actual state into state, typically after the team has determined that the external change is intentional or needs to be recorded before deciding on HCL updates.

Examples:

- An emergency change was approved by the incident commander and needs to be recorded in state.
- The team is investigating drift and wants to see how state would change before deciding to keep or revert.
- An attribute was adjusted directly in the cloud and the team confirmed the current state is correct.
- A resource was deleted externally and the team needs to reflect its absence in state before updating the configuration.
- An output depends on a changed remote attribute and needs to be refreshed.

Refresh-only is a state-modifying operation when applied, so it still requires review. It is not a harmless check if the team applies the result without understanding its impact on the next plan.

## 13. Resources deleted outside Terraform

Suppose HCL still declares a database, but an operator deleted the database directly in the cloud.

A normal plan refreshes and recognizes that the resource no longer exists. Because HCL still describes the database, Terraform may propose recreating the resource.

A refresh-only plan may propose removing the corresponding binding from state because the provider confirms the resource is gone. After applying refresh-only:

- State no longer records the resource as a managed object.
- HCL still contains the resource block.
- The next normal plan may propose recreating the database.

If the deletion was unintended, the team can review the recovery plan. If the deletion was intentional, update HCL or make an appropriate management decision before running a normal plan. For stateful resources containing data, evaluate backups and recovery capability before allowing recreation or replacement.

## 14. Outputs and data sources during refresh

Refresh does not only concern resource attributes. Outputs depending on resources can change when the provider reads new values. Data sources are also re-read during planning according to dependencies and configuration behavior.

Example:

```hcl
output "database_endpoint" {
  description = "Database endpoint"
  value       = aws_db_instance.main.address
}
```

If the actual endpoint changes due to an out-of-band operation or service address change, a refresh-only plan can show the output changing according to the new state. It does not edit the resource configuration or change the endpoint in the cloud.

When outputs are consumed by downstream systems, determine who consumes the output and whether updating state affects other deployment workflows. Outputs can be sensitive; follow state and plan protection policies.

## 15. Distinguishing refresh-only from -refresh=false

These two options have different meanings:

| Option | Behavior |
| --- | --- |
| `-refresh-only` | Still refreshes via the provider and only plans state/output updates |
| `-refresh=false` | Skips the refresh step in a normal plan, using existing state data to plan |

Example:

```bash
terraform plan -refresh=false
```

This command is not a way to accept drift. Because Terraform does not read fresh state from the provider, the plan may rely on stale data and miss out-of-band changes. It can be useful in certain special situations to reduce refresh time, but it is unsuitable for investigating drift or as a routine deployment workflow.

Do not confuse `-refresh=false` with `refresh-only`. One option skips refresh; the other refreshes while limiting the plan to state/outputs.

## 16. Note on the legacy terraform refresh command

Older Terraform versions had the command:

```bash
terraform refresh
```

This command has been deprecated. It could update state directly to match actual state without producing an explicit plan review step like the modern workflow.

Use instead:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

The two-step workflow allows the team to preview state changes, confirm the origin of drift, and approve before recording. Avoid using the legacy command in new documentation or pipelines.

## 17. Limitations of drift detection

Terraform can only refresh attributes and objects that the provider is able to read via APIs. Therefore:

- Some attributes may not be completely re-read by the provider.
- Cloud APIs may return stale data or experience eventual consistency right after recent operations.
- Missing IAM permissions can cause refresh to fail or fail to read resources.
- Different provider versions may read or normalize attributes differently.
- Some internal service changes are not represented as Terraform attributes.
- Data sources and computed attributes may change over time without being user-edited configuration.

A plan without drift does not prove every aspect of infrastructure matches HCL completely. It only shows that Terraform detected no changes needing action across the information the provider returned during that refresh.

When refresh results look unusual, check credentials, provider version, API permissions, audit logs, and service status before applying.

## 18. Impact of lifecycle ignore_changes

A resource may use `lifecycle.ignore_changes` so Terraform ignores changes to certain attributes when planning resource updates. Example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

This setting can be appropriate for attributes managed by another system under a clear agreement. However, it is not a general drift synchronization mechanism and does not replace decisions about configuration ownership.

Before using `ignore_changes`, determine:

- Which system owns the ignored attribute?
- Why is that attribute not managed by HCL?
- Is there a security or operational risk if the value changes?
- Who is responsible for checking and restoring the value?

Do not add `ignore_changes` just to make drift warnings vanish from a plan. Maintain clear ownership contracts between Terraform and external tools.

## 19. Safe drift investigation and synchronization workflow

A practical workflow may include:

1. Identify the root module, workspace, and backend managing the resource.
2. Identify the incident/change record or source of the change outside Terraform.
3. Check for other running Terraform processes and coordinate with the team owning state.
4. Run a normal plan to observe drift and actions Terraform wants to take.
5. If recording state needs to be separated from fixing infrastructure, generate a refresh-only plan.
6. Review all resources, attributes, outputs, and disappeared resources.
7. Decide whether to keep the change, revert, or replace with another solution.
8. If keeping, update HCL via pull request; if reverting, keep the standard configuration.
9. Apply refresh-only when the team approves updating state, or apply the normal plan when the team approves modifying infrastructure.
10. Run a normal plan after HCL/state have been synchronized to confirm the final state.
11. Document the result and close the exception or incident.

In critical environments, create a state backup according to backend procedures before writing state. Do not download state or plans containing sensitive data to unprotected storage.

## 20. Example decision flow

```mermaid
flowchart TD
  A[Out-of-band change detected] --> B[Run plan to observe drift]
  B --> C{Is the change approved to keep?}
  C -->|No| D[Keep approved HCL]
  D --> E[Review normal plan]
  E --> F[Apply to fix infrastructure]
  C -->|Yes| G[Create refresh-only plan]
  G --> H[Review state and output changes]
  H --> I[Apply refresh-only]
  I --> J[Update HCL via pull request]
  J --> K[Run normal plan]
  K --> L[Review and deploy remaining changes]
  F --> M[Verify state and service]
  L --> M
```

The diagram illustrates two common handling paths. In practice, teams may need to update HCL before or after writing state depending on urgency and change control policies. The crucial point is to review both state changes and infrastructure changes.

## 21. Using plan files in CI/CD

In a pipeline, clearly separate the planning step and the apply step. For example, creating a normal plan:

```bash
terraform plan -out=normal.tfplan
terraform show normal.tfplan
```

Or creating a refresh-only plan in a drift investigation job:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

After review and approval, the apply job uses the exact plan artifact created:

```bash
terraform apply refresh.tfplan
```

Do not regenerate a plan at a different commit or state and apply it without re-reviewing. A plan file is bound to the configuration, state snapshot, and dependencies at creation time; if state changed or the environment experienced new changes, generate a new plan.

Plan files can contain sensitive data. CI must protect artifacts with appropriate access permissions, retention limits, and transfer mechanisms. Do not log full state or plan contents to public logs.

## 22. State locking and team coordination

Refresh-only apply is still a state-writing operation. When the backend supports state locking, Terraform uses a lock to prevent multiple Terraform processes from writing to the same state concurrently.

However, a state lock does not stop users from modifying resources directly in the cloud console. Therefore:

- Coordinate with anyone handling an incident before refreshing/applying.
- Avoid running multiple concurrent applies against the same state.
- Do not use `-lock=false` just to bypass lock conflicts.
- Do not use `force-unlock` without verifying the lock-holding process has terminated.
- If infrastructure keeps changing during investigation, generate a new plan after confirming the state has stabilized.

When using multiple workspaces, each workspace usually has its own state. Run drift procedures against the right workspace and confirm the environment is not mixed up.

## 23. Common misconceptions

**"Normal plan does not refresh."** False. A normal plan refreshes resources by default before computing changes.

**"Refresh-only will fix resources in the cloud."** False. It only plans updates to state and outputs based on data read by the provider.

**"Applying refresh-only updates HCL files."** False. HCL is source code; the team must update it through reviewed changes.

**"Running plan already writes the new state."** False. Plan only creates a plan; state is updated when apply succeeds.

**"Once refresh-only accepts drift, normal plan will have no changes."** Not necessarily. If HCL still requires a different value, a normal plan may propose reverting.

**"Refresh-only and -refresh=false are the same."** False. Refresh-only reads from the provider; `-refresh=false` skips refresh.

**"No drift in plan means infrastructure definitely matches completely."** False. Results depend on provider read capabilities and managed attributes.

**"ignore_changes can handle all drift."** False. Use it only when attribute ownership is defined and ignoring is intentional.

**"The old terraform refresh command is a good choice for new pipelines."** False. Use plan/apply in refresh-only mode for a clear review step.

## 24. Checklist before applying refresh-only

- [ ] Confirmed the right root module, workspace, and backend.
- [ ] Identified the origin of the out-of-band change.
- [ ] Confirmed the owner of the resources and state.
- [ ] Checked that no conflicting apply processes are running.
- [ ] Generated a refresh-only plan and read all state/output changes.
- [ ] Verified modified or deleted resources.
- [ ] Determined whether the change is approved to keep or needs to be reverted.
- [ ] Assessed impact on HCL and the subsequent normal plan.
- [ ] Backed up state per policy when needed.
- [ ] Plan artifact is protected as sensitive data.
- [ ] Applied the exact reviewed plan.
- [ ] Ran a normal plan after synchronization and confirmed remaining actions.

## 25. Self-check questions

1. What does a normal plan refresh before computing a plan?
2. How does a refresh-only plan differ from a normal plan in goal and types of proposed actions?
3. Why does running `plan` not automatically write new state to the backend?
4. When should `refresh-only` be applied to record drift?
5. Why does applying `refresh-only` not update HCL files?
6. If a resource is deleted directly in the cloud, how might the two plan modes propose different outcomes?
7. How does `-refresh=false` differ from `-refresh-only`?
8. Why is it necessary to run a normal plan after accepting drift into state?
9. What does a state lock protect, and what does it not protect?
10. What provider limitations can prevent Terraform from detecting every actual change?

When you can answer these questions, you can choose the right plan mode to investigate drift, distinguish recording actual state from modifying infrastructure, review state impacts, and bring configuration back into a controlled management workflow.
