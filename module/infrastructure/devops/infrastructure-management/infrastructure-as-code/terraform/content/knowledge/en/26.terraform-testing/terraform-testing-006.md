# Using Mock Providers and Overrides According to Version Capabilities

## Objectives

A Terraform module typically needs a provider to read data sources and manage resources. If every test run called real cloud APIs, testing would require credentials, network access, test accounts, and billable resources. Tests could also become slow or flaky due to external service state. Mock providers and overrides in Terraform test replace provider-returned data with controlled simulated data, enabling configuration logic tests without provisioning real infrastructure for mocked objects.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides practitioners in managing infrastructure with Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs—while covering state protection, backends and locking, drift detection, change testing, and CI/CD integration for controlled infrastructure delivery. Within the `Terraform Testing` chapter, this lesson focuses on `mock_provider`, `mock_resource`, `mock_data`, `override_resource`, `override_data`, and `override_module`, as well as selecting features matching your Terraform version.

After completing this lesson, you can:

- Identify Terraform versions supporting `terraform test`, mock providers, and override blocks.
- Use `mock_provider` to replace a real provider in a test run.
- Configure default values for mocked resources/data sources using `mock_resource` and `mock_data`.
- Use `override_resource`, `override_data`, and `override_module` to replace results at a specific address.
- Choose `override_during = plan` or `apply` when tests need computed values at a particular phase.
- Combine real and mock providers using aliases when needed.
- Recognize the limits of simulated data and identify what still requires integration tests.
- Organize test cases to verify both success scenarios and failure conditions.

## Terraform Version-Dependent Capabilities

Testing capabilities were introduced across multiple releases. Do not copy mock syntax into a project running an older Terraform version without checking the CLI version first.

| Terraform version | Relevant capability |
|---|---|
| Before 1.6 | No current Terraform native test framework with `terraform test` |
| 1.6.x | Includes `terraform test`, test files, and runs/assertions; no mock provider framework |
| 1.7.0 and later | Includes `mock_provider`, `mock_resource`, `mock_data`, and override blocks |

To use the examples in this lesson, declare an appropriate CLI requirement:

```hcl
terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

`required_version` constrains the Terraform CLI version, whereas `required_providers` specifies provider sources and version constraints. These two constraints are independent. The `.terraform.lock.hcl` lock file pins provider selections; it does not upgrade the Terraform CLI.

In CI, check the active CLI version with `terraform version` and run a CLI version within the root module's constraint. If a project must support Terraform 1.6, write tests without mock providers; tests using mocks/overrides must run in jobs with Terraform 1.7 or later.

## How Do Terraform Test and Mocks Work?

Terraform test executes runs in a dedicated test environment. A run can perform `plan` or `apply`, evaluate results via `assert` blocks, and pass variables and provider configurations from the test file. Terraform test maintains separate state for runs and never touches the root module's production state.

A mock provider substitutes a simulated provider for the real one while keeping the same resource and data source schemas. When Terraform test runs with a mock provider:

- Configured values are preserved from resource/data source inputs.
- Unset `computed` attributes receive generated dummy data from Terraform.
- No real cloud API calls are made for mocked objects.
- Mocked resources still participate in plan/apply during testing and are stored in ephemeral test state.

A mock provider is not a new provider downloaded from a registry. It is a built-in feature of the Terraform test framework based on the schemas of providers declared in the configuration. Therefore, you still must declare provider sources/versions and run `terraform init` so Terraform has the required schemas.

## Default Mock Provider

Suppose a root module creates an S3 bucket:

```hcl
variable "bucket_name" {
  description = "Logs bucket name."
  type        = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Environment = "test"
    Owner       = "platform"
  }
}
```

Create test file `tests/bucket.tftest.hcl`:

```hcl
mock_provider "aws" {}

run "bucket_uses_expected_name_and_tags" {
  command = plan

  variables {
    bucket_name = "example-test-logs"
  }

  assert {
    condition     = aws_s3_bucket.logs.bucket == "example-test-logs"
    error_message = "Bucket must use the provided name."
  }

  assert {
    condition     = aws_s3_bucket.logs.tags["Owner"] == "platform"
    error_message = "Bucket must have Owner=platform tag."
  }
}
```

`mock_provider "aws" {}` creates a simulated provider for local provider name `aws`. Tests can verify configured values in the plan without AWS credentials or creating a real bucket.

Run tests with:

```shell
terraform init
terraform test
```

These commands illustrate how to run the tests; in this assignment, no test commands are executed. Mock providers are suitable for verifying configuration logic, expressions, tags, and relationships between resources without calling cloud APIs.

## Auto-Generated Mock Values from Terraform

Mock providers automatically generate values for computed attributes if tests do not specify concrete values. General rules include:

| Data type | Default generated value |
|---|---|
| Number | `0` |
| Boolean | `false` |
| String | Random 8-character alphanumeric string |
| List, set, map | Empty collection |
| Object | Required child attributes generated recursively per matching rules |

Required values must still be configured according to the schema. Mock providers only generate data for computed attributes; they do not fill in missing required inputs.

Auto-generated values allow tests to run without API calls, though they may not resemble real formats. For example, a generated ARN, ID, CIDR, DNS name, or resource identifier may just be a random string and fail format checks in expressions. When tests depend on value shapes, provide concrete defaults using `mock_resource`, `mock_data`, or override blocks.

## Setting Defaults with mock_resource and mock_data

`mock_resource` sets default values for a specified resource type; `mock_data` does the same for a data source. These blocks live inside `mock_provider`.

Example:

```hcl
mock_provider "aws" {
  mock_resource "aws_s3_bucket" {
    defaults = {
      arn = "arn:aws:s3:::example-test-logs"
    }
  }

  mock_data "aws_ami" {
    defaults = {
      id           = "ami-0123456789abcdef0"
      architecture = "x86_64"
      name         = "company-approved-test-image"
    }
  }
}
```

In this example:

- Every `aws_s3_bucket` mocked by this provider can use the declared default ARN.
- The `aws_ami` data source has computed values suitable for testing image-selection logic.
- Unspecified computed attributes continue using default generation rules.

Values in `defaults` apply to instances of the corresponding resource/data source type under that mock provider. If you need a different value for a single address, use an override block with a specific `target`.

### Choosing Value Generation Timing with override_during

By default, mock providers generate computed values during apply; during plan, those values often remain unknown and display `(known after apply)`. You can instruct Terraform to generate values during plan instead:

```hcl
mock_provider "aws" {
  override_during = plan
}
```

Valid values are `plan` or `apply`:

- `plan`: computed values are generated during plan and reused during apply.
- `apply`: computed values are generated during apply; plan may still show unknown.

`override_during` can also be set individually inside `mock_resource`, `mock_data`, or override blocks to customize behavior in a narrower scope. Local settings take precedence over settings inherited from `mock_provider`.

Use `plan` when assertions need to read a computed value during plan. Keep `apply` when tests need to simulate values appearing only after apply. Do not pick `plan` just to make all values known; preserve the behavior the test aims to verify.

## Overriding a Specific Resource

`override_resource` replaces the result of a resource at a specific address. Terraform does not call the real provider for the overridden resource; values in `values` replace the provider's response.

Suppose the root module has:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Test file:

```hcl
mock_provider "aws" {}

run "api_instance_has_private_address" {
  command = plan

  override_resource {
    target = aws_instance.api
    values = {
      id         = "i-test-api-001"
      private_ip = "10.20.1.15"
    }
  }

  assert {
    condition     = aws_instance.api.private_ip == "10.20.1.15"
    error_message = "API instance must have a private IP in the test range."
  }
}
```

`target` is the resource address in the configuration. `values` supplies the attributes to substitute. Values must conform to the provider's schema and data types. Overrides are useful when testing downstream logic that depends on provider-returned IDs or attributes without testing how the provider creates that resource.

Overriding one resource does not replace every other resource in the configuration. Remaining resources/data sources still use the run's provider configuration. If they could call real APIs, mock the corresponding provider or override them individually.

## Overriding a Specific Data Source

`override_data` replaces data returned by a provider for a data source address. This is useful for testing logic branches driven by discovery data without querying real cloud infrastructure.

Example root module:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["123456789012"]

  filter {
    name   = "name"
    values = ["company-approved-*"]
  }
}

resource "aws_instance" "api" {
  ami           = data.aws_ami.approved.id
  instance_type = var.instance_type
}
```

Test file:

```hcl
mock_provider "aws" {}

run "uses_approved_ami" {
  command = plan

  override_data {
    target = data.aws_ami.approved
    values = {
      id           = "ami-test-approved"
      architecture = "x86_64"
      name         = "company-approved-test-image"
    }
  }

  assert {
    condition     = aws_instance.api.ami == "ami-test-approved"
    error_message = "Instance must use the AMI supplied by the test."
  }
}
```

When a data source is overridden, Terraform uses `values` instead of calling the provider to read that target. Overrides can simulate multiple scenarios: valid AMI, incompatible architecture, ineligible subnet, or a data source returning an empty result matching the schema.

## Overriding an Entire Module

`override_module` replaces the outputs of a module call. Terraform does not create resources inside the overridden module. This isolates a consumer module from implementation details of a dependency module.

Suppose the root module calls:

```hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = module.network.private_subnet_id
}
```

Test file:

```hcl
mock_provider "aws" {}

run "api_uses_private_subnet" {
  command = plan

  override_module {
    target = module.network
    outputs = {
      private_subnet_id = "subnet-test-private-001"
      vpc_id             = "vpc-test-001"
    }
  }

  assert {
    condition     = aws_instance.api.subnet_id == "subnet-test-private-001"
    error_message = "API must be placed in the private subnet."
  }
}
```

`outputs` must match the output names referenced by the consumer module. An overridden module creates no internal resources, so this test verifies only how the consumer uses the network module's outputs; it does not test the network module's VPC, subnet, or routing logic. Maintain separate tests for that dependency module.

## Override Scopes and Precedence

Override blocks can be placed at:

- Root level of a `.tftest.hcl` file to apply across runs in that file.
- Inside a `run` block to apply only to that run.
- Inside `mock_provider` for `override_resource` and `override_data`.
- Shared mock data files referenced by `mock_provider`.

When the same target is declared in multiple scopes, a local override inside a run takes precedence over a file-level override. Overrides can be used with real or mock providers. For overridden targets, Terraform uses the substitute values and skips calling the provider for that target.

Example with a shared file-level override and a per-run override:

```hcl
mock_provider "aws" {}

override_data {
  target = data.aws_ami.approved
  values = {
    id           = "ami-default-test"
    architecture = "x86_64"
  }
}

run "uses_default_ami" {
  command = plan

  assert {
    condition     = aws_instance.api.ami == "ami-default-test"
    error_message = "First run must use the test file's default AMI."
  }
}

run "uses_special_ami" {
  command = plan

  override_data {
    target = data.aws_ami.approved
    values = {
      id           = "ami-special-test"
      architecture = "arm64"
    }
  }

  assert {
    condition     = aws_instance.api.ami == "ami-special-test"
    error_message = "Second run must use the per-run overridden AMI."
  }
}
```

In this example, the override in the second run supersedes the file-level value for that run. When designing a test suite, place shared mocks at file level and override locally only when a test case needs distinct data.

## Combining Real Providers and Mock Providers

A test suite sometimes needs to call a real service for setup data while mocking the cloud provider for the rest. Real and mock providers share the local provider name, so aliases are needed to distinguish them.

Example:

```hcl
provider "aws" {
  alias  = "real"
  region = "ap-southeast-1"
}

mock_provider "aws" {
  alias = "mock"
}

run "unit_test_with_mock_aws" {
  command = plan

  providers = {
    aws = aws.mock
  }
}
```

In this run, the root module's `aws` provider configuration maps to the mock alias. If another run needs the real provider, it can map to `aws.real`, though that run will require credentials, network access, and may call real APIs. Never mix a real provider into unit tests accidentally; name runs and intents clearly.

For modules requiring multiple provider aliases via `configuration_aliases`, tests must map every alias accurately in the `providers` map. Check the module contract so no alias is omitted or mapped to the wrong account/region.

## Sharing Mock Data via Mock Data Files

If multiple test files need the same set of defaults, store `mock_resource` and `mock_data` in a `.tfmock.hcl` or `.tfmock.json` file and reference it using `source` in `mock_provider`.

Example `tests/mocks/aws.tfmock.hcl`:

```hcl
mock_resource "aws_s3_bucket" {
  defaults = {
    arn = "arn:aws:s3:::shared-test-bucket"
  }
}

mock_data "aws_ami" {
  defaults = {
    id           = "ami-shared-test"
    architecture = "x86_64"
  }
}
```

Test file using it:

```hcl
mock_provider "aws" {
  source = "./mocks/aws.tfmock.hcl"
}
```

You can combine `source` with mock blocks declared directly inside `mock_provider`. If the same resource/data type appears in both places, declarations directly inside `mock_provider` take precedence over data from the source file. Keep mock data concise, clearly named, and free of real secrets.

## Choosing Mock Providers vs. Overrides

| Need | Suitable mechanism | Reason |
|---|---|---|
| Replace all provider interactions in test | `mock_provider` | All resources/data sources of that provider use simulated data |
| Set defaults for all resources of one type | `mock_resource` | Reuses computed defaults by resource type |
| Set defaults for all data sources of one type | `mock_data` | Reuses simulated discovery data |
| Replace result of one specific resource | `override_resource` | Targets by resource address |
| Replace result of one specific data source | `override_data` | Simulates API read data |
| Skip an entire dependency module | `override_module` | Consumer receives simulated outputs without creating module internals |
| Need computed values during plan | `override_during = plan` | Allows plan-time assertions to read the values |
| Need to verify real API interaction | Real provider and integration test | Mocks do not verify real service behavior |

`mock_provider` is a good choice when most interactions with a provider can be simulated. Overrides work well when only a few targets require controlled data or when isolating a dependency module. Both can be combined in the same test file.

## Designing Valuable Test Cases

Mocking is only useful if tests verify meaningful behavior. Do not merely assert that an attribute equals the exact value hardcoded in a mock without testing module logic.

A test suite for an application deployment module might include:

1. **Happy path:** valid architecture AMI, valid private subnet, and instance uses expected inputs.
2. **Wrong architecture:** override data source to return an `arm64` AMI when the module requires `x86_64`; verify a condition or validation blocks the configuration.
3. **Missing dependency output:** override a module with an improperly typed or missing required output to check how the consumer handles the contract.
4. **Computed value:** use `mock_resource` to supply a consistently formatted ID/ARN and check module outputs.
5. **Multiple environments:** pass different variables for dev/prod and check corresponding policy/configuration branches.
6. **Unwanted resources:** assert the plan/configuration does not create public IPs or out-of-scope resources.

For negative tests, verify the exact expected error. If testing variable validation or preconditions, pass invalid inputs so the Terraform test run fails predictably. Never rely on random mock values to trigger negative tests because results can be unstable.

## Limitations of Mocks and Overrides

Mocking reduces dependence on real infrastructure, but it does not prove providers/APIs work properly. Keep in mind:

- Mock providers still rely on installed provider schemas; they do not replace schema/version compatibility checks.
- Auto-generated computed values may not match real formats or satisfy business constraints.
- Mocks do not check IAM permissions, network paths, eventual consistency, or cloud quotas.
- `override_resource` and `override_data` skip provider calls for the target; they do not verify how the provider executes the operation.
- `override_module` skips resources inside the module; the overridden module still needs its own tests.
- `command = plan` tests verify planned configurations and expressions, not that resources operate post-deployment.
- `command = apply` tests with mocks still create no real cloud resources, though the simulated test state may hold values and outputs needing review.
- Real providers can still be invoked if test files misconfigure mock mappings or include resources/data sources outside mock scope.

Therefore, combine unit-style Terraform tests with scoped integration tests running in a restricted test account/project. Mock tests verify logic quickly; integration tests verify behavior against real providers and services.

## Protecting Data and Credentials in Tests

Mock data never needs real credentials. Do not copy access keys, passwords, private keys, or production secrets into `.tftest.hcl`, `.tfmock.hcl`, outputs, or test artifacts. Use dummy strings with zero access value that do not resemble real secrets.

If a test suite uses a real provider for setup, issue temporary identities with least-privilege permissions. Separate integration runs from mocked unit runs, restrict read access to saved plans/logs, and never commit state or artifacts containing sensitive data.

## Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Terraform reports unrecognized `mock_provider` | CLI version below 1.7.0 | Upgrade CLI in test job or omit mocks/overrides for older CLI runs |
| Mock provider still downloads provider package | Terraform needs real provider schemas for resource/data attributes | Declare source/version and run init; mocks only replace API calls |
| Test reports missing required argument | Mock provider does not auto-generate required inputs | Supply all required attributes in resource/data configuration |
| Assertion receives random string or empty collection | Computed value uses default generated data | Set `defaults` with `mock_resource`/`mock_data` or use a specific override |
| Assertion during plan sees `(known after apply)` | Mocks generate computed values during apply by default | Use `override_during = plan` when tests need values known in plan |
| Override does not apply | Wrong `target` address or type mismatch | Check resource/data/module address and schema |
| Module still creates resources despite override | Override target is not the right module call or another module is called | Check `target = module.<name>` and output references |
| Some APIs are still called live | Corresponding provider not mocked or run maps provider wrongly | Use `mock_provider` with exact local name/alias and verify `providers` map |
| Tests pass yet real deployment fails | Mocks do not simulate APIs, IAM, networking, or quotas | Add integration tests and check real provider behavior in a test environment |
| Two tests need different data while sharing defaults | `mock_provider` defaults apply to multiple instances of the same type | Use targeted overrides inside individual runs |

## Process for Integrating Mocks/Overrides into CI/CD

A pipeline can be divided into steps:

```text
Pull request
    |
    v
Verify Terraform CLI >= 1.7 for mock tests
    |
    v
terraform init -lockfile=readonly
    |
    v
terraform fmt / validate
    |
    v
terraform test (mock provider + overrides)
    |
    v
Plan review / policy gate
    |
    v
Integration test with real provider in test environment
    |
    v
Approval and deployment
```

Operational recommendations:

- Pin Terraform CLI in CI and verify the version before running tests.
- Use the committed lock file to download exact provider schemas.
- Run mock tests frequently on pull requests because they are fast and require no cloud credentials.
- Run integration tests on a schedule or for changes carrying appropriate risk.
- Separate integration test identities from production credentials.
- Record test results, CLI/provider versions, and commit SHA for traceability.
- Never silently skip mock tests on an older CLI; fail explicitly on version incompatibility.

## Review Checklist for Mock and Override Tests

- [ ] Test job runs Terraform CLI 1.7.0 or later.
- [ ] Provider sources/versions are declared and lock file is committed.
- [ ] `mock_provider` uses the correct local provider name.
- [ ] Provider aliases and `providers` maps are mapped accurately per run.
- [ ] Required attributes have valid configured values.
- [ ] Key computed values use stable `defaults` or overrides.
- [ ] `override_during` matches the phase when assertions need data.
- [ ] Override `target` addresses point to the right resource/data/module.
- [ ] `override_module` is used only when the test does not need to verify internals of that module.
- [ ] Tests cover both happy paths and critical failure cases.
- [ ] Mock tests are not mistaken for proof that real providers/APIs work.
- [ ] Integration tests are maintained for flows requiring live service verification.
- [ ] No real credentials or secrets appear in mock data or artifacts.

## Self-Check Exercises

1. How do Terraform 1.6 and 1.7 differ in provider mocking capabilities?
2. What does `mock_provider` replace, and why is installing the provider package still necessary?
3. Which attributes does a mock provider auto-generate, and how must required attributes be handled?
4. When should you use `mock_resource` vs. `override_resource`?
5. How does `override_data` differ from `override_module` in target and substituted data?
6. What problem does `override_during = plan` solve?
7. Why does a passing mock test not prove IAM permissions or network connectivity are valid?
8. When combining a real provider and a mock provider in the same namespace, how should aliases and the `providers` map be used?

You have completed this lesson when you can write tests using mock providers to check module logic, supply intentional simulated data for computed attributes, override the right resource/data/module targets, and explain which behaviors still require integration tests with real providers.

In Terraform modules, use mock providers to replace API calls in tests and overrides to control results for specific targets. Select features according to your CLI version, provide stably formatted computed values, and retain integration tests for behaviors dependent on real cloud infrastructure. Mocks enable fast testing, but results are meaningful only when tests verify the true logic and boundaries of what is being simulated.

## References

- [Terraform test: Provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)
- [Terraform test: Configuration language](https://developer.hashicorp.com/terraform/language/tests)
