# Local Values for Naming and Avoiding Repeated Expressions

In Terraform, when multiple resources share a naming convention, a set of labels, or an expression computed from input variables, rewriting the expression in every place creates verbose and inconsistent configurations. **Local values** allow naming expressions used internally within a module so they can be reused, read more easily, and changed in one place.

Local values do not create new resources. They are values computed from HCL expressions and can reference input variables, data read from providers, resource attributes, child module outputs, and other local values. To use a value, reference it via the **local.** prefix. This is a useful way to organize code when building IaC with many resources that require consistent naming conventions.

## 1. What are local values?

A local value is an author-defined name for an expression scoped to the current module. These values are declared inside a **locals** block.

Example:

~~~hcl
variable "project_name" {
  type        = string
  description = "Project name"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
}

locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)
}
~~~

Once declared, the value can be referenced via:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.name_prefix)
}
~~~

In this example, the expression building the name prefix is defined once and used in the resource. If the naming rule changes, you only need to update the corresponding local value, and all references receive the new value during the next configuration evaluation.

One locals block can contain multiple local values:

~~~hcl
locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)
  log_bucket  = format("%s-logs", local.name_prefix)
  app_bucket  = format("%s-app", local.name_prefix)
}
~~~

Multiple locals blocks can be declared in the same module to group values by purpose. However, each local name can only be declared once within that module; you cannot redefine the same name in another locals block.

## 2. Why use local values?

Local values address three common needs in IaC code:

**Avoid repeating expressions.** When multiple resources need the same name prefix, tag set, or string transformation, you only declare the expression once.

**Clarify intent.** A long expression can be hard to understand when placed directly inside a resource attribute. Assigning it to a meaningful name lets readers grasp its purpose without parsing every function call repeatedly.

**Keep rules consistent.** Resources referencing the same local value share the exact same calculation. When updating a rule, changing it in one place lowers the risk of missing a spot.

For example, if a group of resources needs the same set of tags:

~~~hcl
locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
    Owner       = var.owner
  }
}

resource "aws_instance" "app" {
  # Other attributes omitted
  tags = merge(local.common_tags, {
    Name = format("%s-%s-app", var.project_name, var.environment)
    Tier = "application"
  })
}

resource "aws_s3_bucket" "logs" {
  # Other attributes omitted
  bucket = format("%s-%s-logs", var.project_name, var.environment)
  tags   = local.common_tags
}
~~~

The shared tag group lives in one place. Individual resources can add their own tags using the merge function. With merge, later maps override duplicate keys from earlier maps; therefore, argument order determines the final value when keys overlap.

## 3. Syntax and referencing

Basic syntax:

~~~hcl
locals {
  local_name = expression
  another    = another_expression
}
~~~

Where:

- **local_name** is an author-chosen name following the module's naming convention.
- **expression** is a Terraform expression, such as a string, number, boolean, list, map, object, operation, or function call.
- Values are referenced via **local.local_name**.

Examples with various data types:

~~~hcl
locals {
  app_port       = 8080
  enable_metrics = true
  allowed_ports  = [80, 443, 8080]

  labels = {
    service = "web"
    layer   = "frontend"
  }
}
~~~

Corresponding references:

~~~hcl
resource "example_service" "web" {
  port            = local.app_port
  metrics_enabled = local.enable_metrics
  allowed_ports   = local.allowed_ports
  labels          = local.labels
}
~~~

Local value names should reflect the role of the data. For example, **name_prefix**, **common_tags**, **private_subnet_ids**, or **is_production** are more meaningful than generic names like **value1**, **temp**, or **data**.

Local values apply only inside the module where they are declared. A child module cannot directly reference a parent module's local values, and a parent module cannot access local values inside a child module. To pass data across module boundaries, use input variables and outputs.

## 4. Using local values to standardize resource naming

Resource names are often assembled from project name, environment, region, and role. If each resource concatenates strings independently, names can become inconsistent or omit components.

You can define local values for each part of the naming convention:

~~~hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "region" {
  type = string
}

locals {
  project_slug = lower(replace(var.project_name, " ", "-"))
  name_prefix  = join("-", [
    local.project_slug,
    var.environment,
    var.region
  ])

  resource_names = {
    network = format("%s-network", local.name_prefix)
    app     = format("%s-app", local.name_prefix)
    logs    = format("%s-logs", local.name_prefix)
  }
}
~~~

The standardized names can then be used:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = local.resource_names.network
  }
}

resource "aws_s3_bucket" "logs" {
  bucket = local.resource_names.logs
}
~~~

In this example:

- project_slug normalizes the project name by lowercasing it and replacing spaces with hyphens.
- name_prefix joins project name, environment, and region.
- resource_names groups resource names by role for clear referencing.

Be sure to check naming limits for each cloud service. Some services require globally unique names, allow only certain characters, or enforce length limits. Local values help apply a shared rule, though they do not automatically guarantee that the generated name is valid for every resource type.

## 5. Using local values to avoid repeating tags

Tags are commonly used to categorize resources, track costs, identify owners, and enforce policies. A shared set of tags can be placed in a local value.

~~~hcl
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
  default_tags = {
    Project     = var.project_name
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "terraform"
  }

  resource_tags = merge(local.default_tags, var.extra_tags)
}
~~~

Multiple resources can then use the same tag set:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = merge(local.resource_tags, {
    Name = format("%s-%s-app", var.project_name, var.environment)
    Tier = "application"
  })
}

resource "aws_s3_bucket" "logs" {
  bucket = format("%s-%s-logs", var.project_name, var.environment)
  tags   = merge(local.resource_tags, {
    Name = format("%s-%s-logs", var.project_name, var.environment)
    Tier = "logging"
  })
}
~~~

Here, local.resource_tags supplies common tags; each resource adds Name and Tier. Because maps later in merge have higher precedence, Name or Tier values in the resource-specific map override duplicate keys if any exist.

If the organization mandates that required tags must not be overridden, choose the merge order accordingly or enforce it with policy as code. Simply calling merge does not mean mandatory tags are protected.

## 6. Using local values with conditionals and expressions

Local values can contain conditional expressions, transformation functions, and calculations. This consolidates shared logic under a meaningful name.

Example selecting configuration by environment:

~~~hcl
variable "environment" {
  type = string
}

variable "production_instance_type" {
  type = string
}

variable "nonproduction_instance_type" {
  type = string
}

locals {
  is_production = var.environment == "prod"

  selected_instance_type = local.is_production ? var.production_instance_type : var.nonproduction_instance_type
}
~~~

Resources can reference the selected value:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = local.selected_instance_type
}
~~~

Conditional expressions keep selection rules in one place. However, do not rely on an unvalidated environment string to decide sensitive settings. Input variables should have validation to restrict allowed values, especially when they affect permissions, deployment regions, or production configuration.

Local values also support for expressions to transform data:

~~~hcl
variable "subnet_cidrs" {
  type = map(string)
}

locals {
  subnet_definitions = {
    for subnet_name, cidr in var.subnet_cidrs :
    subnet_name => {
      name       = format("%s-%s", local.name_prefix, subnet_name)
      cidr_block = cidr
    }
  }
}
~~~

Here, each element in the input map is transformed into an object containing name and CIDR. Multiple resources or modules can consume the normalized structure without duplicating the same transformation expression.

## 7. Local values can depend on resources and data

A local value is not limited to input variables. It can also reference data sources, resource attributes, child module outputs, and other local values.

For example, retrieving the DNS name from a load balancer and assembling an internal URL:

~~~hcl
data "aws_region" "current" {}

resource "aws_lb" "app" {
  name               = format("%s-lb", local.name_prefix)
  internal           = true
  load_balancer_type = "application"
  subnets            = var.private_subnet_ids
}

locals {
  application_endpoint = format("https://%s", aws_lb.app.dns_name)
  deployment_region    = data.aws_region.current.name
}
~~~

The local application_endpoint depends on the load balancer's dns_name attribute. Terraform infers the dependency from the expression reference and orders execution appropriately.

Some values cannot be known during plan because they depend on results returned by the provider during apply. In such cases, Terraform represents them as unknown values until sufficient data is available. Do not assume every local value can be printed or used in upfront conditional decisions.

## 8. Distinguishing locals, input variables, and outputs

These three mechanisms all name or pass data, yet serve distinct roles.

| Mechanism | Role | Who provides or consumes it? | Scope |
|---|---|---|---|
| Input variable | Receives configuration from outside the module | Module caller, tfvars file, CLI, or environment per Terraform rules | Module input |
| Local value | Names expressions and computed data for internal use | Code within the current module | Module-internal |
| Output value | Exposes a value for external modules or operators to use | Parent module, pipeline, or Terraform user | Module output interface |

Combined example:

~~~hcl
variable "environment" {
  type = string
}

variable "project_name" {
  type = string
}

locals {
  resource_prefix = format("%s-%s", var.project_name, var.environment)
}

resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.resource_prefix)
}

output "logs_bucket_name" {
  description = "Name of the logging bucket"
  value       = aws_s3_bucket.logs.bucket
}
~~~

Input variables accept the project name and environment from outside. The local value combines both inputs into an internal prefix. The output exposes the actual bucket name to the parent module or pipeline.

Do not use a local value in place of an input variable when a value needs to be configured by the module caller. Conversely, do not create excessive input variables just to pass intermediate expressions that the module can derive from existing inputs.

## 9. Local values and module boundaries

Local values are not automatically shared between modules. Each module has its own scope to preserve encapsulation.

Example:

~~~hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  project     = var.project_name
}

module "application" {
  source          = "./modules/application"
  environment     = var.environment
  network_id      = module.network.vpc_id
  private_subnets = module.network.private_subnet_ids
}
~~~

The network module can define its own local values to name the VPC and subnets. The application module can define its own local values to name application resources. If both need to follow the same convention, you can:

- Pass the same input variables into each module.
- Encapsulate shared logic in a dedicated module or suitable data structure.
- Use outputs of an earlier module as inputs to the next module when a dependency exists.

Do not try to access another module's local values by guessing syntax. Only outputs form a module's public interface; local values remain internal implementation details.

## 10. Organizing maintainable local values

As a module grows, a locals block can accumulate many expressions. Group values by purpose so readers can find rules quickly.

Example:

~~~hcl
locals {
  # Naming
  project_slug = lower(replace(var.project_name, " ", "-"))
  name_prefix  = format("%s-%s", local.project_slug, var.environment)

  # Tags
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  # Network
  private_subnet_ids = [
    for subnet in aws_subnet.private : subnet.id
  ]

  # Feature selection
  enable_backup = var.environment == "prod"
}
~~~

Helpful guidelines:

- Choose names that reflect purpose or business meaning.
- Put shared expressions in one place instead of duplicating them across resources.
- Group related values such as naming, tags, network, and feature flags.
- Keep expressions short enough for readers to understand; split complex expressions into clearly named intermediate steps.
- Add comments when intent is not fully conveyed by the name alone.
- Do not create a local merely to alias a simple variable unless it improves readability.
- Do not lump unrelated values into one large map just to reduce line count.
- Do not create deep chains of locals referencing one another when a direct expression is already clear.

You can declare multiple locals blocks across different HCL files within the same module. Terraform merges them within that module's scope. Local names must be unique within that scope, even when declared in separate files.

## 11. Limitations and common mistakes

**Confusing local values with input variables.** Local values are not an interface for callers to pass values into a module. If external configuration is needed, declare an input variable.

**Confusing local values with outputs.** Local values are not automatically exposed outside the module. If a parent module or pipeline needs a value, create an output.

**Declaring duplicate local names.** Locals blocks in the same module share a namespace. Declaring the same name in two places makes the configuration invalid.

**Creating circular references.** Local A referencing local B while local B references local A forms a dependency cycle. Terraform cannot determine evaluation order. Design expressions to flow in one direction and separate base values from derived values.

**Creating overly complex locals.** A local containing deeply nested transformations can be harder to inspect than the original expression. Split it into clearly named intermediate locals, or extract a module when the logic becomes a reusable component.

**Assuming local values are always known at plan time.** If a local references an attribute of a resource created in the same apply, its value can be unknown during plan. This is normal in Terraform's evaluation model.

**Putting secrets in locals and assuming they are safe.** Local values only name expressions; they are not a secret store. If a value originates from a secret, retrieve it through a proper secret management mechanism, limit where it is used, and avoid exposing it in outputs or logs. Sensitive values can still appear in state depending on how the provider and resource store data.

**Using locals to hide critical logic.** Local names do not replace expression checks. Rules governing permissions, encryption, networking, or production environments must be explicit and enforced via validation or policy as code.

## 12. Inspecting and debugging local values

When adding or modifying a local value, you can follow these steps:

1. Run terraform fmt to standardize HCL formatting.
2. Run terraform validate to check syntax and valid references in the configuration.
3. Use terraform console to test expressions and observe local values that can be evaluated in the current context.
4. Run terraform plan to see which resources are affected by expression changes.
5. Inspect the plan to verify whether renaming or re-tagging alters attributes, replaces resources, or triggers unexpected updates.

Example testing in the Terraform console:

~~~text
> local.name_prefix
"payments-staging-ap-southeast-1"

> local.resource_names.logs
"payments-staging-ap-southeast-1-logs"
~~~

Terraform console must be opened in the matching configuration directory and corresponding workspace/backend. An expression referencing attributes unknown until apply may display an unknown value or fail to fully evaluate in the console.

After changing a local value, inspect the plan rather than assuming it is a harmless refactor. If a local constructs a resource name, changing its result may cause Terraform to propose renaming or replacing the resource. If a local is used in tags, changing it may trigger bulk resource updates. Evaluate impact based on attribute type and provider behavior.

## 13. Summary

Local values name expressions for internal use within a Terraform module. They help avoid code duplication, clarify intent, and keep naming rules, tags, or derived data consistent. Reference them with the local. prefix and combine input variables, data sources, resource attributes, module outputs, and other local values.

Use input variables for external data passed into a module, local values for internal expressions, and outputs for data that must be exposed externally. Keep the local namespace unique, avoid circular references, avoid overly complex logic, and never treat locals as secret storage. Finally, run format, validate, and plan to confirm local changes do not trigger unintended resource updates or replacements.
