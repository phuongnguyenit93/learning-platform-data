# Applying Postconditions to Verify Results After Reading or Creating

Terraform can check conditions before performing an operation and check results again after a provider reads or creates resources. `postcondition` is used for the post-check step: it confirms whether data returned by the provider or attributes of a resource after an operation meet requirements. Through this, configurations can express important invariants such as ensuring an AMI comes from an approved publisher, a database has encryption enabled, or a resource resides in the right subnet.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, conditions are part of a controlled deployment workflow. This lesson focuses on `postcondition` in resources and data sources, how to reference `self`, when Terraform evaluates conditions, what happens when a condition fails, and how to distinguish postconditions from preconditions and `check` blocks.

## Objectives

After this lesson, learners can:

- Explain the role of postconditions in verifying provider results.
- Declare postconditions inside `lifecycle` of resources and data sources.
- Use `self` to inspect attributes of the object just read or created.
- Identify when a condition is evaluated if values are only known after apply.
- Understand the impact of a failed postcondition on the resource and downstream dependencies.
- Distinguish postconditions, preconditions, and `check` blocks.
- Design useful error messages and remediation procedures after a check fails.

## 1. What Is a Postcondition?

A postcondition is a condition that Terraform evaluates after receiving a result from the provider. The condition must return a boolean value:

- `true`: the result meets the declared requirement.
- `false`: the result does not meet the requirement; Terraform reports an error with the `error_message` text.

Postconditions are suitable for verifying attributes returned by the provider after reading or creating a resource. For example:

- The selected AMI must belong to an approved AWS account/publisher.
- The AMI must have the `x86_64` architecture.
- The created database must have storage encryption enabled.
- The instance must be placed in the designated subnet.
- The returned endpoint or identifier must satisfy system rules.

Postconditions turn post-operation requirements into part of the Terraform configuration. When others change inputs, providers, or environments, these conditions continue to be evaluated during subsequent plan/apply runs as appropriate.

## 2. Postcondition Structure in lifecycle

A postcondition is declared inside the `lifecycle` block of a resource or data source. A block has two key attributes:

- `condition`: a boolean expression describing the requirement to satisfy.
- `error_message`: the message Terraform displays when the condition returns `false`.

General example:

```hcl
resource "example_resource" "sample" {
  # Resource configuration attributes

  lifecycle {
    postcondition {
      condition     = self.status == "ready"
      error_message = "Resource must be in ready state after creation."
    }
  }
}
```

Inside a postcondition, `self` represents the object for which the provider just supplied information. For a resource, it is the resource being managed; for a data source, it is the result read from the target system.

The example above only illustrates structure. When using real resources/providers, choose attributes present in the resource schema that matter to operational requirements.

## 3. Using Postconditions to Verify Data Sources

A data source reads information from a target system rather than creating a resource. A postcondition can verify the read result before dependent resources consume that data.

Example selecting an approved AMI:

```hcl
variable "expected_ami_owner_id" {
  type = string
}

data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.expected_ami_owner_id]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.owner_id == var.expected_ami_owner_id
      error_message = "Read AMI must belong to the approved owner."
    }

    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI must use the x86_64 architecture."
    }
  }
}
```

The two postconditions verify:

1. `owner_id` of the read AMI must match the configured owner ID.
2. The AMI architecture must be `x86_64`.

If the data source returns an AMI failing either condition, Terraform reports an error instead of continuing to treat that data as a valid result. Resources depending on `data.aws_ami.approved` will not proceed when the post-check fails.

Additional conditions help protect configurations from accidentally picking the wrong image due to overly broad filters, catalog changes, or bad inputs. However, conditions only verify declared attributes; they do not replace reviewing AMI sources, image update processes, or security policies.

## 4. Using Postconditions to Verify Resources After Creation

For managed resources, a postcondition checks results after the provider executes a create or update operation and supplies the corresponding attributes.

Example creating a database with storage encryption:

```hcl
resource "aws_db_instance" "orders" {
  identifier        = "orders-production"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100

  username = var.db_username
  password = var.db_password

  storage_encrypted = true

  lifecycle {
    postcondition {
      condition     = self.storage_encrypted
      error_message = "Database must have storage encryption enabled after creation."
    }

    postcondition {
      condition     = self.engine == "postgres"
      error_message = "Created database must use PostgreSQL."
    }
  }
}
```

Terraform evaluates the attributes returned by the provider to verify the database meets requirements. This is useful when a critical attribute needs confirmation in the actual result rather than relying solely on HCL declaring the desired value.

Do not put passwords or secrets into `error_message`. Error messages may appear in terminals, CI logs, or observability systems; include only the information needed to identify the failed condition.

## 5. self in Postconditions

`self` is the current object that the postcondition is verifying. It lets the condition access provider-supplied attributes without referencing the resource again by its full address.

Example:

```hcl
resource "aws_instance" "application" {
  ami           = data.aws_ami.approved.id
  instance_type = "t3.small"
  subnet_id     = var.private_subnet_id

  lifecycle {
    postcondition {
      condition     = self.subnet_id == var.private_subnet_id
      error_message = "Instance must be placed in the selected private subnet."
    }

    postcondition {
      condition     = self.ami == data.aws_ami.approved.id
      error_message = "Instance must use the verified AMI."
    }
  }
}
```

In each condition:

- `self.subnet_id` is the subnet ID of the instance being checked.
- `self.ami` is the AMI ID recorded by the provider for the instance.
- `var.private_subnet_id` and `data.aws_ami.approved.id` are the input/output values used for comparison.

`self` only has meaning in a postcondition context, where Terraform already has an object to verify. Preconditions are evaluated before the operation and therefore cannot use `self` to reference results that do not yet exist.

## 6. Multiple Postconditions in One Resource

A resource can have multiple postconditions to check independent requirements. Each condition needs a clear `error_message`.

```hcl
resource "aws_s3_bucket" "audit" {
  bucket = var.audit_bucket_name

  tags = {
    Environment = var.environment
    DataClass   = "restricted"
  }

  lifecycle {
    postcondition {
      condition     = self.bucket == var.audit_bucket_name
      error_message = "Actual bucket name must match the configured name."
    }

    postcondition {
      condition     = self.tags["DataClass"] == "restricted"
      error_message = "Audit bucket must have DataClass=restricted."
    }
  }
}
```

Terraform requires all relevant postconditions to pass. When one condition fails, its message tells the operator which requirement was not met.

Split conditions by meaningful invariant. Avoid combining too many comparisons into one long expression because the error message will struggle to pinpoint the cause.

## 7. When Does Terraform Evaluate Postconditions?

A postcondition can only be evaluated once the necessary values are ready.

- For a data source, the provider reads the object and Terraform evaluates the postcondition against the returned data.
- For a resource, Terraform evaluates the postcondition after receiving results from the provider operation and once relevant attributes are known.
- If the expression depends on attributes determined only during apply, evaluation may be deferred until apply.
- If values are already known at plan time, Terraform may detect unsatisfied conditions earlier, depending on dependencies and available data.

For example, `self.id`, `self.endpoint`, or computed attributes may be unknown during plan. Terraform cannot conclude the condition until the provider returns the value.

```hcl
resource "aws_db_instance" "orders" {
  # Database creation attributes

  lifecycle {
    postcondition {
      condition     = self.endpoint != ""
      error_message = "Database must return an endpoint after creation."
    }
  }
}
```

In the example, the endpoint is typically only known by the provider after the database is created. Terraform performs the check once the value can be evaluated.

## 8. What Happens When a Postcondition Fails?

A failed postcondition is an error during plan/apply, not an ordinary warning. Terraform displays `error_message` and stops downstream dependent operations from continuing while the required result has not passed the check.

For a data source:

- The provider has executed the read operation.
- The read result failed the condition.
- Terraform reports an error and does not continue processing resources depending on the invalid result.

For a managed resource:

- The provider may have already created or updated the resource successfully on the target system.
- Afterward, the postcondition discovers the result does not meet the requirement.
- Terraform reports an error and prevents downstream dependencies from continuing.
- Terraform does not automatically roll back or delete the resource just because a postcondition failed.

Because creation may have succeeded before the post-check failed, do not assume no resource exists. Inspect state and the target system before re-running apply or performing cleanup.

## 9. Example of a Dependency Flow Blocked by a Postcondition

Suppose an application module needs a database endpoint. The database is created first, then Terraform checks encryption and the endpoint before processing dependent resources.

```hcl
resource "aws_db_instance" "orders" {
  identifier        = "orders-production"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100
  storage_encrypted = true

  username = var.db_username
  password = var.db_password

  lifecycle {
    postcondition {
      condition     = self.storage_encrypted
      error_message = "Do not proceed with deployment if the database is not encrypted."
    }
  }
}

resource "aws_ssm_parameter" "database_endpoint" {
  name  = "/orders/database/endpoint"
  type  = "String"
  value = aws_db_instance.orders.endpoint
}
```

The parameter resource references the endpoint from the database and therefore depends on the database. If the database postcondition fails, Terraform does not proceed with the dependent resource as if the database met requirements.

However, the database may already have been created. The operator needs to verify the resource and state, then decide whether to fix the configuration, adjust policies, or handle the existing resource through a safe procedure.

## 10. Distinguishing Postconditions and Preconditions

Preconditions verify input conditions before Terraform performs an operation. Postconditions verify results after the provider reads or creates an object.

| Criterion | `precondition` | `postcondition` |
| --- | --- | --- |
| Timing | Before the operation or before using results | After the provider reads/creates/updates and returns results to check |
| Purpose | Check assumptions and inputs | Check invariants of results |
| Typical data used | Variables, locals, known dependency attributes | `self` and attributes returned by the provider |
| On failure | Prevents the corresponding operation from starting/continuing | Reports error after results arrive, blocks downstream dependencies |
| Example | CIDR must fall within an allowed range | Actual instance must reside in the chosen subnet |

Combined example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id

  lifecycle {
    precondition {
      condition     = contains(["t3.small", "t3.medium"], var.instance_type)
      error_message = "Instance type must be in the approved list."
    }

    postcondition {
      condition     = self.subnet_id == var.private_subnet_id
      error_message = "Created instance must reside in the selected private subnet."
    }
  }
}
```

The precondition verifies the instance type input before creation. The postcondition verifies the subnet ID returned by the provider after creation.

## 11. Distinguishing Postconditions from Check Blocks

A `check` block is a configuration-level assertion mechanism, typically used to monitor or check broader assumptions. A `check` block can contain one or more `assert` blocks.

Example checking the active region:

```hcl
variable "expected_region" {
  type = string
}

data "aws_region" "current" {}

check "deployment_region" {
  assert {
    condition     = data.aws_region.current.name == var.expected_region
    error_message = "AWS provider is using a region different from the expected region."
  }
}
```

The key difference is that when an assertion in a `check` block fails, Terraform emits a warning and can still continue other operations. A failed postcondition creates an error and stops downstream dependencies from proceeding.

| Mechanism | Timing | When Condition Is False | Typical Scope |
| --- | --- | --- | --- |
| Precondition | Before operation | Error, blocks operation | Inputs or assumptions of a resource/data source |
| Postcondition | After read/create/update | Error, blocks downstream dependencies | Specific results of a resource/data source |
| `check` block | End of plan/apply per check mechanism | Warning, does not block the entire workflow | Monitoring and verifying broader assumptions |

The `check` block was introduced in Terraform 1.5. Preconditions and postconditions have been supported since Terraform 1.2. Declare an appropriate `required_version` if your configuration uses these features.

## 12. Choosing Suitable Attributes to Post-Check

A good postcondition checks meaningful attributes verifiable using provider-returned data.

Examples of suitable requirements:

- `self.storage_encrypted == true` to verify the database has encryption enabled.
- `self.subnet_id == var.private_subnet_id` to verify the instance is in the intended subnet.
- `self.owner_id == var.expected_ami_owner_id` to verify the image source.
- `self.architecture == "x86_64"` to verify the image architecture.
- `self.tags["Environment"] == var.environment` to verify critical metadata.

Avoid conditions that:

- Are always true or only check values already known from inputs without verifying results.
- Depend on attributes absent from the provider schema.
- Use random values or time, making conditions hard to reproduce.
- Check an external service state that the provider cannot actually observe.
- Put secrets or sensitive information into error messages.

Postconditions only verify attributes Terraform/providers can supply. For instance, `self.endpoint != ""` confirms the endpoint has a value, but does not prove the application can connect successfully or that the database is ready to serve queries. Readiness checks require health checks or appropriate application-layer testing mechanisms.

## 13. Designing Useful error_message Values

Error messages should help operators know which invariant failed and where to investigate.

Overly generic message:

```hcl
postcondition {
  condition     = self.storage_encrypted
  error_message = "Invalid resource."
}
```

More specific message:

```hcl
postcondition {
  condition     = self.storage_encrypted
  error_message = "Database orders must have storage encryption enabled per data policy."
}
```

A good message should:

- State the violated requirement.
- Specify the relevant resource or attribute when helpful.
- Suggest investigation paths, such as checking the provider, account, region, or policy.
- Not reveal passwords, tokens, private keys, or sensitive data.
- Avoid blaming operators or using unclear wording.

## 14. Postconditions and the Dependency Graph

Postconditions can affect how the dependency graph progresses. Terraform must evaluate the condition before letting dependent resources continue.

```mermaid
flowchart TD
    A[Read AMI via data source] --> B[Postcondition verifies owner and architecture]
    B --> C{Result valid?}
    C -->|Yes| D[Create EC2 instance]
    C -->|No| E[Report error, do not process dependent resources]
    D --> F[Postcondition verifies subnet]
    F --> G{Correct subnet?}
    G -->|Yes| H[Continue dependent resources]
    G -->|No| I[Report error, block downstream dependencies]
```

When a condition references attributes of another resource, those references can also create implicit dependencies. Avoid creating dependency cycles when designing conditions.

For example, do not let a postcondition on resource A reference an output of resource B while B depends on A. If a cycle appears, separate responsibilities or move the invariant to where enough data is available without creating a circular dependency.

## 15. Unknown Values and Evaluation Timing

During plan, many attributes are only known after the provider creates the resource. Terraform represents them as unknown values until apply.

Example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    postcondition {
      condition     = self.private_ip != ""
      error_message = "Instance must have a private IP after creation."
    }
  }
}
```

If the private IP is not yet present during plan, Terraform cannot resolve the condition immediately. Only after the provider returns the private IP following creation can Terraform evaluate it.

Therefore, a plan without postcondition errors does not necessarily prove all conditions will pass during apply if required values remain unknown. Reviewers should read the plan to see which conditions have already been verified and which will be checked during apply.

## 16. Handling a Failed Postcondition

When Terraform reports a failed postcondition:

1. Read the exact resource address and `error_message`.
2. Identify which attribute the condition is checking.
3. Inspect the plan/apply output and provider diagnostics.
4. Verify the actual resource on the cloud or target system.
5. Inspect state using `terraform state list` and `terraform state show ADDRESS` when appropriate.
6. Determine whether the failure came from inputs, provider, API, eventual consistency, or the actual resource violating policy.
7. Fix the root cause or adjust the condition after verifying business requirements.
8. Run a new plan to understand subsequent impacts.
9. Re-apply only after knowing what resources exist and what state is recording.
10. Handle partially created resources via approved cleanup/recovery procedures if needed.

Do not delete state or run import/remove just to make the error message disappear. Those state operations can break Terraform's link to existing resources.

## 17. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Invalid `self` | Using self outside a postcondition or in the wrong block context | Use self inside the postcondition of the corresponding resource/data source. |
| Condition does not return boolean | Expression has a non-bool data type | Write a clear comparison or boolean expression. |
| Postcondition fails after resource creation | Provider created the resource but actual attributes failed the invariant | Check remote object and state; do not assume Terraform rolled back. |
| Data source fails postcondition | Read result is outside the accepted scope | Check filters, provider/account/region, and data policies. |
| Condition unknown during plan | Attribute only known at apply time | Read plan and wait for Terraform to evaluate when the provider returns results. |
| Dependent resource not created | Dependency's postcondition failed | Fix the cause on the upstream resource, then re-run plan/apply. |
| Check block only emits warning | `check` assertion is not a postcondition | Use postcondition if the invariant must block dependencies when false. |
| Condition creates dependency cycle | Circular references between resources | Split invariants or adjust module/resource boundaries. |
| Error message leaks data | Inserting secrets or sensitive attributes into the message | Use static messages naming only the invariant and relevant resource. |
| Endpoint post-check passes yet app fails | Having an endpoint does not mean the service is healthy | Add application-level health checks or monitoring systems. |

## 18. Postcondition Review Process

When reviewing a pull request containing postconditions, check:

- Does the condition express a concrete business or security invariant?
- Does the referenced attribute exist in the provider/resource schema?
- Does `self` point to the right resource/data source?
- Is the condition's value knowable at plan time or only after apply?
- If the condition fails, could the resource already have been created or modified?
- Which dependent resources will be blocked?
- Is `error_message` clear enough and free of secrets?
- Does the condition duplicate a precondition or `check` block?
- Does it create a dependency cycle?
- Is an application-level health check needed instead of checking only provider attributes?

Postconditions should be used for verifiable requirements that have clear consequences when unmet. If a check is purely informational or monitoring-oriented, a `check` block may be more suitable.

## 19. Hands-On Exercise

Create a data source reading an AMI and an EC2 resource in a lab environment. The goal is to verify the read result before creating the instance and verify attributes after creation.

Configuration example:

```hcl
variable "expected_ami_owner_id" {
  type = string
}

variable "private_subnet_id" {
  type = string
}

data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.expected_ami_owner_id]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.owner_id == var.expected_ami_owner_id
      error_message = "AMI must belong to the approved owner."
    }

    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI must have the x86_64 architecture."
    }
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.approved.id
  instance_type = "t3.small"
  subnet_id     = var.private_subnet_id

  lifecycle {
    postcondition {
      condition     = self.subnet_id == var.private_subnet_id
      error_message = "Instance must reside in the selected private subnet."
    }
  }
}
```

Steps:

1. Declare `expected_ami_owner_id` and `private_subnet_id` for the lab environment.
2. Run `terraform init` and `terraform validate`.
3. Run `terraform plan`, identifying which attributes are known and which are still unknown.
4. Change the filter or owner ID in the lab to observe the data source postcondition fail.
5. Restore the valid owner ID and apply in an authorized lab environment.
6. Observe the EC2 postcondition after the provider returns the subnet ID.
7. Try creating an intentionally failing condition in the lab; inspect the error message and verify the resource/state before fixing it.
8. Add a precondition verifying that the subnet ID input is non-empty.
9. Write a `check` block to check the region and compare its warning against a postcondition error.
10. Use `terraform destroy` in the lab state to clean up test resources.

If you do not have a lab AWS account, you can complete the exercise by analyzing a hypothetical plan, describing when each condition is evaluated, and explaining why a failed postcondition does not automatically roll back the resource.

## Self-Check

- What does a postcondition verify after the provider reads or creates an object?
- What are the roles of `condition` and `error_message`?
- Which object does `self` represent in resources and data sources?
- When might a postcondition be evaluated at apply instead of plan?
- What happens to dependent resources when a postcondition fails?
- Why must you not assume Terraform automatically rolls back created resources?
- How do preconditions differ from postconditions in timing and purpose?
- How do `check` blocks differ from postconditions in handling failed assertions?
- Why is an endpoint existing insufficient to prove a service is healthy?
- What should be checked before re-running apply after a postcondition failure?
