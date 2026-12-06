# Designing Clear Inputs and Outputs for Components

Infrastructure as Code (IaC) is often broken down into reusable components, such as a network module, an application compute module, or a database module. A component is truly reusable only when callers clearly understand what data to supply, what the component will do, and what results can be used after deployment.

Inputs and outputs form an **interface contract** between the component and its callers. Inputs define the decisions the caller must provide and the values that can use safe defaults. Outputs expose the information callers need to connect or coordinate with the component. If the contract is ambiguous, users must read the internal code, pass too many parameters, or depend on fragile implementation details.

Good design focuses on the component's purpose, data types, validation rules, default behavior, sensitive data, and output stability. This lesson uses Terraform to illustrate how to build clear interfaces for IaC components.

## 1. Reusable Components and the Interface Contract

In Terraform, a module is a collection of configuration files managed as a single unit. The root module is the configuration in the directory where Terraform is run; child modules are called from the root module or from another module.

A network module may be responsible for creating a VPC and subnets. An application module may create servers, attach them to subnets, and set tags. A database module may create a database, configure backups, and expose connection endpoints.

Callers do not need to know every internal detail of the module. They need to understand:

- **Purpose:** what need the module addresses and what lies outside its scope.
- **Required inputs:** what data must be supplied for the module to work properly.
- **Optional inputs:** which parameters have default values and what those defaults mean.
- **Constraints:** value ranges, units, formats, cross-field relationships, and platform limits.
- **Outputs:** what information is published and how to use it.
- **Lifecycle impact:** which resources the module owns and what may be created, updated, replaced, or deleted.

A good contract enables callers to use the module without relying on internal resource names, file layout, or step-by-step implementation details.

## 2. Defining Component Boundaries and Responsibilities

Before designing variables, determine which part of the infrastructure the module is responsible for. Clear boundaries prevent a module from becoming a dumping ground for unrelated capabilities.

For example, an `application` module can accept a subnet ID and server configuration from the caller, then create the application server group. The module does not necessarily have to create the VPC, subnets, database, DNS, and pipeline itself. Those components may have their own lifecycles and owners.

Questions to help define boundaries:

1. Does the component have one primary purpose describable in a single sentence?
2. Are the internal resources typically created, updated, and deleted together?
3. Can callers provide enough information through a small, stable interface?
4. Does the component depend on platform-specific services or policies?
5. Are any resources shared or in need of an independent lifecycle from the component?

If a module needs too many flags to toggle unrelated feature groups, its boundary may be too broad. If a module merely wraps a single resource without adding conventions, validation, or reuse value, an extra module layer may be unnecessary.

## 3. Designing Inputs Around Caller Needs

Inputs should express decisions that belong to the caller, while the module handles implementing details within its scope.

For example, an application server module might need:

| Input | Required or optional | Rationale |
|---|---|---|
| `environment` | Required | Identifies the environment and resource tags |
| `subnet_id` | Required | Specifies where servers are deployed |
| `ami_id` | Required | Selects an approved image |
| `instance_type` | Can have a default | Chooses a standard machine configuration |
| `instance_count` | Can have a default | Sets the number of instances |
| `common_tags` | Optional with an appropriate default | Adds tags per organizational policy |

Do not force callers to pass values that the module can derive consistently from other data, such as a resource name concatenated from environment and application name. Derived values like that belong in `locals`.

Conversely, do not guess high-impact decisions such as target account, region, subnet, production image, or encryption policy. Callers must provide them explicitly or the module must retrieve them from a well-defined, verified data source.

## 4. Using Specific Data Types and Meaningful Names

Variable names should clearly state their meaning; data types should reflect the structure the module expects. Avoid using `any` when a specific object or collection type can be defined.

Example input declarations for an application server group:

```hcl
variable "environment" {
  description = "Deployment environment, e.g., dev, staging, or prod"
  type        = string
  nullable    = false
}

variable "subnet_id" {
  description = "Subnet ID where application instances are placed"
  type        = string
  nullable    = false
}

variable "application" {
  description = "Configuration for application instance count and size"
  type = object({
    name          = string
    instance_type = string
    instance_count = number
  })
  nullable = false
}
```

Objects group fields that describe a single concept, keeping the interface from cluttering with scattered variables. However, do not bundle every system parameter into one huge, deeply nested object. Group only fields that share semantic meaning and lifecycle.

For a collection of identified resources, `map(object({...}))` is often appropriate when each element has a stable key. For example, mapping application groups by service name helps callers identify each item clearly and supports using `for_each` inside the module.

## 5. Specifying Defaults and Optional Fields

Defaults should be used when the module has a common, safe, and easily understood choice. Critical or environment-dependent decisions should be required explicitly.

Example:

```hcl
variable "instance_type" {
  description = "Default instance type for the application"
  type        = string
  default     = "t3.small"
}

variable "instance_count" {
  description = "Default number of application instances"
  type        = number
  default     = 2
}
```

For objects, Terraform supports optional attributes via `optional(...)`. The example below uses optional attributes with default values, supported since Terraform 1.3:

```hcl
variable "application" {
  type = object({
    name           = string
    instance_type  = optional(string, "t3.small")
    instance_count = optional(number, 2)
    monitoring     = optional(bool, true)
  })
}
```

Callers only need to supply `name`; the remaining fields receive default values if omitted or `null`, according to the semantics of optional attributes with defaults. Document these defaults clearly in the module description so users understand what the module will create.

Do not assign defaults to every field just to reduce parameter count. For instance, a module should not pick a production subnet on its own or disable encryption if the caller omits a value. Defaults should reflect agreed-upon policies and avoid creating risk when a caller overlooks a decision.

## 6. Validation and Helpful Error Messages

Data types verify the shape of a value; validation verifies whether the value is valid according to the module's requirements. For example, `instance_count` is a number, yet it should be bounded within a reasonable range.

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "instance_count" {
  description = "Number of application instances"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}
```

Good error messages should state the field name, the condition to satisfy, and, where appropriate, the allowed set of values. Avoid generic messages like “invalid input” that force callers to read the source code to find the cause.

In addition to variable validation, `precondition` or `postcondition` can be used when checking assumptions about resources or results. For example, a module can check that a subnet belongs to the expected network if the necessary data is available. Do not use validation as a replacement for actual checks by the provider or platform API.

## 7. Designing Outputs as a Public Contract

Outputs publish values that callers need after the module creates or reads resources. Common outputs include:

- Resource identifiers such as VPC ID, subnet ID, or security group ID.
- Endpoints, hostnames, or service addresses.
- Non-sensitive connection details required by other components.
- Computed attributes that callers should not reconstruct themselves.

Example:

```hcl
output "instance_ids" {
  description = "List of application instance IDs"
  value       = aws_instance.app[*].id
}

output "application_subnet_id" {
  description = "Subnet ID used by the application group"
  value       = var.subnet_id
}
```

Outputs are the public interface of a module. Callers should use `module.application.instance_ids` rather than directly referencing `aws_instance.app` inside the module. This allows authors to change internal implementation while preserving the output contract.

Do not expose an entire provider object when callers only need a few attributes. Providers may add or change attributes, causing users to depend on unstable details. Expose only needed values with clear names and durable semantics.

Output values may be unknown at plan time and determined only after resources are created. Callers should understand which outputs are known immediately, which depend on API responses, and which may intentionally be `null` by design.

## 8. Avoiding Exposing Secrets Through Outputs

Do not output passwords, private keys, tokens, or credentials merely for convenience in another module. Components that need secrets should retrieve them from a secret manager or a controlled secret-sharing mechanism.

If an output must carry a sensitive value, mark it with `sensitive = true`:

```hcl
output "database_connection_secret" {
  description = "Sensitive information granted to authorized components"
  value       = var.database_password
  sensitive   = true
}
```

Marking `sensitive` restricts how Terraform displays the value in terminal output, but does not remove the value from state or every plan file. Designers should evaluate whether a sensitive output is truly necessary while also securing the state backend, artifacts, and access permissions.

A better design is often to output a secret identifier or name, allowing the consuming component to read the secret value directly from the secret manager under its own permissions.

## 9. Composing Modules via Inputs and Outputs

Modules can be composed by passing the outputs of one module as inputs to another. For example, the network module creates a subnet and publishes its ID; the application module receives that ID to create servers.

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

module "application" {
  source      = "./modules/application"
  environment = var.environment
  subnet_id   = module.network.application_subnet_id

  application = {
    name           = "web"
    instance_type  = "t3.small"
    instance_count = 2
  }
}
```

The reference `module.network.application_subnet_id` establishes a link between the two modules and tells Terraform that the application module requires an output from the network module. This data relationship also helps determine execution order: network resources must be ready before the application resources that depend on them.

Do not pass outputs indirectly through multiple modules without reason. A long data chain makes it hard to trace the origin of a value and can introduce unnecessary coupling. Pass only the data that the consuming module needs.

## 10. Interface Stability and Compatibility

Reusable modules are often called across multiple repositories or environments. When the interface changes, the impact can spread to every usage site.

Different changes have different levels of impact:

| Change | Typical impact | Management approach |
|---|---|---|
| Adding an input with a safe default | Usually minimal impact on existing callers | Document and verify default behavior |
| Adding a required input | Existing callers must supply the value | Release with a migration guide or provide a suitable default |
| Renaming an input/output | Callers using the old name fail | Provide a transition period or release a major version |
| Changing a data type | Old values may no longer be valid | Audit all callers and provide clear migration steps |
| Removing or changing output semantics | Dependent modules may break | Preserve the old contract during a transition window if possible |
| Changing a default | Deployment behavior may change even if callers do not edit code | Evaluate plans across environments before releasing |

Use versioning for shared modules. Callers should pin a specific version or ref so module changes do not unexpectedly alter infrastructure. For modules distributed via a registry, Semantic Versioning can be applied: backward-compatible changes in minor/patch and contract-breaking changes in major, according to the team's release policy.

Variable names are not the only part of the contract. Units, value ranges, meaning of `null`, defaults, empty-list handling, and resource replacement behaviors are all part of the interface and should be documented clearly.

## 11. Testing the Input and Output Contract

A module may pass syntax validation yet still have an awkward interface or unexpected outputs. Both the contract and actual behavior must be tested.

Helpful testing layers:

1. **Static checks:** formatting, data types, validation rules, and module syntax.
2. **Valid cases:** providing required inputs and exercising default values.
3. **Invalid cases:** missing inputs, wrong types, out-of-range values, or malformed objects.
4. **Output checks:** names, types, contents, and sensitivity of published values.
5. **Composition checks:** calling the module using outputs/inputs from another module to verify contract integration.
6. **Compatibility checks:** running existing callers against the new module version and comparing change plans.
7. **Lifecycle checks:** verifying whether updates, replacements, and destroys stay within expected bounds.

Terraform supports testing configurations with `terraform test` in supported versions. Tests can supply input variables, check outputs, and verify conditions. In addition, pipelines can run `terraform fmt -check`, `terraform validate`, and generate plans in a test environment.

Good tests do more than prove a module can create resources. They prove callers can use the interface as documented and internal changes do not break public contracts.

## 12. Complete Example of an Application Module Interface

Suppose an application module creates a group of virtual machines in an existing subnet. The interface can be organized as follows:

```hcl
# variables.tf
variable "environment" {
  description = "Deployment environment"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "subnet_id" {
  description = "Target subnet ID"
  type        = string
  nullable    = false
}

variable "ami_id" {
  description = "Approved image ID"
  type        = string
  nullable    = false
}

variable "application" {
  description = "Application instance group configuration"
  type = object({
    name           = string
    instance_type  = optional(string, "t3.small")
    instance_count = optional(number, 2)
  })
  nullable = false

  validation {
    condition     = length(trimspace(var.application.name)) > 0
    error_message = "application.name must not be empty."
  }
}

# outputs.tf
output "instance_ids" {
  description = "Application instance IDs"
  value       = aws_instance.app[*].id
}

output "application_name" {
  description = "Logical name of the application"
  value       = var.application.name
}
```

This example focuses on the input and output contract; the `main.tf` file creating the resources is omitted. Callers supply the environment, subnet, image, and application name. Instance type and count have documented defaults. Outputs provide only instance IDs and the logical name without exposing the module's full internal structure.

In practice, the module also needs checks for count limits, platform naming rules, mandatory tags, access permissions, and security requirements. These conditions should be expressed via validation, policy, or pipeline checks depending on the constraint type.

## 13. Common Interface Design Mistakes

- **Too many scattered parameters:** callers must understand dozens of small variables without meaningful grouping. Related fields can be grouped into structured objects.
- **Using `any` for every input:** data is easy to pass, but it is hard to know what the module expects and errors often appear only at runtime.
- **Defaults hiding important decisions:** the module picks region, subnet, or security settings without the caller noticing.
- **Variable names lacking context:** `size`, `mode`, or `enabled` do not convey units or scope.
- **Overly broad outputs:** exposing all provider attributes couples callers to internal details.
- **Sensitive outputs:** returning passwords or tokens to callers when they could be read directly from a secret manager.
- **Depending on internal resources:** callers reference resource addresses inside the module instead of using public outputs.
- **Unversioned interface changes:** renaming or changing input/output semantics breaks multiple environments simultaneously.
- **Not testing edge cases:** the module is tested only with one set of defaults, skipping empty lists, boundary counts, or invalid inputs.

## 14. Principles to Remember

- Define the purpose and responsibility boundary before designing variables.
- Treat inputs and outputs as a public contract between the module and its callers.
- Use meaningful names, specific data types, and structured objects when fields are genuinely related.
- Clearly distinguish required inputs, optional inputs, defaults, and the meaning of `null`.
- Validate value ranges and craft error messages so callers can fix issues.
- Expose only necessary outputs; avoid letting callers depend on internal resources.
- Do not output secrets when a secret identifier and direct access permissions can be used.
- Manage compatibility through versioning, migration docs, and caller testing.
- Test valid cases, invalid cases, module composition, and resource lifecycles.

A well-designed reusable IaC component has an interface small enough for callers to grasp quickly, clear enough for tools to validate, and stable enough for use across many environments. When inputs express the right decisions and outputs expose only durable, meaningful values, the team can evolve internal implementations without causing unintended impact on dependent components.
