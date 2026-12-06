# Avoiding Over-Flagged Modules and Confusing Interfaces

A well-designed Terraform module helps callers clearly express the infrastructure components to deploy and the attributes to configure. When a module accumulates too many boolean flags, operating modes, and mutually dependent conditions, its interface becomes confusing. Users must figure out which combinations are valid, which resources a flag change might create or destroy, and which outputs still exist in each scenario.

This problem often arises when a module initially built for a simple use case keeps taking on new responsibilities: creating databases, caches, load balancers, monitoring, backups, public endpoints, and multiple environment variants. Instead of expanding a module indefinitely, you should re-examine component boundaries, configuration representation, and the contract between calling and called modules.

This lesson belongs to the advanced Terraform module design topic within the Terraform and HCL infrastructure management module. It focuses on identifying over-flagged interfaces, splitting components with separate lifecycles, grouping related configurations into typed objects, keeping outputs stable, and refactoring without causing unintended infrastructure changes.

## 1. Signs a module has too many conditional flags

A module with many input variables is not necessarily poorly designed. The issue lies in whether the inputs form a coherent interface. A module typically becomes hard to use when:

- Multiple booleans exist solely to toggle different resource groups on or off.
- One flag is only meaningful when one or more other flags are also enabled.
- Several flags produce invalid or conflicting combinations.
- Variable names do not indicate which resources will be created, modified, or destroyed.
- Callers must understand the module's internal structure to pass valid values.
- Outputs can be `null`, an empty list, or objects with different shapes depending on flag combinations.
- Every new feature forces adding conditions across multiple resources, locals, and outputs.
- Writing examples, documentation, and tests becomes difficult due to too many behavioral branches.

Example of a hard-to-scale interface:

```hcl
module "application_platform" {
  source = "./modules/application-platform"

  name                    = "catalog"
  enable_database         = true
  enable_cache            = false
  enable_load_balancer    = true
  enable_public_endpoint  = false
  enable_private_endpoint = true
  enable_backup           = true
  enable_multi_az         = true
  enable_read_replica     = false
  enable_monitoring       = true
  enable_alerts           = false
  enable_encryption       = true
  enable_audit_logs       = true
}
```

Just by looking at the module call, users can hardly tell whether `enable_backup` is valid when `enable_database` is false, whether `enable_public_endpoint` conflicts with `enable_private_endpoint`, or whether `enable_read_replica` requires a specific database engine. As more features are added, users must memorize more implicit rules.

A useful evaluation question is: if a user needs a database but not a cache, must they read the documentation for the entire platform module to find the right boolean combination? If yes, the interface is likely bundling multiple independent components into a single module.

## 2. Distinguishing a component option from enabling an entire component

Not every boolean is bad. A boolean is appropriate when it expresses a simple choice inside a single component sharing the same lifecycle and responsibility.

For example, `multi_az` can be a valid attribute of a database configuration. It controls how the database is deployed without introducing an entirely separate group of components.

Conversely, `enable_database` in a large application module might toggle a database, subnet group, parameter group, secret, and related outputs. If cache, monitoring, and load balancer also have their own flags, the module is controlling multiple independent components.

Distinguish between them:

| Choice type | Example | Appropriate representation |
| --- | --- | --- |
| Attribute of a single component | Whether a database uses Multi-AZ | Boolean or enum inside database configuration |
| Detailed component configuration | Engine, instance class, backup retention | Clearly typed object |
| Presence of an independent component | Whether to deploy a cache | Separate module, called when configured |
| Architectural variant | Web service vs. batch worker | Specialized module or explicit composition |
| Deployment environment | Development, staging, production | Environment inputs, tfvars, or separate root modules |

When a feature has its own resources, access permissions, costs, and lifecycle, consider splitting it into a separate module rather than adding a flag to a composite module.

## 3. Splitting modules by responsibility and lifecycle

Module boundaries should reflect an infrastructure component with a relatively clear responsibility that can be configured, reviewed, and changed without needing to understand all other components.

For example, an application can be assembled from modules:

```text
modules/
  network/
  application-service/
  database/
  cache/
  load-balancer/
  monitoring/
  backup/
environments/
  staging/
  production/
```

The environment's root module takes responsibility for combining the components:

```hcl
module "network" {
  source = "../../modules/network"

  name        = var.name
  environment = var.environment
  cidr_block  = var.network_cidr
}

module "application" {
  source = "../../modules/application-service"

  name               = var.name
  environment        = var.environment
  subnet_ids         = module.network.application_subnet_ids
  security_group_ids = [module.network.application_security_group_id]
}

module "database" {
  source = "../../modules/database"

  name       = var.name
  subnet_ids = module.network.database_subnet_ids
  vpc_id     = module.network.vpc_id
}
```

In this organization, the root module makes the architecture and relationships between components visible. The database module does not need to know whether a cache is deployed; the application module does not need a boolean to control database backups.

Splitting modules does not mean every resource belongs in its own module. A module containing a single simple resource often increases directory, input, and output count without creating a useful boundary. Group resources that serve a shared responsibility and typically change together.

## 4. Using optional configuration to express component presence

Instead of an on/off boolean plus multiple separate configuration variables, you can use an optional object. A `null` object means the component is not requested; a non-null object means the component should be configured and deployed.

Example input for a database:

```hcl
variable "database" {
  description = "Database configuration; null if the environment does not need a database"
  type = object({
    engine_version        = string
    instance_class        = string
    multi_az              = optional(bool, false)
    backup_retention_days = optional(number, 7)
    deletion_protection   = optional(bool, true)
  })
  default = null

  validation {
    condition = var.database == null ? true : var.database.backup_retention_days >= 0
    error_message = "backup_retention_days must be greater than or equal to 0."
  }
}
```

With this interface:

- `database = null` indicates the environment does not require a database component.
- When an object is provided, required attributes such as engine version and instance class must be present.
- Optional attributes have their defaults clearly stated in the object type.
- There is no need to add `enable_database` because the presence of the object already expresses intent to create the component.

To use `optional(...)` in object type constraints, you need a Terraform version supporting optional attributes in object types, such as Terraform 1.3 or later. Modules should declare the corresponding `required_version` and document supported versions.

```hcl
terraform {
  required_version = ">= 1.3.0"
}
```

Optional objects work well when attributes collectively describe a single component. Avoid creating one giant object containing every configuration for an entire platform; that merely shifts complexity from many booleans into a hard-to-read nested structure.

## 5. Calling optional modules with for_each

The root module can use `for_each` with an empty map or a single-element map to create an optional module. This keeps module addresses keyed explicitly and avoids indexing instances by number.

Example:

```hcl
module "database" {
  source = "../../modules/database"

  for_each = var.database == null ? {} : {
    primary = var.database
  }

  name                  = var.name
  engine_version        = each.value.engine_version
  instance_class        = each.value.instance_class
  multi_az              = each.value.multi_az
  backup_retention_days = each.value.backup_retention_days
  deletion_protection   = each.value.deletion_protection
}

output "database_endpoint" {
  description = "Database endpoint; null if no database is deployed"
  value       = try(module.database["primary"].endpoint, null)
}
```

When `var.database` is `null`, the `for_each` map is empty and no module instance is created. When configuration is provided, the module is created with the key `primary`. The output uses `try` to return `null` when the key does not exist.

If multiple databases with distinct identities are needed, the input can be a named map instead of a single optional object. Outputs should then be a map using the same keys so callers know which endpoint belongs to which database.

Do not use `for_each` merely to dodge a boolean if the component actually always exists. Choose the representation based on business meaning and component lifecycle.

## 6. Grouping related attributes into typed objects

Some modules require many inputs because the component genuinely has many attributes. You can group them into an object when attributes are typically understood and changed together.

Example logging configuration:

```hcl
variable "logging" {
  description = "Logging configuration for the service"
  type = object({
    retention_days = optional(number, 30)
    format         = optional(string, "json")
    include_trace  = optional(bool, false)
  })
  default = {}

  validation {
    condition     = var.logging.retention_days >= 1
    error_message = "retention_days must be at least 1 day."
  }

  validation {
    condition     = contains(["json", "text"], var.logging.format)
    error_message = "format only accepts json or text."
  }
}
```

The module call becomes cleaner:

```hcl
module "application" {
  source = "../../modules/application-service"

  name        = var.name
  environment = var.environment
  logging     = var.logging
}
```

Object groups should carry distinct meanings such as `logging`, `network`, `scaling`, or `database`. Avoid generic names like `options`, `settings`, or `advanced` when callers cannot tell which attributes live inside.

Do not bundle two unrelated attributes just to reduce input variable count. Good objects help callers grasp a single concept; bad objects merely hide a long variable list.

## 7. Using optional attributes and intentional defaults

Optional attributes allow a module to provide sensible defaults for details rarely needing customization. Example:

```hcl
variable "scaling" {
  description = "Service scaling configuration"
  type = object({
    min_capacity = optional(number, 2)
    max_capacity = optional(number, 6)
    cpu_target   = optional(number, 60)
  })
  default = {}

  validation {
    condition = (
      var.scaling.min_capacity >= 0 &&
      var.scaling.max_capacity >= var.scaling.min_capacity
    )
    error_message = "max_capacity must be greater than or equal to min_capacity."
  }

  validation {
    condition = (
      var.scaling.cpu_target > 0 &&
      var.scaling.cpu_target <= 100
    )
    error_message = "cpu_target must be greater than 0 and up to 100."
  }
}
```

Callers can pass only the values they want to override:

```hcl
module "application" {
  source = "../../modules/application-service"

  scaling = {
    max_capacity = 10
    cpu_target   = 65
  }
}
```

Omitted attributes receive the defaults declared in the object type. This makes the interface easier to use, though defaults must be chosen deliberately, documented, and aligned with operational cost and risk.

Avoid overly broad defaults that cause the module to provision expensive resources or open access permissions without the caller realizing it. Choices with major security, data, or cost impact should be explicitly expressed in inputs or carry well-explained safe defaults.

## 8. Avoiding mutually dependent boolean flags

A confusing interface often has flags that are only valid in specific combinations:

```hcl
variable "enable_database" {
  type    = bool
  default = false
}

variable "enable_read_replica" {
  type    = bool
  default = false
}

variable "enable_backup" {
  type    = bool
  default = false
}
```

If read replicas and backups only make sense when the database exists, that relationship must be validated. Better yet, place replica and backup configurations inside the database configuration:

```hcl
variable "database" {
  type = object({
    engine_version = string
    instance_class = string
    backup = optional(object({
      retention_days = number
    }))
    read_replica = optional(object({
      instance_class = string
    }))
  })
  default = null
}
```

When the database does not exist, backup and replica configurations have nowhere to attach. When the database exists, child objects clearly express their dependency relationship.

If options are mutually exclusive, use a data type or structure that reflects that meaning. For instance, an endpoint can be either `internal` or `public`; do not create two booleans `enable_internal` and `enable_public` and allow both to be `true` without rules.

When multiple modes genuinely exist, a string enum or variant-based object can be clearer, provided validations and documentation explain every choice.

## 9. When to use an enum vs. specialized modules

A `mode` variable can work when modes are variants of the same component sharing most of the contract. For example, a service might run in `web` or `worker` mode with shared attributes like name, image, and environment.

However, if each mode produces a different architecture, many conditionals pile up inside one module:

```hcl
variable "deployment_mode" {
  type    = string
  default = "web"

  validation {
    condition     = contains(["web", "worker", "scheduled"], var.deployment_mode)
    error_message = "deployment_mode must be web, worker, or scheduled."
  }
}
```

This is acceptable if the modes are truly variants of the same component with limited differences. If `web`, `worker`, and `scheduled` differ significantly in resources, permissions, scaling, and lifecycle, split them into specialized modules and let the root module pick which module to use.

Example:

```hcl
module "web_service" {
  source = "../../modules/web-service"
  count  = var.deployment_mode == "web" ? 1 : 0

  name  = var.name
  image = var.image
}

module "batch_worker" {
  source = "../../modules/batch-worker"
  count  = var.deployment_mode == "worker" ? 1 : 0

  name  = var.name
  image = var.image
}

module "scheduled_job" {
  source = "../../modules/scheduled-job"
  count  = var.deployment_mode == "scheduled" ? 1 : 0

  name  = var.name
  image = var.image
}
```

The example above uses the same `deployment_mode` variable declared earlier to select one module. Specialized modules should have inputs matching their responsibilities. If multiple branches share the same outputs, those outputs can be normalized in the root module so downstream consumers do not need to know which module was invoked.

Do not create a new module for every enum value if the difference is merely a simple attribute. Module boundaries should reduce overall complexity.

## 10. Keeping modules focused and letting the root module handle composition

A reusable child module should manage one component or resource group with a clear responsibility. The root module or a composition module can connect components:

```hcl
module "network" {
  source = "../../modules/network"

  name        = var.name
  environment = var.environment
}

module "application" {
  source = "../../modules/application-service"

  name              = var.name
  subnet_ids        = module.network.application_subnet_ids
  security_group_id = module.network.application_security_group_id
}

module "monitoring" {
  source = "../../modules/monitoring"

  target_arn = module.application.service_arn
}
```

Output references create implicit dependencies between modules. Terraform can infer the required order without adding `depends_on` when data already expresses the relationship.

Composition modules can be helpful when an organization frequently deploys the same architecture. However, they should remain explicit wiring layers with appropriate inputs/outputs and not turn into giant modules packing every conceivable option.

## 11. Designing understandable input variables

A good input variable has a specific name, purpose description, data type, and suitable validations. Design according to these principles:

- Use names reflecting domain concepts, such as `database`, `network`, or `logging`.
- Write descriptions for variables and important attributes.
- Use type constraints to reject malformed inputs.
- Use optional attributes for details with sensible defaults.
- Use `null` deliberately to express omitting or not deploying a component.
- Add validations for value ranges and cross-attribute relationships.
- Avoid vague boolean names like `enabled`, `advanced`, or `custom` unless the feature is clear.
- Do not repeat the same information across multiple variables if it can be derived from a single authoritative source.

Example:

```hcl
variable "network" {
  description = "Network information used by the service"
  type = object({
    vpc_id             = string
    private_subnet_ids = set(string)
    assign_public_ip   = optional(bool, false)
  })

  validation {
    condition     = length(var.network.private_subnet_ids) > 0
    error_message = "At least one private subnet is required."
  }
}
```

The name `network` is meaningful because its attributes collectively describe the service's network connectivity. `assign_public_ip` remains a valid boolean because it is a specific option of the network configuration, not a flag toggling an entire independent resource group.

## 12. Validating related configurations

When an object contains multiple related attributes, validations help catch errors near the input instead of letting the provider return obscure errors during `apply`.

Example scaling validation:

```hcl
variable "scaling" {
  type = object({
    min_capacity = number
    max_capacity = number
    desired      = number
  })

  validation {
    condition = (
      var.scaling.min_capacity <= var.scaling.desired &&
      var.scaling.desired <= var.scaling.max_capacity
    )
    error_message = "desired must be between min_capacity and max_capacity."
  }
}
```

For conditions depending on resources or values only available during plan, use `precondition` or `postcondition` inside the appropriate lifecycle block. Input `validation` suits input validity; `precondition` suits conditions that must hold before resource actions; `postcondition` checks results after the provider reads or creates an object.

Do not use validations to recreate a complex rule system callers cannot understand. Needing many mutually dependent rules may signal that the module holds too many responsibilities or the input object should be split.

## 13. Outputs as part of the module interface

A module's interface is not just inputs. Outputs must also be stable, easy to understand, and avoid forcing callers to know internal structures.

A good output should:

- Expose values that calling modules actually need.
- Have a clear name, meaningful description, and predictable result type.
- Maintain consistent structure when instance counts change.
- Avoid exposing entire resource objects when callers only need a few attributes.
- Avoid accidentally exposing secrets or sensitive data.

Example network module exposing only values needed by other modules:

```hcl
output "vpc_id" {
  description = "VPC ID managed by the network module"
  value       = aws_vpc.main.id
}

output "application_subnet_ids" {
  description = "IDs of subnets dedicated to the application"
  value       = [for subnet in aws_subnet.application : subnet.id]
}

output "application_security_group_id" {
  description = "Security group ID for the application"
  value       = aws_security_group.application.id
}
```

Avoid creating an `all_resources` output containing every attribute of every resource. Such outputs leak implementation details and make internal changes hard without impacting callers.

If a component is optional, pick a clear contract: a single output can be `null`, a list can be empty, or a map can omit keys. Document that behavior in the description and module documentation.

## 14. Avoiding outputs whose types and meanings change with flags

A difficult-to-use interface might return the same output in different types:

- When flag A is on, the output is a string.
- When flag B is on, the output is a list.
- When both are off, the output is `null`.

Callers then have to add conditionals to guess the result type. Standardize the output to a stable type—for example, always a map keyed by component name or always a list of endpoints.

Example result map:

```hcl
output "service_endpoints" {
  description = "Endpoints by component name; empty map if no endpoints exist"
  value = merge(
    {
      application = module.application.endpoint
    },
    {
      for name, cache in module.cache :
      name => cache.endpoint
    }
  )
}
```

This is a composition example where `module.cache` is called with `for_each`. In real modules, keys must have stable meanings and should not be changed arbitrarily because consumers may rely on them.

Do not standardize by stuffing everything into an unstructured map or using unpredictable keys. Outputs need clear, documented contracts compatible with callers.

## 15. Provider configuration and module boundaries

Reusable child modules should declare provider requirements and receive provider configurations from the root module. Avoid embedding credentials or separate provider configurations inside shared child modules.

Example root module provider setup:

```hcl
provider "aws" {
  region = var.aws_region
}

provider "aws" {
  alias  = "security"
  region = var.security_region
}

module "network" {
  source = "../../modules/network"

  providers = {
    aws = aws
  }
}

module "security_controls" {
  source = "../../modules/security-controls"

  providers = {
    aws = aws.security
  }
}
```

Child modules declare `required_providers` with appropriate source addresses and version constraints. If a module requires provider aliases, declare `configuration_aliases` inside `required_providers` and let the root module pass aliases via the `providers` map.

Reusable child modules should not include configured `provider` blocks to select credentials or regions themselves. Legacy child modules defining their own provider configurations may be incompatible with `count`, `for_each`, or `depends_on` on module calls and make composition harder to control.

## 16. Keeping module interfaces compatible across versions

A module is a contract between provider and consumer. When changing inputs or outputs, assess the impact on root modules calling it.

Changes that can break compatibility:

- Renaming input variables or outputs.
- Changing input or output types.
- Changing default meanings.
- Switching an output from string to object or vice versa.
- Changing map output keys.
- Changing null/empty behavior.
- Adding validations that invalidate previously accepted configurations.
- Changing resource addresses such that Terraform treats them as new resources.

Version management principles:

1. Prefer adding optional inputs with safe defaults when introducing new capabilities.
2. Preserve names, types, and semantics of existing inputs/outputs unless there is a reason to break compatibility.
3. Mark old inputs as deprecated in descriptions and documentation before removal.
4. If breaking changes occur, release a new major version according to the module's versioning policy.
5. Provide upgrade guides and conversion examples.
6. Use `moved` blocks when refactoring resource/module addresses while preserving state bindings.

Do not add a new boolean solely to maintain backward compatibility with an old design if it makes the interface increasingly convoluted. Plan to deprecate and remove the old flag in the next major version.

## 17. Refactoring modules without unintended infrastructure changes

When splitting a large module into smaller modules, resource addresses can change. Example old address:

```text
module.application_platform.aws_db_instance.main
```

After extracting the database into its own module, the new address might be:

```text
module.database.aws_db_instance.main
```

If you only move HCL blocks, Terraform may see the old address removed and the new address needing creation. You must declare the address transition using an appropriate `moved` block or execute a state migration workflow with backups, reviews, and a rollback plan.

Example `moved` block in the root module:

```hcl
moved {
  from = module.application_platform.aws_db_instance.main
  to   = module.database.aws_db_instance.main
}
```

The `from` and `to` addresses must accurately reflect the old and new addresses in state. Before applying, run `plan` to confirm Terraform recognizes the operation as a move rather than destroy/create. For complex state changes or multiple workspaces, establish a dedicated migration plan and verify each state.

Do not delete the old module or remove `moved` blocks before confirming all environments have migrated. Shared modules may back many states, each upgrading on its own schedule.

## 18. When do dynamic blocks make interfaces harder to understand?

`dynamic` blocks generate nested blocks from a collection. They are useful when the number of blocks genuinely varies, but should not be used to turn every configuration into an obscure generic language.

For example, it can be reasonable when a module accepts multiple ingress rules:

```hcl
variable "ingress_rules" {
  type = map(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = set(string)
    description = optional(string)
  }))
  default = {}
}

resource "aws_security_group" "application" {
  name   = var.name
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules

    content {
      description = ingress.value.description
      from_port   = ingress.value.from_port
      to_port     = ingress.value.to_port
      protocol    = ingress.value.protocol
      cidr_blocks = ingress.value.cidr_blocks
    }
  }
}
```

This is an appropriate interface if callers truly need to supply a rule set. However, if a module relies on deeply nested objects, many optional fields, and complex conditional rules to generate unrelated blocks, consider splitting responsibilities or using standalone resources following provider-supported patterns.

A good interface is not the one with the fewest lines of HCL. It is the interface callers can understand and predict without reading the entire implementation.

## 19. Documentation and examples are part of the interface

An easy-to-use module needs documentation that answers:

- Which components does the module manage and what does it not manage?
- Which inputs are required and which are optional?
- What do `null`, defaults, and empty collections mean?
- Which configuration combinations are valid?
- Which outputs can be `null` or empty?
- Which providers must be passed in?
- What are the minimum Terraform/provider versions?
- How can input/output changes affect state?

Provide small examples for common scenarios rather than a single example turning on every feature:

```text
examples/
  minimal/
  with-database/
  with-cache/
  production/
```

The minimal example shows the module used with the fewest inputs. Examples with a database or cache illustrate composition. Production examples should explain choices impacting security, availability, and cost.

Examples must reflect the current interface. Whenever inputs change, update examples and documentation simultaneously so users do not learn an outdated contract.

## 20. Checking module interface quality

Module reviews should focus on how users invoke the module, not just the number of internal resources.

Review checklist:

- [ ] Each module has an easily explainable responsibility and lifecycle.
- [ ] Independent components can be composed in the root module.
- [ ] No booleans duplicate the presence of a configuration object.
- [ ] Remaining booleans describe a specific option rather than toggling an entire subsystem.
- [ ] Input objects have clear names, types, descriptions, and defaults.
- [ ] Validations catch invalid values or combinations.
- [ ] Outputs have stable types and semantics.
- [ ] Child modules receive providers from callers and contain no credentials.
- [ ] Minimal examples and examples for optional components exist.
- [ ] Versioning, deprecation, and migration guidance are documented.
- [ ] Resource address refactoring has a state protection plan.

Common technical verification steps:

```bash
terraform fmt -check
terraform validate
terraform plan
```

For modules with multiple optional branches, test at least the case with no optional components, the case with a single optional component enabled, and supported combinations. You can use `terraform test` or CI module tests to verify input validations, outputs, and plan behavior. This lesson does not run those verification commands; this is a reference workflow for teams to adopt in actual repositories.

There is no need to test every boolean combination once the design eliminates nonsensical combinations. The goal is to test supported configurations and key interface boundaries.

## 21. Workflow for refactoring an over-flagged module

When encountering a module with a complex interface, proceed through these steps:

1. List inputs, outputs, and the resources each input controls.
2. Flag mutually dependent flags or those producing invalid combinations.
3. Group inputs by component and responsibility: network, database, cache, logging, scaling.
4. Identify components with independent lifecycles to split into separate modules.
5. Convert detailed configurations into typed objects with appropriate optional attributes.
6. Use `null` or empty collections to represent component absence under a consistent contract.
7. Keep outputs stable and clearly documented.
8. Add validations for remaining business rules.
9. Design state migration using `moved` blocks or a state migration procedure when addresses change.
10. Update examples, documentation, version constraints, and upgrade guides.
11. Run checks on supported configurations and review plans in each environment before applying.

Refactorings should be broken into small, reviewable changes. Changing the interface, moving resource addresses, and switching providers or backends all at once makes it hard to pinpoint the cause when a plan produces unexpected actions.

## 22. Before and after redesign example

Suppose an old module manages application, database, and cache with many flags:

```hcl
module "platform" {
  source = "./modules/platform"

  name                = var.name
  enable_database     = true
  enable_cache        = false
  enable_backup       = true
  enable_read_replica = false
  enable_multi_az     = true
  enable_monitoring   = true
  enable_alerting     = false
}
```

After analysis, the team sees that database, cache, and monitoring have separate lifecycles. The new interface can separate them:

```hcl
module "application" {
  source = "./modules/application-service"

  name        = var.name
  environment = var.environment
}

module "database" {
  source = "./modules/database"

  for_each = var.database == null ? {} : {
    primary = var.database
  }

  name                  = var.name
  engine_version        = each.value.engine_version
  instance_class        = each.value.instance_class
  multi_az              = each.value.multi_az
  backup_retention_days = each.value.backup_retention_days
}

module "cache" {
  source = "./modules/cache"

  for_each = var.cache == null ? {} : {
    primary = var.cache
  }

  name           = var.name
  node_type      = each.value.node_type
  engine_version = each.value.engine_version
}

module "monitoring" {
  source = "./modules/monitoring"

  target_arn = module.application.service_arn
}
```

The example assumes `var.database` and `var.cache` are optional objects with type constraints declared in the root module. Backups are part of the database configuration; monitoring is composed separately. Callers can read the module calls and immediately see which components are deployed.

The new design does not necessarily reduce total HCL lines. Its value lies in giving each module a clear responsibility, allowing components to evolve independently, and ensuring each component's interface contains only relevant choices.

## 23. Common misconceptions

**"The fewer input variables a module has, the better."** Incorrect. A module still needs enough inputs to express valid configurations. The goal is meaningful inputs grouped by responsibility, not minimizing count at all costs.

**"Every boolean is a sign of bad design."** Incorrect. Booleans fit specific, simple options of a single component, such as `multi_az` or `assign_public_ip`.

**"Putting all variables into a single object makes the interface good."** Incorrect. Massive or deeply nested objects can be harder to understand than multiple independent inputs. Only group attributes belonging to a single concept.

**"Using null instead of every boolean solves everything."** Incorrect. `null` fits expressing optional components; it does not replace meaningful boolean options within a component.

**"One large module can manage all components for easy deployment."** This usually couples independent lifecycles tightly together. Use a root module or composition module to combine components with separate responsibilities.

**"Splitting modules is just moving HCL blocks."** Incorrect. Resource addresses can change and affect state. You must use `moved` blocks or a controlled migration workflow.

**"Outputs can change type depending on enabled features."** This makes modules hard for consumers to use. Keep output types and meanings stable, using `null` or empty collections deliberately.

**"Dynamic blocks make modules more flexible in all cases."** Incorrect. Dynamic blocks are useful for truly variable nested block collections, but can hide an overly generic interface.

## 24. Self-check questions

1. What signs indicate a module has too many conditional flags?
2. Distinguish between a boolean describing an attribute of a component and a boolean toggling an entire subsystem.
3. When should database, cache, or monitoring be split into separate modules?
4. How do you use an optional object to represent a component that may not be deployed?
5. Why does `optional(...)` in object types help simplify inputs?
6. When should you use an enum vs. splitting into specialized modules?
7. Why must outputs maintain stable types and semantics?
8. How do `moved` blocks help when refactoring modules and changing resource addresses?
9. Which responsibilities belong in root module composition rather than reusable child modules?
10. Which scenarios should be tested before releasing a new module version?

When you can answer these questions, you will be able to assess module interface complexity, separate components by responsibility, design clearly typed inputs/outputs, and refactor modules while keeping full control over Terraform state and infrastructure change plans.
