# Deciding When to Extract a Child Module and When to Keep Direct Configuration

## Root Modules and Child Modules Serve Different Needs

A Terraform module is a collection of `.tf` files in the same directory. The directory where an operator runs `terraform plan` or `terraform apply` is the **root module**. When the root module calls another module using a `module` block, the called module is a **child module**.

Every Terraform configuration belongs to a module. Therefore, writing resources directly in the root module is neither a workaround nor bad practice; it is the natural way to describe the infrastructure of a root configuration. Extracting a child module is a decision to organize part of a configuration into a unit with its own input and output interface that can be reused or managed as a logical component.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, choosing the right module boundaries makes configurations easier to read, reuse, and change. However, every child module also introduces an interface that must be designed, tested, and maintained. You need to weigh cohesion, repetition, lifecycle, complexity, and reuse needs before extracting one.

## When Should You Keep Configuration Directly in the Root Module?

Keeping resources in the root module is usually appropriate when the infrastructure is small, the components are simple, and they serve only a single specific configuration. A direct root module lets readers see all resources and dependency relationships in the same scope without tracing across multiple module layers.

For example, a sandbox environment that only needs one VPC and one subnet:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_vpc" "main" {
  cidr_block = "10.210.0.0/16"

  tags = {
    Name = "sandbox-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.210.1.0/24"

  tags = {
    Name = "sandbox-application"
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

In this example, the two resources have a direct relationship and the configuration serves only one sandbox. Moving them into a child module would force readers to open another directory, declare variables, pass providers, and expose outputs without delivering meaningful benefits.

A direct root module is usually the right choice when:

- The infrastructure has few resources and the relationships between them are easy to understand.
- The resources serve only one specific application or environment.
- There is not yet a repeated configuration pattern that needs standardization.
- The components change together and do not have separate lifecycle or ownership boundaries.
- Creating a module API would require more variables and outputs than the configuration itself being encapsulated.

You do not need to aim for every root module to be extremely short. A root module with a few dozen resources can still be easy to maintain if the resources form a unified configuration, naming is clear, and files are organized logically.

## When Should You Extract a Child Module?

A child module is appropriate when a group of resources forms a meaningful infrastructure capability, has clear inputs and outputs, or needs to be reused in multiple places. A good module lets callers describe what they need while keeping implementation details inside the module.

Signs that usually favor extracting a module include:

### A Functionally Cohesive Group of Resources

For example, a network may consist of a VPC, subnets, route tables, routes, gateways, and associations. These resources work together toward a single goal and typically need to be configured, tested, and changed as a single component.

### A Configuration Pattern Used in Multiple Places

If multiple environments or applications need the same approach to creating a network, security baseline, logging, or IAM roles, a module helps standardize behavior and reduce HCL duplication. Callers only pass the required differences such as CIDR blocks, names, or subnet lists.

### A Stable Input and Output Interface

A module can accept values through input variables and expose results through outputs. For example, a network module accepts a CIDR block and subnet definitions and returns a VPC ID and subnet IDs. The calling module does not need to know how each resource is declared internally.

### Identifiable Responsibility or Lifecycle Boundaries

One team may own the foundational network while another team deploys workloads. Modules help clarify responsibility in the source code and during change reviews. However, a child module still belongs to the same root configuration and state; it does not on its own create a security boundary, access boundary, or independent apply lifecycle.

### A Need to Encapsulate Shared Rules and Defaults

A module can enforce conventions such as required tags, default encryption, logging, backup configuration, or network policies. This prevents callers from repeating every detail and reduces the risk of environments diverging in configuration.

## Deciding Based on Cohesion, Repetition, and Interface Cost

Do not extract a module merely because a `main.tf` file is long. Evaluate these factors together:

| Criterion | Keep in the root module | Consider a child module |
|---|---|---|
| Scale | Few resources, easy to read directly | Many resources forming a clear capability |
| Repetition | Configuration appears once and is unlikely to be reused | Same pattern is deployed across multiple environments or systems |
| Cohesion | Resources change independently or lack a shared interface | Resources depend on and change together to provide a function |
| Lifecycle | Deployed and destroyed together with the entire root configuration | A logical group of components can be defined, even though it shares state as a child module |
| Interface | Passing variables and outputs would make configuration more complex | Module can be described with a small, well-defined set of inputs/outputs |
| Ownership | One team manages the entire configuration | Clear benefit in separating development and review responsibilities |
| Testability | Direct checks in the root module are sufficient | Module needs independent testing across multiple input sets or environments |

A module does not have to be called from multiple places to be valuable. A single component with clear functional boundaries and a stable interface can still be worth extracting. Conversely, repeating a few lines of HCL does not automatically mean you need a module; if the repeated snippet is too small or the cases vary too widely, a module can become harder to understand than direct code.

## Example: Turning a Network Group into a Child Module

Suppose a root module is creating a VPC and multiple subnets. When that configuration is used across multiple environments, you can encapsulate the network into a child module.

### Directory Structure

```text
terraform/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

The `.tf` files in the same directory belong to the same module. `modules/network` is a separate module because it is in a different directory and is called from the root module.

### Declaring the Child Module Interface

In `modules/network/variables.tf`:

```hcl
variable "name" {
  description = "Logical name of the network."
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block of the VPC."
  type        = string
}

variable "private_subnets" {
  description = "Map of private subnets keyed by logical name."
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
  default = {}
}
```

In `modules/network/main.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = "${var.name}-${each.key}"
  }
}
```

In `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the created VPC."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Map of private subnet IDs keyed by logical name."
  value = {
    for name, subnet in aws_subnet.private : name => subnet.id
  }
}
```

The child module exposes a small interface: network name, CIDR, and subnet map as inputs; VPC ID and map of subnet IDs as outputs. Callers do not need to know that the `aws_vpc` resource has the local name `this` or that subnets are created with `for_each`.

### Calling the Child Module from the Root Module

In the root module's `main.tf`:

```hcl
provider "aws" {
  region = var.aws_region
}

module "production_network" {
  source = "./modules/network"

  name     = "production"
  vpc_cidr = "10.220.0.0/16"

  private_subnets = {
    app = {
      cidr_block        = "10.220.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    data = {
      cidr_block        = "10.220.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }
}

output "production_vpc_id" {
  value = module.production_network.vpc_id
}
```

The root module owns the provider configuration and passes the AWS configuration down to the child module through default inheritance. If you want an explicit mapping, you can add:

```hcl
module "production_network" {
  source = "./modules/network"

  providers = {
    aws = aws
  }

  name     = "production"
  vpc_cidr = "10.220.0.0/16"
}
```

The provider mapping example above only illustrates the `providers` block; in a complete configuration, keep the module input arguments as shown in the previous example. Credentials are supplied to the provider in the root module via profile, environment, role, or workload identity; never embed access keys in a child module.

## Does a Module Create Its Own State?

A child module does not create a separate backend or state. Resources inside a child module are still stored in the state of the root module that calls it. Resource addresses include the module path, for example:

```text
module.production_network.aws_vpc.this
module.production_network.aws_subnet.private["app"]
module.production_network.aws_subnet.private["data"]
```

This has several consequences:

- `terraform plan` in the root module still evaluates resources inside the child module alongside other resources in the root configuration.
- `terraform apply` in the root module deploys changes using the same dependency graph.
- State locking and the backend belong to the root configuration; they are not created separately by a child module.
- Removing a module call or removing a `for_each` key on a module can cause Terraform to propose destroying the resources inside that module.
- Address changes when moving resources from the root into a child module must be handled so Terraform does not misinterpret the move as destroying the old resource and creating a new one.

If you need separate state, access permissions, apply schedules, or independent lifecycles, that may be a sign you should use a separate root configuration rather than just a child module. State boundaries must be designed intentionally, and you need to define how outputs are passed between configurations.

## Extracting Modules Does Not Mean Splitting Every Resource

A module should represent a meaningful functional unit, not a wrapper around every single resource. For example, a `network` module can manage a VPC, subnets, routes, and gateways because those components work together to provide networking. Creating separate `vpc`, `subnet`, and `route` modules just so each module contains one resource usually increases the number of interfaces and links you have to maintain.

An overly small module can lead to:

- The root module having to pass many IDs and attributes between modules.
- Readers having to navigate many directories to understand a simple deployment flow.
- Changing one feature requiring simultaneous edits across multiple modules and updates to versions or source references.
- A bloated module API caused by forwarding variables that carry no independent meaning.

An overly large module also carries risks: an interface with too many options, unrelated capabilities, and callers struggling to understand the impact of a variable. Look for boundaries where resources have high cohesion and inputs/outputs can be described concisely.

## Signs of Over-Abstraction

You should not extract a module if the result is an indirection layer that does not help users understand or reuse the configuration. Some warning signs:

- The module contains only one simple resource with no reuse benefit or shared rule encapsulation.
- Most input variables simply pass through to another child module without adding meaning.
- The module has many boolean flags that completely alter resource structure instead of serving a clear purpose.
- Callers need to know too many internal details to pass the right inputs.
- Modules have circular dependencies or require passing outputs through unnecessary layers.
- A small change in one resource forces re-releasing multiple wrapper modules.

In some cases, a single-resource module still makes sense—for example, a resource with complex configuration, mandatory security standards, or repeated use across many systems. Base the decision on the value of the interface and encapsulated rules, not on resource count.

## Designing a Module Interface for Usability

When you decide to extract a child module, treat the module as a configuration API:

### Expose Only Necessary Inputs

Input variables should express what callers need rather than forcing callers to control every implementation detail. For example, `vpc_cidr` and `private_subnets` describe the network to create; callers do not need to pass names for every internal resource if those names are not part of the contract.

### Choose Clear Data Types

Use `map(object(...))` or `list(object(...))` when describing structured collections. Add `description`, `type`, `validation`, and `default` where appropriate. Do not set a default for a required value if missing values should be caught early.

### Expose Meaningful Outputs

Outputs should provide the IDs, endpoints, or structures that the calling module actually needs. Do not expose every resource attribute just because it is available; doing so couples callers to provider details and makes implementation changes harder.

### Keep Provider Responsibility in the Right Place

The root module usually configures providers and credentials. A child module declares provider source/version requirements in `required_providers`, uses passed or inherited providers, and avoids containing authentication credentials. If a child module needs provider aliases, declare `configuration_aliases` and map them from the calling module.

### Keep Sources and Versions Controllable

Local modules can use source paths such as `./modules/network`. Modules from a registry or Git should select an appropriate version or revision so upstream changes do not unexpectedly feed new code into pipelines. For modules shared across multiple projects, establish a review process for interface changes and backward compatibility.

## Moving Existing Resources into a Child Module

If resources have already been created and stored in the root module state, and you later move the HCL blocks into a child module, the resource addresses change. For example:

```text
aws_vpc.main
```

becomes:

```text
module.network.aws_vpc.this
```

If you do not instruct Terraform about the address change, the plan may propose destroying the old address and creating the new address. With Terraform versions that support `moved` blocks, you can declare the move:

```hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.this
}
```

Then run plan and verify that Terraform recognizes this as a state address move rather than creating a new VPC. For complex migrations or versions/structures unsuitable for `moved` blocks, you can use `terraform state mv` following a process with backups and review. Do not rely solely on moving files for state migration; verify old and new addresses in the plan.

## Checking a Module Before Reuse

Before introducing a child module across multiple environments, check:

1. Do input variables have clear types and descriptions?
2. Are outputs sufficient for calling modules to integrate without exposing unnecessary details?
3. Are provider requirements and provider aliases declared properly?
4. Do any default values create dangerous resources or configurations unsuitable for production?
5. Do resources follow required standards for naming, tags, encryption, logging, and security policies?
6. Are `for_each`, `count`, and instance keys stable?
7. Does the module have implicit dependencies or overly broad `depends_on`?
8. When inputs change or the module is removed from root, does the plan contain destroy/replace actions that need warnings?

During development, you can run `terraform fmt`, `terraform validate`, and plan with representative input sets. When reusing modules from a registry or Git, pin versions and review changes before upgrading. These checks make module interfaces more reliable when used by multiple root configurations.

## Decision-Making Process

When encountering a new group of resources, you can follow these steps:

1. **Describe the function:** What capability does this group of resources provide to the system?
2. **Check cohesion:** Do the resources change together, depend on one another, and operate as a single unit?
3. **Check reusability:** Does this pattern appear in multiple environments or projects, or are there standard rules to encapsulate?
4. **Identify users:** Who will call the module and what information do they need to pass to use it?
5. **Estimate the interface:** Can you create a small, meaningful set of inputs/outputs?
6. **Determine the lifecycle:** Does the component need its own state, permissions, or deployment schedule? If so, a child module may not be the right boundary.
7. **Compare costs:** Do the benefits of reuse, consistency, and easier review outweigh the costs of interface design, versioning, and navigation?
8. **Verify the plan:** If moving existing resources, confirm state addresses and create/destroy/replace actions before applying.

A practical rule is to start with direct configuration while the structure is still simple. When a group of resources forms a clear capability, has multiple consumers, or needs a stable interface, extract it into a child module. After extracting, evaluate the module from the caller's perspective: can they understand what the module does and what they need to provide without knowing internal details?

## Common Misconceptions

**Splitting files creates a module.** `.tf` files in the same directory still belong to the same module. To create a child module, you need a separate directory and a `module` block calling that directory.

**A child module has its own state.** A child module shares the root module's backend and state. To get independent state/lifecycle, you need to design a separate root configuration.

**Every repeated resource must be inside a module.** You can use `for_each` or `count` directly in the root module. Only extract a module when there is a benefit in functionality, interface, or reuse.

**A module must have multiple resources to be useful.** A single complex resource or one carrying shared rules can still be worth encapsulating. The value lies in a clearly described interface and responsibility.

**Creating a module separates access permissions.** A child module is not a security boundary. Provider configuration, credentials, backend, and state remain managed by the root configuration by design.

**Moving resources into a module does not affect state.** Resource addresses change when adding a module path or renaming internal resources. Use `moved` blocks or an appropriate state migration process and review the plan to prevent unintended replacements.

## Conclusion

Keep configurations directly in the root module when the infrastructure is small, serves a single scope, and its resources are easy to understand together. Extract a child module when a group of resources forms a cohesive capability, can be reused, needs standardized rules, or has a stable input/output interface. Weigh interface, versioning, and complexity costs as well; avoid wrapper modules that are too small or overly nested. Child modules still share the root module's state, backend, and plan/apply workflow. When moving existing resources into a module, handle address changes with `moved` blocks or controlled state migration, then review the plan before applying.
