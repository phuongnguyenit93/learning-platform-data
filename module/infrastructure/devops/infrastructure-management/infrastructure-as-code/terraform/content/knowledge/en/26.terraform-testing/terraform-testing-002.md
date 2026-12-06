# Organizing .tftest.hcl Files and Running terraform test

Terraform includes a built-in testing framework to verify module configurations, output values, and resource behavior before broad deployment. Tests are written in HCL in `.tftest.hcl` files, organized into named runs with input variables and assertion conditions. When tests are organized well, teams can check configurations at plan time, run integration tests against real providers, or mock providers to test logic without provisioning cloud infrastructure.

The `terraform test` command can perform both plan and apply. Therefore, the test type, input data, provider, access permissions, and resource scope must be clearly designed. A test using `command = plan` is generally suitable for verifying configuration and known values; a test using `command = apply` can create real resources, incur costs, and require a cleanup process.

## 1. What Is terraform test Used to Verify?

Terraform testing helps verify that a configuration behaves as required. Tests can be used to:

- Verify input variables and validation conditions.
- Verify that resources are configured with the right CIDR, tags, encryption, or security attributes.
- Check module outputs.
- Detect unintended changes during refactoring.
- Verify preconditions, postconditions, and check blocks.
- Confirm that a module is compatible with the expected provider configuration.
- Run integration tests against cloud APIs in a test environment.
- Mock providers and data sources to test logic without calling real infrastructure.

Tests do not replace `terraform fmt`, `terraform validate`, or plan review. These steps serve different purposes:

| Tool | Primary goal |
|---|---|
| `terraform fmt` | Standardize HCL formatting |
| `terraform validate` | Check configuration structure and validity |
| `terraform plan` | Compute intended changes for a state/environment |
| `terraform test` | Run test cases, assertions, and run commands declared in test files |
| Integration test | Verify behavior when interacting with real providers/APIs or services |

## 2. Terraform Version and Test File Location

Terraform test was introduced in Terraform 1.6.0. The project must use a Terraform CLI that supports this framework and should declare the minimum version in the `terraform` block:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Example directory structure:

~~~text
network-module/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    ├── network.tftest.hcl
    ├── invalid-input.tftest.hcl
    └── security.tftest.hcl
~~~

By default, Terraform looks for test files in the `tests` directory of the current configuration. Another directory can be specified using the `-test-directory` option. Filenames must end with `.tftest.hcl` when writing tests in HCL.

Tests should be grouped by goal or behavior, such as `network.tftest.hcl` for network settings, `security.tftest.hcl` for security rules, and `invalid-input.tftest.hcl` for invalid input cases. Test filenames and run block names should clearly describe the scenario being tested.

## 3. Basic Structure of a Test File

A test file can contain `variables`, `provider`, `mock_provider`, `override_resource`, `override_data`, and one or more `run` blocks. Each `run` represents a named test execution.

Simple example:

~~~hcl
variables {
  environment = "test"
  vpc_cidr    = "10.20.0.0/16"
}

run "network_plan_has_expected_cidr" {
  command = plan

  assert {
    condition     = aws_vpc.main.cidr_block == "10.20.0.0/16"
    error_message = "VPC must use the provided CIDR."
  }
}
~~~

In this example:

- File-level `variables` provides default values for run blocks in the file.
- `run` names a test case.
- `command = plan` instructs Terraform to generate a plan to evaluate the configuration.
- `assert` holds a condition that must be true.
- `error_message` explains why the test failed.

Run block names must be unique within the same test file. Use names that express behavior, such as `creates_private_subnets`, `rejects_invalid_cidr`, or `keeps_encryption_enabled`.

## 4. Declaring Shared and Per-Run Variables

A file-level `variables` block avoids repeating values shared across multiple tests:

~~~hcl
variables {
  region      = "ap-southeast-1"
  environment = "staging"
  vpc_cidr    = "10.50.0.0/16"
}
~~~

A run block can override values to test a specific scenario:

~~~hcl
run "uses_production_cidr" {
  command = plan

  variables {
    environment = "production"
    vpc_cidr    = "10.60.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "Production must use the specified CIDR range."
  }
}
~~~

Values inside a run block's `variables` take precedence over file-level values with the same name. Variables must still be declared in the Terraform configuration and satisfy their type constraints and validation rules.

Do not place secret credentials directly in test files. Use environment variables, workload identity, or a secret manager according to organizational procedures. Test artifacts and logs may also contain sensitive values and must be protected.

## 5. Using a run Block with command = plan

Plan tests are appropriate when checking configurations and values Terraform can determine during the planning phase:

~~~hcl
run "private_network_plan" {
  command = plan

  variables {
    vpc_cidr = "10.70.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == var.vpc_cidr
    error_message = "VPC CIDR must match the input variable."
  }

  assert {
    condition     = aws_vpc.main.enable_dns_support
    error_message = "DNS support must be enabled for the VPC."
  }
}
~~~

Plan tests do not apply resources to the cloud. However, the provider may still need credentials to read data sources or query APIs. Therefore, `command = plan` does not mean the test requires zero cloud permissions.

Some values are only determined by the provider after apply. If an assertion depends on a value unknown during plan, move the test to apply in a test environment or use a mock provider to supply deterministic values.

## 6. Using a run Block with command = apply

Apply tests let you verify behavior when Terraform creates or updates resources:

~~~hcl
run "creates_network" {
  command = apply

  variables {
    vpc_cidr = "10.80.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.id != ""
    error_message = "VPC must be created and have an ID."
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.80.0.0/16"
    error_message = "VPC must be created with the expected CIDR."
  }
}
~~~

Apply tests can create real infrastructure using provider credentials. Use a dedicated test account/subscription/project, restrict permissions and resources, use clear test naming, check quotas, and budget for costs. Terraform test attempts to clean up resources created during testing after the run; if apply or cleanup fails, resources may be left behind and require manual inspection.

Explicitly specify `command = plan` or `command = apply` instead of relying on the run block default. This helps reviewers see whether a test can create real resources.

## 7. Writing Clear and Useful Assertions

Each assertion should verify a specific requirement. `condition` is an expression that must evaluate to true; `error_message` should indicate which value or rule failed.

Example:

~~~hcl
run "checks_network_outputs" {
  command = plan

  assert {
    condition     = length(output.private_subnet_ids) >= 2
    error_message = "Module must expose at least two private subnets."
  }

  assert {
    condition     = output.environment == "staging"
    error_message = "Output environment must reflect the staging environment."
  }
}
~~~

You can verify:

- Resource attribute values.
- Output values.
- Element counts in lists/maps.
- Security or network conditions.
- Relationships between inputs and outputs.
- Disallowed states such as public access or disabled encryption.

Avoid overly generic assertions such as merely checking that a resource exists. A valuable test checks key attributes per requirements and provides an actionable message on failure.

## 8. Organizing Multiple run Blocks in One File

A test file can contain multiple run blocks to cover different scenarios:

~~~hcl
variables {
  vpc_cidr = "10.90.0.0/16"
}

run "accepts_valid_network" {
  command = plan

  assert {
    condition     = aws_vpc.main.cidr_block == var.vpc_cidr
    error_message = "VPC must use a valid CIDR."
  }
}

run "keeps_dns_enabled" {
  command = plan

  assert {
    condition     = aws_vpc.main.enable_dns_support
    error_message = "DNS support must always be enabled."
  }
}
~~~

Terraform executes run blocks in the order they are declared in the test file. Design each run with clear inputs and goals. If a test needs to rely on resources created by another run, understand the state mechanics and test runner behavior of your Terraform version; do not rely on implicit shared state across test files.

When multiple runs are independent, they can be split into separate files for easier filtering, review, and parallel pipeline execution. Do not split files just to inflate test counts; keep tests grouped close to the module or behavior they verify.

## 9. Testing Input Variable Validation

Suppose a module has a CIDR variable:

~~~hcl
variable "vpc_cidr" {
  type        = string
  description = "VPC CIDR"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}
~~~

A test can verify valid input:

~~~hcl
run "accepts_valid_cidr" {
  command = plan

  variables {
    vpc_cidr = "10.100.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.100.0.0/16"
    error_message = "Module must use the valid CIDR passed in."
  }
}
~~~

For invalid cases, `expect_failures` can be used to declare the objects expected to fail. This feature is supported starting in Terraform 1.7.0:

~~~hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr = "not-a-cidr"
  }

  expect_failures = [
    var.vpc_cidr
  ]
}
~~~

`expect_failures` distinguishes intentional failure tests from unexpected test failures. Specify the exact object expected to fail and check the message when needed. Do not use it to mask unrelated provider, backend, or dependency errors.

## 10. Testing Preconditions, Postconditions, and Check Blocks

Tests can verify configuration guardrails. For example, a resource has a precondition requiring a minimum number of subnets:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = length(var.private_subnet_cidrs) >= 2
      error_message = "At least two private subnets must be declared."
    }
  }
}
~~~

A positive test can verify the configuration:

~~~hcl
run "requires_two_private_subnets" {
  command = plan

  variables {
    private_subnet_cidrs = [
      "10.110.1.0/24",
      "10.110.2.0/24"
    ]
  }

  assert {
    condition     = length(var.private_subnet_cidrs) >= 2
    error_message = "Test fixture must provide at least two subnets."
  }
}
~~~

To test a failing precondition, use `expect_failures` and specify the corresponding resource or object as supported by Terraform. For check blocks, remember that checks typically emit warnings rather than blocking plan/apply; do not expect a check failure to always halt the test like variable validation or preconditions do.

## 11. Configuring Providers in Test Files

Test files can declare provider configurations for testing:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

variables {
  vpc_cidr = "10.120.0.0/16"
}

run "network_uses_expected_region" {
  command = plan

  assert {
    condition     = aws_vpc.main.cidr_block == var.vpc_cidr
    error_message = "VPC must use the CIDR from test input."
  }
}
~~~

Provider configurations must match the provider source and aliases required by the module. If the root module uses provider aliases, ensure mappings in module calls and test setup are accurate. Never place access keys or secret keys directly in `.tftest.hcl` files.

For integration tests, the provider identity needs least-privilege permissions for the tested operations. For read-only plan tests, API permissions must still suffice for data sources and resource refreshes Terraform needs to read.

## 12. Using mock_provider to Test Without Creating Real Infrastructure

Terraform 1.7.0 introduced mock providers to simulate provider responses. This is suitable when testing HCL logic without calling real cloud APIs:

~~~hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id         = "vpc-mock-123"
      arn        = "arn:aws:ec2:ap-southeast-1:111122223333:vpc/vpc-mock-123"
      cidr_block = "10.130.0.0/16"
    }
  }
}

run "uses_mock_provider" {
  command = plan

  variables {
    vpc_cidr = "10.130.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.130.0.0/16"
    error_message = "VPC must receive the correct CIDR."
  }
}
~~~

`mock_provider` supplies simulated responses; `mock_resource` can set default values for the corresponding resource. `mock_data` can be used to provide simulated values for data sources. Check the syntax and overridable attributes for your Terraform version.

Mock tests are fast and have fewer environment dependencies, but they do not prove the real cloud API accepts the configuration or that the provider works properly with real credentials. Combine mock tests with scoped integration tests.

## 13. Using override_resource and override_data

In Terraform 1.7.0 and later, test files can use override blocks to replace the response of a specific resource or data source during testing:

~~~hcl
override_data {
  target = data.aws_availability_zones.available

  values = {
    names = [
      "ap-southeast-1a",
      "ap-southeast-1b"
    ]
  }
}

run "selects_two_zones" {
  command = plan

  assert {
    condition     = length(data.aws_availability_zones.available.names) == 2
    error_message = "Test must use two mocked availability zones."
  }
}
~~~

Overrides are useful for pinning data source inputs or simulating a resource dependency. Keep overrides scoped to test files and state clearly what data is mocked. Do not let a test rely on a mock value while assuming it came from real cloud infrastructure.

## 14. Separating Unit-Style Tests, Plan Tests, and Integration Tests

A sound test suite has multiple layers:

| Test layer | How it runs | Cost/impact | Objective |
|---|---|---|---|
| Static validation | fmt, validate | Low | Check structure and syntax |
| Mock test | mock_provider, override | Low | Check module logic and inputs/outputs |
| Plan test | run with `command = plan` | Usually lower than apply; may make read API calls | Check planned actions and assertions |
| Integration test | run with `command = apply` | Can create real resources and incur costs | Verify provider/API and actual behavior |
| Post-deploy verification | Service checks after deployment pipeline | Environment-dependent | Verify system functions after changes |

Not every test needs to use apply. Use mock or plan tests for conditions verifiable without creating infrastructure; use apply only when real behavior must be verified that lower layers cannot prove.

## 15. Organizing Tests by Module and Behavior

For large modules, split test files by responsibility:

~~~text
terraform/
├── main.tf
├── variables.tf
├── outputs.tf
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   └── tests/
│   │       ├── cidr.tftest.hcl
│   │       └── subnet-layout.tftest.hcl
│   └── storage/
│       ├── main.tf
│       └── tests/
│           ├── encryption.tftest.hcl
│           └── lifecycle.tftest.hcl
└── tests/
    ├── root-composition.tftest.hcl
    └── integration.tftest.hcl
~~~

This is an illustrative layout; each `terraform test` run must point to the corresponding configuration directory and test directory. Child module tests should verify that module's contract; root module tests should verify how modules are composed and how data flows between them.

Do not duplicate every child module test at the root module. The root module only needs to test integration behaviors and key cross-module assumptions.

## 16. Running terraform test

Once configurations and test files are ready, initialize provider dependencies and run:

~~~bash
terraform init
terraform test
~~~

If tests are in a custom directory:

~~~bash
terraform test -test-directory=tests
~~~

Run a specific test file only:

~~~bash
terraform test -filter=tests/network.tftest.hcl
~~~

Show more execution details:

~~~bash
terraform test -verbose
~~~

The output shows test files, run blocks, passing/failing assertions, and Terraform/provider errors. When a test fails, read both the assertion error message and provider messages; do not simply change the expected value to turn the test green without understanding the cause.

## 17. Useful Options for terraform test

| Option | Purpose |
|---|---|
| `-test-directory=PATH` | Choose directory containing test files |
| `-filter=PATH` | Run only the selected test file |
| `-verbose` | Display more detail about test execution |
| `-json` | Output events in JSON format for tool integration |
| `-no-color` | Disable color in output, suitable for CI logs |
| `-parallelism=n` | Limit concurrent operations when Terraform performs required steps |

Check `terraform test -help` for your specific CLI version to confirm supported options. JSON output may contain sensitive resource, variable, or error information; protect logs and artifacts just like plans/state.

## 18. Designing Tests for Real Cloud Environments

When integration tests with a real provider are required, prepare a dedicated environment:

- Use a test account/subscription/project.
- Scope IAM roles to the required resources and actions.
- Name resources with a test-identifying prefix that avoids global collisions.
- Choose appropriate regions and quotas.
- Use non-sensitive data and avoid connecting to production.
- Define resource lifetimes and cleanup procedures.
- Check state after testing to catch leftover resources.

Apply tests can create real resources and incur costs. Terraform test cleans up resources created by the test, but apply, provider, or destroy errors can prevent cleanup from completing. Maintain an inventory/tagging mechanism to identify and handle leftover test resources.

Never use production state or a production backend as a test bed. Tests should run in state and permissions designed specifically for testing.

## 19. Integrating terraform test into CI/CD

A pipeline can separate fast checks from integration tests:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test -test-directory=tests
~~~

This is an example for a job checking configuration and tests that do not need a production backend. If tests require a backend, provider credentials, or real apply, use a separate job with controlled backend config, identity, and permissions.

Recommended CI/CD flow:

1. Check out the exact commit and select the pinned Terraform CLI version.
2. Run fmt and validate.
3. Run mock/plan tests that do not require real infrastructure.
4. Run integration tests in a test environment if the change needs API verification.
5. Store test results and logs by commit.
6. Block merge or deployment when required tests fail.
7. Run the production plan and review via a separate deployment workflow.

Do not automatically grant production permissions to test runners. Test jobs need only least-privilege permissions for their test layer; integration tests should use a dedicated role and resource limits. If an apply test fails, the pipeline should record cleanup errors so operators can address them.

## 20. Inspecting Test Results and Handling Failures

When a run block fails, classify the cause:

| Symptom | Possible cause | Resolution |
|---|---|---|
| Assertion condition false | Configuration does not meet requirement or expected value is wrong | Compare requirement against actual value |
| Variable validation failed | Invalid test input | Check variables and validation rules |
| Provider authentication error | Runner missing credentials or role | Check identity and least-privilege permissions |
| Data source lookup failed | API unreachable or data does not exist | Verify endpoint, region, and fixture/mock |
| Plan has unknown value | Value only known after apply or unknown dependency | Switch to apply test or use mock |
| Apply failed | Provider/API/quota or resource configuration error | Read root error and inspect partially created resources |
| Destroy/cleanup failed | Missing delete permission or lingering dependency | Check leftover test resources and handle per procedure |
| Tests not found | Wrong directory or filename missing suffix | Check `-test-directory` and `.tftest.hcl` |

Do not adjust assertions to ignore environment errors. If an error stems from credentials, quotas, or APIs, fix the fixture/runner and re-run. If the error reflects a configuration bug, fix the HCL and keep the test to prevent regressions.

## 21. Best Practices for Organizing Tests

Keep tests close to the module they verify, use meaningful file and run block names, and favor small tests with focused assertions. Use shared variables for repeated data and per-run variables for special cases. Separate mock/plan tests from integration tests so pipelines can run the fast suite frequently and cost-bearing tests on schedule or as needed.

For apply tests, clearly define accounts, permissions, quotas, naming, and cleanup. Do not assume tests always clean up everything if a provider or API fails. Protect JSON output, plans, and logs; keep credentials and sensitive state out of test fixtures.

Keep `.terraform.lock.hcl` in version control so runners use identical provider versions. Synchronize Terraform CLI versions between local and CI, and check version-gated test features: basic framework from 1.6.0, mock providers and `expect_failures` from 1.7.0.

## 22. Process for Implementing a Test Suite from Scratch

A practical workflow:

1. Identify the module contract: inputs, outputs, resources, and invariants to protect.
2. Select a Terraform version supporting `terraform test`.
3. Create a `tests` directory and organize `.tftest.hcl` files by behavior group.
4. Write plan tests for determinable input values, resource attributes, and outputs.
5. Write tests for invalid inputs using validation and `expect_failures` if supported by the version.
6. Use mock providers/overrides for dependencies that need simulation.
7. Add apply/integration tests only when real provider/API verification is required.
8. Run `terraform test` and review each run block's results.
9. Verify cleanup, credentials, backend, and logs.
10. Add tests to CI/CD, record results by commit, and define merge/deploy blocking rules.
11. When a module changes its interface or provider version, update corresponding tests and re-review critical behaviors.

## 23. Test File Review Checklist

Before merging tests:

- [ ] File uses the `.tftest.hcl` suffix and sits in the configured test directory.
- [ ] Run block names clearly describe the scenario.
- [ ] `command = plan` or `command = apply` is explicitly declared.
- [ ] Input variables align with validation rules and the test environment.
- [ ] Each assertion checks a meaningful requirement.
- [ ] `error_message` helps pinpoint the failing condition.
- [ ] Mock tests are clearly identified and not mistaken for integration tests.
- [ ] Apply tests use a test account and have cleanup verification.
- [ ] No credentials or secrets in HCL.
- [ ] Provider versions and Terraform CLI are compatible.
- [ ] CI stores results securely and never auto-applies to production.

Organizing `.tftest.hcl` files by module and behavior lets teams test Terraform configurations repeatably. Combining plan tests, mock providers, and scoped integration tests catches bugs early, controls costs, and increases confidence in changes before infrastructure goes live.
