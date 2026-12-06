# Conditional Resource Creation and Handling Outputs When Resources Do Not Exist

The HCL snippets in this lesson are scenario-specific examples. When combining them into an actual module, merge duplicate variable and resource declarations into a single declaration, and add the child module's inputs/outputs according to the interface used in the examples.

In Terraform, not every resource needs to exist in every environment or every deployment. A monitoring server may only be needed in production; a log group may only be created when auditing is enabled; a backup module may only be used for critical storage systems. HCL provides `count` and `for_each` to conditionally create resources, data sources, or modules.

When an object may not be created, referencing and publishing outputs must also account for the zero-instance case. If the configuration still accesses element `[0]` when the instance count is zero, Terraform will report an error. This lesson explains how to create resources conditionally, choose between `count` and `for_each`, and design safe outputs when resources do not exist in a Terraform module.

## 1. Creating Optional Resources with count

`count` determines the number of instances of a resource, data source, or module. For an optional resource with only two states (enabled/disabled), a conditional expression typically returns `1` or `0`:

```hcl
variable "enable_monitoring" {
  description = "Whether to create the monitoring server"
  type        = bool
  default     = false
}

variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_instance" "monitoring" {
  count = var.enable_monitoring ? 1 : 0

  ami           = var.ami_id
  instance_type = var.instance_type
  tags = {
    Name = "monitoring"
  }
}
```

When `enable_monitoring` is `true`, Terraform manages one instance at `aws_instance.monitoring[0]`. When the value is `false`, `count` is `0` and the resource has no instances in the current configuration.

`count` can also create multiple instances using an integer greater than one. In that case, Terraform assigns indices from `0` to `count - 1` to each instance. For toggling a single resource on or off, the `condition ? 1 : 0` pattern is common and easy to read.

## 2. Avoiding Element Access When count Is Zero

A resource using `count` is referenced as a collection. Therefore, the expression `aws_instance.monitoring.id` is invalid when the resource uses `count`; you must reference a specific instance or use a splat expression to retrieve attributes from all instances.

The following example can cause an error when `enable_monitoring` is `false`:

```hcl
output "monitoring_instance_id" {
  value = aws_instance.monitoring[0].id
}
```

When `count = 0`, there is no element at index `0`. Terraform cannot retrieve `id` from a non-existent instance. There are several appropriate ways to handle this depending on the output contract the module wants to expose.

### Using one with a Splat Expression

For an optional resource that has at most one instance, `one` is a concise way to return either a single value or `null`:

```hcl
output "monitoring_instance_id" {
  description = "Monitoring server ID; null if not created"
  value       = one(aws_instance.monitoring[*].id)
}
```

The splat expression `aws_instance.monitoring[*].id` produces a list of instance IDs. The `one` function handles that list as follows:

| Element Count | Result of `one(...)` |
| --- | --- |
| 0 | `null` |
| 1 | The single value in the list |
| Greater than 1 | Error because the function requires at most one element |

This clearly expresses the meaning of the output: the module can provide an ID if the resource is enabled, or `null` if the resource was not created. Only use `one` when logic guarantees the list has at most one element.

### Using a Conditional Expression

You can check the same condition used to create the resource:

```hcl
output "monitoring_instance_id" {
  value = var.enable_monitoring ? aws_instance.monitoring[0].id : null
}
```

When the condition is `false`, the `[0]` access branch is not evaluated and the output is `null`. This approach is easy to understand when the resource creation condition is simple and applied consistently. However, if the resource creation logic changes without updating the output expression accordingly, the two conditions can drift out of sync. `one` binds directly to the instance collection and therefore typically avoids duplicating logic.

### Using try When Access Might Error

`try` can return a fallback value if an access expression encounters a dynamic error:

```hcl
output "monitoring_instance_id" {
  value = try(aws_instance.monitoring[0].id, null)
}
```

This example returns `null` when element `[0]` does not exist. `try` is useful when handling heterogeneous input structures or keys that may be absent. For a resource with `count` where the goal is to get a single value or `null`, `one(resource[*].attribute)` usually expresses intent more clearly.

`try` is not a mechanism to ignore all Terraform errors. It handles errors arising during expression evaluation; static reference errors such as a non-existent resource name still need to be fixed in the configuration.

## 3. Decision Diagram and Output Results

Simple flow of an optional resource using `count`:

```mermaid
flowchart TD
  A[Read enable_monitoring variable] --> B{Is it enabled?}
  B -->|Yes| C[count = 1]
  B -->|No| D[count = 0]
  C --> E[Create instance]
  D --> F[No instance]
  E --> G[one(splat) returns ID]
  F --> H[one(splat) returns null]
```

The key point is that the output must match the actual number of instances. If a resource can have multiple instances, return a list of IDs instead of using `one`:

```hcl
output "monitoring_instance_ids" {
  description = "List of monitoring server IDs"
  value       = aws_instance.monitoring[*].id
}
```

When there are no instances, the list output returns an empty list. This is a different contract from a single output returning `null`; choose the result type that matches how calling modules will consume the data.

## 4. Using for_each When Stable Instance Identifiers Are Needed

`for_each` creates one instance per element in a map or `set(string)`. Each instance is identified by a key rather than an index:

```hcl
variable "create_optional_services" {
  description = "Set of optional service names to create"
  type        = set(string)
  default     = []
}

resource "aws_cloudwatch_log_group" "service" {
  for_each = var.create_optional_services

  name              = "/services/${each.key}"
  retention_in_days = 30
}
```

If the set is empty, Terraform creates no log groups. If the set contains `api` and `worker`, Terraform creates two instances with addresses:

- `aws_cloudwatch_log_group.service["api"]`
- `aws_cloudwatch_log_group.service["worker"]`

`each.key` is the key or identifying element; `each.value` is the corresponding value when using a map. With `set(string)`, the key and value are the same string.

`for_each` is suitable when each instance has its own identity, such as a service name, subnet, permission group, or per-environment configuration. Stable keys help Terraform track the right instances as the set of elements changes.

## 5. Conditionally Creating or Omitting an Entire Resource Group

To toggle a group of resources using `for_each`, you can return an empty map or set when the condition is off:

```hcl
variable "enable_audit" {
  description = "Whether to create the audit log group"
  type        = bool
  default     = false
}

locals {
  audit_keys = var.enable_audit ? toset(["audit"]) : toset([])
}

resource "aws_cloudwatch_log_group" "audit" {
  for_each = local.audit_keys

  name              = "/platform/${each.key}"
  retention_in_days = 90
}
```

When `enable_audit` is `true`, the collection has the `audit` key and one log group is created. When the variable is `false`, the collection is empty and there are no instances. This keeps instance addresses stable by key, independent of list element position.

For multiple distinct configurations, use a map so each key binds to a configuration object:

```hcl
variable "enable_optional_endpoints" {
  type    = bool
  default = false
}

locals {
  optional_endpoints = var.enable_optional_endpoints ? {
    internal = {
      path        = "/internal"
      description = "Internal endpoint"
    }
    health = {
      path        = "/health"
      description = "Health check endpoint"
    }
  } : {}
}

resource "example_endpoint" "optional" {
  for_each = local.optional_endpoints

  name        = each.key
  path        = each.value.path
  description = each.value.description
}
```

The `example_endpoint` resource is a generic example; in a real module, replace it with a resource provided by the provider in use. When the condition is off, the map is empty so no endpoints are created. When enabled, each key is a stable address and each value holds the corresponding configuration.

## 6. Choosing count or for_each?

Both meta-arguments can create resources conditionally, but they fit different identity models:

| Criterion | `count` | `for_each` |
| --- | --- | --- |
| Instance identifier | Index `[0]`, `[1]`, ... | Map key or `set(string)` element |
| Suitable case | One optional resource or multiple equivalent instances | A set of resources with distinct identities or configurations |
| Access | `resource.name[0]` or splat `[*]` | `resource.name["key"]` |
| When an element is removed | Subsequent indices may shift according to the list | Remaining keys keep their identities |
| Multiple-instance output | List via splat | Map via `for` expression |

Practical rules:

- Choose `count = condition ? 1 : 0` for a single resource that only has an on/off state.
- Choose `for_each` when instances have distinct names or keys, or need per-element configuration.
- Never use both `count` and `for_each` in the same resource or module block.
- Avoid using `count` for a list whose elements are frequently added or removed in the middle if instance identity must remain stable.

## 7. Handling Outputs of Resources Using for_each

A resource using `for_each` is represented as a map of instances. You can publish all results as a map using a `for` expression:

```hcl
output "service_log_group_names" {
  description = "Log group names by service"
  value = {
    for key, log_group in aws_cloudwatch_log_group.service :
    key => log_group.name
  }
}
```

If there are no instances, the `for` expression over an empty map returns an empty map. This is usually the best choice when callers need to process the entire set of resources and want to clearly distinguish "no elements" from "missing a single value".

If the module only cares about one specific key that might not exist, use `try` to return `null`:

```hcl
output "audit_log_group_name" {
  description = "Audit log group name; null if audit is disabled"
  value       = try(aws_cloudwatch_log_group.audit["audit"].name, null)
}
```

Access the `audit` key only when it exists. If the key is absent, `try` returns `null`. When checking an optional key from an input map, use the exact business key instead of taking the first element by position.

## 8. Handling Outputs When a Module Uses count or for_each

Module blocks also support `count` and `for_each`. Therefore, module outputs can become a collection of instances instead of a single object.

Example of an optional module using `count`:

```hcl
module "monitoring" {
  source = "./modules/monitoring"
  count  = var.enable_monitoring ? 1 : 0

  environment = var.environment
}

output "monitoring_endpoint" {
  description = "Monitoring endpoint; null if module is not created"
  value       = one(module.monitoring[*].endpoint)
}
```

When `count` is `0`, the splat returns an empty list and `one` returns `null`. When `count` is `1`, `one` returns the `endpoint` output of the single module instance.

With a module using `for_each`, you can publish a map output:

```hcl
module "service" {
  source   = "./modules/service"
  for_each = var.services

  service_name = each.key
  config       = each.value
}

output "service_endpoints" {
  value = {
    for name, service_module in module.service :
    name => service_module.endpoint
  }
}
```

The `service_endpoints` output preserves each module instance's key. When the input map is empty, the result is also an empty map.

## 9. Resource Creation Conditions Must Be Known During Planning

Terraform needs to know the instance count or key set for `count`/`for_each` during the plan phase to build the graph. Therefore, enable/disable conditions and keys must be determined before Terraform executes resource creation operations.

For example, an input variable can be used:

```hcl
variable "create_database" {
  type    = bool
  default = true
}

resource "aws_db_instance" "application" {
  count = var.create_database ? 1 : 0

  # Database configuration attributes are declared here.
}
```

Conversely, if `count` depends on an attribute only known after creating another resource, Terraform may not be able to determine the instance count during plan and will report an error. With `for_each`, map keys or set elements must be known beforehand; accompanying configuration values may have some attributes unknown until apply.

Design inputs so that the decision of whether to create a resource comes from variables, environment configuration, or data already known during plan. Do not use outputs only available after apply to decide instance counts within the same deployment graph.

## 10. Conditional Expressions and Data Types of Both Branches

Declare an input variable for the example:

```hcl
variable "use_large_instance" {
  type    = bool
  default = false
}
```

A conditional expression has the form `condition ? true_value : false_value`. Both branches must have compatible types so Terraform can determine the result type. When returning an optional value, `null` is commonly used to represent the absence of a result:

```hcl
locals {
  selected_instance_type = var.use_large_instance ? "m6i.large" : null
}
```

If the expression is used in a resource attribute, verify whether the provider accepts `null` and has appropriate default rules. `null` is not the same as an empty string, the number `0`, or boolean `false`; it indicates omitting a value for that attribute or output.

Do not have one branch return a string and the other return an object with an incompatible structure expecting Terraform to pick a type at runtime. Make the output data type explicit, or split the expression into locals with consistent types.

## 11. Null Outputs, Empty Collections, and Default Values

When a resource does not exist, there are three common output contracts:

| Output Type | Meaning | Example |
| --- | --- | --- |
| `null` | Absence of a single value | ID of an optional resource not created |
| Empty collection | No instances in the result set | Empty list of IDs or empty map of endpoints |
| Default value | Caller always receives a fallback value | Default description string or default port |

Choose according to data semantics. Do not return the string `"none"` instead of `null` if the output is used as an ID or ARN, because that string is still a value and could accidentally be passed to another resource.

Clear output examples:

```hcl
output "optional_bucket_arn" {
  description = "Bucket ARN; null if bucket is not created"
  value       = one(aws_s3_bucket.optional[*].arn)
}

output "worker_instance_ids" {
  description = "List of worker IDs, may be empty"
  value       = aws_instance.worker[*].id
}
```

Single outputs and collection outputs have different contracts. Output descriptions should state clearly what happens when no resource exists so calling modules do not have to guess.

## 12. Combining Conditions with Validation and Preconditions

Resource creation conditions are often based on input variables. Validate inputs to avoid conflicting configurations, such as requesting monitoring to be enabled without supplying a valid subnet or AMI.

Variable validation example:

```hcl
variable "ami_id" {
  type = string

  validation {
    condition     = length(trimspace(var.ami_id)) > 0
    error_message = "ami_id must not be empty."
  }
}
```

If a value is only required when a feature is enabled, you can validate the combined condition in the appropriate variable validation or use a `precondition` on the resource/module. Example:

```hcl
variable "monitoring_subnet_id" {
  type    = string
  default = null
}

resource "aws_instance" "monitoring" {
  count = var.enable_monitoring ? 1 : 0

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.monitoring_subnet_id

  lifecycle {
    precondition {
      condition     = !var.enable_monitoring || var.monitoring_subnet_id != null
      error_message = "A subnet ID is required when monitoring is enabled."
    }
  }
}
```

Validation and preconditions catch inputs that violate the contract earlier. They do not replace `count` or `for_each` conditions; they verify the validity of the chosen configuration. In real modules, ensure every referenced variable is declared with an appropriate type constraint.

## 13. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Invalid index on output | Resource has `count = 0` but `[0]` is still accessed | Use `one(resource[*].attribute)`, a conditional, or `try` |
| Cannot access resource with `.id` | Resource uses `count` or `for_each`, so it is a collection | Use `[index]`, `["key"]`, splat, or a `for` expression |
| Instance replaced unexpectedly | Using `count` on a list where elements are frequently added/removed in the middle | Switch to `for_each` with stable keys |
| Invalid count argument | `count` value is unknown during the plan phase | Use an input or value known at plan time |
| `for_each` cannot determine keys | Keys or set elements depend on values only available after apply | Derive keys from data known before plan |
| Output returns unexpected string | Using `"none"` or `""` to represent missing value | Choose `null` or an empty collection according to contract |
| `one` throws an error | Collection has more than one element | Use a list/map output or guarantee at most one instance |

When troubleshooting errors, inspect the actual `count`/`for_each`, the resource's collection type, the key or index being accessed, and the output contract. Do not simply wrap every expression in `try`, as that can hide design flaws.

## 14. Workflow for Designing Optional Resources

When building a module with resources toggled per environment, follow this sequence:

1. Determine whether the resource is a single optional instance or a set of instances with distinct identities.
2. Choose `count` for simple on/off cases; choose `for_each` for maps or sets with stable keys.
3. Ensure conditions and keys can be determined during the plan phase.
4. Design outputs to return `null`, an empty collection, or a default value according to data semantics.
5. Use `one` for collections of at most one element; use splats or `for` expressions for multiple instances.
6. Validate inputs with variable validation or preconditions when conditions depend on each other.
7. Run `terraform fmt -check`, `terraform validate`, and `terraform plan` for both enabled and disabled states.
8. Read the plan to confirm that when a feature is disabled, Terraform proposes deleting only the intended resource and does not affect other resources.

Example verification commands:

```bash
terraform fmt -check
terraform validate
terraform plan -var="enable_monitoring=true"
terraform plan -var="enable_monitoring=false"
```

The `plan` commands require all other mandatory variables of the module and an appropriate test environment. Do not run `apply` just to verify a conditional branch without a deployment request and corresponding approval.

## 15. Common Misconceptions

**"A resource with `count = 0` still exists for `[0]` references."** Incorrect. When count is zero, the instance collection is empty and there is no element at index 0.

**"Using `try` is enough to handle every optional output."** Incorrect. `try` only handles appropriate evaluation errors; for a `count` resource with at most one instance, `one(splat)` expresses intent more clearly.

**"`count` and `for_each` can be used together in one block."** Incorrect. Each resource or module block may choose only one instance-creation mechanism.

**"`for_each` is always equivalent to `count`."** Incorrect. `for_each` identifies instances by key, whereas `count` uses indices; this affects how Terraform tracks instances when the input collection changes.

**"An empty output and a null output have the same meaning."** Incorrect. `null` represents the absence of a single value; an empty collection represents a result set that currently has zero elements.

**"You can decide count using an ID that only appears after apply."** Incorrect. Terraform needs to know the instance count during plan to build the graph.

**"`depends_on` can replace a resource creation condition."** Incorrect. `depends_on` controls ordering; `count` and `for_each` determine the number and set of instances.

## 16. Self-Check Questions

1. When should `count = condition ? 1 : 0` be used to create an optional resource?
2. Why can referencing `resource.example[0].id` fail when `count = 0`?
3. What does `one(resource.example[*].id)` return when the collection is empty, has one element, or has multiple elements?
4. Why is `for_each` more suitable than `count` when each resource has a stable key?
5. How do you publish a map output for a resource using `for_each`?
6. Why must `for_each` keys be known during the plan phase?
7. Should you choose `null` or an empty collection for an output when the resource does not exist? Explain according to the module contract.
8. Distinguish the roles of `count`, `for_each`, validation, and `depends_on`.

Once able to answer these questions, learners can create resources and modules conditionally, choose the right instance identification mechanism, design safe outputs when resources are absent, and predict the changes Terraform will propose in a plan.
