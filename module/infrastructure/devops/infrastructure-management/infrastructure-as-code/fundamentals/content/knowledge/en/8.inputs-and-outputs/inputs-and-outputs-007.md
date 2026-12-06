# Visibility Scope and Environment-Based Configuration Passing

In Infrastructure as Code (IaC), inputs determine the environment to provision and the parameters of resources; outputs expose information that other components need after deployment. When a project is split across multiple modules and multiple environments, how these values are organized determines reusability, testability, and configuration safety.

A solid design clarifies three questions:

- **What scope does a value belong to?** In which module are variables, locals, and outputs declared, who can read them, and are they passed to other modules?
- **Which boundaries does configuration cross?** Modules receive data through explicit inputs, expose results through outputs, and do not depend on internal variables of other modules.
- **How do environments supply values?** Development, staging, and production can share the same code while receiving variables, identities, backends, and secrets appropriate for each environment.

This article uses Terraform to illustrate the concepts. The principles of module interfaces, data scope, and configuration management also apply to other IaC tools.

## 1. Inputs and outputs in an IaC model

Inputs are the data a configuration needs to describe or provision infrastructure. Examples include deployment environment, region, CIDR, instance type, replica count, approved image ID, or shared network name.

Outputs are the information a configuration exposes after reading or creating resources. Examples include subnet IDs, IP addresses, hostnames, bucket names, or service endpoints.

A simple flow:

~~~mermaid
flowchart LR
    ENV["Environment config"] --> ROOT["Root module"]
    ROOT --> INPUT["Input variables"]
    INPUT --> CHILD["Child module"]
    CHILD --> RESOURCE["Infrastructure resources"]
    RESOURCE --> CHILD_OUT["Module outputs"]
    CHILD_OUT --> ROOT_OUT["Root outputs"]
    ROOT_OUT --> NEXT["Pipeline or consuming system"]
~~~

In Terraform, the main components have distinct scopes:

| Component | Purpose | Scope |
|---|---|---|
| Input variable | Receives values from callers or the environment | Module declaring the variable |
| Local value | Creates derived values for reuse within the configuration | Only the module declaring the local |
| Resource | Declares managed infrastructure resources | Module declaring the resource |
| Data source | Reads information from existing objects | Module declaring the data source |
| Output | Exposes a module value to its caller | Module output accessed by the caller |

Remember that one module does not automatically see variables, locals, or resources declared in another module. Values only cross module boundaries when passed through inputs or exposed through outputs.

## 2. Scope of root modules and child modules

The root module is the configuration in the working directory where operators or pipelines invoke Terraform commands. A child module is a module called by another module via a module block.

Each module has its own namespace. A variable declared in the root module does not automatically appear inside a child module. For a child module to use that value, the root module must pass it via the corresponding argument.

Example directory structure:

~~~text
infrastructure/
├── main.tf
├── variables.tf
├── outputs.tf
├── env/
│   ├── dev.tfvars
│   ├── staging.tfvars
│   └── prod.tfvars
└── modules/
    └── web/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

The root module receives the environment configuration and passes the required values to the web module:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "approved_ami_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

module "web" {
  source = "./modules/web"

  environment     = var.environment
  instance_type   = var.instance_type
  approved_ami_id = var.approved_ami_id
  subnet_id       = var.subnet_id
}
~~~

The child module declares its own input interface:

~~~hcl
variable "environment" {
  description = "Deployment environment name"
  type        = string
}

variable "instance_type" {
  description = "Web server machine type"
  type        = string
}

variable "approved_ami_id" {
  description = "Tested image ID"
  type        = string
}

variable "subnet_id" {
  description = "Subnet ID supplied by the calling module"
  type        = string
}
~~~

In the child module's main.tf, these variables are used to declare resources:

~~~hcl
resource "aws_instance" "web" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "web"
    Environment = var.environment
  }
}
~~~

The child module does not need to know which file, data source, or network module supplied subnet_id. It only needs a well-defined input contract. This enables the module to be reused across projects without depending on the caller's internal layout.

### Values do not propagate implicitly across modules

Suppose the root module defines a local:

~~~hcl
locals {
  common_tags = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}
~~~

The child module cannot directly reference the root module's common_tags local. The root must pass that value explicitly:

~~~hcl
module "web" {
  source = "./modules/web"

  common_tags = local.common_tags
}
~~~

The child module declares an input variable to receive it:

~~~hcl
variable "common_tags" {
  type = map(string)
}
~~~

The child module can then merge it with its own tags:

~~~hcl
locals {
  resource_tags = merge(var.common_tags, {
    Environment = var.environment
    Component   = "web"
  })
}
~~~

Explicit passing allows readers to see which data the module depends on. If a module needs a value but lacks a corresponding input, that usually indicates an incomplete module interface design.

## 3. Input variables, locals, and outputs have different responsibilities

### Input variables: data entering a module

Input variables define the values a module requires from outside. Variables should have descriptive names, explicit data types, and descriptions to help callers understand how to use them.

Example:

~~~hcl
variable "environment" {
  description = "Target environment of the configuration"
  type        = string
}

variable "replica_count" {
  description = "Desired number of web servers"
  type        = number
  default     = 2

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10
    error_message = "replica_count must be between 1 and 10."
  }
}
~~~

Variables with defaults are appropriate when there is a safe and sensible default for most cases. Required variables should be used when callers must make an explicit decision, such as account, region, or approved image ID. Avoid setting defaults for sensitive values or critical production parameters if doing so could cause deployment to the wrong environment.

Data types help Terraform validate input structures. For complex configurations, use objects, maps, lists, and sets instead of numerous separate variables.

~~~hcl
variable "web_settings" {
  description = "Web server configuration"
  type = object({
    instance_type = string
    min_size      = number
    max_size      = number
    subnet_ids    = list(string)
  })

  validation {
    condition = (
      var.web_settings.min_size >= 1 &&
      var.web_settings.max_size >= var.web_settings.min_size
    )
    error_message = "max_size must be greater than or equal to min_size and min_size must be at least 1."
  }
}
~~~

An object groups related values into a structured contract. However, do not bundle every system variable into a single huge object if those parts belong to different responsibilities or lifecycles. Split them by component and operational meaning.

### Local values: internal derived values

Local values name expressions or values computed from inputs, data sources, or resources. Locals reduce duplication and make configurations easier to read.

~~~hcl
locals {
  name_prefix = format("%s-web", var.environment)

  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

A local is neither an input nor an output. It does not create a public interface for other modules. When a value needs to be shared, the module must expose an output or pass it as an input to a called module.

Do not use locals to hide important input values that operators need to control. For example, the production region or approved image ID should usually be declared as explicit inputs rather than buried deep inside an expression.

### Outputs: data leaving a module

Outputs expose a value that a calling module or operator needs to use. In a child module, outputs are accessed by the root module through the module name and output name.

~~~hcl
output "instance_id" {
  description = "Web server ID"
  value       = aws_instance.web.id
}

output "private_ip" {
  description = "Private IP address of the web server"
  value       = aws_instance.web.private_ip
}
~~~

In the root module:

~~~hcl
output "web_instance_id" {
  description = "Server ID created by the web module"
  value       = module.web.instance_id
}
~~~

Root outputs can be read using commands:

~~~bash
terraform output
terraform output web_instance_id
~~~

Outputs should be treated as the module's public data contract. Expose only attributes that are genuinely needed. Exposing too many internal details makes the module difficult to change without affecting callers.

## 4. Designing stable module interfaces

A reusable module has a small, clear, and validated input and output interface.

An interface should answer:

- Which components does the module create or manage?
- Which values must the caller provide?
- Which values have defaults and why are those defaults safe?
- Which constraints must be validated before creating resources?
- Which IDs, endpoints, or attributes does the module expose?
- Which values are sensitive and must have restricted display?
- Which dependencies does the module create itself and which are supplied by the caller?

For example, a web module should accept a subnet ID if subnets are managed by another module. It can create its own security group if that is part of the module's responsibility. These boundaries should be clear in variable names, descriptions, and documentation.

### Passing resources via attributes

If the root module calls a network module and a web module, you can wire the network module's output into the web module's input:

~~~hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

module "web" {
  source      = "./modules/web"
  environment = var.environment
  subnet_id   = module.network.application_subnet_id
}
~~~

The reference module.network.application_subnet_id both passes data and expresses dependency. Terraform can infer that the web module needs the result from the network module before completing dependent operations.

Do not pass an entire bag of internal attributes if the web module only needs a single ID. A narrow interface reduces coupling between modules and allows network structure changes with minimal impact on applications.

### Outputs are not automatically shared across root modules

Child module outputs are accessible within the calling module. Root outputs can be read from the root module's state, but another independent root module does not automatically see those outputs.

If two root modules need to exchange data, you can use:

- A pipeline passing required outputs via input variables to the next deployment step.
- A configuration store or parameter store with restricted access permissions.
- Provider data sources to look up existing resources.
- Remote state outputs when the two configurations have a trust relationship and appropriate state read permissions.

Remote state is convenient, but state read permissions can grant access to far more data than just the needed outputs. If only a subnet ID is required, a narrowly published interface may be safer than granting read access to another system's entire state.

## 5. Passing environment-specific configuration

A shared module should receive environment values through inputs. Dev, staging, and production configurations can use the same code while supplying different values.

Example file structure:

~~~text
env/
├── dev.tfvars
├── staging.tfvars
└── prod.tfvars
~~~

dev.tfvars:

~~~hcl
environment     = "dev"
instance_type   = "t3.small"
approved_ami_id = "ami-dev-approved"
subnet_id       = "subnet-dev"
~~~

staging.tfvars:

~~~hcl
environment     = "staging"
instance_type   = "t3.medium"
approved_ami_id = "ami-staging-approved"
subnet_id       = "subnet-staging"
~~~

prod.tfvars:

~~~hcl
environment     = "prod"
instance_type   = "m6i.large"
approved_ami_id = "ami-prod-approved"
subnet_id       = "subnet-prod"
~~~

The pipeline or operator selects the appropriate variable file when generating a plan:

~~~bash
terraform plan -var-file="env/prod.tfvars"
terraform apply -var-file="env/prod.tfvars"
~~~

In a production workflow, generate a saved plan file, review it, and apply the exact approved plan file. Plan files and variable files may contain sensitive information; manage read permissions, storage, and retention periods carefully.

### Do not let code guess the environment

Some configurations infer the environment from the branch name, hostname, or a default value. This can easily cause a pipeline to target the wrong environment if conventions change.

Pass environment explicitly and validate allowed values:

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment accepts only dev, staging, or prod."
  }
}
~~~

The environment name can be used for tagging or policy selection, but do not rely solely on this name to decide the target account or access permissions. Execution identity and resource scope should be configured and verified independently.

### Workspaces do not replace security boundaries

Terraform workspaces can help manage multiple state instances from a single configuration. However, workspaces do not automatically create separate cloud accounts, restrict provider permissions, or isolate state data from users who have backend access.

For production, consider separating backend keys, accounts/projects, roles, access permissions, and approval workflows. Environment boundaries must be reflected in both configuration and authorization systems.

## 6. Value sources and precedence order

Terraform can receive input variables from multiple sources: defaults in variable declarations, environment variables prefixed with TF_VAR_, auto-loaded variable files, and command-line flags such as -var or -var-file.

Having multiple sources assign the same variable can make it hard for operators to trace where the final value came from. Therefore:

- Pick one primary mechanism per configuration type, such as per-environment tfvars files in pipelines.
- Log which variable file is used in deployment logs.
- Avoid setting the same variable in multiple places without a clear reason.
- Use defaults for safe, stable values; require critical values to be passed explicitly.
- Validate input values before plan and apply.
- Avoid printing all environment variables or sensitive variables to logs.

Command-line flags are commonly used to override values from other configuration sources. This is handy for experimentation, but pipelines should pin commands and flags so runs remain reproducible.

You can use the TF_VAR_environment environment variable to supply environment, yet avoid mixing this mechanism with multiple tfvars files and CLI flags without clear conventions. A deployment record should indicate which value source was selected.

## 7. Provider scope and passing environment-specific identities

Providers determine how the tool connects to the target platform and account. Selecting the right environment variables with a misconfigured provider can still deploy into an unintended account or region.

Example:

~~~hcl
variable "aws_region" {
  description = "Deployment region"
  type        = string
}

provider "aws" {
  region = var.aws_region
}
~~~

If multiple accounts or regions are required, declare provider aliases and pass the appropriate provider into modules:

~~~hcl
variable "network_region" {
  type = string
}

provider "aws" {
  alias  = "primary"
  region = var.aws_region
}

provider "aws" {
  alias  = "shared_network"
  region = var.network_region
}

module "network_lookup" {
  source = "./modules/network-lookup"

  providers = {
    aws = aws.shared_network
  }
}
~~~

Child modules can declare their corresponding provider requirements. Explicit provider passing lets readers see which identity and scope a module uses.

Do not place access keys or secret keys directly inside tfvars files. Prefer roles, workload identity, OIDC, or authentication mechanisms supported by the CI/CD platform. Secrets should be supplied at runtime from a secret manager or proper identity system.

## 8. Protecting sensitive inputs and outputs

A variable may hold passwords, tokens, private keys, connection strings, or details that should not be widely displayed. Terraform supports marking variables and outputs as sensitive to reduce the risk of accidentally printing values to the CLI.

Example:

~~~hcl
variable "database_password" {
  description = "Database password supplied from secret manager"
  type        = string
  sensitive   = true
}

output "database_password" {
  description = "Expose only if the calling module genuinely requires this value"
  value       = var.database_password
  sensitive   = true
}
~~~

Marking sensitive makes Terraform mask values in some display outputs, though it does not mean values are removed from state or plan files. Anyone with permission to read state can still access sensitive data. Therefore:

- Never store secrets directly in Git or committed tfvars files.
- Use a secret manager and workload identities to inject values at runtime.
- Restrict read permissions on state, plans, and logs.
- Encrypt state backends and stored artifacts.
- Expose sensitive outputs only when truly necessary.
- Avoid using outputs to pass secrets between modules if a safer mechanism can be used.

A sensitive output is still data exposed by the module. If the module does not need callers to read the secret, do not create that output. Favor passing data via the minimal necessary flow.

## 9. Validating inputs before creating resources

Input validation catches errors early before the tool calls APIs to create resources. Validate data types, allowed values, bounds, and cross-variable relationships.

Example:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging, or prod."
  }
}

variable "min_size" {
  type = number
}

variable "max_size" {
  type = number

  validation {
    condition     = var.max_size >= 1 && var.max_size <= 10
    error_message = "max_size must be between 1 and 10."
  }
}
~~~

Validation should focus on rules a module can check from its inputs. Conditions depending on live state—such as whether a subnet exists or a role has proper permissions—should be verified via data sources, policy checks, or integration tests.

For object inputs, use type constraints to require necessary fields and avoid incomplete configurations. For optional values, clearly define behavior when omitted: use a default, skip the attribute, or skip creating the resource. Avoid leaving null or empty strings with ambiguous meaning.

## 10. Outputs for pipelines and other modules

Outputs can connect modules, supply information to subsequent deployment steps, or display operational details.

Example network module exposing a subnet ID:

~~~hcl
output "application_subnet_id" {
  description = "Subnet ID for the application"
  value       = aws_subnet.application.id
}
~~~

Application module receiving that value:

~~~hcl
module "application" {
  source    = "./modules/application"
  subnet_id = module.network.application_subnet_id
}
~~~

Root output exposing the endpoint:

~~~hcl
output "application_endpoint" {
  description = "Application endpoint"
  value       = module.application.endpoint
}
~~~

Pipelines can read outputs after apply to run smoke tests or feed subsequent deployment steps. Avoid making pipelines depend on parsing unstable display text. For machine-readable integration, use structured formats and export only needed values.

Outputs should remain stable in name and type. Renaming an output or changing its data type can break consuming modules and pipelines. Treat outputs like an API: changes must be reviewed, documented, and tested.

## 11. Same principles in other tools

Specific names and mechanisms vary, yet many tools share ways to declare inputs and expose results.

| Tool | Inputs | Scope / passing mechanism | Outputs |
|---|---|---|---|
| Terraform/OpenTofu | Input variables, tfvars, environment variables | Root module passes variables into child modules | Module outputs and root outputs |
| Pulumi | Project/stack config, component arguments | Stack config and constructor parameters | Stack outputs or component properties |
| Ansible | Variables, inventory, group_vars, host_vars, extra vars | Inventory group/host and play/task scope | Registered variables, facts, and callback output |
| AWS CloudFormation | Parameters, mappings, dynamic references | Stack parameters and nested stack parameters | Stack outputs |
| Azure Bicep/ARM | Parameters, parameter files | Module parameters and deployment scope | Deployment or module outputs |

In Ansible, for example, an inventory can be split by environment:

~~~ini
[web_dev]
dev-web-01

[web_staging]
staging-web-01
staging-web-02
~~~

Shared or group-specific variables can live in group_vars. Understanding Ansible's variable precedence is important because extra vars, play vars, host vars, and group vars have different precedence levels. Declaring the same variable in multiple scopes can produce a final value different from what a reader expects.

In Pulumi, stack configs give each environment its own values; components accept explicit parameters and stack outputs expose results. In CloudFormation or Bicep, parameters and outputs serve the same role as input/output interfaces across stacks, modules, and pipelines.

Regardless of the tool, the common principles remain: inputs come from clear sources, data scope is understandable, module interfaces are explicit, and outputs expose only necessary information.

## 12. Common design mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Child module directly references root variables | Module implicitly depends on caller and cannot be reused | Declare inputs and pass values explicitly |
| Treating locals as a shared interface | Other modules cannot access locals | Expose outputs or pass via inputs |
| Outputting too many internal attributes | Tightly couples module and caller | Expose only necessary data |
| Not validating input types and limits | Errors surface only during resource creation | Use type constraints and validation |
| Overly permissive production defaults | May deploy with unapproved values | Require explicit passing for critical values |
| Supplying the same variable file to all environments | Mixes up accounts, regions, or settings | Separate configs and backends per environment |
| Using workspaces as a security boundary | Backend or provider permissions may still span environments | Separate permissions, identities, and backends appropriately |
| Putting secrets in tfvars committed to Git | Leaks credentials | Use a secret manager or workload identity |
| Assuming sensitive alone makes state safe | Secrets can still remain in state and plans | Encrypt, restrict permissions, and limit storage |
| Using outputs to share all data across root modules | Expands read access and unnecessary coupling | Use narrow interfaces or an appropriate parameter store |
| Supplying variables from many sources without conventions | Hard to trace final values | Pick a primary source and record it in the pipeline |

## Input and output design checklist

- [ ] Every input has a clear name, type, description, and default or required status.
- [ ] Critical values are checked with validation.
- [ ] Root module passes inputs explicitly to each child module.
- [ ] Child modules depend only on declared inputs and providers.
- [ ] Locals are used solely for module-scoped derived values.
- [ ] Outputs expose only the attributes needed by callers.
- [ ] Root outputs are designed as interfaces for CLI or pipelines.
- [ ] Dev, staging, and production configs are separated and traceable.
- [ ] Backends, accounts, regions, and execution identities are defined per environment.
- [ ] Secrets are never committed to Git or ordinary variable files.
- [ ] Sensitive is used appropriately while state and plans remain protected.
- [ ] Changes to output names, types, or semantics are reviewed like API changes.
- [ ] Pipelines use the exact same input set for approved plan and apply steps.

Designing clear visibility scope and configuration passing flows keeps IaC modules independent, testable, and reusable. When each environment provides the right inputs, modules expose only necessary results, and secrets are handled within proper boundaries, the entire system becomes easier to operate and less prone to misconfigured inputs.
