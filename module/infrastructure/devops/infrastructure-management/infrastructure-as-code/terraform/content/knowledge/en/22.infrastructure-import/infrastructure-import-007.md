# Importing Resources Inside Modules or Using count and for_each

## 1. Why must resources be imported at their exact address?

In many environments, cloud resources already exist before a team adopts Terraform management. When placing them into a module or refactoring configurations from standalone resources to `count`/`for_each`, Terraform needs to know precisely which resource instance in the configuration represents the existing object.

Terraform identifies each instance by a resource address. When a resource is inside a module, the address includes the module path. When a resource or module uses `count`, the address includes an index; when using `for_each`, the address includes a key. If you import to the wrong address, Terraform may record the object under the wrong instance and subsequent plans will propose updating, replacing, or deleting resources unexpectedly.

The goal of import is to bind an actual object to the right resource instance in state. Import does not automatically create HCL configuration, does not migrate resources to a new architecture, and does not prove the current configuration matches the object. After importing, run plan to check discrepancies between configuration, state, and real resources.

## 2. Two ways to import resources: import blocks and CLI

Terraform supports two common methods:

| Method | Characteristics | When appropriate |
| --- | --- | --- |
| `import` block | Declares address and ID in HCL; reviewable via `terraform plan` then `apply` | Multiple resources, requiring declarative, reviewable, and auditable workflows |
| `terraform import` CLI | Imports a single resource instance directly into state via command | Controlled manual operations or small migration workflows |

Import blocks are supported from Terraform 1.5.0. `for_each` in import blocks is supported from Terraform 1.7.0. The `terraform import` CLI command has existed in earlier Terraform versions and remains useful for single operations.

Import block example:

```hcl
import {
  to = aws_instance.app
  id = "i-0123456789abcdef0"
}
```

CLI example:

```bash
terraform import aws_instance.app i-0123456789abcdef0
```

In both cases, `aws_instance.app` must be the address of a resource declared in configuration. The ID must follow the import format required by the provider for that resource type.

## 3. Configuring the resource before importing

Before importing, you need a resource block describing the type of resource to manage. Example:

```hcl
resource "aws_instance" "app" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"

  tags = {
    Name = "catalog-app"
  }
}
```

Only then should you declare the corresponding import. With an import block, you can place the block in the root module and point to a resource in the root or a child module. The target resource block must exist in the configuration loaded by Terraform.

With CLI import, Terraform does not automatically generate HCL configuration. If you import into state without a corresponding resource block, the next plan may propose creating or deleting objects per the existing configuration. Prepare an appropriate configuration first, then import and review the plan.

Do not use a `data` source instead of a managed resource if the goal is for Terraform to manage the resource lifecycle. Data sources only read information; import binds an object to a managed resource instance.

## 4. Understanding resource address structure in modules

A resource address inside a module has the general form:

```text
module.<module_call>.<resource_type>.<resource_name>
```

Example:

```text
module.network.aws_vpc.main
```

This address points to the `aws_vpc.main` resource inside the `network` module call. If a module contains nested child modules, each level is added to the path:

```text
module.network.module.subnets.aws_subnet.private
```

The address path is based on the module call name in the root/parent module, not on the directory name containing the module source. If the module call is renamed, the state address changes as well.

## 5. Importing resources inside a child module

Suppose the root module calls a network module:

```hcl
module "network" {
  source = "./modules/network"

  name       = "catalog-prod"
  cidr_block = "10.80.0.0/16"
}
```

In `modules/network/main.tf`, the resource is declared:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}
```

The full resource address is:

```text
module.network.aws_vpc.main
```

Import blocks are declared in the root module configuration, even when the target resource resides inside a child module. The root module can import the existing resource with an import block:

```hcl
import {
  to = module.network.aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
```

Or using the CLI:

```bash
terraform import module.network.aws_vpc.main vpc-0123456789abcdef0
```

The import block lives in the root module configuration, while `to` points to the resource declared inside the module. If the module source does not yet declare the target resource, adjust the module or choose a module with the appropriate resource before importing.

## 6. Addresses when a module call uses count

If a module call uses `count`, each module instance has an index immediately after the module name:

```hcl
module "network" {
  count  = length(var.environments)
  source = "./modules/network"

  name       = var.environments[count.index].name
  cidr_block = var.environments[count.index].cidr_block
}
```

Suppose you need to import a VPC into the second module instance; the address is:

```text
module.network[1].aws_vpc.main
```

Import block:

```hcl
import {
  to = module.network[1].aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'module.network[1].aws_vpc.main' vpc-0123456789abcdef0
```

Module indices start at `0`. Address `[1]` corresponds to the second module instance. The `count` value must produce an instance at that index in the current configuration; you cannot import into a non-existent index.

If the resource inside the module also uses `count`, the address includes both indices:

```text
module.network[1].aws_subnet.private[0]
```

The first index selects the module instance; the last index selects the resource instance inside the module.

## 7. Addresses when a module call uses for_each

When a module call uses `for_each`, the module address contains the map/set key:

```hcl
module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

If a module instance has key `prod`, the VPC resource inside has the address:

```text
module.network["prod"].aws_vpc.main
```

Import block:

```hcl
import {
  to = module.network["prod"].aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'module.network["prod"].aws_vpc.main' vpc-0123456789abcdef0
```

The key must exist in the `for_each` key set in the current configuration. If key `prod` is renamed to `production`, the state address changes; treat it as an address migration rather than an arbitrary string change.

## 8. Importing resources with count

When a resource block uses `count`, each instance is identified by an index:

```hcl
resource "aws_instance" "app" {
  count = length(var.instances)

  ami           = var.ami_id
  instance_type = var.instances[count.index].instance_type

  tags = {
    Name = var.instances[count.index].name
  }
}
```

To import the first server, the address is `aws_instance.app[0]`. Import block:

```hcl
import {
  to = aws_instance.app[0]
  id = "i-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'aws_instance.app[0]' i-0123456789abcdef0
```

For a resource inside a module, prepend the module path to the resource address, for example `module.compute.aws_instance.app[0]`.

`count` creates a contiguous sequence of instances from `0` to `count - 1`. If items can be inserted, deleted, or reordered in the list, an index can end up representing a different object on a subsequent plan. Ensure data ordering matches the instances to import and evaluate using `for_each` with stable keys when each object has its own identity.

## 9. Importing resources with for_each

With `for_each`, each instance is identified by a map key or set element:

```hcl
resource "aws_instance" "app" {
  for_each = var.instances

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

If the key is `web`, the resource address is:

```text
aws_instance.app["web"]
```

Import block:

```hcl
import {
  to = aws_instance.app["web"]
  id = "i-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'aws_instance.app["web"]' i-0123456789abcdef0
```

For a resource inside a `for_each` module, the address contains both the module key and the resource key:

```text
module.network["prod"].aws_subnet.private["app"]
```

Key `prod` selects the module instance; key `app` selects the resource instance inside the module. Both keys must exist in the configuration.

## 10. Using for_each in import blocks to import multiple instances

Starting in Terraform 1.7.0, import blocks support `for_each`. This lets you describe multiple imports with a single block instead of writing repetitive individual blocks.

Example input variable and resource:

```hcl
variable "instances" {
  type = map(object({
    instance_type = string
    import_id     = string
  }))
}

resource "aws_instance" "app" {
  for_each = var.instances

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Import block using the same key set:

```hcl
import {
  for_each = var.instances

  to = aws_instance.app[each.key]
  id = each.value.import_id
}
```

Example `terraform.tfvars`:

```hcl
instances = {
  web = {
    instance_type = "t3.small"
    import_id     = "i-0123456789abcdef0"
  }
  worker = {
    instance_type = "t3.medium"
    import_id     = "i-0abcdef0123456789"
  }
}
```

Terraform creates one import per known key in `var.instances`. Keys and values needed to evaluate `for_each`, the target address, and the ID must be known during the plan phase. Do not use lists or maps derived from attributes known only after apply to determine import addresses.

Do not place credentials or secrets inside import maps. Resource IDs are usually necessary identifiers, yet you should still review data policies and variable file access permissions.

## 11. Combining module for_each with import for_each

Suppose the root module creates multiple module instances by environment, each containing a VPC:

```hcl
variable "networks" {
  type = map(object({
    cidr_block = string
    vpc_id     = string
  }))
}

module "network" {
  for_each = var.networks
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

You can import the VPC for each module instance with:

```hcl
import {
  for_each = var.networks

  to = module.network[each.key].aws_vpc.main
  id = each.value.vpc_id
}
```

Here `each.key` selects the module instance, while the target resource is `aws_vpc.main` inside that module. If the resource inside the module also uses `for_each`, the address needs the corresponding resource key, for example:

```text
module.network["prod"].aws_subnet.private["application"]
```

Distinguish the key used to select the module instance from the key used to select the resource instance. Swapping the two keys causes Terraform to point to a non-existent address or the wrong target object.

## 12. Combining count on both module and resource

An address can contain multiple indices when both the module call and resource use `count`:

```text
module.network[0].aws_subnet.private[1]
```

In this address:

- `module.network[0]` selects the first module instance.
- `aws_subnet.private[1]` selects the second subnet instance inside that module.

Import block:

```hcl
import {
  to = module.network[0].aws_subnet.private[1]
  id = "subnet-0123456789abcdef0"
}
```

Before importing, verify both `count` levels produce the corresponding indices. If either the module or resource has a count of `0`, the instance address does not exist and cannot be used as an import target.

## 13. Index and key placement reference table

| Configuration | Resource address | Selected component |
| --- | --- | --- |
| Single resource in root | `aws_vpc.main` | Single resource instance |
| Resource `count` | `aws_vpc.main[0]` | Instance by index |
| Resource `for_each` | `aws_vpc.main["prod"]` | Instance by key |
| Resource in module | `module.network.aws_vpc.main` | Resource in module call |
| Module `count` | `module.network[0].aws_vpc.main` | Module instance by index |
| Module `for_each` | `module.network["prod"].aws_vpc.main` | Module instance by key |
| Both module and resource `count` | `module.network[0].aws_subnet.private[1]` | Indices at both levels |
| Both module and resource `for_each` | `module.network["prod"].aws_subnet.private["app"]` | Keys at both levels |

The full address determines where Terraform writes the object in state. Before importing, verify the address against configuration and how Terraform displays existing resources.

## 14. Using terraform import CLI for indexed/keyed addresses

The CLI command has the form:

```bash
terraform import ADDRESS ID
```

Example importing a `for_each` resource inside a module:

```bash
terraform import 'module.network["prod"].aws_subnet.private["app"]' subnet-0123456789abcdef0
```

Use single quotes around the address in Bash so the shell does not interpret square brackets or inner double quotes. In PowerShell, single-quoted strings can also be used to pass the address intact to Terraform.

CLI import updates state directly and does not produce a saved plan for prior review like the import block workflow. Therefore, before running:

- Confirm the exact backend and workspace.
- Back up state per policy.
- Ensure the target resource block and instance exist.
- Check the ID against the provider's import documentation.
- Ensure no other Terraform process is operating on the same state.
- Use backend state locking and least-privilege access.

After CLI import completes, use `terraform state show` and `terraform plan` to verify.

## 15. Choosing the right import ID per provider

Import IDs do not share one universal format across all resources. The provider defines how each resource type is identified. For example:

- Some resources use short cloud-assigned IDs such as `vpc-...`, `subnet-...`, or `i-...`.
- Some resources use names, ARNs, or full paths.
- Some resources use multi-part composite strings such as `project/region/name`.
- Some resources require combined IDs or special formats.

Do not guess an ID from the resource name or console URL. Look up the import documentation for the exact provider and resource type. Also verify the provider configuration points to the exact account/project/region containing the resource.

If an ID is syntactically valid yet points to an object in another account, the provider may fail to find it or import the wrong object if credentials have broad scope. Verify the environment and cloud identity before importing.

## 16. Checking after import

After an import block run, the typical workflow is:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Review the plan to determine whether the newly imported resource matches the configuration. If the plan has no unexpected changes, proceed with your team's review/apply workflow. If the plan proposes updates, replacements, or destroys, understand the cause before applying.

For CLI import, inspect state:

```bash
terraform state list
terraform state show 'module.network["prod"].aws_subnet.private["app"]'
```

`terraform state show` lets you view attributes read by the provider and stored in state. Compare against HCL to add or adjust configuration to match the desired state. Do not edit state manually just to make the plan disappear.

Import does not mean the resource has been fully checked for security, cost, or dependencies. Review critical attributes such as CIDR, encryption, IAM, tags, lifecycle, and dependent resources.

## 17. Distinguishing import from moved and state mv

Import and moving state addresses are two different operations:

| Operation | Purpose | Source object |
| --- | --- | --- |
| `import` | Bring an existing resource outside state into a resource address | Actual resource on the provider |
| `moved` block | Transition an old resource address to a new address in the same state | Resource already managed in state |
| `terraform state mv` | Move a state address via an administrative command | Resource instance already in state |

If a resource is already managed by Terraform at an old address and simply needs to move into a module or change keys, consider a `moved` block or `terraform state mv`. Do not re-import the same object into a new address while it is still managed at the old address.

Each remote object should be managed by exactly one resource address in the appropriate state. Recording the same object at multiple addresses can cause two resource blocks to act on one resource, resulting in unpredictable updates or deletions.

## 18. Common errors

| Error | Cause | Resolution |
| --- | --- | --- |
| Missing `module.` in address | Resource actually resides in a child module | Use the full address from the root module |
| Index placed at wrong level | Confusing module count with resource count | Read the address from outer to inner and identify each instance |
| Using non-existent key | Key missing from the `for_each` map/set | Verify the key set and keep keys stable |
| Importing into non-existent count index | Current `count` does not create that instance | Fix config/index first or choose a suitable design |
| Using wrong ID format | Each provider/resource has its own import rules | Look up the resource type's import docs |
| Missing target resource block | Import only binds to a configured resource address | Write the configuration before importing |
| Assuming import generates HCL | Import primarily updates state | Write/finalize the resource block and review the plan |
| Using import for a resource already at another address | Same object managed at two addresses | Use a `moved` block or `state mv` to transition the address |
| Running CLI import on an active state | May conflict with operations or concurrent state updates | Coordinate, back up, and use locking |
| Applying right after import without reading the plan | Config may mismatch existing resource | Review updates/replacements/destroys first |

## 19. Safe resource import workflow

1. Identify the existing resource, provider, account/project, region, and import ID.
2. Identify the target module path, module instance, and resource instance.
3. Verify the `count` index or `for_each` key exists in the configuration.
4. Write the resource block and necessary inputs to describe the desired resource.
5. Confirm backend, workspace, state locking, and create an appropriate backup.
6. Choose import blocks to review via plan/apply, or CLI import for controlled single operations.
7. With import blocks, run plan and inspect addresses/IDs; with CLI, inspect results using `state show`.
8. Review the post-import plan for mismatched attributes, replacements, destroys, and dependency impacts.
9. Adjust HCL or address migrations if needed, then re-run plan.
10. Apply subsequent changes only after review and approval.
11. Record the resource address, ID, environment, commit, and import evidence in a ticket/audit trail.

## 20. Conclusion

Importing resources inside modules or created with `count`/`for_each` requires determining the exact resource address at each level. Module calls place their index or key right after the module name; resource instances place their index or key after the resource name. When both levels use `count` or `for_each`, the address includes all corresponding components.

Import blocks declare imports in HCL and allow review via plan/apply; the `terraform import` CLI updates state directly. Both require a resource block and an exact import ID per the provider. For multiple instances, `for_each` import blocks from Terraform 1.7.0 map keys clearly. After importing, always verify state and plan, distinguish import from `moved`/`state mv`, keep backups, and ensure each real object is managed by only one resource address. This approach brings existing infrastructure into Terraform while maintaining control over state and resource lifecycles.
