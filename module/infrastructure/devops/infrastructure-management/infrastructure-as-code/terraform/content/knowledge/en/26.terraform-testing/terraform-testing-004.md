# Passing Variables and Writing Assertions for Critical Module Behaviors

A Terraform module can be called with many sets of variables and used across multiple environments. The same module must handle valid configurations correctly, reject bad inputs, keep outputs stable, and create resources according to its published assumptions. Running `terraform validate` alone does not prove those behaviors: validate checks configuration structure and types, whereas behavior must be tested through scenarios with inputs and expected results.

Terraform Test lets you write tests in `.tftest.hcl` files. In a test file, `variables` passes data into the module, `run` describes an execution with `plan` or `apply`, and `assert` verifies critical results. You can inspect outputs, resource attributes, data sources, or expect specific failure conditions. With mock providers and overrides, teams can test module logic without creating real infrastructure for every test.

After this lesson, learners can:

- Organize `.tftest.hcl` files and understand the scope of each test run.
- Pass default variables at the file level and override variables per run.
- Write assertions for outputs, resources, and critical module data.
- Test both valid cases and cases expected to fail using `expect_failures`.
- Use mock providers, mock data, and overrides to produce deterministic test data.
- Distinguish logic testing with `plan` from apply/integration testing.
- Test input contracts, output contracts, and key module assumptions.
- Integrate Terraform Test into CI without accidentally deploying to real environments.

## 1. Why Pass Variables and Write Assertions?

Terraform modules typically accept inputs such as environment, region, CIDR, instance type, subnet maps, or feature flags. These inputs determine which resources are created, what values are passed to providers, and which outputs are published.

A module can pass `terraform validate` yet still have behavioral bugs:

- `environment = "prod"` creates resource names using the `dev` convention.
- Production does not enable encryption even though the module requires it.
- An empty subnet list causes the module to build a configuration that violates requirements.
- Outputs return the wrong endpoint or omit a required key.
- An optional variable alters resource counts unexpectedly.
- Invalid inputs are not rejected at the module boundary.

Tests must specify inputs and expected outcomes so these bugs are caught before the module is released or applied to real environments.

## 2. Terraform Test and `.tftest.hcl` Files

Terraform Test has been built into the Terraform CLI since version 1.6. Tests are defined in `.tftest.hcl` or `.tftest.json` files. This lesson focuses on HCL.

Terraform looks for test files in the root module directory and the `tests/` directory if present. A common structure:

```text
modules/application/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    ├── valid-inputs.tftest.hcl
    ├── invalid-inputs.tftest.hcl
    └── outputs.tftest.hcl
```

The root module under test is the module in the working directory where `terraform test` runs. Each test file contains one or more `run` blocks. Runs execute in the order declared in the file; each run is named so results and errors can be traced clearly.

Commands to run tests:

```bash
terraform init -backend=false
terraform validate
terraform test
```

`-backend=false` is usually appropriate for standalone module tests that do not need to connect to a production state backend. Initialization still downloads providers and modules per the configuration. If tests require a specific backend or integration environment, design a dedicated test profile and control access permissions.

## 3. Core Components of a Test File

A test file typically contains these components:

| Component | Role |
| --- | --- |
| File-level `variables` | Supplies default inputs shared across runs in the file. |
| `run` | Declares a test scenario and the Terraform command to execute. |
| `variables` inside `run` | Overrides or adds inputs specific to that scenario. |
| `assert` | Verifies a condition holds and provides a message on failure. |
| `expect_failures` | Declares objects expected to emit diagnostics/failures. |
| `mock_provider` | Supplies a simulated provider for testing. |
| `mock_resource` / `mock_data` | Customizes simulated values for resources or data sources. |
| `override_resource` / `override_data` | Overrides a specific target object in testing. |

Simple example:

```hcl
variables {
  environment   = "dev"
  instance_type = "t3.small"
}

run "valid_configuration" {
  command = plan

  assert {
    condition     = output.environment == "dev"
    error_message = "Module must publish the exact environment passed in."
  }
}
```

The test file passes `environment` and `instance_type` into the module under test. `run` instructs Terraform to generate a plan, and the assertion checks the `environment` output.

Outputs in tests are referenced via `output.<output_name>`. Resources and data sources can be referenced by their corresponding addresses in the module configuration.

## 4. Passing Variables at the File Level and Run Level

File-level `variables` declares a shared set of inputs. This is useful when multiple test runs share the same baseline environment.

```hcl
variables {
  environment = "staging"
  aws_region  = "ap-southeast-1"
  vpc_cidr    = "10.20.0.0/16"
}

run "network_plan" {
  command = plan
}

run "application_plan" {
  command = plan
}
```

Both runs use the same file-level variables. If one run needs different inputs, declare `variables` inside the run:

```hcl
variables {
  environment = "staging"
  aws_region  = "ap-southeast-1"
  instance_type = "t3.small"
}

run "small_application" {
  command = plan
}

run "larger_application" {
  command = plan

  variables {
    instance_type = "t3.medium"
  }

  assert {
    condition     = output.instance_type == "t3.medium"
    error_message = "This run must use the overridden instance type."
  }
}
```

In this example, `larger_application` overrides the file-level `instance_type`. Variables not overridden continue using the shared values.

### Test Variables Are Not Variable Declarations

`.tftest.hcl` files only pass values to input variables already declared by the module in `variables.tf`. They do not replace defining `type`, `description`, `default`, `validation`, or the module's input contract.

For example, the module has:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}
```

The test file passes values:

```hcl
variables {
  environment   = "dev"
  instance_type = "t3.small"
}
```

If a variable name is wrong or the data type is incompatible, Terraform reports an error while evaluating the test. Tests should explicitly pass critical variables rather than accidentally relying on defaults that production consumers do not use.

## 5. Writing Assertions for Module Outputs

Assertions should verify behavior meaningful to consumers, not merely confirm an output exists. For example, an application module publishes service name, environment, and a subnet list:

```hcl
run "outputs_match_inputs" {
  command = plan

  variables {
    environment = "dev"
    project     = "orders"
    subnet_ids  = ["subnet-a", "subnet-b"]
  }

  assert {
    condition     = output.service_name == "orders-dev"
    error_message = "service_name must combine project and environment per convention."
  }

  assert {
    condition     = output.environment == "dev"
    error_message = "Output environment must preserve the input value."
  }

  assert {
    condition     = length(output.subnet_ids) == 2
    error_message = "Module must publish both subnets passed in."
  }
}
```

These assertions protect the public output contract. If the module changes how it creates resources internally while its outputs still satisfy these conditions, consumers can continue using it without knowing the implementation changed.

### Checking Map Outputs by Key

If an output is a map, check meaningful keys and values:

```hcl
run "subnet_map_has_required_keys" {
  command = plan

  variables {
    subnet_ids = {
      app_a = "subnet-aaa"
      app_b = "subnet-bbb"
    }
  }

  assert {
    condition     = contains(keys(output.private_subnet_ids), "app_a")
    error_message = "Output must include key app_a."
  }

  assert {
    condition     = output.private_subnet_ids["app_b"] == "subnet-bbb"
    error_message = "Key app_b must retain the provided subnet ID."
  }
}
```

For collection outputs, check counts, key sets, and critical values. Avoid asserting list ordering if order is not part of the contract.

## 6. Assertions for Resource Attributes

Tests can verify resource attributes during plan. This confirms inputs are passed accurately into resource blocks.

Suppose a module declares:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Environment = var.environment
    Project     = var.project
  }
}
```

Test:

```hcl
run "instance_configuration_is_correct" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
    environment   = "dev"
    project       = "orders"
  }

  assert {
    condition     = aws_instance.application.instance_type == "t3.small"
    error_message = "Instance must use the instance_type passed by the test."
  }

  assert {
    condition     = aws_instance.application.tags["Environment"] == "dev"
    error_message = "Resource must be tagged with the right environment."
  }
}
```

`command = plan` allows checking expected values without creating a real instance. If an attribute is only available after apply or computed by the provider, the value may be unknown; in that case, use mocks or an appropriate integration test.

### Checking Resource Counts

For resources using `for_each`, you can inspect individual instances or aggregated outputs. If you need to verify counts, the module should publish a meaningful output or inspect collections via appropriate addresses. Avoid coupling to internal details when the goal is protecting the public contract.

## 7. Testing Valid Inputs

Modules should define clear input contracts using type constraints and validation rules. Tests must demonstrate that valid inputs are accepted.

Example module:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "replicas" {
  description = "Number of application instances"
  type        = number

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 10
    error_message = "replicas must be between 1 and 10."
  }
}
```

Test with valid inputs:

```hcl
run "accepts_valid_inputs" {
  command = plan

  variables {
    environment = "staging"
    replicas    = 3
  }

  assert {
    condition     = output.environment == "staging"
    error_message = "Module must preserve staging environment."
  }

  assert {
    condition     = output.replica_count == 3
    error_message = "Module must publish the correct replica count."
  }
}
```

This test confirms valid inputs flow through the module and produce expected outputs. To verify the module rejects bad inputs, use `expect_failures`.

## 8. Testing Invalid Inputs with `expect_failures`

A negative test must prove that the exact expected validation or condition failed. If you merely supply invalid input without declaring `expect_failures`, Terraform Test treats the error as an unexpected test failure.

For example, `environment` is not allowed to be `qa`:

```hcl
run "rejects_unknown_environment" {
  command = plan

  variables {
    environment = "qa"
    replicas    = 2
  }

  expect_failures = [
    var.environment,
  ]
}
```

`expect_failures` names the object expected to produce a failure. For variable validation, reference the violated variable. If validation does not fail, or a different unexpected error occurs beforehand, the test fails.

### Testing Preconditions

Suppose a resource can only be created when encryption is enabled in production:

```hcl
resource "aws_db_instance" "application" {
  identifier        = var.identifier
  engine            = "postgres"
  instance_class    = var.instance_class
  allocated_storage = 20
  storage_encrypted = var.storage_encrypted

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.storage_encrypted
      error_message = "Production requires storage_encrypted to be enabled."
    }
  }
}
```

Test expecting the precondition to fail:

```hcl
run "rejects_unencrypted_production_database" {
  command = plan

  variables {
    environment      = "production"
    storage_encrypted = false
    identifier       = "orders-prod"
    instance_class   = "db.t3.small"
  }

  expect_failures = [
    aws_db_instance.application,
  ]
}
```

Listed objects must correspond to the condition expected to fail. When writing precondition tests, confirm the diagnostic is attached to the right resource/data source rather than merely expecting any error.

## 9. Splitting Test Cases by Behavior

Do not cram all assertions and variable sets into one oversized run. Each run should have a single, clear objective.

Example test file:

```hcl
run "development_defaults" {
  command = plan

  variables {
    environment = "dev"
    replicas    = 1
  }

  assert {
    condition     = output.replica_count == 1
    error_message = "Development defaults require one replica."
  }
}

run "production_requires_encryption" {
  command = plan

  variables {
    environment       = "production"
    replicas          = 3
    storage_encrypted = false
  }

  expect_failures = [
    aws_db_instance.application,
  ]
}

run "production_accepts_encryption" {
  command = plan

  variables {
    environment       = "production"
    replicas          = 3
    storage_encrypted = true
  }

  assert {
    condition     = output.storage_encrypted
    error_message = "Production must publish enabled encryption status."
  }
}
```

These runs describe three independent behaviors: dev defaults, rejecting unencrypted production, and accepting encrypted production. This structure ensures test reports pinpoint which scenario needs attention.

## 10. Testing with Mock Providers

Terraform 1.7 and later support mock providers in Terraform Test. Mock providers simulate provider responses so tests do not need to call cloud APIs or create real resources. Terraform automatically generates dummy values for many attributes; you can declare defaults so tests produce deterministic results.

Example:

```hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id = "vpc-test-123456"
    }
  }
}

run "creates_expected_network_configuration" {
  command = plan

  variables {
    vpc_cidr = "10.50.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.50.0.0/16"
    error_message = "VPC must use the provided CIDR."
  }

  assert {
    condition     = output.network_id == "vpc-test-123456"
    error_message = "Output network_id must reflect the ID from the mock provider."
  }
}
```

A mock provider replaces the real provider during testing. `mock_resource` sets default values for resource attributes so assertions do not depend on randomly generated values.

### Mocking Data Sources

Data sources can also be simulated:

```hcl
mock_provider "aws" {
  mock_data "aws_ami" {
    defaults = {
      id           = "ami-test-123456"
      architecture = "x86_64"
    }
  }
}

run "uses_approved_ami_lookup" {
  command = plan

  variables {
    ami_owner_id     = "111122223333"
    ami_name_pattern = "approved-app-*"
  }

  assert {
    condition     = data.aws_ami.application.id == "ami-test-123456"
    error_message = "Module must use the AMI returned by the data source."
  }
}
```

Mocking data sources lets you verify how a module consumes lookup data. It does not prove the real provider query returns the expected AMI or that the cloud account has permission to read the AMI.

### When Are Deterministic Mock Values Needed?

Define `defaults` when assertions depend on:

- Provider-generated IDs or ARNs.
- Endpoints or DNS names.
- Computed attributes used as inputs to other resources.
- Data source values needed to verify outputs.
- Attributes that could be randomly mocked and make tests flaky.

Only mock the attributes that are necessary. Mocking excessive data can cause tests to verify fixtures rather than module behavior.

## 11. Using `override_resource` and `override_data`

When you need to alter the response of a specific object in a test, use override blocks.

Example overriding a data source:

```hcl
override_data {
  target = data.aws_ami.application

  values = {
    id           = "ami-approved-123"
    architecture = "x86_64"
  }
}

run "uses_selected_ami" {
  command = plan

  assert {
    condition     = aws_instance.application.ami == "ami-approved-123"
    error_message = "Instance must use the AMI overridden by the test."
  }
}
```

Overrides let you test a module with controlled responses. They do not change production configuration and apply only within the appropriate test scope.

### Overriding a Resource

```hcl
override_resource {
  target = aws_vpc.main

  values = {
    id = "vpc-override-123"
  }
}

run "consumer_receives_vpc_id" {
  command = plan

  assert {
    condition     = output.network_id == "vpc-override-123"
    error_message = "Consumer output must receive the overridden VPC ID."
  }
}
```

Overriding resources is useful when verifying how a module passes existing attributes or dependency results. Remember that this test does not verify a real resource can be created with that ID.

## 12. Mock Providers Do Not Replace Integration Tests

Mock tests focus on module logic: variables are passed accurately, resource arguments are right, outputs are accurate, and conditions evaluate properly. They do not verify external provider behavior.

Mocks do not prove:

- The cloud API accepts the request.
- Credentials have real permissions.
- Quotas and service limits are sufficient.
- Resources can be created in the target region/account.
- Network connectivity or DNS works in reality.
- The provider reads remote objects properly and handles eventual consistency.

Therefore, critical modules usually have multiple test layers:

| Layer | Objective | Environment |
| --- | --- | --- |
| Static checks | Format, syntax, types, and valid configuration. | Local/CI, no cloud needed. |
| Mock-based Terraform Test | Input/output contracts and plan logic. | Mock provider, no cloud resources created. |
| Integration test | Verify provider/API and cross-resource interactions. | Isolated test account/project. |
| Acceptance/operational test | Verify service behavior after deployment. | Integration or staging environment. |

Do not use an apply test against production to replace cheaper and safer test layers.

## 13. Distinguishing `command = plan` and `command = apply`

Inside a run block, `command` determines whether Terraform runs plan or apply.

```hcl
run "plan_only" {
  command = plan
}
```

`plan` is usually suitable for unit/contract tests because it checks projected values without creating or updating real resources. However, plan can still invoke real data sources and providers if mocks are not used.

```hcl
run "apply_in_test_environment" {
  command = apply
}
```

`apply` executes provider operations. With a real provider, tests can create, update, or destroy infrastructure. Only use it in an isolated test account/project with clear quotas, permissions, and cleanup. Do not run apply tests with production credentials just to check simple outputs.

### Choosing the Command by Goal

- Checking inputs/outputs and resource arguments: prefer `plan` with a mock provider.
- Testing validation/precondition failures: typically use `plan` with `expect_failures`.
- Testing behavior requiring post-apply values: consider mocked apply or integration apply in an isolated environment.
- Testing real services: use integration/acceptance tests outside the scope of mocks.

## 14. Testing Multiple Scenarios with Run Blocks

A module should have test cases covering key input groups and behaviors. You do not need to enumerate every possible combination; choose boundaries and high-risk scenarios.

Example matrix:

| Scenario | Key inputs | Expected result |
| --- | --- | --- |
| Small dev | `environment=dev`, `replicas=1` | Plan valid, outputs match inputs. |
| Staging HA | `environment=staging`, `replicas=2` | Sufficient subnets and replicas. |
| Secure production | `environment=production`, `encryption=true` | Plan valid and encryption enabled. |
| Unencrypted production | `environment=production`, `encryption=false` | Precondition fails. |
| Invalid environment | `environment=qa` | Variable validation fails. |
| Replicas over limit | `replicas=20` | Variable validation fails. |
| Missing subnets | `subnet_ids=[]` | Input contract or precondition fails at the right layer. |

### Boundary Testing

For `replicas` from 1 to 10, test values 1, 10, and out-of-range values like 0 or 11. For a subnet list requiring at least two elements, test 1 element and 2 elements. Boundary tests frequently expose `>=`/`>` or `<=`/`<` logic errors.

## 15. Using Results from Previous Runs

Within a test file, run blocks execute in declaration order. A later run can reference an output from an earlier run using `run.<run_name>.<output_name>` when consuming results from a setup run.

Illustrative example:

```hcl
run "create_test_network" {
  command = apply

  variables {
    environment = "test"
    vpc_cidr    = "10.70.0.0/16"
  }
}

run "application_uses_test_network" {
  command = plan

  variables {
    network_id = run.create_test_network.network_id
  }

  assert {
    condition     = output.network_id == run.create_test_network.network_id
    error_message = "Application must use the network ID published by the setup run."
  }
}
```

This pattern handles tests with dependencies across runs. Setup runs using `apply` can create real resources unless a mock provider or simulated environment is used. Only use this pattern when test lifecycle, state, and cleanup are clearly designed. For simpler tests, passing fixed values or using mocks is usually clearer and less risky.

## 16. Assertions Should Test Behavior, Not Arbitrary Implementation Details

A good assertion ties directly to a promise the module makes to consumers. For example:

- Output `network_id` must be the network ID used.
- Production must enable encryption.
- Subnet map must include the published logical keys.
- Service name must follow the naming contract.
- Invalid inputs must be rejected by the corresponding validation or precondition.

Avoid assertions tightly coupled to easily changed details that are not part of the contract:

- Internal local variable names.
- Counts of auxiliary resources meaningless to consumers.
- Uncommitted collection ordering.
- Random computed values from a mock provider.
- Child module layout that is purely an implementation detail.

If a module guarantees certain resource attributes as critical operational behavior, test those attributes directly. For public modules, prioritize output and input contracts first.

## 17. Testing Sensitive Outputs and Secret Data

Terraform Test may display diagnostics and results in terminal/CI logs. Never pass production secrets into test files or embed secrets directly in assertion messages.

Example checking secret metadata:

```hcl
run "publishes_secret_reference" {
  command = plan

  assert {
    condition     = can(regex("^arn:aws:secretsmanager:", output.database_secret_arn))
    error_message = "Module must publish the secret ARN, not the secret value."
  }
}
```

This assertion verifies the module publishes a reference with the expected format. It does not read or verify the secret value. Favor mocks or dummy references for testing; if integration tests require credentials, provide them via a secret manager or workload identity and protect logs/artifacts.

`sensitive = true` masks values in some Terraform outputs, but it does not strip them from state or plans. Tests must never expose sensitive values merely to prove an output exists.

## 18. Integrating Terraform Test into CI

CI should run fast checks first, then run Terraform Test with mock providers where appropriate. A simple pipeline:

```yaml
name: Terraform module tests

on:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3

      - name: Terraform init
        run: terraform init -backend=false -lockfile=readonly

      - name: Format check
        run: terraform fmt -check -recursive

      - name: Validate
        run: terraform validate

      - name: Terraform tests
        run: terraform test
```

This is an illustrative template; actual workflows must pin action versions per repository policy, configure Terraform versions, and initialize providers/modules properly. Never grant production credentials to unit test jobs running with mock providers.

### Separating Unit Tests and Integration Tests

Unit tests can run on every pull request with mock providers and no cloud permissions. Integration tests should run in a dedicated account/project with appropriate approvals or triggers and cleanup. Do not run tests in parallel against the same state or resource names if they can collide.

### Interpreting Test Results

When an assertion fails, determine:

1. Which run failed?
2. Which inputs were passed to that run?
3. Which assertion failed?
4. How does the actual value differ from the expected value?
5. Is this a module bug, a fixture/mock error, or a provider/API error?
6. Do any other tests depend on the changed assumption?

Do not alter an assertion to make a test green if module behavior does not meet its contract. If the contract changes intentionally, update documentation and tests together.

## 19. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test reports missing input variable | Test omits a required variable and module has no default. | Add the variable at file level or in the corresponding run. |
| Run uses wrong value | Confusion between shared and overridden variables. | Check file-level and run-level `variables`; override only values that should differ. |
| Assertion cannot find output | Wrong output name or module does not expose output. | Check the module's output contract. |
| Assertion always sees unknown | Attribute only known after apply or mock lacks default. | Use mock defaults, adjust assertion, or use an appropriate integration test. |
| Negative test fails unexpectedly | `expect_failures` targets wrong object or error occurs elsewhere. | Inspect diagnostics and reference the exact variable/resource expected to fail. |
| Flaky mock test | Assertion depends on randomly mocked computed value. | Define `mock_resource`/`mock_data` defaults. |
| Test creates unexpected cloud resources | Run uses `command = apply` with real provider. | Switch to `plan`/mock or use an isolated test account. |
| Test accidentally uses production credentials | CI job inherits broad credentials from runner. | Separate mock jobs from integration jobs and omit production identities. |
| Test overly coupled to implementation | Assertions inspect local names or internal layout. | Test public outputs and behaviors consumers rely on. |
| Terraform Test does not find file | Wrong extension or not in root/tests. | Use `.tftest.hcl` and place in locations Terraform searches. |
| Plan test still calls APIs | Mock provider not used or real data source configured. | Use mocks/overrides or a test environment with restricted permissions. |

## 20. Process for Designing Tests for a Module

1. **Identify the contract:** which inputs are required, which outputs matter, and which conditions must hold?
2. **Select scenarios:** valid inputs, boundary inputs, invalid inputs, and special environments.
3. **Create test files:** place `.tftest.hcl` in root or `tests/`.
4. **Pass shared variables:** use file-level `variables` for baseline configuration.
5. **Override per run:** use `variables` inside runs for individual scenarios.
6. **Choose commands:** prefer `plan` for logic and contracts; use `apply` only when needed and in a safe environment.
7. **Write assertions:** verify outputs, resource arguments, and critical conditions.
8. **Write negative tests:** use `expect_failures` for validations/preconditions that must fail.
9. **Configure mocks:** set deterministic values for computed/data source attributes under test.
10. **Check boundaries:** test minimum, maximum, empty, and invalid values.
11. **Run static checks:** fmt, validate, and terraform test in CI.
12. **Add integration tests:** only for behaviors requiring real providers/APIs, using a dedicated test account.
13. **Review tests:** confirm assertions reflect contracts rather than brittle implementation details.

## 21. Assertion Review Checklist

**Inputs**

- Does the test pass all required variables?
- Are data types and boundary values tested?
- Are there separate runs for valid and invalid inputs?
- Are per-run overrides intentional and easy to follow?

**Assertions**

- Do assertions check critical module behaviors?
- Do they verify outputs that consumers actually use?
- Do they confirm key resource arguments are passed accurately?
- Do error messages clearly state the expected condition?
- Do they avoid depending on collection ordering or random mock values?

**Failure cases**

- Does `expect_failures` reference the exact object expected to fail?
- Would the test fail if a condition that should reject input actually accepted it?
- Are validation, precondition, and provider errors distinguished?

**Providers and environments**

- Do unit tests use mock providers where appropriate?
- Can apply tests create real resources?
- Do integration tests have dedicated accounts, restricted permissions, and cleanup?
- Do CI jobs avoid production credentials?

## Conclusion

Terraform Test turns module inputs and critical behaviors into repeatable scenarios. Use file-level `variables` for shared datasets, `variables` inside runs to override per scenario, `assert` to check outputs/resources, and `expect_failures` to confirm the module rejects invalid conditions. Mock providers and overrides produce deterministic responses to test logic without calling cloud APIs. Favor `plan` for contract checks, reserve `apply` for isolated environments, and add integration tests when real provider behavior must be verified. Assertions should protect what the module promises consumers, enabling safe refactoring and upgrades while keeping critical behavior stable.
