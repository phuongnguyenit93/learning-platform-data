# Using lookup, try, can, and coalesce Properly

## 1. Why Do We Need Value-Handling Functions?

Terraform configurations often receive data from input variables, other modules, JSON or YAML files, and information queried by providers. Data may be missing keys, have `null` values, contain empty strings, or have a shape different from what the configuration expects. If you directly reference a non-existent attribute or convert an incompatible value, Terraform can raise an error when evaluating the configuration.

Terraform provides several functions to handle these cases. The four functions `lookup`, `try`, `can`, and `coalesce` commonly appear in module configurations, but they solve different problems:

- `lookup` retrieves a value by map key and can return a default value when the key does not exist.
- `try` evaluates expressions in order and returns the first expression that does not produce an error.
- `can` checks whether an expression can be evaluated successfully, returning `true` or `false`.
- `coalesce` selects the first value that is neither `null` nor an empty string.

Choosing the right function makes configuration intent clear, handles missing data in a controlled way, and avoids hiding errors. These functions do not replace data type declarations, validation, `terraform plan`, or reviewing infrastructure impact.

## 2. `lookup`: Retrieving a Value by Map Key

`lookup(map, key, default)` searches for a key in a map. If the key exists, the function returns the corresponding value; if the key does not exist, it returns the default value passed as the third argument.

For example, a module receives management tags from the caller but still needs a default value for the environment:

```hcl
variable "tags" {
  description = "Resource management tags"
  type        = map(string)
  default     = {}
}

locals {
  environment = lookup(var.tags, "Environment", "development")
  owner       = lookup(var.tags, "Owner", "platform-team")
}
```

If `var.tags` does not have an `Environment` key, `local.environment` receives `development`. If the key exists with the value `production`, the result is `production`. The default argument must be type-compatible with the values that can be returned.

### 2.1. Using lookup with Nested Maps

A map can contain other maps. You can call `lookup` at each level to provide defaults at each level:

```hcl
variable "service_settings" {
  type    = map(map(string))
  default = {}
}

locals {
  api_settings = lookup(var.service_settings, "api", {})
  api_region   = lookup(local.api_settings, "region", "ap-southeast-1")
  api_tier     = lookup(local.api_settings, "tier", "standard")
}
```

If there is no `api` key, `api_settings` receives an empty map. The next two lookups can use that map to obtain the default region and tier. Writing it level by level helps readers see which data might be absent.

### 2.2. Lookup Handles Missing Keys, Not Empty Values

`lookup` only uses the default value when the key does not exist. If the key exists and has an empty string value `""`, the function returns the empty string. If the key exists with value `null`, the result is `null` if the data type allows it. Therefore, `lookup` is not a function for choosing the first non-empty value.

Example:

```hcl
locals {
  tags = {
    Environment = ""
  }

  environment = lookup(local.tags, "Environment", "development")
}
```

`local.environment` remains an empty string because the key already exists. If the goal is to skip both `null` and empty strings, consider `coalesce` after retrieving the value.

## 3. `try`: Selecting the First Expression Without Error

`try(expr1, expr2, ...)` evaluates expressions from left to right and returns the result of the first expression that does not produce an error. If all expressions fail, Terraform raises an error. This function is often useful when normalizing input data that may lack attributes or have inconsistent types.

For example, a decoded YAML file might not contain the `app.name` attribute:

```hcl
locals {
  raw_config = yamldecode(file("${path.module}/environment.yaml"))

  app_name = try(
    tostring(local.raw_config.app.name),
    "practice-app"
  )

  region = try(
    tostring(local.raw_config.region),
    "ap-southeast-1"
  )
}
```

If the path `local.raw_config.app.name` does not exist or cannot be converted to a string, Terraform tries the next expression and uses `practice-app`. This approach is useful when data comes from external sources and the structure can vary.

### 3.1. Using try to Normalize Nested Data

Suppose a configuration file might lack `network.subnets` or `tags`. We can normalize the attributes before passing them into resources:

```hcl
locals {
  raw_config = yamldecode(file("${path.module}/environment.yaml"))

  normalized = {
    name = try(
      tostring(local.raw_config.name),
      "practice-environment"
    )

    cidr_block = try(
      tostring(local.raw_config.network.cidr_block),
      "10.20.0.0/16"
    )

    subnets = try(
      tomap(local.raw_config.network.subnets),
      tomap({})
    )

    tags = try(
      tomap(local.raw_config.tags),
      tomap({})
    )
  }
}
```

`try` handles errors when accessing nested attributes or performing type conversions. The fallback values here are illustrative choices; in a real module, choose defaults matching your network and security policies. If a missing CIDR should be a configuration error, let Terraform fail or use validation instead of silently injecting a default network.

### 3.2. Try Is Not a Way to Ignore All Errors

`try` primarily catches errors produced when Terraform evaluates expressions, such as non-existent attributes, invalid indices, or failed type conversions. It does not make a syntactically invalid reference or static configuration error valid. Errors Terraform can detect before expression evaluation are still reported.

Do not wrap an entire configuration in a long `try` chain or use `try` to mask every error with a default value. Doing so can turn attribute name typos, bad data, or unexpected structural changes into a configuration that appears valid. Limit `try` to places where data can genuinely be missing or inconsistent, typically at the input normalization step in `locals`.

## 4. `can`: Checking Whether an Expression Is Valid

`can(expression)` attempts to evaluate the expression. If the expression produces no error, the result is `true`; if an evaluation error occurs, the result is `false`. The function does not return the value of the expression, only a boolean value.

A common use case is validating inputs in a variable `validation` block. For example, `cidrhost` fails if the input string is not a valid CIDR; using `can` turns the result into a true/false condition:

```hcl
variable "network_cidr" {
  description = "Address range of the virtual network"
  type        = string

  validation {
    condition     = can(cidrhost(var.network_cidr, 0))
    error_message = "network_cidr must be a valid CIDR range, e.g., 10.20.0.0/16."
  }
}
```

If the expression `cidrhost(var.network_cidr, 0)` can be evaluated, the condition passes. If the string is malformed, `can` returns `false` and Terraform displays the message in `error_message`.

### 4.1. Checking Formats with can and regex

`regex` raises an error when the pattern does not match the string. You can use `can(regex(...))` to turn pattern matching into a boolean condition:

```hcl
variable "environment_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]*$", var.environment_name))
    error_message = "environment_name must start with a lowercase letter and contain only lowercase letters, numbers, or hyphens."
  }
}
```

Checking with regex suits simple naming rules. For structured data like CIDRs, dates, or numeric expressions, use specialized functions if Terraform provides them, because regular expressions do not necessarily validate the full semantics of the data.

### 4.2. How Do can and try Differ?

Both functions can involve expressions that might error, but their results serve different purposes. `can` answers "can this expression be evaluated?" and is commonly used in validation. `try` returns the value of the first expression that evaluates successfully and is commonly used to normalize data.

```hcl
locals {
  has_custom_name = can(local.raw_config.app.name)
  app_name        = try(tostring(local.raw_config.app.name), "practice-app")
}
```

`has_custom_name` is a boolean; `app_name` is a string value. If you need a value to configure a resource, `can` alone does not supply that value.

## 5. `coalesce`: Selecting the First Non-Null and Non-Empty Value

`coalesce(value1, value2, ...)` returns the first argument that is neither `null` nor an empty string `""`. The function raises an error if all arguments are `null` or empty strings. Arguments need compatible types so Terraform can convert them to a common type.

For example, an environment name might come from a custom setting, an environment variable, or a default value:

```hcl
variable "project_name" {
  type     = string
  default  = null
  nullable = true
}

variable "environment_name" {
  type    = string
  default = ""
}

locals {
  deployment_name = coalesce(
    var.project_name,
    var.environment_name,
    "practice"
  )
}
```

If `project_name` is `null`, Terraform checks `environment_name`. If that value is an empty string, Terraform continues and uses `practice`. If `project_name` has content, that value is chosen.

### 5.1. Coalesce Does Not Check Every Form of Emptiness

`coalesce` skips `null` and empty strings. It does not treat the following values as empty:

- The number `0` is a valid number.
- The boolean `false` is a valid value.
- An empty list `[]` is still a valid list value.
- An empty map `{}` is still a valid map value.
- A whitespace-only string like `"   "` is not an empty string.

If you need to skip empty lists, use `coalescelist`, which selects the first list with at least one element:

```hcl
locals {
  effective_subnets = coalescelist(
    var.custom_subnets,
    var.default_subnets
  )
}
```

If you need to handle whitespace-only strings, normalize intentionally, such as calling `trimspace` before passing into `coalesce`:

```hcl
locals {
  effective_owner = coalesce(
    trimspace(var.owner == null ? "" : var.owner),
    "platform-team"
  )
}
```

The conditional expression converts `null` into an empty string before calling `trimspace`. As a result, null, empty strings, and whitespace-only strings all lead to `platform-team`.

## 6. Comparing the Proper Purposes of the Four Functions

| Function | Question the Function Answers | Result | Suitable Use Case |
| --- | --- | --- | --- |
| `lookup` | Is this key in the map? | Value for key or default if key is missing | Reading configuration by key name |
| `try` | Which expression in the list evaluates successfully first? | Value of the first successful expression | Normalizing nested data or external data |
| `can` | Can this expression be evaluated? | `true` or `false` | Validation for CIDR, regex, or optional attributes |
| `coalesce` | Which value is the first non-null and non-empty string? | Selected value | Choosing fallback name, region, or label |

A concise way to remember: `lookup` handles missing keys; `try` handles potentially failing expressions; `can` checks evaluability; `coalesce` selects a non-empty value following null/empty-string rules.

## 7. Combining the Functions in a Terraform Module

In a real module, these functions can be used at different steps. For example, a module receives a tag map, decoded configuration data, and some optional variables:

```hcl
variable "tags" {
  type    = map(string)
  default = {}
}

variable "project_name" {
  type     = string
  default  = null
  nullable = true
}

variable "network_cidr" {
  type = string

  validation {
    condition     = can(cidrhost(var.network_cidr, 0))
    error_message = "network_cidr must be a valid CIDR."
  }
}

locals {
  raw_config = yamldecode(file("${path.module}/environment.yaml"))

  # try normalizes attributes that may be missing or mistyped.
  raw_app_name = try(tostring(local.raw_config.app.name), null)

  # coalesce selects the first name with a value.
  effective_name = coalesce(
    var.project_name,
    local.raw_app_name,
    "practice"
  )

  # lookup uses a default value when the tag key does not exist.
  environment = lookup(var.tags, "Environment", "development")
  owner       = lookup(var.tags, "Owner", "platform-team")
}

resource "aws_vpc" "main" {
  cidr_block = var.network_cidr

  tags = {
    Name        = local.effective_name
    Environment = local.environment
    Owner       = local.owner
  }
}
```

In this example:

1. `can` validates the CIDR in validation and produces a clear message if the input is wrong.
2. `try` reads `app.name` from YAML, converts it to a string, and returns `null` if the attribute is missing or cannot be converted.
3. `coalesce` selects the name from the variable, YAML data, or default value.
4. `lookup` retrieves the `Environment` and `Owner` tags, using fallback values when keys do not exist.

The example illustrates the different roles of each function. In real deployments, verify the configuration file's format and permissions, provider versions, and VPC security policies. Default values must suit the target environment; do not use fallbacks to hide a missing required field.

## 8. Common Mistakes and How to Avoid Them

| Mistake or Misuse | Why It Is Problematic | How to Handle |
| --- | --- | --- |
| Using `lookup` to replace empty strings | An empty value is still returned if the key exists | Combine with `coalesce` if both `null` and `""` must be skipped |
| Using `try` for every reference | Can hide typos or unexpected structural changes | Limit `try` to normalizing data that can legitimately be missing |
| Using `can` to get a fallback value | `can` only returns a boolean | Use `try` to get a value or `coalesce` to select a non-null/non-empty value |
| Using `coalesce` on empty lists | An empty list is not treated as an empty string | Use `coalescelist` or check `length` |
| Assuming `coalesce` skips `false` or `0` | These are valid values and are not skipped | Write a separate condition if policy treats them as unset |
| Using fallbacks for required CIDRs, permissions, or instance sizes | Misconfigurations may be deployed silently | Use validation and error messages instead of arbitrary defaults |
| Nesting multiple `try` layers | Hard to tell which error is being ignored | Normalize each attribute in clearly named `locals` |

In particular, do not treat these four functions as a general error-handling mechanism. If required data must be present, let validation raise an error. If an optional key has an explicit default, use `lookup`. If a data path might be missing or needs safe conversion, use `try`. If you need to test an expression, use `can`. If you need to choose among string values that may be null or empty, use `coalesce`.

## 9. Checking Configuration After Applying the Functions

After adding expressions and functions, format and validate the configuration:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
```

`terraform validate` checks syntax and configuration consistency. `terraform plan` evaluates expressions with environment inputs and shows expected changes. Review the normalized values and selected defaults, especially resource names, CIDRs, deployment regions, tags, and access permissions.

When you need to inspect a value or data type during debugging, you can use `terraform console`:

```bash
terraform console
```

Example expressions to test in the console:

```hcl
lookup(tomap({ Environment = "test" }), "Environment", "dev")
lookup(tomap({ Environment = "test" }), "Owner", "platform")
try(jsondecode("{\"app\":{\"name\":\"catalog\"}}").app.name, "practice")
can(cidrhost("10.20.0.0/16", 0))
coalesce(null, "", "practice")
```

The results verify each function's behavior for normal and missing-data cases. You should also test edge cases such as non-existent keys, null values, empty strings, mistyped data, and cases where all fallback expressions fail.

## 10. Conclusion

`lookup`, `try`, `can`, and `coalesce` all help Terraform configurations handle data flexibly, but each function has a distinct responsibility. `lookup` looks up map entries and substitutes for non-existent keys; `try` returns the first expression without error; `can` tests whether an expression can be evaluated; `coalesce` selects the first value that is not null and not an empty string.

When used for their intended purposes, these functions make modules easier to use and better at handling optional inputs. Combine them with type constraints, validation, and reviewing `terraform plan`; avoid setting defaults for required data or using error handling to conceal invalid configurations.
