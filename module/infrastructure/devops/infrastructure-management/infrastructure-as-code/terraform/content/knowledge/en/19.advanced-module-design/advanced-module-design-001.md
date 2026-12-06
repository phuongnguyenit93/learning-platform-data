# Distinguishing Base Modules, Composition Modules, and Environment Root Modules

As Terraform infrastructure grows, teams need to divide configurations into modules with clear responsibilities. A well-structured split enables infrastructure component reuse, multi-team coordination, and controlled per-environment deployments. Conversely, a split lacking clear boundaries produces oversized modules, confusing interfaces, dependency cycles, or leaves operators uncertain about which scope owns the state.

Modules can be organized into three design roles:

- **Base module:** encapsulates a relatively narrow infrastructure capability, such as networking, IAM, databases, or logging.
- **Composition module:** combines multiple base modules to build a larger platform or capability, such as an application stack comprising networking, compute, and monitoring.
- **Environment root module:** serves as the deployment entry point for a specific environment, providing provider configuration, backend settings, inputs, and calling the required modules.

These are architectural organization patterns, not three separate Terraform syntax types. All three are Terraform modules; the difference lies in their scope of responsibility, how they are called, and their role in the deployment workflow. This lesson explains how to distinguish them, design their interfaces, manage dependencies, and organize state when applying these patterns.

## 1. What is a module in Terraform?

A module is a collection of Terraform files within a single directory. The `.tf` files in that directory are processed by Terraform as a single configuration unit. Every Terraform configuration belongs to a module:

- **Root module:** the module in the directory the user selects when running Terraform commands.
- **Child module:** a module called from another module using a `module` block.

Example structure:

~~~text
terraform-project/
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── production/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── modules/
    ├── network/
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── compute/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

If Terraform is run inside `environments/dev`, that directory is the root module. When the root calls `../../modules/network`, the `modules/network` directory becomes a child module for that configuration run.

Filenames such as `main.tf`, `variables.tf`, or `outputs.tf` are conventions for organizing code. Terraform combines all `.tf` files within the same directory; splitting files does not create a module boundary.

### 1.1. A module is a configuration boundary, not a state boundary

Calling a child module does not create a separate state for that module. The root module and its child modules are managed in the same state belonging to the root module.

Example resource addresses:

~~~text
aws_vpc.main
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.web
~~~

The prefixes `module.network` and `module.application` indicate which module contains the resource. However, all of these addresses still belong to the current root module's state.

If you want to isolate deployment lifecycles or state access permissions, you must design separate root modules, backends, or state locations. Simply splitting code into child modules does not create that isolation.

## 2. Three module roles in architecture

The organizational flow from small components to deployment environments can be visualized as follows:

~~~mermaid
flowchart TD
    BASE["Base module<br/>network, IAM, database"] --> COMPOSE["Composition module<br/>application platform"]
    COMPOSE --> DEV["Root module: dev"]
    COMPOSE --> STAGE["Root module: staging"]
    COMPOSE --> PROD["Root module: production"]
~~~

The diagram illustrates a common organizational pattern: base modules are reused inside a composition module; environment root modules decide versions, inputs, and deployment configuration. Not every project must have all three layers. For smaller systems, the root module can call base modules directly.

### 2.1. Base module

A base module encapsulates a specific domain of responsibility. For example:

- **network:** VPC, subnets, route tables, and networking components.
- **iam:** roles, policies, and permission relationships.
- **database:** database instances, subnet groups, and parameters.
- **observability:** log groups, metrics, or alert rules.

A base module typically has a relatively small interface: inputs describing requirements and outputs exposing values needed by callers. It should avoid depending on specific environment names or making assumptions about the entire system.

### 2.2. Composition module

A composition module calls multiple base modules and connects them via inputs and outputs. It describes a more complete capability, for example:

- An application platform combining network, compute, and monitoring.
- A data platform combining storage, database, and access permissions.
- A secure workload combining IAM, network policy, and compute.

A composition module shields the root module from internal implementation details. However, it must keep its interface clean and only expose inputs and outputs that are meaningful to callers.

### 2.3. Environment root module

The root module is where Terraform commands are executed and owns the state of the deployment. An environment root module typically defines:

- Backend and state location.
- Provider configuration, account, and region.
- Environment-specific input values.
- Module versions or sources to use.
- Outputs for operations or integrating systems.
- Plan, review, approval, and apply workflows.

For example, `environments/dev` and `environments/production` can call the same composition module while passing different values and using separate states/backends.

## 3. Designing a base module

A good base module should encapsulate a capability that can be clearly described via inputs and outputs. It should not try to solve every problem for the entire system.

### 3.1. Example: network module

Structure:

~~~text
modules/
└── network/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    └── versions.tf
~~~

The `versions.tf` file declares provider requirements:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

A child module declares the providers it requires, but reusable modules generally should not define their own credentials or provider configurations. Provider configurations are supplied by the root module.

`variables.tf`:

~~~hcl
variable "name" {
  description = "Logical name of the network"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name must not be empty."
  }
}

variable "vpc_cidr" {
  description = "CIDR block of the VPC"
  type        = string
}

variable "private_subnets" {
  description = "Private subnets to create"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  validation {
    condition     = length(var.private_subnets) > 0
    error_message = "At least one private subnet must be declared."
  }
}
~~~

`main.tf`:

~~~hcl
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
  availability_zone = each.value.availability_zone

  tags = {
    Name = each.key
    Tier = "private"
  }
}
~~~

`outputs.tf`:

~~~hcl
output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Map of subnet key to subnet ID"
  value = {
    for key, subnet in aws_subnet.private :
    key => subnet.id
  }
}
~~~

This example focuses on how a module encapsulates a VPC and subnets, rather than being a full production networking module. In a real deployment, you must define route tables, NAT, IPv6, flow logs, and network policies according to requirements.

### 3.2. Inputs should express requirements, not expose every detail

Module inputs should reflect decisions the caller needs to make. For example, `vpc_cidr` and `private_subnets` are meaningful values at the network level.

Avoid creating too many variables just to pass through every rarely needed argument. A module with dozens of unstructured inputs is difficult to use and hard to keep compatible.

Related data can be grouped using an object:

~~~hcl
variable "network_config" {
  description = "Network configuration"
  type = object({
    vpc_cidr             = string
    private_subnet_cidrs = list(string)
    enable_dns           = optional(bool, true)
  })
}
~~~

Objects are suitable when fields form a single configuration unit. However, avoid nesting objects too deeply if it makes it hard for module users to tell where values belong.

### 3.3. Outputs are contracts between modules

A module should expose the values callers need, rather than requiring callers to reference internal resources directly.

For example, the root module should use:

~~~hcl
output "network_vpc_id" {
  value = module.network.vpc_id
}

output "private_subnet_ids" {
  value = module.network.private_subnet_ids
}
~~~

Do not rely on internal addresses such as `module.network.aws_vpc.main.id`. Internal references break module boundaries and make refactoring internal resources difficult.

Outputs need stable names, clear descriptions, and predictable data types. When renaming or removing an output, evaluate all callers because that is an interface change.

## 4. Designing a composition module

A composition module connects multiple base modules into a system-level configuration. It generally does not need to know how each module creates resources, instead passing inputs and receiving outputs through public interfaces.

### 4.1. Example: application platform

Structure:

~~~text
modules/
├── network/
├── compute/
├── observability/
└── application-platform/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    └── versions.tf
~~~

The composition module's `variables.tf` declares the interface used by the root module:

~~~hcl
variable "name" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

variable "instance_type" {
  type = string
}
~~~

The `application-platform` module can call child modules:

~~~hcl
module "network" {
  source = "../network"

  name            = var.name
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "compute" {
  source = "../compute"

  name          = var.name
  subnet_ids    = values(module.network.private_subnet_ids)
  instance_type = var.instance_type
}

module "observability" {
  source = "../observability"

  name          = var.name
  resource_arns = module.compute.instance_arns
}
~~~

Outputs from the `network` module are passed to `compute`; `compute` outputs are passed to `observability`. Terraform infers dependencies from these references.

Module-level graph:

~~~mermaid
flowchart TD
    NETWORK["module.network"] --> COMPUTE["module.compute"]
    COMPUTE --> OBS["module.observability"]
~~~

The example assumes the `compute` module has an `instance_arns` output and the modules have corresponding inputs. Input/output names and types must be consistent across actual modules.

### 4.2. Composition modules should orchestrate, not duplicate logic

If a composition module recreates resources already managed by a base module, the team ends up with two ways of implementing the same capability. That increases maintenance cost and makes it hard to determine where to fix bugs.

A composition module should focus on:

- Selecting which base modules to combine.
- Passing data between modules.
- Setting sensible system-level defaults.
- Exposing capability-level outputs.
- Expressing dependencies between components.

If a behavior belongs solely to networking, leave that responsibility to the `network` module. The composition module should only add logic genuinely tied to combining networking with other capabilities.

### 4.3. Do not create a composition module just to wrap one module

A module that only calls a single child module and forwards all inputs and outputs may add no value. A wrapper layer is only useful when it provides a stable interface, enforces common policies, combines multiple capabilities, or intentionally hides complexity.

Before adding another module layer, ask whether it establishes a useful responsibility boundary or contract. Each new layer lengthens resource address paths and increases investigation overhead.

## 5. Environment root modules

A root module is a specific deployment entry point. For a system requiring multiple environments, separate directories can be created for each environment:

~~~text
environments/
├── dev/
│   ├── main.tf
│   ├── providers.tf
│   ├── backend.tf
│   ├── variables.tf
│   └── terraform.tfvars
├── staging/
│   ├── main.tf
│   ├── providers.tf
│   ├── backend.tf
│   ├── variables.tf
│   └── terraform.tfvars
└── production/
    ├── main.tf
    ├── providers.tf
    ├── backend.tf
    ├── variables.tf
    └── terraform.tfvars
~~~

Each directory acts as an independent root module when Terraform is run inside it. Root modules can call the same composition module while maintaining separate state locations and inputs.

### 5.1. Dev root module

`environments/dev/main.tf`:

~~~hcl
module "platform" {
  source = "../../modules/application-platform"

  name            = "app-dev"
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
  instance_type   = "t3.small"
}
~~~

`providers.tf`:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}
~~~

`variables.tf`:

~~~hcl
variable "aws_region" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}
~~~

`terraform.tfvars`:

~~~hcl
aws_region = "ap-southeast-1"
vpc_cidr   = "10.70.0.0/16"

private_subnets = {
  app_a = {
    cidr_block        = "10.70.1.0/24"
    availability_zone = "ap-southeast-1a"
  }
  app_b = {
    cidr_block        = "10.70.2.0/24"
    availability_zone = "ap-southeast-1b"
  }
}
~~~

### 5.2. Production root module

Production can call the same module while passing different parameters:

~~~hcl
module "platform" {
  source = "../../modules/application-platform"

  name            = "app-production"
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
  instance_type   = "m7i.large"
}
~~~

Production should use a separate backend/state location and cloud identities restricted by policy. Provider configurations and inputs must be reviewed against production requirements, including availability, backup, encryption, network access, and IAM permissions.

### 5.3. Separate backend/state location

The backend for each root module can be configured using partial configuration. Example `backend.tf`:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

`backend.hcl` in the dev environment:

~~~hcl
bucket       = "company-terraform-state"
key          = "application/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

The S3 backend `use_lockfile` option requires Terraform 1.10.0 or later. Therefore, the root module in this example sets `required_version` accordingly; if using an older version, choose a locking mechanism supported by that version and update the configuration appropriately.

In production, the key might be:

~~~hcl
bucket       = "company-terraform-state"
key          = "application/production/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Backend values are passed via `terraform init -backend-config=backend.hcl`. Backend configurations cannot reference input variables or local values because the backend is initialized before Terraform evaluates those expressions.

Do not put credentials in backend files. Use roles, workload identity, or a credential chain suited to the execution environment.

### 5.4. Why not just use workspaces for every environment?

Terraform workspaces create multiple states for the same root module configuration. This is a good fit when environments share nearly identical structures and can use the same permissions, provider configuration, and workflow.

However, workspaces do not create security boundaries on their own. If dev and production require different backends, cloud permissions, approvals, or lifecycles, separate root modules usually provide better separation of responsibilities and reduce the risk of targeting the wrong environment.

Workspaces can still be used within a root module where appropriate, but conventions must be documented and the active workspace verified before every operation. Never rely on workspace names as the sole safeguard for production.

## 6. Division of responsibilities across the three roles

| Criterion | Base module | Composition module | Environment root module |
|---|---|---|---|
| Purpose | Encapsulate a single infrastructure capability | Combine multiple capabilities | Deploy a specific environment |
| Main contents | Resources, data sources, inputs/outputs | Module calls, input/output wiring | Backend, providers, module calls, environment variables |
| Consumers | Composition module or root module | Root module | Operators and pipelines |
| Own state | No | No | Owns the state of the root deployment |
| Provider config | Usually received from caller | Usually received from caller and passed down | Declares provider configuration |
| Frequent changes | Resources/schema, inputs/outputs | Combined components and data flow | Environment inputs, backend, versions, and providers |
| Primary review | Module owner and domain specialist | Platform/architecture owner | Environment owner and operations |

The table above describes a common organization model. A base module can also be called directly from a root module; a composition module is not mandatory in every project.

## 7. Passing providers through module layers

Reusable modules should declare provider sources and version requirements, leaving the root module to supply provider configurations. This lets the root module control regions, accounts, roles, and credentials.

### 7.1. Inherited default provider

If a child module uses the same default provider configuration, Terraform can inherit the configuration from the calling module. The child module should still declare `required_providers` to specify the provider source and compatibility constraints.

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Do not place access keys or credentials inside reusable modules. Authentication configuration belongs to the deployment environment and should be supplied via root provider configurations or the credential chain.

### 7.2. Passing provider aliases

When a root module needs multiple provider configurations, such as two regions, aliases can be declared:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
~~~

Passing a provider alias into a module:

~~~hcl
module "disaster_recovery" {
  source = "../../modules/replica"

  providers = {
    aws = aws.dr
  }
}
~~~

The child module receives the mapped provider configuration. When a composition module calls a child module and needs to pass a provider alias, it must forward the appropriate mapping. Do not assume aliases are automatically inherited like the default provider.

### 7.3. Do not configure dedicated providers inside reusable child modules

Reusable child modules generally should not contain their own `provider "aws"` blocks because doing so reduces reusability and can prevent certain module operations such as `for_each`, `count`, or `depends_on` on the module call.

Let the root module manage provider configurations and pass them down. Child modules should only declare provider requirements and use the necessary resources and data sources.

## 8. Designing stable input/output contracts

A module's interface is what callers depend on. A good contract needs clear data types, meaningful names, and documented behavior.

### 8.1. Input design rules

- Use specific types such as `string`, `number`, `bool`, `list(object(...))`, `map(object(...))`.
- Provide a `description` for variables configured by module users.
- Use `default` only when the default value is genuinely safe and meaningful.
- Use `validation` to check conditions determinable from the input.
- Do not provide defaults for values the environment must actively decide.
- Avoid a single massive object variable containing multiple unrelated areas of responsibility.

Example:

~~~hcl
variable "instance_type" {
  description = "EC2 instance type for the workload"
  type        = string
  default     = "t3.small"
}

variable "enable_monitoring" {
  description = "Enable monitoring configuration for the workload"
  type        = bool
  default     = true
}
~~~

### 8.2. Output design rules

Outputs should expose stable values needed by the calling module:

In a module that declares a `compute` module and receives a `service_endpoint` output from it, the root module can expose that value via its own output:

~~~hcl
output "service_endpoint" {
  description = "Endpoint of the deployed service"
  value       = module.compute.service_endpoint
}
~~~

Do not export every resource attribute just because you can. Every output is part of the interface that must be maintained. Sensitive outputs must be marked with `sensitive = true`, though state and plans still need to be protected.

### 8.3. Interface changes can be breaking changes

The following changes can break module callers:

- Removing or renaming a required input.
- Changing an input's type.
- Removing or renaming an output that is in use.
- Changing the meaning of a default value.
- Changing an input object's structure.
- Changing provider requirements or alias mappings.

When changing an interface, provide a migration guide, update the changelog, and release a new version according to policy. Do not alter shared module interfaces without evaluating consumers.

## 9. Managing module sources and versions

Module sources can be local paths, registries, or Git sources. Source selection affects reusability and version control.

### 9.1. Local module source

Use relative paths when modules live in the same repository:

~~~hcl
module "network" {
  source = "../../modules/network"
}
~~~

Local sources are convenient for co-located repository development. Changes inside the module take effect directly for any root module using that source; no separate version publishing is required.

### 9.2. Registry module

For modules from a registry:

~~~hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.80.0.0/16"
}
~~~

Pinning versions ensures the root module uses a deterministic release. When upgrading, review the changelog and plan diffs. Input syntax must match the interface of the chosen module version.

### 9.3. Git module source

Sources can point to a Git repository and ref:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/terraform-modules.git//modules/network?ref=v2.3.0"
}
~~~

In actual deployments, replace the URL with a repository authorized by your organization. Use tags or immutable commit refs per release policy, avoiding tracking continuously changing branches in production.

### 9.4. Controlled module upgrades

Upgrade procedure:

1. Identify module callers and the current version.
2. Read the changelog and breaking changes.
3. Update the source/version in a reviewed change.
4. Run `init` to fetch the new module.
5. Run `validate` and generate a plan.
6. Review resource diffs, replacements, and outputs.
7. Verify in non-production environments before production.
8. Update documentation and record the new version.

Terraform does not have a universal provider-style lock file that locks every module source via the same provider lock mechanism. Therefore, pinning versions or immutable refs in the module source is essential for controlling inputs.

## 10. Dependencies and module boundaries

Composition modules connect base modules via outputs and inputs. Output references create a clear dependency graph.

~~~hcl
module "network" {
  source = "../network"

  name            = var.name
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "database" {
  source     = "../database"
  subnet_ids = values(module.network.private_subnet_ids)
}
~~~

The `database` module depends on the subnet output of `network`. Terraform knows `network` must produce the required data before processing dependent operations.

### 10.1. Prefer data-driven dependencies

If module B needs a VPC ID from module A, pass that output as an input. Avoid broad `depends_on` declarations when data references already express the relationship.

~~~hcl
module "application" {
  source = "../application"
  vpc_id = module.network.vpc_id
}
~~~

### 10.2. Use module-level depends_on only for ordering relationships not expressible via data

The `module` block supports `depends_on`, but it creates a broad dependency for the module. Use it only when an operational wait relationship exists that cannot be expressed via inputs/outputs.

Do not use `depends_on` merely to force block execution order to match line order in a file. Unnecessary dependencies can delay data sources and make plans less specific.

### 10.3. Avoid dependency cycles

Do not design module A to require an output from B while B also requires an output from A. Dependency cycles prevent Terraform from ordering operations.

If two capabilities need two-way information exchange, consider:

- Extracting shared data into an independent module or resource.
- Turning one value into an input supplied by the root module.
- Splitting the deployment into stages with clear boundaries.
- Designing outputs along a single deterministic dependency direction.

Never add `depends_on` to mask a data dependency cycle. Address the root cause in the design.

## 11. Separating state and lifecycle by root module

Base modules and composition modules do not have independent state when called from the same root module. State belongs to the root module, determined by the root module's backend and workspace.

### 11.1. When should you split root modules?

Consider splitting root modules when:

- Components have independent deployment lifecycles.
- Owning teams or apply permissions differ.
- States vary in scale or rate of change.
- Blast radius isolation is required.
- Backends or credentials require different access controls.
- Environments have separate approval requirements or deployment schedules.

For example, network foundation and application workloads can be split into two root modules. When doing so, define how information is exchanged between them—such as through controlled outputs, remote state, or an appropriate registry/configuration system.

### 11.2. Do not split root modules just to have more directories

Every root module adds another state, backend configuration, pipeline, and operational workflow to maintain. If components always change together and are owned by the same team, splitting too granularly can complicate deployments.

Choose boundaries based on lifecycle, ownership, blast radius, and access permissions—not merely file count.

### 11.3. Passing data between root modules

An independent root module cannot directly reference `module.network.vpc_id` from another root module. Instead, use a well-designed data exchange mechanism, such as:

- `terraform_remote_state` to read outputs from another state.
- A parameter store or service registry.
- Inputs passed by a pipeline from a verified step.
- A shared inventory/configuration system.

If using `terraform_remote_state`, readers must be granted appropriate permissions to the source state. State may contain more data than the published outputs, so carefully evaluate permissions and security models.

## 12. Testing and quality control for modules

Base modules and composition modules should have testing suited to their roles.

### 12.1. Configuration checks

~~~bash
terraform fmt -recursive
terraform init -backend=false
terraform validate
~~~

`fmt` standardizes HCL formatting. `init -backend=false` initializes modules without connecting to a backend, useful for certain configuration checks. `validate` verifies the validity of the configuration and loaded modules.

These commands do not prove real infrastructure can be deployed successfully. You must also verify providers, credentials, APIs, and plans in an appropriate environment.

### 12.2. Testing base modules

Base module testing focuses on:

- Input validation.
- Resource schema and provider compatibility.
- Output contracts.
- Minimal and optional input cases.
- Naming/tagging and policies.
- Resource changes that could trigger replacement.

You can use Terraform test with test files matching your Terraform and provider versions, or your organization's module testing tools.

### 12.3. Testing composition modules

Composition modules must verify data flow between modules:

- Base module outputs pass cleanly into subsequent module inputs.
- Dependency graph has no cycles.
- Child modules are compatible in terms of providers and versions.
- Composition-level outputs reflect the intended published values.
- Optional inputs do not produce missing or conflicting configurations.

### 12.4. Testing environment root modules

Root modules must verify deployment context:

- Backend and state location.
- Corresponding workspace or root directory.
- Provider account, region, and role.
- Environment-specific inputs.
- Whether the plan contains unexpected changes.
- Approval and artifacts matching the target commit.

Never run production `apply` just to test a module. Use validation, plans, tests, and non-production environments before modifying critical infrastructure.

## 13. Versioning and compatibility policies

Shared modules need versioning rules so consumers know which changes are compatible.

A common convention:

- **Patch:** bug fixes or documentation updates without breaking caller interfaces.
- **Minor:** backward-compatible feature additions, such as new optional inputs.
- **Major:** changes that may require callers to modify their configurations.

This is a common SemVer convention for modules, not a Terraform syntax requirement. Teams must clearly publish their versioning policy and deprecation handling.

### 13.1. Phased deprecation

When removing an input or output:

1. Mark or announce the field slated for deprecation.
2. Provide a replacement field and migration examples.
3. Give callers time to transition.
4. Track root modules still using the old field.
5. Remove it only in a declared breaking-change release.

Do not delete an input or output simply because the module owner no longer uses it. Callers may still depend on the old contract.

### 13.2. Avoid overly tight provider constraints in child modules

Child modules should declare version constraints broad enough to express the minimum version and tested compatibility range. The root module is responsible for selecting specific versions via the lock file.

If a child module requires an unnecessarily narrow version, other modules may fail to combine in the same root module. If constraints are too loose, the module might encounter untested versions. Choose constraints based on actual compatibility.

## 14. Module design anti-patterns

### Overly large modules

A single module managing networking, databases, IAM, compute, and monitoring leads to complex interfaces and multiple teams editing the same scope. Split by distinct capability responsibilities when there is a clear benefit.

### Overly small modules

A module wrapping a single resource without offering a useful interface or reuse adds abstraction layers and lengthens address paths. Keep resources directly in the composition or root module if splitting is unnecessary.

### Composition modules duplicating domain logic

If a composition module re-implements resources already handled by a base module, behavior can diverge across the two places. Keep domain logic in the responsible module.

### Child modules managing their own credentials

Hardcoding credentials or defining dedicated provider configurations inside reusable modules reduces reusability and increases security risks. Let the root module supply provider configurations via proper authentication mechanisms.

### Using workspaces as security boundaries

Workspaces only separate state within a backend. They do not isolate cloud permissions, approvals, or repository access. Use separate root modules, backends, and identities when stronger boundaries are needed.

### Module callers accessing internal resources

Directly referencing resource addresses inside a child module breaks its interface. Expose required outputs and have callers consume those outputs.

### Multiple independent root modules sharing one state

Multiple root modules writing to the same state location can cause conflicts and mismanage resources. Each root module needs a dedicated state location.

### Upgrading modules without checking consumers

Changes to shared modules can impact many environments. Verify callers, plans, and migration guides before releasing a new version.

## 15. Step-by-step module design process

When designing a multi-layer Terraform system, follow this sequence:

1. **Identify capabilities:** list domains such as networking, IAM, databases, compute, and observability.
2. **Assign owners:** define who is responsible for each domain and who reviews changes.
3. **Design base modules:** choose resources, inputs/outputs, and provider requirements.
4. **Verify interfaces:** ensure inputs are clearly typed, outputs are sufficient, and internal details are hidden.
5. **Design composition modules:** combine base modules via outputs and inputs.
6. **Define root modules:** select environments, backends, providers, and state boundaries.
7. **Organize versions:** pin sources and establish module upgrade rules.
8. **Check dependencies:** avoid cycles and unnecessary `depends_on` declarations.
9. **Test:** run `fmt`, `validate`, tests, and environment plans.
10. **Review blast radius:** evaluate resource replacements, state ownership, and apply permissions.
11. **Deploy progressively:** apply in lower environments following standard workflows.
12. **Update documentation:** maintain READMEs, input/output contracts, runbooks, and changelogs.

## 16. End-to-end layering example

A sample architecture:

~~~text
terraform/
├── modules/
│   ├── network/
│   ├── compute/
│   ├── database/
│   ├── observability/
│   └── application-platform/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    ├── staging/
    └── production/
~~~

Deployment flow:

1. Base modules `network`, `compute`, `database`, and `observability` encapsulate individual capabilities.
2. The `application-platform` composition module wires capabilities according to the application architecture.
3. Root modules `dev`, `staging`, and `production` call the composition module with environment-specific inputs.
4. Each root module uses a backend/state location matching its lifecycle and access permissions.
5. Pipelines generate plans, run reviews, and apply per root module under appropriate approvals.

~~~mermaid
flowchart TB
    subgraph BASE["Base modules"]
      N["network"]
      C["compute"]
      DB["database"]
      O["observability"]
    end
    subgraph COMPOSE["Composition module"]
      AP["application-platform"]
    end
    subgraph ROOT["Environment root modules"]
      DEV["dev state"]
      STG["staging state"]
      PROD["production state"]
    end
    N --> AP
    C --> AP
    DB --> AP
    O --> AP
    AP --> DEV
    AP --> STG
    AP --> PROD
~~~

The diagram illustrates code reuse relationships. Each root module has its own state when configured with a dedicated backend/state location; base modules and composition modules do not independently own state.

## 17. Key takeaways

Base modules encapsulate a clearly scoped infrastructure capability with a stable input/output interface. Composition modules connect multiple base modules to deliver a larger capability. Root modules are where Terraform executes, configuring backends and providers, supplying environment-specific inputs, and owning deployment state.

All three roles are Terraform modules; the distinction lies in architectural responsibility. Child modules have no separate state when called from a root module. When you need to separate lifecycles, access permissions, or blast radius, create separate root modules and state locations.

Good design starts with clear responsibility boundaries, clean interfaces, and unidirectional dependencies. Keep provider configurations in root modules, pass data via outputs/inputs, pin module versions, and verify every change that could impact callers. When layered properly, teams can reuse configurations while maintaining control over every environment and state.
