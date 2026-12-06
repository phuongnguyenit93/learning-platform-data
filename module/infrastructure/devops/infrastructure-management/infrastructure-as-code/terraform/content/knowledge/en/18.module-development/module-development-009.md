# Practice: Packaging an Infrastructure Component into a Reusable Module

## 1. Why Package Infrastructure into a Module?

An initial Terraform configuration often contains just a few resources. As systems grow, the same infrastructure patterns appear across multiple applications or environments: VPCs and subnets, security groups, virtual machines, storage buckets, databases, or service clusters. If every team copies HCL blocks manually, configurations quickly drift in naming, tags, security rules, provider versions, and variable conventions.

A **Terraform module** is a collection of HCL configuration files managed together for a specific infrastructure purpose. Every directory containing `.tf` files is a module. A module can include resources, data sources, input variables, local values, outputs, and child modules.

Packaging a component into a module enables you to:

- Reuse an infrastructure pattern across multiple projects or environments.
- Standardize configurations and operational rules.
- Expose a clear interface via input variables and outputs.
- Reduce HCL duplication across root modules.
- Control changes and versioning for the infrastructure component.
- Separate internal implementation details from the calling configuration.

A good module focuses on one meaningful responsibility, provides clear inputs and outputs, and avoids forcing users to know every internal detail. For instance, a network module can accept a CIDR, environment name, and subnet definitions, then export a VPC ID, subnet IDs, and details needed by an application module.

## 2. Understanding Root Modules and Child Modules

When you run Terraform in a working directory, all `.tf` configuration files in that directory together form the **root module**. The root module is the entry point of a Terraform run.

A module called from a `module` block in the root module or another module is called a **child module**.

Example project structure:

```text
terraform-project/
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
```

In this example:

- `terraform-project` is the root module.
- `modules/network` is a child module when called by the root module.
- The root module configures the backend, supplies inputs, and wires components together.
- The child module describes the network component and exposes required outputs.

Terraform does not require modules to use the exact file names `main.tf`, `variables.tf`, or `outputs.tf`. Terraform loads and merges all `.tf` files in the same directory. However, splitting files by role helps readers quickly find resources, inputs, and outputs.

A module can be called multiple times with different input sets. Each call creates a distinct module instance in the dependency graph and state.

## 3. Selecting an Appropriate Component to Package

Do not cram every resource of an entire system into one large module. Before creating a module, identify a component with a clear responsibility and boundary.

Examples suitable for packaging:

| Component | Primary Responsibility | Typical Inputs | Typical Outputs |
|---|---|---|---|
| Network | Create VPC, subnets, and basic routing | CIDR, availability zones, tags | VPC ID, subnet IDs |
| Security group | Manage network access rules | VPC ID, ingress/egress rules | Security group ID |
| Application instance | Provision servers for an application | AMI, instance type, subnet, security groups | Instance ID, private IP |
| Object storage | Create bucket and protection settings | Bucket name, encryption, versioning | Bucket name, ARN |
| Database | Provision database and connection settings | Engine, size, subnet group, security policy | Endpoint, port, identifier |

A module should have a goal that users can summarize concisely. If a module accumulates many unrelated inputs or outputs that are hard to explain, it may be combining multiple distinct responsibilities.

When choosing boundaries, ask:

- Which resources are typically created and modified together?
- Which resources have different lifecycles or ownership?
- Which components need to be reused in multiple places?
- Which data needs to be passed in and which data needs to be exposed?
- Does the component require an independent state, or is it just part of the root module?

Not every group of resources needs to become a module. For a small, single-use configuration, keeping resources in the root module can be easier to understand.

## 4. Designing the Module Interface Before Writing Resources

A module is called through a `module` block. Arguments inside that block correspond to input variables declared in the child module. Child module outputs are accessed via `module.<name>.<output>`.

Before implementing, sketch out the interface:

**Network module example:**

- Required inputs: `name`, `vpc_cidr`.
- Optional inputs: `public_subnets`, `private_subnets`, `tags`.
- Outputs: `vpc_id`, `public_subnet_ids`, `private_subnet_ids`.

The interface should express the needs of module consumers rather than exposing every internal resource detail. If users only need a list of subnets, the module can export a list of IDs instead of requiring callers to reference internal resource names directly.

A good interface has these characteristics:

- Variable names clearly convey intent.
- Concrete data types, preferring structured objects/maps when multiple attributes are needed.
- Descriptions explaining purpose and units of values.
- Sensible defaults for options that genuinely support defaults.
- Validation checks for important business rules.
- Outputs exposing only necessary data.
- Interface changes treated as changes that may affect callers.

## 5. Creating the Network Module Structure

We will package a VPC and its subnets into a `network` module. The module takes a VPC CIDR and subnet definitions, then exports the VPC ID and subnet IDs.

Structure:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
```

The goal of this example is to demonstrate how to package an infrastructure component behind a reusable interface. CIDR values, deployment regions, and providers must be adjusted to fit real accounts and environments.

### Declaring Provider Requirements

In `modules/network/versions.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

The child module declares the providers it needs and their source addresses. The root module also needs appropriate requirements. A module's version constraint specifies compatibility bounds; the specific version is selected by Terraform and recorded in the root module's lock file.

Child modules normally should not configure providers with `provider` blocks. Provider configurations are created in the root module and passed down to child modules. This lets callers control regions, credentials, endpoints, and provider aliases.

## 6. Declaring Input Variables

In `modules/network/variables.tf`:

```hcl
variable "name" {
  description = "Logical name of the network"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name must not be empty."
  }
}

variable "vpc_cidr" {
  description = "IPv4 CIDR block of the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "subnets" {
  description = "Map of subnets keyed by stable identifiers"
  type = map(object({
    cidr_block        = string
    availability_zone = string
    public            = bool
  }))
  default = {}
}

variable "tags" {
  description = "Additional tags applied to network resources"
  type        = map(string)
  default     = {}
}
```

The inputs are designed around the network component's domain:

- `name` is the logical name used for tags.
- `vpc_cidr` defines the VPC address range.
- `subnets` is a map giving each subnet a stable key and configuration object.
- `tags` allows callers to supply additional metadata.

Using a map for subnets preserves identification by key rather than depending on list position. Each key can be `public_a`, `private_a`, or a similar logical name. CIDR and availability zone attributes sit inside the value object.

Do not set defaults for required inputs if the module cannot choose a safe value suitable for every environment. For CIDRs and network names, requiring callers to supply explicit values helps prevent unintended infrastructure creation.

## 7. Creating Resources Inside the Module

In `modules/network/main.tf`:

```hcl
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
    Name = "${var.name}-${each.key}"
    Tier = each.value.public ? "public" : "private"
  })
}
```

The VPC resource uses the `vpc_cidr` input. Each subnet is created for a key in `var.subnets`.

Terraform infers the dependency between subnets and the VPC from the `aws_vpc.this.id` reference. You do not need `depends_on` for relationships already expressed directly through data.

The `merge` function combines common tags with resource-specific tags. Later maps override duplicate keys from earlier maps; therefore, the module intentionally places `Name` and `Tier` after `var.tags` to enforce the module's naming conventions.

Keep internal resource names simple and consistent. Callers generally do not need to know the local name `this`; they should consume outputs exposed by the module.

## 8. Exposing Outputs for Calling Modules

In `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.this.id
}

output "subnet_ids" {
  description = "Map of subnet IDs keyed by input key"
  value = {
    for key, subnet in aws_subnet.this :
    key => subnet.id
  }
}

output "public_subnet_ids" {
  description = "List of IDs of public subnets"
  value = [
    for key, subnet in aws_subnet.this :
    subnet.id
    if var.subnets[key].public
  ]
}

output "private_subnet_ids" {
  description = "List of IDs of private subnets"
  value = [
    for key, subnet in aws_subnet.this :
    subnet.id
    if !var.subnets[key].public
  ]
}
```

Outputs provide the interface for callers to consume data created by the child module. An output can return a single value, list, map, or object.

In this example:

- `vpc_id` provides the VPC ID.
- `subnet_ids` preserves the mapping between logical keys and subnet IDs.
- `public_subnet_ids` provides only subnets marked public.

Avoid arbitrarily exporting all internal attributes. More outputs make interfaces harder to keep stable and can inadvertently expose sensitive data.

If an output contains passwords, tokens, or other sensitive data, mark `sensitive = true` when appropriate and protect state. Marking `sensitive` only controls certain display outputs; values can still be stored in state.

## 9. Calling the Module from the Root Module

In the root module, declare the provider configuration and call the module:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"

  name     = "application"
  vpc_cidr = "10.140.0.0/16"

  subnets = {
    public_a = {
      cidr_block        = "10.140.1.0/24"
      availability_zone = "ap-southeast-1a"
      public            = true
    }
    private_a = {
      cidr_block        = "10.140.2.0/24"
      availability_zone = "ap-southeast-1a"
      public            = false
    }
  }

  tags = {
    Environment = "dev"
    ManagedBy   = "Terraform"
  }
}
```

`source` tells Terraform where to find the module. With a relative path, Terraform uses the module located inside the repository. The remaining arguments pass values to the child module's input variables.

The root module can consume outputs:

```hcl
output "vpc_id" {
  value = module.network.vpc_id
}

output "private_subnet_ids" {
  value = module.network.private_subnet_ids
}
```

In a larger system, expose meaningful values directly from the child module instead of duplicating filtering logic if the module already provides appropriate outputs. The example above illustrates accessing outputs via `module.network`.

## 10. Passing Providers to Child Modules

Provider configurations belong to the root module or a top-level module designed to configure providers. Child modules declare `required_providers` to specify the provider sources they need.

In simple cases, Terraform automatically passes the matching default provider configuration from the calling module down to the child module. When a provider alias is needed, the root module can pass it explicitly via the `providers` argument:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name     = "secondary"
  vpc_cidr = "10.150.0.0/16"
}
```

The child module still uses the local provider name `aws`; the root module maps that local name to the `aws.secondary` alias configuration.

For modules using multiple provider configurations or aliases, declare `configuration_aliases` in the child module's `required_providers` as needed. Avoid placing `provider` blocks inside child modules just to force regions or credentials, because doing so reduces reusability and can complicate using the module with `for_each`, `count`, or `depends_on`.

## 11. Modules Should Not Declare Their Own Backend

Backends are configured in the root module to define where state is stored for the entire run. Child modules do not declare their own backends.

For example, do not place this block inside a child module:

```hcl
terraform {
  backend "s3" {
    bucket = "company-state"
    key    = "network.tfstate"
    region = "ap-southeast-1"
  }
}
```

A child module called by a root module shares that run's state and graph. If an infrastructure component requires an independent state, design a separate root module or Terraform run with an appropriate backend/workspace.

Separating modules and separating state are two distinct decisions:

- Modules enable reuse and configuration organization.
- Root modules, backends, and workspaces define state boundaries and management scope.

Do not declare a separate backend inside a child module expecting the module to manage independent state on its own. Design clear root module boundaries when separate permissions, deployment schedules, or state lifecycles are required.

## 12. Controlling Inputs and Validation

Because modules are reused in multiple places, inputs need validation. Type constraints check structure and data types; validations enforce additional domain conditions.

For example, checking that subnet CIDRs fall within the VPC CIDR can be implemented using appropriate expressions or validations matching the module's design. Multi-value conditions can also be checked using resource `precondition` blocks or module testing tools.

Example of a simple validation for a subnet map:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
    public            = bool
  }))
  default = {}

  validation {
    condition = alltrue([
      for name in keys(var.subnets) : can(regex("^[a-z0-9_]+$", name))
    ])
    error_message = "Subnet keys may contain only lowercase letters, digits, and underscores."
  }
}
```

With a map, keys are already unique by type definition; validation here enforces key naming conventions. In real modules, use validation for additional meaningful rules such as naming conventions, allowed value sets, or count limits.

Example restricting environment names:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

Error messages should specify which value is invalid and how to correct it. Good validation helps module consumers catch mistakes near the call site rather than receiving cryptic provider errors.

## 13. Organizing Reusable Modules

A module should have a discoverable layout. Common file layout:

| File | Contents |
|---|---|
| `main.tf` | Primary resources and data sources |
| `variables.tf` | Input variables and validations |
| `outputs.tf` | Exposed outputs |
| `versions.tf` | Terraform and provider requirements |
| `locals.tf` | Computed internal values |
| `data.tf` | Data sources |
| `README.md` | Purpose, usage, inputs/outputs, and examples |

This is an organizational convention, not a Terraform requirement. For small modules, fewer files may work better; for large modules, files can be split by resource group.

Keep layouts consistent across a repository so teammates can switch between modules easily. The README should explain:

- What problem does the module solve?
- Which primary resources are created?
- Which inputs are required and which are optional?
- Which outputs can other modules consume?
- Which provider and Terraform versions are supported?
- Are there IAM, quota, or environment prerequisites?
- Is there a minimal module call example?

Do not create excessive files solely to follow a template. The goal is helping users find interfaces and related logic quickly.

## 14. Choosing Module Sources and Versions

Terraform supports several module source types:

- Local paths within a repository.
- Terraform Registry.
- Git repositories.
- Archives or other supported sources.

Local module example:

```hcl
module "network" {
  source = "./modules/network"
}
```

Registry module example:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "x.y.z"
}
```

The example above only illustrates declaration syntax; choose a real version from the Registry and read its documentation before use.

Git module example:

```hcl
module "network" {
  source = "git::https://example.com/platform/terraform-modules.git//network?ref=v1.2.0"
}
```

With Git sources, `ref` can point to a tag, branch, or commit. For reproducible deployments, use release tags or exact commits rather than relying on mutable branches.

Unlike providers, module sources are not managed by `.terraform.lock.hcl` under the same provider-locking mechanism. Manage module versions explicitly in source configuration and module change review workflows.

After changing a module source or version, run `terraform init` to download/update the module. Review module source changes and the plan before applying.

## 15. Calling the Same Module Multiple Times

A module can be called multiple times with different inputs:

```hcl
module "network_dev" {
  source = "./modules/network"

  name     = "dev"
  vpc_cidr = "10.160.0.0/16"
}

module "network_prod" {
  source = "./modules/network"

  name     = "prod"
  vpc_cidr = "10.170.0.0/16"
}
```

Each `module` block has its own local name and creates one module instance in the root module. Outputs are accessed via their respective names:

```hcl
output "dev_vpc_id" {
  value = module.network_dev.vpc_id
}

output "prod_vpc_id" {
  value = module.network_prod.vpc_id
}
```

When multiple components of the same kind exist, you can use `for_each` or `count` on the module call if the configuration and providers permit it. `for_each` keys become part of the module's state address, so pick keys that are stable and known at plan time.

Avoid using a single module call to merge environments with differing permissions, deployment schedules, or state requirements if doing so makes operational boundaries hard to control. You can use the same module source across separate root modules to preserve reuse while keeping state isolated.

## 16. Module Interfaces and Backward Compatibility

Once a module is consumed by multiple root modules, its inputs and outputs become a public interface. Changing the interface can break existing callers.

Changes that require careful evaluation:

- Removing or renaming an input variable.
- Changing an input from string to object or vice versa.
- Changing a default in a way that configures resources differently.
- Removing or renaming an output referenced by callers.
- Altering the semantics of an input even if its data type stays the same.
- Changing internal resource addresses so Terraform proposes replacements unless state is migrated.

When refactoring internal resource addresses inside a module, use `moved` blocks so Terraform recognizes state address moves. For published modules, consider how long to retain `moved` blocks so consumers upgrading from older versions can migrate safely.

Apply versioning to modules:

- Patch releases for bug fixes that do not alter interfaces or compatible behavior.
- Minor releases for backward-compatible feature additions.
- Major releases for breaking interface or behavioral changes.

This is a common semantic versioning convention; teams may define their own specific policy, but they should publish it clearly so consumers understand the impact.

## 17. Verifying a Module Before Reuse

Before publishing or reusing a module across multiple environments, verify its configuration and expected behavior.

Basic steps:

```bash
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

- `terraform fmt -recursive` standardizes HCL formatting across the directory tree.
- `terraform init` downloads modules/providers and initializes the root module's backend.
- `terraform validate` checks whether the configuration is valid.
- `terraform plan` shows proposed changes when using the module in a root module.

For reusable modules, verify at minimum:

- Required and optional inputs.
- Boundary values and invalid inputs.
- Whether outputs return the exact data callers need.
- Whether resources have the expected dependencies.
- Whether input changes cause unexpected replacements or deletions.
- Whether the module works with passed provider aliases.
- Compatibility across supported Terraform and provider versions.

Terraform's built-in test framework can be used on supported versions to test modules; teams can also test in sample root modules or sandbox environments. Pick an approach matching project risk and policies.

Never treat a passing `terraform validate` as proof that a module deploys safely. Validation does not replace planning, environment testing, and reviewing real-world impact.

## 18. Common Mistakes When Packaging Modules

| Mistake | Cause | Resolution |
|---|---|---|
| Child module cannot find provider | Missing or incorrect `required_providers` | Declare source address and provider requirements in the module |
| Child module uses wrong region | Provider configuration hardcoded in module | Pass provider configuration from the root module |
| Cannot access output | Output undeclared or misspelled | Declare the output and reference `module.<name>.<output>` |
| Inputs are hard to use | Interface exposes too many internal details | Design inputs around caller needs |
| Module creates unexpected resources | Unclear defaults or internal logic | Clarify defaults, validations, and plans |
| Refactoring module triggers replacement | Resource addresses changed | Use `moved` blocks or an appropriate state migration workflow |
| Module source changes unexpectedly | Tracking a mutable Git branch | Pin a specific tag or commit |
| Child module contains a backend | Confusing modules with root modules | Configure backends only in the root module |
| Output leaks secrets | Unnecessary sensitive attributes exposed | Minimize outputs, mark sensitive, and protect state |
| Module is too large and hard to reuse | Combines too many responsibilities | Split along component and lifecycle boundaries |

When troubleshooting, identify whether the issue lies in the input/output interface, provider requirements, module source, dependency graph, or state. Do not patch problems by adding arbitrary inputs or outputs without understanding module boundaries.

## 19. Workflow for Packaging an Infrastructure Component

A practical hands-on workflow can follow these steps:

1. **Choose a responsibility:** identify a reusable infrastructure component, such as networking or a storage bucket.
2. **Define the interface:** list required inputs, optional inputs, and outputs to expose.
3. **Create the module directory:** place the module under `modules/<name>` or in a dedicated repository.
4. **Declare requirements:** specify Terraform version and provider source/version constraints.
5. **Write input variables:** choose types, descriptions, defaults, and validations.
6. **Create resources:** use inputs and locals; express dependencies via attribute references.
7. **Expose outputs:** export only values callers need.
8. **Call from root module:** pass providers and appropriate inputs.
9. **Verify:** run `fmt`, `init`, `validate`, `plan`, and test inputs/outputs.
10. **Review the interface:** assess compatibility and state impact.
11. **Release:** tag a version and publish usage documentation.
12. **Upgrade safely:** update module source/version, review plans, and migrate state when needed.

Workflow diagram:

```mermaid
flowchart TD
    A["Choose infrastructure component"] --> B["Design inputs/outputs"]
    B --> C["Create module structure"]
    C --> D["Declare provider requirements"]
    D --> E["Write resources and locals"]
    E --> F["Expose outputs"]
    F --> G["Call from root module"]
    G --> H["fmt / init / validate / plan"]
    H --> I{"Passes review?"}
    I -->|No| B
    I -->|Yes| J["Version and release"]
    J --> K["Reuse in other environments"]
```

## 20. Key Takeaways

A Terraform module is a collection of HCL configurations that can be called and reused. The root module is the starting point of a run; child modules package components with clear responsibilities. A module's interface is expressed through input variables and outputs; provider requirements specify which plugins are needed, while the root module usually passes provider configurations down to child modules.

When packaging a component, design inputs/outputs first, use concrete data types, add appropriate validations, keep internal resource dependencies clear, and expose only necessary data. Never configure a separate backend inside a child module. Manage sources/versions, documentation, and interface changes like a lifecycle-managed product. Combining `fmt`, `init`, `validate`, `plan`, and review lets modules be reused safely while keeping control over state and infrastructure impact.
