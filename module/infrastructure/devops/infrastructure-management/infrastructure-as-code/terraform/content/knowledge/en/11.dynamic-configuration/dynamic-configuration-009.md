# Transforming Nested Data with flatten and for Expressions

## Why Transform Nested Data?

In Terraform, input data is often organized in structures that reflect how people manage infrastructure: networks contain multiple subnets, applications contain multiple services, user groups contain multiple members, or environments contain multiple components. Nested structures make data readable and express parent-child relationships, yet some resources need a flat collection of elements for use with `for_each`.

Two HCL tools commonly combined for this job are the **for expression** and the **`flatten`** function. A `for` expression iterates over a collection to produce a new list, map, or object; `flatten` turns a list containing nested sub-lists into a one-dimensional list. Combining them lets you convert multi-level data into clearly structured records, then build a map with stable keys for each resource instance.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this technique enables configuring resources dynamically from changing data without duplicating HCL blocks. It is particularly useful when managing multiple networks, subnets, routes, rules, or hierarchically related components. This lesson focuses on iterating collections, flattening nested lists, creating maps for `for_each`, and avoiding common errors when keys or data types do not match.

## Creating New Collections with for Expressions

A `for` expression iterates over elements of a list, tuple, set, map, or object and produces a new collection from each element. There are two common syntaxes:

```hcl
[for value in collection : expression]
```

```hcl
{for key, value in collection : key => expression}
```

Square brackets `[]` create a list. Curly braces `{}` create an object or map where each element has a key and a value. With a map or object, you can declare both key and value when iterating; with a list, the first variable is the element value and a second variable can optionally capture the index.

Example converting a list of names to lowercase:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["API", "Worker", "Scheduler"]
}

locals {
  normalized_names = [
    for name in var.service_names : lower(name)
  ]
}
```

`local.normalized_names` is the list `["api", "worker", "scheduler"]`. A `for` expression preserves the element order of the source list. When iterating over a map or object, Terraform uses lexicographical key order to produce the resulting collection; therefore, do not rely on an arbitrary order of a map.

### Iterating Over Maps and Objects

When the collection is a map or object, you can receive both key and value:

```hcl
variable "environments" {
  type = map(object({
    region = string
    tier   = string
  }))
}

locals {
  environment_labels = {
    for environment_name, environment in var.environments :
    environment_name => "${environment.tier}-${environment.region}"
  }
}
```

In this expression, `environment_name` is the map key and `environment` is the corresponding object. The result is a new map preserving the environment keys with recomputed values.

### Filtering Elements with an if Condition

A `for` expression can include an `if` condition at the end to retain only elements matching a criterion:

```hcl
locals {
  production_environments = {
    for name, environment in var.environments :
    name => environment
    if environment.tier == "production"
  }
}
```

The filter condition is evaluated for each element. The condition must resolve to a known boolean value during the phase when Terraform builds the collection. If the condition depends on an unknown value, Terraform may not be able to determine the resulting keys or elements needed for the plan.

### Using Nested for Expressions

A `for` expression can appear inside the result expression of another `for` expression. For example, iterating over each team and then each member in the team:

```hcl
variable "teams" {
  type = map(object({
    members = list(string)
  }))
}

locals {
  members_by_team = [
    for team_name, team in var.teams : [
      for member in team.members : {
        team   = team_name
        member = member
      }
    ]
  ]
}
```

The inner `for` expression creates a list of records for each team. The outer `for` expression produces a list containing those lists. The result is a two-level structure suitable for passing to `flatten` when a single list of all members is needed.

## The flatten Function Converts Nested Lists into a One-Dimensional List

`flatten(list)` takes a list and replaces any elements that are sub-lists with their contents. The function recursively flattens direct sub-lists until none of the elements in the resulting list are lists.

Simple example:

```hcl
locals {
  nested_numbers = [[1, 2], [3], [4, 5]]
  all_numbers    = flatten(local.nested_numbers)
}
```

The value of `local.all_numbers` is `[1, 2, 3, 4, 5]`. Element order is preserved in the traversal order of the outer list followed by each sub-list.

`flatten` only flattens directly nested lists. It does not reach inside maps or objects to flatten a list stored in an object attribute:

```hcl
locals {
  records = [
    {
      name  = "network-a"
      zones = ["a", "b"]
    },
    {
      name  = "network-b"
      zones = ["c"]
    }
  ]
}
```

`flatten(local.records)` remains a list of two objects; the `zones` lists inside the objects are not unpacked. To obtain all zones, use a `for` expression to access the `zones` attribute, creating a nested list, and then call `flatten`.

## Combining for Expressions and flatten

A common pattern uses an outer `for` expression to iterate over parent objects, an inner `for` expression to iterate over child objects, and then `flatten` to concatenate the sub-lists into a single list.

Suppose a configuration has multiple networks, each with a map of subnets:

```hcl
variable "networks" {
  description = "Networks and subnets to create."
  type = map(object({
    cidr_block = string
    subnets = map(object({
      cidr_block        = string
      availability_zone = string
    }))
  }))
}
```

Input data can be supplied from a `.tfvars` file:

```hcl
networks = {
  production = {
    cidr_block = "10.100.0.0/16"
    subnets = {
      app = {
        cidr_block        = "10.100.1.0/24"
        availability_zone = "ap-southeast-1a"
      }
      data = {
        cidr_block        = "10.100.2.0/24"
        availability_zone = "ap-southeast-1b"
      }
    }
  }
  staging = {
    cidr_block = "10.110.0.0/16"
    subnets = {
      app = {
        cidr_block        = "10.110.1.0/24"
        availability_zone = "ap-southeast-1a"
      }
    }
  }
}
```

We can construct a flat list of records as follows:

```hcl
locals {
  subnet_records = flatten([
    for network_name, network in var.networks : [
      for subnet_name, subnet in network.subnets : {
        network_name      = network_name
        subnet_name       = subnet_name
        cidr_block        = subnet.cidr_block
        availability_zone = subnet.availability_zone
      }
    ]
  ])
}
```

The transformation can be understood in three steps:

1. The outer `for` expression iterates over each `network_name` and `network` pair in the `var.networks` map.
2. The inner `for` expression iterates over each `subnet_name` and `subnet` pair of the current network, creating a list of objects containing both parent and child information.
3. `flatten` concatenates the subnet lists of all networks into a single list of records.

The result `local.subnet_records` has three objects, each representing one subnet. Each record retains `network_name` so we know which network the subnet belongs to. Flattening the structure does not lose parent-child relationships because we included the parent object's key in each child record.

## Converting a Flat List into a Map with Stable Keys for for_each

A resource using `for_each` needs a map or set that can identify instance identities. A flat list is convenient to process, so to create resources with meaningful keys, convert that list into a map using another `for` expression:

```hcl
locals {
  subnets_by_key = {
    for subnet in local.subnet_records :
    "${subnet.network_name}.${subnet.subnet_name}" => subnet
  }
}
```

The resulting map has the keys:

```text
production.app
production.data
staging.app
```

Each value is an object containing network name, subnet name, CIDR, and availability zone. Combining the network name and subnet name produces a unique identifier across the input data. Using only `subnet_name` would cause two networks that both have an `app` subnet to generate duplicate keys, causing Terraform to fail when building the map.

You can then use this map for resources:

```hcl
resource "aws_vpc" "this" {
  for_each = var.networks

  cidr_block = each.value.cidr_block

  tags = {
    Name = each.key
  }
}

resource "aws_subnet" "this" {
  for_each = local.subnets_by_key

  vpc_id            = aws_vpc.this[each.value.network_name].id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = "${each.value.network_name}-${each.value.subnet_name}"
  }
}
```

Terraform creates one VPC for each key in `var.networks`, and then creates one subnet for each key in `local.subnets_by_key`. The expression `aws_vpc.this[each.value.network_name].id` links each subnet to the right network's VPC. The map keys are determined from input variables, so Terraform knows instance addresses before apply; the VPC ID may be unknown during plan, but it sits only in the `vpc_id` attribute value, not in the `for_each` key.

Illustrative resource addresses:

```text
aws_vpc.this["production"]
aws_vpc.this["staging"]
aws_subnet.this["production.app"]
aws_subnet.this["production.data"]
aws_subnet.this["staging.app"]
```

These keys are far more meaningful than list indices `[0]`, `[1]`, because they are bound to network and subnet identifiers. When adding a new subnet, Terraform creates a new instance under its key; when changing an attribute of a subnet without changing its key, the instance address is preserved.

## Filtering Data During Transformation

A `for` expression can combine `if` to exclude elements that do not need resource creation. Suppose each subnet has an `enabled` attribute:

```hcl
variable "networks" {
  type = map(object({
    subnets = map(object({
      cidr_block = string
      enabled    = bool
    }))
  }))
}

locals {
  enabled_subnets = flatten([
    for network_name, network in var.networks : [
      for subnet_name, subnet in network.subnets : {
        network_name = network_name
        subnet_name  = subnet_name
        cidr_block   = subnet.cidr_block
      }
      if subnet.enabled
    ]
  ])

  enabled_subnets_by_key = {
    for subnet in local.enabled_subnets :
    "${subnet.network_name}.${subnet.subnet_name}" => subnet
  }
}
```

Only subnets with `enabled = true` appear in the resulting collection. When using this map as `for_each`, changing `enabled` from `true` to `false` causes the corresponding key to disappear; Terraform will plan to destroy the resource instance managed under that key. Thus, an enable/disable attribute is part of infrastructure lifecycle intent and must be reviewed in the plan.

You can place the condition on the outer `for` expression to skip an entire network, or on the inner `for` expression to filter individual subnets. Place conditions at the data level they describe so the configuration stays readable and avoids duplicating filter logic.

## Grouping Mode When Keys Collide

When building a map with a `for` expression, every key must be unique. If multiple elements map to the same key, Terraform reports a duplicate key error. When the goal is to group multiple values under the same key, you can use grouping mode by adding `...` after the value expression:

```hcl
variable "users" {
  type = map(object({
    team = string
    name = string
  }))
}

locals {
  users_by_team = {
    for user_key, user in var.users :
    user.team => user.name...
  }
}
```

The result is a map where each team maps to a list of member names. The `...` ellipsis tells Terraform to group values sharing the same key into a list instead of throwing a duplicate key error. Element order within each group follows the traversal order of the source collection.

Grouping mode is useful when aggregating data for reporting or building per-group configurations. With resource `for_each`, consider whether each group is genuinely one instance or whether an instance should be created per element. If each member needs its own resource, create unique keys, for example by combining the team and user key.

## Distinguishing flatten, merge, and Other Transformations

`flatten` only flattens nested lists. It does not merge maps and does not deduplicate elements. Other operations serve different purposes:

| Tool | Purpose | Example Result |
|---|---|---|
| `flatten` | Concatenates sub-lists into a single list | `flatten([[1, 2], [3]])` → `[1, 2, 3]` |
| `merge` | Merges multiple maps/objects; duplicate keys in later arguments override earlier ones | `merge({a = 1}, {b = 2})` → `{a = 1, b = 2}` |
| `concat` | Concatenates lists at one level | `concat([1], [2, 3])` → `[1, 2, 3]` |
| `toset` | Converts a collection into a set and removes duplicates | `toset(["a", "a", "b"])` → `set(["a", "b"])` |
| `distinct` | Removes duplicates in a list while preserving first occurrence | `distinct(["a", "a", "b"])` → `["a", "b"]` |

Do not use `merge` to flatten nested lists, and do not use `flatten` to merge maps. Choose the transformation matching the actual data types to avoid unintended type conversions.

## Notes on Data Types and for_each Keys

Terraform infers data types from expressions. When generating a list of objects via a `for` expression, the objects in the list must have compatible structures so Terraform can infer a consistent collection type. If one branch returns a string and another returns an object, normalize the expression or use conditions that yield the same data type.

For resources or modules using `for_each`, map keys or set elements must be known before Terraform executes apply. Map values can contain unknown attributes, but Terraform must know instance identities to construct addresses and the dependency graph. Therefore, do not construct keys using the ID of a newly created resource or a value only available after apply.

Inappropriate example:

```hcl
resource "aws_subnet" "this" {
  for_each = {
    for subnet in local.subnet_records :
    aws_vpc.this[subnet.network_name].id => subnet
  }

  vpc_id     = each.key
  cidr_block = each.value.cidr_block
}
```

If the VPC is created in the same plan, its ID may be unknown, preventing Terraform from determining `for_each` keys. Instead, use stable keys taken from inputs such as `network_name.subnet_name`, and reference the VPC ID in the `vpc_id` attribute as shown earlier.

Keys should be stable in terms of business meaning. If a key changes, Terraform treats it as a different instance address and may propose destroying the old instance and creating a new one. If only a naming convention changed while the underlying object should remain intact, plan an address migration using a `moved` block or appropriate state mechanism, and review the plan.

## Workflow for Building Dynamic Configurations

When transforming nested data into multiple resources, you can follow this workflow:

1. **Describe input types:** use `map(object(...))`, `list(object(...))`, or an appropriate type to model parent-child structures and required attributes.
2. **Iterate each level:** write `for` expressions for the parent collection and child collection; place needed attributes into intermediate objects.
3. **Flatten:** use `flatten` if the result is a list containing sub-lists.
4. **Choose keys:** build a map with a `for` expression, combining parent and child keys to ensure uniqueness and stability.
5. **Filter if needed:** place `if` at the appropriate level to exclude elements that should not be managed.
6. **Attach to resource:** pass the normalized map to `for_each`; keep unknown IDs or attributes in resource values rather than keys.
7. **Verify:** run `terraform fmt`, `terraform validate`, and `terraform plan`; verify instance counts, addresses, and create/update/replace/destroy actions.

Several intermediate expressions can be inspected using `terraform console`:

```hcl
local.subnet_records
local.subnets_by_key
keys(local.subnets_by_key)
values(local.subnets_by_key)
```

The console lets you inspect the collections HCL builds with current input values. In CI/CD, validate and plan can run automatically; apply still requires environment-specific approval workflows and state controls.

## Common Errors and Troubleshooting

**Forgetting `flatten` after nested `for` expressions.** The result remains a list of sub-lists rather than a flat list of records. Inspect the collection structure in the console and wrap the result with `flatten(...)` if needed.

**Flattening while losing parent information.** If you only return child objects, after flattening you no longer know which network or group an element belonged to. Include the parent key in each intermediate object before flattening.

**Duplicate map keys.** Multiple child elements may share the same name across different groups. Combine parent and child keys to create unique keys, or use grouping mode if the goal is to group multiple values under one key.

**Misusing grouping mode.** The `...` suffix turns map values into grouped lists. If each element should be a separate `for_each` instance, create unique keys instead of grouping them.

**`for_each` keys unknown before apply.** Do not use new resource IDs, timestamps, or values returned only after apply as keys. Use logical keys derived from known inputs.

**List order changes shifting `count` addresses.** If elements have distinct identities, consider switching to a map and `for_each` with stable keys. When converting existing resources, plan an address migration to avoid unintended replacements.

**Confusing `flatten` with `merge`.** `flatten` flattens lists; `merge` merges maps/objects. Check collection types before choosing a function.

## Conclusion

`for` expressions allow iterating, transforming, and filtering collections; nested expressions produce multi-level list structures when each iteration returns a sub-list. `flatten` concatenates sub-lists into a flat list, and another `for` expression can turn that list into a map with unique keys for `for_each`. When transforming data, preserve parent information in each record, choose stable keys known at plan time, distinguish `flatten` from `merge` or grouping mode, and inspect resource addresses and change plans. Organizing configurations this way helps Terraform handle nested data cleanly, scalably, and with predictable resource lifecycle control.
