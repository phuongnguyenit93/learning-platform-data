# Writing Validation for Input Data Constraints

An input variable is the interface through which users supply data to a Terraform module. Declaring a type helps Terraform understand the data structure, but a type constraint alone is often not enough to ensure a value makes sense for infrastructure. A string variable might be the right type yet contain an empty name; a number variable might be negative; a list of CIDRs might contain duplicate elements; an object might have invalid ports.

**Variable validation** lets you place domain rules right where inputs are declared. Terraform checks the values passed into the module and stops with a clear message when a condition is not met. As a result, errors are caught near the module interface before a misconfiguration propagates into resources or causes unwanted infrastructure changes.

This lesson covers how to combine type constraints with validation, validate strings, numbers, lists, maps, and objects, write conditions across multiple inputs, handle null values, craft useful error messages, and distinguish input validation from preconditions, postconditions, and check blocks.

## 1. Why Do Inputs Need Validation?

A Terraform module commonly receives values such as:

- Resource names, environments, and tags.
- VPC/subnet CIDRs.
- Instance sizes or storage capacities.
- Replica, node, or subnet counts.
- Network ports, protocols, and allowed source lists.
- Bucket, database, or service names.
- Objects describing workload configuration.

If you only check data types, many invalid values can still enter the configuration.

Example:

~~~hcl
variable "environment" {
  type = string
}
~~~

The declaration above accepts any string, including a misspelled "prodution", an empty string, or a value outside the supported list of environments.

Validation can be added:

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}
~~~

Now, the value must both be a string and belong to the allowed set of values.

### 1.1. Validation Protects the Module Interface

Inputs are the contract between a module and its callers. If the contract only describes variable names without describing validity constraints, users have to guess the limits.

Validation can:

- Block bad values before Terraform performs changes.
- Bring business rules close to the relevant input.
- Clearly explain which values are accepted.
- Reduce repeated errors across multiple root modules.
- Make reusable modules more predictable.
- Help CI/CD check configurations before apply.

Validation does not replace plan review, access permissions, or provider testing. It only checks the conditions declared in the configuration.

## 2. Variable Validation Structure

A variable block can contain type, default, description, nullable, sensitive, and one or more validation blocks.

~~~hcl
variable "instance_name" {
  description = "Logical name of the instance"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.instance_name)) > 0
    error_message = "instance_name must not be empty."
  }
}
~~~

Two key attributes in validation:

- **condition:** an expression that must return the boolean value true when the input is valid.
- **error_message:** the message Terraform displays when condition fails.

If condition is false, Terraform reports a validation error and does not proceed with operations using that configuration. If the expression cannot be determined yet because the value is still unknown, evaluation may be deferred until Terraform knows the value.

### 2.1. Validation Belongs to the Declared Variable

Inside a variable's validation, you can reference that variable itself via `var.<name>`:

~~~hcl
variable "project_name" {
  type = string

  validation {
    condition     = length(var.project_name) >= 3
    error_message = "project_name must be at least 3 characters long."
  }
}
~~~

This rule is attached directly to the `project_name` input. When reading the module, users can see the variable's type and acceptance conditions in one place.

### 2.2. Multiple Validation Blocks Can Be Declared

A variable can have multiple independent conditions so error messages focus on each rule:

~~~hcl
variable "project_name" {
  type = string

  validation {
    condition     = length(trimspace(var.project_name)) > 0
    error_message = "project_name must not be empty."
  }

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,31}$", var.project_name))
    error_message = "project_name must start with a lowercase letter and contain only lowercase letters, numbers, or hyphens."
  }
}
~~~

Separating rules helps readers understand which condition is being checked. Avoid packing too much logic into a single long, hard-to-read condition.

## 3. Distinguishing Type Constraints and Validation

Type constraints define the shape of data. Validation determines whether values satisfy business rules.

| Mechanism | Checks | Example |
|---|---|---|
| `type = string` | Whether the value can be converted to a string according to type rules | Environment name |
| `type = number` | Whether the value can be converted to a number | Instance count |
| `type = list(string)` | A list of string elements | List of CIDRs |
| `type = object({...})` | An object with attributes matching a schema | Ingress rule configuration |
| `validation` | Rules on content, limits, and value relationships | Port within valid range |

Terraform's type conversion can convert certain compatible values. Therefore, type declarations should not be treated as complete domain validation.

For example, `number` can still be negative or a decimal when the module only accepts positive integers.

~~~hcl
variable "replica_count" {
  description = "Number of replicas to deploy"
  type        = number

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10 && var.replica_count == floor(var.replica_count)
    error_message = "replica_count must be an integer between 1 and 10."
  }
}
~~~

In this example:

- The type constraint requires a number value.
- The first condition sets bounds from 1 to 10.
- The second condition requires an integer.

## 4. Validating Strings

Strings are commonly used for names, environments, regions, identifiers, and tags. Common conditions include non-empty checks, length, prefixes, suffixes, and character sets.

### 4.1. Disallowing Empty or Whitespace-Only Strings

~~~hcl
variable "service_name" {
  description = "Service name"
  type        = string

  validation {
    condition     = length(trimspace(var.service_name)) > 0
    error_message = "service_name must contain at least one non-whitespace character."
  }
}
~~~

`trimspace` strips leading and trailing whitespace before checking length. This prevents values like "   " from being treated as valid names.

### 4.2. Checking Length

~~~hcl
variable "bucket_prefix" {
  type = string

  validation {
    condition     = length(var.bucket_prefix) >= 3 && length(var.bucket_prefix) <= 20
    error_message = "bucket_prefix must be between 3 and 20 characters long."
  }
}
~~~

Valid lengths depend on the organization's naming conventions or service limits. If a provider/service has specific limits, cross-check platform documentation rather than picking arbitrary numbers.

### 4.3. Checking Format with Regex

~~~hcl
variable "resource_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,31}$", var.resource_name))
    error_message = "resource_name must be 3-32 characters long, start with a lowercase letter, and contain only lowercase letters, numbers, or hyphens."
  }
}
~~~

`regex` returns an error if the string does not match. `can` converts that check into a boolean for use in the condition.

The expression above means:

- `^` start of string.
- `[a-z]` first character is a lowercase letter.
- `[a-z0-9-]{2,31}` followed by 2 to 31 valid characters.
- `$` end of string.

Do not use complex regex when simpler functions such as `contains`, `startswith`, or `length` express the rule clearly. Hard-to-read regexes make maintaining validation more expensive.

### 4.4. Restricting the Set of Values

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment only accepts dev, staging, or production."
  }
}
~~~

This approach fits small, stable enums. If the set of values is used in multiple places, maintain a consistent convention across the module or organization.

### 4.5. Checking Prefixes or Suffixes

~~~hcl
variable "log_group_name" {
  type = string

  validation {
    condition     = startswith(var.log_group_name, "/platform/")
    error_message = "log_group_name must start with /platform/."
  }
}
~~~

You can use `endswith` to check suffixes. Only apply prefix/suffix rules when they reflect an actual naming policy, not to create arbitrary constraints.

## 5. Validating Numbers and Value Ranges

Numeric variables typically describe capacity, timeouts, ports, replicas, node counts, or percentages.

### 5.1. Lower and Upper Bounds

~~~hcl
variable "disk_size_gb" {
  description = "Disk size in GB"
  type        = number

  validation {
    condition     = var.disk_size_gb >= 20 && var.disk_size_gb <= 2048
    error_message = "disk_size_gb must be between 20 and 2048 GB."
  }
}
~~~

The limits in the example are illustrative. Actual values must match the volume type, region, and service supported by the module.

### 5.2. Requiring Integers

~~~hcl
variable "node_count" {
  type = number

  validation {
    condition     = var.node_count >= 1 && var.node_count == floor(var.node_count)
    error_message = "node_count must be an integer greater than or equal to 1."
  }
}
~~~

Terraform uses the `number` type and has no separate integer type in HCL. You can check for an integer by comparing the value with its `floor`.

### 5.3. Checking Ports

~~~hcl
variable "application_port" {
  description = "Application TCP port"
  type        = number

  validation {
    condition     = var.application_port >= 1 && var.application_port <= 65535 && var.application_port == floor(var.application_port)
    error_message = "application_port must be an integer from 1 to 65535."
  }
}
~~~

Port 0 can have meaning in certain system contexts, but application modules typically require a specific service port. Choose bounds based on the input's semantics.

### 5.4. Checking Percentages

~~~hcl
variable "cpu_threshold_percent" {
  type    = number
  default = 80

  validation {
    condition     = var.cpu_threshold_percent >= 1 && var.cpu_threshold_percent <= 100
    error_message = "cpu_threshold_percent must be between 1 and 100."
  }
}
~~~

If an input has a default, the default must also satisfy validation. If the default violates the condition, module users will hit an error even when passing no value.

## 6. Validating Lists

List validation typically needs to check element count, uniqueness, empty elements, and the validity of each value.

### 6.1. Non-Empty Lists

~~~hcl
variable "availability_zones" {
  type = list(string)

  validation {
    condition     = length(var.availability_zones) > 0
    error_message = "availability_zones must contain at least one element."
  }
}
~~~

### 6.2. Checking Unique Elements

~~~hcl
variable "subnet_names" {
  type = list(string)

  validation {
    condition     = length(distinct(var.subnet_names)) == length(var.subnet_names)
    error_message = "subnet_names must not contain duplicate elements."
  }
}
~~~

`distinct` keeps one occurrence of each value. Comparing the length before and after helps detect duplicate elements.

### 6.3. Checking Every Element

~~~hcl
variable "allowed_cidrs" {
  description = "Allowed IPv4 CIDRs for access"
  type        = list(string)

  validation {
    condition = length(var.allowed_cidrs) > 0 && alltrue([
      for cidr in var.allowed_cidrs : can(cidrnetmask(cidr))
    ])
    error_message = "allowed_cidrs must contain at least one valid IPv4 CIDR."
  }
}
~~~

`alltrue` returns true when all expressions in the list are true. `can(cidrnetmask(...))` checks whether each value can be parsed as an IPv4 CIDR.

If an empty list is allowed by business rules, drop the `length(...) > 0` condition and keep only the per-element check.

### 6.4. Checking That at Least One Element Satisfies a Condition

~~~hcl
variable "enabled_regions" {
  type = list(string)

  validation {
    condition = anytrue([
      for region in var.enabled_regions : startswith(region, "ap-")
    ])
    error_message = "enabled_regions must include at least one region in the ap- area."
  }
}
~~~

`anytrue` is useful when only one element needs to satisfy a rule. If the goal is for every element to be valid, use `alltrue`.

### 6.5. Checking Strings Inside a List

~~~hcl
variable "private_subnet_names" {
  type = list(string)

  validation {
    condition = alltrue([
      for name in var.private_subnet_names :
      length(trimspace(name)) > 0
    ])
    error_message = "Each private subnet must have a non-empty name."
  }
}
~~~

Write validation that reflects actual business rules. If a list is allowed to contain empty elements to represent a special state, do not apply this condition.

## 7. Validating Maps

Maps are commonly used to describe multiple resources by stable keys, such as subnets by logical name or nodes by role.

### 7.1. Map Must Have Elements

~~~hcl
variable "subnets" {
  type = map(string)

  validation {
    condition     = length(var.subnets) > 0
    error_message = "subnets must contain at least one subnet."
  }
}
~~~

### 7.2. Validating Map Keys

~~~hcl
variable "subnet_cidrs" {
  type = map(string)

  validation {
    condition = alltrue([
      for name, cidr in var.subnet_cidrs :
      can(regex("^[a-z][a-z0-9-]*$", name))
    ])
    error_message = "Each key of subnet_cidrs must start with a lowercase letter and contain only lowercase letters, numbers, or hyphens."
  }
}
~~~

Map keys are often used as `for_each` keys, so choose stable names. Avoid using order-dependent keys or values that change frequently if changing keys alters resource addresses.

### 7.3. Validating Both Keys and Values

~~~hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  validation {
    condition = alltrue([
      for name, subnet in var.subnets :
      length(trimspace(name)) > 0 &&
      can(cidrnetmask(subnet.cidr_block)) &&
      length(trimspace(subnet.availability_zone)) > 0
    ])
    error_message = "Each subnet requires a valid key, IPv4 CIDR, and availability zone."
  }
}
~~~

This condition checks that each entry has a non-empty name, a valid IPv4 CIDR, and a non-empty availability zone. It does not yet check whether the subnet falls inside the VPC CIDR or overlaps with other subnets; those rules require separate logic or checks at another layer.

## 8. Validating Objects and Nested Structures

Objects fit well when related inputs form a structured configuration. The type constraint defines the schema; validation checks relationships between attributes.

### 8.1. Validating a Simple Object

~~~hcl
variable "database_config" {
  type = object({
    engine         = string
    storage_gb     = number
    backup_enabled = bool
  })

  validation {
    condition = contains(["postgres", "mysql"], var.database_config.engine) &&
      var.database_config.storage_gb >= 20 &&
      var.database_config.backup_enabled

    error_message = "database_config requires postgres/mysql engine, at least 20 GB storage, and backup enabled."
  }
}
~~~

In the example, validation checks the engine, storage size, and backup setting together. An object can have the right structure and still violate domain rules; that is why both types and validation are needed.

### 8.2. Checking Relationships Between Two Attributes

~~~hcl
variable "ingress_rule" {
  type = object({
    protocol  = string
    from_port = number
    to_port   = number
  })

  validation {
    condition = contains(["tcp", "udp"], var.ingress_rule.protocol) &&
      var.ingress_rule.from_port >= 1 &&
      var.ingress_rule.to_port <= 65535 &&
      var.ingress_rule.from_port <= var.ingress_rule.to_port

    error_message = "ingress_rule requires tcp/udp protocol and a valid port range from 1 to 65535."
  }
}
~~~

The condition `from_port <= to_port` ensures the port range is not inverted. Because both attributes live inside the same object variable, validation can check them together.

### 8.3. Using Optional Attributes with Defaults

Terraform supports optional object attributes in type constraints. Example:

Optional object attributes are supported starting in Terraform 1.3.0.

~~~hcl
variable "workload" {
  type = object({
    name               = string
    instance_type      = string
    monitoring_enabled = optional(bool, true)
    tags               = optional(map(string), {})
  })
}
~~~

If the caller does not provide `monitoring_enabled`, Terraform uses the default true; if tags are not provided, it uses an empty map.

Optional attributes reduce repetitive inputs, but defaults must be meaningful and safe. Do not set defaults for attributes that the deployer must decide based on environment or security requirements.

### 8.4. Validating Nested Objects

~~~hcl
variable "workload" {
  type = object({
    name = string
    scaling = object({
      min = number
      max = number
    })
  })

  validation {
    condition = var.workload.scaling.min >= 1 &&
      var.workload.scaling.max >= var.workload.scaling.min &&
      var.workload.scaling.max <= 50

    error_message = "scaling requires min >= 1, max >= min, and max not exceeding 50."
  }
}
~~~

The condition checks relationships between fields inside the same object. When objects have multiple nesting levels, keep the schema shallow enough for callers to still understand the structure.

## 9. Validating CIDRs and Network Data

Network inputs need careful validation because bad values can make a configuration invalid or unintentionally widen access scope.

### 9.1. Validating an IPv4 CIDR

~~~hcl
variable "vpc_cidr" {
  description = "VPC IPv4 CIDR"
  type        = string
  nullable    = false

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR, e.g., 10.20.0.0/16."
  }
}
~~~

`cidrnetmask` only handles IPv4 CIDRs. If a module needs IPv6 support, use appropriate functions and separate rules clearly by address family.

### 9.2. Checking Prefix Length

You can use `split` and `tonumber` to check the prefix in a CIDR string, but avoid writing an incomplete custom parser. A simple approach is to check that the CIDR parses and use `cidrnetmask` or `cidrhost` for the appropriate validation.

Example checking an IPv4 subnet with a prefix in the project's accepted range:

~~~hcl
variable "subnet_cidr" {
  type = string

  validation {
    condition = can(cidrnetmask(var.subnet_cidr)) ? (
      tonumber(split("/", var.subnet_cidr)[1]) >= 16 &&
      tonumber(split("/", var.subnet_cidr)[1]) <= 28
    ) : false

    error_message = "subnet_cidr must be an IPv4 CIDR with a prefix from /16 to /28."
  }
}
~~~

The condition above uses a conditional check so the prefix is only evaluated when the CIDR is valid. If the module needs to accept CIDRs in other normalized forms, test actual input cases with Terraform.

### 9.3. Checking a List of Unique CIDRs

~~~hcl
variable "private_subnet_cidrs" {
  type = list(string)

  validation {
    condition = length(distinct(var.private_subnet_cidrs)) == length(var.private_subnet_cidrs) &&
      alltrue([
        for cidr in var.private_subnet_cidrs : can(cidrnetmask(cidr))
      ])

    error_message = "private_subnet_cidrs must contain valid, non-duplicate IPv4 CIDRs."
  }
}
~~~

The condition above checks syntactic validity and exact duplicate strings. It does not detect two different CIDR strings whose address ranges overlap. If overlap detection is required, use a dedicated solution or design input/plan review to guarantee non-overlapping network ranges.

### 9.4. Do Not Confuse Valid Syntax with Network Policy

A CIDR can be syntactically valid yet architecturally unsuitable. For example, the range might overlap with an on-premises network or another VPC. Rules that depend on inventory and environment should be checked at the architecture level or in a pipeline with sufficient data, rather than assuming a simple validation can catch every conflict.

## 10. Checking Relationships Across Multiple Input Variables

Many rules only make sense when comparing variables against each other. For example:

- `min_size` must not exceed `max_size`.
- Production `environment` must enable backup configuration.
- `public_subnets` must have at least one element when public ingress is enabled.
- `instance_type` must belong to the group allowed for the environment.
- `retention_days` must satisfy the environment's policy.

Starting in Terraform 1.9.0, variable validation can reference other objects in the configuration, including other input variables. If you use this capability, declare an appropriate `required_version`.

~~~hcl
terraform {
  required_version = ">= 1.9.0, < 2.0.0"
}

variable "min_size" {
  type = number
}

variable "max_size" {
  type = number

  validation {
    condition     = var.max_size >= var.min_size
    error_message = "max_size must be greater than or equal to min_size."
  }
}
~~~

`max_size` validation references `min_size` to check the relationship. This expresses input invariants directly in the variable interface.

### 10.1. Checking Environment Against Backup Configuration

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "Invalid environment."
  }
}

variable "backup_enabled" {
  type = bool

  validation {
    condition     = var.environment != "production" || var.backup_enabled
    error_message = "Production environment requires backup to be enabled."
  }
}
~~~

This rule requires backup when the environment is production. Prior to Terraform 1.9.0, variable validation could not reference other variables in this way; when older CLI versions must be supported, you can place the invariant in a precondition on an appropriate resource or data source, or raise the minimum Terraform version.

### 10.2. Checking Multiple Variables Forming One Contract

~~~hcl
variable "enable_public_access" {
  type    = bool
  default = false
}

variable "public_subnet_ids" {
  type    = list(string)
  default = []

  validation {
    condition     = !var.enable_public_access || length(var.public_subnet_ids) > 0
    error_message = "When public access is enabled, at least one public subnet must be provided."
  }
}
~~~

When public access is enabled, the subnet list cannot be empty. Validation catches conflicting configurations before resources depending on the list are created.

### 10.3. Supporting Terraform Versions Prior to 1.9.0

In versions before 1.9.0, variable validation is limited to referencing the variable being validated. Do not declare a lower `required_version` and then use cross-variable validation.

You can choose one of the following approaches:

- Raise `required_version` to 1.9.0 or higher.
- Move the relational rule to a `precondition` on an appropriate resource or data source.
- Group inputs into a single object so related fields are validated in the same variable validation.

When moving to a precondition, remember it is evaluated where the condition is attached and may run later than input validation. Choose a location so the error message appears before any risky action.

## 11. Handling null, default, and nullable

Null values can make a configuration ambiguous if the module does not clearly distinguish required inputs from ignored ones.

### 11.1. Using nullable = false for Required Inputs

~~~hcl
variable "region" {
  description = "Deployment region"
  type        = string
  nullable    = false
}
~~~

`nullable = false` prevents the variable's own top-level value from being null. It does not automatically forbid null values in nested object attributes or collection elements.

If you need to forbid null inside child fields, use appropriate types/validations for that structure.

### 11.2. Defaults and Validation Must Be Consistent

~~~hcl
variable "retention_days" {
  type        = number
  default     = 30
  nullable    = false

  validation {
    condition     = var.retention_days >= 7 && var.retention_days <= 365
    error_message = "retention_days must be between 7 and 365 days."
  }
}
~~~

The default of 30 satisfies validation. When changing a default, re-check the condition so you do not create a self-contradictory default configuration.

### 11.3. Distinguishing Optional Object Attributes and Null

Optional attributes with defaults assign a value when the caller omits the field. If you need to distinguish "not provided" from "intentionally set to null", design types and defaults carefully, because optional attributes may convert missing/null values to the default depending on how they are declared.

Do not rely on this distinction unless the module genuinely needs it. A simpler interface is easier to use and easier to test.

## 12. Writing Useful error_message Values

Error messages are part of the module interface. Users need to know which condition failed and how to fix it.

A good message should:

- Name the relevant input.
- State the bounds or accepted set of values.
- Use clear units if applicable.
- Avoid unexplained internal jargon.
- Contain no secrets or sensitive values.
- Be actionable.

Good example:

~~~hcl
validation {
  condition     = var.port >= 1 && var.port <= 65535
  error_message = "port must be between 1 and 65535."
}
~~~

Poor example:

~~~hcl
validation {
  condition     = var.port >= 1 && var.port <= 65535
  error_message = "Invalid input."
}
~~~

The message "Invalid input" does not tell the user which input is wrong or how to fix it.

### 12.1. Do Not Put Secrets in Error Messages

If a variable contains a password, token, or private key, do not interpolate that value into the error message. Marking `sensitive = true` helps mask values in some outputs, but does not replace protecting state and plans.

Validation should describe the rule without revealing the value:

~~~hcl
variable "api_token" {
  type      = string
  sensitive = true

  validation {
    condition     = length(trimspace(var.api_token)) > 0
    error_message = "api_token must be provided."
  }
}
~~~

## 13. When Is Validation Evaluated?

Terraform evaluates variable validation once the variable's value is known. In cases where the value is still unknown because it is passed from another resource's or module's output, checking may be deferred until the value is determined.

This means:

- Literal or tfvars values are usually checked during plan.
- Values derived from resource-dependent expressions may only be known at a later stage.
- Validation cannot always report errors immediately at command startup.
- If a condition depends on resource state, a precondition/postcondition may express the right place more accurately.

Do not write validations assuming all inputs are always known at configuration parse time.

### 13.1. Unknown Values and Safe Expressions

When using functions that can fail such as `regex`, `cidrnetmask`, or list element access, use `can` or appropriate conditional structures so the condition does not raise unnecessary evaluation errors on invalid inputs.

Example:

~~~hcl
validation {
  condition     = can(cidrnetmask(var.vpc_cidr))
  error_message = "vpc_cidr must be a valid IPv4 CIDR."
}
~~~

For complex expressions, split into multiple validation blocks or use local values when appropriate for readability. Do not turn a condition into a long, hard-to-test processing block.

## 14. Distinguishing validation, precondition, postcondition, and check

Terraform has multiple checking mechanisms, each with a different target and timing.

| Mechanism | Where Placed | What It Checks | On Failure |
|---|---|---|---|
| Variable validation | Inside a variable block | Inputs passed by the user | Terraform reports an error and stops the related operation |
| Preconditions | Inside lifecycle of resource/data source; outputs have their own precondition | Assumptions that must hold before an operation or publishing a value | Terraform reports an error |
| Postconditions | Inside lifecycle of resource/data source; outputs have their own postcondition | Results after reading/creating/updating an object | Terraform reports an error |
| Check block | At module level | Monitoring conditions or assertions about the system | Emits a warning; does not block workflow like precondition |

### 14.1. Variable Validation Checks Inputs

Use when the rule is tied to the value passed by the caller:

~~~hcl
variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1
    error_message = "instance_count must be greater than or equal to 1."
  }
}
~~~

### 14.2. Precondition Checks Pre-Operation Assumptions

Use when the condition depends on a resource or data source:

~~~hcl
data "aws_subnet" "selected" {
  id = var.subnet_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_subnet.selected.id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.expected_vpc_id
      error_message = "Subnet must belong to the declared VPC."
    }
  }
}
~~~

In practice, choose reference expressions aligned with dependencies and the data source's evaluation capability. The goal is to confirm assumptions about the read object before the configuration relies on it.

### 14.3. Postcondition Checks Results

Postconditions are suitable when you need to confirm attributes after Terraform reads or creates a resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    postcondition {
      condition     = self.bucket == var.bucket_name
      error_message = "Bucket name after creation must match bucket_name."
    }
  }
}
~~~

A postcondition can use `self` to reference the object being checked. Choose conditions with practical value; do not repeat conditions already guaranteed by the provider schema if they add no value.

### 14.4. Check Blocks for Monitoring Conditions

Check blocks fit system assertions that the team wants to observe:

~~~hcl
check "service_endpoint" {
  data "http" "health" {
    url = var.health_check_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Health endpoint did not return HTTP 200."
  }
}
~~~

A check block emits warnings when assertions fail and does not replace validation/preconditions needed to block operations. For mandatory safety conditions before creating resources, use an appropriate blocking mechanism.

## 15. Complete Example: Validation for a Network Module

The example below combines multiple input types and rules. It requires Terraform 1.9.0 or higher because `public_subnet_cidrs` validation references `enable_public_subnets`.

~~~hcl
terraform {
  required_version = ">= 1.9.0, < 2.0.0"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "vpc_cidr" {
  description = "VPC IPv4 CIDR"
  type        = string
  nullable    = false

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "enable_public_subnets" {
  description = "Whether to create public subnets"
  type        = bool
  default     = false
}

variable "public_subnet_cidrs" {
  description = "Public subnet CIDRs"
  type        = list(string)
  default     = []

  validation {
    condition = !var.enable_public_subnets || (
      length(var.public_subnet_cidrs) > 0 &&
      alltrue([
        for cidr in var.public_subnet_cidrs : can(cidrnetmask(cidr))
      ])
    )
    error_message = "When public subnets are enabled, at least one valid IPv4 CIDR is required."
  }

  validation {
    condition     = length(distinct(var.public_subnet_cidrs)) == length(var.public_subnet_cidrs)
    error_message = "public_subnet_cidrs must not contain duplicate CIDRs."
  }
}

variable "tags" {
  description = "Tags applied to resources"
  type        = map(string)
  default     = {}

  validation {
    condition = alltrue([
      for key, value in var.tags :
      length(trimspace(key)) > 0 && length(trimspace(value)) > 0
    ])
    error_message = "Each tag requires a non-empty key and value."
  }
}
~~~

Each validation in the example has a specific role:

- `environment` restricts the environment set.
- `vpc_cidr` checks IPv4 CIDR syntax.
- `public_subnet_cidrs` checks the condition dependent on the subnet toggle flag and each element.
- The second validation checks for duplicate CIDRs.
- `tags` disallows empty keys/values.

The example does not yet check whether subnets fall inside the VPC CIDR or overlap with each other. Those are network rules requiring additional checks if demanded by the module; successful CIDR parsing should not be taken to mean the network topology is valid.

## 16. Testing Validation

Validation should be tested with both valid and invalid inputs. Running `terraform validate` alone is not enough to prove all input values satisfy the rules.

### 16.1. Checking Configuration

~~~bash
terraform fmt -recursive
terraform init -backend=false
terraform validate
~~~

These commands check formatting, download needed dependencies, and verify configuration validity. They do not replace running plan with representative input values.

### 16.2. Running Plan with Valid Inputs

~~~bash
terraform plan -var-file="dev.tfvars"
~~~

Use a tfvars file representative of the environment. If input validation passes, Terraform proceeds to generate the plan; reviewers still need to inspect the plan content.

### 16.3. Checking Invalid Inputs

You can create a test set of variables containing invalid cases:

- Environment outside the allowed set.
- Empty name or wrong pattern.
- Zero, negative, or non-integer counts.
- Invalid CIDR syntax.
- Empty list when the module requires elements.
- List with duplicate elements.
- `min_size` greater than `max_size`.
- Production with backup disabled.

When planning with those inputs, Terraform should report the corresponding validation errors. You do not need to apply to test inputs.

### 16.4. Using Terraform Test

Terraform provides the `terraform test` framework to test modules using test files. You can structure tests for valid cases and expected failures according to the capabilities of the Terraform version in use.

A test suite should verify:

- Valid inputs are accepted.
- Bad inputs are rejected.
- Error messages are clear.
- Defaults also satisfy validation.
- Important variable combinations are tested.
- Schema changes do not unintentionally loosen or tighten rules.

When writing tests, avoid testing only a single happy path. Edge cases usually catch validation bugs better.

### 16.5. Adding Checks to CI/CD

A pipeline can run:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
terraform plan -var-file="dev.tfvars"
~~~

Select steps suited to the repository and Terraform version. `terraform test` may require providers/plugins and a dedicated test environment. Plan needs credentials if the configuration accesses cloud APIs.

CI should validate inputs in representative environments, without printing secrets to logs. Production plans still require approval per deployment policy.

## 17. Common Mistakes When Writing Validation

### Using Only Type Constraints

`type = string` does not guarantee a name has a valid format. Add validation for content rules.

### Condition Does Not Return a Boolean

Condition must be a boolean expression. If a function can error, wrap it with `can` or use an appropriate expression to avoid unexpected evaluation errors.

### Overly Complex Regex

Regexes are hard to read and hard to fix. Use dedicated functions like `contains`, `startswith`, and `length` when they express the rule sufficiently.

### Error Message Lacks Fix Guidance

Generic messages force users to read HCL to guess. State the input, bounds, and specific units.

### Default Violates Validation

When adding a new validation, check existing defaults as well. A module can fail by itself even when users pass no variables.

### Confusing Variable Validation with Preconditions

Rules about input values belong in variable validation. Conditions about resources or provider-returned data belong in appropriate preconditions/postconditions.

### Using Cross-Variable Validation with Too Low a required_version

Cross-variable references in variable validation are supported starting in Terraform 1.9.0. If a module needs this capability, declare the corresponding minimum version or move the rule to a mechanism compatible with older versions.

### Assuming Validation Always Runs Immediately at Plan Start

Unknown values can cause validation to be deferred. If a condition needs evaluation after a resource is read or created, consider preconditions/postconditions.

### Treating Check Blocks as Blocking Conditions

Check blocks emit warnings when assertions fail and do not replace variable validation or preconditions needed to stop operations.

### Duplicate or Overly Strict Validation

Rules duplicated across layers easily drift out of sync. Place conditions near the input that owns them and only add checks at other layers when there is a reason.

### Using Validation to Replace Security Policies

Checking a port or CIDR does not prove a configuration is secure. Combine it with policies, IAM, network reviews, and real testing.

## 18. Input Validation Review Checklist

Before merging a module with new inputs or validation changes, verify:

- [ ] Type constraints reflect the exact shape of the data.
- [ ] All required inputs have clear descriptions.
- [ ] Strings are checked for emptiness, length, or patterns when needed.
- [ ] Numbers have bounds and integer checks when appropriate.
- [ ] Lists/maps check counts, keys, and elements.
- [ ] Objects check relationships between attributes.
- [ ] CIDRs and ports are checked appropriately for their data types.
- [ ] Cross-variable validation requires Terraform 1.9.0+ if used.
- [ ] nullable/default are consistent with validation.
- [ ] Error messages clearly state the condition and how to fix it.
- [ ] Error messages do not expose secrets.
- [ ] Tests cover valid, invalid, and edge cases.
- [ ] Variable validation is not confused with preconditions, postconditions, or checks.
- [ ] CI checks the configuration and representative inputs before apply.

## 19. Key Takeaways

Type constraints define data shape; variable validation checks content and business rules. Use validation for names, value sets, numeric bounds, list uniqueness, map keys/values, object structure, CIDRs, and relationships between inputs.

Condition must return a boolean and `error_message` should state clearly how to fix the issue. `nullable = false` controls null at the variable level, and defaults must also satisfy every validation. Starting in Terraform 1.9.0, variable validation can reference other variables; for older versions, use an object input or place the rule in an appropriate precondition.

Choose the checking mechanism based on the target: variable validation for inputs, preconditions for pre-operation assumptions, postconditions for results, and check blocks for monitoring conditions. Test both valid and invalid cases with plan/test in CI, then review plans before applying infrastructure.
