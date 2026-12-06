# Applying Dependency Inversion by Receiving Data Instead of Looking Up Everything Internally

## Dependency inversion in Terraform module design

Dependency inversion is a design principle stating that a component should not hard-depend on the implementation details of another component. Rather than searching the environment, picking foundational resources itself, or guessing how external systems are organized, a module receives the values it needs through a clear input interface.

In Terraform, this means a child module should focus on creating and managing the infrastructure within its scope of responsibility. Environmental decisions—such as which VPC, subnet, AMI, or account to use, or what data to fetch from existing systems—should generally be made at the root module or composition layer. The root module queries the required data and passes the selected values to child modules via input variables.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, this organization clarifies the boundary between deciding *which data to use* and executing *how to create resources*. It makes modules easier to reuse, easier to test, and less coupled to how a specific environment names or structures its infrastructure. Child modules still use providers to manage resources; what to avoid is letting a module discover external dependencies that the caller should select and provide.

## Modules that look up everything create hidden coupling

A child module can declare data sources to find a default VPC, subnets by tag, the latest AMI, or an existing resource. While this can work, it ties module behavior to provider context, account, region, tagging conventions, and data currently present in the calling environment.

For example, an application module that selects the default VPC and searches for subnets internally:

```hcl
data "aws_vpc" "selected" {
  default = true
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.selected.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_subnets.private.ids[0]
}
```

This module does not accept a VPC or subnet from the caller. It decides on its own that the application must run in the default VPC and picks the first subnet returned. That creates several issues:

- Environments without a default VPC cannot use the module.
- If multiple private subnets exist, the module picks the first element without explicit caller control.
- The same module can select different infrastructure across two accounts or regions.
- Reviewers inspecting the module call cannot easily see which VPC and subnet are actually used.
- Testing the module requires preparing a cloud account and matching lookup data.
- Changing tags or external network organization can alter module behavior even when module inputs remain unchanged.

The core issue is that the module depends on external environmental details instead of a clearly defined input contract.

## Moving lookup responsibilities up to the root module

The root module is typically where an environment's components are assembled. It can receive IDs from input variables, read existing resources using data sources, call other child modules, or retrieve outputs from an already-deployed system. The root module then passes the required values to child modules.

For example, the root module takes responsibility for selecting the VPC, subnet, and AMI:

```hcl
variable "vpc_id" {
  description = "VPC ID selected for the application."
  type        = string
}

variable "subnet_id" {
  description = "Subnet ID selected for the application."
  type        = string
}

variable "ami_name_pattern" {
  description = "Allowed AMI name pattern for the application."
  type        = string
}

data "aws_vpc" "application" {
  id = var.vpc_id
}

data "aws_subnet" "application" {
  id = var.subnet_id
}

data "aws_ami" "application" {
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }
}

module "application" {
  source = "./modules/application"

  vpc_id     = data.aws_vpc.application.id
  subnet_id  = data.aws_subnet.application.id
  ami_id     = data.aws_ami.application.id
  app_name   = "orders"
  app_port   = 8080
}
```

The root module makes resource selection for the environment explicit. Data sources verify and read the specified objects; the module call shows which values are passed down to the application module. When moving to staging or production, the root module can supply different IDs or selection rules without modifying implementation logic inside the child module.

## Designing child modules around an input contract

A child module receives only the values it actually needs to create resources. Example `modules/application/variables.tf`:

```hcl
variable "vpc_id" {
  description = "VPC containing the application security group."
  type        = string
}

variable "subnet_id" {
  description = "Subnet where the application instance is deployed."
  type        = string
}

variable "ami_id" {
  description = "AMI selected and verified by the root module."
  type        = string
}

variable "app_name" {
  description = "Logical name of the application."
  type        = string
}

variable "app_port" {
  description = "Port on which the application receives traffic."
  type        = number

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be between 1 and 65535."
  }
}

variable "instance_type" {
  description = "EC2 instance type used for the application."
  type        = string
  default     = "t3.micro"
}
```

In `modules/application/main.tf`:

```hcl
resource "aws_security_group" "application" {
  name        = "${var.app_name}-application"
  description = "Security group for ${var.app_name}"
  vpc_id      = var.vpc_id

  ingress {
    description = "Application traffic"
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.application.id]

  tags = {
    Name = var.app_name
  }
}
```

In `modules/application/outputs.tf`:

```hcl
output "instance_id" {
  description = "Instance ID of the application."
  value       = aws_instance.application.id
}

output "private_ip" {
  description = "Private IP address of the application."
  value       = aws_instance.application.private_ip
}
```

The module does not need to know whether the VPC was found by tag, passed from a `.tfvars` file, or created by another network module. It only requires `vpc_id`, `subnet_id`, and `ami_id` according to the contract. This approach does not make the module completely independent of AWS; the module still uses AWS resources and the AWS provider. It separates the responsibility of choosing environment data from the responsibility of deploying the application.

## The root module as the composition layer

The root module can combine data sources, foundational resources, and child modules in a clear data flow. For example, instead of looking up an existing VPC, the root module can call a network module to create the network and pass its outputs to the application module:

```hcl
module "network" {
  source = "./modules/network"

  name     = "production"
  vpc_cidr = "10.230.0.0/16"

  private_subnets = {
    application = {
      cidr_block        = "10.230.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
  }
}

module "application" {
  source = "./modules/application"

  vpc_id    = module.network.vpc_id
  subnet_id = module.network.private_subnet_ids["application"]
  ami_id    = var.application_ami_id
  app_name  = "orders"
  app_port  = 8080
}
```

Here, the root module decides to combine `network` and `application`. The `application` child module receives outputs from `network` via input variables. Terraform infers dependencies from the `module.network.*` references; therefore, the network is created before application resources needing its IDs are processed.

This unidirectional data flow is easy to understand and avoids having the application module search for a VPC or the network module know details about the application.

## Dependency inversion clarifies the dependency graph

When a module receives IDs or attributes via inputs, the references at the module call explicitly show the data source and create dependency edges in the Terraform graph.

```mermaid
flowchart TD
  ROOT[Root module / composition layer]
  LOOKUP[Data sources or network module]
  INPUT[Application module input variables]
  RES[Application resources]
  OUT[Application outputs]
  ROOT --> LOOKUP
  LOOKUP --> INPUT
  INPUT --> RES
  RES --> OUT
  OUT --> ROOT
```

This graph shows the dependency direction: the root module resolves environment data, passes data into the module, and the module creates resources and publishes results. The child module does not need to search for components owned by the caller.

If a module performs internal data source lookups, dependency relationships can become hard to see at the module call. Reviewers must open the module code to see which VPC it picks, which tags it uses, or which resources it queries. An input contract surfaces those decisions at the call site, making plan and code reviews easier to follow.

There is no need to add `depends_on` just to duplicate existing data references. When a module input references another module's output or a resource attribute, Terraform automatically infers the dependency. Only use `depends_on` when there is a real dependency that cannot be expressed through input/output values.

## Provider configuration is also a dependency to manage explicitly

Provider configuration determines the account, region, endpoint, and identity used for operations. The root module is usually where providers are declared and credentials are supplied via profiles, environment variables, workload identity, or roles. Child modules declare provider requirements but should use the provider configuration passed or inherited from the root module.

Root module example:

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
  region = var.aws_region
}

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws
  }

  vpc_id    = data.aws_vpc.application.id
  subnet_id = data.aws_subnet.application.id
  ami_id    = data.aws_ami.application.id
  app_name  = "orders"
  app_port  = 8080
}
```

Child modules need to declare provider source and version requirements in `required_providers`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
```

Child modules should not contain access keys, secret keys, or select user profiles themselves. Authentication belongs to the execution environment and provider configuration in the root module. When multiple accounts or regions are needed, the root module can configure provider aliases and pass the appropriate alias via the `providers` argument.

Dependency inversion here does not mean the module avoids using providers. The module still depends on a provider to manage resources, but it should not decide the identity or environment on its own when the caller needs to choose it.

## When are data sources inside a module still reasonable?

Dependency inversion is not a rule banning all data sources in child modules. Some queries genuinely belong to a module's implementation rather than being caller decisions.

A data source inside a module may be reasonable when:

- It reads fixed platform metadata needed for implementation, rather than selecting caller-owned resources.
- The query is a clear part of the module's contract and callers understand that behavior.
- The module accepts the necessary selector parameters, such as an ID or logical name, instead of scanning the entire environment.
- Query results do not make the module implicitly depend on undocumented tag conventions or default resources.

For example, a module might need to read partition info or a regional attribute from the provider if that is an internal detail the caller does not need to supply. However, if the module needs to pick an existing subnet to place a workload, deciding which subnet should generally belong to the root module and be passed in.

A useful question to ask is: *If a caller wants to use a different VPC, can they just change an input without modifying the module?* If the answer is no because the module queries or selects the resource itself, the interface may not properly express the dependency.

## Designing a good input contract

A good input contract provides enough data for the module to do its job without forcing callers to know internal details. You can apply the following principles:

### Accept the exact data needed

If a resource needs a subnet ID, accept `subnet_id`; if it needs multiple subnets, accept `list(string)` or `set(string)` with a clear description. Avoid accepting a giant object containing the entire environment configuration when the module only uses a few attributes.

### Choose appropriate types and validations

Declare `type`, `description`, `validation`, and defaults where meaningful. Validations should check conditions the module can determine from inputs, such as name formatting or valid port ranges. Do not use validation to assume every external attribute can be verified before plan.

### Do not pass credentials as business data

Do not require callers to pass access keys or secret keys via input variables for the module to authenticate itself if the provider can use a credential chain or a passed provider configuration. `sensitive = true` only masks certain outputs; it does not replace secure authentication mechanisms.

### Keep inputs stable and meaningful

Names like `subnet_id`, `vpc_id`, and `ami_id` clearly express what the module needs. Avoid vague inputs like `target`, `context`, or a large number of boolean flags that force callers to understand implementation details.

### Expose outputs at the required level

Outputs should return results the caller needs to integrate with other modules, such as instance IDs, endpoints, or ID maps. Do not export entire resource objects if doing so couples callers to the provider schema and internal implementation.

## Dependency inversion with data from another state

In large systems, networking might be managed by a separate root configuration while applications are managed in another root configuration. In this case, the composition layer can retrieve published values from a controlled shared interface and pass them into the application module.

If using `terraform_remote_state`, place that data source in the integrating root module instead of embedding it inside a shared application module:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source = "./modules/application"

  vpc_id    = data.terraform_remote_state.network.outputs.vpc_id
  subnet_id = data.terraform_remote_state.network.outputs.private_subnet_ids["application"]
  ami_id    = var.application_ami_id
  app_name  = "orders"
  app_port  = 8080
}
```

The application module only receives the required IDs. It does not need to know the backend, bucket, key, or how the network state is organized. The integrating root module handles state access and maps outputs to inputs.

`terraform_remote_state` requires read permission on the state backend and can expose published outputs; anyone with read access to the state can often access more data than the specific outputs referenced in expressions. Use it only when backend permissions are controlled and no narrower shared interface fits. Do not treat remote state outputs as a security boundary.

## Testing modules is easier when dependencies are passed in

When a module receives data via inputs, it can be tested with different input sets without depending on a specific account layout. For instance, you can use pre-provisioned IDs and AMIs in a test environment, vary the instance type or application name, and observe the plan.

This supports:

- Verifying input validations with valid and invalid values.
- Comparing module plans across representative input sets.
- Reusing the same module across dev, staging, and production with different IDs.
- Catching missing required inputs before apply.
- Reviewing module calls to clearly see dependencies between networking and application layers.

Common verification commands in the development workflow:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
```

Plans still need to be reviewed in the root module because a module call can receive incorrect data even when the module itself is valid. Passing a `subnet_id` of type `string` does not prove the subnet belongs to the right VPC or environment; the root module must take responsibility for selecting and verifying those relationships.

## Signs a module still has hidden dependencies

After designing the input contract, check whether the module still discovers the environment in critical places:

- Does any data source automatically search for a default VPC, subnet, security group, or AMI that the caller cannot choose?
- Do any values depend on a default region, account, or workspace without appearing in the interface?
- Does any module read the remote state of a specific system itself, preventing reuse elsewhere?
- Are any credentials or provider profiles embedded in the module?
- Is there an input that acts merely as a boolean flag to completely switch how the module looks up resources?
- Are any required outputs missing, forcing callers to access internal resource details directly?

If so, determine whether each item is a caller decision or module implementation. Move environmental decisions up to the root module; keep in the child module only details that truly belong to its responsibility.

## Common misconceptions

**Dependency inversion means modules cannot use data sources.** Incorrect. Modules can use data sources for implementation details; avoid self-discovering environmental dependencies that the caller should select.

**Passing IDs into a module makes it completely provider-independent.** Not necessarily. The module may still use AWS resources and the AWS provider. Passing IDs simply separates resource selection responsibility from deployment responsibility.

**Child modules must configure their own credentials.** Provider configuration and authentication are normally supplied by the root module or execution environment. Child modules declare provider requirements and use passed/inherited providers.

**Using input variables is enough to guarantee valid data.** Input types and validations check certain conditions, but callers must still pick the right resources and verify relationships between them. For example, a type-valid subnet ID might not belong to the intended VPC.

**Adding `depends_on` replaces explicit inputs/outputs.** `depends_on` only adds ordering dependencies; it does not replace data that needs to be passed. Use actual value references so Terraform infers the dependency graph.

**Putting `terraform_remote_state` in every module for convenience.** This couples the module to a specific backend and state structure, and can widen data read permissions. Keep state integration in the root module and pass necessary outputs down to child modules.

## Adoption workflow

When developing or refactoring a module, you can proceed in this order:

1. List the resources the module needs to create and the external resources it needs to use.
2. Classify each dependency: owned by the module, owned by the caller, or provided by another system.
3. Move selection and lookup of caller-owned resources up to the root module or composition layer.
4. Design input variables containing only the data the module actually needs.
5. Pass appropriate provider configurations from the root module; do not pass credentials as business inputs.
6. Expose sufficient outputs for callers to wire downstream components.
7. Inspect the dependency graph generated from input/output references and remove unnecessary `depends_on` declarations.
8. Run `fmt`, `validate`, and `plan` with representative input sets; review addresses, resources, and planned actions.
9. If refactoring existing resources, verify state addresses and use `moved` blocks or an appropriate migration procedure to avoid unintended creations/deletions.

## Conclusion

Apply dependency inversion in Terraform by letting the root module or composition layer select and look up environment data, then passing the required values into child modules through input variables. Child modules focus on creating resources per that contract and exposing results via outputs. This approach reduces coupling to default resources, tag conventions, accounts, and specific backends, clarifies the dependency graph, and makes modules easier to test. Modules can still use providers and data sources for internal details genuinely within their scope, but decisions about caller-owned resources should be explicitly expressed at the call site. Combined with typed input contracts, properly passed provider configurations, and plan reviews, Terraform configurations become more reusable and safer to operate.
