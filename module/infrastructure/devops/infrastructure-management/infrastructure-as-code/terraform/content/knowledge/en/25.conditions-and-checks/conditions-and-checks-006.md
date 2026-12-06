# Designing Error Messages with Context and Specific Fix Guidance

## Why Do Error Messages Need Context?

Terraform can check input values, conditions before operating on resources, results after providers process operations, and certain operational conditions to monitor. When a condition fails, the error or warning message is the communication channel between the module and its users. A message that merely says `Invalid configuration` does not tell the operator which variable is wrong, what value is being used, what is expected, or where to fix it.

A useful message needs to be tied to the configuration context: the relevant variable, resource, or environment name; the value or condition checked; the expected rule; and the next actionable step. For example, instead of saying "Invalid CIDR", state which value `vpc_cidr` received, what format is accepted, and where to update that value.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, contextual messages shorten diagnostic time when running `terraform plan`, make modules easier to use, and help CI/CD pipelines provide actionable feedback. However, you must choose the right checking mechanism: some conditions must block plan/apply, whereas others should only emit warnings for operations teams to monitor.

## Three Components of an Actionable Message

A clear error message typically answers three questions:

1. **What is being checked?** Name the variable, resource, module, endpoint, or environment.
2. **What is the specific problem?** State the current value or unmet condition and the expected rule.
3. **What should the user do next?** Point to the variable, file, module, resource, or procedure to check.

Weak message example:

```hcl
error_message = "Invalid port."
```

Better message:

```hcl
error_message = "app_port received value ${var.app_port}; TCP port must be between 1 and 65535. Update app_port in the tfvars file or module call for the target environment."
```

The second message tells readers the current value, the valid range, and where to make the fix. If you cannot pinpoint the exact source file because the module is used in multiple ways, name the input variable or module call instead of guessing a path.

Do not include secrets, tokens, passwords, private keys, or personal data in messages. A contextual error does not mean printing all input data; display only non-sensitive values truly needed for diagnosis.

## Choosing the Right Checking Mechanism in Terraform

Terraform provides several checking mechanisms with different evaluation times and impact levels.

| Mechanism | Where Declared | When Evaluated? | When Condition Is False |
|---|---|---|---|
| Variable validation | `validation` inside `variable` | When Terraform validates input values | Reports an error and blocks continuing the operation |
| Preconditions | `precondition` inside `lifecycle` | Before Terraform executes an operation on a resource/data/module | Reports an error and blocks the condition-dependent operation |
| Postconditions | `postcondition` inside `lifecycle` | After Terraform reads or operates on the corresponding resource/data | Reports an error; dependent steps may be blocked, though the prior operation may have already occurred |
| Check assertions | `assert` inside a `check` block | At the end of plan/apply once needed data is ready | Emits a warning; not used as a mandatory condition to block apply |

These mechanisms were introduced across several Terraform releases: preconditions and postconditions arrived in Terraform 1.2; `check` blocks arrived in Terraform 1.5; variable validation referencing other variables in the same module arrived in Terraform 1.9. Set `required_version` to match the configuration features in use and align CLI versions between developer machines and CI/CD.

Choose validation for the input contract, preconditions for conditions that must hold before an operation, postconditions to verify results after an operation, and check blocks for warning-level operational checks. Do not use a check block instead of validation or a precondition if a false condition must prevent infrastructure changes.

## Writing Variable Validation with Specific Messages

Variable validation checks input values before Terraform uses them for planning. This is the right place to check value ranges, formats, names, or limits required by the module.

### Checking Port Numbers

```hcl
variable "app_port" {
  description = "TCP port used by the application."
  type        = number

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port received value ${var.app_port}; TCP port must be between 1 and 65535. Fix app_port in the tfvars file or module call."
  }
}
```

The condition is a boolean expression. If the value falls outside the allowed range, Terraform halts with a message identifying the variable, value, and valid range.

### Checking CIDR Format

```hcl
variable "vpc_cidr" {
  description = "VPC IPv4 CIDR range."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr '${var.vpc_cidr}' is not a valid IPv4 CIDR. Enter a range such as 10.20.0.0/16."
  }
}
```

The `cidrnetmask` function returns the subnet mask of a valid IPv4 CIDR and errors if the string is invalid; `can` turns that evaluation error into a boolean result for validation. The message should guide the user to the right input and provide a format example, without claiming that the CIDR definitely does not overlap another network if the module does not check for overlap.

### Checking a List of Supported Values

```hcl
variable "instance_type" {
  description = "EC2 instance type supported by the module."
  type        = string

  validation {
    condition = contains([
      "t3.micro",
      "t3.small",
      "t3.medium"
    ], var.instance_type)

    error_message = "instance_type '${var.instance_type}' is not supported by the module. Choose one of: t3.micro, t3.small, or t3.medium."
  }
}
```

The list in validation must reflect the real module contract. If the module supports different instance types by region or account, do not present a misleading fixed list; validate against data and rules the module can actually determine.

## Checking Relationships Between Multiple Values

An individual value can be valid on its own yet invalid in combination with another value. For example, `max_size` must be greater than or equal to `min_size`; a subnet must belong to the chosen VPC; or the application port must fall within the range allowed by the security group.

Starting with Terraform 1.9, variable validation can reference other variables in the same module. Example:

```hcl
variable "min_size" {
  type    = number
  default = 1
}

variable "max_size" {
  type    = number
  default = 3

  validation {
    condition     = var.max_size >= var.min_size
    error_message = "max_size (${var.max_size}) must be greater than or equal to min_size (${var.min_size}). Check the min_size/max_size pair for this environment."
  }
}
```

If older Terraform versions must be supported, place the relational check in an appropriate precondition instead of cross-referencing variables inside variable validation. Wherever it lives, the message needs to mention both values because displaying `max_size` alone would not explain the cause.

## Using Preconditions to Block Operations When Baseline Conditions Fail

Preconditions fit conditions that must be true before Terraform creates or updates a resource. They can check relationships between resources, data sources, and selected inputs.

For example, an application accepts `vpc_id` and `subnet_id`. Both may be valid strings, yet the subnet might belong to a different VPC.

```hcl
variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

data "aws_subnet" "selected" {
  id = var.subnet_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.vpc_id
      error_message = "Subnet '${var.subnet_id}' belongs to VPC '${data.aws_subnet.selected.vpc_id}', whereas the module requires VPC '${var.vpc_id}'. Choose a subnet in the right VPC or fix vpc_id in the module call."
    }
  }
}
```

If the relationship is wrong, Terraform reports an error before attempting to create the instance. The message points out the chosen subnet, the subnet's actual VPC, and the VPC the module expects.

Preconditions should check conditions meaningful to the resource. Do not duplicate simple checks already handled by variable validation if that only creates redundant messages. Use preconditions when you need data from a data source, another resource, or a relationship evaluable only in the resource context.

## Using Postconditions to Check Results After an Operation

Postconditions verify an attribute after Terraform reads or operates on a resource/data source. They fit when the module must ensure the provider returns a result satisfying a condition.

For example, a load balancer must have a DNS name after being created:

```hcl
resource "aws_lb" "application" {
  name               = "orders-api"
  internal           = true
  load_balancer_type = "application"
  subnets            = var.private_subnet_ids

  lifecycle {
    postcondition {
      condition     = self.dns_name != ""
      error_message = "Load balancer '${self.name}' did not return a DNS name after the provider read its state. Check load balancer status, subnets, and provider permissions."
    }
  }
}
```

In a postcondition, `self` references attributes of the resource or data object being inspected. If the condition fails after the provider has created or updated the resource, that operation may already have occurred; Terraform does not automatically roll back the newly created resource. Steps depending on the resource can be blocked to avoid continuing deployment on an unsatisfactory result.

Postcondition messages should make clear that this is a post-operation result error. Do not tell the user to "fix input" if the real cause could be the provider, permissions, API, or service state.

## Using Check Blocks for Operational Warnings

A `check` block contains one or more assertions to inspect conditions at the end of plan/apply. If an assertion fails, Terraform emits a warning while still allowing the workflow to continue. This is a key distinction from variable validation, preconditions, and postconditions.

Example checking an application endpoint:

```hcl
terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.0"
    }
  }
}

variable "application_url" {
  description = "Application health endpoint URL."
  type        = string
}

check "application_health" {
  data "http" "application" {
    url = var.application_url
  }

  assert {
    condition     = data.http.application.status_code == 200
    error_message = "Health endpoint '${var.application_url}' returned HTTP ${data.http.application.status_code}; expected HTTP 200. Check service, routes, security groups, and rollout status."
  }
}
```

If the endpoint does not return HTTP 200, the assertion creates a warning for operators to review. Because check assertions do not block apply, do not use them for mandatory rules like "subnet must belong to the right VPC" or "do not deploy if encryption is disabled." Mandatory rules require validation or preconditions.

Note: errors when querying a data source or provider errors can emit separate diagnostics; the warning semantics of a check apply to a failed assertion. Distinguish an assertion warning from an inability to read the assertion's input data.

## Writing Contextual error_message Without Exposing Secrets

Terraform lets you interpolate expressions into `error_message`. This is helpful for displaying actual values, but do not automatically embed every variable into messages.

Display:

- Relevant input variable name or resource address.
- Non-sensitive value causing the error.
- Expected range or condition.
- Environment or component name if known and necessary.
- Specific fix guidance at the module call, variable file, or resource configuration level.

Do not display:

- Passwords, tokens, private keys, access keys, or connection strings containing secrets.
- The entire input object if only one attribute is needed for diagnosis.
- State contents, provider responses, or large payloads that might hold private data.
- Unverified values stated as though they were the guaranteed root cause.

For example, with a sensitive variable, the message should only state that the secret was not supplied or does not meet required criteria; do not interpolate the secret value itself into `error_message`.

```hcl
variable "database_password" {
  description = "Database password provided from secret manager."
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.database_password) >= 16
    error_message = "database_password must be at least 16 characters long. Check the secret in the secret management system; do not place secret values in logs or tfvars files."
  }
}
```

This message states the requirement and where to check without leaking the password. `sensitive = true` helps restrict display of some values in the CLI, but does not replace protecting state, logs, plan artifacts, and backends.

## Using can and try for Their Intended Purpose

`can` is useful when checking whether an expression evaluates without error, such as validating CIDR syntax or string format. It suits variable validation because expression errors are turned into `false`.

`try` is useful when normalizing heterogeneously structured data or intentionally choosing a fallback value. Do not use `try` to silently replace every bad input with a default value and continue deploying.

Example of not hiding errors:

```hcl
variable "config" {
  type = map(any)
}

locals {
  # Avoid if app_port is required: a missing key will silently fall back to 8080.
  selected_port = try(var.config["app_port"], 8080)
}
```

If `app_port` is a required input, declare its type and validation to specify accepted values clearly. Default values should only be used when that behavior is intentionally designed and documented in the module contract. `try` does not replace range checking: if the key exists but holds an invalid port, validation still needs to catch it.

## Handling Unknown Values at Plan Time

Some values are only returned by the provider after resource creation. During plan, conditions using those values may be undetermined. Terraform can defer evaluating a precondition/postcondition or assertion until the necessary data is known.

When designing conditions:

- Prefer checking inputs known before plan with variable validation.
- Use preconditions for relationships needing data sources or resource attributes, accepting that some conditions may be evaluated later if they depend on unknown values.
- Use postconditions when you need to check attributes returned by the provider.
- Write messages that do not assume a value is already known if Terraform can only resolve it at apply.
- Do not use values created after apply as `for_each` keys or conditions required to be known for planning.

If a condition depends on a data source, check whether the data source can be read during plan or gets deferred because a dependency is not ready. An error message should reflect the condition that actually failed rather than blaming an input the user cannot control.

## Placing Conditions at the Right Module Boundary

A module reused across environments should enforce conditions belonging to its contract. For example, a network module can verify valid CIDRs; an application module can verify ports within allowed bounds; a root module can verify that the selected VPC and subnet belong to the right environment.

Do not put all conditions into one root module or repeat the same validation at every layer. Sensible division:

| Scope | Example Condition | Appropriate Mechanism |
|---|---|---|
| Module input | Well-formed CIDR, valid port, supported instance type | Variable validation |
| Resource relationship | Subnet belongs to selected VPC, encryption key in same region | Precondition |
| Provider result | Endpoint or required attribute was returned | Postcondition |
| Operational monitoring | Endpoint health, auxiliary state, or metrics that must not block apply | Check assertion |
| Cross-module integration | Root module passes right IDs and outputs per contract | Input validation and preconditions at the relationship owner |

Modules should frame messages from the caller's perspective. If the error is in a module input, name the input; if it is in a resource relationship, name the relevant resources/IDs; if it is in the post-creation service, state the provider result and operational investigation steps.

## Example Combining Multiple Condition Types

An application module can combine validation for inputs, a precondition for the subnet/VPC relationship, a postcondition for the created resource, and a check block for the health endpoint.

```hcl
variable "app_port" {
  description = "Application TCP port."
  type        = number

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port=${var.app_port} is invalid; choose a port from 1 to 65535 in the application configuration."
  }
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

data "aws_subnet" "selected" {
  id = var.subnet_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.vpc_id
      error_message = "subnet_id '${var.subnet_id}' belongs to VPC '${data.aws_subnet.selected.vpc_id}', not vpc_id '${var.vpc_id}'. Choose a subnet in the right VPC."
    }

    postcondition {
      condition     = self.id != ""
      error_message = "Provider did not return an instance ID after creation. Check instance status and AWS provider read permissions before deploying dependent components."
    }
  }
}

check "application_endpoint" {
  data "http" "health" {
    url = var.application_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Endpoint '${var.application_url}' returned HTTP ${data.http.health.status_code}; expected 200. Check service health and network path."
  }
}
```

In the example, validation blocks invalid ports before deployment; the precondition stops creating an instance in a subnet from the wrong VPC; the postcondition verifies the provider returned an instance ID; the check assertion warns if the endpoint is not healthy yet. The messages identify the exact components and next steps to inspect.

The example illustrates structure. A real configuration must declare the remaining inputs, provider requirements, and appropriate data sources; the health endpoint must also be reachable from the Terraform execution environment. Do not use a check assertion instead of a mandatory check if the endpoint must be healthy before the pipeline is allowed to proceed.

## Common Mistakes When Designing Error Messages

**Overly generic messages.** `Invalid value` does not name the variable or rule. Specify the input name, non-sensitive value, and valid range.

**Stating only the wrong value without fix guidance.** Users see `app_port=70000` yet do not know the limits. Add the valid range and where to update the input.

**Message refers to the wrong error layer.** A postcondition failing after provider action should not be worded as if input validation stopped things upfront. State the right timing and components involved.

**Using check for mandatory conditions.** Check assertions only warn when false. Use variable validation or preconditions if apply must stop.

**Using preconditions for post-creation results.** When verifying attributes returned by the provider, postconditions are usually more suitable.

**Interpolating secrets into error_message.** Do not place passwords, tokens, or private keys into diagnostics. Name only the secret and the system to inspect.

**Using try to mask bad inputs.** Unintended fallbacks hide errors and cause operators to deploy with unexpected values. Use validation to fail loudly.

**Repeating the same condition at multiple layers.** This produces duplicate messages and confuses users about where to make fixes. Place the condition at the layer owning that data or relationship.

**Messages asserting unverified root causes.** If an error could stem from permissions, region, provider, or remote data, list the points to check instead of concluding one cause with certainty.

## Condition and Error Message Review Checklist

| Review Question | Acceptance Criterion |
|---|---|
| Is the condition in the right place? | Inputs use validation; pre-operation conditions use preconditions; results use postconditions; warnings use checks |
| Does the message have context? | Names the relevant input/resource/endpoint or environment |
| Does it explain the issue? | States the non-sensitive value or unmet condition and the expected rule |
| Does it provide fix guidance? | Points to the variable, module call, config file, or component to check |
| Is the blocking level right? | Does not use check for mandatory rules; recognizes postconditions can fail after resource changes |
| Is data protected? | Does not print secrets, credentials, or sensitive payloads |
| Are unknown values handled? | Does not assume every value is known in plan |
| Are errors not hidden? | Does not use `try` or `ignore` to bypass invalid inputs |
| Is duplication avoided? | Condition has a clear owner and is checked only at the appropriate layer |
| Is it actionable? | Readers know the next step to fix or investigate |

## Conclusion

Useful Terraform error messages clearly state the component being checked, the failing value or condition, the expected rule, and specific fix guidance. Use variable validation for input contracts, preconditions to block operations when baseline conditions are unmet, postconditions to verify provider results, and check assertions for operational warnings that do not need to block apply. Write contextual `error_message` values without leaking secrets, handle plan-time unknown values carefully, and place each condition at the layer owning the data. When blocking severity, message clarity, and remediation steps are designed consistently, operators can resolve errors faster while keeping the plan/apply workflow safe.
