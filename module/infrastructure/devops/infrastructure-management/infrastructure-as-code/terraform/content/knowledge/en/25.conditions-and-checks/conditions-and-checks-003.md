# Applying Preconditions for Required Conditions Before Resource Operations

Terraform can create or modify real resources after evaluating configuration, state, and provider information. A syntactically valid configuration can still violate critical system assumptions: a subnet belongs to the wrong VPC, the provider points to the wrong account, a resource size is outside the approved list, or a dependency fails to meet a required condition.

`precondition` lets you declare conditions that must be true before Terraform performs an operation on a resource or reads a data source. When the condition is false, Terraform reports an error with the message provided by the author and stops the protected operation. This mechanism places operational assumptions right beside the object using them, helping reviewers see why a resource is only allowed to deploy under certain conditions.

After this lesson, learners can:

- Explain the role of `precondition` in the Terraform resource lifecycle.
- Declare `precondition` inside the `lifecycle` block of a resource or data source.
- Choose appropriate conditions to verify account, region, network, quotas, and dependent inputs.
- Understand when preconditions are evaluated and how unknown values are handled.
- Use `count` and `for_each` in per-instance conditions.
- Distinguish preconditions from variable validation, postconditions, and `check` blocks.
- Design actionable error messages and avoid creating dependency cycles.
- Test both passing and failing cases before putting a module into use.

## 1. What Does a Precondition Protect?

A precondition is a prerequisite condition that Terraform must confirm before proceeding with operations on the configured object. It typically protects an assumption whose violation would make the operation unsafe or create infrastructure in the wrong environment.

For example, an application may only be deployed into a subnet belonging to the selected VPC. If an operator accidentally passes a subnet from another VPC, Terraform should not continue creating the instance merely because the subnet ID has a valid format.

A resource can declare:

```hcl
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
      error_message = "Selected subnet must belong to the VPC declared for the application."
    }
  }
}
```

Terraform reads subnet details through the data source. Before operating on the instance, the precondition checks whether the actual `vpc_id` matches the expected VPC. If it does not, plan/apply stops with a clear message instead of continuing to create the instance in the wrong network.

Preconditions are especially useful when the condition depends on multiple values, data read from a provider, or an architectural assumption that cannot be checked solely through a variable's data type.

## 2. Precondition Syntax in lifecycle

For resources and data sources, `precondition` is declared inside the `lifecycle` block:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = var.instance_type != "t2.nano"
      error_message = "Instance type t2.nano is not allowed for the application."
    }
  }
}
```

A precondition has two required components:

- `condition`: an expression that must return the boolean value `true` for Terraform to continue.
- `error_message`: a message explaining why the condition failed and what the operator should check.

You can declare multiple `precondition` blocks in the same `lifecycle` if the resource needs to guard several independent assumptions:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = contains(var.allowed_instance_types, var.instance_type)
      error_message = "Instance type must be in the platform-approved list."
    }

    precondition {
      condition     = var.environment != "production" || var.enable_encryption
      error_message = "Production environment requires encryption to be enabled."
    }
  }
}
```

Each condition should have its own message. Avoid combining too many unrelated checks into one complex expression because operators will struggle to tell which assumption failed.

## 3. When Terraform Evaluates Preconditions

Evaluation timing matters because it determines whether a precondition can prevent an operation before the provider makes changes.

For resources:

1. Terraform evaluates the values needed to determine `count` or `for_each`.
2. Terraform evaluates the preconditions of the resource instances.
3. If the conditions pass, Terraform proceeds to evaluate resource arguments and build the operation plan.
4. During apply, the provider performs operations according to the approved plan.

This order allows preconditions to check values from variables, locals, data sources, and other resources before a resource is created or updated. Because `count`/`for_each` must be resolved first, conditions can use `count.index`, `each.key`, and `each.value` within their appropriate scope.

### Preconditions in Data Sources

A data source can also have a `lifecycle` with preconditions. The condition is checked before Terraform reads data from the provider. This is useful for preventing a query from executing when parameters or context do not comply with policy.

```hcl
data "aws_ami" "approved" {
  owners      = [var.approved_ami_owner]
  most_recent = true

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }

  lifecycle {
    precondition {
      condition     = var.approved_ami_owner != ""
      error_message = "An approved AMI owner must be specified before lookup."
    }
  }
}
```

The example above checks the input before the data source runs the query. It does not prove the returned AMI is safe in content; AMI approval still requires its own criteria and process.

### Unknown Conditions at Plan Time

Some values are only available after an upstream resource is created or a data source is read during apply. When a precondition expression contains an unknown value, Terraform can defer evaluation until the value is determined.

For example, the ID of a newly created resource may be unknown during plan. If a precondition depends on that attribute, Terraform cannot conclude immediately. Once the value becomes known, Terraform can evaluate the condition.

If a condition is already known to be `false`, Terraform reports an error during plan. If it is still unknown, plan can proceed with the condition deferred; when Terraform has enough data at a later stage, the condition must still pass before the protected operation proceeds.

Do not try to force every unknown value to a default using `coalesce`, `try`, or `can` if doing so defeats the purpose of the check. Clarify which data is knowable at plan time and which is only available after the provider performs the operation.

## 4. Choosing the Right Condition Type

Terraform offers several checking mechanisms. Choosing the right place helps errors appear at the right moment and lets users see which object is responsible.

| Mechanism | Scope | Timing/Purpose | On Failure |
| --- | --- | --- | --- |
| Variable validation | Input variable | Checks input values right at the module boundary. | Plan/apply stops with a validation error. |
| `precondition` | Resource, data source, or output | Checks assumptions that must be true before continuing an operation/object evaluation. | Terraform reports an error and blocks the protected operation. |
| `postcondition` | Resource, data source, or output | Checks results after the object is read or operated on. | The object may already have been created/updated; Terraform blocks dependent downstream objects. |
| `check` block | Configuration-wide assertion | Checks overall conditions or system state. | Normally emits a warning; does not block plan/apply. |

### Use Variable Validation for Pure Inputs

If a condition only checks a value passed in by the caller, prefer validation directly on the variable:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}
```

This associates the error directly with the bad input instead of waiting until a specific resource uses the variable.

### Use Preconditions for Resource-Bound Assumptions

If a condition depends on another resource or data source, or applies only to a specific operation, a resource precondition fits better:

```hcl
data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "production_logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Provider must authenticate into the configured production AWS account."
    }
  }
}
```

Variable validation can verify that `expected_account_id` is non-empty, but only a precondition referencing caller identity can compare the account the provider is actually using.

## 5. Guarding Account and Region Before Creating Resources

A serious mistake is running Terraform with valid credentials that point to the wrong account or region. The provider can still create resources successfully, just in the wrong scope.

You can use data sources to determine the current identity and preconditions to compare them:

```hcl
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

resource "aws_kms_key" "application" {
  description             = "KMS key for application"
  deletion_window_in_days = 30

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Wrong AWS account. Check pipeline role or credentials."
    }

    precondition {
      condition     = data.aws_region.current.name == var.expected_region
      error_message = "Wrong AWS region. Check provider configuration."
    }
  }
}
```

Identity data sources reveal which provider configuration is active. If a module uses provider aliases, reference the data source configured with the matching alias. Do not compare against a data source using the default provider if the resource actually uses a different alias.

Preconditions are an additional safeguard. IAM, account boundaries, policies, and credential separation remain the primary controls. Anyone with broad permissions can still run commands outside Terraform or modify the configuration to bypass conditions in the module.

## 6. Checking Relationships Between Resources

Preconditions can ensure a resource is only created when data from another resource meets requirements.

For example, an application must reside in the expected VPC:

```hcl
variable "expected_vpc_id" {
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
  subnet_id     = data.aws_subnet.selected.id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.expected_vpc_id
      error_message = "Subnet does not belong to the expected VPC; check subnet_id and expected_vpc_id."
    }
  }
}
```

Referencing `data.aws_subnet.selected.vpc_id` creates a dependency in the graph. Terraform needs to read the subnet before it can resolve the instance's precondition. If the data source cannot find the subnet or lacks read permissions, Terraform reports a query error before creating the instance.

### Avoiding Dependency Cycles

Do not let a precondition on resource A reference a value from resource B while B depends on A. Otherwise the dependency graph can form a cycle and Terraform cannot determine an operation order.

Design to avoid:

- Resource A has a precondition checking an output of B.
- Resource B uses an attribute of A to determine its arguments or its own precondition.

Find an independent data source, split foundational resources into a separate module, or move the condition to a higher configuration boundary. Preconditions are not a tool for breaking dependency cycles.

## 7. Using `can` and `try` to Write Safe Conditions

An expression can error when data is malformed or missing attributes. `can` checks whether an expression evaluates without error; `try` selects a fallback expression when an expression errors.

Example checking a CIDR:

```hcl
variable "vpc_cidr" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = can(cidrhost(var.vpc_cidr, 0))
      error_message = "vpc_cidr must be a valid IPv4 CIDR."
    }
  }
}
```

However, if this is purely an input format check, variable validation is usually more appropriate:

```hcl
variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}
```

Use `can` when you want an expression to return a boolean instead of raising an evaluation error. Do not use `try` to mask every error into a default value without reason; a protective condition must fail clearly when data does not meet requirements.

## 8. Applying Preconditions Per Instance with `for_each`

When a resource uses `for_each`, preconditions are evaluated per instance. You can use `each.key` and `each.value` to check each element's own data.

```hcl
variable "ingress_rules" {
  type = map(object({
    from_port = number
    to_port   = number
    protocol  = string
    cidr      = string
  }))
}

resource "aws_security_group_rule" "ingress" {
  for_each = var.ingress_rules

  type              = "ingress"
  from_port         = each.value.from_port
  to_port           = each.value.to_port
  protocol          = each.value.protocol
  cidr_blocks       = [each.value.cidr]
  security_group_id = var.security_group_id

  lifecycle {
    precondition {
      condition     = each.value.from_port <= each.value.to_port
      error_message = "Start port must be less than or equal to end port for each ingress rule."
    }
  }
}
```

If an element has an invalid port range, that instance's precondition fails. The key name helps the operator identify which rule needs fixing.

For checks based purely on input structure, variable validation can catch errors earlier. Preconditions fit when the condition is tied to the resource instance or requires dependent data available only in the resource context.

## 9. Applying Preconditions with `count`

A resource using `count` can reference `count.index` in a precondition because Terraform determines the instance count before evaluating the condition:

```hcl
variable "subnet_ids" {
  type = list(string)
}

resource "aws_instance" "worker" {
  count = length(var.subnet_ids)

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_ids[count.index]

  lifecycle {
    precondition {
      condition     = length(var.subnet_ids) > 0
      error_message = "At least one subnet must be provided for worker."
    }
  }
}
```

The example above illustrates instance scope. Because `count = length(var.subnet_ids)`, when the list is empty Terraform creates no instances on which to evaluate the precondition. Therefore, the condition "there must be at least one subnet" should be placed in variable validation or a module-boundary check, not relied upon solely in a looped resource's precondition.

This is a key point to remember: a resource precondition cannot guard an operation that does not exist when `count = 0`. Place conditions where they are always evaluated if they must hold for the entire module.

## 10. Preconditions on Data Sources

Data sources read information from providers, usually during plan if all arguments are known. Preconditions in `lifecycle` can check query parameters or prerequisites before reading.

Example allowing AMI lookups only from an approved owner:

```hcl
data "aws_ami" "application" {
  most_recent = true
  owners      = [var.ami_owner_id]

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }

  lifecycle {
    precondition {
      condition     = can(regex("^[0-9]{12}$", var.ami_owner_id))
      error_message = "ami_owner_id must be a 12-digit AWS account ID."
    }
  }
}
```

The precondition confirms the owner ID format before the data source queries. It does not confirm that the owner belongs to a trusted list; the trusted list must be configured from an authoritative policy source.

If the condition needs to inspect results returned by the data source, use a postcondition or an appropriate check after the data source has read. Preconditions run before reading and therefore cannot check attributes produced by that read.

## 11. Distinguishing Preconditions from Postconditions

Preconditions check what must be true before an operation; postconditions check results after the object has been read or operated on.

For example, before creating a load balancer, you can require at least two subnets in different Availability Zones. After creation, you can verify that a DNS name was returned by the provider.

```hcl
resource "aws_lb" "application" {
  name               = var.load_balancer_name
  load_balancer_type = "application"
  subnets            = var.subnet_ids

  lifecycle {
    precondition {
      condition     = length(var.subnet_ids) >= 2
      error_message = "Application Load Balancer requires at least two subnets."
    }

    postcondition {
      condition     = self.dns_name != ""
      error_message = "Load balancer must have a DNS name after creation."
    }
  }
}
```

`self` is used in postconditions to access attributes of the resource itself. Do not use `self` in a resource's precondition because preconditions are evaluated before Terraform processes the arguments and state of that resource itself.

If a postcondition fails, the resource may already have been created or updated. Terraform stops dependent downstream resources from proceeding, but does not automatically undo the operation that occurred. Hence, conditions meant to prevent an operation from starting in the first place belong in a precondition.

## 12. Distinguishing Preconditions from `check` Blocks

`check` blocks suit overall assertions or system-state checks that the team wants to observe during plan/apply. When an assertion in a check block fails, Terraform typically emits a warning and continues instead of blocking the operation.

Example checking an endpoint with the HTTP provider:

```hcl
check "application_endpoint" {
  data "http" "application" {
    url = var.application_health_url
  }

  assert {
    condition     = data.http.application.status_code == 200
    error_message = "Application health endpoint did not return HTTP 200."
  }
}
```

This check is useful for observing endpoint health, but it is not a barrier blocking resource creation. If a condition must hold for a resource to be deployed, use a precondition or a policy/approval mechanism capable of blocking.

## 13. Error Messages Must Enable Operators to Take Action

A good precondition should clearly state:

- Which condition failed.
- Which value or object needs checking.
- Why the condition matters.
- Whether the operator should fix an input, provider, or dependency.

Overly generic message:

```hcl
precondition {
  condition     = var.environment == "production"
  error_message = "Invalid configuration."
}
```

More useful message:

```hcl
precondition {
  condition     = var.environment != "production" || var.enable_encryption
  error_message = "Production requires enable_encryption=true; check tfvars file and environment policy."
}
```

Do not put secrets, tokens, private keys, or sensitive data into `error_message`. Messages can appear in terminals, CI logs, and pull request checks.

## 14. Limitations to Understand

Preconditions are checks during Terraform evaluation, not a transaction lock over the entire system.

Key limitations:

- Conditions only check data Terraform can access in the graph.
- Unknown values can cause evaluation to be deferred.
- Out-of-band changes outside Terraform after a plan is created can invalidate assumptions.
- Preconditions do not replace IAM, SCPs, policy engines, or cloud account controls.
- Preconditions do not guarantee the provider API will accept the operation.
- Preconditions do not automatically roll back other operations already executed earlier.
- Conditions referencing other resources can create dependencies or cycles.
- A precondition placed on a resource with `count = 0` is not evaluated for any instance.

For production environments, combine preconditions with reviewed saved plans, backend locking, approval gates, separate credentials, and cloud-platform policies.

### Plans Can Become Stale

If a precondition relies on data read at plan time, external state may change while waiting for approval. A saved plan is tied to the state and data evaluated when the plan was created; it does not lock the entire remote infrastructure.

If important changes happen between plan and apply, generate a new plan, re-review conditions, and re-approve. Do not apply an old saved plan when you already know environmental assumptions no longer hold.

## 15. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Precondition does not catch input errors early | Pure variable condition placed on resource instead of variable validation. | Move input checks to `validation` on the variable. |
| Condition is always unknown in plan | Expression depends on attributes only available after apply. | Determine whether the condition can be checked earlier using inputs or data sources. |
| Using `self` in precondition | Confusing precondition with postcondition. | Use inputs or references to other resources; only use `self` in postconditions. |
| No error even when list is empty | Resource uses `count = 0`, leaving no instances to evaluate the precondition. | Put the condition in variable validation or an appropriate module-level check. |
| Plan fails with cycle | Precondition references a resource that depends back on the checked resource. | Split dependencies, use independent base data, or move the check to a module boundary. |
| Unhelpful error message | `error_message` is too generic or gives no action. | Write messages naming the input/resource and remediation steps. |
| Using `check` to block apply | Failed check assertions normally emit warnings only. | Use preconditions for mandatory rules or a blocking policy gate. |
| Precondition passes yet provider rejects | Condition only checks one assumption, not all API/quota/permission rules. | Handle provider diagnostics and add needed checks/policies. |
| Applying stale plan after environment changes | Assumptions checked during plan are stale. | Generate a new plan and re-review before apply. |

## 16. Precondition Design Workflow

1. **Identify risk:** which operation would be dangerous if an assumption is false?
2. **Choose subject:** does the condition belong to an input, resource, data source, or whole system?
3. **Choose mechanism:** variable validation, precondition, postcondition, or check block.
4. **Identify data source:** which variable, local, data source, or upstream resource supplies the value?
5. **Check timing:** is the condition knowable at plan time, or will it be unknown until apply?
6. **Write clear expression:** return a boolean, handle null/unknown, and avoid masking errors.
7. **Write error message:** explain cause and remediation action.
8. **Check dependency graph:** avoid cycles and overly broad dependencies.
9. **Test both branches:** true condition must allow plan; false condition must stop with the expected message.
10. **Review limits:** confirm the precondition does not replace IAM permissions, policies, or provider validation.
11. **Post-deployment tracking:** retain plans and condition errors in the audit trail per policy.

## 17. Testing Preconditions

Do not test only the success case. Every precondition should have at least one passing case and one failing case.

Example logic test cases for a VPC account guard:

| Case | Actual Account | Expected Account | Result |
| --- | --- | --- | --- |
| Right account | `111122223333` | `111122223333` | Precondition passes. |
| Wrong account | `444455556666` | `111122223333` | Precondition fails and stops operation. |
| Missing expected account ID | `111122223333` | Empty | Input validation should fail earlier. |

With the Terraform test framework (Terraform 1.6 and later), you can build test cases using fixtures or mock providers to verify passing and failing conditions. Ensure tests confirm that the right object is blocked, not merely that the HCL expression parses.

### Testing Checklist

- Test with valid values.
- Test with intentionally invalid values.
- Test with null/empty values if data types allow them.
- Test with unknown data if the graph can produce that scenario.
- Confirm error messages are actionable.
- Confirm resources are not created/updated when a precondition fails.
- Confirm unrelated resources do not gain overly broad dependencies.
- Test when using `count` or `for_each` with multiple instances.

## 18. Comprehensive Example: Creating a Database Only When Environment Conditions Pass

Suppose a production database can only be created when:

- The provider uses the right account.
- Encryption is enabled.
- The subnet group belongs to the right VPC.
- There are at least two private subnets.

Configuration example:

```hcl
data "aws_caller_identity" "current" {}

data "aws_subnet" "private" {
  for_each = toset(var.private_subnet_ids)
  id       = each.value
}

resource "aws_db_subnet_group" "application" {
  name       = "application-${var.environment}"
  subnet_ids = var.private_subnet_ids

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Database may only be created in the account declared for this environment."
    }

    precondition {
      condition     = var.environment != "production" || var.storage_encrypted
      error_message = "Production database requires storage_encrypted to be enabled."
    }

    precondition {
      condition     = length(var.private_subnet_ids) >= 2
      error_message = "Database subnet group requires at least two private subnets."
    }
  }
}
```

To verify that each subnet belongs to the expected VPC, you can add an appropriate condition based on the `aws_subnet.private` data source and ensure the expression handles the collection properly. Example:

```hcl
resource "aws_db_subnet_group" "application" {
  name       = "application-${var.environment}"
  subnet_ids = var.private_subnet_ids

  lifecycle {
    precondition {
      condition = alltrue([
        for subnet in data.aws_subnet.private : subnet.vpc_id == var.expected_vpc_id
      ])
      error_message = "All private subnets must belong to expected_vpc_id."
    }
  }
}
```

These are two snippets illustrating the same idea; in a real configuration, merge the conditions into a single resource block and confirm that inputs and data sources share the same subnet set. In addition, check quotas, engine version, backup retention, and other database requirements with appropriate validations/policies.

## 19. Review Checklist Before Adding Preconditions to a Module

**Purpose**

- What risk is being prevented?
- Must the condition truly hold before the operation?
- Should variable validation be used instead of a precondition?

**Expression**

- Does `condition` return a clear boolean?
- Are null, empty collections, and unknowns handled properly?
- Does it reference the right provider alias/account/region?
- Is `self` accidentally referenced inside a precondition?

**Dependencies**

- Does the condition create sensible dependencies?
- Is there any risk of cycles or overly broad dependencies?
- Are values known at plan time or do they wait for apply?

**Messages and Testing**

- Does the error message clearly state the failed condition and remediation?
- Are both passing and failing cases tested?
- Is it verified that the protected operation is actually blocked?
- Are multi-instance cases with `count`/`for_each` tested?

**Operations**

- Are preconditions combined with proper IAM and policies?
- Are saved plans reviewed and regenerated when assumptions change?
- Do logs avoid containing secrets or sensitive information?

## Conclusion

`precondition` places mandatory conditions right next to the resource or data source that needs protection. Terraform evaluates the condition before proceeding with the protected operation; if the condition is false, it stops with a team-defined message. Use variable validation for pure inputs, preconditions for assumptions required before operations, postconditions for post-operation results, and `check` blocks for non-blocking overall checks. Conditions need clear data sources, sensible handling of unknowns, no dependency cycles, and testing across both passing and failing branches. Preconditions are one layer of defense in Terraform; they must work alongside IAM, policies, plan reviews, and deployment controls to protect production infrastructure.
