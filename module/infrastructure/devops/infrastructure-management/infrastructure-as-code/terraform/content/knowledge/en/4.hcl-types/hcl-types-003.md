# Distinguishing list, set, map, tuple, and object

In HCL, a value's data type determines how Terraform stores, accesses, and validates it. Five commonly used types are `list`, `set`, `map`, `tuple`, and `object`. They may look similar because all of them can hold multiple values, but they differ in element ordering, duplicate handling, access patterns, and data structure.

When writing Terraform configurations, choosing the right type keeps input declarations clear, catches invalid data early, and produces readable expressions. In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, these types appear in input variables, local values, outputs, module interfaces, and iteration expressions to describe reusable infrastructure.

## Objectives

After this lesson, learners will be able to:

- Distinguish collection types (`list`, `set`, `map`) from structural types (`tuple`, `object`).
- Choose the appropriate type for ordered data, unique data, or data with named attributes.
- Declare type constraints for variables and outputs in HCL.
- Access, convert, and iterate over values properly.
- Avoid common errors caused by type coercion, indeterminate ordering, or mismatched input structures.

## 1. Overview of the Five Data Types

Terraform groups these five types into two main categories:

- **Collection types:** `list`, `set`, `map`. Elements share the same element type; they differ in how elements are organized.
- **Structural types:** `tuple`, `object`. Types that describe the structure and the specific type of each position or attribute.

| Type | Category | Characteristics | Common access pattern |
| --- | --- | --- | --- |
| `list(T)` | Collection | Ordered sequence, allows duplicate elements; all elements have type `T`. | Zero-based index. |
| `set(T)` | Collection | Set of unique elements, no guaranteed order; all elements have type `T`. | Membership check or iteration over the set. |
| `map(T)` | Collection | String keys paired with values of type `T`; keys are unique. | Access by key or dot notation for valid identifier keys. |
| `tuple([T1, T2, ...])` | Structural | Sequence with fixed positions and individual types per position; can contain mixed types. | Zero-based index. |
| `object({ ... })` | Structural | Group of named attributes; each attribute has its own declared type. | Access by attribute name. |

Key points to remember: `list` and `tuple` are both ordered; `set` is unordered; `map` and `object` both have keys/attribute names, but differ in value-type homogeneity and how the structure is declared.

## 2. List: Ordered Sequence of Elements

`list(T)` is suitable when preserving order matters and duplicate elements may occur. Every element in a list must share the same type `T` after Terraform applies valid type conversions.

Example declaring a list of deployment regions:

```hcl
variable "regions" {
  description = "Regions to process in priority order"
  type        = list(string)
  default     = ["ap-southeast-1", "ap-northeast-1", "ap-southeast-1"]
}
```

The value above keeps all three elements in exact order, even though `ap-southeast-1` appears twice. Access elements by index:

```hcl
locals {
  primary_region   = var.regions[0]
  secondary_region = var.regions[1]
  region_count     = length(var.regions)
}
```

Lists fit ordered subnet lists, deployment steps, CIDR lists that must preserve position, or configurations accessed by index. If order does not matter and elements must be unique, consider `set`.

Common operations:

```hcl
locals {
  first_region = var.regions[0]
  all_regions  = concat(var.regions, ["eu-west-1"])
  has_singapore = contains(var.regions, "ap-southeast-1")
}
```

`concat` joins compatible lists; `contains` checks whether a value exists in a collection. Verify that a list contains enough elements before accessing a specific index, or the expression can fail with an out-of-range index error.

## 3. Set: Collection of Unique Elements

`set(T)` is suitable when order does not matter and each value should appear only once. Terraform removes duplicates when converting to a set.

Example:

```hcl
locals {
  requested_regions = [
    "ap-southeast-1",
    "ap-northeast-1",
    "ap-southeast-1",
  ]

  unique_regions = toset(local.requested_regions)
}
```

`local.unique_regions` contains only two unique regions. Do not rely on an element's position in a set: sets make no ordering guarantees. Therefore, you cannot index into a set like `local.unique_regions[0]`.

Declaring a variable of type set:

```hcl
variable "allowed_cidrs" {
  description = "Allowed CIDRs; order is not significant"
  type        = set(string)
  default = [
    "10.20.0.0/16",
    "192.168.10.0/24",
    "10.20.0.0/16",
  ]
}
```

Terraform can convert a list default value into a set according to the type constraint; duplicate values are removed. Use sets for lists of security group IDs, group names, feature flags, or allowed values where order does not affect the outcome.

Common functions and expressions:

```hcl
locals {
  cidr_count = length(var.allowed_cidrs)
  has_lab_cidr = contains(var.allowed_cidrs, "10.20.0.0/16")
  cidr_list = tolist(var.allowed_cidrs)
}
```

`tolist` converts a set into a list for contexts that require a list. Because sets have no guaranteed order, do not treat list indices after conversion as business identifiers. If you need a deterministic order, declare a list and sort the data explicitly.

## 4. Map: Collection of Key-Value Pairs

`map(T)` is a collection of string keys paired with values of the same type `T`. Keys must be unique. Maps are ideal for lookups by name, such as mapping environments to regions or service names to configurations.

Example mapping environments to regions:

```hcl
variable "region_by_environment" {
  description = "Deployment region by environment name"
  type        = map(string)
  default = {
    dev  = "ap-southeast-1"
    test = "ap-northeast-1"
    prod = "ap-southeast-1"
  }
}

locals {
  deployment_region = var.region_by_environment["prod"]
  environment_names = keys(var.region_by_environment)
  selected_regions  = values(var.region_by_environment)
}
```

You can access a map using square brackets with a string key. If the key is a valid identifier, dot notation also works, such as `var.region_by_environment.prod`. Square brackets are clearer when keys are computed from variables or contain special characters.

All values in a map must share the same type. If each service has attributes of different types—such as `port` as a number, `enabled` as a bool, and `tags` as a map—use `map(object({...}))` instead of trying to declare a map with heterogeneous values.

Example mapping services to configuration objects:

```hcl
variable "services" {
  type = map(object({
    port    = number
    enabled = bool
  }))

  default = {
    api = {
      port    = 8080
      enabled = true
    }
    worker = {
      port    = 9090
      enabled = false
    }
  }
}
```

Here, the map values share the same `object` type with two declared attributes. Each object can have different `port` and `enabled` values, but the structure of every object must satisfy the same type constraint.

## 5. Tuple: Sequence with Per-Position Types

`tuple([T1, T2, ...])` describes a sequence with a fixed number of positions and an individual type for each position. Unlike a list, elements of a tuple do not all need to have the same type.

Example:

```hcl
variable "service_descriptor" {
  description = "Service name, port number, and enabled state"
  type        = tuple([string, number, bool])
  default     = ["catalog-api", 8080, true]
}

locals {
  service_name = var.service_descriptor[0]
  service_port = var.service_descriptor[1]
  is_enabled   = var.service_descriptor[2]
}
```

The first element must conform to `string`, the second to `number`, and the third to `bool`. A tuple can hold different types, but position and length are part of the type itself. Accessing an invalid index or passing too few or too many elements will fail the type constraint.

Tuples are useful for fixed structures, return values with a small number of positions, or expressions that combine values of different types. For long-lived module interfaces, objects are usually easier to read and less error-prone than tuples because attribute names express the meaning of each value.

Example with the same data using a tuple:

```hcl
locals {
  endpoint_parts = ["https", "api.example.internal", 443]
  protocol       = local.endpoint_parts[0]
  hostname       = local.endpoint_parts[1]
  port           = local.endpoint_parts[2]
}
```

Tuple literal expressions can contain different types. When you need to guarantee an exact structure for inputs from module users, declare an explicit type constraint rather than relying solely on literal values.

## 6. Object: Collection of Named Attributes

`object({ ... })` describes a structure with named attributes and an individual type for each attribute. Objects suit configurations with multiple related fields of different types, such as details of a virtual machine or service.

Example declaring a virtual machine profile:

```hcl
variable "vm_profile" {
  description = "Virtual machine specifications for lab environment"
  type = object({
    name          = string
    instance_type = string
    disk_size_gb  = number
    public        = bool
    tags          = map(string)
  })

  default = {
    name          = "lab-web-01"
    instance_type = "small"
    disk_size_gb  = 30
    public        = false
    tags = {
      Environment = "lab"
      ManagedBy   = "terraform"
    }
  }
}

locals {
  vm_name       = var.vm_profile.name
  vm_disk_size  = var.vm_profile.disk_size_gb
  vm_is_private = !var.vm_profile.public
}
```

Attributes are accessed by name, making expressions easier to understand than memorizing positions in a tuple. The type constraint requires the declared attributes to have values compatible with their respective types.

In modern Terraform, you can use `optional(...)` to declare non-required object attributes. Example:

```hcl
variable "application" {
  type = object({
    name            = string
    replicas        = optional(number, 1)
    allowed_sources = optional(set(string), [])
  })
}
```

When a caller omits `replicas`, Terraform uses the default value `1`; when `allowed_sources` is omitted, Terraform uses an empty set. If you use `optional(T)` without a default value, an omitted attribute receives `null`. Ensure your Terraform version supports the syntax in use and clearly document defaults in your module documentation.

## 7. Comparing Access Patterns and Use Cases

| Requirement | Type to consider | Why |
| --- | --- | --- |
| Preserve order of subnet list or deployment steps | `list(string)` or `list(T)` | Indexed and preserves declared order. |
| Store unique CIDRs or names | `set(string)` | Eliminates duplicates, order-independent. |
| Look up region by environment | `map(string)` | Keys identify environment names, values share string type. |
| Store a fixed number of positional fields of different types | `tuple([...])` | Each position has its own type and fixed length. |
| Describe an object with multiple attributes of different types | `object({...})` | Attribute names convey meaning and each type is checked individually. |
| Multiple objects with the same structure, looked up by name | `map(object({...}))` | Keys identify each object, object defines the schema. |
| Ordered list of multiple objects with the same structure | `list(object({...}))` | Elements share the same schema and order is preserved. |

Access examples for each type:

```hcl
locals {
  first_list_item = var.regions[0]
  prod_region     = var.region_by_environment["prod"]
  vm_name         = var.vm_profile.name
  service_name    = var.service_descriptor[0]
}
```

Do not index into a set; do not access undeclared arbitrary keys on an object; do not assume a map preserves the order written in a file. When ordering is needed, use a list or sort the keys before constructing a list.

## 8. Type Conversion

Terraform can automatically convert some compatible types when assigning values to variables or attributes with type constraints. For instance, a numeric value supplied as a string can be converted to `number` if it is a valid numeric representation. Automatic conversion adds flexibility, though it can also mask unintended inputs.

Common conversion functions:

| Function | Conversion | Notes |
| --- | --- | --- |
| `tolist(value)` | Converts to list | If the input is a set, original declaration order is not guaranteed. |
| `toset(value)` | Converts to set | Duplicate elements are removed; order is no longer guaranteed. |
| `tomap(value)` | Converts to map | Values must be convertible to a single common element type. |
| `tostring(value)` | Converts to string | Use only when string representation is intended. |
| `tonumber(value)` | Converts to number | Input value must represent a valid number. |
| `tobool(value)` | Converts to bool | Value must be convertible to `true` or `false`. |

Example:

```hcl
locals {
  region_set  = toset(["ap-southeast-1", "ap-southeast-1", "eu-west-1"])
  region_list = tolist(local.region_set)
  replica_count = tonumber("3")
  feature_enabled = tobool("true")
}
```

`list` and `tuple` can convert to one another if the elements satisfy a common or target type. `map` and `object` can also convert when their structures are compatible. When converting a map or extra-key object to a stricter target `object`, attributes not declared in the target object may be dropped. Therefore, do not rely on implicit conversions to preserve out-of-schema data.

Declare type constraints as specifically as possible. If a module expects `set(string)`, convert a list to a set at the input boundary or declare the right input type from the start. Avoid repeatedly converting back and forth between types, as that discards ordering or uniqueness information.

## 9. Iterating Over Collection and Structural Values

A `for` expression creates a new value from the elements of a collection or structure. Square brackets produce a tuple; curly braces produce an object or map depending on the result structure.

Example transforming a list of region names into a list of labels:

```hcl
locals {
  region_labels = [
    for region in var.regions : upper(region)
  ]
}
```

Example building a map from a list of services:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker"]
}

locals {
  service_enabled = {
    for name in var.service_names : name => true
  }
}
```

To filter elements, add an `if` clause:

```hcl
locals {
  enabled_services = [
    for name, service in var.services : name
    if service.enabled
  ]
}
```

`for_each` on a resource or module accepts a map or a set of strings. It does not accept a list directly. If the input is a list of unique names, convert it to a set; if each element needs its own configuration values, use a map with stable keys:

The example below uses `local_file` to create a configuration file for each enabled service. The root module needs to declare the `hashicorp/local` provider; `var.services` is the `map(object({...}))` declared in section 4:

```hcl
terraform {
  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "service_config" {
  for_each = {
    for name, service in var.services : name => service
    if service.enabled
  }

  filename = "${path.module}/${each.key}.txt"
  content  = "port=${each.value.port}\n"
}
```

In this example, `each.key` is the service key, and `each.value` is that service's configuration object. Map keys become part of the resource address in state, so choose stable, meaningful keys. If using `set(string)`, each string element is a key and must also be stable.

## 10. Null, Empty Values, and any

`null` represents the absence of a value or an intent to omit an optional argument. It is not the same as an empty collection:

- `[]` is an empty list or tuple depending on type inference context.
- `toset([])` is an empty set.
- `{}` is an empty object or map depending on type inference context.
- `null` represents no value.

In modules, clearly distinguish `null` from empty collections to decide whether to omit an attribute, apply a default, or handle zero items. For instance, `length([])` is `0`, whereas accessing an attribute on `null` typically causes an error unless handled beforehand.

`any` in a type constraint is not a concrete value type. It is a placeholder indicating that Terraform can infer a suitable type based on the passed value. Use `any` when a module genuinely does not need to know the value's structure, such as forwarding an opaque configuration elsewhere. If the module needs to access attributes, elements, or apply specific operations, declare `object`, `map`, `list`, or another concrete type so Terraform can validate early.

## 11. Inspecting Values with Terraform Console

`terraform console` lets you evaluate expressions within the current configuration context. After declaring variables or locals, run:

```bash
terraform console
```

Try a few expressions:

```hcl
var.regions
var.regions[0]
toset(var.regions)
keys(var.region_by_environment)
var.vm_profile.name
length(var.allowed_cidrs)
```

The console is helpful for testing conversion results, attribute lookups, and `for` expressions before placing them in resources. If the configuration has required variables without values, pass the appropriate variables when launching the console or use your lab environment's variable file.

## 12. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Variable expects `list(string)` but received a value not convertible to string | Element is incompatible with the required element type | Inspect each element and normalize types at the data source. |
| Set has fewer elements than the original list | Duplicate values were removed when converting to a set | This is expected behavior; use a list if duplicates must be kept. |
| Cannot access a set with `[0]` | Sets do not support index-based access | Use `for`, `contains`, or convert to a list if order is truly needed. |
| Error accessing a tuple | Index exceeds length or input does not match expected structure | Verify element count and the type at each position. |
| Missing object attribute or wrong attribute type | Input value does not satisfy the schema | Add the attribute, fix the type, or declare `optional(...)` where appropriate. |
| `for_each` reports it cannot accept a list | `for_each` requires a map or `set(string)` | Convert a list of unique names with `toset(...)` or build a map with stable keys. |
| Converting a set to a list changes item order | Sets have no guaranteed order | Do not use index as an identifier; if order matters, declare a list or sort explicitly. |

When errors occur, read the Terraform message to see which value fails the type constraint. `terraform validate` checks configuration validity, while `terraform plan` evaluates expressions in the context of input values and providers. Do not work around errors by changing every variable to `any`; that weakens early detection of invalid data.

## 13. Hands-On Exercise

Create a small root module to describe a service configuration. Declare the following variables:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker", "api"]
}

variable "unique_ports" {
  type    = set(number)
  default = [8080, 9090, 8080]
}

variable "ports_by_service" {
  type = map(number)
  default = {
    api    = 8080
    worker = 9090
  }
}

variable "service_profile" {
  type = object({
    name    = string
    replicas = number
    enabled = bool
  })
  default = {
    name     = "catalog"
    replicas = 2
    enabled  = true
  }
}

variable "health_check" {
  type    = tuple([string, number, bool])
  default = ["/health", 30, true]
}
```

Complete these tasks:

1. Use `terraform console` to display `var.service_names` and `toset(var.service_names)`, and explain why the element count changes.
2. Access the port for `api` using `var.ports_by_service["api"]`.
3. Access the name and replica count from `var.service_profile` using attribute syntax.
4. Access the health check path via `var.health_check[0]` and the timeout via `[1]`.
5. Create a local map using a `for` expression to map each service name to `true`.
6. Try changing an input value to an incompatible type and observe the type constraint error.
7. Explain when to choose `list`, `set`, `map`, `tuple`, or `object` for the data above.

After completing the exercise, run `terraform fmt -check` and `terraform validate`. Record the tested expressions along with their expected outputs; no cloud resources need to be created for this data-type exercise.

## Self-Check

- What is the most important difference between `list` and `set`?
- Why is `map` suitable for name-based lookup data, while `object` is suitable for structures with a fixed schema?
- How does `tuple` differ from `list` in how element types are specified?
- When should you use `map(object({...}))`?
- What happens to duplicate elements when converting a list to a set?
- Why should you not rely on the ordering of a set?
- Is `any` a concrete data type like `string` or `number`?
- Why does `for_each` not accept a list directly and instead require stable keys?
