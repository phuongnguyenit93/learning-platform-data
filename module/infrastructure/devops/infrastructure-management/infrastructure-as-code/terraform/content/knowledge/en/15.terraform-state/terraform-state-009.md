# Managing an infrastructure object under one clear owning address

Terraform needs to know which resource address in configuration is responsible for managing each infrastructure object. State stores the relationship between that address and the identifier of the real-world object on the platform. When one object is attached to multiple addresses or multiple independent states, configurations can simultaneously try to update, replace, or delete it.

Therefore, each Terraform-managed object must have a single owning address within one clearly defined state. Other modules or stacks can consume information about the object via outputs, data sources, or an appropriate shared interface. When an address needs to change or ownership needs to transfer, move the binding in state following a controlled procedure so Terraform continues recognizing the exact object.

## 1. Learning objectives

After this lesson, learners can:

- Explain the relationship between a resource block, resource address, state binding, and platform object identifier.
- Read resource addresses in root modules, child modules, `count`, and `for_each`.
- Identify a single authoritative owning state and address for each object.
- Distinguish changing a Terraform address from changing or recreating an infrastructure object.
- Move addresses within the same state using a `moved` block or `terraform state mv`.
- Import an existing object into the right resource address.
- Use `terraform state rm` when stopping management or handing over ownership.
- Plan moving an object between two states without letting two stacks manage it simultaneously.
- Verify state, locks, and plans before modifying bindings.

## 2. Ownership model in Terraform

### 2.1. Resource blocks describe management intent

A resource block declares the object type and desired configuration. For example:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"

  tags = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}
```

`aws_s3_bucket` is the resource type provided by the provider; `artifacts` is the identifier name within the current module. This name is neither the bucket name in AWS nor the remote ID. It forms part of the resource address that Terraform uses to look up the binding in state.

### 2.2. Resource addresses identify ownership location

A resource address is the unique address of a resource instance within a configuration/state. Common forms include:

| Case | Resource address |
|---|---|
| Resource in root module | `aws_vpc.main` |
| Resource with `count` | `aws_instance.worker[0]` |
| Resource with `for_each` | `aws_instance.worker["api"]` |
| Resource in child module | `module.network.aws_subnet.private` |
| Module with `for_each` and inner resource | `module.application["prod"].aws_instance.app` |
| Resource with `for_each` in child module | `module.network.aws_subnet.private["zone-a"]` |

The full address includes the module path, resource type, resource name, and instance key if applicable. When running `terraform state list`, Terraform displays the addresses that currently have bindings in the selected state.

### 2.3. State bindings connect addresses to real-world objects

State stores information so Terraform knows which resource address corresponds to which object on the platform. Simple example:

```text
Resource address: aws_s3_bucket.artifacts
Remote object ID:  platform-build-artifacts
Provider:         registry.terraform.io/hashicorp/aws
```

The Terraform address is an internal name in configuration; the remote ID is the identifier used by the provider/platform. These two values serve different roles. Renaming a resource block does not automatically rename the remote bucket; renaming the remote bucket does not automatically update the resource address.

During plan, Terraform compares configuration against the binding in state and status read from the provider. If the binding is lost or at the wrong address, Terraform may assume the object is unmanaged and propose creating a new one.

### 2.4. The one-object, one-owner rule

For an API object managed by Terraform, maintain one authoritative owning binding: one resource address in one designated state. Avoid importing the same object into multiple addresses or multiple independent states.

Risk example:

```text
State platform-network:
  aws_vpc.shared -> vpc-0123456789abcdef0

State application-prod:
  aws_vpc.shared -> vpc-0123456789abcdef0
```

Both states believe they manage the same VPC. One stack may change the CIDR or tags; the other stack may read stale state and propose updating them back. A destroy command in either stack can also delete the VPC that the other stack depends on.

This principle applies to the same object managed by a provider. Some providers have separate resources to manage independent parts or associations of a system; in such cases, follow the ownership model specified by the provider documentation and avoid having two resources overwrite the same set of attributes.

## 3. Distinguishing ownership from referencing

### 3.1. Resources manage lifecycle

When a stack is responsible for creating, updating, and deleting an object, declare a resource:

```hcl
resource "aws_vpc" "shared" {
  cidr_block = "10.70.0.0/16"

  tags = {
    Name      = "platform-shared-vpc"
    ManagedBy = "Terraform"
  }
}
```

This stack's state holds the binding `aws_vpc.shared` to the real VPC. Other configurations should not declare a resource to re-manage that same VPC.

### 3.2. Data sources only read information

An application stack can read the VPC managed by the platform stack:

```hcl
variable "shared_vpc_id" {
  type        = string
  description = "ID of the VPC managed by the platform stack"
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application workloads"
  vpc_id      = data.aws_vpc.shared.id
}
```

The application stack owns its security group, while the VPC remains under the platform stack's management. A data source does not create a lifecycle binding for the VPC and does not delete the VPC when the data block is removed from configuration.

### 3.3. Sharing data via outputs

If a root module calls child modules within the same configuration, use module outputs rather than reaching into internal resources:

```hcl
module "network" {
  source = "./modules/network"
}

resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = module.network.vpc_id
}
```

Across independent stacks, IDs can be shared via published outputs, remote state, or data sources. Remote state may contain more sensitive data than the outputs a consumer needs; grant least-privilege read access and consider a dedicated registry or configuration system if only a few public attributes are required.

## 4. Checking current owning addresses

Before changing configuration or state, identify the backend, workspace, and address currently owning the object.

### 4.1. Confirming the right state

```bash
terraform workspace show
terraform workspace list
terraform state list
```

State is determined by the backend and workspace in use. The same resource address in two different workspaces represents two independent bindings. Do not assume `aws_vpc.shared` in workspace `dev` and `aws_vpc.shared` in workspace `prod` are the same object or share ownership.

Before running state commands, confirm:

- The right root module directory.
- The right backend and workspace.
- The right provider account, project/subscription, and region.
- The right state designated by the team to manage the object.
- No other apply operation is running on the same state.

### 4.2. Listing and inspecting a binding

```bash
terraform state list
terraform state show aws_vpc.shared
```

`state list` displays addresses currently tracked by state. `state show` displays attributes of a single instance, including the remote ID and configured or computed values. Results may contain sensitive information; do not put raw output into public logs or tickets.

### 4.3. Reconciling with configuration and platform

For each object needing verification, cross-check three sides:

1. Resource address in `.tf` files.
2. Binding and remote ID in state.
3. Real-world object queried on the platform using the exact account/project and region.

If the three sides do not match, stop before applying. Determine whether the address changed, the binding was lost, the object was replaced outside Terraform, or another state is managing it.

## 5. Changing an address while keeping the same object

Renaming a resource or moving a resource into a module is a configuration refactor. If the remote object remains the same object and only the Terraform address changes, move the binding so Terraform does not mistakenly think one resource was deleted and another created.

### 5.1. Using a `moved` block

Starting in Terraform 1.1, a `moved` block can be declared to describe the old and new addresses. Example of renaming a resource within the same root module:

```hcl
moved {
  from = aws_instance.old_app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

During plan, Terraform recognizes that the old binding needs to move to the new address. The goal is to preserve the real-world object without creating or deleting the instance just because the resource name in HCL changed.

`moved` blocks can also describe certain refactors from a root module into a child module or instance address changes. The `from` address must be a valid old address in state; the `to` address must match the new configuration.

### 5.2. Retaining `moved` blocks in published modules

For shared modules, retain `moved` blocks through a compatibility period so users can upgrade from old addresses. When Terraform runs plan against an old state, the block guides moving the binding.

Do not remove move blocks too early if users might still upgrade directly from a prior version. If removed, users skipping an intermediate version will no longer have guidance for moving the address.

### 5.3. Using `terraform state mv`

When needing to operate directly on state instead of putting migrations into configuration, you can use `terraform state mv`:

```bash
terraform state mv \
  aws_instance.old_app \
  aws_instance.application
```

This command moves the binding from the old address to the new address in the selected state. It does not change the ID or recreate the instance on the platform.

`state mv` is a state-writing operation. Before running it, take a secure backup of state, confirm the backend/workspace, and halt concurrent operations. After moving, run `terraform plan` to confirm the new address is recognized and there are no unexpected creates/destroys.

### 5.4. When to use a moved block vs. state mv?

| Approach | Suitable when | Characteristics |
|---|---|---|
| `moved` block | Refactors managed via Git or published modules | Migration can be reviewed, shared, and reused across version upgrades |
| `terraform state mv` | Needing direct state manipulation in a controlled one-time cutover | Changes binding immediately in the selected state |

Do not arbitrarily run both for the same move. Pick one mechanism, generate a plan after the change, and confirm Terraform recognizes the right address.

## 6. Importing an existing object into an owning address

When an object already exists but is not yet managed by state, import attaches that object to a resource address. Import does not create a new object; it records a binding so Terraform can manage it from that point onward.

### 6.1. Declaring the resource before importing

For example, a manually created bucket needs ownership transferred to the root module:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"

  tags = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}
```

The resource block must accurately describe the existing object and desired state. If configuration differs from reality, the post-import plan may propose updates or replacements. Do not apply until differences are understood.

### 6.2. Using an import block

Starting in Terraform 1.5, imports can be described in configuration:

```hcl
import {
  to = aws_s3_bucket.artifacts
  id = "platform-build-artifacts"
}
```

Run `terraform plan` to see which object Terraform will import and any accompanying changes. Once the plan is right, apply following the team's approval workflow. After import succeeds, you may keep or remove the import block per repository policy; the resource block must still remain to manage the object.

### 6.3. Using the `terraform import` command

You can import via the CLI:

```bash
terraform import aws_s3_bucket.artifacts platform-build-artifacts
```

The ID format depends on each resource/provider; always check the import documentation for the specific resource. The CLI command writes the binding to state but does not automatically generate the full resource configuration. After importing, write or adjust HCL to reflect the desired state and run plan.

### 6.4. Import into one address only

Before importing, check whether the object is already managed in another state. If another state is the owner, do not import directly into the new state, as that creates two independent bindings for the same object.

If ownership needs to be transferred, follow the two-state handover procedure in the next section. If you only need to read IDs or attributes, use a data source instead of importing.

## 7. Stopping management without deleting the object

`terraform state rm` removes a binding from state without calling the provider to delete the remote object:

```bash
terraform state rm aws_s3_bucket.artifacts
```

This is an "untrack" operation in the current state, not a destroy. If the resource block remains in configuration, the next plan may propose creating a new object at that address because state no longer has a binding.

### 7.1. When to use state rm?

Possible use cases:

- Handing over an object to another state.
- The object will be managed by another tool and Terraform needs to stop tracking it.
- An incorrect binding needs to be removed before re-importing the right object.
- An object is split out of the current root module's management scope.

Do not use `state rm` to fix a confusing plan before identifying the root cause. Removing a binding fixes neither configuration nor infrastructure, and may cause Terraform to propose creating a new resource in the next plan.

### 7.2. Distinguishing the operations

| Operation | Binding in state | Real-world object on platform |
|---|---|---|
| `terraform state mv` | Moves to new address | Unchanged |
| `moved` block | Instructs Terraform to move address when processing plan | Unchanged |
| `terraform import` | Creates binding at target address | Unchanged |
| `terraform state rm` | Removes binding from current state | Unchanged |
| `terraform destroy` or applying a destroy plan | Removes binding after destroy succeeds | Requested to be deleted via provider |

Read the exact impact of a command before running it. In particular, `state rm` and `destroy` have different goals even though both can cause a resource to disappear from state.

## 8. Transferring ownership between two states

Moving an object from a source state to a destination state is a sensitive operation because locking typically protects each state individually. Two different backends do not automatically coordinate a single transaction.

### 8.1. Preparing before handover

Before making changes, identify:

- Source state: current backend, workspace, and resource address.
- Destination state: new backend, workspace, and resource address.
- Remote object ID and owning provider/account/region.
- Resource configuration in the destination state must match the existing object.
- Who is authorized to perform the operation and the apply freeze window.
- Where source and destination state backups are securely stored.
- Recovery plan if import or verification fails.

Do not move an object until the receiving party's management authority and post-handover operational responsibilities are clearly agreed upon.

### 8.2. Controlled handover procedure

A general workflow:

1. Announce the handover window and pause all plans/applies that could modify either state.
2. Confirm the exact object ID and address in the source state with `terraform state show`.
3. Back up both source and destination states via backend mechanisms; protect backups as sensitive data.
4. Remove the corresponding resource block from the source configuration so the source stack no longer demands managing the object.
5. Use `terraform state rm` on the source state to remove the binding without deleting the real-world object.
6. In the destination configuration, declare a resource block reflecting the existing object.
7. Import the object into the exact address in the destination state using an import block or `terraform import`.
8. Run plan in the destination state and verify there are no unintended duplicate creations, replacements, or updates.
9. Run plan in the source state and confirm the object is no longer proposed for destruction or recreation.
10. Confirm ownership, outputs, and handover documentation; only then re-enable apply workflows.

Between removing the source binding and importing into the destination state, the real-world object still exists without any state managing it. Therefore, freeze change operations on both stacks throughout the entire window. Do not import into the destination first and remove from the source afterward, as that creates a period where two states claim ownership simultaneously.

### 8.3. Locking does not replace coordination between two states

A backend supporting locking prevents multiple processes from writing to the same state concurrently. However, a lock on the source state does not automatically lock the destination state. A coordination process is required to ensure no other job runs between handover steps.

Do not use `-lock=false` to bypass locks during ownership transfers. If a lock appears hung, check running processes and backend guidance before acting; do not delete a lock simply because a command is waiting.

### 8.4. Post-handover verification

After completion:

- `terraform state list` in source no longer contains the old address.
- `terraform state list` in destination contains the new address.
- `terraform state show` in destination displays the exact remote ID.
- Plan in destination does not propose unexpected creations or replacements.
- Plan in source no longer proposes destroying or recreating the handed-over object.
- Consuming stacks use outputs or data sources from the new interface.
- Ownership documentation clearly records the state, workspace, resource address, and responsible team.

If the destination import fails after removing the source binding, maintain the freeze. Verify the destination has no binding, then restore ownership by re-importing into the source state or executing an approved recovery plan. Do not recover by manually overwriting state JSON.

## 9. Keeping resource addresses stable

### 9.1. Using stable keys with for_each

`for_each` creates instance addresses based on keys. Keys should reflect the stable identity of an object, not a temporary position in a list:

```hcl
variable "services" {
  type = map(object({
    instance_type = string
    ami           = string
  }))
}

resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

With key `api`, the address is `aws_instance.service["api"]`. Adding key `worker` creates a new instance without changing the `api` address. If key `api` is renamed to `backend`, Terraform may treat it as the old address being deleted and the new address being created.

### 9.2. Using moved blocks when a key rename is purely a refactor

If a key is renamed while referring to the exact same object, you can describe the address move:

```hcl
moved {
  from = aws_instance.service["api"]
  to   = aws_instance.service["backend"]
}
```

Use only when both addresses represent the same object to be preserved. If the new key truly represents a different service, let Terraform create and destroy according to the desired plan.

### 9.3. Avoiding reliance on count indices

`count` creates addresses by index `[0]`, `[1]`, `[2]`. If an input list changes order or has an element removed from the middle, the same index can represent different data. This can cause unexpected attribute updates or replacements.

For objects with natural identifiers, a map with `for_each` generally yields clearer and more stable addresses. If still using `count`, ensure list ordering is controlled and understand the impact of adding, removing, or reordering elements.

## 10. Protecting and operating state

State contains mappings, resource attributes, and potentially sensitive data. State operations must be treated as operations on critical operational data.

Practices to apply:

- Use a remote backend with restricted access and encryption at rest.
- Enable locking if supported by the backend.
- Back up state before `state mv`, `state rm`, or ownership transfers.
- Do not commit state, plans, or state backups to repositories.
- Do not edit state JSON directly with an editor.
- Do not share `state show` or `state pull` output without removing sensitive data.
- Grant state read/write permissions only to necessary identities.
- Document the backend, workspace, address, and responsible owner in operational docs.

You can inspect state with `terraform state list` and `terraform state show`. `terraform state pull` outputs the current state to stdout; if redirected to a file for backup, that file must be protected as a complete copy of state.

Do not use `terraform force-unlock` unless you have verified for certain that the lock belongs to an abnormally terminated operation and followed backend procedures. Unlocking mistakenly while a process is still writing can corrupt state.

## 11. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Importing the same remote ID into two states | Two stacks update or delete the same object concurrently | Pick one owning state; other stacks use data sources/outputs |
| Renaming a resource block without moving the binding | Plan may propose destroy/create | Use a `moved` block or `terraform state mv` |
| Confusing resource address with remote ID | Importing or querying the wrong object | Cross-check Terraform address and provider-assigned ID |
| Using state rm to delete a resource | Real object remains while Terraform stops tracking it | Use destroy if goal is deletion; use state rm only to drop binding |
| Deleting a resource block without handing over state | Plan may propose destroying the object | Plan ownership transfer before removing configuration |
| Changing a for_each key without a moved mapping | Instance address changes and may create/destroy | Keep keys stable or declare old/new address mapping |
| Importing into destination state while source still manages it | Two states hold bindings simultaneously | Freeze applies and perform sequential handover |
| Running state commands in the wrong workspace | Bindings of another environment are modified | Confirm backend and workspace before commands |
| Skipping backups and locking | Increases risk of losing or overwriting state | Back up, lock, and coordinate operations |

## 12. Standard workflow before changing ownership

1. Identify the real-world object by provider ID and account/region.
2. Identify the owning state, workspace, and resource address.
3. Clarify the goal: address refactor, initial import, stop tracking, or state handover.
4. Select the right operation: `moved`, `state mv`, import, or `state rm`.
5. Back up state and pause jobs that may write to related states.
6. Execute configuration/state changes in the reviewed sequence.
7. Run `terraform state list` and `terraform state show` to verify the binding.
8. Run full plans on related states and read all actions.
9. Confirm a single unique owner and update operational documentation.
10. Re-enable apply after both the receiving and handing-over parties confirm.

## 13. Review checklist

- [ ] Confirmed the right backend, workspace, and account/region.
- [ ] Identified current resource address and remote object ID.
- [ ] Object has only one authoritative owning state.
- [ ] Other stacks only reference via outputs, data sources, or shared interfaces.
- [ ] Distinguished address refactoring from changing the remote object.
- [ ] Chose `moved`, `state mv`, import, or `state rm` matching the goal.
- [ ] `for_each` uses stable keys and has a plan when keys change.
- [ ] Backed up state and confirmed locking before write operations.
- [ ] If moving between two states, froze applies on both stacks.
- [ ] Verified source/destination addresses and remote ID after the operation.
- [ ] Plans on all related states show no unexpected creates/destroys.
- [ ] State, backups, and logs are protected as sensitive data.
- [ ] New ownership is recorded in operational documentation.

## 14. Self-assessment questions

1. How do a resource address and a remote object ID differ?
2. What does a state binding tell Terraform?
3. Why should an object not be imported into two independent states?
4. When renaming a resource block while keeping the real object intact, when should you use a `moved` block versus `state mv`?
5. Do import blocks and `terraform import` create new objects on the platform?
6. How does `terraform state rm` differ from `terraform destroy`?
7. Why does transferring ownership between two backends require freezing applies on both sides?
8. How do `for_each` keys affect resource addresses and state bindings?
9. How should other stacks consume objects managed by the platform stack?
10. What must be verified after completing a state handover?

Learners are ready to manage ownership when they can accurately identify the state and address owning an object, execute refactors or imports without creating duplicates, and hand over between stacks following a workflow with backups, locking, and plan verification.
