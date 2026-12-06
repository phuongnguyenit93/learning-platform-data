# Using for_each with a Map or Set That Has Stable Identifiers

When a configuration needs to create multiple resources or modules of the same type, Terraform provides `for_each` to create one instance per element of a map or string set. Each instance is identified by a meaningful key, such as a service name, environment, or subnet code. This key becomes part of the resource address in state, allowing Terraform to track each instance independently as the configuration collection changes.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, `for_each` is a key mechanism for describing repetitive infrastructure such as services, subnets, rules, buckets, or application modules. This lesson focuses on choosing between a map or set, designing stable keys, using `each.key` and `each.value`, understanding plan-time evaluation requirements, and safely changing instance addresses.

## Objectives

After this lesson, learners will be able to:

- Use `for_each` with a map or `set(string)` for resources and modules.
- Distinguish the roles of `each.key` and `each.value`.
- Choose meaningful, stable keys to preserve instance identity.
- Recognize constraints regarding plan-time known values, sensitive values, and impure functions.
- Read instance addresses in state and understand the impact of adding, removing, or renaming keys.
- Migrate a configuration from `count` to `for_each` or rename keys safely using `moved` blocks.

## 1. Why Use for_each?

A simple way to create multiple similar resources is to declare separate resource blocks. That approach quickly becomes difficult to maintain as the number of objects grows or as configurations differ across environments.

`for_each` allows a single resource or module block to create multiple instances based on input data:

```hcl
variable "service_names" {
  type    = set(string)
  default = ["api", "worker", "scheduler"]
}

resource "terraform_data" "service" {
  for_each = var.service_names

  input = each.key
}
```

Terraform creates three instances with the addresses:

```text
terraform_data.service["api"]
terraform_data.service["worker"]
terraform_data.service["scheduler"]
```

Each instance has its own identity based on the string element of the set. When `reporting` is added to the set, Terraform adds a new instance. When `worker` is removed, Terraform proposes deleting the corresponding instance. The remaining instances keep their addresses because their keys have not changed.

The core idea is that `for_each` ties identity to a meaningful key. This is advantageous when the collection of elements can change, because adding or removing an element does not shift the indices of the remaining elements.

## 2. for_each Accepts a Map or set(string)

The value of `for_each` must be a map or a set of strings. A list cannot be passed directly to `for_each`.

| Input Type | Example | Instance Key |
| --- | --- | --- |
| `map(T)` | `{ api = {...}, worker = {...} }` | Map keys such as `api`, `worker`. |
| `set(string)` | `toset(["api", "worker"])` | Each string in the set. |
| `list(string)` | `["api", "worker"]` | Not accepted directly; convert to a set if every value is unique. |
| `list(object(...))` | List of objects with a `name` field | Not accepted directly; usually needs conversion to a map with explicitly chosen keys. |

### Using set(string) When the Value Is Also the Identifier

A set is appropriate when each element is both the data to use and the instance's identity:

```hcl
variable "regions" {
  description = "Regions where test configurations should be created"
  type        = set(string)
  default     = ["ap-southeast-1", "ap-northeast-1"]
}

resource "terraform_data" "region" {
  for_each = var.regions

  input = {
    region = each.key
  }
}
```

With a set, `each.key` and `each.value` have the same value. The example above creates one instance per region. Sets deduplicate elements and do not guarantee order, so use them only when order is not meaningful.

### Using a Map When Each Instance Has Its Own Configuration

A map is appropriate when you need a stable key along with configuration attributes:

```hcl
variable "services" {
  description = "Configuration for each service"
  type = map(object({
    port     = number
    replicas = number
    enabled  = bool
  }))

  default = {
    api = {
      port     = 8080
      replicas = 2
      enabled  = true
    }
    worker = {
      port     = 9090
      replicas = 1
      enabled  = true
    }
    scheduler = {
      port     = 9091
      replicas = 1
      enabled  = false
    }
  }
}

resource "terraform_data" "service" {
  for_each = var.services

  input = {
    name     = each.key
    port     = each.value.port
    replicas = each.value.replicas
    enabled  = each.value.enabled
  }
}
```

In this example:

- `each.key` is the map key such as `api` or `worker`.
- `each.value` is the object containing that instance's configuration.
- `each.value.port` and `each.value.replicas` access attributes inside the object.

A map is usually a good choice when you need to create multiple resources with different configurations while keeping their identities stable by name or identifier.

## 3. Designing Stable Keys

Map keys or set elements become part of the resource address in state. Therefore, the key should describe the object's identity and should not change merely because a configuration attribute changes.

Examples of good keys:

- Service names: `api`, `worker`, `scheduler`.
- Environment names: `dev`, `test`, `prod`.
- Subnet codes managed by design: `private-a`, `private-b`.
- Policy group names: `web-ingress`, `admin-access`.

Examples of poor keys:

- Indices derived from the current position in a list if order can change.
- Random values or timestamps that change between plan runs.
- Descriptive attributes that may be edited frequently rather than representing identity.
- Secrets or sensitive data that could appear in resource addresses and logs.

Suppose the initial map has keys `api` and `worker`:

```hcl
services = {
  api = {
    port = 8080
  }
  worker = {
    port = 9090
  }
}
```

If you rename key `api` to `orders-api`, Terraform treats it as removing an old instance and adding a new one, unless appropriate state migration instructions are provided. If you only change `port` for key `api`, the identity stays the same; Terraform plans an update or replacement according to the actual resource's schema.

The design rule should be: the key represents the object, while `each.value` holds the attributes of that object that can change.

## 4. Converting a List to a Set with toset

When the input is a list of strings and each element can serve as an identity, you can convert the list to a set using `toset`:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker", "scheduler"]
}

resource "terraform_data" "service" {
  for_each = toset(var.service_names)

  input = each.value
}
```

`toset` converts a list into a set:

- Removes duplicate values.
- Does not preserve any ordering guarantee of the original list.
- Each string becomes the key of an instance.

For example, `toset(["api", "worker", "api"])` has only two elements. If duplicate elements represent data that must be kept separate, do not use this conversion. Choose a unique key for each object and build a map instead.

Do not use `toset` just to make an arbitrary list compatible with `for_each`. Before converting, verify that each string element is truly a stable identity.

## 5. Converting list(object) into a Map with Explicit Keys

When the input is a list of objects, use a `for` expression to construct a map keyed by an identifying attribute such as `name`:

```hcl
variable "service_definitions" {
  type = list(object({
    name     = string
    port     = number
    replicas = number
  }))

  default = [
    { name = "api", port = 8080, replicas = 2 },
    { name = "worker", port = 9090, replicas = 1 },
  ]
}

locals {
  services_by_name = {
    for service in var.service_definitions : service.name => service
  }
}

resource "terraform_data" "service" {
  for_each = local.services_by_name

  input = each.value
}
```

The resulting map has keys `api` and `worker`. The remaining attributes are kept in `each.value`. This approach works well when the natural input format is a list but Terraform needs identity by name.

If two objects share the same `name`, the map comprehension expression encounters a duplicate key and Terraform reports an error. Do not silently drop an object. Validate uniqueness using a validation rule or normalize data at the source.

## 6. Filtering Instances Conditionally

You can use a `for` expression with an `if` clause to pass only the required elements into `for_each`:

```hcl
resource "terraform_data" "enabled_service" {
  for_each = {
    for name, service in var.services : name => service
    if service.enabled
  }

  input = {
    name = each.key
    port = each.value.port
  }
}
```

Only services with `enabled = true` have instances created. The service key is preserved. If a service changes from `enabled = true` to `false`, the corresponding instance is excluded from the `for_each` set and Terraform plans to destroy the resource managed for that key.

The filter condition is therefore an important part of the resource lifecycle. Do not use an `enabled` flag as a temporary disable toggle if the desired behavior is to keep the resource and only stop using it. In that case, model the operational state via a resource attribute or a separate mechanism.

## 7. each.key and each.value

Inside a block using `for_each`, Terraform provides the `each` object with two attributes:

| Attribute | With a map | With `set(string)` |
| --- | --- | --- |
| `each.key` | The key of the map element | The string value of the set element |
| `each.value` | The value corresponding to that key | The same string value |

Map example:

```hcl
resource "terraform_data" "service" {
  for_each = var.services

  input = {
    service_name = each.key
    port         = each.value.port
  }
}
```

Set example:

```hcl
resource "terraform_data" "region" {
  for_each = toset(["ap-southeast-1", "ap-northeast-1"])

  input = {
    region = each.value
  }
}
```

With a set, using `each.key` or `each.value` yields the same string. With a map, `each.key` is often used for naming or constructing related addresses; `each.value` is used to read the object's configuration.

## 8. Requirement That Keys Be Known at Plan Time

Terraform must determine the number of instances and each instance's address during planning. Therefore, map keys or set values must be known before Terraform executes resource creation operations.

Inappropriate example:

```hcl
resource "terraform_data" "generated" {
  for_each = toset([for item in terraform_data.source : item.id])

  input = each.value
}
```

If `item.id` is only known after the source resource is created, Terraform cannot determine in advance the set of keys to plan for `generated`.

With a map, the set of keys must be known at plan time. Map values may contain unknown attributes as long as the keys are determined and Terraform can plan the instances. With `set(string)`, each value is simultaneously a key, so all values must be known beforehand.

Good design keeps identity in caller-provided inputs, while provider-generated IDs are referenced inside `each.value` or resource attributes once the instances are identified.

Example of a map with static keys and an attribute computed later:

```hcl
locals {
  service_targets = {
    api = {
      name = "orders-api"
      # An attribute referencing an ID created by another resource may be unknown.
    }
  }
}

resource "terraform_data" "target" {
  for_each = local.service_targets

  input = each.value
}
```

In practice, if a map value contains an output from another resource, Terraform can still identify the instance by the key `api`; the unknown part of the value is resolved once the dependency is ready.

## 9. Avoiding Sensitive Keys and Impure Functions

Terraform does not allow using a sensitive collection directly in `for_each`, because instance keys appear in resource addresses, plans, and state information. Never use passwords, tokens, private keys, or personal data as keys.

If you need to pass secrets for each instance, separate the non-sensitive identity from the secret data. For example, use a map of non-sensitive service names for `for_each`, then reference the corresponding secret in a resource attribute marked sensitive by the provider schema. Do not place secrets in resource names or keys.

Impure functions such as `uuid`, `timestamp`, or `bcrypt` are unsuitable for generating `for_each` keys. They can return different results across evaluations or have evaluation deferred until apply time. Instance keys must be stable so Terraform can determine addresses before executing changes.

Do not generate keys from random values, the current time, or a computed attribute that only appears after resource creation. If an object does not yet have a stable identifier, define a business key from input.

## 10. Resource Addresses and Impact on State

When using `for_each`, Terraform stores each instance under an address containing its key:

```text
terraform_data.service["api"]
terraform_data.service["worker"]
```

This address differs from resources using `count`, which use integer indices:

```text
terraform_data.service[0]
terraform_data.service[1]
```

This difference affects how Terraform identifies instances across plan runs. With `count`, when a list shifts positions, subsequent indices may attach to different elements. With `for_each`, as long as the key does not change, identity is preserved even if the input data order changes.

Commands to inspect state:

```bash
terraform state list
terraform state show 'terraform_data.service["api"]'
```

When a key is removed from the map/set, Terraform sees that the instance at that key address is no longer in the configuration and proposes destroying it. When a new key appears, Terraform proposes creating a new instance. When a key is renamed, Terraform normally treats it as deleting the old address and creating a new address unless state migration instructions are given.

## 11. Chaining for_each Across Resources

A resource using `for_each` produces a map of instances. You can pass this map as `for_each` to another resource when the two sets of objects have a one-to-one relationship:

```hcl
resource "terraform_data" "service" {
  for_each = var.services

  input = each.value
}

resource "terraform_data" "monitoring" {
  for_each = terraform_data.service

  input = {
    service_id = each.value.id
    service    = each.key
  }
}
```

`terraform_data.monitoring` uses the same keys as `terraform_data.service`. Terraform infers the dependency graph from the resource reference and creates a corresponding monitoring instance for each service.

In the example, the source resource keys come from `var.services` and are therefore known at plan time. `each.value.id` may be unknown until the service resource is created; this does not prevent Terraform from determining the keys for `monitoring`.

Chaining is useful when each service has its own policy, monitor, or auxiliary configuration. Do not use chaining if the two sets have a many-to-many relationship or need different keys; in that case, construct an intermediate map that explicitly represents the relationship.

## 12. Using for_each with Modules

`for_each` also applies to module blocks. This enables deploying the same module for multiple objects with different configurations:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"

  service_name = each.key
  service_port = each.value.port
  replicas     = each.value.replicas
}
```

Module instance addresses have the form:

```text
module.service["api"]
module.service["worker"]
```

Resources inside the child module belong to addresses with the corresponding module prefix, for example `module.service["api"].terraform_data.app`. Stable keys are therefore important for both resources and modules. Changing a module key may require all resources inside that instance to have their state addresses moved or be treated as new instances.

The child module must declare appropriate input variables and provider requirements. The root module passes data per key and can also pass provider configurations via the `providers` map if the child module requires specific provider configurations.

## 13. Distinguishing for_each from count and dynamic Blocks

| Mechanism | Input | Identity or Result | When to Use |
| --- | --- | --- | --- |
| `count` | Integer | Indexed instances `[0]`, `[1]`, ... | Simple instance counts representable by a number. |
| `for_each` | Map or `set(string)` | Instances with stable string keys | Objects with distinct names or per-key configurations. |
| `dynamic` block | Collection inside one resource | Generates nested blocks within the same resource | Resource schemas with repeatable nested blocks such as ingress rules or disk blocks. |

`for_each` creates multiple independent resource or module instances in state. A `dynamic` block only generates nested blocks inside a single resource; it does not create independent resource addresses.

For example, a security group is one resource, while its ingress rules may be nested blocks generated by `dynamic`. If a provider models each rule as a separate resource, `for_each` can be used on that resource. Check the provider schema to choose the right mechanism.

## 14. Migrating from count to for_each

When a resource currently uses `count`, switching directly to `for_each` causes Terraform to see instance addresses change from integers to string keys. Without migrating state, the plan may propose destroying the old addresses and creating the new ones.

Suppose you previously had:

```hcl
resource "terraform_data" "service" {
  count = length(var.service_names)

  input = var.service_names[count.index]
}
```

After switching to a map:

```hcl
resource "terraform_data" "service" {
  for_each = var.services

  input = each.value
}
```

If the old instance at index `0` actually corresponds to key `api`, you can declare a `moved` block:

```hcl
moved {
  from = terraform_data.service[0]
  to   = terraform_data.service["api"]
}
```

Declare similar blocks for the remaining instances. A `moved` block informs Terraform that an old state address has been renamed to a new address; it does not automatically transform resource contents or verify that the business mapping is correct. The operator must ensure each old index is paired with the right new key.

For one-off changes requiring direct action, `terraform state mv` can also move addresses:

```bash
terraform state mv 'terraform_data.service[0]' 'terraform_data.service["api"]'
```

Prefer `moved` blocks in configuration changes that are reviewed and shared via Git. Before moving state, back up the state according to backend procedures, verify the correct workspace and backend, and then run `plan` to confirm Terraform does not propose unexpected replacements.

## 15. Safely Renaming Keys or Changing Map Structure

If key `api` is renamed to `orders-api`, Terraform by default detects a removed address and a newly created address. If this is only an identity rename and the actual resource should be preserved, use a `moved` block:

```hcl
moved {
  from = terraform_data.service["api"]
  to   = terraform_data.service["orders-api"]
}
```

After adding the block, run `plan` and confirm Terraform shows a state move instead of destroying/creating the resource. Keep `moved` blocks long enough according to the module's compatibility policy so users upgrading from older versions can migrate their state.

If the key changed because the object was genuinely replaced by a different object, do not use `moved` to mask replacement. In that case, destroy/create may be the correct behavior. The decision depends on actual identity, data, and resource lifecycle.

## 16. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `for_each` rejects a list | `for_each` only accepts a map or `set(string)` | Use a map with explicit keys or `toset` if elements are unique identities. |
| Two objects produce the same map key | Duplicate identifying attribute | Check uniqueness and fix source data. |
| Plan reports keys unknown until apply | Keys depend on IDs or outputs created in the same apply | Use static keys from input; keep computed values in `each.value`. |
| Terraform rejects a sensitive collection | Keys could be exposed in resource addresses | Separate public identity from secrets; reference secrets only in required attributes. |
| Instance is destroyed/created after renaming a key | State address changed | Use a `moved` block or `terraform state mv` when identity is unchanged. |
| Switching from count to for_each causes many replacements | Numeric addresses not mapped to new keys | Determine per-instance mapping and add `moved` blocks. |
| Resource creation order differs from expectations | Maps/sets do not represent execution order | Use dependency references or `depends_on` when real dependencies exist; do not rely on collection order. |
| Instance disappears after setting `enabled = false` | Filter removed the key from `for_each` | Filter only if you want Terraform to destroy that instance; otherwise model operational state differently. |

## 17. for_each Verification Workflow

When adding or modifying `for_each`, perform the following steps:

1. Determine object identity and choose a stable map key or set element.
2. Confirm the map/set and key set are known at plan time.
3. Verify keys are unique, non-sensitive, and not generated from impure functions.
4. Use `terraform fmt` and `terraform validate` to check the configuration.
5. Run `terraform plan` and read the address of every instance to be created, updated, or deleted.
6. If changing existing addresses, add `moved` blocks or plan a controlled `state mv`.
7. Check workspace, backend, dependent resources, and data before applying.
8. After apply, use `terraform state list` and `terraform state show` to confirm identities.

Example verification commands:

```bash
terraform fmt -check
terraform validate
terraform plan
terraform state list
```

Planning is critical to verify Terraform understands the mapping between keys and instances correctly. If a key is no longer in the configuration, ensure destroying that instance is intentional before applying.

## 18. Practice Lab

Create a root module using `terraform_data` to manage a list of services with a map. No cloud account is required.

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "services" {
  type = map(object({
    port     = number
    replicas = number
    enabled  = bool
  }))
  default = {
    api = {
      port     = 8080
      replicas = 2
      enabled  = true
    }
    worker = {
      port     = 9090
      replicas = 1
      enabled  = true
    }
    scheduler = {
      port     = 9091
      replicas = 1
      enabled  = false
    }
  }
}

resource "terraform_data" "service" {
  for_each = {
    for name, service in var.services : name => service
    if service.enabled
  }

  input = {
    name     = each.key
    port     = each.value.port
    replicas = each.value.replicas
  }
}

output "service_ids" {
  value = {
    for name, service in terraform_data.service : name => service.id
  }
}
```

Complete the following tasks:

1. Run `terraform init`, `terraform validate`, and `terraform plan`; list the planned instance addresses.
2. Apply in the lab directory and run `terraform state list`.
3. Add the `reporting` key to the map; confirm only one new instance is created.
4. Change the `port` of `api`; identify which instance is affected.
5. Change `enabled` of `worker` to `false`; explain why the `worker` instance is removed from the configuration and the plan proposes destroy.
6. Try renaming key `api` to `orders-api`; observe the old and new addresses in the plan.
7. Add a `moved` block if the goal is only to rename the key while keeping the existing resource; run `plan` and verify the move action.
8. Create a `set(string)` variable for a list of regions, use `toset` with a list containing duplicate elements, and explain the result.
9. Use `terraform destroy` to clean up test resources after finishing.

In your report, explain why map keys were chosen as identities, when a set should be used, and what happens to state if a key is changed without a `moved` block.

## Self-Check

- What data types does `for_each` accept?
- With a map and `set(string)`, how do `each.key` and `each.value` differ?
- Why should map keys be stable and carry business meaning?
- When should you convert a list to a set, and when do you need to build a map from `list(object)`?
- Why must `for_each` keys be known at plan time?
- Why should secrets or dynamically generated UUIDs not be used as keys?
- How can changing a key affect state?
- How do `moved` blocks help migrate from `count` to `for_each`?
- How does `for_each` differ from a `dynamic` block in terms of instance creation scope?
