# Testing Expressions Interactively with terraform console

Terraform uses HCL expressions to combine input variables, local values, resource attributes, and functions into required configuration values. When an expression returns an unexpected result, rereading the source code is sometimes not enough to tell whether the error lies in data types, operators, conditions, or collection structures. `terraform console` provides an interactive environment to enter expressions and observe results directly in the project's context.

In Terraform infrastructure management workflows, the console helps developers experiment with resource naming calculations, list filtering, map merging, subnet CIDR calculations, or condition checks before placing expressions into resources and modules. This tool is especially helpful when configurations use many variables, `for` expressions, conversion functions, or nested values.

After this lesson, learners will be able to:

- Launch `terraform console` with the right configuration directory and environment variable set.
- Evaluate variables, locals, operators, conditional expressions, and HCL functions in an interactive session.
- Inspect the type and structure of a value using `type`.
- Test `for` expressions, collection functions, and string, numeric, and CIDR functions.
- Recognize `null` values, evaluation errors, and unknown values.
- Use the console to isolate errors before running `terraform plan` and reviewing changes.

## 1. What Is `terraform console` Used For?

`terraform console` opens a REPL (Read-Eval-Print Loop): the user enters an expression, Terraform evaluates that expression, and prints the result. You can enter multiple expressions within the same session and use the output to verify each piece of a complex calculation.

For example, after opening the console:

```text
$ terraform console
> 1 + 2
3
> upper("terraform")
"TERRAFORM"
> length(["api", "worker"])
2
```

The console evaluates expressions according to the Terraform language. Thus, learners can test operators, variable references, attribute access, conditional expressions, `for` expressions, and built-in functions without creating a resource just to see the result.

The console suits questions such as:

- Does this expression return a `string`, `number`, `list`, `map`, or `object`?
- Why is the condition not choosing the branch I expected?
- Which elements remain in the list after filtering?
- What results do `merge`, `flatten`, `lookup`, or `cidrsubnet` produce?
- Does a local value computed from multiple variables have the right structure?
- Does a resource attribute already have a value in state or is it still unknown?

`terraform console` is strictly for evaluating expressions and observing values. It does not replace `terraform plan` for viewing infrastructure changes and does not execute `terraform apply`.

## 2. Preparing the Directory and Input Data

The console operates in the current configuration directory. It can read `variable` declarations, `locals`, modules, and existing state information in the project context. Before running it, change into the exact root module directory you want to inspect.

Example minimal structure:

```text
network-config/
├── main.tf
├── variables.tf
├── locals.tf
└── development.tfvars
```

**variables.tf**

```hcl
variable "environment" {
  type = string
}

variable "application_name" {
  type = string
}

variable "subnet_cidrs" {
  type = list(string)
}

variable "common_tags" {
  type    = map(string)
  default = {}
}
```

**development.tfvars**

```hcl
environment      = "development"
application_name = "catalog"
subnet_cidrs     = ["10.20.1.0/24", "10.20.2.0/24", "10.20.3.0/24"]
common_tags = {
  owner      = "platform"
  managed_by = "terraform"
}
```

**locals.tf**

```hcl
locals {
  name_prefix = "${var.application_name}-${var.environment}"

  subnet_names = [
    "private-a",
    "private-b",
    "private-c",
  ]

  subnet_map = {
    for index, cidr in var.subnet_cidrs :
    local.subnet_names[index] => cidr
  }
}
```

Before using the console in a new project, initialize the working directory:

```bash
terraform init
```

`init` prepares backends, providers, and modules declared by the configuration. Even if a project does not yet need external providers or modules, initialization prepares the Terraform working directory. When working in a team repository, follow the agreed lock file and initialization workflow.

Launch the console with the development variable set:

```bash
terraform console -var-file="development.tfvars"
```

If the project uses auto-loaded variable files like `terraform.tfvars` or `*.auto.tfvars`, Terraform loads them according to its naming rules. For environments with multiple variable files, explicitly passing `-var-file` prevents inspecting the wrong data. Additional variables can be passed with `-var`, paying attention to quoting rules for the shell in use.

To end the session, type `exit` or press `Ctrl+D` on terminals supporting EOF. On some Windows terminals, the end-of-input key combination may differ; using `exit` is easy to remember and consistent.

## 3. Reading Variable Values, Locals, and Data Types

In the console, you can reference input variables with `var.<name>` and locals with `local.<name>`.

With the example above:

```hcl
> var.environment
"development"

> var.application_name
"catalog"

> local.name_prefix
"catalog-development"

> local.subnet_names
[
  "private-a",
  "private-b",
  "private-c",
]
```

When an expression returns an object or map, the console displays attributes and values so the user can inspect the structure:

```hcl
> local.subnet_map
{
  "private-a" = "10.20.1.0/24"
  "private-b" = "10.20.2.0/24"
  "private-c" = "10.20.3.0/24"
}
```

### Using `type` to Inspect Types

The `type` function is a console-only utility in Terraform for viewing the type of an expression. It is not a function that can be called in regular `.tf` configurations.

```hcl
> type(var.environment)
string

> type(var.subnet_cidrs)
list(string)

> type(var.common_tags)
map(string)

> type(local.subnet_map)
object({
    "private-a": string,
    "private-b": string,
    "private-c": string,
})
```

Exact formatting may vary depending on the Terraform version and the value being inspected. The key is confirming the outermost type and nested structure. If a value expected to be a map is actually a list or object, inspect the expression producing that value before passing it to a resource.

## 4. Testing Operators and Conditional Expressions

HCL supports arithmetic, comparison, logical, and string interpolation operations. The console lets you test small calculations to verify precedence and results before using them in configurations.

### Arithmetic and Comparison Operators

```hcl
> 3 * 4 + 2
14

> 10 % 3
1

> 5 >= 3
true

> "production" == "development"
false
```

### Logical Operators

```hcl
> true && false
false

> true || false
true

> !false
true
```

`&&` and `||` are commonly used to combine conditions. Test each side separately in the console if a long expression returns an unexpected result.

### Conditional Expressions

A conditional expression has the form:

```hcl
condition ? true_value : false_value
```

Example determining instance count:

```hcl
> var.environment == "production" ? 3 : 1
1
```

Or creating an environment-based suffix:

```hcl
> var.environment == "production" ? "prod" : "nonprod"
"nonprod"
```

Both result branches need compatible types so Terraform can determine a common type. If one branch returns a list and the other returns a single string, the expression can fail or result in unintended conversions. Check the type of each branch and keep the same structure when required by the configuration.

## 5. Testing `for` Expressions with Lists, Maps, and Objects

A `for` expression creates a new collection from an existing collection. It is a key tool for normalizing inputs, filtering elements, or converting lists to maps before using `for_each`.

### Transforming Lists

Suppose `var.subnet_cidrs` contains a list of CIDRs:

```hcl
> [for name in local.subnet_names : upper(name)]
[
  "PRIVATE-A",
  "PRIVATE-B",
  "PRIVATE-C",
]
```

The example above shows how to transform each element from subnet name to uppercase. You can use `for` to construct labels or name strings:

```hcl
> [for name in local.subnet_names : "${local.name_prefix}-${name}"]
[
  "catalog-development-private-a",
  "catalog-development-private-b",
  "catalog-development-private-c",
]
```

### Filtering Elements with an `if` Condition

```hcl
> [for name in local.subnet_names : name if endswith(name, "-a")]
[
  "private-a",
]
```

The `if` clause at the end of the expression retains elements matching the condition. If the result is empty, inspect the source data and filter condition separately.

### Creating a Map from a List

```hcl
> {for index, name in local.subnet_names : name => index}
{
  "private-a" = 0
  "private-b" = 1
  "private-c" = 2
}
```

In the expression above, `index` is the index and `name` is the value of each element. The `{ key => value }` form creates a map or object depending on the resulting structure. If multiple elements produce the same key, Terraform raises a duplicate key error; when you want to collect multiple values per key, use `...` to enable grouping mode.

Example of grouping mode:

```hcl
> {for name in ["api-a", "api-b", "worker-a"] : substr(name, length(name) - 1, 1) => name...}
{
  "a" = [
    "api-a",
    "worker-a",
  ]
  "b" = [
    "api-b",
  ]
}
```

When testing map-producing expressions, confirm keys are unique or grouping mode is used intentionally. This is especially important if the result is passed to `for_each`, since keys help determine instance addresses in state.

## 6. Testing Collection Functions

Terraform has many functions to transform lists, maps, sets, and objects. The console helps inspect the exact structure after each step.

| Function | Purpose | Example Expression |
| --- | --- | --- |
| `length` | Count elements or string length | `length(var.subnet_cidrs)` |
| `concat` | Concatenate multiple lists | `concat(["web"], ["api", "worker"])` |
| `flatten` | Flatten nested lists | `flatten([["a"], ["b", "c"]])` |
| `distinct` | Remove duplicates, preserving first occurrence order | `distinct(["a", "b", "a"])` |
| `sort` | Sort a list of strings | `sort(["worker", "api"])` |
| `compact` | Remove empty strings from a string list | `compact(["api", "", "worker"])` |
| `toset` | Convert collection to a set, removing duplicates | `toset(["api", "api", "worker"])` |
| `keys` | Get list of map/object keys | `keys(var.common_tags)` |
| `values` | Get list of map/object values | `values(var.common_tags)` |
| `merge` | Merge multiple maps/objects; later keys override duplicate keys | `merge({team = "ops"}, {team = "platform"})` |

Test several expressions:

```hcl
> length(var.subnet_cidrs)
3

> concat(["web"], ["api", "worker"])
[
  "web",
  "api",
  "worker",
]

> flatten([["a"], ["b", "c"]])
[
  "a",
  "b",
  "c",
]

> distinct(["api", "worker", "api"])
[
  "api",
  "worker",
]

> merge({team = "ops"}, {team = "platform", cost_center = "42"})
{
  "cost_center" = "42"
  "team" = "platform"
}
```

In a `merge` expression, later maps take precedence on duplicate keys. If the final result is not as expected, test each map individually and merge incrementally to identify the override source.

### Converting Between List, Set, and Map

```hcl
> toset(["api", "worker", "api"])
toset([
  "api",
  "worker",
])

> tomap({development = "small", production = "large"})
{
  "development" = "small"
  "production" = "large"
}
```

Sets do not preserve order and cannot contain duplicate elements. Do not convert a list to a set if order or multiplicity matters. When using a collection for `for_each`, verify that keys are stable and contain no unknown data.

## 7. Testing String Functions and Name Formatting

Resource names, tags, and module names are often built from multiple parts. String functions can be tested directly in the console.

| Function | Purpose | Example |
| --- | --- | --- |
| `lower` / `upper` | Convert to lowercase / uppercase | `lower("PROD")` |
| `trimspace` | Remove leading and trailing whitespace | `trimspace(" api ")` |
| `replace` | Replace substring | `replace("api_service", "_", "-")` |
| `join` | Join a string list into a single string | `join("-", ["catalog", "prod"])` |
| `split` | Split a string into a list | `split(",", "web,api,worker")` |
| `format` | Format string using a pattern | `format("%s-%02d", "node", 3)` |
| `substr` | Extract part of a string | `substr("terraform", 0, 4)` |
| `startswith` / `endswith` | Check prefix / suffix | `startswith("prod-api", "prod")` |

Example building resource names:

```hcl
> lower(replace("${var.application_name}_${var.environment}", "_", "-"))
"catalog-development"

> join("-", [var.application_name, var.environment, "private"])
"catalog-development-private"

> format("%s-%02d", "worker", 3)
"worker-03"
```

If resource names must follow platform character limits, the console can help verify length and string format before passing them to resource attributes:

```hcl
> length(local.name_prefix)
19

> can(regex("^[a-z0-9-]+$", local.name_prefix))
true
```

`regex` finds a matching pattern and raises an error if there is no match; `can` converts evaluation success or failure into a boolean for checking. The check expression here only illustrates a rule for lowercase letters, digits, and hyphens; actual limits depend on the resource type and provider.

## 8. Testing Lookup, Default Value, and Error-Handling Functions

`lookup`, `try`, `can`, and `coalesce` are commonly used when input data may be missing or needs checking before use.

### `lookup`: Looking Up a Key in a Map

```hcl
> lookup(var.common_tags, "owner", "unknown")
"platform"

> lookup(var.common_tags, "cost_center", "unassigned")
"unassigned"
```

The syntax `lookup(map, key, default)` returns the value for the key if present, or the default otherwise. This function is useful when a tag is optional and a module needs a fallback value.

### `coalesce`: Choosing the First Non-Null and Non-Empty Value

```hcl
> coalesce(null, "", "development")
"development"
```

`coalesce` is suitable when values are allowed to be `null` or empty strings. Arguments must have compatible types. Do not supply arbitrary defaults if missing data should be treated as a configuration error.

### `try`: Choosing the First Expression Without a Dynamic Error

```hcl
> try(var.common_tags["owner"], "unknown")
"platform"

> try(var.common_tags["missing"], "unknown")
"unknown"
```

`try` is useful when accessing attributes or keys that may not exist, or when handling dynamic evaluation errors. However, do not wrap every expression in `try` to mask errors. Use it only for genuinely optional data and supply meaningful fallback values.

### `can`: Checking Whether an Expression Can Be Evaluated

```hcl
> can(regex("^catalog-", local.name_prefix))
true

> can(var.common_tags["missing"])
false
```

`can` returns `true` if the expression can be evaluated successfully and `false` if it produces a dynamic error. It commonly appears inside variable `validation` blocks to produce intentional error messages.

## 9. Testing Numeric and Networking Functions

In infrastructure modules, numeric and CIDR expressions are commonly used to compute counts, sizes, or network subdivisions.

### Numeric Functions

```hcl
> max(2, 5, 3)
5

> min(2, 5, 3)
2

> ceil(2.2)
3

> floor(2.8)
2

> abs(-7)
7
```

You can test formulas for calculating replica counts or capacity:

```hcl
> max(1, 3 - 1)
2

> ceil(10 / 3)
4
```

Verify input types and rounding rules. For resource counts, the final result must satisfy the requirements of the receiving argument.

### CIDR Functions

Terraform provides networking functions for subnet calculations:

- `cidrhost(prefix, hostnum)` returns the IP address at the host index within the range.
- `cidrnetmask(prefix)` returns the IPv4 subnet mask.
- `cidrsubnet(prefix, newbits, netnum)` creates a subnet from a network range.
- `cidrsubnets(prefix, newbits...)` creates a sequence of subnets according to additional bit lengths.

Test in the console:

```hcl
> cidrhost("10.20.1.0/24", 10)
"10.20.1.10"

> cidrnetmask("10.20.1.0/24")
"255.255.255.0"

> cidrsubnet("10.20.0.0/16", 8, 1)
"10.20.1.0/24"

> cidrsubnet("10.20.0.0/16", 8, 2)
"10.20.2.0/24"
```

In `cidrsubnet`, `newbits` is the number of additional bits borrowed to create subnets and `netnum` identifies which subnet within the range. When testing network addresses, verify prefixes, additional bit counts, and parent range bounds to avoid creating overlapping or out-of-range subnets.

## 10. Checking `null`, Unknown Values, and Resource-Dependent Results

Not every expression can return a concrete value immediately when opening the console. Terraform distinguishes known values, `null`, and unknown values.

### `null` as an Unprovided Value

```hcl
> null
null

> coalesce(null, "fallback")
"fallback"
```

`null` can represent an attribute that is not provided. When passed to a resource argument, Terraform usually treats `null` as omitting the attribute to apply configuration or provider defaults, though exact behavior depends on the schema.

### Unknown Values

A resource attribute may only be known after a provider creates or reads the resource. For example, an automatically assigned IP address or platform-generated ID may not have a value at plan time.

In the console, an expression referencing an unknown attribute may display as `(known after apply)` or an unknown representation depending on the Terraform version. This is not necessarily an error. Terraform is indicating there is not enough information yet to compute a concrete result.

Three situations can be distinguished:

| Result | Meaning | How to Handle |
| --- | --- | --- |
| Concrete value | Expression was fully evaluated. | Compare against expected result. |
| `null` | Value is unprovided or intentionally returned by expression. | Check default, nullable, and attribute schema. |
| Unknown | Value depends on information only available during plan/apply or from an unknown resource. | Consider using console with `-plan` or checking after the resource exists. |

### Using `terraform console -plan`

By default, the console evaluates in the context of the current configuration and state. When you need to view expressions against the expected state of a plan, run:

```bash
terraform console -plan -var-file="development.tfvars"
```

`-plan` mode instructs Terraform to generate a plan before opening the console. Therefore, it may require backends, credentials, providers, and platform connectivity to refresh or compute changes. This is a planning operation, not an apply; however, use the right workspace and environment because planning may query live infrastructure.

For example, if a local is computed from a resource attribute:

```hcl
locals {
  service_endpoint = "https://${example_service.api.hostname}"
}
```

If `hostname` is not yet known in current state, the console usually cannot show a concrete endpoint. When a plan has enough information to predict that value, `terraform console -plan` can give a more useful result. If the attribute is still only assigned after apply, the value may remain unknown.

## 11. Tracing Complex Expressions Step by Step

When a local combines multiple functions and collections, do not test the entire expression as a single monolith. Break it into smaller expressions and inspect intermediate results.

Example configuration:

```hcl
locals {
  enabled_services = [
    "api",
    "worker",
    "scheduler",
  ]

  service_tags = {
    owner       = "platform"
    environment = var.environment
  }

  service_names = [
    for name in local.enabled_services :
    "${var.application_name}-${var.environment}-${name}"
  ]

  service_config = {
    for name in local.enabled_services : name => {
      full_name = "${var.application_name}-${var.environment}-${name}"
      tags      = local.service_tags
    }
  }
}
```

In the console, inspect step by step:

```hcl
> local.enabled_services
> type(local.enabled_services)
> local.service_tags
> local.service_names
> type(local.service_names)
> local.service_config
> type(local.service_config)
```

If `local.service_names` is wrong, check `var.application_name` and `var.environment` first. If `service_config` has unexpected keys, check the source list and the key-building expression. Breaking it down identifies the first transformation producing an incorrect result.

An effective practice workflow:

1. Evaluate each input variable to confirm values and types.
2. Evaluate simple locals before dependent locals.
3. Test each function with small, predictable data.
4. Test `for` expressions on a small collection.
5. Reassemble parts and compare the result type against the target attribute.
6. Once the expression is correct, run `terraform validate` and `terraform plan`.

## 12. Common Errors When Using the Console

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `terraform` command not found | CLI is not installed or installation directory is not in `PATH`. | Check `terraform version` and executable path before opening the console. |
| Console asks to run init | Working directory has not been initialized or dependencies are not ready. | Run `terraform init` in the right root module and retry. |
| Variable does not have expected value | Correct `.tfvars` file, environment variable, or `-var` argument was not loaded. | Reopen the console with the appropriate `-var-file` and check `var.<name>`. |
| `Unsupported attribute` | Accessing a non-existent attribute or confusing an object with a map/list. | Use `type(...)` and print the parent value to see the real structure. |
| `Invalid index` | Index out of bounds or using a key missing from the collection. | Check `length`, `keys`, and the index/key value. |
| `Invalid function argument` | Function received incompatible argument types or count. | Test each argument separately, inspect types with `type(...)`, and check function docs. |
| Result is unknown | Expression depends on an unknown attribute. | Check state, try `terraform console -plan` if appropriate, or inspect after resources exist. |
| Results differ across environments | Different workspace, state, variable set, CLI version, or provider. | Confirm directory, workspace, input variables, and dependency versions before comparing. |

When encountering errors, record the console launch command, working directory, workspace, and variable files used. These factors are part of the expression evaluation context.

## 13. The Console in Development and CI/CD Workflows

The console is primarily an interactive tool for development and diagnostics. It helps authors test expressions before committing, while CI/CD pipelines need automated checks that produce consistent results.

A workflow can combine the following steps:

```mermaid
flowchart TD
    A[Edit HCL expressions] --> B[Test expressions in terraform console]
    B --> C[terraform fmt and validate]
    C --> D[Review configuration diff]
    D --> E[CI runs terraform plan]
    E --> F[Review plan]
    F --> G{Approved?}
    G -- Not yet --> A
    G -- Yes --> H[Apply per environment workflow]
```

In CI/CD, do not rely on someone having tested the console manually. Turn important rules into input variable `validation`, check conditions, module tests, or appropriate plan steps. This lets the pipeline detect errors automatically when configurations change.

The console can read state and, depending on mode, create plans to evaluate expressions. Therefore, only open the console in authorized directories and workspaces; avoid pasting outputs containing sensitive information into widely shared logs. Do not use the console as a secret store or for manual state edits.

## 14. Hands-On Exercise

Suppose a module receives the following variables:

```hcl
variable "environment" {
  type = string
}

variable "services" {
  type = map(object({
    enabled = bool
    port    = number
  }))
}

locals {
  active_services = {
    for name, config in var.services : name => config
    if config.enabled
  }

  active_ports = [
    for name, config in local.active_services : config.port
  ]
}
```

Sample values in `development.tfvars`:

```hcl
environment = "development"

services = {
  api = {
    enabled = true
    port    = 8080
  }
  worker = {
    enabled = false
    port    = 9090
  }
  scheduler = {
    enabled = true
    port    = 7070
  }
}
```

Open the console:

```bash
terraform console -var-file="development.tfvars"
```

Complete the following tasks:

1. Print `var.environment` and `type(var.environment)` to confirm the value and type.
2. Print `var.services` and `type(var.services)` to inspect the nested object structure inside the map.
3. Print `local.active_services` to confirm only enabled services remain.
4. Print `local.active_ports` and `length(local.active_ports)` to verify the port list.
5. Use a `for` expression to create a map from service name to `"name:port"` string.
6. Use `keys(local.active_services)` to get the list of active services.

Reference expression for task 5:

```hcl
{for name, config in local.active_services : name => "${name}:${config.port}"}
```

The expected result for `local.active_ports` is a list of two numbers `8080` and `7070`; ordering follows the source collection in the expression. If the result differs, check `var.services`, the `config.enabled` condition, and the type of `port` step by step.

## 15. Checklist Before Ending a Console Session

- Did you open the console in the right root module and workspace?
- Did you load the right variable file for the environment under test?
- Did you inspect the values and types of critical input variables?
- Did you test each part of complex expressions instead of only checking the final result?
- Did you confirm collection types and structures before passing them to `for_each`, resources, or modules?
- Did you distinguish `null` from unknown values?
- If using `-plan`, do you understand that Terraform will generate a plan and may query backends/providers?
- Did you run `terraform validate` and `terraform plan` after editing the configuration?
- Did you review the plan and follow the approval workflow before applying?

## Conclusion

`terraform console` helps test HCL expressions in the project's context by allowing you to enter expressions and observe returned values immediately. Combining checks of variables, locals, data types, operators, `for` expressions, and collection, string, numeric, or CIDR functions enables developers to isolate errors step by step. By understanding the boundary between known values, `null`, and unknown values, and verifying results with validate and plan, teams can build testable expressions and deploy infrastructure in a controlled manner.
