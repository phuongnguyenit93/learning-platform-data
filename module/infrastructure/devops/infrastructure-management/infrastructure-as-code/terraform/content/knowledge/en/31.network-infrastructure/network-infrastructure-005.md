# Exporting Network Outputs for Server or Service Modules

A network module typically creates many resources needed by server or service modules: VPCs/VNets, subnets, security groups or network security groups, routes, endpoints, and related identifiers. Consumer modules should not have to know how the network module creates each resource. Instead, the network module publishes a clear, stable, and sufficient **output contract**; server modules receive those values through input variables.

In Terraform, outputs are the public interface of a child module and the way a root module exposes needed information externally. Well-designed outputs let modules compose without depending on internal structure, reduce coupling, and allow controlled changes to network implementations.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, this lesson belongs to the **Network Infrastructure** chapter. It focuses on designing an output contract for network infrastructure, exporting required IDs and attributes, passing outputs to compute/service modules, handling dependencies, publishing data across workspaces, and testing contract compatibility.

## 1. Role of Outputs in Module Architecture

A Terraform module can contain many resources, data sources, local values, and nested modules. From the outside, callers can only access values the module exposes via outputs.

For example, a network module might create:

- A VPC or VNet.
- Public subnets and private subnets.
- Route tables, routes, and associations.
- Security groups or network security groups.
- NAT gateways, internet gateways, or network endpoints.
- Required routing and DNS details.

A server or service module usually only needs a small subset of values such as:

- VPC/VNet ID to define the network boundary.
- A list of subnet IDs for placing workloads.
- Security group IDs to attach appropriate rules.
- A map of subnets by availability zone or zone.
- Service network endpoints or DNS names when consumers genuinely need them.

Outputs form the contract between the producer module and consumer modules. The producer is responsible for creating and publishing the values; the consumer declares inputs with matching types and validations.

### 1.1. Data Flow Between Modules

```mermaid
flowchart LR
    A["Network module"]
    B["VPC / VNet"]
    C["Private subnets"]
    D["Application security group"]
    E["Network outputs"]
    F["Service module inputs"]
    G["Compute / application resources"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> E
    D --> E
    E --> F
    F --> G
```

The root module connects modules via expressions referencing outputs. Consumers do not need direct access to internal resource addresses inside the network module.

### 1.2. Outputs Are Not a Full Dump of Every Resource

An output should publish the data callers need to integrate. Avoid exporting entire large objects or every provider-returned attribute merely because they exist.

For example, a service module usually needs `vpc_id` and `private_subnet_ids`; it does not necessarily need to know how route tables are named or how many local values the network module uses to create subnets.

Keeping outputs small and meaningful keeps modules less coupled to implementation details.

## 2. Designing the Output Contract Before Writing HCL

Before declaring outputs, identify what consumers need to do. The same network may serve multiple consumer types: compute instances, Kubernetes clusters, databases, load balancers, or managed services.

Create a contract table:

| Output | Meaning | Desired data type | Consumer |
|---|---|---|---|
| `vpc_id` | ID of the network boundary | `string` | Compute, database, load balancer |
| `private_subnet_ids` | Subnets dedicated to internal workloads | `list(string)` | Compute, service |
| `private_subnet_ids_by_az` | Private subnets mapped by AZ | `map(string)` | Workloads requiring distribution across AZs |
| `public_subnet_ids` | Public subnets | `list(string)` | Public load balancer or edge service |
| `application_security_group_id` | Security group for the application tier | `string` | Compute/service |
| `vpc_cidr` | CIDR of the VPC | `string` | Rules, routes, or connectivity checks |
| `private_dns_zone_id` | ID of the private DNS zone if owned by the module | `string` | Services requiring DNS association |

Not every network module needs all of these outputs. Publish only values that have actual consumers and stable meaning in the contract.

### 2.1. Choosing list, map, or object

- Use `string` for a single resource ID or DNS name.
- Use `list(string)` when the consumer only needs a set of IDs and does not care about zone mapping.
- Use `map(string)` when keys carry meaning, such as AZ/zone or subnet role.
- Use `object` when multiple related values should be passed as a structured group.

If the consumer needs to pick subnets by availability zone, a map is usually better than a list because it preserves the link between key and ID.

### 2.2. Keeping Keys Meaningful and Stable

Do not rely on list position as an implicit convention, such as the first item always being the subnet in AZ-a. List order can shift when elements are added or removed.

When network placement matters, export a map:

```hcl
output "private_subnet_ids_by_az" {
  description = "Map of private subnets by availability zone"
  value = {
    for az, subnet in aws_subnet.private : az => subnet.id
  }
}
```

Consumers can select a subnet by explicit key or take `values(...)` when only a list is needed.

## 3. Exporting Network Identifiers from a Child Module

Example AWS network module creating a VPC and private subnets using `for_each`. Outputs should reference resource attributes directly so Terraform automatically detects dependencies.

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.key

  tags = {
    Name = format("%s-private-%s", var.name, each.key)
    Tier = "private"
  }
}

resource "aws_subnet" "public" {
  for_each = var.public_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.key

  tags = {
    Name = format("%s-public-%s", var.name, each.key)
    Tier = "public"
  }
}

resource "aws_security_group" "application" {
  name        = format("%s-application", var.name)
  description = "Security group for application workloads"
  vpc_id      = aws_vpc.main.id
}
```

Declaring outputs in the same module:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.main.id
}

output "vpc_cidr" {
  description = "CIDR block of the VPC"
  value       = aws_vpc.main.cidr_block
}

output "private_subnet_ids" {
  description = "List of IDs of the private subnets"
  value       = [for subnet in values(aws_subnet.private) : subnet.id]
}

output "private_subnet_ids_by_az" {
  description = "Map of private subnet IDs by availability zone"
  value = {
    for az, subnet in aws_subnet.private : az => subnet.id
  }
}

output "public_subnet_ids" {
  description = "List of IDs of the public subnets"
  value       = [for subnet in values(aws_subnet.public) : subnet.id]
}

output "application_security_group_id" {
  description = "Security group ID for application workloads"
  value       = aws_security_group.application.id
}
```

Expressions referencing `aws_vpc.main`, `aws_subnet.private`, and `aws_security_group.application` create implicit dependencies. Terraform knows the output values can only be determined after the corresponding resources are processed.

### 3.1. Outputs from Resources Using count

If a resource uses `count`, you can export a list of IDs using a splat expression:

```hcl
output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = aws_subnet.private[*].id
}
```

The list reflects instance order by `count` index. When index order carries meaning in the consumer, define the contract clearly and how changes in subnet count are handled.

### 3.2. Outputs from Resources Using for_each

With `for_each`, resource instances are stored by key. If the key represents an AZ or subnet role, export a map so that relationship is preserved:

```hcl
output "subnet_ids_by_zone" {
  description = "Map of subnet IDs by zone"
  value = {
    for zone, subnet in aws_subnet.private : zone => subnet.id
  }
}
```

If a list is needed, `values(aws_subnet.private)` returns instances in sorted key order. However, consumers should not rely on list position to infer a zone; use a map whenever the key/value relationship is part of the requirement.

## 4. Passing Network Outputs to Server or Service Modules

The root module invokes the network module and forwards outputs to the inputs of compute/service modules. This is where the contract between two modules is most explicit.

Example directory layout:

```text
.
├── main.tf
├── variables.tf
├── outputs.tf
└── modules
    ├── network
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── application
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Root module:

```hcl
module "network" {
  source = "./modules/network"

  name            = var.name
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
  public_subnets  = var.public_subnets
}

module "application" {
  source = "./modules/application"

  name                           = var.name
  vpc_id                         = module.network.vpc_id
  private_subnet_ids_by_az       = module.network.private_subnet_ids_by_az
  application_security_group_id = module.network.application_security_group_id
}
```

The application module declares matching inputs:

```hcl
variable "vpc_id" {
  description = "VPC ID where the application is deployed"
  type        = string
}

variable "private_subnet_ids_by_az" {
  description = "Private subnet IDs by availability zone"
  type        = map(string)

  validation {
    condition     = length(var.private_subnet_ids_by_az) > 0
    error_message = "At least one private subnet is required."
  }
}

variable "application_security_group_id" {
  description = "Security group ID for application workloads"
  type        = string
}
```

The consumer module can use the map to place workloads per zone:

```hcl
resource "aws_instance" "application" {
  for_each = var.private_subnet_ids_by_az

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value

  vpc_security_group_ids = [
    var.application_security_group_id
  ]

  tags = {
    Name = format("%s-%s", var.name, each.key)
    Zone = each.key
  }
}
```

This example illustrates passing outputs and inputs. Production configurations should add images, keys, IAM profiles, storage, monitoring, and attributes suited to the workload.

### 4.1. Avoid Accessing Internal Resources of Another Module

Callers cannot directly reference resource addresses inside a child module as if those resources lived in the root module. Callers access them via `module.<name>.<output_name>`.

This creates a clear boundary: the network module can change how it constructs subnets or security groups without forcing consumers to know the new implementation, provided the output contract is preserved.

### 4.2. Do Not Pass Data via Hidden Global State

Avoid having the application module read an output file written by the network module, or rely on undeclared environment variables. Passing dependencies via inputs/outputs lets Terraform construct the graph and makes relationships visible during code review.

## 5. Designing an Object Output for a Network Interface

When consumers need a group of related details, you can publish an object output instead of many separate outputs.

Example:

```hcl
output "network_contract" {
  description = "Public network details for consumer modules"

  value = {
    vpc_id                        = aws_vpc.main.id
    vpc_cidr                      = aws_vpc.main.cidr_block
    private_subnet_ids_by_az      = {
      for az, subnet in aws_subnet.private : az => subnet.id
    }
    public_subnet_ids_by_az       = {
      for az, subnet in aws_subnet.public : az => subnet.id
    }
    application_security_group_id = aws_security_group.application.id
  }
}
```

Root module accesses fields:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id                         = module.network.network_contract.vpc_id
  private_subnet_ids_by_az       = module.network.network_contract.private_subnet_ids_by_az
  application_security_group_id = module.network.network_contract.application_security_group_id
}
```

An object groups values belonging to the same contract. However, if consumers only need a subset of data or outputs have different lifecycles, separate outputs can be easier to understand.

### 5.1. Keeping the Contract Upgrade-Friendly

When adding fields to an object, existing consumers usually continue working as long as they do not assume a fixed set of fields. Renaming a field or changing its meaning can break callers.

Conventions:

- Field names describe meaning, not implementation.
- Do not reuse an old name for a value with different semantics.
- Do not change a list to a map or a string to an object without evaluating consumers.
- Add new fields in a backward-compatible way where possible.
- Clearly document breaking changes when structural changes are necessary.

## 6. Using Outputs to Express Dependencies in the Graph

Terraform builds the dependency graph from reference expressions. When an output of the network module is passed as an input to the application module, Terraform understands the application needs values from the network before performing dependent operations.

Example:

```hcl
module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Referencing `module.network.private_subnet_ids` creates a dependency between the two modules. Do not add `depends_on` merely to repeat a relationship already expressed by references.

### 6.1. When Is depends_on Needed?

There are operational dependencies not reflected directly in output values. For instance, a module may need to wait for a policy attachment or association to finish even though the consumer's inputs do not directly reference that resource.

You can declare an explicit dependency on the module call:

```hcl
module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids

  depends_on = [
    module.network
  ]
}
```

Use `depends_on` only when the dependency is not expressed through expressions and is genuinely required. Overly broad dependencies can force Terraform to wait on unrelated resources, reducing parallelism and making plans harder to understand.

### 6.2. Outputs Do Not Guarantee Service Readiness

An output containing a subnet ID only proves Terraform has an ID value in state/plan. It does not prove routes, DNS, firewalls, or application endpoints are working properly.

Readiness must be verified via health checks, integration tests, or separate operational verification. Do not treat the existence of an output as sole proof of connectivity.

## 7. Publishing Outputs from the Root Module

Child module outputs can only be consumed directly within the parent configuration. If operators need to view values after applying, the root module must declare its own outputs.

Example:

```hcl
output "network_vpc_id" {
  description = "VPC ID of the current stack"
  value       = module.network.vpc_id
}

output "application_private_subnet_ids" {
  description = "Private subnet IDs for the application"
  value       = module.network.private_subnet_ids
}

output "application_security_group_id" {
  description = "Security group ID for the application"
  value       = module.network.application_security_group_id
}
```

After apply, operators can view outputs with the Terraform CLI:

```shell
terraform output
terraform output network_vpc_id
```

`terraform output` displays root outputs. It is not a mechanism to inspect arbitrary local values or internal resource attributes inside modules.

### 7.1. Outputs for Operators vs. Outputs for Consumer Modules

These two purposes can differ:

- Outputs for consumers should be stable, have clear types/shapes, and contain only values needed for integration.
- Outputs for operators should have clear descriptions, meaningful names, and never leak sensitive data.

There is no need to export every internal ID to root merely for debugging convenience. Publish only values that have real users and clear operational purposes.

## 8. Outputs and Sensitive Data

Network outputs are typically resource IDs, CIDRs, DNS names, or endpoints. While not necessarily secrets, they can still expose internal topology and should be shared within appropriate boundaries.

Do not export passwords, tokens, private keys, or credentials through outputs simply because consumers need them.

Example marking an output as sensitive:

```hcl
output "service_token" {
  description = "Service token"
  value       = var.service_token
  sensitive   = true
}
```

`sensitive = true` instructs Terraform to mask the value in certain CLI outputs, but it does not remove the value from state or saved plans. Anyone with read access to state can still access that data.

For secrets, prefer publishing a secret reference or identifier; workloads use their identity to fetch secrets from a secret manager at runtime. Do not use outputs as a secret distribution mechanism.

## 9. Sharing Network Outputs Across Workspaces

When networks and applications are managed by separate root modules/workspaces, `module.network.output` is no longer directly available inside the application configuration. You can use `terraform_remote_state` to read outputs from the network workspace's state, if the backend and access permissions allow it.

Conceptual example with a remote backend:

```hcl
data "terraform_remote_state" "network" {
  backend = "remote"

  config = {
    organization = "acme-platform"

    workspaces = {
      name = "network-prod"
    }
  }
}

module "application" {
  source = "./modules/application"

  vpc_id             = data.terraform_remote_state.network.outputs.vpc_id
  private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

The backend type and configuration must match how the producer workspace stores state. Consumers need credentials and permissions to access the producer state according to that backend.

### 9.1. Security Risks of terraform_remote_state

The `terraform_remote_state` data source only exposes `outputs` in HCL expressions, yet backend permissions often grant read access to the entire state snapshot. State can hold far more sensitive attributes than published outputs.

Therefore:

- Grant state access only to authorized consumers.
- Do not treat remote state as a public API for many teams.
- Do not place secret values in producer outputs.
- Consider Parameter Store, Secret Manager, DNS, a service catalog, or an internal API when consumers only need a narrow set of values.
- Clearly document the owner and contract of shared data.

### 9.2. Managing Freshness and Cross-Workspace Dependencies

The producer workspace can update its state after a consumer reads outputs. Determine:

- When consumers must re-read updated data.
- Whether network changes must be deployed before application changes.
- Who communicates breaking changes.
- How consumers handle subnet or security group replacements.
- Whether pipeline orchestration or a release sequence is in place.

The remote state data source does not orchestrate workflows between two workspaces automatically. Deployment dependencies must be coordinated at the pipeline or release process level.

## 10. Designing Input Validation in Consumer Modules

The network module publishes outputs; consumer modules should verify that inputs meet the contract they require.

Example:

```hcl
variable "subnet_ids" {
  description = "List of subnets where workloads are deployed"
  type        = list(string)

  validation {
    condition     = length(var.subnet_ids) > 0
    error_message = "subnet_ids must contain at least one subnet."
  }
}

variable "vpc_id" {
  description = "ID of the VPC containing the subnets"
  type        = string

  validation {
    condition     = length(trimspace(var.vpc_id)) > 0
    error_message = "vpc_id must not be empty."
  }
}
```

Consumer-side validation checks input shape and conditions verifiable within Terraform. It does not prove subnets belong to the right VPC or have suitable routes; those properties may require data source/provider lookups or integration tests.

If a consumer accepts a map of subnets by zone:

```hcl
variable "private_subnet_ids_by_az" {
  description = "Map of private subnet IDs by AZ"
  type        = map(string)

  validation {
    condition = (
      length(var.private_subnet_ids_by_az) >= 2 &&
      alltrue([for id in values(var.private_subnet_ids_by_az) : length(trimspace(id)) > 0])
    )
    error_message = "At least two valid subnet IDs by AZ are required."
  }
}
```

Minimum subnet count should match the workload's actual requirements. Do not force every application to run across multiple AZs if the environment or service does not require it.

## 11. Testing the Output Contract

Outputs are the API of a module and should be tested whenever the module changes.

Cases to cover:

- Outputs exist and return the expected resource identifiers.
- Map keys accurately reflect AZs/zones.
- Lists contain no empty values or unexpected duplicates.
- Outputs change when network inputs change according to contract.
- Consumer modules receive the expected types and shapes.
- Input validation rejects invalid data.
- Root outputs expose expected values from child modules.
- Output changes do not break existing consumers.

You can use `terraform test` with plan assertions to verify expressions and contracts without provisioning real infrastructure, depending on provider/mock support. Integration tests in an isolated environment can confirm subnets, routes, and security groups actually work.

Example plan test:

```hcl
run "exports_requested_network_values" {
  command = plan

  variables {
    name     = "test-network"
    vpc_cidr = "10.80.0.0/16"
  }

  assert {
    condition     = output.vpc_cidr == "10.80.0.0/16"
    error_message = "Output vpc_cidr must match the input CIDR."
  }
}
```

Concrete tests must match the inputs and resources of the actual module. If an output depends on values known only after apply, use mock providers or apply tests in a safe environment according to your team's testing strategy.

### 11.1. Checking Compatibility When Upgrading Module Versions

When releasing a new version of a network module:

- Adding a new output is less likely to break consumers than altering an existing one.
- Renaming an output breaks callers referencing the old name.
- Changing a list to a map can break input types and expressions.
- Changing the meaning of public/private subnets can cause operational errors even if types stay the same.
- Removing an output requires identifying all consumers using it.

Version modules and write release notes. For major changes, keep output aliases during a transition period where appropriate.

## 12. Common Mistakes When Exporting Network Outputs

| Symptom | Possible cause | Resolution |
|---|---|---|
| Application module cannot read VPC ID | Network module has not declared the output | Add public output and pass through module call |
| List output loses AZ relationship | Using a list when consumer needs keys | Export a map keyed by AZ/zone |
| Subnet order shifts between plans | Consumer relies on list position | Use meaningful map keys |
| Consumer must know internal resource names | Contract is not designed | Publish stable abstraction outputs |
| Terraform creates application before network | Dependency is not expressed in expressions | Pass outputs as inputs or add `depends_on` when needed |
| Adding `depends_on` slows plans | Dependency is already expressed implicitly | Remove redundant dependencies |
| Output displays but service cannot connect | Output is only an ID, not proof of readiness | Check routes, DNS, SG/NSG, and health |
| Remote state consumer reads too much data | Backend permissions allow reading entire state | Restrict state access or use narrower output channels |
| Secrets appear in outputs/state | Using outputs to pass credentials | Move to secret manager and workload identity |
| Changing outputs breaks multiple modules | Unmanaged breaking change | Version contract, transition aliases, and update consumers |
| Output map missing a zone | Incomplete producer input or resource creation | Check map keys and validation |
| Root module does not display child outputs | Root outputs not declared | Declare outputs in the root module |

## 13. Workflow for Designing and Publishing Network Outputs

You can follow this sequence:

1. **List consumers:** identify server, database, cluster, or service modules needing network data.
2. **Define requirements:** specify needed IDs, subnets, security groups, CIDRs, endpoints, or DNS.
3. **Choose data shapes:** string, list, map, or object based on how consumers use them.
4. **Define the contract:** establish names, descriptions, semantics, sensitivity, and version compatibility.
5. **Declare child outputs:** reference meaningful resource attributes or local values.
6. **Wire through root module:** map outputs to consumer inputs.
7. **Validate consumer inputs:** use appropriate type constraints and validations.
8. **Verify dependency graph:** confirm dependent resources execute in the right order.
9. **Publish root outputs:** expose only values needed by operators or external systems.
10. **Review security:** keep secret values out of outputs; evaluate state access.
11. **Test contract:** plan assertions, mock providers, and integration tests as needed.
12. **Version and release:** document breaking changes, update consumers, and monitor rollout.

## Checklist

- [ ] Consumers and the network values they genuinely need are identified.
- [ ] Outputs have names and descriptions reflecting accurate semantics.
- [ ] VPC/VNet, subnet, and security group IDs are exported from appropriate resource attributes.
- [ ] Maps are used when consumers need subnet-to-AZ/zone relationships.
- [ ] List indexes are not relied upon to infer network placement unless ordering is a contract.
- [ ] Consumers receive outputs via clearly typed input variables.
- [ ] Input validations reflect actual workload requirements.
- [ ] Root outputs publish only data needed by operators or external systems.
- [ ] Implicit dependencies are formed via expressions referencing outputs.
- [ ] `depends_on` is used only when dependencies cannot be expressed via expressions.
- [ ] Output IDs are not treated as proof that the network/service is ready.
- [ ] Passwords, tokens, or private keys are not placed in outputs.
- [ ] State access risks are evaluated when using `terraform_remote_state`.
- [ ] Output contract is tested and versioned.
- [ ] Changes to names, types, or semantics are evaluated against all consumers.
- [ ] Integration/acceptance checks verify routes, DNS, firewalls, and required connectivity.

## References

- [Terraform: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform: Module Composition](https://developer.hashicorp.com/terraform/language/modules/develop/composition)
- [Terraform: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform: Type Constraints](https://developer.hashicorp.com/terraform/language/expressions/type-constraints)
- [Terraform: Named Values and Module Outputs](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform: depends_on Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on)
- [Terraform: Remote State Data Source](https://developer.hashicorp.com/terraform/language/state/remote-state-data)
- [Terraform CLI: output](https://developer.hashicorp.com/terraform/cli/commands/output)
- [Terraform CLI: test](https://developer.hashicorp.com/terraform/cli/commands/test)
