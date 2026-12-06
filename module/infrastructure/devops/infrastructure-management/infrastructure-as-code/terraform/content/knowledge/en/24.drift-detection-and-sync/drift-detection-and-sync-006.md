# Updating Configuration to Record Valid Changes Without Masking Discrepancies

## Drift occurs when reality differs from configuration or state

Terraform manages infrastructure through three related but distinct layers of information:

- **HCL configuration** describes the desired state declared by the team.
- **State** stores bindings between resource addresses and real objects, along with attributes Terraform knew during the last run.
- **Real infrastructure** is the current status in the cloud or target system, which may have been altered by Terraform, operators, or other tools.

Drift is the difference between actual state and the state Terraform expects or has recorded. Drift can occur when an operator edits a resource in the cloud console, another pipeline modifies an attribute, an automated policy updates a tag, or a resource is deleted outside Terraform.

Not every change outside Terraform is an error. A change may have been approved and need to become the new desired state. When that happens, update HCL and synchronize state through a reviewed process. Conversely, if the change is unapproved, investigate and bring infrastructure back to the managed state. Mechanically updating state can stop Terraform from detecting discrepancies; updating HCL without understanding the source of change can legitimize an unsafe modification.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, handling drift must start by identifying the source of truth and attribute ownership. The goal is to record valid changes in configuration while preserving the ability to detect unauthorized or unexplained discrepancies.

## Distinguishing HCL updates, state refresh, and infrastructure reconciliation

Three actions are frequently confused:

| Action | What changes? | Modifies real infrastructure? | Purpose |
|---|---|---|---|
| Update HCL | Changes desired state in source code | No, until a plan with resource changes is applied | Records a newly approved decision |
| Refresh state | Reads status from provider and updates information Terraform stores in state | No | Synchronizes state with the current status of real objects |
| Normal plan/apply | Compares HCL against refreshed actual state and executes needed changes | Potentially, upon apply | Brings infrastructure to the desired HCL state |

A normal `terraform plan` refreshes resource information from the provider before computing changes, unless refresh is explicitly disabled. Thus, `plan` is a primary way to detect drift. `terraform plan -refresh-only` focuses on differences to record in state without proposing changes to platform resources. After review, `terraform apply -refresh-only` or applying a saved refresh-only plan updates state, but does not edit HCL.

Refresh-only is not a way to make an unauthorized change valid. If HCL still describes the old value, a subsequent normal plan may propose reverting the resource back to the old value. To keep an approved change, update HCL to describe the new desired state and verify with a normal plan.

## Determining the source of truth before synchronizing

Before accepting a change made outside Terraform, determine who has authority to decide the desired state.

For example, an EC2 instance uses `t3.small`. During an approved incident response, operations changes the instance type in the AWS console to `t3.medium` to handle load. Terraform still declares `t3.small`.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-api"
    Environment = "production"
  }
}
```

Before updating code, verify:

- Does the change have a valid ticket, approval, or operational decision?
- Who performed it and why?
- Which attributes actually changed on the remote object?
- Does the change impact cost, performance, security, compatibility, or SLAs?
- Is that attribute managed by Terraform or delegated to another system?
- Were related changes made to dependent resources or other systems?

If upgrading the instance type was approved and should be maintained, HCL must be updated to reflect `t3.medium`. If the change was unapproved, do not update HCL just to make the plan clean; investigate, restore the desired value per process, or obtain a formal decision.

## Workflow for detecting drift with a normal plan

A normal plan checks the desired configuration against current infrastructure. Example:

```bash
terraform workspace show
terraform plan -detailed-exitcode
```

`-detailed-exitcode` helps pipelines distinguish outcomes:

| Exit code | Meaning |
|---|---|
| `0` | Plan succeeded with no proposed changes |
| `1` | Error during planning |
| `2` | Plan succeeded with proposed changes |

Exit code `2` alone does not state whether changes come from drift or new HCL. Read the plan per resource address and attribute. A plan can simultaneously contain configuration-driven changes and out-of-band discrepancies.

When reviewing, classify each change:

1. **HCL-driven change:** an author recently modified inputs, modules, resources, or lifecycles.
2. **External drift:** remote status differs from state/HCL due to an external actor.
3. **Provider/API change:** provider normalizes values, API returns fresh data, or schema changes.
4. **Missing resource:** remote object was deleted or is no longer accessible.
5. **Wrong scope:** wrong backend, workspace, account, region, or credentials selected.

Do not apply solely because `plan` succeeds. A valid plan can still contain unintended replacements, destroys, or security changes.

## Using refresh-only to inspect what changed externally

Refresh-only mode lets you inspect state updates Terraform can record from the provider without proposing edits to real resources. Create a separate plan:

```bash
terraform plan -refresh-only -out=drift-refresh.tfplan
```

Read the plan:

```bash
terraform show drift-refresh.tfplan
```

A refresh-only plan can show attributes modified outside Terraform, deleted resources, or outputs needing updates. It separates the question "what is the provider currently observing?" from "how will Terraform modify infrastructure to match HCL?"

If the result is appropriate and the state update is approved, apply the exact saved plan:

```bash
terraform apply drift-refresh.tfplan
```

Or in an interactive workflow with direct review:

```bash
terraform apply -refresh-only
```

A refresh-only apply updates state to reflect remote status. It does not alter HCL configuration and does not perform create/update/destroy operations on infrastructure. If HCL has not yet been updated to reflect the accepted change, the next normal plan may propose reverting that change.

The legacy `terraform refresh` command should not be the default choice in modern workflows. Use `terraform plan -refresh-only` to review first, then apply the approved refresh-only plan to update state.

## Recording valid changes in HCL

Suppose changing the instance type to `t3.medium` was approved and will be maintained. Update the configuration:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.medium"
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-api"
    Environment = "production"
  }
}
```

This change records the new decision in source control. After updating HCL, you can generate a refresh-only plan to verify how state will update to match remote, then apply the reviewed saved plan. Next, run a normal plan:

```bash
terraform plan -detailed-exitcode
```

If the remote instance is actually using `t3.medium`, the new configuration describes that status accurately and no infrastructure changes remain. If the plan still proposes changes, identify which attribute or dependency does not match; do not edit `ignore_changes` just to make the diff disappear.

In some cases, you can update HCL first and then run a normal plan. The normal plan refreshes current status and compares it against the new configuration. However, if the goal is to isolate state updates from any resource actions, refresh-only plan/apply gives reviewers clearer visibility into the scope of state synchronization.

## Workflow for handling a change outside Terraform

A safe workflow for an approved change:

1. **Detect:** run a normal plan or refresh-only plan to identify drifted resources and attributes.
2. **Verify:** inspect remote objects, logs, tickets, and the actor; confirm account, region, backend, and workspace.
3. **Classify:** decide whether to keep the change, revert it, or transfer attribute ownership to another system.
4. **Approve:** record the decision, scope, and impact before updating the source of truth.
5. **Update HCL:** edit only the approved attributes, preserve others, and review the diff in Git.
6. **Backup:** back up current state in a protected location before major state synchronization operations.
7. **Refresh-only review:** run `terraform plan -refresh-only`, read each state change, and verify no unexplained discrepancies exist.
8. **Sync state:** apply the approved saved refresh-only plan.
9. **Normal plan:** run a normal plan to confirm HCL and remote objects align with no unexpected infrastructure changes.
10. **Close change:** store the plan, approval, actor, and verification results per audit procedures.

If the decision is to revert the external change, do not update HCL to accept it. Keep the desired configuration and generate a normal plan; review the actions Terraform proposes to bring the resource back to the right state. Apply only after confirming the actions are safe and approved.

## When a remote resource was deleted externally

If a resource exists in state but the provider can no longer find the real object, refresh can record that the resource is gone. The subsequent normal plan usually proposes recreating the resource because HCL still requires it to exist.

Example:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-production-logs"
}
```

If the bucket was deleted outside Terraform, verify whether the deletion was approved and whether data can be recovered. If the bucket must exist, a normal plan can propose creating a new one; however, creating a new bucket does not restore lost data and may not allow reusing the same name if another account claimed it. If the deletion was a valid decision, update HCL and handle state through the proper procedure rather than letting Terraform repeatedly propose recreation.

Do not use refresh-only to conceal resource deletion. Refresh-only can update state so it no longer binds to the lost remote object, but if the resource block remains, a normal plan will propose recreating it. Only remove configuration or transfer ownership after clearly defining the desired lifecycle.

## When a new resource is created outside Terraform

If a new resource is created externally and Terraform has no binding in state, refresh does not automatically import it. Terraform only refreshes resource addresses already under management. If you want Terraform to take ownership of the new object, declare the resource block and use an `import` block or `terraform import` according to your resource import workflow.

If Terraform only needs to read information about a resource owned by another system, use a data source or an appropriate output publication channel. Do not import solely to let Terraform learn an ID; importing means bringing the object into that state's management lifecycle.

## Distinguishing valid drift, drift needing remediation, and externally managed attributes

Not every diff requires the same action. You can classify them as follows:

| Scenario | Decision | Appropriate action |
|---|---|---|
| Out-of-band change approved and to be maintained | Accept as new desired state | Update HCL, review refresh-only, sync state, and run normal plan |
| Out-of-band change not approved | Reject | Investigate, keep HCL, and review normal plan to revert |
| Resource deleted outside Terraform but still needed | Needs restoration | Check backups/data and review recreation plan or recovery procedure |
| New resource outside Terraform needing Terraform management | Transfer ownership | Import after confirming prior owner, backend, address, and ID |
| Attribute actively managed by another system | Divide responsibilities clearly | Consider `ignore_changes` on the exact attribute and document the external owner |
| Value changed due to provider/API normalization | Verify provider behavior | Read schema/release notes and evaluate plan; avoid treating every diff as manual action |

The essential point is that decisions must be documented. If an attribute is delegated to another system, Terraform configuration must express that boundary; otherwise, operations teams will repeatedly see diffs without knowing who is responsible.

## Using ignore_changes with narrow scope

`lifecycle.ignore_changes` instructs Terraform to ignore changes to specified attributes when planning updates. It is a tool to express intentional ownership for attributes managed by another system—not a drift off-switch.

For example, an external system is responsible for adding the `LastPatchedBy` tag after every machine patch. Terraform continues managing the remaining tags:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-api"
    Environment = "production"
  }

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

This pattern should only be used if organizational processes establish the patching system as owner of that tag. Verify syntax and attribute addressing support for the resource/provider version in use.

Do not use:

```hcl
lifecycle {
  ignore_changes = all
}
```

on a resource merely to eliminate confusing diffs. `ignore_changes = all` causes Terraform to ignore attribute changes during updates, eliminating detection of many critical discrepancies. If delegating an attribute to another system, ignore only that exact attribute, specify the owner, and maintain independent monitoring.

`ignore_changes` does not stop Terraform from creating or destroying resources in all situations, does not replace access control, and does not synchronize state. It only alters how Terraform handles listed attributes when planning updates.

## Why shouldn't refresh=false be used to handle drift?

The `-refresh=false` option skips refreshing remote objects before Terraform plans. That can speed up plans in certain special situations, but the plan may fail to reflect the latest drift.

```bash
terraform plan -refresh=false
```

Do not use this command as a way to keep plans clean or as a synchronization method. It does not update state with actual conditions; on the contrary, it can conceal changes outside Terraform and base apply decisions on stale data. When drift must be detected or recorded, use normal refresh or refresh-only mode.

If a pipeline uses `-refresh=false` for performance or API limit reasons, establish a separate drift-checking mechanism, document the data limitation, and do not use that plan as evidence that infrastructure matches configuration.

## Verifying the right backend, workspace, and provider identity

Plan results from the wrong environment can be mistaken for drift or the absence of drift. Before investigating, confirm the scope being read:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Check backend configuration and active provider identity. With multiple accounts or regions, verify the corresponding role, profile, subscription, project, and endpoint. Do not assume a `production` workspace automatically selects the AWS production account; workspaces only select state in the backend, while provider identity must be configured separately.

If the state list is unexpectedly empty or the plan proposes recreating every resource, stop and check the backend, key, workspace, and credentials. Never run `apply` to test connectivity.

## Protecting state and plans during drift investigation

State and saved plans can contain sensitive values. Before synchronizing:

- Use backend state locking to prevent concurrent state writes.
- Back up state if critical change procedures require it, such as `terraform state pull` into protected storage.
- Do not commit state, plan files, or `.terraform` directories to the repository.
- Restrict read permissions on plan artifacts and CI/CD logs.
- Do not print full state or sensitive outputs to public logs.
- Record resource address, drifted attribute, change source, decision, and approver.
- If using multiple workspaces, verify and back up each workspace's state separately.

Example creating a backup for the active workspace:

```bash
terraform state pull > state-before-drift-sync.json
```

This command only reads the currently selected state. If multiple workspaces exist, perform the corresponding backup procedure for each state. Do not overwrite current state with an old backup without identifying changes that occurred after the backup timestamp.

## Review workflow in CI/CD

A pipeline can separate drift detection, acceptance decisions, and deployment:

1. **Drift check:** run `plan` with normal refresh or `refresh-only` to collect changes.
2. **Classification:** separate external Terraform drift from changes caused by new HCL commits.
3. **Review:** attach resource address, attribute, actor, and impact to the change request.
4. **Code update:** if valid, update HCL and review the source diff.
5. **State sync:** generate a refresh-only plan and require approval before applying.
6. **Normal plan:** generate a fresh plan after state and HCL are synchronized.
7. **Approval/apply:** apply only the approved saved plan for the right backend/workspace.
8. **Post-check:** inspect state, remote objects, outputs, and subsequent plans.
9. **Audit:** store results, approver, drift acceptance rationale, and verification evidence.

Do not auto-apply every refresh-only plan just because they do not modify real resources. State is also critical management data; accepting an invalid state can strip future plans of the ability to detect changes. Enforce permissions and reviews commensurate with environment criticality.

## Common mistakes

**Running refresh-only and assuming HCL is updated.** Refresh-only only updates state. HCL must still be edited if an out-of-band change is accepted as the new desired state.

**Updating HCL to make the plan clean without verifying the change.** This can legitimize unauthorized actions or insecure configurations. Verify tickets, owners, and impacts before changing the source of truth.

**Applying a normal plan immediately before classifying drift.** A normal plan can propose reverts, replacements, or destroys. Review every action and apply only after approval.

**Using `-refresh=false` to avoid seeing diffs.** This option skips refresh and can hide drift. Do not use it as a synchronization or state verification method.

**Using `ignore_changes = all` to suppress warnings.** This masks numerous attributes no longer verified by Terraform. Only ignore attributes explicitly delegated to another management system.

**Assuming new external resources appear automatically in state.** Refresh only updates tracked resources. For Terraform to manage a new object, import it; if only reading is needed, use a data source.

**Syncing the wrong workspace or account.** Verify backend, workspace, provider identity, and region before planning/applying.

**Overwriting new state with an old backup.** An old backup may omit valid bindings or changes created afterward. Analyze history and follow a controlled recovery workflow.

## Checklist for accepting valid changes

| Item | Acceptance criteria |
|---|---|
| Scope | Correct backend, workspace, account, region, and provider identity |
| Change source | Identified actor, rationale, and evidence/approval |
| Ownership | Determined whether Terraform or another system manages the attribute |
| Decision | Clear whether to keep, revert, or transfer ownership |
| HCL | Updated if the change becomes the new desired state |
| State | Refresh-only plan reviewed; backup protected when needed |
| Plan | Post-sync normal plan shows no unexpected changes |
| ignore_changes | Applied only to specific attributes with owner and rationale |
| Security | No leaked state, credentials, or plan artifacts |
| Audit | Decision, approval, actor, and verification results recorded |

## Conclusion

Updating configuration to record valid changes must preserve the ability to detect drift. First verify the change source and owner; if deciding to keep the change, update HCL to describe the new desired state, use a reviewed refresh-only plan/apply to sync state, and then run a normal plan to confirm no unexpected discrepancies remain. If the change is unapproved, keep HCL and investigate or revert via an approved plan. Use `ignore_changes` only for attributes clearly delegated to another system; avoid `-refresh=false` and tactics that clean up plans by hiding data. When backend, workspace, state, HCL, and ownership responsibilities are verified, Terraform can record valid changes while continuing to detect discrepancies requiring action.
