# Centralizing naming rules, labels, and shared configuration with locals

In a Terraform module, multiple resources often need to share values such as name prefixes, deployment environments, management labels, default settings, and attributes computed from input variables. Repeating the same expression in multiple places easily leads to inconsistencies when changes occur. `locals` lets you name those expressions once and reference them throughout the module.

For Terraform modules managing infrastructure from providers and resources to modules, state, and the `plan/apply` workflow, organizing `locals` well helps readers understand naming rules, see which labels apply to resources, and identify configuration shared across components. A local value is part of the HCL configuration, not an independent resource on the target platform.

## 1. What is a local value?

`locals` is a block used to declare one or more local values. Each local value binds a name to a Terraform expression. Once declared, the value can be referenced via the `local` namespace (singular), in the form `local.local_name`.

Example:

```hcl
variable "project_name" {
  description = "Project name"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

locals {
  normalized_project = lower(trimspace(var.project_name))
  name_prefix        = "${local.normalized_project}-${var.environment}"
  service_name       = "${local.name_prefix}-api"
}
```

In this example, `normalized_project` trims whitespace from both ends and converts the project name to lowercase. `name_prefix` combines the project name with the environment; `service_name` uses that prefix to build the service name. Values are computed from input variables and other locals.

Key points to remember:

- The declaration block is named `locals` (plural), while references use `local` (singular).
- A module can have multiple `locals` blocks; locals in the same module share a single namespace.
- Local names must be unique within the module, even when declared in different `locals` blocks.
- A local value can reference input variables, data sources, resource attributes, child module outputs, and other local values.
- A local value is only a named expression in the configuration; it does not create a resource or have its own cloud provider ID.

## 2. Distinguishing locals from variables and outputs

These three mechanisms have distinct roles in module design:

| Construct | Role | How it is used |
| --- | --- | --- |
| `variable` | Receive inputs to customize the module | Supplied by module callers or root module operators |
| `locals` | Compute, normalize, and reuse values inside the module | Referenced by expressions within the same module |
| `output` | Expose results or needed information outside the module | Read by module callers or deployment workflows |

Input variables form the input interface. Local values organize internal module logic. Outputs form the output interface:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  service_name = "${lower(trimspace(var.project_name))}-${var.environment}-api"
}

output "service_name" {
  description = "Normalized service name"
  value       = local.service_name
}
```

Module callers cannot override `local.service_name` the way they pass values to an input variable. If customization is needed, create an appropriate variable and let the local compute the derived value. If another module needs the result, expose an output and pass that output through a module call.

## 3. Naming local values clearly and consistently

Local names should describe the meaning of the value, not merely the operation. Names like `name_prefix`, `common_tags`, `bucket_name`, or `service_config` help readers understand what the value is used for.

Practical conventions:

- Use `snake_case` for local names, consistent with variable and resource naming in Terraform.
- Name according to role or content, such as `normalized_project_name`, `required_tags`, `application_settings`.
- Avoid overly generic names like `value`, `data`, or `temp` when they do not convey intent.
- Do not reuse the same name for two different locals in the same module.
- Group related locals in one or a few well-structured `locals` blocks.

| Local name | Meaning |
| --- | --- |
| `normalized_project_name` | Normalized project name |
| `name_prefix` | Shared prefix for resource names |
| `required_tags` | Mandatory tags managed by the module |
| `common_tags` | Tag set applied to multiple resources |
| `application_config` | Shared application configuration |
| `private_subnet_ids` | Aggregated list of private subnet IDs |

There is no need to name a local identically to a resource or variable. A local should clearly indicate that it is a derived or shared value.

## 4. Standardizing resource naming rules

Resource names are commonly built from components such as project, environment, role, and deployment region. Putting that rule into a local ensures all resources follow the same convention.

Example:

```hcl
variable "project_name" {
  description = "Short project name"
  type        = string
}

variable "environment" {
  description = "Environment: dev, staging, or prod"
  type        = string
}

locals {
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix  = format("%s-%s", local.project_slug, lower(var.environment))

  api_name    = "${local.name_prefix}-api"
  worker_name = "${local.name_prefix}-worker"
  queue_name  = "${local.name_prefix}-queue"
}
```

With `project_name = "Payments Core"` and `environment = "Dev"`, the locals produce the prefix `payments-core-dev`, and then `payments-core-dev-api`, `payments-core-dev-worker`, and `payments-core-dev-queue`.

`lower`, `trimspace`, `replace`, and `format` are string functions that can be combined to express naming rules. However, each platform has different limits on length, allowed characters, and name uniqueness. The example above only replaces spaces with hyphens; it does not guarantee valid names for every resource type. Production modules need validation or normalization rules suited to the naming contract of the target provider and service.

Do not arbitrarily transform identifiers in ways that lose meaning or create collisions. If two distinct input names could normalize to the same name, check uniqueness before deployment.

## 5. Creating shared labels and tags

Tags or labels are metadata used for categorization, querying, cost allocation, policy enforcement, and resource ownership. Many resources in the same environment typically require a common set of tags.

Example:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "owner" {
  type = string
}

variable "extra_tags" {
  description = "Additional tags provided by the caller"
  type        = map(string)
  default     = {}
}

locals {
  required_tags = {
    Project     = lower(trimspace(var.project_name))
    Environment = lower(var.environment)
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }

  common_tags = merge(var.extra_tags, local.required_tags)
}
```

`local.required_tags` holds the module's standard tags. `merge` combines maps from left to right; if the same key appears multiple times, the value from the later map overrides earlier ones. In this example, the required tags are placed after `var.extra_tags` so callers cannot accidentally override `Project`, `Environment`, `Owner`, or `ManagedBy`.

The same tag set can be applied across multiple resources:

```hcl
resource "aws_s3_bucket" "assets" {
  bucket = local.assets_bucket_name
  tags   = local.common_tags
}

resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = var.instance_type

  tags = merge(local.common_tags, {
    Name = local.api_name
    Role = "application"
  })
}
```

This example illustrates tag usage in the AWS provider; referenced variables and locals must be declared in the actual module. Common tags reduce repetition, while resource-specific tags such as `Name` and `Role` identify individual resources.

### Choosing merge order based on ownership policy

The argument order of `merge` expresses precedence policy:

```hcl
variable "extra_tags" {
  type    = map(string)
  default = {}
}

locals {
  default_tags = {
    Team = "platform"
  }

  required_tags = {
    ManagedBy = "Terraform"
  }

  # Caller-supplied tags can override default tags.
  tags_flexible = merge(local.default_tags, var.extra_tags)

  # Module-enforced required tags always take precedence.
  tags_enforced = merge(var.extra_tags, local.required_tags)
}
```

Decide explicitly which tags callers are allowed to customize. For tags used in cost control, compliance, or automation, keep required keys at the end of `merge` or check for conflicts using validation.

Not every provider uses `tags` or `labels` attributes with the same type and behavior. Check the specific resource schema before reusing a local map.

## 6. Centralizing shared configuration with locals

Beyond names and tags, locals can group configuration values commonly used together: service names, replica counts, ports, log levels, backup settings, or environment-based options.

Example:

```hcl
variable "environment" {
  type = string
}

variable "replicas" {
  type    = number
  default = 2
}

variable "app_port" {
  type    = number
  default = 8080
}

locals {
  is_production = lower(var.environment) == "prod"

  application_config = {
    port       = var.app_port
    replicas   = local.is_production ? max(var.replicas, 3) : var.replicas
    log_level  = local.is_production ? "WARN" : "DEBUG"
    enable_tls = local.is_production
  }
}
```

`application_config` is an object aggregated from input variables and environment conditions. Resources can reference `local.application_config.port`, `local.application_config.replicas`, or `local.application_config.enable_tls`. If multiple resources share this configuration, changing a rule in one place applies consistently.

This example illustrates hypothetical application rules; actual requirements for replica count, TLS, and log levels must be determined by the system's architecture and operational policies.

### Using locals to aggregate lists and maps

A local value can also be the result of `for` expressions, `merge`, `concat`, `distinct`, `toset`, or other collection functions:

```hcl
variable "subnet_names" {
  type    = list(string)
  default = ["app-a", "app-b", "data-a"]
}

locals {
  subnet_name_map = {
    for name in var.subnet_names :
    name => "${local.name_prefix}-${name}"
  }

  unique_subnet_names = toset(var.subnet_names)
}
```

`subnet_name_map` builds a map from logical names to prefixed names. `unique_subnet_names` builds a set to deduplicate elements when uniqueness is required. Use sets only when element order and duplicate counts no longer matter to the data.

## 7. Local values are scoped to a single module

A local value belongs solely to the module where it is declared. The root module does not automatically see child module locals, and a child module cannot directly reference root module locals.

If a child module needs normalized names or tags, the root module must pass them through input variables in the module call:

```hcl
locals {
  name_prefix = "${lower(var.project_name)}-${lower(var.environment)}"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

module "application" {
  source = "./modules/application"

  name_prefix = local.name_prefix
  common_tags = local.common_tags
}
```

In the child module, declare the corresponding inputs:

```hcl
variable "name_prefix" {
  type = string
}

variable "common_tags" {
  type    = map(string)
  default = {}
}

locals {
  service_name = "${var.name_prefix}-api"
}
```

This explicit passing keeps the module interface clear and testable without creating implicit dependencies on another module's internal structure. When a child module needs data, declare input variables and let the calling module pass the values.

## 8. Dependencies and references between locals

A local value can reference another local. Terraform analyzes references to determine evaluation order and required dependencies.

Valid example:

```hcl
locals {
  project_slug = lower(trimspace(var.project_name))
  name_prefix  = "${local.project_slug}-${var.environment}"
  api_name     = "${local.name_prefix}-api"
}
```

In this example, `name_prefix` depends on `project_slug`, and `api_name` depends on `name_prefix`. Terraform determines these relationships from the references in expressions; there is no need to manually order locals like imperative statements.

Do not create circular references:

```hcl
locals {
  first_name  = "${local.second_name}-a"
  second_name = "${local.first_name}-b"
}
```

The two locals above depend on each other, so Terraform cannot determine values to evaluate. Modify the expressions so each local is computed from input variables, independent values, or a previously determinable local.

A local value can depend on resource or data source attributes. If an attribute is known only after creating the resource, the corresponding local value may also be unknown during planning. Placing an expression in `locals` does not make unknown data known in advance, nor does it remove dependencies between resources.

## 9. Organizing multiple locals blocks for maintainability

Terraform allows multiple `locals` blocks in the same module. You can group them by purpose instead of packing every expression into one very long block:

```hcl
locals {
  # Naming
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix  = "${local.project_slug}-${var.environment}"
}

locals {
  # Tags
  required_tags = {
    Project     = local.project_slug
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  common_tags = merge(var.extra_tags, local.required_tags)
}

locals {
  # Application settings
  application_config = {
    name       = "${local.name_prefix}-api"
    port       = var.app_port
    enable_tls = var.environment == "prod"
  }
}
```

These blocks still belong to the same module local namespace. Therefore, you must not redeclare the same name in another block. Splitting blocks only serves source organization; it does not create separate scopes or change dependency order.

For small modules, one `locals` block is enough. For modules with many resource groups or shared settings, grouping by naming, tags, network, application, or policy can make reviews easier. Keep locals close to their related logical groups and use meaningful names.

## 10. What not to put in locals

Local values are helpful for naming expressions, but `locals` should not become a catch-all container for every kind of data:

- Do not hardcode caller-customizable settings in `locals` without corresponding input variables.
- Do not duplicate resource blocks inside locals; resources must be declared with `resource`.
- Do not use `locals` to simulate a secrets store. Sensitive values can still appear in state, plans, or logs when used.
- Do not create multiple layers of locals just to rename simple expressions if it forces readers to trace too many references.
- Do not use locals for values that another module needs to read directly; expose an output instead.
- Do not store order-sensitive data in sets or other collections that discard ordering.

Local values cannot be overridden directly via `-var` or `.tfvars` files. If a local needs to vary by deployment input, create a variable and derive the local from that variable.

## 11. Comprehensive example: naming conventions, tags, and config across resources

The example below combines name normalization, common tags, and application configuration in a single module:

```hcl
variable "project_name" {
  description = "Project name"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "owner" {
  description = "Owning team"
  type        = string
}

variable "extra_tags" {
  description = "Optional tags"
  type        = map(string)
  default     = {}
}

variable "app_port" {
  type    = number
  default = 8080
}

locals {
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  environment  = lower(trimspace(var.environment))
  name_prefix  = format("%s-%s", local.project_slug, local.environment)

  api_name    = "${local.name_prefix}-api"
  worker_name = "${local.name_prefix}-worker"

  required_tags = {
    Project     = local.project_slug
    Environment = local.environment
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }

  common_tags = merge(var.extra_tags, local.required_tags)

  application_config = {
    port       = var.app_port
    log_level  = local.environment == "prod" ? "WARN" : "DEBUG"
    enable_tls = local.environment == "prod"
  }
}

output "api_name" {
  description = "Normalized API name"
  value       = local.api_name
}

output "common_tags" {
  description = "Module common tags"
  value       = local.common_tags
}
```

When adding resources, you can use `local.api_name`, `local.worker_name`, `local.common_tags`, and `local.application_config` as value sources. Changes to naming or tagging rules stay centralized in one place, while outputs expose the subset of results the module shares externally.

In real deployments, add validation for `project_name`, `environment`, `owner`, and `app_port` according to organizational and provider rules. This example demonstrates `locals` structure and does not replace checking name limits or attributes for each resource type.

## 12. Checklist for verifying locals before applying

When adding or changing locals, check in sequence:

1. Identify which values are caller-controlled inputs and declare them as `variable`.
2. Identify which expressions are derived or shared values and turn them into clearly named locals.
3. Verify the data types of maps, lists, objects, and attributes that resources will receive.
4. Check `merge` order to determine which keys are allowed to be overridden.
5. Verify module scope and pass data via inputs/outputs when sharing across modules.
6. Check for circular references and values resolved only after resource creation.
7. Review the `plan` to confirm name, tag, and config changes produce the expected actions.

Common commands:

```bash
terraform fmt -check
terraform validate
terraform plan
```

`terraform fmt -check` checks formatting; `terraform validate` checks structure and internal consistency; `terraform plan` shows how local values affect the resource plan. Review the plan carefully when modifying a shared local that may affect many resources at once.

## 13. Common misconceptions

**“`locals` and `local` are the same syntax.”** Incorrect. Declaration uses the `locals` block; references use the `local` namespace.

**“A local value is an input variable that can be overridden with `-var`.”** Incorrect. Callers only pass values through input variables; locals are computed from expressions inside the module.

**“Each `locals` block has its own namespace.”** Incorrect. Blocks in the same module share a namespace and cannot have duplicate local names.

**“A child module can read the parent module's `local`.”** Incorrect. Data must be passed through the child module's input variables, or exposed through outputs if returned outward.

**“Putting expressions in locals makes resources have fewer dependencies.”** Incorrect. Terraform still infers dependencies from references inside the local expressions.

**“Using `merge` does not depend on order.”** Incorrect. Later maps override duplicate keys in earlier maps; order expresses tag precedence policy.

## 14. Self-check questions

1. Why is the declaration block `locals` while references use `local.name`?
2. Distinguish input variables, local values, and outputs in a module's interface.
3. When `merge(map_a, map_b)` has the same key in both maps, which value is kept?
4. Why should shared names and tags be standardized in one place instead of repeating expressions in each resource?
5. How does a child module receive `local.name_prefix` from the root module?
6. What happens if two locals circularly reference each other?
7. Why should you review `plan` after modifying a local used by multiple resources?

When able to answer these questions, learners can design clearly named locals, centralize consistent naming and tagging rules, share internal configuration across multiple resources, and pass data across module boundaries properly via inputs and outputs.
