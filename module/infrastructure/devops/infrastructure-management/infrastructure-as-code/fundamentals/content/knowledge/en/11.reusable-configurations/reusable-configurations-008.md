# Avoiding Generic Modules with Excessive Conditional Flags

IaC modules help package resources and configuration rules so multiple environments or applications can reuse them. However, a generic module with too many conditional flags easily turns into a confusing web of configuration branches. Callers must figure out which flag combinations are valid, maintainers must test numerous variants, and a change for one case can break another.

In Infrastructure as Code (IaC), the goal of reuse is to reduce code duplication and clarify responsibilities. A good module exposes a small interface, represents one meaningful capability, and exhibits predictable behavior. A module should not try to satisfy every architecture by continually adding boolean variables.

## 1. What Is a Generic Module with Many Conditional Flags?

A *conditional flag* is typically a boolean variable such as `enable_database`, `use_spot_instances`, `create_public_endpoint`, or `enable_backup`. The module uses these variables to decide which resources to create, which settings to pick, or which behaviors to toggle on or off.

A few flags can be helpful. For instance, `enable_deletion_protection` has a clear meaning if the module always creates the same type of database and the flag solely controls a protection attribute. Problems arise when multiple independent flags jointly dictate the module's structure and responsibilities.

Example of a bloated interface:

```hcl
module "application" {
  source = "../../modules/application"

  name                   = "orders"
  enable_database        = true
  enable_cache           = false
  enable_queue           = true
  create_public_endpoint = true
  use_private_subnets    = true
  enable_backup          = true
  enable_replication     = false
  use_spot_instances     = false
  enable_autoscaling     = true
  enable_monitoring      = true
}
```

This module may be trying to manage the application, database, cache, queue, networking, backups, replication, compute, and monitoring all at once. Callers must understand extensive internal details to use it safely.

## 2. Why Too Many Flags Make a Module Hard to Maintain

### Rapid Growth in Configuration Combinations

With `n` independent boolean flags, the theoretical number of combinations is:

\[
2^n
\]

| Boolean flags | Theoretical combinations |
|---:|---:|
| 2 | 4 |
| 4 | 16 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1,024 |

Not every combination is valid or meant to be supported, yet the module must explicitly handle disallowed combinations. For example, `enable_replication = true` may require `enable_database = true`; `create_public_endpoint = true` may be incompatible with `use_private_subnets = true` in a given design. If such rules exist only in the module author's head, errors surface at plan or deployment time.

### The Interface No Longer Reflects a Clear Responsibility

A module named `application` might create networking, IAM, databases, caches, queues, and servers. When a team only wants to adjust database backup settings, they must read and understand unrelated sections as well. Apply permissions may also have to span more resource groups than necessary.

### Defaults Hide Architectural Decisions

A flag with `default = false` can silently omit a component the application requires. A flag with `default = true` can provision public, costly, or overly permissive resources unintentionally. When a module has many flags, callers struggle to tell which values must be declared explicitly and which can safely remain at defaults.

### Outputs and State Become Unpredictable

If a database is only created when `enable_database = true`, the `database_endpoint` output may be `null` in some cases. Calling modules must add conditional checks before using it. When many outputs depend on many flags, the module interface fills with optional values and numerous possible states.

### Testing and Review Become Heavyweight

Maintainers must test resource creation/deletion branches, replacement attributes, outputs, and dependencies across many configurations. A change in the cache branch might accidentally affect the database branch because they share locals, dynamic blocks, or nested conditionals. Reviewers also struggle to determine which combination a module is using in each environment.

## 3. Recognizing an Over-Generalized Module

Common warning signs include:

- Generic module names like `application`, `platform`, or `service`, while creating multiple resource types with different lifecycles.
- Many boolean variables prefixed with `enable_`, `use_`, `create_`, or `manage_`.
- Invalid flag combinations requiring extensive validation to block.
- Numerous `count` and `for_each` blocks driven by nested boolean expressions.
- Outputs frequently returning `null`, empty lists, or objects whose fields exist only in certain variants.
- Calling modules must pass many flags just to create a simple component.
- A minor change requires running a wide test matrix due to interacting branches.
- Documentation has to list many combinations like “if A is enabled, B must be enabled, unless C”.
- Different teams want to fork the module or copy the code because they cannot use the current interface safely.

There is no fixed threshold for the number of flags across all modules. Two or three flags may already be too many if they control unrelated responsibilities; a module with many configuration attributes can still be reasonable if they all describe one resource or unified capability.

## 4. Example of a Hard-to-Use Design

Suppose an `application_stack` module is responsible for creating compute, database, and cache. The internal code might look like this:

```hcl
variable "enable_database" {
  type    = bool
  default = false
}

variable "enable_cache" {
  type    = bool
  default = false
}

variable "enable_replication" {
  type    = bool
  default = false
}

variable "use_spot_instances" {
  type    = bool
  default = false
}

resource "aws_db_instance" "main" {
  count = var.enable_database ? 1 : 0

  # Database configuration
  identifier = "${var.name}-db"
  # ...
}

resource "aws_db_instance" "replica" {
  count = var.enable_database && var.enable_replication ? 1 : 0

  # Replica configuration
  # ...
}
```

The expression `enable_database && enable_replication` encodes a constraint, yet it leaves several issues unresolved:

- If replication is enabled while database is disabled, the module silently skips creating the replica. Callers would likely expect a clear error.
- Compute and cache remain in the same interface despite having no relation to the database lifecycle.
- Database outputs must handle the case where no instance exists.
- When changing database structure, the team must check whether compute/cache branches share variables or conditionals.

Validation can be added to block invalid combinations:

```hcl
variable "enable_database" {
  type    = bool
  default = false
}

variable "enable_replication" {
  type    = bool
  default = false

  validation {
    condition     = !var.enable_replication || var.enable_database
    error_message = "Replication can only be enabled when database is enabled."
  }
}
```

Validation surfaces errors earlier, yet having many similar constraints inside a module is often a sign that responsibilities should be separated.

The validation example above references `enable_database` from another variable's declaration block, which requires Terraform 1.9 or newer. For older versions, check validation expression compatibility or enforce cross-variable constraints at the calling configuration level using mechanisms supported by your version.

## 5. Splitting Modules by Capability and Lifecycle

A usually clearer design is to build dedicated modules for each meaningful capability, then compose them in the root module or a thin composition module.

```text
modules/
  application-compute/
  database/
  cache/
  queue/
  network/
  workload-identity/
live/
  production/
    orders/
      main.tf
```

The `production/orders` root module decides which components must exist and wires data between modules:

```hcl
module "network" {
  source = "../../../modules/network"

  name       = "orders-production"
  cidr_block = var.vpc_cidr
}

module "compute" {
  source = "../../../modules/application-compute"

  name       = "orders-production"
  subnet_ids = module.network.private_subnet_ids
  min_size   = 2
  max_size   = 6
}

module "database" {
  source = "../../../modules/database"

  name      = "orders-production"
  subnet_ids = module.network.database_subnet_ids
  backup_retention_days = 14
}

module "cache" {
  source = "../../../modules/cache"

  name       = "orders-production"
  subnet_ids = module.network.private_subnet_ids
}
```

The root module makes it explicit that the production system requires compute, database, and cache. The `database` module does not need to know whether the application uses a cache or queue; the `cache` module does not need to know whether the database enables replication. Changes to one capability can be reviewed and tested with sharper focus.

If a component is genuinely optional, module invocation can be controlled in the root module with `count` or `for_each`. That places architectural decisions in the composition layer, where full environment context is available:

```hcl
variable "enable_cache" {
  description = "Whether to deploy cache for this environment"
  type        = bool
  default     = false
}

module "cache" {
  source = "../../../modules/cache"
  count  = var.enable_cache ? 1 : 0

  name       = "orders-production"
  subnet_ids = module.network.private_subnet_ids
}
```

Here the flag has a clear meaning: it decides whether to use the cache capability in this environment. The `cache` module stays focused on cache responsibilities instead of carrying branches to morph into a database or queue module.

## 6. Using Structured Configuration Instead of a Bag of Flags

Not every variation requires splitting into a separate module. If attributes jointly describe a single resource, they can be grouped into a structured object with clear validation.

For example, database backup settings can be grouped together:

```hcl
variable "backup" {
  description = "Backup configuration for the database"
  type = object({
    enabled         = bool
    retention_days  = number
    preferred_window = string
  })

  default = {
    enabled          = true
    retention_days   = 7
    preferred_window = "03:00-04:00"
  }

  validation {
    condition = (
      var.backup.retention_days >= 1 &&
      var.backup.retention_days <= 35
    )
    error_message = "retention_days must be between 1 and 35."
  }
}
```

This object is semantically cohesive: its fields describe the backup policy together. Callers can understand and review it as one unit. However, stuffing unrelated flags into one giant object merely moves complexity from many variables into one variable; structured data helps only when fields are genuinely related.

For multiple components of the same kind, `map(object(...))` or `list(object(...))` is often better than creating a boolean variable for each replica. For example, a list of node groups can specify the name, instance type, count, and subnets for each group. Do not use dynamic objects to hide completely different architectural modes.

## 7. When Should Conditional Flags Be Kept?

Booleans are not always a bad design signal. A flag can be kept when all of the following hold:

- The flag controls a small, well-scoped behavior within the module's responsibility.
- Toggling it on or off does not alter the fundamental nature or main interface of the module.
- Both states are meaningful and officially supported.
- The default value is safe, intuitive, and clearly documented.
- Outputs and dependencies do not become ambiguous when the flag changes.
- Supported states can be tested without creating an oversized combination matrix.

For example, a database module may have `deletion_protection_enabled` because that is a protection attribute of the database. A compute module may have `enable_detailed_monitoring` if it merely toggles one monitoring capability of the compute group. But if the compute module adds `enable_database`, `enable_cache`, `enable_dns`, `enable_vpn`, and `enable_backup`, the interface has gone beyond compute responsibility.

When a flag controls whether an entire major capability exists, consider letting the root module decide whether to invoke that dedicated module.

## 8. Choosing Between Dedicated Modules, Wrappers, and Composition

There are several ways to organize configurations when multiple environments or applications share similar setups:

| Approach | Appropriate when | Things to watch |
|---|---|---|
| Dedicated modules | Components have distinct responsibilities and lifecycles | Keep interfaces small with clear inputs/outputs |
| Composition in the root module | Systems combine multiple capabilities per environment | Root module shows architecture; avoid excessive repetitive wiring |
| Variant wrapper modules | A few standardized deployment patterns exist, e.g., `web-service` and `worker-service` | Keep wrappers thin; do not duplicate all resource logic |
| Structured configuration objects | Attributes jointly describe one resource or policy | Do not turn objects into bags of unrelated options |
| Generic module | Variants truly share the same lifecycle and core behavior | Limit branches and explicitly test every supported variant |

For example, `web-service` and `worker-service` can both use an `application-compute` module, while each wrapper selects appropriate networking, load balancing, or autoscaling settings. If two variants differ deeply in lifecycle and permissions, separate modules are usually easier to understand than a single module full of flags.

## 9. Refactoring a Module That Already Has Too Many Flags

Do not delete flags all at once, because multiple root modules may depend on the module. Transition step by step:

1. **Inventory current usage:** locate root modules calling the module, actual flag values, and resources created in each case.
2. **Group flags by responsibility:** identify which flags describe compute, database, networking, backup, or monitoring.
3. **Identify active combinations:** distinguish combinations actually used in practice from purely theoretical ones.
4. **Define new boundaries:** split modules by distinct capabilities, ownership, or lifecycles; keep shared parts in smaller modules.
5. **Create new interfaces:** define clear inputs/outputs, safe defaults, and validations for genuinely needed constraints.
6. **Migrate one consumer at a time:** update one root module or environment, generate a plan, and review resources slated for replacement or recreation.
7. **Compare behavior:** verify the new configuration reaches the same desired state without accidentally deleting data or altering access permissions.
8. **Retire the old interface:** remove old flags and legacy modules only after all consumers have migrated and compatibility versions are handled.

If the module is distributed via a registry, use a new version for interface changes that may break compatibility. Do not alter the interface of a module used in production without a migration plan and plan reviews for each consumer.

## 10. Testing Modules with Simple Interfaces

A small interface reduces the number of test cases needed, while still requiring coverage of key behaviors:

- Test required inputs, data types, validations, and boundary values.
- Verify the module creates the expected resources and dependencies for valid configurations.
- Test optional flags if present: both enabled and disabled states must behave as expected.
- Verify outputs have stable types and semantics.
- Inspect plans during module upgrades, especially resource replacements or deletions.
- Check security, encryption, backup, and access-control policies.
- Test composition at the root module level to verify modules interoperate properly.

Pipelines can run formatting, validation, linting, policy checks, module tests, and plans for affected root modules. For shared modules, identify relevant consumers for compatibility testing. You do not need to test every unsupported boolean combination; clearly define valid combinations and block invalid ones using validation.

## 11. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| One module creating network, compute, database, and cache via many flags | Responsibilities and lifecycles are tangled | Split modules by capability and compose in the root module |
| Nested booleans across many `count`/`for_each` blocks | Hard to read and hard to predict which resources exist | Move composition decisions to the caller; reduce internal branches |
| Flags with defaults creating sensitive resources | Callers overlook default behavior | Use safe defaults or require explicit inputs |
| Many outputs populated only in specific modes | Calling modules must handle many `null` cases | Split interfaces by capability or return clearly typed objects |
| Using one object containing dozens of unrelated attributes | Interface remains complex, just harder to notice | Split objects by related resources or policies |
| Copying a module into nearly identical clones | Bug fixes fall out of sync | Extract meaningful shared parts and use thin wrappers |
| Adding a new flag for every individual request | Module keeps bloating | Evaluate responsibility and lifecycle before expanding the interface |

## 12. Checklist Before Adding a New Flag

- [ ] Does this flag control a behavior within the module's primary responsibility?
- [ ] Are both on and off states meaningful and supported?
- [ ] Is the default value safe and predictable?
- [ ] Does the flag depend on other flags or create invalid combinations?
- [ ] Could the choice be modeled in the root module through composition instead?
- [ ] Would a dedicated module or thin wrapper make the interface clearer?
- [ ] Do outputs and state remain stable across states?
- [ ] Can supported variants be tested without creating an oversized matrix?
- [ ] Does the interface change impact existing consumers or require migration?

Effective configuration reuse comes from identifying what is truly shared and encapsulating it with a clear responsibility. When modules focus on a single capability, root modules handle composing capabilities per environment, and conditional flags are reserved for meaningful choices, IaC code becomes easier to read, test, and modify without increasing the risk of overwrites or unintended deployments.
