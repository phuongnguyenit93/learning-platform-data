# Reading resource, module, and instance addresses in state

## What does state store and why do we need to read addresses accurately?

Terraform uses state to record the objects a configuration manages and link them to addresses within modules. State also stores attributes Terraform needs for subsequent planning runs, output information, and provider-related data. When inspecting a virtual machine, subnet, or resource nested deep inside a module, operators must identify the exact address in state before reading its details.

An address in state is a structured Terraform identifier. It is formed from the module path, resource type, local name, and instance index or key if the resource is iterated. This address differs from the cloud-assigned ID, ARN, display name, or IP address of the real-world object. For example, `aws_instance.web` is a Terraform address; `i-0123456789abcdef0` may be the AWS instance ID stored in that object's `id` attribute.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, reading state addresses accurately is a necessary step for inspecting resources, cross-checking plans, investigating drift, and preparing controlled state management operations. This lesson focuses on reading resource, module, and instance addresses from state using read-only CLI commands.

## Address structure in state

A single resource in the root module typically has the address:

```text
<resource_type>.<resource_name>
```

Configuration example:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

The corresponding address is `aws_instance.web`. Where:

- `aws_instance` is the resource type provided by the provider.
- `web` is the local name chosen by the HCL author in the module.

When a resource resides in a child module, the address is prefixed with the module path:

```text
module.<module_name>.<resource_type>.<resource_name>
```

For example, `module.network.aws_vpc.main` refers to the resource `aws_vpc.main` inside the module call labeled `network` in the root module. With nested modules, each module level is added to the path:

```text
module.platform.module.network.aws_subnet.private
```

Addresses are read from the root down to the module containing the resource. The directory name does not determine the address; the label in the `module "..."` block forms the `module.<name>` component.

## Addresses of modules and resources inside modules

A module call has a label chosen by the configuration author:

```hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = "10.180.0.0/16"
}
```

In the child module, suppose we have:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  cidr_block = "10.180.1.0/24"
  vpc_id     = aws_vpc.main.id
}
```

The resource addresses in state will look like:

```text
module.network.aws_vpc.main
module.network.aws_subnet.private
```

A module call has a module address like `module.network`, but `terraform state list` primarily lists the resource instance addresses present in state. There is not necessarily a separate line reading just `module.network`. Resources belonging to the module are recognized by the `module.network.` prefix in their addresses.

If a module calls another module, the path continues nesting:

```text
module.network.module.subnets.aws_subnet.private
```

This path helps distinguish resources of the same type and local name that belong to different module calls.

## Instance addresses with count

When a resource uses `count`, Terraform creates instances with indices starting at `0`. Each instance's address has its index placed after the resource name:

```hcl
resource "aws_instance" "worker" {
  count         = 3
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

The instance addresses are:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.worker[2]
```

If the resource is inside a module, the module index and resource index appear at their respective levels:

```text
module.application[0].aws_instance.worker[1]
```

This address means the first module instance (index `0`) contains the second worker resource instance (index `1`). When reading state, distinguish the two indices so as not to confuse the module instance with the resource instance.

## Instance addresses with for_each

With `for_each`, Terraform uses a map key or set element to identify the instance. The address includes the key inside square brackets:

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

The instance addresses are:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Modules can also use `for_each`:

```hcl
module "network" {
  for_each = {
    primary   = "10.190.0.0/16"
    secondary = "10.200.0.0/16"
  }

  source   = "./modules/network"
  vpc_cidr = each.value
}
```

The VPC resource inside the module has the addresses:

```text
module.network["primary"].aws_vpc.main
module.network["secondary"].aws_vpc.main
```

If a resource inside the module also uses `for_each`, the address will have both the module key and the resource key, for example:

```text
module.network["primary"].aws_subnet.private["app"]
```

The `primary` key identifies the module instance; the `app` key identifies the resource instance inside that module. When a key is renamed or removed from inputs, the state address can change and Terraform may propose deleting/creating the corresponding instance. Therefore, `for_each` keys should be meaningful and stable.

## Data source addresses in state

Data sources are used to read data from providers. Their addresses have the `data.` prefix:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["approved-app-image-*"]
  }
}
```

The data source address is:

```text
data.aws_ami.approved
```

Data sources can also reside inside modules or be iterated using `count`/`for_each`:

```text
data.aws_availability_zones.available
module.network.data.aws_subnets.private
data.aws_subnet.selected[0]
module.network["primary"].data.aws_subnet.selected["app"]
```

Data sources do not create new resources the way managed resources do, but the read results may be stored in state for Terraform to use in subsequent evaluations. Thus, `terraform state list` can display `data.*` addresses alongside resource addresses.

## Listing addresses with terraform state list

The `terraform state list` command lists the resource instance addresses known to the current state:

```bash
terraform state list
```

Illustrative output:

```text
aws_s3_bucket.logs
module.application.aws_instance.web
module.network.aws_vpc.main
module.network.aws_subnet.private["app"]
module.network.aws_subnet.private["data"]
```

From this list, you can identify which resources are in the root module, which are in child modules, and which instances were created with `for_each`. For resources iterated with `count`, addresses will include integer indices like `[0]`, `[1]`.

You can filter the list by an address or module prefix to focus your inspection:

```bash
terraform state list 'module.network'
```

This command helps view resources belonging to the `network` module and its child modules. If there are no results, do not conclude the resource does not exist on the platform; you might be in the wrong workspace/backend, or the resource may not have been imported into the current state yet.

### Finding an address by platform ID

When you know the cloud-assigned ID but do not know the Terraform address, you can filter with the `-id` option:

```bash
terraform state list -id='i-0123456789abcdef0'
```

Terraform returns the addresses in state whose ID attribute matches the provided value. This is useful when receiving a ticket with an ID from the AWS console and needing to locate the corresponding resource in Terraform configuration.

IDs may not be unique across all resource types or providers. If the command returns multiple addresses, inspect each address with `terraform state show` and verify the resource type, module, workspace, and related attributes.

## Viewing instance details with terraform state show

After finding the address, use `terraform state show` to read the stored attributes for a resource instance:

```bash
terraform state show 'module.application.aws_instance.web'
```

Illustrative output:

```text
# module.application.aws_instance.web:
resource "aws_instance" "web" {
    ami           = "ami-0123456789abcdef0"
    id            = "i-0123456789abcdef0"
    instance_type = "t3.micro"
    private_ip    = "10.20.1.15"
    subnet_id     = "subnet-0123456789abcdef0"
}
```

The output shows the Terraform address and the attributes stored in state. `id` is the identifier from AWS, while `module.application.aws_instance.web` is the identifier in Terraform. The attributes may include user-configured values, provider-returned values, and information saved for Terraform planning.

For resources with multiple instances, specify the exact instance to inspect:

```bash
terraform state show 'aws_instance.worker[1]'
terraform state show 'aws_instance.service["api"]'
terraform state show 'module.network["primary"].aws_subnet.private["app"]'
```

Do not use the general collection address when the goal is to view a specific instance. If a resource uses `count` or `for_each`, obtain the exact full address from `terraform state list` and pass it to `state show`.

## Quoting addresses with keys or indices

Addresses containing square brackets, string keys, and double quotes must be passed intact through the shell. A simple way is to wrap the entire address in single quotes:

```bash
terraform state show 'aws_instance.service["api"]'
```

This form works in Bash and PowerShell: single quotes enclose the entire argument, preserving the inner double quotes for Terraform to parse the address. Without quotes, the shell may interpret some characters or alter the argument passed.

When writing scripts, pay attention to the quoting rules of the shell being used. Do not arbitrarily add backslashes to the address if the shell already preserves the string; verify the exact argument passed to avoid invalid addresses.

## Verifying the right backend and workspace before reading state

`terraform state list` and `terraform state show` read the state of the currently selected root module, backend, and workspace. The same configuration directory can be attached to multiple independent states, such as `dev`, `staging`, and `production` workspaces.

Before concluding an address is missing from state, check the workspace:

```bash
terraform workspace show
```

Then list the state:

```bash
terraform state list
```

If the backend uses remote state, confirm that the backend configuration and credentials point to the right environment. Do not switch workspaces or change backends just to look for an address without understanding the project's operational workflow. Reading the wrong environment's state can lead to wrong conclusions about resources or create risk if the address is later used in a state-modifying command.

An address might exist in the `production` state while not appearing in the `dev` state. This is not necessarily an error; two workspaces can manage independent instances even when using the same HCL.

## Distinguishing state-reading commands

Several CLI commands have similar names but serve different purposes:

| Command | Display scope | Purpose |
|---|---|---|
| `terraform state list` | Resource instance addresses in the current state | Find addresses to inspect |
| `terraform state show ADDRESS` | Attributes of a single instance | Inspect details of a stored object |
| `terraform show` | Current state snapshot or specified saved plan | View state or plan in a broader scope |
| `terraform output` | Root module outputs stored in state | Read results published by the module |
| `terraform state pull` | Raw state contents in JSON format | For advanced inspection or backup |

`terraform state pull` can print the entire state contents, which may include passwords, tokens, or sensitive data. Do not place this output in public logs, issues, or chats. When you only need to locate addresses and inspect one resource, `state list` and `state show` are usually sufficient.

`terraform show` does not completely replace `terraform state show`: the former displays the overall snapshot or plan, while the latter focuses on a single resource instance address in state.

## Reading state addresses to investigate drift and review plans

When a plan shows an unexpected change, the address helps identify the exact resource instance being affected. You can cross-check using this workflow:

1. Read the address in the resource section of the plan, including the module path and instance key.
2. Use `terraform state list` to confirm the address belongs to the current state.
3. Use `terraform state show '<address>'` to view the currently stored attributes.
4. Compare the state attributes with the HCL configuration and platform information.
5. Determine whether the change comes from configuration, actions outside Terraform, new provider data, or address changes caused by `count`/`for_each`.
6. Only after understanding the cause should you decide to edit HCL, import, move addresses, or perform another change via an approved procedure.

For example, a plan shows `module.application.aws_instance.web` needs replacement. This address indicates the instance belongs to the `application` module. Use `state show` to view its current ID, AMI, subnet, and related attributes; then inspect HCL and provider data to understand why replacement is proposed.

State addresses also help distinguish a replaced resource from a new instance caused by a `for_each` key change. If a plan shows `aws_instance.service["worker"]` being destroyed and `aws_instance.service["batch"]` being created, the input key may have changed from `worker` to `batch`. This is an instance identity change, not just an attribute update.

## Security considerations when reading state

State-reading commands do not modify resources, yet the displayed data can still be sensitive. `terraform state show`, `terraform show`, and especially `terraform state pull` can expose values stored in state.

- Only read state in authorized environments and accounts.
- Do not copy outputs containing tokens, passwords, private keys, or connection strings into logs or public channels.
- Protect remote backend access and enable encryption according to backend capabilities.
- Do not commit state files or state copies to the repository.
- When needing to share investigation findings, excerpt only the addresses and non-sensitive attributes.
- Do not use state-modifying commands like `state mv` or `state rm` during a step intended only to inspect addresses.

`state list` usually displays only addresses, making it suitable for initial lookups. Even so, still follow access controls and auditing procedures for the environment.

## Practical workflow for reading addresses

A short workflow to locate and inspect a resource instance:

```bash
terraform workspace show
terraform state list
terraform state list 'module.network'
terraform state show 'module.network.aws_vpc.main'
```

If only the platform ID is known:

```bash
terraform state list -id='i-0123456789abcdef0'
```

After obtaining the address from the results, use `terraform state show` with that exact address to read attributes. If there is a `for_each` key or `count` index, wrap the address in single quotes so the shell preserves the string.

The commands above are read operations. Operations such as `terraform state mv`, `terraform state rm`, or import can modify bindings in state and require separate procedures, appropriate backups, and review. Do not use them just to test which addresses exist.

## Common misconceptions

**Confusing a Terraform address with a cloud ID.** `module.network.aws_vpc.main` is an address in state; `vpc-...` is an AWS-assigned ID. Use the address for `state show`, while the ID can be used to search via `state list -id`.

**Forgetting the module path.** A resource in a child module has the `module.<name>` prefix. If modules are nested, include each level.

**Forgetting the instance index or key.** With `count` or `for_each`, a specific instance has `[0]` or `["key"]`. Use the full address listed by `terraform state list`.

**Assuming modules always appear as their own lines.** `state list` primarily lists resource instances. The module path is visible via the prefix on the addresses of resources inside the module.

**Confusing resources and data sources.** Data sources have the `data.` prefix; regular resources do not have this prefix.

**Not finding an address and concluding the resource was deleted.** Check the workspace, backend, current state, and the possibility that the resource has not been imported yet or has changed address.

**Sharing full state output to ask for help.** State may contain secrets. Share only the address and the portion of attributes with sensitive data removed.

## Conclusion

An address in state combines the module path, resource type, local name, and instance index or key. Root resources take the form `aws_instance.web`; child module resources take the form `module.network.aws_vpc.main`; iterated instances add `[0]` or `["key"]`; data sources have the `data.` prefix. Use `terraform state list` to find addresses and `terraform state show` to inspect an instance's details, while verifying the correct backend and workspace. Distinguishing Terraform addresses from cloud IDs helps investigate plans and drift accurately; protecting state outputs helps prevent exposing sensitive information during operations.
