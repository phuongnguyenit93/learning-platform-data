# Building a Testing Strategy from Static Checks to Real Infrastructure

Terraform testing needs to answer multiple questions at different levels: whether the HCL is syntactically valid and consistent, whether a module satisfies its published contract, whether a plan produces the right actions, and whether deployed infrastructure behaves as expected. A successful `terraform validate` command only confirms a small part of that. A sound strategy combines static checks, module tests, plan tests, integration tests, and acceptance tests in controlled environments.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, testing is part of the workflow for taking infrastructure changes through review and CI/CD. This lesson belongs to the **Terraform Testing** chapter and walks through selecting test layers by risk, using Terraform's built-in tools, writing module tests, inspecting plans, deploying into isolated environments, and collecting evidence before release.

## 1. Objectives and Scope of Terraform Testing

Terraform describes and modifies infrastructure through providers, resources, data sources, modules, and state. A configuration can be syntactically valid yet still miss the intended behavior or cause unintended side effects on apply.

A testing strategy should verify at least four areas:

1. **Configuration validity:** HCL is formatted, references are valid, provider requirements are compatible, and expressions can be evaluated.
2. **Module behavior:** Inputs are validated, resources are configured properly, outputs reflect the contract, and invariants are preserved.
3. **Intended impact:** The plan contains the right changes, with no unintended creates, updates, deletes, or replacements.
4. **Operational outcome:** Created or updated resources function properly and satisfy connectivity, security, observability, and service requirements.

Not every change needs to run every test layer. A change that only edits a description or example may only need format and validation checks; a change to a network or database module may require module tests, a plan on a representative environment, and integration tests.

### 1.1. Distinguishing the Testing Layers

| Layer | Primary question | Real infrastructure needed? | Examples |
|---|---|---:|---|
| Formatting and validation | Is the configuration valid in structure and references? | No | `terraform fmt`, `terraform validate` |
| Static analysis | Are there bug patterns, weak configurations, or policy violations? | No | TFLint, Checkov, Trivy |
| Module/unit test | Do inputs, outputs, and module logic match the contract? | Usually not | `terraform test` with a mock provider |
| Plan test | What actions does Terraform intend to take? | No apply needed; refresh may require provider access | `terraform plan`, plan assertions |
| Integration test | Do resources and services work together? | Yes, or using simulated services | Creating a VPC, subnet, and instance in a test account |
| Acceptance test | Does the result meet real-world usage requirements? | Usually yes | Checking endpoints, connectivity, policies, and health |

The layers complement each other. Static analysis does not prove a resource can run; a mock provider does not prove the real cloud API accepts the configuration; a passing integration test does not replace plan and policy review.

### 1.2. Selecting Tests Based on Risk

Assess risk based on the scope of the change:

- **Low:** formatting, comments, output names, or documentation; run formatting, validation, and diff review.
- **Medium:** changes to input validation, locals, outputs, or module logic; add module tests and plan tests.
- **High:** changes to networking, IAM, encryption, databases, storage, state/backend, or resource lifecycle; require plan review, security checks, and appropriate integration tests.
- **Very high:** replacements, migrations, state address changes, backend changes, or resources holding critical data; require a rollback/recovery plan, testing in an equivalent environment, and dedicated approval.

Risk level must also consider the target environment. A small change to a shared module can affect many workspaces or deployment teams.

## 2. Checking Formatting and Configuration Validity

This is a fast, inexpensive layer and should run on every pull request.

### 2.1. Standardizing HCL with terraform fmt

Run:

```shell
terraform fmt -check -recursive
```

This command checks Terraform files against the standard format without modifying them when `-check` is used. If you want to format automatically in a development environment:

```shell
terraform fmt -recursive
```

In CI, use check mode to catch unformatted files and require updates in the commit. Do not let a pipeline silently modify source code and continue testing content that differs from the pull request.

### 2.2. Initializing Dependencies and Validating

`terraform validate` requires an initialized directory so Terraform has the necessary provider schemas. For configuration checks that do not need a real backend, you can initialize as follows:

```shell
terraform init -backend=false -lockfile=readonly
terraform validate
```

`-backend=false` skips backend configuration during init for checking purposes. It does not skip providers; Terraform still needs to download and initialize the appropriate dependencies.

`terraform validate` checks syntax, structure, references, and internal consistency of the configuration. It does not verify that:

- Credentials have permission to operate on the cloud.
- Remote resource IDs or names actually exist.
- The cloud API accepts all runtime values.
- The plan will not cause replacements or downtime.
- Applications run properly after the infrastructure is created.

Therefore, validate is a necessary gate, not sufficient proof for deployment.

### 2.3. Keeping Provider Dependencies Consistent

CI should use the committed provider lock file:

```shell
terraform init -backend=false -lockfile=readonly
```

If the lock file does not yet contain checksums for the CI runner platform, update the lock file in a separate, reviewed dependency pull request. Do not delete the lock file in the pipeline to avoid each run selecting different providers automatically.

Module sources and versions must also be pinned according to repository conventions. The provider lock file does not lock Registry module versions; tests must run against well-defined module sources/refs.

## 3. Static Analysis and Policy Checks

Static analysis finds issues identifiable from source code without deploying real resources.

### 3.1. Linting and Checking Provider Conventions

TFLint can check certain configuration errors, provider rules, and conventions via plugins. For example:

```shell
tflint --init
tflint
```

TFLint plugins and versions should be pinned in repository configuration so CI results are reproducible. Enable only rules suitable for your provider and team standards; review false positives instead of disabling rules en masse.

### 3.2. Security and Compliance Checks

Tools such as Checkov or Trivy can analyze HCL to find risky configurations, such as:

- Storage or databases allowing public access.
- Encryption not enabled per policy.
- Security groups opening overly broad ports or CIDRs.
- IAM policies granting excessive permissions.
- Logging, backup, or monitoring not configured.
- Secrets or sensitive information written directly in source.

Example of a check step runnable on a configuration directory:

```shell
checkov -d .
```

Tools and rule sets should be chosen according to cloud provider, version, and organizational standards. Each finding must be evaluated in context; not every warning is a bug fixable by changing a single attribute.

### 3.3. Organizing Static Analysis Results

Each finding should include:

- The relevant file, resource address, or block.
- Rule ID and severity level.
- Description of the risk.
- Remediation steps or justification for accepting an exception.
- Approver and expiration date if an exception is granted.

Do not store credentials in unprotected CI variables, source code, or public plan files. Static analysis may also print configuration values; logs and artifacts must be controlled.

## 4. Testing Module Contracts

A module is a reusable unit, so the contract between caller and module must be tested.

### 4.1. Testing Inputs and Validation

Suppose a network module accepts a CIDR:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "VPC CIDR block"

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid CIDR."
  }
}
```

Cases to test include:

- Valid CIDRs are accepted.
- Malformed strings are rejected.
- Empty or null values are handled according to the contract.
- Out-of-range values are rejected.
- Default values produce a valid configuration.

Validation should reflect business rules and real constraints. Do not write validation so restrictive that it rejects valid configurations the module needs to support.

### 4.2. Testing Preconditions and Postconditions

A precondition confirms a condition holds before Terraform performs the associated action. A postcondition confirms the result after the provider reads or creates the resource.

Example:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.versioning_enabled
      error_message = "Production buckets must have versioning enabled."
    }

    postcondition {
      condition     = self.bucket == var.bucket_name
      error_message = "Returned bucket name does not match configuration."
    }
  }
}
```

Preconditions and postconditions are guardrails within the configuration. They do not replace standalone tests: tests still need to prove valid conditions are accepted and invalid conditions are caught.

### 4.3. Testing the Output Contract

Outputs form the interface used by the root module or other modules. Tests should verify:

- Outputs exist and have the right types.
- Outputs point to the right resources.
- Values are formatted appropriately for callers.
- Sensitive outputs are marked when needed.
- Output changes do not break module consumers.

Example:

```hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of private subnets"
  value       = aws_subnet.private[*].id
}
```

Renaming an output or changing its type from string to list is a contract change. Inspect all affected callers and document a breaking change if it is not backward-compatible.

## 5. Native Terraform Tests with terraform test

Terraform provides the `terraform test` command to test configurations using test files written in HCL. Terraform test was introduced in Terraform 1.6.0.

Test files typically use the `.tftest.hcl` extension and live in the root module or a `tests/` directory. `run` blocks describe individual test cases.

### 5.1. Test File Structure

Example repository structure:

```text
modules/
└── network/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    └── tests/
        └── network.tftest.hcl
```

A simple test file:

```hcl
run "network_uses_requested_cidr" {
  command = plan

  variables {
    vpc_cidr = "10.40.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.40.0.0/16"
    error_message = "VPC must use the CIDR provided by the caller."
  }
}
```

In this example:

- `run` creates a test case.
- `command = plan` instructs Terraform to generate a plan to evaluate the configuration.
- `variables` passes inputs for the test run.
- `assert` evaluates an expression and reports an error if the condition is false.

Plan tests are suitable for verifying configuration values and logic without creating real infrastructure. Providers can be mocked so tests do not require cloud API access.

### 5.2. Testing Multiple Input Cases

A module should be tested across representative scenarios:

- Minimal valid inputs.
- Custom input values.
- Empty lists or empty maps if supported.
- Multiple instances created with `for_each`.
- Boundaries of validation rules.
- Invalid inputs that must be rejected.

Each run should have a descriptive name explaining its intent so that when CI fails, reviewers immediately understand which contract was violated.

### 5.3. Testing Expected Failures

Terraform test supports `expect_failures` to confirm that a run must fail at a specific object or condition.

Example:

```hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr = "not-a-cidr"
  }

  expect_failures = [
    var.vpc_cidr
  ]
}
```

This is useful for testing variable validation. It can be used for objects capable of producing failures supported by Terraform test, such as check, precondition, or postcondition. Tests must specify the exact expected failure so an unrelated error does not falsely make the test pass.

## 6. Mock Providers for Testing Without Creating Real Infrastructure

Terraform 1.7.0 added provider mocking in Terraform tests. A mock provider allows tests to use simulated responses instead of calling the real provider, making it well suited for module unit tests.

Example:

```hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id = "vpc-00000000000000000"
    }
  }
}

run "network_plan_has_expected_cidr" {
  command = plan

  variables {
    vpc_cidr = "10.50.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.50.0.0/16"
    error_message = "VPC CIDR must match the input."
  }
}
```

A mock provider can supply default values for required resource attributes. This makes it possible to test expressions, module wiring, and outputs without cloud credentials or creating resources.

### 6.1. When Is a Mock Provider Appropriate?

Mock providers are appropriate for verifying:

- Inputs are passed correctly to resources.
- Locals and expressions produce expected values.
- Outputs accurately reflect resource attributes.
- Modules create the expected number and addresses of resources for given inputs.
- Validation, preconditions, and postconditions.
- Configuration logic branches without requiring cloud APIs.

### 6.2. Limitations of Mock Providers

Mock providers do not verify that:

- The real cloud API accepts the configuration.
- IAM credentials have sufficient permissions.
- Actual resources can be created successfully.
- Network routes, DNS, firewalls, or service endpoints work.
- Real-world provider behavior matches mock responses completely.
- Cloud policies or external services do not interfere after apply.

Do not use mock tests as the sole evidence for high-impact modules. For critical changes, combine mock tests with plan and integration tests in an isolated environment.

## 7. Testing Plans and Intended Terraform Actions

The plan is a critical checkpoint before apply. It lets you review Terraform's intended actions after combining HCL, state, provider refresh, and the dependency graph.

### 7.1. Generating a Reviewable Plan

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Review:

- Which resources will be created?
- Which resources will be updated in place?
- Which resources will be destroyed or replaced?
- Are there changes to IAM, networking, firewalls, encryption, or public access?
- Are any resources changing due to a module upgrade or provider schema change?
- Have any outputs or dependencies changed?
- Are any actions outside the scope of the pull request?

Plans can contain sensitive values. Do not commit plan artifacts to the repository or print them in public logs. Store and share them in a CI system with access controls.

### 7.2. Distinguishing Valid from Unintended Changes

Do not check only the action counts. A plan with a single replacement can still be riskier than a plan with many metadata updates.

Also inspect:

- The `-/+` marker indicating replacement.
- Resources holding critical data or dependencies.
- Changes to network paths or security boundaries.
- Changes to state addresses and resource identities.
- Providers or modules that may cause side effects.
- Downstream resources affected in the graph.

Policy-as-code can be used to block certain disallowed actions, such as public storage or replacement of resources marked critical. Policies must understand plan data and be tested independently.

### 7.3. Notes on Exit Codes

When using `terraform plan -detailed-exitcode` in CI:

| Exit code | Meaning |
|---|---|
| `0` | Plan succeeded, no changes |
| `1` | Error generating plan |
| `2` | Plan succeeded with changes |

Exit code `2` is not inherently an error. Pipelines must handle it according to job intent: a drift detection job may treat `2` as a signal needing review; a deployment job may proceed to an approval step after the plan is evaluated.

## 8. Integration Testing on Isolated Infrastructure

Integration tests verify that real components can work together. This step is necessary when a mock provider cannot verify APIs, IAM, networking, or service behavior.

For example, a network module might create:

- A VPC.
- Public and private subnets.
- Route tables and associations.
- A NAT gateway or appropriate network path.
- Security groups.
- Outputs consumed by a compute module.

An integration test can deploy the module into a dedicated test account/project or temporary environment, then verify the resources and connectivity.

### 8.1. Designing the Test Environment

The environment needs:

- A dedicated account, subscription, or project for testing.
- Credentials with least-privilege permissions needed.
- A separate backend/state or explicit state isolation mechanism.
- Unique naming prefixes per run or pull request.
- Quotas and cost limits.
- Network isolation and appropriate policies.
- Time-to-live and cleanup mechanisms.

Do not rely on separate workspaces as the sole proof of isolation. Workspaces can still share the same account, quotas, backend, and API permission scope. For impactful tests, prefer a separate test account/project or isolated test stack.

### 8.2. Running Apply Tests and Cleanup

Native Terraform tests support runs with `command = apply`. This case actually creates infrastructure in the environment targeted by the provider.

Example:

```hcl
run "creates_test_network" {
  command = apply

  variables {
    vpc_cidr = "10.60.0.0/16"
    name     = "terraform-test-network"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "Created VPC must have the expected CIDR."
  }
}
```

Terraform test manages the lifecycle of resources created by tests and attempts to destroy them upon completion. If cleanup fails, resources may remain and incur costs. Therefore:

- Only run apply tests in an isolated environment.
- Never point tests at a production backend or production account.
- Use naming conventions and identifying test tags.
- Verify cleanup results after each run.
- Maintain a process to find and clean up orphaned resources if tests are interrupted.
- Do not assume all actions outside the test are automatically cleaned up by Terraform test.

### 8.3. Testing Interactions Between Modules

Suppose a compute module receives subnet IDs from a network module. The integration test needs to confirm:

- Subnet IDs are passed correctly.
- Instances or services attach to the intended subnets.
- Security groups allow the required traffic flows.
- DNS and routing work.
- Outputs from the network module are compatible with inputs of the compute module.
- Destroying the test stack leaves no dangling dependencies or orphaned resources.

Tests should verify behavior meaningful to infrastructure consumers rather than merely checking that resources exist.

## 9. Acceptance Testing and Post-Deployment Checks

Acceptance tests verify whether deployed infrastructure meets operational criteria.

For an internal service, for example:

- DNS resolves to the expected endpoint.
- TLS certificates are valid.
- Health check endpoints return the expected status.
- Workloads can connect to the database.
- Security groups or firewalls allow only the necessary traffic.
- Logging and monitoring emit data.
- Backup policies and retention are applied.
- IAM roles have the exact required permissions and no excess privileges.

Acceptance tests can be implemented using application test scripts, health checks, API probes, or dedicated tools. Results must be linked to the commit, plan, and deployment run for traceability on failure.

Do not treat a single HTTP 200 as sufficient proof for an entire stack. Define clear criteria, timeouts, retries, and ways to distinguish application errors from infrastructure errors.

## 10. Testing Changes That Can Break State or Resource Lifecycle

Some changes may be valid HCL yet dangerous to existing resources.

Cases requiring thorough testing:

- Renaming a resource or module path that changes the Terraform address.
- Switching `count` to `for_each` or changing instance keys.
- Changing immutable arguments that cause resource replacement.
- Changing backends or workspace mappings.
- Upgrading a provider that changes schemas or behavior.
- Upgrading a module that alters the resource graph.
- Changing encryption keys, database storage, or network identities.

For these cases, verify the migration plan, `moved` blocks / state operations, and dependencies before applying. Test in a representative environment to confirm resources are retained or replaced as intended.

If a resource holds data, verify backup/restore and recovery capability before running tests that destroy or replace it.

## 11. Organizing Tests in CI/CD

A pipeline can be divided into stages:

```mermaid
flowchart TD
    A["Pull request"]
    B["Format and validate"]
    C["Static analysis and security scan"]
    D["Module tests with mock provider"]
    E["Plan and policy review"]
    F["Approval"]
    G["Integration test in isolated environment"]
    H["Acceptance checks"]
    I["Release or deploy"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Not every repository needs to run integration tests on every pull request. Static and mock tests can run frequently, while integration/acceptance tests run on change labels, on a schedule, or before module release.

### 11.1. Example Basic Check Command Sequence

```shell
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
tflint
terraform test
```

External tools such as TFLint must be installed and configured separately in the runner. If using a security scanner, add an appropriate stage and pin the tool and rule set versions.

Plan and integration tests require separate environments, credentials, and backends; they should not run with broad production credentials during source-check stages.

### 11.2. Splitting Pipelines by Change Type

| Change type | Minimum checks | Additional checks |
|---|---|---|
| Documentation/comments only | Markdown/source diff | No apply test needed |
| Locals or expressions | fmt, validate, module tests | Plan if resources are affected |
| Input/output contract | fmt, validate, positive/negative tests | Test callers/consumers |
| Provider/module version | init with lock file, validate, test, plan | Integration test if behavior changes |
| IAM/network/storage/database | static/security scan, test, plan review | Integration and acceptance tests |
| State/backend/address | validate, migration review, plan | Test migration in a separate state/environment |

### 11.3. Managing Concurrency and State

If multiple jobs operate on the same backend or workspace, prevent concurrent state writes. Terraform state locking is only as effective as the backend supports and does not replace environment isolation.

Operational rules:

- Use a dedicated state/backend for test stacks.
- Avoid two apply tests sharing the same workspace.
- Set appropriate lock timeouts if supported by the backend.
- Never use production state for unit or integration tests.
- Clean up test state and resources per run or via a traceable process.
- Do not run parallel applies targeting the same resource scope.

## 12. Measuring Test Quality and Handling Failures

Test count does not fully reflect quality. Evaluate whether tests cover key risks and catch bugs before deployment.

Useful metrics:

- Percentage of critical modules with tests.
- Number of input validations tested for both valid and invalid cases.
- Number of resources covered by plan assertions or policy checks.
- Integration test cleanup success rate.
- Number of defects caught by tests before apply.
- Pipeline execution time by layer.
- False positive rate of static/security scanners.
- Number of drifts or incidents occurring after release.

When a test fails, classify it before fixing:

1. **Configuration error:** invalid HCL, type, reference, or provider requirement.
2. **Contract error:** input/output or validation does not match expectations.
3. **Plan error:** inappropriate resource action or unexpected replacement.
4. **Environment error:** credentials, quota, API limits, networking, or external dependencies.
5. **Test error:** mock does not reflect provider behavior, wrong assertion, or incomplete cleanup.

Do not skip a test just because a previous run failed due to environment issues. Record the root cause, evidence, and controlled re-run procedure.

## 13. Common Mistakes When Designing a Test Strategy

| Symptom | Root cause | Improvement |
|---|---|---|
| Validate passes but apply fails | Validate does not call cloud APIs to verify permissions or runtime behavior | Add appropriate plan and integration tests |
| Unit tests require cloud credentials | Tests are using a real provider | Use a mock provider for module logic |
| Mock tests pass but real resources fail | Mocks do not fully simulate API/provider behavior | Add integration tests in an isolated environment |
| Plan has replacements yet CI passes | Checking only exit code or validate | Review plan actions and enforce policy gates |
| Integration tests leave resources behind | Cleanup failed or test was interrupted | Verify cleanup, tag resources, and maintain an orphan cleanup process |
| Multiple tests conflict on state | Shared backend/workspace | Isolate state and coordinate concurrency |
| Scanner produces too many alerts | Inappropriate rules or lack of severity classification | Tune rules with review and manage exceptions |
| Tests only check resource existence | Assertions do not verify behavior | Verify outputs, connectivity, policies, and health |
| Module change breaks callers | Consumer contracts are not tested | Add tests for module callers and outputs |
| Apply tests incur unexpected costs | Using expensive accounts or resources | Limit scope, quotas, TTL, and cleanup |

## 14. Step-by-Step Process for Building a Testing Strategy

You can roll this out in sequence:

1. **Inventory critical modules and resources:** classify by environment, owner, data, and blast radius.
2. **Define contracts:** document inputs, outputs, validations, invariants, and required behaviors.
3. **Select test layers:** decide which parts need static, mock, plan, integration, or acceptance tests.
4. **Create test fixtures:** prepare representative inputs, boundary inputs, and failure cases.
5. **Write module tests:** use `terraform test` and mock providers for logic testable without cloud access.
6. **Set up static/security checks:** pin tools, rule sets, and exception handling.
7. **Create plan gates:** store plans safely, classify updates/replacements/deletes, and review policies.
8. **Create dedicated integration environments:** account/project, backend, credentials, naming, and cleanup.
9. **Write acceptance checks:** verify service behavior, networking, IAM, logging, and backups.
10. **Integrate with CI/CD:** configure stages and approvals based on risk level.
11. **Track quality:** measure pre-apply defects caught, runtimes, and cleanup success.
12. **Update tests as things change:** whenever module contracts, providers, or service behaviors change.

## Checklist

- [ ] Modules/resources classified by risk level and environment.
- [ ] Module inputs, outputs, and invariants defined.
- [ ] `terraform fmt -check -recursive` running in CI.
- [ ] `terraform init -backend=false -lockfile=readonly` using locked dependencies.
- [ ] `terraform validate` passing.
- [ ] Static analysis and security scans have managed rule sets.
- [ ] Module tests cover both valid and invalid inputs.
- [ ] Mock providers used for tests that do not require cloud APIs.
- [ ] Tests have clear assertions and explicitly declared expected failures.
- [ ] Plans reviewed for resource actions and dependencies.
- [ ] Replacements, deletions, and security boundary changes have appropriate approvals.
- [ ] Integration tests use isolated accounts/projects and states.
- [ ] Apply tests have cleanup mechanisms and orphan resource checks.
- [ ] Acceptance tests verify behavior meaningful to users.
- [ ] CI manages concurrency, credentials, plans, and state safely.
- [ ] Test results are linked to commits and deployment runs.
- [ ] Tests are updated when providers, module contracts, or lifecycles change.

## References

- [Terraform CLI: test](https://developer.hashicorp.com/terraform/cli/commands/test)
- [Terraform Language: Tests](https://developer.hashicorp.com/terraform/language/tests)
- [Terraform Language: Mock Providers](https://developer.hashicorp.com/terraform/language/tests/mocking)
- [Terraform CLI: validate](https://developer.hashicorp.com/terraform/cli/commands/validate)
- [Terraform CLI: fmt](https://developer.hashicorp.com/terraform/cli/commands/fmt)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [TFLint documentation](https://github.com/terraform-linters/tflint)
- [Checkov documentation](https://www.checkov.io/)
