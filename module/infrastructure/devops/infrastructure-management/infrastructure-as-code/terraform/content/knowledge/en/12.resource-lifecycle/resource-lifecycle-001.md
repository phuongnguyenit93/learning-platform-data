# Understanding Create, Update, Replace, and Destroy Actions in a Plan

`terraform plan` shows how Terraform intends to modify infrastructure to bring the actual state into alignment with the desired configuration. For each resource, the plan can propose creating, updating in-place, replacing, or destroying it. Reading these actions accurately helps operators identify changes that may cause disruption, data loss, or changes to resource identity before running `apply`.

In Terraform, a small change in HCL does not necessarily correspond to a small operation on the underlying platform. The provider determines which attributes can be updated in-place and which attributes force a resource to be recreated. Therefore, it is important to read the planned action, understand its cause, and evaluate the execution order rather than looking only at the configuration line that was edited.

This lesson covers the four main resource actions, plan symbols, causes of replacement, lifecycle meta-arguments, and the review process before applying changes.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain the differences between create, update in-place, replace, and destroy.
- Read action symbols in a plan and recognize replacement ordering.
- Explain why changing an attribute can force a resource to be recreated.
- Identify the impact of `count`, `for_each`, resource addresses, and dependencies on planned actions.
- Use `create_before_destroy`, `prevent_destroy`, `ignore_changes`, and `replace_triggered_by` appropriately.
- Proactively request replacement using `-replace` when operationally justified.
- Review a saved plan and apply the exact approved plan.
- Assess risks, downtime, data, and recovery options before applying.

## 2. Four Main Actions in the Resource Lifecycle

### 2.1. Create

Terraform proposes creating a resource when it exists in the configuration but has no corresponding binding in state, or when a new resource address appears. The symbol commonly shown in the plan is a `+` sign at the start of the resource line:

```text
# aws_s3_bucket.logs will be created
+ resource "aws_s3_bucket" "logs" {
    + bucket = "example-app-logs"
    + id     = (known after apply)
  }
```

Attributes marked `(known after apply)` do not have values before the provider creates the resource. After apply, the provider returns the ID and platform-computed attributes; Terraform stores the binding and metadata in state.

A create action can occur when:

- Adding a new resource block.
- Increasing `count`, causing additional instances to appear.
- Adding a new key to the map or set used by `for_each`.
- Adding a module call or child resource that brings new objects under management.
- A resource is replaced and the plan needs to create a new instance.

Before creating, check the name, region, account, access permissions, cost, and platform uniqueness constraints. A resource whose name already exists can cause apply to fail even if the plan is structurally valid.

### 2.2. Update In-Place

When the provider supports modifying an attribute without replacing the resource, Terraform proposes an update in-place. The symbol is typically `~`:

```text
# aws_s3_bucket.logs will be updated in-place
~ resource "aws_s3_bucket" "logs" {
      id     = "example-app-logs"
    ~ tags   = {
        "Environment" = "dev"
      + "Owner"       = "platform"
      }
  }
```

Update in-place preserves the resource's identity from Terraform's perspective. The provider calls the API to update supported attributes, and state is refreshed after the operation succeeds.

However, "in-place" does not mean "non-disruptive." The platform may restart a virtual machine, alter network configuration, interrupt connections, or apply changes through its own internal mechanism. Always check the provider and target service documentation to understand the actual impact.

### 2.3. Replace

Replacement occurs when a change cannot be performed via an in-place update, or when an operator explicitly requests recreating a resource. Terraform will destroy the old instance and create a new one, or create the new instance first and then destroy the old one if the lifecycle configuration allows it.

The common default symbol is `-/+`, which means destroy first, then create:

```text
# aws_instance.app must be replaced
-/+ resource "aws_instance" "app" {
      ~ ami           = "ami-old" -> "ami-new" # forces replacement
      ~ id            = "i-0123456789abcdef0" -> (known after apply)
        instance_type = "t3.small"
  }
```

The `+/-` symbol indicates create first, then destroy. This ordering typically appears when `create_before_destroy` is used and the provider can create both instances simultaneously:

```text
# aws_instance.app must be replaced
+/- resource "aws_instance" "app" {
      ~ ami = "ami-old" -> "ami-new" # forces replacement
  }
```

Replacement can change the ID, IP address, hostname, or other platform-assigned attributes. It can also cause downtime, loss of local data, or require updating dependent resources. Do not treat a replacement as an ordinary update.

### 2.4. Destroy

Destroy occurs when a managed resource is no longer requested by the configuration, or when an operator plans to destroy all or part of the infrastructure. The symbol is typically a `-` sign:

```text
# aws_instance.worker will be destroyed
- resource "aws_instance" "worker" {
    - id            = "i-0123456789abcdef0" -> null
    - instance_type = "t3.small" -> null
  }
```

Common scenarios that produce a destroy action:

- Removing a resource block from the configuration.
- Decreasing `count` so that one or more instances are no longer declared.
- Removing a key from a map or set used by `for_each`.
- Changing a resource address without appropriate state move instructions.
- Running a plan in destroy mode.
- Destroying the old instance as part of a replacement.

Destroy can delete data or cause service outages. Before applying, clearly identify which resources will be deleted, whether data is backed up, whether retention or snapshot policies exist, and how dependent components will be affected.

### 2.5. Quick Reference for Plan Symbols

| Symbol | Action | Meaning |
|---|---|---|
| `+` | Create | Create a new resource |
| `~` | Update in-place | Update attributes without replacing the resource |
| `-` | Destroy | Destroy the resource |
| `-/+` | Replace | Destroy the old resource, then create a new one |
| `+/-` | Replace | Create a new resource, then destroy the old one |
| `<=` | Read | Read a data source, not a resource creation operation |
| No changes | No-op | Resource requires no changes under the current plan |

A plan may show multiple actions within a single resource or across multiple resources in a dependency graph. Read both the action summary line and the changed attributes to understand the root cause.

## 3. Why Is a Resource Replaced?

### 3.1. Attributes That Cannot Be Updated In-Place

Each provider defines how each resource is managed. Some attributes can be updated via API; others are immutable on the platform after creation. When an attribute in the latter group changes, the plan typically notes `forces replacement` or an equivalent message.

For example, changing the AMI of an EC2 instance usually leads to replacement because an instance cannot swap its root image via an in-place update:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
  }
}
```

If `var.ami_id` changes to another AMI, the provider may require creating a new instance. Changing `instance_type` may behave differently depending on the provider, instance type, and service API. Do not assume every attribute of a resource behaves the same way.

### 3.2. Changing Resource Identity or Address

Terraform uses resource addresses to map configuration blocks to objects in state. With `count`, an instance address has an index such as `aws_instance.app[0]`. With `for_each`, an address has a key such as `aws_instance.app["api"]`.

```hcl
resource "aws_instance" "app" {
  for_each = var.applications

  ami           = each.value.ami
  instance_type = each.value.instance_type
}
```

If the key `"api"` is renamed to `"backend"`, Terraform may treat it as one instance being deleted and a new instance being created, because the state address has changed. If only the resource block name or module label is renamed while the real-world object remains the same resource, a `moved` block can instruct Terraform to move the state address without creating or deleting the object.

Example of moving an address:

```hcl
moved {
  from = aws_instance.old_app
  to   = aws_instance.app
}
```

A `moved` block is meant for Terraform address changes, not for avoiding replacement when a platform attribute genuinely forces the resource to be recreated. After refactoring, always run a plan to confirm Terraform recognizes the right object.

### 3.3. Changing Collection Size or Keys

With `count`, Terraform tracks instances by numeric index. Removing an element from the middle of a list can shift subsequent indices and cause multiple instances to be unexpectedly replaced or updated.

```hcl
variable "worker_names" {
  type = list(string)
}

resource "aws_instance" "worker" {
  count = length(var.worker_names)

  ami           = var.ami_id
  instance_type = "t3.small"
  tags = {
    Name = var.worker_names[count.index]
  }
}
```

When each instance has its own stable identifier, `for_each` with a map usually yields clearer addresses:

```hcl
variable "workers" {
  type = map(object({
    ami           = string
    instance_type = string
  }))
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = each.value.ami
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Stable keys allow adding or removing a worker without shifting the addresses of other workers. However, changing a key still changes the address and can cause destroy/create unless an appropriate `moved` block is provided.

### 3.4. Explicitly Requested Replacement

An operator can ask Terraform to replace a specific resource using the `-replace` option when intentional recreation is needed:

```bash
terraform plan -replace="aws_instance.app"
```

This option causes the plan to propose replacement even when no attribute change forces the provider to replace the resource. Use it when there is a clear operational reason, such as recreating an instance to remediate an incident or validate a recovery procedure.

Do not use `-replace` merely to clean up state or experiment in production. Review the plan and assess the impact on IP addresses, storage, local data, health checks, and dependent connections before applying.

## 4. Execution Order During Replacement

### 4.1. Destroy Then Create: `-/+`

This is the default order when Terraform needs to replace a resource without configuration requesting creation first. Terraform destroys the old object and then creates the new object.

The advantage is that two copies do not need to coexist during replacement, which suits resources with unique names or quantity limits. The disadvantage is that there may be a period when the resource does not exist, causing downtime or loss of service availability.

### 4.2. Create Then Destroy: `+/-`

With `create_before_destroy = true`, Terraform attempts to create the new resource first and then destroy the old one:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

This approach can reduce downtime if the platform allows two instances to coexist and dependent components can switch to the new instance.

Before using it, check:

- Must the resource name be unique?
- Are quotas or capacity limits sufficient for two copies to coexist?
- Are there IP addresses, volumes, attachments, or reservations that can only bind to one instance?
- How do load balancers, DNS, service discovery, and health checks transition to the new instance?
- What data must be synchronized before destroying the old instance?

`create_before_destroy` does not automatically shift traffic, replicate data, or verify application health. Those steps must be designed into the deployment architecture.

### 4.3. Dependencies Affect Destroy and Create Order

Terraform builds a dependency graph from references between resources. During creation, dependent resources are generally processed after foundational resources. During destruction, the order is reversed so dependent objects are processed first.

For example, a subnet references a VPC ID:

```hcl
resource "aws_vpc" "app" {
  cidr_block = "10.60.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.60.1.0/24"
}
```

When destroying both, Terraform typically destroys the subnet first and then destroys the VPC. With replacements, dependencies can make the operation order more complex; read the plan for the entire resource group rather than just the single resource being replaced.

## 5. Lifecycle Meta-Arguments

The `lifecycle` block customizes how Terraform handles a resource's lifecycle. These settings can alter actions or ordering in a plan, so they must be used intentionally and with an understanding of their limits.

### 5.1. `create_before_destroy`

`create_before_destroy = true` instructs Terraform to create the replacement before destroying the old version when possible. This setting is useful for stateless resources that can run in parallel during transition.

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

For resources requiring unique names, `name_prefix` or another naming mechanism may be needed to create the new version without colliding with the old one. Do not enable this option globally without verifying quotas, dependencies, and coexistence support.

### 5.2. `prevent_destroy`

`prevent_destroy = true` causes Terraform to return an error if a plan needs to destroy the resource while the block and lifecycle setting remain in the configuration:

```hcl
resource "aws_db_instance" "production" {
  identifier        = "orders-production"
  allocated_storage = 100
  engine            = "postgres"
  instance_class    = "db.t3.medium"

  lifecycle {
    prevent_destroy = true
  }
}
```

This is a simplified example to illustrate `prevent_destroy`; a real configuration must include the required attributes according to the engine, provider, and environment database policy.

This is a safeguard that helps detect unintended destroy operations. It is not a backup, does not stop authorized users from deleting resources directly on the platform, and does not protect the resource if the block is removed from the configuration. Once the resource block is removed, the lifecycle rule inside it is no longer present to block a destroy plan.

For critical data, add backups, snapshots, retention policies, access controls, and independent approval workflows.

### 5.3. `ignore_changes`

`ignore_changes` instructs Terraform to ignore changes to specific attributes when planning updates after the resource has been created. This option is useful when another system is designated to manage a specific attribute:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

In this example, Terraform will not propose updating the resource solely because the tags map differs from configuration after creation. However, ignoring all of `tags` also means Terraform no longer actively corrects drift on those tags.

`ignore_changes` does not prevent a resource from being created or destroyed and is not a general-purpose way to hide differences in a plan. Only list attributes genuinely managed by another system; document the owner and rationale so reviewers understand why Terraform ignores them.

### 5.4. `replace_triggered_by`

`replace_triggered_by` instructs Terraform to replace a resource when a referenced resource or resource attribute changes under the corresponding condition:

```hcl
resource "terraform_data" "application_config" {
  triggers_replace = var.application_config_version
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.application_config]
  }
}
```

`terraform_data` is a built-in resource in Terraform 1.4 and later that can bind an input value to a resource's lifecycle. When `application_config_version` changes, `terraform_data.application_config` is replaced and can trigger replacement of the dependent instance. Modules using this pattern should set an appropriate `required_version`.

Use this only when the change genuinely requires recreating the resource. If an attribute only needs an in-place update, let the provider handle the update normally.

### 5.5. Choosing Lifecycle Rules for Actual Requirements

| Meta-argument | Effect | Question to Answer |
|---|---|---|
| `create_before_destroy` | Changes replacement order | Can two copies exist simultaneously? |
| `prevent_destroy` | Blocks destroy plans while the block exists | Does the resource need an extra safeguard against accidental deletion? |
| `ignore_changes` | Ignores changes to specified attributes during updates | Which system owns those attributes? |
| `replace_triggered_by` | Triggers replacement when a dependency changes | Does a dependency change genuinely require recreating the resource? |

Lifecycle rules are part of configuration behavior. When adding or modifying lifecycle settings, review the plan to verify the resulting actions match your intent.

## 6. Intentional Destruction and Plan Modes

### 6.1. Generating a Destroy Plan

`terraform plan -destroy` creates a plan proposing to destroy the managed resources in the current configuration/state:

```bash
terraform plan -destroy
```

You can save the destroy plan for review:

```bash
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
```

Apply only after confirming the correct workspace, backend, account, and resource scope:

```bash
terraform apply destroy.tfplan
```

`terraform destroy` is a convenience command equivalent to running apply in destroy mode. It still must be treated as a high-risk change because it can delete all resources managed by the state.

### 6.2. Destroy Caused by Removing a Block from Configuration

When a resource block is removed from a `.tf` file, Terraform typically proposes destroying the corresponding object because the configuration no longer requests managing it. If the goal is simply to stop managing the object while keeping it on the platform, consider `terraform state rm` or an appropriate handoff workflow; do not simply delete the block and apply.

`terraform state rm` removes the binding from state without deleting the object from the provider. Afterward, if the configuration still declares the resource, the next plan may propose creating a new object. Use this operation only when the next owner and a plan to avoid duplicate management have been clearly established.

### 6.3. Refresh-Only Mode and Drift

When you want to inspect or update state to match actual infrastructure without asking Terraform to change infrastructure, you can use refresh-only mode:

```bash
terraform plan -refresh-only
```

This plan proposes updating state and outputs to reflect changes detected outside Terraform. It does not propose updating resources from configuration to remediate drift. If approved, `terraform apply -refresh-only` records the new state.

Distinguish refresh-only from a normal plan: a normal plan may propose remediating drift to bring infrastructure back to configuration; refresh-only records the actual state so operators can decide on the next step.

## 7. Reading a Plan Systematically

### 7.1. Verify the Environment First

Before analyzing individual actions, confirm:

- You are running in the correct root module directory.
- The backend and workspace match the target environment.
- The provider uses the right account, subscription/project, and region.
- Terraform and provider versions match the lock file.
- Input variables and `.tfvars` files belong to the right environment.
- No other pipeline or person is concurrently modifying the same state.

A syntactically valid plan can still target the wrong account or workspace. Verifying the environment is the first step of any review.

### 7.2. Read the Action Summary Counts

The end of a plan usually summarizes the number of resources to add, change, and destroy, for example:

```text
Plan: 2 to add, 1 to change, 1 to destroy.
```

This is a signal to gauge the scale of changes, but it is not enough for approval. One destroyed resource may be far more critical than many created resources. A single replacement counts toward both add and destroy actions.

### 7.3. Inspect Each Resource and Attribute

For every resource with changes, check:

1. The resource address and containing module.
2. The planned action: create, update, replace, or destroy.
3. Which attributes change and their old/new values.
4. Whether the plan notes `forces replacement`.
5. Which values remain unknown until apply.
6. Whether dependent resources are also affected.
7. Impact on data, connectivity, security, cost, and downtime.

Never read only the summary counts. Inspect every affected resource and scrutinize operations with `-` or replacement markers.

### 7.4. Save and Apply the Exact Reviewed Plan

For changes requiring approval, generate a plan file:

```bash
terraform plan -out=reviewed.tfplan
terraform show reviewed.tfplan
```

After review and approval, apply that exact plan file:

```bash
terraform apply reviewed.tfplan
```

A plan file is a sensitive artifact because it may contain input values or sensitive data. Restrict access permissions, retention time, and storage location. Never commit plan files to a repository.

If state or configuration changes after generating the plan, Terraform may refuse to apply the stale plan. In that case, generate a new plan and review it again; do not attempt to apply an outdated plan.

## 8. End-to-End Example: From AMI Change to Replacement

Suppose a module manages an application server:

```hcl
variable "ami_id" {
  type        = string
  description = "AMI used to create the application server"
}

variable "instance_type" {
  type        = string
  description = "Application server instance type"
  default     = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "orders-api"
    Environment = "staging"
  }
}
```

Initially, the instance runs with `ami-old`. The team updates `ami_id` to `ami-new` and runs:

```bash
terraform plan -out=app-update.tfplan
terraform show app-update.tfplan
```

The plan reports that `ami` forces replacement. Before applying, the team needs to determine:

- Whether the instance stores any local data.
- Which persistent volume or storage service data must be moved to.
- Whether the IP or DNS will change.
- Whether the load balancer has health checks and enough capacity to shift traffic.
- Whether `create_before_destroy` can be used without violating unique naming or quotas.
- Whether backups/snapshots and a rollback path to the old AMI are needed.

If the application is stateless and can run in parallel, the team may consider `create_before_destroy`. If the instance holds local data or has unique name/address constraints, a dedicated migration procedure is required. Do not enable a lifecycle meta-argument merely to make the plan look less disruptive.

## 9. Common Mistakes When Reading and Handling Plans

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `-/+` as an ordinary update | Failure to notice the resource will be destroyed and recreated | Check the cause of `forces replacement` and downtime impact |
| Assuming `~` is always non-disruptive | Service may restart or drop connections even though identity is preserved | Check provider API and target service behavior |
| Using `create_before_destroy` without checking unique names | New resource creation fails due to name collision | Design versioned/unique names or choose another replacement strategy |
| Treating `prevent_destroy` as a backup | Data can still be lost via out-of-band actions or block deletion | Add backups, retention, permissions, and approvals |
| Using `ignore_changes = [all]` to hide drift | Terraform loses ability to manage many attributes | Ignore only attributes with a defined external owner |
| Changing `for_each` keys without expecting destroy/create | Resource address changes and may replace the object | Keep keys stable or use `moved` blocks during refactoring |
| Deleting a resource block to stop managing it | Terraform may propose destroying it | Define a handoff/state rm procedure before editing configuration |
| Applying without reviewing the saved plan | Unintended operations may be executed | Review the plan artifact and apply the exact approved version |
| Using `-replace` as a general troubleshooting step | Causes unnecessary downtime or ID changes | Request replacement only with a clear operational goal |

## 10. Pre-Apply Review Procedure

Use the following sequence for every change:

1. Confirm root module, backend, workspace, account, and region.
2. Inspect changes in HCL, input variables, and provider versions.
3. Run `terraform fmt -check`, `terraform validate`, and generate a plan.
4. Review summary counts of resources to add, change, and destroy.
5. Read every resource marked with `+`, `~`, `-`, `-/+`, or `+/-`.
6. Identify causes of replacement and check `forces replacement` attributes.
7. Evaluate downtime, data, IP/DNS, quotas, security, and dependencies.
8. Verify whether lifecycle meta-arguments align with your goals.
9. Require backups, approvals, or a migration plan if impact warrants it.
10. Save and protect the reviewed plan, then apply that exact plan after approval.
11. Verify infrastructure and application health after apply; monitor for errors and drift.

## 11. Practice Roadmap

You can practice in a sandbox with the following exercises:

| Exercise | Change | Action to Observe |
|---|---|---|
| 1. Create resource | Add a resource block | `+` create |
| 2. Update in-place | Change tags or an attribute supporting in-place update | `~` update in-place |
| 3. Change forcing recreation | Change a ForceNew attribute on a test resource | `-/+` replace |
| 4. Change replacement order | Enable `create_before_destroy` | `+/-` if supported by provider and platform |
| 5. Destroy resource | Remove the block from sandbox configuration | `-` destroy |
| 6. Deletion safeguard | Enable `prevent_destroy` and create a destroy plan | Plan fails with protection error |
| 7. Ignore externally managed attribute | Test `ignore_changes` on an attribute delegated to another tool | Plan does not revert the ignored attribute |
| 8. Explicit replacement | Use `-replace` on a test resource | Plan shows replacement |

Do not perform destroy or replacement exercises in production. Use disposable resources with no critical data and a clear budget.

## 12. Pre-Approval Plan Checklist

- [ ] Correct directory, backend, workspace, account, and region.
- [ ] Input variables and `.tfvars` files belong to the right environment.
- [ ] Total counts of created, updated, and destroyed resources are understood.
- [ ] Every resource being replaced or destroyed has been inspected.
- [ ] Attributes forcing replacement have been identified.
- [ ] Downtime, data, IP/DNS, and dependent resources have been evaluated.
- [ ] `create_before_destroy` fits naming, quota, and capacity limits.
- [ ] `prevent_destroy` is not mistaken for a backup mechanism.
- [ ] `ignore_changes` applies only to attributes with another owner.
- [ ] `replace_triggered_by` reflects an actual recreation requirement.
- [ ] Plan is saved and protected; an authorized reviewer has reviewed it.
- [ ] Exact approved plan file will be applied.
- [ ] Post-deployment verification and failure handling steps are in place.

## 13. Self-Assessment Questions

1. What do the `+`, `~`, `-`, `-/+`, and `+/-` symbols in a plan mean?
2. Why can an update in-place still cause service disruption?
3. What causes can force Terraform to perform a replacement?
4. How does changing a `for_each` key affect the resource address?
5. What risk does `create_before_destroy` reduce, and what constraints does it introduce?
6. Does `prevent_destroy` protect a resource if its block is deleted from configuration?
7. Why can `ignore_changes` make drift harder to detect?
8. When should `replace_triggered_by` or `-replace` be used?
9. What is the difference between `terraform plan -destroy` and a standard plan?
10. Why must you apply the exact reviewed plan and regenerate it when state changes?

Learners are ready for the next lab when they can read a plan, classify each action, explain causes of replacement, and articulate safety checks before destroying or replacing resources.
