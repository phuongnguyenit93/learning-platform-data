# Using Check Blocks and Understanding Warning Semantics on Condition Failure

Terraform has multiple mechanisms for checking conditions in configurations. Some ensure inputs are valid or prevent unsafe operations; when a condition is not met, Terraform stops the plan or related operation. A `check` block serves a different purpose: observing and reporting conditions the team wants to track without turning every failed check into a deployment-blocking error.

The core aspect of a `check` block is its warning nature. Terraform evaluates assertions inside check blocks at the end of plan and apply. If an assertion returns false, Terraform emits a warning and continues the operation. Therefore, `check` fits health checks, reachability checks, or operational conditions the team wants visibility into while managing infrastructure. It is not suitable for enforcing mandatory rules whose violation must prevent a resource from being created or modified.

This lesson explains the `check` and `assert` syntax, checking via data sources, evaluation timing, warning semantics, differences between check blocks and variable validation or preconditions/postconditions, and how to integrate checks into Terraform workflows and CI/CD.

## 1. Purpose of the check Block

A `check` block is a checking mechanism declared in a root module, introduced in Terraform 1.5.0. It lets a team declare one or more conditions to observe system state while Terraform runs plan or apply, including outputs published by child modules.

A check block can:

- Evaluate an expression based on variables, locals, resources, or module outputs.
- Declare a data source inside the check block to query an external system.
- Contain one or more `assert` blocks.
- Emit warnings when an assertion condition is not met.
- Allow plan/apply to continue after the warning is emitted.

Simple example:

```hcl
check "minimum_private_subnets" {
  assert {
    condition     = length(module.network.private_subnet_ids) >= 2
    error_message = "Production network should have at least two private subnets."
  }
}
```

The example assumes module `network` exposes output `private_subnet_ids`. This check warns when the number of private subnets is fewer than two. It helps the team spot a configuration that may reduce availability, while the check itself does not block Terraform from continuing.

## 2. Structure of check and assert

General structure:

```hcl
check "check_name" {
  assert {
    condition     = <boolean-expression>
    error_message = "Description of unmet condition"
  }
}
```

Components:

| Component | Meaning |
| --- | --- |
| `check` | Declares a named group of checks |
| Label `check_name` | Identifier name of the check group |
| `assert` | Declares a condition to evaluate |
| `condition` | Expression that must return true or false |
| `error_message` | Text Terraform displays when the assertion fails |

`error_message` is a required attribute name in assertion syntax, but that does not make a check failure a blocking error. When condition is false, Terraform uses this text to emit a warning.

One check block can contain multiple assertions to check multiple related conditions:

```hcl
check "application_configuration" {
  assert {
    condition     = var.environment != "production" || var.enable_deletion_protection
    error_message = "Production should have deletion protection enabled."
  }

  assert {
    condition     = length(var.application_subnet_ids) >= 2
    error_message = "Application should be distributed across at least two subnets."
  }
}
```

Each assertion is evaluated separately. One failing assertion emits its own warning; it does not merge the other assertions into a single combined condition.

## 3. Terraform Version Requirement

Check blocks are supported starting in Terraform 1.5.0. A root module using this feature needs to declare a compatible CLI version:

```hcl
terraform {
  required_version = ">= 1.5.0"
}
```

If CI or a developer machine runs an older Terraform version, configurations containing check blocks will not be supported. Standardize Terraform versions across developers, CI, and deployment environments; a version manager can be used to install the right CLI per project.

`required_version` controls the Terraform CLI version. It does not lock provider versions and does not replace `.terraform.lock.hcl`.

## 4. When Are Check Blocks Evaluated?

Terraform evaluates check blocks at the end of plan and apply operations. When an assertion can be computed depends on whether the values it references are already known.

- If all input values are known during plan, the assertion can be evaluated during plan.
- If the assertion depends on values determined only after creating or updating a resource, Terraform defers evaluation to apply once values are known.
- A check can be re-evaluated in subsequent plan/apply runs.
- A check block does not run as a continuous monitoring service between Terraform invocations.

Example:

```hcl
resource "aws_lb" "application" {
  name               = var.load_balancer_name
  load_balancer_type = "application"
  subnets            = var.public_subnet_ids
}

check "load_balancer_dns_name" {
  assert {
    condition     = length(aws_lb.application.dns_name) > 0
    error_message = "Load balancer has not provided a DNS name yet."
  }
}
```

The DNS name is a value returned by the provider after the resource is created. Terraform can only evaluate the condition once this value is known. The check runs within the Terraform workflow and does not replace real-time endpoint monitoring.

## 5. Check Blocks Can Use Data Sources

A check block can contain a data block to query an external system, then use the result in an assertion. This is helpful when the condition does not rely solely on resource data in state but also needs to check an endpoint or service.

Example checking an HTTP health endpoint:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.0"
    }
  }
}

variable "service_health_url" {
  description = "Application health endpoint URL"
  type        = string
}

check "application_health" {
  data "http" "health" {
    url = var.service_health_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Health endpoint did not return HTTP 200."
  }
}
```

The example uses the HTTP provider `hashicorp/http`; the root module must install this provider according to the declared version constraint. The data source sends a request to the passed URL, and the assertion checks the status code.

If the endpoint returns a code other than 200, the check emits a warning and Terraform still continues. The team can use the warning to investigate readiness or deployment quality. If the endpoint must return 200 before another resource is created, use an appropriate blocking mechanism or split the workflow into stages with clear conditions.

Do not place tokens, passwords, or sensitive data directly inside URLs or error messages. If the endpoint requires authentication, manage credentials with appropriate provider and secret mechanisms.

## 6. Warnings Do Not Block plan/apply

This is the most important characteristic of check blocks. When condition returns false, Terraform emits a warning yet continues the plan or apply process.

Example:

```hcl
check "production_capacity" {
  assert {
    condition     = var.instance_count >= 3
    error_message = "Production is running fewer than three instances."
  }
}
```

If `instance_count` is 2, Terraform warns about capacity yet still plans and can apply other changes. The wording of `error_message` should not mislead readers into thinking Terraform will halt.

This leads to two operational consequences:

1. A check failure does not equate to a failed Terraform command.
2. Pipelines cannot rely solely on Terraform's standard exit code to treat every check failure as a blocking condition.

If the organization needs to block deployment when a condition fails, use validation, precondition, postcondition, or a policy gate aligned with that goal. Do not rely on check blocks to enforce mandatory rules.

## 7. Distinguishing Check from Variable Validation

Variable validation checks input variable values. If a validation condition fails, Terraform reports an error and cannot proceed with operations using the invalid configuration.

Example:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}
```

Validation fits when ensuring input values fall within a supported domain. For example, an environment may only be one of three defined values.

Conversely, checks fit when the team wants to observe a condition that might temporarily not hold, while still letting Terraform proceed. For instance, an endpoint might briefly not be healthy during rollout; the team wants a warning for visibility rather than turning that check into an input validation error.

| Criterion | Variable validation | Check assertion |
| --- | --- | --- |
| Goal | Ensure valid inputs | Observe conditions and emit warnings |
| Data typically checked | Input variable values | Variables, locals, resources, module outputs, or data sources |
| When condition is false | Error, blocks | Warning, continues |
| Timing | When Terraform evaluates inputs | End of plan/apply, depending on data availability |

## 8. Distinguishing Check from Preconditions

A precondition expresses a condition that must hold before Terraform performs an operation related to a resource, data source, or module. If a precondition is false, Terraform reports an error and blocks dependent operations.

Example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.instance_type != "t3.micro"
      error_message = "Production cannot use the t3.micro instance type."
    }
  }
}
```

This condition is a mandatory rule for the resource. If the environment is production and the instance type is `t3.micro`, Terraform must not proceed to create or update the resource with that configuration.

If you only want to remind the team that a production instance is using a small configuration, a check can be used. If you want to forbid that configuration, use a precondition or validation in the appropriate place.

## 9. Distinguishing Check from Postconditions

A postcondition checks results after Terraform reads or creates a resource. If the condition is not met, Terraform reports an error and can stop dependent resources from using that result.

Example:

```hcl
resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name

  lifecycle {
    postcondition {
      condition     = self.arn != ""
      error_message = "Bucket must have a valid ARN after creation."
    }
  }
}
```

Postconditions are suitable for guaranteeing that a resource's result satisfies the contract a module relies upon. Checks are suitable for reporting an observable condition without blocking subsequent operations.

## 10. Comparing Condition Mechanisms

| Mechanism | What Does It Check? | On Failure | Use When |
| --- | --- | --- | --- |
| Variable validation | Input values | Error, blocks | Inputs must belong to a valid domain |
| Precondition | Pre-operation conditions | Error, blocks | Resource may only be created/updated when condition holds |
| Postcondition | Post-operation results | Error, blocks dependents | Resource results must fulfill a contract |
| Check assertion | Observational conditions | Warning, continues | Want to monitor and warn |

Do not pick a mechanism just because its syntax is shorter. Start from the question: if the condition is false, should Terraform be allowed to continue or must it stop? The answer determines the right mechanism.

## 11. Using Multiple Assertions in One Check

A check can group conditions serving the same observability goal. Example checking operational characteristics of an application:

```hcl
check "application_readiness" {
  assert {
    condition     = length(module.application.endpoint) > 0
    error_message = "Application has not published an endpoint yet."
  }

  assert {
    condition     = length(module.network.private_subnet_ids) >= 2
    error_message = "Application currently has fewer than two private subnets."
  }

  assert {
    condition     = var.enable_monitoring
    error_message = "Monitoring is not enabled for the application."
  }
}
```

The example assumes modules `application` and `network` publish the corresponding outputs. Independent assertions tell the team specifically which condition failed rather than emitting a single generic message.

Do not group unrelated checks into a single check. The check name should describe the goal, and each assertion should have a clear error message so operators know what to investigate.

## 12. Checking Resource Counts and Configurations

Checks can warn about infrastructure design criteria the team wants to track without necessarily blocking every deployment.

Example:

```hcl
check "network_resilience" {
  assert {
    condition     = length(var.private_subnet_ids) >= 2
    error_message = "Private subnets should be deployed across at least two Availability Zones."
  }

  assert {
    condition     = length(distinct(var.private_subnet_ids)) == length(var.private_subnet_ids)
    error_message = "Private subnet list contains duplicate elements."
  }
}
```

If duplicate subnets are invalid input and must block deployment, move that condition to variable validation. Checks are better suited for resilience recommendations or operational criteria the team wants to monitor.

## 13. Checking Health Endpoints After Deployment

An application may have its infrastructure created successfully yet not be ready to serve requests. A check block can query the endpoint once its address is known:

```hcl
check "api_endpoint_health" {
  data "http" "api" {
    url = var.api_health_url
  }

  assert {
    condition     = data.http.api.status_code == 200
    error_message = "API health endpoint did not return HTTP 200; check service readiness."
  }
}
```

If the URL depends on an output only available after creating a load balancer, Terraform can defer reading the data source and evaluating the assertion until apply. The check then reflects the result observed at the time Terraform runs.

This check does not guarantee the service stays healthy after apply finishes. Continuous monitoring requires a dedicated monitoring/alerting system. Check blocks only supplement verification at plan/apply time.

## 14. When a Condition Is Unknown at Plan Time

Terraform often knows certain values before creating resources, but computed values such as IDs, DNS names, or endpoints may remain unknown until apply.

Example:

```hcl
resource "aws_lb" "application" {
  name               = var.load_balancer_name
  load_balancer_type = "application"
  subnets            = var.public_subnet_ids
}

check "load_balancer_name_available" {
  assert {
    condition     = length(aws_lb.application.dns_name) > 0
    error_message = "Load balancer does not have a DNS name yet."
  }
}
```

If the DNS name is unknown during plan, Terraform defers evaluating the assertion until the value is available. Do not treat an unevaluated check in plan as a passing assertion. Read plan/apply output to see which conditions were evaluated and which were deferred.

## 15. Check Blocks and Data Sources Can Affect Plan Reliability

A data source inside a check block can call external APIs or endpoints. Results depend on:

- Network connectivity from the machine running Terraform to the target system.
- DNS, proxies, and firewalls.
- Credentials and access permissions.
- Service status at the time of the check.
- Timeouts and endpoint responsiveness.

A warning might reflect an unhealthy service, or it might mean the runner cannot reach the endpoint. Therefore, the error message should clearly identify the check's target and provide enough info for investigation; CI logs should preserve request context without exposing secrets.

Do not design checks depending on unstable endpoints if constant warnings do not help deployment decisions. Choose timeouts, health endpoints, and run frequencies appropriate to the environment.

## 16. Check Blocks Are Not Policy Gates

A policy gate is a mechanism forcing changes to satisfy rules before proceeding. Check blocks lack blocking semantics, so do not use them for mandatory requirements such as:

- Forbidding exposing management ports to the Internet.
- Requiring data encryption.
- Forbidding disabling deletion protection in production.
- Forbidding deploying unapproved images.
- Requiring a resource to be placed in a designated network.

Such rules must be enforced using validation, preconditions, policy-as-code, or appropriate pipeline controls. Checks can add warnings for team visibility, but do not replace enforcement mechanisms.

For example, if production requires encryption to be enabled:

```hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.volume_size
  encrypted         = var.encrypted

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.encrypted
      error_message = "Production volume must be encrypted."
    }
  }
}
```

If a check were used for the same rule, Terraform would only warn and could still continue. That is not suitable behavior for a mandatory security requirement.

## 17. Check Failures and CI/CD

Because a check failure emits a warning, CI jobs must not assume that any false assertion will cause `terraform plan` or `terraform apply` to return a non-zero exit code. If the organization wants certain warnings treated as issues to resolve before merging, design a separate policy/quality gate step.

A pipeline can separate responsibilities:

1. `terraform fmt` and `terraform validate` check formatting, syntax, and configuration validity.
2. `terraform plan` generates the plan and emits warnings from checks.
3. A warning collection/logging step makes check failures visible to reviewers.
4. A separate policy gate enforces mandatory rules if the team needs blocking.
5. Authorized reviewers inspect the plan and decide whether to apply.

Do not parse logs using fragile plain-text matching as a security policy gate. For compliance requirements, use structured policy mechanisms and verifiable checks.

## 18. Check Blocks and terraform validate/test

`terraform validate` checks whether a configuration is valid in syntax and structure, as well as checking determinable references and data types without deploying infrastructure. It does not replace evaluating check assertions based on runtime state.

`terraform test` (introduced in Terraform 1.6.0) runs test cases defined for a module/root module and can check configuration behavior and expected conditions in a test environment. Tests are intentional verification mechanisms, distinct from check blocks used to emit warnings during normal plan/apply; thus projects using Terraform 1.5.x can use check blocks but do not yet have the `terraform test` command.

Reference commands:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
terraform test
```

Not every project needs to run `terraform test` on every plan. Choose steps suited to the type of change and environment; check blocks themselves are still evaluated by Terraform during plan/apply when required values are ready.

## 19. Designing Useful error_message Values

A good message should clearly state which condition failed and where to investigate. Avoid vague messages such as:

```hcl
check "service" {
  assert {
    condition     = var.service_ready
    error_message = "Check failed."
  }
}
```

State the goal and context clearly:

```hcl
check "service_readiness" {
  assert {
    condition     = var.service_ready
    error_message = "Service has not reported ready status; check deployment status and health endpoint before completing rollout."
  }
}
```

Messages should:

- Name the condition or attribute being checked.
- State the expected state.
- Suggest the next place to inspect.
- Not contain secrets, tokens, or sensitive data.
- Not claim Terraform stopped if a check failure only creates a warning.

## 20. Organizing Checks by Operational Goal

In a root module orchestrating a large architecture, checks can be grouped conceptually by goal:

```text
checks/
  availability
  network
  service-health
  capacity
  observability
```

This is only a conceptual categorization; check blocks are declared in Terraform files alongside the module's configuration and do not require separate directories for each check.

Check names should describe their scope:

- `network_resilience`
- `application_health`
- `production_capacity`
- `monitoring_enabled`
- `backup_configuration`

If a check contains a data source, make sure the data source is reachable from where Terraform runs. A check relying on an internal endpoint may work on a self-hosted runner inside a VPC but fail on an external public runner.

## 21. Workflow for Adding a Check Block to a Root Module

An implementation workflow can include:

1. Identify the condition to observe and why the team needs a warning.
2. Decide whether this is a warning or a mandatory blocking condition.
3. If only a warning is needed, design `check` and `assert`; if blocking is needed, choose validation/precondition/postcondition or a policy gate.
4. Identify whether the data to check comes from inputs, resources, module outputs, or data sources.
5. Verify the minimum Terraform version is 1.5.0.
6. Write a condition returning a boolean and a contextual error message.
7. Check cases where values are unknown at plan time and will be evaluated at apply.
8. Run validate and plan in an appropriate environment.
9. Exercise both passing and failing conditions to verify warnings behave as expected.
10. Confirm CI captures warnings and does not confuse warnings with blocking errors.
11. Update documentation so operators understand what a check failure means.

For checks calling endpoints, test from the exact network and runner the pipeline will use. An endpoint reachable from a personal machine might not be reachable from CI.

## 22. Example Combining Warnings and Mandatory Conditions

Suppose production requires encryption to be enabled as a mandatory rule, while the team wants a warning if the replica count is below the recommended level.

```hcl
variable "environment" {
  type = string
}

variable "encrypted" {
  type    = bool
  default = true
}

variable "replica_count" {
  type    = number
  default = 2
}

resource "aws_db_instance" "application" {
  identifier        = var.database_identifier
  instance_class    = var.database_instance_class
  allocated_storage = 100
  engine            = "postgres"
  storage_encrypted = var.encrypted

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.encrypted
      error_message = "Production database must have storage encryption enabled."
    }
  }
}

check "database_resilience" {
  assert {
    condition     = var.environment != "production" || var.replica_count >= 2
    error_message = "Production database should have at least two replicas per the team's resilience standard."
  }
}
```

The example illustrates the difference in intent. Encryption is mandatory, so it uses a precondition; replica count is a warning criterion in this example, so it uses a check. In a real configuration, declare all variables such as `database_identifier` and `database_instance_class`, and deploy replicas using the provider's appropriate resources/modules.

## 23. Common Misconceptions

**"A check failure will cause terraform apply to fail."** False. A failed check assertion emits a warning and Terraform continues.

**"error_message has the word error in it, so it is a blocking error."** False. That is the attribute name in assertion syntax; a check failure remains a warning.

**"Check blocks replace variable validation."** False. Validation ensures valid inputs and blocks on error; checks observe conditions and warn.

**"Check blocks are suitable for forbidding unsafe configurations."** False. Use preconditions, validation, or policy gates for mandatory rules.

**"Check blocks are a continuous monitoring system."** False. Terraform evaluates checks during plan/apply runs and does not continuously monitor services.

**"terraform validate will prove the endpoint is healthy."** False. Validate checks configuration; checking endpoints requires data sources and an appropriate plan/apply process.

**"A check not evaluated during plan has passed."** False. If data is unknown, Terraform may defer the assertion until apply.

**"CI can rely solely on exit codes to detect every check failure."** False. A check failure is a warning; pipelines need to collect and handle warnings according to their own policies.

## 24. Check Block Review Checklist

- [ ] The check describes a clear observability goal.
- [ ] The condition genuinely only needs a warning, not a mandatory rule.
- [ ] If blocking is required, validation/precondition/postcondition or a policy gate was chosen.
- [ ] Minimum Terraform CLI version is 1.5.0.
- [ ] Every condition returns a boolean value.
- [ ] Error messages describe the expected state and investigation steps.
- [ ] Data sources are reachable from the Terraform execution environment.
- [ ] No secrets or sensitive data are placed in URLs/messages/logs.
- [ ] It is understood which assertions may be deferred to apply.
- [ ] CI surfaces warnings to reviewers.
- [ ] Check blocks are not confused with continuous monitoring.
- [ ] Both passing and failing cases are tested.

## 25. Self-Check Questions

1. Which Terraform version introduced the `check` block?
2. What are the main components of a check block?
3. When an assertion returns false, how does Terraform handle it?
4. Why does the name `error_message` not mean a check failure blocks apply?
5. When is an assertion evaluated at plan time and when is it deferred to apply?
6. How do you use a data source inside a check block to inspect an HTTP endpoint?
7. How does a check differ from variable validation in purpose and blocking level?
8. What kinds of conditions do preconditions and postconditions fit?
9. Why can check blocks not replace policy gates or continuous monitoring?
10. How should CI handle check warnings if the team wants reviewers to see them?

Once you can answer these questions, you can design appropriate check blocks, interpret their warning semantics correctly, choose blocking mechanisms when needed, and integrate warnings into Terraform workflows without confusing operational observability with mandatory condition enforcement.
