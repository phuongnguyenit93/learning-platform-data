# Data Types, Objects, Lists, and Maps

In Infrastructure as Code (IaC), inputs and outputs serve as the data exchange interface between module users, infrastructure configurations, and deployment components. Choosing the right data types helps the tool validate configurations early, express relationships between resources, and produce reusable results.

A single value such as an environment name can use a string type; a server count fits a number type; a group of servers can be represented as a list; and a set of named configurations typically fits a map or an object. When data types are clearly declared, readers understand the data structure directly from the module interface, and pipelines can detect invalid inputs before modifying infrastructure.

In the `DEVOPS_IAC_FUNDAMENTALS` module, designing inputs and outputs must support describing desired state, managing dependencies, state handling, and auditable CI/CD workflows. This article uses Terraform/HCL syntax for illustration; other IaC tools may have equivalent declarations with different syntax and type conversion rules.

## 1. Inputs and outputs in an IaC module

**Inputs** are the data that a caller supplies to a configuration or module. Inputs can specify the environment, deployment region, resource sizing, subnet lists, access rules, or operational options.

**Outputs** are the data that a configuration exposes after evaluating expressions or creating resources. Outputs can be IDs, IP addresses, endpoints, resource names, or structured data for another module or pipeline to consume.

In Terraform, input variables are declared with `variable` blocks, while externally exposed values are declared with `output` blocks.

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}

resource "example_network" "main" {
  name = "${var.environment}-network"
}

output "network_id" {
  description = "ID of the created network"
  value       = example_network.main.id
}
```

The caller supplies `environment`; the module uses that variable to configure the resource. After the provider returns the network ID, the `network_id` output exposes this value. The ID may be unknown during planning and only have a concrete value after applying.

## 2. Primitive data types

Primitive data types represent a single value. In Terraform, commonly used types include:

| Type | Meaning | Example |
|---|---|---|
| `string` | Text | `"production"`, `"10.70.0.0/16"` |
| `number` | Integer or floating-point number | `3`, `0.75`, `1024` |
| `bool` | True or false value | `true`, `false` |
| `null` | Absence of a value in the semantics of an expression or attribute | `null` |

Example of declaring basic variables:

```hcl
variable "environment" {
  type    = string
  default = "development"
}

variable "instance_count" {
  type    = number
  default = 2
}

variable "enable_public_ip" {
  type    = bool
  default = false
}
```

Data types indicate what values are expected and allow the tool to validate inputs. Do not use strings to represent data that is inherently numeric or boolean—such as `"3"` instead of `3`—unless you are working with a text-based interface and have a controlled conversion step.

### Type conversion

Terraform can automatically convert certain compatible values, such as a numeric string to a `number` in some contexts. However, you should not rely on implicit conversion if it makes the interface confusing. Explicit conversion functions such as `tonumber`, `tostring`, or `tobool` can be used when source data needs normalization.

```hcl
locals {
  replica_count = tonumber("3")
  feature_flag  = tobool("true")
}
```

If the input cannot be validly converted, the tool reports an error. Validate data at the input boundary so errors surface early with clear messages.

## 3. Collection types: list, set, and map

Collection types group multiple values of the same type. The three common types differ in ordering and identity rules.

### List: ordered sequence

`list(type)` is an ordered collection. Elements are accessed by a zero-based index; a list can contain duplicate values.

```hcl
variable "availability_zones" {
  type    = list(string)
  default = ["zone-a", "zone-b", "zone-c"]
}

locals {
  first_zone = var.availability_zones[0]
}
```

Lists are suitable when order is meaningful, such as a prioritized server list, processing step order, or a list of CIDRs whose input order must be preserved. Inserting or removing an element in the middle can shift the indices of subsequent elements.

### Set: unordered collection without duplicates

`set(type)` is a collection that does not guarantee order and does not retain duplicate elements. It is suitable when you only care whether a value belongs to the set, or when representing a set of unique regions, groups, or names.

```hcl
variable "allowed_regions" {
  type    = set(string)
  default = ["region-a", "region-b"]
}

locals {
  deploy_to_region_b = contains(var.allowed_regions, "region-b")
}
```

Do not use indices to access a set as if it were a list. If you need to display elements in a stable order, convert the set to a sorted list using an appropriate function, such as `sort(tolist(var.allowed_regions))`.

### Map: key-value mapping

`map(type)` is a collection of key-value pairs where keys are strings and all values share the same type. Maps are suitable when each element needs a stable identifier.

```hcl
variable "subnet_cidrs" {
  type = map(string)

  default = {
    app      = "10.70.1.0/24"
    database = "10.70.2.0/24"
    private  = "10.70.3.0/24"
  }
}

locals {
  app_subnet_cidr = var.subnet_cidrs["app"]
}
```

Maps work well with `for_each`, because map keys become the instance identifiers for each resource instance. When adding or removing a key, the tool can pinpoint the exact corresponding element. Keys should be stable, readable, and free of secrets.

### Comparing list, set, and map

| Criterion | `list(type)` | `set(type)` | `map(type)` |
|---|---|---|---|
| Ordering | Ordered | Not guaranteed | Accessed by key; do not rely on order |
| Duplicates | Allowed | Removed | Keys must be unique |
| Access method | Index | Membership check or conversion | String key |
| Best use case | Data where order matters | Unique set of values | Data with distinct names or keys |
| Use with `for_each` | May require conversion to set or map | Usable directly if a set of strings | Usable directly |

Choose the type based on the data semantics. If order matters, use a list; if you need uniqueness and do not care about order, use a set; if each item needs a stable identifier, use a map.

## 4. Structural types: object and tuple

Structural types represent a value composed of multiple elements that may have different types.

### Object: named attributes

`object({...})` describes a structure with named attributes and specific types. Objects are suitable when related values need to be passed together as a unit.

```hcl
variable "network" {
  type = object({
    name        = string
    cidr_block  = string
    enable_ipv6 = bool
  })

  default = {
    name        = "application-network"
    cidr_block  = "10.70.0.0/16"
    enable_ipv6 = false
  }
}
```

Attributes are accessed with dot notation, such as `var.network.cidr_block`. Objects fit configurations with multiple related fields like network details, virtual machine settings, or service connection parameters.

You can combine objects with maps or lists to describe nested structures:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
    public     = bool
  }))

  default = {
    app_a = {
      cidr_block = "10.70.1.0/24"
      zone       = "zone-a"
      public     = false
    }
    app_b = {
      cidr_block = "10.70.2.0/24"
      zone       = "zone-b"
      public     = false
    }
  }
}
```

Each key in the map represents a subnet; its value is an object with a uniform structure. This declaration lets callers know exactly which attributes each subnet must provide.

### Tuple: positional elements

`tuple([...])` describes a sequence with a fixed number of elements and a specific type for each position. Unlike a list, elements in a tuple can have different types.

```hcl
variable "service_binding" {
  type = tuple([string, number, bool])

  default = ["api", 8080, true]
}
```

In this example, the first position is the service name, the second is the port, and the third is an enable/disable flag. Tuples can be useful for data with a fixed positional layout, though objects are usually more readable in module interfaces because every field has a name.

### Comparing object and tuple

| Criterion | `object({...})` | `tuple([...])` |
|---|---|---|
| Identification | Attribute name | Element position |
| Data types | Declared per attribute | Declared per position |
| Access | `value.name` | `value[0]` |
| Best use case | Configurations with named fields | Data with a fixed positional structure |
| Readability | Usually easy to understand for multi-field configs | Requires remembering the meaning of each position |

## 5. Designing input variables with clear contracts

A well-designed input variable tells callers which values are accepted, what the default is, and what the data is used for.

Example:

```hcl
variable "instance_count" {
  description = "Number of application servers to create"
  type        = number
  default     = 2
  nullable    = false

  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count must be an integer greater than or equal to 1."
  }
}
```

Notable components:

- `description` explains the meaning, units, or usage scope of the variable.
- `type` defines the expected data type.
- `default` provides a value when the caller does not pass the variable.
- `nullable` controls whether the variable can accept `null`.
- `validation` checks business rules and produces a clear error message.

Not every variable should have a default value. For required data such as production CIDRs, deployment regions, or environment names, forcing callers to provide a value reduces the risk of accidentally deploying with an unsuitable configuration.

### Validating structure and value domains

Data types only check the general shape. For example, `string` does not guarantee that the string is a valid CIDR; `number` does not guarantee that a count is a positive integer. Use validation to enforce specific rules.

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}

variable "service_ports" {
  type = list(number)

  validation {
    condition = alltrue([
      for port in var.service_ports : port >= 1 && port <= 65535 && floor(port) == port
    ])
    error_message = "Each port must be an integer between 1 and 65535."
  }
}
```

Validation should verify conditions meaningful to the module, and error messages should guide callers on how to fix them. For constraints tied to created resources or provider-returned attributes, preconditions, postconditions, or pipeline checks may also be needed.

## 6. Using objects, lists, and maps to pass resource configurations

When a module manages multiple resources of the same type, a map of objects typically provides an intuitive and stable interface.

```hcl
variable "subnets" {
  description = "Subnets to create, with map keys as logical subnet names"
  type = map(object({
    cidr_block = string
    zone       = string
    public     = bool
  }))

  validation {
    condition = alltrue([
      for name, subnet in var.subnets : length(name) > 0 && length(subnet.cidr_block) > 0
    ])
    error_message = "Subnet name and cidr_block must not be empty."
  }
}

resource "example_subnet" "this" {
  for_each = var.subnets

  name       = each.key
  cidr_block = each.value.cidr_block
  zone       = each.value.zone
  public     = each.value.public
}

output "subnet_ids" {
  description = "Mapping of logical names to created subnet IDs"
  value = {
    for name, subnet in example_subnet.this : name => subnet.id
  }
}
```

In this example:

- The caller passes a map whose keys are logical subnet names.
- Each map value is an object with CIDR, zone, and public flag.
- `for_each` creates one resource instance per key.
- The output returns a map with the same keys and provider-assigned IDs as values.

This design keeps resource identity tied to logical names. When adding a new subnet, reviewers can clearly see which key is added; when removing a key, the plan shows the corresponding resource being destroyed.

## 7. Outputs: exposing necessary data

Outputs allow a module or root configuration to expose results for users and dependent components. An output can return a single value, list, set, map, or object.

Example exposing an endpoint and non-sensitive connection information:

```hcl
output "application" {
  description = "Routing information for the application"
  value = {
    endpoint = example_load_balancer.app.dns_name
    port     = 443
    scheme   = "https"
  }
}
```

When a child module is called from a root configuration, its outputs can be referenced via `module.<module_name>.<output_name>`. Example:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source     = "./modules/application"
  subnet_ids = module.network.subnet_ids
}
```

The `application` module receives the map of subnet IDs exposed by the `network` module. This reference establishes data flow between modules and allows the tool to determine dependency ordering when outputs come from other resources.

Child module outputs can only be used outside the module if they are publicly declared. Internal resources or locals do not automatically become part of the module's interface.

### Choosing meaningful outputs

Expose only the values callers genuinely need:

- Resource IDs for references from other modules;
- Endpoints, hostnames, or service addresses for testing;
- Maps of logical names to IDs to preserve clear relationships;
- Normalized status or configuration details.

Avoid exporting every attribute of every resource. Overly broad outputs create interfaces that are hard to maintain and may accidentally expose sensitive data.

## 8. Protecting sensitive data in inputs and outputs

Inputs and outputs can contain passwords, tokens, private keys, connection strings, or identifying details. They must be marked and managed according to their sensitivity level.

In Terraform, the `sensitive = true` attribute suppresses displaying values in certain CLI outputs and integrated interfaces:

```hcl
variable "database_password" {
  description = "Database password retrieved from secret manager"
  type        = string
  sensitive   = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

`sensitive` mainly controls display behavior. It does not encrypt all storage locations, does not replace a secret manager, and does not mean the value is absent from state. You must protect the state backend, plan artifacts, logs, CI/CD variables, and user access permissions.

Principles to apply:

- Retrieve secrets from a secret manager or appropriate identity mechanism; never commit real values to the repository.
- Restrict who can read sensitive variables, state, plans, and outputs.
- Do not print secrets to logs or pipeline messages.
- Use short-lived credentials when supported by the platform; rotate long-lived keys as needed.
- Only expose sensitive outputs when truly required and with output protection mechanisms in place.

## 9. Null, default values, and optional attributes

`null` represents the absence of a value in Terraform's context. For certain optional attributes, passing `null` causes the tool to treat the attribute as unset and use the provider's default. For required attributes or schemas that disallow it, `null` can cause an error.

A variable's default value is used when the caller does not provide a value. If a variable has a `default`, callers can typically omit that input. Without a `default`, callers must supply a value unless another value-passing mechanism applies.

Example:

```hcl
variable "instance_type" {
  type    = string
  default = "small"
}

variable "public_ip" {
  type     = string
  default  = null
  nullable = true
}
```

In this example, `instance_type` uses its default if not passed; `public_ip` may have no value. How `null` behaves in resource attributes depends on the specific provider schema.

Do not use an empty string (`""`) instead of `null` when the intended meaning is the absence of a value. An empty string is still a string value and may be interpreted by the provider as an empty name or configuration.

## 10. Principles for designing maintainable data interfaces

When designing inputs and outputs for an IaC module, follow these principles:

1. **Use specific types.** Choose `string`, `number`, `bool`, `list`, `set`, `map`, `object`, or `tuple` matching the actual data structure. Avoid `any` unless a generic interface is truly required.
2. **Use meaningful names.** Variable and output names should reflect purpose, units, and scope, such as `worker_count`, `subnet_cidrs`, or `enable_private_endpoint`.
3. **Describe nested structures with objects.** Use objects to group related attributes instead of creating parallel lists that must be matched by index.
4. **Choose collections based on identity.** Use lists when order matters, sets when unique elements are needed, and maps when each element has its own key.
5. **Validate at the module boundary.** Check types, value domains, key names, and business constraints before creating resources.
6. **Set defaults intentionally.** Only use defaults when the value is genuinely safe and sensible for every expected use case.
7. **Keep outputs minimal and stable.** Expose needed data and avoid coupling callers to unnecessary internal structure.
8. **Protect sensitive data.** Mark sensitive values and control where data is stored, displayed, and transmitted.
9. **Avoid depending on unknown values to determine structure.** Keys for `for_each` and counts for `count` must be known during the planning phase.
10. **Review interface changes.** Renaming, removing, or changing input/output types can affect calling modules; review compatibility and plan migrations accordingly.

## 11. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using `list` when each element needs a stable identity | Adding or removing items in the middle shifts indices | Use `map(object(...))` with logical keys and `for_each` |
| Using `set` while relying on order | Results may not follow the expected order | Use a list or sort explicitly before using |
| Using `map(string)` for data with fields of different types | Structure is hard to express and loses meaning | Use `map(object({...}))` |
| Using `tuple` for configs with many named fields | Readers must memorize the meaning of each position | Use an object with clear attribute names |
| Declaring types without validation | Type-valid values that violate business rules are accepted | Add validation for critical conditions |
| Exporting all resource attributes | Broad module interface and risk of leaking data | Export only IDs, endpoints, or structures callers need |
| Assuming `sensitive` fully protects secrets | State or artifacts may still contain the values | Protect backend, plans, logs, and access; use a secret manager |
| Using an empty string to mean no value | Provider may receive an empty configuration value | Use `null` if schema and semantics permit |

## 12. Self-check

For a module that creates a network and subnets for an application, answer:

- Which inputs are strings, numbers, or booleans? Which need lists, sets, maps, or objects?
- If subnet order does not matter but each subnet has a distinct name, which data type is appropriate?
- How do you validate CIDRs, counts, and key names before creating resources?
- Which outputs are needed so the application module can use the created subnets?
- Which values can be `null`, which should have defaults, and which must be required?
- How are secrets and sensitive outputs protected in state, plans, logs, and pipelines?
- If the input or output structure changes, how will calling modules be affected?

When data types are chosen accurately and input/output contracts are clearly designed, an IaC module becomes easier to use, easier to test, and composable with other modules while preserving reproducibility, change control, and sensitive data protection.
