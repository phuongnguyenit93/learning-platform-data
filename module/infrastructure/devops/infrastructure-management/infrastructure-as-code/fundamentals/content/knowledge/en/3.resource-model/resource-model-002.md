# Resource Identity in Configuration vs. Identity on the Target System

When managing infrastructure with Infrastructure as Code (IaC), a resource typically has two ways of being identified. In configuration code, it has a logical address that operators reference and the IaC tool tracks. On the target system—such as AWS, Azure, Google Cloud, or another platform—it has an identity assigned or defined by that system. These two identities are linked, but they are not the same value.

Distinguishing between them is essential when reading state, referencing resources, renaming or moving configuration blocks, importing existing resources, and interpreting change plans. In the **DEVOPS_IAC_FUNDAMENTALS** module, this model enables IaC to maintain a consistent mapping between the desired state in code and actual resources, thereby reproducing environments in a controlled manner.

## Two Layers of Identity

### Configuration Identity

**Configuration identity** is the logical name or address that IaC code uses to point to a specific resource declaration. It belongs to the configuration model and code organization. This address allows other parts of the configuration to reference the resource without knowing the target-system-assigned ID in advance.

In Terraform, a resource address typically includes:

- The module path, if the resource is inside a child module.
- The resource type defined by the provider, such as `aws_vpc`.
- The local name chosen by the configuration author, such as `main`.
- The index or key of each instance when using `count` or `for_each`.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = {
    app_a = "10.20.1.0/24"
    app_b = "10.20.2.0/24"
  }

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
}
```

The addresses in configuration are:

```text
aws_vpc.main
aws_subnet.private["app_a"]
aws_subnet.private["app_b"]
```

These are Terraform logical addresses. `main`, `private`, `app_a`, and `app_b` are names chosen by the configuration author; they are not necessarily the names or IDs used by the cloud provider.

### Remote Identity

**Remote identity** (identity on the target system) is how the actual platform identifies an existing object. It is usually an ID returned by the platform's API, though it can also be an ARN, resource name, URI, or a set of identifying attributes depending on the service and provider.

For example, after Terraform creates the VPC and two subnets, AWS might return IDs such as:

```text
VPC:      vpc-0a12bc34de56f7890
Subnet A: subnet-0123abcd4567ef890
Subnet B: subnet-0fedcba9876543210
```

These values are used by the target system to query, update, or delete the corresponding objects. Configuration authors typically do not assign these IDs themselves. The provider receives the API response and stores the necessary information in state.

A remote ID is not necessarily unique across all accounts and regions. An ID may only be meaningful within a specific account, project, subscription, region, or service. Therefore, both provider context and target scope must be considered when identifying an actual object.

## How Does Terraform Link the Two Identities?

Terraform uses **state** to record which objects a configuration address is managing. The basic link can be visualized as follows:

```text
Configuration address
  aws_subnet.private["app_a"]
            |
            | linked by state to
            v
Object on AWS
  subnet-0123abcd4567ef890
```

State also stores other details such as read attributes, provider metadata, and data used for planning. Therefore, state is not merely a list of IDs. However, the relationship between configuration address and remote object is one of its most important roles.

When running `terraform plan`, Terraform compares the configuration, state, and current data read from the target system through the provider. From that, the tool determines which objects need to be created, updated, kept unchanged, or replaced. The configuration address tells Terraform which declaration is being evaluated; the remote identity helps the provider locate the exact real object.

For example, a configuration references a subnet via its logical address:

```hcl
resource "aws_instance" "api" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
  subnet_id     = aws_subnet.private["app_a"].id
}
```

The expression `aws_subnet.private["app_a"].id` references the `id` attribute of the declared resource. The author does not need to hard-code `subnet-0123abcd4567ef890` in the configuration. Terraform can determine the dependency and pass the actual ID provided by the provider.

## Renaming a Configuration Address Is Not the Same as Changing Actual Resource Identity

Suppose a resource is currently managed under the address `aws_vpc.main`. The author renames the configuration block to `aws_vpc.production`:

```hcl
resource "aws_vpc" "production" {
  cidr_block = "10.20.0.0/16"
}
```

The configuration address has changed, even though the existing VPC on AWS is still the same object. If Terraform is not informed that the old address moved to the new address, the plan may treat the new declaration as a resource to create and the old address as a resource to destroy. This can lead to unintended replacement.

With Terraform versions supporting `moved` blocks, you can declare the address move:

```hcl
moved {
  from = aws_vpc.main
  to   = aws_vpc.production
}
```

This declaration tells Terraform that the resource previously managed at the old address is now managed at the new address. It moves the link in state without requiring a new VPC to be created just for a logical rename. For other applicable versions or scenarios, `terraform state mv` can be used; state operations must be executed in a controlled manner and on the correct backend/workspace.

Conversely, a configuration address can remain the same while the remote identity changes. For example, when an attribute change forces Terraform to replace a virtual machine, the address `aws_instance.api` may stay the same, while the new VM ID will differ from the old ID. The configuration address answers the question "which declaration in the configuration manages this resource?", while the remote identity answers "which specific object exists on the platform?".

## `count`, `for_each`, and Address Stability

When a resource block creates multiple instances, the block name alone is insufficient to identify each instance. Terraform appends an index or key to the address.

With `count`:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
```

The two addresses are `aws_instance.worker[0]` and `aws_instance.worker[1]`. Indices are tied to position in the instance list. If the input list changes order or an element is removed from the middle, the meaning of the indices can shift and cause unexpected updates or replacements in the plan.

With `for_each`:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    api    = "t3.small"
    batch  = "t3.medium"
  }

  ami           = "ami-0123456789abcdef0"
  instance_type = each.value
}
```

The addresses are `aws_instance.worker["api"]` and `aws_instance.worker["batch"]`. The string key becomes part of the address. Meaningful and stable keys generally make instance tracking clearer as the collection is expanded or modified.

If the key `api` is renamed to `service-api`, the configuration address changes as well. Terraform must be instructed to move the old address to the new address if it is still the same object to keep managing:

```hcl
moved {
  from = aws_instance.worker["api"]
  to   = aws_instance.worker["service-api"]
}
```

Choose keys based on business identity or stable instance roles, such as `api`, `batch`, or `private-a`. Avoid using values that change frequently, such as a temporary list position, when a position change is not meant to replace the resource.

## Managing Existing Resources with Import

A resource may have been created manually or by another system before IaC was introduced to manage it. In that case, the remote identity already exists, but Terraform's state does not yet link it to the corresponding configuration address.

The general import workflow includes:

1. Write the resource declaration with the desired logical address.
2. Identify the exact remote ID and the proper provider, account, project, or region context.
3. Import the remote object into the corresponding configuration address.
4. Run a plan, adjust the configuration to reflect the desired state, and review any proposed changes.

Example using `import` block syntax:

```hcl
import {
  to = aws_vpc.production
  id = "vpc-0a12bc34de56f7890"
}
```

In this example, `to` is the address in the configuration; `id` is the VPC's identity on the target system. Import creates a management link in state, not a command to create a new VPC. After importing, still verify the configuration and plan to prevent Terraform from proposing unwanted changes. Exact syntax and import capabilities depend on the provider and Terraform version.

A remote object should not be attached simultaneously to multiple independent management addresses in the same or different states if those workflows intend to modify its lifecycle. Multiple owners managing one object can cause conflicting plans, configuration overwrites, or accidental deletion. Define a clear single state owner for every managed resource.

## Distinguishing Common Operations

| Operation | Configuration identity | Target-system identity | Meaning |
| --- | --- | --- | --- |
| Rename `aws_vpc.main` to `aws_vpc.production` and declare `moved` | Changes | Stays the same | Transfers management address for the same object |
| Replace a VM due to an in-place-incompatible change | Stays the same | Changes | Same address manages a new object |
| Import an existing VPC | New address declared or chosen | Already existed | Creates a link between state and actual object |
| Rename a `for_each` key | Changes | Can remain the same object if moved properly | Changes instance address in configuration |
| Remove declaration without moving or retaining resource in state | Removed | May be destroyed per plan | Risks deleting the remote object if Terraform still manages it |

## Common Pitfalls and How to Prevent Them

**Confusing local names with remote IDs.** The name `aws_vpc.main` is assigned by the configuration, whereas `vpc-...` is returned by AWS. Do not use logical names as if they were API IDs, and do not assume remote IDs can be arbitrarily invented.

**Renaming a resource and applying immediately.** Changing labels or module paths changes addresses in state. Before applying, read the plan and use a `moved` block or appropriate state move operation if this is a refactor of the same resource.

**Choosing unstable instance keys.** With `for_each`, the key is part of the address. With `count`, the index depends on ordering. Consider the key's meaning and impact when collections change.

**Importing the wrong object or wrong scope.** A valid-looking ID may still belong to a different account, project, or region. Verify the provider, credentials, and target scope before importing.

**Allowing multiple states to manage the same object.** This can create competing configuration sources. Define clear ownership and use output sharing or appropriate references between states.

**Manually editing state.** State contains structures and metadata Terraform needs to manage resources. Do not edit state contents directly in a plain text editor. Use supported state commands, back up state, and lock state according to established procedures.

## Pre-Change Verification Workflow for Identity Changes

Before a rename, module move, `for_each` key change, or import, perform the following steps:

1. Identify the current address and intended address of the resource.
2. Confirm the remote identity, provider, and account/region scope of the actual object.
3. Determine whether the goal is to continue managing the same object or intentionally create a new object.
4. If managing the same object, declare the address move or perform the import properly to preserve the state link.
5. Run `terraform plan` and carefully review all create, update, replace, destroy, or import operations.
6. Only apply when the plan accurately reflects intent and has been reviewed according to the environment's workflow.

When reading an address like `module.network.aws_subnet.private["app_a"]`, treat it as the locator name of the resource in the configuration model. When reading a value like `subnet-0123abcd4567ef890`, treat it as the object's identifier on the target system within a specific provider scope. State maintains the link between these two layers; managing that link accurately allows IaC to refactor, import, and change infrastructure while keeping resource lifecycles under control.
