# Identifying the Difference Between Configuration Renaming and Real Resource Replacement

When refactoring Terraform, renaming a resource block, module, or `for_each` key can change the address Terraform uses to track an object. This address change does not necessarily mean recreating the resource in the cloud. Conversely, modifying a resource attribute can change the real object itself and force the provider to replace it.

The key distinction is between the **resource address** in configuration/state and the **remote object identity** managed by the provider/platform. If only the address changes while the object remains the same object, you need to move the binding using a `moved` block or `terraform state mv`. If an attribute change causes the provider to require recreation, the plan will show a replacement and must be evaluated as an infrastructure change.

This lesson guides you through identifying both types of changes, reading plans, choosing the appropriate migration tool, and reviewing safely before applying.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish a resource address from the ID or identity of the real object on the platform.
- Identify changes that only affect the resource name, module path, or instance key.
- Use `moved` blocks to describe address changes while preserving the object.
- Use `terraform state mv` when moving a binding directly within the same state.
- Identify remote attribute changes that can be updated in place or force replacement.
- Read `has moved to`, `forces replacement`, `-/+`, and `+/-` indicators in a plan.
- Distinguish address refactoring from importing a different object.
- Assess the impact of `count`, `for_each`, `create_before_destroy`, and `prevent_destroy`.
- Establish a refactoring workflow with backup, plan review, and remote identity verification.

## 2. Two Concepts Not to Confuse

### 2.1. Resource address is the address in Terraform

A resource address indicates the location of a resource instance in a Terraform configuration. The address can include a module path, resource type, resource label, and instance key.

| Structure | Example resource address |
|---|---|
| Resource in root module | `aws_instance.app` |
| Resource with `count` | `aws_instance.worker[0]` |
| Resource with `for_each` | `aws_instance.worker["api"]` |
| Resource in child module | `module.network.aws_subnet.private` |
| Resource in module with `for_each` | `module.application["prod"].aws_instance.app` |

This address is used to reference the resource in HCL and look up the corresponding binding in state. Changing the label `app` to `application` changes the Terraform address even though the virtual machine may still be the same machine.

### 2.2. Remote object identity is the identity of the real resource

The provider links a resource in state to an object on the platform using an ID or service-specific identifier. For example:

```text
Terraform address: aws_instance.app
Remote object ID:  i-0123456789abcdef0
Cloud Name tag:    orders-api
```

These three values have different meanings:

- `aws_instance.app` is Terraform's internal address.
- `i-0123456789abcdef0` is the EC2 instance ID on AWS.
- `orders-api` is the `Name` tag value, which can change without necessarily creating a new instance.

Do not assume that renaming in HCL means renaming in the cloud, or that changing the `Name` tag means changing the resource address.

### 2.3. State binding connects both sides

State stores the binding between a resource address and the real object. When Terraform reads the configuration, state, and provider data, it decides whether to keep, update, create, replace, or destroy the resource.

Example binding:

```text
aws_instance.app -> i-0123456789abcdef0
```

If you change the address to `aws_instance.application` without instructing Terraform to move the binding, Terraform may treat the old address as no longer requested by configuration and the new address as having no object yet. The result can be a destroy/create even though the original goal was only to rename a block.

## 3. Classify Changes Before Editing

| Change | What changes | Action usually needing consideration |
|---|---|---|
| Rename resource label | Resource address | `moved` block or `state mv` |
| Move resource into module | Module path/address | `moved` block or `state mv` |
| Change `for_each` key | Instance address | `moved` block if still the same object |
| Change `count` index | Instance address | Binding migration or evaluate create/destroy |
| Change tag or update-supported attribute | Remote attribute | In-place update per provider |
| Change immutable attribute | Remote object needs replacement | Replacement per provider |
| Switch to managing a different object | Remote identity | Import new object and handle old binding |

This is an initial classification. The final action depends on the provider's schema and behavior, the actual state, and the current configuration. Always use a plan to confirm.

## 4. Renaming a Resource Block While Keeping the Resource

### 4.1. Before renaming

Suppose the root module manages an EC2 instance:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

The address in state is `aws_instance.app`. The instance's remote ID might be `i-0123456789abcdef0`.

### 4.2. Changing the label in configuration

The team wants a clearer resource name and changes the block to:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

The new address is `aws_instance.application`. If you only edit the block without moving the binding, Terraform cannot automatically know that the two addresses represent the same instance.

### 4.3. Using a `moved` block

Declare the old and new addresses in the same configuration:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

The `moved` block tells Terraform that the old binding should be moved to the new address. Starting from Terraform 1.1, this is the way to declare address migrations in configuration so they can be reviewed in a pull request and applied to states still using the old address.

When running plan, Terraform typically displays output similar to:

```text
# aws_instance.app has moved to aws_instance.application
```

If remote attributes have not changed and the provider requires no other actions, the plan may not need to create, update, or destroy the instance. After the migration is processed, the state binding resides at the new address while the remote ID remains the old instance.

### 4.4. Why keep `moved` blocks in shared modules?

For modules consumed by multiple root modules, users may upgrade from different versions. Keeping `moved` blocks for a compatibility period ensures older states still have a migration path to the new address.

Only remove migration blocks once the team has verified that no consumers still need to upgrade from the old address or another migration plan is documented. Removing the block too early can cause users upgrading directly from older versions to encounter unexpected destroy/create actions.

## 5. Moving a Resource Into or Out of a Child Module

### 5.1. Address changes with module path

Before refactoring, the resource may live in the root module:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"
}
```

After moving it into a child module:

```hcl
module "artifact_storage" {
  source = "./modules/artifact-storage"
}
```

Inside the `artifact-storage` module, the resource may still use the label `aws_s3_bucket.artifacts`. However, the full address in the root module becomes `module.artifact_storage.aws_s3_bucket.artifacts`.

### 5.2. Describing the module path move

You can use a `moved` block in the root module:

```hcl
moved {
  from = aws_s3_bucket.artifacts
  to   = module.artifact_storage.aws_s3_bucket.artifacts
}

module "artifact_storage" {
  source = "./modules/artifact-storage"
}
```

Ensure the target module declares the corresponding resource and that the inputs produce an equivalent configuration. Then run a plan to confirm Terraform recognizes the address migration and does not propose unintended bucket replacement.

### 5.3. Refactoring module path does not mean replacing the resource

Moving a resource into a module is a configuration organization change. If the goal is only to make code reusable, the remote object usually needs to be preserved. A `moved` block preserves the binding so Terraform does not mistake it for a new resource.

If you simultaneously change the bucket name, encryption, policy, or other attributes, the plan may contain updates/replacements alongside the address migration. Review each diff separately to know which part comes from refactoring and which part alters the real resource.

## 6. Changing `for_each` Keys or `count` Indices

### 6.1. Changing a `for_each` key changes the instance address

For example, a resource using the key `"api"`:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api = {
      ami = var.api_ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

The instance address is `aws_instance.service["api"]`. If the team changes the key to `"backend"`, the address changes even though the AMI value and instance type remain the same.

### 6.2. Moving a key when it is still the same instance

```hcl
moved {
  from = aws_instance.service["api"]
  to   = aws_instance.service["backend"]
}

resource "aws_instance" "service" {
  for_each = {
    backend = {
      ami = var.api_ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

Only declare this mapping if `"backend"` is the new name for the same instance previously called `"api"`. If the new key represents a different service, do not move the binding; let Terraform create the new instance as intended.

### 6.3. Converting `count` to `for_each`

A resource using `count` has numeric index addresses such as `aws_instance.worker[0]`. When converting to `for_each`, the address can become `aws_instance.worker["worker-a"]`.

You can declare the mapping if the instance at the old index and the new key are truly the same object:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["worker-a"]
}
```

With multiple instances, declare mappings for each instance to retain and check which instances are added or removed. Do not rely on list position to guess remote identity; verify state and IDs before migrating.

### 6.4. Choose stable keys from the start

When a resource has a natural identifier, a map with `for_each` usually produces clearer addresses than a list with `count`:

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

Keys like `"api"` or `"worker-a"` are part of the resource address. Choose stable, meaningful keys that do not depend on temporary ordering.

## 7. Using `terraform state mv` When Direct Binding Changes Are Needed

### 7.1. What does state mv do?

`terraform state mv` moves a binding from an old address to a new address within the selected state. It does not call the provider to rename, recreate, or modify the object on the platform.

```bash
terraform state mv aws_instance.app aws_instance.application
```

After the command, state tracks the same remote object ID under the new address. The configuration must also be updated to match the target address; otherwise, the plan may propose further changes.

### 7.2. When to use state mv?

Suitable when a direct one-time state migration is needed, for example:

- Refactoring a resource label within the same root module.
- Moving a resource from the root module to a module address in the same state.
- Moving an instance to a new `for_each` key.
- Fixing a binding address after verifying the old/new mapping.

For modules published to multiple consumers, `moved` blocks are usually more convenient because the migration is stored alongside the code and can be applied as each consumer upgrades.

### 7.3. Controls before running

`state mv` is a state-writing operation. Before running:

1. Confirm the right root module, backend, and workspace.
2. Run `terraform state list` to confirm the source address.
3. Use `terraform state show` to verify the remote ID.
4. Back up the state according to backend procedures.
5. Pause other applies against the same state.
6. Verify the target address does not have a conflicting binding.
7. Run `state mv` and recheck `state list`/`state show`.
8. Run plan to confirm no unexpected create/destroy actions.

Do not manually edit state JSON to change addresses. Use the migration mechanisms provided by Terraform.

### 7.4. Do not use state mv as a state transfer between two backends

`terraform state mv` is not an automatic transaction between two independent states. If you need to transfer ownership to a different backend/root module, you need a source/target procedure with backups, apply freeze, source binding removal, and import into the target state.

## 8. Changing Attributes of the Real Resource

### 8.1. Update in-place

Some attributes can be updated via API without replacing the object. For example, changing the `Name` tag of an EC2 instance:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name        = "orders-api-v2"
    Environment = "staging"
  }
}
```

If the provider supports updating tags in place, the plan typically shows `~` and the remote instance ID remains unchanged. The `Name` tag changes its value, but that does not mean the EC2 instance is replaced.

In-place updates can still have operational impacts such as restarts, connection drops, or policy changes. Check the API behavior and provider documentation for the specific attribute.

### 8.2. Immutable attributes can force replacement

Some attributes cannot be changed after an object is created. The provider may mark them as requiring replacement. For example, an S3 bucket name is a unique identifier and cannot be changed directly on an existing bucket:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts-v2"
}
```

If state currently manages the bucket `platform-build-artifacts`, changing `bucket` to `platform-build-artifacts-v2` may cause the provider to propose destroying the old bucket and creating a new one. This is a remote identity change, not a Terraform label rename.

For buckets containing data, design data migration, policies, replication, consumer cutover, and retention before applying. Do not assume Terraform automatically copies data from the old bucket to the new bucket.

### 8.3. The provider determines attribute behavior

There is no universal rule that every name field forces replacement or every configuration field updates in place. Behavior depends on:

- The schema and implementation of the pinned provider version.
- The API and constraints of the target service.
- Old value, new value, and actual state.
- Other attributes related to the field being changed.

When the plan says `forces replacement`, treat it as a signal to investigate. Read the resource documentation, provider changelog, and specific plan before deciding.

## 9. Reading the Plan to Distinguish Refactoring from Replacement

### 9.1. Address migration indicator

The plan may show:

```text
# aws_instance.app has moved to aws_instance.application
```

This indicates Terraform recognizes the old address was moved to the new address. If no remote attributes changed, the plan may report no infrastructure changes needed.

### 9.2. In-place update indicator

```text
# aws_instance.application will be updated in-place
~ resource "aws_instance" "application" {
      id = "i-0123456789abcdef0"
    ~ tags = {
        "Name" = "orders-api" -> "orders-api-v2"
      }
  }
```

The `~` symbol usually indicates an in-place update. Check the old/new ID and changed attributes to confirm the object is still the same instance.

### 9.3. Replacement indicator

```text
# aws_s3_bucket.artifacts must be replaced
-/+ resource "aws_s3_bucket" "artifacts" {
      ~ bucket = "platform-build-artifacts" -> "platform-build-artifacts-v2" # forces replacement
  }
```

`-/+` indicates destroying the old object and then creating a new one. The plan may use `+/-` if lifecycle configuration requires creating first and then destroying.

Replacement can change IDs, ARNs, endpoints, IPs, or attributes referenced by consumers. Evaluate dependencies and cutover before applying.

### 9.4. Destroy/create indicator due to missing migration

When renaming a resource label without a moved mapping, the plan may show the old address being destroyed and the new address being created:

```text
# aws_instance.app will be destroyed
- resource "aws_instance" "app" {
    id = "i-0123456789abcdef0"
  }

# aws_instance.application will be created
+ resource "aws_instance" "application" {
    id = (known after apply)
  }
```

This may indicate a forgotten `moved` block or state migration. If the goal is only to rename the label, stop and fix the mapping before applying.

### 9.5. Total add/change/destroy counts are insufficient to conclude

The plan summary can count a replacement in both the added and destroyed resource counts. Always read each resource, address, ID, `forces replacement` attribute, and dependency.

## 10. Distinguishing Rename, Replacement, and Import

### 10.1. Address rename

The real object does not change; only the Terraform address changes. Use a `moved` block or `state mv` to move the binding.

### 10.2. Replacement

The existing object is replaced by a new object. Terraform creates a new remote object and destroys the old object according to the plan order. Data, downtime, and consumers must be evaluated.

### 10.3. Import

Import attaches an existing object not yet managed by the current state to a resource address. It is not renaming an old binding and does not create a new object.

Example of importing an existing bucket:

```hcl
resource "aws_s3_bucket" "archive" {
  bucket = "company-existing-archive"
}

import {
  to = aws_s3_bucket.archive
  id = "company-existing-archive"
}
```

Import blocks from Terraform 1.5 allow describing imports in configuration and previewing results via plan. The ID format depends on the resource/provider. After import, review differences between HCL and actual state.

### 10.4. Decision table

| Question | Approach |
|---|---|
| Same remote object, only renaming resource label? | `moved` block or `state mv` |
| Same remote object, moving into module or changing key? | Moved mapping with exact old/new addresses |
| Remote attribute changes but provider supports update? | Review in-place update |
| Remote attribute forces recreation? | Review replacement and operational migration |
| Different object already exists without a binding? | Import to the correct address |
| Moving object to another state/backend? | Source/target handoff workflow with backup and freeze |

## 11. Lifecycle Meta-Arguments Do Not Replace Understanding the Plan

### 11.1. `create_before_destroy`

`create_before_destroy = true` tells Terraform to attempt creating the replacement before destroying the old one when conditions allow:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

This option changes the replacement order; it does not turn a replacement into a rename and does not preserve the old remote identity. Both instances must be able to coexist; check quotas, unique names, IPs, volumes, data, and traffic switching capability.

### 11.2. `prevent_destroy`

`prevent_destroy = true` makes Terraform error when a plan needs to destroy the resource while the block still exists:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
```

This is a guardrail, not a backup or migration mechanism. It does not prevent someone with permissions from deleting directly on the platform and ceases to apply if the resource block is removed from configuration.

### 11.3. Do not use `ignore_changes` to hide replacement

`ignore_changes` specifies attributes Terraform ignores when planning updates. It is not a fix for a wrong resource address, does not move bindings, and does not guarantee the provider will not require replacement due to another attribute.

Only ignore attributes with clearly defined external ownership. Do not use it to clean up a plan without understanding the cause of the diff.

## 12. Safe Refactoring Workflow

### Step 1: Define the change goal

Explicitly state whether the change is only a configuration address change or includes remote attribute changes. If both are present, split them into separate review parts when possible.

### Step 2: Confirm the right state and resource

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.app
```

Confirm the backend, workspace, account/region, resource address, and remote ID. Do not rely on the resource block name to guess the real object.

### Step 3: Choose the migration mechanism

- Address change within the same state: prefer `moved` blocks for changes managed via Git/modules; use `state mv` for controlled direct operations.
- Remote attribute change: let the provider plan the update or replacement and review the reason.
- Taking over another object: use import with the exact resource ID.
- Moving across states: establish a separate source/target procedure; do not treat moved blocks as cross-backend transactions.

### Step 4: Backup and coordination

Back up the state per backend instructions, protect the backup file, and pause other applies on the state during direct state operations. Backend locking helps prevent concurrent writes to a single state if supported, but does not replace coordination across multiple states.

### Step 5: Generate the plan and read every address

```bash
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
```

Check address migrations, remote IDs, changed attributes, `forces replacement`, dependent resources, and total create/update/destroy counts. If the plan contains unintended destroy/create actions, do not apply.

### Step 6: Verify after migration

```bash
terraform state list
terraform state show aws_instance.application
terraform plan
```

Confirm the new address points to the same remote ID as before refactoring. The subsequent plan should be stable and stop proposing migrations or unexpected replacements.

## 13. Comprehensive Example: Renaming a Label vs. Renaming the Real Resource

Suppose state manages a bucket:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"

  tags = {
    Environment = "prod"
  }
}
```

The team wants to rename the label `artifacts` to `build_storage` while keeping the same bucket. Add a moved block:

```hcl
moved {
  from = aws_s3_bucket.artifacts
  to   = aws_s3_bucket.build_storage
}

resource "aws_s3_bucket" "build_storage" {
  bucket = "platform-build-artifacts"

  tags = {
    Environment = "prod"
  }
}
```

The plan should show the address moved and not propose destroying/creating the bucket. The remote bucket name and ID remain unchanged.

Later, if the team changes `bucket` to `platform-build-artifacts-v2`, that is a real bucket name change. AWS S3 does not support renaming an existing bucket; the provider may propose replacement. The team needs to create the target bucket, copy data, sync policy/lifecycle/encryption, switch consumers, and only delete the old bucket after verification.

Both changes might appear in a single pull request, but they are fundamentally different. Splitting them into two steps helps reviewers confirm the address refactor independently before approving data migration.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking renaming a resource label renames the cloud resource | Failing to notice the state address changed | Distinguish label, remote ID, and service attributes |
| Renaming a label without a moved mapping | Terraform may propose destroy/create | Add a `moved` block or run controlled `state mv` |
| Using a moved block when actually wanting to create a new resource | Old binding gets wrongly attached to the new address | Confirm remote identity and goal before mapping |
| Changing a ForceNew attribute thinking it is just a rename | May delete real resources or lose data | Read `forces replacement` and create a migration plan |
| Running `state mv` in the wrong workspace | Bindings in another environment get altered | Verify backend/workspace and back up before running |
| Using import instead of moved mapping | May create duplicate bindings for the same object | Only import when the object has no binding in the target state |
| Enabling `create_before_destroy` and assuming zero downtime | New resource may fail to create or traffic may not switch | Check quotas, naming, data, and cutover |
| Treating `prevent_destroy` as a backup | Does not protect against out-of-band actions or block deletion | Maintain separate backups and access controls |
| Ignoring provider version | Plan/schema behavior may change after upgrade | Check `.terraform.lock.hcl` and release notes |
| Reading only the plan summary | Missing critical replacements or destroys | Review each resource and dependency |

## 15. Pre-Merge Refactor Checklist

- [ ] Clearly identified whether the change is to a Terraform address or a remote object.
- [ ] Confirmed backend, workspace, provider account, and region.
- [ ] Recorded old and new resource addresses.
- [ ] Verified remote ID prior to migration.
- [ ] Every label/module path/key change has an appropriate moved mapping.
- [ ] No two addresses in state own the same remote object.
- [ ] Changed remote attributes are classified as update or replacement.
- [ ] Read every `forces replacement` note in the plan.
- [ ] Evaluated downtime, data, endpoints, IPs, and consumer dependencies.
- [ ] Backed up state before direct operations.
- [ ] `create_before_destroy` is only used when both instances can coexist.
- [ ] `prevent_destroy` is not treated as a backup mechanism.
- [ ] Plan has no destroy/create actions outside the refactoring goal.
- [ ] After migration, the new address still points to the right remote ID.
- [ ] README or migration notes are updated if the module interface changed.

## 16. Self-Assessment Questions

1. How does a resource address differ from a remote object ID?
2. Why does changing `aws_instance.app` to `aws_instance.application` not necessarily require creating a new instance?
3. How does a `moved` block help Terraform handle bindings?
4. When should `terraform state mv` be used instead of a moved block?
5. What state changes can changing a `for_each` key cause?
6. How do you distinguish an in-place update from a replacement in a plan?
7. Why is changing an S3 bucket name different from changing an EC2 instance's `Name` tag?
8. How does import differ from moved mapping?
9. Does `create_before_destroy` eliminate replacement?
10. What should be verified after an address refactor?

Learners are ready to refactor safely when they can prove whether a change affects only the Terraform address or actually modifies the remote object, choose the right migration mechanism, and verify that the plan preserves resources outside the scope of change.
