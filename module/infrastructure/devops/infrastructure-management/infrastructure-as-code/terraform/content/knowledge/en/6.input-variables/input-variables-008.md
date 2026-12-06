# Distinguishing nullable from Default Values and Empty Data

Input variables create the interface through which callers pass data into a Terraform module. A variable can have a type, a default value, validation rules, and a policy allowing `null`. When a configuration receives data from multiple environments, it is important to distinguish between a caller omitting a value, passing `null`, passing an empty string, or passing an empty collection. These cases have different meanings and can change how Terraform plans resources.

In Terraform infrastructure management workflows, clear input variable design makes modules reusable, avoids creating resources with missing data, and keeps behavior consistent between developer workstations and CI/CD. `default` specifies the value used when no input is supplied; `nullable` defines whether the variable is allowed to accept `null`; and `validation` expresses business rules that data types alone cannot represent.

After this lesson, learners will be able to:

- Distinguish between omitted values, `null`, empty strings, and empty collections.
- Explain the roles of `default` and `nullable` in variable declarations.
- Decide when a variable should accept `null` or require a value.
- Design optional attributes in `object` types using `optional`.
- Use `validation`, `coalesce`, `coalescelist`, `lookup`, `try`, and `can` for their intended purposes.
- Inspect input values with `terraform console`, `terraform validate`, and `terraform plan`.

## 1. Four Commonly Confused Data States

A `string` variable can receive a normal string, an empty string, or `null` if permitted. A collection variable can receive an empty list or empty map. Seeing "no content" makes it easy to treat these cases as identical, yet Terraform processes them according to distinct rules.

| State | Example | Meaning |
| --- | --- | --- |
| Omitted | Not declared in `.tfvars`, not passed via `-var`, and no other input source | Terraform looks for a default value; if the variable has no default, a required variable was not provided. |
| `null` | `service_name = null` | Value representing the absence of a value. Whether it is accepted depends on `nullable`. |
| Empty string | `service_name = ""` | A string value was passed, but the string has zero characters. This is not `null`. |
| Empty collection | `ports = []`, `tags = {}` | A valid list or map with no elements was passed. This is not `null`. |

Values `0` and `false` are also valid passed values for `number` and `bool` variables. Do not treat `0`, `false`, `[]`, `{}`, or `""` as "unprovided" unless the variable contract states otherwise.

Example:

```hcl
variable "description" {
  type    = string
  default = "Managed by Terraform"
}
```

If the caller omits `description`, Terraform uses the default string. If the caller passes `description = ""`, the received value is an empty string. If the caller passes `description = null` and the variable allows null, the received value is `null`; Terraform does not automatically replace every empty value with the default.

The key point is deciding what the module intends to express: "omitted to use the default", "intentionally has no value", or "has a value that is currently empty".

## 2. `default`: The Value Used When No Input Is Supplied

In a `variable` block, the `default` attribute specifies the value Terraform uses when the caller does not provide a value for the variable. Having a `default` makes the variable optional for the caller; without a `default`, the caller must provide a value unless the variable is assigned via another input source.

Example:

```hcl
variable "instance_type" {
  description = "Default machine type for the test environment"
  type        = string
  default     = "small"
}
```

If no other value is passed in, `var.instance_type` is `"small"`.

A variable without a default:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}
```

The caller must supply `environment` through a valid input source. Otherwise, Terraform reports a missing required value when it needs to evaluate the configuration.

### Default Is Not a Rule Replacing Every Empty Value

Default does not mean "if the value is unhelpful, use the default value." It operates according to the variable's input rules. For example, with variable `replicas`:

```hcl
variable "replicas" {
  type    = number
  default = 2
}
```

- Omitting `replicas`: uses `2`.
- Passing `replicas = 0`: receives `0`.
- Passing `replicas = null`: handled according to the `nullable` policy.

If `0` is invalid for business rules, add validation. Do not rely on `default` to replace `0`.

### Default Must Be a Predefined Static Value

Default values must be defined right in the variable declaration; a default cannot reference another input variable or a resource created in the same configuration. If a fallback value depends on another variable, use `locals` or an expression at the point of use.

Example:

```hcl
variable "application_name" {
  type    = string
  default = "catalog"
}

variable "resource_name" {
  type    = string
  default = null
}

locals {
  effective_resource_name = coalesce(
    var.resource_name,
    "${var.application_name}-service",
  )
}
```

In this example, the default of `resource_name` is `null`; the local computes the fallback name from `application_name`. This approach separates the input value from the rule producing the effective value.

## 3. `nullable`: Whether a Variable Can Accept `null`

The `nullable` attribute in a variable declaration controls whether callers may assign `null` to the entire variable. By default, `nullable` is `true`.

### `nullable = true`

When `nullable = true`, callers are allowed to pass `null`. If the variable value is `null`, expressions using the variable receive `null`. This explicitly expresses that the caller intentionally chose not to provide a value for the variable.

```hcl
variable "description" {
  type     = string
  default  = "Managed by Terraform"
  nullable = true
}
```

With this declaration:

- Omitting `description`: uses `"Managed by Terraform"`.
- Passing `description = "Production API"`: uses the passed string.
- Passing `description = null`: the variable has value `null`.
- Passing `description = ""`: the variable has an empty string.

This is useful when `null` carries specific meaning, such as wanting to omit an optional attribute so the provider or configuration applies default behavior.

### `nullable = false`

When `nullable = false`, the variable cannot accept `null`. If the caller passes `null`, Terraform uses the variable's default if one exists; if there is no default, Terraform reports an error because it cannot produce a non-null value.

```hcl
variable "environment" {
  description = "Environment that must be specified"
  type        = string
  default     = "development"
  nullable    = false
}
```

With this declaration:

- Omitting `environment`: uses `"development"`.
- Passing `environment = "production"`: uses `"production"`.
- Passing `environment = null`: uses the default `"development"`.
- Passing `environment = ""`: an empty string is still a string value; validation is needed if disallowed.

If a variable has no default and the caller passes `null` while `nullable = false`, Terraform reports an error. If the caller omits the variable and it also has no default, Terraform likewise reports a missing required variable.

### Quick Comparison

| Configuration | Omitted | Passing `null` | Passing `""` |
| --- | --- | --- | --- |
| With default, `nullable = true` | Uses default | Keeps `null` | Keeps empty string |
| With default, `nullable = false` | Uses default | Uses default | Keeps empty string |
| Without default, `nullable = true` | Missing required variable | Keeps `null` | Keeps empty string |
| Without default, `nullable = false` | Missing required variable | Error because no fallback exists | Keeps empty string |

In all cases, `nullable = false` only forbids `null` at the variable level. It does not automatically forbid empty strings, empty lists, empty maps, `0`, or `false`.

## 4. `nullable` Applies to the Whole Variable, Not as a Replacement for Object Types

An object-typed variable can be non-null at the outer level while still containing optional attributes. These are two different levels:

- `nullable` determines whether the entire variable can be `null`.
- `optional(...)` inside an object type determines whether an inner attribute can be omitted.

Example:

```hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string)
    replicas    = optional(number, 2)
  })

  nullable = false
}
```

With this declaration, `service` must be a non-null object. The `name` attribute is required. `description` can be omitted and becomes `null`; `replicas` can be omitted and receives the default value `2`.

Example input value:

```hcl
service = {
  name = "catalog-api"
}
```

Equivalent effective value:

```hcl
{
  name        = "catalog-api"
  description = null
  replicas    = 2
}
```

If `description = null` is explicitly passed, the optional attribute without a default remains `null`. With `replicas = optional(number, 2)`, Terraform uses the default `2` when the attribute is omitted or passed `null`. If the caller passes `replicas = 0`, the value stays `0`; the default does not overwrite a numeric value that was provided.

If you want the entire `service` object to be non-nullable, keep `nullable = false`. If you want to allow callers to omit the entire object, you can set `nullable = true` or provide a suitable default, while clearly defining the behavior of attributes depending on that object.

## 5. Empty Strings and Empty Collections Need Separate Validation

An empty value can be valid by type yet invalid by business rules. For example:

```hcl
variable "service_name" {
  type = string
}

variable "allowed_cidrs" {
  type = list(string)
}

variable "tags" {
  type = map(string)
}
```

The following inputs are still type-valid:

```hcl
service_name  = ""
allowed_cidrs = []
tags          = {}
```

Terraform cannot infer on its own that an empty string means an invalid service name or that a CIDR list must contain at least one element. Those rules belong to validation.

Example forbidding empty or whitespace-only names:

```hcl
variable "service_name" {
  type     = string
  nullable = false

  validation {
    condition     = trimspace(var.service_name) != ""
    error_message = "service_name must have at least one non-whitespace character."
  }
}
```

Example requiring a CIDR list to have at least one element:

```hcl
variable "allowed_cidrs" {
  type     = list(string)
  nullable = false

  validation {
    condition     = length(var.allowed_cidrs) > 0
    error_message = "allowed_cidrs must contain at least one CIDR range."
  }
}
```

If an empty list is a valid case, do not add a `length(...) > 0` condition. Let the module contract reflect actual business rules rather than imposing checks just because empty data looks unusual.

## 6. Using validation to Express Business Rules

Data types check the general shape; validation checks variable-specific conditions. You can use validation to restrict value sets, check lengths, or verify collection structures.

### Restricting Environments

```hcl
variable "environment" {
  type     = string
  nullable = false

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment,
    )
    error_message = "environment must be development, staging, or production."
  }
}
```

Here, an empty string is not in the allowed set and is rejected. `nullable = false` handles null, while validation handles string content.

### Restricting Quantities

```hcl
variable "replicas" {
  type     = number
  default  = 2
  nullable = false

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 10
    error_message = "replicas must be between 1 and 10."
  }
}
```

The default `2` is used when no input value is supplied. If the caller passes `0`, the type is valid, but validation rejects it as outside the allowed range.

### Checking Each Element

```hcl
variable "ports" {
  type     = list(number)
  default  = [80, 443]
  nullable = false

  validation {
    condition = alltrue([
      for port in var.ports : port >= 1 && port <= 65535
    ])
    error_message = "Each port must be between 1 and 65535."
  }
}
```

This example allows an empty list because `alltrue([])` returns true. If business rules require at least one port, add a `length(var.ports) > 0` condition to the validation. Separating the two conditions helps readers clearly distinguish element constraints from element count requirements.

## 7. Choosing the Right Function to Handle Missing Values

Terraform provides useful functions when data may be null, empty, or missing keys. Each function handles a specific situation.

| Function | Handles | Should Not Be Misunderstood As |
| --- | --- | --- |
| `coalesce(a, b, ...)` | Returns the first argument that is neither null nor an empty string. | Does not replace the number `0`, boolean `false`, empty list, or empty map. |
| `coalescelist(a, b, ...)` | Returns the first non-empty list. | Not used to replace an empty map or object. |
| `lookup(map, key, default)` | Returns the value by key; uses default if the key does not exist. | Does not automatically replace an existing null value at that key with default. |
| `try(expr, fallback)` | Returns the first expression that does not produce an error. | Does not treat `null` as an error; if the expression returns null, `try` returns null. |
| `can(expr)` | Returns a boolean indicating whether the expression evaluates without error. | Does not generate default values or convert null into another value. |

### `coalesce`: Fallback for null and Empty Strings

```hcl
variable "description" {
  type     = string
  default  = null
  nullable = true
}

locals {
  effective_description = coalesce(
    var.description,
    "No description provided",
  )
}
```

If `description` is null or `""`, the local receives the fallback string. If the string has content, the local keeps that string. Arguments to `coalesce` must have compatible types; the function errors if no argument is suitable.

### `coalescelist`: Fallback for Empty Lists

```hcl
variable "custom_cidrs" {
  type     = list(string)
  default  = []
  nullable = false
}

locals {
  effective_cidrs = coalescelist(
    var.custom_cidrs,
    ["10.0.0.0/8"],
  )
}
```

If `custom_cidrs` is an empty list, the local uses the fallback list. If it has elements, the local uses the passed list. Only use this when a fallback list is the module's intended behavior; when an empty list means "allow no CIDRs," automatically adding a default range could alter access policies.

### `lookup`: Distinguishing Missing Keys from null Values

```hcl
variable "settings" {
  type = map(string)
  default = {
    owner = "platform"
  }
}

locals {
  owner = lookup(var.settings, "owner", "unknown")
  team  = lookup(var.settings, "team", "unassigned")
}
```

`lookup` uses the default when the key does not exist. If the key exists and its value is null in a nullable data type, handle null separately; do not assume the default argument automatically replaces any null value.

### `try`: Fallback When Access Causes an Error

```hcl
locals {
  optional_owner = try(var.settings["owner"], "unknown")
}
```

`try` fits when an expression might fail due to a missing attribute or key. If the key exists and the value is null, `try` returns null because the expression did not raise an error. If you need to replace both null and empty strings, combine `try` with `coalesce`:

```hcl
locals {
  effective_owner = coalesce(
    try(var.settings["owner"], null),
    "unknown",
  )
}
```

Do not use `try` to hide all configuration errors. Keep expressions clear and only handle missing-data cases confirmed to be valid.

## 8. Input Sources and Inspecting Actual Values

Root module variable values can come from multiple sources, such as `-var` flags, `-var-file` files, auto-loaded variable files, `TF_VAR_name` environment variables, or defaults. Precedence order among input sources affects the value Terraform receives. For child modules, values are passed through arguments in the `module` block.

Module call example:

```hcl
module "application" {
  source = "./modules/application"

  environment = var.environment
  description = var.description
}
```

If `var.description` in the parent module is null, the child module receives null for that argument. The child module variable's `nullable` policy and default determine how the received value is handled. Therefore, inspect the parent module's variable declarations, the module call, and the child module's variable declarations.

### Using `terraform console`

In the root module directory, initialize the project if needed, then open the console with the exact variable set:

```bash
terraform init
terraform console -var-file="development.tfvars"
```

Inspect values and types:

```hcl
> var.description
> var.description == null
> type(var.description)
> var.environment
> var.replicas
```

For strings, you can check for empty or whitespace-only strings:

```hcl
> var.description == ""
> trimspace(var.description) == ""
```

For collections:

```hcl
> length(var.allowed_cidrs)
> length(var.tags)
> type(var.allowed_cidrs)
```

`type` is a Terraform console utility, not a function usable in regular `.tf` configurations. If a variable can be null, check for null before calling functions that require strings or collections.

### Cross-Checking with plan

After verifying expressions in the console, run plan with the same variable set:

```bash
terraform plan -var-file="development.tfvars"
```

Plan shows how input values affect resources and data sources. The console helps test expressions; plan helps inspect planned infrastructure changes. Neither replaces reviewing before apply.

## 9. Hands-On Synthesis: Service Description Configuration

Suppose a module needs a service name, an optional description, a replica count, and a list of allowed CIDRs. Business requirements:

- Service name must have content.
- Description can be omitted; when null or empty string, use a fallback description sentence.
- Replica count defaults to 2 and cannot be null.
- CIDR list defaults to empty; an empty list means no access rules are declared yet and no default CIDR is added automatically.

**variables.tf**

```hcl
variable "service_name" {
  type     = string
  nullable = false

  validation {
    condition     = trimspace(var.service_name) != ""
    error_message = "service_name cannot be empty."
  }
}

variable "description" {
  type     = string
  default  = null
  nullable = true
}

variable "replicas" {
  type     = number
  default  = 2
  nullable = false

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 8
    error_message = "replicas must be between 1 and 8."
  }
}

variable "allowed_cidrs" {
  type     = list(string)
  default  = []
  nullable = false
}
```

**locals.tf**

```hcl
locals {
  effective_description = coalesce(
    var.description,
    "No description provided",
  )

  service_summary = {
    name        = var.service_name
    description = local.effective_description
    replicas    = var.replicas
    cidr_count  = length(var.allowed_cidrs)
  }
}
```

**development.tfvars**

```hcl
service_name  = "catalog-api"
description   = "Internal catalog service"
replicas      = 3
allowed_cidrs = []
```

Launch the console:

```bash
terraform console -var-file="development.tfvars"
```

Check:

```hcl
> var.service_name
"catalog-api"

> var.description
"Internal catalog service"

> local.effective_description
"Internal catalog service"

> var.replicas
3

> local.service_summary.cidr_count
0
```

Try changing `description` in the variable file to `null` or `""`. In both cases, `local.effective_description` uses the fallback sentence. If you remove the `description` line altogether, the variable defaults to null, so the result is also the fallback sentence. Try passing `replicas = 0`: Terraform accepts the number-typed value, but validation rejects it for violating the allowed range.

Try removing `service_name` from the variable file: because the variable has no default, Terraform asks the caller to supply it. Try passing `service_name = ""`: the value is passed with the right string type, but validation rejects it because the string has no meaningful characters.

## 10. Common Errors and Fixes

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Omitted variable and Terraform reports missing value | Variable has no default and no input source provided a value. | Pass the variable via an appropriate source or add a default if the variable is truly optional. |
| Passed null and value remains null | Variable allows null (`nullable = true`). | If null is invalid, set `nullable = false` and define a default or require the caller to supply it. |
| Passed null and Terraform uses default | Variable has `nullable = false` and has a default. | This is the behavior that replaces null with default; check whether the default fits the environment. |
| Empty string does not trigger default | `""` is a string value, not an omitted variable. | Use validation to reject it or `coalesce` if empty strings may be treated as missing. |
| Empty list is not replaced by fallback list | `[]` is a passed collection. | Use `coalescelist` if business rules require a fallback for empty lists; otherwise preserve empty-list semantics. |
| `try` does not replace null value | Expression succeeded and returned null, so there is no error for `try` to handle. | Use `coalesce` after `try` if you need to handle null or empty strings as well. |
| Validation errors when calling functions on null | Variable allows null, but validation condition assumes a string or collection. | Decide the null policy; use `nullable = false` or write conditions that explicitly handle null. |
| Child module receives null despite parent variable having a default | Parent module explicitly passed a null value. | Check the value in the parent module, the argument in the module block, and `nullable` on the child module variable. |

## 11. Process for Designing and Reviewing Input Variables

When creating or reviewing a variable, follow these steps:

1. **Define the meaning of missing data.** Is omitting the variable allowed? Is there a safe default value?
2. **Choose the data type.** Use `string`, `number`, `bool`, list, map, or object accurately reflecting the data to pass.
3. **Decide the null policy.** Use `nullable = false` if the module must guarantee non-null; keep nullable if null is a valid, meaningful state.
4. **Design the default.** Pick a fallback suitable for every supported environment. Never use defaults that accidentally open access or create unexpected resources.
5. **Distinguish empty from missing.** Clearly specify whether `""`, `[]`, `{}`, `0`, or `false` are valid.
6. **Add validation.** Check content, value domains, lengths, element counts, or relationships between fields.
7. **Inspect effective values.** Use the console with the exact variable file and inspect locals derived from the variable.
8. **Run validate and plan.** Confirm the configuration is valid and planned changes match the data's intent.
9. **Review per environment.** Cross-check defaults, variable files, environment variables, and module calls across development, staging, production, and CI/CD.

Simple decision diagram:

```mermaid
flowchart TD
    A[Design input variable] --> B{Can caller omit it?}
    B -- No --> C[Do not set default]
    B -- Yes --> D[Choose safe default]
    C --> E{Is null a valid meaning?}
    D --> E
    E -- No --> F[nullable = false]
    E -- Yes --> G[nullable = true]
    F --> H[Check empty strings or collections]
    G --> H
    H --> I[Add business-rule validation]
    I --> J[Console, validate, and plan]
```

## 12. Checklist

Before finalizing an input variable, check:

- Does the variable have a data type that accurately reflects the intended meaning and structure?
- Is it clearly decided whether the variable is required or optional?
- Is the default safe and valid for all supported environments?
- Was the `nullable` policy chosen intentionally?
- Is `null` distinguished from empty strings, empty lists, empty maps, `0`, and `false`?
- If using an object, is a nullable variable distinguished from `optional` attributes inside it?
- Does validation check business conditions that data types alone cannot express?
- Do fallback functions fit each case: `coalesce` for null/empty strings, `coalescelist` for empty lists, `lookup` for missing keys, `try` for evaluation errors?
- Were effective values checked in the console with the exact variable file and workspace?
- Were `terraform validate` and `terraform plan` executed before reviewing changes?

## Conclusion

`default`, `nullable`, and validation solve three different problems in input variable design. `default` supplies a value when the caller does not pass an input; `nullable` determines whether a variable can accept `null`; and `validation` checks business rules such as non-empty strings, numbers within a range, or collections with valid elements. By clearly distinguishing omitted data from null, empty strings, and empty collections, developers can design Terraform modules that are predictable, testable, and safer across environments.
