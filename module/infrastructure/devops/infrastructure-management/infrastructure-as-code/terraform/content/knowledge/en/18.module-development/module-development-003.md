# Declaring Module Inputs, Outputs, and Internal Resources

A Terraform module is a collection of `.tf` configuration files within the same directory. A module groups resources, data sources, input variables, local values, and outputs into a reusable unit. When designing a module, you must clearly define the data it accepts from the caller, the resources it manages internally, and the information it exposes externally.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, modules help organize infrastructure into components with clear boundaries and interfaces. This lesson in the **Module Development** chapter focuses on declaring inputs, outputs, and internal resources so a module can be called from a root module or parent module without depending on internal implementation details.

## 1. Structure and Boundaries of a Module

Terraform treats all `.tf` configuration files in the same directory as a single module. The directory where Terraform commands are executed is the root module. When the root module calls another directory using a `module` block, that directory is a child module.

Example structure:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
└── modules/
    └── web-service/
        ├── versions.tf
        ├── variables.tf
        ├── main.tf
        └── outputs.tf
```

- The root module is `terraform-project/`, where the operator runs `terraform init`, `plan`, and `apply`.
- The child module is `modules/web-service/`, which encapsulates the configuration for the web service component.
- `variables.tf` typically declares input variables.
- `main.tf` typically contains resources and data sources.
- `outputs.tf` typically exposes results.
- `versions.tf` typically declares the Terraform version and provider requirements.

File names do not define module boundaries. Terraform merges all `.tf` files in the same directory into one configuration; splitting files only helps organize and read the source code. A subdirectory only becomes a called module when a `module` block references it.

### 1.1. A Module as an Interface-Driven Component

A module can be viewed as a component with three parts:

```mermaid
flowchart LR
    CALLER["Root module or parent module"]
    INPUTS["Input variables"]
    INTERNAL["Internal resources and data sources"]
    OUTPUTS["Output values"]
    CALLER --> INPUTS
    INPUTS --> INTERNAL
    INTERNAL --> OUTPUTS
    OUTPUTS --> CALLER
```

- **Input variables** are parameters supplied by the caller to customize how infrastructure is created.
- **Internal resources and data sources** describe how the module provisions or queries infrastructure components.
- **Output values** expose the values that callers need to use.

Callers should interact through the published inputs and outputs. When internal resource structure changes while the interface stays intact, the module can be refactored with minimal impact on callers.

## 2. Declaring Input Variables

Input variables define a module's input parameters. A variable typically includes attributes such as `type`, `description`, `default`, `validation`, `sensitive`, and `nullable`.

Basic syntax:

```hcl
variable "instance_type" {
  type        = string
  description = "EC2 instance type for the service"
  default     = "t3.micro"
}
```

When the module is called, the caller can pass a value for the input variable named `instance_type`. If omitted and the variable has a `default`, Terraform uses the default value.

If a variable has no `default`, the caller must supply a value when the module is evaluated. This is how required inputs are expressed.

### 2.1. Choosing the Right Type Constraint

Declaring data types lets Terraform validate input shapes and helps users understand what data the module expects.

| Type | Example | Use Case |
|---|---|---|
| `string` | `"t3.micro"` | Names, regions, IDs, CIDRs, or configuration strings |
| `number` | `3` | Counts, capacities, or limits |
| `bool` | `true` | Enabling/disabling a feature |
| `list(string)` | `["app-a", "app-b"]` | Ordered list |
| `set(string)` | `toset(["https", "http"])` | Collection of unique values without ordering |
| `map(string)` | `{ Environment = "dev" }` | Collection of key/value pairs of the same type |
| `object({...})` | A multi-attribute structure | Configuration with defined fields and types |
| `tuple([...])` | A fixed-position, fixed-type collection | Data with fixed element count and positional types |

Example of a structured input:

```hcl
variable "service" {
  type = object({
    name          = string
    instance_type = string
    min_size      = number
    enabled       = bool
  })

  description = "Configuration for the application service"
}
```

The caller passes an object whose attributes match the type constraint:

```hcl
service = {
  name          = "orders-api"
  instance_type = "t3.small"
  min_size      = 2
  enabled       = true
}
```

Using `object` helps group related parameters together. However, avoid creating an oversized object containing every system setting if parameter groups can be managed independently. Small, focused interfaces are usually easier to reuse.

### 2.2. Default Values and Required Inputs

A variable with a `default` is optional for callers; a variable without a `default` is typically a required input.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

variable "ami_id" {
  type        = string
  description = "Approved machine image ID"
}
```

Here, callers can omit `environment` and receive `"development"`, but must provide `ami_id`.

Only set a `default` when there is a reasonable and safe default across multiple uses. Do not set arbitrary defaults for environment-dependent values such as account IDs, subnet IDs, production CIDRs, or secrets. Requiring callers to pass those explicitly helps prevent deploying to the wrong environment.

### 2.3. Input Variable Validation

Validation allows a module to reject inputs that fail business or technical rules.

Example checking an IPv4 CIDR:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}
```

Example constraining a count:

```hcl
variable "instance_count" {
  type        = number
  description = "Number of service instances"
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count must be a positive whole number."
  }
}
```

Validation should check conditions determinable from the input variable itself. Conditions depending on created resources or data known only after querying a provider should be handled with other mechanisms, such as `precondition` or `postcondition`.

Error messages should clearly state which variable is invalid and how to fix it. A generic message like `invalid input` does not help users locate the cause.

### 2.4. Sensitive and Nullable

A variable can be marked as sensitive:

```hcl
variable "database_password" {
  type        = string
  description = "Password supplied to the database service"
  sensitive   = true
}
```

`sensitive = true` instructs Terraform to redact the value in certain CLI and UI outputs. It does not encrypt data, remove the value from state or saved plans, or replace a secret manager. Secrets must still be supplied via secure sources, with restricted access and protected state/backends.

The `nullable` attribute controls whether a variable accepts `null`. Example:

```hcl
variable "description" {
  type        = string
  description = "Optional service description"
  default     = "Managed by Terraform"
  nullable    = false
}
```

If `null` is not needed, setting `nullable = false` makes the module interface clearer. Distinguish `null` from an empty string `""`; they do not necessarily mean the same thing to providers or Terraform expressions.

## 3. Declaring Internal Module Resources

Internal resources describe the infrastructure objects that the module is responsible for managing. These resources have their own addresses in state, typically under the module path when the module is called from the root module.

For example, the `web-service` module creates a VPC:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = format("%s-vpc", var.name)
  })
}
```

In the block above:

- `aws_vpc` is the resource type provided by the AWS provider.
- `main` is the local identifier of the resource inside the module.
- `var.vpc_cidr`, `var.name`, and `var.tags` are module inputs.
- `tags` combines common tags passed by the caller with a `Name` tag standardized by the module.

Internal resources do not need to expose all their attributes externally. A module should only create outputs for values callers need, such as a VPC ID or subnet ID.

### 3.1. Resources and Data Sources Inside a Module

Resources manage the lifecycle of infrastructure objects. Data sources read information from existing objects or services.

For example, a module can read the list of Availability Zones:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}
```

And then use the result when creating a subnet:

```hcl
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]

  tags = merge(var.tags, {
    Name = format("%s-subnet", var.name)
  })
}
```

Referencing `aws_vpc.main.id` creates an implicit dependency so Terraform knows the VPC must be ready before the subnet. The data source supplies the list of Availability Zones read by the provider.

If a module looks up data using criteria that change continuously, evaluate result stability. For instance, `most_recent = true` when querying an AMI may pick a newer image on a subsequent plan. For reproducible deployments, callers can pass an approved ID rather than letting the module automatically pick the latest version.

### 3.2. Internal Resources and the Dependency Graph

Resources can reference one another to form a dependency graph:

```mermaid
flowchart TD
    INPUT["Module inputs"] --> VPC["aws_vpc.main"]
    VPC --> SUBNET["aws_subnet.public"]
    VPC --> SG["aws_security_group.app"]
    SUBNET --> INSTANCE["aws_instance.app"]
    SG --> INSTANCE
    INSTANCE --> OUTPUT["Module outputs"]
```

Terraform infers execution order from references. You do not need to rely on file order or block order to force Terraform to create resources in sequence.

Use `depends_on` only when a real dependency exists that Terraform cannot infer from attribute references. Overusing explicit dependencies makes the graph harder to understand and reduces parallel execution.

### 3.3. Keeping Resources Scoped Within the Module

A module should manage resources belonging to a single component or clear responsibility. For example, a web service module can manage the network attachment, security group, and compute instance required for the service.

Avoid creating a single module containing all infrastructure for multiple unrelated systems. When a module is too broad, callers struggle to pick settings, small changes affect many components, and reuse becomes difficult.

Also avoid having two modules manage the same remote object. Each resource needs one clear state address and one owner managing its lifecycle.

## 4. Declaring Output Values

An output value exposes a value computed from a module's resources, data sources, local values, or inputs. Callers can reference module outputs to connect components together.

Syntax:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by this module"
  value       = aws_vpc.main.id
}
```

An output should have:

- A concise name accurately describing the exposed data.
- A `description` explaining its purpose.
- A `value` expression returning the value.
- `sensitive = true` if the value must be masked in CLI output and supported UIs.

Example exposing multiple pieces of information:

```hcl
output "network" {
  description = "Network identifiers created by this module"

  value = {
    vpc_id    = aws_vpc.main.id
    subnet_id = aws_subnet.public.id
  }
}
```

Object outputs let callers consume related values under one unified interface. However, once an output structure is used by many callers, renaming or changing attribute types can break dependent modules. Therefore, outputs are part of the module contract and should be changed intentionally.

### 4.1. Sensitive Outputs

If an output contains a sensitive value, mark it accordingly:

```hcl
output "database_password" {
  description = "Database password returned by this module"
  value       = var.database_password
  sensitive   = true
}
```

Marking an output as `sensitive` helps prevent accidental display, though the value may still be stored in state. Do not use outputs to pass secrets if callers can fetch secrets directly from a secret manager or a safer channel.

Do not expose unnecessary internal details simply because Terraform lets you output any resource attribute. Every output expands the interface surface the module must maintain.

### 4.2. Referencing Outputs from the Root Module

Suppose the root module calls a child module named `web_service`:

```hcl
module "web_service" {
  source = "./modules/web-service"

  name          = var.service_name
  vpc_cidr      = var.vpc_cidr
  subnet_cidr   = var.subnet_cidr
  ami_id        = var.ami_id
  instance_type = var.instance_type
  allowed_cidr  = var.allowed_cidr
  tags          = local.common_tags
}
```

The root module can read its outputs:

```hcl
output "service_vpc_id" {
  description = "VPC ID returned by the web service module"
  value       = module.web_service.vpc_id
}

output "service_instance_id" {
  description = "EC2 instance ID returned by the web service module"
  value       = module.web_service.instance_id
}
```

The syntax `module.<module_name>.<output_name>` accesses an output of a module instance. If the module uses `count` or `for_each`, the result is a collection of instances and must be accessed using the corresponding index, key, or splat expression.

## 5. Complete Example: Web Service Module

The example below builds a child module with clear inputs, internal resources, and required outputs. The module creates a VPC, subnet, security group, and EC2 instance. It uses the AWS provider; the caller is responsible for providing an approved AMI ID and CIDR blocks.

### 5.1. Module Structure

```text
modules/
└── web-service/
    ├── versions.tf
    ├── variables.tf
    ├── main.tf
    └── outputs.tf
```

### 5.2. Declaring Provider Requirements

File `modules/web-service/versions.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

The child module declares the provider source and compatible version range. Provider configuration usually lives in the root module and is passed down to the child module via provider inheritance. Do not create separate `provider` blocks inside a normally reusable module.

### 5.3. Declaring Input Variables

File `modules/web-service/variables.tf`:

```hcl
variable "name" {
  type        = string
  description = "Short name used for resources in this service"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service subnet"

  validation {
    condition     = can(cidrnetmask(var.subnet_cidr))
    error_message = "subnet_cidr must be a valid IPv4 CIDR block."
  }
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID for the EC2 instance"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

variable "allowed_cidr" {
  type        = string
  description = "IPv4 CIDR allowed to access the service over HTTPS"

  validation {
    condition     = can(cidrnetmask(var.allowed_cidr))
    error_message = "allowed_cidr must be a valid IPv4 CIDR block."
  }
}

variable "tags" {
  type        = map(string)
  description = "Common tags applied to resources"
  default     = {}
}
```

The variables `name`, `vpc_cidr`, `subnet_cidr`, `ami_id`, and `allowed_cidr` are required. `instance_type` and `tags` have sensible defaults for the example. CIDRs are validated for syntax; whether the subnet fits inside the VPC still needs verification in network design and plan review.

### 5.4. Declaring Internal Resources

File `modules/web-service/main.tf`:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = format("%s-vpc", var.name)
  })
}

resource "aws_subnet" "service" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.subnet_cidr
  map_public_ip_on_launch = false

  tags = merge(var.tags, {
    Name = format("%s-subnet", var.name)
  })
}

resource "aws_security_group" "service" {
  name        = format("%s-sg", var.name)
  description = format("Security group for %s", var.name)
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS from approved CIDR"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [var.allowed_cidr]
  }

  egress {
    description = "Outbound IPv4 traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name = format("%s-sg", var.name)
  })
}

resource "aws_instance" "service" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.service.id
  vpc_security_group_ids = [aws_security_group.service.id]

  tags = merge(var.tags, {
    Name = var.name
  })
}
```

All resources reside inside the module and use input variables to determine configuration. Terraform infers dependency order automatically:

- The subnet depends on the VPC via `aws_vpc.main.id`.
- The security group depends on the VPC via `aws_vpc.main.id`.
- The EC2 instance depends on the subnet and security group via the referenced IDs.

This example creates a subnet that does not auto-assign public IPs and does not declare an Internet Gateway or route to the Internet. Therefore, do not assume the instance can access the Internet or serve traffic directly from the Internet. Actual network connectivity must be added according to the environment's deployment architecture.

### 5.5. Exposing Outputs

File `modules/web-service/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the VPC created for the service"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "ID of the service subnet"
  value       = aws_subnet.service.id
}

output "security_group_id" {
  description = "ID of the service security group"
  value       = aws_security_group.service.id
}

output "instance_id" {
  description = "ID of the service EC2 instance"
  value       = aws_instance.service.id
}

output "private_ip" {
  description = "Private IPv4 address of the service instance"
  value       = aws_instance.service.private_ip
}
```

The module exposes identifiers callers may need for integration. Internal resources are still managed in state under addresses with the module path, such as `module.web_service.aws_instance.service`.

## 6. Calling the Module from the Root Module

The root module must configure providers and pass all required inputs to the child module.

### 6.1. Declaring Provider Requirements in the Root Module

File `versions.tf` in the root module:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

The root module also needs to declare the provider source and compatible constraints. Terraform combines provider requirements from the root module and child modules to select a version satisfying all constraints.

File `providers.tf`:

```hcl
provider "aws" {
  region = var.aws_region
}
```

File `variables.tf` of the root module:

```hcl
variable "aws_region" {
  type        = string
  description = "AWS region for this deployment"
  default     = "ap-southeast-1"
}

variable "service_name" {
  type        = string
  description = "Name of the service"
  default     = "orders-api"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service VPC"
}

variable "subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service subnet"
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

variable "allowed_cidr" {
  type        = string
  description = "Approved IPv4 CIDR for HTTPS ingress"
}
```

File `main.tf` of the root module:

```hcl
locals {
  common_tags = {
    Project     = "orders"
    Environment = "development"
    ManagedBy   = "Terraform"
  }
}

module "web_service" {
  source = "./modules/web-service"

  name          = var.service_name
  vpc_cidr      = var.vpc_cidr
  subnet_cidr   = var.subnet_cidr
  ami_id        = var.ami_id
  instance_type = var.instance_type
  allowed_cidr  = var.allowed_cidr
  tags          = local.common_tags
}
```

File `outputs.tf` of the root module:

```hcl
output "service_instance_id" {
  description = "Instance ID returned by the web service module"
  value       = module.web_service.instance_id
}

output "service_vpc_id" {
  description = "VPC ID returned by the web service module"
  value       = module.web_service.vpc_id
}
```

The root module does not need to know which resources the child module creates in order to use these two outputs. It only needs to know what inputs the module accepts and what outputs it exposes.

### 6.2. Provider Inheritance and Provider Aliases

A provider configuration in the root module is typically inherited by child modules if the child module requires the same provider and uses the default configuration.

If a provider alias is needed, the root module can pass the specific provider via the `providers` meta-argument:

```hcl
variable "secondary_vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the secondary service VPC"
}

variable "secondary_subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the secondary service subnet"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "web_service_secondary" {
  source = "./modules/web-service"

  providers = {
    aws = aws.secondary
  }

  name          = "orders-api-secondary"
  vpc_cidr      = var.secondary_vpc_cidr
  subnet_cidr   = var.secondary_subnet_cidr
  ami_id        = var.ami_id
  instance_type = var.instance_type
  allowed_cidr  = var.allowed_cidr
  tags          = local.common_tags
}
```

In this example, the child module uses the `aws.secondary` provider configuration alias from the caller. A reusable module should not bundle authentication credentials or hardcode a user's account.

## 7. Designing a Stable Module Interface

Inputs and outputs form the contract between a module and its callers. A good interface lets users know what to pass and what results they can rely on.

### 7.1. Keep Inputs Small and Purposeful

- Require callers to supply only values that genuinely depend on the environment or deployment decisions.
- Use defaults for options that are safe, common, and explainable.
- Use validation for clear value domains.
- Use objects when parameters are related and should be managed together.
- Avoid passing a massive object variable just to bundle unrelated settings.
- Do not hardcode account IDs, credentials, or secrets in the module.

### 7.2. Expose Only Needed Outputs

- Expose IDs, ARNs, endpoints, or names that parent modules actually need.
- Do not expose every resource attribute merely because it is available.
- Use `description` so callers understand what an output means.
- Mark outputs sensitive when appropriate and protect state.
- Keep output names and types stable once the module is widely used.

### 7.3. Encapsulate Resources Around a Single Responsibility

A module should represent a component with a clear purpose, such as:

- A VPC and subnets for a network segment.
- A group of compute instances serving a workload.
- A database instance along with baseline protection settings.
- A service with its security group, compute, and integration outputs.

Do not split modules purely by resource type if doing so forces callers to assemble too many internal details. Nor should you combine components with independent lifecycles into one module just to have fewer directories.

## 8. Versioning and Module Sources

Modules can be called from local paths or from external registries/sources.

Local module example:

```hcl
module "web_service" {
  source = "./modules/web-service"
}
```

Local modules are typically used within the same repository and evolve alongside project source code. Do not declare `version` for a module whose source is a local path.

Registry module example:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "example"
  cidr = "10.50.0.0/16"
}
```

For registry modules, `version` constrains which module version is selected. When upgrading a module, review the changelog, input/output contract, and plan to catch behavioral changes or resource replacements.

A module used in production should have a clear source, controlled versioning, and a reviewed upgrade process. Do not update a module to a new version solely because the registry released one; evaluate compatibility with your Terraform CLI, providers, and current configuration.

## 9. Verifying a Module Before Integration

From the root module directory, you can run:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Each command serves a role:

| Command | Purpose |
|---|---|
| `terraform fmt -recursive` | Standardizes formatting across Terraform files |
| `terraform init` | Initializes the backend, downloads providers and module dependencies |
| `terraform validate` | Checks configuration structure and validity |
| `terraform plan` | Evaluates planned actions on resources |

When reviewing a module, verify:

- All required inputs are passed.
- Data types and validations align with callers.
- Internal resources use the right inputs and express dependencies clearly.
- Outputs return the right attributes and include descriptions.
- Provider configurations are inherited or passed via aliases properly.
- Module sources and versions are controlled.
- The plan does not create or destroy resources unexpectedly.

You can inspect outputs after deployment with:

```shell
terraform output
terraform output service_instance_id
```

The `output` command reads values stored in state. For sensitive outputs, Terraform requires appropriate access methods and values should not be written to public logs.

## 10. Common Mistakes When Designing Inputs, Outputs, and Resources

| Symptom | Common Cause | Resolution |
|---|---|---|
| Module reports missing required argument | Caller omitted an input variable without a default | Check the module's variable names and input list |
| Input value has wrong type | Type constraint does not match passed data | Fix the type at the caller or declare an appropriate type |
| Validation fails | Value does not satisfy the condition in the `variable` block | Read the error message and pass a valid value |
| Caller cannot read output | Output is undeclared or referenced with the wrong name | Check the `output` block and `module.<name>.<output>` syntax |
| Sensitive output value exposed | Missing `sensitive = true` or unsafe log artifacts | Mark the output appropriately and protect state/logs |
| Resource recreated unexpectedly | Input change affects a ForceNew/replacement attribute | Read the plan, identify the triggering attribute, and evaluate migration |
| Module cannot find provider | Missing `required_providers` or incorrect alias passed | Declare provider source and configure provider mapping |
| Internal change breaks callers | Output contract or data types changed | Manage interface changes and module versioning |
| Two modules manage the same resource | Unclear ownership split | Assign one module to manage the resource |
| Module is hard to reuse | Hardcoded environment, region, name, or credentials | Turn environment-dependent values into appropriate inputs |

When troubleshooting, start at the module call and input/output contract. Then trace resource addresses in the plan to pinpoint whether the issue lies in the caller, module interface, or internal resources.

## Checklist

- [ ] The module has a single responsibility and clear boundaries.
- [ ] Input variables have types and descriptions.
- [ ] Required values do not have arbitrary defaults.
- [ ] Defaults are used only for safe, sensible options.
- [ ] Validation checks necessary input value domains.
- [ ] Sensitive variables and outputs are marked appropriately, and state is protected.
- [ ] Internal resources reference inputs and dependencies clearly.
- [ ] Each resource has only one module responsible for managing it.
- [ ] Outputs expose only values callers actually need.
- [ ] The root module passes all required inputs and references outputs with valid syntax.
- [ ] Provider sources, versions, and aliases are declared properly.
- [ ] Module sources and versions are controlled.
- [ ] `fmt`, `init`, `validate`, and plan review have been completed before applying.

## References

- [Terraform Language: Modules](https://developer.hashicorp.com/terraform/language/modules)
- [Terraform Language: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform Language: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform Language: Resources](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform Language: Provider Requirements](https://developer.hashicorp.com/terraform/language/providers/requirements)
