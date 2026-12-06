# Using locals to name expressions and reduce repetition

As a Terraform configuration grows, an expression may appear in multiple resources or module calls. For example, multiple resources may need the same project-and-environment name prefix, the same set of tags, or the same string normalization rule. Repeating the expression in every place forces the author to edit multiple locations for a small rule change and easily introduces inconsistent values.

`locals` allows naming expressions computed from input variables, data sources, resource attributes, or other values. Once declared, the configuration references that value using `local.<name>`. Local values give meaning to expressions, centralize shared rules, and make resources easier to read.

This lesson focuses on how to declare and use local values in a Terraform module, how to combine them with input variables and resources, and how to avoid creating unnecessary layers of indirection.

## 1. Learning objectives

After this lesson, learners can:

- Explain the role of `locals` and how to reference them with `local.<name>`.
- Name long or business-meaningful expressions to make configurations easier to read.
- Standardize names, generate prefixes, tags, and shared data structures.
- Reuse local values across resources, module calls, and outputs.
- Understand dependency relationships between local values and how Terraform detects cycles.
- Distinguish local values from input variables and outputs.
- Determine when to create a local and when an expression should be kept inline at the point of use.

## 2. What is a local value?

`locals` is an HCL block containing one or more local values. Each attribute in the block is an expression assigned to a name. Elsewhere in the same module, reference the local value using the singular `local` namespace:

```hcl
locals {
  service_name = "orders-api"
  environment  = "staging"
  name_prefix  = "${local.service_name}-${local.environment}"
}

resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
}
```

In this example, `service_name` and `environment` are two local values. `name_prefix` is computed from those two values. The resource references `local.name_prefix` to construct the bucket name.

The key point to remember is that the block name is `locals`, while the reference namespace is `local`. Writing `locals.name_prefix` in an expression is invalid.

### 2.1. A local value is computed from an expression

A local value can hold:

- A constant string, number, or boolean.
- An expression using input variables or other local values.
- Function results such as `lower`, `replace`, `format`, `merge`, `toset`, or `jsonencode`.
- Lists, maps, objects, or the result of a `for` expression.
- Attributes of a data source or resource.

```hcl
locals {
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix  = format("%s-%s", local.project_slug, var.environment)
  is_production = var.environment == "prod"
  subnet_ids    = [for subnet in data.aws_subnets.private.ids : subnet]
}
```

Local values are not infrastructure resources. Terraform does not create a separate cloud resource simply because you declare a local. They are configuration-level names that help organize expressions and data computed during module evaluation.

### 2.2. Scope of a local value

A local value is scoped only to the module where it is declared. The root module has the root module's `local` namespace; a child module has its own namespace. A child module cannot automatically see the local values of its calling module.

When a value is needed in a child module, pass it through an input variable of that module:

```hcl
locals {
  resource_prefix = "${var.project}-${var.environment}"
}

module "network" {
  source          = "./modules/network"
  resource_prefix = local.resource_prefix
}
```

The child module must declare `variable "resource_prefix"` and use `var.resource_prefix`. If a value needs to be returned from the child module back to the root module, the child module exposes an output and the root module references `module.network.<output_name>`.

## 3. Declaring and referencing local values

### 3.1. A single block with multiple local values

A `locals` block can declare multiple attributes. Each attribute name is the local value name:

```hcl
locals {
  project_name = "checkout"
  environment  = "dev"
  region       = "ap-southeast-1"
  name_prefix  = "${local.project_name}-${local.environment}"
  description  = "${local.project_name} service in ${local.environment}"
}
```

Multiple `locals` blocks can be used within the same module. Terraform treats them as part of the same `local` namespace; therefore, local value names must be unique within the module, even across different files or blocks.

For example, naming-related local values can be placed in `locals-naming.tf` and tag-related local values in `locals-tags.tf`. Splitting files is an organizational convention for human readers; Terraform combines all `.tf` files in the same directory into a single configuration.

### 3.2. Referencing a local value

When using a local value, always use `local.<name>`:

```hcl
locals {
  app_name    = "inventory-api"
  environment = var.environment
  full_name   = "${local.app_name}-${local.environment}"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = local.full_name
    Environment = local.environment
  }
}
```

A local value can be used in many configuration expressions, such as resource attributes, module arguments, outputs, conditionals, `for_each`, `count`, and dynamic blocks. However, values used for `count` or the keys of `for_each` must be known at plan time; a local referencing an attribute known only after apply may not satisfy this requirement.

### 3.3. Independence from declaration order

Terraform builds dependency relationships from references within expressions. Therefore, a local value can reference another local value even if the referenced name is declared later in the file:

```hcl
locals {
  resource_name = "${local.project_slug}-${var.environment}"
  project_slug  = lower(replace(var.project_name, " ", "-"))
}
```

There is no need to sort attributes in execution order. Even so, placing foundational values before values derived from them makes the configuration easier for humans to read and follow.

## 4. Naming expressions to reduce repetition

### 4.1. Creating shared name prefixes

A naming convention often includes project, environment, component, or deployment region. If the concatenated string is repeated across multiple resources, give that rule a name:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  normalized_project = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix        = "${local.normalized_project}-${var.environment}"

  network_name = "${local.name_prefix}-network"
  app_name     = "${local.name_prefix}-app"
  logs_name    = "${local.name_prefix}-logs"
}
```

When the name normalization rule changes, you only need to update `normalized_project` or `name_prefix`. Dependent values are recomputed from the new expression.

The rule in this example is illustrative only. Each platform has its own limits on length, allowed characters, and name uniqueness. Check the naming rules of the target resource and validate inputs before deployment.

### 4.2. Centralizing shared tags

Tags are often repeated across many resources. You can declare a shared map and use `merge()` to add resource-specific tags:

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
  type    = map(string)
  default = {}
}

locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }

  application_tags = merge(local.common_tags, var.extra_tags, {
    Component = "application"
  })
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.artifacts_bucket_name
  tags   = local.common_tags
}

resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
  tags   = local.application_tags
}
```

`merge()` combines maps in argument order. If multiple maps share the same key, the value from the later map overrides the earlier one. In the example, `extra_tags` can override keys from `common_tags`, while `Component` in the final map takes precedence.

This is a clear way to define tag precedence. If the organization requires certain mandatory tags that cannot be overridden, place the mandatory map last in `merge()` or apply appropriate validation/policies.

### 4.3. Normalizing input data

Local values can represent the canonical form of an input for multiple resources to share:

```hcl
variable "allowed_cidrs" {
  type    = list(string)
  default = []
}

locals {
  normalized_allowed_cidrs = toset([
    for cidr in var.allowed_cidrs : trimspace(cidr)
    if trimspace(cidr) != ""
  ])
}
```

In this example, each element has leading and trailing whitespace trimmed, empty elements are removed, and the result is converted to a set to deduplicate values. Choose the result type according to the resource's requirements; sets do not preserve element order like lists.

Do not use locals to mask invalid inputs. If data must conform to a format, use `validation` in the variable declaration to fail near the input source. Locals are suited for computing canonical forms or combining already-valid values.

## 5. Using local values with complex expressions

### 5.1. Creating maps and objects

A local value can name a data structure for repeated reuse:

```hcl
locals {
  application_config = {
    name        = var.application_name
    environment = var.environment
    replicas    = var.replica_count
    logging = {
      level  = var.log_level
      format = "json"
    }
  }
}

resource "some_service" "application" {
  name        = local.application_config.name
  environment = local.application_config.environment
  replicas    = local.application_config.replicas
}
```

Objects group related values under a single concept. Use names that reflect intent, such as `application_config`, `network_settings`, or `common_tags`, rather than generic names like `data1` or `values`.

### 5.2. Using `for` expressions

`for` expressions transform lists or maps. Placing the result in a local value makes downstream resources shorter and easier to understand:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

locals {
  subnet_definitions = [
    for name, subnet in var.subnets : {
      name              = name
      cidr_block        = subnet.cidr_block
      availability_zone = subnet.availability_zone
      is_private        = startswith(name, "private-")
    }
  ]
}
```

The `subnet_definitions` local holds a list of objects enriched with an `is_private` field. This list can be reused in multiple expressions or passed as input data to another module.

When `for_each` is needed, it is usually better to build a map with stable keys rather than a list if each item has a natural identifier:

```hcl
locals {
  private_subnets = {
    for name, subnet in var.subnets : name => subnet
    if startswith(name, "private-")
  }
}

resource "some_subnet" "private" {
  for_each = local.private_subnets

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

`for_each` keys must be known at plan time. If a map is derived from a resource whose ID is only available after apply, choose a stable key from known inputs or configuration structure.

### 5.3. Combining conditionals

Local values can name a complex conditional expression so the condition does not need to be repeated across multiple resources:

```hcl
locals {
  is_production = var.environment == "prod"
  deletion_protection = local.is_production ? true : false
  backup_retention_days = local.is_production ? 30 : 7
}
```

Resources can reference `local.deletion_protection` or `local.backup_retention_days`. Local names should convey business intent, helping reviewers understand configuration decisions without re-reading a long expression.

## 6. Dependencies between local values

### 6.1. Terraform infers dependencies automatically

When one local value references another local value, Terraform creates a dependency relationship from the expression. For example:

```hcl
locals {
  project_slug = lower(replace(var.project_name, " ", "-"))
  name_prefix  = "${local.project_slug}-${var.environment}"
  log_group    = "/apps/${local.name_prefix}/logs"
}
```

`name_prefix` depends on `project_slug` and `var.environment`; `log_group` depends on `name_prefix`. Terraform evaluates expressions according to the dependency graph, not line order in the file.

### 6.2. Reference cycles

Do not create circular dependencies between local values:

```hcl
# Incorrect example: two local values depend on each other
locals {
  service_name = "${local.resource_name}-api"
  resource_name = "${local.service_name}-prod"
}
```

Terraform cannot compute values if `service_name` requires `resource_name` while `resource_name` also requires `service_name`. Identify an independent input value or split the expression into unidirectional steps.

```hcl
locals {
  base_name     = lower(var.project_name)
  resource_name = "${local.base_name}-${var.environment}"
  service_name  = "${local.resource_name}-api"
}
```

### 6.3. Local values can depend on resources

A local value can use attributes from a resource or data source:

```hcl
locals {
  instance_private_ips = [
    for instance in aws_instance.app : instance.private_ip
  ]
}

output "private_ips" {
  description = "Private IP addresses of the application instances"
  value       = local.instance_private_ips
}
```

If the attribute is only known when the resource is created, the local value depending on it may also be unknown during the plan phase. This is normal dependency graph behavior. However, unknown values cannot be used as `for_each` keys or `count` values when Terraform needs to determine resource structure before apply.

## 7. Distinguishing locals, input variables, and outputs

These three constructs serve different roles in a module's interface:

| Construct | Role | Who provides or consumes it? |
|---|---|---|
| Input variable (`var.*`) | Receives data from callers or root module input sources | Provided by the Terraform operator or parent module |
| Local value (`local.*`) | Names expressions and internal computed values | Computed by the module from inputs, data, resources, or other locals |
| Output (`module.<name>.*` in callers) | Exposes module results to callers | Module consumers read the exported values |

Example:

```hcl
variable "project_name" {
  type        = string
  description = "Project name provided by the caller"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
}

locals {
  resource_prefix = "${lower(var.project_name)}-${var.environment}"
}

output "resource_prefix" {
  description = "Normalized resource name prefix"
  value       = local.resource_prefix
}
```

Input variables are what the module accepts. Local values are how the module organizes internal computation. Outputs are what the module exposes externally. A local value cannot be referenced directly by a caller; if it needs to be exposed, declare an output.

Local values do not have `type`, `default`, `description`, or `validation` like input variables. Locals cannot be overridden via `-var`, `-var-file`, or `TF_VAR_`. If a user needs to configure a value directly, declare an input variable and optionally use a local to normalize or derive values from that input.

## 8. Organizing locals in a project

### 8.1. Grouping by purpose

For small modules, a single `locals` block in `main.tf` may suffice. As the number of expressions grows, they can be split by group:

```text
terraform-module/
  main.tf
  variables.tf
  outputs.tf
  locals-naming.tf
  locals-tags.tf
  locals-network.tf
```

For example:

- `locals-naming.tf`: name normalization, prefixes, and suffixes.
- `locals-tags.tf`: common tags and per-component tags.
- `locals-network.tf`: normalized CIDRs, subnet definitions, or routing maps.

File names are a convention for human readers; all `.tf` files in the same directory still belong to the same module. Do not split files just to create many tiny files if it does not make the configuration easier to navigate.

### 8.2. Naming local values meaningfully

Choose names that reflect the content and purpose of the value:

| Recommended name | Meaning |
|---|---|
| `name_prefix` | Resource name prefix |
| `normalized_project_name` | Normalized project name |
| `common_tags` | Shared tags |
| `private_subnet_map` | Map of private subnets by key |
| `is_production` | Condition identifying the production environment |
| `backup_retention_days` | Computed backup retention period in days |

Avoid vague names like `tmp`, `value`, `data`, or `x` if the value is long-lived and used in multiple places. Good names help reviewers understand expressions without tracing every operator.

### 8.3. When is a local unnecessary?

Not every expression belongs in `locals`. If a simple value is used only once, writing it inline on the resource attribute can be more readable:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  tags = {
    Name = "${var.project_name}-${var.environment}-app"
  }
}
```

If an expression is only a short concatenation without reusable meaning, an intermediate local can force readers to jump between multiple places. Create a local when it names a concept, removes real repetition, or makes a complex expression easier to inspect.

## 9. Limitations and caveats

- Local values are scoped to a single module; passing values across modules requires input variables or outputs.
- Local values are not inputs; operators cannot override them directly via CLI flags or tfvars files.
- Local values do not create resources and have no independent lifecycle in state.
- Local values can depend on resources, so their results may be unknown until apply.
- Do not create circular references between local values.
- Do not use values unknown at plan time as `for_each` keys or `count` values.
- Sensitive values passed through locals still require protection; naming them in a local does not encrypt them or remove them from state.
- Backend configuration and certain Terraform initialization settings require static values; do not design locals to replace values Terraform must know before backend initialization.

### 9.1. Handling sensitive values

A local value can depend on an input variable marked `sensitive`. Sensitivity propagates through expressions, so you should not create outputs or logs that expose those values:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

locals {
  database_connection_secret = var.database_password
}

# Only pass this local to attributes that require the secret.
```

Naming a variable `secret` or `sensitive_value` does not replace protective controls. State and plans may store the value; encrypt the backend, restrict read permissions, and protect artifacts according to team procedures.

## 10. Common mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Writing `locals.name` | Reference namespace uses singular `local` | Use `local.name` |
| Declaring duplicate names in two locals blocks | All `locals` blocks in a module share the same namespace | Use unique names within the module |
| Trying to pass a local with `-var` | Local values are not input variables | Declare an input variable if callers need to configure it |
| Child module referencing root's local | Local values do not cross module boundaries | Pass the value via a child module input variable |
| Repeating the same expression across resources | Shared rule was not given a name | Create a local with a meaningful name |
| Creating locals for every tiny expression | Adds indirection and reduces readability | Only create locals when they improve clarity or reduce repetition |
| Circular references between local values | Dependency graph contains a cycle | Split expressions into unidirectional dependency steps |
| Using an unknown local as a `for_each` key | Keys must be known at plan time | Choose stable keys from known inputs |
| Using locals instead of validation | Expressions may transform or mask invalid input | Validate inputs in the variable block |

## 11. Hands-on workflow

You can practice with a simple application module using these steps:

1. Declare inputs `project_name`, `environment`, `owner`, and `extra_tags`.
2. Create a local `normalized_project_name` using `trimspace`, `lower`, and `replace`.
3. Create `name_prefix` from the normalized project name and environment.
4. Create `common_tags` and use `merge()` to add resource-specific tags.
5. Reuse the same `name_prefix` across two resources and one module call.
6. Create a local map using a `for` expression to filter private subnets.
7. Declare an output exposing a local value that callers need.
8. Try introducing a circular reference, read Terraform's error, and fix it into a unidirectional dependency.
9. Change inputs in a tfvars file and run plan to observe the derived values.

During practice, use a sandbox and review the plan before apply. Pure expressions can be tested with `terraform console`; there is no need to provision real resources just to check how `local` references an expression.

## 12. Local values review checklist

- [ ] Every local value has a name that expresses the purpose or concept it represents.
- [ ] References use the correct `local.<name>` namespace.
- [ ] No duplicate local names are declared within the same module.
- [ ] Long or repeated expressions are appropriately named.
- [ ] Simple one-off expressions are not split into excessive intermediate locals.
- [ ] Values configurable from outside are declared as input variables.
- [ ] Values shared across module boundaries are passed through inputs or outputs.
- [ ] There are no dependency cycles among local values.
- [ ] Values used for `for_each` or `count` are known at plan time.
- [ ] Inputs are validated at the source; locals only perform appropriate calculations or normalization.
- [ ] Sensitive values remain protected in state, plans, and logs.
- [ ] Outputs expose only the values that callers genuinely need.

## 13. Self-assessment questions

1. How does `locals` declare values and why do references use the singular `local`?
2. How does a local value differ from an input variable? Why can't a local be assigned with `-var`?
3. Why can't a child module directly reference `local.name_prefix` from the root module?
4. When should you create a local to name an expression and reduce repetition?
5. How does `merge()` handle duplicate keys based on argument order?
6. How does Terraform determine dependencies between local values?
7. Why might a local that depends on a resource have an unknown value at plan time?
8. Why must `for_each` keys be known before apply?
9. Can a local value replace an output when exposing a value to callers?

Learners are ready for the next lesson when they can design a set of clearly named local values, eliminate repeated expressions while keeping configurations easy to follow, and explain how those values connect to inputs, resources, modules, and outputs.
