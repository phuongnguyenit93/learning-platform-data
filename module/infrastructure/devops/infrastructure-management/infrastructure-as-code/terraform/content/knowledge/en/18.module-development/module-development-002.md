# Designing Modules Around an Infrastructure Capability with Clear Boundaries

**Chapter: Module Development**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph. As configurations grow, grouping related resources into modules helps organize code by infrastructure capability, reuse implementations, and control interfaces between parts of a system.

A well-designed module clearly states the responsibility it owns, the data it needs to receive, and the results it provides to the rest of the configuration. Module boundaries should come from a meaningful infrastructure capability—such as an application network, a compute cluster, a database, or an observability platform. If boundaries are too broad, the module becomes a monolith that is hard to change; if too small, users must wire too many modules together and manage unnecessary details themselves.

This lesson covers how to define module boundaries, design inputs/outputs, manage providers, compose modules in a root configuration, organize source files, test modules, and maintain compatibility as a module is reused.

## 1. What Is a Terraform Module?

A module is a collection of Terraform configuration files managed together. A module can declare resources, data sources, variables, outputs, local values, provider requirements, and other child modules.

The directory containing the configuration where an operator runs Terraform is called the **root module**. A module called from another module is called a **child module**. Every Terraform configuration belongs to a module, even a configuration with only a single HCL file.

Example structure:

~~~text
terraform/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
~~~

The root module calls a child module using a `module` block and passes input values. The child module performs the work within its scope and exposes the required results through outputs.

## 2. Defining Module Boundaries by Capability

Start designing by asking: what infrastructure capability is this module responsible for providing, and what information do users need to interact with it?

For example, an application network module might be responsible for:

- Creating a VPC with a specified CIDR block.
- Creating subnets belonging to that VPC.
- Applying consistent tags and naming conventions.
- Providing the VPC ID, CIDR, and subnet ID map to other modules.

A network module does not have to manage every network-related component. If routes, firewalls, VPNs, or DNS have independent lifecycles, ownership, or change cadences, they can be separate modules or the responsibility of another configuration layer.

A well-chosen module boundary typically has these characteristics:

1. **Cohesive responsibility:** internal resources serve a single capability together.
2. **Clear interface:** callers know what to pass in and what they receive back.
3. **Related lifecycle:** components are typically created, modified, and operated together.
4. **Clear ownership:** the responsible team or configuration can be identified.
5. **Testability:** module results can be verified without understanding every internal detail.
6. **No hidden critical decisions:** callers retain control over choices affecting cost, security, and availability.

Do not split modules purely by resource type—such as one module containing only a VPC resource and another containing only a subnet resource—if users must always call them together and have no need for independent reuse.

## 3. Identifying Modules That Are Too Broad or Too Small

An overly broad module might bundle networking, databases, compute, IAM, DNS, and monitoring even when those components have different lifecycles. When users only want to modify a database, they must review a large interface and risk dragging along changes to unrelated parts.

An overly small module might wrap a single resource without adding conventions, consistency, or a useful interface. Users end up passing many inputs between small modules and struggling to understand the overall capability.

| Sign | Risk | Adjustment |
|---|---|---|
| Module has many unrelated responsibilities | Changing one capability affects other parts | Split by responsibility and lifecycle |
| Too many inputs that keep growing | Confusing interface, internal details leaked | Re-evaluate boundaries or group inputs into objects |
| Module only wraps a single simple resource | Adds abstraction layers without value | Declare the resource directly in root if appropriate |
| Modules are always called in a fixed bundle | Users must wire many details manually | Consider a higher-level module with a clear interface |
| Module implicitly depends on environment variables or local credentials | Hard to reuse and test | Turn dependencies into explicit inputs or provider configurations |

The goal is not to minimize lines of HCL at all costs. The goal is to group changes sharing a responsibility within an understandable boundary and allow independent capabilities to evolve separately.

## 4. Designing the Input and Output Interface

Input variables are the interface a module requires from its caller. Output values are the interface exposing results to the caller or operator.

A good interface should:

- Accept only the information needed to fulfill the module's responsibility.
- Use specific data types such as string, number, bool, list, map, and object.
- Include descriptions explaining meaning and units or formats when needed.
- Use defaults for options that truly have safe default values.
- Validate data with validation blocks whenever possible.
- Expose only outputs that have external utility outside the module.

Example inputs for a network module:

~~~hcl
variable "name" {
  description = "Logical name used for network resource tags"
  type        = string
}

variable "vpc_cidr" {
  description = "IPv4 CIDR block for the VPC"
  type        = string
}

variable "subnets" {
  description = "Subnet definitions keyed by stable logical names"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

variable "tags" {
  description = "Common tags applied to network resources"
  type        = map(string)
  default     = {}
}
~~~

The `subnets` input is a map of objects. Each key identifies a subnet, and the object describes its CIDR and availability zone. This representation lets callers add or remove a subnet without creating separate input variables for each subnet.

Outputs should expose meaningful results:

~~~hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.this.id
}

output "vpc_cidr" {
  description = "IPv4 CIDR block of the VPC"
  value       = aws_vpc.this.cidr_block
}

output "subnet_ids" {
  description = "Subnet IDs keyed by the input subnet names"
  value = {
    for name, subnet in aws_subnet.this :
    name => subnet.id
  }
}
~~~

You do not need to export every attribute of every resource. Outputs are the module's usage contract; exposing too many internal details increases the cost of maintaining compatibility when internal structure changes.

## 5. Example: Building a Network Module

This example builds a small network capability consisting of one VPC and multiple subnets. The module uses a map to create subnets by stable keys, inherits the provider from the root module, and exports IDs for other components to use.

### 5.1. Directory Structure

~~~text
terraform/
├── main.tf
├── variables.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
~~~

### 5.2. Child Module Provider Requirements

File `modules/network/versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }
  }
}
~~~

The child module declares the provider source and minimum version it requires. The module does not create its own provider configuration; AWS connection settings are supplied by the root module.

### 5.3. Input Variables

File `modules/network/variables.tf`:

~~~hcl
variable "name" {
  description = "Logical name for the network"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "The network name must not be empty."
  }
}

variable "vpc_cidr" {
  description = "IPv4 CIDR block for the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "The VPC CIDR must be a valid IPv4 CIDR block."
  }
}

variable "subnets" {
  description = "Subnet definitions keyed by stable logical names"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  validation {
    condition     = length(var.subnets) > 0
    error_message = "At least one subnet must be provided."
  }

  validation {
    condition = alltrue([
      for subnet in values(var.subnets) :
      can(cidrnetmask(subnet.cidr_block))
    ])
    error_message = "Every subnet must have a valid IPv4 CIDR block."
  }
}

variable "tags" {
  description = "Common tags applied to the VPC and subnets"
  type        = map(string)
  default     = {}
}
~~~

Validation catches empty inputs or malformed CIDRs before Terraform applies changes. These checks do not yet prove that subnet CIDRs fall within the VPC CIDR or do not overlap; cross-value conditions require additional checks according to network requirements.

### 5.4. Resource Implementation

File `modules/network/main.tf`:

~~~hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = merge(var.tags, {
    Name = var.name
  })
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(var.tags, {
    Name = format("%s-%s", var.name, each.key)
  })
}
~~~

The VPC resource is created once. Subnets are created for each key in the map. Referencing the VPC ID creates an implicit dependency so Terraform creates the VPC before the subnets.

### 5.5. Outputs

File `modules/network/outputs.tf`:

~~~hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.this.id
}

output "vpc_cidr" {
  description = "CIDR block of the created VPC"
  value       = aws_vpc.this.cidr_block
}

output "subnet_ids" {
  description = "Subnet IDs keyed by the input subnet names"
  value = {
    for name, subnet in aws_subnet.this :
    name => subnet.id
  }
}
~~~

The `subnet_ids` output preserves the logical keys from the input. The root module can reference subnets by name without knowing internal resource details inside the module.

## 6. Calling the Module from the Root Module

The root module is responsible for selecting the environment, configuring providers and backends, and composing capabilities. Example:

File `versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

File `variables.tf`:

~~~hcl
variable "aws_region" {
  description = "AWS region for this deployment"
  type        = string
  default     = "ap-southeast-1"
}
~~~

File `main.tf`:

~~~hcl
provider "aws" {
  region = var.aws_region
}

module "network" {
  source = "./modules/network"

  name     = "payments-staging"
  vpc_cidr = "10.110.0.0/16"

  subnets = {
    application_a = {
      cidr_block        = "10.110.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    application_b = {
      cidr_block        = "10.110.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }

  tags = {
    Project     = "payments"
    Environment = "staging"
    ManagedBy   = "Terraform"
  }
}

output "network_vpc_id" {
  value = module.network.vpc_id
}

output "application_subnet_ids" {
  value = module.network.subnet_ids
}
~~~

The root module calls the `network` module using a local path source. Inputs specify the configuration of the network capability; outputs are exposed at the root for operators or other modules to consume.

The provider configuration lives in the root module. This enables the same `network` module to be reused across different regions, accounts, or authentication setups without modifying module source code.

## 7. Keeping Provider Ownership Clear

A reusable module should declare provider requirements in a `required_providers` block, but should generally not configure provider credentials or endpoints inside the child module itself.

The root module typically manages:

- Region, project, subscription, or account.
- Credentials and authentication mechanisms.
- Endpoints or environment-specific connection settings.
- Provider aliases when multiple configurations of the same provider are needed.

Child modules receive provider configurations via default inheritance or via the module's `providers` argument. If a child module requires multiple configurations of the same provider, it declares the needed aliases in `configuration_aliases`.

Keeping provider configuration at the root prevents the module from being tied to a specific account or region and lets callers explicitly control where resources are created.

## 8. Designing Dependencies Between Modules

Modules should exchange data through inputs and outputs. When one module needs an ID created by another module, the root module passes that output into the consuming module's input.

Example:

~~~hcl
module "network" {
  source = "./modules/network"

  name     = "payments"
  vpc_cidr = "10.120.0.0/16"

  subnets = var.subnets
}

module "application_security" {
  source = "./modules/application-security"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.subnet_ids
}
~~~

Output references create implicit dependencies between modules. Terraform knows `application_security` requires data from `network` and orders related operations in the graph accordingly.

Avoid creating circular dependencies between modules. If a network module needs input from an application module while the application module needs output from the network module, revisit the boundaries or extract part of the data into a predetermined input.

Do not use module-level `depends_on` as a substitute for proper data interface design. Add explicit dependencies only when there is a true behavioral dependency that input/output references cannot express.

## 9. Deciding Which Data Should Be Inputs

A module should accept data that callers need to decide, rather than assuming environment details or looking up information outside the contract.

Usually appropriate as inputs:

- Logical names and CIDR blocks.
- Instance sizes or service tiers.
- Subnet lists or deployment zones.
- Common tags and environment labels.
- Feature toggles that affect architecture.
- IDs of shared resources owned by other modules.

Do not force callers to pass values that can be safely derived inside the module unless they represent an environment decision. Conversely, do not hardcode values affecting security, cost, or deployment region when callers need control over them.

When there are many related inputs, using a strongly typed object can make the interface clearer. However, an overly large object with many optional attributes can turn into a confusing catch-all configuration. Group by meaningful concepts and document which fields are required.

## 10. Choosing Useful Outputs

Outputs should provide the information callers need to connect this capability with others. Examples:

- VPC ID for creating additional security groups or subnets.
- Map of subnet IDs keyed by logical name.
- Load balancer DNS name.
- Database endpoint or identifier.
- Role ARN or resource ID needed for integration.

Do not export every resource attribute just because the provider makes it available. Overly broad outputs create interfaces coupled to implementation details and make internal refactoring difficult.

If an output contains sensitive data, declare **sensitive = true** appropriately. A database endpoint is not necessarily a secret, though it may be internal information whose display should be restricted. If an output actually contains secrets or sensitive information, mark it sensitive and still protect state, plan artifacts, and backend access. Marking `sensitive` mainly masks values in supported display outputs; it does not encrypt or remove the data from state.

## 11. Selecting Module Sources and Managing Versions

Modules can be called from several sources:

- Local paths within a repository.
- Terraform Registry.
- Git repositories.
- Other module sources supported by Terraform.

Local path example:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Registry module example:

~~~hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"
}
~~~

Git source example with ref:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/terraform-modules.git//network?ref=v1.4.0"
}
~~~

For Registry modules, use the `version` attribute to constrain versions. For Git sources, pin a tested tag or commit ref rather than tracking a continuously changing branch.

A version management process should:

1. Clearly document input/output interface changes.
2. Determine whether changes are backward-compatible.
3. Use consistent versioning, such as Semantic Versioning if adopted by the organization.
4. Test the module against representative configurations.
5. Publish release notes and upgrade requirements.
6. Update module consumers in a controlled manner.

Removing an input, changing a data type, or altering the meaning of an output can be a breaking change. Never release a breaking change as a compatible update if existing consumers must modify their configurations.

## 12. Organizing Source Code Inside a Module

Terraform automatically loads all `.tf` files in the same module directory; splitting files is mainly for readability and maintainability.

A common layout:

| File | Contents |
|---|---|
| `versions.tf` | `required_version` and `required_providers` |
| `main.tf` | Primary resources and modules |
| `variables.tf` | Input variables |
| `outputs.tf` | Output values |
| `locals.tf` | Shared computed values |
| `data.tf` | Data sources |
| `README.md` | Purpose, inputs/outputs, and usage examples |

You do not need every file in every module. For small modules, one or two files may be easier to read. Organize by groups of responsibility and avoid creating excessive files just to separate small individual resources.

A module's README should explain:

- The capability the module provides.
- What the module creates and what it does not create.
- Terraform and provider requirements.
- Input variables along with defaults and validations.
- Outputs and their meanings.
- How to call the module.
- Notes on security, cost, and replacement behavior.

## 13. Testing Modules

Testing verifies that a module accepts inputs, builds configurations, and exposes outputs according to its contract.

Testing layers can include:

1. **Format:** ensure HCL code uses consistent formatting.
2. **Validate:** verify syntax and internal configuration consistency.
3. **Plan:** inspect what Terraform plans to create or modify given representative inputs.
4. **Unit-style tests:** verify conditions, outputs, or configuration behavior using Terraform's test framework and provider mocks where supported by the version.
5. **Integration tests:** deploy in a sandbox account or test environment to verify real provider and service behavior.
6. **Regression tests:** re-run the test suite when changing module or provider versions.

Basic commands:

~~~bash
terraform fmt -check
terraform init
terraform validate
terraform plan
~~~

A plan does not prove every operation will succeed on the target platform. It does not replace testing API permissions, quotas, connectivity, or service behavior. Integration tests require dedicated environments and controlled cleanup processes.

Do not write tests that merely mirror implementation structure. Tests should verify contracts or behaviors that matter to module consumers.

## 14. Documentation and Usage Examples

A module may have valid HCL yet be hard to use if inputs, outputs, and architectural assumptions are undocumented. The README should include a short but complete example showing how to call the module and consume its outputs.

Example:

~~~hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

module "network" {
  source = "./modules/network"

  name     = "orders-production"
  vpc_cidr = "10.130.0.0/16"

  subnets = {
    service_a = {
      cidr_block        = "10.130.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    service_b = {
      cidr_block        = "10.130.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}
~~~

Documentation must clarify that examples create real resources if applied, whether sample values need to be changed, and which provider permissions are required. Do not let users mistakenly assume that running validate or plan creates infrastructure.

## 15. Managing Module Changes and State

Resource addresses inside a module include the module instance path. For example:

~~~text
module.network.aws_vpc.this
module.network.aws_subnet.this["service_a"]
~~~

Renaming a module call, renaming a resource, or changing a `for_each` key can alter state addresses. If the goal is merely refactoring while continuing to manage the same object, use appropriate `moved` blocks and inspect the plan.

Example of changing a module address:

~~~hcl
moved {
  from = module.network
  to   = module.application_network
}
~~~

A `moved` block tells Terraform that the module instance has moved addresses. Verify that your Terraform version supports the syntax and that source/target addresses match the actual configuration.

When upgrading a module, review changes to resource addresses, inputs, outputs, and provider requirements. Do not apply a new module version solely because the version number increased; inspect the plan to understand the impact on managed resources.

## 16. Common Pitfalls in Module Development

| Mistake | Consequence | Fix |
|---|---|---|
| Module has too many responsibilities | Hard to understand, hard to upgrade, wide blast radius | Split by capability and lifecycle |
| Module is too small, wrapping a single simple resource | Increases composition complexity | Keep the resource in root if it has no reuse value |
| Hardcoding region or credentials in a child module | Hard to reuse and insecure | Move provider configuration to the root module |
| Inputs lack types or descriptions | Callers struggle to know valid data | Declare types, validations, and descriptions |
| Outputs expose too many internal details | Consumers couple to implementation | Expose only data belonging to the module contract |
| Using unstable `for_each` keys | State addresses shift and may cause replacements | Choose stable logical keys |
| Unpinned module sources | Same configuration may download different code over time | Pin a version or Git ref |
| Circular dependencies between modules | Terraform cannot determine execution order | Redesign inputs/outputs and boundaries |
| Overly broad `depends_on` | Reduces parallelism and hides real dependencies | Prefer accurate output/input references |
| Missing examples and documentation | Users call the module incorrectly or omit inputs | Write a README and representative examples |
| Skipping plan review after upgrades | May miss destroys/replacements | Inspect the plan for each consumer |

## 17. Workflow for Designing a New Module

You can follow this sequence when developing a module:

1. Identify the infrastructure capability and its owner.
2. List the resources in scope and what lies out of scope.
3. Determine which decisions callers need to control.
4. Design inputs with appropriate types, descriptions, defaults, and validations.
5. Define the minimal outputs consumers require.
6. Declare provider requirements and let the root module supply provider configurations.
7. Implement internal resources and dependencies.
8. Write usage examples and input/output documentation.
9. Run format, validate, plan, and appropriate tests in a safe environment.
10. Review state addresses and upgrade impacts before releasing the module.

## 18. Conclusion

A Terraform module should represent an infrastructure capability with clear responsibilities, lifecycle, and interface. Input variables capture the decisions callers provide; output values expose the required results; provider configurations usually belong to the root module; and modules connect via input/output references so Terraform infers dependencies.

Choose boundaries by capability rather than mechanically grouping or splitting resources. Use concrete data types, keep outputs concise, manage sources and versions intentionally, write documentation, and test against the contract. This design approach makes modules reusable across environments, easier to review, and able to evolve without coupling users deeply to internal implementation details.
