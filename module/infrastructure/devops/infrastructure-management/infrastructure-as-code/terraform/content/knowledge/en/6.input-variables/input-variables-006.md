# Applying validation to Catch Invalid Input Values

Input variables are the interface through which users supply data to a Terraform configuration or module. Instead of hardcoding environment names, deployment regions, server sizes, or tag lists directly into resources, module authors declare variables and consume their values via `var.<name>` expressions. This organization enables deploying the same configuration across multiple environments while clarifying which data callers must supply and which data the module defaults.

In infrastructure management with Terraform and HCL, variable design must pair data types, descriptions, default values, and validation rules. A well-designed variable interface catches invalid inputs early, restricts undesirable configurations, and makes plans easier to review before changing infrastructure.

## 1. Declaring Input Variables

An input variable is declared with a `variable` block:

```hcl
variable "environment" {
  type        = string
  description = "Application deployment environment"
  default     = "development"
}
```

The variable name is `environment`; throughout the rest of the configuration, its value is accessed via `var.environment`. A `variable` block can reside in any `.tf` file belonging to the same module. Separating declarations into `variables.tf` is a common organizational convention that helps readers locate the input interface faster; Terraform does not require the file to have that name.

Commonly used attributes in a variable block:

| Attribute | Purpose |
|---|---|
| `type` | Constrains the data type of the input value |
| `description` | Explains the meaning, unit, format, and value range |
| `default` | Value used when the caller does not provide the variable |
| `validation` | Sets conditions to check the value |
| `sensitive` | Marks sensitive values to restrict ordinary display |
| `nullable` | Specifies whether the variable accepts `null` |

`description` should be specific enough for callers to know what to pass. For numeric values, state the unit; for strings, describe the format; for lists, state whether order is meaningful. Variable names should follow a consistent convention, typically `snake_case`.

## 2. Required Variables and Default Values

If a variable does not declare a `default`, the module caller must provide a value. This is suitable for essential information that the module cannot safely decide on its own, such as a machine image ID, project name, or network CIDR to deploy into.

```hcl
variable "image_id" {
  type        = string
  description = "Image ID used to create servers"
}
```

If no value is provided for `image_id`, Terraform reports a missing variable when it needs to evaluate the configuration. A variable with `default` allows the caller to omit that input:

```hcl
variable "instance_type" {
  type        = string
  description = "Default server type for the development environment"
  default     = "t3.micro"
}
```

When the caller does not supply `instance_type`, Terraform uses `t3.micro`. If the caller passes another value, the supplied value replaces the default. `default` in a variable block is an input value chosen by the module author; it differs from the default of an argument in a provider schema or the default behavior of the target service.

The `default` value must be statically determined in the variable declaration. Do not reference other variables, resources, or outputs to compute a default value. If a value depends on another input, compute it with `locals`:

```hcl
variable "project_name" {
  type = string
}

locals {
  resource_prefix = "${var.project_name}-app"
}
```

A good default should be safe, easy to understand, and appropriate for common cases. Do not set defaults for sensitive information or environment-dependent values if choosing automatically could create resources in the wrong account, wrong region, or with an insecure configuration.

## 3. Basic Data Types

Terraform uses data types to validate and convert inputs before expressions use them. Basic types include:

| Type | Description | Example |
|---|---|---|
| `string` | Character string | `"production"` |
| `number` | Integer or floating-point number | `3`, `0.75` |
| `bool` | Boolean value | `true`, `false` |

Declaration examples:

```hcl
variable "region" {
  type        = string
  description = "AWS deployment region"
}

variable "replica_count" {
  type        = number
  description = "Number of replicas to create"
  default     = 2
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether enhanced monitoring is enabled"
  default     = true
}
```

Data types help Terraform catch mistakes, such as passing a string to a numeric variable or passing an object to a boolean variable. Terraform can perform some compatible type conversions, such as converting a number to a string in an appropriate context; however, do not rely on implicit conversions as a substitute for declaring exact types and validating data.

## 4. Collection Types: list, set, and map

Collections contain multiple elements. The element type is placed inside the parentheses of the type constraint:

```hcl
variable "availability_zones" {
  type        = list(string)
  description = "List of Availability Zones in priority order"
}

variable "allowed_ports" {
  type        = set(number)
  description = "Set of allowed network ports"
  default     = [80, 443]
}

variable "common_tags" {
  type        = map(string)
  description = "Shared key-value tags"
  default     = {}
}
```

The three commonly used types have different characteristics:

| Type | Characteristics | Use When |
|---|---|---|
| `list(T)` | Ordered, allows duplicate elements | Element order matters or index access is needed |
| `set(T)` | No stable order and removes duplicates | Only a set of unique values is needed |
| `map(T)` | Maps string keys to values of the same type | Lookup by name is needed, such as tags or per-region config |

List elements can be accessed by index, such as `var.availability_zones[0]`; maps are accessed by key, such as `var.common_tags["Owner"]`. Do not rely on the display order of a set. If deployment order matters, choose `list`.

When providing a collection value, all elements must match type `T`. For example, `list(string)` is a list of strings; `map(number)` maps string keys to numeric values.

## 5. Structural Types: object and tuple

Structural types describe fields or positions that have different types. `object` specifies attribute names and corresponding types; `tuple` specifies the type of each element by position.

Example of an object describing a server configuration:

```hcl
variable "server" {
  type = object({
    name          = string
    instance_type = string
    disk_size_gb  = number
    monitoring    = bool
  })

  description = "Application server configuration"
}
```

Passed values must have the declared attributes and type-compatible values:

```hcl
server = {
  name          = "api-dev"
  instance_type = "t3.small"
  disk_size_gb  = 40
  monitoring    = true
}
```

The configuration can then reference `var.server.name`, `var.server.disk_size_gb`, or other attributes. Objects fit well when values have distinct names and meanings, making module calls self-describing.

Tuples fit fixed positional structures:

```hcl
variable "health_check" {
  type        = tuple([string, number, bool])
  description = "Path, check interval, and check enabled flag"
  default     = ["/health", 30, true]
}
```

In the tuple above, the first element is a string, the second is a number, and the third is a bool. When reading, you can use `var.health_check[0]`, `var.health_check[1]`, and `var.health_check[2]`. Because meaning depends on position, tuples are usually less readable than objects when there are many fields.

Object types also support optional attributes via `optional()` in Terraform versions that support this feature. For example:

```hcl
variable "service" {
  type = object({
    name        = string
    port        = optional(number, 8080)
    annotations = optional(map(string), {})
  })
}
```

Here `name` is required; `port` and `annotations` can be omitted and receive default values. Set a matching Terraform version constraint in `required_version` if the module uses this feature.

## 6. The `any` Type and Choosing a Type Constraint

`any` is a placeholder in a type constraint for Terraform to infer a suitable type from the actual value. It is not a dynamic data type that authors should use for every variable. `any` can be useful when a module only forwards a value to a destination accepting flexible structures without reading or transforming the elements inside.

Example:

```hcl
variable "document" {
  type        = any
  description = "Configuration data forwarded as-is"
}

output "encoded_document" {
  value = jsonencode(var.document)
}
```

If the module needs to access `var.document.name`, validate attributes, or apply per-field logic, declare `object({...})` with explicit types. Clear types help Terraform report errors early and help callers understand the required interface.

When choosing a type, ask what the module needs to know about the data. If it only needs a string, use `string`; if it needs a key-value collection, use `map(T)`; if it needs a structure with defined fields, use `object`; only use `any` when that flexibility is genuinely needed.

## 7. Supplying Variables to Root Modules and Child Modules

The root module is the module in the directory where the operator runs Terraform. Root module input values can be supplied through variable files, command-line flags, environment variables, or pipeline mechanisms. Example `terraform.tfvars` file:

```hcl
region      = "ap-southeast-1"
environment = "development"
replica_count = 2
```

A variable file can be passed explicitly with `-var-file`:

```bash
terraform plan -var-file="development.tfvars"
```

Environment variables following the `TF_VAR_<variable_name>` convention can also supply values, such as `TF_VAR_region`. Do not write secrets directly in committed variable files or in commands that may be saved in shell history.

For child modules, the root module passes values through the arguments of the `module` block:

```hcl
module "application" {
  source = "./modules/application"

  name        = var.application_name
  region      = var.region
  environment = var.environment
}
```

The names `name`, `region`, and `environment` must match the variables declared by the child module. Variables in a child module do not automatically inherit variables of the same name from the root module; the root module must pass values explicitly. This creates a module interface that can be read, tested, and reused independently.

## 8. Checking Values with `validation` Blocks

Declaring the right type is not enough to ensure a value satisfies business requirements. For example, a `string` can still be an empty string, an invalid environment name, or a malformed CIDR. A `validation` block sets conditions on the variable value and reports an error when the condition fails.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment"

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}
```

`condition` must return a boolean value. If the condition is `false`, Terraform reports an error with `error_message`. The message should state the expected values or how to fix it so callers can resolve the issue without guessing.

### Validating Strings

You can validate non-empty strings, length, and format:

```hcl
variable "project_name" {
  type        = string
  description = "Project name used as a resource prefix"

  validation {
    condition     = length(trimspace(var.project_name)) >= 3
    error_message = "project_name must have at least 3 characters excluding leading and trailing whitespace."
  }

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.project_name))
    error_message = "project_name must be 3 to 20 characters, start with a lowercase letter, and contain only lowercase letters, numbers, or hyphens."
  }
}
```

`trimspace()` removes leading and trailing whitespace before measuring length. `regex()` checks a regular expression; `can()` converts expression evaluation errors into a boolean result so the validation condition can report a friendly error.

### Validating Numbers

```hcl
variable "replica_count" {
  type        = number
  description = "Number of service replicas"
  default     = 2

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10
    error_message = "replica_count must be between 1 and 10."
  }
}
```

Conditions can combine multiple comparisons with `&&` or `||`. If an integer is required, you can also check `var.replica_count == floor(var.replica_count)`.

### Validating Collections

```hcl
variable "availability_zones" {
  type        = list(string)
  description = "Availability Zones used for the system"

  validation {
    condition     = length(var.availability_zones) >= 2
    error_message = "At least two Availability Zones must be provided."
  }

  validation {
    condition     = length(var.availability_zones) == length(toset(var.availability_zones))
    error_message = "availability_zones must not contain duplicate elements."
  }
}
```

For `list`, you can check element count, duplicate elements, or allowed value sets. If order does not matter and duplicates are disallowed, consider declaring `set(string)` from the start.

### Validating Network Formats

```hcl
variable "network_cidr" {
  type        = string
  description = "IPv4 CIDR range of the network"

  validation {
    condition     = can(cidrnetmask(var.network_cidr))
    error_message = "network_cidr must be a valid IPv4 CIDR range."
  }
}
```

`cidrnetmask()` converts an IPv4 CIDR into a subnet mask; `can()` makes the condition return `false` when the string is not a valid IPv4 CIDR. Syntax validation does not replace verifying whether the network range fits the architecture, does not overlap with other networks, and is supported by the target platform.

## 9. Combining Data Types and Validation for Objects

For configurations with multiple related attributes, objects group them into a structured input. Validation can check attributes or relationships between fields inside the object:

```hcl
variable "service" {
  type = object({
    name        = string
    port        = number
    min_replicas = number
    max_replicas = number
  })

  description = "Service deployment configuration"

  validation {
    condition     = var.service.port >= 1 && var.service.port <= 65535
    error_message = "service.port must be within the valid TCP/UDP port range from 1 to 65535."
  }

  validation {
    condition     = var.service.min_replicas >= 1 && var.service.max_replicas >= var.service.min_replicas
    error_message = "max_replicas must be greater than or equal to min_replicas, and min_replicas must be at least 1."
  }
}
```

When validation covers multiple conditions, split them into separate blocks if they test independent rules. This lets error messages pinpoint the issue. For expressions that might fail, such as accessing optional attributes or parsing strings, use `can()` or `try()` appropriately to avoid unexpected evaluation errors.

## 10. Distinguishing Variable Validation from Other Checks

Terraform has multiple checking mechanisms, each tied to a different stage and target:

| Mechanism | Scope | Purpose |
|---|---|---|
| `variable` `validation` | Module input values | Reject invalid input data |
| `precondition` | Resources, data sources, or outputs supporting conditions | Verify assumptions before executing or exposing values |
| `postcondition` | Resources or data sources supporting conditions | Verify attributes after reading or creating an object |
| `check` block | Conditions to monitor in the configuration | Evaluate assertions; warns when failing instead of blocking plan/apply like validation |

For example, the `network_cidr` variable can verify that the string is a valid CIDR. However, if a subnet must reside inside a specific VPC, that condition may depend on attributes of a resource or data source. In that case, a precondition may be more suitable because it checks the relationship where the resource is declared.

Do not use variable validation to try checking external state that the variable does not represent. Place each rule at the layer that has sufficient information and makes sense at check time.

## 11. `sensitive`, `nullable`, and Safe Input Data

Variables containing tokens, passwords, or data that should not be displayed publicly can be marked `sensitive = true`:

```hcl
variable "database_password" {
  type        = string
  description = "Password for the application database account"
  sensitive   = true
}
```

Terraform will restrict displaying sensitive values in certain CLI outputs and messages. However, `sensitive` does not encrypt values and does not prevent them from being stored in state or plans. Therefore, protect the backend, state files, plan artifacts, and logs; supply secrets from a secret manager or workload identity; and do not commit secrets in `.tfvars`.

The `nullable` attribute controls whether a variable accepts `null`. By default, variables allow `null`. You can set `nullable = false` to require a non-null value:

```hcl
variable "deployment_region" {
  type        = string
  description = "Deployment region, cannot be null"
  nullable    = false
}
```

`nullable = false` only prevents `null`; it does not automatically reject empty strings or whitespace-only strings. If those values are invalid, add a validation such as `length(trimspace(var.deployment_region)) > 0`.

For secrets, avoid setting defaults. Required variables ensure operators or pipelines supply secrets from controlled sources. Do not print sensitive variables via outputs for debugging convenience; if verification is needed, check only presence or masked status.

## 12. Complete Example: Service Deployment Module

The example below combines basic variables, collections, objects, default values, and validation. File `variables.tf`:

```hcl
variable "project_name" {
  type        = string
  description = "Project name used as a resource prefix"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.project_name))
    error_message = "project_name must be 3 to 20 characters, start with a lowercase letter, and contain only lowercase letters, numbers, or hyphens."
  }
}

variable "environment" {
  type        = string
  description = "Deployment environment"

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}

variable "service_config" {
  type = object({
    port         = number
    replica_count = number
    monitoring   = optional(bool, true)
  })

  description = "Service port and replica count configuration"

  validation {
    condition     = var.service_config.port >= 1 && var.service_config.port <= 65535
    error_message = "service_config.port must be between 1 and 65535."
  }

  validation {
    condition     = var.service_config.replica_count >= 1 && var.service_config.replica_count <= 10
    error_message = "service_config.replica_count must be between 1 and 10."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags attached to resources"
  default     = {}
}
```

File `main.tf` can use the variables as follows:

```hcl
locals {
  service_name = "${var.project_name}-${var.environment}"

  common_tags = merge(var.tags, {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}

output "service_summary" {
  description = "Normalized service configuration summary"
  value = {
    name           = local.service_name
    port           = var.service_config.port
    replica_count  = var.service_config.replica_count
    monitoring     = var.service_config.monitoring
    tags           = local.common_tags
  }
}
```

A `development.tfvars` variable file:

```hcl
project_name = "catalog"
environment = "development"

service_config = {
  port          = 8080
  replica_count = 2
}

tags = {
  Owner = "platform-team"
}
```

In this example, `monitoring` is omitted and receives the default value `true`; `tags` is partially provided and merged with standard tags in `locals`. If `replica_count` is `0` or `environment` is `test`, validation reports an error before deployment. When using this example in a real module, set `required_version` compatible with object `optional()` attributes.

## 13. Testing and Using Variables in the Workflow

A basic input verification workflow can be performed as follows:

```bash
# Standardize HCL formatting
terraform fmt -recursive

# Check configuration syntax and structure
terraform validate

# Plan with the development environment variable set
terraform plan -var-file="development.tfvars"
```

`terraform validate` checks configuration validity within an initialized context. When variable values are supplied, validation conditions are evaluated once Terraform has enough information; some expressions depending on values only known after apply may be checked later. `terraform plan` shows how input values affect resources and lets you review changes before applying.

When testing a module, include both valid and invalid cases for each key rule. Test boundary values such as minimum and maximum numbers, empty strings, duplicate elements, and object structures missing attributes. You can use Terraform tests or module testing pipelines to automate these cases; error messages must be clear enough for users to know how to fix their inputs.

## 14. Common Errors and Resolutions

| Error or Situation | Common Cause | Resolution |
|---|---|---|
| No value for required variable | Variable has no default and was not supplied a value | Pass the variable via variable file, CLI, environment, or module call |
| Invalid value for input variable | Value does not match type or failed validation | Read the error message, check type constraints and conditions |
| Incorrect attribute value type | Collection or object value has an element with the wrong type | Check the structure and type of each field or element |
| Empty string value is still accepted | Only `nullable = false` was declared | Add a validation checking `trimspace()` and length |
| Child module missing variable | Root module did not pass the required argument | Add the value in the `module` block or declare a suitable default in the child module |
| Sensitive variable appears in logs/state | Marked sensitive without protecting storage and logs | Use a secret manager, restrict permissions, and protect state/plans |
| Validation is confusing or fails unexpectedly | Complex condition with unhandled function errors | Split rules into multiple blocks and use `can()`/`try()` where appropriate |

When designing a module interface, choose the most specific types possible, use defaults for choices that truly have standard values, keep core inputs required, and write validations for business rules. Variable descriptions must clearly state meanings and limits; secrets must come from secure sources; all input changes should be inspected through a plan. These practices help Terraform deploy infrastructure consistently and reduce misconfiguration errors.
