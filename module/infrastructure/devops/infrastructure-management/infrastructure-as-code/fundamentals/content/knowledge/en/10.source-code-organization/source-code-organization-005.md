# Naming Conventions for Resources, Variables, Outputs, and Shared Components

Infrastructure as Code (IaC) is often read and modified by many people throughout the lifecycle of infrastructure. When resource, variable, output, and module names do not follow consistent conventions, readers struggle to understand the configuration's purpose, easily pass the wrong data, and have difficulty recognizing the impact of a change. Good naming conventions make code easy to search, easy to review, and reusable across environments.

In the `DEVOPS_IAC_FUNDAMENTALS` module, source code organization needs to support describing desired infrastructure state, managing dependencies and state, reviewing change plans, and integrating safely with CI/CD. This article uses Terraform/HCL as concrete examples; when using other tools, apply the same principles while following the syntax and naming constraints of the target tool, provider, or platform.

## 1. Naming Principles

A good name should indicate **what the object is**, **its role**, and when necessary, **the scope it belongs to**. Names must be consistent across the entire repository and readable in code reviews, logs, plans, and pipeline notifications.

Core principles:

1. **Meaningful:** use words that express function or role, such as `private_subnet`, `app_server`, `database_endpoint`.
2. **Consistent:** pick one casing style and apply it to the same identifier type throughout the module.
3. **Concise enough:** avoid overly long names, yet do not abbreviate to the point that only the author understands.
4. **Contextual:** when a name only makes sense within a broader scope, add an identifying component such as `app`, `network`, `logging`, or `production` at the appropriate layer.
5. **Stable:** avoid renaming logical identifiers frequently because resource addresses may be tied to state.
6. **Free of secrets or personal data:** resource names can appear in logs, state, plans, and management consoles.
7. **Respect platform limits:** display names sent to the cloud may have length, character, uniqueness, and casing constraints.

There is no need to apply a single naming pattern to every identifier type. Variable names, resource names in code, module names, and physical resource names in the cloud serve different purposes.

## 2. Distinguishing Logical Names from Actual Resource Names

In Terraform, a resource declaration has the general form:

```hcl
resource "<resource_type>" "<local_name>" {
  # arguments
}
```

- `resource_type` identifies the resource type provided by the provider.
- `local_name` is the logical name within the module, used for references in configuration and forming part of the resource address in state.
- Attributes such as `name`, `display_name`, or `hostname` (depending on schema) can determine the physical name displayed or required by the platform.

Example:

```hcl
resource "example_network" "application" {
  name       = "acme-prod-app-network"
  cidr_block = "10.90.0.0/16"
}
```

Here, `application` is the logical name in code; `acme-prod-app-network` is the physical name sent to the provider via the `name` attribute. The logical name can stay short and stable inside the module, while the physical name can carry organization, environment, or region information per platform rules.

Do not assume the logical name must match the physical name. A resource can be referenced by the logical name `application` even when the physical name varies by environment. Separating these two naming layers helps reuse modules and reduces address changes in state.

## 3. Resource and Data Source Naming Conventions

With Terraform, logical names of resources and data sources should use `snake_case` (lowercase, words separated by underscores). Choose nouns or noun phrases describing the object's role.

Example:

```hcl
resource "example_network" "main" {
  name = "shared-network"
}

resource "example_subnet" "private_app" {
  name       = "private-app-subnet"
  network_id = example_network.main.id
}

resource "example_server" "api" {
  name      = "api-server"
  subnet_id = example_subnet.private_app.id
}

data "example_image" "approved_linux" {
  most_recent = true
}
```

The names `main`, `private_app`, `api`, and `approved_linux` express their roles within the module. When reading a reference like `example_subnet.private_app.id`, readers immediately understand which subnet the server uses.

### Name by Role, Not by Declaration Order

Avoid names like `resource1`, `resource2`, `server_new`, or `network_final`. They do not state the role and quickly lose meaning as configurations evolve.

| Hard-to-Understand Name | Clearer Name | Reason |
|---|---|---|
| `server1` | `api` or `worker` | States the server's role |
| `subnet2` | `private_app` | States the subnet's type and purpose |
| `sg_new` | `application_ingress` | States the rule group's function |
| `image_latest` | `approved_linux` | States the meaning of image selection, not tied to a point in time |
| `resource_final` | `application_database` | Avoids temporary names or names tied to edit history |

### Stable Logical Names Because of State

A resource address in Terraform is formed from the resource type, logical name, and potentially a `count` index or `for_each` key. Changing the logical name can cause Terraform to treat the old address as removed and the new address as a different resource, thereby proposing destroy/create unless state move instructions are provided.

If a resource must be renamed, consider the `moved` block mechanism or state migration commands suited to your tool version and team workflow. Do not rename resources en masse purely for code aesthetics without evaluating the impact on state.

## 4. Input Variable Naming Conventions

Variable names should express the data the caller needs to supply. With Terraform, `snake_case` is the standard convention and aligns with logical resource names.

Example:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "instance_count" {
  description = "Number of application servers"
  type        = number
  default     = 2
}

variable "enable_public_endpoint" {
  description = "Allow creating a public endpoint"
  type        = bool
  default     = false
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks of private subnets"
  type        = map(string)
}
```

Helpful guidelines:

- Use nouns for data: `environment`, `region`, `instance_type`, `subnet_cidrs`.
- Use `enable_` or `use_` prefixes for Boolean variables when it clarifies meaning: `enable_monitoring`, `use_private_endpoint`.
- Include units in the name when numeric values might be ambiguous: `retention_days`, `disk_size_gib`, `timeout_seconds`.
- Use singular for a single value and plural for collections: `subnet_id`, `subnet_ids`.
- Avoid overly generic names like `value`, `config`, or `setting` without extra context.
- Add appropriate `description`, `type`, `default`, and `validation` blocks so the name does not have to carry all meaning alone.

Boolean variable names should read like a question or state. For instance, `enable_deletion_protection` is clearer than `deletion_protection_flag` when the variable toggles a feature.

## 5. Naming Conventions for Locals and Intermediate Expressions

`locals` are used to name computed or shared values within a module. Local names should express the result or purpose, not merely describe how it is calculated.

```hcl
locals {
  common_tags = {
    environment = var.environment
    managed_by  = "terraform"
    service     = "payments"
  }

  application_name     = "${var.environment}-payments"
  private_subnet_count = length(var.private_subnet_cidrs)
}
```

The names `common_tags`, `application_name`, and `private_subnet_count` help readers see where values are used. For complex expressions, split them into locals named after each intermediate meaning to avoid repeating logic or creating a hard-to-verify expression.

Do not create a local just to alias a simple expression if the new name adds no meaning. Likewise, do not share a single local for values with different lifecycles or purposes simply because they happen to have the same value at the moment.

## 6. Output Naming Conventions

Outputs are the public interface of a module. Output names must clearly state the returned value and remain stable so calling modules or pipelines can rely on them.

```hcl
output "network_id" {
  description = "ID of the created network"
  value       = example_network.main.id
}

output "private_subnet_ids" {
  description = "Mapping of subnet names to IDs"
  value = {
    for name, subnet in example_subnet.private : name => subnet.id
  }
}

output "application_endpoint" {
  description = "DNS endpoint of the application"
  value       = example_load_balancer.application.dns_name
}
```

Output naming rules:

- Use suffixes like `_id`, `_ids`, `_arn`, `_url`, `_endpoint`, `_name`, or units matching the actual data.
- Keep singular/plural consistent with the data type.
- If an output is a map, describe the meaning of keys and values in `description`.
- Do not export unnecessary internal data just so callers can access every attribute.
- Treat outputs as a module contract; renaming or changing types can break calling configurations.

Do not use names like `result`, `output1`, or `data` when you can accurately name them `network_id` or `application_endpoint`.

## 7. Naming Conventions for Modules and Shared Components

Modules should be named after the responsibility or capability they provide, such as `network`, `compute`, `database`, `monitoring`, or `iam`. Avoid names tied to a specific one-off deployment like `project_a_prod_final` if the module is designed for reuse.

A reference directory structure:

```text
infrastructure/
  environments/
    development/
      main.tf
      terraform.tfvars
    production/
      main.tf
      terraform.tfvars
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    compute/
      main.tf
      variables.tf
      outputs.tf
    monitoring/
      main.tf
      variables.tf
      outputs.tf
```

This is one reference organization. You can choose a different structure based on your team's scale and state boundaries. What matters is clear module boundaries, a focused responsibility per module, and an intentional input/output interface.

### Which Components Should Be Shared?

A group of resources can be packaged into a module or shared component when it:

- is reused across multiple environments or applications;
- has an independent responsibility and a stable input/output interface;
- needs to enforce the same security, tagging, or configuration standard;
- can be tested and version-released independently.

For example, a `network` module can create networks and subnets; a `compute` module receives subnet IDs and instance configurations; a `monitoring` module receives service details to create dashboards or alerts.

Do not extract modules just to reduce line count in a file. Overly small modules can create excessive variable-passing layers, inter-module dependencies, and difficulty tracking state. A shared component should carry a meaningful responsibility, not merely wrap a single simple resource.

### Module Names and Versioning

Module directory names should be short, lowercase, and functional. When a module is shared across multiple repositories, clear versioning and source reference rules are needed. Semantic versioning can be used for modules released as artifacts; breaking changes to input/output interfaces should be evaluated as compatibility changes.

For local modules, referencing by relative path makes code easy to move within the repository:

```hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  cidr_block  = var.network_cidr
}
```

The `module "network"` block name is the logical identifier in the calling configuration. The directory name `modules/network` indicates the module's function. The two names should align so readers can easily trace data flow.

## 8. Physical Naming Conventions on Infrastructure Platforms

Physical names are typically sent to the cloud or platform API. Exact rules depend on resource type: some resources require globally unique names, some only require uniqueness within a region or account, and some allow uppercase letters, hyphens, or underscores.

A physical naming pattern can include:

```text
<organization>-<environment>-<service>-<role>-<region>
```

Examples:

```text
acme-prod-payments-api-ap-southeast
acme-dev-platform-private-network
acme-staging-orders-worker
```

Not every resource needs all segments. If names have length limits, prioritize segments aiding identification and operations, and use tags/labels to store extra metadata. Do not embed secrets, personal email addresses, or sensitive data in names.

### Separating Names from Metadata

Physical names should serve quick identification; metadata should be expressed via tags/labels if the platform supports them.

```hcl
locals {
  common_tags = {
    environment = var.environment
    service     = "payments"
    owner_team  = "platform"
    managed_by  = "terraform"
  }
}

resource "example_server" "api" {
  name = "acme-${var.environment}-payments-api"
  tags = local.common_tags
}
```

Tags assist with querying, cost allocation, inventory, and policy enforcement. Standardize key casing, allowed values, and mandatory tags; avoid using tags as a substitute for access control if the platform does not design tags as a security mechanism.

## 9. File Naming and Configuration Grouping Conventions

Filenames should reflect content types so readers find them quickly. With Terraform, `.tf` files in the same directory belong to the same module; splitting files primarily aids organization and readability and does not create independent execution boundaries.

A common split:

| File | Typical Content |
|---|---|
| `versions.tf` | Terraform and provider version constraints |
| `providers.tf` | Provider configurations and aliases if needed |
| `main.tf` | Main resources or configuration entry point |
| `variables.tf` | Input variable declarations |
| `locals.tf` | Intermediate values and shared rules |
| `data.tf` | Data sources |
| `outputs.tf` | Output interface |
| `network.tf`, `compute.tf` | Can be used when modules grow large and resources need grouping by function |

There is no need to create every file if the module is small. As resource counts grow, split by capability or functional domain rather than arbitrarily by line count. Avoid creating multiple files with vague names like `misc.tf`, `stuff.tf`, or `final2.tf`.

## 10. Provider, Module, and Dependency Conventions

Provider aliases should describe the purpose or region/account used to avoid confusion when a configuration works with multiple provider instances.

```hcl
provider "example" {
  region = var.primary_region
}

provider "example" {
  alias  = "secondary"
  region = var.secondary_region
}
```

When passing providers into child modules, use clear alias names matching the declared configuration. Do not use ambiguous aliases like `p1` or `p2` unless their roles are explained elsewhere.

For dependencies:

- Declare provider/module sources explicitly.
- Set intentional version constraints and use lock files when supported by the tool.
- Avoid referencing modules by moving branches or floating versions when reproducibility is needed.
- Keep `for_each` keys stable and business-meaningful.
- Do not use names containing randomly changing data as logical identifiers unnecessarily.

Good naming conventions do not replace dependency pinning. Clear names help identify components; locked versions verify exactly which components were used.

## 11. Combined Example of Consistent Conventions

The following example combines variable, local, resource, module, and output names in a unified style:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "network_cidr" {
  description = "CIDR of the application network"
  type        = string
}

variable "private_subnets" {
  description = "Private subnets by logical name"
  type = map(object({
    cidr_block = string
    zone       = string
  }))
}

locals {
  service_name = "payments"

  common_tags = {
    environment = var.environment
    service     = local.service_name
    managed_by  = "terraform"
  }
}

resource "example_network" "main" {
  name       = "acme-${var.environment}-${local.service_name}-network"
  cidr_block = var.network_cidr
  tags       = local.common_tags
}

resource "example_subnet" "private" {
  for_each = var.private_subnets

  name       = "acme-${var.environment}-${each.key}"
  network_id = example_network.main.id
  cidr_block = each.value.cidr_block
  zone       = each.value.zone
  tags       = local.common_tags
}

output "network_id" {
  description = "Application network ID"
  value       = example_network.main.id
}

output "private_subnet_ids" {
  description = "Mapping of private subnet names to IDs"
  value = {
    for name, subnet in example_subnet.private : name => subnet.id
  }
}
```

In this example, logical resource names are short and stable; physical names are composed from environment and service; variables explicitly specify types; locals group shared metadata; outputs publish exactly the data needed by other modules. Map keys preserve each subnet's identity across updates.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using names like `resource1`, `temp`, `final` | Readers cannot tell the role and struggle to find them in plans | Name by function such as `application`, `private_app`, `database` |
| Mixing casing styles within the same identifier class | Hard to predict and search names | Choose `snake_case` for HCL identifiers and a dedicated convention for physical names |
| Conflating logical names with physical names | Cloud renames can trigger state address changes | Separate local names and physical name attributes |
| Renaming resources arbitrarily | Tools may propose destroy/create | Evaluate state migration and use appropriate moved mechanisms |
| Using generic output names like `result` | Calling modules struggle to understand received data | Name after the data such as `network_id`, `application_endpoint` |
| Making shared modules too small or too broad | Increases dependencies or makes interfaces unwieldy | Split by meaningful responsibilities and lifecycles |
| Stuffing too much metadata into long physical names | May exceed platform name limits | Keep names short, move extra metadata to tags/labels |
| Using unstable `for_each` keys | Resource addresses change between runs | Use stable logical keys without random values |
| Omitting descriptions on variables and outputs | Callers do not know requirements or data meaning | Add `description`, `type`, validation, and output descriptions |

## 13. Process for Adopting Conventions in a Team

To sustain naming conventions, teams can follow this sequence:

1. Identify identifier categories to standardize: resources, data sources, variables, locals, outputs, modules, files, provider aliases, and physical names.
2. Choose rules for casing, separators, prefixes/suffixes, and unit representation.
3. Write good/bad examples and save the conventions in repository developer documentation.
4. Apply conventions to new modules; for existing code, prioritize changes with clear benefits and assess state impact.
5. Use formatters, linters, or policy checks to detect deviations that can be verified automatically.
6. Review input/output names as part of the module contract, checking impact on calling modules.
7. When releasing shared modules, manage versions and record compatibility changes.

Do not rename things purely for cosmetic consistency if the change disrupts resource addresses or breaks active interfaces. Every identifier change must be evaluated alongside plans, state, and affected consumers.

## 14. Self-Check

For an IaC module deploying a private network, API servers, and a database, answer:

- Which logical names distinguish the network, subnets, API server, and database?
- Do physical names need to include environment, service, or region? What are the platform limits?
- Do input variables express data type, units, and purpose?
- Which outputs form the required contract for calling modules?
- Which shared values belong in `locals` or a separate module?
- If renaming a resource already in state, how must its address be migrated?
- Which conventions can be checked automatically by formatters, linters, or code review?

When naming conventions for resources, variables, outputs, and shared components are unified, teams can read change plans faster, reduce module wiring errors, and maintain stable IaC configurations across multiple environments.
