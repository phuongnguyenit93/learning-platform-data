# Assessing the Impact of Structural or Resource Address Changes in Modules

Refactoring Terraform modules often involves renaming resources, moving resources into child modules, renaming module calls, changing how `count` or `for_each` is used, or reorganizing configuration directories. While these edits may improve code readability, they can also change the resource addresses Terraform records in state. If a new address is not linked to the old address, Terraform may propose creating a new resource and destroying the existing managed resource.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, resource addresses are a crucial link between configuration, state, and real infrastructure objects. This lesson belongs to the **Advanced Module Design** chapter and explains how to distinguish changes affecting only code structure from changes altering state addresses, as well as how to use `moved` blocks or `terraform state mv` to preserve resource management during refactoring.

## 1. Resource addresses in Terraform

Terraform uses addresses to identify each resource or resource instance across configuration and state. A full address can include a module path, resource type, local identifier name, and instance key.

Example:

```text
aws_instance.app
module.web.aws_instance.app
module.web["blue"].aws_instance.app[0]
module.web["blue"].aws_instance.app["api"]
```

| Component | Example | Role |
|---|---|---|
| Module path | `module.web` | Identifies the module instance containing the resource |
| Module instance key | `["blue"]` | Identifies a module instance created via `for_each` |
| Resource type | `aws_instance` | Identifies the resource type managed by the provider |
| Resource name | `app` | Local name within the module configuration |
| Resource instance key | `[0]`, `["api"]` | Identifies an instance created via `count` or `for_each` |

The address `aws_instance.app` refers to a resource in the root module. If moved into a module named `compute`, the address can become `module.compute.aws_instance.app`.

A Terraform address is not the cloud object ID. For instance, `aws_instance.app` is the configuration/state address, whereas `i-0123456789abcdef0` is the instance ID issued by AWS. Terraform uses state to map managed addresses to real IDs.

### 1.1. Module call names are part of the address

Suppose the root module calls:

```hcl
module "web" {
  source = "./modules/web-service"
}
```

A resource inside the child module appears in state under the address:

```text
module.web.aws_instance.app
```

If the module call is renamed from `web` to `frontend`, the resource address changes accordingly:

```text
module.frontend.aws_instance.app
```

Even when the source path still points to the same directory and resource settings stay identical, the module call name remains part of the address. Thus, renaming a module call can affect every resource inside that module.

### 1.2. Resource type and resource name

A `resource` block has the form:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Here, `aws_instance` is the resource type, `app` is the local resource name, and the root module address is `aws_instance.app`.

If `app` is renamed to `application`, Terraform sees a new address. Without a migration instruction for the address, Terraform treats the old resource as needing deletion and the new resource as needing creation.

Renaming a `resource` block does not necessarily rename the object in the cloud. Conversely, changing the real name attribute of a service may cause the provider to update in place or replace the object. Distinguish these two kinds of changes when reading plans.

## 2. Which structural changes do not alter addresses?

Not every refactoring affects state. Some edits only reorganize source code without altering module paths, resource types, resource names, or instance keys.

| Change | Resource address | Typical impact |
|---|---|---|
| Moving blocks between `.tf` files in the same directory | Unchanged | Changes code organization only |
| Renaming `main.tf` to `network.tf` in the same directory | Unchanged | Terraform reads all `.tf` files in a module |
| Reordering blocks | Unchanged | Dependencies continue to be inferred from references |
| Editing comments or HCL formatting | Unchanged | Does not change identity in state |
| Renaming local variables while keeping resource addresses and effective values identical | Unchanged | Only changes how configuration is expressed |
| Changing module source while keeping module call name and internal resource addresses identical | Can remain unchanged | Review configuration and provider behavior changes from the new source |

For example, moving a `resource` block from `main.tf` to `compute.tf` inside the same directory:

```text
modules/web-service/
├── variables.tf
├── compute.tf
└── outputs.tf
```

If the block remains `resource "aws_instance" "app"` inside the same module, the address stays `module.web.aws_instance.app`. Terraform does not include filenames in resource addresses.

This allows splitting files by responsibility without state migration. However, if splitting files also moves resources into a subdirectory invoked as a separate child module, the module path changes and addresses must be re-evaluated.

## 3. Changes that alter state addresses

The following changes must be reviewed as identity changes:

- Renaming a resource in its block, e.g., `aws_instance.app` to `aws_instance.api`.
- Moving a resource from the root module into a child module or between two child modules.
- Renaming a module call, e.g., `module.web` to `module.frontend`.
- Moving a module call into another parent module, changing the module path.
- Adding or removing `count` or `for_each`.
- Changing `count` indices or `for_each` keys.
- Renaming keys in module `for_each`.
- Switching from a singleton address to multiple instances or vice versa.

An address change does not automatically mean the remote object must be recreated. If Terraform is instructed that the new address represents the object previously managed at the old address, state can be moved to keep the mapping intact.

### 3.1. Splitting a large module into smaller modules

Suppose the root module directly manages a VPC and subnet:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}
```

After refactoring, the team wants to move networking into a child module:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr    = var.vpc_cidr
  subnet_cidr = var.subnet_cidr
}
```

Resource addresses change from:

```text
aws_vpc.main
aws_subnet.app
```

to:

```text
module.network.aws_vpc.main
module.network.aws_subnet.app
```

Without handling the address move, the plan may show destroying resources in the root and creating new resources inside the module. For an active VPC or subnet, this can cause major disruption.

### 3.2. Renaming a module call

Before refactoring:

```hcl
module "database" {
  source = "./modules/database"
}
```

After refactoring:

```hcl
module "primary_database" {
  source = "./modules/database"
}
```

Internal resources may keep their names, yet the module path changes:

```text
module.database.aws_db_instance.main
module.primary_database.aws_db_instance.main
```

This alters the address of every resource within that module instance. If the goal is simply renaming the module call for clarity, declare the corresponding migration rather than letting Terraform treat it as a brand-new module instance.

### 3.3. Changing count and for_each

`count` creates instances numbered from `0`. Addresses depend on list position or instance quantity.

```hcl
resource "aws_instance" "worker" {
  count         = length(var.worker_names)
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

If `var.worker_names` has three elements, the addresses are:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.worker[2]
```

When items are inserted, deleted, or reordered in the list, the same index can shift to represent a different workload. That can cause Terraform to update or replace the wrong instance by position.

For objects with stable identifiers, `for_each` is usually easier to control:

```hcl
variable "workers" {
  type = map(object({
    instance_type = string
  }))
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
```

Addresses become:

```text
aws_instance.worker["api"]
aws_instance.worker["batch"]
```

`for_each` keys are part of the address. Renaming the `api` key to `web` is also an identity change, even when all other configuration attributes remain unchanged. Choose keys based on stable business identifiers, avoiding values that change arbitrarily.

## 4. Using moved blocks to declare address transitions

`moved` blocks describe old and new addresses directly in Terraform configuration. During `plan`, Terraform inspects state and applies the move rule to continue managing the same object at the new address.

`moved` blocks are supported starting in Terraform 1.1.0. Basic syntax:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}
```

Where:

- `from` is the address existing in the old state.
- `to` is the new address in the current configuration.
- Both addresses must correctly identify the object and state scope being moved.

A `moved` block does not directly alter cloud resources. It updates how Terraform identifies the object in state. After the move, the provider may still propose updates or replacements if actual configuration attributes changed.

### 4.1. Renaming a resource in the same module

Before refactoring:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

After renaming the resource:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

When Terraform reads state containing `aws_instance.app`, it transfers the mapping to `aws_instance.application`. The plan should show a `moved` action instead of proposing to destroy the old instance and create a new one merely for a label rename.

### 4.2. Moving a resource from the root module into a child module

Suppose the old resource lives in the root:

```hcl
resource "aws_security_group" "app" {
  name   = "app-sg"
  vpc_id = var.vpc_id
}
```

After refactoring, the resource resides in the `application` module:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id = var.vpc_id
}
```

In the root module, declare:

```hcl
moved {
  from = aws_security_group.app
  to   = module.application.aws_security_group.app
}
```

The child module must contain the matching resource at the target address:

```hcl
resource "aws_security_group" "app" {
  name   = "app-sg"
  vpc_id = var.vpc_id
}
```

During `plan`, verify Terraform recognizes the mapping from the root resource to the child module resource. If the `to` address has the wrong module name, resource name, or module instance key, migration will not succeed as intended.

### 4.3. Renaming a module call

If only the module instance name changes, declare a module move:

```hcl
moved {
  from = module.web
  to   = module.frontend
}

module "frontend" {
  source = "./modules/web-service"
}
```

Declaring a module move enables Terraform to transition the module instance address and the resources inside it to the new structure. Confirm the source module and target configuration still represent the same managed component.

### 4.4. Migrating an instance from count to for_each

Before refactoring:

```hcl
resource "aws_instance" "worker" {
  count         = 1
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

After refactoring:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    api = {}
  }

  ami           = var.ami_id
  instance_type = var.instance_type
}

moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["api"]
}
```

The `moved` block maps the old instance at index `0` to the key `api`. For multiple instances, declare mappings for every instance the team wants to preserve.

Do not map one old instance to multiple target addresses. If one resource needs to be replicated into multiple new resources, that is an architectural change requiring explicit decisions on which target keeps the old resource and which are newly created.

### 4.5. Retaining moved blocks in reusable modules

For shared modules or modules published via a registry, users may upgrade from many different older versions. `moved` blocks ensure old states continue migrating properly when users update the module.

Do not remove `moved` blocks immediately after one environment upgrades. Other consumers may still hold state under the old addresses. Only consider removing migration rules once you confirm all supported states have passed through a version containing those rules and compatibility policy permits it.

Addresses in `moved` blocks are static addresses and cannot be dynamically constructed from input variables. Declare concrete mappings for known identity changes.

## 5. When to use terraform state mv

`terraform state mv` is a CLI command that moves an object in state from a source address to a destination address. It suits controlled migrations, particularly when operating directly on state or when `moved` blocks cannot be expressed in configuration.

Example moving a resource into a module:

```shell
terraform state mv 'aws_instance.app' 'module.compute.aws_instance.app'
```

The command updates the address in state. It does not call the provider to create or delete instances in the cloud. After moving, the configuration must define the resource at the target address and no longer declare the old resource at the source address.

### 5.1. Comparing moved blocks and state mv

| Criterion | `moved` block | `terraform state mv` |
|---|---|---|
| Declaration | Inside Terraform code | Executed via CLI command |
| Reviewability | Reviewed alongside configuration changes in pull requests | Commands and outputs must be recorded in operational runbooks |
| Repeatability | Migration rule travels with the module/configuration | Direct one-off operation on state at execution time |
| Best suited for | Intentional module refactoring supporting multiple legacy states | One-time migrations or cases requiring direct state manipulation |
| Requirements | Terraform supporting `moved` blocks and valid source/target addresses | State access permissions and correct backend/workspace |
| Compatibility maintenance | Can remain in code so module consumers upgrade incrementally | Does not persist migration rules in source code |

Choose one approach per address move. Do not run `state mv` while simultaneously keeping a `moved` block for the same mapping without understanding the resulting state; once state has moved, the old source no longer exists for the `moved` rule to apply.

### 5.2. Preparing before running state mv

Before operating directly on state:

1. Confirm the exact root module, backend, and workspace.
2. Pause pipelines or users that might run concurrent state/apply operations.
3. Inspect source addresses using `terraform state list` and `terraform state show`.
4. Confirm the target address is declared in configuration and does not already belong to another object.
5. Back up state via a secure procedure.
6. Ensure backend locking is enabled and operational.
7. Document source/target mappings and a post-move verification plan.

Example reading state:

```shell
terraform workspace show
terraform state list
terraform state show 'aws_instance.app'
```

Save a backup copy of state before changes:

```shell
terraform state pull > state-before-move.json
```

State backups may contain secrets and sensitive attributes. Store them in a private location with access controls; never commit them to Git or expose them in public logs.

### 5.3. Executing and verifying state mv

After confirming mappings, run the reviewed commands:

```shell
terraform state mv 'aws_instance.app' 'module.compute.aws_instance.app'
terraform state list
terraform plan
```

Verify:

- The source address no longer appears in state.
- The target address appears exactly once.
- The provider resource ID still matches the expected object.
- The plan does not propose creating/destroying resources solely due to the address change.
- Any remaining attribute changes in the plan are evaluated independently.

If the plan shows replacement, identify the cause. A successful `state mv` only confirms the address mapping updated; it does not guarantee new configuration attributes are compatible with the existing object.

## 6. Address changes and behavior changes are separate issues

A refactoring can simultaneously alter addresses and actual configuration. `moved` blocks or `state mv` handle state identity, yet do not make attribute changes safe by themselves.

For instance, moving `aws_instance.app` into `module.compute.aws_instance.app` while changing `instance_type` from `t3.small` to `m7i.large`. Terraform can recognize the same instance after migration, yet the provider may still propose an in-place update or replacement depending on the resource and attribute.

When reviewing plans, classify every change:

| Change type | Example | Evaluation approach |
|---|---|---|
| Address change only | Renaming resource label or module path with equivalent config | Verify moved mapping and absence of unintended destroy/create |
| In-place attribute change | Changing tags or provider-updatable attributes | Assess operational impact of the attribute |
| Replacement-forcing attribute | Changing an immutable resource attribute | Assess downtime, data impact, and dependencies |
| Instance count/key change | Adding or removing `count`/`for_each` instances | Confirm identity of each instance and needed mappings |
| Module interface change | Changing inputs/outputs, types, or variable meanings | Assess impact across all callers |

Do not use `moved` blocks to disguise an intentional configuration change requiring replacement. Likewise, do not assume every `-/+` diff is a migration error; providers genuinely require replacement when immutable attributes change.

## 7. Impact on inputs, outputs, and callers when refactoring modules

Resource addresses belong to the state contract; inputs and outputs form the interface callers rely on. Thorough module refactoring evaluates both.

### 7.1. Renaming input variables

Suppose an old module declared:

```hcl
variable "instance_size" {
  type = string
}
```

After refactoring, the module changes to:

```hcl
variable "instance_type" {
  type = string
}
```

Callers still passing `instance_size` will no longer match the new interface. Terraform reports an unsupported argument and missing required input. Update callers or provide a clear transition period.

Input names are not resource addresses, yet they are part of the module interface. Renaming variables does not automatically generate `moved` mappings for resources.

### 7.2. Renaming or changing output types

If callers use `module.compute.instance_id`, renaming the output to `id` breaks existing references. Similarly, changing an output from `string` to `object` can break downstream expressions.

When changing outputs:

- Locate and update callers consuming that output.
- Keep the old output during a transition period if compatibility is needed.
- Never reuse an old output name with a different meaning.
- Check dependent modules and root outputs.

Outputs are the module's API. Breaking changes must be versioned and accompanied by upgrade instructions.

### 7.3. Splitting modules and shifting resource ownership

When moving a resource from one module to another, clarify which module owns its lifecycle after refactoring. Never allow two modules to declare resources for the same remote object.

Splitting a module may require:

- Moving resource addresses via `moved` blocks or `state mv`.
- Updating inputs/outputs between the old and new modules.
- Converting direct resource references into module outputs.
- Checking the dependency graph after the split.
- Updating callers and pipelines consuming the module.

If a resource moves to a different state/backend, this is no longer a simple address change within the same state. A dedicated state migration plan across backends or state boundaries is needed; `moved` blocks only handle mappings within the appropriate state scope.

## 8. Managing count, for_each, and module instance changes

`count` and `for_each` instantiate multiple instances from a single block, so each instance's key determines its address.

### 8.1. Keeping keys stable

With `for_each`, use meaningful and stable keys:

```hcl
variable "services" {
  type = map(object({
    instance_type = string
  }))
  default = {
    api = {
      instance_type = "t3.small"
    }
    batch = {
      instance_type = "t3.medium"
    }
  }
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = each.value.instance_type
}
```

Generated addresses:

```text
aws_instance.service["api"]
aws_instance.service["batch"]
```

If the `api` key changes to `public-api`, Terraform treats it as a new address. You can map it using:

```hcl
moved {
  from = aws_instance.service["api"]
  to   = aws_instance.service["public-api"]
}
```

With many keys, each mapping must be declared explicitly. Before renaming keys, determine which keys represent stable identities versus display labels that may vary.

### 8.2. Changing module instances

`module` blocks can also use `for_each` or `count`:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"

  name = each.key
}
```

Resource addresses inside the module include the module instance key, for example:

```text
module.service["api"].aws_instance.app
```

Changing a module instance's key affects every resource inside it. If you only rename the key while still managing the same workload, map the corresponding module instance and review the plan for all child resources.

### 8.3. Intentional instance deletion

If a key or index is genuinely no longer needed, destroying the resource may be the desired outcome. Do not create `moved` blocks just to preserve every legacy resource. Distinguish between:

- Renaming or relocating while still managing the same object: requires address migration.
- Retiring a workload: planned `destroy` may be intentional.
- Moving a workload to another state: requires a dedicated ownership and state transfer plan.
- Creating a parallel new workload: requires a new address and new resource.

## 9. Controlled module refactoring workflow

A practical workflow reduces risk when changing module structure or resource addresses:

1. **Capture baseline:** verify backend, workspace, commit, and save a secure state backup.
2. **List current addresses:** run `terraform state list` to record resource addresses to move.
3. **Draft mappings:** build a `from`/`to` table for each resource or module instance.
4. **Separate config changes:** identify which edits only change addresses vs. which alter actual attributes.
5. **Choose migration method:** use `moved` blocks for refactorings expressible in code; use `state mv` for controlled direct state operations.
6. **Update module interface:** check inputs, outputs, provider mappings, and all callers.
7. **Review plan:** confirm `moved` actions, create/update/delete/replace operations, and the dependency graph.
8. **Verify post-move state:** confirm new addresses and provider IDs remain accurate.
9. **Roll out by environment:** validate in lower-risk environments first before expanding.
10. **Maintain compatibility rules:** keep `moved` blocks per your old-state and module-version support policy.

Do not run concurrent pipelines on the same state while performing migrations. State locking protects state writes when supported by the backend, yet teams must still coordinate change windows and avoid competing apply jobs.

## 10. Reading plans after refactoring

After updating configurations and mappings, generate a plan for review:

```shell
terraform plan -out=refactor.tfplan
terraform show -no-color refactor.tfplan
```

When using `moved` blocks, the plan reports resources moving from old addresses to new addresses. Reviewers should verify:

- `from` addresses match current state.
- `to` addresses match the refactored configuration.
- Resource IDs remain unchanged when the goal is preserving the existing object.
- No destroy/create actions occur outside the approved scope.
- Remaining updates or replacements have clear explanations.
- Outputs and callers still reference values accurately.
- No resources are lost from state or double-managed.

Verify state after migration:

```shell
terraform state list
terraform state show 'module.compute.aws_instance.app'
```

Never apply a plan simply because configuration passes validation. If the plan shows critical resources being unexpectedly replaced, halt review and fix mappings or configurations before deploying.

## 11. Example mapping table when splitting modules

Suppose a team moves several resources from the root module into separate modules. Mapping table before writing `moved` blocks:

| Old address | New address | Goal |
|---|---|---|
| `aws_vpc.main` | `module.network.aws_vpc.main` | Move VPC into `network` module |
| `aws_subnet.app` | `module.network.aws_subnet.app` | Move subnet into `network` module |
| `aws_security_group.app` | `module.compute.aws_security_group.app` | Move security group into `compute` module |
| `aws_instance.app` | `module.compute.aws_instance.app` | Move compute instance into `compute` module |

Once target resources exist in configuration, declare the mappings:

```hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}

moved {
  from = aws_subnet.app
  to   = module.network.aws_subnet.app
}

moved {
  from = aws_security_group.app
  to   = module.compute.aws_security_group.app
}

moved {
  from = aws_instance.app
  to   = module.compute.aws_instance.app
}
```

Each mapping must match the exact resource address. If an address uses `count` or `for_each`, the mapping must specify the corresponding instance index or key, unless moving the entire resource block as supported by Terraform.

After running `plan`, inspect individual mappings rather than only looking at total resource change counts. A single wrong mapping can cause replacement or prevent Terraform from locating the source resource.

## 12. Common errors during structural or address changes

| Symptom | Common cause | Resolution |
|---|---|---|
| Plan proposes create and destroy after resource rename | Missing mapping from old address to new address | Add `moved` block or run controlled `state mv` |
| Every resource in module treated as new | Module call rename altered module path | Move module instance using an appropriate `moved` block |
| Only some instances replaced after list change | `count` indices shifted by position | Identify each instance and map index/key |
| Module reports missing inputs after refactoring | Input contract renamed or modified without updating callers | Sync callers and control interface changes |
| Callers cannot read outputs | Output renamed or changed type | Update callers or retain compatible outputs during transition |
| `moved` block cannot find source | State lacks `from` address, wrong workspace, or already moved | Check `terraform state list` and backend/workspace |
| `moved` block points to invalid target | Wrong module path, resource name, or instance key | Cross-check addresses against target configuration |
| `state mv` succeeds yet plan still replaces | Actual resource attribute forces replacement | Analyze attribute diff and provider behavior |
| Two modules manage the same resource | Ownership was not cleanly transferred | Maintain a single managing address and verify state |
| Legacy module consumers fail to upgrade | `moved` rules removed too early | Retain `moved` blocks per compatibility policy |

## Checklist

- [ ] Verified correct backend, workspace, commit, and current state.
- [ ] Distinguished module path, resource type/name, and instance key.
- [ ] Identified changes that only reorganize `.tf` files vs. changes that alter addresses.
- [ ] Listed all source and target addresses.
- [ ] Checked impacts of renaming module calls or moving resources between modules.
- [ ] Evaluated changes to `count`, `for_each`, indices, and keys.
- [ ] Chosen `moved` blocks or `terraform state mv` appropriately.
- [ ] Avoided running both methods on the same mapping without checking current state.
- [ ] Backed up state before direct operations.
- [ ] Stopped or serialized concurrent Terraform runs.
- [ ] Verified input/output contracts and updated callers.
- [ ] Reviewed plan to confirm `moved` actions and remaining attribute diffs.
- [ ] Confirmed zero unintended destroy/create operations.
- [ ] Verified resource IDs and state ownership remain intact after refactoring.
- [ ] Retained `moved` blocks per module compatibility policy.

## References

- [Terraform Language: Refactoring](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
- [Terraform Language: Moved Blocks](https://developer.hashicorp.com/terraform/language/moved)
- [Terraform CLI: state mv](https://developer.hashicorp.com/terraform/cli/commands/state/mv)
- [Terraform CLI: state list](https://developer.hashicorp.com/terraform/cli/commands/state/list)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform Language: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
