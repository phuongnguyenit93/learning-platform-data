# Using moved Blocks to Record Resource Address Changes

In Terraform, a resource address is part of the identity Terraform uses to link configuration to a managed object in state. When renaming a resource, moving a resource into a child module, or renaming a module, the address in HCL can change even though the object in the cloud remains the same object. If Terraform does not know that the old and new addresses represent the same object, the plan may propose destroying the old resource and creating a new one.

The `moved` block lets you explicitly declare that a previous Terraform address has been moved to a new address. Terraform uses this information to update the binding in state before planning for the new configuration. As a result, source code reorganization can be carried out without forcing infrastructure to be replaced simply because a resource name or location changed.

This lesson covers Terraform address structure, `moved` block syntax, cases for renaming and moving resources/modules, handling `count` and `for_each`, the plan review workflow, and maintaining compatibility when publishing shared modules.

## 1. Terraform Addresses Identify a Resource's Location in Configuration

Terraform does not identify an object solely by the ID issued by the cloud provider. Terraform also manages a configuration address to know which resource block and which module instance the object belongs to.

For example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The address of this resource in the root module is:

```text
aws_instance.application
```

If the resource lives inside a module:

```hcl
module "compute" {
  source = "./modules/compute"
}
```

and the child module declares `aws_instance.server`, the full address takes the form:

```text
module.compute.aws_instance.server
```

When a module or resource uses `count`/`for_each`, the address also includes an instance key, for example:

```text
aws_instance.application[0]
aws_instance.application["api"]
module.compute["primary"].aws_instance.server
```

This address is the linking key between configuration and state. Renaming a block or changing its location can change the address even if the cloud ID does not change. This is why a mechanism to record moves is needed.

## 2. Why Are moved Blocks Needed?

Suppose a resource was originally named `aws_instance.web`, and then the team wants to rename it to `aws_instance.application` to standardize conventions:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

After refactoring:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

If you only rename it without providing move information, Terraform may interpret `aws_instance.web` as removed and `aws_instance.application` as a new resource. The plan could then show a destroy/create.

Add a `moved` block:

```hcl
moved {
  from = aws_instance.web
  to   = aws_instance.application
}
```

This block informs Terraform that the old address `aws_instance.web` is moved to `aws_instance.application`. Terraform updates the binding address in state and then proceeds to compare the new configuration against the existing object.

A `moved` block does not create a new resource in the cloud and does not itself modify the resource's attributes. It records an address change in Terraform state. The plan may still propose updates or replacements if HCL attributes actually changed.

## 3. Syntax and Terraform Version

Basic structure:

```hcl
moved {
  from = <old-address>
  to   = <new-address>
}
```

`from` and `to` are Terraform addresses, not quoted strings. They must be static addresses that Terraform can resolve when parsing configuration.

`moved` blocks have been supported since Terraform 1.1.0. A root module or published module using this block should declare an appropriate minimum version:

```hcl
terraform {
  required_version = ">= 1.1.0"
}
```

Do not put dynamic expressions, variables, or functions in `from`/`to`. A `moved` block is a static migration directive so Terraform can determine the relationship between old and new addresses before planning.

## 4. Renaming a Resource Within the Same Module

This is the simplest case. Initially:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}
```

After renaming the block:

```hcl
resource "aws_s3_bucket" "audit_logs" {
  bucket = var.logs_bucket_name
}

moved {
  from = aws_s3_bucket.logs
  to   = aws_s3_bucket.audit_logs
}
```

Terraform finds the old binding and moves it to the new address. If configuration attributes have not changed, the plan usually indicates the resource has moved and does not propose replacement just because the block name changed.

Renaming the block does not rename the bucket on AWS. The bucket name is a configuration attribute subject to the service's own rules. The `moved` block only handles the Terraform address.

## 5. Renaming a Module Call

A resource address includes the module call name. Therefore, renaming a module can also change the addresses of all resources inside that module.

Before refactoring:

```hcl
module "app" {
  source = "./modules/application"
}
```

After refactoring:

```hcl
module "application" {
  source = "./modules/application"
}

moved {
  from = module.app
  to   = module.application
}
```

Moving an entire module instance with a single `moved` block in the root module lets Terraform move child addresses along the new module path. You do not need to declare a separate block for each child resource when the intent is to move the whole module instance.

If the module call uses `count` or `for_each`, the module address also has an instance key. When moving an entire module collection, check the old/new addresses and the plan for each instance; if only some instances have their keys changed, declare specific mappings for those instances.

## 6. Moving a Resource from the Root Module Into a Child Module

As a large configuration is split into specialized modules, a resource may move from the root module into a child module. Initial example:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

After refactoring, the root module calls the compute module:

```hcl
module "compute" {
  source = "./modules/compute"

  ami_id        = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.api
  to   = module.compute.aws_instance.server
}
```

Inside the child module `modules/compute`, the resource is declared:

```hcl
resource "aws_instance" "server" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

The old address in the root module is moved to an address prefixed with `module.compute`. Terraform can continue managing the same cloud instance if the resource type and state data are compatible.

When doing this, check references to the old resource in outputs, policies, data flows, and other modules. Moving the state address does not automatically fix renamed HCL references.

## 7. Moving a Resource Between Child Modules

Another case is a resource currently inside an umbrella module that is later moved to a specialized module.

Example old address:

```text
module.platform.aws_db_instance.primary
```

New address:

```text
module.database.aws_db_instance.primary
```

In the root module, declare:

```hcl
moved {
  from = module.platform.aws_db_instance.primary
  to   = module.database.aws_db_instance.primary
}
```

The target module must be declared and contain the resource at the new address. Terraform uses the block in the root module to recognize the move between two module branches within the same configuration/state.

If the old and new modules are published as two independent modules for different teams, clearly determine where to place the migration block. The migration must be declared in a configuration that can see both the old address and the new address of the same state.

## 8. Moving Resources With count

Resources using `count` have integer-indexed instance addresses. For example:

```hcl
resource "aws_instance" "worker" {
  count         = length(var.worker_amis)
  ami           = var.worker_amis[count.index]
  instance_type = "t3.small"
}
```

The instance addresses look like:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

If renaming the resource block while keeping the same indexing scheme, you can declare a move for the whole resource:

```hcl
resource "aws_instance" "batch_worker" {
  count         = length(var.worker_amis)
  ami           = var.worker_amis[count.index]
  instance_type = "t3.small"
}

moved {
  from = aws_instance.worker
  to   = aws_instance.batch_worker
}
```

Terraform moves the instances from the old resource address to the corresponding new resource. If you only want to move a specific instance, you can use indexed addresses on both ends:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.batch_worker[0]
}
```

When changing the item count or order, do not assume the old index still represents the same server. Cross-reference each instance with its actual identity and check the plan to avoid misassigning state.

## 9. Converting from count to for_each

Converting from `count` to `for_each` generally gives more stable instance addresses because keys are meaningful rather than dependent on list position.

Before:

```hcl
resource "aws_instance" "worker" {
  count         = length(var.worker_amis)
  ami           = var.worker_amis[count.index]
  instance_type = "t3.small"
}
```

After:

```hcl
variable "workers" {
  type = map(string)
}

resource "aws_instance" "worker" {
  for_each      = var.workers
  ami           = each.value
  instance_type = "t3.small"
}
```

If the old instance at index 0 corresponds to worker key `api`, map it accurately:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["api"]
}
```

Repeat for the remaining instances, with keys reflecting the actual existing objects:

```hcl
moved {
  from = aws_instance.worker[1]
  to   = aws_instance.worker["scheduler"]
}
```

Do not infer keys solely from list order if the list could have changed. Build a lookup table mapping old indices to new keys based on stable attributes such as instance ID, role, or workload name. Each instance must be mapped exactly once.

## 10. Moving Instances When Changing for_each Keys

Resources using `for_each` have keyed instance addresses:

```text
aws_instance.service["frontend"]
aws_instance.service["backend"]
```

If the team changes the key from `frontend` to `web`, you can declare:

```hcl
moved {
  from = aws_instance.service["frontend"]
  to   = aws_instance.service["web"]
}
```

This block preserves the instance's binding when the key changes. Update all references using the old key, such as `aws_instance.service["frontend"].id`, to the new key.

If changing multiple keys, declare one block per mapping. `moved` blocks do not support loops to automatically generate migrations from maps; addresses must be written explicitly and remain reviewable.

Do not use a moved block with identical source and destination addresses or create conflicting mapping chains. A single destination address should not receive bindings from multiple source addresses simultaneously.

## 11. Changing Both Resource Address and Resource Type

Most refactors only rename or change the module path while keeping the resource type unchanged. Some advanced scenarios can move state between two different resource types, but only when the provider supports the corresponding state conversion mechanism and the Terraform/provider versions support it.

Do not assume you can arbitrarily convert `aws_instance` into another resource type simply by editing `from` and `to`. Before proceeding:

- Check Terraform and provider documentation on resource state moves.
- Confirm the two resource types can safely convert state.
- Read migration guides and version limitations.
- Create a state backup per backend procedures.
- Test in an environment with representative state and review the plan.

If the provider does not support conversion, design a different migration. You may need to create the new resource, migrate data or traffic, verify operation, and only then remove the old resource. Do not use moved blocks to mask an incompatible architectural change.

## 12. How Does Terraform Process moved Blocks During Plan?

When running plan, Terraform reads `moved` blocks and matches old addresses against new addresses in state. If it finds a binding at the source address, Terraform moves the binding to the destination address before computing remaining changes.

General workflow:

1. Read configuration and determine current resource/module addresses.
2. Locate state bindings matching old addresses declared in `from`.
3. Move bindings to `to` addresses if applicable.
4. Refresh and compare attributes against the new configuration.
5. Generate the plan for remaining attribute changes.

The plan may display notices that resources have moved from old addresses to new addresses. When refactoring only changes addresses, the goal is zero unintended destroy/create actions.

Moving bindings is a state operation; applying the approved plan records state under the new addresses. If the plan also includes attribute updates, those are separate changes that need review.

## 13. Safe Workflow for Using moved Blocks

A refactoring workflow can follow these steps:

1. Identify current addresses with `terraform state list` and cross-reference with HCL.
2. Record expected target addresses after refactoring.
3. Create a state backup per backend procedures before risky changes.
4. Move or rename the resource/module in HCL.
5. Add `moved` blocks mapping old addresses to new addresses.
6. Run `terraform fmt` and `terraform validate`.
7. Generate a plan and verify the moved notices.
8. Confirm no unintended destroy/create; inspect any other updates/replacements separately.
9. Review the pull request and approve per environment workflow.
10. Apply the approved plan and verify state after migration.
11. Verify outputs, dependencies, and application behavior.

Example observation commands:

```bash
terraform state list
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
terraform state list
```

Do not run `terraform state mv` simultaneously with a `moved` block for the same mapping. Choose one appropriate migration mechanism and avoid having two operations try to move the same binding.

## 14. Reading the Plan to Detect Incorrect Migrations

After adding `moved` blocks, do not just look for the keyword "moved" and conclude success. Check:

- Does the source address match the current state?
- Does the destination address match the new resource/module in HCL?
- Was the resource moved to the right instance key?
- Is any resource being destroyed or created due to a missing mapping?
- Is any resource being replaced due to changed configuration attributes?
- Have outputs and downstream references been updated?
- Does the plan affect anything outside the refactoring scope?

If Terraform reports the source address does not exist, the state may have already been moved, a different workspace may be selected, or the old address may be inaccurate. Check state and workspace before editing migration blocks.

If the destination address already holds another object in state, Terraform cannot arbitrarily overwrite the binding. Verify which object owns it and plan conflict resolution before continuing.

## 15. How Do moved Blocks and terraform state mv Differ?

Both approaches can change binding addresses in state, but they serve different workflows:

| Criterion | `moved` block | `terraform state mv` |
| --- | --- | --- |
| How declared | In HCL, reviewable with the pull request | CLI command run directly against state |
| Repeatability | Yes, any state using the configuration can apply the migration | Must be run separately for each state |
| Recorded in repository | Yes | Does not automatically create migration blocks |
| Best suited for | Controlled refactors, shared modules, multiple workspaces | Manual state operations or special migrations |
| Verification | Shown in plan before apply | Requires backup and verifying state after command |

Example CLI command:

```bash
terraform state mv \
  aws_instance.web \
  aws_instance.application
```

This command changes the state address immediately when run. In contrast, a `moved` block records the migration in configuration and Terraform processes it during the plan/apply workflow.

For reusable modules called by multiple teams, `moved` blocks are usually more convenient because the migration travels with the module version. For one-off operations on a specific state, `state mv` can be appropriate given backups, state locking, and an approval process.

## 16. Keeping moved Blocks to Support Older States

A `moved` block can be part of a module's upgrade contract. Suppose version 1 of a module uses `aws_instance.web`; version 2 renames it to `aws_instance.application` and adds a moved block.

Module users upgrading to version 2 with old state will have Terraform guide the address transition. If the module publisher deletes the moved block too early, users with un-upgraded state may get a destroy/create plan when moving to the new version.

Therefore:

- Keep moved blocks across subsequent module versions according to your compatibility policy.
- Only consider removing them once there is basis that supported states have gone through the migration.
- For public or shared modules, prefer retaining migration history long-term if maintenance cost is low.
- Clearly document which module version introduced the address change.
- Provide instructions if users skip multiple module versions.

Each root module/workspace has its own state. One team may have upgraded staging while production still has old state; keeping the moved block ensures production still has a migration path when upgraded later.

## 17. moved Blocks Do Not Replace Cross-Backend State Transfers

A `moved` block handles address changes within the state managed by the configuration. It does not automatically move state from one backend to another, merge two states, or transfer ownership between two independent Terraform systems.

If you need to move a resource from one state to another, use a separate migration workflow:

- Identify source state and destination state.
- Prevent pipelines or operators from writing to either state during the transfer.
- Back up both states.
- Transfer the binding using an appropriate tool/workflow, or import into the destination state and remove the binding from the source state in the designed order.
- Verify no two states manage the same object.
- Generate plans on both sides before continuing to apply.

Do not use `moved` blocks to solve moving a resource into an independent repository or backend that shares no common state.

## 18. Common Limitations and Errors

Watch out for these cases:

- `from` does not match an address present in state.
- `to` does not yet exist in the new configuration.
- Two source addresses point to the same destination.
- The destination address already has a binding to another object.
- Instance keys mapped incorrectly when converting `count` to `for_each`.
- The new module/resource has different attributes and the plan needs an update or replace.
- Module users are running a Terraform version older than 1.1.
- The migration was added to one root module while the actual plan runs in another root module.
- State was moved manually, yet a moved block still describes a mapping no longer valid for remaining states.

When encountering errors, inspect addresses and state first. Do not remove a resource from state or add `-target` just to make the plan error-free without understanding the cause.

## 19. Complete Refactoring Example: Renaming Both Resource and Module

Suppose the root module initially has:

```hcl
module "app" {
  source = "./modules/application"
}
```

Inside the application module:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

The team wants to rename the module to `application` and the resource to `server`. Configuration after refactoring:

```hcl
module "application" {
  source = "./modules/application"
}

moved {
  from = module.app
  to   = module.application
}
```

Inside the application module, the resource becomes:

```hcl
resource "aws_instance" "server" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

moved {
  from = aws_instance.web
  to   = aws_instance.server
}
```

In the root module, the first block moves the entire module instance from `module.app` to `module.application`. Inside the child module, the second block moves the resource address within the module from `aws_instance.web` to `aws_instance.server`.

Before applying, run a plan in the root module that uses this module. Verify all addresses moved, there are no unintended destroy/create actions, and module outputs remain properly used by the root module.

## 20. moved Block Review Checklist

- [ ] Old address identified from actual state.
- [ ] New address exists in HCL after refactoring.
- [ ] `from` and `to` are static, accurate addresses.
- [ ] Resource/module type and state transition capability are compatible.
- [ ] Instance keys are mapped accurately when using `count` or `for_each`.
- [ ] No conflicting mappings or multiple sources to one destination.
- [ ] State backup created per procedure before risky migrations.
- [ ] Plan shows the move as expected.
- [ ] No unintended destroy/create/replace.
- [ ] Any remaining updates/replacements are explained and reviewed.
- [ ] Outputs, references, and downstream dependencies are updated.
- [ ] Moved blocks are retained long enough to support old state in consumer workspaces/modules.
- [ ] CI runs against the right root module, Terraform version, and workspace.

## 21. Self-Check

1. Why can renaming a resource block cause Terraform to propose destroy/create?
2. What does a `moved` block declare via `from` and `to`?
3. Why does a `moved` block not change the resource's name or attributes in the cloud?
4. When can an entire module be moved with a single moved block?
5. What needs to be done when converting a resource from `count` to `for_each`?
6. Why should instance key mapping be based on actual identity rather than list order?
7. How do `moved` blocks and `terraform state mv` differ in review and application?
8. Why should shared modules retain migration blocks across multiple versions?
9. Can a `moved` block transfer state between two independent backends?
10. What signs in a plan indicate an incorrect migration?

Once able to answer these questions, learners can restructure Terraform configurations while maintaining links between old and new addresses, read plans to catch faulty migrations, and design refactoring workflows that are reviewable, repeatable, and compatible with older state.
