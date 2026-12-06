# Renaming and Moving Resources into Modules Without Recreating Infrastructure

As a Terraform configuration evolves, teams often need to rename resources for clarity, group related resources into modules, or restructure modules for reuse. These changes alter resource addresses in the Terraform configuration. If Terraform does not know that the old address and the new address represent the same object, the plan may propose destroying the old resource and creating a new one.

For servers, databases, networks, load balancers, or volumes serving live systems, unintended replacement can cause downtime, data loss, or unexpected costs. Terraform provides a declarative mechanism to migrate addresses using `moved` blocks; alternatively, `terraform state mv` can be used for certain manual migration workflows. Both update how Terraform identifies the object in state while leaving the remote infrastructure intact when the mapping is accurate.

This lab demonstrates renaming resources, moving a resource from the root module into a child module, renaming a module call, migrating instances using `count` or `for_each`, and verifying the plan does not recreate infrastructure. It also distinguishes address refactoring from real attribute changes, covers state backups, backend locking, and identifies when a separate migration workflow is needed.

## 1. Understanding Terraform Addresses and Infrastructure Identifiers

Terraform uses a resource address to identify an object in configuration and state. An address typically consists of:

- Module path, e.g., `module.application`.
- Resource mode/type, e.g., `aws_instance`.
- Local resource name, e.g., `web`.
- Instance key if the resource uses `count` or `for_each`.

Address examples:

| Address | Meaning |
| --- | --- |
| `aws_instance.web` | Single resource in the root module |
| `module.application.aws_instance.web` | `web` resource inside the `application` module |
| `aws_instance.worker[0]` | First instance of a resource using `count` |
| `aws_instance.worker["blue"]` | Instance keyed `blue` of a resource using `for_each` |
| `module.application.aws_instance.worker["blue"]` | `blue` instance inside the `application` module |

A Terraform address is an identifier within configuration/state. It is distinct from the remote object ID assigned by the cloud provider, such as an EC2 instance ID or database identifier. Changing a Terraform address does not mean renaming or recreating the remote object.

## 2. Why Can Renaming Produce Destroy/Create Proposals?

Terraform compares addresses in configuration against addresses stored in state. Suppose state holds `aws_instance.web`, while the new configuration declares only `aws_instance.frontend`. Without a migration directive, Terraform interprets this as:

- `aws_instance.web` is no longer in configuration, so destroy it.
- `aws_instance.frontend` is not yet in state, so create it.

Both addresses may describe the same intended server, but Terraform does not infer this merely from identical HCL attributes. You must explicitly declare the mapping from the old address to the new address.

With a `moved` block, the mapping is stored in configuration and Terraform transitions the state address before computing changes. For a pure address refactor, the plan reports the resource has moved without proposing create, update, or destroy actions.

## 3. Distinguishing Address Refactoring from Infrastructure Changes

Not every change accompanying a resource move is purely an address change.

| Change | Meaning | Potential Infrastructure Impact |
| --- | --- | --- |
| Rename local name `web` to `frontend` | Changes resource address | Remote object untouched if only renamed |
| Move `aws_instance.web` into `module.application` | Changes module path/address | Remote object untouched if mapped accurately |
| Rename module call `application` to `app` | Changes module path | Remote object untouched if equivalent |
| Change `ami`, `subnet`, or `instance_type` | Changes resource attributes | May update or replace per provider/schema |
| Change service `name` attribute | Changes remote attribute | May update or replace |
| Move resource to another account/region | Changes provider scope | Separate infrastructure migration, not a rename |

When refactoring, separate address changes from attribute changes. Combining multiple changes makes it hard in the plan to tell which resources stay untouched and which genuinely need updates.

## 4. Prerequisites

Before moving resources, confirm:

1. Correct Terraform working directory, backend, workspace, and account/region.
2. No other plan/apply is running on the same state.
3. Permissions to read state and inspect remote objects.
4. Exact current address of the resource.
5. Exact target address after refactoring.
6. Active provider/module versions and provider configuration reviewed.
7. A state backup or recoverable state version exists.
8. A review and handling plan if the plan proposes replacements.

Never perform a migration based solely on resource names in HCL. Verify the address in state and the live remote ID before making changes.

## 5. Inspecting Current Addresses in State

Common state read commands:

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.web
```

`terraform state list` lists all addresses managed by Terraform. `terraform state show` displays state attributes for an address, typically including the remote object ID. Compare that ID against the console/API or authoritative inventory to confirm the resource being moved is the live object.

State can contain secrets or sensitive data. Never paste raw state into public tickets, chat, or repositories. Extract only needed attributes and store backups in access-controlled storage.

## 6. Renaming a Resource Within the Same Module Using a `moved` Block

Suppose the old configuration declares:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

The team wants to rename the local resource to `frontend` to reflect its actual role. New configuration:

```hcl
resource "aws_instance" "frontend" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.web
  to   = aws_instance.frontend
}
```

A `moved` block is declared at the module level, within a scope that can see both addresses. It tells Terraform that state for `aws_instance.web` should now be recognized under `aws_instance.frontend`.

When the resource type and configuration are compatible, the plan displays migration information instead of treating it as a brand-new resource. If you also change the AMI, subnet, or another replacement-triggering attribute, the plan will still propose infrastructure changes; a `moved` block does not suppress attribute diffs.

## 7. Moving a Resource from the Root Module into a Child Module

This is a common refactor when grouping an application's resources into a reusable module.

**Configuration before refactoring in the root module:**

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

**Configuration after refactoring in the root module:**

```hcl
module "application" {
  source = "./modules/application"

  ami_id        = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.web
  to   = module.application.aws_instance.web
}
```

**Resource in `modules/application/main.tf`:**

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "subnet_id" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

The old address is `aws_instance.web`; the new address is `module.application.aws_instance.web`. The `moved` block in the root module declares the mapping between them. The new module must accept the required inputs and use a provider configuration compatible with the old resource.

## 8. Renaming a Module Call

The module call name is also part of the resource address. For example, old configuration:

```hcl
module "application" {
  source = "./modules/application"
}
```

After renaming the module call to `frontend`:

```hcl
module "frontend" {
  source = "./modules/application"
}

moved {
  from = module.application
  to   = module.frontend
}
```

Mapping the module address lets Terraform move all resources belonging to that module call into the new structure. Verify nested resources, outputs, module references, and any other modules referencing outputs of the renamed module.

Renaming a module call differs from changing a module's `source`. If you keep the same module address while changing the module source contents, Terraform compares resources at the existing address and may detect attribute changes. If the goal is simply moving resources to a new module call, declare the proper mapping.

## 9. Moving Resources Deeper into a Nested Module

A module may be reorganized into sub-modules. For example, an old resource:

`module.application.aws_instance.web`

is moved into a `compute` sub-module:

`module.application.module.compute.aws_instance.web`

In the root module, the mapping can be declared as:

```hcl
moved {
  from = module.application.aws_instance.web
  to   = module.application.module.compute.aws_instance.web
}
```

The `to` address must match the exact new module call and resource address. The child module must be declared inside the parent module with valid inputs/outputs and the proper provider. Inspect the graph and plan after moving, as adding module layers can alter dependencies expressed through inputs and outputs.

## 10. Moving Instances Using `count`

Resources using `count` have addresses with numeric indices:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

When moving these two instances into the `compute` module, map each instance address accordingly:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = module.compute.aws_instance.worker[0]
}

moved {
  from = aws_instance.worker[1]
  to   = module.compute.aws_instance.worker[1]
}
```

Each index represents a separate state instance. Do not map indices incorrectly if the input list order has changed. If simultaneously converting from `count` to `for_each`, explicitly map each index to its exact new key.

## 11. Converting from `count` to `for_each`

`count` identifies instances by index; `for_each` identifies them by key. Converting can make addresses more stable, but requires explicit mapping.

Example new resource:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    blue  = var.blue_subnet_id
    green = var.green_subnet_id
  }

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value
}

moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["blue"]
}

moved {
  from = aws_instance.worker[1]
  to   = aws_instance.worker["green"]
}
```

This mapping is valid only if the instance at index `0` truly corresponds to `blue` and index `1` corresponds to `green`. Confirm via state IDs, subnets, tags, or inventory before writing the mapping.

Do not rely on map order to guess relationships. For production, build an explicit mapping table (`old address → remote ID → new key → new address`) and review it before applying.

## 12. Moving `for_each` Instances into a Module

If a resource already uses stable keys, preserve those keys in the new address:

```hcl
moved {
  from = aws_instance.worker["blue"]
  to   = module.compute.aws_instance.worker["blue"]
}

moved {
  from = aws_instance.worker["green"]
  to   = module.compute.aws_instance.worker["green"]
}
```

If the new module also changes the resource name or key, the mapping must reflect both changes. For many instances, multiple `moved` blocks may be needed. Avoid keys depending on values only known after apply, as Terraform must resolve instance addresses during planning.

## 13. Retaining `moved` Blocks as Migration History

`moved` blocks are part of the configuration and evaluated during planning. They allow states still at older addresses to migrate to new addresses when upgrading configurations.

For internal root modules, teams should remove `moved` blocks only after every relevant workspace/state has upgraded and no longer needs support for old addresses. For shared modules published to multiple teams, retain `moved` blocks as migration history so consumers upgrading from older versions remain supported.

Do not delete `moved` blocks immediately after one workspace succeeds if other workspaces have not yet migrated. One workspace completing the move does not prove all other states have transitioned.

## 14. When to Use `terraform state mv`

`terraform state mv` moves addresses directly inside state. This command is useful when:

- Executing a one-time migration following a controlled runbook.
- Moving state objects in scenarios that cannot be expressed with `moved` blocks.
- Performing manual state operations with backups, locks, and peer review.

Example dry-run check:

```bash
terraform state mv -dry-run aws_instance.web module.application.aws_instance.web
```

Once source and destination are confirmed, execute the move:

```bash
terraform state mv -lock-timeout=5m aws_instance.web module.application.aws_instance.web
```

The command only updates the address Terraform uses to track the object in state. It does not call APIs to rename or recreate servers. However, if the destination mismatches the new configuration or the wrong source is chosen, subsequent plans can propose unexpected changes.

For routine refactors in version-controlled configurations, `moved` blocks are generally easier to review and repeat because the mapping lives alongside the code. `state mv` requires a dedicated operational procedure because it directly mutates state.

## 15. Backing Up State Before Migration

Before modifying state, store a secure backup. For backends supporting `state pull`, run:

```bash
terraform state pull > state-before-refactor.json
```

State can contain passwords, tokens, connection strings, and sensitive attributes even when marked `sensitive` in HCL. Store backups in an encrypted location with restricted access, defined retention, and never commit them to Git.

If using Terraform Cloud or a backend with state versioning, record the current state version and restore procedure per backend documentation. Do not assume all backends share the same restore behavior.

Before migrating, record:

- Active workspace and backend.
- State lineage/serial or state version.
- Old resource address.
- Remote object ID.
- New resource address.
- Provider configuration and region/account.
- Timestamp, operator, and change record.

## 16. `state mv` with Remote Backends and Locking

With remote backends, Terraform locks state during supported operations. Keep locking enabled during migrations and set an appropriate `-lock-timeout` if state may be busy.

Never run any of the following concurrently on the same state:

- `terraform apply`.
- `terraform state mv`.
- `terraform state rm`.
- `terraform import` or other state-writing operations.
- Another pipeline modifying the same workspace.

If a backend does not support locking, coordinate manually so only one operator or pipeline writes state at a time. Never bypass locks to rush a migration.

## 17. Moving Resources Between Two Separate States

`moved` blocks move addresses within a single state. They cannot transfer resources across two independent backends or workspaces.

Moving ownership from state A to state B is a separate state migration:

1. Freeze changes on both states.
2. Confirm the remote object ID and current owner.
3. Back up both state A and state B.
4. Select the transfer method supported by your backend and Terraform version.
5. Ensure the object is never managed concurrently by both states.
6. Verify the object appears exactly once in the target state.
7. Verify the source state no longer manages that object.
8. Generate plans in both states to confirm no unexpected create/destroy actions.

Depending on the backend, the procedure may involve supported state migration features, state file moves, or importing into the target state followed by removing the address from the source state once verified. Do not apply a single command mechanically across all backends. Maintain backups and locking on both states.

Never run `terraform state rm` on the source state before confirming the target state recognizes the object accurately. Doing so can cause the next apply in either state to create duplicates or leave the object unowned.

## 18. Distinguishing Move from Import

Move applies when Terraform already manages the object in state and the team wants to change its address to match a refactored configuration.

Import applies when the remote object exists but is not yet managed at the target Terraform address in state.

Example `import` block:

```hcl
import {
  to = module.application.aws_instance.web
  id = "i-0123456789abcdef0"
}
```

Do not use `import` as a substitute for a `moved` block when the resource already exists under an old address in state. Importing an already-managed object into another address can create duplicate tracking across addresses or states. When an object is already in state, use `moved` blocks or an appropriate state migration workflow.

## 19. Keeping Provider Configuration Compatible

Resources in a child module use the provider configuration passed from the root module or default provider per Terraform rules. When moving resources into a module:

- Keep the same cloud account, subscription/project, and region.
- Check provider aliases if the resource previously used an alias.
- Pass providers explicitly via the `providers` map when a module expects an alias.
- Keep provider sources and versions compatible.
- Run `terraform init` when module or provider dependencies change as required.
- Do not remove old provider configurations while state still contains resources bound to them.

Example passing a provider alias:

```hcl
provider "aws" {
  alias  = "workload"
  region = var.workload_region
}

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws.workload
  }
}
```

The child module must declare corresponding provider requirements. Moving a resource address does not guarantee it stays in the same account/region if provider mappings change. Verify provider context before applying.

## 20. Keeping Outputs and Dependency Contracts Stable

When moving resources into a module, other modules or root outputs that previously referenced the old resource directly must be updated. Rather than letting callers couple tightly to internal addresses, modules should expose meaningful outputs:

```hcl
output "instance_id" {
  description = "ID of the application instance"
  value       = aws_instance.web.id
}

output "private_ip" {
  description = "Private IP address of the instance"
  value       = aws_instance.web.private_ip
}
```

Root module usage:

```hcl
module "application" {
  source = "./modules/application"
}

output "application_instance_id" {
  value = module.application.instance_id
}
```

A stable output contract minimizes caller coupling to internal module resource layout. When refactoring, check every reference, output, `depends_on`, data source, and related module input.

## 21. Inspecting the Plan After Adding `moved` Blocks

After updating the configuration and `moved` blocks, generate and save a plan:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

For an address-only refactor, the plan typically shows a migration line such as:

```text
# aws_instance.web has moved to module.application.aws_instance.web
```

If no other attributes changed, the expected summary is:

```text
Plan: 0 to add, 0 to change, 0 to destroy.
```

This is the expected result for an address-only refactor. If the plan shows `-/+` (destroy and then create), `+`, or `-` on the resource being moved, stop and investigate. Never apply simply because a `moved` block was added.

Even a plan showing `0 to add, 0 to change, 0 to destroy` must be reviewed in full along with the migration messages. If attribute changes are intentionally included in the same commit, separate or explain them explicitly.

## 22. Plan Warning Signs That Require Investigation

| Warning Sign | Possible Cause | What to Check |
| --- | --- | --- |
| Old resource destroyed and new resource created | Missing `moved` mapping or wrong address | Compare `from`/`to` against `state list` and configuration |
| Plan reports source address not found | State already moved or source address typo | Re-read state and verify workspace |
| Plan proposes replacement | Immutable attribute changed | Compare AMI, subnet, region, provider, and schema |
| New module/resource shows many unknowns | Deferred input/output or data source | Inspect dependencies and input values |
| Provider configuration error | Missing provider alias or `required_providers` | Check provider mapping and module declarations |
| Some workspaces still propose destroy/create | Those workspaces have not yet migrated mapping/state | Inspect each state individually |

If you cannot explain every destroy or create operation, do not proceed to apply. Return to configuration, state backups, and mappings to find the discrepancy.

## 23. Applying and Verifying After Migration

Once the plan is reviewed and shows no unintended infrastructure changes, apply the exact saved plan:

```bash
terraform apply tfplan
```

After applying:

1. Run `terraform state list` and confirm the new address exists.
2. Run `terraform state show` on the new address.
3. Confirm the remote ID is unchanged.
4. Confirm the old address is no longer in state.
5. Check root module outputs.
6. Run a new plan to confirm a stable state.
7. Check service health from an operational perspective if workload-facing.

Ideally, the subsequent plan proposes no further migrations or unexpected changes. If state moved yet outputs or dependencies are wrong, fix the configuration via a controlled new plan; never blindly roll back state by overwriting with an old backup.

## 24. Handling Multiple Workspaces and Environments

A single root module may serve multiple workspaces or backend states. `moved` blocks live in the shared configuration, while each state performs its migration when `plan`/`apply` runs on that workspace.

Rollout workflow:

1. Test migration in the development workspace.
2. Confirm the plan neither creates nor destroys resources.
3. Apply and verify remote IDs.
4. Repeat in staging.
5. Review production state separately and check backups/locks.
6. Apply production in an appropriate change window.
7. Track any remaining workspaces still on old addresses.

Do not delete `moved` blocks just because development succeeded. Each workspace maintains its own state and may still be at an older address.

## 25. Handling Diffs Remaining After Using `state mv`

If you moved a state address manually yet the next plan still shows a diff:

- Stop applying.
- Inspect state at the new address.
- Verify remote ID and provider context.
- Compare the new configuration against live attributes.
- Determine whether the diff is a valid update, replacement, or mapping mistake.
- Restore from state backup/version only after pinpointing what needs recovery and ensuring newer changes won't be overwritten.

Never run `state mv` in reverse just to hide a diff. Moving backward only alters the state address; it does not fix mismatches between HCL and the remote object.

## 26. Common Anti-Patterns

| Anti-Pattern | Risk | Better Practice |
| --- | --- | --- |
| Renaming a resource without a `moved` mapping | Terraform may propose destroy/create | Use `moved` blocks or controlled state migration |
| Modifying multiple attributes while moving into a module | Hard to separate refactor from infra changes | Separate address migration from functional changes |
| Running `state rm` then applying to rename | Object loses owner and risks duplicate creation | Use `moved` blocks or `state mv` |
| Guessing `count` index mappings | Risk of binding state to the wrong instance | Cross-check remote IDs and map each instance |
| Changing provider aliases during module move unchecked | May target wrong account/region | Pass providers explicitly and verify context |
| Deleting `moved` blocks after one workspace | Other workspaces may remain unmigrated | Wait until all dependent states upgrade |
| Applying unexplained destroy/create plans | Risk of downtime or data loss | Stop and investigate the plan |
| Moving between two states with `moved` blocks | Mechanism does not cross state boundaries | Use a cross-state migration procedure |

## 27. Comprehensive Hands-On Lab

Suppose a root module manages an EC2 instance at `aws_instance.web`. The team wants to move the resource into the `application` module and rename it to `frontend`, while keeping the running instance untouched.

**Requirements:**

1. Record workspace, backend, current address, and remote instance ID.
2. Back up state per backend policy.
3. Create the child module `modules/application`.
4. Move the resource block into the child module and rename its local name to `frontend`.
5. Pass required inputs such as AMI ID, instance type, and subnet ID.
6. Add a `moved` mapping from `aws_instance.web` to `module.application.aws_instance.frontend`.
7. Update root module outputs and references.
8. Generate a plan and confirm the resource moves with no replacement.
9. Apply the saved plan in a test environment.
10. Confirm the new address retains the exact remote instance ID.
11. Generate another plan and confirm no unexpected changes.
12. Repeat per workspace after review.

Core mapping:

```hcl
module "application" {
  source        = "./modules/application"
  ami_id        = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.web
  to   = module.application.aws_instance.frontend
}
```

Expected outcome: state records the resource at its new address; the remote instance ID is unchanged; the plan proposes neither creating nor deleting the instance; outputs and callers continue working.

## 28. Pre- and Post-Migration Checklist

**Before Refactoring**

- [ ] Confirmed backend, workspace, account, and region.
- [ ] Recorded old addresses and remote object IDs.
- [ ] Backed up state or identified a recoverable state version.
- [ ] Confirmed no other plan/apply is writing to the same state.
- [ ] Prepared target addresses and new resources/modules.
- [ ] Checked provider configuration and module requirements.
- [ ] Built explicit mappings for every `count` or `for_each` instance.

**During Refactoring**

- [ ] Changed only structure/addresses within the defined scope.
- [ ] `moved` blocks specify exact `from` and `to`.
- [ ] New modules receive all needed inputs and providers.
- [ ] Caller outputs and references are updated.
- [ ] Did not inadvertently change attributes forcing replacement.

**Before Applying**

- [ ] Plan shows exact address migrations.
- [ ] No unexpected destroy/create actions.
- [ ] Every attribute diff is explained.
- [ ] Saved plan matches the exact reviewed workspace and state.
- [ ] Environment-appropriate approvals obtained.

**After Applying**

- [ ] New address appears in state.
- [ ] Old address is gone from state.
- [ ] Remote object ID is unchanged.
- [ ] Outputs and callers work.
- [ ] Subsequent plan is stable.
- [ ] All affected workspaces migrated or have a clear rollout plan.

## 29. Self-Check Questions

1. How does a resource address differ from a remote object ID?
2. Why can renaming a local resource cause Terraform to propose destroy/create?
3. Where is a `moved` block declared and which addresses does it require?
4. How do you move a resource from the root module into a child module?
5. When renaming a module call, how do addresses of resources inside it change?
6. Why does converting `count` to `for_each` require per-instance mapping?
7. How does `terraform state mv` differ operationally from `moved` blocks?
8. Why are state backups and locking required before migration?
9. When is a cross-state migration workflow needed instead of `moved` blocks?
10. In what situation does `import` differ from `move`?
11. Which warning signs in a plan require stopping before apply?
12. How do you verify a resource was not recreated after refactoring?

By completing this lab, learners can restructure Terraform configurations safely, preserve remote infrastructure identities, verify state migrations via plans, and prevent downtime caused by Terraform mistaking an existing resource for a new one.
