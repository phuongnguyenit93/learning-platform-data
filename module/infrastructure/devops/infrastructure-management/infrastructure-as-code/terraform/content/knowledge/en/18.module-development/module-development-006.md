# Designing Module Interfaces with Appropriate Data Types and Validation

A Terraform module's interface is the contract between the module and its caller. This contract determines which inputs users must provide, what shape the data takes, which values are allowed, what information the module returns, and which changes might break compatibility.

A reusable module needs sufficiently specific data types, intentional defaults, and validations that clearly explain input errors. If you use `any` for every variable, accept unstructured data, or wait for providers to fail late, callers will struggle to understand how to use the module and review changes.

This lesson guides you through designing input/output contracts using Terraform data types, organizing validations, handling optional and sensitive values, and maintaining compatibility as a module evolves.

## 1. Learning Objectives

After this lesson, learners can:

- Explain the roles of `variables`, `locals`, and `outputs` in a module interface.
- Choose primitive, collection, tuple, or object types suitable for input data.
- Design object types for nested configuration and use optional attributes with defaults.
- Distinguish required values, default values, `null`, and omitted attributes.
- Write `validation` blocks to check input formats, ranges, and structures.
- Use `can`, `contains`, `alltrue`, `length`, and `for` expressions to validate data.
- Mark sensitive data and understand the limitations of `sensitive`.
- Design stable, well-described outputs without exposing unnecessary data.
- Manage interface changes in a compatible, well-documented manner.

## 2. Interface of a Terraform Module

### 2.1. Input Variables Are Public Parameters

Input variables let callers pass data into a module. Each variable should have a name, data type, description, and default when a sensible default genuinely applies.

```hcl
variable "name" {
  description = "Identifier name of the application"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}
```

`name` is a required input because it has no default. `environment` can be omitted when calling the module; Terraform uses `"dev"`.

### 2.2. Locals Are Internal Implementation Details

Local values assign names to expressions or derived values inside the module. They are not parameters passed directly by the caller:

```hcl
locals {
  name_prefix = "${var.name}-${var.environment}"
  common_tags = {
    Application = var.name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Use locals to avoid repeating expressions and keep configurations readable. Do not create an input variable for a value the module can derive stably from other inputs unless callers truly need control over that value.

### 2.3. Outputs Are Data Exposed by the Module

Outputs allow callers or the root module to consume results from the module:

```hcl
output "name_prefix" {
  description = "Resource name prefix for the application"
  value       = local.name_prefix
}
```

Outputs are part of the public interface. Expose only values callers need to wire other modules, configure applications, or observe results. Avoid exporting entire resource objects if callers only need an ID or hostname.

### 2.4. File Organization Does Not Change the Interface

You can split a module into `variables.tf`, `main.tf`, `outputs.tf`, and `versions.tf` for readability. Terraform merges all `.tf` files in the same directory into one module; file names do not determine variable or output scope.

```text
modules/application/
  versions.tf
  variables.tf
  main.tf
  outputs.tf
  README.md
```

What matters is a consistent, documented interface—not how many files the module has.

## 3. Choosing Appropriate Data Types

### 3.1. Primitive Types

All inputs should declare explicit types. The three basic primitive types are:

| Type | Data | Example |
|---|---|---|
| `string` | Text | `"ap-southeast-1"` |
| `number` | Integer or decimal | `3`, `0.75` |
| `bool` | True or false | `true` |

Example:

```hcl
variable "region" {
  description = "Deployment region"
  type        = string
}

variable "instance_count" {
  description = "Number of instances"
  type        = number
  default     = 2
}

variable "enable_monitoring" {
  description = "Enable monitoring for the application"
  type        = bool
  default     = true
}
```

Do not use `string` for values that represent booleans or counts if the module needs to validate and compute with them. Explicit types help Terraform catch invalid inputs earlier.

### 3.2. Collection Types

Collections of identically typed elements can be represented using `list`, `set`, or `map`:

| Type | Characteristics | Appropriate Use Case |
|---|---|---|
| `list(T)` | Ordered, may contain duplicates | List of subnets in priority order |
| `set(T)` | Unordered, unique elements | Set of CIDRs or AZs where order does not matter |
| `map(T)` | String keys, all values share the same type | Configuration keyed by environment or subnet name |

Example:

```hcl
variable "availability_zones" {
  description = "Allowed AZs to use"
  type        = set(string)
}

variable "subnet_cidrs" {
  description = "Subnet CIDRs keyed by logical name"
  type        = map(string)
}

variable "allowed_ports" {
  description = "Application ports to open in order"
  type        = list(number)
}
```

Choose `list` when order carries meaning in the data. Choose `set` when only membership matters and ordering is irrelevant. Choose `map` when each element has a stable identifying key that the module can use with `for_each`.

### 3.3. Tuple and Object

`tuple` describes a collection of elements with fixed types and positions. `object` describes a structure with named attributes and an individual type per attribute.

```hcl
variable "health_check" {
  description = "Health check configuration ordered as path, interval, timeout"
  type        = tuple([string, number, number])
}

variable "application" {
  description = "Application configuration"
  type = object({
    name          = string
    instance_type = string
    monitoring    = bool
  })
}
```

`object` is usually a better fit for module configuration because readers access attributes by name, such as `var.application.instance_type`. `tuple` suits data with a fixed element count and positional types, though it is less readable for domain configuration.

### 3.4. When to Use `any`?

`any` is a type placeholder that lets Terraform infer an appropriate type from the provided value. It does not mean every value is handled equally safely.

Use `any` only when the module truly needs to accept flexible data and forward it as-is elsewhere, such as a dynamic JSON policy structure. If the module needs to access attributes, iterate over elements, or validate fields, declare an `object`/`map`/`list` with concrete types.

```hcl
variable "policy_document" {
  description = "Dynamic policy structure forwarded to a child module"
  type        = any
}
```

For policy inputs with a stable structure, an object type or validated JSON string is usually clearer and safer. Do not use `any` merely to avoid thinking through the interface.

## 4. Designing Object Types for Module Configuration

### 4.1. Grouping Related Attributes

When a group of attributes describes a single entity, group them into an object instead of creating too many standalone variables.

```hcl
variable "application" {
  description = "Application details and deployment configuration"
  type = object({
    name          = string
    environment   = string
    instance_type = string
    min_size      = number
    max_size      = number
  })
}
```

The caller passes a clearly structured object:

```hcl
module "application" {
  source = "./modules/application"

  application = {
    name          = "orders-api"
    environment   = "staging"
    instance_type = "t3.small"
    min_size      = 2
    max_size      = 5
  }
}
```

Object types make interfaces easier to group and extend. However, do not bundle unrelated attributes into one massive object just to lower the variable count; the structure should reflect a domain callers understand.

### 4.2. Using map When Callers Need Extensible Keys

If the element count is not fixed and callers need to add new names, a map is the right choice:

```hcl
variable "subnets" {
  description = "Subnets keyed by logical name"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = each.key
  }
}
```

Callers can add keys such as `private-a` and `private-b` without changing the type contract. Map keys also become part of resource addresses when using `for_each`; choose stable, meaningful names.

### 4.3. Avoiding Position-Dependent Interfaces

For example, using a list of tuples to pass subnet details:

```hcl
variable "subnets" {
  type = list(tuple([string, string, string]))
}
```

Callers must remember that the first element is the name, the second is the CIDR, and the third is the AZ. As the interface evolves, adding fields easily shifts structure and breaks consumers.

Object types express meaning more clearly:

```hcl
variable "subnets" {
  type = list(object({
    name              = string
    cidr_block        = string
    availability_zone = string
  }))
}
```

Prefer named attributes that convey meaning over positional elements when data is a multi-field structure.

## 5. Optional Attributes and Default Values

### 5.1. `optional` in Object Types

Since Terraform 1.3, object types support declaring optional attributes using `optional(...)`.

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string)
    monitoring    = optional(bool)
  })
}
```

Callers can omit `instance_type` and `monitoring`. Without a second default argument, the value of an optional attribute may be `null`; the module must decide how to handle that value.

### 5.2. Setting Defaults for Optional Attributes

You can provide a default directly inside `optional(type, default)`:

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
    monitoring    = optional(bool, true)
    tags          = optional(map(string), {})
  })
}
```

When the caller omits the attribute or passes `null` for an attribute with a default, Terraform applies that default value. This lets the rest of the module work with concrete values instead of handling `null` cases everywhere.

Set defaults only when the module has a safe choice suitable for most callers. Defaults can affect cost, performance, or security; critical properties such as encryption, retention, or public access require careful consideration.

### 5.3. Variable Defaults vs. Optional Attribute Defaults

| Mechanism | Scope | Meaning |
|---|---|---|
| Variable `default` | Entire input variable | Caller can omit the whole variable |
| `optional(type)` | One attribute in an object | Caller can omit that field; value may be `null` |
| `optional(type, default)` | One attribute in an object | Omitting or passing `null` receives the specified default |

Example of a variable with an object default:

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
  })

  default = {
    name = "sample-app"
  }
}
```

Here, callers can omit the entire `application` variable; Terraform uses the default object and also populates the default for the optional `instance_type` attribute.

### 5.4. `nullable` and the Meaning of null

Variables accept `null` by default. Set `nullable = false` if the module requires callers to pass a non-null value:

```hcl
variable "vpc_id" {
  description = "VPC ID to use"
  type        = string
  nullable    = false
}
```

`nullable = false` applies to the top-level value of the variable. It does not automatically forbid `null` values on nested object attributes; use appropriate types and optional defaults to control inner fields.

Do not conflate `null` with an empty string, `0`, or `false`. Each carries a distinct meaning and can trigger different behavior in providers.

## 6. Writing Validation for Input Variables

### 6.1. Structure of a validation Block

A `validation` block is placed inside a variable declaration. `condition` must be a boolean expression; if it evaluates to false, Terraform displays `error_message` explaining the invalid input.

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

Validations should express clear business rules. Error messages should state allowed values or how to fix the input, rather than merely saying "invalid input".

### 6.2. Checking Numeric Ranges

Example bounding instance count:

```hcl
variable "instance_count" {
  description = "Number of application instances"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count must be between 1 and 20."
  }
}
```

For network ports, validate the range 1 to 65535. For percentages or ratios, decide whether decimals are allowed and choose an appropriate `number` validation.

### 6.3. Checking Strings and Formats

You can use `length` and `can(regex(...))` to check naming conventions:

```hcl
variable "name" {
  description = "Application name used in resource names"
  type        = string

  validation {
    condition = (
      length(var.name) >= 3 &&
      length(var.name) <= 30 &&
      can(regex("^[a-z][a-z0-9-]*$", var.name))
    )
    error_message = "name must be 3-30 characters, start with a lowercase letter, and contain only lowercase letters, digits, or hyphens."
  }
}
```

`can` returns false when the inner expression raises an error, allowing validation to emit a module-controlled error message instead of failing on a regex or function error.

The regex here reflects module conventions; if the target service imposes stricter naming rules, adjust it to match service documentation.

### 6.4. Checking CIDRs

You can use `cidrhost` inside `can` to verify a string can be parsed as a CIDR:

```hcl
variable "vpc_cidr" {
  description = "CIDR block of the VPC"
  type        = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid IPv4 or IPv6 CIDR."
  }
}
```

This is a format check. It does not prove the CIDR does not overlap with other networks, is allowed by the cloud provider in that context, or has enough subnets for the design. Those rules require additional checks.

### 6.5. Validation for Collections

For sets/lists, you can check element counts or valid members:

```hcl
variable "availability_zones" {
  description = "List of allowed AZs to use"
  type        = set(string)

  validation {
    condition     = length(var.availability_zones) >= 2
    error_message = "At least two availability zones must be provided."
  }
}

variable "environments" {
  description = "Environments supported by the module"
  type        = list(string)

  validation {
    condition = alltrue([
      for environment in var.environments :
      contains(["dev", "staging", "prod"], environment)
    ])
    error_message = "Each environment must be dev, staging, or prod."
  }
}
```

`alltrue` returns true when every element meets the condition. For an empty collection, `alltrue` returns true; if the module requires at least one element, combine it with a `length(...) > 0` check.

### 6.6. Validation for Nested Objects

Validations can check individual attributes of an object:

```hcl
variable "network" {
  description = "Network configuration for the module"
  type = object({
    cidr_block = string
    subnets    = map(string)
    enable_nat = optional(bool, false)
    tags       = optional(map(string), {})
  })

  validation {
    condition     = can(cidrhost(var.network.cidr_block, 0))
    error_message = "network.cidr_block must be a valid CIDR."
  }

  validation {
    condition = alltrue([
      for cidr in values(var.network.subnets) :
      can(cidrhost(cidr, 0))
    ])
    error_message = "Every value in network.subnets must be a valid CIDR."
  }
}
```

When validation covers multiple independent conditions, split them into separate `validation` blocks for clearer error messages. If you combine everything into one long expression, callers struggle to tell which field needs fixing.

### 6.7. Checking Value Sets and Keys

Example validating supported tiers:

```hcl
variable "tier" {
  description = "Deployment tier"
  type        = string

  validation {
    condition     = contains(["standard", "performance"], var.tier)
    error_message = "tier must be standard or performance."
  }
}
```

For maps, you can check required keys using `contains(keys(var.settings), "retention_days")`. If attributes must be present and have fixed types, an object type is usually better than a map.

### 6.8. Checking Related Inputs Together

When multiple values are related, consider grouping them into one object so validation can check the combined rule in a single variable. For example, `min_size` and `max_size` should sit in the same object if the module always enforces that min does not exceed max.

```hcl
variable "scaling" {
  description = "Instance count bounds for the application"
  type = object({
    min_size = number
    max_size = number
  })

  validation {
    condition = (
      var.scaling.min_size >= 0 &&
      var.scaling.max_size >= var.scaling.min_size &&
      var.scaling.max_size <= 100
    )
    error_message = "scaling must satisfy 0 <= min_size <= max_size <= 100."
  }
}
```

Grouping related fields is not just for writing validations; it also signals that the caller is supplying one unified logical configuration.

## 7. Distinguishing validation from precondition and postcondition

Variable validation checks data passed by the caller into the module. Some conditions can only be evaluated after Terraform calculates resources or reads provider data.

### 7.1. Preconditions

A `precondition` checks a condition before Terraform executes operations on a resource or output. Example:

```hcl
variable "environment" {
  type = string
}

variable "enable_flow_logs" {
  type    = bool
  default = false
}

variable "vpc_id" {
  type = string
}

variable "subnet_cidr" {
  type = string
}

resource "aws_subnet" "application" {
  vpc_id     = var.vpc_id
  cidr_block = var.subnet_cidr

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.enable_flow_logs
      error_message = "Production environment must enable VPC flow logs."
    }
  }
}
```

This condition depends on resource context and deployment policy. If you are only validating the format of a standalone input, variable validation is the clearer place.

### 7.2. Postconditions

A `postcondition` checks attributes after a resource has been read or created. Example:

```hcl
variable "bucket_name" {
  type = string
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  lifecycle {
    postcondition {
      condition     = self.arn != ""
      error_message = "Bucket must have an ARN after being read or created by the provider."
    }
  }
}
```

Postconditions fit when a module must guarantee a resource result satisfies a condition after the provider returns data. They do not replace validation for malformed inputs.

## 8. Sensitive Values and Secret Inputs

### 8.1. Marking Sensitive Inputs

When a variable holds passwords, tokens, or private keys, mark `sensitive = true`:

```hcl
variable "database_password" {
  description = "Database password supplied by secret manager"
  type        = string
  sensitive   = true
}
```

Sensitivity propagates through expressions using that value and helps Terraform redact values in many CLI/UI outputs. However, `sensitive` does not remove values from state, plan files, or logs written by other tools. You must protect backends, plan artifacts, and CI access permissions.

### 8.2. Do Not Use Outputs to Expose Secrets

Do not create password or token outputs just for convenient access by other modules. If you genuinely need to pass sensitive data through an output, mark the output `sensitive = true` and protect the state where that output is stored.

```hcl
output "database_endpoint" {
  description = "Database connection endpoint"
  value       = aws_db_instance.main.address
}

output "database_password" {
  description = "Database password"
  value       = var.database_password
  sensitive   = true
}
```

In good design, modules typically export the endpoint or identifier needed; secrets are fetched from a secret manager by the application or an appropriately authorized pipeline.

### 8.3. Do Not Put Secrets in Defaults or Examples

Never assign real passwords in `default`, committed `.tfvars` files, README examples, or public test fixtures. Instruct callers to retrieve secrets from secure sources and pass them via environment variables, a secret manager, or controlled CI mechanisms.

## 9. Designing Outputs as a Stable Contract

### 9.1. Export Only Data Callers Need

Outputs should return identifiers or attributes with stable meaning:

```hcl
output "vpc_id" {
  description = "VPC ID managed by the network module"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Map of private subnet IDs keyed by logical name"
  value = {
    for name, subnet in aws_subnet.private :
    name => subnet.id
  }
}
```

Maps keyed by logical names are often more useful than positional lists when callers need to connect specific subnets. Stable outputs allow internal module implementation changes with minimal edits for consumers.

### 9.2. Describe Outputs Clearly

Every public output should have a `description` explaining:

- What the value represents.
- Units or format if applicable.
- What map/list keys mean.
- When callers should use it.

Avoid generic output names like `result`, `value`, or `data` when domain-specific names such as `vpc_id`, `database_endpoint`, or `private_subnet_ids` can be used.

### 9.3. Avoid Exporting Internal Resource Objects

Exporting an entire resource object couples consumers to numerous implementation attributes and provider schemas. When a provider changes or the module refactors, caller interfaces may break too.

Prefer exporting attributes the module commits to maintaining—such as IDs, ARNs, hostnames, subnet IDs, or maps with documented schemas. Export complex objects only when that structure is truly the required contract.

### 9.4. Sensitive and Ephemeral Outputs

Outputs containing secrets should be marked `sensitive = true`. Starting in Terraform 1.10, ephemeral input variables and ephemeral outputs in child modules can be used for temporary data flows that must avoid being recorded in state/plans. Ephemeral values are allowed only in contexts supported by Terraform; modules must declare an appropriate `required_version` and obey provider constraints. Do not treat `sensitive` and `ephemeral` as equivalent: `sensitive` masks display, whereas `ephemeral` is designed not to persist values in state/plans in supported flows.

Use `ephemeral` only when the entire chain using the value satisfies Terraform and provider ephemeral requirements. If a module does not yet need such flows, using a secret manager with least-privilege access is simpler to organize.

## 10. Designing Interfaces for Usability and Maintainability

### 10.1. Name After the Domain

Variable names should describe purpose rather than internal implementation:

| Confusing Name | Clearer Name |
|---|---|
| `value` | `vpc_cidr_block` |
| `type` | `instance_type` or `database_engine` |
| `flag` | `enable_monitoring` |
| `items` | `private_subnet_cidrs` |
| `config` | `application_scaling` when scoped appropriately |

Avoid overly long names or repeating the module name in every variable. Names should read naturally when callers write HCL.

### 10.2. Minimize Required Inputs

Do not force callers to pass values the module can safely determine from the provider, resources, or a higher-level input. However, never hide high-impact decisions such as region, public exposure, encryption, backup, or retention inside obscure defaults.

### 10.3. Choose Safe Defaults

Defaults should:

- Have clear meaning and fit common cases.
- Not broaden access permissions or attack surface unexpectedly.
- Not incur significant unexpected costs for callers.
- Be clearly documented in the README.
- Be reviewed when upgrading module versions.

For critical properties, requiring callers to pass values explicitly can be safer than picking a generic default.

### 10.4. Split Inputs by Responsibility

Do not build one giant object containing application name, networking, database, monitoring, IAM, and backup if those configuration groups have independent lifecycles. Split into focused objects:

```hcl
variable "network" {
  type = object({
    vpc_id     = string
    subnet_ids = set(string)
  })
}

variable "compute" {
  type = object({
    instance_type = string
    min_size      = number
    max_size      = number
  })
}

variable "monitoring" {
  type = object({
    enabled  = bool
    log_days = number
  })
}
```

Callers can read configurations by concern, and the module can evolve each part under a clearer contract.

## 11. Complete Example: Application Module with a Clear Interface

### 11.1. Input Definitions

```hcl
variable "application" {
  description = "Basic application details and configuration"
  type = object({
    name          = string
    environment   = string
    instance_type = optional(string, "t3.small")
    tags          = optional(map(string), {})
  })

  validation {
    condition = (
      length(var.application.name) >= 3 &&
      can(regex("^[a-z][a-z0-9-]*$", var.application.name))
    )
    error_message = "application.name must start with a lowercase letter and contain only lowercase letters, digits, or hyphens."
  }

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.application.environment
    )
    error_message = "application.environment must be dev, staging, or prod."
  }

}

variable "subnet_ids" {
  description = "Subnet IDs for the application"
  type        = set(string)

  validation {
    condition     = length(var.subnet_ids) >= 2
    error_message = "At least two subnet IDs must be provided."
  }
}

variable "ami_id" {
  description = "Tested AMI ID for the application"
  type        = string
  nullable    = false
}
```

This example groups application configuration into an object, sets defaults for optional attributes, and validates name and environment. `subnet_ids` uses a set because the module only needs unique subnets regardless of order.

### 11.2. Using Inputs in Resources

```hcl
locals {
  common_tags = merge(
    var.application.tags,
    {
      Name        = var.application.name
      Environment = var.application.environment
      ManagedBy   = "Terraform"
    }
  )
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.application.instance_type
  subnet_id     = sort(tolist(var.subnet_ids))[0]

  tags = local.common_tags
}
```

This example picks the first subnet after sorting to illustrate converting a set into deterministic order. In a real module, if deploying multiple instances across multiple subnets, use a map/`for_each` or explicit distribution mechanism rather than relying on the first element.

### 11.3. Exposing Outputs

```hcl
output "instance_id" {
  description = "ID of the application instance"
  value       = aws_instance.app.id
}

output "private_ip" {
  description = "Private IP address of the application instance"
  value       = aws_instance.app.private_ip
}

output "application_name" {
  description = "Application name passed to the module"
  value       = var.application.name
}
```

Callers can use these outputs without knowing how the module names internal resource labels.

### 11.4. Calling the Module from the Root Module

```hcl
module "orders_application" {
  source = "./modules/application"

  application = {
    name        = "orders-api"
    environment = "staging"
    tags = {
      Team = "commerce"
    }
  }

  subnet_ids = [
    "subnet-0123456789abcdef0",
    "subnet-0abcdef1234567890",
  ]

  ami_id = var.approved_ami_id
}

output "orders_instance_id" {
  value = module.orders_application.instance_id
}
```

The root module only needs to supply inputs matching the contract and consume public outputs. It does not need to know how the module names internal resources.

## 12. Compatibility When Changing Interfaces

### 12.1. Adding a Required Input Is a Breaking Change

When you add a variable without a default, every existing caller must update to pass a value. This is usually a breaking change for a published module.

If a safe option exists, you can add an optional input with an appropriate default. However, do not invent artificial defaults just to avoid updating callers if that value alters security or deployment behavior.

### 12.2. Renaming or Removing Inputs

Renaming a variable or removing an object attribute can invalidate caller configurations. Before making such changes:

1. Locate callers using the old interface.
2. Determine whether an alias/compatibility layer can be kept for a transition period.
3. Update examples and README.
4. Release a new version according to the module's semantic versioning policy.
5. Document the migration path for callers.

### 12.3. Changing Data Types

Changing `list(string)` to `set(string)` can discard ordering semantics. Changing `map(string)` to a fixed `object` can prevent callers from passing arbitrary keys. Changing `number` to `string` can alter expressions and resource arguments.

Do not rely on Terraform's automatic type conversions to treat a type change as compatible. Automatic conversion has limits, and some conversions lose information or alter semantics.

### 12.4. Changing Defaults Can Also Change Infrastructure

Changing default `instance_type`, `retention_days`, or `enable_public_access` can cause many callers to receive new values even without editing their configurations. Plans for individual consumers may trigger updates or replacements.

Treat default changes as public behavioral changes. Inspect plans for representative callers, publish migration notes, and release an appropriate version.

### 12.5. Managing Module Versions

You can adopt semantic versioning as a convention:

| Change Type | Typical Version Bump |
|---|---|
| Bug fix without breaking contract | Patch |
| Compatible input/output addition or new feature | Minor |
| Type change, input/output removal, or breaking behavioral change | Major |

SemVer is a release policy; it does not automatically guarantee compatibility. Testing, documentation, and consumer review are required before bumping versions.

## 13. Documenting the Interface

A module's README should describe:

- Module purpose and scope of managed resources.
- Terraform and provider version requirements.
- Input table: name, type, required/optional, default, and description.
- Validation rules and valid values.
- Output table and usage guidance.
- Complete module call example.
- Default decisions affecting cost, security, or availability.
- Interface changes requiring migration.

Example input table:

| Input | Type | Required | Default | Description |
|---|---|---|---|---|
| `application.name` | `string` | Yes | — | Application name |
| `application.environment` | `string` | Yes | — | dev, staging, or prod |
| `application.instance_type` | `string` | No | `t3.small` | Instance type |
| `subnet_ids` | `set(string)` | Yes | — | Set of subnet IDs |
| `ami_id` | `string` | Yes | — | Tested AMI |

The README must stay synchronized with code. When adding or changing validations/defaults, update documentation in the same pull request.

## 14. Testing the Module Interface

### 14.1. Configuration Checks

Basic steps:

```bash
terraform fmt -check
terraform init -backend=false
terraform validate
```

`validate` checks syntax, type constraints, and many static references. It does not prove every runtime input passes validation or that provider APIs will accept the real configuration.

### 14.2. Testing Valid and Invalid Inputs

For each validation rule, prepare at least one valid case and one invalid case. Example:

| Case | Input | Expected Result |
|---|---|---|
| Valid environment | `staging` | Accepted |
| Unsupported environment | `qa` | Clear validation error |
| Valid instance count | `3` | Accepted |
| Instance count of 0 | `0` | Validation error |
| Valid CIDR | `10.20.0.0/16` | Accepted |
| Malformed CIDR | `10.20.0.999/16` | Validation error |

### 14.3. Native Terraform Tests

Starting in Terraform 1.6, you can use the native test framework with `.tftest.hcl` files to test modules. Tests can supply inputs, run plan/apply under the test configuration, and assert outputs or conditions.

Illustrative example checking an output via a run block:

```hcl
test {
  name = "application-name-is-preserved"

  run "valid_application" {
    command = plan

    variables {
      application = {
        name        = "orders-api"
        environment = "staging"
      }
      subnet_ids = [
        "subnet-0123456789abcdef0",
        "subnet-0abcdef1234567890",
      ]
      ami_id = "ami-0123456789abcdef0"
    }

    assert {
      condition     = output.application_name == "orders-api"
      error_message = "Module must preserve the passed application name."
    }
  }
}
```

This is a structural example; real tests must match the module's resources/providers and inputs. Use mock providers or appropriate fixtures to avoid creating real infrastructure during tests.

### 14.4. Testing Contracts Across Multiple Callers

For shared modules, test representative callers:

- Caller passing only required inputs.
- Caller relying on defaults for optional attributes.
- Caller passing full advanced configuration.
- Caller passing invalid values and receiving expected validation errors.
- Caller consuming public outputs without referencing internal resources.

This catches interface changes that could break consumers before releasing the module.

## 15. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using `any` for all inputs | Callers do not know structure and errors appear late | Declare concrete primitive, collection, or object types |
| Using `list` when stable keys are needed | Resource addresses depend on position | Use `map`/`for_each` with meaningful keys |
| Using overly large objects | Unrelated configurations become coupled | Split objects by responsibility |
| Omitting descriptions | Users struggle to understand input/output intent | Write clear descriptions and examples |
| Using unsafe defaults | Can open public access or create surprise costs | Pick conservative defaults or require explicit input |
| Not validating inputs | Errors appear only during provider API calls | Check formats and value ranges at the variable level |
| Generic validation messages | Callers do not know how to fix errors | State field, range, and valid values in `error_message` |
| Confusing `null` with empty strings | Providers or expressions behave unexpectedly | Define clear semantics and `nullable` behavior |
| Exporting entire resource objects | Callers couple to provider details | Expose only needed stable outputs |
| Changing defaults without checking callers | Consumers may get unexpected updates/replacements | Review plans and publish migration notes |
| Marking sensitive while committing secrets | Secrets still leak in Git or state | Use a secret manager and protect backends/artifacts |

## 16. Workflow for Designing a New Interface

1. Identify who the callers are and what decisions they need to make.
2. List required inputs, optional inputs, and required outputs.
3. Choose concrete data types matching the shape and semantics of the data.
4. Group related fields into objects; use maps when callers need extensible keys.
5. Set defaults only for safe, meaningful values.
6. Define the semantics of `null`, empty values, and `nullable`.
7. Write validations for formats, ranges, allowed sets, and structure.
8. Use `precondition`/`postcondition` for conditions depending on resources or provider results.
9. Mark sensitive data and avoid exposing unnecessary secrets.
10. Design stable, well-described outputs that do not leak internal details.
11. Write a README, examples, and tests covering both valid and invalid inputs.
12. Review compatibility impacts before releasing a new module version.

## 17. Review Checklist

- [ ] Every public input has a `description` and a concrete `type`.
- [ ] `any` is avoided when data has a known structure.
- [ ] `list`, `set`, and `map` are chosen according to data semantics.
- [ ] Object types use clear attribute names and are separated by responsibility.
- [ ] Optional attributes have defaults when the module needs stable values.
- [ ] Defaults do not introduce security risks or unexpected costs.
- [ ] Behavior of `null`, empty values, and `nullable` is well-defined.
- [ ] Validation covers critical formats, ranges, and value sets.
- [ ] Error messages clearly identify the invalid input and how to fix it.
- [ ] Resource-dependent conditions live in `precondition`/`postcondition` appropriately.
- [ ] Secrets are marked and stored using secure mechanisms.
- [ ] Outputs expose only values callers actually need.
- [ ] Sensitive outputs are marked `sensitive`.
- [ ] README documents inputs, defaults, validations, outputs, and examples.
- [ ] Tests exist for valid inputs, invalid inputs, and default behavior.
- [ ] Interface changes have been evaluated for backward compatibility.

## 18. Self-Assessment Questions

1. When should you use `list`, `set`, or `map` for module inputs?
2. How does `object` differ from `map` when modeling data structures?
3. Why should `any` not be the default choice for every variable?
4. How does `optional(string)` differ from `optional(string, "default")`?
5. At what scope does `nullable = false` apply?
6. What two components does a `validation` block require?
7. When do you use `can(regex(...))` or `alltrue(...)`?
8. What is the difference between variable validation and resource `precondition`/`postcondition`?
9. Why does `sensitive = true` not replace protecting state?
10. Why should outputs expose stable IDs or endpoints instead of entire resource objects?
11. How can changing defaults or data types affect callers?
12. Which cases should be tested before releasing a module?

Learners are ready to design modules when they can specify inputs with explicit type constraints, define defaults and `null` intentionally, write validations with helpful messages, and publish stable outputs so callers can integrate without depending on internal implementation details.
