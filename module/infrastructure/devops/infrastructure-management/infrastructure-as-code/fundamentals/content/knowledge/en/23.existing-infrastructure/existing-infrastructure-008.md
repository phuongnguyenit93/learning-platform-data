# Preserving Data and Resource Identity When Refactoring Configuration

An IaC system often starts with a few resources in one directory and later grows across multiple modules, environments, and responsible teams. As code scales, teams may need to rename resources, move resources into modules, change instance creation from `count` to `for_each`, or split configurations into foundational and workload layers.

For existing infrastructure, structural code changes must be handled carefully. Terraform does not merely read resource names in files; it also uses resource addresses in state to link configuration to real objects in the cloud. If an address changes without moving state correspondingly, Terraform may think the old resource was removed and a new resource must be created. For databases, buckets, volumes, or critical network addresses, that action can cause downtime, incur extra cost, or result in data loss.

The goal of safe refactoring is **changing organization and management addresses in code while preserving the identity of real resources and stored data**. This article focuses on planning address moves, using `moved` blocks or `state mv`, adopting existing resources, and verifying plans before applying.

## 1. Resource Addresses Differ from Real Resource Identities

In Terraform, a resource address identifies the logical location of a resource in configuration and state. For example:

~~~hcl
resource "aws_db_instance" "primary" {
  identifier        = "payments-prod"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100
  username          = var.db_username
  password          = var.db_password
}
~~~

The logical address is **`aws_db_instance.primary`**. Meanwhile, the actual database has an AWS-managed identifier, such as a DB instance identifier, ARN, or other IDs depending on the resource.

Distinguish:

- **Resource address:** logical name in Terraform configuration, which can change during refactoring.
- **Remote identity:** ID, ARN, name, or identifier used by the provider/cloud to recognize the real object.
- **State binding:** link in state between the resource address and the remote identity.
- **Resource attributes:** configurable or computed attributes read/written by the provider.

Changing the logical address does not necessarily require changing the real object. If the state binding is moved properly and configuration attributes remain compatible, Terraform can continue managing the exact same database or bucket.

Conversely, if the new resource address is not linked to the old object, Terraform may propose creating a new resource and deleting the old one. This is why inspecting state and plans before refactoring is essential.

## 2. Why Can Refactoring Cause Create/Destroy Actions?

Terraform identifies resources to manage by addresses in configuration and state. Suppose code previously had:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-payments-logs"
}
~~~

Later, the team renames it to:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-payments-logs"
}
~~~

If you rename the block without moving state, Terraform sees:

- Old address missing from configuration: the old resource must be destroyed.
- New address absent from state: a new resource must be created.

The bucket name may already exist, causing creation to fail; or a plan may propose replacement depending on resource type and provider. For databases, replacement can impact data and endpoints.

In pure refactoring, the goal is for Terraform to recognize the new address as the exact object previously managed at the old address. Terraform supports two primary mechanisms: **`moved` blocks** in configuration and the **`terraform state mv`** command.

## 3. Inventorying Before Making Changes

Before altering structure, determine which resources are managed by state and their dependencies.

Useful read-only commands:

~~~bash
terraform workspace show
terraform state list
terraform state show aws_db_instance.primary
terraform plan -refresh-only
~~~

- **`terraform workspace show`** confirms the current workspace.
- **`terraform state list`** lists resource addresses in state.
- **`terraform state show`** displays the binding and attributes of a resource.
- **`terraform plan -refresh-only`** inspects differences between state and the state read from the provider.

A `refresh-only` plan is a drift-diagnosis step. If a resource was modified out-of-band, identify and resolve that difference first or separate it from refactoring. Do not combine address changes with behavioral changes without reason.

Record:

- Backend, state key, and workspace.
- Current resource address.
- Real remote ID or identifying name.
- Provider and alias in use.
- Dependent modules and resources.
- Attributes capable of triggering replacement.
- Data or services impacted if the resource is replaced.
- Other pipelines or teams operating on state.

## 4. Backing Up State Before Refactoring

State may contain IDs, internal configuration, and sensitive data. Before state move operations, ensure a recoverable backup exists and protect it as a sensitive asset.

With Terraform, you can export a copy of state:

~~~bash
terraform state pull > state-before-refactor.json
~~~

Store the file in a controlled location, restrict read access, and delete according to retention policies. Never commit state files to Git or send them over unprotected channels.

If the backend supports versioning, locking, and recovery, verify those features are active. Backups must be tied to the workspace/state key, timestamp, commit, and operator. Do not rely solely on old local state copies, which may be out of sync with the remote backend.

Before making changes, halt or coordinate other pipelines capable of applying to the same state. State locking protects concurrent writes within the backend's scope; it does not replace coordinating configuration changes and deployment plans.

## 5. Using `moved` Blocks for Reviewable Address Changes

A `moved` block declares that a resource or module has relocated from an old address to a new address. Terraform uses that information to update addresses in state during planning and applying.

Example resource rename:

~~~hcl
moved {
  from = aws_s3_bucket.logs
  to   = aws_s3_bucket.application_logs
}

resource "aws_s3_bucket" "application_logs" {
  bucket = "company-payments-logs"
}
~~~

When Terraform reads the configuration, the `moved` block indicates that the new address continues to represent the object previously managed at the old address. If configuration attributes are unchanged and no drift exists, the plan typically shows the resource as moved rather than destroyed and recreated.

`moved` blocks work well for changes stored in a repository and reviewed inside a pull request. They also help others update their states consistently when applying the new configuration version.

For shared modules, retain necessary `moved` blocks in module versions long enough for states running older versions to migrate. Remove move rules only when a compatibility plan is in place and supported consumers have moved to the new addresses.

`moved` blocks are supported from Terraform 1.1 onward. Confirm the Terraform/OpenTofu version and capabilities of your environment before applying.

## 6. Moving Resources into a Module

A common change is moving a resource from the root module into a dedicated module for reuse.

Before refactoring:

~~~hcl
resource "aws_security_group" "app" {
  name   = "payments-app"
  vpc_id = var.vpc_id
}
~~~

After refactoring, the resource resides in the `compute` module:

~~~hcl
module "compute" {
  source = "./modules/compute"

  vpc_id = var.vpc_id
}
~~~

Inside the module, the resource gets a new address:

~~~text
module.compute.aws_security_group.app
~~~

You can declare the move in the root module:

~~~hcl
moved {
  from = aws_security_group.app
  to   = module.compute.aws_security_group.app
}
~~~

When planning, Terraform updates the binding from the root address to the module address without creating a new security group, provided the resource type and configuration are compatible.

If the module requires a provider alias, pass the exact provider via the module's `providers` attribute. Switching modules while inadvertently changing provider, account, or region can cause resources to be read or managed in another scope. Verify provider configuration alongside move addresses.

## 7. Renaming or Moving Entire Modules

Module names can be restructured when reorganizing a root configuration.

For example, the old module:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Is renamed to:

~~~hcl
module "platform_network" {
  source = "./modules/network"
}
~~~

Declaration:

~~~hcl
moved {
  from = module.network
  to   = module.platform_network
}
~~~

Terraform moves child addresses under the module to the new module address when moves are supported. Inspect the plan to verify all child resources are recognized accurately.

When changing module `source` simultaneously with changing its address, verify whether the new module still declares matching resources, providers, attributes, and dependencies. It is best to separate structural changes from functional changes so it is easy to isolate causes if a plan proposes replacement.

## 8. Converting from `count` to `for_each` with Stable Keys

A frequent refactor is converting from an indexed list to a map with logical keys.

Old configuration:

~~~hcl
resource "aws_instance" "app" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

State contains addresses:

~~~text
aws_instance.app[0]
aws_instance.app[1]
~~~

New configuration:

~~~hcl
locals {
  app_instances = {
    web = {
      instance_type = "t3.small"
    }
    worker = {
      instance_type = "t3.medium"
    }
  }
}

resource "aws_instance" "app" {
  for_each = local.app_instances

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
~~~

New addresses use keys:

~~~text
aws_instance.app["web"]
aws_instance.app["worker"]
~~~

If the instance at index 0 was previously the `web` machine, you can declare:

~~~hcl
moved {
  from = aws_instance.app[0]
  to   = aws_instance.app["web"]
}

moved {
  from = aws_instance.app[1]
  to   = aws_instance.app["worker"]
}
~~~

`for_each` keys should be stable and meaningful, such as `web`, `worker`, or service names. Avoid deriving keys from IDs known only after apply, timestamps, or order-sensitive list data. If a key changes, Terraform treats it as a different address and proposes creating/deleting the resource.

Before moving, create a mapping table linking each old index to its new key. Never infer strictly from list order if that order may have shifted across deployments.

## 9. When to Use `terraform state mv`?

`moved` blocks are a good choice when you want to record address moves directly in code. The **`terraform state mv`** command is useful for direct state operations—such as in controlled migration workflows or when tool versions do not support `moved` blocks.

Example renaming a resource address within the same state:

~~~bash
terraform state mv \
  aws_s3_bucket.logs \
  aws_s3_bucket.application_logs
~~~

Example moving an address into a module:

~~~bash
terraform state mv \
  aws_security_group.app \
  module.compute.aws_security_group.app
~~~

This command changes binding addresses in state; it makes no API calls to rename or recreate cloud resources. Nevertheless, it is a state-writing operation requiring backups, locking, the exact workspace, and pipeline coordination.

Do not use both `moved` blocks and `state mv` for the same move without understanding the execution order and state after each step. Choose one explicit mechanism, then run `plan` to verify.

## 10. Changing Directory Structure Does Not Necessarily Change Resources

Moving Terraform files across directories can change which root module a pipeline invokes, even if resource blocks stay identical. If a new directory becomes a distinct root module, Terraform may use a different backend/state or different resource addresses.

Distinguish:

- Moving files within the same root module: generally does not alter resource addresses.
- Moving resources into a child module: addresses change, requiring `moved` blocks or `state mv`.
- Switching root modules/backends: may alter state scope and deployment workflows.
- Switching workspaces or state keys: does not automatically move resource bindings.
- Changing provider/account/region: can make the same address reference a different environment.

Do not treat moving folders as purely a filesystem change. Verify working directories, backend configs, workspaces, providers, and pipeline commands after restructuring.

## 11. Adopting Existing Resources via Import

Not all infrastructure was created by Terraform. A bucket, database, or network may have been created manually or by another tool and now needs to be brought under management.

Importing links an existing object to a resource address in state. Importing does not automatically create complete configuration and does not guarantee subsequent plans will leave the resource untouched.

Example using an `import` block:

~~~hcl
import {
  to = aws_s3_bucket.logs
  id = "company-payments-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "company-payments-logs"
}
~~~

`import` blocks are supported from Terraform 1.5 onward. The `terraform import` command can also be used in suitable workflows:

~~~bash
terraform import aws_s3_bucket.logs company-payments-logs
~~~

After importing, complete configuration to reflect desired attributes and run `plan`. The provider may read computed attributes, defaults, or current configurations that differ from what code declares. A plan may propose updates or replacements if configuration does not match.

Do not apply immediately just because import succeeded. Carefully inspect the plan, confirm the remote identity, and ensure planned changes match adoption goals.

## 12. Distinguishing `import`, `state mv`, and `state rm`

These operations have distinct meanings:

| Operation | What Changes? | Real Cloud Resource |
|---|---|---|
| `moved` block | Declares old address moved to new address | Does not create/delete resources |
| `terraform state mv` | Moves binding between two addresses in state | Does not create/delete resources |
| `import` | Creates binding from Terraform address to existing resource | Does not create new resources |
| `terraform state rm` | Removes binding from state | Does not delete real resources |

**`terraform state rm`** is not a command for deleting cloud resources. It instructs Terraform to stop managing that binding in state. If the resource block remains in configuration, a subsequent plan will propose creating a new resource. If the old resource still exists, conflicts or duplicates can occur.

Use `state rm` only when the intent is transferring management or unmanaging a resource, with a clear plan to adopt it elsewhere or handle the resource explicitly. Never use it as a workaround for fixing destroy/create plans caused by refactoring.

## 13. Splitting or Moving Resources Across States

Splitting a root configuration into multiple states helps delegate permissions and reduce blast radius, but it is a more sensitive operational change than moving resources within one state.

For instance, one state previously managed networking, databases, and compute; later the team wants the data foundation in its own state and workloads in another.

Plan carefully:

1. Identify which resources move to the new state.
2. Halt pipelines capable of applying to the involved states.
3. Back up both source and target states.
4. Identify the binding-transfer mechanism supported for your backend and version.
5. If using an import/adoption workflow, bring bindings into the target state and check the target plan while both pipelines remain locked.
6. After confirming the target state holds the exact remote identity, remove bindings from the source state using an appropriate workflow; simultaneously update source configuration so it no longer declares those resources.
7. Throughout the transition, prevent both states from running apply against the resources. Prevent the source plan from recreating resources after bindings move.
8. Complete configurations and output interfaces between states.
9. Run plans on both sides and confirm no unexpected create/destroy actions.
10. Re-enable pipelines only after ownership is clear.
11. Save backups and handover evidence.

Do not assume ordinary `state mv` can transfer directly between every remote backend. Capabilities depend on backend, version, and migration workflows. Follow documentation for your specific backend; never manually edit state JSON without specialized recovery and verification procedures.

## 14. Preserving Data and Identifying Attributes

When refactoring stateful resources, identify which attributes can cause the provider to replace the resource.

Attributes to watch closely by resource type:

- Database identifier, engine, storage, and encryption key.
- Bucket name, region, versioning, and ownership controls.
- Volume ID, availability zone, filesystem, and attachment.
- Network ID, subnet CIDR, routes, and address allocations.
- KMS key ARN and policies.
- PersistentVolume, claim, and reclaim policy.
- DNS names or endpoints consumed by applications.

Provider schemas determine which attributes update in-place and which force replacement. Never guess from attribute names. Inspect plans and provider docs for your exact version.

For databases or storage, verify backups, snapshots, retention, and restore capability before any change capable of replacing or deleting them. Preserving a resource address does not guarantee data safety if a configuration attribute still forces resource replacement.

### Separating Refactoring from Behavioral Changes

If you simultaneously rename a resource, change instance type, swap encryption keys, and resize storage, the plan becomes harder to review. Execute in separate steps:

1. Move addresses while keeping attributes unchanged.
2. Review the plan and confirm zero replacements.
3. Merge/apply the refactor.
4. Execute attribute changes in a separate pull request with impact assessment.

This separates state structural changes from actual cloud changes.

## 15. Using Plans as Verification Evidence

After adding `moved` blocks or running `state mv`, generate a plan:

~~~bash
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
~~~

For a pure refactor, the expectation is that Terraform recognizes the moved resources and proposes neither creating new ones nor deleting existing ones. The plan may display notices that a resource has moved along with old and new addresses.

Inspect each resource, specifically:

- Are there any `create` actions?
- Are there any `destroy` actions?
- Are there any `replace` actions?
- Which resources were moved in address?
- Do remote IDs remain identical to pre-refactor values?
- Did any provider or region change?
- Is there unintended drift or attribute updates?
- Were any data sources or dependencies altered?

A plan with zero creates/destroys is a good sign for a pure refactor, yet you must still inspect updates and verify real state. If a plan shows replacements, stop and find the cause before applying.

Once reviewed, apply the exact saved plan per the environment's CI/CD workflow. If state changes invalidate the saved plan, generate a new plan and re-review.

## 16. Moving Resources with Dependencies

Resources typically form a dependency graph. For example, instances reference subnets, security groups, and IAM roles; applications reference database endpoints. When moving resources into modules, preserve dependencies and pass appropriate outputs/inputs.

A module refactor may require:

- Placing related resources in the same module if they share a lifecycle.
- Exposing required outputs.
- Accepting inputs from foundational modules.
- Passing accurate provider aliases.
- Preserving the dependency graph.
- Avoiding circular dependencies between modules.
- Checking resources referenced via data sources or remote state.

For example:

~~~hcl
module "network" {
  source = "./modules/network"
}

module "compute" {
  source = "./modules/compute"

  subnet_id         = module.network.private_subnet_id
  security_group_id = module.network.app_security_group_id
}
~~~

When restructuring the `network` module, ensure outputs still represent the exact same subnet and security group. Accidentally creating a new network instead of moving the old network can silently point compute to a different environment even though output names match.

## 17. Providers, Aliases, and Accounts Must Stay Accurate

Identical resource addresses across two provider configurations do not necessarily point to the same place. Providers may differ by account, region, endpoint, or credentials.

Example module using a provider alias:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

module "data" {
  source = "./modules/data"

  providers = {
    aws = aws.primary
  }
}
~~~

When moving modules or resources, check provider mappings and aliases. If a resource becomes managed by a different provider, Terraform may read the wrong account/region or fail during refresh.

Never use the same resource address to silently switch between two accounts. Moving resources across accounts/regions is typically an actual migration involving snapshots, copying, importing, and cutover; it differs from address refactoring within a single state.

## 18. Step-by-Step Safe Refactoring Workflow

A general workflow:

1. **Confirm scope:** workspace, backend, account, region, and commit.
2. **Inventory:** list resource addresses, remote IDs, providers, and dependencies.
3. **Check drift:** run a `refresh-only` plan and resolve intentional differences.
4. **Back up state:** save a secure backup and verify recoverability.
5. **Freeze concurrent applies:** coordinate pipelines and locking.
6. **Choose move mechanism:** `moved` blocks or `state mv`; use `import` for existing resources lacking bindings.
7. **Keep configuration equivalent:** do not alter replacement-triggering attributes during the refactor step.
8. **Generate plan:** inspect moved addresses, creates, updates, replaces, and destroys.
9. **Review data:** verify databases, buckets, volumes, keys, and backups.
10. **Apply exact plan:** follow appropriate pipelines and approvals.
11. **Verify post-apply:** `state list`, remote IDs, health, and application connectivity.
12. **Update documentation:** record new addresses, ownership, and operational workflows.

~~~mermaid
flowchart TD
    A["Inventory state and remote identities"] --> B["Back up state and lock concurrent changes"]
    B --> C["Choose moved block / state mv / import"]
    C --> D["Refactor code, keeping attributes unchanged"]
    D --> E["Generate and review plan"]
    E --> F{"Any unexpected create/destroy/replace?"}
    F -->|Yes| G["Stop, investigate, and fix plan"]
    G --> D
    F -->|No| H["Apply saved plan"]
    H --> I["Verify state, remote IDs, and data"]
    I --> J["Update ownership and documentation"]
~~~

## 19. Common Mistakes

**Merely renaming the resource block.** Terraform may treat the old address as deleted and the new address as needing creation. Use `moved` blocks or `state mv` to preserve bindings.

**Confusing resource address with remote ID.** Changing a logical name does not require changing the real resource. Record remote identities before and after refactoring.

**Converting `count` to `for_each` without mapping indices.** Terraform may recreate/delete instances due to new keys. Build a mapping table and use stable keys.

**Assuming a new module inherits old state.** Moving resources into a module changes addresses. Use `moved` blocks or `state mv`.

**Using `state rm` to fix plans.** `state rm` removes only the binding, not the cloud resource. Without an adoption/ownership workflow, Terraform may create duplicate resources or lose management.

**Importing without completing configuration.** Importing links only the resource. Subsequent plans may modify or replace it if configuration mismatches.

**Refactoring concurrently with major attribute changes.** Makes it hard to isolate whether creates/destroys come from moves or functional edits. Split into separate steps.

**Overlooking provider aliases or workspaces.** Resources may be read from a different account/region. Verify backend, workspace, and provider before planning.

**Skipping state backups or failing to pause other pipelines.** State operations can conflict with other applies or become hard to recover. Back up and coordinate locking beforehand.

**Checking only the plan summary.** A summary line can hide a database replacement or encryption change. Inspect every critical resource.

**Treating `prevent_destroy` as an absolute guarantee.** Lifecycle rules have limits and do not replace deletion protection, IAM policies, backups, and reviews.

## 20. Takeaways

Safe IaC refactoring requires distinguishing resource addresses in code from real resource identities in the cloud. When renaming resources, moving them into modules, or changing instance addressing, migrate state bindings with `moved` blocks or `state mv`. When adopting pre-existing resources, use `import`, complete configuration, and review plans.

Before every operation, inventory resources, remote IDs, providers, dependencies, and backends; back up state; coordinate pipelines; keep replacement-triggering attributes unchanged during the refactor step; and inspect plans to ensure zero unexpected creates/destroys. For databases, buckets, volumes, and encryption keys, add backup/restore checks and deletion safeguards. Apply only after new addresses, remote identities, and data impacts are verified.
