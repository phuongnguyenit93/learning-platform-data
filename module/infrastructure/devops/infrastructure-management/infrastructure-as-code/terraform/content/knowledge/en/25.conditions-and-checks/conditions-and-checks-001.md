# Distinguishing fmt, validate, validation, precondition, postcondition, and check

## 1. Why Does Terraform Have Multiple Layers of Checks?

A Terraform configuration needs to be checked at multiple stages. Before deployment, the team needs to ensure that HCL is formatted consistently and the configuration is valid. When users pass inputs, data must be verified against module rules. When Terraform prepares to create or read a resource, assumptions about related objects need to be checked. After a resource is created or read, the result must be confirmed to meet expected conditions. Additionally, there are system health conditions that can only be evaluated after the main operations finish.

Terraform provides different tools and mechanisms for each layer:

- `terraform fmt`: standardizes HCL file formatting.
- `terraform validate`: checks the syntax and internal consistency of the configuration.
- `validation` in a variable block: checks input values against rules defined by the module.
- `precondition`: checks assumptions before Terraform performs an operation on a resource or data source.
- `postcondition`: checks results after a resource is created/updated or a data source is read.
- `check` block: evaluates system-level monitoring conditions; a failed assertion produces a warning without blocking the entire plan/apply.

These mechanisms do not replace one another. Choosing the right check layer helps errors surface close to their root cause, makes messages easier to understand, and reduces the risk of deploying misconfigured infrastructure.

## 2. Quick Comparison Table

| Mechanism | Target Checked | Primary Timing | On Failure |
|---|---|---|---|
| `terraform fmt` | HCL formatting | During formatting or CI checks | Command reports files needing formatting; does not evaluate logic |
| `terraform validate` | Syntax, references, and configuration structure | After initializing dependencies | Command returns configuration validation errors |
| Variable `validation` | Input variable values | When variable values can be evaluated | Reports an error and prevents the related plan/apply from continuing |
| `precondition` | Assumptions that must hold before an operation | Before creating/updating a resource or reading a data source | Reports an error and blocks the related operation |
| `postcondition` | Results after an operation or data read | After the resource is processed or data source is read | Reports an error; dependent operations may be blocked |
| `check` block | System-level observation/evaluation conditions | During plan/apply, typically at the end of the check cycle | Warning; Terraform continues |

Remember:

- `fmt` cares about formatting.
- `validate` cares about configuration validity.
- Variable validation cares about inputs.
- Preconditions care about assumptions before an operation.
- Postconditions care about results after an operation.
- Check blocks care about broader monitoring conditions and are not a deployment-blocking gate.

## 3. terraform fmt: Standardizing HCL Formatting

`terraform fmt` formats Terraform files according to Terraform's standard style conventions. The command can organize whitespace, align equals signs, and present blocks consistently.

Example before formatting:

~~~hcl
resource "aws_instance" "web" {
ami="ami-0123456789abcdef0"
instance_type    ="t3.small"
tags={Name="web"}
}
~~~

After running:

~~~bash
terraform fmt
~~~

The HCL is presented more consistently:

~~~hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"

  tags = {
    Name = "web"
  }
}
~~~

The format command does not prove that a configuration is functionally correct. A resource can be formatted perfectly and still open the wrong network port, use the wrong CIDR, or reference the wrong subnet.

### Common Options

~~~bash
terraform fmt
terraform fmt -recursive
terraform fmt -check
terraform fmt -check -recursive
terraform fmt -diff
~~~

- Without `-check`: formats and rewrites files if needed.
- `-recursive`: traverses subdirectories.
- `-check`: checks only; returns a non-zero exit status if any files need formatting.
- `-diff`: displays formatting diffs.

In CI, this is commonly used:

~~~bash
terraform fmt -check -recursive
~~~

This allows the pipeline to require contributors to format before merging without modifying their working tree automatically.

## 4. terraform validate: Checking Configuration Validity

`terraform validate` checks a Terraform configuration for syntax, structure, and internal consistency. The command can detect:

- Invalid HCL.
- Resources or data sources with invalid references.
- Attributes that do not exist in the installed provider schema.
- Arguments with mismatched data types.
- Unsupported blocks or arguments.
- Certain structural errors between configuration components.

Example:

~~~bash
terraform init
terraform validate
~~~

Terraform needs provider and module dependencies installed to understand the configuration schema. In static check jobs that do not need a backend connection, you can use:

~~~bash
terraform init -backend=false
terraform validate
~~~

`-backend=false` skips backend initialization; it does not mean skipping downloading the providers/modules needed for validation.

### What Does validate Not Do?

`terraform validate` does not:

- Create or modify infrastructure.
- Verify that credentials have permission to create cloud resources.
- Guarantee that cloud APIs are operational.
- Read full live state to confirm the configuration is correct.
- Prove that runtime values of every input variable are valid.
- Replace `terraform plan` or plan review.

For example, a configuration can pass validation yet fail during plan because a CIDR is incompatible with an existing VPC or credentials lack permission to read a resource. These are issues that need to be evaluated at a step with runtime data and provider interaction.

## 5. Distinguishing the validate Command and the validation Block

The two terms look similar, but they are two different mechanisms:

- `terraform validate` is a CLI command that checks the structure and validity of a configuration.
- `validation` is a block inside an input variable declaration to check the value passed into it.

Example:

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.environment
    )
    error_message = "environment must be dev, staging, or prod."
  }
}
~~~

The `terraform validate` command can check the block structure and expression. However, determining whether the actual value of `var.environment` belongs to the list requires input values during plan/apply.

If a user passes:

~~~hcl
environment = "production"
~~~

the validation fails because `production` is not in the allowed list. The error message explains the valid values.

## 6. Variable validation: Protecting the Input Interface

Input variables are the interface between a module and its callers. If a module receives invalid values, Terraform might create misconfigured resources or only detect the error after calling an API.

Variable validation helps express rules right where variables are declared.

Example checking an IPv4 CIDR:

~~~hcl
variable "vpc_cidr" {
  description = "IPv4 CIDR range of the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}
~~~

The `cidrnetmask` function raises an error if the string is not a valid IPv4 CIDR; `can` turns an evaluation error into a boolean result for use in the condition.

Example limiting the number of subnets:

~~~hcl
variable "subnet_cidrs" {
  description = "List of subnet CIDRs"
  type        = list(string)

  validation {
    condition = length(var.subnet_cidrs) >= 1 && length(var.subnet_cidrs) <= 6
    error_message = "Between 1 and 6 subnet CIDRs must be declared."
  }

  validation {
    condition = alltrue([
      for cidr in var.subnet_cidrs : can(cidrnetmask(cidr))
    ])
    error_message = "Every element of subnet_cidrs must be a valid IPv4 CIDR."
  }
}
~~~

A variable can have multiple validation blocks if each condition checks a separate rule. Separating conditions makes error messages easier to understand and maintain.

### What Should Validation Check?

- Allowed sets of values.
- Name lengths.
- CIDR, hostname, or identifier formats.
- Count limits.
- Object structure.
- Relationships between attributes within the same input.
- Non-empty values if required by the module.

Do not duplicate all provider logic inside validation. Check rules that the module can determine from inputs, while conditions depending on cloud state should be checked via preconditions, data sources, or plan.

## 7. Data Types and nullable Are Also Input Protection Layers

Type constraints check the shape and type of a value:

~~~hcl
variable "instance_config" {
  description = "Application server configuration"
  type = object({
    instance_type = string
    subnet_id     = string
    monitoring    = bool
  })
}
~~~

Terraform checks that the passed object has compatible attributes and types. This differs from domain validation: a string can have the right type yet not be an allowed value.

For example, `instance_type = "unknown.large"` is still a valid string in type, but it might not be an existing instance type in the chosen region.

You can use `nullable = false` to disallow null values:

~~~hcl
variable "environment" {
  type     = string
  nullable = false
}
~~~

If a variable has a default, consider whether that default is truly safe for every environment. For critical values like CIDR, account, or production deletion policy, requiring callers to pass them explicitly often helps avoid unintended configurations.

## 8. When Is validation Evaluated?

Terraform evaluates variable validation when the input value can be determined. Values can come from:

- Defaults in the variable block.
- `.tfvars` or `.auto.tfvars` files.
- `-var` or `-var-file` arguments.
- `TF_VAR_...` environment variables.
- Values passed by a parent module into a child module.

If a validation expression depends on a value that is unknown at plan time, Terraform may defer evaluation until the value becomes known.

A failed validation is an error, because the module cannot safely continue with inputs that violate its published contract.

Starting with Terraform 1.9, variable validation can also reference other configuration objects in certain cases, rather than only the variable being declared. However, when writing modules used across multiple CLI versions, make sure `required_version` matches the syntax and capabilities actually used.

## 9. Precondition: Checking Assumptions Before an Operation

A precondition expresses a condition that must be true before Terraform performs an operation on a resource or data source. It typically lives inside a `lifecycle` block.

For example, an instance is only allowed to deploy if the selected AMI has the x86_64 architecture:

~~~hcl
data "aws_ami" "selected" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.selected.id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = data.aws_ami.selected.architecture == "x86_64"
      error_message = "AMI must support the x86_64 architecture."
    }
  }
}
~~~

The precondition is evaluated before Terraform executes the corresponding operation on the resource. If the condition is false, Terraform reports an error and does not perform that operation.

Preconditions fit well when the condition to check depends on more than a single input variable, such as:

- A data source returns an object in an appropriate state.
- A subnet belongs to the right VPC.
- A volume size meets the workload's constraints.
- A feature is only enabled when the environment supports it.
- An input-dependent resource already exists and meets requirements.

Do not use preconditions to replace all variable validations. If a condition only concerns a single variable's input, placing validation in the variable block usually keeps the message closer to the declaration and makes it more reusable.

## 10. Postcondition: Checking Results After an Operation

A postcondition checks a condition after Terraform creates/updates a resource or reads a data source. In a resource postcondition, `self` represents the attributes of that resource itself.

Example:

~~~hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.selected.id
  instance_type = var.instance_type

  lifecycle {
    postcondition {
      condition     = self.id != ""
      error_message = "Provider must return an instance ID after creation."
    }
  }
}
~~~

The condition is checked after the operation. If the postcondition fails, Terraform reports an error and can block dependent resources from proceeding.

An important point to understand: a failed postcondition does not automatically roll back the cloud operation that already occurred. For example, the instance may have already been created successfully, yet the result fails the condition. The team needs to investigate the actual state and handle it according to the appropriate procedure.

Postconditions are suitable for confirming:

- The provider returned an important attribute.
- A data source read an object of the right type or state.
- A resource has the desired output configuration after creation.
- A key attribute of a resource is non-empty or within a valid range.
- An output is published only when a related condition is met.

## 11. Preconditions and Postconditions in Data Sources

A data source reads information from an existing object. A postcondition can be used to confirm that the read result matches assumptions.

Example:

~~~hcl
data "aws_ami" "selected" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "Queried AMI must have the x86_64 architecture."
    }
  }
}
~~~

If the data source returns an AMI with the wrong architecture, Terraform reports an error before resources using that data proceed.

You can use a precondition on a data source to check assumptions before reading, but avoid checking a condition already guaranteed by the query itself. Choose conditions that provide real value to the module.

## 12. Preconditions and Postconditions in Outputs

An output block can have a precondition to protect the data exposed to a calling module or user.

Example:

~~~hcl
output "application_endpoint" {
  description = "DNS endpoint of the load balancer"

  value = aws_lb.application.dns_name

  precondition {
    condition     = aws_lb.application.zone_id != ""
    error_message = "Cannot publish endpoint when the load balancer does not have a zone ID."
  }
}
~~~

An output precondition is evaluated when Terraform computes the output. If the condition is false, the output is not considered valid and Terraform reports an error.

This is useful when outputs form a contract between modules or between root modules. However, an output precondition does not replace application health checks. Having a DNS name does not prove the service is successfully serving requests.

## 13. When a Condition Is Still Unknown

In Terraform, some values are only known after a resource is created or after a provider reads data. When a condition contains a value that is unknown at plan time, Terraform may defer evaluation.

For example, `self.id` is only available after the provider creates the resource. Terraform cannot determine this postcondition during the planning phase if the ID is not yet known.

Distinguish between:

- **Known:** Terraform can evaluate the condition immediately.
- **Unknown:** Terraform does not yet have enough data; the condition is deferred until the value appears.
- **False:** the condition was evaluated and failed; Terraform handles it according to the semantics of the corresponding mechanism.

Do not write conditions assuming every value is known at plan time. Design error messages so operators understand which condition failed rather than showing vague messages.

## 14. Check Block: Monitoring System-Level Conditions

The check block is designed for monitoring-oriented assertions or checks broader than a single specific resource. A check can contain one or more assertions and can use a data source to fetch the information needed for checking.

Example checking an HTTP endpoint:

~~~hcl
check "application_health" {
  data "http" "application" {
    url = var.health_check_url
  }

  assert {
    condition     = data.http.application.status_code == 200
    error_message = "Application health endpoint did not return HTTP 200."
  }
}
~~~

In the example, the HTTP data source reads the endpoint and the assertion checks the status code.

Appropriate providers and dependencies must be declared in the configuration. The example only illustrates how to structure a check; the endpoint, access permissions, and network reachability must match the real environment.

### A Failed Check Does Not Block Apply

This is the most important difference compared to variable validation, preconditions, and postconditions.

When an assertion in a check block fails, Terraform emits a warning but continues the plan/apply. Checks are suitable for observing system health, detecting issues, and providing signals to operators. They should not be the sole mechanism to prevent a dangerous operation.

If a condition must be true before creating a resource, use an appropriate validation or precondition. If it must be true after creating a resource and before dependent operations continue, consider a postcondition.

## 15. What Can a Check Block Verify?

Check blocks are useful for conditions not tied directly to a single resource lifecycle:

- An application endpoint returns the expected HTTP status.
- An external service is reachable.
- A DNS record resolves.
- An API health endpoint responds.
- A shared resource still meets operational requirements.
- An external dependency outside Terraform is in the expected state.

A check block does not replace a dedicated monitoring system. Checks only run when Terraform performs related operations; they do not turn into a continuous daemon monitoring the service between runs.

If continuous monitoring is required, use a monitoring/alerting platform. Terraform checks can supplement verification during plan/apply, but they do not replace uptime monitoring, synthetic tests, or telemetry.

## 16. Comparing Blocking Severity When Conditions Fail

| Mechanism | Notification | Blocks Operation? | Scope of Impact |
|---|---|---|---|
| Variable validation | Error | Yes | Input or module using the invalid value |
| Resource/data precondition | Error | Yes | Operation related to that object |
| Resource/data postcondition | Error | Can block subsequent dependent operations | Resource/data result failed |
| Output precondition | Error | Output is not considered valid | Consumers requiring that output |
| Check assertion | Warning | Does not block the entire plan/apply | Monitoring and warning signal |

A failed postcondition does not mean Terraform automatically reverses changes that already happened. A failed check does not mean the deployment is rolled back either. Understand the actual consequences and maintain a remediation runbook.

## 17. Placing Checks at the Right Layer

A quick way to choose:

- Does an input value have the right format and belong to an allowed list? Use variable validation.
- Does the HCL configuration have valid syntax and references? Use `terraform validate`.
- Do the files follow standard formatting? Use `terraform fmt`.
- Must an assumption be true before creating a resource? Use a precondition.
- Does the resource returned by the provider meet a condition after the operation? Use a postcondition.
- Do you want to check an endpoint or broader operational condition without blocking apply? Use a check block.

Avoid putting every condition in a check block just because the syntax is short. If a condition is a mandatory guardrail, a check is not strong enough because it only emits a warning.

Conversely, do not turn every service health signal into a resource postcondition. Doing so can couple a resource's lifecycle to an external system that Terraform does not control.

## 18. Example Combining Multiple Check Layers

An application deployment module can combine these mechanisms:

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]*\\.[a-z0-9]+$", var.instance_type))
    error_message = "instance_type must have a valid instance type format."
  }
}

data "aws_ami" "selected" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "Selected AMI must support x86_64."
    }
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.selected.id
  instance_type = var.instance_type

  tags = {
    Environment = var.environment
  }

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.instance_type != "t3.nano"
      error_message = "Production cannot use the t3.nano instance type."
    }

    postcondition {
      condition     = self.id != ""
      error_message = "Provider must return an instance ID."
    }
  }
}

output "instance_id" {
  description = "ID of the application instance"
  value       = aws_instance.web.id

  precondition {
    condition     = aws_instance.web.id != ""
    error_message = "Cannot publish an empty instance ID."
  }
}
~~~

The example demonstrates:

1. Variable validation checks the environment and input format.
2. Data source postcondition confirms the AMI has the right architecture.
3. Resource precondition blocks a disallowed instance configuration in production.
4. Resource postcondition checks that the provider returned an instance ID.
5. Output precondition protects the published value.

In a real module, use an organization-approved list of instance types and verify availability by region. A regex only checks the name format; it does not prove that the instance type actually exists or is permitted for use.

## 19. Designing Useful error_message Values

Error messages are part of the module interface. A good message should clearly state:

- Which condition failed.
- Which value or rule is expected.
- Where the user needs to make a fix.
- Any valid limits or choices.

Poor example:

~~~hcl
error_message = "Invalid input."
~~~

Better message:

~~~hcl
error_message = "environment must be one of: dev, staging, prod."
~~~

For a precondition:

~~~hcl
error_message = "Selected subnet must belong to the VPC provided by the network module."
~~~

For a postcondition:

~~~hcl
error_message = "Load balancer must return a DNS name after creation."
~~~

For a check:

~~~hcl
error_message = "Health endpoint did not return HTTP 200; check application status and network path."
~~~

Do not include access keys, tokens, passwords, sensitive private endpoints, or state contents in `error_message`. Messages can appear in terminals, CI logs, or observability systems.

## 20. Combining Checks in CI/CD

A Terraform pipeline can divide checks by stage:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["terraform fmt -check"]
    B --> C["terraform init -backend=false"]
    C --> D["terraform validate"]
    D --> E["Plan with test inputs"]
    E --> F["Variable validation / preconditions"]
    F --> G["Review plan"]
    G --> H["Apply after approval"]
    H --> I["Postconditions"]
    I --> J["Check assertions and warnings"]
~~~

Reference workflow:

1. Format check ensures consistent HCL.
2. Init installs required providers/modules without configuring a backend if the job is static-only.
3. Validate detects structural errors.
4. Plan evaluates inputs and determinable conditions.
5. Review confirms resource changes.
6. Apply runs only after approval per environment policy.
7. Postconditions check resource/data results.
8. Check blocks provide warnings for operational conditions.

Not every check runs in strict sequence as a separate pipeline step. Terraform evaluates custom conditions during plan/apply as data becomes available; the diagram only illustrates the separation of responsibilities.

CI needs to retain appropriate outputs and logs so reviewers can see warnings. If a check fails while apply still completes, the pipeline or monitoring system should have a policy for handling warnings commensurate with the risk level.

## 21. Checking Values Only Available After Apply

Some attributes such as IDs, endpoints, or IP addresses are only available after a resource is created. In those cases:

- Variable validation is unsuitable if you need to check a resource's runtime attribute.
- A precondition might not be evaluable before the operation if it depends on an unknown value.
- A postcondition is suitable for checking an attribute after the provider returns the result.
- A check block can perform additional system-level verification.

For example, Terraform can create a load balancer and receive a DNS name after apply. A postcondition can confirm the DNS name is non-empty; a check block can reach the endpoint to verify the service responds.

These two checks are different: a DNS name existing does not guarantee the service is healthy. Place each condition at the layer that reflects its true meaning.

## 22. Avoiding Misuse of lifecycle ignore_changes

`ignore_changes` is a lifecycle meta-argument telling Terraform to ignore changes to certain attributes when planning updates. It is not a checking mechanism.

Example:

~~~hcl
resource "aws_autoscaling_group" "app" {
  # Other configuration attributes

  lifecycle {
    ignore_changes = [
      desired_capacity
    ]
  }
}
~~~

This example can be appropriate if an external autoscaling controller is given authority to adjust `desired_capacity`. However, it also prevents Terraform from actively adjusting that attribute when the configuration changes.

Do not use `ignore_changes` to hide poorly understood drift. Identify which controller owns the attribute, why the value changes, and who is responsible for restoring it if the controller misbehaves.

Preconditions, postconditions, and checks can add guardrails or signals, but they do not undo the effect of `ignore_changes`. Ownership design must be clear.

## 23. Common Mistakes When Using Conditions

| Mistake | Consequence | How to Improve |
|---|---|---|
| Confusing fmt with validate | Clean HCL but invalid configuration | Run both format check and validate |
| Thinking validate checks cloud APIs | Misses credential, permission, or real resource errors | Use plan and test in an appropriate environment |
| Using validation to check runtime attributes | Insufficient input data available | Use precondition/postcondition or check |
| Putting a mandatory guardrail in a check | Assertion only warns; apply continues | Use validation or precondition |
| Thinking postcondition rolls back resources | Resource may already be created before error appears | Have an investigation and recovery runbook |
| Overly generic error messages | Users do not know what to fix | Write specific error_message values |
| Using regex instead of API checks | String matches format but value does not exist | Combine data source/provider or policy |
| Checking health endpoints in every plan without network consideration | Plan depends on external endpoint and may warn due to outage | Design appropriate timeouts, endpoints, and execution context |
| Using ignore_changes to mask drift | Loss of management over out-of-band attributes | Clarify controller and ownership clearly |
| Repeating the same condition across multiple layers | Increases complexity and conflicting messages | Place the condition at the layer closest to the data being checked |

## 24. Condition Design Checklist

Before adding a condition, ask yourself:

**What needs to be checked?**

- HCL formatting?
- Configuration structure?
- Input values?
- Pre-operation assumptions?
- Post-operation results?
- External system status?

**When should the condition be evaluated?**

- Before plan?
- Once inputs have values?
- Before the resource is created?
- After the provider returns a result?
- After main operations finish?

**What should happen on failure?**

- Report an error and stop?
- Block a resource and related dependencies?
- Warn so operators can handle it?
- Is manual rollback or a recovery procedure needed?

**Is the message clear enough?**

- States the specific condition.
- States valid values or expected state.
- Does not leak secrets.
- Points to the configuration location to fix.

## 25. Key Takeaways

`terraform fmt` standardizes HCL formatting; `terraform validate` checks configuration structure and consistency. Variable `validation` checks inputs against module rules. `precondition` confirms assumptions before an operation; `postcondition` confirms results after an operation or after reading a data source. A `check` block evaluates broader monitoring conditions and only emits warnings when assertions fail, so do not use it as a mandatory guardrail.

Place conditions at the layer closest to the data and timing being checked. Combining formatting, validate, plan, custom conditions, reviews, and appropriate monitoring keeps Terraform configurations understandable, safe, and operable. Always remember that a failed postcondition does not automatically roll back cloud changes, and a failed check does not automatically block apply.
