# Passing Data and Wiring Modules Through Inputs and Outputs

## Objectives

A Terraform configuration is often split into multiple modules to separate responsibilities and enable reuse. A network module may create a VPC and subnets; an application module needs the VPC and subnet IDs to launch servers; a database module needs subnets and security groups to deploy a database. Modules must exchange structured, clearly named data that is type-checked before Terraform executes changes.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. In the `Module Development` chapter, this lesson focuses on input/output contracts and how modules are wired through the root module to form a clear data flow.

After completing this lesson, you will be able to:

- Distinguish input variables and output values within a module.
- Pass outputs of one child module into inputs of another child module through the calling module.
- Design inputs with appropriate type constraints, descriptions, and validations.
- Pass data types such as strings, lists, maps, and objects between modules.
- Use outputs to expose necessary values from resources or child modules.
- Understand how referencing outputs creates dependencies in the Terraform graph.
- Re-export child module outputs in the root module.
- Pass sensitive data in a controlled manner and understand the limitations of `sensitive`.
- Design stable module interfaces so internal changes minimally affect calling modules.

## Inputs and Outputs Form the Module Contract

Each module can receive data from its caller through input variables and expose data to its caller through output values.

| Component | Declared with | Role | Example |
|---|---|---|---|
| Input | `variable` | Receives a value from a parent module or caller | `variable "vpc_id" { type = string }` |
| Output | `output` | Exposes a value out of the current module | `output "vpc_id" { value = aws_vpc.this.id }` |
| Module call | `module` | Selects source and passes values to a child module | `vpc_id = module.network.vpc_id` |
| Module reference | `module.<name>.<output>` | Reads an output from a module call | `module.network.private_subnet_ids` |

Inputs and outputs form the module's public interface. Callers need to know input names, data types, meanings, and usage conditions. Callers do not need to know how the module creates its internal resources.

A child module cannot directly reference a sibling module in the root module. The root module acts as the coordinator: it reads outputs from the providing module and assigns those values to the inputs of the consuming module.

## Data Flow Through the Root Module

Suppose a configuration has three parts: a `network` module creating networking, an `application` module creating application servers, and a root module wiring the two together.

~~~mermaid
flowchart LR
    V[Root input variables] --> N[Module network]
    N -->|vpc_id, subnet_ids| R[Root module wiring]
    R -->|vpc_id, subnet_ids| A[Module application]
    A -->|instance_ids| R
    R --> O[Root outputs]
~~~

The flow proceeds in these steps:

1. The root module receives input values such as CIDR, region, and AMI ID.
2. The root module passes the CIDR into the `network` module's input.
3. The `network` module creates the VPC/subnets and exposes their IDs via outputs.
4. The root module references `network` outputs and passes them into `application` inputs.
5. The `application` module uses those inputs to create application resources.
6. The root module can re-export outputs from `application` to external consumers.

Referencing an output creates a data dependency. Terraform understands that the consuming module needs results from the providing module and orders operations according to the dependency graph.

## Example Directory Structure

Example using the AWS provider and two child modules:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    ├── network/
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── application/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

`.tf` files in the same directory form one module. Splitting `main.tf`, `variables.tf`, and `outputs.tf` is an organizational convention; Terraform does not require those specific file names.

## Step 1: Declare Inputs for the Providing Module

The `network` module is responsible for creating the VPC and private subnets. First, declare the inputs the module requires in `modules/network/variables.tf`:

~~~hcl
variable "vpc_cidr" {
  description = "CIDR block of the VPC."
  type        = string
}

variable "private_subnet_cidrs" {
  description = "List of CIDRs for private subnets."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_cidrs) > 0
    error_message = "At least one private subnet CIDR must be declared."
  }
}

variable "common_tags" {
  description = "Common tags applied to network resources."
  type        = map(string)
  default     = {}
}
~~~

`type` describes the data type the module expects. `description` helps callers understand the input's purpose. `default` makes an input optional; without a default, callers must supply a value. `validation` checks conditions on input values and reports errors early when data is invalid.

Commonly used data types when designing module interfaces:

| Type | Used for | Example |
|---|---|---|
| `string` | IDs, names, CIDRs, regions | `"10.20.0.0/16"` |
| `number` | Counts, capacities, timeouts | `3` |
| `bool` | Enabling/disabling a feature | `true` |
| `list(string)` | Ordered lists | `["10.20.1.0/24", "10.20.2.0/24"]` |
| `set(string)` | Unique values without ordering | `toset(["api", "worker"])` |
| `map(string)` | Key/value pairs of the same type | `{ Environment = "prod" }` |
| `object({...})` | Records with typed attributes | `{ name = "api", size = 2 }` |

Explicit type declarations let Terraform validate data at module boundaries and clarify the contract for users.

## Step 2: Create Resources and Expose Outputs from the network Module

In `modules/network/main.tf`, use the inputs to create the VPC and subnets:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.common_tags, {
    Name = "application-vpc"
  })
}

resource "aws_subnet" "private" {
  count      = length(var.private_subnet_cidrs)
  vpc_id     = aws_vpc.this.id
  cidr_block = var.private_subnet_cidrs[count.index]

  tags = merge(var.common_tags, {
    Name = "private-${count.index + 1}"
  })
}
~~~

In `modules/network/outputs.tf`, expose the IDs needed by other modules:

~~~hcl
output "vpc_id" {
  description = "ID of the VPC created by the network module."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "List of private subnet IDs."
  value       = aws_subnet.private[*].id
}
~~~

The `vpc_id` output is a string. The `private_subnet_ids` output is a tuple of IDs derived from the resource collection. When passed to an input typed `list(string)`, Terraform can convert a compatible tuple to a list. If you want the output interface to explicitly return a list type, you can use `tolist(aws_subnet.private[*].id)`.

Outputs do not have to be IDs. They can be resource attributes, local values, data sources, or composite objects. Expose only values that calling modules need; avoid leaking every internal detail onto the public interface.

## Step 3: Declare Inputs for the Consuming Module

The `application` module needs the VPC ID and subnet ID list provided by the `network` module. In `modules/application/variables.tf`:

~~~hcl
variable "vpc_id" {
  description = "VPC where the application is deployed."
  type        = string
}

variable "private_subnet_ids" {
  description = "List of private subnets for the application."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_ids) > 0
    error_message = "The application module requires at least one private subnet."
  }
}

variable "ami_id" {
  description = "AMI ID used to launch EC2 instances."
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type."
  type        = string
  default     = "t3.micro"
}

variable "common_tags" {
  description = "Common tags applied to application resources."
  type        = map(string)
  default     = {}
}
~~~

A consuming module's inputs should describe the exact data it needs. Do not require callers to pass a large object if the module only needs a couple of attributes; conversely, if several values always travel together and form a logical contract, you can group them into an object.

## Step 4: Use Inputs to Create Resources in the application Module

In `modules/application/main.tf`:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_security_group" "app" {
  name        = "application-sg"
  description = "Security group for application instances"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.common_tags, {
    Name = "application-sg"
  })
}

resource "aws_instance" "app" {
  count                  = length(var.private_subnet_ids)
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_ids[count.index]
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = merge(var.common_tags, {
    Name = "application-${count.index + 1}"
  })
}
~~~

The application resources use `var.vpc_id` to place the security group in the right VPC and `var.private_subnet_ids` to choose a subnet for each instance. The module does not need to know which resource block created the VPC; it only relies on the declared input contract.

The security group in this example only illustrates module data flow. Production configurations need appropriate ingress rules, restricted egress as required, region-verified AMIs, and compliance with organizational security policies.

In `modules/application/outputs.tf`, expose values that calling modules may need:

~~~hcl
output "instance_ids" {
  description = "List of IDs of the application EC2 instances."
  value       = aws_instance.app[*].id
}

output "security_group_id" {
  description = "Security group ID of the application."
  value       = aws_security_group.app.id
}
~~~

## Step 5: Wire Modules Together in the Root Module

The root module accepts environment configuration and calls the child modules. In root `variables.tf`:

~~~hcl
variable "aws_region" {
  description = "Deployment AWS region."
  type        = string
  default     = "ap-southeast-1"
}

variable "vpc_cidr" {
  description = "CIDR block of the VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "private_subnet_cidrs" {
  description = "CIDRs of private subnets."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "ami_id" {
  description = "AMI ID matching the selected region."
  type        = string
}

variable "environment" {
  description = "Deployment environment name."
  type        = string
  default     = "dev"
}
~~~

In root `main.tf`, configure the provider and wire the two modules:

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

provider "aws" {
  region = var.aws_region
}

locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

module "network" {
  source = "./modules/network"

  vpc_cidr             = var.vpc_cidr
  private_subnet_cidrs = var.private_subnet_cidrs
  common_tags          = local.common_tags
}

module "application" {
  source = "./modules/application"

  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  ami_id             = var.ami_id
  instance_type      = "t3.micro"
  common_tags        = local.common_tags
}
~~~

The two key wiring lines are:

~~~hcl
vpc_id             = module.network.vpc_id
private_subnet_ids = module.network.private_subnet_ids
~~~

`module.network` is the module call name at the root; `vpc_id` and `private_subnet_ids` are output names inside the `network` module. These values are assigned to identically named inputs of the `application` module. Input names in the receiving module do not have to match source output names, though consistent naming makes configurations easier to read.

The default provider configuration is usually inherited from the root module by child modules. If multiple accounts or regions are involved, the root can explicitly pass provider aliases via the `providers` attribute in the module call. Provider configurations handle connectivity to the target platform; do not pass access keys or secrets as regular module inputs.

## Passing Objects to Group Related Data

When several values always belong together, you can design a single input object instead of creating many separate variables. For example, a database module receiving network and instance settings:

~~~hcl
variable "database_config" {
  description = "Database deployment configuration."
  type = object({
    subnet_ids      = list(string)
    security_group  = string
    instance_class  = string
    storage_gb      = number
    encrypted       = bool
  })

  validation {
    condition = (
      length(var.database_config.subnet_ids) > 0 &&
      var.database_config.storage_gb >= 20
    )
    error_message = "Database requires at least one subnet and minimum 20 GB of storage."
  }
}
~~~

The calling module can pass an object:

~~~hcl
module "database" {
  source = "./modules/database"

  database_config = {
    subnet_ids     = module.network.private_subnet_ids
    security_group = module.security.database_security_group_id
    instance_class = "db.t3.medium"
    storage_gb     = 50
    encrypted      = true
  }
}
~~~

Inside the child module, access fields via `var.database_config.subnet_ids`, `var.database_config.instance_class`, or the corresponding field name. Objects group values into a structured contract. However, an overly large object or one bundling unrelated values makes a module harder to reuse. Choose boundaries around a single logical configuration.

If certain attributes may be omitted, use `optional(...)` in the object type constraint with appropriate defaults. Clarify the distinction between an omitted attribute, `null`, and a default value to avoid unpredictable behavior.

## Outputs Can Be Objects or Maps

A module can also expose multiple related values through a single object output:

~~~hcl
output "network_info" {
  description = "Network details needed by consuming modules."
  value = {
    vpc_id             = aws_vpc.this.id
    private_subnet_ids = aws_subnet.private[*].id
    cidr_block         = aws_vpc.this.cidr_block
  }
}
~~~

The calling module can pass the entire object to an input with a compatible object type constraint, or select a specific field such as `module.network.network_info.vpc_id`. Individual outputs work well when values have independent lifecycles and meanings; object outputs fit when multiple fields form one unified data contract.

Do not declare `type` inside an `output` block as you do with input variables. Terraform infers the output type from the `value` expression; authors should keep expression structures consistent and clearly document contents with `description`.

## Re-exporting Child Module Outputs in the Root Module

A child module's outputs are only accessible inside the module that directly calls it. They do not appear automatically when a user runs `terraform output` in the root module. To expose data outside the root module, declare outputs at the root:

~~~hcl
output "network_vpc_id" {
  description = "VPC ID of the current environment."
  value       = module.network.vpc_id
}

output "application_instance_ids" {
  description = "List of application instance IDs."
  value       = module.application.instance_ids
}

output "application_security_group_id" {
  description = "Application security group ID."
  value       = module.application.security_group_id
}
~~~

After a successful apply, you can inspect root module outputs:

~~~shell
terraform output
terraform output network_vpc_id
terraform output -json
~~~

`terraform output` reads root module outputs from state. With nested child modules, each parent module must re-expose values that callers above it need to consume. This re-exporting keeps interfaces explicit at each module boundary.

## How Output References Create Dependencies

When the root module assigns `module.network.vpc_id` to the `vpc_id` input of the `application` module, Terraform creates a dependency from `application` to `network`. Terraform knows the application module needs values from the network module before completing operations that depend on them.

~~~mermaid
flowchart TD
    I[Root input: CIDR and AMI] --> N[Module network]
    N -->|VPC ID and subnet IDs| A[Module application]
    A --> O[Root outputs]
~~~

During `plan`, values such as VPC ID or subnet IDs may show as `(known after apply)` because they are only returned by the provider after resources are created. This is normal. Terraform still knows the dependency relationship even when exact values are not yet known at plan time.

Do not add `depends_on` merely to duplicate a dependency already expressed via output/input references. Consider `depends_on` only when a real dependency exists that cannot be represented through data flow—for instance, when one module must wait for another module's operations to finish even without consuming a direct output. Overly broad explicit dependencies reduce parallelism and keep more values unknown longer.

## Passing Sensitive Data Between Modules

If an output contains a secret, mark the output as sensitive:

~~~hcl
output "database_password" {
  description = "Database password generated by the database module."
  value       = random_password.database.result
  sensitive   = true
}
~~~

The input in the receiving module should also declare `sensitive`:

~~~hcl
variable "database_password" {
  description = "Password used to configure the database connection."
  type        = string
  sensitive   = true
}
~~~

The root module can pass `module.database.database_password` into the application module's input. Terraform propagates sensitivity metadata to reduce accidental CLI display. However, `sensitive = true` does not encrypt state and does not prevent secrets from being stored in state or saved plans. Protecting backends, plan artifacts, and logs remains mandatory.

Whenever possible, prefer workload identity or a secret manager so workloads retrieve credentials at runtime instead of passing secrets across multiple modules. Only expose sensitive outputs when the calling module genuinely requires the value.

## Designing Stable Module Contracts

Inputs and outputs are a module's API. Renaming an input, removing an output, or changing a data type can break calling modules. Key design principles:

- Name inputs/outputs after domain concepts, e.g. `private_subnet_ids`, `vpc_id`, `instance_ids`.
- Declare `type` on inputs so callers know the exact expected type.
- Write clear `description` text explaining purpose and value scope.
- Use `validation` for critical input conditions such as minimum counts or formats.
- Use `default` only when a sensible default exists; do not use a default to mask a required input.
- Export only needed values, avoiding reliance on internal resource details.
- Keep map and `for_each` keys stable when outputs serve as resource identities in another module.
- When changing a contract, update all calling modules and review plans across affected environments.
- Version Registry or Git source modules so consumers know when interfaces change.

A consuming module should not re-query a resource that a providing module already created and can expose via an output. Passing outputs to inputs keeps dependencies explicit and avoids name-based or filter queries that could match the wrong object.

## Verifying Module Wiring Before Applying

After writing the configuration, run verification commands from the root module:

~~~shell
terraform init
terraform fmt -recursive
terraform validate
terraform plan
~~~

When reviewing the plan, check:

- Are module call names and `source` values correct?
- Do referenced source outputs exist and are they referenced accurately?
- Do inputs in receiving modules have the right data types?
- Do lists/maps/objects have the expected element counts and keys?
- Do `(known after apply)` values appear in expected places?
- Does the dependency graph reflect the intended resource creation order?
- Are any resources replaced or destroyed unexpectedly?
- Do the provider, account, region, backend, and workspace match the target environment?

`terraform validate` checks configuration structure and types after initializing providers/modules. `terraform plan` shows proposed changes. Apply only after the plan has been reviewed and approved per organizational procedures.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Unsupported attribute` when reading module output | Output does not exist or is misspelled | Check the child module's `output` blocks and module call name |
| `Reference to undeclared module` | Misspelled module call name or undeclared module | Match against `module` block names in the root module |
| Missing input variable | Child module requires an input not passed by root | Add the value in the module call, or a default if truly sensible |
| Type mismatch | Output is incompatible with the input's type constraint | Check `type`, list/map/object structure, and convert intentionally |
| Downstream module lacks value during plan | Output depends on a resource known only after apply | Check dependencies; `(known after apply)` may be normal behavior |
| Child output missing from `terraform output` | Output was not re-exported at root module | Add a root output with `value = module.child.output_name` |
| Unexpected dependency graph | Data flow does not express dependency or reference is wrong | Wire outputs/inputs; use `depends_on` only for hidden dependencies |
| Secret exposed in logs | Input/output missing `sensitive` or logs print raw JSON | Mark sensitive, limit outputs, and protect state/plans/logs |
| Consuming module queries wrong resource | Queries resource by filter instead of receiving ID from owner | Expose a clear output and pass it to the consumer's input |

When diagnosing issues, trace the data from the creating resource, through the provider module's outputs, the parent's module call, and into the receiving module's inputs and resources. Checking names and types at each boundary pinpoints errors faster.

## Self-Check Exercises

1. What roles do input variables and output values play in a module?
2. Why does the root module sit in the middle to pass outputs from `network` to inputs of `application`?
3. How does referencing `module.network.vpc_id` create a dependency?
4. When should you use a single object output instead of multiple separate outputs?
5. Why do child module outputs not appear automatically in `terraform output` at the root?
6. Where does `sensitive = true` protect values, and where does it not?
7. When an output is not known before apply, how does Terraform display that state in the plan?

You have completed this lesson when you can design inputs and outputs for two modules, connect them through a root module, predict the dependency graph, and explain how data is type-checked and exposed across each boundary.

In Terraform modules, treat inputs and outputs as contracts between components. Providing modules expose the minimum necessary data; consuming modules declare explicit types and constraints; the root module wires the data flow. This organization makes modules reusable, keeps dependencies clear, and enables infrastructure changes to be reviewed with `terraform plan` before `apply`.
