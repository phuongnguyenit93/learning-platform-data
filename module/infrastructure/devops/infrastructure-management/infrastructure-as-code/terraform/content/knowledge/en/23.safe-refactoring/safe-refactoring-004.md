# Converting count to for_each With a Per-Instance Mapping Plan

## Why Convert From count to for_each?

Terraform uses `count` to create a number of instances whose addresses are tied to integer indices starting from `0`. This approach fits when instances are nearly identical and their identity is truly positional. However, if each instance represents a component with its own name or role, indices like `[0]` and `[1]` do not express the resource's meaning.

`for_each` lets you identify instances using stable keys of a map or set. For example, `aws_instance.app["api"]` indicates the instance serving the API; `aws_instance.app["worker"]` is the worker. When adding a new instance, existing keys do not change. When removing a key, Terraform targets only the corresponding instance.

Converting from `count` to `for_each` changes resource addresses in state. If you merely edit HCL without mapping old addresses to new addresses, Terraform may treat the old instances as needing destruction and the new instances as needing creation. A safe plan must determine accurately which `[0]` instance becomes which key, preserve bindings to cloud objects, and review the plan before applying.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, this is an important refactoring technique to shift from positional identity to meaningful identity while preserving running infrastructure. This lesson focuses on per-instance mapping tables, `moved` blocks, the `terraform state mv` alternative, per-workspace verification, and rollback handling.

## Understanding count Instance Addresses

Example of a resource using `count` to create three virtual machines:

```hcl
variable "instances" {
  type = list(object({
    name          = string
    ami_id        = string
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "app" {
  count = length(var.instances)

  ami           = var.instances[count.index].ami_id
  instance_type = var.instances[count.index].instance_type
  subnet_id     = var.instances[count.index].subnet_id

  tags = {
    Name = var.instances[count.index].name
  }
}
```

If the input variable has three items in the order `api`, `worker`, `scheduler`, state contains the addresses:

```text
aws_instance.app[0]
aws_instance.app[1]
aws_instance.app[2]
```

The index is a list position, not a business identifier. Terraform does not inherently know that `[0]` means `api`. If the list is reordered, an instance can receive another element's configuration; attribute changes can lead to updates or replacements even when the goal was only reordering data.

For a fixed list of identical instances, `count` may still be the simpler choice. Converting to `for_each` is most valuable when each instance has its own name, role, configuration, or lifecycle and needs stable identity when adding or removing elements.

## Identify Actual Identities Before Changing HCL

Do not build a mapping table based solely on the current order of a `.tfvars` file. First, determine which remote object each state address currently represents.

Check the workspace and list of addresses:

```bash
terraform workspace show
terraform state list
```

Inspect each instance to retrieve its ID and identifying attributes:

```bash
terraform state show 'aws_instance.app[0]'
terraform state show 'aws_instance.app[1]'
terraform state show 'aws_instance.app[2]'
```

Cross-check `id`, `Name` tag, subnet, application role, and platform details. When needed, inspect actual resources via console or API using the team's read-only procedure. The goal is to know which machine `[0]` actually is, not just the first item in the current configuration list.

Build a mapping table reviewed before editing configuration:

| Old state address | Verified remote object | New key | New address |
|---|---|---|---|
| `aws_instance.app[0]` | Instance with tag `Name=orders-api` | `api` | `aws_instance.app["api"]` |
| `aws_instance.app[1]` | Instance with tag `Name=orders-worker` | `worker` | `aws_instance.app["worker"]` |
| `aws_instance.app[2]` | Instance with tag `Name=orders-scheduler` | `scheduler` | `aws_instance.app["scheduler"]` |

Each source address must map to exactly one target key. Do not reuse the same key for two instances, do not omit an existing instance, and do not guess relationships solely from the order of a list that might have changed.

## Designing a Map With Stable Keys

Once identities are confirmed, convert the input variable from a list to a map. Map keys should represent the instance's stable role or logical identifier; values hold that instance's configuration.

```hcl
variable "instances_by_key" {
  description = "Instances identified by stable keys."
  type = map(object({
    name          = string
    ami_id        = string
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "app" {
  for_each = var.instances_by_key

  ami           = each.value.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.value.name
  }
}
```

Example `production.tfvars` file:

```hcl
instances_by_key = {
  api = {
    name          = "orders-api"
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
  }
  worker = {
    name          = "orders-worker"
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.medium"
    subnet_id     = "subnet-0123456789abcdef1"
  }
  scheduler = {
    name          = "orders-scheduler"
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef1"
  }
}
```

The new addresses are:

```text
aws_instance.app["api"]
aws_instance.app["worker"]
aws_instance.app["scheduler"]
```

Keep keys stable across deployments. Do not use dynamic IPs, provider-assigned IDs known only after apply, or values that can change by query order as keys if they are unknown at plan time. With a map `for_each`, keys must be determinable during planning; values inside the map may contain unknown attributes as long as Terraform knows the keys.

## Mapping Each Instance With moved Blocks

With Terraform 1.1 or later, you can use `moved` blocks to declare old and new addresses. Terraform will move bindings in state when planning and applying the change, rather than treating it as an old resource deleted and a new resource created.

```hcl
moved {
  from = aws_instance.app[0]
  to   = aws_instance.app["api"]
}

moved {
  from = aws_instance.app[1]
  to   = aws_instance.app["worker"]
}

moved {
  from = aws_instance.app[2]
  to   = aws_instance.app["scheduler"]
}
```

These blocks are declared in the module containing the resource, usually the root module if the resource lives directly in root. They describe individual address pairs; there is no loop expression to automatically derive a dynamic mapping table. Therefore, verify the instance list and target keys before writing the blocks.

A `moved` block changes the Terraform address in state, not the remote object's ID. If the resource configuration and other attributes have not changed, the plan typically shows notices that resources moved from old addresses to new addresses without create/destroy actions. If the plan also shows updates or replacements, separate causes due to address changes from causes due to configuration/provider changes.

## Complete Migration Plan

Suppose state currently holds three instances as in the mapping table and the goal is converting to `for_each`. Follow these steps.

### Step 1: freeze changes and back up state

Pause pipelines or operators that could apply the same root configuration during refactoring. Confirm the right backend and workspace:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Back up the current state of the selected workspace:

```bash
terraform state pull > state-before-count-to-for-each.json
```

State may contain sensitive data. Store the copy in a protected location, do not commit it to Git, and record the workspace, backend, and backup timestamp. If there are multiple workspaces, back up each state per its own procedure.

### Step 2: build the mapping table and finalize keys

Inspect each address with `terraform state show`, cross-reference remote objects, and agree on target keys with the application owner. Finalize the mapping table in the change review. If an instance is intentionally being removed, mark it clearly; do not silently drop it from the map in the same migration if the current goal is purely changing identification.

### Step 3: change input and resource to for_each

Convert the variable from a list to a map with stable keys. Replace `count` and `count.index` expressions with `for_each`, `each.key`, or `each.value`. Update all references to the resource to use the new keys.

For example, old reference:

```hcl
output "api_instance_id" {
  value = aws_instance.app[0].id
}
```

After migration:

```hcl
output "api_instance_id" {
  value = aws_instance.app["api"].id
}
```

### Step 4: add moved blocks

Add one `moved` block for each instance in the mapping table. Double-check both source and destination addresses, including module names if the resource lives inside a child module.

### Step 5: generate plan and review each address

Run plan in the right workspace using the right variable file:

```bash
terraform plan -var-file="production.tfvars" -out=count-to-for-each.tfplan
```

Confirm all old addresses move to the right new addresses. The plan must not propose destroy/create solely from converting `count` to `for_each`. If there are in-place updates or replacements, identify which attributes caused them and decide whether they fall within the refactoring scope.

### Step 6: apply the approved saved plan

After review is complete, apply the exact saved plan:

```bash
terraform apply count-to-for-each.tfplan
```

Do not generate a plan in one workspace and apply it to another workspace. A saved plan is tied to the state and data of that specific planning run.

### Step 7: verify state after migration

List the new addresses:

```bash
terraform state list
terraform state show 'aws_instance.app["api"]'
terraform state show 'aws_instance.app["worker"]'
terraform state show 'aws_instance.app["scheduler"]'
```

Cross-check each remote object's ID against the pre-migration mapping table. Run plan once more to confirm no unexpected changes remain. Re-enable pipelines only once state and plan are verified.

## Alternative: terraform state mv

If `moved` blocks cannot be used—for instance, the project runs Terraform prior to 1.1 or follows a specific manual migration procedure—you can use `terraform state mv` to change addresses directly in state.

First, the target HCL configuration must use `for_each` and include all new keys. After backing up and locking state-writing workflows, run each command for the current workspace:

```bash
terraform state mv 'aws_instance.app[0]' 'aws_instance.app["api"]'
terraform state mv 'aws_instance.app[1]' 'aws_instance.app["worker"]'
terraform state mv 'aws_instance.app[2]' 'aws_instance.app["scheduler"]'
```

The `state mv` command alters bindings in state; it does not call the provider to create or delete remote objects. However, it is a direct state-modifying operation. You must verify the right backend/workspace, source, and destination, have backups, and ensure no other Terraform process is writing state.

Choose one of the two options for a given migration: `moved` blocks or `terraform state mv`. Do not run both for the same mapping. `moved` blocks are generally easier to review, keep history in source code, and can be applied sequentially across multiple states; `state mv` fits manual migrations but must be executed and verified separately in each workspace.

## Migrating Multiple Workspaces

Each Terraform CLI workspace has its own state. A `moved` block in configuration can be processed when each workspace runs plan/apply, but one workspace succeeding does not mean all workspaces are migrated.

For example, a project has `dev`, `staging`, and `production`:

1. List workspaces and identify states requiring migration.
2. Back up each workspace's state.
3. Select the `dev` workspace, verify the mapping table, and run plan/apply.
4. Select `staging`, inspect actual state since instance order may differ from dev; create a separate plan.
5. Select `production`, perform independent review and require approval before apply.
6. Verify IDs and new addresses in each state.

A particularly important point: if `count[0]` represents `api` in dev but represents `worker` in production, the same `from [0] to ["api"]` moved block cannot be correct for both states. Do not apply a static mapping if instance meanings differ across workspaces. In that case, normalize data/addresses first or use a separate `state mv` workflow per workspace with an independently verified mapping table.

Do not use one saved plan across multiple workspaces. Each state needs its own plan, review, and apply.

## Updating References and Outputs

Switching a resource to `for_each` affects expressions using integer indices. Find and update all references in the same module:

- `aws_instance.app[0].id` to `aws_instance.app["api"].id`.
- `count.index` in dependent resources to `each.key` or `each.value` as intended.
- References in outputs, locals, policies, templates, and module inputs.
- Conditional expressions or `depends_on` assuming the resource is a list.

Outputs may change data shape. For example, an old output using splat:

```hcl
output "instance_ids" {
  value = aws_instance.app[*].id
}
```

After `for_each`, you can publish a keyed map:

```hcl
output "instance_ids_by_key" {
  value = {
    for key, instance in aws_instance.app : key => instance.id
  }
}
```

This is an output contract change for consumers. If another root module or system expects a list, evaluate compatibility and consider keeping the old output during a transition period using a clearly defined ordered mapping. Do not rely on arbitrary or assumed map ordering to maintain an old interface.

## Choosing Meaningful and Stable for_each Keys

The key is part of the resource address and becomes the instance identity in state. Choosing good keys avoids address changes when display attributes or unrelated settings change.

Do:

- Use stable role names like `api`, `worker`, `scheduler`.
- Use logical identifiers that do not change over time if display names may change.
- Keep keys consistent across deployments and environments if they represent the same instance type.
- Put mutable attributes in `each.value`; do not make them keys unnecessarily.
- Verify map keys are known at plan time.

Avoid:

- Using list indices to build new keys without stable meaning.
- Using dynamic IPs, timestamps, or IDs only allocated after apply as keys.
- Using names that change due to marketing or display-name conventions.
- Using `toset` on lists that could contain duplicates or unknown values.

With a map `for_each`, Terraform needs to know the key set before applying. Map values can contain some unknown attributes, but keys cannot depend on results only available after resource creation.

## When Not to Convert to for_each?

Not every resource using `count` needs refactoring. Keep `count` when quantity is the only thing that matters, instances are identical, and ordering has stable meaning. For example, a pool of identical nodes identified by ordinal or a fixed replica count may fit `count`.

Consider `for_each` when:

- Instances have distinct roles or names.
- Adding/removing one instance should not change the identities of others.
- Per-instance configuration varies and needs keyed access.
- Input lists are frequently reordered.
- Outputs and dependencies need to bind to named components.

The goal is using an identification mechanism matching the nature of the resource, not eliminating `count` from the entire configuration.

## Plan Signs Showing an Unsafe Migration

| Sign | Possible Cause | Action |
|---|---|---|
| `destroy` old address and `create` new address | Missing moved mapping or wrong target address | Stop apply, check moved blocks and mapping table |
| A cloud ID appears under the wrong key | Mapping based on order instead of real identity | Cross-check `state show` and fix mapping |
| Some indices were not moved | Omitted instance in state or workspace | Check state list and mapping for each workspace |
| Replacement after address move | Configuration attributes changed or provider requires replacement | Separate from refactor and assess impact separately |
| `for_each` reports unknown keys | Keys depend on values only available after apply | Use logical keys known upfront |
| Consumer/output hits type error | Output switched from list to map or reference not updated | Plan interface compatibility |
| Dev works right but production maps wrong | Indices have different meanings across states | Create separate mappings and review production independently |

A safe plan does not merely lack destroy/create; it must prove each new address retains the exact old remote object. Checking IDs and identifying attributes is stronger evidence than just looking at resource counts in the summary.

## Rollback After Addresses Have Been Moved

Rollback depends on the migration stage.

**Plan not yet applied:** if you only edited HCL and added moved blocks, you can edit or revert the commit after confirming state has not changed. Generate a new plan to recheck.

**Moved blocks or state mv already applied:** state now uses `for_each` addresses. Do not merely revert HCL back to `count`, because Terraform may propose creating/destroying resources. Plan a reverse address move, for example:

```hcl
moved {
  from = aws_instance.app["api"]
  to   = aws_instance.app[0]
}

moved {
  from = aws_instance.app["worker"]
  to   = aws_instance.app[1]
}

moved {
  from = aws_instance.app["scheduler"]
  to   = aws_instance.app[2]
}
```

This is an example for a separate rollback change: remove forward mappings from the rollback configuration version and declare appropriate reverse mappings. Then review the plan to confirm bindings move back to the right indices and no remote objects are replaced.

If using `terraform state mv`, you can reverse each address in the right workspace after backing up. Only restore a state backup when certain no valid changes occurred after the backup timestamp; overwriting newer state with an old copy can lose bindings or updates.

Code rollback and state rollback are related but not identical. Always determine which addresses state currently holds before deciding how to revert.

## Pre-Apply Review Process

Before approving the migration, reviewers should confirm:

1. Backend and workspace match the environment being migrated.
2. State is backed up and concurrent write pipelines are paused.
3. Each source index has been matched against a real remote object.
4. Each target key is unique, stable, and agreed upon.
5. There is a `moved` mapping for every instance to preserve, or corresponding `state mv` commands are planned.
6. References, locals, outputs, and dependent resources are updated.
7. Plan shows the right moved addresses with no unintended destroy/create.
8. Cloud IDs of each instance before/after correspond accurately.
9. Any other updates or replacements are explained and approved separately.
10. A plan exists for handling each workspace and rolling back if one environment fails.

After apply, run `terraform state list`, `terraform state show` for the new addresses, and a subsequent plan. If the plan keeps proposing unexpected changes, keep pipelines paused and investigate before expanding rollout.

## Conclusion

Converting from `count` to `for_each` changes instance identity in Terraform state. Verify the remote object of each index, build an index-to-stable-key mapping table, convert the input to a map, and declare a `moved` block for each address. With older Terraform or manual workflows, `terraform state mv` can be used after backing up and confirming the right workspace. Plan review must prove each new key keeps the exact old ID and causes no unintended create/destroy; execute per workspace since mappings can differ between states. Update all references and outputs, keep migration history until relevant states have migrated, and then expand rollout. This approach lets configurations use meaningful identities while preserving running resources.
