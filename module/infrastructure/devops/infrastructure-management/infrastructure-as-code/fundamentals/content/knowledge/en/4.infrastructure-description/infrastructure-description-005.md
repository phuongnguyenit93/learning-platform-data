# Interpreting Expressions, Interpolation, and References Between Values

When describing infrastructure with Infrastructure as Code (IaC), configurations often contain many interrelated values. Resource names may be formed from project and environment names; servers must receive the ID of a created network; outputs from one module may be consumed by another module; replica counts may vary by environment. Hard-coding every value quickly leads to repetition and makes coordinated updates difficult.

Terraform's configuration language addresses this through **expressions**, **string interpolation**, and **references**. Expressions evaluate to values; interpolation embeds values into text strings; references retrieve values from variables, locals, resources, data sources, modules, or other objects. These references also help Terraform understand dependency relationships between infrastructure components.

This article uses Terraform HCL for concrete examples. The concepts of expressions and references also appear in many other IaC tools, though exact syntax and evaluation timing depend on each language, so HCL syntax should not be copied into another tool without checking its documentation.

## What Is an Expression?

An expression is a piece of configuration that Terraform can evaluate to produce a value. That value can be a string, number, boolean, list, set, map, object, or `null`. A simple expression may be a literal value; a complex expression can combine variables, operators, functions, and references.

```hcl
"ap-southeast-1"                 # Literal string
3                                # Number
var.environment == "prod"        # Boolean expression
var.instance_count * 2           # Arithmetic expression
["web", "worker", "scheduler"]   # List
```

Inside an HCL attribute, expressions are usually written directly:

```hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "example_instance_group" "web" {
  instance_count = var.instance_count * 2
}
```

The example above uses an illustrative resource name to focus on language syntax; actual resource types and attribute names must match what the provider supports. Terraform reads `var.instance_count`, multiplies the value by `2`, and passes the result to the `instance_count` attribute.

Expressions allow configurations to reflect rules rather than only storing the outcomes of rules. When an input variable changes, attributes depending on that variable are recalculated during the next plan.

## Referencing Values

A reference accesses a value declared or created elsewhere in the configuration. Reference syntax typically has the form `object.member`; some reference types include an index or key.

### Referencing Input Variables

Input variables (`variable`) supply values from outside a module. Configuration declares a name, data type, description, and optionally a default value. Module callers or Terraform operators can pass appropriate values.

```hcl
variable "project_name" {
  description = "Short name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

resource "example_service" "api" {
  name        = "${var.project_name}-${var.environment}-api"
  environment = var.environment
}
```

`var.project_name` and `var.environment` are two references to input variables. Data types help Terraform catch invalid value assignments before changing infrastructure.

Secrets should not be placed directly in default values or source code. A variable can be marked `sensitive = true` to limit displaying its value in certain Terraform outputs while providing secrets from an appropriate source such as protected environment variables or a secret management system. Marking `sensitive` does not encrypt state automatically and does not replace access controls on the state backend.

### Referencing Local Values

Local values (`locals`) name an expression for reuse within a module. They are useful when a rule or calculation is used in multiple places.

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Once declared, configuration can use `local.name_prefix` or `local.common_tags`:

```hcl
resource "example_service" "api" {
  name = "${local.name_prefix}-api"
  tags = local.common_tags
}

resource "example_service" "worker" {
  name = "${local.name_prefix}-worker"
  tags = local.common_tags
}
```

Local values centralize naming rules and metadata. They are not variables that can be passed directly from outside the module; if callers need customization, declare an input variable and use locals to derive computed values.

### Referencing Resources

A resource is declared with a resource type and a local name. Other parts of the configuration can reference its attributes using `resource_type.resource_name.attribute`.

```hcl
resource "aws_s3_bucket" "assets" {
  bucket = "${var.project_name}-${var.environment}-assets"
}

resource "aws_s3_bucket_versioning" "assets" {
  bucket = aws_s3_bucket.assets.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

`aws_s3_bucket.assets.id` retrieves the ID of the bucket created by `aws_s3_bucket.assets`. Terraform recognizes that the versioning resource requires that bucket and builds a dependency relationship: the bucket must be ready before versioning configuration is applied.

Resource references can access various attributes, such as IDs, ARNs, IP addresses, or hostnames. Exact attributes are defined by the provider. Reference the right attributes according to provider documentation rather than assuming all resource types share the same attribute set.

### Referencing Data Sources

Data sources (`data`) read information about existing resources or data that the current configuration does not directly create. They can retrieve account details, regions, existing networks, images, or resources managed elsewhere.

```hcl
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  deployment_label = "${data.aws_caller_identity.current.account_id}-${data.aws_region.current.name}"
}
```

References `data.aws_caller_identity.current.account_id` and `data.aws_region.current.name` use results provided by data sources. Using a data source does not mean Terraform owns the lifecycle of the queried resource. Modifying that resource requires an appropriate managed declaration and necessary permissions.

### Referencing Modules and Outputs

Child modules can expose values through `output`. Calling modules access those values using `module.<module_name>.<output_name>`.

Example of a network module exposing a network ID:

```hcl
# Inside network module
output "network_id" {
  description = "ID of the created network"
  value       = aws_vpc.main.id
}
```

The calling module uses the output:

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
}

module "application" {
  source     = "./modules/application"
  network_id = module.network.network_id
}
```

The reference `module.network.network_id` both passes data to the application module and expresses that the application module depends on results from the network module. Output interfaces should expose only the values needed by callers, avoiding coupling other modules to internal module structures.

### Referencing Elements in Collections

When resources are created using `count` or `for_each`, references must identify the exact instance.

With `count`, Terraform creates instances indexed starting at `0`:

```hcl
resource "example_instance" "web" {
  count = var.web_instance_count
  name  = "web-${count.index}"
}

output "web_instance_ids" {
  value = example_instance.web[*].id
}
```

With `for_each`, each instance is identified by a key:

```hcl
variable "subnet_cidrs" {
  type = map(string)
  default = {
    public_a  = "10.10.1.0/24"
    private_a = "10.10.2.0/24"
  }
}

resource "example_subnet" "this" {
  for_each   = var.subnet_cidrs
  name       = each.key
  cidr_block = each.value
}

output "private_subnet_id" {
  value = example_subnet.this["private_a"].id
}
```

`example_subnet.this["private_a"].id` accesses the specific subnet keyed by `private_a`. Choose stable and unique keys; changing a `for_each` key can cause Terraform to treat the old and new instances as two distinct managed addresses unless an appropriate address-move operation is performed.

## String Interpolation

String interpolation inserts the value of an expression into a string. In HCL, interpolated expressions are placed inside `${ ... }` within double-quoted strings.

```hcl
variable "project" {
  type    = string
  default = "inventory"
}

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  service_name = "${var.project}-${var.environment}-api"
}
```

With the example values above, `local.service_name` evaluates to `inventory-staging-api`.

When a value consists solely of a single reference or expression, use the expression directly without wrapping it in an interpolated string:

```hcl
resource "example_service" "api" {
  name        = local.service_name
  environment = var.environment
}
```

This preserves the proper data type. For example, `instance_count = var.instance_count` preserves the numeric value; writing `"${var.instance_count}"` produces a string. Do not convert numbers, booleans, or objects into strings if the target attribute expects the native type.

### Interpolation in Multiline Templates

Terraform supports template directives to control string content. `%{ if ... }` and `%{ for ... }` enable conditional content or looping over a collection.

```hcl
variable "enable_metrics" {
  type    = bool
  default = true
}

variable "allowed_cidrs" {
  type    = list(string)
  default = ["10.0.0.0/8", "192.168.0.0/16"]
}

locals {
  agent_config = <<-EOT
    [agent]
    %{ if var.enable_metrics ~}
    metrics = true
    %{ else ~}
    metrics = false
    %{ endif ~}

    [network]
    %{ for cidr in var.allowed_cidrs ~}
    allow = "${cidr}"
    %{ endfor ~}
  EOT
}
```

The `~` markers on either side of a directive strip extra whitespace or newlines adjacent to template boundaries. Templates are useful when generating plain-text content such as agent configs or initialization scripts. However, when generating structured JSON or YAML, prefer `jsonencode` or `yamlencode` to avoid quoting, special-character, and indentation errors.

### Literal Interpolation Characters

If the output needs to contain literal `${` or `%{` without Terraform interpreting them as template directives, escape them with `$${` and `%%{` respectively.

```hcl
locals {
  shell_example = "echo \"$${HOME}\""
}
```

In the resulting string, `$${HOME}` becomes `${HOME}`. This is useful when generating scripts where the shell expands environment variables at runtime. Distinguish between the phase when Terraform builds the string and the phase when the shell or application interprets it.

## Combining Expressions, Operators, and Functions

Expressions can combine operators and functions to transform, select, or validate data.

### Conditional Expressions

A conditional expression takes the form `condition ? true_value : false_value`.

```hcl
variable "environment" {
  type = string
}

locals {
  instance_count = var.environment == "prod" ? 3 : 1
  enable_backup  = var.environment == "prod" ? true : false
}
```

The results of both branches must have compatible types so Terraform can determine the type of the overall expression. Conditionals are commonly used to select settings per environment, though deeply nested conditionals should be avoided. When rules are complex, split them into multiple clearly named locals.

### Arithmetic, Comparison, and Logical Operators

HCL supports operators such as `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `>`, `>=`, `<`, `<=`, `&&`, `||`, and `!`.

```hcl
locals {
  total_nodes      = var.web_nodes + var.worker_nodes
  needs_large_pool = local.total_nodes >= 5
  enable_public_ip = var.environment != "prod" && var.allow_public_access
}
```

Logical expressions should reflect explainable policies. For instance, enabling a public IP should be governed by deployment requirements and security policies rather than a convenient condition without impact review.

### String and Collection Functions

Functions help normalize names, look up values, and transform collections. Common examples include:

```hcl
locals {
  normalized_name = lower(replace(var.project_name, "_", "-"))
  first_subnet    = element(var.subnet_ids, 0)
  unique_zones    = toset(var.availability_zones)
  zone_count      = length(local.unique_zones)
}
```

Functions have specific type rules and input preconditions. For instance, `element` requires a non-empty list; `toset` removes duplicate elements and does not preserve list ordering. Check data types and edge cases before use.

### `for` Expressions

`for` expressions transform a list, tuple, set, or map into a new collection. They fit cases such as building metadata maps, filtering elements, or transforming input data.

```hcl
variable "services" {
  type = map(object({
    port    = number
    enabled = bool
  }))
}

locals {
  enabled_service_ports = {
    for name, service in var.services : name => service.port
    if service.enabled
  }
}
```

`enabled_service_ports` contains only services with `enabled = true`, using service names as keys and ports as values. `for` syntax processes data under uniform rules instead of duplicating individual entries.

### `lookup`, `try`, and `coalesce`

Common functions for handling optional values include:

```hcl
locals {
  service_tier = lookup(var.service_tiers, var.environment, "standard")
  display_name = coalesce(var.display_name, var.project_name)
  safe_zone = try(var.network_settings.zone, "default-zone")
}
```

- `lookup(map, key, default)` returns the value for a key or the default value if the key does not exist.
- `coalesce(...)` returns the first argument that is not `null` or an empty string.
- `try(...)` returns the first expression that evaluates without error.

These functions must be used intentionally. `try` can mask structural errors if used to replace any failure with a generic fallback. Use it for expected optional data while validating inputs so critical configuration errors are still caught.

## `null` Values, Data Types, and Unknown Values

`null` represents the absence of a value. In many resource attributes, Terraform treats `null` similarly to omitting the attribute so the provider applies its default value or behavior. Final behavior still depends on the provider and attribute schema.

```hcl
variable "custom_description" {
  type    = string
  default = null
}

resource "example_service" "api" {
  name        = local.service_name
  description = var.custom_description
}
```

If a user does not pass `custom_description`, the attribute may be treated as unset. This differs from an empty string `""`, which is a present string value and can carry its own meaning.

Terraform can also encounter unknown values at plan time (typically displayed as `(known after apply)`). For example, the ID of a newly created network does not exist before applying. Expressions referencing that ID remain valid; Terraform knows which resource will supply the value and defers evaluation to the appropriate stage.

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr
}
```

In this example, `aws_vpc.main.id` may be unknown during `plan`, yet the reference still establishes the dependency relationship. Unknown values differ from `null`: `null` is an intentional absence of value, whereas an unknown value will be determined after dependent resources or data resolve.

## References Build the Dependency Graph

Terraform builds a dependency graph from references between resources and configuration components. When resource B uses an attribute of resource A, Terraform understands that A must be processed before B during creation. During destruction, the order is typically reversed to preserve dependency integrity.

```hcl
resource "aws_security_group" "web" {
  name   = "${var.project_name}-web"
  vpc_id = aws_vpc.main.id
}

resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.web.id]
}
```

From the references `aws_vpc.main.id`, `aws_subnet.public.id`, and `aws_security_group.web.id`, Terraform infers the required relationships. The configuration author does not have to manually sort resource creation commands into a fixed list.

### Implicit Dependencies and `depends_on`

Implicit dependencies arise when an expression directly references another component's value. In some cases, an operational relationship exists without any attribute needing to be referenced. For instance, a service may require an IAM policy attachment to finish before the service is invoked, even though the service configuration does not directly use an attribute of the policy attachment.

In such cases, an explicit dependency can be declared using `depends_on`:

```hcl
resource "example_service" "api" {
  name = local.service_name

  depends_on = [
    example_iam_policy_attachment.api_access
  ]
}
```

Use `depends_on` only when a real dependency exists that Terraform cannot infer from data references. Adding overly broad dependencies can reduce parallel planning and execution and make the graph harder to understand. Direct references usually express both the needed data and the dependency relationship, so they should be preferred when applicable.

### Avoiding Circular References

Circular references occur when A needs B to finish while B simultaneously needs A. For instance, two resources each requiring an attribute produced by the other can form a cycle in the dependency graph. Terraform cannot find a valid order to apply a cycle.

When encountering a cycle error, review the data model and resource boundaries. You may need to extract a shared value into a variable or local, create an independent foundational resource, or split deployment into steps with clear interfaces. Do not attempt to work around cycles by adding more `depends_on` declarations, as that does not remove the underlying cycle.

## Practices for Writing Readable and Safe Expressions

Expressions are part of the configuration contract. Clear style helps others understand where values originate, which rules derive them, and which resources are affected by input changes.

### Use Meaningful Names and Group Shared Rules

Prefer `local.name_prefix`, `local.private_subnet_ids`, or `local.enable_backup` over overly generic names like `local.value1`. When a long expression is reused multiple times, extract it into a local with a descriptive name. Avoid creating locals merely to rename a simple reference if it does not improve readability.

### Preserve Native Data Types

Do not interpolate every value into a string. Numeric attributes should receive numbers; boolean attributes should receive `true` or `false`; lists and maps should be passed as collections. Preserving types helps Terraform validate configurations early and reduces unnecessary conversions.

### Validate Inputs and Boundary Conditions

Input variables should declare `type`, `description`, and validation when rules are clear. For example:

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

Validation prevents out-of-range values from propagating deep into expressions and resource names. More complex checks can use variable validation, preconditions, or postconditions depending on where guarantees are needed.

### Do Not Let Expressions Leak Secrets

Do not concatenate tokens, passwords, or access keys into resource names, tags, logs, or template strings. `sensitive = true` limits display in outputs, yet sensitive data may still be stored in state depending on how providers and Terraform handle it. Supply secrets from a secrets manager, restrict read access to state, and avoid printing secret values in outputs or error messages.

### Prefer Data Structures for Structured Content

When generating JSON, use `jsonencode` with objects or maps instead of manual string concatenation:

```hcl
locals {
  application_settings = {
    environment = var.environment
    log_level   = var.environment == "prod" ? "warn" : "debug"
    features = {
      metrics = true
      tracing = var.enable_tracing
    }
  }

  application_settings_json = jsonencode(local.application_settings)
}
```

Terraform handles string escaping and JSON type representation. This approach is easier to maintain when structures have many fields or values contain special characters.

### Validate Expressions in the Workflow

Before applying changes, run project-appropriate verification steps, such as:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan
```

`fmt` checks formatting; `validate` checks structure and configuration validity within initialized providers/modules; `plan` shows which resources Terraform intends to create, update, or destroy. Plans must be reviewed to confirm that references, derived values, and change scope match intent. Do not treat successful command execution as the sole proof that a configuration meets operational or security requirements.

## Combined Example

The following example combines variables, locals, interpolation, conditionals, resource references, and outputs in a small configuration:

```hcl
variable "project_name" {
  type    = string
  default = "catalog"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
  web_count   = var.environment == "prod" ? 3 : 1

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-vpc"
  })
}

resource "aws_subnet" "web" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"

  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-web-subnet"
  })
}

output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "ID of the web subnet"
  value       = aws_subnet.web.id
}
```

In this example, `local.name_prefix` produces a consistent naming prefix; a conditional expression selects instance count by environment; `merge` combines common tags with resource-specific names; `aws_vpc.main.id` is passed to the subnet and establishes a dependency; outputs expose IDs for callers or downstream steps. The `aws_vpc` and `aws_subnet` resources are AWS provider examples, so CIDRs, regions, resource types, and deployment constraints must be tailored to the actual architecture.

When changing `environment` from `dev` to `prod`, related expressions are re-evaluated: resource names update according to the prefix and `web_count` switches to the production value. Terraform compares the new configuration against state and actual infrastructure to produce a change plan. Operators must inspect the plan because renaming or changing certain attributes can lead to resource replacement, affecting data or causing downtime.

## Summary of How to Read an IaC Expression

When encountering an attribute defined by an expression, trace three questions:

1. **Where do the input values come from?** Is it a variable, local, data source, resource, module output, or literal value?
2. **How is the value transformed?** Are string interpolation, operators, conditionals, functions, or `for` expressions involved?
3. **What effect does the reference create?** Does it merely pass data, establish a dependency relationship, or expand change scope to another resource?

Understanding data origins, transformation logic, and dependency relationships lets authors better predict configuration outcomes. This forms the foundation for organizing reusable IaC code, accurately reviewing change plans, and safely integrating checks into CI/CD.
