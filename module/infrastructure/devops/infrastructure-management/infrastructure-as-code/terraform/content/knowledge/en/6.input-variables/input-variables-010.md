# Designing Clear Input Interfaces and Limiting Hard-to-Control Configurations

Input variables form the interface that root module or parent module users rely on to pass data into a Terraform configuration. A well-designed interface helps callers understand what they need to supply, which values are accepted, and which parts can stay at their defaults. An undisciplined interface easily creates confusing variables, arbitrary values, and configuration combinations that cannot be operated safely.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, input variables connect HCL configurations to infrastructure deployment requirements. This lesson focuses on designing clear input contracts: meaningful naming, explicit typing, sensible defaults, grouping related attributes, checking bounds, and protecting sensitive data. The goal is to let users configure what is necessary without having to control every internal detail of the module.

## Objectives

After this lesson, learners will be able to:

- Design variable names, descriptions, and data types so callers understand how to use them.
- Decide when default values are appropriate and when inputs must be required.
- Use objects to group related attributes and reduce the number of scattered variables.
- Apply `validation`, `nullable`, and `sensitive` appropriately for their intended purpose.
- Constrain allowed values to prevent ambiguous or hard-to-control configurations.
- Verify the input interface using `terraform validate`, `terraform plan`, and Terraform Console.

## 1. Input Variables Are the Module's Contract

A Terraform module should expose only the choices that callers genuinely need to decide. For example, a module deploying a service might need the service name, environment, deployment size, network settings, and tags. Callers typically do not need to supply every low-level attribute of every resource if the module can derive them from business-level choices.

A variable declaration usually looks like:

```hcl
variable "environment" {
  description = "Deployment environment: dev, test, or prod"
  type        = string
  default     = "dev"
}
```

Key components:

| Component | Role in the Interface |
| --- | --- |
| Variable name | Indicates the meaning of the value and how it is referenced in the configuration. |
| `description` | Explains what the caller needs to pass, along with any units or limits to know. |
| `type` | Defines the shape of data accepted by the module. |
| `default` | Specifies the value used when the caller does not provide an input. |
| `nullable` | Specifies whether the variable accepts `null`. |
| `sensitive` | Marks values that should be masked in certain Terraform outputs. |
| `validation` | Checks business rules and reports guided error messages. |

Not every variable needs every attribute. However, clear names, descriptions, and types are the foundation of a usable and maintainable interface.

## 2. Naming and Describing So Callers Understand Immediately

Variable names should describe the content or purpose of the value. Use clear nouns and follow the `snake_case` convention consistently in HCL:

```hcl
variable "service_name" {}
variable "environment" {}
variable "instance_count" {}
variable "private_subnet_ids" {}
variable "resource_tags" {}
```

Avoid generic names like `value`, `data`, `config`, `option1`, or abbreviations only the module author understands. When units are needed, express them right in the name or description, such as `disk_size_gb`, `timeout_seconds`, or `retention_days`. Do not reuse one variable for different meanings depending on the environment.

A description should answer three questions: what does the value represent, what is its format or unit, and what constraints must callers obey. For example:

```hcl
variable "disk_size_gb" {
  description = "Data disk capacity in GiB; accepts integers from 20 to 500."
  type        = number
  default     = 50
}
```

A description like `"Disk size"` gives neither unit nor limits. A specific description helps module users, reviewers, and pipelines share the exact same understanding of the input contract.

## 3. Choosing Specific Data Types

Declaring data types helps Terraform catch incorrect inputs early and tells callers what shape of data to pass. Prefer specific types over `any` when the module knows how the data will be used.

| Need | Commonly Suitable Type | Example |
| --- | --- | --- |
| A name, region, or mode | `string` | `environment = "dev"` |
| Quantity, size, or timeout | `number` | `instance_count = 2` |
| Toggle a behavior on/off | `bool` | `enable_monitoring = true` |
| Ordered list | `list(string)` or `list(T)` | Ordered list of subnets. |
| Set of unique values | `set(string)` | List of unique security group IDs. |
| Lookup by key | `map(string)` or `map(T)` | Tags or per-name configuration map. |
| A structure of multiple attributes | `object({...})` | Network config or compute config. |

Example of explicit type declarations:

```hcl
variable "private_subnet_ids" {
  description = "Subnet IDs dedicated to private workloads"
  type        = set(string)
  default     = []
}

variable "resource_tags" {
  description = "Additional tags for resources"
  type        = map(string)
  default     = {}
}
```

Type constraints can also perform compatible type conversions. However, do not rely on implicit conversion to accept poorly standardized data. For example, if the number of machines must be a number, declare `number` rather than accepting a string and converting it in multiple places.

## 4. Choosing Defaults Intentionally

Defaults reduce the number of values callers must provide and let modules work with minimal configuration. A good default is a safe, common value that makes sense for most use cases.

Use defaults when:

- There is an obvious common choice, such as a default replica count in development environments.
- Omitting the input does not leave the module missing required information.
- The default value does not depend on secrets or resources existing only in a specific environment.

Avoid setting arbitrary defaults when:

- The value defines a security boundary or target account that callers must choose intentionally.
- There is no single safe choice across all environments.
- The value must come from an external system such as a secret manager or pipeline.

For instance, `environment` can default to `dev`, whereas `production_account_id` should usually be passed explicitly by deployment configuration. A secret like a database password should never have a dummy default or shared value.

### Distinguishing Defaults from Empty Values and null

Terraform uses `null` to represent the absence of a value. Empty values such as `""`, `[]`, or `{}` are still values with specific structures and are not equivalent to `null`.

```hcl
variable "description" {
  description = "Optional description of the service"
  type        = string
  default     = ""
  nullable    = false
}

variable "extra_tags" {
  description = "Additional tags; defaults to no extra tags"
  type        = map(string)
  default     = {}
  nullable    = false
}
```

With `nullable = false`, callers cannot pass `null` to the variable. Empty values are still accepted if the data type and validations permit them. If a variable has no default and callers must supply it, consider `nullable = false` to prevent `null` inputs from making configuration behavior unclear.

## 5. Grouping Related Inputs with Objects

A module with too many scattered variables becomes hard to read and cumbersome to pass data into. If multiple attributes describe one concept, group them in an object. For example, instead of creating separate variables for VPC CIDR, subnets, and zone list, create one `network` variable.

```hcl
variable "network" {
  description = "Network configuration for the service"
  type = object({
    vpc_cidr             = string
    availability_zones   = list(string)
    private_subnet_cidrs = list(string)
  })
}
```

Callers pass an object with a unified structure:

```hcl
network = {
  vpc_cidr = "10.40.0.0/16"
  availability_zones = [
    "ap-southeast-1a",
    "ap-southeast-1b",
  ]
  private_subnet_cidrs = [
    "10.40.1.0/24",
    "10.40.2.0/24",
  ]
}
```

Inside the module, attributes are accessed by name:

```hcl
locals {
  vpc_range       = var.network.vpc_cidr
  private_subnets = var.network.private_subnet_cidrs
  zone_count      = length(var.network.availability_zones)
}
```

Objects help when attributes are related and usually configured together. Do not bundle every module input into one giant object just to reduce variable count. Split them into meaningful domains such as `network`, `compute`, `storage`, or `observability`, so callers only need to read the relevant section.

### Using Optional Attributes for Non-Required Choices

Terraform 1.3 and later support `optional(...)` inside object type constraints. This allows a module to provide a default for an attribute without forcing callers to supply it.

```hcl
variable "compute" {
  description = "Compute capacity configuration for the service"
  type = object({
    instance_type = optional(string, "t3.small")
    min_size      = optional(number, 1)
    max_size      = optional(number, 3)
    public_ip     = optional(bool, false)
  })

  default = {}
}
```

If a caller simply passes `{}`, Terraform applies default values for the optional attributes. Callers can override partially:

```hcl
compute = {
  instance_type = "t3.medium"
  max_size      = 5
}
```

In this example, `min_size` remains `1` and `public_ip` remains `false`. Default values on optional attributes keep the interface concise while maintaining consistent behavior. For nested objects, consider defaults at each level to avoid forcing callers to pass a full object when they only want to change one attribute.

## 6. Restricting Choices Instead of Exposing Every Setting

An easy-to-use interface does not have to expose every option supported by the provider. If a module is only designed for three environments, accept only those three values. If a workload only needs a handful of tested machine types, use an allowlist instead of accepting arbitrary strings.

Example:

```hcl
variable "environment" {
  description = "Deployment environment: dev, test, or prod"
  type        = string
  default     = "dev"
  nullable    = false

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment only accepts dev, test, or prod."
  }
}

variable "instance_type" {
  description = "Instance type supported and tested by the module"
  type        = string
  default     = "t3.small"

  validation {
    condition     = contains(["t3.small", "t3.medium", "t3.large"], var.instance_type)
    error_message = "instance_type must be t3.small, t3.medium, or t3.large."
  }
}
```

Allowlists show reviewers which choices the module supports. When a new instance type needs to be added, module maintainers can update the list alongside corresponding tests. This reduces the risk of callers picking a syntactically valid value that clashes with the design or has not been tested.

## 7. Using validation to Check Business Rules

`validation` inside a variable block validates values right when Terraform receives inputs. A helpful error message should identify which variable failed and what values are permitted.

### Checking Names and Lengths

```hcl
variable "name_prefix" {
  description = "Prefix used for naming resources; 3 to 20 lowercase characters, numbers, or hyphens"
  type        = string
  nullable    = false

  validation {
    condition = (
      length(var.name_prefix) >= 3 &&
      length(var.name_prefix) <= 20 &&
      can(regex("^[a-z0-9][a-z0-9-]*$", var.name_prefix))
    )
    error_message = "name_prefix must be 3 to 20 characters long, start with a lowercase letter or number, and contain only lowercase letters, numbers, and hyphens."
  }
}
```

### Checking Quantities and Units

```hcl
variable "instance_count" {
  description = "Number of instances to deploy; integer from 1 to 10"
  type        = number
  default     = 2

  validation {
    condition = (
      var.instance_count >= 1 &&
      var.instance_count <= 10 &&
      floor(var.instance_count) == var.instance_count
    )
    error_message = "instance_count must be an integer between 1 and 10."
  }
}
```

Terraform uses `number` for both integers and decimals; there is no `integer` type constraint. Therefore, if business rules require an integer, check with `floor(value) == value` or an equivalent rule.

### Checking Network Structures

```hcl
variable "private_subnet_cidrs" {
  description = "Valid IPv4 CIDRs for private subnets"
  type        = list(string)

  validation {
    condition = (
      length(var.private_subnet_cidrs) > 0 &&
      alltrue([for cidr in var.private_subnet_cidrs : can(cidrnetmask(cidr))])
    )
    error_message = "private_subnet_cidrs must contain at least one valid CIDR."
  }
}
```

`alltrue` verifies all elements satisfy the condition; `can` turns CIDR parsing errors into a `false` result. This validation checks CIDR format, though it does not prove subnets do not overlap or reside within the target VPC. Constraints spanning multiple resources need additional checks at the configuration level or via appropriate tooling.

### Checking Attributes Inside Objects

```hcl
variable "compute" {
  description = "Instance count configuration"
  type = object({
    min_size = optional(number, 1)
    max_size = optional(number, 3)
  })
  default = {}

  validation {
    condition = (
      var.compute.min_size >= 1 &&
      var.compute.max_size <= 10 &&
      var.compute.min_size <= var.compute.max_size &&
      floor(var.compute.min_size) == var.compute.min_size &&
      floor(var.compute.max_size) == var.compute.max_size
    )
    error_message = "compute requires min_size and max_size to be integers satisfying 1 <= min_size <= max_size <= 10."
  }
}
```

Placing related attributes in the same object lets you validate rules between them right at the input interface. Keep conditions readable; if a validation becomes overly long, split intermediate calculations into locals or use preconditions where appropriate.

## 8. Protecting Sensitive Inputs

Some input variables may contain passwords, tokens, or sensitive data. Mark `sensitive = true` so Terraform masks values in certain messages and CLI outputs:

```hcl
variable "database_password" {
  description = "Application database account password"
  type        = string
  sensitive   = true
  nullable    = false
}
```

`sensitive` is a display handling label, not an encryption mechanism. Sensitive values can still be stored in Terraform state or appear in logging systems if other processes record them. Therefore:

- Do not put real secrets in `default` or committed `.tf` files.
- Do not commit `.tfvars` files containing secrets; add actual variable files to `.gitignore` as needed.
- Use a secret manager or CI/CD credential injection mechanism to supply values at runtime.
- Restrict state read permissions, enable backend encryption, and protect state backups.
- Avoid passing secrets directly on the command line if shell history or logs might record them.
- Do not put sensitive values into outputs, resource names, tags, or error messages.

If a sensitive value must be exported, the corresponding output must also be marked `sensitive = true`; however, that still does not replace state protection and access control.

## 9. Avoiding Interfaces with Too Many Switches

As modules evolve, authors may add a variable for every provider attribute. This creates a large interface with many combinations where it is hard to tell which choices are compatible. Consider these principles:

1. **Expose decisions, keep internals hidden:** only create variables for decisions callers genuinely need to control.
2. **Use meaningful presets:** for instance, `environment = "dev"` or `"prod"` can select a pre-tested set of settings.
3. **Group attributes by domain:** use objects like `network`, `compute`, or `backup` instead of dozens of scattered variables.
4. **Constrain choices:** use allowlists, ranges, and validations for values with clear valid domains.
5. **Keep defaults consistent:** a default must make sense and not change unexpectedly across module versions.
6. **Do not use `any` to dodge design:** overly broad types delay errors until the point where values are used.
7. **Avoid overlapping variables:** do not create two variables that can both control the same attribute without a clear precedence rule.

For example, instead of creating `enable_public_ip`, `enable_public_subnet`, `enable_nat`, and `enable_private_route`, design an intent-based choice supported by the module, such as `network_exposure = "private"` or `"public"`, then implement the related details inside the module. Only use a composite variable when the attributes genuinely form a unified decision and the remaining values can be derived safely.

## 10. Complete Input Interface Design Example

The example below illustrates an input interface for a service. Callers decide the environment, name, network, compute capacity, and tags. Values with defaults are chosen for a lab environment; critical values without defaults must be passed explicitly.

```hcl
terraform {
  required_version = ">= 1.3.0"
}

variable "service_name" {
  description = "Short service name, used in resource names"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.service_name)) >= 3 && length(trimspace(var.service_name)) <= 30
    error_message = "service_name must be 3 to 30 characters long after trimming leading and trailing whitespace."
  }
}

variable "environment" {
  description = "Deployment environment: dev, test, or prod"
  type        = string
  default     = "dev"
  nullable    = false

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment only accepts dev, test, or prod."
  }
}

variable "network" {
  description = "Service network configuration"
  type = object({
    vpc_cidr             = string
    private_subnet_cidrs = list(string)
    availability_zones   = list(string)
  })
  nullable = false

  validation {
    condition = (
      can(cidrhost(var.network.vpc_cidr, 0)) &&
      length(var.network.private_subnet_cidrs) > 0 &&
      length(var.network.private_subnet_cidrs) == length(var.network.availability_zones) &&
      alltrue([for cidr in var.network.private_subnet_cidrs : can(cidrhost(cidr, 0))])
    )
    error_message = "network requires a valid VPC CIDR, at least one valid private subnet CIDR, and the number of subnets must equal the number of availability zones."
  }
}

variable "compute" {
  description = "Service deployment sizing"
  type = object({
    instance_type = optional(string, "t3.small")
    min_size      = optional(number, 1)
    max_size      = optional(number, 3)
    public_ip     = optional(bool, false)
  })
  default  = {}
  nullable = false

  validation {
    condition = (
      contains(["t3.small", "t3.medium", "t3.large"], var.compute.instance_type) &&
      var.compute.min_size >= 1 &&
      var.compute.max_size <= 10 &&
      var.compute.min_size <= var.compute.max_size &&
      floor(var.compute.min_size) == var.compute.min_size &&
      floor(var.compute.max_size) == var.compute.max_size
    )
    error_message = "compute must use a supported instance type and min_size/max_size must be integers satisfying 1 <= min_size <= max_size <= 10."
  }
}

variable "resource_tags" {
  description = "Additional tags for resources; default tags are added automatically by the module"
  type        = map(string)
  default     = {}
  nullable    = false
}

locals {
  service_slug = lower(replace(trimspace(var.service_name), " ", "-"))

  default_tags = {
    Service     = local.service_slug
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  effective_tags = merge(local.default_tags, var.resource_tags)
}

output "service_input_summary" {
  value = {
    name             = local.service_slug
    environment      = var.environment
    instance_type    = var.compute.instance_type
    min_size         = var.compute.min_size
    max_size         = var.compute.max_size
    private_subnets  = length(var.network.private_subnet_cidrs)
    availability_zones = var.network.availability_zones
    tags             = local.effective_tags
  }
}
```

This interface has several notable traits:

- `service_name` is a required input because the service name is part of the deployment identity.
- `environment` has a default of `dev` and an allowlist of three environments.
- `network` is a required object because the VPC and subnets must be chosen per real environment.
- `compute` has clear defaults; callers only need to override the options they want to change.
- `resource_tags` defaults to an empty map; the module always adds baseline tags.
- Validation checks structure and limits before values are used.

In a real deployment module, also verify platform-dependent rules such as whether subnets belong to the selected VPC, CIDRs do not overlap, availability zones exist in the target region, and instance types are available in that zone. Type constraints and variable validations can only check what is evaluable from inputs; conditions depending on APIs or real resources must be checked during `plan`, via `precondition`, or in deployment procedures.

## 11. How Callers Supply Inputs

A variable interface should be easy to use from multiple contexts: local workstations, a root module calling a child module, and CI/CD pipelines. Common value sources:

- `terraform.tfvars` or `*.auto.tfvars` files for per-environment configuration.
- `-var` or `-var-file` flags when running Terraform.
- Environment variables prefixed with `TF_VAR_`.
- `module` block arguments when a root module passes values to a child module.

Example `terraform.tfvars` file without secrets:

```hcl
service_name = "orders-api"
environment  = "test"

network = {
  vpc_cidr = "10.50.0.0/16"
  private_subnet_cidrs = [
    "10.50.1.0/24",
    "10.50.2.0/24",
  ]
  availability_zones = [
    "ap-southeast-1a",
    "ap-southeast-1b",
  ]
}

compute = {
  instance_type = "t3.medium"
  min_size      = 2
  max_size      = 4
}

resource_tags = {
  Owner = "platform-team"
  Cost  = "training"
}
```

The root module can pass inputs to the child module explicitly:

```hcl
module "service" {
  source = "./modules/service"

  service_name = var.service_name
  environment  = var.environment
  network      = var.network
  compute      = var.compute
  resource_tags = var.resource_tags
}
```

Keeping variable passing explicit helps reviewers see what data enters the child module. Avoid passing an entire large object unchecked if the child module only needs a small portion of the configuration.

## 12. Validating the Interface Before Use

After declaring variables, check from static configuration up to the plan:

1. Run `terraform fmt` to standardize HCL formatting.
2. Run `terraform init` to initialize the root module and download required modules/providers.
3. Run `terraform validate` to check configuration syntax and validity.
4. Run `terraform plan` with the variable file of the intended environment.
5. Read validation messages and inspect the values fed into resources.
6. Intentionally test a few boundary inputs in a safe environment to confirm error messages are helpful.

Example:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -var-file="terraform.tfvars"
```

Do not use `terraform apply` merely to test an input interface. A plan can reveal the values and expected changes without making infrastructure modifications. If you need to test apply, use a separate lab environment and follow its approval process.

## 13. Common Design Mistakes

| Issue | Consequence | Improvement |
| --- | --- | --- |
| Generic or abbreviated variable names | Callers must read source code to understand meaning | Name according to content, adding units to the name when needed. |
| Missing description | Unclear format, unit, or limits | Describe the purpose and input rules. |
| Using `any` for most variables | Type errors only appear where values are used | Declare specific type constraints. |
| Too many scattered related variables | Interface becomes long and tedious to pass | Group related attributes into an object. |
| Objects too large and deeply nested | Callers struggle to locate the right attribute | Split objects along meaningful configuration domains. |
| Defaults for accounts or secrets | Risk of deploying to the wrong environment or using shared credentials | Require explicit passing through an appropriate mechanism. |
| No validation | Invalid values propagate deep into plan or provider | Validate allowlists, ranges, formats, and attribute relationships. |
| Treating `sensitive = true` as encryption | State or logs can still contain sensitive data | Protect state, secret stores, and access permissions. |
| Multiple variables controlling one attribute | Behavior depends on confusing precedence rules | Choose a single source of truth and document overrides clearly. |
| Every provider detail is exposed | Module becomes hard to upgrade and creates too many combinations | Expose choices at the level of user intent. |

## 14. Practice Exercise

Design an input variable interface for a module deploying an internal service. Callers need to select the service name and environment; supply the VPC CIDR and subnets; optionally size compute; and pass additional tags.

Complete these tasks:

1. Declare `service_name` as a required string and write a description specifying expected length and format.
2. Declare `environment` with default `dev` and validation allowing only `dev`, `test`, `prod`.
3. Group network attributes in a `network` object; use lists for subnet CIDRs and availability zones.
4. Group compute configuration in an object; use optional attributes to set default instance type and counts.
5. Add validation for CIDRs, subnet count, and min/max instance bounds.
6. Declare `resource_tags` as `map(string)` with default `{}`.
7. Add an illustrative secret variable with `sensitive = true` and explain why state still needs protection.
8. Create a template variable file without real secrets so others can understand how to call the module.
9. Run `terraform fmt -check`, `terraform validate`, and `terraform plan`; record the error message when intentionally passing an invalid environment.

Evaluate the design by asking someone else to read only the variable declarations and template variable file. If they can identify required values, defaults, and valid options without reading the resource implementation, the interface successfully communicates most of the contract.

## Self-Check

- Why are input variables considered the interface of a module?
- What information should a good description provide?
- When should a default be set and when should callers be required to pass a value?
- Why can objects help reduce the number of scattered variables?
- How does `optional(...)` help design object inputs?
- How does `validation` differ from only declaring `type`?
- At what level does `sensitive = true` protect values, and what does it not protect?
- Why shouldn't a module expose every provider attribute?
- What steps help verify an input interface before applying?
