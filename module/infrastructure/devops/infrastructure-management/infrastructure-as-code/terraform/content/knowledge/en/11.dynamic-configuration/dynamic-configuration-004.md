# Assessing the Impact of List Order Changes on Resource Addresses

## 1. Why Can List Order Affect Resources?

Terraform needs a stable address to identify each resource instance in state. This address helps Terraform match an object created in a previous deployment to its declaration in the current configuration. When an address or the data bound to that address changes, the plan may propose updating, replacing, or deleting and recreating the resource.

With `count`, Terraform identifies each instance by its index in the instance list: `[0]`, `[1]`, `[2]`, and so on. If the configuration pulls data from a list, that index is typically tied to the element's position. When elements are inserted, deleted, or reordered, an index may end up representing a different object than in the previous deployment. Terraform does not automatically infer that two elements swapped places while remaining the same servers in business terms.

With `for_each`, Terraform identifies instances by map keys or set elements. If keys are stable, changing the display order of the data does not change resource addresses. Therefore, when each element has a distinct identity such as `web`, `api`, `worker`, or `database`, `for_each` is usually more appropriate than `count` combined with a list whose order might change.

## 2. Resource Instance Addresses in Terraform

The address of a resource without `count` or `for_each` typically looks like:

```text
aws_instance.web
```

When a resource uses `count`, each instance has an index:

```text
aws_instance.web[0]
aws_instance.web[1]
```

When a resource uses `for_each` with a map or set, each instance has a key:

```text
aws_instance.web["frontend"]
aws_instance.web["backend"]
```

Addresses are a critical part of state. When Terraform evaluates a new configuration, it compares each instance's address and attributes against state to decide what to do. Changing an address can cause Terraform to interpret the old instance as gone and a new instance as appearing, unless address move instructions such as a `moved` block or an appropriate state migration operation are provided.

## 3. Using count with a List: Identity Tied to Index

Suppose a module receives a list of servers to create:

```hcl
variable "servers" {
  type = list(object({
    name          = string
    instance_type = string
  }))
}

resource "aws_instance" "server" {
  count = length(var.servers)

  ami           = var.ami_id
  instance_type = var.servers[count.index].instance_type

  tags = {
    Name = var.servers[count.index].name
  }
}
```

Initial input values:

```hcl
servers = [
  {
    name          = "web"
    instance_type = "t3.small"
  },
  {
    name          = "worker"
    instance_type = "t3.medium"
  }
]
```

Terraform creates two addresses:

| Address | Element Used |
| --- | --- |
| `aws_instance.server[0]` | `web` |
| `aws_instance.server[1]` | `worker` |

`count.index` is the instance's index within the resource scope. Instance `[0]` takes the first element; instance `[1]` takes the second element. The index is the identity Terraform uses to reconcile state, not the `name` attribute in the data.

## 4. What Happens When the List Order Is Reversed?

Suppose the list is changed to:

```hcl
servers = [
  {
    name          = "worker"
    instance_type = "t3.medium"
  },
  {
    name          = "web"
    instance_type = "t3.small"
  }
]
```

The addresses are still `[0]` and `[1]`, but the data at each address has changed:

| Address | Before Reversing | After Reversing |
| --- | --- | --- |
| `aws_instance.server[0]` | `web`, `t3.small` | `worker`, `t3.medium` |
| `aws_instance.server[1]` | `worker`, `t3.medium` | `web`, `t3.small` |

Terraform does not automatically rematch them by the `name` attribute. It sees that the configurations of instances `[0]` and `[1]` have changed. The actual outcome depends on the provider's schema and behavior: some attributes can be updated in place, while some attributes force virtual machine replacement. With AWS EC2, changing `instance_type` often leads to replacing the instance according to the AWS provider schema; the Name tag can be updated in place.

Thus, reversing a list can lead to unexpected updates or replacements even though the number of servers has not changed. When resources have disks, IP addresses, local data, or network dependencies, replacement can cause downtime or incur additional costs.

## 5. Adding or Removing an Element in the Middle of a List

The impact of lists does not occur only when reversing the entire order. Suppose the initial list has three elements:

```hcl
servers = [
  { name = "web",    instance_type = "t3.small" },
  { name = "api",    instance_type = "t3.small" },
  { name = "worker", instance_type = "t3.medium" }
]
```

Corresponding addresses:

```text
aws_instance.server[0] -> web
aws_instance.server[1] -> api
aws_instance.server[2] -> worker
```

If the middle element `api` is removed, the list retains `web` and `worker`. Terraform matches by index:

| Address | Before Removal | After Removal |
| --- | --- | --- |
| `[0]` | `web` | `web` |
| `[1]` | `api` | `worker` |
| `[2]` | `worker` | Gone |

Terraform may propose updating or replacing instance `[1]` because its data shifted from `api` to `worker`, while destroying instance `[2]`. If the changed attribute forces replacement, a small change in the middle of the list can impact multiple resources after that position.

When inserting an element in the middle, a similar phenomenon occurs: elements after the insertion point receive new indices. Terraform may treat the old addresses as different instances with the new configuration. This makes adding a single server potentially trigger changes across multiple existing servers.

## 6. When Is count Appropriate?

`count` is appropriate when instances are nearly identical and the separate identity of each element does not matter. For example, creating a number of identical workers without needing to assign a stable business name to each instance.

```hcl
variable "worker_count" {
  type    = number
  default = 3
}

resource "aws_instance" "worker" {
  count = var.worker_count

  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Role = "worker"
  }
}
```

When reducing `worker_count` from 3 to 2, Terraform typically removes the instance with the highest index `[2]`, keeping `[0]` and `[1]`. This is the desired behavior if instances are interchangeable and not tied to specific identities.

If each element has its own attributes, is referenced by other resources, or needs to preserve identity across reorderings, consider `for_each` with stable keys.

## 7. Using for_each with a Map: Identity Tied to Key

`for_each` accepts a map or `set(string)`. With a map, the key becomes part of the instance address; the value holds configuration data. For example:

```hcl
variable "servers" {
  type = map(object({
    instance_type = string
  }))
}

resource "aws_instance" "server" {
  for_each = var.servers

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Input values:

```hcl
servers = {
  web = {
    instance_type = "t3.small"
  }
  worker = {
    instance_type = "t3.medium"
  }
}
```

Resource addresses:

```text
aws_instance.server["web"]
aws_instance.server["worker"]
```

If you reorder the entries in the map while keeping the keys `web` and `worker`, the resource addresses do not change. Terraform still identifies each server by its key, even though the layout of the entries in the file has changed.

If you add the `scheduler` key, Terraform only needs to create a new instance for `scheduler`. If you remove the `worker` key, Terraform will destroy the instance corresponding to `worker`; the remaining keys do not have their indices shifted. This is a major advantage when data represents objects with distinct identities.

## 8. Using for_each with set(string)

When each element only needs a single identifier string, a set can be used:

```hcl
variable "bucket_names" {
  type = set(string)
}

resource "aws_s3_bucket" "logs" {
  for_each = var.bucket_names

  bucket = each.key
}
```

Example input:

```hcl
bucket_names = [
  "app-logs",
  "audit-logs",
  "metrics-logs"
]
```

Terraform creates addresses based on each value:

```text
aws_s3_bucket.logs["app-logs"]
aws_s3_bucket.logs["audit-logs"]
aws_s3_bucket.logs["metrics-logs"]
```

Sets have no stable order and remove duplicate values. This is suitable when order is meaningless and each value is itself the identity. If you need to store different attributes for each object, using `map(object)` is usually more appropriate.

You cannot pass a list directly to a resource's `for_each`. You can convert a list of strings to a set using `toset(var.names)` if deduplication is acceptable and order is not needed.

## 9. Converting a List of Objects into a Map with Stable Keys

Sometimes source data naturally comes as a list of objects, yet the resource needs a stable identity. You can build a map with a `for` expression, using an identifying attribute such as `name` as the key:

```hcl
variable "servers" {
  type = list(object({
    name          = string
    instance_type = string
    subnet_id     = string
  }))
}

locals {
  servers_by_name = {
    for server in var.servers : server.name => server
  }
}

resource "aws_instance" "server" {
  for_each = local.servers_by_name

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.key
  }
}
```

Instance addresses use `server.name`, for example `aws_instance.server["web"]`. If the list is reordered while names remain unchanged, the addresses remain stable.

Keys must be unique and stable. If two elements share the same `name`, the map-building expression will raise a duplicate key error. You can add validation to check that names do not duplicate:

```hcl
variable "servers" {
  type = list(object({
    name          = string
    instance_type = string
    subnet_id     = string
  }))

  validation {
    condition = length(var.servers) == length(toset([
      for server in var.servers : server.name
    ]))
    error_message = "Each server must have a unique name."
  }
}
```

Do not use an element's position as the map key if the goal is to preserve identity across order changes. For example, `{ for index, server in var.servers : tostring(index) => server }` still creates index-based identity and carries the same risks as `count`.

## 10. Comparing the Impact of count and for_each

| Input Change | `count` with List | `for_each` with Map/Set Having Stable Keys |
| --- | --- | --- |
| Reordering elements | Values tied to indices may swap, leading to instance updates or replacements | Addresses do not change if identifying keys/elements remain the same |
| Appending an element at the end | Adds an instance with a new index at the end | Adds an instance for the new key |
| Inserting an element in the middle | Subsequent elements may receive different indices | Only adds an instance for the new key |
| Removing an element in the middle | Subsequent elements may shift indices | Only removes the instance whose key was removed |
| Changing attributes while keeping identity | Terraform evaluates changes at the indexed address | Terraform evaluates changes at the corresponding key address |
| Renaming a map key | Not applicable in this way | Old address disappears and new address appears, unless migrated |

`for_each` does not guarantee that all changes avoid replacement. If a resource attribute changes and the provider requires replacement, Terraform can still create a new resource and destroy the old one. The benefit of stable keys is that Terraform knows exactly which instance corresponds to which object, avoiding confusion simply because an element's position changed.

## 11. Changing a for_each Key Also Changes the Address

With `for_each`, order does not matter, but keys matter greatly. For example, an old address is:

```text
aws_instance.server["web"]
```

If you rename the key from `web` to `frontend`, Terraform normally sees an old instance removed and a new instance added:

```text
aws_instance.server["frontend"]
```

Even if other configuration values do not change, the state address has changed. If this is just an identity rename and you want to keep the existing resource, declare an address migration using a `moved` block or use `terraform state mv` following an appropriate workflow.

## 12. Moving Addresses with moved Blocks

A `moved` block tells Terraform that an old address is moved to a new address within the same state. For example, a resource previously used `count`:

```hcl
resource "aws_instance" "server" {
  count = length(var.servers)
  # ...
}
```

After switching to `for_each`, declare the corresponding address mappings:

```hcl
moved {
  from = aws_instance.server[0]
  to   = aws_instance.server["web"]
}

moved {
  from = aws_instance.server[1]
  to   = aws_instance.server["worker"]
}
```

This declaration states that previous instance `[0]` is now `web`, and `[1]` is `worker`. Terraform can move the addresses in state during planning, instead of assuming the old instances were deleted and new instances must be created.

`moved` blocks are declared at module level, outside resource blocks. They are supported starting in Terraform 1.1.0. Keep move instructions in source code while needed to support users upgrading from older addresses; removing them too early can leave un-upgraded states unaware of how to move addresses.

Moving an address does not guarantee a resource will not be replaced for another reason. After applying the mapping, Terraform still compares attributes and the provider may require replacement if the configuration actually changes an immutable attribute.

## 13. Moving Addresses with terraform state mv

In some state administration workflows, `terraform state mv` can be used to move addresses directly:

```bash
terraform state mv \
  'aws_instance.server[0]' \
  'aws_instance.server["web"]'
```

This command changes the address in state; it does not create or destroy physical resources on the platform. You must use the right backend and workspace, ensure no other Terraform process is running, and keep a state backup according to operational procedures. With remote backends, locking should be enabled and functioning properly.

`moved` blocks are usually easier to review and can be stored in version control; `terraform state mv` is a direct operation on state and requires tighter coordination. Do not run both methods for the same migration without understanding the current state. After moving, always run `terraform plan` to confirm Terraform recognizes the instances properly.

## 14. Checking Impact Before Applying

When modifying a list, map, `count`, or `for_each`, inspect the current addresses and the new plan:

```bash
terraform workspace show
terraform state list
terraform plan -out=tfplan
terraform show tfplan
```

`terraform state list` helps record the resource instance addresses currently in state. `terraform plan` shows which instances Terraform intends to create, update, replace, or delete. `terraform show tfplan` lets you inspect the saved plan before applying.

In the plan, pay attention to:

- Which instance addresses are preserved.
- Which addresses disappear and which new addresses appear.
- Which attributes are only updated in place.
- Which attributes force resource replacement.
- Whether there are deletions of data, disks, IPs, DNS, or dependent resources.
- Whether `moved` blocks produce the right mapping from old instances to new instances.

Do not apply simply because the resource count in the plan stays the same. A plan can replace multiple instances even when the before-and-after total count is unchanged. Compare the addresses and business identities of each instance.

## 15. Common Errors

| Error | Cause | Fix |
| --- | --- | --- |
| Reordering a list replaces multiple servers | `count.index` binds identity to element position | Use `for_each` with stable keys if each server has a distinct identity |
| Removing a middle list element changes subsequent instances | Subsequent elements receive new indices | Switch to a map/set or plan an address migration |
| Passing a list directly to `for_each` | `for_each` accepts a map or `set(string)`, not a list directly | Use a map with stable keys or `toset` if elements are unique identifier strings |
| Map has duplicate keys | Two objects use the same key | Choose unique keys and verify with validation |
| Renaming a `for_each` key causes destroy/create | Keys are part of the state address | Use a `moved` block or `terraform state mv` if it is an identity rename of the same object |
| Assuming `for_each` prevents all replacements | Resource attributes can still force replacement | Read the plan and provider documentation for each attribute |
| Using list indices as map keys | Keys still change when sorting or inserting/removing elements | Use stable business IDs such as service names or identifiers |

## 16. Practice Workflow for Assessing Order Changes

You can practice in an experimental root module with three servers named `web`, `api`, and `worker`:

1. Declare `servers` as `list(object(...))` and create resources using `count`.
2. Run `terraform plan`, then apply in an authorized practice environment and record the `[0]`, `[1]`, `[2]` addresses using `terraform state list`.
3. Reverse the list order and run `plan`; compare the attributes of each address and identify which instances would be updated or replaced.
4. Restore the configuration or work in a separate test state before continuing.
5. Change the input to `map(object(...))` with keys `web`, `api`, `worker`, then use `for_each`.
6. If you need to keep the created instances, declare `moved` blocks mapping each old index to its corresponding key.
7. Run `plan` and inspect the address move notices; confirm there are no unexpected delete/create operations.
8. Reorder how the entries are written in the map and run `plan` again; keyed addresses remain stable.
9. Try removing one key and adding another to observe Terraform affecting only the instances whose keys changed.

When practicing against a real cloud, check costs, data, and access permissions. Never apply a plan with unexpected replacements on shared or production environments. You can stop at the plan step to observe the impact without creating additional resources.

## 17. Conclusion

When using `count` with a list, resource instance addresses are index-based. Reordering, inserting, or deleting elements can cause instance data to shift onto different addresses, leading to unexpected updates, replacements, or resource destruction. `for_each` with a map or set identifies each instance by a stable key, so changing presentation order does not change addresses.

Choose `count` for identical instances that do not need separate identities; choose `for_each` when each element has a stable identifier. When migrating from old addresses to new addresses, use `moved` blocks or `terraform state mv` following state management procedures. Before applying, always read the plan and compare addresses, identities, replaced attributes, and impacts on data and services.
