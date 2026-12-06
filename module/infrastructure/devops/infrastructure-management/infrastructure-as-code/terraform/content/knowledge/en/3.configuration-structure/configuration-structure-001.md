# Distinguishing Between Root Module and Child Module in a Project

## 1. Why understand module structure?

A Terraform project may start with just a few resources in a single directory. As infrastructure grows, the configuration typically expands to include networking, compute instances, databases, storage, access permissions, and shared services. If everything is placed in one large set of files, searching, modifying, and reusing configurations becomes increasingly difficult.

Terraform provides the module mechanism to organize configurations into units with well-defined interfaces. In a project, the **root module** is the module in the directory that the operator uses as the entry point to run Terraform; a **child module** is a module called from another module via a `module` block. The root module typically orchestrates the entire deployment configuration, while a child module encapsulates a portion of infrastructure so it can be reused and managed independently in terms of code structure.

Properly distinguishing these two types of modules helps HCL authors decide where to place provider configurations, input variables, outputs, and resources, and how to pass data between parts of the project. This is the foundation for building well-organized Terraform configurations, controlling the dependency graph, and supporting the plan/apply workflow.

## 2. What is a module in Terraform?

A module is a collection of Terraform configuration files in the same directory. The `.tf` files in a directory are read by Terraform as a single unified configuration, regardless of whether the author splits them into `main.tf`, `variables.tf`, `outputs.tf`, or other filenames.

A module can include:

- **Resource:** declares infrastructure resources to be managed.
- **Data source:** reads information about existing resources or data.
- **Input variable:** receives values from the caller of the module.
- **Output:** exposes values for the calling module to use.
- **Provider requirement:** declares which providers the module needs and their associated version constraints.
- **Terraform settings:** declares Terraform requirements and settings that apply to the module.

A module can be used directly as a root module or called by another module as a child module. Therefore, root and child describe **the role of a module in a Terraform run**, not two different syntax types or resource types.

## 3. Root module

The root module is the top-level module that Terraform uses when an operator runs commands such as `terraform init`, `terraform plan`, and `terraform apply`. In common practice, it is the current working directory containing the configuration files for the deployment.

For example, if Terraform is run inside the `environments/dev` directory, the Terraform files in that directory form the root module for that run:

```text
terraform-project/
└── environments/
    └── dev/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── terraform.tf
```

The root module typically handles the following responsibilities:

1. Declaring overall requirements for the deployment, such as the Terraform version and required providers.
2. Configuring providers, for example selecting an AWS region or connection details for a platform.
3. Receiving input values for the target deployment environment.
4. Calling the required child modules and passing data to them.
5. Connecting outputs between modules and exposing values needed by operators or external systems.

A root module can declare resources directly. Using child modules is a configuration organization choice; Terraform does not require every resource to reside inside a child module.

A project may have multiple root module directories, such as `environments/dev` and `environments/prod`. When running Terraform in each directory, each directory becomes its own root module and typically has its own state depending on how the project configures its backend or workspaces.

## 4. Child module

A child module is a module called from another module using a `module` block. It typically resides in a subdirectory of the project or is fetched from the Terraform Registry, a Git repository, or another supported module source.

Example project structure:

```text
terraform-project/
├── environments/
│   └── dev/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

In this structure, `environments/dev` is the root module when Terraform is run there. `modules/network` is a child module if the root module calls it via `module "network"`.

A child module usually encapsulates a specific responsibility, such as:

- Creating a virtual network and subnets.
- Creating a compute cluster and related configurations.
- Creating a storage bucket along with access policies.
- Provisioning a shared group of resources used across multiple environments.

A child module should have an easy-to-understand interface. Input variables describe the data the module needs to receive; outputs describe the results the module provides. As a result, callers do not need to depend on internal implementation details inside the module.

## 5. How does a root module call a child module?

A root module calls a child module using a `module` block. The `source` attribute specifies where to load the module from. For a local module in the example above, the root module uses a relative path:

```hcl
module "network" {
  source = "../../modules/network"

  name     = "dev-network"
  vpc_cidr = var.vpc_cidr
}
```

The name `network` is the label of the module call. The root module can reference outputs from this call using the expression `module.network.<output_name>`. The `source` path in the example is resolved relative to the directory of the calling module.

The values assigned inside the `module` block correspond to the input variables declared by the child module. If a child module defines a required variable that the caller omits and that has no default value, Terraform will report an error when evaluating the configuration.

### Complete example with a network module

The following example uses AWS to illustrate how a root module calls a child module. The child module creates a VPC; the root module passes the name and CIDR block and then exports the VPC ID.

**Directory structure**

```text
terraform-project/
└── environments/
    └── dev/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── modules/
            └── network/
                ├── main.tf
                ├── variables.tf
                └── outputs.tf
```

To keep the example concise, the child module is placed inside the `dev` directory. For an organization shared across multiple environments, you can place the `modules` directory at the project root and adjust the `source` path accordingly.

**Root module — `main.tf`**

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"

  name     = "dev-network"
  vpc_cidr = var.vpc_cidr
}
```

**Root module — `variables.tf`**

```hcl
variable "vpc_cidr" {
  description = "IPv4 address range for the dev environment VPC"
  type        = string
  default     = "10.20.0.0/16"
}
```

**Root module — `outputs.tf`**

```hcl
output "vpc_id" {
  description = "ID of the VPC created by the child module"
  value       = module.network.vpc_id
}
```

**Child module — `modules/network/main.tf`**

```hcl
resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = var.name
  }
}
```

**Child module — `modules/network/variables.tf`**

```hcl
variable "name" {
  description = "Name tag assigned to the VPC"
  type        = string
}

variable "vpc_cidr" {
  description = "IPv4 address range for the VPC"
  type        = string
}
```

**Child module — `modules/network/outputs.tf`**

```hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.this.id
}
```

When Terraform processes the configuration, the root module passes `name` and `vpc_cidr` into the child module. The child module uses those two values to configure the `aws_vpc.this` resource and outputs `vpc_id`. The root module reads this value via `module.network.vpc_id` and re-exposes it under the output name `vpc_id`.

The example demonstrates unidirectional data flow across the module interface:

```mermaid
flowchart TD
    A[Root module inputs] --> B[Module block: network]
    B --> C[Child module input variables]
    C --> D[Resource aws_vpc.this]
    D --> E[Child output vpc_id]
    E --> F[Root module output]
```

To practice this, you need valid AWS credentials and permissions to create a VPC. This example only illustrates module structure; run `terraform init` and `terraform validate` before reviewing `terraform plan`. Only run `terraform apply` after reviewing the plan and confirming that the resources, region, and estimated costs are appropriate.

## 6. Passing providers from the root module to a child module

A provider is the component that connects Terraform to an infrastructure management platform. In common module design, the root module configures providers, while child modules declare the providers they require and receive provider configurations from the calling module.

The example above declares the `provider "aws"` configuration in the root module. The child module can use the default AWS configuration inherited from the root module. The child module should still declare `required_providers` to specify the provider source address and version constraints it needs:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}
```

This block declares a provider requirement; it does not create a separate AWS connection configuration. Settings such as region or authentication configuration are typically managed in the root module so child modules use them consistently.

If a project needs multiple provider configurations, such as two AWS regions or two accounts, the root module can declare provider aliases and pass specific configurations via the `providers` attribute inside the `module` block:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-northeast-1"
}

module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name     = "secondary-network"
  vpc_cidr = "10.30.0.0/16"
}
```

In this example, the child module receives the provider configuration mapped from `aws.secondary`. When using provider aliases, you must declare and pass the appropriate mapping; do not assume all aliased configurations are automatically inherited like the default provider.

## 7. How root and child modules interact in the dependency graph

Terraform builds a dependency graph from references in the configuration. When a root module passes a value into a child module, or a resource references a module output, those relationships help Terraform determine the order of operations.

For example, if a network module outputs a subnet ID and a compute module takes that subnet ID as an input, Terraform can infer that the compute module depends on the result of the network module. As a result, the required network resources are processed before the compute resources that use them.

```mermaid
flowchart TD
    A[Root module] --> B[Child module: network]
    A --> C[Child module: compute]
    B --> D[Output subnet_id]
    D --> E[Input subnet_id of compute]
    E --> F[Compute resources]
```

Prefer expressing dependencies through actual data references, such as `subnet_id = module.network.subnet_id`. This both passes data and helps Terraform understand relationships between components. Only use `depends_on` when there is a required dependency that Terraform cannot infer from normal references.

## 8. Do modules have their own state?

A common misconception is that each child module has an independent state. In a Terraform run, resources belonging to the root module and child modules are managed within the state of that root module. Child modules help divide configurations into parts with clear boundaries, but splitting directories and calling them with `module` blocks does not create separate state files.

For example, the VPC resource in the child module above has a state address similar to:

```text
module.network.aws_vpc.this
```

This address indicates that the resource belongs to the module call labeled `network`, with resource type `aws_vpc` and local name `this`. The root module can consume outputs from child modules, while Terraform manages all resources in the module tree using the root module's state.

If you need to separate deployment lifecycles or state management permissions, design separate root modules with appropriate backends or workspaces. Do not treat a child module as a security, permission, or independent deployment boundary.

## 9. Comparing root module and child module

| Aspect | Root module | Child module |
|---|---|---|
| Role | Starting point of a Terraform run | Unit called by another module |
| Location | Directory where the operator runs Terraform commands | Directory referenced in the `source` attribute |
| Usage | Run `init`, `plan`, `apply` here | Loaded and evaluated as part of the root module |
| Provider | Typically configures providers for the deployment | Declares provider requirements and receives provider configurations from the caller |
| Input | Receives variables from variable files, environment variables, or CLI flags | Receives input variables from the `module` block |
| Output | Exposes results for operators or external systems | Exposes outputs for the calling module to use |
| State | Tied to the state of the Terraform run | Resources are recorded in the state of the calling root module |
| Organizational purpose | Connects the parts of a deployment environment | Encapsulates, reuses, and separates configuration responsibilities |

## 10. Principles for organizing modules in a project

When designing a Terraform structure, you can apply the following principles:

- **Set boundaries by responsibility:** each child module should address a meaningful group of infrastructure capabilities, such as networking, storage, or compute.
- **Design clear inputs and outputs:** require only the values the module genuinely needs and export only the data callers need to use.
- **Keep environment configuration in the root module:** the root module typically centralizes providers, environment-specific values, and how modules are composed.
- **Minimize implicit dependencies:** pass data via inputs/outputs to express relationships between modules.
- **Reuse deliberately:** create shared modules when there is a real need; avoid over-fragmenting so readers do not have to trace through many layers just to understand a simple change.
- **Manage module sources:** for modules from the Registry or Git, choose explicit versions or refs and review changes before upgrading.
- **Validate before applying:** after modifying modules, run `terraform init` when module sources or requirements change, validate the configuration, and carefully read `terraform plan`.

A well-designed module has a stable interface, an easily explainable responsibility, and minimal coupling to internal details of its caller. When implementation changes are needed, maintainers can modify the module internals with minimal impact on calling configurations as long as the input/output interface remains compatible.

## 11. Common misconceptions

- **"Every subdirectory is automatically a child module."** Incorrect. Terraform treats each directory as a separate module; a subdirectory only participates in the module tree when called via a `module` block.
- **"The root module is always the root directory of the Git repository."** Incorrect. The root module is the directory used as the entry point to run Terraform. One code repository can contain multiple root modules in different directories.
- **"Filenames determine modules."** Incorrect. `.tf` files in the same directory belong to the same module; naming files `main.tf` or `network.tf` only helps organize content.
- **"Child modules have their own independent state."** Incorrect. Modules in the same run share the root module's state.
- **"Child modules must configure their own providers and credentials."** Incorrect. The common design is for the root module to configure providers and pass the necessary configurations down to child modules.
- **"Splitting configurations into more modules is always better."** Not necessarily. Modules are helpful when responsibility boundaries and reusability are clear; too many small modules increase complexity when reading and making changes.

## 12. Key takeaways

The root module is the starting point of a Terraform run, where providers are typically configured, environment-specific data is received, and infrastructure components are wired together. A child module is a configuration called via a `module` block, receiving input variables and providing outputs to encapsulate a portion of infrastructure functionality.

Both module types work together through `source`, input variables, outputs, and provider configurations passed from the caller. Terraform builds a dependency graph from references between them and manages resources in the root module's state. Understanding this boundary helps you organize Terraform projects so they are easier to read, reuse, and deploy with control.
