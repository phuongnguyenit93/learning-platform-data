# Passing outputs from one module as inputs to another module

## Objectives

In a Terraform configuration with multiple modules, one module often creates resources or computes values that another module needs to use. For example, a network module creates a VPC and subnets; an application module needs the VPC ID and subnet list to deploy servers. Terraform allows a calling module to read the output of one called module and pass that value into an input variable of the next module.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. This lesson focuses on the output/input interface between modules, how Terraform infers dependencies from references, and how to verify data passed across module boundaries.

After completing this lesson, you can:

- Explain the role of outputs in a child module and input variables in a calling module.
- Pass outputs using the `module.<module_name>.<output_name>` reference.
- Organize modules by data flow, such as a network module providing information to an application module.
- Understand how output references create dependencies in the Terraform graph.
- Choose individual outputs or object outputs suitable for a module's interface.
- Pass sensitive values across modules and protect state, plans, and outputs.
- Verify results using `terraform plan`, `apply`, and `terraform output`.

## How do outputs and inputs connect modules?

A Terraform module is a collection of `.tf` files in the same directory. The module running in the current working directory is called the root module. When the root module declares a `module` block, it calls a child module from the specified source.

The two sides of a module interface serve different roles:

| Component | Where declared | Role |
|---|---|---|
| Input variable | Receiving module | Defines values the module expects to be passed in and their expected types |
| Output value | Providing module | Exposes values that the calling module can consume |
| Module call | Calling module | Selects the source and assigns values to child module inputs |
| Module reference | Expression in calling module | Reads an output from another module call |

Suppose the `network` module creates a VPC and subnets, and the `application` module needs those IDs. The data flow looks like this:

~~~mermaid
flowchart LR
    N[Module network] -->|output vpc_id| A[Input vpc_id]
    N2[Module network] -->|output private_subnet_ids| A2[Input private_subnet_ids]
    A --> APP[Module application]
    A2 --> APP
    APP --> O[Root output instance_ids]
~~~

In the root configuration, referencing a module output has the form:

~~~text
module.<module_call_name>.<output_name>
~~~

For example, `module.network.vpc_id` reads the output named `vpc_id` from the module call named `network`. The module call name is the label following the `module` keyword in the root configuration; it does not have to match the directory name containing the module.

## Example directory structure

The hands-on example uses the AWS provider with two child modules. The root module calls `network` first in terms of data flow, then passes the VPC ID and subnet IDs to `application`:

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

Each module directory has its own interface. `modules/network` exposes the network information needed by other modules; `modules/application` declares corresponding inputs and uses them to create application resources. Files in the same directory form a single module, so splitting content into `main.tf`, `variables.tf`, and `outputs.tf` is purely an organizational convention for readability.

## Declaring the network module and its outputs

In `modules/network/variables.tf`, declare the input values:

~~~hcl
variable "vpc_cidr" {
  description = "CIDR range of the VPC."
  type        = string
}

variable "private_subnet_cidrs" {
  description = "List of CIDRs for private subnets."
  type        = list(string)
}
~~~

In `modules/network/main.tf`, create the VPC and subnets:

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
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "application-vpc"
  }
}

resource "aws_subnet" "private" {
  count             = length(var.private_subnet_cidrs)
  vpc_id            = aws_vpc.this.id
  cidr_block        = var.private_subnet_cidrs[count.index]
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "private-${count.index + 1}"
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}
~~~

For this example to work in a real AWS account, the root module needs an AWS provider configuration, permissions to create VPCs/subnets, and sufficient availability zones. CIDR selection, subnet count, and deployment zones must fit the environment's network architecture.

In `modules/network/outputs.tf`, expose the values needed by other modules:

~~~hcl
output "vpc_id" {
  description = "ID of the VPC created by the network module."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "IDs of the private subnets."
  value       = aws_subnet.private[*].id
}
~~~

The `vpc_id` output returns the ID of a single VPC. The `private_subnet_ids` output uses a splat expression to collect IDs from all subnet instances created with `count`. This illustrates combining resource collections with module outputs.

Outputs can expose values directly from resources, local values, data sources, or Terraform expressions. Only expose data that calling modules genuinely need. A small, clear interface makes modules easier to reuse and reduces coupling to internal structure.

## Declaring inputs in the application module

The application module needs to receive a VPC ID and a list of subnet IDs. In `modules/application/variables.tf`:

~~~hcl
variable "vpc_id" {
  description = "VPC ID where the application is deployed."
  type        = string
}

variable "private_subnet_ids" {
  description = "Private subnets used to deploy instances."
  type        = list(string)
}

variable "ami_id" {
  description = "AMI ID used for EC2 instances."
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type."
  type        = string
  default     = "t3.micro"
}
~~~

Input variables define the data contract the module requires. `vpc_id` is a string; `private_subnet_ids` is a list of strings; `ami_id` and `instance_type` are also strings. When a module receives data of the wrong type or is missing required inputs, Terraform reports an error during validation or planning.

In `modules/application/main.tf`, use the inputs to create a security group and EC2 instances:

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
}

resource "aws_instance" "app" {
  count                  = length(var.private_subnet_ids)
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_ids[count.index]
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name = "application-${count.index + 1}"
  }
}
~~~

This configuration illustrates module wiring, not a complete production security group design. Add appropriate ingress rules, restrict egress, verify the AMI for your region, and apply organizational security policies before deploying to production.

In `modules/application/outputs.tf`, expose the instance IDs and security group ID:

~~~hcl
output "instance_ids" {
  description = "IDs of the application EC2 instances."
  value       = aws_instance.app[*].id
}

output "security_group_id" {
  description = "Security group ID of the application."
  value       = aws_security_group.app.id
}
~~~

## Connecting both modules in the root module

The root module is where child modules are composed into a complete configuration. In the root module's `variables.tf`, declare environment inputs:

~~~hcl
variable "aws_region" {
  description = "Deployment AWS region."
  type        = string
  default     = "ap-southeast-1"
}

variable "vpc_cidr" {
  description = "CIDR of the VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "private_subnet_cidrs" {
  description = "CIDRs of the private subnets."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "ami_id" {
  description = "AMI ID matching the selected AWS region."
  type        = string
}
~~~

In the root module's `main.tf`, declare the provider and both module calls:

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

module "network" {
  source = "./modules/network"

  vpc_cidr             = var.vpc_cidr
  private_subnet_cidrs = var.private_subnet_cidrs
}

module "application" {
  source = "./modules/application"

  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  ami_id             = var.ami_id
  instance_type      = "t3.micro"
}
~~~

The two lines `module.network.vpc_id` and `module.network.private_subnet_ids` perform the key wiring. Terraform takes outputs from the `network` module call and passes them into the corresponding inputs of the `application` module call. There is no need to copy IDs manually or query state to transfer data between modules.

The root module and child modules share the same default provider when provider configuration is inherited. For multi-region or multi-account setups, you may need to declare provider aliases in the root and pass provider configurations explicitly via the `providers` attribute in the module call. Passing outputs/inputs does not replace provider configuration; the provider still handles connecting to the target API.

## Terraform automatically creates dependencies from module references

When an input of the `application` module references `module.network.vpc_id`, Terraform knows that the `application` module requires results from the `network` module. This reference creates an implicit dependency in the dependency graph.

~~~mermaid
flowchart TD
    V[Root inputs: CIDR, AMI, region] --> N[Module network]
    N -->|vpc_id, private_subnet_ids| A[Module application]
    A --> O[Root outputs]
~~~

Terraform plans and executes the required operations according to these dependency relationships. Some values such as VPC IDs or subnet IDs are only known after resources are created, so in the plan, values passed to the application module may appear as `(known after apply)`. This is normal: Terraform still knows the application module depends on the network module's results, even though concrete values are not yet resolved at plan time.

Do not add `depends_on` just to duplicate a dependency already expressed through output references. Only use module-level `depends_on` when there is a genuine dependency that cannot be expressed as a data reference—for example, when a downstream module needs an operation in an upstream module to finish even though it does not consume an output directly. Overly broad explicit dependencies can reduce plan parallelism and cause more values to become unknown than necessary.

## Exposing outputs from the root module

Child module outputs do not automatically become root module outputs. If root module users need to inspect or consume a value, declare a corresponding output in the root's `outputs.tf`:

~~~hcl
output "vpc_id" {
  description = "VPC ID of the deployment environment."
  value       = module.network.vpc_id
}

output "application_instance_ids" {
  description = "List of IDs of the application instances."
  value       = module.application.instance_ids
}

output "application_security_group_id" {
  description = "Security group ID of the application."
  value       = module.application.security_group_id
}
~~~

After applying, root outputs can be read with:

~~~shell
terraform output
terraform output vpc_id
terraform output -json
~~~

`terraform output` reads root module outputs from state. It does not directly list every child module's outputs. If a child module output is needed outside the root, re-export it through a root module output as shown above.

For outputs containing structured data, you can expose an object instead of several separate outputs:

~~~hcl
output "network_info" {
  description = "Network information needed by calling modules or systems."
  value = {
    vpc_id             = module.network.vpc_id
    private_subnet_ids = module.network.private_subnet_ids
  }
}
~~~

The root module exposes this object under the name `network_info`; root module users can read it with `terraform output network_info`, and a parent module can reference `module.<root_call_name>.network_info` if this root module is called as a child module. Inside the current root, the application module still reads individual outputs such as `module.network.vpc_id` and `module.network.private_subnet_ids`. Choose an output object when values are closely related and should be managed as a single contract; choose individual outputs when callers typically only need a few independent values.

## Keeping module interfaces stable

Outputs and inputs form the public interface between modules. Renaming an output, removing an attribute, or changing a data type can break calling modules. Treat the interface like an API:

- Name outputs meaningfully, such as `vpc_id`, `private_subnet_ids`, `instance_ids`.
- Write `description` fields so callers understand the value and its scope.
- Declare type constraints on inputs to specify expected data types.
- Expose only necessary data, avoiding caller dependencies on internal resources.
- When changing outputs or inputs, update all calling modules and inspect the plan before applying.
- Use version constraints for registry or Git-sourced modules; for local sources, review changes in the same repository.

Do not pass an entire internal resource object just so another module can read one small field when a dedicated output meets the need. The more tightly an interface is coupled to implementation details, the more likely module refactors will cause cascading impacts.

## Passing sensitive values across modules

If a module outputs sensitive data, mark the output as `sensitive = true`:

~~~hcl
output "database_password" {
  description = "Database password created by the database module."
  value       = random_password.database.result
  sensitive   = true
}
~~~

The receiving module must declare the corresponding input variable as sensitive:

~~~hcl
variable "database_password" {
  description = "Password used to configure the application to connect to the database."
  type        = string
  sensitive   = true
}
~~~

When the root module passes `module.database.database_password` into the application module's input, sensitivity is preserved during evaluation. Terraform requires the receiving variable to be declared appropriately to prevent accidentally passing sensitive values into an unmarked interface.

`sensitive = true` primarily controls how Terraform displays values in outputs and supported CLI messages. It does not encrypt or remove secrets from state and plan files. Protect backends, state, plan artifacts, CI/CD logs, and operator access permissions. When possible, use workload identity or a secrets manager so workloads fetch secrets at runtime instead of passing secrets through multiple module layers.

## Verifying module wiring before applying

After creating the directories and configuration files, run verification steps from the root module:

~~~shell
terraform init
terraform fmt -recursive
terraform validate
terraform plan
~~~

`terraform init` downloads providers and prepares local module sources. `terraform fmt -recursive` formats Terraform files in the current directory and subdirectories. `terraform validate` checks configuration structure. `terraform plan` helps confirm the passed values and planned actions.

When reviewing the plan, check:

- Do module calls point to the right `source`?
- Do input variables receive the expected outputs from providing modules?
- Do `(known after apply)` values appear in expected places due to dependencies?
- Do subnet and instance counts match expected inputs?
- Are any resources unexpectedly replaced or destroyed?
- Do provider, region, workspace, and backend point to the right environment?

Once the plan is reviewed and approved for deployment, run `terraform apply`. After apply succeeds, use `terraform output` to verify root outputs. In production environments, applying changes must follow organizational approval workflows, access controls, and rollback plans.

## Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `Unsupported attribute` when referencing a module output | Output name misspelled or module does not declare that output | Check the called module's `outputs.tf` and spelling in `module.<name>.<output>` |
| `Reference to undeclared module` | Wrong module call name or module not declared in root | Match the `module` block label and the reference in the expression |
| Missing input variable in child module | Root module did not assign a required input | Declare the input in the child module and pass a value in the module call |
| Type mismatch when passing output | Output type incompatible with input type constraint | Check the input `type`, output shape, and perform intentional type conversion if appropriate |
| Value shows `(known after apply)` | Output depends on an uncreated resource or value unknown at plan time | Check dependencies; this is often normal state, not an error |
| Downstream module does not wait for upstream module | Missing data reference for implicit dependency and no explicit dependency | Express dependency via input/output; use `depends_on` only when it cannot be expressed as data |
| `terraform output` does not show child module output | Output not re-exported at root module | Declare a root output with `value = module.child.output_name` |
| Sensitive value rejected when passed to module | Receiving module's input variable is not marked sensitive | Declare `sensitive = true` on the appropriate input and review how data is handled |

When troubleshooting, trace the flow from where the data is created, to the providing module's output, the root module call, and the receiving module's input variable. Checking names and types at each module boundary isolates issues faster than reading the entire resource graph.

## Self-check exercises

1. What syntax reads an output from a module call named `network`?
2. Why should an application module receive `vpc_id` and `private_subnet_ids` via input variables instead of looking them up itself or hardcoding IDs?
3. What relationship in the dependency graph is created when another module call references `module.network.vpc_id`?
4. Why don't child module outputs automatically appear when running `terraform output` in the root?
5. When should multiple related values be grouped into a single output object?
6. Where does `sensitive = true` protect values, and where does it not?

You have completed this lesson when you can create an output in a providing module, declare the matching input in a receiving module, wire them in the root module, and explain the dependency created by the reference. You should also know how to re-export outputs at the root, check data shapes, and handle sensitive values.

In Terraform configurations, modules are commonly composed along a data flow: networking provides network details, security provides policies or IDs, databases provide endpoints, and applications receive the values needed to deploy workloads. Designing clear output/input interfaces allows you to reuse individual modules, review the dependency graph, and control changes with `plan` before `apply`.
