# Using count, for_each, and depends_on When Calling Modules

A Terraform module can be called once or instantiated multiple times based on conditions and input data. `count` creates numbered instances; `for_each` creates instances keyed by stable identifiers from a `map` or `set(string)`. When modules have dependency relationships that Terraform cannot infer from input references, `depends_on` lets you declare an explicit execution order.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, advanced module design requires keeping each instance's identity stable and accurately expressing the dependency graph. This lesson covers using `count`, `for_each`, and `depends_on` in module blocks, accessing outputs, plan-time constraints, and migrating state addresses when changing instance creation strategies.

## Objectives

After this lesson, learners will be able to:

- Use `count` to create module instances conditionally or by input count.
- Use `for_each` to create module instances from a `map` or `set(string)` with stable keys.
- Distinguish addresses and output data types when modules use `count` vs. `for_each`.
- Identify conditions that must be known at plan time.
- Distinguish implicit dependencies via references from explicit dependencies via `depends_on`.
- Evaluate the impact of broad dependencies on data sources and plans.
- Transition a module from `count` to `for_each` using `moved` blocks when identity remains unchanged.

## 1. Module instances and state addresses

A `module` block without `count` or `for_each` creates a single module instance. Example:

```hcl
module "network" {
  source     = "./modules/network"
  name       = "orders-dev"
  cidr_block = "10.20.0.0/16"
}
```

The module address is `module.network`. Resources inside the module have full addresses, such as `module.network.aws_vpc.this`.

When `count` or `for_each` is added, Terraform creates multiple independent instances. The index or key is appended to the address:

```text
module.network[0]
module.network[1]
module.network["dev"]
module.network["prod"]
```

This address is stored in state and defines the module instance's identity. Changing the numbering or key scheme can cause Terraform to treat old and new instances as different addresses, resulting in planned creations and deletions unless state migration instructions are provided.

## 2. Using count when the number of module instances is numeric

`count` accepts a non-negative integer and creates one instance for each index from `0` to `count - 1`. Inside the `module` block, `count.index` can pass distinct data to each instance.

Example creating three sandbox environments:

```hcl
variable "sandbox_count" {
  type    = number
  default = 3
}

module "sandbox" {
  count  = var.sandbox_count
  source = "./modules/environment"

  environment_name = "sandbox-${count.index + 1}"
  cidr_block       = "10.${count.index + 20}.0.0/16"
}
```

With `sandbox_count = 3`, Terraform creates:

```text
module.sandbox[0]
module.sandbox[1]
module.sandbox[2]
```

`count.index` starts at `0`. `count` is suitable when instance quantity is the primary factor—such as creating identical workers or toggling a module via a boolean variable.

### count to toggle a module on or off

A common pattern uses a conditional expression to create zero or one instance:

```hcl
variable "enable_monitoring" {
  type    = bool
  default = true
}

module "monitoring" {
  count  = var.enable_monitoring ? 1 : 0
  source = "./modules/monitoring"

  service_name = "orders-api"
}
```

When `enable_monitoring = true`, the address is `module.monitoring[0]`. When `false`, the module has no instances. Because the module uses `count`, its outputs are accessed as a collection even when at most one instance exists.

### Limitations of count with changeable lists

`count` ties identity to an integer position. If the input list changes order or has a middle item removed, subsequent indices shift to represent different objects.

Initial example:

```hcl
variable "services" {
  type    = list(string)
  default = ["api", "worker", "scheduler"]
}

module "service" {
  count  = length(var.services)
  source = "./modules/service"

  name = var.services[count.index]
}
```

Corresponding addresses:

```text
module.service[0]  # api
module.service[1]  # worker
module.service[2]  # scheduler
```

If `worker` is removed from the list, `scheduler` shifts from index `2` to index `1`. Terraform may propose updating or replacing the instance at that address because the inputs tied to the address changed. For named objects with independent lifecycles, `for_each` generally expresses identity better.

## 3. Using for_each to create modules with stable keys

`for_each` accepts a `map` or `set(string)`. Terraform creates one instance per map key or string element in the set. The key is embedded in the state address, allowing instances to preserve identity when data ordering changes.

Example map configuring each environment:

```hcl
variable "environments" {
  type = map(object({
    cidr_block = string
    region     = string
  }))

  default = {
    dev = {
      cidr_block = "10.20.0.0/16"
      region     = "ap-southeast-1"
    }
    prod = {
      cidr_block = "10.40.0.0/16"
      region     = "ap-southeast-1"
    }
  }
}

module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
  region     = each.value.region
}
```

Terraform creates:

```text
module.network["dev"]
module.network["prod"]
```

Inside the `module` block:

- `each.key` is the map key, such as `dev` or `prod`.
- `each.value` is the configuration object associated with that key.
- The key becomes the instance's identity; changing CIDR or region does not change the key.

With `set(string)`, both `each.key` and `each.value` hold the element string. A set works well when the string itself is the identifier, while a map works well when each instance carries multiple configuration attributes.

## 4. Choosing between count and for_each

| Criterion | `count` | `for_each` |
| --- | --- | --- |
| Input | Non-negative integer | Map or `set(string)` |
| Identity | Integer index | Map key or string element |
| Values inside block | `count.index` | `each.key`, `each.value` |
| Accessing module instance | `module.example[0]` | `module.example["key"]` |
| Output collection | List/tuple by index | Map by key |
| Best suited for | Simple instance counts or 0/1 toggle | Named objects with distinct configurations requiring stable identity |
| Common risk | List reordering shifts indices | Renaming keys changes instance addresses |

Choose `count` when quantity is what matters and instances are interchangeable by position without identity confusion. Choose `for_each` when each module instance represents a named object, environment, or stable identifier.

Never declare both `count` and `for_each` in the same `module` block. Pick one identity strategy per block.

## 5. Conditions that must be known at plan time

Terraform must determine the count and addresses of module instances before performing resource creation operations.

With `count`, the count expression must be known at plan time. For example, `length(var.environments)` is known if the input variable already has a value; a count derived from an ID only generated during apply cannot be used to determine instances ahead of time.

With `for_each`, the set of keys must be known at plan time. For maps, some attribute values inside `each.value` can be unknown as long as the keys are known and Terraform can identify the instances. For `set(string)`, each string is itself a key, so all values must be known upfront.

Well-designed example:

```hcl
locals {
  services = {
    api = {
      name = "orders-api"
      # Another attribute could reference an unknown output from another resource.
    }
  }
}

module "service" {
  for_each = local.services
  source   = "./modules/service"

  name = each.value.name
}
```

The key `api` is known, so Terraform identifies the address `module.service["api"]`. If another attribute in the object references a resource being created, that value can be resolved once the dependency is ready.

Never use secrets, sensitive values, or impure functions like `uuid()` or `timestamp()` to construct `for_each` keys. Instance addresses can appear in plans, state, and logs, and must remain stable across runs.

## 6. Reading outputs from modules using count

When a module uses `count`, Terraform represents the module's result as an indexed collection. You can access a single instance by index or use a splat expression to collect outputs across all instances.

Example:

```hcl
module "service" {
  count  = 2
  source = "./modules/service"

  name = "service-${count.index}"
}

output "service_endpoints" {
  value = module.service[*].endpoint
}
```

`module.service[*].endpoint` returns a list of endpoints in index order. You can access `module.service[0].endpoint` when needing a specific instance that is guaranteed to exist.

For modules toggled with `count` 0/1, use `one()` to retrieve the output or return `null` when zero instances exist:

```hcl
output "monitoring_endpoint" {
  value = one(module.monitoring[*].endpoint)
}
```

`one()` works when the collection has at most one element. If more than one element exists, the function raises an error instead of silently picking one value.

## 7. Reading outputs from modules using for_each

Modules using `for_each` are accessed as a map keyed by instance key. You can retrieve a single instance's output by key or use a `for` expression to build an output map.

```hcl
module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}

output "network_ids" {
  value = {
    for name, network in module.network : name => network.network_id
  }
}
```

The output returns a map:

```hcl
{
  dev  = "vpc-..."
  prod = "vpc-..."
}
```

Access `module.network["prod"].network_id` directly when you need a specific environment. Do not use splat expressions as with `count` expecting an indexed list; `for_each` preserves keys so callers can look up by identity.

## 8. Implicit dependencies via module inputs

Terraform infers dependencies automatically when one resource or module uses a value referencing another resource/module. This is an implicit dependency and is usually the best way to express relationships because the dependency ties directly to the data actually consumed.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

module "application" {
  source = "./modules/application"

  vpc_id = aws_vpc.main.id
}
```

The `application` module receives `vpc_id` from `aws_vpc.main.id`. Terraform knows the module needs this value, so it creates a dependency and ensures the VPC is processed before the module needing its ID.

Another example is a child module receiving a subnet ID from a network module:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_id
}
```

The output reference creates a dependency from the `application` module to the `network` module. In this case, there is no need to add `depends_on = [module.network]` because the dependency is already expressed via the input.

## 9. When is depends_on needed?

`depends_on` declares an explicit dependency when an ordering requirement exists that cannot be expressed through a direct data reference. It is typically necessary when a module depends on an external operation or configuration that input variables cannot capture.

For example, the `application` module takes a role ARN, yet also requires the policy attachment to finish before initializing internal resources:

Assume the data source creating the assume-role policy and the `aws_iam_policy.application` resource are declared elsewhere in the configuration.

```hcl
resource "aws_iam_role" "application" {
  name               = "orders-api-role"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application.arn
}

module "application" {
  source = "./modules/application"

  role_arn = aws_iam_role.application.arn

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
```

Referencing `role_arn` creates an implicit dependency on the role. `depends_on` adds a dependency on the policy attachment because the module needs permissions attached before internal operations begin.

Note: `depends_on` only coordinates order within Terraform's dependency graph. It does not guarantee that the IAM service has immediately propagated permissions across all APIs or regions. If the platform has eventual consistency delays, modules/providers still need retries or appropriate readiness checks.

## 10. depends_on syntax in module blocks

`depends_on` accepts a static list of references to resources or modules that must complete before the current module is processed.

Example depending on another module:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  depends_on = [
    module.network
  ]
}
```

Example depending on multiple resources:

```hcl
module "application" {
  source = "./modules/application"

  depends_on = [
    aws_iam_role_policy_attachment.application,
    aws_security_group_rule.application_ingress
  ]
}
```

References in `depends_on` must be statically identifiable in the configuration. Do not pass resource names as strings or construct dependency lists with arbitrary runtime expressions. Declare concrete addresses so Terraform can build the dependency graph before plan/apply.

## 11. Why should you avoid overusing depends_on?

Explicit module-level dependencies have a broad scope. When a `module` block depends on another resource or module, Terraform treats the objects inside that module as dependent on the declared dependency. This can make the graph overly conservative.

Consequences can include:

- Many resources inside the module must wait even if only a small subset truly needs the dependency.
- Data sources inside the module may have their reads deferred until apply.
- Values in the plan may become `known after apply` because Terraform cannot read them early.
- Fewer operations can run in parallel, increasing deployment duration.
- The dependency graph becomes harder to understand and diagnose when multiple modules have tangled dependencies.

Prefer passing needed outputs through input variables so Terraform infers dependencies naturally. Only use `depends_on` for hidden relationships that cannot be expressed via data references.

Example preferring input references:

```hcl
module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_id
}
```

Instead of adding a broad `depends_on` when an input already establishes the dependency, let the reference indicate exactly which value the module needs from the other module.

## 12. Dependency graph and execution order

Terraform builds a graph from references between resources, modules, data sources, and explicit dependencies. The graph describes before/after relationships rather than a single fixed execution list. Independent nodes can be processed concurrently within the `-parallelism` limit.

Example relationship:

```mermaid
flowchart TD
    A[aws_vpc.main] --> B[module.network]
    B --> C[module.application]
    D[aws_iam_policy_attachment.application] --> C
    C --> E[module.monitoring]
```

In this graph:

- The `network` module requires the VPC.
- The `application` module requires outputs from `network` and the policy attachment.
- The `monitoring` module requires outputs from `application`.
- Terraform can execute independent nodes concurrently when no dependency path connects them.

When a dependency cycle exists, Terraform cannot determine a valid execution order and reports a cycle error. Revisit interface design and module boundaries instead of adding `depends_on` arbitrarily.

## 13. Combining count and for_each with depends_on

A `module` block can use `count` or `for_each` alongside `depends_on`. `count` or `for_each` determines instance count and identity; `depends_on` specifies dependencies that must finish before the module.

Example:

```hcl
module "environment" {
  for_each = var.environments
  source   = "./modules/environment"

  name       = each.key
  cidr_block = each.value.cidr_block

  depends_on = [
    aws_iam_role_policy_attachment.environment
  ]
}
```

Each environment has one module instance per key. All instances of the `module` block share the declared dependency on the policy attachment. If each instance needs a different dependency, revisit data modeling and module boundaries; block-level `depends_on` cannot be dynamically computed per element.

You cannot place both `count` and `for_each` in the same `module` block. If you need to create distinct groups of modules, split them into separate `module` blocks with static sources and appropriate instance strategies.

## 14. Transitioning from count to for_each and moving state

Suppose a module previously used `count`:

```hcl
module "service" {
  count  = length(var.service_names)
  source = "./modules/service"

  name = var.service_names[count.index]
}
```

State contains addresses:

```text
module.service[0]
module.service[1]
```

Later, the team switches to a map and `for_each`:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"

  name = each.key
}
```

If instance index `0` previously corresponded to service `api`, you can declare a `moved` block on supported Terraform versions:

```hcl
moved {
  from = module.service[0]
  to   = module.service["api"]
}
```

Create a matching `moved` block for each old instance. Terraform moves the module instance address and the resources inside it to the new address if the mapping is valid.

Before moving:

1. Identify the exact old instances and their corresponding new identities.
2. Inspect current state and back it up per procedure.
3. Write the new map so keys reflect stable identities.
4. Add `moved` blocks for each old address.
5. Run `plan` and confirm Terraform reports state moves rather than unintended destroy/create actions.
6. Check outputs because the data type changed from list to map.

Do not use `moved` blocks if the actual object changed identity or needs replacement. State moves only fit when old and new addresses refer to the same managed object under a new address.

## 15. Avoiding dependency cycles in module design

A dependency cycle occurs when a module or resource needs a value from another object while that object also depends back on a value from the first.

Problematic design example:

- The `network` module needs an output from the `application` module to create a rule.
- The `application` module also needs a subnet output from the `network` module.

When two modules reference each other circularly, Terraform cannot build an ordered graph. Remediation options:

- Extract shared configuration into a separate foundational resource or module.
- Move required input/output coordination up into a parent module.
- Split resources with independent lifecycles out of the module causing the cycle.
- Design interfaces unidirectionally: foundational modules publish outputs, application modules consume them.
- Avoid using `depends_on` to mask genuine dependency cycles.

A well-designed module has clear dependency direction. Foundational infrastructure such as networking, identity, and key management is typically created first; workloads and monitoring consume their outputs.

## 16. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Module output reports index required | Module uses `count` or `for_each`, making output a collection | Use an index for `count` or a key for `for_each`; consider splat/`for` expressions. |
| No module instance when referencing `[0]` | `count` is currently `0` | Use appropriate conditionals or `one(module.example[*].output)`. |
| Resources change after removing list element | `count.index` binds identity to position | Use a map/set and `for_each` with stable keys. |
| Terraform cannot determine instance count | `count` depends on a value only known at apply | Move counts into inputs known at plan time. |
| `for_each` reports unknown keys | Map/set keys depend on computed values | Use stable keys from inputs; keep computed values inside `each.value`. |
| Plan shows many unknown values after adding `depends_on` | Module-level dependency is too broad or defers data sources | Prefer implicit dependencies via inputs/outputs. |
| Dependency cycle | Modules/resources reference each other circularly | Split modules, adjust interfaces, and fix dependency direction. |
| Module runs before policy attachment finishes | Hidden dependency was not declared | Add precise `depends_on` when data inputs cannot express it. |
| Switching `count` to `for_each` causes replacement | Index and key addresses differ | Map identities and use `moved` blocks when identity is unchanged. |
| Using `count` and `for_each` in the same block | Both meta-arguments are mutually exclusive | Choose one instance strategy per `module` block. |

## 17. Review process for modules using count, for_each, and depends_on

When reviewing a `module` block, follow these steps:

1. Identify what object each module instance represents.
2. Choose `count` if numeric/index identity fits; choose `for_each` if stable keys are required.
3. Verify `count` values and `for_each` key sets are known at plan time.
4. Confirm keys are non-sensitive, non-random, and independent of data order.
5. Check that outputs are accessed with the proper list or map type.
6. Inspect input/output references to identify implicit dependencies.
7. Only add `depends_on` for hidden relationships using the narrowest reference list possible.
8. Check whether data sources are deferred to apply and making the plan less deterministic.
9. Check the dependency graph for cycles or unnecessary ordering.
10. When switching between `count` and `for_each`, review state addresses and `moved` blocks.
11. Run `plan` in an appropriate environment and verify create/update/destroy/replacement actions.

Key review questions:

- If an item is inserted in the middle of a list, do addresses of existing instances change?
- When a key is deleted, will Terraform destroy the exact intended instance?
- Is the module output a list or a map, and do callers handle it properly?
- Can a dependency be expressed through an input reference instead?
- Is `depends_on` forcing the entire module to wait on an unrelated resource?
- Does address migration preserve the existing resource identity in state?

## 18. Hands-on lab

Create two lab modules using `terraform_data` to compare `count`, `for_each`, and dependencies. No cloud account is required.

### Child module

In `modules/service/main.tf`:

```hcl
variable "name" {
  type = string
}

resource "terraform_data" "service" {
  input = {
    name = var.name
  }
}

output "service_id" {
  value = terraform_data.service.id
}
```

### Root module using count

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker", "scheduler"]
}

module "service_count" {
  count  = length(var.service_names)
  source = "./modules/service"

  name = var.service_names[count.index]
}

output "count_service_ids" {
  value = module.service_count[*].service_id
}
```

### Root module using for_each

```hcl
variable "services" {
  type = map(string)
  default = {
    api       = "orders-api"
    worker    = "orders-worker"
    scheduler = "orders-scheduler"
  }
}

module "service_each" {
  for_each = var.services
  source   = "./modules/service"

  name = each.value
}

output "each_service_ids" {
  value = {
    for name, service in module.service_each : name => service.service_id
  }
}
```

Steps:

1. Run `terraform init`, `terraform validate`, and `terraform plan`.
2. Apply inside the lab directory, then run `terraform state list` to observe module instance addresses.
3. Remove `worker` from the `count` list and observe index shifts.
4. Remove the `worker` key from the `for_each` map and compare addresses of remaining instances.
5. Change list order while keeping map keys unchanged; record how identity is determined.
6. Try a 0/1 `count` module and use `one(module.example[*].output)` to retrieve the output safely.
7. Add a prerequisite resource and declare `depends_on` in the `module` block; inspect graph order and plan.
8. Compare explicit dependency with passing the resource output into a module input.
9. Document how to use `moved` blocks when transitioning a module from `count` to `for_each`.
10. Run `terraform destroy` inside the lab directory to clean up test resources.

In your report, build a table of module instance addresses before and after input changes, explain output collection types, and identify which dependencies are implicit versus requiring explicit declaration.

## Self-check

- How do `count` and `for_each` differ when calling modules?
- Why does `count` suit quantities yet often fall short for list identities?
- How do `for_each` keys affect state addresses?
- Which collection types do outputs return for `count` vs. `for_each` modules?
- Why is `one(module.example[*].output)` useful for 0/1 `count` modules?
- When does Terraform automatically infer dependencies through module inputs?
- What is the scope of impact for module-level `depends_on`?
- Why can broad dependencies delay data source reads and increase unknown values?
- How do you migrate a module from `count` to `for_each` while preserving identity?
- What should you do when a dependency graph has a cycle?
