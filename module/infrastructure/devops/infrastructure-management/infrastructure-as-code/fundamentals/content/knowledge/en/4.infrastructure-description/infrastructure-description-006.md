# Expressing Resource Conditions and Quantities While Keeping Plans Easy to Verify

When describing infrastructure with Infrastructure as Code (IaC), an environment may require different quantities of resources depending on its purpose. A testing environment might need only one server, while production needs multiple servers; a component may be created only when a feature is enabled; a network resource may need multiple configuration rules based on an input list.

IaC provides ways to express conditions and quantities to model these differences. Used judiciously, configurations remain reusable across environments while clearly showing which resources will be created. If expressions become overly complex, resource identities change unpredictably, or quantities depend on unknown values, change plans become difficult to read and control.

In the `DEVOPS_IAC_FUNDAMENTALS` module, the goal is to describe the desired infrastructure state in a consistent way that can be reviewed and safely applied through a CI/CD workflow. This article uses syntax close to Terraform/HCL for illustration; exact attribute names and support depend on the specific IaC tool and provider.

## 1. Two Questions to Answer When Describing Resources

Before writing expressions, determine:

1. **Does the resource need to exist at all?** For example, a development environment may not need a public load balancer, whereas a production environment does.
2. **How many instances are needed and what configuration does each instance have?** For example, each deployment zone has one subnet, or each service has its own set of rules.

These two questions correspond to two common control patterns:

- **Conditions:** choosing a value or enabling/disabling a configuration section based on a Boolean expression.
- **Quantities/collections:** creating multiple instances of a resource or configuration block from a count, list, set, or map of data.

Separate input data, decision rules, and resource definitions into easily identifiable sections. Readers should understand why a resource appears and how many instances exist before examining individual attribute details.

## 2. Conditional Expressions

A conditional expression selects one of two values based on a true or false condition. In HCL, the common form is:

```hcl
condition ? value_if_true : value_if_false
```

For example, choosing server size by environment:

```hcl
variable "environment" {
  type = string
}

locals {
  instance_size = var.environment == "production" ? "large" : "small"
}
```

When `environment` is `production`, `instance_size` evaluates to `large`; otherwise, the value is `small`. The rule is defined in one place and can be used across multiple resource attributes.

### Conditions Should Be Clear and Properly Typed

A condition should express a specific business or operational rule, such as `enable_public_endpoint`, rather than repeating a long expression in multiple locations. Both branches of a conditional expression must have compatible data types so the tool can determine the result type.

For example:

```hcl
variable "enable_public_endpoint" {
  type    = bool
  default = false
}

locals {
  public_cidr = var.enable_public_endpoint ? "0.0.0.0/0" : null
}
```

A `null` value can represent omitting an optional attribute, if the resource schema allows it. Not every attribute accepts `null`; check the tool and provider documentation. For required attributes, specify a valid value in both branches or conditionally manage the resource separately.

### Avoid Hard-to-Read Nested Conditionals

Nested expressions may be shorter but are harder to inspect:

```hcl
# Hard to read as the number of branches grows
locals {
  size = var.environment == "production" ? "large" : (
    var.environment == "staging" ? "medium" : "small"
  )
}
```

When there are multiple cases, consider using a lookup map or a `lookup` expression with a default value:

```hcl
locals {
  size_by_environment = {
    development = "small"
    staging     = "medium"
    production  = "large"
  }

  instance_size = lookup(
    local.size_by_environment,
    var.environment,
    "small"
  )
}
```

This makes the set of valid values explicit and lets reviewers see the per-environment policy at a glance. If an invalid environment should be rejected rather than falling back to a default, add validation to the input variable.

## 3. Creating or Skipping a Resource with `count`

In Terraform, the `count` meta-argument specifies the number of instances of a resource or module. It typically accepts a non-negative integer. Setting `count` to `0` creates no instances; setting it to `1` creates one instance.

Example of enabling or disabling a public IP address:

```hcl
variable "enable_public_ip" {
  type    = bool
  default = false
}

resource "example_public_ip" "app" {
  count = var.enable_public_ip ? 1 : 0

  name = "app-public-ip"
}

output "public_ip_id" {
  value = var.enable_public_ip ? example_public_ip.app[0].id : null
}
```

When `enable_public_ip` is `false`, the resource has zero instances. When `true`, the resource has one instance. Because the resource uses `count`, references to it take a list form and the single instance is accessed with index `[0]`.

The condition used for `count` must be known during the planning phase. In Terraform, the tool must know the instance count before performing remote create or update operations. Therefore, you cannot rely on an ID or attribute only available after apply to decide a resource's `count`.

### `count` with Multiple Instances

When creating a number of identical replicas, `count` can be used alongside `count.index`:

```hcl
variable "worker_count" {
  type    = number
  default = 2

  validation {
    condition     = var.worker_count >= 0 && floor(var.worker_count) == var.worker_count
    error_message = "worker_count must be a non-negative integer."
  }
}

resource "example_worker" "pool" {
  count = var.worker_count

  name = "worker-${count.index + 1}"
}
```

With `worker_count = 2`, the tool creates two instances with logical addresses `example_worker.pool[0]` and `example_worker.pool[1]`. `count.index` starts at `0`, so the example adds `1` so display names start at `worker-1`.

`count` fits well when instances share a similar structure and can be stably identified by position. If a list changes order or an element is removed from the middle, the indices of subsequent elements can shift. That can alter instance addresses and lead to unexpected resource replacement or modification plans.

## 4. Creating Resources by Key with `for_each`

When each instance has a distinct identity, `for_each` is usually easier to control than `count`. In Terraform, `for_each` can accept a map or a set of strings. Each element is identified by its key or string value.

Example of creating subnets by zone name:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
  }))

  default = {
    app_a = {
      cidr_block = "10.30.1.0/24"
      zone       = "zone-a"
    }
    app_b = {
      cidr_block = "10.30.2.0/24"
      zone       = "zone-b"
    }
  }
}

resource "example_subnet" "app" {
  for_each = var.subnets

  name       = each.key
  cidr_block = each.value.cidr_block
  zone       = each.value.zone
}
```

In this example:

- `each.key` is a key such as `app_a` or `app_b`;
- `each.value` is the object containing the corresponding CIDR and zone;
- instance addresses take the form `example_subnet.app["app_a"]`;
- adding or removing a key affects only the instance carrying that key, provided remaining keys stay intact.

With `for_each`, keys must be stable and known at plan time. Attribute values inside the map may contain data only known after apply if the keys are already determined and the structure remains valid. Do not use IDs allocated after resource creation as `for_each` keys for a group of resources being created in the same apply run.

### Choosing `count` or `for_each`?

| Criterion | `count` | `for_each` |
|---|---|---|
| Input | Non-negative integer | Map or set of strings |
| Instance identifier | Zero-based index | Map key or set element |
| Suitable cases | Toggle on/off or create N similar replicas | Create instances with distinct names or keys |
| Impact when list changes | Inserting/removing in the middle can shift indices | Changing one key usually affects only the instance with that key |
| Reference syntax | `resource.example[0]` | `resource.example["key"]` |

Practical selection rules:

- Use `count = condition ? 1 : 0` for a single optional resource.
- Use `count` when quantity is what matters and instances need no distinct identity beyond index.
- Use `for_each` when each resource has its own name, role, or configuration that must persist across changes.
- Do not arbitrarily switch existing resources from `count` to `for_each`; changing instance addresses must be planned and state-migrated according to the tool's guidance.

## 5. Generating Nested Blocks with `dynamic`

Some resources contain repeated nested configuration blocks, such as multiple ingress rules inside a security group or multiple disk configurations on a server. In Terraform, `dynamic` can generate nested blocks from a collection of data.

Example of generating ingress rules from an input variable:

```hcl
variable "ingress_rules" {
  type = map(object({
    port        = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  default = {
    https = {
      port        = 443
      protocol    = "tcp"
      cidr_blocks = ["10.30.0.0/16"]
    }
    health = {
      port        = 8080
      protocol    = "tcp"
      cidr_blocks = ["10.40.0.0/16"]
    }
  }
}

resource "example_security_group" "app" {
  name = "app-security-group"

  dynamic "ingress" {
    for_each = var.ingress_rules

    content {
      description = ingress.key
      from_port   = ingress.value.port
      to_port     = ingress.value.port
      protocol    = ingress.value.protocol
      cidr_blocks = ingress.value.cidr_blocks
    }
  }
}
```

The `dynamic` block creates `ingress` sub-blocks for each element in `ingress_rules`. It reduces code duplication when child blocks share the same structure and the data can be represented as a collection.

`dynamic` does not create standalone resources. It only generates nested blocks supported by the parent resource's schema. If each item needs an independent lifecycle, access controls, or dependencies, consider modeling them as separate resources if the provider offers an appropriate resource type.

Do not use `dynamic` just to shorten configuration when the number of blocks is small and fixed. Explicitly written blocks are sometimes easier to read and review.

## 6. Normalizing Data Before Iterating

Input variables are often supplied from multiple environments or systems. You can use `locals` to normalize data before passing it to `count`, `for_each`, or `dynamic`.

For example, converting a set of service names into a map with stable keys:

```hcl
variable "service_names" {
  type    = set(string)
  default = ["api", "worker"]
}

locals {
  services = {
    for name in var.service_names : name => {
      service_name = name
      port         = name == "api" ? 8080 : 9090
    }
  }
}

resource "example_service_config" "service" {
  for_each = local.services

  name = each.value.service_name
  port = each.value.port
}
```

In this example, `locals.services` creates a map keyed by service name. The resource uses this map so each service has a stable address. The port assignment rule is written once inside the data transformation expression.

When normalizing data, keep transformations simple, use meaningful names, and avoid creating multi-layered maps/lists that are hard to trace. If an expression requires extensive explanation, split it into clearly named locals.

## 7. Validating Conditions and Quantities

Syntactically valid expressions can still produce unintended infrastructure. Validate input data and operationally meaningful conditions.

Common checks include:

- quantities are non-negative integers within allowed limits;
- map keys are non-empty and follow naming conventions;
- environments accept only supported values;
- CIDRs do not unexpectedly overlap;
- lists of zones or subnets align with replica counts;
- enabling a public endpoint is accompanied by an approved list of allowed access sources.

With Terraform, variable `validation` blocks can validate inputs:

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
```

Conditions tied to resources can use preconditions or postconditions where supported by the version and object type. For example, before creating a network configuration, you can check CIDRs or attribute relationships. After creation, you can verify an attribute satisfies operational requirements.

For conditions affecting safety or cost, include pipeline checks and plan review steps. Do not rely solely on authors remembering to set variables correctly.

## 8. Keeping Change Plans Easy to Read

An IaC plan is the document operators rely on to understand what will change beforehand. When using conditions and iteration, reviewers need to quickly answer:

- How many instances will be created, updated, or deleted?
- Why is a resource being skipped or enabled?
- Which key or index identifies each instance?
- Will an input change alter resource identities?
- Are there values only known after apply that prevent the plan from showing full details?

Several principles keep plans readable:

1. **Use clearly named Boolean variables.** `enable_private_endpoint` is easier to understand than repeating a comparison expression across multiple resources.
2. **Centralize shared rules in locals.** Name normalized values and conditional expressions to avoid duplicated logic.
3. **Prefer stable keys.** Use `for_each` when instances have business identities such as `api`, `worker`, `zone-a`.
4. **Keep data structures simple.** A single map of structured objects is usually easier to verify than multiple parallel lists matched by index.
5. **Limit nesting.** Avoid multiple layers of conditionals, comprehensions, and `dynamic` blocks inside a single expression.
6. **Review plans before applying.** Check resource addresses, counts, changed attributes, and destroy/replace actions.
7. **Do not hide identity changes.** If changing how resources are addressed, plan state migration and assess impact before deploying.

If a plan shows many unexpected changes, stop to investigate the root cause. Check input data, list ordering, `for_each` keys, conditions, and state before approving application.

## 9. Important Limitation with Unknown Values at Runtime

Not every value can be used to determine resource quantities. The tool needs to know the set of managed instances upfront to build the plan and resource addresses.

In Terraform:

- `count` values must be known before performing remote operations;
- map keys or set elements used for `for_each` must be known at plan time;
- values inside a map may contain unknown attributes if keys are known and the tool can determine the set of instances;
- sensitive data should not be used as `for_each` keys, because keys appear in resource addresses and plans.

For example, if a network ID is allocated only after creation, do not use that ID as the `for_each` key for a group of subnets in the same apply run. Instead, use known logical keys such as subnet names, and reference the network ID inside the configuration values:

```hcl
resource "example_subnet" "app" {
  for_each = {
    app_a = "10.50.1.0/24"
    app_b = "10.50.2.0/24"
  }

  network_id = example_network.main.id
  name       = each.key
  cidr_block = each.value
}
```

Here, the keys `app_a` and `app_b` are already known at plan time. `network_id` may remain unknown until the network is created, without preventing determination of subnet count and identities.

If the tool reports that counts or keys cannot be determined at plan time, extract the data determining the resource set into known inputs upfront. Split deployment into multiple apply runs only when dependencies genuinely require it and proper state management and approval workflows are in place.

## 10. Common Mistakes

| Mistake | Why It Causes Problems | How to Improve |
|---|---|---|
| Using `count` for a list where items are frequently added/removed in the middle | Indices of trailing instances can shift, changing resource addresses | Use `for_each` with stable keys |
| Using runtime IDs as `for_each` keys | The tool does not know the key set at plan time | Use known logical keys upfront and place runtime IDs in attribute values |
| Repeating long conditional expressions across multiple resources | Rules can diverge when edited | Move the rule into a clearly named local or variable |
| Nesting too many conditional operators | Hard to determine which branch is selected | Use a lookup map, validation, or extract expressions into locals |
| Using `dynamic` for a few fixed blocks | Harder to read than direct declarations | Write blocks explicitly when block count is small and stable |
| Forgetting that `count` resources are referenced as lists | Missing index references may be invalid or fail to express the zero-instance case | Explicitly handle `0` or `1` instances when referencing |
| Approving plans without checking destroy/replace actions | Can delete or replace critical resources | Review addresses, counts, and impacts before applying |

## 11. Recommended Workflow

When adding conditions or quantities to an IaC configuration, follow this sequence:

1. Identify which resources are optional and which require multiple instances.
2. Choose input data types: Boolean for on/off, integer for counts, map/set for collections with distinct identities.
3. Name variables and keys by business meaning; clarify which values must be known before planning.
4. Normalize data with locals if needed; keep expressions short and independently readable.
5. Add validation for allowed ranges and key conditions.
6. Run formatting, validation, and plan generation with the IaC tool.
7. Review instance counts, instance addresses, attribute changes, and delete/replace operations.
8. Apply only through an approved workflow; afterward verify actual resources and state.

## 12. Self-Check

For a module deploying an application across development and production environments, answer:

- Which components need to be toggled per environment? Where is that condition named and validated?
- Which components differ only in quantity? Is `count` appropriate, or does each instance need its own key for `for_each`?
- If the input list changes order or removes an element, do resource addresses change?
- Are repeated configuration blocks nested blocks or independent resources? Should `dynamic` be used?
- Which keys and counts are already known at plan time? Are any runtime values mistakenly used to decide instance counts?
- Does the change plan clearly tell reviewers which resources are created, updated, deleted, or replaced?

Answering these questions helps you express resource conditions and quantities clearly, maintain stable identities across changes, and enable operators to evaluate IaC plans before applying them.
