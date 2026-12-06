# Designing Stable for_each Keys and Avoiding Unknown Data

## 1. Why Are for_each Keys Important?

Terraform can create multiple instances of the same resource or module using two common meta-arguments: `count` and `for_each`. With `for_each`, each instance is identified by a key. That key becomes part of the resource address in state, for example:

```text
aws_instance.app["api"]
aws_instance.app["worker"]
module.network["production"]
```

A key does more than help access an instance in expressions. It also defines the identity Terraform uses to match the configuration against state on subsequent plan runs. If the key changes, Terraform may treat the old instance as removed and a new instance as needing to be created.

Therefore, a `for_each` key needs two properties:

- **Stable:** stays the same when list order or unrelated attributes change.
- **Known at plan time:** Terraform must determine the key set before starting remote resource creation operations.

A value that only appears after `apply`, such as a cloud provider-assigned ID, can be used as an argument or data for another resource, but it cannot serve as a `for_each` key if Terraform does not know it during the plan phase.

This lesson explains how to choose stable keys, separate known keys from potentially unknown values, and avoid common errors when using `for_each` in Terraform configurations.

## 2. How Does for_each Create Instance Identities?

For a resource or module, `for_each` takes a map or a set of strings. Terraform creates one instance for each map key or each set element.

Example with a map:

```hcl
variable "services" {
  type = map(object({
    instance_type = string
    port          = number
  }))
}

resource "aws_instance" "service" {
  for_each = var.services

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

If `var.services` has two keys `api` and `worker`, Terraform creates two instances:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Inside the resource body:

- `each.key` is the key of the current instance.
- `each.value` is the value corresponding to that key.

With a set of strings, each element is both the key and the value:

```hcl
variable "environments" {
  type = set(string)
}

resource "aws_s3_bucket" "logs" {
  for_each = var.environments

  bucket = "company-${each.key}-logs"
}
```

If the set contains `dev`, `test`, and `prod`, the corresponding resource addresses use those exact strings as keys.

The key point is that Terraform manages each instance by key rather than by its position in a list. That is why `for_each` is usually appropriate when each object has a stable name or identifier.

## 3. The Rule of Knowing Keys at Plan Time

Terraform needs to know the `for_each` keys before executing infrastructure changes. With a map, the keys must be determinable during plan. With a string set, all elements used as keys must also be known during plan.

The following example is invalid if the VPC ID is only created during the same apply:

```hcl
resource "aws_vpc" "network" {
  cidr_block = "10.80.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = toset([
    aws_vpc.network.id
  ])

  vpc_id     = each.key
  cidr_block = "10.80.1.0/24"
}
```

`aws_vpc.network.id` is typically an unknown value on the first plan. Because it is used as a set element, Terraform cannot determine the subnet instance address before apply. Terraform will report an error because it does not know the set of keys to create.

The fix is to use a stable configuration key known beforehand, and place the unknown ID inside the map value:

```hcl
locals {
  private_subnets = {
    private_a = {
      cidr_block = "10.80.1.0/24"
      vpc_id     = aws_vpc.network.id
    }
  }
}

resource "aws_subnet" "private" {
  for_each = local.private_subnets

  vpc_id     = each.value.vpc_id
  cidr_block = each.value.cidr_block
}
```

The `private_a` key is known from configuration, so Terraform can determine the address `aws_subnet.private["private_a"]`. The `vpc_id` attribute inside the map value can remain unknown until the VPC is created. Terraform can still plan because the instance identity is clear.

This is a key principle: **keys must be known beforehand, whereas map values may contain unknown attributes**. Separate identity from results created during apply.

## 4. Choosing Keys from Stable Configuration Data

A good key is usually a logical identifier controlled by the team, such as a service name, subnet name, environment code, or component name. The key should reflect the identity the team wants to preserve across deployments.

Example:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
  }))
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.zone

  tags = {
    Name = each.key
  }
}
```

Input values:

```hcl
subnets = {
  public_a = {
    cidr_block = "10.90.1.0/24"
    zone       = "ap-southeast-1a"
  }
  private_a = {
    cidr_block = "10.90.2.0/24"
    zone       = "ap-southeast-1a"
  }
}
```

The keys `public_a` and `private_a` are chosen based on the subnet's logical role. If another subnet is added later, the existing instances retain their addresses.

Prefer keys with these characteristics:

- Easy for operators to understand.
- Unique within the scope of the resource or module.
- Known before applying.
- Independent of provider-generated attributes.
- Unchanged merely because input order changes or a descriptive attribute is updated.

You do not necessarily have to use a display name as the key if that name changes frequently. You can use a separate logical identifier while passing the display name in `each.value`.

## 5. Avoiding List Indices as Keys

Lists are ordered and may contain duplicate elements. Converting a list into a map using indices makes instance identity depend on element position.

Example:

```hcl
variable "service_names" {
  type = list(string)
}

locals {
  services_by_index = {
    for index, name in var.service_names :
    tostring(index) => name
  }
}

resource "aws_instance" "service" {
  for_each = local.services_by_index

  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = each.value
  }
}
```

With the list:

```hcl
service_names = ["api", "worker", "scheduler"]
```

Terraform creates addresses using keys `"0"`, `"1"`, `"2"`. If a new element is inserted at the start of the list, subsequent elements change indices. Terraform may interpret the old addresses as now representing different content and propose replacing or updating multiple instances.

For objects with distinct identities, use a stable identifying attribute to construct the map:

```hcl
locals {
  services_by_name = {
    for service in var.services :
    service.name => service
  }
}
```

Then adding an element at the beginning or end of the list does not change the keys of existing services, provided `service.name` stays unchanged and unique.

If order truly is the identity of each element, such as a list of processing steps with fixed positions, `count` may be more appropriate. However, for long-lived infrastructure resources, consider the risks of inserting, deleting, or reordering a list.

## 6. Using a Set When Only Unique Values Are Needed

If the input is only a list of names to create and preserving order is unnecessary, you can convert the list to a set using `toset`:

```hcl
variable "environments" {
  type = list(string)
}

resource "aws_s3_bucket" "audit" {
  for_each = toset(var.environments)

  bucket = "audit-${each.key}"
}
```

Example input:

```hcl
environments = ["dev", "test", "prod"]
```

Sets remove duplicates and do not guarantee order. The keys are the environment strings themselves. If the input contains two identical values, the set keeps only one element.

Use this only when the input string is both the value to use and a stable identifier. If each element also has multiple attributes such as CIDR, zone, machine size, or tags, a map usually expresses the data more clearly.

Do not use a set to pretend to create stable keys from values that naturally vary by environment. For example, a free-form display name entered by users may not be a good identifier if the team frequently renames it.

## 7. Converting a List of Objects to a Map Using a Natural Key

Many modules receive data as a list of objects because it is convenient for YAML/JSON files or input interfaces. You can convert that list into a map using an identifying attribute.

```hcl
variable "applications" {
  type = list(object({
    name          = string
    instance_type = string
    port          = number
  }))
}

locals {
  applications_by_name = {
    for app in var.applications :
    app.name => app
  }
}

resource "aws_instance" "application" {
  for_each = local.applications_by_name

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Here, `name` becomes each instance's key; the remaining attributes stay in `each.value`. The order of the input list no longer affects resource addresses.

This conversion requires `name` to be unique. If two elements have the same name, the object comprehension will fail due to duplicate keys. Do not use grouping mode `...` to mask duplicate key errors when the goal is to create separate resources; grouping bundles multiple elements into a single value per key and breaks the intended uniqueness of identity.

### Checking for Duplicate Keys

You can validate uniqueness directly on the input variable:

```hcl
variable "applications" {
  type = list(object({
    name          = string
    instance_type = string
    port          = number
  }))

  validation {
    condition = length(var.applications) == length(distinct([
      for app in var.applications : app.name
    ]))
    error_message = "Each application must have a unique name."
  }
}
```

This validation compares the initial element count with the number of unique names. If there are duplicate names, Terraform reports an input error before using the data to create instances.

If names may contain whitespace or case differences, decide on a normalization rule and apply it consistently. However, normalization can also cause two distinct names to collapse into the same key; check uniqueness after normalization.

## 8. Separating Known Keys from Unknown Values

A map used for `for_each` may contain unknown values as long as its keys are determined. This is an important pattern for connecting modules and resources created in the same apply.

For example, a networking module outputs an unknown VPC ID; an application module receives a map of subnets with stable configuration keys:

```hcl
locals {
  application_subnets = {
    api = {
      vpc_id     = module.network.vpc_id
      cidr_block = "10.100.1.0/24"
    }
    worker = {
      vpc_id     = module.network.vpc_id
      cidr_block = "10.100.2.0/24"
    }
  }
}

resource "aws_subnet" "application" {
  for_each = local.application_subnets

  vpc_id     = each.value.vpc_id
  cidr_block = each.value.cidr_block
}
```

The keys `api` and `worker` are literals known in the configuration. `module.network.vpc_id` may be unknown during plan, but it sits in the map value rather than the key.

Terraform can create the addresses:

```text
aws_subnet.application["api"]
aws_subnet.application["worker"]
```

and wait for the VPC ID to be created before calling the provider to create the subnets.

Conversely, if the VPC ID is used as the key:

```hcl
for_each = {
  (module.network.vpc_id) = {
    cidr_block = "10.100.1.0/24"
  }
}
```

Terraform cannot determine the key if the VPC ID is unknown during plan. Moving an unknown value into a map key does not make it known.

## 9. Filtering Elements Without Making Keys Unknown

A `for` expression is often used to filter a map before passing it to `for_each`:

```hcl
variable "services" {
  type = map(object({
    enabled       = bool
    instance_type = string
  }))
}

resource "aws_instance" "service" {
  for_each = {
    for name, service in var.services :
    name => service
    if service.enabled
  }

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
```

If `enabled` is input data known at plan time, Terraform determines which keys are retained. The output map keys remain the service names.

If the filter condition depends on an unknown attribute, Terraform may not know the final key set:

```hcl
# Conceptual example: unsuitable if enabled is computed from
# a value only available after apply.
for_each = {
  for name, service in local.services :
  name => service
  if service.created_id != null
}
```

When `created_id` is unknown, Terraform cannot decide whether the element is retained. Use known configuration attributes to decide which instances exist; keep provider-generated values in the value portion.

A helpful rule: **filter conditions that determine identity must also be computed from data known during plan**.

## 10. Avoiding Impure Functions to Generate Keys

Certain functions such as `uuid`, `timestamp`, and `bcrypt` are treated by Terraform as impure in expression contexts and may have their evaluation deferred. Do not use them to generate `for_each` keys.

Inappropriate example:

```hcl
resource "aws_instance" "worker" {
  for_each = toset([
    uuid(),
    uuid()
  ])

  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Keys must be stable and determined before plan. A value regenerated per evaluation is not a suitable identifier for infrastructure instances.

If a random ID is needed, use a separately managed resource or value-generation mechanism, but do not use a value known only after apply as a key for another resource in the same graph. Instead, create fixed logical keys from configuration and pass the random ID through values or arguments.

Example:

```hcl
variable "workers" {
  type = map(object({
    instance_type = string
  }))
}

resource "random_id" "suffix" {
  for_each    = var.workers
  byte_length = 4
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = "worker-${each.key}-${random_id.suffix[each.key].hex}"
  }
}
```

The keys for both resources are the worker names known in `var.workers`. The random suffix value is used in the tag after the random resource is created. The relationship between the resources is inferred by Terraform via referencing the same key.

## 11. Do Not Use Sensitive Data as Keys

`for_each` keys appear in resource addresses and can be displayed in plans, logs, or error messages. Therefore, Terraform does not allow sensitive values to be used as the `for_each` key set.

Inappropriate example:

```hcl
variable "account_tokens" {
  type      = map(string)
  sensitive = true
}

resource "example_token_consumer" "this" {
  for_each = var.account_tokens
  token    = each.value
}
```

In this situation, the map holds both keys and sensitive data and the entire value is marked sensitive. Secrets must not become part of instance addresses.

If the logical keys are non-sensitive while the object containing secrets is marked sensitive, you can extract the key set with `keys` and intentionally apply `nonsensitive` when appropriate for the actual data:

```hcl
variable "service_credentials" {
  type      = map(string)
  sensitive = true
}

locals {
  service_names = toset(nonsensitive(keys(var.service_credentials)))
}

resource "example_service" "this" {
  for_each = local.service_names

  credential = var.service_credentials[each.key]
}
```

This example assumes service names are not secrets while credential values are secrets. Using `nonsensitive` is safe only when the designer confirms the keys genuinely contain no sensitive information. Never strip the sensitive label merely to bypass `for_each` restrictions.

## 12. count and for_each: Choosing by Identity

`count` creates instances identified by integer index, while `for_each` creates instances identified by map key or set element.

| Criterion | count | for_each |
|---|---|---|
| Input | Integer known at plan time | Map or string set with known keys/elements |
| Instance identity | `count.index` | `each.key` |
| Accessing instance data | Typically by position | By key |
| Suitable for | Multiple equivalent instances, identity by count | Objects with stable names or keys |
| Risk when reordering list | May shift index meaning | Unaffected if keys remain unchanged |
| Per-instance data | Typically taken from list by index | Taken from `each.value` |

`count` example:

```hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "worker-${count.index}"
  }
}
```

`for_each` example:

```hcl
resource "aws_instance" "worker" {
  for_each      = var.workers
  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Use `count` when quantity is what matters and instances can be treated as positionally equivalent. Use `for_each` when each object has a distinct identifier that must remain stable across configuration changes.

Do not choose `for_each` simply because it is newer or more flexible. Choose based on the resource's identity model.

## 13. Changing Keys and Impact on State

Suppose the initial configuration is:

```hcl
variable "services" {
  type = map(string)

  default = {
    api    = "t3.small"
    worker = "t3.micro"
  }
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = each.value
}
```

Terraform manages two addresses:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

If key `worker` is renamed to `background-worker`, Terraform may treat the old address as deleted and the new address as created. If you only changed the logical name and want to preserve the existing object, you need to inform Terraform that the address moved.

With Terraform versions supporting `moved` blocks, you can declare:

```hcl
moved {
  from = aws_instance.service["worker"]
  to   = aws_instance.service["background-worker"]
}
```

After adding the `moved` block, run `plan` and confirm Terraform recognizes a state address move instead of proposing to destroy and recreate the resource. Keep `moved` blocks only according to the module's compatibility policy and migration history.

If migration must be performed via command, `terraform state mv` can also move addresses in state. This is a controlled operation: you must verify the correct workspace/backend and should back up state beforehand. Do not arbitrarily change keys and apply without understanding the impact.

## 14. Designing Stable Keys for Shared Modules

When building reusable modules, treat `for_each` keys as part of the interface that module consumers need to understand. Some design guidelines:

- Use a map as input when each element has an identifier and multiple attributes.
- State clearly in the description that the map key is used as the instance key.
- Define naming conventions: lowercase, hyphens or underscores, length limits if required by the platform.
- Avoid using provider-generated values as keys.
- Avoid using secrets or sensitive identifying information as keys.
- Keep keys stable when changing tags, CIDRs, or configurations that do not alter logical identity.
- Check for duplicate keys when converting a list of objects to a map.
- If keys must change, prepare state migration using `moved` blocks or an appropriate state workflow.

Example of an input variable with a clear description:

```hcl
variable "instances" {
  description = "Map of instances keyed by stable identifier; each key becomes the instance key in state."

  type = map(object({
    ami_id        = string
    instance_type = string
    subnet_id     = string
  }))
}
```

In this example, map keys should be logical names such as `api`, `batch`, or `reporting`. Provider-generated IDs or values from other modules reside in the value.

## 15. Checking for_each Before Apply

When adding or modifying `for_each`, verify:

1. Does the expression return a map or a set of strings?
2. Are all map keys or set members known during plan?
3. Are keys unique and free of sensitive data?
4. Do keys stay stable when lists are reordered or elements are added?
5. Are unknown values placed in values rather than keys?
6. Do filter conditions depend only on values known during plan?
7. Does renaming a key alter existing state addresses?

You can use these commands:

```bash
terraform fmt -recursive
terraform validate
terraform plan
```

Read the plan output to see which instances are created, updated, deleted, or replaced. In particular, inspect addresses of the form `resource.name["key"]`; if many old keys disappear and many new keys appear after a minor change, check whether identity accidentally depends on an index or unstable value.

When you need to check what an expression returns, you can use `terraform console` in an initialized module directory. For example:

```hcl
{
  for app in [
    { name = "api", enabled = true },
    { name = "worker", enabled = false }
  ] :
  app.name => app
  if app.enabled
}
```

The console helps inspect the resulting map and key set. It does not replace `plan`, because `plan` also evaluates state, providers, and unknown values.

## 16. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| `for_each` cannot determine keys | Keys depend on IDs only available after apply | Use known logical keys; move IDs into values |
| Instances replaced after reordering list | Keys were generated from indices | Use map keys based on natural identifiers |
| Duplicate key error | Two elements produce the same map key | Validate uniqueness or fix input data |
| Error due to sensitive value | `for_each` expression contains sensitive data | Separate non-sensitive keys from secrets |
| Error due to impure function | Keys use `uuid`, `timestamp`, or deferred functions | Supply stable keys from configuration |
| Filtering map leaves key set unknown | `if` condition depends on unknown value | Use a condition from inputs known during plan |
| Many state changes after key rename | Logical key was renamed | Use `moved` blocks or controlled state migration |

## 17. Takeaways

`for_each` creates instances based on map keys or set elements. These keys determine resource addresses in state, so they must be stable and known at plan time. With a map, values inside may contain unknown attributes; keep provider-generated IDs, module outputs, or post-apply data in the value portion.

Prefer map keys based on logical names or configuration-controlled identifiers. Avoid using list indices, IDs generated in the same apply, sensitive values, or impure functions as keys. If an existing instance's key must change, plan a state migration and review the plan before applying. This design helps Terraform preserve accurate resource identities as configurations evolve and reduces unintended create/delete operations.
