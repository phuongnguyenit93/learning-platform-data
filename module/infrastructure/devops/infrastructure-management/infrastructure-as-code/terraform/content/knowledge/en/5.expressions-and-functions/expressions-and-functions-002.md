# Using Arithmetic, Comparison, Logical Operators, and Conditional Expressions

**Chapter: Expressions and Functions**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and the dependency graph. Expressions are what allow a configuration to reflect system rules: calculating resource counts, comparing environments, enabling or disabling a component, and choosing values conditionally. Using properly typed and readable expressions makes plans predictable, reduces errors when inputs change, and supports controlled infrastructure deployment.

This lesson focuses on four syntax groups: arithmetic operators, comparison operators, logical operators, and conditional expressions. The examples use HCL in Terraform configuration files and illustrate how to combine expressions with input variables, locals, resources, and validation.

## 1. What Is an Expression in Terraform?

An expression is a part of a configuration that Terraform evaluates to produce a value. That value can be a number, string, boolean, list, map, object, or an unknown value at plan time.

Example:

~~~hcl
variable "environment" {
  type    = string
  default = "staging"
}

locals {
  instance_count = 2 + 1
  is_production  = var.environment == "prod"
  instance_type  = var.environment == "prod" ? "t3.large" : "t3.small"
}
~~~

In the example above:

- The arithmetic expression calculates the number of instances.
- The comparison expression returns a boolean value.
- The conditional expression chooses one of two instance types based on the environment.

Terraform evaluates expressions in the context of the configuration. An expression can reference an input variable with **var.region**, a local value with **local.resource_name**, a resource attribute with **aws_instance.web.id**, or results from data sources and modules. These references also create dependency relationships so Terraform can build the execution graph.

Data types are important. Arithmetic operators require numeric values; logical operators require boolean values; the condition of a conditional expression must be boolean. Terraform can perform some automatic type conversions when types are compatible, but you should declare variable types explicitly and keep expression branches the same type so the configuration is easy to understand.

## 2. Arithmetic Operators

Arithmetic operators perform calculations on numeric values. They are commonly used to compute capacity, machine counts, volume sizes, replica counts, or resource thresholds.

| Operator | Meaning | Example | Result |
|---|---|---|---|
| **+** | Addition | 2 + 3 | 5 |
| **-** | Subtraction | 8 - 3 | 5 |
| **\*** | Multiplication | 4 * 3 | 12 |
| **/** | Division | 10 / 2 | 5 |
| **%** | Modulo (remainder) | 10 % 3 | 1 |
| unary **-** | Negate number | -5 | -5 |

### 2.1. Computing in Locals

Suppose an environment has a base instance count and additional instances for background tasks. You can calculate the total using an expression:

~~~hcl
variable "web_instance_count" {
  type    = number
  default = 2
}

variable "worker_instance_count" {
  type    = number
  default = 1
}

locals {
  total_instance_count = var.web_instance_count + var.worker_instance_count
  estimated_monthly_hours = 24 * 30
}
~~~

**local.total_instance_count** can be reused across multiple resources or outputs in the same module. Placing shared expressions in locals avoids repeating formulas and helps readers understand the meaning of the numbers.

### 2.2. Modulo and Grouping Conditions

The **%** operator returns the remainder of a division. For example, it can check whether a number is divisible by 2:

~~~hcl
locals {
  is_even_worker_count = var.worker_instance_count % 2 == 0
}
~~~

If the worker count is 4, the expression returns **true**; if the worker count is 3, it returns **false**. This is just an illustrative calculation example; actual worker allocation depends on the architecture and service capabilities.

Division by zero is invalid and causes an error when Terraform evaluates the expression. If the denominator comes from an input variable, validate the variable's value range or design the expression so division is not performed when the denominator is invalid.

### 2.3. Do Not Use Plus for String Concatenation

In Terraform, the **+** operator is for arithmetic addition, not string concatenation. To concatenate strings, use the **format** function, template expressions, or appropriate string functions.

Example:

~~~hcl
variable "project" {
  type    = string
  default = "payments"
}

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  resource_prefix = format("%s-%s", var.project, var.environment)
}
~~~

**local.resource_prefix** has the value **payments-staging**. Using format clearly shows the intent to build a string and avoids confusion with arithmetic addition.

## 3. Comparison Operators

Comparison operators evaluate the relationship between two values and return a boolean (true or false). The result is commonly used in logical operators, conditional expressions, validation, or count and for_each attributes.

| Operator | Meaning | Example | Result |
|---|---|---|---|
| **==** | Equal | var.environment == "prod" | true if environment is prod |
| **!=** | Not equal | var.environment != "dev" | true if not dev |
| **>** | Greater than | var.instance_count > 1 | true if count is greater than 1 |
| **>=** | Greater than or equal | var.volume_size >= 100 | true if size is at least 100 |
| **<** | Less than | var.instance_count < 5 | true if count is less than 5 |
| **<=** | Less than or equal | var.max_connections <= 500 | true if limit does not exceed 500 |

### 3.1. Comparing Numbers

Comparisons can check resource limits:

~~~hcl
variable "volume_size_gb" {
  description = "Requested data volume size in GiB"
  type        = number
  default     = 80
}

locals {
  needs_large_volume = var.volume_size_gb > 100
  is_supported_size  = var.volume_size_gb >= 20 && var.volume_size_gb <= 500
}
~~~

**needs_large_volume** determines whether the volume exceeds the 100 GiB threshold. **is_supported_size** checks whether the value is between 20 and 500. The thresholds in the example are illustrative rules; actual limits must be based on the service type and system requirements.

### 3.2. Comparing Strings and Booleans

String comparisons are commonly used to check environments, regions, or tier names:

~~~hcl
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

locals {
  is_production = var.environment == "prod"
  is_primary_region = var.aws_region == "ap-southeast-1"
}
~~~

For booleans, you can compare directly or use the boolean variable itself in a condition. For example, **var.enable_backup == true** is equivalent to using **var.enable_backup** in a boolean context. Using it directly is usually more concise.

Compare values that have explicit types and the same meaning. Do not rely on implicit type conversion between strings and numbers for critical configuration decisions. If input data comes from a string that needs to be interpreted as a number, convert it intentionally with a function like **tonumber** and validate the value before using it.

## 4. Logical Operators

Logical operators combine or negate boolean conditions. They are useful when a configuration depends simultaneously on multiple criteria, such as environment, enabled features, and resource limits.

| Operator | Meaning | Example |
|---|---|---|
| **&&** | AND: true when both sides are true | var.enable_backup && var.environment == "prod" |
| **\|\|** | OR: true when at least one side is true | var.environment == "dev" \|\| var.environment == "test" |
| **!** | NOT: inverts a boolean value | !var.enable_public_access |

### 4.1. Combining Multiple Conditions

Suppose advanced backups are only enabled when the environment is production and backups are permitted:

~~~hcl
variable "environment" {
  type    = string
  default = "prod"
}

variable "enable_backup" {
  type    = bool
  default = true
}

variable "enable_public_access" {
  type    = bool
  default = false
}

locals {
  enable_advanced_backup = var.environment == "prod" && var.enable_backup
  allow_test_endpoint    = var.environment == "dev" || var.environment == "test"
  disable_public_access  = !var.enable_public_access
}
~~~

The first expression is true only when both conditions are true. The second expression is true when the environment is dev or test. The third expression inverts the value of the **enable_public_access** variable.

### 4.2. Basic Truth Table

| A | B | A && B | A \|\| B | ! A |
|---|---|---|---|---|
| true | true | true | true | false |
| true | false | false | true | false |
| false | true | false | true | true |
| false | false | false | false | true |

A truth table helps verify whether a compound condition behaves correctly for all expected cases. When there are many clauses, extract meaningful conditions into locals so the main expression remains readable.

### 4.3. Do Not Use && or || as a Null-Checking Mechanism

Do not assume **&&** and **||** will skip evaluating the other side when the result can already be determined. Terraform evaluates logical operands, so an expression like the following can fail when **var.network** is null:

~~~hcl
variable "network" {
  type = object({
    subnet_id = string
  })
  default = null
}

locals {
  network_has_subnet = var.network != null && var.network.subnet_id != ""
}
~~~

The right side can still access an attribute of a null value. Use a conditional expression to choose the appropriate branch or use the **try** function to handle dynamic access errors:

~~~hcl
locals {
  subnet_id  = var.network == null ? null : var.network.subnet_id
  has_subnet = local.subnet_id != null && local.subnet_id != ""
}
~~~

Here, the conditional expression selects null when there is no network; only the other branch accesses subnet_id. Then, has_subnet combines two comparisons on the normalized values. For uncertain data structures, you can use **try(var.network.subnet_id, null)** to provide a fallback value when attribute access raises a dynamic error.

## 5. Conditional Expressions

A conditional expression chooses one of two values based on the result of a boolean condition. General syntax:

~~~hcl
condition ? true_value : false_value
~~~

If condition is true, Terraform uses true_value; if false, Terraform uses false_value. The condition must be boolean. Both result branches must have the same type or be convertible to a common type.

### 5.1. Selecting Values by Environment

A common example is using a smaller machine type for development and a larger one for production:

~~~hcl
variable "environment" {
  type    = string
  default = "dev"
}

locals {
  application_instance_type  = var.environment == "prod" ? "t3.large" : "t3.small"
  application_instance_count = var.environment == "prod" ? 3 : 1
}
~~~

When environment is prod, Terraform chooses t3.large and 3 instances. For other environments, Terraform chooses t3.small and 1 instance. This rule can be centralized in locals so multiple resources share it.

### 5.2. Enabling or Disabling Resources with count

A conditional expression is commonly used to toggle a resource with count:

~~~hcl
variable "enable_monitoring" {
  description = "Whether to create the monitoring integration"
  type        = bool
  default     = true
}

resource "aws_cloudwatch_log_group" "application" {
  count = var.enable_monitoring ? 1 : 0

  name              = "/application/service"
  retention_in_days = 30
}
~~~

When enable_monitoring is true, the resource has one instance; when false, count equals 0 and the resource has no instances in the desired state. If the instance existed from a previous apply, the plan will propose deleting it. Because count creates a list of instances, when referencing a resource with count, you must use an index like **aws_cloudwatch_log_group.application[0]** and only access that element when you are sure the resource exists.

For multiple resources toggled together, consider grouping them into a module and controlling the module with count or for_each. This keeps dependent components within a single configuration unit.

### 5.3. Returning null to Omit an Optional Attribute

Some resource attributes accept null to indicate that the configuration does not provide a value, and Terraform handles it using the default or omits the attribute according to the provider's schema.

~~~hcl
variable "custom_kms_key_arn" {
  description = "Optional KMS key ARN"
  type        = string
  default     = null
}

variable "enable_custom_encryption" {
  type    = bool
  default = false
}

locals {
  selected_kms_key = var.enable_custom_encryption ? var.custom_kms_key_arn : null
}
~~~

In this example, locals only illustrate forwarding an optional value. If custom encryption is enabled, the input workflow must ensure the key ARN is provided. For actual resources, check provider documentation to see whether the attribute accepts null, has a default value, or forces resource replacement. null does not mean an empty string, 0, or boolean false; it represents the absence of a value.

### 5.4. Data Types of the Two Branches

Terraform needs to determine a single result type for a conditional expression. For example, having both branches be strings or both be numbers is predictable:

~~~hcl
locals {
  replica_count = var.environment == "prod" ? 3 : 1
  instance_type = var.environment == "prod" ? "t3.large" : "t3.small"
}
~~~

If the two branches have different types, Terraform may convert one branch to a common type if possible. However, do not rely on subtle conversion behavior, as it can make the resulting value different from what the author expected. Make both branches the same type and declare variable types explicitly.

## 6. Operator Precedence and Parentheses

When an expression has multiple operators, Terraform applies precedence rules. Operators with higher precedence are processed first. The table below lists them from highest to lowest:

| Order | Operator | Group |
|---:|---|---|
| 1 | **!**, unary **-** | Logical NOT, numeric negation |
| 2 | **\***, **/**, **%** | Multiplication, division, modulo |
| 3 | **+**, **-** | Addition, subtraction |
| 4 | **>**, **>=**, **<**, **<=** | Ordering comparison |
| 5 | **==**, **!=** | Equality and inequality comparison |
| 6 | **&&** | Logical AND |
| 7 | **\|\|** | Logical OR |
| 8 | **? :** | Conditional expression |

Example:

~~~hcl
variable "instance_count" {
  type    = number
  default = 2
}

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  result_a = 2 + 3 * 4
  result_b = (2 + 3) * 4
  is_valid = var.instance_count >= 1 && var.instance_count <= 10
  use_large = var.environment == "prod" || var.environment == "staging"
}
~~~

result_a equals 14 because multiplication is performed before addition. result_b equals 20 because parentheses force addition to run first. Parentheses are also useful when combining complex conditions:

~~~hcl
variable "environment" {
  type    = string
  default = "staging"
}

variable "backup_supported" {
  type    = bool
  default = true
}

locals {
  should_enable_backup = (var.environment == "prod" || var.environment == "staging") && var.backup_supported
}
~~~

Here, backup is only enabled if the environment is production or staging, and the service also supports backup. Parentheses clearly express condition grouping and reduce the risk of misunderstanding.

## 7. Combining Operators, Conditionals, and Terraform Functions

Operators can be combined with Terraform functions to write concise expressions. Functions perform a transformation or query a value; operators and conditionals decide how to use that result.

Example:

~~~hcl
variable "subnet_cidrs" {
  type    = list(string)
  default = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "environment" {
  type    = string
  default = "dev"
}

locals {
  subnet_count = length(var.subnet_cidrs)
  has_subnets  = length(var.subnet_cidrs) > 0
  selected_subnet_cidr = local.has_subnets ? var.subnet_cidrs[0] : null
  is_production = contains(["prod", "production"], lower(var.environment))
}
~~~

In the example, **length** returns the number of elements in the list; the comparison checks whether the list has elements; the conditional only accesses the first element when the list is non-empty; **contains** checks whether the environment is in the supported set of values; **lower** normalizes the string before comparison.

Two functions, **try** and **can**, are especially useful when handling data that might be missing or malformed:

- **try(expr1, expr2, ...)** returns the result of the first expression that does not raise a dynamic error.
- **can(expr)** returns true if the expression can be evaluated without raising an error; commonly useful in validation.

Example validating a CIDR:

~~~hcl
variable "network_cidr" {
  description = "Network range in CIDR notation"
  type        = string

  validation {
    condition     = can(cidrhost(var.network_cidr, 0))
    error_message = "network_cidr must be a valid CIDR range."
  }
}
~~~

can does not replace validating the business meaning of the CIDR; it only determines whether the function call expression can be evaluated. After syntax is valid, the system still needs to verify that the network range fits the architecture and does not conflict with other networks.

## 8. Unknown Values in Plan

Not every expression can compute a final value immediately when running terraform plan. An attribute that only exists after the provider creates a resource may be represented as unknown, usually displayed as **(known after apply)**.

For example, the ARN of a newly created resource does not exist before apply. If another expression depends on that ARN, Terraform can keep the result in an unknown state during plan and compute it once the provider returns the result.

This is not necessarily an error. It reflects the resource dependency order. However, if an unknown value is used where the number of instances or for_each keys must be known ahead of time, Terraform cannot plan because it cannot determine the structure of resources to create. In that case, design stable inputs and separate deployment stages if truly necessary.

With conditional expressions, if the condition is unknown at plan time, Terraform cannot know which branch is chosen and the result may also be unknown. Therefore, conditions that determine resource counts or identities should rely on input variables or data available before apply whenever possible.

## 9. Comprehensive Example: Configuring an Application Environment

The following example combines arithmetic, comparison, logical operators, and conditional expressions to select configuration by environment:

~~~hcl
variable "environment" {
  type = string
}

variable "base_instance_count" {
  type    = number
  default = 1

  validation {
    condition     = var.base_instance_count >= 1 && var.base_instance_count <= 10
    error_message = "base_instance_count must be between 1 and 10."
  }
}

variable "enable_backup" {
  type    = bool
  default = true
}

locals {
  is_production    = var.environment == "prod"
  is_preproduction = var.environment == "staging"

  instance_count = var.base_instance_count + (local.is_production ? 2 : 0)
  instance_type  = local.is_production ? "t3.large" : "t3.small"

  backup_enabled     = (local.is_production || local.is_preproduction) && var.enable_backup
  monitoring_enabled = local.is_production || local.is_preproduction
}
~~~

Assuming inputs are environment = prod and base_instance_count = 2, Terraform computes:

| Expression | Result | Explanation |
|---|---:|---|
| local.is_production | true | Environment equals prod |
| local.instance_count | 4 | 2 base instances plus 2 additional instances |
| local.instance_type | t3.large | Production branch selected |
| local.backup_enabled | true if enable_backup is true | Production allows backup and input is enabled |
| local.monitoring_enabled | true | Production belongs to the group requiring monitoring |

If the environment is dev, the additional instance count is 0, the machine type is t3.small, and backup and monitoring are disabled according to the example logic. In real systems, these policies must be designed based on operational requirements, cost, and availability.

## 10. Testing and Debugging Expressions

When an expression returns an unexpected result, you can check in sequence:

1. Confirm the type of each variable and the actual values passed by the pipeline.
2. Split complex expressions into multiple locals with descriptive names.
3. Add parentheses to clarify evaluation order.
4. Check for null operands, unknown values, and division with a zero denominator.
5. Check whether logical conditions are accessing an attribute that might be absent.
6. Use **terraform console** to test expressions in the module context.
7. Run **terraform validate** and **terraform plan** with the exact set of environment variables.

For example, you can open the console in the root module directory:

~~~bash
terraform console
~~~

Then enter simple expressions to inspect the results:

~~~hcl
2 + 3 * 4
var.environment == "prod"
var.instance_count >= 1 && var.instance_count <= 10
var.environment == "prod" ? 3 : 1
~~~

terraform console helps test how Terraform evaluates expressions, but it does not replace reviewing the plan. Only the plan shows the impact of expressions on actual resources and which values remain unknown.

## 11. Common Errors and How to Fix Them

| Error | Cause | How to Handle |
|---|---|---|
| Using **=** instead of **==** | Confusing assignment in configuration with comparison | Use **==** in equality check expressions |
| Using **+** to concatenate strings | Treating + as a string concatenation operator | Use format, templates, or string functions |
| Division raises an error | Denominator is 0 or not a number | Validate input and ensure the denominator is valid |
| Logical expression fails on null | Using && as short-circuit protection for attribute access | Use a conditional or try to handle potentially absent attributes |
| Conditional raises type error | Both result branches are incompatible | Explicitly convert both branches to the same type |
| Expression is too hard to read | Combining many calculations and conditions in one line | Split into clearly named locals and add parentheses |
| count cannot be determined in plan | Value determining count is only available after apply | Use stable inputs known before plan or split workflow into stages |
| Referencing a non-existent resource element | Resource uses count = 0 while index 0 is still accessed | Guard the reference with a conditional and ensure absent instances are not accessed |

## 12. Conclusion

Arithmetic operators compute infrastructure parameters; comparison operators produce conditions; logical operators combine conditions; conditional expressions select values or toggle components based on input state. When combined with locals, input variables, and Terraform functions, these expressions make configurations reusable across environments while clearly expressing deployment rules.

Pay attention to data types, precedence, null and unknown values, as well as the limitations of logical operators when accessing potentially absent attributes. Break complex expressions into readable steps, and verify with console, validate, and plan before apply to keep infrastructure management controlled and predictable.
