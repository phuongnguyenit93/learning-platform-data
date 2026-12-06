# Moving Addresses With terraform state mv in Appropriate Scenarios

`terraform state mv` is a command used to move the binding of a resource, resource instance, or module from an old address to a new address within the selected state. The command changes how Terraform identifies an object in state; it does not call APIs to rename, update, or recreate resources on the platform.

This command is useful when you need to refactor Terraform addresses while preserving real objects, such as renaming a resource label, moving a resource into a child module, or changing a `for_each` key. However, `state mv` is a direct state-writing operation. You must confirm the right backend/workspace, back up state, prevent concurrent operations, and check the plan after moving.

This lesson focuses on appropriate scenarios for using `terraform state mv`, address syntax, safe operational procedures, and distinguishing this command from `moved` blocks, imports, or moving resources between states.

## 1. Learning Objectives

After this lesson, learners can:

- Explain which binding `terraform state mv` changes and what it does not change on the platform.
- Identify scenarios where the resource address changes while the remote object remains unchanged.
- Use `SOURCE DESTINATION` syntax for resource, instance, and module addresses.
- Move a resource with `count` or `for_each` without mixing up keys/instances.
- Use `-dry-run` and `-lock-timeout` appropriately.
- Handle quoting addresses containing square brackets and string keys.
- Prepare backend, workspace, backup, and state locks before operating.
- Verify bindings after moving via `state list`, `state show`, and `plan`.
- Distinguish `state mv` from `moved` blocks, imports, `state rm`, and cross-state migrations.
- Recognize common errors and controlled recovery methods.

## 2. What Does `terraform state mv` Do?

### 2.1. Moving a binding between two addresses

Terraform state links a resource address in configuration to the real object managed by the provider. For example:

```text
Before moving:
  aws_instance.app -> i-0123456789abcdef0

After moving:
  aws_instance.application -> i-0123456789abcdef0
```

`terraform state mv` changes the address on the left side. The remote ID on the right side remains the exact same instance.

### 2.2. The command does not change real infrastructure

`state mv` does not perform the following actions:

- Does not rename resources in the cloud.
- Does not change resource attributes via provider APIs.
- Does not create new resources or destroy old resources on the platform.
- Does not copy data or migrate workloads.
- Does not change provider account, region, or credentials.

The command only updates state mapping. Afterward, the HCL configuration must match the target address; otherwise, the next plan may propose create/destroy or other changes.

### 2.3. Core requirement

Only use `state mv` when the source address and destination address represent the same object or the same group of instances to be preserved. Before running, you must know exactly which remote ID is being moved.

Do not use the command to attach a different remote object to a new address. Taking over management of a different existing object usually requires importing; changing immutable attributes requires replacement review.

## 3. When Is It Appropriate to Use state mv?

### 3.1. Renaming a resource label

For example, changing `aws_instance.app` to `aws_instance.application` for clearer naming in configuration. If the instance is still the same object, you can move the binding from the old address to the new address.

### 3.2. Moving a resource into or out of a child module

For example, moving `aws_s3_bucket.artifacts` from the root module into `module.artifact_storage.aws_s3_bucket.artifacts`. If the new module manages the same bucket, the binding can be moved instead of creating a new bucket.

### 3.3. Changing a for_each key

For example, changing the key `"api"` to `"backend"` in the same resource collection. If both keys represent the same instance, move the corresponding instance address.

### 3.4. Converting count to for_each

A resource with an indexed address like `aws_instance.worker[0]` can be moved to a keyed address like `aws_instance.worker["worker-a"]` if the target instance is still the same object.

### 3.5. Moving a module instance

You can rename a module call or move a module instance to another address when module structure changes but resources inside need to remain recognized by state.

### 3.6. When is it inappropriate?

Do not use `state mv` as a default solution when:

- Remote attributes change and the provider requires replacement.
- The destination address represents a new object or different remote ID.
- Bringing an unmanaged object into state: use import.
- Stopping management of an object while keeping it on the platform: consider `state rm` or an appropriate `removed` block.
- Moving resources between two independent backends/states: requires a separate source/target handoff workflow.
- The object's state, workspace, or remote ID has not been confirmed.

## 4. Syntax and Options

### 4.1. Basic syntax

```bash
terraform state mv SOURCE DESTINATION
```

`SOURCE` is the existing address in state. `DESTINATION` is the new address to which the binding will move. Both must describe compatible object types per Terraform rules.

### 4.2. Common options

| Option | Purpose | Notes |
|---|---|---|
| `-dry-run` | Lists objects matching the source address that the command would move | Makes no changes to state |
| `-lock-timeout=5m` | Waits up to the specified duration to acquire state lock | Only meaningful when the backend supports locking |
| `-lock=false` | Disables lock acquisition | Avoid in normal operations as it risks concurrent writes |

Example dry-run:

```bash
terraform state mv -dry-run aws_instance.app aws_instance.application
```

`-dry-run` helps verify the scope of the source address, especially when the source is a resource address with multiple instances. It does not replace `terraform plan` and does not prove the destination configuration is compatible.

Example waiting up to five minutes for lock:

```bash
terraform state mv -lock-timeout=5m aws_instance.app aws_instance.application
```

Keep locking enabled by default. If unable to acquire the lock, investigate the process holding the lock and the backend before retrying; do not disable locking just to force the command through.

### 4.3. Resource addresses and module addresses

An address can identify a resource, a resource instance, or a module instance. For example:

```text
aws_instance.app
aws_instance.worker[0]
aws_instance.worker["api"]
module.network
module.network.aws_subnet.private
module.application["prod"].aws_instance.app
```

When moving an entire module address, resources inside the module move along with that module instance. When moving a specific resource address, only the specified resource binding is moved.

### 4.4. Moving the whole resource or a single instance?

If a resource uses `count` or `for_each`, a resource address without an index/key can represent the whole resource collection. An address with `[0]` or `["api"]` identifies a specific instance.

Before using a collection-level address, check the number of instances in state and confirm all need to move. If changing only one instance, use an address with an explicit index/key.

## 5. Example 1: Renaming a Resource Label

### 5.1. Old configuration

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

State has the binding:

```text
aws_instance.app -> i-0123456789abcdef0
```

### 5.2. New configuration

Change the label in HCL:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

The new address is `aws_instance.application`. Without moving the binding, Terraform may treat the old address as needing removal and the new address as needing creation.

### 5.3. Moving the binding

```bash
terraform state mv aws_instance.app aws_instance.application
```

Once the command succeeds, state tracks the same instance ID under the new address. Verify:

```bash
terraform state list
terraform state show aws_instance.application
```

Compare the displayed ID with the ID prior to the operation. Then run a new plan and confirm no unintended destroy/create actions.

## 6. Example 2: Moving a Resource Into a Child Module

### 6.1. New configuration

Suppose the resource previously lived in the root module:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"
}
```

The team moves the resource into a module:

```hcl
module "artifact_storage" {
  source = "./modules/artifact-storage"
}
```

Inside `modules/artifact-storage/main.tf`:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name
}
```

The full destination address from the root module is `module.artifact_storage.aws_s3_bucket.artifacts`.

### 6.2. Moving the address

```bash
terraform state mv \
  aws_s3_bucket.artifacts \
  module.artifact_storage.aws_s3_bucket.artifacts
```

Ensure the child module is already called in the root module and the destination resource address is valid. After moving, check state and plan to confirm the bucket ID has not changed.

### 6.3. Checking module inputs

The resource inside the child module may use variable `var.bucket_name` instead of a literal value. Input values must be equivalent to the old configuration if the goal is solely address refactoring.

If you simultaneously change the bucket name, encryption, policy, or lifecycle, the plan may show remote changes beyond moving the binding. Separating refactoring from behavior changes makes reviews clearer.

## 7. Example 3: Changing a for_each Key

### 7.1. Old address

```hcl
resource "aws_instance" "service" {
  for_each = {
    api = {
      ami = var.ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

State tracks `aws_instance.service["api"]`.

### 7.2. New address

```hcl
resource "aws_instance" "service" {
  for_each = {
    backend = {
      ami = var.ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

The new address is `aws_instance.service["backend"]`. If this is still the same instance, move the binding with:

```bash
terraform state mv \
  'aws_instance.service["api"]' \
  'aws_instance.service["backend"]'
```

### 7.3. Confirming keys represent the same object

Changing a key is only a logical rename when `"api"` and `"backend"` represent the same remote object. If the new key describes a different service, do not move the old binding to the new key.

With multiple instances, build a mapping table before operating:

| Old address | New address | Remote ID to preserve |
|---|---|---|
| `aws_instance.service["api"]` | `aws_instance.service["backend"]` | `i-0123456789abcdef0` |
| `aws_instance.service["worker"]` | `aws_instance.service["jobs"]` | `i-0abcdef1234567890` |

Do not infer remote IDs solely from keys; verify via `terraform state show` before moving.

## 8. Example 4: Converting count to for_each

### 8.1. Old count configuration

```hcl
resource "aws_instance" "worker" {
  count         = 1
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The instance address is `aws_instance.worker[0]`.

### 8.2. New for_each configuration

```hcl
resource "aws_instance" "worker" {
  for_each = {
    worker-a = var.ami_id
  }

  ami           = each.value
  instance_type = "t3.small"
}
```

The new address is `aws_instance.worker["worker-a"]`. If the remote ID must be preserved, run:

```bash
terraform state mv \
  'aws_instance.worker[0]' \
  'aws_instance.worker["worker-a"]'
```

### 8.3. When there are multiple instances

When converting multiple items, determine the mapping from each index to its new key. Do not assume indices and keys share the same order or meaning. Use `terraform state list` and `terraform state show` to build a mapping table based on remote IDs.

If an index is removed because the instance is no longer needed, do not move that binding to an arbitrary key just to avoid destruction. Explicitly determine which resources are kept, which are destroyed, and why.

## 9. Moving a Module Address

### 9.1. Renaming a module call

For example, changing a module call from:

```hcl
module "network" {
  source = "./modules/network"
}
```

to:

```hcl
module "shared_network" {
  source = "./modules/network"
}
```

The module address changes from `module.network` to `module.shared_network`. If you want to keep all child resource instances inside, you can move the module address:

```bash
terraform state mv module.network module.shared_network
```

### 9.2. Moving a keyed module instance

For modules using `for_each`, you may need an address like `module.application["dev"]`. Ensure accurate quoting and instance mapping. If moving an entire module instance, all child resources within that instance move with it.

### 9.3. Verifying target module contents

The target module source must declare resources corresponding to the moved bindings. If the new module drops a resource, Terraform may propose destroying it or losing the binding depending on subsequent migration configuration.

Do not move a module address based solely on directory names. Read the target configuration and check full addresses before running commands.

## 10. Safe Operational Procedure

### Step 1: confirm the right root module and state

Check the working directory, backend, and workspace before any operation:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

State commands act on the currently initialized state context. Running in the wrong workspace can move bindings for a different environment.

### Step 2: verify address and remote ID

```bash
terraform state show aws_instance.app
```

Record the remote ID, provider/account/region, and key attributes. Confirm the destination address has no conflicting binding.

### Step 3: plan old/new addresses

Write out the mapping table for each resource or instance to move. Confirm whether the goal is keeping the existing remote object or intentionally creating a new object. Do not run commands if the mapping is ambiguous.

### Step 4: back up state

For remote backends, use backend backup/versioning mechanisms or export a state snapshot using an organization-approved procedure. For example, current state can be retrieved via:

```bash
terraform state pull
```

Output of `state pull` may contain sensitive information. If saved to a backup file, restrict read permissions, encrypt it, and do not commit it to repositories or attach it to public tickets.

Do not rely on backend versioning or Terraform creating local backups as an excuse to skip the team's defined backup procedure.

### Step 5: freeze write operations

Announce the migration and pause other pipelines/applies that might write to the same state. Default state locking protects against concurrent writes if supported by the backend, but a change window prevents other configuration changes or pipelines from interfering mid-procedure.

### Step 6: update HCL

Edit the configuration so the resource appears at the destination address. If using a child module, the module call and target resource block must exist. Do not run plan in the intermediate state where HCL has changed but bindings have not yet moved.

### Step 7: run dry-run if helpful

```bash
terraform state mv -dry-run aws_instance.app aws_instance.application
```

Read the list of matching source objects. For a specific address, confirm the source is right; for a resource collection, check the scope across all instances.

### Step 8: execute state mv

```bash
terraform state mv -lock-timeout=5m aws_instance.app aws_instance.application
```

Keep locking enabled by default and wait for locks as appropriate. If the command reports a lock conflict, check the running process rather than disabling locks.

### Step 9: verify new state

```bash
terraform state list
terraform state show aws_instance.application
```

Confirm the old address no longer holds the binding, the new address holds the binding, and the remote ID remains right. For modules or multiple instances, check all child addresses thoroughly.

### Step 10: generate a new plan

```bash
terraform plan
```

Read every resource in the plan. If the goal was only changing addresses, no unexpected destroy/create should appear. If there are updates or replacements, determine which attributes caused them and separate them from the refactor if possible.

### Step 11: record audit trail

Document the operator, timestamp, backend/workspace, source/destination addresses, remote IDs, backup reference, resulting plan, and reviewer. This helps the team investigate if state or plans later behave unexpectedly.

## 11. Quoting Addresses in the Shell

### 11.1. Addresses with string keys

`for_each` addresses contain square brackets and quotes. In Bash or PowerShell, use single quotes to preserve the string literally:

```bash
terraform state mv 'aws_instance.worker["api"]' 'aws_instance.worker["backend"]'
```

In PowerShell, single-quoted strings also preserve double quotes inside. Avoid letting the shell interpret brackets or quotes as shell syntax.

### 11.2. Addresses with numeric indices

```bash
terraform state mv 'aws_instance.worker[0]' 'aws_instance.worker[1]'
```

Only use index-swapping examples when the two addresses genuinely represent the same objects needing swapped positions. Usually, it is better to move to stable keys using a verified mapping.

### 11.3. Inspect commands before running

When writing scripts or pipelines, do not concatenate addresses from untrusted input. Print or review the constructed command, ensure proper quoting, and confirm the destination address. For production operations, prefer explicit, clearly reviewed commands over generic scripts that are hard to control.

## 12. Distinguishing state mv From Other Mechanisms

| Mechanism | Purpose | When Appropriate |
|---|---|---|
| `terraform state mv` | Moves bindings directly in the selected state | One-off migration requiring controlled state operation |
| `moved` block | Declares address migrations in HCL | Refactors managed via Git or shared modules |
| `terraform import` / import block | Attaches an existing unmanaged object to an address | Adopting existing resources |
| `terraform state rm` | Removes binding from state without destroying the object | Stopping management or a step in a handoff procedure |
| `terraform init -migrate-state` | Transfers state when changing root module backend | Moving where state is stored for the same configuration |

### 12.1. state mv vs. moved block

`moved` blocks store migrations in HCL, which can be reviewed, version-controlled, and applied to multiple older states as users upgrade. `state mv` edits bindings directly in the current state, fitting one-time operations or intentional direct state handling.

Do not use both for the same migration if doing so creates duplicate mappings or confusion. Choose one mechanism and verify the plan.

### 12.2. state mv vs. import

`state mv` assumes a source binding already exists and points to the object to be kept. Import is used when the real object is not yet managed by the destination state.

Do not import the same remote ID into a destination address while the old binding still remains in the same or another authoritative state. That can create duplicate ownership.

### 12.3. state mv vs. moving between two states

`terraform state mv` normally operates within the currently selected state context; do not treat it as an atomic transaction between two independent backends/workspaces.

When transferring ownership between two states, freeze applies on both sides, back up both states, remove the binding at the source without destroying, import into the target, and then verify both plans. A lock on the source state does not automatically lock the destination state.

## 13. Common Errors and How to Handle Them

| Error | Possible Cause | Resolution |
|---|---|---|
| Source address does not exist | Wrong workspace, wrong module path, or wrong key | Check `workspace show` and `state list` |
| Destination address already exists | Another binding occupies the target address | Verify remote ID and resolve conflict before moving |
| Incompatible resource types | Source and destination describe different resource types | Check provider types and migration plan; do not force |
| Plan proposes create/destroy after state mv | HCL does not match destination or remote attributes changed | Read diff, fix config, or restore per approved backup |
| Cannot acquire state lock | Another pipeline/apply holds the lock | Verify process, wait, or coordinate a change window |
| Wrong instance moved | Mixed up index/key or wrong shell quoting | Use `state show` and single quotes for keyed addresses |
| Unexpected remote ID change | Moved wrong binding or state changed elsewhere | Stop apply, compare against backup and remote object |
| Command run in wrong workspace | Incorrect CLI context or `TF_WORKSPACE` | Verify workspace and backend before operating |
| Using state mv to migrate backend | Confused address refactoring with state migration | Use proper source/target workflow or backend migration |

If a command fails, do not blindly retry it. Read the message, determine whether state changed via `state list` and `state show`, and only then decide the next step. If status is unclear, preserve the current state and ask a state administrator to verify.

## 14. Situations Not to Use state mv

### 14.1. Wanting to change attributes that force replacement

If changing `ami`, bucket name, or another attribute the provider marks for replacement, `state mv` does not change provider behavior. Terraform may still propose replacing the object after the binding moves.

### 14.2. Wanting to adopt an unmanaged resource

If a resource was created manually and has no binding in state, use an import block or `terraform import`. `state mv` cannot move a nonexistent binding.

### 14.3. Wanting to transfer ownership between states

Do not use `state mv` as a two-ended command to move resources between two independent backends. Plan a source/target migration with freeze, backup, binding removal, and import.

### 14.4. Remote identity not yet confirmed

Do not move simply because old and new resource names look similar. Verify the ID via state and provider first. If the destination is actually a different object, mapping it will make Terraform manage the wrong resource.

## 15. Comprehensive Example: Refactoring a Module With Multiple Instances

Suppose state currently contains:

```text
module.legacy.aws_instance.service["api"]
  -> i-0123456789abcdef0

module.legacy.aws_instance.service["worker"]
  -> i-0abcdef1234567890
```

The team wants to rename the module call from `legacy` to `application` and rename the key `worker` to `jobs`. These two changes produce the new addresses:

```text
module.application.aws_instance.service["api"]
module.application.aws_instance.service["jobs"]
```

Before running, prepare the mapping:

| Source | Destination | Remote ID |
|---|---|---|
| `module.legacy.aws_instance.service["api"]` | `module.application.aws_instance.service["api"]` | `i-0123456789abcdef0` |
| `module.legacy.aws_instance.service["worker"]` | `module.application.aws_instance.service["jobs"]` | `i-0abcdef1234567890` |

You can move the entire module instance if all resources inside move to the same module address and nothing else changes. If only some instances change keys, use exact mappings for each address. After operating, inspect the full state list and plan; do not verify just one resource.

## 16. Pre- and Post-Execution Checklist

### Before operating

- [ ] Goal is changing resource address while keeping the remote object intact.
- [ ] Confirmed right root module, backend, and workspace.
- [ ] Checked relevant cloud account/project/region.
- [ ] Recorded exact source and destination addresses.
- [ ] Verified remote ID via `terraform state show`.
- [ ] Destination has no conflicting binding.
- [ ] HCL has been updated to have a valid destination address.
- [ ] State backed up per backend procedure.
- [ ] Other pipelines/applies coordinated or paused.
- [ ] Chose the right mechanism: state mv, moved block, import, or state migration.

### After operating

- [ ] Command completed and state lock released.
- [ ] Old address no longer has the binding that needed moving.
- [ ] New address has the right binding.
- [ ] Remote ID before and after remains identical.
- [ ] All resource/module instances needing movement are verified.
- [ ] New plan has no unintended destroy/create.
- [ ] Any remaining updates/replacements are explained.
- [ ] Backups and migration logs are stored safely.
- [ ] README or migration notes updated if needed.
- [ ] Pipelines re-enabled after owner confirmation.

## 17. Self-Assessment Questions

1. Does `terraform state mv` change state bindings or real objects in the cloud?
2. When is renaming a resource label an appropriate reason to use `state mv`?
3. How should a resource address with `for_each` be quoted in a shell?
4. What is the difference between moving an entire resource collection and moving a single instance?
5. What does `-dry-run` check and which step does it not replace?
6. Why back up state and keep locking enabled before operating?
7. When is a `moved` block more suitable than `state mv`?
8. Why is `state mv` not an import mechanism or a transfer between two independent backends?
9. After running `state mv`, what needs to be verified in state and plan?
10. If a plan proposes destroy/create after migration, what should be done before applying?

Learners are ready to use `terraform state mv` when they can accurately identify the state context, source/destination addresses, and remote ID, understand that the command only moves bindings, and combine backups, locking, and plan review to prove the real resource remains preserved.
