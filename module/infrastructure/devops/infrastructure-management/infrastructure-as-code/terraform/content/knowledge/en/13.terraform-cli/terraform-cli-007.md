# Distinguishing terraform destroy from Configuration Changes That Remove Resources

## Two Different Ways to Ask Terraform to Delete Infrastructure

Terraform can delete remote resources in two common scenarios. An operator can explicitly request destroying all resources managed in the current state using the `terraform destroy` command. Or a developer can edit the configuration so a resource is no longer declared, causing Terraform to propose deleting that corresponding object during a normal plan.

Both operations can result in destroy actions on the platform, but their intent and scope differ. `terraform destroy` is a planning and apply mode meant to tear down all infrastructure belonging to the active root module and state. Deleting a `resource` block, decreasing `count`, or removing a key from `for_each` changes the desired state in configuration; Terraform proposes deleting only those instances no longer managed by the configuration, while other resources remain managed.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, distinguishing these two approaches helps prevent accidentally deleting an environment, protects shared resources, and keeps infrastructure lifecycle changes under `plan`/`apply` control. It is also essential to distinguish destroying real resources from stopping management of an object in state while leaving it running on the platform.

## terraform destroy: Destroying Infrastructure in Current State

`terraform destroy` is a convenience command equivalent to `terraform apply -destroy`. It asks Terraform to plan the destruction of resource instances managed by the active root module's state, and then execute that plan if the operator confirms.

```bash
terraform destroy
```

By default, Terraform displays the destroy plan and prompts for confirmation before executing. Once confirmed, Terraform calls providers to delete remote objects in an order determined by the dependency graph, then updates state to reflect the result.

You can preview a destroy plan without executing it using:

```bash
terraform plan -destroy
```

In workflows requiring review and approval, save the plan to a file:

```bash
terraform plan -destroy -out=destroy.tfplan
```

After the responsible party inspects and approves that exact plan file, apply it:

```bash
terraform apply destroy.tfplan
```

The saved plan records the planned actions. When applying a saved plan, you do not need to pass `-destroy` again. If state has changed or the plan is no longer valid, Terraform may refuse to apply it; in that case, generate and review a new plan.

`terraform destroy` does not delete HCL code in the repository. Resource blocks remain in the configuration, but after destruction succeeds, the current state no longer holds bindings for the deleted objects. If you run a normal `terraform plan` afterward with the configuration unchanged, Terraform will propose recreating those resources. This is a key point: destroy tears down managed infrastructure, while the configuration still states that those resources should exist.

## Scope of terraform destroy

Destroy scope is determined by the active root module, backend, and workspace when the command runs. It affects resources managed by that corresponding state; it does not automatically destroy every resource in a cloud account or every workspace in a project.

Before running, verify:

- The working directory is the exact root module you intend to clean up.
- The initialized backend points to the intended state.
- The active workspace matches the environment you intend to destroy.
- Which resource instances are currently managed in state.
- Whether there are shared resources, persistent data, or dependent services that must be preserved.

Helpful inspection commands:

```bash
terraform workspace show
terraform state list
terraform plan -destroy
```

For example, the same root module might use `dev`, `staging`, and `production` workspaces. If backends and workspaces are properly separated, destroying in the `dev` workspace targets only `dev` state; it does not delete `staging` and `production`. However, if environments do not separate state properly or multiple configurations manage overlapping resources, actual impact may differ from expectations. Always inspect state and the plan rather than assuming from directory names alone.

## Changing Configuration to Remove a Resource

Terraform compares the current configuration against state and provider status. When a resource is managed in state but its declaration block is removed from the configuration, Terraform recognizes that the object is no longer part of the desired state. A normal plan will propose destroying that resource.

Suppose the configuration initially contains:

```hcl
resource "aws_instance" "temporary_worker" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}

resource "aws_s3_bucket" "application_logs" {
  bucket = var.logs_bucket_name
}
```

After removing only the `aws_instance.temporary_worker` block from HCL, the configuration leaves:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.logs_bucket_name
}
```

When running:

```bash
terraform plan
```

Terraform proposes deleting `aws_instance.temporary_worker` because this resource still exists in state but is no longer in the configuration. The log bucket remains managed and is not deleted simply because the instance block was removed. After review and apply, Terraform deletes the specified VM and keeps the bucket as configured.

This is the right approach when the goal is a lasting change to infrastructure design: a component is no longer needed in the environment. Both HCL code and the plan reflect the new desired state; subsequent plans will not propose recreating the removed resource.

## Removing a Subset of Instances via count or for_each

You do not need to delete an entire resource block for Terraform to delete resources. With `count`, reducing the count removes instances whose indices are no longer in range:

```hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

If `worker_count` decreases from `3` to `2`, the instance at address `aws_instance.worker[2]` is proposed for destruction. The two instances `[0]` and `[1]` remain in configuration and stay managed.

With `for_each`, removing a key from the input map removes the corresponding instance:

```hcl
variable "services" {
  type = map(string)
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = each.value
}
```

If the input map originally had keys `api`, `worker`, and `scheduler`, and later keeps only `api` and `worker`, Terraform proposes deleting `aws_instance.service["scheduler"]`. Instances with remaining keys are preserved if no other attributes require changes.

Instance addresses are a critical part of state. With `count`, reordering a list can cause an index to represent a different item; with `for_each`, renaming a key causes Terraform to treat it as destroying the old instance and creating a new one. Choose stable keys and carefully read instance addresses in the plan before applying.

## Comparing Three Ways Destroy Actions Happen

| Action | Intent | Typical Scope | Configuration After Action |
|---|---|---|---|
| `terraform destroy` | Tear down infrastructure managed by the current state | All resource instances belonging to the active root module/state | HCL still declares the resources, so a normal plan may recreate them |
| Removing a `resource` block from HCL | Stop managing and maintaining that resource in configuration | Resource instances belonging to the removed block | Resource is gone from HCL; subsequent plans will not recreate it |
| Decreasing `count` or removing a `for_each` key | Shrink part of the desired instance set | Instances no longer represented by the current count or keys | Remaining instances stay managed |

In all three cases, Terraform must plan before calling providers to delete resources. The difference lies in whether intent is expressed in configuration or via the command's destroy mode, and in how many objects are affected.

## Configuration Changes Can Cascade to Dependent Resources

Deleting a resource block does not guarantee only one destroy action. If other resources depend on the removed object, the configuration may become invalid or Terraform may need to modify related objects. For example, if another resource still references `aws_vpc.main.id` after the VPC block is deleted, Terraform cannot evaluate that reference as valid configuration. Consumers must be updated or removed before removing the underlying resource.

When multiple resources are removed together, Terraform uses the dependency graph to determine destruction order. Typically, dependent objects are destroyed before the objects they depend on, reversing creation order. This avoids deleting underlying networking or identity resources while higher-level resources still need them.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.120.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.120.1.0/24"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.application.id
}
```

The creation graph runs from VPC to subnet to instance. If all three resources are removed from configuration or torn down via destroy, Terraform handles the instance first, the subnet next, and the VPC last. If you only want to delete the instance, remove only the instance block and keep the subnet/VPC; a normal plan keeps the foundational components.

Never ignore additional destroy actions in a plan. They can stem from dependencies, force-replacement attributes, `for_each` key changes, or other co-edited configuration. Review the entire plan to confirm every action matches your goal.

## Stopping Management of a Resource While Keeping It on the Platform

Sometimes the goal is not deleting a real resource, but transferring management to another tool or team. Simply deleting the `resource` block from HCL causes Terraform to propose destroying the object by default. To remove a resource from state while keeping the object on the platform, use an appropriate handoff mechanism.

In Terraform versions supporting the `removed` block, you can declare:

```hcl
removed {
  from = aws_instance.legacy

  lifecycle {
    destroy = false
  }
}
```

`destroy = false` instructs Terraform to forget the binding for that address without calling the provider to delete the resource. During plan, verify that the action is forgetting/removing from state rather than destroying. After handoff, another system or state can take over management; clearly establish the new owner and avoid having two states manage the same object.

Another direct CLI approach is:

```bash
terraform state rm 'aws_instance.legacy'
```

This command removes the binding from current state without deleting the VM on the platform. If the resource block remains in HCL, the next plan will propose creating a new instance because Terraform no longer has a binding for the old object. Therefore, when using `state rm`, coordinate configuration edits or state handoff to avoid creating duplicate resources.

Do not confuse the `removed` block with simply deleting a resource block. One explicitly declares stopping management without destruction; the other leaves Terraform seeing the resource as unconfigured and planning destruction by default.

## Data Sources Are Not Destroyed Like Resources

Data sources read information from providers, such as existing AMIs, availability zones, or subnets. They do not represent objects created and lifecycle-owned by Terraform in the way managed resources do. Therefore, deleting a `data` block from HCL does not instruct the provider to delete the remote object.

Example:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["approved-application-image-*"]
  }
}
```

If you delete `data "aws_ami" "approved"`, Terraform stops querying that data source in the configuration. The AMI returned by the query still exists in AWS; Terraform does not delete an AMI just because a data block is removed. However, if a resource still references `data.aws_ami.approved.id`, update that reference so the configuration remains valid.

## Interaction with prevent_destroy

`lifecycle { prevent_destroy = true }` can block destroy plans while that lifecycle rule remains present in configuration:

```hcl
resource "aws_db_instance" "primary" {
  identifier = var.database_identifier
  engine     = "postgres"

  lifecycle {
    prevent_destroy = true
  }
}
```

If the resource remains in HCL with `prevent_destroy = true`, a plan attempting to destroy or replace that resource is rejected by Terraform. This can even block `terraform destroy` as long as the protected resource remains in the configuration.

However, `prevent_destroy` is not an independent lock persisted in state. If the entire resource block is removed from HCL, the lifecycle rule disappears with it; Terraform no longer sees `prevent_destroy` to block destroying the removed resource. Thus, never treat `prevent_destroy` as a guarantee that a resource can never be deleted later. For critical resources, add review gates, restricted apply permissions, backups, and platform-level protection policies.

## Workflow for Choosing the Right Removal Method

Before acting, determine the exact desired outcome:

1. **Tear down an entire temporary environment:** verify the root module, backend, and workspace; check `terraform state list`; run `terraform plan -destroy` or generate a saved destroy plan; review and then apply.
2. **Remove a resource permanently from the design:** remove the resource block from HCL or adjust `count`/`for_each`; run a normal plan and verify that only intended instances are destroyed.
3. **Keep a subset of instances:** adjust the count or input keys, and check both the removed instance addresses and dependent resources.
4. **Hand off without deleting the real object:** use a `removed` block with `destroy = false` if supported by your version, or a controlled `terraform state rm` workflow; establish the new owner.
5. **Simply stop querying data:** remove the data source from HCL and update referencing expressions; no destroy workflow is needed for read-only objects.

A basic check workflow for configuration changes:

```bash
terraform workspace show
terraform state list
terraform fmt -check
terraform validate
terraform plan -out=change.tfplan
```

After reviewing the plan, apply the exact approved file:

```bash
terraform apply change.tfplan
```

For full teardown, replace the plan generation step with:

```bash
terraform plan -destroy -out=destroy.tfplan
```

After approval, run `terraform apply destroy.tfplan`. Do not use `-auto-approve` to bypass approval gates in environments holding important data or services. If a pipeline needs automation, build a dedicated approval gate, separate permissions between plan creators and appliers, and protect plan artifacts and state.

## Common Mistakes and Risks

**Running destroy in the wrong workspace.** The command can tear down all resources in the active state. Check `terraform workspace show`, the backend, and the plan before confirming.

**Thinking `terraform destroy` deletes HCL configuration.** The command only destroys resources in current state; configuration code remains and can recreate resources on the next normal plan/apply.

**Deleting a resource block while forgetting consumers.** References to a removed address can invalidate configuration. Update data flows and dependencies before removing the underlying resource.

**Assuming `prevent_destroy` always blocks deletion.** When the entire resource block is deleted, the lifecycle rule disappears as well. Use defense in depth instead of relying solely on this meta-argument.

**Using `state rm` when you actually want to destroy.** `terraform state rm` only removes the state binding; the platform object still exists. If the configuration still declares that resource, Terraform may propose creating a duplicate object.

**Using `state rm` when you still want Terraform to manage it.** If the goal is removing a resource from the design, edit HCL and review the plan; do not manually drop bindings because Terraform loses management tracking.

**Ignoring persistent data and external dependencies.** Destroying databases, volumes, or buckets can cause data loss and outages. Verify backups, retention, snapshots, and recovery plans before applying.

**Treating a successful plan as a guarantee destroy will succeed.** Providers can still fail on permissions, quotas, external dependencies, or API errors. Monitor apply, verify state, and check real resources after completion.

## Conclusion

`terraform destroy` requests destroying resource instances belonging to the active root module and workspace state; HCL configuration remains intact, so a normal plan can recreate them. Removing a resource block, reducing `count`, or dropping a `for_each` key expresses a lasting change in desired state and targets only instances no longer declared. When stopping management while keeping objects on the platform, use a `removed` block with `destroy = false` or `terraform state rm` as part of a handoff process. Always distinguish resources from data sources, check `prevent_destroy`, verify workspace/backend, read the full plan, and protect state before applying to prevent accidental deletion of infrastructure or data.