# How Missing Values, Null, and Empty Strings Differ

When passing inputs to an Infrastructure as Code (IaC) configuration, three states are commonly confused: **omitting a value**, **providing `null`**, and **providing an empty string `""`**. They can lead to different outcomes: using a default value, omitting an attribute, or sending a zero-length string value to a provider or API.

This difference directly affects resource configurations, shared modules, environment variables, YAML/JSON data, and outputs between modules. In the **DEVOPS_IAC_FUNDAMENTALS** module, accurately understanding these input states helps describe desired infrastructure state precisely, prevent unintended changes, and maintain consistent behavior across environments.

## Three states to distinguish

### Missing or omitted value

A value is missing when a field, attribute, or variable is not supplied in the data source or module call. No explicit value is sent for that slot.

Example with an object:

```hcl
{
  name = "orders-api"
}
```

This object has a `name` attribute, but does not have a `description` attribute. If the data type or processing logic requires `description`, it must be explicitly specified whether the field is required, has a default, or may be omitted.

For Terraform input variables, if a required variable has no value and no `default`, Terraform reports an error when that value is needed. If the variable has a `default` and the caller does not pass it, Terraform uses the default value.

### Null value

`null` represents the absence of a value in the semantics of the data type or configuration language. In Terraform, `null` is a special value that can be assigned to a variable, attribute, or expression.

Example:

```hcl
variable "description" {
  type    = string
  default = null
}

locals {
  resource_description = var.description
}
```

Here, the variable evaluates to `null` when not passed and no other default is set. When `null` is assigned to a resource argument, Terraform generally treats that argument as unset and lets the provider or API apply its default behavior. The exact final meaning still depends on the resource schema, provider, and API.

`null` is not the literal string `"null"`. A string containing `null` is still a regular string value.

### Empty string

An empty string `""` is a valid string value of length zero. It has been explicitly provided and can mean “set the attribute to an empty string”.

```hcl
variable "description" {
  type    = string
  default = ""
}
```

If a caller passes `description = ""`, Terraform receives an empty string. The provider may accept it, reject it, or interpret it according to the API contract. You should not assume an empty string is equivalent to omitting the attribute.

A whitespace-only string, such as `"   "`, is also not an empty string. If business logic treats whitespace-only values as invalid or equivalent to empty, normalize with `trimspace` and validate explicitly.

## Quick comparison table

| State | Example | Meaning | Typical behavior |
| --- | --- | --- | --- |
| Missing | No `description` key | Field not provided | May use default, or error if required |
| Null | `description = null` | Value representing absence | May cause attribute to be omitted; depends on tool/provider semantics |
| Empty string | `description = ""` | String of length 0 explicitly provided | May be sent as an explicit value |
| Whitespace string | `description = "   "` | String containing whitespace characters | Usually distinct from empty string until normalized |
| Literal string `null` | `description = "null"` | String containing four characters | Not a null value |

The key point to remember is that “no data provided”, “no value semantically”, and “a value whose content is empty” are three distinct intentions. Input contracts must specify clearly which intentions are allowed.

## How Terraform handles input variables

An input variable can have a `default` and a `nullable` attribute.

```hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "description" {
  type     = string
  default  = null
  nullable = true
}

variable "environment" {
  type     = string
  nullable = false
}
```

Important cases:

- `region` is not passed: Terraform uses `"ap-southeast-1"`.
- `description` is not passed: Terraform uses `null` since that is its default.
- `description` is passed as `""`: Terraform receives an empty string.
- `description` is passed as `null` and `nullable = true`: the variable can accept `null`.
- `environment` has no default and is not passed: Terraform reports a missing required value.
- `environment` is passed as `null` while `nullable = false`: Terraform rejects the null value.

`nullable = false` controls whether a variable is permitted to receive `null`. It does not turn an empty string into a business-valid value; if empty strings are unacceptable, validation must be added.

Example validating a required string:

```hcl
variable "environment" {
  type     = string
  nullable = false

  validation {
    condition     = trimspace(var.environment) != ""
    error_message = "environment must be a non-empty string and not contain only whitespace."
  }
}
```

There are two layers of control here: `nullable = false` blocks null; `validation` blocks empty strings and whitespace-only strings. This causes errors to surface close to the input source rather than failing late when the provider calls the API.

## Optional attributes in objects

Terraform supports optional attributes in object type constraints. You can use `optional(type)` or `optional(type, default)`.

```hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string)
    port        = optional(number, 8080)
  })
}
```

With the type above:

- `name` is required.
- If `description` is omitted, the attribute receives `null`.
- If `description = null`, the attribute still receives `null` because no separate default is declared.
- If `port` is omitted or passed as `null`, the default value `8080` is used.
- If `description = ""`, it is an explicit empty string and remains distinct from `null`.

Example module call:

```hcl
module "orders_api" {
  source = "./modules/service"

  service = {
    name = "orders-api"
    # description is omitted
    port = 9000
  }
}
```

Designing explicit object types gives modules stable input contracts. Use `optional(string)` when an attribute can be absent and downstream logic needs to distinguish null. Use `optional(string, "...")` when you want a default value applied for both omitted attributes and explicit null values.

## Checking missing keys vs. keys with null values

With maps, you need to distinguish a non-existent key from an existing key whose value is null. The `lookup` function returns the default when the key is absent from the map; if the key exists with a null value, the result remains null.

```hcl
variable "settings" {
  type = map(string)
  default = {
    # region is not declared
    description = ""
    owner       = null
  }
}

locals {
  has_region  = contains(keys(var.settings), "region")
  region      = lookup(var.settings, "region", "ap-southeast-1")
  description = lookup(var.settings, "description", "default description")
  owner       = lookup(var.settings, "owner", "platform-team")
}
```

In this example:

- `region` has no key, so `lookup` returns the default.
- `description` has a key with an empty string, so the result stays `""` instead of using the default.
- `owner` has a key with a null value, so the result is null instead of using the `lookup` default.
- `contains(keys(...), "region")` lets you determine whether the key exists.

If you need to distinguish all three cases, check key existence first, then check for null, and finally check for an empty string. Do not use a single fallback operation if business logic needs to preserve that distinction.

## Common functions and semantic pitfalls

### `lookup`

`lookup(map, key, default)` uses the default value when the key does not exist. It does not replace null or an empty string on an existing key.

```hcl
lookup(var.tags, "owner", "unknown")
```

If `owner` is absent from the map, the result is `"unknown"`. If `owner = ""`, the result is an empty string. If `owner = null` and the data type permits it, the result is null.

### `coalesce`

`coalesce` returns the first value that is neither null nor an empty string. Thus, it is useful when you want a fallback for both null and `""`:

```hcl
locals {
  effective_name = coalesce(var.name, "unnamed-service")
}
```

Do not use `coalesce` if you need to distinguish null from an empty string, because it treats both as values to skip. A whitespace-only string is not an empty string; use `trimspace` if you want to strip whitespace before choosing a fallback.

### `try` and `can`

`try` returns the first expression that produces no error; `can` tests whether an expression can be evaluated without error. They are helpful when handling inconsistent input structures, but **are not null checks**.

```hcl
locals {
  optional_name = try(var.config.name, null)
  has_name_path = can(var.config.name)
  name_is_null  = local.has_name_path ? local.optional_name == null : false
}
```

If `var.config.name` exists and holds null, `try` still returns null because evaluating the expression did not error. Only when the attribute does not exist and accessing it causes an error does `try` move on to the fallback value.

### `trimspace` and empty-string checks

`trimspace` removes whitespace from both ends of a string. It can be combined with validation to reject empty or whitespace-only strings:

```hcl
condition = trimspace(var.owner) != ""
```

Only normalize this way when the data contract permits it. There are cases where whitespace is meaningful and must be preserved.

## Null in resource attributes

In Terraform, setting a resource argument to null generally means leaving that argument unconfigured. The provider may omit the field and let the API use its default, or apply custom behavior defined in its schema.

Illustrative example:

```hcl
variable "service_description" {
  type    = string
  default = null
}

resource "example_service" "api" {
  name        = "orders-api"
  description = var.service_description
}
```

`example_service` is an illustrative resource, not a resource from a specific provider. If `service_description` is null, how the provider handles the `description` field must be checked in the provider/API documentation. Some APIs distinguish an omitted field from a field explicitly sent as null; some APIs treat null as a request to clear or reset the attribute. You cannot infer the entire behavior from HCL syntax alone.

An empty string, on the other hand, can be sent as an explicit value:

```hcl
description = ""
```

The API may accept the empty string, reject it as invalid, or treat it as clearing the content. Test in a safe environment and read the API contract before adopting it as a convention for shared modules.

## Differences in YAML and JSON representation

External configuration sources also differ in how they represent these states. In YAML:

```yaml
service:
  name: orders-api
  description: ""
  owner: null
  # region is omitted
```

In JSON:

```json
{
  "service": {
    "name": "orders-api",
    "description": "",
    "owner": null
  }
}
```

In both examples:

- Absence of the `region` key means the key is missing.
- `description: ""` is an empty string.
- `owner: null` is a null value.

In YAML, a declaration such as `owner:` is commonly interpreted by parsers as null; write `owner: ""` to represent an empty string. Write `owner: "null"` to represent a string containing the characters `null`. When data passes through multiple parser or template layers, inspect the parsed data types rather than relying solely on visual text.

JSON has no `undefined` syntax. An omitted property in an object differs from a property with a null value. When serializing data, decide explicitly whether to omit the key or keep it with a null value. This distinction is especially critical for PATCH APIs, where omitting a field may mean “keep unchanged” while sending null may mean “clear the current value”. Exact rules always depend on the target API.

## Module outputs and inter-component contracts

A Terraform module output exposes a value for a parent module or external workflow to reference. An output value can be a string, number, object, collection, or null depending on the expression and module contract.

```hcl
output "service_endpoint" {
  value = var.publish_endpoint ? aws_lb.api.dns_name : null
}
```

In this example, the output can be null when the endpoint is not published. Consuming modules must handle that case before using the value as a URL or input to another resource.

If you want to expose an object with optional attributes, you can define an explicit contract:

```hcl
output "service_info" {
  value = {
    name     = "orders-api"
    endpoint = var.publish_endpoint ? aws_lb.api.dns_name : null
  }
}
```

The object above always has an `endpoint` key, though its value may be null. That differs from an object that lacks the `endpoint` key. If consumers need to distinguish between those two cases, the schema and object construction must be designed explicitly.

Sensitive outputs should be marked with `sensitive = true` when appropriate:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

`sensitive` causes Terraform to mask the value in certain CLI displays, but it does not mean the value is excluded from state or automatically encrypted everywhere it is stored. The state backend still requires encryption, access control, safe logging, and proper backup policies.

## Designing clear input contracts

An easy-to-use module should specify for each field:

1. Is the field required or optional?
2. If omitted, which default is used?
3. Is null allowed?
4. Is an empty string valid?
5. Is a whitespace-only string valid?
6. Does null mean omit the attribute, reset the value, or clear configuration on the target API?
7. Can outputs be null or omit attributes, and how must consuming modules handle them?

Example contract table:

| Attribute | Required | Allow null | Allow `""` | Behavior when missing |
| --- | --- | --- | --- | --- |
| `name` | Yes | No | No | Error |
| `description` | No | Yes | Yes if API accepts it | Use null to omit attribute |
| `port` | No | Per type and default | Not applicable to number | Use 8080 |
| `owner` | Per org policy | Possibly no | Usually no | Use default or error |

This is an example policy, not a universal rule for every module. Contracts must be grounded in business semantics and actual provider/API behavior.

## Testing all three states

Do not test only normal, populated input values. For every optional attribute, include the following cases:

| Test case | Input | What to verify |
| --- | --- | --- |
| Missing | Omit key or variable | Default or required-value error applies properly |
| Null | Pass `null` | Variable/attribute permits null; omit/reset behavior matches contract |
| Empty string | Pass `""` | Not accidentally converted to null or default |
| Whitespace only | Pass `"   "` | Validated or normalized according to specification |
| Valid value | Pass concrete value | Value propagates properly to resource |
| Wrong type | Pass number for string or malformed object | Error caught early with clear message |

With Terraform, you can use `terraform validate`, `terraform plan`, and an appropriate test framework to verify each scenario. Use test environments or mock/provider tests when operations could create real resources. Inspect the plan to confirm null and empty strings produce the expected behavior; do not merely verify that the configuration passes syntax checks.

## Common misconceptions

- **Assuming missing and null are always identical.** They may resolve to the same default in some constructs, yet still differ in maps, objects, and APIs.
- **Assuming null and `""` are equivalent.** Null denotes semantic absence of a value; an empty string is an explicit string value.
- **Assuming `lookup` replaces null with the default.** The default is only used when the key does not exist; an existing key with null still returns null.
- **Using `coalesce` when you need to distinguish null and empty strings.** `coalesce` skips both.
- **Assuming `try` detects null.** `try` catches evaluation errors; an expression evaluating to null without error is a valid result.
- **Assuming `nullable = false` bans empty strings.** Separate validation is required to reject empty or whitespace-only strings.
- **Assuming `sensitive` outputs are absent from state.** Sensitive primarily controls display; state still must be protected.
- **Assuming PATCH APIs always handle null identically.** Check the contract of each specific API.

## Self-check exercise

A module accepts a `service` object containing `name`, `description`, and `port`. `name` is required; `description` can be omitted; `port` defaults to 8080. Determine the expected result for the following inputs:

| Input | Question to answer |
| --- | --- |
| `{ name = "api" }` | Does `description` receive null or an empty string? What value does `port` receive? |
| `{ name = "api", description = null }` | Does this differ from omitting `description` with type `optional(string)`? |
| `{ name = "api", description = "" }` | What value is passed to the child module? |
| `{ name = "api", port = null }` | How does `optional(number, 8080)` handle null? |
| `{ name = "api", description = "   " }` | Is validation or trimspace needed? |

Hint: with `optional(string)` without a default, both an omitted attribute and an attribute passed as null become null; an empty string is preserved as-is. With `optional(number, 8080)`, the default value is used when the attribute is omitted or passed as null. A whitespace-only string remains a non-empty string unless normalized.

When designing IaC inputs and outputs, specify separate meanings for **missing**, **null**, and **empty strings**. Enforce them at the module boundary, validate types and content, and verify how the provider/API translates each value into resource changes. Clear contracts make configurations easier to reuse, plans more predictable, and reduce drift across environments.
