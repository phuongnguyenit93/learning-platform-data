# Combining String, Numeric, and Collection Functions

Terraform uses HCL expressions to compute values for local values, resource attributes, outputs, and module inputs. Built-in functions help normalize strings, perform numeric calculations, filter or transform collections, and combine data from multiple sources. When chaining functions step by step, a configuration can turn unnormalized input data into consistent values for infrastructure deployment.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, expressions commonly appear in resource names, tags, CIDRs, network configurations, replica counts, subnet lists, and resource creation conditions. This lesson focuses on using string, numeric, and collection functions, then combining them in an HCL example close to operational scenarios.

## Objectives

After this lesson, learners will be able to:

- Use string functions to normalize, split, join, and format data.
- Use numeric functions to sum, clamp, round, and convert values.
- Use collection functions to filter, deduplicate, sort, flatten, and look up data.
- Combine multiple functions in `locals`, variable validation, and resource attributes.
- Test expressions using Terraform Console and handle invalid input cases.

## 1. Calling Functions in HCL Expressions

HCL functions have the form `function_name(arg_1, arg_2, ...)`. Functions take input values and return a value; some return a string or number, while others return a list, set, or map. You can nest one function inside another:

```hcl
locals {
  normalized_name = lower(replace(trimspace("  Catalog API  "), " ", "-"))
}
```

Terraform evaluates the expression to determine the final value. With nested function calls, read from the inside out: `trimspace` removes leading and trailing spaces, `replace` replaces spaces with hyphens, and then `lower` converts to lowercase. The result is `catalog-api`.

Functions do not modify input variables directly. To use the result, assign it to `locals`, an output, or a resource attribute. Splitting complex expressions into meaningfully named locals generally makes configurations easier to read, test, and review in `terraform plan`.

## 2. String Functions

Strings are commonly used for resource names, environment names, tags, descriptions, file paths, and output data. String functions help process data entered by users or passed from other modules before sending it to a provider.

| Function | Purpose | Example |
| --- | --- | --- |
| `lower(string)` | Convert to lowercase | `lower("Prod")` → `"prod"` |
| `upper(string)` | Convert to uppercase | `upper("api")` → `"API"` |
| `title(string)` | Capitalize the first letter of each word | `title("catalog service")` → `"Catalog Service"` |
| `trimspace(string)` | Remove leading and trailing whitespace | `trimspace("  api  ")` → `"api"` |
| `trim(string, cutset)` | Remove characters in cutset from both ends | `trim("--api--", "-")` → `"api"` |
| `trimprefix(string, prefix)` | Remove prefix if the string starts with it | `trimprefix("env-prod", "env-")` → `"prod"` |
| `trimsuffix(string, suffix)` | Remove suffix if the string ends with it | `trimsuffix("api.log", ".log")` → `"api"` |
| `replace(string, search, replacement)` | Replace substring or regex pattern | `replace("api service", " ", "-")` → `"api-service"` |
| `split(separator, string)` | Split string into a list | `split(",", "dev,test")` → `["dev", "test"]` |
| `join(separator, list)` | Join list elements into a string | `join(",", ["dev", "test"])` → `"dev,test"` |
| `format(spec, values...)` | Format string using placeholders | `format("%s-%02d", "subnet", 3)` → `"subnet-03"` |
| `formatlist(spec, values...)` | Format each element into a list of strings | `formatlist("subnet-%02d", [1, 2])` → `["subnet-01", "subnet-02"]` |
| `substr(string, offset, length)` | Extract a substring by offset and length | Used to extract part of an identifier. |
| `chomp(string)` | Remove trailing newline characters if present | Useful when processing content read from a file. |

### Normalizing Resource Names

Entered names may contain uppercase letters, spaces, or inconsistent separators. They can be normalized before use:

```hcl
variable "service_name" {
  type    = string
  default = "  Catalog API  "
}

locals {
  service_slug = lower(replace(trimspace(var.service_name), " ", "-"))
  display_name = title(replace(trimspace(var.service_name), "-", " "))
}
```

`local.service_slug` has the value `catalog-api`; `local.display_name` has a human-readable display value. Normalizing names enforces consistent naming, but you must check each platform's naming rules: providers can require specific characters, lengths, or formats. Do not assume one string is valid for every resource type.

### Splitting and Joining Data

Suppose a variable contains comma-separated regions:

```hcl
variable "region_csv" {
  type    = string
  default = "ap-southeast-1, ap-northeast-1, eu-west-1"
}

locals {
  region_list = [
    for region in split(",", var.region_csv) : trimspace(region)
  ]

  region_summary = join(" | ", local.region_list)
}
```

`split` creates a list from the string; the `for` expression calls `trimspace` on each element to remove extra whitespace; `join` merges the list into a display string. The resulting list contains three normalized regions. If the input data has empty elements like `"dev,,prod"`, remove empty elements using `compact` during collection processing.

### Formatting and Checking Strings

`format` is useful when generating numbered names or combining multiple components:

```hcl
locals {
  subnet_label = format("%s-subnet-%02d", local.service_slug, 3)
  endpoint     = format("https://%s.%s:%d", "api", "example.internal", 8443)
}
```

Common placeholders include `%s` for strings, `%d` for integers, and `%f` for floats. You can add width specifiers like `%02d` to zero-pad numbers. Ensure argument types match the placeholders.

When checking a pattern, use `regex` or `regexall`. `regex` returns the first match and raises an error if there is no match; `regexall` returns a list of matches, which may be empty. `can` is commonly used to turn a potentially failing operation into a boolean condition:

```hcl
locals {
  has_env_suffix = can(regex("-(dev|test|prod)$", local.service_slug))
  digits_in_name = regexall("[0-9]+", "api-v2-worker-03")
}
```

Terraform regular expressions use RE2 syntax. When using regex inside HCL strings, pay attention to escaping backslashes according to HCL string rules. Do not use regex to replace a proper parser when data has an explicit structured format like JSON or YAML; for such data, use the corresponding decoding functions.

## 3. Numeric Functions

Numeric functions are commonly used to compute replica counts, disk sizes, timeouts, resource limits, or round calculated results.

| Function | Purpose | Example |
| --- | --- | --- |
| `abs(number)` | Absolute value | `abs(-5)` → `5` |
| `ceil(number)` | Round up to the nearest integer | `ceil(2.1)` → `3` |
| `floor(number)` | Round down to the nearest integer | `floor(2.9)` → `2` |
| `max(numbers...)` | Return the largest value | `max(2, 5, 3)` → `5` |
| `min(numbers...)` | Return the smallest value | `min(2, 5, 3)` → `2` |
| `pow(number, exponent)` | Exponentiation | `pow(2, 3)` → `8` |
| `log(number, base)` | Logarithm with given base | `log(8, 2)` → `3` |
| `signum(number)` | Return sign of a number: -1, 0, or 1 | `signum(-7)` → `-1` |
| `sum(list)` | Sum numbers in a list | `sum([2, 3, 4])` → `9` |
| `parseint(string, base)` | Parse integer in given base | `parseint("ff", 16)` → `255` |
| `tonumber(string)` | Convert numeric string to number | `tonumber("42")` → `42` |

Example calculating replica counts from expected load levels:

```hcl
variable "replica_counts" {
  type    = list(number)
  default = [2, 3, 4]
}

locals {
  replica_total   = sum(var.replica_counts)
  replica_average = local.replica_total / length(var.replica_counts)
  replica_target  = ceil(local.replica_average)
  replica_minimum = min(var.replica_counts...)
  replica_maximum = max(var.replica_counts...)
}
```

In the example, the `...` operator expands the list into separate arguments for `min` or `max`. `sum` accepts a list of numbers directly. Ensure the list has at least one element before computing an average or expanding the list into functions requiring arguments; an empty list provides no data for calculation.

### Clamping and Rounding

When calculating a deployment value, you often need to bound the result within a valid range:

```hcl
locals {
  raw_replicas      = ceil(sum(var.replica_counts) / length(var.replica_counts))
  bounded_replicas  = min(10, max(1, local.raw_replicas))
  disk_size_gb      = max(20, ceil(var.requested_disk_gb))
}
```

`max(1, value)` sets a minimum; `min(10, value)` sets a maximum. This combination can be useful for bounded configurations, but it does not replace validation. If a user enters data outside the allowed range, decide explicitly whether to reject the input or intentionally adjust it. Do not silently clamp values if doing so could hide a misconfiguration.

Example validating replica count:

```hcl
variable "replica_count" {
  description = "Number of service replicas"
  type        = number
  default     = 2

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10 && floor(var.replica_count) == var.replica_count
    error_message = "replica_count must be an integer between 1 and 10."
  }
}
```

The condition above checks that the value is within range and has no fractional part. If you need an integer in HCL, remember that Terraform uses the `number` type; there is no separate `integer` type in type constraints.

## 4. Collection Functions

Collection functions work with lists, tuples, sets, and maps. They help combine data, remove extra elements, look up by key, and build new structures.

| Function | Purpose | Notes |
| --- | --- | --- |
| `length(value)` | Count elements or string length | For lists/sets/maps, returns element count. |
| `concat(list1, list2, ...)` | Concatenate multiple lists | Preserves order of concatenated elements. |
| `flatten(list)` | Flatten nested lists | Only flattens nested lists; does not convert maps to lists. |
| `distinct(list)` | Remove duplicate elements | Keeps the first occurrence in the list. |
| `compact(list)` | Remove empty strings from a string list | `null` values in a string list are also treated like empty strings. |
| `sort(list)` | Sort a string list lexicographically | Do not use to sort numbers numerically if values were converted to strings. |
| `reverse(list)` | Reverse list order | Does not mutate the input list. |
| `slice(list, start, end)` | Extract a slice of a list | `end` is the exclusive end index. |
| `contains(collection, value)` | Check if element is present | Returns a boolean. |
| `index(list, value)` | Find first index of value | Raises an error if not found. |
| `keys(map)` | Get list of keys | Keys are returned in lexicographical order. |
| `values(map)` | Get list of values | Order corresponds to the list from `keys`. |
| `lookup(map, key, default)` | Look up key with default value | Prevents error when key does not exist. |
| `merge(map1, map2, ...)` | Merge multiple maps | Later maps override duplicate keys from earlier maps. |
| `zipmap(keys, values)` | Create a map from two lists | Both lists should have the same number of elements. |
| `setunion`, `setintersection`, `setsubtract` | Union, intersection, difference of sets | Inputs must be compatible sets. |

### Flattening, Deduplicating, and Sorting

A module might receive subnets grouped by availability zone. The initial data is a nested list:

```hcl
locals {
  subnet_groups = [
    ["10.10.1.0/24", "10.10.2.0/24"],
    ["10.10.3.0/24", "10.10.2.0/24"],
  ]

  all_subnets = flatten(local.subnet_groups)
  unique_subnets = distinct(local.all_subnets)
  sorted_subnets = sort(local.unique_subnets)
}
```

`flatten` converts nested lists into a flat list; `distinct` removes duplicate CIDRs; `sort` sorts strings so the result has a stable order. The result has three unique CIDRs. Stable ordering is useful when generating reports or indexed lists, but do not use list indices as resource identifiers if the list can change.

### Filtering Empty Elements and Slicing Lists

```hcl
locals {
  raw_names = ["api", "", "worker", "api", " "]
  non_empty = compact(local.raw_names)
  unique_names = distinct(local.non_empty)
  first_two = slice(local.unique_names, 0, min(2, length(local.unique_names)))
}
```

`compact` removes empty strings `""`, but does not automatically remove strings containing only whitespace. If you need to remove values like `" "`, normalize each element first:

```hcl
locals {
  cleaned_names = compact([
    for name in local.raw_names : trimspace(name)
  ])
}
```

Combining `trimspace`, `compact`, and `distinct` cleans up a list of names before use.

### Looking Up and Merging Maps

```hcl
locals {
  base_tags = {
    ManagedBy = "Terraform"
    Service   = "catalog-api"
    Team      = "platform"
  }

  environment_tags = {
    Environment = "dev"
    Team        = "application"
  }

  final_tags = merge(local.base_tags, local.environment_tags)
  team_name  = lookup(local.final_tags, "Team", "unassigned")
}
```

When the `Team` key appears in both maps, the value from the later map is used. Therefore `local.team_name` is `application`. Argument order in `merge` matters; put default maps first and override maps later to make configuration precedence clear.

### Set Operations

```hcl
locals {
  required_features = toset(["logging", "metrics", "backup"])
  enabled_features  = toset(["logging", "metrics", "tracing"])

  all_features       = setunion(local.required_features, local.enabled_features)
  common_features   = setintersection(local.required_features, local.enabled_features)
  missing_features  = setsubtract(local.required_features, local.enabled_features)
}
```

`setunion` returns a set of all values present in at least one set; `setintersection` returns common values; `setsubtract(A, B)` returns values in A that are not in B. These functions are suitable for comparing sets of features, permissions, or allowed CIDRs.

## 5. Combining String, Numeric, and Collection Functions in One Configuration

In practice, a value often goes through multiple processing steps. For example: receiving a service name and environment from inputs, normalizing strings, flattening subnet lists, removing duplicates, computing replica counts, and merging tags. Separate each step into a local with a name describing its purpose.

The root module example below only computes data and outputs results; it does not create cloud resources:

```hcl
variable "service_name" {
  description = "Service name entered by user"
  type        = string
  default     = " Catalog API "
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "Prod"

  validation {
    condition     = contains(["dev", "test", "prod"], lower(trimspace(var.environment)))
    error_message = "environment must be dev, test, or prod."
  }
}

variable "replica_counts" {
  type    = list(number)
  default = [2, 3, 4]

  validation {
    condition     = length(var.replica_counts) > 0 && alltrue([for count in var.replica_counts : count >= 1 && floor(count) == count])
    error_message = "replica_counts must contain at least one positive integer."
  }
}

variable "subnet_groups" {
  description = "Subnet CIDR groups that may contain duplicates"
  type        = list(list(string))
  default = [
    ["10.10.1.0/24", "10.10.2.0/24"],
    ["10.10.3.0/24", "10.10.2.0/24"],
  ]
}

variable "custom_tags" {
  description = "Additional tags that can override default tags"
  type        = map(string)
  default = {
    Owner = "platform-team"
  }
}

locals {
  # Normalize input strings.
  service_slug = lower(replace(trimspace(var.service_name), " ", "-"))
  environment  = lower(trimspace(var.environment))
  deployment_id = format("%s-%s", local.environment, local.service_slug)

  # Calculate replica counts.
  replica_total   = sum(var.replica_counts)
  replica_average = local.replica_total / length(var.replica_counts)
  replica_target  = ceil(local.replica_average)
  replica_peak    = max(var.replica_counts...)

  # Normalize and deduplicate CIDRs.
  flat_subnets   = flatten(var.subnet_groups)
  unique_subnets = distinct(local.flat_subnets)
  subnet_cidrs   = sort(local.unique_subnets)

  # Generate numbered subnet labels.
  subnet_names = [
    for index, cidr in local.subnet_cidrs : format("%s-subnet-%02d", local.service_slug, index + 1)
  ]

  # Later map overrides duplicate keys in earlier map.
  default_tags = {
    Service     = local.service_slug
    Environment = local.environment
    ManagedBy   = "Terraform"
  }
  resource_tags = merge(local.default_tags, var.custom_tags)
}

output "deployment_summary" {
  value = {
    deployment_id  = local.deployment_id
    replica_total  = local.replica_total
    replica_target = local.replica_target
    replica_peak   = local.replica_peak
    subnet_count   = length(local.subnet_cidrs)
    subnet_cidrs   = local.subnet_cidrs
    subnet_names   = local.subnet_names
    tags           = local.resource_tags
  }
}
```

When evaluating the configuration:

1. `trimspace`, `replace`, and `lower` produce a consistent slug from the service name.
2. `sum`, `length`, division, and `ceil` calculate the average replica count rounded up; the `...` operator passes list elements to `max` to find the peak level.
3. `flatten`, `distinct`, and `sort` create a flat, unique, and stable list of CIDRs.
4. `format` generates two-digit numbered subnet labels.
5. `merge` combines default tags with user tags, where custom values override duplicate keys.

`output` lets you inspect the computed results after Terraform evaluates the configuration. In a real project, these locals can be used in resource attributes or passed to child modules.

## 6. Using Functions in Validation and Handling Missing Values

Functions can be used inside `validation` to check inputs right at the variable level. The example above uses `lower`, `trimspace`, and `contains` to allow `Prod`, ` prod `, or `prod` while normalizing the value in a local.

For values that might be `null` or an empty string, you can use `coalesce` to pick the first value that is neither `null` nor an empty string:

```hcl
variable "optional_region" {
  type     = string
  default  = null
  nullable = true
}

locals {
  selected_region = coalesce(var.optional_region, "ap-southeast-1")
}
```

If you want to treat a whitespace-only string as missing, normalize it first:

```hcl
locals {
  region_input    = var.optional_region == null ? "" : trimspace(var.optional_region)
  selected_region = coalesce(local.region_input, "ap-southeast-1")
}
```

`coalesce` does not skip whitespace-only strings without `trimspace`. For lists, `coalescelist` selects the first non-empty list. If an expression might fail and needs a fallback value, `try` can select the first expression without error; `can` returns a boolean indicating whether the expression evaluates successfully. Use them purposefully to avoid hiding real configuration errors.

Example:

```hcl
locals {
  requested_port = try(tonumber(var.port_text), 8080)
  has_valid_port = can(tonumber(var.port_text))
}
```

Here `try` provides a default port if the string cannot be converted to a number; `can` checks validity. In modules used for real deployments, it is usually better to fail validation on invalid inputs rather than silently falling back to a default value.

## 7. Principles When Chaining Multiple Functions

Expressions with many processing layers can become hard to read if written all on one line. Split them into intermediate steps:

```hcl
locals {
  trimmed_name = trimspace(var.service_name)
  slug_name    = lower(replace(local.trimmed_name, " ", "-"))
  name_parts   = split("-", local.slug_name)
  final_name   = join("-", distinct(local.name_parts))
}
```

Some helpful principles:

- **Keep types accurate:** check each function's return type before passing it to the next function.
- **Handle missing data:** check for empty lists, non-existent map keys, `null`, and empty strings before accessing them.
- **Do not assume order:** sets are unordered; maps follow ordering rules when converted to lists via `keys`/`values`; use `sort` when stable display order is required.
- **Do not mask errors:** only use `try` or default values when fallback behavior is intentional.
- **Respect provider rules:** normalized strings must still meet the name, size, and format limits of the target service.
- **Keep reviewable:** place complex expressions in meaningfully named `locals` rather than repeating them across multiple resources.

## 8. Testing Expressions with Terraform Console

`terraform console` lets you evaluate expressions directly within the current configuration context. From the root module directory where variables and locals are declared, run:

```bash
terraform console
```

Test several standalone expressions:

```hcl
lower(replace(trimspace(" Catalog API "), " ", "-"))
ceil(7 / 3)
max([2, 5, 3]...)
distinct(["api", "worker", "api"])
sort(flatten([["b", "a"], ["c", "a"]]))
merge({Team = "platform"}, {Team = "app", Env = "dev"})
```

The console helps inspect return types and values before using expressions in resources. If an expression depends on a required variable, supply input values using a variable file or appropriate flags. After checking, run `terraform fmt -check` and `terraform validate` to catch formatting and configuration errors.

## 9. Common Errors

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| `lower` or `trimspace` reports type error | Input is not a string or is `null` | Check type constraint and handle null before calling the function. |
| `split` creates empty elements | String has consecutive separators or leading/trailing separators | Use `trimspace` and `compact` after splitting. |
| `tonumber` raises an error | String cannot be represented as a number | Use validation or `can` to check; only use `try` when a valid fallback exists. |
| `max` or `min` does not accept a list | Functions require individual numeric arguments | Use expansion syntax `max(var.values...)` or `min(var.values...)`. |
| `sum` does not work on a string list | Function requires a list of numbers | Convert each element intentionally with `tonumber` and validate data. |
| `slice` out of range | End index exceeds list length or start is invalid | Use `min`/`max` to bound indices and check for empty lists. |
| `lookup` returns default | Key does not exist or is misspelled | Check `keys(map)` and input key spelling. |
| `merge` gives unexpected result | Later map overrides duplicate keys | Reorder arguments or clearly separate default maps and override maps. |
| `distinct` does not remove strings with differing whitespace | `"api"` and `" api "` are two different strings | Normalize each element with `trimspace` before `distinct`. |

When errors occur, determine the value and type of each argument first. Do not chain more functions to mask bad input; fix it where data is entered or normalized so downstream steps have a clear type contract.

## 10. Hands-On Exercise

Create a small root module to process input data for a web service. Declare the following variables:

```hcl
variable "service_name" {
  type    = string
  default = "  Orders API  "
}

variable "environment" {
  type    = string
  default = "TEST"
}

variable "regions_csv" {
  type    = string
  default = "ap-southeast-1, ap-northeast-1, ap-southeast-1"
}

variable "replica_counts" {
  type    = list(number)
  default = [2, 3, 5]
}

variable "default_tags" {
  type = map(string)
  default = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}

variable "custom_tags" {
  type = map(string)
  default = {
    Team = "application"
    Cost = "training"
  }
}
```

Complete the following tasks:

1. Normalize the service name into a lowercase slug, removing leading/trailing whitespace and replacing inner spaces with hyphens.
2. Normalize the environment to lowercase and validate that it only accepts `dev`, `test`, or `prod`.
3. Use `split`, `trimspace`, `compact`, and `distinct` to create a list of unique regions from `regions_csv`.
4. Use `sort` to produce a stable order for the region list.
5. Use `sum`, `length`, `ceil`, `min`, and `max` to compute total, average, target replica count, and replica range.
6. Use `merge` to combine tags; explain why `Team` takes its value from `custom_tags`.
7. Use `format` to generate labels for each region and output the result as an output object.
8. Test empty inputs, strings with extra whitespace, and an invalid replica sequence; record how validation or `can` detects the errors.

Check results with `terraform console`, then run `terraform fmt -check` and `terraform validate`. No cloud resources need to be created for this expression-handling exercise.

## Self-Check

- Why should you use `trimspace` before `lower` or `replace` when normalizing names?
- How do `split` and `join` relate in terms of data transformation?
- When do you need to use the expansion syntax `...` for `max` and `min`?
- What three distinct problems do `flatten`, `distinct`, and `sort` solve?
- How does `merge` handle duplicate keys based on argument order?
- When should you use `try` or `can`, and why should they not be used to hide all input errors?
- Why is it important to combine functions with variable validation before passing values to resources?
