# Reading Resource Identifiers and Resource Addresses in Configurations

## Why understand resource addresses?

In Terraform, every resource is declared with a resource type and a local name within a module. Terraform combines these components to form a **resource address**. The address specifies exactly which object in the configuration or state is being referred to, even when the object resides deep inside a child module or has multiple instances created by `count` or `for_each`.

Resource addresses appear in many daily operations: reading `terraform plan` output, inspecting state, moving resources in state, importing existing resources, or referencing attributes between resources. Confusing an address with a display name on a cloud platform or a provider-assigned ID can cause you to inspect the wrong object or act on the wrong part of state.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, reading resource addresses accurately helps you understand the dependency graph, control state, and review changes before `apply`. This lesson focuses on the address structure of resources and data sources, how addresses change across modules and instances, and how to use addresses safely in Terraform commands.

## Basic structure of an address

For a single resource in the root module, the address has the form:

```text
<resource_type>.<resource_name>
```

Example:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

The address of this resource is `aws_instance.web`:

- `aws_instance` is the resource type, identifying the type of object provided by the provider.
- `web` is the local name (resource name) chosen by the author within the module.

The name `web` only needs to be unique among resources of the same type in that module. You can declare a resource of a different type also named `web`, but you cannot declare two `aws_instance` resources named `web` in the same module. This name allows the configuration to reference the resource; it is not necessarily the virtual machine's name in the cloud console.

A resource can have many attributes. To access an attribute in an HCL expression, append the attribute name after the address:

```hcl
output "web_instance_id" {
  value = aws_instance.web.id
}

output "web_private_ip" {
  value = aws_instance.web.private_ip
}
```

`aws_instance.web` is the resource address; `.id` and `.private_ip` are the referenced attributes. The actual instance ID is returned by the provider, whereas the resource address is determined by the Terraform configuration.

## Resource addresses in child modules

When a resource lives inside a child module, the address begins with the module path. Each `module.<module_name>` component identifies a module call in the parent module.

For example, the root module calls the `network` module:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.60.0.0/16"
}
```

Inside `modules/network/main.tf`, there is a resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
```

The full address of the resource is:

```text
module.network.aws_vpc.main
```

If the `network` module in turn calls a child module `subnets`, a subnet resource inside that module has a nested address:

```text
module.network.module.subnets.aws_subnet.private
```

The full address starts from the root module and traverses each module call down to the target resource. The directory name `modules/network` does not form the address by itself; the `network` segment in the address comes from the label of the `module "network"` block in the calling configuration.

A single module can be called multiple times with different labels:

```hcl
module "primary_network" {
  source   = "./modules/network"
  vpc_cidr = "10.60.0.0/16"
}

module "analytics_network" {
  source   = "./modules/network"
  vpc_cidr = "10.70.0.0/16"
}
```

Both modules use the same source, yet they are two distinct module instances. The VPC resources inside them have the addresses `module.primary_network.aws_vpc.main` and `module.analytics_network.aws_vpc.main`, respectively.

## Addresses when using count

When a resource or module uses `count`, Terraform creates a sequence of instances numbered starting from `0`. Each instance address includes the index in square brackets:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

The two instance addresses are:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

The unindexed address `aws_instance.worker` is generally used to refer to the entire resource collection in HCL expressions, while a specific instance requires an index. When reading state or running commands targeting a single instance, use the indexed address.

`count` can also be applied to modules:

```hcl
module "network" {
  count    = 2
  source   = "./modules/network"
  vpc_cidr = var.network_cidrs[count.index]
}
```

The VPC resource inside each module instance has the address:

```text
module.network[0].aws_vpc.main
module.network[1].aws_vpc.main
```

Because indices are positional, when the input list changes order or shrinks, some indices may come to represent different items than before. For collections of objects with stable identities, `for_each` generally keeps addresses clearer and less prone to shifting.

## Addresses when using for_each

`for_each` creates instances keyed by map keys or set elements. Instance addresses use the key in square brackets; for maps, the key is represented as a string:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api    = "t3.small"
    worker = "t3.micro"
  }

  ami           = var.ami_id
  instance_type = each.value
}
```

The addresses of the two instances are:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

The key is part of the address and must be known at plan time. If you change the key `worker` to `batch`, Terraform treats it as a different instance address; the plan may propose destroying the old instance and creating a new one, unless you declare an address move using the appropriate mechanism.

`for_each` can also be used on modules:

```hcl
module "network" {
  for_each = {
    primary   = "10.80.0.0/16"
    secondary = "10.90.0.0/16"
  }

  source   = "./modules/network"
  vpc_cidr = each.value
}
```

Resources inside the module have addresses such as:

```text
module.network["primary"].aws_vpc.main
module.network["secondary"].aws_vpc.main
```

Comparison of the two iteration approaches:

| Declaration style | Instance identifier component | Example address |
|---|---|---|
| Neither `count` nor `for_each` | A single instance | `aws_instance.web` |
| `count` | Integer index starting at 0 | `aws_instance.web[0]` |
| `for_each` with map | Map key | `aws_instance.web["api"]` |
| `for_each` with set | String element of the set | `aws_instance.web["worker"]` |

With `for_each`, choose keys with stable business meaning such as `api`, `worker`, or `primary`. Avoid generating keys from random values or unintentionally changing data, because changing a key changes the instance address.

## Data source addresses

A data source is used to read information from a provider, rather than being a resource whose lifecycle Terraform creates and manages in the same way. Data source addresses carry the `data.` prefix:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.micro"
}
```

The data source address is `data.aws_ami.ubuntu`. The expression `data.aws_ami.ubuntu.id` reads the `id` attribute returned by the provider. The resource address that creates the virtual machine is `aws_instance.web`. The two addresses are distinct even though the resource uses data from the data source.

Data sources can reside in child modules and use `count` or `for_each`. Example addresses include:

```text
data.aws_availability_zones.available
data.aws_subnet.selected[0]
data.aws_ami.by_environment["production"]
module.network.data.aws_subnets.private
module.network["primary"].data.aws_subnets.private
```

The `data.` prefix distinguishes `data` blocks from `resource` blocks. Data sources are usually read during plan when inputs are known; if they depend on values only available after apply, Terraform may defer reading and display the attributes as `(known after apply)`.

## Distinguishing resource addresses from other kinds of names

In a Terraform project, several strings can describe the same object while belonging to different frames of reference:

| Value | Example | Meaning |
|---|---|---|
| Resource address | `aws_instance.web` | Identifier in Terraform configuration and state |
| Instance address | `aws_instance.web["api"]` | Identifier of one instance in a repeated resource |
| Module address | `module.network` | Identifier of a child module call |
| Data source address | `data.aws_ami.ubuntu` | Identifier of a data-reading block |
| Provider configuration | `aws.secondary` | Selects an aliased provider configuration in a module |
| Cloud-assigned ID | `i-0123456789abcdef0` | Object identifier on the AWS platform |
| ARN | `arn:aws:s3:::example-logs` | Resource name formatted per AWS specification |
| Display name | `application-web-prod` | Label stored by configuration or platform for operators |

A Terraform address is constructed from module structure, resource type, local name, and instance key if present. It is not the ID or ARN of the object on the cloud. When the provider returns `aws_instance.web.id`, that is the resource's attribute value; `aws_instance.web` remains the address Terraform uses to locate the right resource in state.

Similarly, `aws.secondary` is a reference to a provider configuration alias, not a resource address. Setting `provider = aws.secondary` inside a resource specifies which provider configuration performs operations; it does not change that resource's address.

## Addresses in HCL expressions and CLI commands

In HCL, you typically reference resources using expression-style addresses:

```hcl
resource "aws_security_group" "web" {
  name   = "web"
  vpc_id = aws_vpc.main.id
}

output "web_security_group_id" {
  value = aws_security_group.web.id
}
```

In the CLI, several commands require a resource address as an argument. For example, listing resources in state:

```bash
terraform state list
```

Showing details of a resource:

```bash
terraform state show 'aws_instance.web["api"]'
```

Or inspecting a resource inside a child module:

```bash
terraform state show 'module.network.aws_vpc.main'
```

When an address contains square brackets, double quotes, or special characters, wrap the entire address in quotes appropriate for your shell so it is passed intact to Terraform. The example above uses single quotes in Bash syntax, which also preserves the inner double quotes inside the address in PowerShell.

You can use `terraform show -json` to view a machine-readable representation of a state or plan. In JSON, addresses usually appear in the `address` field, which is helpful for automation tooling. Protect JSON output because state and plan files can contain sensitive data.

## Addresses and the dependency graph

Terraform uses references between resources to infer dependency relationships. Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.100.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.100.1.0/24"
}
```

The reference `aws_vpc.main.id` creates a dependency from the subnet to the VPC. Terraform knows to create the VPC before creating the subnet. In plan output, addresses like `aws_vpc.main` and `aws_subnet.app` help readers identify each node in the plan.

For repeated resources, each instance has its own address. Terraform can plan for a specific instance without confusing it with other instances of the same resource type and name. For nested modules, the module path indicates which deployment unit a resource belongs to. When using `terraform graph`, addresses also help trace relationships between components in the graph.

Do not add `depends_on` merely because you want resource addresses to appear in a particular order in the plan. Display order is not a guarantee of operation order; Terraform orchestrates based on the dependency graph. Use attribute references when a real data relationship exists, and only declare `depends_on` for hidden dependencies that cannot be expressed through references.

## Renaming or moving resource addresses

Renaming a resource in HCL changes its address. Example:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

If you rename it to `resource "aws_instance" "frontend"`, the address changes from `aws_instance.web` to `aws_instance.frontend`. Without declaring a move, Terraform may interpret this as an old resource to destroy and a new resource to create.

With Terraform versions that support the `moved` block, you can describe the address rename so Terraform transfers the binding in state:

```hcl
moved {
  from = aws_instance.web
  to   = aws_instance.frontend
}
```

To move a specific address manually, the `terraform state mv` command can also be used:

```bash
terraform state mv 'aws_instance.web[0]' 'aws_instance.frontend[0]'
```

Changing an address in state does not directly change the cloud resource's ID. It changes how Terraform associates the real object with a configuration address. Before moving addresses, back up the state per procedure, verify the right workspace/backend, and review the plan after the operation.

`terraform state rm` has a different meaning: it removes the binding from state without deleting the actual resource. That resource is no longer managed by Terraform under the old address; if the configuration still remains, the plan may propose creating a new resource. Only use it when you intentionally want Terraform to stop managing that object and know how it will continue to be managed.

To bring an existing object into state, `terraform import` or an `import` block can associate a platform ID with a configuration address. Importing does not write out the full desired configuration; after importing, you must complete the HCL and run a plan to verify that the configuration matches the real object.

## Workflow for reading and verifying addresses

When you need to operate on a resource, follow this sequence:

1. Locate the `resource` or `data` block in HCL and note its type and local name.
2. Determine whether the resource resides in the root module or a child module; trace the labels of `module` blocks from root down to the module containing it.
3. Check whether `count` or `for_each` is used. If so, determine the index or key of the specific instance.
4. Use `terraform state list` to match the address in the current state.
5. Use `terraform state show '<address>'` to inspect the attributes of the selected object.
6. Before moving, importing, or removing a binding, verify the workspace/backend and create a state backup per operational procedure.
7. Run `terraform plan` after the change to confirm Terraform understands your intent and does not propose unexpected creations or deletions.

For example, when inspecting the `api` instance inside the `application` module, you can use:

```bash
terraform state list
terraform state show 'module.application.aws_instance.service["api"]'
```

If an address does not appear in state, do not immediately assume the resource does not exist on the cloud. It might belong to a different workspace, a different backend, not be imported yet, or the current HCL address might not match the stored binding. Verify the right workspace and backend before making state changes.

## Common confusions

**Confusing resource addresses with cloud IDs.** `aws_instance.web` is an identifier in Terraform; `i-...` is an ID assigned by AWS. State commands use Terraform addresses, whereas import commands require both a Terraform address and the platform object ID.

**Omitting the module path.** A resource inside a child module does not simply have the address `aws_vpc.main`; it must include `module.<name>` and any nested module levels.

**Forgetting instance indices or keys.** When a resource uses `count` or `for_each`, a specific instance has an address with `[0]` or `[...]`. Omitting the key prevents CLI commands from identifying the desired instance.

**Confusing resources and data sources.** Data source addresses carry the `data.` prefix, like `data.aws_ami.ubuntu`; regular resources like `aws_instance.web` do not have that prefix.

**Renaming a resource and expecting Terraform to automatically know it is the same object.** Renaming changes the address. Use a `moved` block or `terraform state mv` per procedure to preserve the binding when your goal is moving an address.

**Assuming `terraform state rm` deletes resources on the platform.** This command only removes the binding in state. To delete a managed resource, use the appropriate destroy workflow and review the plan before applying.

## Conclusion

A resource address identifies an object in configuration and state by resource type, local name, module path, and instance key if applicable. Single resources have addresses like `aws_instance.web`; repeated resources have addresses like `aws_instance.web[0]` or `aws_instance.web["api"]`; resources in child modules carry the `module.<name>` prefix; data sources carry the `data.` prefix. Distinguishing Terraform addresses from cloud IDs, ARNs, and provider aliases enables you to read plans, inspect state, and move or import resources properly. When working with state, always verify the workspace/backend and review the plan to keep the infrastructure lifecycle under control.
