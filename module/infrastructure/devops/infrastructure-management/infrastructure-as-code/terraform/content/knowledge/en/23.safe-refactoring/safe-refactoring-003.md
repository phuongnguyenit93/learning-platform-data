# Moving a Resource Into a Module While Preserving Existing Resource Mapping

## Objectives

As a Terraform configuration grows, a resource initially declared directly in the root module may need to be moved into a child module for reuse or separation of concerns. If you simply delete the old resource block and add a new resource block inside the module, Terraform may treat them as two distinct addresses and propose destroying the old resource and creating a new one. For resources serving production, this behavior can cause downtime or data loss.

Terraform provides mechanisms to move resource addresses in state so you can refactor HCL structure while retaining ownership of the real resource. This lesson guides you through moving a resource into a module using `moved` blocks or `terraform state mv`, verifying the new mapping, and rolling out the change safely across multiple workspaces.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. The module teaches practical infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. In the `Safe Refactoring` chapter, the focus is changing management addresses in Terraform without accidentally altering existing resources.

After completing this lesson, you can:

- Explain why moving a resource into a module changes its resource address.
- Distinguish configuration refactoring from real infrastructure changes.
- Use `moved` blocks to declare old and new addresses.
- Move a resource from the root module into a child module while preserving resource identity.
- Handle addresses with `count`, `for_each`, and module instance keys.
- Use `terraform state mv` in controlled migrations when appropriate.
- Read plans to confirm Terraform recognizes a move operation rather than destroy/create.
- Plan migrations across multiple workspaces/states and retain necessary moved block history.

## Resource Address Is Identity in Terraform Configuration

Terraform identifies a resource via its address in the configuration. Example of a resource declared directly in the root module:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The address of this resource is:

```text
aws_instance.app
```

When moving the resource into a child module `application`, the structure can become:

```hcl
module "application" {
  source = "./modules/application"

  ami_id       = var.ami_id
  instance_type = "t3.small"
}
```

In `modules/application/main.tf`, the resource may be declared:

```hcl
resource "aws_instance" "this" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

The new address is:

```text
module.application.aws_instance.this
```

Terraform state still records the old address `aws_instance.app`. Without declaring a relationship between the two addresses, Terraform may view the old address as removed from configuration and the new address as a resource to be created. The goal of safe refactoring is to tell Terraform that both addresses represent the same existing resource.

## Structural Refactoring Does Not Mean Changing the Resource

Two types of changes must be distinguished:

| Change Type | Example | Desired Impact |
|---|---|---|
| Address refactor | Moving `aws_instance.app` into `module.application.aws_instance.this` | Update address in state, keep real resource unchanged |
| Infrastructure attribute change | Changing AMI, instance type, or subnet | Provider may update or replace resource depending on attribute |

When moving a resource into a module, try to keep resource attributes identical to their pre-refactor state. Separating address changes from configuration changes makes plans easier to read and helps pinpoint why if Terraform proposes an update or replacement.

A successful refactor typically produces a plan reporting that the resource moved from the old address to the new address, with no unintended create/destroy actions. If the plan also shows attribute changes, treat them as additional changes that require separate explanation and review.

## Option 1: Using a moved Block

A `moved` block declares the previous and current addresses of a resource. Terraform has supported moved blocks since version 1.1.0.

In the root module, add:

```hcl
moved {
  from = aws_instance.app
  to   = module.application.aws_instance.this
}
```

Where:

- `from` is the address stored in state prior to refactoring.
- `to` is the new address present in configuration after refactoring.
- Both addresses must point to compatible resources so Terraform can transfer state.

The `moved` block is placed in module configuration, typically in the root module orchestrating the resource move. It does not create a new resource and does not call APIs to change the cloud resource's ID; Terraform simply moves the state mapping from the old address to the new address.

### Complete Example

Before refactoring, the root module has:

```hcl
resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = var.security_group_ids

  tags = {
    Name        = "orders-api"
    Environment = var.environment
  }
}
```

After refactoring, create `modules/application/variables.tf`:

```hcl
variable "ami_id" {
  description = "Application AMI ID."
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type."
  type        = string
}

variable "subnet_id" {
  description = "Subnet where the application is deployed."
  type        = string
}

variable "security_group_ids" {
  description = "Security groups attached to the instance."
  type        = list(string)
}

variable "environment" {
  description = "Deployment environment."
  type        = string
}
```

Create `modules/application/main.tf`:

```hcl
resource "aws_instance" "this" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = var.security_group_ids

  tags = {
    Name        = "orders-api"
    Environment = var.environment
  }
}
```

The root module calls the child module and keeps the moved block:

```hcl
module "application" {
  source = "./modules/application"

  ami_id             = var.ami_id
  instance_type      = var.instance_type
  subnet_id          = var.subnet_id
  security_group_ids = var.security_group_ids
  environment        = var.environment
}

moved {
  from = aws_instance.app
  to   = module.application.aws_instance.this
}
```

After moving, delete the old resource block from the root module. Inputs passed to the module should preserve the pre-refactor values. If provider configurations are explicitly specified, ensure the child module receives the right provider from the root module.

### Reading a Plan With a moved Block

Run:

```shell
terraform init
terraform fmt -recursive
terraform validate
terraform plan
```

The plan should show the resource moving from the old address to the new address. The exact display format depends on the Terraform version, but the crucial information is that Terraform recognizes the move operation and does not propose destroy/create merely because the address changed.

If the plan displays `-/+` or a destroy/create action for the refactored resource, stop. Check `from`, `to`, resource type, module path, key/index, provider mapping, and any changed attributes. Do not apply "just to see" when the plan cannot be explained.

## Moving Resources With count or for_each

Resources using `count` or `for_each` have distinct instance addresses. When moving into a module, preserve the exact index or key so Terraform maps the right resources.

### Resource using count

Before refactoring:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The instance addresses are:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

If the new module has a resource `aws_instance.this` with a corresponding `count`, you can declare a moved block for the full resource address when the entire set of instances preserves the same structure and indices. If you need to map individual instances differently, explicitly declare the indexed addresses:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = module.application.aws_instance.this[0]
}

moved {
  from = aws_instance.worker[1]
  to   = module.application.aws_instance.this[1]
}
```

Do not change list order or `count` logic in the same step without evaluating the impact. If a new index no longer represents the same instance, perform explicit mapping rather than relying on order.

### Resource using for_each

Before refactoring:

```hcl
resource "aws_instance" "service" {
  for_each      = var.services
  ami           = each.value.ami_id
  instance_type = each.value.instance_type
}
```

State contains addresses such as:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

If the new module is also called with the same keys and the inner resource keeps corresponding keys, you can declare a mapping for each key:

```hcl
module "application" {
  source   = "./modules/application"
  for_each = var.services

  service = each.value
}

moved {
  from = aws_instance.service["api"]
  to   = module.application["api"].aws_instance.this
}

moved {
  from = aws_instance.service["worker"]
  to   = module.application["worker"].aws_instance.this
}
```

The example assumes each module instance contains a single `aws_instance.this` resource without `count` or `for_each` inside. If the resource inside the module also has a key/index, the `to` address must include that part. String keys must be written with valid Terraform address syntax.

When changing a `for_each` key, do not assume Terraform knows the old and new keys represent the same resource. Use moved blocks to explicitly map old keys to new addresses and verify each resource ID in the plan.

## Moving an Entire Module or Module Instance

Beyond individual resources, you can refactor a module call name or move a module instance. Example of renaming a module call:

```hcl
module "old_application" {
  source = "./modules/application"
}

moved {
  from = module.old_application
  to   = module.application
}
```

In the final configuration, keep the `application` module call and remove the old `old_application` block. The moved block indicates the entire old module address moves to the new module address. Resources inside the module retain corresponding mappings if the resource structure is compatible.

For modules using `for_each` or `count`, the module address includes a key/index. If moving only one instance, specify the instance in `from` and `to`, for example:

```hcl
moved {
  from = module.application["legacy"]
  to   = module.application["api"]
}
```

Only use this mapping if the target module instance truly represents the same set of resources as before. Changing a key must not alter business semantics or assign one service's resources to another service.

## Option 2: Using terraform state mv

`terraform state mv` is an imperative operation to move addresses in state. This approach can be useful for one-time migrations, coordinated ownership transfers, or when state must be updated according to a specific runbook.

Example moving a resource from root into a module:

```shell
terraform state mv \
  'aws_instance.app' \
  'module.application.aws_instance.this'
```

On PowerShell, you can run it on one line:

```powershell
terraform state mv 'aws_instance.app' 'module.application.aws_instance.this'
```

The command reads the current state and moves the resource address in state to the new address. It does not create or delete the EC2 instance in the cloud. Configuration must be updated accordingly so the source address is no longer the desired target and the new address exists.

Before running `state mv`:

1. Confirm the right working directory, backend, and workspace.
2. Pause pipelines or operators that might write to the same state.
3. Create a state backup and verify it is readable.
4. Confirm exact source and destination resource addresses.
5. Ensure the new resource block is compatible with the old resource.
6. Use backend locking; do not disable locks to bypass contention errors.

After the command, check:

```shell
terraform state list
terraform state show module.application.aws_instance.this
terraform plan
```

`state mv` updates state directly. If the operation fails mid-way or the target address is wrong, stop pipelines, review the backup and current state before retrying. Do not blindly re-run the command.

## Choosing moved Block or state mv?

| Criterion | `moved` block | `terraform state mv` |
|---|---|---|
| Declaration method | In HCL, reviewed alongside config changes | CLI command directly modifying state |
| Reproducibility | Can be applied across workspaces/states using the config containing the moved block | Must be run separately for each state needing migration |
| Review | Plan shows the address move before apply | State operation happens directly, requiring a runbook and backup |
| Best suited for | Refactoring that can be declared and stored in the repository | One-off operational migration or cases requiring direct state manipulation |
| History | Block can be retained as migration history for older users | History usually lives in change records/runbooks |

Prefer `moved` blocks for configuration refactors describable in HCL that need review via plan. Use `terraform state mv` when there is a specific operational reason and locking, backup, and verification procedures are in place. Do not use both mechanisms for the same address in the same migration; pick one clear method to avoid inconsistent states.

## Preserving Provider Configuration When Moving Into a Module

Prior to refactoring, a resource might use the default provider or a provider alias. When moving into a child module, ensure the module receives the right provider configuration.

Example root module with an alias:

```hcl
provider "aws" {
  alias  = "production"
  region = var.aws_region
}

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws.production
  }

  ami_id = var.ami_id
}
```

The child module declares its own provider requirements:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

If provider configuration changes at the same time as the resource address, the plan may contain attribute changes or API operations unrelated to the refactor. Keep the account, region, role, and provider alias unchanged during the initial move; make provider changes separately after the new address is stable.

## Step-by-Step Safe Refactoring Workflow

### Step 1: Inventory current addresses

Run from the right root module and workspace:

```shell
terraform workspace show
terraform state list
terraform state show aws_instance.app
```

Record the resource address, real ID, provider, workspace, backend key, and dependent resources. Determine whether the resource is managed by any other state.

### Step 2: Create backup and freeze changes

Create a state backup per backend procedure, ensure locking, and pause apply jobs against the state during migration. For remote backends, verify versioning and restore permissions. Do not directly edit state JSON.

### Step 3: Create the child module

Move the resource block into the new module. Extract input variables for values passed from the root module. Keep the resource type, attributes, lifecycle settings, and provider mapping unchanged in the first refactoring pass.

### Step 4: Call the module and declare old/new addresses

Add the module call to the root module and declare `moved` blocks. For `count` or `for_each`, verify the keys/indices of both source and destination addresses. Do not change naming, AMI, subnet, tags, or other attributes if the goal is solely structural relocation.

### Step 5: Format, validate, and review plan

```shell
terraform fmt -recursive
terraform validate
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
```

Confirm the plan shows the move and no unexpected destroy/create actions. If there are updates, replacements, or destroys, classify their causes before proceeding.

### Step 6: Apply and verify state

Once the plan is reviewed and approved:

```shell
terraform apply refactor.tfplan
terraform state list
terraform state show module.application.aws_instance.this
```

Verify the new address points to the same resource ID. Run a new plan to confirm configuration and state have converged; ideally there are no remaining changes for the refactored part.

### Step 7: Repeat for each workspace/state

If the same root module is used with multiple CLI workspaces, check each workspace for the old resource address in state. `moved` blocks must be applied to every state holding the old address; do not assume applying in the `dev` workspace automatically updates `staging` or `prod` states.

For separate backends/root modules, perform the migration in each state according to schedule and owner approval. Keep backups and record results for each environment.

## moved Blocks in Reusable Modules

If you develop a module used by many different root modules, moved blocks can help users upgrade the module without running state migrations manually. For example, a new module version renames an internal resource:

```hcl
resource "aws_security_group" "service" {
  name = var.security_group_name
}

moved {
  from = aws_security_group.this
  to   = aws_security_group.service
}
```

Users upgrading the module with state at the old address will have Terraform migrate it to the new address during plan. For Registry modules, retain moved blocks long enough for users with older state to upgrade safely. Removing moved blocks too early can cause older users to see Terraform propose destroy/create.

In internal root modules, only consider removing moved blocks after all workspaces/states needing migration have been updated and repository policy allows removing migration history. For public modules or modules shared across teams, keeping moved blocks is generally safer.

## When the Plan Cannot Move State as Desired

Several situations can make a migration invalid or produce an unexpected plan:

- The `from` address does not exist in the selected state.
- The `to` address has the wrong module path, resource name, or instance key.
- The resource type at the new address is incompatible with the old state.
- The module call does not exist yet or the module source has not been initialized.
- The provider configuration or alias changed at the same time.
- New input values differ from the existing resource's values.
- `count`/`for_each` altered indices or keys unintentionally.
- State is being updated by another pipeline or the backend lock is not held.

When encountering errors, stop before applying. Verify state using `terraform state list` and `terraform state show`, match the real resource ID to the desired address, and fix the mapping or configuration. Do not delete a state entry just to make the plan "clean" without a clear ownership plan.

## Operations That Easily Cause Loss of Ownership

### Deleting the old resource block without a mapping

Terraform does not automatically deduce that a new resource inside a module is the old resource at the root. Without a moved block or state migration, the plan may propose destroy/create.

### Using state rm instead of state mv

`terraform state rm` removes a mapping from state without deleting the real resource. It does not move the address into a new module. If misused, the resource becomes unmanaged and the next plan may propose creating a new resource.

### Re-importing while the resource still belongs to the old state

Importing the same resource into a new state while the old state still manages it creates duplicate ownership. Perform controlled state transfers or use moved blocks within the same state; do not import to work around an address error.

### Changing attributes simultaneously with the address

Changing instance type, subnet, AMI, or lifecycle in the same commit makes it hard to distinguish refactor changes from infrastructure changes. Split them into separate steps so plans can be reviewed clearly.

## Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| Plan proposes destroying old resource and creating resource in module | Missing moved block or state not moved | Check old/new addresses and declare correct mapping |
| `moved` block reports source address does not exist | Wrong workspace/state selected or wrong source address | Run `workspace show`, `state list`, and verify backend/key |
| Invalid destination address | Module call/resource does not exist or wrong key/index | Check module source, resource name, and instance address |
| Plan shows replace despite moved block | Resource attributes also changed or resource type/provider state incompatible | Separate refactoring from attribute changes; check provider schema and diff |
| One workspace moved, but another still destroys/creates | Only migrated one state | Apply moved block or separate migration in each workspace/state |
| `state mv` reports object does not exist | Wrong address, state not initialized, or wrong workspace | Verify backend, workspace, and `terraform state list` |
| Resource disappears from state after migration | Used `state rm` or moved to wrong state | Stop pipelines, restore backup/ownership per runbook, and verify ID |
| New module uses wrong account/region | Provider alias not passed properly | Restore provider mapping and verify identity before apply |
| Old module users hit destroy/create after upgrade | Moved block removed before they migrated state | Restore migration block or provide controlled state transfer instructions |

## Pre-Apply Refactoring Checklist

- [ ] Correct root module, backend, state key, and workspace.
- [ ] Source resource exists in state and real ID is confirmed.
- [ ] Target resource exists in new configuration with the right type.
- [ ] `moved` block or state migration accurately maps old address to new.
- [ ] `count` indices, `for_each` keys, and module instance addresses are preserved accurately.
- [ ] Provider source, account, region, role, and alias are unchanged unintentionally.
- [ ] Resource attributes are preserved in the refactoring step.
- [ ] State backup is recoverable and locking is enabled.
- [ ] Plan shows move, with no unexpected destroy/create/replace.
- [ ] Any additional updates are explained and approved separately.
- [ ] Other workspaces/states requiring migration are identified.
- [ ] Plan exists to retain moved blocks until all necessary states are migrated.

## Self-Check

1. Why are `aws_instance.app` and `module.application.aws_instance.this` two different addresses even if both represent the same EC2 instance?
2. Does a `moved` block modify state or call APIs to recreate the resource?
3. When a resource uses `for_each`, what information must be preserved in source and destination addresses?
4. What is the main difference between a `moved` block and `terraform state mv`?
5. Why check each workspace when moving a resource into a module?
6. What happens if `terraform state rm` is used instead of a move operation?
7. Why keep provider configuration and resource attributes stable in the initial refactor pass?
8. When can removing a moved block from a module or root module be considered?

You complete this lesson when you can move a resource from the root module into a child module, preserve the resource ID in state, read the plan to confirm no unexpected destroy/create actions, and plan migration application across all relevant workspaces/states.

In a Terraform module, changing a resource's location in HCL is an address refactor that must be explicitly declared to state. Create the new module, keep resource configuration unchanged, map the old address to the new one with a `moved` block or `terraform state mv`, and verify the plan and resource ID before applying. A safe refactor preserves ownership and the lifecycle of real resources throughout structural changes.
