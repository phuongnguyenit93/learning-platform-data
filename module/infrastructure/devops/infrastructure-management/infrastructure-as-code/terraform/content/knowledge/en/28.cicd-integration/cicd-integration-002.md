# Running fmt, validate, and Tests Before Generating a Plan

A Terraform change should be checked through multiple layers before generating a deployment plan. Consistent HCL formatting makes diffs easier for reviewers to read; validation catches structural and reference errors; tests verify configuration behavior against defined scenarios. Only after these steps does the team generate a plan against the target backend and environment to see what Terraform intends to change.

Each verification step has a distinct goal and impact level. `terraform fmt -check` only checks formatting. `terraform validate` checks configuration and provider schemas after dependencies are initialized. `terraform test` runs test cases, which may only plan with mock providers or create real infrastructure depending on how the tests are written. `terraform plan` reads state and calls providers to compute changes; it does not replace earlier source code checks.

This lesson covers the execution order of fmt, init, validate, test, and plan; organizing test files, using mock providers, testing variables and outputs, isolating tests that create real infrastructure, handling exit codes in CI, and protecting plan artifacts. The goal is to build a pipeline with early feedback, reproducibility, and clear control over when credentials or infrastructure-modifying permissions are required.

## 1. Why Run Checks Before Generating a Plan?

Terraform configuration is source code describing infrastructure. A small mistake in HCL, data types, module references, or conditions can cause a plan to fail or propose unintended changes. If errors are only caught after generating a plan, the team has already spent time downloading dependencies, accessing the backend, and calling provider APIs.

Pre-plan steps catch errors in layers:

| Step | Goal | Primary Scope |
| --- | --- | --- |
| Format | Standardize HCL presentation | Whitespace, indentation, and layout |
| Init | Install providers, load modules, and prepare working directory | Dependencies and backend depending on mode |
| Validate | Check structure, references, and types against schema | Static validity of configuration |
| Test | Verify behavior against written scenarios | Inputs, outputs, resource graph, and tested behavior |
| Plan | Compute proposed changes on current state/environment | Drift, create/update/replace/destroy |

Format, validate, and test do not prove a change is definitely safe to deploy. They provide supporting evidence for review; the plan still needs to be read and approved according to its impact level.

## 2. Selecting the Right Working Directory

Terraform runs on a root module. A root module is the directory containing the top-level configuration files where the team invokes Terraform commands; child modules are referenced from there.

Before running commands, verify:

- You are in the right root module directory.
- Local modules are referenced via correct paths.
- Variable files and environment configs are selected properly.
- The Terraform CLI version matches project requirements.
- You do not accidentally run commands inside a child module directory if it is not an independent deployment entrypoint.

Example structure:

```text
infrastructure/
  environments/
    production/
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
  modules/
    network/
    compute/
```

In this example, `environments/production` is the root module when deploying production. Directories inside `modules` are child modules called by the root module.

## 3. Controlling the Terraform CLI Version

Declare the supported CLI version constraints in configuration:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

This example sets a minimum of 1.6.0 because the project uses the Terraform test framework. Choose constraints based on the project's actual features; do not copy example versions if the code requires newer capabilities.

CI should install the exact approved version and log it. Developers and runners must use compatible versions to avoid differences in parsers, the test framework, or provider behavior.

`required_version` controls the Terraform CLI, not provider locking. Providers are declared in `required_providers` and specific selections are recorded in `.terraform.lock.hcl`.

## 4. Running terraform fmt in Check Mode

`terraform fmt` standardizes HCL file formatting. In CI, use check mode so the job does not modify files itself and instead reports if the repository is unformatted:

```bash
terraform fmt -check -recursive
```

Options:

- `-check` tells Terraform to check formatting and return a non-zero exit code if any file needs formatting.
- `-recursive` applies the check to subdirectories.

On a development machine, you can auto-format:

```bash
terraform fmt -recursive
```

This command writes changes to files. Inspect the Git diff and commit formatting changes alongside related configuration edits. Do not run auto-formatting inside a review job and skip inspecting modified files.

Formatting does not check logic, IAM permissions, drift, or resource provisioning feasibility. A configuration can be formatted properly and still have behavioral bugs.

## 5. Initializing Dependencies Before Validate

`terraform validate` requires an initialized working directory so Terraform can access modules and provider schemas. In static check jobs, you can initialize without configuring a backend:

```bash
terraform init -backend=false -input=false -lockfile=readonly
```

Meaning:

- `-backend=false` skips remote backend configuration in this job.
- `-input=false` prevents waiting for interactive prompts in CI.
- `-lockfile=readonly` enforces using the provider selections recorded in the lock file without auto-updating it.

The command may still download modules and install providers. Therefore, verify dependency sources/versions and allow access only to approved registries or mirrors. Do not grant production cloud credentials just to download schemas and validate if the project does not need them.

Actual deployment plan jobs must initialize the environment's configured backend after independent checks pass. Do not treat a backend-less validate result as proof that the production backend or state access works.

## 6. Running terraform validate

After init:

```bash
terraform validate
```

Validate checks whether the configuration is syntactically and structurally valid. It can detect:

- Invalid HCL.
- Unsupported blocks or arguments.
- References to nonexistent resources, variables, locals, or outputs.
- Incompatible data types.
- Resource/data source configurations mismatched against installed provider schemas.
- Certain module and expression errors determinable without infrastructure state.

Validate does not create a plan, check drift, or prove cloud APIs will accept changes. It also does not verify whether credentials have deployment permissions or whether real resources exist.

If validate fails, read the message and fix the HCL or dependency issue. Do not proceed to generate a plan just to see if other errors exist within the same deployment pipeline.

## 7. Validate Does Not Replace Plan

Some issues only appear when Terraform knows input values, state, and provider status. For example:

- A resource may require replacement due to an attribute that cannot be updated in place.
- A data source may not find an object in the cloud.
- Credentials may lack API read permissions.
- A resource was deleted outside Terraform.
- Computed values are only known after the provider reads or creates a resource.
- A type-valid expression may still produce an operationally unsuitable configuration.

These scenarios are not fully resolved by static validation. Plan is the next step to compute actions against a specific state and environment.

## 8. Organizing Terraform Test Files

The Terraform test framework uses files ending in `_test.tftest.hcl` or `.tftest.hcl` to declare tests. Test files contain blocks like `run`, `assert`, `variables`, and optionally mock provider configurations.

Example structure:

```text
modules/
  network/
    main.tf
    variables.tf
    outputs.tf
    network_test.tftest.hcl
```

Test files should live near the module under test so maintainers can find them easily. For root modules with multiple environments, organize tests by behavior or configuration group while ensuring tests do not accidentally target the production backend.

The Terraform test framework was introduced in Terraform 1.6.0. If a project uses mock providers, a Terraform version supporting that mocking feature is required; provider mocking was added in Terraform 1.7.0.

## 9. Basic Structure of a run Block

A test file can declare:

```hcl
run "network_has_private_subnets" {
  command = plan

  assert {
    condition     = length(module.network.private_subnet_ids) >= 2
    error_message = "Network requires at least two private subnets."
  }
}
```

`run` names a test scenario. `command = plan` instructs Terraform to generate a plan for the test configuration without applying changes to infrastructure. Inside the run block, assertions check whether results meet expected conditions.

A run block can pass inputs using a `variables` block:

```hcl
run "production_network" {
  command = plan

  variables {
    environment  = "production"
    subnet_count = 2
  }
}
```

This example only illustrates passing values; the root module must declare the corresponding variables and the test needs appropriate assertions to verify the outcome.

## 10. Understanding Differences Between Plan Tests and Apply Tests

Run blocks support two main modes:

- `command = plan` verifies the plan Terraform generates without making remote resource changes.
- `command = apply` executes apply within the test scope and can create real infrastructure if real providers are used.

When `command` is omitted, Terraform test defaults to apply. Therefore, explicitly specify `command` in every run block; use `plan` for checks that do not require infrastructure changes and only use apply tests in isolated testing environments.

Apply tests can incur costs, create resources in cloud accounts, and depend on real permissions. Terraform attempts to clean up resources created during testing once tests finish, but the team must still check for leftover resources when tests fail or cleanup is unsuccessful.

Do not run apply tests on production. Use a test account, dedicated region, identifying naming/tags, proper quotas, and cleanup policies.

## 11. Testing with Mock Providers

Mock providers allow tests to use fake data instead of calling real cloud APIs. This mechanism fits unit testing configuration logic, outputs, conditions, and how resources are declared.

Illustrative example:

```hcl
mock_provider "aws" {}

run "network_output_is_populated" {
  command = plan

  assert {
    condition     = length(module.network.private_subnet_ids) >= 0
    error_message = "Output private_subnet_ids must be a list."
  }
}
```

A mock provider generates dummy data for the provider instead of calling real APIs. In practice, override necessary values so assertions are meaningful; the condition in the example above only illustrates syntax and does not check a useful architectural threshold.

Mocking makes tests fast and less environment-dependent, but does not prove cloud acceptance of resources or that real providers return identical data to mocks. A controlled layer of integration tests is still needed for changes involving APIs/providers.

## 12. Using Overrides to Control Test Data

Terraform test supports override blocks to replace provider data during testing. This lets the team create deterministic scenarios without provisioning real resources.

Illustrative example overriding a data source:

```hcl
mock_provider "aws" {
  override_data {
    target = data.aws_ami.base

    values = {
      id           = "ami-0123456789abcdef0"
      architecture = "x86_64"
    }
  }
}
```

The target address must point to an existing data source in the configuration under test; attribute names and types must conform to the provider schema. Mock data should be concise, clear, and meaningful to the assertions.

Do not treat fake IDs as proof that real resources exist. Mocks only verify configuration logic when receiving defined data.

## 13. Testing Variable Validation

Input variables can contain validation blocks to restrict allowed values. Tests should verify both valid and invalid cases:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}
```

A valid test case can pass `production`; a negative test case can pass `test` and confirm the configuration rejects it. When writing negative tests, clearly specify the expected failure and avoid having the test pass or fail due to an unrelated error.

Validation is evaluated by Terraform during input processing. Static validate does not replace running tests with concrete input sets.

## 14. Testing Outputs and Architectural Rules

Outputs often serve as the interface between modules and root modules or external systems. Tests can verify that outputs exist, are formatted properly, and reflect expected rules.

Example:

```hcl
output "subnet_count" {
  value = length(aws_subnet.private)
}
```

A test can verify minimum subnet counts, non-overlapping CIDRs, or correctly formatted outputs. With mock providers, supply controlled input data so test results are deterministic.

Avoid writing assertions that are always true or checking weak conditions like count greater than or equal to 0 if the real goal requires at least two subnets. Assertions should reflect the criteria the team wants to protect.

## 15. Testing Preconditions, Postconditions, and Checks

Terraform has multiple condition mechanisms:

- Variable validation checks inputs and can block when invalid.
- Preconditions check conditions before the associated operation.
- Postconditions check resource or data source results.
- Check assertions emit warnings when observed conditions fail without blocking plan/apply.

Tests can verify that configurations contain the right conditions and that failing scenarios behave as designed. Do not confuse a check warning with a blocking error. If a security rule must prevent deployment, tests must prove that validation/precondition/policy gates actually block it.

## 16. Running terraform test

Command:

```bash
terraform test
```

Terraform locates test files in the current module and executes run blocks. You can specify paths or filter tests as needed using CLI options supported by your Terraform version.

To view options for the installed version:

```bash
terraform test -help
```

Do not assume a specific test-filtering option exists in every version. Pipelines must pin the CLI and use syntax compatible with the project's version constraints.

When a test fails, read the run block name, assertion, and error message. Determine whether the failure stems from configuration, mock data, provider, API permissions, or test infrastructure.

## 17. Distinguishing Unit Tests, Integration Tests, and Plans

Verification layers serve different purposes:

| Layer | Environment | What It Verifies | Impact |
| --- | --- | --- | --- |
| Format/validate | Local or CI | Formatting and configuration structure | Creates no infrastructure |
| Unit test with mocks | Isolated CI | Input/output logic and config against dummy data | Does not call real cloud APIs for mocked providers |
| Integration test | Test account | Provider/API and behavior with real services | Can create resources and incur costs |
| Plan | Target environment state/backend | Proposed changes and drift | Reads state/API; does not apply resource changes |

A successful plan does not replace unit tests. A passing unit test likewise does not prove a production plan is safe. Each layer answers a different question.

## 18. Controlling Tests That Create Real Infrastructure

If tests use real providers and `apply` run blocks, a dedicated environment must be designed:

- Use a testing account/project/subscription.
- Do not point the backend at production state.
- Use a scoped role and short-lived credentials.
- Apply identifying tags to test resources.
- Set quotas and cost limits.
- Use unique resource names to avoid collisions.
- Define timeouts and cleanup procedures.
- Check for leftover resources after tests finish.

Tests can fail mid-run due to API timeouts, quotas, or dependencies. Do not rely entirely on automatic cleanup to guarantee no billable resources remain.

## 19. Generating a Plan After Pre-Plan Checks Pass

Once required formatting, validation, and tests pass, the deployment job can initialize the real backend and generate a plan:

```bash
terraform init -input=false -lockfile=readonly
terraform plan -input=false -out=tfplan
```

In CI environments, pass variables and backend configuration through the pipeline's secure management mechanisms. Do not commit secrets into tfvars files or command lines.

Plan can refresh resources and invoke data sources. It does not apply infrastructure changes, but can read APIs and produce a plan artifact containing sensitive values. Run plan only after dependencies are verified and the runner has appropriate permissions.

## 20. Using Detailed Exit Codes in CI

Terraform plan supports `-detailed-exitcode` to distinguish results:

| Exit code | Meaning |
| --- | --- |
| 0 | Plan succeeded, no changes to apply |
| 1 | Error generating plan |
| 2 | Plan succeeded and has changes |

Example:

```bash
terraform plan -detailed-exitcode -out=tfplan
```

The pipeline must treat exit code 2 as a valid plan with changes, not a failure. Exit code 1 indicates a failed plan. For PowerShell or other runners, write conditions matching the shell and how the CI tool propagates exit codes.

Do not use plan exit codes to infer that tests passed; tests must be a separate step, and the pipeline should only run plan when preceding mandatory gates succeed.

## 21. Organizing the Pre-Plan Pipeline

A basic pipeline can be split into jobs:

1. Check out a specific commit.
2. Install the exact Terraform CLI version.
3. Run `terraform fmt -check -recursive`.
4. Run `terraform init -backend=false -input=false -lockfile=readonly`.
5. Run `terraform validate`.
6. Run unit tests with mock providers.
7. Run integration tests in a test account if changes require real API verification.
8. Run static scanners and organizational policy checks.
9. Initialize the target environment backend.
10. Run `terraform plan` and save the artifact for review.

Independent jobs can run in parallel if they do not share a working directory or state. Dependent steps like init before validate/test must run sequentially. Do not let the apply job run if any mandatory gate fails.

## 22. Separating Verification Jobs from Deployment Jobs

Format/validate/unit-test jobs should use runners without cloud credentials whenever possible. Plan jobs need appropriate read permissions and backend state access. Apply jobs need write permissions and must require approval.

| Job | Credentials | Backend | Output |
| --- | --- | --- | --- |
| Format | Not needed | None | Reports files needing formatting |
| Validate | Usually no cloud credentials needed | Backend disabled | Reports structural/schema errors |
| Mock unit test | No cloud credentials needed | Isolated test state | Reports logic/config errors |
| Integration test | Scoped test credentials | Test state | Verifies real APIs |
| Plan | Read-only API or minimal read rights and appropriate state read access | Target backend | Plan artifact |
| Apply | Environment-specific deployment role, approved | Target backend | Infrastructure changes |

Some data sources or providers may require broader read permissions than expected; evaluate each real API. Do not assume every plan can run under a generic read-only policy.

## 23. Protecting Plan Artifacts and Test Results

Saved plans can contain sensitive data, including variable values, computed attributes, and state data. Apply these controls:

- Restrict which users and jobs can download plan artifacts.
- Set short retention aligned with review requirements.
- Do not print full state or plans into public logs.
- Transfer artifacts between jobs over protected channels and verify the exact commit.
- Do not apply a plan created from a different commit or state than what was reviewed.
- Delete artifacts per policy after the deployment cycle completes.

Test output can also expose endpoints, IDs, or sensitive data. Do not put secrets in assertion messages. When tests fail, retain enough diagnostic details while masking credentials.

## 24. Avoiding Common Mistakes

**Running validate before init.** Terraform may be missing modules or provider schemas. Initialize the working directory properly before validate.

**Initializing a real backend in a validate-only job.** The job may not need read access to production state. Consider `-backend=false` and credential-less runners.

**Treating fmt as a logic check.** Formatting only standardizes HCL layout; validate, test, and plan verify other aspects.

**Allowing apply tests to run on production.** Apply tests can create and delete real resources. Use a test account and isolated state.

**Treating mock tests as proof real APIs work.** Mocks do not verify permissions, quotas, APIs, or real cloud behavior.

**Assuming a successful validate guarantees a successful plan.** Plan also depends on state, provider APIs, permissions, and actual infrastructure status.

**Treating detailed plan exit code 2 as an error.** It represents a valid plan with changes; the pipeline must classify it separately.

**Letting the pipeline continue after mandatory tests fail.** Mandatory gates must halt before plan/apply if tests fail.

## 25. Pre-Plan Checklist

- [ ] Running inside the right root module and environment.
- [ ] Terraform CLI matches the project-required version.
- [ ] `terraform fmt -check -recursive` passed.
- [ ] Dependency sources and provider lock file have been reviewed.
- [ ] Init uses the right backend mode for verification jobs.
- [ ] `terraform validate` passed.
- [ ] Test files are discovered and executed for the right root module.
- [ ] Unit tests use mock providers when real APIs are unnecessary.
- [ ] Integration tests run only in test accounts/states.
- [ ] Apply tests never target production.
- [ ] CI handles exit codes properly and stops when mandatory gates fail.
- [ ] Plan runs only after pre-plan gates pass.
- [ ] Plan/apply credentials follow least privilege.
- [ ] Plan artifacts and test outputs are protected.
- [ ] Reviewers can link artifacts to the tested commit.

## 26. Self-Check Questions

1. How does `terraform fmt -check -recursive` differ from `terraform fmt -recursive`?
2. Why must init be run before validate?
3. Which job types is `terraform init -backend=false` suitable for?
4. What does validate check, and what does it not check?
5. What suffixes do Terraform test files use, and what is a run block used for?
6. How does `command = plan` differ from `command = apply`?
7. What do mock providers help test, and what do they not prove?
8. Why do apply tests require a separate account and state?
9. What does exit code 2 from `terraform plan -detailed-exitcode` mean?
10. Why must plan artifacts be protected as sensitive data?
11. How should credentials be separated across validate, plan, and apply?
12. What conditions must pass before the pipeline is allowed to generate a plan?

Being able to answer these questions enables learners to design a pre-plan verification chain, distinguish logic testing from real API testing, structure CI under least privilege, and ensure only changes passing required gates reach planning.
