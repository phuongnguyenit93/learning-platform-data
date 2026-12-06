# Testing Invalid Inputs and Expected Failure Cases

A Terraform test suite must verify both valid cases and cases that must be rejected. For example, a configuration must block environments outside the allowed list, prevent creating instances when inputs violate network policy, and halt if a provider result violates a security invariant. These are negative tests: testing that Terraform catches the exact right error under the exact right condition.

Terraform has a built-in testing framework with `.tftest.hcl` files. In a test, each `run` block supplies input variables, chooses `plan` or `apply`, and can declare `expect_failures` to verify that a specific condition must fail. For the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, negative tests prove that validations, preconditions, and postconditions protect infrastructure against unacceptable inputs or outcomes.

## Objectives

After this lesson, learners can:

- Distinguish positive tests and negative tests in Terraform.
- Organize `.tftest.hcl` test files using `run` blocks.
- Pass test inputs via `variables` blocks.
- Use `expect_failures` to confirm a validation or condition must fail.
- Test variable validations, preconditions, and postconditions.
- Use mock providers to simulate provider results without creating real infrastructure.
- Distinguish expected failures from unexpected test harness/provider errors.
- Design tests covering both boundary cases and positive control cases.
- Integrate negative tests into CI/CD and read test results accurately.

## 1. Why Test Failure Cases?

A configuration tested only with valid inputs does not prove it rejects dangerous cases properly. For instance, an `environment` variable might select a deployment account or role. If the configuration mistakenly accepts `prodution` or an arbitrary name, the pipeline could pick the wrong default or bypass a protective branch.

Negative tests verify that rejection behavior is intentional:

- Invalid environments must be blocked by variable validation.
- Out-of-policy CIDRs or resource sizes must be rejected.
- Preconditions must block operations when input assumptions fail.
- Postconditions must raise errors if the provider returns non-compliant results.
- Tests must pinpoint the exact failing condition rather than merely reporting any arbitrary error.

A good negative test proves two things: invalid cases are genuinely rejected, and adjacent valid cases are still accepted. Testing only failure cases could let a broken configuration that always errors pass the test uselessly.

## 2. Positive Tests and Negative Tests

| Test type | Input/scenario | Expected result |
| --- | --- | --- |
| Positive test | Environment is `development` | Plan succeeds. |
| Negative test | Environment is `prodution` | Variable validation fails. |
| Positive test | CIDR is valid and non-overlapping | Precondition passes. |
| Negative test | CIDR falls outside allowed range | Precondition fails. |
| Positive test | Provider returns instance in private subnet | Postcondition passes. |
| Negative test | Provider returns instance in public subnet | Postcondition fails. |

Positive tests confirm the configuration accepts valid scenarios. Negative tests confirm the configuration rejects invalid scenarios according to the declared rules.

## 3. Terraform Test Framework and File Structure

Terraform includes a built-in testing framework starting in version 1.6. Test files typically use the `.tftest.hcl` or `.tftest.json` extension and are placed in the root module's `tests` directory.

Example structure:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── modules/
│   └── network/
└── tests/
    ├── inputs.tftest.hcl
    ├── preconditions.tftest.hcl
    └── postconditions.tftest.hcl
```

Terraform looks for test files in the root configuration directory and the test directory (`tests` by default). `run` blocks execute sequentially by default. If `command` is omitted, each run defaults to `apply`; therefore, explicitly declare `command = plan` for tests that only check logic and do not need to provision infrastructure.

Terraform executes tests in an isolated test context with ephemeral state and resources. Still, a run using a real provider with `command = apply` can create real cloud resources and incur costs; use mock providers or isolated lab accounts when appropriate.

You can run:

```bash
terraform test
```

Key elements in a test file:

- `run`: defines a test execution with inputs, command, and expectations.
- `command`: selects `plan` or `apply` for the run block.
- `variables`: provides variable values specific to that run.
- `assert`: checks a condition that must be true in a passing run.
- `expect_failures`: declares objects expected to emit errors/failed conditions.
- `mock_provider`: simulates providers and resource/data source data in tests needing simulated results (Terraform 1.7+).

Specify `command` explicitly. Testing validations and preconditions usually needs only `plan`; testing postconditions that depend on resource creation results may require `apply`, ideally paired with a mock provider when real cloud API verification is unnecessary.

## 4. How `run` Blocks Work

A run block has a unique name within the test file. It can select a command, pass variables, declare assertions, or expect failures.

Example:

```hcl
run "accept_development_environment" {
  command = plan

  variables {
    environment = "development"
  }

  assert {
    condition     = var.environment == "development"
    error_message = "Test must use environment development."
  }
}
```

This run executes plan with `environment` set to `development`, then evaluates the assertion. In HCL test files, `variables` is a block and values are assigned inside it.

A test file can contain multiple run blocks to test different scenarios. Name each run descriptively, such as `reject_invalid_region` or `reject_public_subnet`.

## 5. What Does `expect_failures` Mean?

`expect_failures` tells Terraform that the test intentionally expects one or more objects to fail. Rather than treating the failure as an unexpected error, the framework considers it the expected outcome if the exact listed object fails.

Example:

```hcl
run "reject_unknown_environment" {
  command = plan

  variables {
    environment = "prodution"
  }

  expect_failures = [
    var.environment
  ]
}
```

In this example, the test expects variable `environment` to raise a validation error. If validation does not run or the bad value is accepted, the test fails because Terraform did not observe the expected failure.

`expect_failures` must specify the exact object whose condition is expected to fail. Do not use it to say "any error is fine." If the provider fails to initialize, the HCL file has a syntax error, or the test harness breaks, that is not proof that validation works.

Common addresses depend on the condition type:

- `var.name` for variable validation.
- Resource or data source address for preconditions/postconditions attached to that object.
- Output address when testing output preconditions.
- `check` block address when a test needs to confirm the corresponding warning.

Use the exact address matching the configuration under test. For nested modules or resources with `count`/`for_each`, the address must reflect the relevant scope and instance.

## 6. Testing Variable Validation with Invalid Inputs

Variable validation is suited for rejecting out-of-domain values before Terraform plans a deployment.

Example `variables.tf`:

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}

variable "instance_type" {
  type = string

  validation {
    condition     = can(regex("^t3\\.(small|medium|large)$", var.instance_type))
    error_message = "instance_type must be one of t3.small, t3.medium, or t3.large."
  }
}
```

Test file `tests/inputs.tftest.hcl`:

```hcl
run "accept_supported_environment" {
  command = plan

  variables {
    environment  = "staging"
    instance_type = "t3.small"
  }
}

run "reject_unknown_environment" {
  command = plan

  variables {
    environment  = "prodution"
    instance_type = "t3.small"
  }

  expect_failures = [var.environment]
}

run "reject_unsupported_instance_type" {
  command = plan

  variables {
    environment  = "development"
    instance_type = "m7i.large"
  }

  expect_failures = [var.instance_type]
}
```

The first run is a positive test confirming a valid environment is accepted. The remaining two runs are negative tests confirming the right variables are rejected.

If the configuration has other required variables, provide valid values for them in negative runs. That focuses the test on the variable being checked rather than failing on unrelated missing inputs.

## 7. Testing Preconditions

Preconditions verify assumptions before Terraform performs the corresponding operation. You can test them by passing inputs that violate the condition and expecting the resource or data source containing the precondition to fail.

Example configuration:

```hcl
variable "allow_public_subnet" {
  type    = bool
  default = false
}

resource "terraform_data" "network_guard" {
  input = var.allow_public_subnet

  lifecycle {
    precondition {
      condition     = var.allow_public_subnet == false
      error_message = "This workload must not be deployed into a public subnet."
    }
  }
}
```

Test file:

```hcl
run "reject_public_subnet" {
  command = plan

  variables {
    allow_public_subnet = true
  }

  expect_failures = [
    terraform_data.network_guard
  ]
}

run "accept_private_subnet" {
  command = plan

  variables {
    allow_public_subnet = false
  }
}
```

The negative test confirms the precondition on `terraform_data.network_guard` fails when input enables a public subnet. The positive test confirms permitted input is not blocked.

In real systems, conditions might check CIDRs, regions, accounts, encryption requirements, or dependency assumptions. Select the resource address matching where the precondition is declared.

## 8. Testing Postconditions with a Mock Provider

Postconditions verify results after the provider reads or creates an object. To test non-compliant outcomes without creating real cloud resources, use the Terraform test framework's mock provider (Terraform 1.7+).

Example root configuration `main.tf`:

```hcl
terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "ami_id" {
  type = string
}

variable "private_subnet_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.private_subnet_id

  lifecycle {
    postcondition {
      condition     = self.private_ip != ""
      error_message = "Instance must have a private IP after creation."
    }
  }
}
```

Test file:

```hcl
mock_provider "aws" {
  # Computed values are supplied during apply so the postcondition
  # is evaluated only after the mock resource returns a result.
  override_during = apply

  mock_resource "aws_instance" {
    defaults = {
      private_ip = ""
    }
  }
}

run "reject_instance_without_private_ip" {
  command = apply

  variables {
    ami_id           = "ami-test"
    private_subnet_id = "subnet-test"
  }

  expect_failures = [
    aws_instance.application
  ]
}
```

The mock provider returns an empty `private_ip`. The resource postcondition fails, and the test expects the resource address `aws_instance.application` to emit a failure.

Mock providers let you test configuration logic without calling APIs to launch real EC2 instances. They do not prove the real provider will return valid data, that IAM permissions are right, or that cloud services behave as expected. Those require separate integration tests in a controlled environment.

## 9. Testing Multiple Failure Conditions

Do not list multiple variables/resources/data sources in `expect_failures` within a single run when testing validations, preconditions, or postconditions. These blocking checks typically halt execution as soon as one condition fails, so Terraform may not evaluate the remaining objects. For blocking checks, test one checkable object per run.

`check` blocks are an exception: their assertions emit warnings without halting the entire workflow, so a single run can expect multiple check blocks to fail together.

```hcl
run "reject_unknown_environment" {
  command = plan

  variables {
    environment = "unknown"
    region      = "ap-southeast-1"
    instance_type = "t3.small"
  }

  expect_failures = [var.environment]
}
```

To test region, create a separate run:

Suppose the root configuration has a `region` variable with custom validation for an allowed region list and other required variables have valid values.

```hcl
run "reject_unsupported_region" {
  command = plan

  variables {
    environment = "development"
    region      = "moon-1"
    instance_type = "t3.small"
  }

  expect_failures = [var.region]
}
```

This practice gives each negative test a single root cause and a clear failure address:

- `reject_unknown_environment`.
- `reject_unsupported_region`.
- `reject_public_subnet`.
- `reject_unencrypted_database`.

Suppose the configuration declares two check blocks named `deployment_region` and `ami_policy`. With `check` blocks, multiple check addresses can be listed:

```hcl
run "report_multiple_advisory_checks" {
  command = plan

  variables {
    region = "moon-1"
  }

  expect_failures = [
    check.deployment_region,
    check.ami_policy
  ]
}
```

Only use multiple addresses when they are genuinely `check` blocks evaluable within the same run. For variable validations, preconditions, and postconditions, split runs by checkable object.

## 10. Testing `check` Blocks and Distinguishing Warnings from Errors

`check` blocks generally emit warnings when assertions fail, whereas variable validations, preconditions, and postconditions can produce errors that block workflows. This is an important distinction when writing negative tests.

Example:

```hcl
check "deployment_region" {
  assert {
    condition     = var.region == "ap-southeast-1"
    error_message = "Region is outside the recommended deployment region."
  }
}
```

If the goal is to test a warning, the test must verify the exact `check` object expected to fail within the capabilities of the Terraform version in use. Do not treat a warning from a `check` block as equivalent to a validation or postcondition error. If deployment must be blocked, use an error-producing mechanism such as variable validation, a precondition, or a postcondition.

When writing tests, clearly note the required enforcement level:

- **Advisory:** warns operators for review.
- **Blocking:** prevents the run from continuing when an invariant fails.

Do not turn a mandatory policy into a check warning and consider a passing warning test sufficient.

## 11. `expect_failures` Does Not Replace `assert`

`expect_failures` verifies an object must raise a failure. `assert` verifies an expression must be true in a non-failing run.

Example positive assertion:

```hcl
run "accept_private_network" {
  command = plan

  variables {
    environment = "development"
  }

  assert {
    condition     = var.environment == "development"
    error_message = "Test environment must be development."
  }
}
```

Example negative expectation:

```hcl
run "reject_invalid_network" {
  command = plan

  variables {
    cidr_block = "not-a-cidr"
  }

  expect_failures = [var.cidr_block]
}
```

Do not use `assert` expecting Terraform to fail on a validation that already blocks the plan: when the run stops before reaching assertions, the test fails its verification goal. Conversely, do not use `expect_failures` for a passing case that simply needs output comparison.

## 12. Distinguishing Expected Failures from Unexpected Errors

A negative test is only valuable if the failure originates from the exact condition under test. The following errors must never be confused with expected failures:

- Syntax errors in HCL or test files.
- Provider plugin installation failures or invalid version constraints.
- Missing or expired credentials.
- Unreachable backend or held state lock.
- Data source read failure due to network/API/permissions.
- Wrong resource address in `expect_failures`.
- Another required variable missing and halting the run before the target condition.

If a test expects `var.environment` to fail, yet the run halts because the provider could not initialize, the test must be treated as failed. Do not broaden `expect_failures` into a catch-all list to mask environment errors.

`expect_failures` applies only to custom conditions on the specified objects. It does not turn syntax errors, provider install errors, backend errors, or type conversion errors into acceptable outcomes. For instance, if a variable requires `bool` and the test passes a string, Terraform reports a type constraint error; that is not a custom validation failure `expect_failures` can verify.

Expected failures also apply only to the operation selected in `command`:

- If `command = plan`, Terraform expects the custom condition to fail during plan.
- If `command = apply` yet the condition already fails during plan, the run cannot proceed to apply and the test fails overall even if the address is in `expect_failures`.
- Only use `command = apply` when the condition under test depends on a computed attribute Terraform learns only after the provider creates the resource.

Therefore, prefer `command = plan` for most negative tests. For postconditions evaluated only after creation, use a mock provider and `command = apply`, ensuring the mock returns the computed value during apply.

## 13. Using Mock Providers for the Right Purpose

Mock providers are useful when controlling values returned by the provider, especially computed attributes that appear only after apply.

Mocks can be used to:

- Simulate resource attributes that pass or fail postconditions.
- Return intentional data source values to test conditional branches.
- Test configurations without creating cloud resources.
- Make tests repeatable without relying on live APIs or accounts.

Limitations:

- Mocks do not verify IAM, quotas, networking, or real APIs.
- Mocks may not fully reflect real provider behavior.
- Simulated default values must match provider schemas and attribute types.
- Mocked tests do not replace integration tests with real providers.

Mock providers and `mock_resource`/`mock_data` are supported in Terraform 1.7 and later. If a project uses an older version, choose an appropriate testing approach or upgrade according to runtime management procedures.

## 14. Testing Boundary Values

Do not test only arbitrary wrong values. Choose boundary values adjacent to the valid domain because they readily expose logic bugs.

Example with an instance count variable:

| Case | Value | Expected result |
| --- | --- | --- |
| Minimum valid value | `1` | Accepted |
| Maximum valid value | `10` | Accepted |
| Below range | `0` | Rejected |
| Above range | `11` | Rejected |
| Negative value | `-1` | Rejected |

Example variable validation:

```hcl
variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}
```

Tests should have separate runs for `0`, `11`, and `-1`, along with positive runs for `1` and `10`. This verifies both boundaries and values immediately outside the allowed range.

## 15. Testing Typed Inputs and Nullability

Terraform checks type constraints before many validation rules can execute. Therefore, distinguish between:

- Values of the right type that violate validation.
- Values of the wrong type or unconvertible values.
- `null` values when a variable allows or disallows null.
- Empty collections or objects missing required attributes.

Example:

```hcl
variable "subnets" {
  type = list(string)

  validation {
    condition     = length(var.subnets) > 0
    error_message = "At least one subnet ID must be provided."
  }
}
```

A negative test can use an empty list to verify validation:

```hcl
run "reject_empty_subnet_list" {
  command = plan

  variables {
    subnets = []
  }

  expect_failures = [var.subnets]
}
```

If an incompatible type is provided, Terraform may raise a type conversion error before validation is evaluated. Tests for such cases must clarify whether they are testing type constraints or custom validation; do not expect `var.subnets` custom validation to fail if Terraform never reaches that step.

## 16. Organizing Test Suites by Rule

For large modules, group tests by condition type and invariant:

```text
tests/
├── valid-inputs.tftest.hcl
├── invalid-inputs.tftest.hcl
├── preconditions.tftest.hcl
├── postconditions.tftest.hcl
└── module-contracts.tftest.hcl
```

Good conventions:

- Test names clearly express expected behavior, e.g., `reject_unknown_environment`.
- Each run tests one primary objective.
- Supply valid values for all unrelated inputs.
- Use `command = plan` when apply operations are unnecessary.
- Use mocks for computed results and postconditions needing control.
- Include positive control tests for each major negative rule.
- Write clear `error_message` values so readers understand the policy.
- Avoid depending on random ordering or shared cloud resources.

## 17. Running Terraform Tests in CI/CD

CI should run the test suite before generating a deployment plan for real environments.

A simple pipeline:

```mermaid
flowchart TD
    A[Pull request] --> B[terraform fmt -check]
    B --> C[terraform init]
    C --> D[terraform validate]
    D --> E[terraform test]
    E --> F{Tests pass?}
    F -->|No| G[Fail CI and report test]
    F -->|Yes| H[Create deployment plan]
    H --> I[Review and approval]
    I --> J[Apply approved plan]
```

Notes:

- Run tests with the exact Terraform version supported by the project.
- Use provider mocks for logic testable without cloud credentials.
- If tests need a real provider, use a dedicated lab account with least-privilege permissions.
- Prevent negative tests from modifying or deleting shared resources.
- Save test output and failed run names as pull request artifacts.
- Distinguish test assertion failures from provider, backend, or runner errors.
- Never apply to production solely because `terraform test` passes; plan review and approval are still required.

## 18. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test fails even though validation is correct | `expect_failures` points to wrong address | Use exact variable/resource address emitting the failure. |
| Test passes with bad input for the wrong reason | `expect_failures` list too broad or checking wrong object | Target the specific object and split runs by goal. |
| Run halts before validation | Provider init, data source, or another input fails first | Provide valid inputs for unrelated parts and fix setup errors. |
| Postcondition test does not fail | Mock does not return expected value or `command = plan` used for post-apply attribute | Configure mock defaults and use apply test as appropriate. |
| Test creates real infrastructure unexpectedly | `command = apply` used with real provider | Use mock or isolated lab account; review cleanup and costs. |
| Assertions are not evaluated | Run halted due to expected error or missing dependency value | Separate negative tests from positive assertions. |
| Tests only check values far outside valid range | Missing boundary tests | Add values immediately below and above valid boundaries. |
| Check warning mistaken for error | Misunderstood `check` block semantics | Clarify advisory vs. blocking and use the appropriate condition. |
| Behavior differs between local and CI | Different Terraform/provider versions or environment inputs | Pin versions, declare test inputs explicitly, and control runtime environment. |

## 19. Process for Designing Negative Tests

When adding a new rule, follow these steps:

1. Identify the invariant to protect and where to declare it: variable validation, precondition, postcondition, or check.
2. Choose a specific input or outcome that violates the invariant.
3. Identify the exact object address where Terraform will report failure.
4. Write a negative run with `expect_failures` pointing to the exact object.
5. Write a positive control run with valid inputs/outcomes.
6. Add boundary values and null/empty cases where relevant.
7. Use a mock provider if computed results must be controlled or cloud APIs avoided.
8. Run `terraform test` and confirm the test passes due to the exact expected failure.
9. Verify the test does not rely on setup errors or unrelated credentials.
10. Add tests to CI and store results for reviewer inspection.

## 20. Hands-On Lab

Create a small root module with environment, instance count, and a rule forbidding deployment into public subnets.

In `variables.tf`:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 5
    error_message = "instance_count must be between 1 and 5."
  }
}

variable "allow_public_subnet" {
  type    = bool
  default = false
}
```

In `main.tf`:

```hcl
resource "terraform_data" "deployment_guard" {
  input = {
    environment  = var.environment
    instance_count = var.instance_count
  }

  lifecycle {
    precondition {
      condition     = var.allow_public_subnet == false
      error_message = "This workload must not be deployed into a public subnet."
    }
  }
}
```

In `tests/negative-inputs.tftest.hcl`:

```hcl
run "accept_development" {
  command = plan

  variables {
    environment         = "development"
    instance_count      = 1
    allow_public_subnet = false
  }
}

run "reject_unknown_environment" {
  command = plan

  variables {
    environment         = "prodution"
    instance_count      = 1
    allow_public_subnet = false
  }

  expect_failures = [var.environment]
}

run "reject_instance_count_above_limit" {
  command = plan

  variables {
    environment         = "development"
    instance_count      = 6
    allow_public_subnet = false
  }

  expect_failures = [var.instance_count]
}

run "reject_public_subnet" {
  command = plan

  variables {
    environment         = "development"
    instance_count      = 1
    allow_public_subnet = true
  }

  expect_failures = [terraform_data.deployment_guard]
}
```

Steps:

1. Run `terraform init` in the lab directory.
2. Run `terraform validate` to check configuration structure.
3. Run `terraform test` to execute positive and negative runs.
4. Read the output to confirm each run passes due to the expected validation/precondition.
5. Add tests for `instance_count = 0` and `instance_count = 5` to verify both boundaries.
6. Try changing `expect_failures` to an incorrect address and observe the test failure.
7. Add a postcondition and mock provider to simulate a non-compliant result.
8. Document which runs use plan, which require apply, and why.

The lab uses only `terraform_data` and creates no cloud resources. When moving to a real provider, isolate the lab account and deployment permissions from production.

## Self-Check

- Why are both positive tests and negative tests necessary?
- What roles do `run` blocks and `expect_failures` play?
- How do you confirm variable validation failed for the exact variable under test?
- When should you use `command = plan` vs. `command = apply`?
- Which addresses are used to test preconditions and postconditions?
- What do mock providers help with, and what can they not prove?
- Why is a provider or backend error not an expected validation failure?
- Why test values immediately below and above valid boundaries?
- How does a check block warning differ from a blocking error?
- Which steps should CI run before generating a real deployment plan?

## References

- Terraform Tests: https://developer.hashicorp.com/terraform/language/tests
- Terraform Provider Mocking: https://developer.hashicorp.com/terraform/language/tests/mocking
- Terraform `check` block: https://developer.hashicorp.com/terraform/language/block/check
