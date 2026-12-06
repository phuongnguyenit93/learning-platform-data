# Distinguishing Unmanaging via state rm or removed Block From Resource Destruction

## 1. Unmanaging and Destroying Resources Are Two Different Actions

Terraform uses state to record which resource instances a configuration manages. When you want Terraform to stop managing a resource, you can remove the link between the resource address in state and the real object. This action is commonly called *forgetting* or unmanaging.

Unmanaging does not mean destroying the resource in the cloud. For example, if you remove an EC2 instance from state without asking the provider to delete it, the virtual machine continues to exist in AWS. Terraform simply no longer tracks that machine via the current state.

Conversely, destroying a resource is an operation where Terraform calls the provider to delete the actual object. When a resource is removed from configuration while still in state, the plan usually proposes destroying it to bring infrastructure in line with configuration.

Two common ways to stop managing while keeping the actual object are:

- `terraform state rm`: a CLI command that removes the resource address from state as soon as the command succeeds.
- `removed` block with `lifecycle { destroy = false }`: declaring cessation of management in HCL, then reviewing the plan and applying to remove the address from state without deleting the object.

Choosing the right method is critical. Confusing unmanaging with destroy can accidentally delete resources. Confusing destroy with unmanaging can leave resources running without control or monitoring by Terraform.

## 2. How Terraform Manages the Relationship Between Configuration, State, and Infrastructure

Think of the three components:

```mermaid
flowchart LR
  C[Terraform configuration] -->|resource address| S[Terraform state]
  S -->|binding| R[Remote object: cloud/API]
  C -->|plan compares desired state| P[Terraform plan]
  S --> P
  R -->|provider refresh/read| P
```

- **Configuration** describes the desired state, such as `aws_instance.app`.
- **State** stores the Terraform address and linking information to the actual object.
- **Remote object** is the resource managed by the provider on a cloud platform or external service.

As long as Terraform has both the resource declaration and the state binding, it can compare configuration, state, and data read from the provider. Once the binding is removed from state, Terraform no longer knows that the resource belongs under the old address's management.

If the resource block remains in configuration after removal from state, the plan may propose creating a new instance at that address. If the resource block is removed from configuration and the state binding is also removed, Terraform no longer proposes destroying that object because state no longer tracks it.

## 3. Comparing state rm, removed Block, and destroy

| Method | Modifies state | Deletes remote object | Plan to review beforehand? |
| --- | --- | --- | --- |
| `terraform state rm ADDRESS` | Removes binding immediately on command success | No | Can dry-run first; real command operates directly on state |
| `removed` with `destroy = false` | Removes binding when applying plan | No | Yes, via `terraform plan` |
| `removed` default or `destroy = true` | Removes binding after processing removal | Yes, Terraform asks provider to destroy | Yes, via `terraform plan` |
| Removing resource block from config while keeping binding in state | Binding not removed before plan | Usually yes, plan proposes destroy | Yes, though this is the resource destruction flow |

The deciding point of a `removed` block is the `lifecycle.destroy` attribute. If set to `false`, Terraform forgets the resource while keeping the actual object. If omitted or set to `true`, default behavior is destroying the resource when applying removal.

## 4. Using terraform state rm to Unmanage

`terraform state rm` deletes one or more addresses from the state Terraform is currently using. The command does not call the provider to delete the actual resource.

Syntax:

```bash
terraform state rm ADDRESS
```

Example for a single resource:

```bash
terraform state rm aws_instance.legacy
```

After the command completes, address `aws_instance.legacy` is no longer in state. The corresponding EC2 instance still exists in AWS, but Terraform no longer manages it through that address.

You can use `-dry-run` to preview addresses that would be removed without modifying state:

```bash
terraform state rm -dry-run aws_instance.legacy
```

Inspect the dry-run output and confirm the right resource address before running the real command.

## 5. Selecting the Exact Resource Instance Address

The address passed to `state rm` must match the address in state. For resources using `count` or `for_each`, specify the instance if you only want to unmanage part of it.

Resource using `count`:

```bash
terraform state rm 'aws_instance.worker[1]'
```

Resource using `for_each`:

```bash
terraform state rm 'aws_instance.app["web"]'
```

Resource inside a module:

```bash
terraform state rm 'module.network.aws_subnet.private["app"]'
```

An address may include module path, resource type, resource name, and instance key/index. Removing the entire resource address instead of a single instance can drop more bindings than intended. Before operating, run:

```bash
terraform state list
```

Cross-check the actual addresses in state and select only the exact scope to unmanage. Single quotes in shell examples preserve brackets and double quotes in `for_each` keys; escaping syntax may vary in PowerShell or other shells.

## 6. What Happens If the Resource Block Remains After state rm?

Suppose configuration still contains:

```hcl
resource "aws_instance" "legacy" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

After running:

```bash
terraform state rm aws_instance.legacy
```

state no longer holds a binding for `aws_instance.legacy`, yet configuration still requires that resource to exist. The next `terraform plan` may propose creating a new EC2 instance to satisfy the configuration.

This can lead to two situations:

- If the platform allows creating an additional object, Terraform may create a new machine while the old machine still exists.
- If the name, address, or attribute must be unique, creation may fail because the old object still occupies that identifier.

Therefore, when the goal is stopping management of a resource, remove or replace the resource block in configuration alongside removing the binding. Do not leave configuration continuing to ask Terraform to create an object the team decided to hand over to another management system.

## 7. Using removed Blocks to Unmanage Declaratively

The `removed` block lets you describe removing a resource from state in HCL. To keep the actual resource, set `destroy = false` in lifecycle:

```hcl
removed {
  from = aws_instance.legacy

  lifecycle {
    destroy = false
  }
}
```

In this change, the old resource block `aws_instance.legacy` is removed from configuration and replaced with the `removed` block. When running plan, Terraform shows that the resource will no longer be managed in state but will not be destroyed. When applying the plan, the binding is removed from state and the remote instance continues to exist.

`removed` blocks have been supported since Terraform 1.7.0. The root module must use a compatible CLI version. This is an approach that can be reviewed via pull request, CI plan, and approval before altering state.

Do not keep both the resource block and a `removed` block for the same address as if both manage one resource. Use the `removed` block in place of the old resource declaration in the migration change's configuration.

## 8. Default Behavior of a removed Block Is Destroy

If `lifecycle { destroy = false }` is not declared, a `removed` block allows Terraform to destroy the resource by default:

```hcl
removed {
  from = aws_instance.legacy
}
```

This is a removal request with destroy. Terraform will plan to destroy the object per provider behavior, then remove the binding from state when the operation is applied.

Compare:

```hcl
# Unmanage only, keep the actual object
removed {
  from = aws_instance.legacy

  lifecycle {
    destroy = false
  }
}
```

```hcl
# Destroy the actual object when applying removal
removed {
  from = aws_instance.legacy
}
```

Read the plan carefully to confirm behavior. Do not assume every `removed` block keeps resources; omitting `destroy = false` can result in destroying the object.

## 9. Safe Workflow for Using removed Blocks

A reviewable workflow:

1. Confirm the resource to unmanage and the reason for handoff.
2. Confirm who will take responsibility for managing the resource after Terraform forgets it.
3. Check the resource address in state with `terraform state list`.
4. Confirm Terraform CLI is version 1.7.0 or newer.
5. Delete the old resource block from configuration and add a `removed` block with `destroy = false`.
6. Run `terraform fmt` and `terraform validate`.
7. Run `terraform plan` and confirm the plan does not request destroying the object.
8. Review changes, approve per environment policy, and apply the approved plan.
9. Run `terraform state list` to confirm the address is no longer in state.
10. Verify the object still exists via cloud inventory/API and confirm the new owner has taken over.
11. Record the ticket, reason, approver, and post-migration evidence.

Example configuration:

```hcl
removed {
  from = aws_s3_bucket.legacy_logs

  lifecycle {
    destroy = false
  }
}
```

After apply, the bucket still exists. The team must ensure another process takes responsibility for that bucket's policy, encryption, lifecycle, backup, access, and cost.

## 10. Safe Workflow for Using terraform state rm

`terraform state rm` alters state immediately when run, without going through the plan/apply cycle of a `removed` block. Therefore, tighter operational controls are needed:

1. Pause or coordinate other pipelines and Terraform operations against the same state.
2. Confirm the right root module directory, backend, and workspace.
3. Run `terraform state list` to obtain the exact address.
4. Create a state backup per security procedures.
5. Run `terraform state rm -dry-run ADDRESS` to check scope.
6. Prepare configuration changes so the resource block no longer requests managing that object.
7. Execute `terraform state rm ADDRESS` within the coordinated change window.
8. Complete configuration changes and do not run plan in the intermediate state where the resource block remains while the state binding is gone.
9. Run plan after both state and configuration are consistent.
10. Verify the remote object still exists and the new owner has taken over.

For remote state, Terraform normally uses backend locking for state commands if supported by the backend. Do not use `-lock=false` to bypass conflicts. If unable to verify the right state or prevent concurrent operations, stop and re-coordinate.

## 11. Backing Up and Protecting State Before Unmanaging

State operations can alter how Terraform identifies resources. Before using `state rm` or executing a migration, have an appropriate backup and know how to restore it.

You can retrieve a copy of state for inspection:

```bash
terraform state pull > state-before-removal.json
```

State files can contain secrets, connection details, and sensitive infrastructure information. Store them in an encrypted repository/vault, restrict read access, and follow retention policies. Do not commit them to repositories or attach them to public tickets.

For backends with versioning, record the corresponding object version or snapshot per platform procedures. Backups must belong to the right backend/workspace and must be verified readable. Do not directly edit state JSON as a substitute for Terraform commands.

## 12. Handing Over Management Authority to Another System

Removing a resource from state only stops the current Terraform configuration from managing it. It does not automatically register the resource in the new tool.

If handing over to another Terraform root module, coordinate to avoid two states managing the same remote object. A workflow may include:

- Identify source state and destination state.
- Choose a handoff window and prevent pipelines on both sides from operating concurrently.
- Remove the binding from the source state per the chosen procedure.
- Import the resource into the destination state using an appropriate `import` block or `terraform import`.
- Check the plan in the destination state to ensure configuration matches the existing object.
- Confirm the source state no longer manages the resource and the destination state has assumed management.

If the goal is changing the address within the same state, consider a `moved` block or `terraform state mv` instead of unmanaging and re-importing. Moving an address within the same state generally preserves binding continuity and avoids a window where the resource is untracked.

If handing over to a non-Terraform system, clearly specify the owning team, management tool, authoritative configuration source, and drift detection method. Do not leave critical resources in an ownerless state.

## 13. Checking Dependencies Before Unmanaging

One resource may be referenced by another resource via attributes. Removing a resource from state and configuration can invalidate those references.

For example, an instance using a network module's resource:

```hcl
resource "aws_instance" "app" {
  subnet_id = aws_subnet.private.id
  ami       = var.ami_id
}
```

If `aws_subnet.private` is removed from the module, replace how the subnet ID is obtained with a data source, input variable, or module output from the new owning system. Do not delete the resource block and leave broken HCL references behind.

Before unmanaging, check:

- Which resources directly reference the resource being removed?
- Are there related `depends_on`, `replace_triggered_by`, or module outputs?
- Do dependent resources need to continue existing?
- Where will ID/ARN/endpoint values be sourced after handoff?
- Does the new management system guarantee equivalent lifecycle and access controls?

The post-change plan must be reviewed to confirm remaining resources do not suffer unintended replacements or destruction.

## 14. Post-Unmanaging Verification

After using `state rm` or applying a `removed` block with `destroy = false`, verify both state and the remote object:

```bash
terraform state list
terraform plan
```

The unmanaged address should no longer appear in state. If the resource block still remains in configuration, the plan may propose creating a new one; that is a sign to revisit configuration.

Inspect the actual object via cloud console, CLI, or appropriate API. Confirm ID, status, tags, permissions, connectivity, and data remain intact. If another system takes over, verify the resource has been registered or imported into that system.

Do not treat the disappearance of an address from `terraform state list` as proof that the resource was deleted. It is only proof that the current Terraform state no longer records that address.

## 15. Situations Not to Use state rm or removed Blocks

Do not use an unmanaging operation if the real goal is destroying the resource and there is no longer a need to keep it. In that case, let Terraform plan destruction according to configuration and review the plan.

Do not use `state rm` or `removed` blocks to:

- Hide an unapproved destroy/replacement change.
- Avoid fixing configuration or provider errors.
- Handle drift without understanding its root cause.
- Drop resources from state while no team takes ownership.
- Allow two Terraform states to manage one remote object concurrently.
- Bypass state locking or change management procedures.
- Make a plan look "green" without resolving the underlying issue.

If a resource was manually deleted outside Terraform, removing the state binding may be appropriate after verifying actual status. However, if configuration still requires the resource to exist, Terraform may recreate it. Determine the desired end state before choosing an operation.

## 16. Comparison Through a Practical Scenario

Suppose a log bucket needs to be transferred from Terraform to another governance platform, while retaining its data.

| Option | What Happens | Assessment |
| --- | --- | --- |
| Delete resource block then run normal plan/apply | Terraform may destroy the bucket | Inappropriate if data must be preserved |
| Run `terraform state rm` but keep resource block | State loses binding; next plan may create a new bucket | Prone to name conflicts or creating unwanted objects |
| Delete resource block and use `removed` with `destroy = false` | Plan/apply removes binding, keeps bucket | Appropriate when review and audit via HCL are needed |
| Prepare handoff config, back up, then use `state rm` | Removes binding directly from state, keeps bucket | Usable for tightly coordinated administrative operations |

In both unmanaging approaches, the team must confirm the new system has adopted the bucket and continues managing encryption, access policies, retention, logging, and cost.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `state rm` deletes cloud resources | Resource still exists while missing from state | Inspect remote object separately; use destroy if deletion is intended |
| Running `state rm` while keeping resource block | Plan may propose creating a new resource | Remove old declaration or use `removed` block properly |
| Using `removed` block without `destroy = false` | Terraform destroys the resource by default | Explicitly write `lifecycle { destroy = false }` when keeping resources |
| Removing wrong instance key/index | Unmanaging too many or the wrong resources | Cross-check `terraform state list` and use exact addresses |
| Skipping state backup | Difficult recovery if an operation goes wrong | Create a secure backup before making changes |
| Not coordinating concurrent pipelines | Risk of state conflicts or resource recreation | Use locking and a change window |
| Failing to update dependencies | Configuration still references the removed resource | Replace with appropriate input/data source/output |
| Failing to hand off to a new owner | Resource becomes unmanaged | Record new owner and receiving tool |
| Confusing empty `state list` with deleted resources | May overlook running resources incurring cost | Check cloud inventory/API |

## 18. Pre-Unmanaging or Pre-Destroy Checklist

- [ ] Clearly determined whether the goal is keeping the remote object or destroying it.
- [ ] Confirmed exact resource address and instance key/index.
- [ ] Checked the backend, workspace, and state being operated on.
- [ ] Checked dependent resources and HCL references.
- [ ] Identified the receiving owner/tool if the resource will be kept.
- [ ] Created a state backup and secured backup data.
- [ ] Verified no competing pipelines or Terraform operations are running.
- [ ] If using `removed`, set `destroy = false` when keeping the resource.
- [ ] If using `state rm`, ran dry-run and coordinated configuration with state.
- [ ] Reviewed the plan or command output before confirming.
- [ ] Post-operation, checked `state list` and the remote object separately.
- [ ] Confirmed the new owner and saved the audit trail.

## 19. Conclusion

`terraform state rm` and `removed` blocks can remove a resource from state without destroying the remote object. `state rm` is a CLI command that modifies state directly; `removed` blocks describe removal in HCL for Terraform to plan and apply. With `removed`, declare `lifecycle { destroy = false }` when keeping the resource; otherwise, default behavior can be destroy.

Clearly distinguish Terraform ceasing management from the provider deleting a resource. Before operating, confirm the goal, exact backend/workspace/address, backup, locking, dependencies, and receiving owner. After unmanaging, verify state and remote objects via independent sources. When changing addresses within the same state, consider `moved` blocks or `terraform state mv`; when handing over to another state, plan an import and avoid letting two states manage one object. These steps keep Terraform refactoring safe and prevent accidental loss of resources.
