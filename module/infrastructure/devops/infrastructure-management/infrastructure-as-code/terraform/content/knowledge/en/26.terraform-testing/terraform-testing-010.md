# Choosing Meaningful Tests Instead of Repeating Configuration Structure

**Chapter: Terraform Testing**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL—from providers, resources, and modules to plan/apply workflows and dependency graphs. A Terraform configuration can be syntactically valid yet still deploy the wrong intent: opening network ports too widely, picking the wrong subnet, omitting encryption, provisioning the wrong instance count, or publishing outputs unsuitable for consumers.

Meaningful tests verify the behaviors and contracts a module promises rather than echoing HCL lines inside assertions. If a configuration sets instance type to `t3.small` and a test merely checks that the resource also has instance type `t3.small`, the test may pass without proving the design meets capacity, environment, or security requirements.

This lesson explains how to choose test targets, layer check types, use Terraform native tests and mock providers, test valid and invalid cases, evaluate plan/apply boundaries, build integration/acceptance tests, and bring results into CI/CD.

## 1. Which Questions Should Tests Answer?

Before writing tests, express expected behavior in operational terms. For example:

- Production networks must use a CIDR within the approved range.
- Production instances must run in private subnets.
- Databases must enable encryption and deletion protection.
- Modules must reject malformed or out-of-bounds inputs.
- Consumers receive only required outputs, never secrets.
- A staging configuration must never accidentally create production resources.
- Changing an unrelated input must not alter other resources.

Each question should lead to one or more observable assertions. Good tests help reviewers understand what is protected if the configuration changes later.

| Requirement | Behavior to verify |
|---|---|
| Production needs at least two instances | An input of one instance must be rejected |
| Database needs encryption | Resource plan must declare encryption enabled |
| Module manages private subnets only | Subnet CIDRs and route associations belong to private scope |
| Outputs are a public contract | Outputs expose needed IDs and omit credentials |
| Staging uses smaller sizing than production | Each environment selects the right sizing policy |

Start from requirements and risks. Only then choose test mechanisms and test data.

## 2. Distinguishing Syntax Checks, Configuration Checks, and Behavioral Tests

Terraform commands and tools serve distinct roles:

| Check layer | Example | What it can detect |
|---|---|---|
| Format | terraform fmt -check | Inconsistent HCL formatting |
| Init and provider resolution | terraform init | Uninitializable provider/module sources or versions |
| Static validation | terraform validate | Invalid structure, data types, and references |
| Native module tests | terraform test | Module behavior via assertions and runs |
| Plan review | terraform plan | Changes Terraform intends to make |
| Integration test | Plan/apply in a test environment | Interactions across modules, providers, and real services |
| Acceptance test | Provisioning, verifying, and cleaning up cloud resources | Real behavior of infrastructure and APIs |
| Policy/security scan | TFLint, Checkov, Trivy, OPA/Conftest | Quality, security, and compliance rules |

`terraform validate` does not prove a configuration meets business requirements. `terraform plan` does not automatically verify every system assertion. Each layer contributes a different kind of evidence.

Never treat a configuration as thoroughly tested solely because fmt, validate, or plan succeeded.

## 3. Selecting Tests by Risk and Module Contract

Terraform modules generally carry three contract categories:

1. **Input contract:** data types, valid values, defaults, and relationships across inputs.
2. **Resource contract:** which resources are created, with which security, network, capacity, and lifecycle attributes.
3. **Output contract:** which data is published to consumers and its type/meaning.

For instance, a network module might promise:

- Accepts only valid IPv4 CIDRs.
- Each environment gets its designated CIDR.
- VPC enables DNS support.
- Application subnets belong to the right VPC.
- The Environment tag always reflects the input.
- Outputs expose only VPC ID and subnet IDs.

Tests should verify these promises. There is no need to assert every attribute if an attribute does not represent a behavior or risk needing protection.

## 4. How Does a Meaningful Test Differ from Repeating HCL?

Suppose a module always creates a security group. A test checking only that the resource exists will miss an ingress rule opening an admin port to the entire Internet.

A meaningful test checks security requirements, such as:

- No ingress from 0.0.0.0/0 on admin ports.
- Only the VPN CIDR is allowed access.
- Egress rules follow the module's policy.

The following test merely repeats configuration:

~~~hcl
assert {
  condition     = aws_instance.application.instance_type == "t3.small"
  error_message = "The instance type must be t3.small."
}
~~~

If the real requirement is that production needs an instance type meeting approved capacity, the assertion above is too narrow. It locks in a single literal value without verifying why that value was chosen.

A better assertion verifies policy by environment or defined capacity limits—for example, confirming production does not use development-tier sizing and invalid inputs are rejected.

## 5. Selecting Appropriate Test Layers

Not every module needs a heavy acceptance test suite. Layer tests by cost and confidence:

| Layer | Scope | Cost | When to use |
|---|---|---|---|
| Static checks | HCL, types, provider/module requirements | Low | Every change |
| Unit-style module tests | Inputs, resource arguments, outputs, and conditions | Low to medium | Modules with logic or policies |
| Integration tests | Combining modules and providers/APIs | Medium to high | Interacting components |
| Acceptance tests | Creating and testing real infrastructure | High | Modules provisioning critical resources or requiring provider behavior proof |
| Policy tests | Security, compliance, and organizational rules | Low to medium | Infrastructure with governance requirements |

Run many small, fast tests on every change; reserve real-cloud tests for high-value flows. This gives CI fast feedback while maintaining evidence for behaviors verifiable only on real platforms.

## 6. Terraform Native Test Framework

Terraform supports test files with `.tftest.hcl` or `.tftest.json` extensions. Test files contain blocks such as `run`, `assert`, `variables`, `provider`, and `mock_provider` depending on version.

The Terraform native testing framework was introduced in Terraform 1.6.0. Mock providers were added in Terraform 1.7.0. Pin your Terraform CLI version and use only syntax supported by the project's version.

Example directory layout:

~~~text
network-module/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    └── network.tftest.hcl
~~~

Terraform discovers test files in the module root and `tests` directory per test framework conventions. One test file can hold multiple `run` blocks to test different scenarios.

Run tests with:

~~~bash
terraform test
~~~

This command executes runs in the test files. Tests can use plan mode or apply mode; declare the mode matching your goal and intended impact explicitly.

## 7. Example Module with an Explicit Input Contract

Suppose a network module creates a VPC and must verify CIDR and environment.

File `versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }
  }
}
~~~

File `variables.tf`:

~~~hcl
variable "vpc_cidr" {
  description = "IPv4 CIDR block for the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}
~~~

File `main.tf`:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

File `outputs.tf`:

~~~hcl
output "vpc_id" {
  description = "Identifier of the managed VPC"
  value       = aws_vpc.main.id
}

output "environment" {
  description = "Environment associated with the VPC"
  value       = var.environment
}
~~~

This module has testable guarantees: CIDR must be valid, environment belongs to the allowed list, DNS support and DNS hostnames must be enabled, and the Environment tag must reflect the input.

## 8. Testing Positive Cases in Plan Mode

A positive test verifies that valid inputs produce a resource configuration matching the contract.

File `tests/network.tftest.hcl`:

~~~hcl
mock_provider "aws" {}

run "accepts_valid_production_network" {
  command = plan

  variables {
    vpc_cidr    = "10.20.0.0/16"
    environment = "production"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.20.0.0/16"
    error_message = "The VPC must use the approved production CIDR."
  }

  assert {
    condition     = aws_vpc.main.enable_dns_support
    error_message = "DNS support must be enabled."
  }

  assert {
    condition     = aws_vpc.main.tags["Environment"] == "production"
    error_message = "The Environment tag must match the selected environment."
  }
}
~~~

The mock provider lets tests evaluate configuration without creating a real VPC. Plan mode suits assertions on inputs and resource arguments known during planning.

This test does not prove the real AWS API accepts all attributes or that resources run in the cloud. It verifies the configuration contract and Terraform logic within mock provider scope.

## 9. Testing Negative Cases and Validation Failures

Testing only valid inputs is insufficient. Modules must also reject invalid inputs.

You can add runs:

~~~hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr    = "10.20.0.0/33"
    environment = "production"
  }

  expect_failures = [
    var.vpc_cidr
  ]
}

run "rejects_unknown_environment_name" {
  command = plan

  variables {
    vpc_cidr    = "10.30.0.0/16"
    environment = "prod"
  }

  expect_failures = [
    var.environment
  ]
}
~~~

`expect_failures` lets tests verify that an expected error occurs on the right object, such as variable validation. This differs from accepting any arbitrary error; an unrelated provider or configuration error must not make a negative test pass.

When designing negative tests, identify the failure address or object expected to fail. If a test fails for any other reason, treat it as a test or configuration bug.

## 10. Testing Boundaries and Edge Cases

Boundary values frequently expose bugs missed by happy paths.

Example inputs:

- Smallest or largest CIDR accepted by the module.
- Empty list vs. single-element list.
- Instance count at min, at max, and above max.
- Environment with unexpected casing.
- Objects missing optional attributes.
- Maps with invalid keys.
- Booleans toggling security features on/off.

A test case table helps teams spot gaps:

| Case | Input | Expected outcome |
|---|---|---|
| Valid production CIDR | CIDR in allocated range | Plans cleanly |
| Invalid CIDR prefix | 10.20.0.0/33 | Validation fails |
| Valid environment | staging | Plans cleanly |
| Invalid environment | prod | Validation fails |
| Instance count at min | 2 | Accepted |
| Instance count below min | 1 | Rejected if policy requires at least two |

You do not need to list every input combination if it produces no distinct behavior. Choose cases representing logic branches, boundaries, and risks.

## 11. Testing the Output Contract

Outputs form the interface between module and consumer. Output tests should verify:

- Outputs exist and have expected types.
- Output values point to the right resource or input.
- Collections have stable keys.
- Outputs do not publish credentials or unshared data.

Example in a test run:

~~~hcl
assert {
  condition     = output.environment == "production"
  error_message = "The module must publish the selected environment."
}
~~~

In plan mode, provider-generated IDs may be unknown. Do not write assertions demanding a specific ID value unless a mock provider supplies it. Check attributes known during planning, or use appropriate mocks/defaults when testing computed outputs.

Never test secrets by printing values into test outputs. For sensitive outputs, verify the sensitivity contract and access controls at the right layers; never embed secrets in assertion messages.

## 12. Testing Behavior Instead of Checking Resource Names

A module may rename a resource or move it into a submodule without altering external behavior. Tests overly coupled to internal addresses can break during refactoring even when the contract holds.

Prefer testing:

- Public module outputs.
- Resource attributes directly affecting requirements.
- Security conditions or capacity limits.
- Whether resources are created or omitted based on inputs.
- Relationships between resources that consumers rely on.

Check internal resource addresses only when addresses themselves are part of the test objective—for example, confirming `for_each` produces the right instance keys or a module preserves a stable state address.

If every assertion references deep implementation details, renaming a resource forces sweeping test edits without adding confidence.

## 13. Testing Conditional Resource Creation and Environment Selection Logic

A module may create resources conditionally based on inputs. Tests should verify both enabled and disabled branches.

Example:

~~~hcl
variable "enable_flow_logs" {
  description = "Whether VPC flow logs should be enabled"
  type        = bool
  default     = true
}

resource "aws_flow_log" "vpc" {
  count = var.enable_flow_logs ? 1 : 0

  vpc_id          = aws_vpc.main.id
  traffic_type    = "ALL"
  log_destination = var.flow_log_destination_arn
}
~~~

Tests can verify:

- When `enable_flow_logs = true`, one flow log instance is included in the plan.
- When `enable_flow_logs = false`, zero flow log instances exist.
- When flow logs are enabled, the destination ARN is valid or checked by an appropriate precondition.

With `count`, tests can check instance counts or resource addresses in the run context per module layout. Choose assertions based on test framework APIs and avoid tying tests to non-contract details.

## 14. Mock Providers and Mock Limitations

Mock providers let you run tests without calling real APIs. Starting in Terraform 1.7.0, the test framework supports declaring mock providers and override mechanisms to control resource/data source data during testing.

Minimal example:

~~~hcl
mock_provider "aws" {}
~~~

Mocks are appropriate for:

- Testing HCL logic.
- Checking resource arguments known during planning.
- Testing input validation and conditional branches.
- Avoiding cloud credential dependencies in fast tests.

Mocks do not prove:

- Real APIs accept the configuration.
- IAM policies grant the right permissions.
- Resources provision successfully in real accounts.
- Services perform intended runtime behavior.
- Providers and cloud services interact error-free.

Do not make mock tests the sole proof for high-risk database, IAM, or networking modules. Add integration or acceptance tests for critical behaviors.

## 15. When Should You Override a Resource or Data Source?

Mock providers can generate dummy values for computed attributes. When a test needs a specific result, use the override mechanism supported by your Terraform version.

Illustrative example of overriding a data source:

~~~hcl
run "uses_selected_ami" {
  command = plan

  variables {
    environment = "staging"
  }

  override_data {
    target = data.aws_ami.application

    values = {
      id           = "ami-0123456789abcdef0"
      architecture = "x86_64"
    }
  }

  assert {
    condition     = aws_instance.application.ami == "ami-0123456789abcdef0"
    error_message = "The application instance must use the selected AMI."
  }
}
~~~

Overrides isolate tests from dynamic data source lookups. Verify syntax and support in your pinned Terraform CLI. Do not use overrides to fake the exact provider behavior a test is meant to verify; use a real provider in a test environment instead.

## 16. Plan Mode and Apply Mode in Terraform Tests

Test runs can execute in plan mode or apply mode.

| Mode | Behavior | Suited for |
|---|---|---|
| command = plan | Plans without creating real infrastructure | Checking inputs, resource arguments, policies, and conditions evaluable in plan |
| command = apply | Executes changes in the test run | Checking provider interactions and real resource results |

Plan mode is fast and suits most unit-style tests. Apply mode requires credentials, cloud permissions, and a safe environment.

Example:

~~~hcl
run "creates_network_in_sandbox" {
  command = apply

  variables {
    vpc_cidr    = "10.40.0.0/16"
    environment = "development"
  }

  assert {
    condition     = output.vpc_id != ""
    error_message = "A VPC identifier must be available after apply."
  }
}
~~~

Apply mode can create real resources. Terraform test attempts to clean up resources created by a test run upon completion, though cleanup can fail due to permissions, dependencies, APIs, or resource protection. Therefore, apply tests must use a sandbox account/project, recognizable resource names, budgets, and leftover-resource handling.

Never run apply tests in production just to test a module.

## 17. Testing Modules with Multiple Providers or Regions

Modules using provider aliases must test alias mappings and behavior per configuration.

Items to verify:

- Child module declares `configuration_aliases` properly.
- Root module passes providers accurately via `providers` maps.
- Critical resources select the right alias.
- Outputs or resources are not created in the wrong region/account.
- CI identities hold appropriate permissions for each provider configuration.

Mock providers can test configuration logic, yet they cannot prove alias credentials actually point to the right account. Integration tests should verify actual account identity and region in a controlled environment.

Do not write tests relying solely on alias names like `primary` or `secondary`. Alias names are author-chosen labels; integration tests should verify actual identities when account boundaries matter.

## 18. Integration Tests and Acceptance Tests

When behavior depends on provider APIs or cloud services, test against real environments.

Examples of suitable behaviors:

- VPCs and subnets are created in the right account/region.
- Security groups genuinely block or allow expected traffic flows.
- Database encryption and deletion protection are active.
- IAM roles can perform authorized actions and are denied out-of-scope actions.
- Resources update or destroy according to expected lifecycles.

Integration tests typically verify a group of components working together. Acceptance tests verify final outcomes against user or operational criteria.

A real test must define:

- Dedicated test account/project.
- Scoped provider identity.
- Unique resource names per run.
- Budgets and resource limits.
- Appropriate timeouts and retries.
- Cleanup methods and leftover resource detection.
- Escalation procedures when apply succeeds yet tests or cleanup fail.

## 19. Security and Policy Testing

A module can create schema-valid resources that violate organizational policy. For example:

- Security groups opening SSH/RDP to the Internet.
- Buckets without encryption enabled.
- Databases without deletion protection.
- IAM policies using overly broad wildcards.
- Production resources missing ownership tags.
- Public endpoints enabled unintentionally.

Policy-as-code or security scanners can verify these rules. Depending on the repository, teams may use Checkov, Trivy, TFLint, OPA/Conftest, or internal tools.

Distinguish between:

- Static policy scans reading configurations to spot risky patterns.
- Terraform tests verifying contracts/behaviors during test runs.
- Integration tests verifying live permissions and behavior.

No single tool proves the entire system secure. Combine test layers according to risk level.

## 20. Tests Must Catch Bad Changes

One way to evaluate test quality is to ask: if someone accidentally alters the configuration wrongly, will the test fail?

| Bad change | Test should catch |
|---|---|
| Disabling encryption | Encryption assertion fails |
| Opening admin ports to all IPs | Policy/security assertion fails |
| Using wrong CIDR | Variable validation or network contract test fails |
| Creating one instance instead of two in production | Environment/capacity test fails |
| Exposing a secret in output | Output contract/security scan fails |
| Removing deletion protection | Resource policy assertion fails |

If a bad change still leaves the entire suite green, tests are not protecting that requirement. Choose assertions by behavior and risk rather than merely checking resource existence or copying constants from HCL.

## 21. Avoiding Brittle Tests and Redundant Assertions

Some tests create an illusion of high coverage while being hard to maintain:

- Assertions for every attribute despite having no matching requirement.
- Comparing full plan text, including parts that change across Terraform/provider versions.
- Relying on resource ordering or unstable log output.
- Asserting internal resource names instead of contracts.
- Using mock data so closely mirroring implementation that bugs slip through.
- Cramming too many unrelated behaviors into a single test.

Split tests by behavior, name them by objective, and keep assertions small. A single failure should pinpoint which requirement is no longer satisfied.

Tests must also be independent: do not rely on state left over from prior tests, avoid shared colliding resource names, and avoid depending on execution order without clear reason.

## 22. Organizing Test Data and Environments

Test data should be easy to read and contain no production data. With Terraform:

- Use CIDRs reserved for testing environments.
- Name resources with test prefixes and run identifiers.
- Never hardcode credentials.
- Never use real production resource IDs in mocks or fixtures.
- Use pinned provider versions.
- Separate test backends/states from production backends.
- Clean up test resources upon completion.

Tests using only plan and mock providers can run frequently without cloud credentials. Apply tests require a sandbox with limited permissions and costs.

If tests run in parallel, ensure resource names, state, and accounts cannot collide. Separate workspaces or backends can be used per run, provided permissions and cleanup are verified.

## 23. Integrating Terraform Tests into CI/CD

A testing pipeline typically follows these steps:

1. Check formatting.
2. Initialize provider/module dependencies.
3. Validate configuration.
4. Run unit-style Terraform tests.
5. Run static policy/security scans.
6. Generate a plan for the target environment and store artifacts safely.
7. Require review/approval per policy.
8. Run integration/acceptance tests in a sandbox on a schedule or for high-risk changes.

Commonly used command sequence:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
~~~

Depending on the module and tests, `init -backend=false` may suit validation/tests without remote backend access. Apply tests or tests relying on remote state require dedicated backend/provider configuration.

Pipelines should pin Terraform CLI and provider versions for reproducible results. Store test logs and plan artifacts with proper access controls; they can contain sensitive data.

Never auto-apply merely because tests are green. Tests prove specific contracts and behaviors were checked; production plans still require impact review and workflow approval.

## 24. When to Use terraform test vs. Other Tools?

| Need | Tool/approach |
|---|---|
| Checking HCL formatting | terraform fmt |
| Checking structure and provider schemas | terraform validate |
| Checking inputs, resource arguments, outputs, and conditions | terraform test |
| Checking actual planned changes | terraform plan |
| Checking cloud APIs and real resources | Integration/acceptance tests |
| Checking security policies | Checkov, Trivy, OPA/Conftest, or policy engine |
| Checking Terraform style and best practices | TFLint or internal rules |

Choose tools based on the question you need to answer. Do not force one test framework to replace every check layer.

## 25. Process for Designing a Meaningful Test Suite

Before writing tests:

1. Read the module contract: inputs, resources, outputs, and lifecycle.
2. Identify risks if configuration goes wrong.
3. Translate requirements into observable behaviors.
4. Pick suitable test layers: static, unit-style, integration, or acceptance.
5. Identify valid inputs, invalid inputs, and boundary cases.
6. Select plan mode, apply mode, or mock providers.
7. Write assertions expressing requirements rather than repeating HCL values.
8. Verify negative cases and expected failures.
9. Identify which tests need real cloud access and how cleanup works.
10. Put fast tests in CI for every change; place costly tests in appropriate workflows.
11. Verify tests catch deliberate misconfigurations.
12. Update tests when contracts change rather than editing tests just to legitimize regressions.

## 26. Example Network Module Test Matrix

A short matrix helps teams see behavior coverage:

| Objective | Test type | Expected outcome |
|---|---|---|
| Valid CIDR | Positive unit-style | Plans cleanly |
| Invalid CIDR | Negative unit-style | Variable validation fails |
| Invalid environment | Negative unit-style | Variable validation fails |
| DNS support enabled | Resource contract | Assertion passes |
| Environment tag accurate | Resource contract | Tag value matches input |
| Output VPC ID present | Output contract | Output is published |
| VPC provisionable in sandbox | Integration | API creates successfully |
| Network policy accurate | Acceptance/security | Traffic allowed/blocked per criteria |
| Cleanup complete | Integration lifecycle | Zero leftover test resources |

The matrix does not mandate running every row on every commit. It helps identify what evidence is needed and pick execution frequencies matching cost and risk.

## 27. Common Mistakes in Terraform Testing

| Mistake | Consequence | Fix |
|---|---|---|
| Running only fmt and validate | Behavioral bugs go undetected | Add contract-based tests |
| Repeating HCL constants in tests | Tests pass without protecting requirements | Assert against policies/risks |
| Testing only happy paths | Bad inputs and boundaries unprotected | Add negative and boundary tests |
| Using mocks to claim live APIs work | Evidence outside scope | Add integration/acceptance tests |
| Running apply tests in production | Risk of downtime and cost | Use a sandbox |
| Skipping cleanup checks | Test resources linger | Verify lifecycle and handle orphans |
| Comparing full plan text | Tests break easily across versions | Assert on behaviors to protect |
| Ignoring provider versions | Unreproducible tests | Pin CLI/providers and lock files |
| Sharing state across tests | Parallel run collisions | Isolate state and resource names |
| Treating green tests as apply approval | Target environment impact ignored | Review plans and approve separately |

## 28. Test Quality Review Checklist

- [ ] Each test has a clear behavioral or contract objective.
- [ ] Assertions protect meaningful requirements.
- [ ] Key positive and negative cases are included.
- [ ] Boundary tests exist for critical inputs or policies.
- [ ] Tests do not merely copy constants from configuration.
- [ ] Tests avoid unnecessary coupling to internal implementation.
- [ ] Mocks are used only within simulatable boundaries.
- [ ] Critical provider/API behaviors have integration or acceptance tests.
- [ ] Apply tests run in a sandbox with scoped permissions and budgets.
- [ ] Cleanup and leftover resource checks are in place.
- [ ] Test data and state are isolated.
- [ ] Terraform CLI/provider versions are pinned.
- [ ] CI stores logs/artifacts safely and classifies failures clearly.
- [ ] Green tests do not replace plan review or approval.
- [ ] Tests can detect critical bad changes.

## 29. Conclusion

Terraform testing delivers value when it proves a module honors its contracts and operational requirements: valid inputs work, resources carry the right attributes, policies hold, outputs are safe, and conditional branches behave as expected. Tests that merely mirror HCL structure rarely catch meaningful regressions.

Combine static checks, Terraform native tests, mock providers, integration tests, and acceptance tests according to risk. Use plan mode for fast verification, apply mode in sandboxes when real API verification is needed, and cover positive, negative, and boundary cases. Put appropriate tests in CI/CD while still reviewing plans and approving target environment changes through established workflows.

A great test suite is not necessarily the one with the most assertions. It is the suite that pinpoints exactly which requirement broke when configuration changes wrongly, while staying stable enough to protect the module across refactors and provider upgrades.
