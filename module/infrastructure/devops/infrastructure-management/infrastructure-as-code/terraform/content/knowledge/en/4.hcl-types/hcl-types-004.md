# Declaring Nested Data Types for Infrastructure Configurations

## 1. Why Infrastructure Configurations Need Nested Data Types

An infrastructure resource often has multiple groups of related attributes. A virtual network may include a name, address range, subnets, management tags, and a list of access rules. Each subnet in turn has an address range, availability zone, public/private mode, and its own tags. If every attribute is declared as an independent variable, the configuration quickly accumulates scattered variables that are hard to read and hard to keep consistent.

HCL lets you compose data types into nested structures. You can model a network with an `object`, a collection of subnets with `map(object(...))`, a list of servers with `list(object(...))`, or a collection of deployment zones with `set(string)`. Data types specify the shape and value types expected by the configuration, allowing Terraform to validate inputs before creating or modifying resources.

In Terraform modules, nested data types help:

- Group attributes belonging to the same concept into a single structured variable.
- Clearly document module inputs and the contract between the calling module and the called module.
- Validate types and required attributes, reducing errors from missing or malformed data.
- Iterate over elements to create multiple resources following a shared configuration template.
- Add optional attributes while keeping the module interface stable.

Data types alone do not guarantee that a configuration is secure or architecturally sound. For example, `string` verifies that a value is text, not that it is a valid CIDR block or that it avoids exposing administrative ports to the Internet. Combine type constraints with validations and deployment plan reviews.

## 2. Data Type Categories in HCL

Terraform uses primitive types, collection types, and structural types. Complex types can contain other types, enabling multiple levels of nesting.

| Category | Syntax | Meaning |
| --- | --- | --- |
| String | `string` | Text, names, deployment regions, or CIDRs represented as strings |
| Number | `number` | Integers or decimals, such as ports and capacities |
| Boolean | `bool` | True or false values |
| List | `list(T)` | Ordered sequence of elements sharing the same type `T` |
| Set | `set(T)` | Unique elements sharing the same type `T`, with no stable order |
| Map | `map(T)` | String keys paired with values sharing the same type `T` |
| Object | `object({ ... })` | Named attributes, where each attribute can have its own type |
| Tuple | `tuple([ ... ])` | Sequence with fixed positions, where each position can have its own type |

`any` is a special type constraint that lets Terraform infer a concrete type from the supplied value. It is useful when a module genuinely needs to accept multiple data shapes, but when input structure is known ahead of time, declaring explicit types gives module consumers clearer validation.

`null` represents the absence of a value. It differs from an empty string `""`, the number `0`, an empty list `[]`, or an empty map `{}`. When `null` is passed to a resource attribute, Terraform generally treats the attribute as unset and lets the provider apply default behavior if available.

## 3. Collection Types: list, set, and map

These three collection types are commonly used to describe multiple values of the same kind. Choosing the right one clarifies data intent and how Terraform handles elements.

### 3.1. `list(T)` — Ordered List

A list fits when element order matters or when storing a sequence of same-typed items—for example, allowed CIDRs, hostnames, or port lists.

```hcl
variable "allowed_cidrs" {
  description = "Address ranges permitted to access"
  type        = list(string)
  default     = ["203.0.113.0/24", "198.51.100.0/24"]
}
```

Elements can be accessed by zero-based index, `length` returns the element count, and `for` expressions transform lists. Duplicate elements can exist in a list.

### 3.2. `set(T)` — Unordered Set of Unique Elements

A set fits when order does not matter and each value should appear only once, such as deployment zones or supported protocols.

```hcl
variable "availability_zones" {
  type    = set(string)
  default = ["ap-southeast-1a", "ap-southeast-1b"]
}
```

Sets do not preserve element order like lists. Converting a list to a set removes duplicate items. Do not rely on the position of an element in a set. If a deterministic order is needed for display, convert with `tolist` and sort with `sort`.

### 3.3. `map(T)` — Key-Value Mapping

A map fits when each element has a stable identifier name, such as subnets `public-a` and `private-a`, or environments `dev`, `test`, and `prod`.

```hcl
variable "instance_sizes" {
  type = map(string)
  default = {
    web = "t3.small"
    api = "t3.medium"
  }
}
```

Values are accessed by key, such as `var.instance_sizes["web"]`. With `for_each`, maps help Terraform generate resource addresses using meaningful keys. When adding a new item, existing resource addresses remain stable as long as their keys do not change.

## 4. Structural Types: object and tuple

### 4.1. `object({...})` — Object with Defined Attributes

An object describes an entity with named attributes. Attributes can have different types, and each attribute itself can be a complex type.

```hcl
variable "database" {
  type = object({
    name             = string
    engine           = string
    engine_version   = string
    allocated_storage = number
    multi_az         = bool
  })
}
```

The passed value must contain attributes compatible with the declared object structure. Objects fit configurations with defined shapes such as servers, databases, networks, or access policies.

### 4.2. `tuple([...])` — Positional Value Tuple

A tuple is a sequence with a fixed number of positions and predefined types per position. Example:

```hcl
variable "maintenance_window" {
  type    = tuple([string, number, number])
  default = ["Sunday", 2, 4]
}
```

This tuple represents day of week, start hour, and duration. Elements are accessed by index such as `var.maintenance_window[0]`. Tuples fit data with fixed positional slots, though for readable and extensible infrastructure configurations, objects are usually clearer because attribute names replace positional indices.

### 4.3. Distinguishing object from map, and tuple from list

Maps require all values to share one element type, whereas objects allow each attribute to have its own type and define attribute names in the schema. Lists are sequences of uniformly typed elements; tuples are sequences with per-position types.

For example, a collection of VMs with the same structure should use `list(object({...}))` or `map(object({...}))`. Coordinate data containing name, latitude, and longitude can be modeled as an object so fields have clear names. Use tuples only when positional order is an inherent part of the data.

## 5. Combining Data Types to Build Nested Structures

Type constructors can be nested across multiple levels. Some common patterns in infrastructure modules:

```hcl
# Each subnet has its own attributes.
map(object({
  cidr_block        = string
  availability_zone = string
  public            = bool
}))

# A list of servers, each with a list of disks.
list(object({
  name = string
  size = string
  disks = list(object({
    device_name = string
    size_gb     = number
    encrypted   = bool
  }))
}))

# Environments, each with a map of tags and a set of zones.
map(object({
  tags = map(string)
  zones = set(string)
}))
```

Reading types from the outside in makes them easier to understand: `map(...)` is a mapping; each key's value is an `object`; the object in turn has nested attributes. With `list(object(...))`, each item in the list is an object sharing the same shape.

## 6. Practical Example: Describing a Network and Its Subnets

Suppose a module needs to create a virtual network, multiple subnets, and access rules. Rather than declaring separate variables for each subnet or rule attribute, we group the data into a top-level object.

```hcl
variable "network" {
  description = "Network and subnet configuration for the environment"

  type = object({
    name       = string
    cidr_block = string
    tags       = optional(map(string), {})

    subnets = map(object({
      cidr_block        = string
      availability_zone = string
      public            = optional(bool, false)
      tags              = optional(map(string), {})
    }))

    ingress_rules = optional(map(object({
      description = string
      protocol    = string
      from_port   = number
      to_port     = number
      cidr_blocks = list(string)
    })), {})
  })

  validation {
    condition     = can(cidrhost(var.network.cidr_block, 0))
    error_message = "network.cidr_block must be a valid CIDR range."
  }

  validation {
    condition = alltrue([
      for subnet in values(var.network.subnets) :
      can(cidrhost(subnet.cidr_block, 0))
    ])
    error_message = "Each subnet's cidr_block must be a valid CIDR range."
  }

  validation {
    condition = alltrue([
      for rule in values(var.network.ingress_rules) :
      rule.from_port >= 0 &&
      rule.to_port <= 65535 &&
      rule.from_port <= rule.to_port
    ])
    error_message = "Ports for each ingress rule must be between 0 and 65535, and from_port must not exceed to_port."
  }
}
```

In this structure:

- `network` is the top-level object with name, CIDR, tags, subnets, and access rules.
- `subnets` is a map where each key such as `public-a` or `private-a` identifies a subnet.
- Each value in `subnets` is an object with CIDR, availability zone, and optional attributes.
- `ingress_rules` is a map of rule objects; each rule contains protocol, port range, and CIDR list.
- `optional(map(string), {})` allows omitting tags and defaults to an empty map.
- `optional(bool, false)` allows omitting `public`, making subnets non-public by default.

`optional(...)` attributes in object type constraints are supported starting in Terraform 1.3. If a module uses this syntax, declare an appropriate `required_version` so consumers do not run the module with an older Terraform version.

Input values can be supplied in `terraform.tfvars`:

```hcl
network = {
  name       = "training-network"
  cidr_block = "10.20.0.0/16"

  tags = {
    Environment = "practice"
    ManagedBy   = "Terraform"
  }

  subnets = {
    public-a = {
      cidr_block        = "10.20.1.0/24"
      availability_zone = "ap-southeast-1a"
      public            = true
    }

    private-a = {
      cidr_block        = "10.20.2.0/24"
      availability_zone = "ap-southeast-1a"
    }
  }

  ingress_rules = {
    https = {
      description = "HTTPS from office network range"
      protocol    = "tcp"
      from_port   = 443
      to_port     = 443
      cidr_blocks = ["203.0.113.0/24"]
    }
  }
}
```

Here, `private-a` does not specify `public`, so Terraform uses the default `false`. Likewise, subnets without `tags` receive an empty map. `ingress_rules` is optional; if omitted entirely, the module receives an empty map and creates no corresponding ingress blocks.

## 7. Using Nested Data to Create Resources

Once inputs are declared, reference expressions feed data into resources. The following example uses the AWS provider to illustrate creating a VPC and subnets from a nested map:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.network.cidr_block

  tags = merge(var.network.tags, {
    Name = var.network.name
  })
}

resource "aws_subnet" "this" {
  for_each = var.network.subnets

  vpc_id                  = aws_vpc.main.id
  cidr_block              = each.value.cidr_block
  availability_zone       = each.value.availability_zone
  map_public_ip_on_launch = each.value.public

  tags = merge(var.network.tags, each.value.tags, {
    Name = "${var.network.name}-${each.key}"
  })
}
```

`for_each` iterates over each key-value pair in the `subnets` map. `each.key` is the subnet name; `each.value` is the object holding that subnet's attributes. Thanks to stable keys, resource addresses take forms like `aws_subnet.this["public-a"]` and `aws_subnet.this["private-a"]`. Adding a new subnet with a new key does not shift existing resource addresses as list indices would.

An input map clearly expresses each item's identity. Resource `for_each` accepts a map or `set(string)`, not a list directly. If the initial data is a list, decide how to derive stable keys before converting to a map; avoid using an attribute that can change as the key if doing so would cause Terraform to treat an existing resource as a different resource.

## 8. `for` Expressions and Filtering Nested Structures

`for` expressions let you iterate over a collection, build a new collection, or filter elements conditionally. This is useful when a module needs to categorize subnets, construct output maps, or normalize data.

```hcl
locals {
  public_subnets = {
    for name, subnet in var.network.subnets :
    name => subnet
    if subnet.public
  }

  subnet_names = [
    for name, subnet in var.network.subnets : name
  ]
}
```

`public_subnets` keeps items where `public = true`. `subnet_names` builds a list of subnet names. `for` expressions can be nested for multi-level data, though splitting them into well-named locals avoids long, hard-to-inspect expressions.

You can use `for` to transform data before passing it to resources or outputs. Pay attention to the result type: square brackets produce a tuple/list-like result; curly braces produce an object/map-like result. When a specific collection type is required, use `tolist`, `toset`, or `tomap` for explicit conversion.

## 9. Dynamic Blocks for Nested Resource Blocks

Some resources have repeated nested blocks, such as multiple ingress rules in a security group. A `dynamic` block generates nested blocks based on an input collection.

```hcl
resource "aws_security_group" "app" {
  name   = "${var.network.name}-app"
  vpc_id = aws_vpc.main.id

  dynamic "ingress" {
    for_each = var.network.ingress_rules
    iterator = rule

    content {
      description = rule.value.description
      protocol    = rule.value.protocol
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      cidr_blocks = rule.value.cidr_blocks
    }
  }

  tags = var.network.tags
}
```

`dynamic "ingress"` generates one `ingress` block for each item in the `ingress_rules` map. `iterator = rule` names the loop variable for readability; `rule.key` is the key and `rule.value` is the rule object.

Dynamic blocks only generate nested blocks within a single resource or data source. They do not create multiple independent resources. To create multiple resources, use `for_each` or `count` at the resource level. Avoid dynamic blocks when there are only one or two fixed blocks, as explicit configuration is often easier to read.

## 10. Optional Attributes, Default Values, and null

In an object type constraint, attributes can be declared as required or optional. `optional(T)` allows an attribute to be absent; if no default is specified, Terraform uses a `null` value of the corresponding type. `optional(T, default)` supplies a default when the caller omits the attribute or passes `null`.

```hcl
variable "instance" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
    monitoring    = optional(bool, false)
    extra_tags    = optional(map(string), {})
  })
}
```

In this example, `name` is required. The other three attributes have defaults, so callers do not need to supply them if standard values are acceptable. Deliberate defaults make modules easier to use and reduce boilerplate inputs.

Do not set arbitrary defaults on attributes with significant security or cost impact. For example, enabling public access or selecting large instance types should not be hidden behind non-obvious defaults. Defaults should be documented in the module documentation and reflect environment policies.

`null` is not the same as an empty value. An empty map means a map exists with zero entries; `null` means no value is present. For optional attributes, use `optional` to express intent clearly instead of manually handling missing-attribute cases with complex expressions.

## 11. Validating Nested Data

Declaring type constraints is the first layer of validation. Terraform verifies that required attributes are present and values can convert to the expected types. To enforce business rules, use `validation` blocks inside variables.

The network example earlier validated CIDR syntax with `can(cidrhost(...))` and port ranges with `alltrue`. Other useful functions include:

- `length(value)` checks element count or string length.
- `contains(collection, value)` checks whether a value exists in a collection.
- `alltrue(list)` requires every expression in the list to be true.
- `anytrue(list)` requires at least one expression to be true.
- `can(expression)` checks whether an expression evaluates without errors.
- `try(expr1, expr2, ...)` returns the first expression that succeeds without error, useful for reading varying data shapes but should not be used to hide invalid inputs.

Validations should return specific error messages naming the field and the failed rule. For rules tied to created resources, add `precondition` or `postcondition` checks where appropriate to validate conditions before or after operations. Structural checks still complement plan reviews, since a syntactically valid CIDR might still conflict with an existing network.

## 12. Type Conversion and Data Normalization

Terraform can automatically convert compatible values when assigned to a variable with a type constraint. For example, a list can convert to a set, or an object can convert to a target object structure if the required attributes match. Conversion adds flexibility, though it can also discard details such as order or duplicate entries when converting a list to a set.

Common explicit conversion functions:

```hcl
locals {
  zone_set  = toset(["ap-southeast-1a", "ap-southeast-1b"])
  cidr_list = tolist(var.network.ingress_rules["https"].cidr_blocks)
  labels    = tomap({ Environment = "practice", Owner = "platform" })
  port      = tonumber("443")
  enabled   = tobool("true")
}
```

Only convert when you understand the data semantics. `toset` removes duplicates and does not preserve order; `tolist` from a set does not produce a reliable semantic order without sorting; `tomap` requires values to unify to a common type. For data coming from YAML or JSON, use `yamldecode` or `jsondecode`, then pass the result through a typed variable to verify the expected structure.

When handling uncertain data, explicitly define missing values, data types, and error cases. Avoid chaining `try` or casts to coerce an invalid structure into something that looks valid without notifying the module caller.

## 13. Organizing Complex Variables in Modules

A maintainable module should expose an input interface reflecting the infrastructure model. Group structured variables by responsibility—such as `network`, `compute`, `database`, and `monitoring`—rather than stuffing the entire system into one giant object.

Some organization guidelines:

- Choose `object` for a single entity with a known set of attributes.
- Choose `map(object(...))` when each entity needs a stable identifier key for `for_each`.
- Choose `list(object(...))` when element order matters or the input is naturally a sequence.
- Choose `set(string)` for unique, order-independent values.
- Use `optional` for genuinely non-required attributes and provide safe, documented defaults.
- Use `validation` to express business rules that type constraints cannot capture.
- Name attributes clearly and keep structures consistent across modules.

Avoid excessive nesting solely for cosmetic grouping. Deeply nested structures force consumers to write many nested braces and make reference expressions hard to read. Split modules or separate variables by domain of responsibility when groups of data differ in lifecycle, permissions, or purpose.

## 14. Testing and Debugging Data Types

Basic verification workflow for modules with nested data types:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
```

`terraform fmt -check` checks formatting; `terraform init` prepares providers and modules; `terraform validate` validates syntax and configuration structure; `terraform plan` evaluates expressions with actual inputs and reports planned changes. These steps do not replace reviewing permissions, costs, and resource impact.

When you need to inspect the type of an expression or value, open the Terraform console:

```bash
terraform console
```

In the console, you can enter:

```hcl
type(var.network)
type(var.network.subnets)
keys(var.network.subnets)
values(var.network.subnets)
```

The `type` function is meant for inspecting types inside the Terraform console. It confirms whether a value is inferred as an object, map, list, or another expected type. `keys` and `values` help inspect map keys and values.

Common errors:

| Error | Cause | Troubleshooting |
| --- | --- | --- |
| Missing required attribute | Input object lacks a field declared in the type constraint | Add the field or mark it `optional` if truly non-required |
| Wrong element type | An element in a list or map is incompatible with the required type | Inspect input data and normalize types consistently |
| Accessing a nonexistent key | Using a key not present in the map | Check `keys`, inspect input data, or use `lookup` when a sensible fallback exists |
| Passing a list directly to `for_each` | Resource `for_each` requires a map or `set(string)` | Use a map with stable keys or convert intentionally |
| `null` where non-null is expected | Optional attribute without default used as a required value | Use `optional(T, default)` or check for null before referencing |
| Set changes display order | Sets do not guarantee order like lists | Convert to a list and use `sort` if deterministic ordering is needed |

## 15. Conclusion

Nested data types allow HCL to model infrastructure configurations closely matching real-world entities. `list`, `set`, `map`, `object`, and `tuple` address distinct needs around ordering, identifier keys, and attribute shapes. Combining them into types like `map(object({...}))` or `list(object({...}))` helps modules accept organized, reusable inputs.

When designing Terraform modules, choose types that reflect data semantics, use `optional` and defaults deliberately, add validations for business rules, and verify configurations with `fmt`, `validate`, `plan`, and the Terraform console. Clear structures help users understand what a module expects, help Terraform detect input errors early, and keep infrastructure deployments predictable.
