# Distinguishing string, number, bool, and null Values

## Objectives

HCL (HashiCorp Configuration Language) is the declarative language Terraform uses to describe infrastructure configurations. Every value in HCL has a data type. The data type tells Terraform whether a value is text, a number, or a true/false state, which determines which operations and conversions are valid.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. Choosing the right data types in your configuration and input variables helps Terraform interpret values consistently and reduces errors when planning or applying changes.

After completing this lesson, you will be able to:

- Recognize `string`, `number`, `bool`, and `null` values in HCL.
- Distinguish quoted values from unquoted literals.
- Declare Terraform variables with appropriate type constraints.
- Explain how `null` represents the absence of a value.
- Use `tostring`, `tonumber`, and `tobool` when explicit type conversion is needed.
- Inspect types and values using `terraform console`.

## Four Forms of Values to Distinguish

In Terraform, `string`, `number`, and `bool` are the three primitive types. `null` is a special value representing the absence of a value; it is not a fourth primitive type. The following table summarizes how they are written and used:

| Form | Syntax in HCL | Example | Meaning |
|---|---|---|---|
| `string` | Enclosed in double quotes | `"web-api"`, `"8080"` | Text or character sequence |
| `number` | Written directly as a number without quotes | `3`, `0`, `3.14`, `-2` | Numeric value used for calculations or count settings |
| `bool` | Lowercase literal `true` or `false` | `true`, `false` | Logical true or false value |
| `null` | Unquoted literal `null` | `null` | No value provided; commonly used to omit an optional attribute |

Simply adding or removing quotes can completely change the meaning of a value:

```hcl
service_name = "billing-api" # string
replica_count = 3             # number
monitoring_enabled = true     # bool
description = null            # absent value

port_as_text = "8080"         # string, not number
enabled_as_text = "true"      # string, not bool
null_as_text = "null"         # four-character string, not null
```

Verify data types according to their intended use. A network port might be represented as the number `8080` when used in arithmetic, or as the string `"8080"` when an interface or API requires text. Do not choose a type based solely on how the value looks.

## String: Text Data

The `string` type represents text such as service names, deployment regions, labels, paths, descriptions, or identifiers. Strings in HCL are enclosed in double quotes:

```hcl
service_name = "orders-api"
environment = "staging"
region = "ap-southeast-1"
description = "Order processing API"
```

You can write multi-line strings using heredoc syntax:

```hcl
user_data = <<-EOT
  #!/bin/sh
  echo "Starting service"
  echo "Environment: staging"
EOT
```

Heredocs are useful when content is long or needs to preserve line structure. For short strings, double quotes keep the configuration concise and readable.

Terraform supports template strings to insert expressions into a string. Expressions are placed inside `${...}`:

```hcl
locals {
  service_name = "orders-api"
  environment  = "staging"
  resource_tag = "${local.service_name}-${local.environment}"
}
```

The value of `local.resource_tag` is `orders-api-staging`. When interpolating a number or boolean into a template, Terraform converts that value into a string to build the text output. If you need type conversion elsewhere in an expression, use the corresponding conversion function to make your intent explicit.

Things to keep in mind when working with strings:

- An empty string `""` is still a zero-length string, not `null`.
- Strings are case-sensitive in many comparisons and text operations.
- If a string contains double quotes or special characters, use appropriate escape sequences such as `\"` to represent a double quote inside a string.
- Do not place secrets directly in HCL or committed `.tfvars` files. Use your deployment environment's secret management mechanism.

## Number: Numeric Data

The `number` type is used for counts, capacities, durations, ports, or values needing arithmetic. HCL does not separate integer and floating-point types; both belong to `number`:

```hcl
replica_count = 3
disk_size_gb = 50
cpu_limit = 2.5
retry_delay_seconds = 0
temperature_offset = -1.25
```

You can use arithmetic operations in Terraform expressions:

```hcl
locals {
  total_replicas = 2 + 3
  disk_size_mb   = 20 * 1024
  remaining      = 10 - 4
  average_load   = 7 / 2
}
```

The results are `5`, `20480`, `6`, and `3.5`, respectively. Common arithmetic operators include `+`, `-`, `*`, `/`, and `%` (modulo). When writing complex expressions, use parentheses to clarify order of evaluation.

Do not put numbers inside double quotes if the variable or attribute expects `number`:

```hcl
replica_count = 3     # number
replica_count = "3"   # string
```

The two values look similar when displayed, but they have different types. If you need to compute `replica_count + 1`, the value must be handled as a number. If an input arrives as text, convert it intentionally and verify that the string actually represents a valid number.

## Bool: True or False Values

The `bool` type has only two literals: `true` and `false`, written in lowercase without quotes. Booleans fit on/off flags such as enabling monitoring, allowing access, or enabling backups:

```hcl
enable_monitoring = true
public_access = false
backup_enabled = true
```

Common logical operators:

| Operator | Meaning | Example |
|---|---|---|
| `&&` | AND: both expressions must be true | `var.environment == "prod" && var.enable_backup` |
| `||` | OR: at least one expression is true | `var.is_test || var.allow_maintenance` |
| `!` | NOT: negates a boolean value | `!var.public_access` |

Example using `bool` in an expression:

```hcl
variable "enable_backup" {
  description = "Whether to enable backups for this environment."
  type        = bool
  default     = true
}

variable "environment" {
  description = "Deployment environment name."
  type        = string
  default     = "staging"
}

locals {
  backup_policy = var.enable_backup && var.environment == "prod"
}
```

In this example, the backup policy is enabled only when `enable_backup` is `true` and the environment is `prod`. `"true"` is a string, not a bool; avoid using strings in place of logical literals if an attribute expects a boolean type.

## Null: Representing the Absence of a Value

`null` is a special literal indicating that no value is provided. When assigning `null` to an optional argument on a resource or module, Terraform generally treats it as if the argument were omitted and lets the provider or module apply its default behavior.

For example, a module might accept an optional description:

```hcl
variable "description" {
  description = "Optional description for the resource."
  type        = string
  default     = null
}

resource "example_resource" "service" {
  # Other required attributes are declared here.
  description = var.description
}
```

`example_resource` is merely an illustrative name for a resource with an optional `description` attribute; replace it with an actual resource and provider in practice. If the caller does not pass a description, `var.description` is `null`, so the optional argument is treated as unset. If the attribute is required, passing `null` can make the configuration invalid or cause the operation to fail.

You can also check for `null` before selecting a fallback value:

```hcl
locals {
  description = var.description == null ? "No description provided" : var.description
}
```

The conditional expression uses `? :`. If `var.description` is `null`, the local gets the default string; if a description is present, the local keeps the user-provided string.

Distinguish the following cases:

| Value | Meaning |
|---|---|
| `null` | No value provided |
| `""` | An empty string is provided |
| `0` | Numeric value of zero |
| `false` | Logical false value |
| `"null"` | String containing the text `null` |

These values cannot be substituted for one another arbitrarily. For example, `false` can be an intentional configuration choice to disable a feature, whereas `null` typically indicates the caller made no choice and lets the receiving component decide how to handle it.

## Declaring Data Types for Input Variables

In Terraform, the `type` of an input variable is a type constraint. It specifies the type that an input value must satisfy. Declaring types helps catch mismatched data early and clarifies the module's interface.

Create a `variables.tf` file:

```hcl
variable "service_name" {
  description = "Name of the service to configure."
  type        = string
  default     = "orders-api"
}

variable "replica_count" {
  description = "Number of replicas to deploy."
  type        = number
  default     = 3

  validation {
    condition     = var.replica_count >= 1 && floor(var.replica_count) == var.replica_count
    error_message = "replica_count must be an integer greater than or equal to 1."
  }
}

variable "enable_monitoring" {
  description = "Whether to enable monitoring."
  type        = bool
  default     = true
}

variable "description" {
  description = "Optional service description."
  type        = string
  default     = null
}
```

In the example:

- `service_name` accepts a string and defaults to `orders-api`.
- `replica_count` accepts a number. The `validation` block adds a business rule: the replica count must be an integer and at least one.
- `enable_monitoring` accepts a bool representing the monitoring on/off state.
- `description` accepts a string or `null`; the default of `null` allows callers to omit the description.

Variables can be overridden using a `terraform.tfvars` file:

```hcl
service_name       = "catalog-api"
replica_count      = 4
enable_monitoring  = false
description        = null
```

The values in this file have types `string`, `number`, `bool`, and `null`, respectively. In real projects, manage variable files per environment and review their contents before committing; never put passwords, tokens, or private keys into shared files.

If an invalid value is passed, the type constraint or validation reports an error. For example, `replica_count = "many"` cannot be converted to a number; `enable_monitoring = "sometimes"` cannot be converted to a bool; `replica_count = 2.5` fails the integer check in validation. Error messages help identify which variable and rule need fixing.

## Converting Between Primitive Types

Terraform can automatically convert certain primitive values in contexts with a clear target type, such as assigning an input to a variable with a type constraint. However, not every value can be converted, and relying on implicit conversions can make a configuration's intent harder to read.

When explicit conversion is needed, use these functions:

| Function | Converts to | Example | Result |
|---|---|---|---|
| `tostring(value)` | `string` | `tostring(42)` | `"42"` |
| `tonumber(value)` | `number` | `tonumber("3.5")` | `3.5` |
| `tobool(value)` | `bool` | `tobool("false")` | `false` |

Example in `locals`:

```hcl
locals {
  replica_count_text = tostring(3)
  parsed_disk_size   = tonumber("50")
  monitoring_flag    = tobool("true")
}
```

These functions require convertible inputs. `tonumber("fifty")` or `tobool("enabled")` will fail because the strings do not represent valid numeric or boolean values. Do not use `tostring` to turn a value into a number; it always produces a string. Likewise, `tonumber` is not for arbitrary strings.

`null` can pass through expressions where the context allows, but it is not an empty string or zero. Before calling a conversion function, define the desired behavior when an input might be `null`, such as using a conditional expression to pick a default value.

## Inspecting Types with terraform console

`terraform console` provides an interactive interface for evaluating Terraform expressions. With the variables declared above, initialize the working directory and open the console:

```shell
terraform init
terraform console
```

In the console, try these expressions:

```text
> type(var.service_name)
string

> type(var.replica_count)
number

> type(var.enable_monitoring)
bool

> var.description == null
true

> tostring(var.replica_count)
"3"

> tonumber("3.5")
3.5

> tobool("false")
false
```

These results let you observe variable types and how conversion functions behave. To test values from another variable file, launch the console with that file:

```shell
terraform console -var-file="terraform.tfvars"
```

Exit the console with `exit` or the appropriate terminal key combination. `terraform console` only evaluates expressions; the checks in this lesson do not create infrastructure resources.

## Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Terraform reports expecting number but got string | Numeric value is quoted or input is not convertible | Check the literal; use a number directly or `tonumber` on a valid numeric string |
| Terraform reports expecting bool but got string | Using `"true"` or `"false"` instead of a bool in a non-converting context | Use `true`/`false` or `tobool` when input is a valid string |
| `tonumber` fails | String contains letters or non-numeric format | Validate data before converting; do not assume every string is a number |
| Replica count validation fails | Value is less than 1 or has a fractional part | Provide an integer matching the business rule |
| Optional attribute receives unexpected value | Confusing `null` with `""`, `false`, or `0` | Clarify whether to omit the attribute or pass a specific value |
| Default value is not used | Caller passed another value for the variable | Check `terraform.tfvars`, environment variable files, and `-var` flags |

When you encounter a type error, read the Terraform message to identify the relevant variable or attribute. Check both where the type constraint is declared and where the value is supplied. A variable may be declared properly yet receive bad input from a `.tfvars` file or a CI/CD pipeline.

## Self-Check Exercises

1. Why is `"8080"` a string while `8080` is a number?
2. How do `true` and `"true"` differ when assigned to a variable with `type = bool`?
3. How does `null` differ from `""`, `0`, and `false`?
4. When should a variable be declared with `default = null`?
5. What are `tostring`, `tonumber`, and `tobool` used for, and what cases can cause them to fail?

You have completed this lesson when you can read an HCL snippet and accurately identify the type of each value, declare suitable type constraints for variables, explain the effect of `null`, and inspect types with `terraform console`.

Choosing clear data types makes Terraform configurations easier to review and reuse across environments. When modules are integrated into CI/CD pipelines, type constraints and validations also catch invalid inputs before a `plan` is sent for review or changes are applied to infrastructure.
