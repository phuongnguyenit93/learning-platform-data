# Declaring Variables with type, description, and default

Input variables allow a Terraform configuration to accept values from outside the module. As a result, the same codebase can be deployed across multiple environments with different regions, machine sizes, instance counts, or resource names without editing resources directly. When declaring a variable, three commonly used attributes are `type`, `description`, and `default`: they define the accepted data type, explain the purpose of the input, and determine whether the caller is required to provide it.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, input variables are part of how configurations are packaged into reusable modules. Clear declarations help module users understand what data to pass, reduce data type errors, and enable a controlled `plan/apply` workflow across environments.

## 1. Basic Structure of a Variable Block

An input variable is declared using a `variable` block in a `.tf` file. For example:

```hcl
variable "region" {
  type        = string
  description = "Region where resources will be deployed"
  default     = "ap-southeast-1"
}
```

This block has four parts to recognize:

- `variable "region"` declares an input variable named `region`. The variable name is used when referencing it in the configuration and when passing values from outside.
- `type` specifies the data type or type constraint that the input value must satisfy.
- `description` describes the meaning, unit, scope, or usage of the variable. This serves as documentation for module users.
- `default` provides a default value when the caller does not pass another value. If this attribute is omitted, the variable is required to have a value when Terraform needs to evaluate the configuration.

The `type`, `description`, and `default` attributes do not play the same role. `type` helps Terraform validate and convert types when possible; `description` helps humans understand the input contract; `default` determines the behavior when no value is passed in.

Variable names should accurately describe their content, using lowercase letters and underscores for readability, such as `instance_count`, `environment`, `subnet_ids`. Avoid generic names like `value`, `input1`, or `setting` unless there is explanatory context.

## 2. Declaring type to Control Input Data

A type constraint indicates what data type Terraform expects. Explicitly declaring the type helps catch errors early and clarifies how module callers must provide data.

### 2.1. Primitive Types

Terraform has three commonly used primitive types:

| Type | Data | Example |
|---|---|---|
| `string` | Character string | `"production"`, `"ap-southeast-1"` |
| `number` | Integer or decimal number | `2`, `0.75`, `1024` |
| `bool` | Boolean value | `true`, `false` |

Declaration examples:

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment name"
  default     = "development"
}

variable "instance_count" {
  type        = number
  description = "Number of application instances"
  default     = 2
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether monitoring resources should be enabled"
  default     = true
}
```

When referencing a variable in a configuration, use the `var.` prefix followed by the variable name:

```hcl
resource "example_instance" "app" {
  count = var.instance_count

  # Other attributes depend on the specific provider.
}
```

In this example, `var.instance_count` is an input value of the module. Terraform uses it to determine the number of instances to manage. `example_instance` is only an illustrative name, not a resource type of a specific provider.

### 2.2. Collection Types: list, set, and map

Collections hold multiple elements. The element type is placed inside the parentheses of the type constraint.

| Type | Characteristics | Example |
|---|---|---|
| `list(string)` | Ordered list, elements of the same type | `["web", "api"]` |
| `set(string)` | Set of unique elements, order-independent | `["web", "api"]` |
| `map(string)` | Collection of key-value pairs, all values of the same type | `{ owner = "platform", env = "dev" }` |

Examples:

```hcl
variable "availability_zones" {
  type        = list(string)
  description = "Availability zones used by the deployment"
  default     = ["ap-southeast-1a", "ap-southeast-1b"]
}

variable "allowed_cidrs" {
  type        = set(string)
  description = "Unique CIDR ranges allowed to access the service"
  default     = ["10.10.0.0/16", "10.20.0.0/16"]
}

variable "common_tags" {
  type        = map(string)
  description = "Tags applied to resources managed by this module"
  default = {
    managed_by = "terraform"
    team       = "platform"
  }
}
```

Use `list` when element order matters or access by index is needed. Use `set` when only a set of unique values is needed. Use `map` when looking up by key is needed, such as tag groups or per-environment configurations.

### 2.3. Structural Types: object and tuple

`object` describes a value consisting of multiple named attributes, each with its own type. `tuple` describes a positional sequence of elements, where each position can have a different type.

Object example:

```hcl
variable "network" {
  type = object({
    name       = string
    cidr_block = string
    public     = bool
  })

  description = "Network settings used by this module"

  default = {
    name       = "app-network"
    cidr_block = "10.30.0.0/16"
    public     = false
  }
}
```

The value passed to `network` must have the attributes declared in the object type with corresponding types. When used, individual attributes can be accessed using expressions such as `var.network.cidr_block`.

Tuple example:

```hcl
variable "service_ports" {
  type        = tuple([string, number, bool])
  description = "Service name, port number, and whether TLS is enabled"
  default     = ["https", 443, true]
}
```

A tuple is suitable for a structure with a fixed number of elements and fixed types at each position. In typical infrastructure configurations, `object` is usually more readable when values have distinct meanings and need to be accessed by attribute name.

### 2.4. The any Type

`any` is a placeholder in a type constraint, allowing Terraform to infer a suitable type from the actual value. It is useful when a module genuinely needs to accept data whose structure is unknown in advance, such as an intermediary module forwarding values to another module.

```hcl
variable "custom_settings" {
  type        = any
  description = "Custom settings forwarded to a downstream module"
}
```

Do not use `any` just to avoid thinking about data types. If the input structure is known, declare `object`, `map`, `list`, or a specific type. Clear type constraints help users understand the input contract and allow Terraform to catch errors earlier.

## 3. Writing Helpful descriptions for Module Users

`description` is a text string explaining the meaning of a variable. Terraform can display this description in auto-generated documentation or module management interfaces. A good description helps users understand both the content and the expectations for the input value.

Example of an unclear description:

```hcl
variable "size" {
  type        = string
  description = "Size"
}
```

A better description:

```hcl
variable "instance_size" {
  type        = string
  description = "Instance size supported by the selected compute provider, such as a small or medium profile."
}
```

When writing a description, answer the relevant questions:

- Which component or decision does the variable represent?
- Does the value use a name, ID, CIDR, count, or what unit of measurement?
- Are there any limits or naming conventions for the value?
- Which environment, region, or resource group does the variable apply to?
- Are there recommended values for development or production environments?

Avoid putting secrets, tokens, or real environment data into `description`. This is documentation that may appear in module docs, logs, or shared interfaces.

## 4. Using default to Determine Required vs. Optional Variables

`default` specifies the value Terraform uses when the caller does not provide a value for the variable.

### 4.1. Variables Without default Are Required

```hcl
variable "project_id" {
  type        = string
  description = "Identifier of the target project"
}
```

Because there is no `default`, the module caller must pass `project_id`. If the value is missing, Terraform will prompt for interactive input in certain contexts or report an error when running non-interactively, such as in a pipeline.

Required variables are suitable for information that the module cannot safely decide on its own, such as a target account or project ID, an approved network CIDR, or a deployment environment name.

### 4.2. Variables With default Are Optional

```hcl
variable "instance_count" {
  type        = number
  description = "Desired number of application instances"
  default     = 2
}
```

If the caller does not pass `instance_count`, Terraform uses the value `2`. The caller can still pass a different value to adjust the instance count per environment.

Default values should be reasonable, easy to understand, and safe for common use cases. Do not set defaults that could incur high costs, widen access permissions, or cause unexpected infrastructure changes.

### 4.3. The Data Type of default Must Match type

The default value must satisfy the type constraint. The following example is invalid because `default` is a string while the variable expects a number:

```hcl
variable "instance_count" {
  type        = number
  description = "Number of instances"
  default     = "two"
}
```

Fix it with a numeric value:

```hcl
variable "instance_count" {
  type        = number
  description = "Number of instances"
  default     = 2
}
```

Terraform can automatically convert some compatible values, but you should not rely on implicit conversion when designing a module interface. Pass the exact data type and use meaningful values.

The `default` value must be a constant expression that can be determined when declaring the variable. Do not use values from resources, data sources, or other input variables as defaults. If a value needs to be computed from other data, handle it using a local value or an expression at the point of use.

### 4.4. Using null to Represent an Absent Value

Terraform allows `null` as a value representing the absence of a value. For example:

```hcl
variable "description" {
  type        = string
  description = "Optional description for the resource"
  default     = null
}
```

When a variable has the value `null`, an attribute assigned from the variable may be treated by Terraform as unset, depending on where it is used. Only use this approach when the resource or module receiving that value behaves appropriately with `null`. If there is no need to distinguish between an empty string and an unprovided value, an explicit default like `""` can be easier to understand.

## 5. Combining type, description, and default in variables.tf

A project can group input variable declarations into a `variables.tf` file. Terraform reads all `.tf` files in the same module as a unified configuration; filenames are only an organizational convention and do not determine execution order.

Example of an application deployment module:

```hcl
variable "project_name" {
  type        = string
  description = "Short name used to identify the project resources"
}

variable "environment" {
  type        = string
  description = "Deployment environment, such as development, staging, or production"
  default     = "development"
}

variable "region" {
  type        = string
  description = "Cloud region where the application resources will be created"
  default     = "ap-southeast-1"
}

variable "instance_count" {
  type        = number
  description = "Number of application instances to create"
  default     = 2
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether monitoring resources should be enabled"
  default     = true
}

variable "tags" {
  type        = map(string)
  description = "Common tags applied to supported resources"
  default = {
    managed_by = "terraform"
    component  = "application"
  }
}
```

In this example:

- `project_name` is required because each deployment must identify a specific project.
- `environment` and `region` have defaults so learners can test in a sample environment.
- `instance_count` has type `number`, clearly indicating that it is a quantity.
- `enable_monitoring` uses `bool` to control an on/off toggle.
- `tags` uses `map(string)` to pass string key-value pairs.

When used, variables are referenced via `var.<variable_name>`. For example:

```hcl
locals {
  resource_name = format("%s-%s", var.project_name, var.environment)
  common_tags   = var.tags
}
```

`locals` here only illustrates how to combine input variables in configuration expressions. The values of `project_name`, `environment`, and `tags` are supplied when the module runs.

## 6. Passing Values to Input Variables

Variable declarations define what a module can accept; the module caller or Terraform operator provides specific values. Some common ways to pass them:

**Using a `.tfvars` variable file:**

```hcl
project_name      = "sample-app"
environment       = "staging"
region            = "ap-southeast-1"
instance_count    = 3
enable_monitoring = true
tags = {
  managed_by = "terraform"
  owner      = "platform-team"
}
```

Save environment-specific values in a file such as `staging.tfvars`, then invoke:

```shell
terraform plan -var-file="staging.tfvars"
```

**Passing directly on the command line:**

```shell
terraform plan -var="project_name=sample-app" -var="instance_count=3"
```

**Using environment variables:**

```shell
TF_VAR_project_name="sample-app" terraform plan
```

Protect `.tfvars` files if they contain sensitive values. Do not commit real values to Git; use template files with dummy data or a secret manager appropriate for the environment.

When a child module is called from a parent module, values are passed via arguments inside the `module` block:

```hcl
module "application" {
  source = "./modules/application"

  project_name = var.project_name
  environment  = var.environment
  region       = var.region
}
```

The arguments inside the module block must match the input variable names declared by the child module. If a name is wrong or the data type is incompatible, Terraform will report an error during validation or planning.

## 7. Common Errors When Declaring Variables

| Symptom | Cause | Resolution |
|---|---|---|
| Terraform prompts for variable input when running | Variable has no `default` and no value was passed | Pass via `-var`, `-var-file`, environment variable, or parent module |
| Value has incorrect type | Input value does not satisfy the type constraint | Check the declared type and the type of the passed value |
| Invalid default | Default value is incompatible with `type` | Fix `default` to match the type constraint |
| Variable not found when referenced | Typo in name or missing `var.` prefix | Cross-check the declared name and the reference |
| Child module missing input | Parent module has not passed a required variable | Add the argument in the `module` block or declare a `default` if a reasonable default exists |
| Object missing attribute | Passed value does not match the object type structure | Add the required attributes and check the type of each attribute |
| Default causes unexpected infrastructure changes | Unsafe or environment-inappropriate default value chosen | Use a conservative default or a required variable so the deployer makes an explicit decision |

You can check the formatting and validity of declarations with the commands:

```shell
terraform fmt -recursive
terraform init
terraform validate
```

`terraform validate` helps detect structural and type errors in the configuration after the working directory has been initialized. This command does not replace `terraform plan`, because planning also evaluates input values, state, and information from providers.

## 8. Design Principles for Usable and Maintainable Input Variables

- Declare explicit `type` constraints for most variables to create a stable data contract.
- Write `description` with context, units, and value expectations; avoid generic descriptions.
- Only set `default` when the module has a reasonable default choice. Leave a variable required if the caller needs to decide explicitly.
- Do not put credentials, tokens, or real environment details in defaults.
- Use collection and object types to group related data instead of creating too many separate variables.
- Choose meaningful variable names and maintain consistent naming conventions across the module.
- Pass sensitive values through a secret manager or appropriate authentication mechanism; protect state and plan files.
- Check the configuration with `terraform fmt` and `terraform validate`, then inspect `terraform plan` before applying changes.

## Checklist

- [ ] Each input variable has a name that accurately describes its purpose.
- [ ] `type` reflects the exact data type the module expects.
- [ ] `description` clearly explains the meaning and input requirements.
- [ ] `default` is only set when there is a safe and reasonable default choice.
- [ ] Variables without a default are passed values by the caller.
- [ ] Default values and passed values satisfy the type constraint.
- [ ] Variables are referenced using `var.<variable_name>`.
- [ ] Parent modules pass the correct input names and types to child modules.
- [ ] No secrets are included in defaults, examples, or committed variable files.
- [ ] Configuration passes `terraform fmt` and `terraform validate`.

## References

- [Terraform Language: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform Language: Type Constraints](https://developer.hashicorp.com/terraform/language/expressions/type-constraints)
- [Terraform CLI: validate](https://developer.hashicorp.com/terraform/cli/commands/validate)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
