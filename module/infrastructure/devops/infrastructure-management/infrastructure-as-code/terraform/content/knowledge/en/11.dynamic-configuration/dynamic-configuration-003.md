# Distinguishing count.index from each.key and each.value

## Objectives

Terraform can create multiple instances from the same resource or module using two common meta-arguments: `count` and `for_each`. Both help avoid duplicating HCL blocks, but they identify each instance differently. `count` numbers instances with an integer index; `for_each` identifies instances using a map key or a set element.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. In dynamic configuration, choosing correctly between `count.index` and `each.key`/`each.value` keeps resource addresses readable, stable when data changes, and reduces the risk of Terraform accidentally replacing resources.

After completing this lesson, you will be able to:

- Explain that `count.index` is a zero-based index for each instance.
- Distinguish `each.key` and `each.value` when `for_each` receives a map or a set.
- Choose `count` for identical instances based on quantity and `for_each` for instances with distinct identifiers.
- Predict resource addresses in state when using `count` or `for_each`.
- Recognize the risks of changing the element order of a list used with `count`.
- Check the requirement that inputs must be known before Terraform builds a plan.
- Plan a migration from `count` to `for_each` without unintended resource recreation.

## Two Ways Terraform Creates Multiple Instances

`count` and `for_each` are both meta-arguments usable in resources, data sources, and module calls. They determine the number of instances and how Terraform addresses each instance.

| Characteristic | `count` | `for_each` |
|---|---|---|
| Input | Non-negative integer | Map or `set(string)` |
| Instance identifier | Integer index | Map key or set value |
| Expressions inside block | `count.index` | `each.key`, `each.value` |
| Address in state | `resource.name[0]` | `resource.name["key"]` |
| Suitable when | Instances are nearly identical, differing only in position or count | Each instance has its own name or key and may carry different configuration |

Do not declare `count` and `for_each` together in the same block. Choose the replication method that matches your data structure and resource lifecycle.

## Understanding `count.index`

`count` takes a non-negative integer. Terraform creates that exact number of instances and provides `count.index` inside the block to identify each instance's position. Indexing starts at `0`.

For example, creating one server for each subnet in a list:

```hcl
variable "subnet_ids" {
  description = "List of subnets for application servers."
  type        = list(string)
}

variable "ami_id" {
  description = "AMI ID for the servers."
  type        = string
}

resource "aws_instance" "app" {
  count         = length(var.subnet_ids)
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = var.subnet_ids[count.index]

  tags = {
    Name = "app-${count.index}"
  }
}
```

If `subnet_ids` has three elements, Terraform creates three instances:

| `count.index` Value | Subnet Expression | Resource Address |
|---:|---|---|
| `0` | `var.subnet_ids[0]` | `aws_instance.app[0]` |
| `1` | `var.subnet_ids[1]` | `aws_instance.app[1]` |
| `2` | `var.subnet_ids[2]` | `aws_instance.app[2]` |

`count.index` is the instance's index in the collection created by `count`, not a cloud resource ID and not the index of every list in the configuration. You can use it to access the corresponding element in a list when the two collections are designed in the same order.

Another suitable use case for `count` is enabling or disabling an optional resource:

```hcl
variable "enable_monitoring" {
  description = "Whether to create the monitoring resource."
  type        = bool
  default     = true
}

resource "example_monitor" "app" {
  count = var.enable_monitoring ? 1 : 0

  name = "app-monitor"
}
```

When the variable is `true`, Terraform creates the instance at `example_monitor.app[0]`; when `false`, the resource collection has zero instances. `example_monitor` is an illustrative resource type; in real projects, replace it with a provider-supplied resource.

## Risks of `count` When a List Changes

The address of an instance using `count` is tied to its position, not to the meaning of the element. Suppose the initial list is:

```hcl
subnet_ids = [
  "subnet-api",
  "subnet-worker",
  "subnet-batch",
]
```

Terraform maps the positions to `app[0]`, `app[1]`, and `app[2]`, respectively. If the middle element is removed, the new list is:

```hcl
subnet_ids = [
  "subnet-api",
  "subnet-batch",
]
```

`app[1]` now receives `subnet-batch` instead of `subnet-worker`, and `app[2]` no longer exists. Terraform may update or replace the instance depending on the provider's attributes and schema. As a result, a seemingly small data change can alter multiple addresses or resource lifecycles.

This risk is especially notable when the list comes from data that can be added to, deleted from, or reordered. If each element has its own identity, consider using a map or set with `for_each` so Terraform binds instance addresses to stable keys.

## Understanding `each.key` and `each.value` with a Map

`for_each` can accept a map. Terraform creates one instance per key-value pair. Inside the block:

- `each.key` is the key of the current map element.
- `each.value` is the value corresponding to that key; the value can be a string, number, object, or other suitable data type.

For example, each server has its own name, subnet, and instance type:

```hcl
variable "instances" {
  description = "Server configuration keyed by identifier name."
  type = map(object({
    subnet_id     = string
    instance_type = string
  }))
}

variable "ami_id" {
  description = "AMI ID used for the servers."
  type        = string
}

resource "aws_instance" "app" {
  for_each      = var.instances
  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.key
  }
}
```

A variable file can supply:

```hcl
instances = {
  api = {
    subnet_id     = "subnet-0123api"
    instance_type = "t3.small"
  }
  worker = {
    subnet_id     = "subnet-0456worker"
    instance_type = "t3.medium"
  }
}
```

Terraform creates two addresses:

```text
aws_instance.app["api"]
aws_instance.app["worker"]
```

In the `api` instance, `each.key` is the string `"api"`, and `each.value` is the object containing `subnet_id` and `instance_type`. In the `worker` instance, the key is `"worker"` and the value is the corresponding object. When a new key is added, Terraform creates a new instance at that key's address; when a key is removed, Terraform plans to delete the corresponding instance.

Map keys should be meaningful, stable identifiers, such as `api`, `worker`, `monitoring`. Avoid using a frequently changing value as a key, because changing the key is equivalent to changing the instance's address in state.

## Understanding `each.key` and `each.value` with a Set

`for_each` can also accept a set of strings. With a set, each element is both the key and the value:

```hcl
variable "enabled_services" {
  description = "Names of services to configure."
  type        = set(string)
  default     = ["api", "worker", "scheduler"]
}

resource "example_service_config" "service" {
  for_each = var.enabled_services

  service_name = each.key
  label        = each.value
}
```

In this example, when `each.key` is `"api"`, `each.value` is also `"api"`. Likewise, `worker` and `scheduler` are both the key and value for their respective elements. Instance addresses look like `example_service_config.service["api"]`.

Sets store only unique elements, so duplicate values are removed. Sets do not represent a meaningful order; use keys to identify instances rather than relying on position. `example_service_config` is an illustrative resource type and should be replaced with a real resource in your configuration.

## Direct Comparison of the Three Expressions

| Expression | Available When | Value Received | Example |
|---|---|---|---|
| `count.index` | Block uses `count` | Integer position of the instance, starting at 0 | `1` for the second instance |
| `each.key` | Block uses `for_each` | Map key or the string element of the set itself | `"api"` |
| `each.value` | Block uses `for_each` | Map value or the string element of the set itself | `{ subnet_id = "...", instance_type = "t3.small" }` or `"api"` |

Ask yourself: "Do I need to know which position the instance is at, or which object the instance represents?" If the answer is position in a homogeneous sequence, `count.index` is usually appropriate. If the answer is a meaningful name or key, `each.key` and `each.value` are usually a better fit.

## Choosing count or for_each?

| Scenario | Usually Appropriate Choice | Reason |
|---|---|---|
| Creating a number of identical copies with no separate identity needed | `count` | Concise configuration; quantity is the primary information |
| Enabling or disabling an optional resource | `count = condition ? 1 : 0` | Condition directly produces one or zero instances |
| Each resource has its own name, configuration, or attributes | `for_each` with a map | Key describes identity; value holds configuration |
| Creating a resource for each unique name | `for_each` with `set(string)` | Each element is a stable, unique key |
| List may change order or have middle elements removed | Usually `for_each` | Addresses are based on keys rather than list positions |

There is no rule that every resource must use `for_each`. For a truly uniform collection with a stable count and no need for name-based mapping, `count` is a simple way to express it. Conversely, when each element has its own identity, `for_each` clarifies intent and reduces the impact of inserting or removing elements in the middle.

## Requirement That Inputs Must Be Known at Plan Time

Terraform needs to know the number of instances and the keys of `for_each` before executing resource creation operations. Therefore:

- The `count` value must be a non-negative integer determinable at plan time.
- The map or set used for `for_each` must have keys/elements determinable at plan time.
- An ID returned by a provider only after apply cannot be used as an unknown `for_each` key within the same plan.
- `each.value` may contain attributes unknown before apply in some cases, as long as the identifying key set is already known.

For example, Terraform can create resources from a map with fixed keys whose values come from outputs of other resources. Conversely, if the key itself is randomly generated after apply, Terraform cannot know in advance which instances to create.

If you encounter an error requiring a value to be known upfront, identify which part is unknown: the count, the key, or just a value attribute. You can split the workflow into two controlled applies, or design keys from inputs known beforehand instead of using IDs generated in the same deployment run.

## Accessing Outputs and Instance Addresses

When a resource uses `count`, referencing the entire collection can use a splat expression:

```hcl
output "instance_ids_by_count" {
  value = aws_instance.app[*].id
}
```

When a resource uses `for_each`, the result is a map keyed by instance key. You can access a specific instance or build a map from the values:

```hcl
output "api_instance_id" {
  value = aws_instance.app["api"].id
}

output "instance_ids_by_name" {
  value = {
    for name, instance in aws_instance.app : name => instance.id
  }
}
```

Resource addresses are an important part of state. With `count`, addresses have numeric indices such as `aws_instance.app[0]`; with `for_each`, addresses have keys such as `aws_instance.app["api"]`. When inspecting state, use the exact address to avoid confusing instances.

## Migrating from count to for_each

If a resource is already managed using `count` and you want to switch to `for_each`, map out the transition explicitly from old indices to new keys. Otherwise, Terraform may treat the new addresses as new resources and propose deleting the old addresses.

Suppose you previously had:

```hcl
resource "aws_instance" "app" {
  count = length(var.instance_names)
  # Other attributes...
}
```

You switch to a map with meaningful keys:

```hcl
resource "aws_instance" "app" {
  for_each = var.instances
  # Other attributes taken from each.value...
}
```

If the old instance at `aws_instance.app[0]` is actually the new instance with key `api`, you can declare a `moved` block:

```hcl
moved {
  from = aws_instance.app[0]
  to   = aws_instance.app["api"]
}
```

Add one `moved` block for each address to map. Before applying, inspect the plan to confirm Terraform recognizes the moved addresses instead of creating or deleting instances. For CLI-based state moves, `terraform state mv` can also rename addresses, but it should be performed under a workflow with appropriate backups and change locking.

Do not infer new keys solely from list order if the data has changed or you are no longer certain which instance corresponds to which. Cross-check state, real IDs, and business identity before creating the mapping.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `count.index` is not recognized | The block is using `for_each` or does not declare `count` | Use `each.key`/`each.value` in `for_each`, or declare `count` as intended |
| `each.value` is not recognized | The block does not use `for_each` | Check the block's meta-argument; `each` only exists in blocks using `for_each` |
| `for_each` receives a list and reports invalid type | `for_each` requires a map or `set(string)` | Convert a list of unique names with `toset(...)` or build a map with explicit keys |
| Reordering a list changes resources | `count` addresses are tied to indices | Use `for_each` if elements have distinct identities and plan the address migration |
| `for_each` key is changed | Terraform treats the new key as a new instance and the old key as deleted | Maintain stable keys or declare `moved` blocks for intentional address renames |
| `for_each` or `count` unknown at plan time | Quantity or key set depends on values only available after apply | Use known inputs/keys or split the workflow into stages |
| Set causes output order to vary | Sets do not represent a stable order | Do not rely on indices; sort when an ordered list is needed |

## Self-Check Exercises

1. What number does `count.index` start at, and what does it represent?
2. When `for_each` receives a map, what data do `each.key` and `each.value` hold?
3. When `for_each` receives a `set(string)`, why is `each.key` equal to `each.value`?
4. What can happen when removing an element from the middle of a list used with `count`?
5. Why is a map with stable keys usually more suitable than a list when each resource has its own identity?
6. What information must be known at plan time for Terraform to use `count` or `for_each`?
7. What needs to be done when moving an address from `aws_instance.app[0]` to `aws_instance.app["api"]`?

You have completed this lesson when you can read a Terraform block and identify the correct iteration variable, predict each instance's address, explain the impact when input data changes, and choose the meta-argument that fits the resource lifecycle.

In Terraform modules, prefer keys that reflect business identity when resources have distinct names or configurations. Use `count.index` when order and quantity are truly the intended model. Before applying collection changes, review resource addresses and create, update, replace, or delete plans to avoid unexpected modifications.
