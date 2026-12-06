# Validating Value Domains and Cross-Input Constraints

Infrastructure as Code (IaC) inputs determine which resources are created and how they are configured. A value may have the correct data type yet still be invalid for the environment. For example, a replica count of type number with a value of 0 may be unsuitable for a service that always needs at least one replica; two values min and max may both be numbers, yet min being greater than max produces a conflicting configuration.

Therefore, input validation must check both **the value domain of each field** and **relationships across multiple fields**. Early validation catches misconfigurations before the tool calls APIs or modifies infrastructure, while making errors easier to understand for configuration authors and pipelines.

## 1. Layers of input validation

An IaC input can be validated across multiple layers:

1. **Syntax:** whether the configuration file conforms to the language syntax.
2. **Data types and structure:** whether values match the types and structures required by the module.
3. **Value domains:** whether values fall within allowed ranges, such as a count between 1 and 10 or an environment in a defined list.
4. **Cross-field constraints:** whether values are consistent with one another, such as min_size not exceeding max_size.
5. **Platform conditions:** whether values are accepted by the service or provider, such as whether the deployment region supports the selected machine type.
6. **Operational and security conditions:** whether the input combination satisfies organizational policies, such as requiring backups and encryption in production.

These layers complement one another. A configuration can pass syntax and type checks yet still be rejected by the API because a region does not support a resource type. Likewise, the API may accept a configuration that still violates internal operational rules.

## 2. Defining input data types and structures

In Terraform, input variables can declare data types to describe the shape of values the module accepts:

| Type | Purpose | Example |
|---|---|---|
| string | Text, names, region codes, or identifiers | environment name |
| number | Counts, capacities, or thresholds | replica count |
| bool | True/false value | enable backups |
| list(type) | Ordered list | list of subnet CIDRs |
| set(type) | Collection of unique values | list of allowed regions |
| map(type) | Key-value pairs of the same type | tags or per-region config |
| object({...}) | Record with defined attributes | deployment config containing environment, replicas, and backup |
| tuple([...]) | List with element types defined by position | fixed-structure tuple of values |

Example input declarations:

~~~hcl
variable "replica_count" {
  description = "Number of application replicas"
  type        = number
  nullable    = false
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  nullable    = false
}

variable "tags" {
  description = "Tags applied to managed resources"
  type        = map(string)
  default     = {}
}
~~~

Data types allow Terraform to check and convert values according to the language's type rules. Some values can be automatically converted—for example, a numeric string may be converted to a number in certain contexts. Therefore, do not rely on implicit conversions as a substitute for explicitly defining the desired type and value domain.

The nullable attribute controls whether a variable may accept null. Setting nullable to false is useful when the module requires a concrete value. However, it does not replace checks for empty strings, empty lists, or out-of-range values.

## 3. Validating the value domain of a single input

A value domain defines which values are acceptable for an input. In Terraform, validation blocks inside a variable declaration allow writing custom conditions and error messages.

### Checking numeric ranges

For example, the replica count must be between 1 and 10:

~~~hcl
variable "replica_count" {
  type        = number
  description = "Number of application replicas"

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10
    error_message = "replica_count must be between 1 and 10."
  }
}
~~~

The condition must evaluate to true or false. If the value falls outside the allowed range, Terraform reports an error with the declared message.

### Checking allowed value lists

For the deployment environment, a team might allow only dev, staging, and production:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["dev", "staging", "production"],
      var.environment
    )
    error_message = "environment must be dev, staging, or production."
  }
}
~~~

Validating against an allowed list prevents typos or environment names not supported by the organization.

### Checking strings and formats

Resource names typically must be non-empty and follow a naming convention:

~~~hcl
variable "name_prefix" {
  type = string

  validation {
    condition     = length(trimspace(var.name_prefix)) > 0
    error_message = "name_prefix must not be empty or whitespace."
  }

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.name_prefix))
    error_message = "name_prefix must start with a lowercase letter and contain 3 to 20 lowercase letters, digits, or hyphens."
  }
}
~~~

The can function turns evaluation errors from expressions like regex into false, so validation returns a clear error message. The rule in the example is a module convention; actual naming limits also depend on the target service.

### Checking CIDRs

A variable containing an IPv4 CIDR can be checked using the cidrnetmask function:

~~~hcl
variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR range."
  }
}
~~~

This check verifies CIDR format and parsability. It does not prove that the network range does not overlap with another VPC, stays within platform limits, or fits the overall network diagram. Those conditions must be checked at a higher layer.

## 4. Validating lists, maps, and objects

For collection inputs, in addition to element types, you often need to check element count, uniqueness, and relationships among elements.

For example, a list of subnet CIDRs must have at least two elements and contain no duplicate values:

~~~hcl
variable "subnet_cidrs" {
  type = list(string)

  validation {
    condition     = length(var.subnet_cidrs) >= 2
    error_message = "At least two subnet CIDR ranges must be provided."
  }

  validation {
    condition     = length(var.subnet_cidrs) == length(distinct(var.subnet_cidrs))
    error_message = "subnet_cidrs must not contain duplicate values."
  }
}
~~~

The distinct function removes duplicate elements from a list. Comparing the length before and after deduplication detects repeated values.

For maps, you can check required keys or restrict the allowed key set. For example, a module may require a tags map to contain Owner and Environment keys. For objects, you can group related values into one structure to make cross-field rules easier to check.

Example input structure for a deployment:

~~~hcl
variable "deployment" {
  type = object({
    environment   = string
    min_replicas  = number
    max_replicas  = number
    enable_backup = bool
  })
}
~~~

The object makes it clear that these values together describe a single deployment configuration. Module callers pass one object with defined attributes instead of several disconnected variables.

## 5. Cross-input constraints

Some rules can only be evaluated when looking at multiple inputs together. For example:

- min_replicas must be less than or equal to max_replicas.
- The production environment must have at least two replicas.
- The production environment must enable backups.
- If private endpoints are enabled, a private subnet must be provided.
- If customer-managed key encryption is enabled, a key identifier must be supplied.

You can place related values inside one object and validate them together in a validation block:

~~~hcl
variable "deployment" {
  type = object({
    environment   = string
    min_replicas  = number
    max_replicas  = number
    enable_backup = bool
  })

  validation {
    condition = (
      var.deployment.min_replicas >= 1 &&
      var.deployment.max_replicas >= var.deployment.min_replicas &&
      var.deployment.max_replicas <= 20
    )
    error_message = "Replica counts must satisfy 1 <= min_replicas <= max_replicas <= 20."
  }

  validation {
    condition = (
      var.deployment.environment != "production" ||
      (
        var.deployment.min_replicas >= 2 &&
        var.deployment.enable_backup
      )
    )
    error_message = "Production deployments require at least two minimum replicas and backups enabled."
  }
}
~~~

These two validation blocks check two kinds of relationships. The first rule ensures a valid replica range; the second enforces additional requirements for production. If the environment is dev or staging, the production condition branch does not have to hold.

Grouping tightly coupled inputs into an object often makes the module interface easier to understand. However, do not bundle every variable into one large object if they belong to different features or lifecycles. Input structures should reflect real configuration boundaries.

### When inputs are declared as separate variables

Starting in Terraform 1.9.0, variable validation conditions can reference other objects, including other input variables. This allows direct checking of some cross-variable rules:

~~~hcl
variable "environment" {
  type = string
}

variable "min_replicas" {
  type = number

  validation {
    condition = (
      var.environment != "production" ||
      var.min_replicas >= 2
    )
    error_message = "Production requires at least two minimum replicas."
  }
}
~~~

If you need to support older Terraform versions, you can group related values into an object or place the rule in a precondition on the appropriate resource or module. When using a precondition, the condition is evaluated during resource evaluation and can depend on data only known at that stage.

## 6. Validating resource-dependent conditions

Not every condition can be checked solely from input values. Some rules require knowing resource state or attributes:

- Whether the deployment region supports the selected machine type.
- Whether the security group belongs to the right VPC.
- Whether a subnet resides in the network the module expects to use.
- Whether the encryption key is available and the execution identity has permission to use it.

These conditions may require data sources, computed attributes, or query results from the provider. In Terraform, precondition and postcondition blocks allow attaching checks to the appropriate resource or output.

For example, a resource can verify that the production environment is not deployed with fewer than two minimum replicas:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition = (
        var.environment != "production" ||
        var.min_replicas >= 2
      )
      error_message = "Production requires at least two minimum replicas."
    }
  }
}
~~~

This example illustrates where a precondition can be placed; in a real design, a replica rule may fit better in a module that manages an instance group or scalable service. A precondition is evaluated before creating or updating the corresponding resource.

Providers also perform their own checks according to schemas and APIs. For example, a provider may check formats, size limits, or required attributes. Module-level checks remain necessary to produce messages aligned with organizational rules, though they do not replace final platform validation.

## 7. Designing helpful error messages

A good validation should explain which value is wrong and how to fix it. A message like “invalid input” is too generic, forcing users to hunt for the cause in configurations or logs.

Messages should:

- Name the relevant variable or attribute.
- State the allowed value domain or rule to follow.
- State the relationship between values if it is a cross-variable error.
- Avoid putting secrets or sensitive data in the message.
- Use consistent wording across modules and pipelines.

Examples:

| Unclear message | More helpful message |
|---|---|
| Invalid value | replica_count must be between 1 and 10. |
| Bad configuration | max_replicas must be greater than or equal to min_replicas. |
| Missing field | encryption_key_id is required when customer-managed encryption is enabled. |
| Wrong environment | environment must be dev, staging, or production. |

With multiple validations, split them by rule so users know which condition failed. An overly long expression combining many conditions can be hard to maintain and produce error messages that do not accurately pinpoint the cause.

## 8. Integrating input validation into CI/CD workflows

Input validation should occur before modifying infrastructure. An IaC pipeline can be structured as follows:

~~~mermaid
flowchart TD
    A["Pull request / code change"] --> B["Format and lint"]
    B --> C["Validate syntax and types"]
    C --> D["Run validation and policy checks"]
    D --> E["Plan / evaluate dependencies"]
    E --> F["Review and approve"]
    F --> G["Apply"]
    G --> H["Verify state"]
~~~

Each step serves a distinct purpose:

1. **Format and lint:** keep configurations consistent and catch style issues or risky patterns.
2. **Validate:** verify syntax, schemas, and parts of configuration structure.
3. **Input checks:** provide representative environment variables or test cases to evaluate value domains and constraints.
4. **Policy check:** verify organizational rules such as mandatory encryption, region restrictions, or disallowing public access.
5. **Plan:** see what infrastructure operations the input values produce.
6. **Approve and apply:** execute only after the plan aligns with goals and control procedures.
7. **Verify:** inspect actual resources and operational signals after deployment.

The terraform validate command checks configuration in an initialized working directory; it does not replace terraform plan with actual input values. Validations that depend on variable values are typically evaluated when Terraform has sufficient inputs, such as during plan. Therefore, the pipeline needs to supply appropriate environment variables or variable files for each environment.

## 9. Testing value domains and constraints

A good test suite should cover valid values, boundary values, and invalid values:

| Rule | Values to test | Expected result |
|---|---|---|
| replica_count from 1 to 10 | 1 and 10 | Accepted |
| replica_count from 1 to 10 | 0 and 11 | Rejected |
| environment in allowed list | dev, staging, production | Accepted |
| environment in allowed list | test or empty string | Rejected |
| min_replicas does not exceed max_replicas | min = 2, max = 5 | Accepted |
| min_replicas does not exceed max_replicas | min = 6, max = 5 | Rejected |
| production requires backup | production with backup enabled | Accepted |
| production requires backup | production with backup disabled | Rejected |

Additional cases to test:

- Null values if the variable allows null.
- Whitespace-only strings.
- Empty lists, lists with duplicate elements, and overly long lists.
- Wrong data types or values subject to implicit conversion.
- Input combinations across different environments.
- Values valid at the module level but unsupported by the target platform.

With Terraform, you can use the built-in test framework to verify modules and input scenarios. Tests can verify plans or evaluation results without applying real resources if the test structure and providers allow it. For rules that depend on real APIs or resources, integration testing in an appropriate environment is needed.

## 10. Common mistakes and how to avoid them

| Mistake | Consequence | Prevention |
|---|---|---|
| Declaring types without domain checks | Accepts type-valid values that break business rules | Add validations for ranges, lists, and formats |
| Checking variables individually | Misses conflicting input combinations | Group related values in objects or use cross-variable validation |
| Using careless default values | Environments may be created with unsuitable settings | Define defaults intentionally and test every environment |
| Generic error messages | Hard to locate and fix issues | Name the variable, domain, and violated relationship |
| Running only validate | Fails to evaluate all value-dependent validations | Run plan with inputs representative of the environment |
| Duplicating rules across modules | Rules may drift out of sync after updates | Place validation at the responsible input boundary |
| Putting secrets in error messages or logs | Can expose sensitive data | Report only field names and conditions, never secret values |
| Assuming module validation replaces API validation | Can miss platform limits | Combine module, provider, and policy checks with real verification |

## 11. Principles for maintainable input organization

- Specify concrete data types for all important variables.
- Use explicit value domains for counts, names, regions, machine types, and choice lists.
- Group tightly related values into objects when that makes the module interface clearer.
- Enforce cross-variable constraints at the layer that has sufficient context and at the right stage.
- Separate pure input checks from checks requiring platform queries.
- Write error messages that clearly state the condition to fix.
- Define defaults intentionally and test cases where callers omit inputs.
- Provide tests for valid values, boundaries, invalid values, and key combinations.
- Run validate, plan, and policy checks in CI/CD before apply.
- Never include secrets in error messages, outputs, or test logs.

Value-domain validation keeps each input within supported bounds; cross-field constraints ensure the entire configuration forms a consistent combination. When both validation layers are placed appropriately and executed in the pipeline, teams catch misconfigurations before they become infrastructure changes while making IaC modules easier to use and more reliable.
