# Using for Expressions to Transform Lists, Sets, and Maps

## 1. Why Do We Need for Expressions?

In Terraform configurations, infrastructure data is often represented as collections: a list of subnets, a set of deployment regions, or a map containing the configuration of each service. When inputs change, manually declaring each output value easily produces long, repetitive configurations that are hard to keep in sync.

HCL provides **for expressions** to iterate over the elements of a collection and produce a new collection. You can use them to normalize names, extract attributes, filter elements by condition, reshape data structures, or group multiple elements under the same key.

In Terraform, for expressions commonly appear in `locals` blocks, input variable values, resource arguments, or when preparing data for `for_each`. They describe how data is transformed directly within the configuration while letting Terraform track the related references and dependency relationships.

This lesson focuses on using for expressions with three common collections:

- **list:** an ordered list that can contain duplicate values.
- **set:** an unordered collection that does not keep duplicate elements.
- **map:** a collection of key-value pairs where each key is unique.

## 2. Basic Syntax of a for Expression

A for expression has two main output forms: square brackets produce a tuple and curly braces produce an object.

**Tuple form:**

```hcl
[for value in collection : result_expression]
```

**Object form:**

```hcl
{
  for key, value in collection : result_key => result_value
}
```

Where:

- `collection` is the list, tuple, set, map, or object to iterate over.
- `value` receives the value of the current element.
- `key` receives the index or key of the element when the collection has indices or keys.
- `result_expression` determines the value added to the resulting tuple.
- `result_key => result_value` determines the key and value of the resulting object.

You can add an `if` clause at the end to keep only elements that satisfy a condition:

```hcl
[for value in collection : result_expression if condition]
```

With an object expression, the filter clause is placed after the value expression:

```hcl
{
  for key, value in collection : result_key => result_value
  if condition
}
```

A for expression does not execute commands to modify resources. It only produces values from input data; Terraform uses those values in other parts of the configuration.

## 3. Transforming Lists

Lists store elements in order. When iterating over a list, you can receive both the index and the value:

```hcl
locals {
  services = ["Web", "API", "Worker"]

  normalized_services = [
    for service in local.services : lower(service)
  ]

  numbered_services = [
    for index, service in local.services : "${index + 1}-${service}"
  ]
}
```

Result:

- `normalized_services` is `["web", "api", "worker"]`.
- `numbered_services` is `["1-Web", "2-API", "3-Worker"]`.

List indices start at 0. In the example, 1 is added to display sequence numbers using conventional counting.

### Extracting Attributes from a List of Objects

In infrastructure configurations, a list often contains multiple objects with the same structure. For example, each subnet has a name, a CIDR range, and a zone:

```hcl
variable "subnets" {
  type = list(object({
    name = string
    cidr = string
    zone = string
  }))
}

locals {
  subnet_names = [
    for subnet in var.subnets : subnet.name
  ]

  subnet_cidrs = [
    for subnet in var.subnets : subnet.cidr
  ]
}
```

With input:

```hcl
subnets = [
  {
    name = "public-a"
    cidr = "10.20.1.0/24"
    zone = "ap-southeast-1a"
  },
  {
    name = "private-a"
    cidr = "10.20.2.0/24"
    zone = "ap-southeast-1a"
  }
]
```

The two expressions produce a list of subnet names and a list of corresponding CIDRs. The order of elements in the result preserves the order of the input list.

### Filtering Elements in a List

Place an `if` condition after the expression to exclude unsuitable elements:

```hcl
variable "services" {
  type = list(object({
    name    = string
    enabled = bool
  }))
}

locals {
  enabled_service_names = [
    for service in var.services : service.name
    if service.enabled
  ]
}
```

Only services with `enabled = true` appear in the result. The order of elements is preserved from the input list.

### Transforming and Filtering Simultaneously

You can combine functions and conditions in the same expression:

```hcl
locals {
  normalized_names = [
    for service in var.services : lower(trimspace(service.name))
    if service.enabled && trimspace(service.name) != ""
  ]
}
```

Each name has leading and trailing whitespace removed with `trimspace`, is converted to lowercase with `lower`, and is only kept when the service is enabled and the name is non-empty.

## 4. Transforming Sets

A set is a collection that keeps only unique elements and does not guarantee order like a list. Sets are useful when you only care whether a value is present, such as a list of regions or security groups to apply.

You can create a set using the `toset` function:

```hcl
locals {
  requested_zones = toset([
    "ap-southeast-1b",
    "ap-southeast-1a",
    "ap-southeast-1b"
  ])

  upper_zones = [
    for zone in local.requested_zones : upper(zone)
  ]
}
```

The input set keeps only one occurrence of each zone. `upper_zones` is a tuple containing the zones converted to uppercase.

With a set, only one loop variable is needed to receive the current value. There is no stable index like a list and no key like a map.

### Filtering a Set and Producing a Result Set

A for expression with square brackets produces a tuple. If you want the result to be a set, wrap the expression with `toset`:

```hcl
variable "allowed_regions" {
  type = set(string)
}

locals {
  selected_regions = toset([
    for region in var.allowed_regions : region
    if startswith(region, "ap-southeast-")
  ])
}
```

The result contains only regions with the `ap-southeast-` prefix and no duplicate elements.

### Notes on Ordering

Lists preserve input order. Sets do not preserve the order written by the author. When Terraform converts a set into an ordered collection to display the result of a for expression, the order is determined by Terraform's rules: string sets are sorted lexicographically; sets of other types may have no guaranteed order. Therefore, do not rely on element positions when the source data is a set.

If order matters to the configuration, use a list. If you only need a collection of unique values, use a set and do not depend on its ordering.

## 5. Transforming Maps

Maps store data as key-value pairs. When iterating over a map, you can receive both the key and the value:

```hcl
locals {
  instance_types = {
    dev     = "t3.micro"
    staging = "t3.small"
    prod    = "t3.large"
  }

  normalized_types = {
    for environment, instance_type in local.instance_types :
    environment => upper(instance_type)
  }
}
```

The result is an object with the same environment keys, while the instance type values are converted to uppercase. With maps or objects, Terraform iterates in lexicographical key order when an ordered result is needed.

### Selecting an Attribute from a Map of Objects

A map often stores configurations for multiple resources by identifier:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    enabled    = bool
    zone       = string
  }))
}

locals {
  subnet_cidrs = {
    for subnet_name, subnet in var.subnets :
    subnet_name => subnet.cidr_block
  }
}
```

Each key in the input map becomes a key in the resulting object; the value is transformed into the CIDR of the corresponding subnet.

### Filtering a Map by Attribute

You can use `if` to keep only entries that satisfy a condition:

```hcl
locals {
  enabled_subnets = {
    for subnet_name, subnet in var.subnets :
    subnet_name => subnet
    if subnet.enabled
  }
}
```

The result keeps the key and object structure of the enabled subnets. This is a useful pattern when you only want to create resources from entries marked active.

### Swapping Keys and Values

The part before `=>` defines the output key, and the part after defines the output value. Therefore, you can change how data is represented:

```hcl
locals {
  service_ports = {
    api    = 8080
    web    = 80
    worker = 9000
  }

  ports_by_number = {
    for service_name, port in local.service_ports :
    tostring(port) => service_name
  }
}
```

The resulting object uses the port number converted to a string as the key, and the service name as the value. Ensure the generated keys are unique; if two services share the same port, this expression will raise a duplicate key error.

## 6. Creating an Object from a List and Grouping Duplicate Keys

For expressions do not only convert maps to objects. The object expression form also lets you turn a list into a key-based lookup structure:

```hcl
locals {
  services = [
    { name = "api", port = 8080 },
    { name = "web", port = 80 },
    { name = "worker", port = 9000 }
  ]

  services_by_name = {
    for service in local.services :
    service.name => service
  }
}
```

The result is an object with keys `api`, `web`, and `worker`. Each value is the corresponding service object. This structure is convenient when you need to look up by name instead of scanning the entire list.

### When Output Keys Are Duplicated

If two elements produce the same key, a regular object expression will report an error. For example, grouping users by role may have multiple users with the same role:

```hcl
variable "users" {
  type = map(object({
    role = string
  }))
}

locals {
  users_by_role = {
    for username, user in var.users :
    user.role => username...
  }
}
```

The ellipsis `...` after the value expression enables **grouping mode**. Instead of requiring each key to appear only once, Terraform collects values sharing the same key into a tuple.

For example, if `alice` and `minh` both have the role `developer`, the result has a structure like:

```hcl
{
  developer = ["alice", "minh"]
  operator  = ["linh"]
}
```

Grouping mode is useful when you need to aggregate multiple elements by an attribute such as role, region, or resource type. If you do not intend to group items, ensure the output keys are unique.

## 7. Combining Multiple Collections and Nested Transformations

A collection can contain objects that internally hold lists or maps. You can nest for expressions to transform each layer of data.

For example, a project has multiple networks; each network contains multiple subnets:

```hcl
variable "networks" {
  type = map(object({
    subnets = map(object({
      cidr_block = string
      zone       = string
    }))
  }))
}

locals {
  subnet_cidrs_by_network = {
    for network_name, network in var.networks :
    network_name => [
      for subnet_name, subnet in network.subnets :
      subnet.cidr_block
    ]
  }
}
```

The result is an object keyed by network name; each value is a tuple containing the CIDRs of the subnets belonging to that network.

If you need to bring the subnets of all networks into a single flat collection, you can combine this with the `flatten` function:

```hcl
locals {
  all_subnets = flatten([
    for network_name, network in var.networks : [
      for subnet_name, subnet in network.subnets : {
        key        = "${network_name}.${subnet_name}"
        network    = network_name
        subnet     = subnet_name
        cidr_block = subnet.cidr_block
        zone       = subnet.zone
      }
    ]
  ])
}
```

The inner expression creates a tuple for each network. `flatten` flattens the nested tuples into a single tuple of subnet objects. You can then convert that tuple into a lookup object:

```hcl
locals {
  subnets_by_key = {
    for subnet in local.all_subnets :
    subnet.key => subnet
  }
}
```

When constructing keys from multiple components, choose a joining format that avoids collisions and ensures stable keys. Meaningful keys help readers understand identifiers and support using the data for `for_each`.

## 8. Using for Expressions to Prepare Data for for_each

`for_each` allows a resource or module to have multiple instances based on a map or set of strings. A for expression is commonly used to filter and normalize inputs before Terraform creates instances.

For example, create only enabled subnets:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
    enabled    = bool
  }))
}

variable "vpc_id" {
  type = string
}

resource "aws_subnet" "this" {
  for_each = {
    for name, subnet in var.subnets :
    name => subnet
    if subnet.enabled
  }

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.zone

  tags = {
    Name = each.key
  }
}
```

The for expression creates a map containing only subnets with `enabled = true`. Terraform creates one instance for each key in that map:

- `each.key` is the subnet name.
- `each.value` is the corresponding subnet configuration object.

Map keys are used as instance identifiers in state. Choose meaningful and stable keys, such as `public-a` or `private-b`, rather than using a position that could shift when a list is reordered.

`for_each` keys must be known at plan time. If a key depends on a value only available after apply, Terraform cannot determine the set of instances to create in advance. Sensitive values are also unsuitable as keys because instance keys are displayed in resource addresses and plans.

If the initial input is a list, you can convert it into a map with a for expression when each element has a unique identifying attribute:

```hcl
locals {
  subnet_map = {
    for subnet in var.subnet_list :
    subnet.name => subnet
  }
}
```

If two elements have the same `name`, the expression will fail due to duplicate keys. Verify identifier uniqueness or use grouping mode if the goal is genuinely to group multiple elements under one key.

## 9. Combining for Expressions with Functions

For expressions are often combined with functions to normalize or aggregate data. Some commonly used functions:

| Function | Purpose | Example |
|---|---|---|
| `lower`, `upper` | Normalize letter case | `lower(name)` |
| `trimspace` | Remove leading/trailing whitespace | `trimspace(value)` |
| `format` | Format a string from a template | `format("%s-%02d", name, index)` |
| `distinct` | Remove duplicate elements from a list | `distinct(values)` |
| `flatten` | Flatten nested collections | `flatten(nested_lists)` |
| `toset` | Convert to a set, removing duplicates | `toset(values)` |
| `tolist` | Convert a compatible collection to a list | `tolist(values)` |
| `tomap` | Convert an object or compatible collection to a map | `tomap(values)` |

Example normalizing tag names and removing duplicate values:

```hcl
locals {
  raw_tags = ["Platform", "platform", " Security ", "Security"]

  normalized_tags = distinct([
    for tag in local.raw_tags : lower(trimspace(tag))
  ])
}
```

The result is the list `["platform", "security"]`. The for expression normalizes each element; `distinct` removes repeated values after normalization.

Distinguish the roles of the two parts: the for expression describes how to iterate and build the collection; the function performs a specific operation on a value or collection. Choosing the right functions keeps expressions concise and easy to understand.

## 10. Result Types and Common Errors

The brackets of a for expression determine the resulting collection form:

- `[for ... : ...]` produces a tuple.
- `{for ... : key => value}` produces an object.
- You can use `tolist`, `toset`, or `tomap` to convert to the desired collection type when elements meet type requirements.

Terraform infers element types from the expressions. When branches produce incompatible types, the configuration may report an error or require explicit conversion.

| Issue | Cause | How to Handle |
|---|---|---|
| Duplicate object key | Multiple elements generate the same output key | Choose unique keys or use grouping mode `...` |
| Unexpected result order | Input data is a set or map/object | Use a list if order is required; do not rely on set ordering |
| Missing elements in result | `if` clause filters out elements | Check the condition and input data |
| Wrong result type | Expression produces tuple/object while consumer expects another type | Use the appropriate conversion function and check type constraints |
| Cannot use for_each | Key unknown at plan time or sensitive key | Produce stable, non-sensitive keys known before apply |
| Non-existent attribute error | Accessing a misspelled object attribute name | Check the object schema and attribute spelling |

A common point of confusion is that tuple and list, and object and map, are not completely synonymous. Tuple and object are structural types that can carry specific element or attribute types; list and map are more uniform collection types. A for expression with square brackets or curly braces creates a tuple or object before it can be converted to a list or map.

## 11. Testing for Expressions with terraform console

When you do not want to create resources yet, you can test expressions using `terraform console` in an initialized root module directory. For example, enter:

```hcl
[for name in ["API", "Web", "Worker"] : lower(name)]
```

Terraform returns a collection containing the lowercase strings.

Try filtering a list:

```hcl
[for port in [80, 443, 8080] : port if port < 1000]
```

Try transforming a map:

```hcl
{
  for name, port in {
    web = 80
    api = 8080
  } : name => tostring(port)
}
```

Try grouping mode:

```hcl
{
  for name, role in {
    alice = "developer"
    minh  = "developer"
    linh  = "operator"
  } : role => name...
}
```

The console lets you observe the value and result type of an expression directly. It does not replace `terraform validate` or `terraform plan`, but it is useful for testing data transformation logic before putting it into a configuration.

## 12. Key Takeaways

A for expression iterates over a collection and creates a new collection. Use square brackets to create a tuple, curly braces to create an object; use an `if` clause to filter; use the appropriate pair of loop variables to receive indices, keys, and values. With map expressions, you can swap keys and values; when multiple elements share the same key, grouping mode `...` collects them into a tuple.

Lists are suitable when order matters, sets are suitable when unique values are needed, and maps are suitable when looking up by stable keys. Understanding the iteration rules for each collection type, result types, and `for_each` requirements helps build flexible, readable, and extensible Terraform configurations without repeating manual declarations.
