# Reconciling Resources Deleted or Changed Outside Terraform Before Re-applying

Terraform manages resources through HCL configuration, state, and provider APIs. In real-world operations, someone might delete a virtual machine in the cloud console, edit a security group via CLI, change tags with a script, or recover a service via an emergency procedure. When that happens, real infrastructure may no longer match the configuration and state stored by Terraform.

Before re-applying, the team must determine which resources were deleted, which resources were modified, whether those changes were approved, and what the final desired configuration should be. A plan might propose recreating deleted resources or reverting attributes that were edited directly. Applying blindly without understanding the cause can undo an emergency mitigation, create duplicate resources, or replace a live service.

This lesson guides you through reconciling HCL, Terraform state, and real infrastructure; reading plans to spot resources deleted or altered outside Terraform; distinguishing reverting from accepting drift; using refresh-only when state needs recording; and building a pre-apply review workflow.

## 1. Three information sources to reconcile

When investigating a change outside Terraform, distinguish three layers of information:

| Source | Content | Role |
| --- | --- | --- |
| HCL configuration | State desired by the team | Declarative source under review and version control |
| Terraform state | Binding between Terraform addresses and remote objects, plus recorded attributes | Basis for Terraform knowing which objects it manages |
| Real infrastructure | Current status read by the provider via API | Evidence of what actually exists on the cloud or target system |

These three layers can diverge. For example, HCL declares a security group allowing only HTTPS, state still records the old rule, yet an operator added an SSH rule directly in the cloud. Until the next refresh, Terraform state does not reflect that change.

Terraform is not a continuous observation system. State is a snapshot of management data at a point in time; providers must query APIs during refresh operations to detect changes the provider supports observing.

## 2. Resources deleted outside Terraform

Suppose HCL still declares an EC2 instance:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id
}
```

The instance was created and state stores a binding to its ID. Later, an operator deletes the instance directly on AWS. At this point:

- HCL still requires the instance.
- State may still record the previous address and ID.
- AWS APIs report that the instance no longer exists.

When running a normal plan, Terraform refreshes the resource through the provider. Once the provider confirms the instance was deleted, Terraform recognizes the remote object is gone. Because HCL still declares the resource, the plan can propose creating a new instance to satisfy the configuration.

This is usually the right behavior if deletion was accidental. However, if the instance was removed per an approved architectural decision, recreating it would run counter to operational goals. Therefore, do not apply solely based on seeing "create" in the summary line; determine whether the deletion was intentional.

## 3. Resources modified outside Terraform

A resource that still exists but had attributes modified externally also creates drift. For example, HCL declares:

```hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Application ingress"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

During incident response, an operator adds a rule allowing SSH from an admin IP address. The provider reads the new rule during refresh. A normal plan may propose removing that rule because HCL does not declare it.

If the SSH rule was a temporary exception and must be removed, a normal plan may be the right action. If the rule is approved to remain long term, the team needs to update HCL via a reviewed process before re-applying.

For attribute modifications, the outcome may be an in-place update or resource replacement. This depends on schema and provider behavior; you cannot infer impact severity merely from the fact that the change occurred outside Terraform.

## 4. Normal plans detect and propose fixes for drift

The command:

```bash
terraform plan
```

by default refreshes managed resources before comparing read status against HCL. Terraform then computes actions needed to bring infrastructure to the desired state.

A normal plan can show:

- A resource was deleted externally and needs to be recreated.
- An attribute changed and needs updating back to the HCL value.
- A resource requires replacement because the changed attribute cannot be updated in-place.
- A resource was removed from HCL yet still exists in the cloud and needs destroying.
- No changes needed because actual status already matches configuration.

A plan is only a proposal. It does not automatically write new state to the backend or modify remote resources. Only `apply` executes approved actions.

## 5. Reading action symbols in a plan

Common symbols in a plan:

| Symbol | General meaning |
| --- | --- |
| `+` | Create resource |
| `~` | Update resource in-place |
| `-` | Destroy resource |
| `-/+` | Destroy then recreate resource |
| `+/-` | Create replacement resource before destroying old resource, when lifecycle and provider permit |
| `<=` | Read data source |

When a resource is deleted outside Terraform while HCL still declares it, the plan typically proposes recreating the resource. When an attribute changes, the plan may show one or more attribute lines with `~`, or mark replacement if the provider requires it.

Do not look only at summary symbols. Read the changed attributes, replacement reasons, and full resource address. For resources using `count` or `for_each`, verify the exact instance key to avoid mistaking resources.

## 6. Confirming the right workspace, backend, and resource address

Before investigating, verify Terraform is targeting the exact root module, workspace, and backend. The same configuration can manage separate states for development, staging, and production.

Common inspection commands:

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.application
```

`terraform workspace show` shows the active workspace. `terraform state list` lists addresses currently managed in state. `terraform state show` displays state attributes of a specific address.

If the project uses backends separated by account, region, key, or workspace, confirm the backend configuration and active cloud identity. Do not infer the environment solely from directory or branch names.

A common mistake is running `plan` in the wrong workspace. Terraform may then propose recreating a whole batch of resources because the target environment's state was not loaded.

## 7. Cross-checking evidence of changes outside Terraform

A plan shows what difference Terraform sees, but usually does not tell you who made the change or why. Cross-check operational evidence sources:

- Cloud audit logs, such as CloudTrail or Activity Log.
- Tickets, incident records, or change requests.
- Command history of controlled automation tools.
- Logs of another deployment system with permissions to modify resources.
- Discussions with the service owner or on-call responder.
- Resource metadata and tags if your organization uses them to record change owners.

Record the change timestamp, executing principal, affected object, before/after attributes, and rationale. If the origin remains unidentified, treat it as an unexplained change and continue investigating before applying.

## 8. Deciding whether to revert or accept changes

Every drift needs a clear decision:

| Scenario | Typically appropriate decision | Next action |
| --- | --- | --- |
| Out-of-process, unapproved change | Revert | Keep approved HCL, review normal plan |
| Approved emergency change to maintain | Accept change | Update HCL, review fresh plan |
| Resource deleted accidentally | Restore | Keep resource block, review recreation plan |
| Resource deleted per new design | Accept removal | Update HCL, verify state and plan |
| Unclear origin or impact | Hold off applying | Gather more evidence and coordinate with owner |

Do not treat current cloud status as desired state merely because it exists. Nor should you automatically revert every change outside Terraform when it might be an approved emergency measure.

## 9. If a resource was accidentally deleted and needs recreating

When deletion was unintended and HCL still describes the needed resource, a normal plan is usually the right way to see how Terraform will recreate the object.

Workflow:

1. Confirm the right resource and environment.
2. Check audit logs and verify deletion was not an approved change.
3. Inspect HCL to confirm the resource block still represents desired configuration.
4. Run a normal plan.
5. Review attributes of the resource to be created, dependencies, and data needing recovery.
6. Assess names, addresses, DNS, volumes, snapshots, backups, and links to other systems.
7. Apply after obtaining appropriate approval.
8. Check the new resource, state, and dependent services.

Recreating a resource does not necessarily restore old data. For instance, recreating an empty database or volume can leave data inaccessible. Before applying, establish the restore procedure from backups/snapshots and check whether the old resource can be recovered.

## 10. If a resource was deleted intentionally

If the team decided to remove the resource, express that decision in HCL. For example, delete the resource block or update `count`/`for_each` conditions so that instance is no longer declared.

Two common planning approaches:

- Update HCL so the resource is no longer declared, then run a normal plan to inspect the outcome.
- If the resource's disappearance needs to be recorded in state first, create a refresh-only plan, review, and apply; then update HCL and run a normal plan.

Once the provider confirms the resource was deleted, a refresh-only plan can propose removing the corresponding binding from state. After a refresh-only apply, HCL may still contain the resource block. Without updating HCL, the next normal plan may propose recreating the resource.

Therefore, refresh-only is no substitute for updating configuration. Decisions to remove resources must be reflected in HCL and reviewed as architectural changes.

## 11. If an attribute was modified and needs reverting

If the out-of-band change is unapproved, keep reviewed HCL as the desired source. Run:

```bash
terraform plan -out=restore.tfplan
terraform show restore.tfplan
```

Carefully read the attributes Terraform proposes fixing. If the provider marks the resource for replacement, determine:

- Which attribute forces replacement.
- Whether the old resource will face outage or data loss.
- Whether `create_before_destroy` can be used safely.
- Whether naming or quota limits allow creating the replacement first.
- Whether dependent resources will have addresses or references changed.

Apply only once the team understands the actions and has plans for downtime, backups, or traffic shifting if needed. Reverting drift can have a much bigger impact than an in-place update.

## 12. If an attribute was modified and needs keeping

When an out-of-band change is approved and needs to be retained, update HCL to describe the new desired state. Do not edit state directly to mask differences between configuration and reality.

For example, an emergency change increased instance type from `t3.small` to `t3.medium` and was approved:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.medium"
  subnet_id     = var.subnet_id
}
```

Workflow:

1. Open a pull request updating HCL along with the rationale for change.
2. Record change/incident references if required by your organization.
3. Run `plan` once the new configuration is in place.
4. Confirm Terraform does not propose reverting the approved change.
5. Check that other attributes remain accurate.
6. Review and merge per process.
7. Apply the appropriate plan and verify state post-deployment.

If you need to preview how state would reflect the change before updating HCL, you can use refresh-only. However, after writing state, HCL must still be updated so future plans do not attempt to push the resource back to the old value.

## 13. Using refresh-only to record actual state

The commands:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

create a plan that only updates state and outputs to match what the provider reads. It does not propose updating, creating, or destroying remote resources.

Refresh-only is useful when:

- The team confirmed an out-of-band change is intentional.
- You want to inspect which attributes will be recorded in state.
- A resource was deleted and you want to see which binding will be removed from state.
- You want to separate state synchronization decisions from infrastructure modification decisions.

Running `plan` alone does not write state. After review, apply the saved plan:

```bash
terraform apply refresh.tfplan
```

A refresh-only apply updates state and outputs per plan. It does not modify HCL. Afterward, update HCL if the team decides to keep actual state as desired state.

## 14. Do not use refresh-only to mask undecided drift

Applying refresh-only does not make drift disappear from configuration. If HCL still requires the old value, the next normal plan may propose reverting.

Example:

- HCL requires `instance_type = "t3.small"`.
- Real infrastructure was changed to `t3.medium`.
- A refresh-only apply writes `t3.medium` to state.
- HCL still requires `t3.small`.

The next normal plan may propose switching the instance back to `t3.small`. If deciding to keep `t3.medium`, update HCL before considering synchronization complete.

Do not use refresh-only just to make state look like the cloud without deciding on the configuration source. State and HCL must be managed as two parts of the same change workflow.

## 15. Resource already deleted while HCL also changed

An easily mishandled scenario is when a resource was deleted in the cloud at the same time a pull request removes the resource block from HCL.

If the removal was approved, a normal plan can refresh and recognize the resource no longer exists, and then no recreation is needed because HCL no longer requires the resource either. If the resource actually still exists, the plan will propose destroying it to match the new configuration.

Distinguish the two cases:

| Actual status | HCL after change | Typical outcome |
| --- | --- | --- |
| Resource no longer exists | Resource block removed | No recreation needed; refresh updates state |
| Resource still exists | Resource block removed | Plan proposes destroying the resource |

Do not manually remove bindings from state just to avoid seeing a destroy action. If the resource still exists and the team wants to stop managing it without deleting the object, design an ownership handoff workflow or use a `removed` block with `destroy = false` (supported since Terraform 1.7.0) so Terraform stops managing it while keeping the remote resource.

## 16. If a resource was created outside Terraform

Someone may create a resource directly in the cloud while HCL also declares that resource, yet state does not manage the object yet. When running `plan`, Terraform may propose creating another new object. If the name or identifier already exists, `apply` may fail or cause duplication.

Before applying:

1. Confirm whether the existing object is indeed the resource HCL intends to manage.
2. Check ID, account, region, network, and identifying attributes.
3. If it is the same object, use an appropriate import workflow to bring it into state.
4. Review the plan after import to see what Terraform will update to match HCL.
5. If it is not the same object, decide how to handle names/identifiers before creating a new one.

Terraform supports `import` blocks in configuration starting in version 1.5.0. In other workflows, `terraform import` can write the binding into state. Importing only brings the object into state; it does not automatically align HCL with all actual attributes.

## 17. Reading plan artifacts and checking meaningful changes

In critical environments, save plans for review:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Reviewers should check:

- Are the resource address and workspace correct?
- Which resources were detected as missing?
- Which resources have drifted attributes?
- Are actions create, update, replace, or destroy?
- Which values are computed or unknown before apply?
- Do changes match the change request?
- Are there any actions outside ticket scope?
- Is there risk of data loss or service disruption?

Plan files can contain sensitive data from configuration and state. Store artifacts with restricted access, appropriate retention limits, and avoid exposing full contents in public logs.

## 18. Saved plans can become stale

A plan created at time T1 reflects configuration, state, and provider info Terraform read at that moment. If someone keeps modifying resources outside Terraform after the plan was created, the plan may no longer reflect current status.

When applying a saved plan, Terraform uses the generated plan and checks validity of related state; it should not be treated as a fresh, comprehensive refresh of every out-of-band change since T1.

If new changes are discovered after planning:

1. Stop applying the old plan.
2. Verify the new changes and resource owner.
3. Refresh/re-plan from the current status.
4. Re-review all actions.
5. Apply only the newly approved artifact.

The longer the gap between plan and apply, the higher the risk of environmental change. For infrastructure with frequent out-of-band changes, shorten review windows and coordinate closely across teams.

## 19. State locking does not prevent changes from the cloud console

Backends supporting state locking help prevent multiple Terraform processes from writing to the same state concurrently. However, state locks do not lock cloud APIs and do not prevent users from changing resources via the console or another tool.

Therefore:

- Check whether another Terraform pipeline is running.
- Coordinate with incident responders before applying.
- Do not use `-lock=false` merely to bypass lock conflicts.
- Do not use `force-unlock` without verifying the lock-holding process has ended.
- If resources continue changing, generate a new plan after confirming status has stabilized.

If multiple workspaces or backends exist, identify each state separately. Do not use a plan result from one workspace to draw conclusions about another.

## 20. Protecting state before adjustment operations

Before making high-impact state adjustments, follow your backend's backup procedure. With compatible backends, you can read the current state using:

```bash
terraform state pull
```

Note that state can contain passwords, tokens, internal endpoints, and other sensitive values. Store backups only in access-controlled, encrypted locations per organizational policy.

Do not manually edit state JSON to fix routine drift. Use plan/apply, refresh-only, import, or Terraform-supported state migration procedures. If state is corrupted, perform recovery following backend instructions with a verified backup.

## 21. Options that should not be used to ignore drift

Some options alter how Terraform plans without resolving the root cause of drift:

| Option/mechanism | Effect | Why not use it to dodge review |
| --- | --- | --- |
| `-refresh=false` | Skips refresh in normal plan | May plan using stale state and miss real changes |
| `-target` | Restricts operations to part of dependency graph | May skip related changes and create false confidence that drift is resolved |
| `-lock=false` | Skips state lock | Increases risk of overwriting state when other processes run |
| `terraform state rm` | Removes binding from state without deleting remote resource | Resource still exists and may be recreated or lose ownership |
| `ignore_changes` | Ignores specified attribute changes during planning | Can conceal drift if ownership is unclear |

These mechanisms have specific valid use cases. Use them only when you understand their impact and have a clear technical justification; never use them simply to make plans look cleaner.

## 22. Notes on prevent_destroy and replacement

`lifecycle.prevent_destroy` can block a Terraform plan intending to destroy a resource while it remains managed in configuration. It is a safeguard for certain Terraform-planned destroy operations.

It does not prevent users from deleting resources directly in the cloud. If a resource was deleted outside Terraform, `prevent_destroy` cannot recover that object and does not make recreating it a safe operation.

When a plan proposes replacement:

- Read which attribute forces replacement.
- Check backups and recoverability.
- Evaluate whether `create_before_destroy` is feasible given names, quotas, and dependencies.
- Identify downtime and impact on consumers.
- Check whether dependent resources will also change.

Do not treat `prevent_destroy` as a substitute for backups, change approvals, or plan inspection.

## 23. Pre-apply reconciliation workflow

A workflow applicable to both deleted and modified resources:

1. **Identify scope:** right repository, root module, backend, workspace, account, and region.
2. **Inspect state:** use `terraform state list` and `terraform state show` to identify managed addresses/IDs.
3. **Gather evidence:** audit logs, incidents, change requests, and discussions with owners.
4. **Refresh and plan:** run a normal plan to detect drift and see what Terraform wants to do.
5. **Classify:** deleted resource, altered attribute, externally created resource, or provider difference.
6. **Decide:** revert, keep change, restore resource, or remove resource.
7. **Update desired source:** edit HCL via pull request if changing the standard state.
8. **Review plan:** confirm actions and data/service impacts.
9. **Approve and apply:** use the exact reviewed plan within an appropriate timeframe.
10. **Post-apply verification:** check state, actual resources, outputs, and dependent services.
11. **Record results:** update tickets/incidents and close exceptions.

If the goal is merely recording actual state before updating HCL, insert a refresh-only plan/review/apply step before updating the desired source. Afterward, a normal plan is still needed to verify configuration and infrastructure have converged.

## 24. Example decision flow

```mermaid
flowchart TD
  A[Deleted or modified resource detected] --> B[Confirm workspace, state and audit logs]
  B --> C[Run normal plan to read drift]
  C --> D{Is the out-of-band change approved?}
  D -->|No| E[Keep approved HCL]
  E --> F[Review recovery or revert plan]
  F --> G[Apply once approved]
  D -->|Yes| H[Decide to keep or remove resource]
  H --> I[Update HCL via pull request]
  I --> J[Run fresh plan and review]
  J --> K[Apply exact approved plan]
  G --> L[Verify state and service]
  K --> L
```

If recording drift in state needs to be separated, teams can generate a refresh-only plan before updating HCL. The diagram focuses on deciding final state ownership; every state and infrastructure change still requires separate review.

## 25. Pre-apply checklist

- [ ] Correct root module, backend, workspace, cloud account, and region.
- [ ] Identified relevant resources and Terraform addresses.
- [ ] Verified whether actual resources still exist or were deleted.
- [ ] Cross-checked changes against audit logs, tickets, or incidents.
- [ ] Identified owners and decided whether to keep or revert.
- [ ] Read the entire plan, including updates, creates, destroys, and replacements.
- [ ] Assessed backups, data, downtime, and dependencies.
- [ ] Updated HCL if desired state changed.
- [ ] Did not use `-refresh=false` or `-target` to obscure related changes.
- [ ] No conflicting Terraform processes on the same state.
- [ ] Plan artifact still matches current state and environment.
- [ ] Applied the exact reviewed and approved plan.
- [ ] Checked state and services after apply.
- [ ] Recorded results in the change/incident record.

## 26. Self-check questions

1. How do HCL, state, and real infrastructure differ in role?
2. When a resource is deleted outside Terraform while HCL still declares it, what does a normal plan usually propose?
3. Why should you not apply immediately upon seeing Terraform propose recreating a resource?
4. When an attribute is changed outside Terraform, in which cases might a plan propose an update versus a replacement?
5. How do you determine whether a change outside Terraform was approved?
6. When should refresh-only be used to record state?
7. Why does applying refresh-only not update HCL?
8. If a resource was deleted and the team also wants to remove it from configuration, what needs changing?
9. Why does state locking not prevent changes from the cloud console?
10. What can cause a saved plan to become invalid before apply time?
11. When a resource is created outside Terraform, why must importing be considered before applying?
12. Which risks must be evaluated when a plan proposes replacement?

When you can answer these questions, you can recognize resources deleted or modified outside Terraform, verify causes, choose between reverting and accepting drift, and re-apply using a controlled workflow.
