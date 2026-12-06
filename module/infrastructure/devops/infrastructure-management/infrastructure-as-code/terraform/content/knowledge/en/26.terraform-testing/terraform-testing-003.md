# Distinguishing Plan Tests from Apply Tests That Create Resources

## 1. Why Distinguish Between the Two Test Types?

Terraform can verify configurations at multiple levels. `terraform fmt` standardizes HCL, `terraform validate` checks configuration structure, and `terraform plan` shows what Terraform intends to change. For automated testing, Terraform provides the `terraform test` command with `run` blocks to configure inputs and assertions.

Within a test run, there are two main execution modes:

- **Plan test:** Terraform builds a plan and evaluates expected outcomes without applying infrastructure changes.
- **Apply test:** Terraform executes an apply to verify behavior after the provider creates or updates resources.

The two test types answer different questions. Plan tests are suited for checking configuration logic, inputs, conditions, and values known prior to deployment. Apply tests are suited for verifying attributes that only appear after a provider performs a real operation, or for testing integration with platform APIs.

An apply test can create real cloud resources, incur costs, and require corresponding access permissions. Therefore, you must explicitly choose the mode for each test run, prepare a dedicated environment, and control cleanup.

## 2. Comparison Table: Plan Tests vs. Apply Tests

| Criterion | Plan test | Apply test |
|---|---|---|
| Run command | `command = plan` | `command = apply` |
| Makes cloud changes | Does not apply proposed changes | Can create/update real resources |
| Verifiable values | Configuration and values known during plan | Also includes values produced after provider execution |
| Execution time | Usually faster | Usually slower |
| Cloud credentials | May be required if using a real provider to read APIs | Requires create/update permissions and usually delete permissions for cleanup |
| Cloud cost | Does not create new resources, though API or data source calls may incur charges | Can incur resource, API, and data charges |
| Best suited for | Checking inputs, configuration, resource arguments, guardrails | Checking deployment results, computed attributes, real integration |
| Risk | Lower, though not zero | Higher; requires sandbox and cleanup |

Key point: a plan test does not mean the provider is never called. Terraform may still need the provider to read data sources, refresh state, or compute the plan. A plan test simply does not apply the proposed changes.

Apply tests can verify more behaviors, but they also require appropriate environments, credentials, quotas, and cleanup mechanisms.

## 3. The Terraform Test Framework and File Structure

Terraform includes the `terraform test` command to run test files with extensions:

- `.tftest.hcl`
- `.tftest.json`

A common structure:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    ├── plan.tftest.hcl
    ├── apply.tftest.hcl
    └── validation.tftest.hcl
~~~

Terraform discovers test files in the configured test locations, typically the current directory and the default `tests/` directory. Files can be organized by check type or by module component.

A test file may contain:

- Provider or mock provider declarations for testing.
- `variables` blocks supplying inputs.
- One or more `run` blocks.
- Assertions verifying expected conditions.
- `expect_failures` to confirm a test run fails as expected.

Simple scaffold example:

~~~hcl
run "plan_for_development" {
  command = plan

  variables {
    environment   = "dev"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Instance must use type t3.small in dev tests."
  }
}
~~~

A `run` block defines an execution and its associated assertions. The `command` field selects plan or apply for that run.

## 4. Explicitly Choosing command for Each Run

A test run can use:

~~~hcl
command = plan
~~~

or:

~~~hcl
command = apply
~~~

Terraform test defaults to apply if `command` is omitted. Because apply can create real resources, explicitly declare `command` in every run so reviewers know exactly what the test will do.

Example of a test file containing only plan tests:

~~~hcl
run "check_default_configuration" {
  command = plan

  assert {
    condition     = var.environment == "test"
    error_message = "Test must run with environment=test."
  }
}
~~~

A test file can contain multiple runs with different purposes. Read the entire test file and check the `command` of each run before running `terraform test`.

Do not rely on a filename like `plan.tftest.hcl` to conclude that a file creates no resources. The `command` inside each run determines its behavior.

## 5. What Do Plan Tests Verify?

Plan tests are well suited for checking attributes Terraform can determine before apply:

- Input values are passed correctly.
- Resource arguments reflect the desired configuration.
- Tags, labels, names, and metadata are constructed properly.
- Validation rules and preconditions work.
- The module picks the right resource options per environment.
- Outputs or expressions with known values evaluate as expected.
- Configuration produces no unintended changes within what plan can determine.

For example, a module taking instance type as input:

~~~hcl
variable "instance_type" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

Plan test:

~~~hcl
run "uses_requested_instance_type" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Resource must use instance_type from input."
  }
}
~~~

The assertion verifies the resource's configured value in the plan. The test does not need to launch a real EC2 instance to prove Terraform assigned the argument properly.

Plan tests work especially well for modules with many configuration branches by environment, size, tags, subnets, or feature flags.

## 6. Limitations of Plan Tests

Plan tests cannot verify anything that only exists after the provider runs apply.

For example, the following attributes are typically known only after resource creation:

- Cloud-assigned IDs.
- Dynamically allocated public IPs or endpoints.
- Load balancer DNS names.
- States or computed attributes returned by the API after create/update.
- Actual reachability of a service after deployment.

During plan, these values may be `unknown`. An assertion comparing an unknown value to an expected value does not prove the final outcome.

Plan tests also do not fully verify API behavior. They may produce a valid plan while apply still fails due to quotas, IAM permissions, API throttling, region limits, or a runtime condition.

When writing assertions, favor attributes known at plan time. If you must verify computed attributes or real cloud behavior, use a controlled apply test.

## 7. What Do Apply Tests Verify?

Apply tests execute the planned changes and inspect the outcome after provider execution.

Appropriate use cases:

- Resources are created successfully.
- Providers return IDs or endpoints.
- Outputs contain actual values.
- Relationships between resources are deployed properly.
- A post-deployment data source can read a newly created resource.
- Module and provider integration works in a test environment.
- A postcondition is satisfied after the operation.

Example:

~~~hcl
run "creates_web_instance" {
  command = apply

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.id != ""
    error_message = "Provider must return an ID after creating the EC2 instance."
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Created instance must have the expected instance type."
  }
}
~~~

When using a real provider, this run can create an EC2 instance in the configured cloud account. The AMI must exist in the region, credentials must have the required permissions, and the account must have available quota.

Do not use illustrative example IDs in a real environment without verifying the corresponding AMI.

## 8. Apply Tests Are Not Just Slower Plan Tests

Plan and apply differ in both data and impact:

- Plan evaluates configuration, reads required data, and projects changes.
- Apply executes create/update/delete operations according to the plan.
- Apply receives computed attributes unknown during plan.
- Apply can hit API, quota, permission, or runtime errors that plan did not detect.
- Apply tests require cleanup of created resources and handling of cleanup failures.

An apply test can catch real integration bugs, but it does not replace load testing, security testing, application testing, or recovery drills.

Reserve apply tests for questions plan tests cannot answer. There is no need to provision real infrastructure just to verify an input string or a tag.

## 9. Example Plan Test File

Suppose a module deploys EC2 and takes `environment`, `instance_type`, and `ami_id`.

File `tests/plan.tftest.hcl`:

~~~hcl
run "development_uses_small_instance" {
  command = plan

  variables {
    environment   = "dev"
    instance_type = "t3.small"
    ami_id        = "ami-0123456789abcdef0"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Development must use t3.small."
  }

  assert {
    condition     = aws_instance.web.tags["Environment"] == "dev"
    error_message = "Environment tag must be dev."
  }
}

run "production_uses_approved_instance" {
  command = plan

  variables {
    environment   = "prod"
    instance_type = "t3.large"
    ami_id        = "ami-0123456789abcdef0"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.large"
    error_message = "Production must use the selected instance type."
  }
}
~~~

The two runs test two different input sets. Terraform creates the plans and evaluates assertions without applying resource changes.

If the module includes validation for `environment` or `instance_type`, plan tests can also verify valid inputs and expected invalid cases.

## 10. Testing Invalid Inputs with expect_failures

A good test suite does not only verify success cases. It also verifies that guardrails reject bad inputs.

Example variable:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
~~~

Test expecting validation failure:

~~~hcl
run "rejects_unknown_environment" {
  command = plan

  variables {
    environment = "sandbox"
  }

  expect_failures = [
    var.environment
  ]
}
~~~

`expect_failures` lets a test specify objects or conditions expected to fail. If the run does not produce the declared failure, the test fails.

Use the exact address of the variable, resource, output, or check depending on condition type and Terraform version. Do not use `expect_failures` to hide an unrelated error; the test must pinpoint the expected failure cause.

## 11. Apply Tests Can Verify Computed Attributes

Suppose a module creates a load balancer. The DNS name is only returned by the provider after creation.

~~~hcl
run "creates_load_balancer" {
  command = apply

  variables {
    name = "test-application"
  }

  assert {
    condition     = aws_lb.application.dns_name != ""
    error_message = "Load balancer must have a DNS name after creation."
  }
}
~~~

This assertion requires apply because the DNS name may be unknown during plan.

Apply tests should limit resource counts and use test-identifying names/tags. For expensive or slow-provisioning resources, consider testing in an ephemeral environment with bounded budget and lifetime.

## 12. Mock Providers: Testing Apply Without Creating Real Infrastructure

Terraform 1.7 and later support mock providers in Terraform test. A mock provider simulates a provider so tests can exercise multiple configuration paths without calling real cloud APIs.

Example:

~~~hcl
mock_provider "aws" {}

run "plans_web_instance" {
  command = plan

  variables {
    ami_id        = "ami-test"
    instance_type = "t3.small"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Instance type must be passed accurately."
  }
}
~~~

A mock provider supplies simulated behavior and values for required attributes. It is useful for fast testing and reduces dependence on credentials, quotas, or networking.

A mock provider can be used in an apply test to exercise Terraform's apply flow and assert on simulated values. However, that is not proof that the real provider can create resources in the cloud.

Distinguish between:

- **Mocked apply:** Terraform runs the apply command against a simulated provider; no real cloud resources are created.
- **Real apply:** Terraform calls the real provider and can create/update real resources.

Mock tests verify configuration and how Terraform orchestrates operations. Integration tests with real providers verify actual interaction with APIs.

## 13. When Should You Use a Mock Provider?

Mock providers are appropriate when you want to:

- Test many input sets quickly in CI.
- Verify resource arguments and module logic.
- Test outputs based on simulated data.
- Test conditional branches without creating cloud resources.
- Reduce reliance on credentials or external services.
- Test error cases or specific return values.

Mock providers do not replace:

- Checking real provider schema and behavior in every scenario.
- Verifying IAM permissions or credentials.
- Verifying API endpoints, quotas, and region limits.
- Testing real resource lifecycles.
- Cloud integration tests or acceptance tests.

If mocks mirror the test's own assumptions too closely, tests may end up verifying only the simulated data the team wrote. Keep targeted real integration tests for high-risk modules.

## 14. Test Files, State, and Isolation

Terraform test manages dedicated state for test execution, separate from the team's normal deployment state. This prevents tests from writing directly to the root module's production state.

However, state isolation does not automatically isolate cloud resources. If an apply test uses a real provider, resources are still created in the account/project/region targeted by the credentials.

Therefore:

- Use a dedicated test account or project.
- Never point tests at a production workspace.
- Do not reuse fixed resource names that can collide across runs.
- Use a unique prefix, suffix, or identifier per test run.
- Do not let tests depend on other users' data.
- Define how state is shared across runs if a test needs to verify a sequence of operations.
- Check documentation for your Terraform version before relying on test framework state semantics.

Test files should be independent and repeatable. If one test depends on resources created by another test, make the relationship and state behavior explicit rather than relying on implicit execution order.

## 15. Cleanup After Apply Tests

Terraform test attempts to clean up resources created by apply tests when testing completes. However, cleanup can fail because:

- Credentials lack delete permission.
- Resources have deletion protection.
- Resources depend on services that are not ready.
- API timeouts or throttling occur.
- The provider encounters an error during destroy.
- Resources were modified out-of-band during the test.
- A resource was created, but the provider failed to record full state due to an error.

Therefore, never assume every apply test is guaranteed to leave zero resources behind.

Risk-reduction measures:

1. Use a sandbox account/project.
2. Grant create/read/update/delete permissions scoped to testing.
3. Apply identifying tags such as `ManagedBy=TerraformTest`.
4. Limit expensive or long-lived resources.
5. Monitor cleanup logs.
6. Maintain a process to find and remove leftover resources.
7. Review post-test costs when running frequently.

Do not grant broad production permissions just so a test can clean up after itself. If a resource requires special permissions, evaluate scope and credential issuance beforehand.

## 16. Credentials and Permissions When Running Apply Tests

Plan tests using real providers may still need credentials to read data sources or refresh state. Apply tests with real providers require permissions to perform configured operations.

An apply test may require permissions to:

- Create resources.
- Read resources and data sources.
- Attach policies, roles, or security groups.
- Update attributes.
- Delete resources during cleanup.
- Read status to verify outcomes.

Apply least privilege and scope credentials to the sandbox. Never embed access keys or secrets in test files. Use runner credentials, workload identity, or a secret manager per organizational policy.

If tests use a mock provider, no cloud credentials are needed for mocked operations, though you must still control any real providers/data sources present in the configuration.

## 17. Cost, Quotas, and Execution Time

Apply tests can consume real resources. Some services bill by the hour, request, storage, traffic, or operation count. A seemingly small test can create load balancers, NAT gateways, databases, or clusters at significant cost.

Before adding apply tests to CI:

- Estimate cost per run.
- Pick small resource types and short lifetimes.
- Avoid creating expensive resources on every pull request.
- Use scheduled runs or dedicated pipelines for integration tests where appropriate.
- Check quotas and rate limits.
- Limit concurrent tests in the same account/region.
- Track leftover resources and costs by tag.

Avoid running real apply tests on every commit if time, cost, and quotas do not warrant it. Run plan/mock tests frequently and integration apply tests on a schedule, upon merge, or before release.

## 18. Comparing the Test Framework with Other Terraform Commands

| Tool | Purpose | Automatically applies? |
|---|---|---|
| `terraform fmt` | Format HCL | No |
| `terraform validate` | Validate configuration structure | No |
| `terraform plan` | Preview intended changes | No |
| `terraform apply` | Execute approved changes | Yes |
| `terraform test` with `command = plan` | Run tests and assertions on plan | Does not apply |
| `terraform test` with `command = apply` | Run tests and assertions after apply | Can create/update real resources |
| Terraform test with mock provider | Test using simulated provider | Can run apply in simulated mode without creating real cloud resources via the mocked provider |

`terraform validate` does not replace tests. Validate does not execute run blocks and does not evaluate the assertions your team wrote.

`terraform plan` does not replace the test framework on its own. Plan shows changes, whereas the test framework lets you run multiple scenarios with inputs and assertions defined in test files.

## 19. Choosing Plan or Apply for Each Goal

| Verification goal | Appropriate approach |
|---|---|
| Inputs are passed properly to resources | Plan test |
| Tags and naming conventions | Plan test |
| Variable validation rejects invalid values | Plan test with `expect_failures` |
| Preconditions block invalid configurations | Plan test |
| Module picks the right branch by environment | Plan test |
| ID or endpoint values after creation | Apply test |
| Real provider creates resources successfully | Apply integration test |
| Runtime relationships between resources | Apply test or integration test |
| Configuration logic across many fast scenarios | Plan test or mock provider |
| Real cloud APIs, IAM, and quotas | Apply test in sandbox |
| Testing return data from simulated provider | Mock provider test |

You do not need to pick only one test type for an entire module. A balanced suite typically has many plan tests and a focused set of apply tests covering high-risk integration behaviors.

## 20. Example Combining Plan Tests and Apply Tests

Suppose a module creates an EC2 instance. Tests can be split into two files.

`tests/plan.tftest.hcl`:

~~~hcl
run "checks_instance_configuration" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    environment   = "test"
  }

  assert {
    condition     = aws_instance.web.instance_type == "t3.small"
    error_message = "Plan must configure instance type t3.small."
  }

  assert {
    condition     = aws_instance.web.tags["Environment"] == "test"
    error_message = "Plan must attach Environment=test tag."
  }
}
~~~

`tests/apply.tftest.hcl`:

~~~hcl
run "creates_instance_and_returns_id" {
  command = apply

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    environment   = "test"
  }

  assert {
    condition     = aws_instance.web.id != ""
    error_message = "Apply must create the instance and receive an ID."
  }
}
~~~

The first file verifies the configuration plan. The second verifies the real provider creates the resource and returns an ID. The apply test requires a valid AMI, sandbox credentials, and cleanup capability.

To reduce costs, use a mock provider for most logic and keep only a few real apply integration tests for critical behaviors.

## 21. Organizing Layered Tests in CI/CD

A pipeline can be layered:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["terraform fmt -check"]
    B --> C["terraform init"]
    C --> D["terraform validate"]
    D --> E["Plan tests / mock tests"]
    E --> F["Configuration review"]
    F --> G{"Real integration check needed?"}
    G -->|No| H["Merge per policy"]
    G -->|Yes| I["Apply tests in sandbox"]
    I --> J["Verify and clean up"]
    J --> K["Record results"]
    K --> H
~~~

Suggested policy:

- Every pull request runs format, validate, and plan/mock tests.
- Changes to critical modules run apply integration tests in a sandbox.
- Pre-release runs compatibility matrices and required integration tests.
- Production deployment still goes through separate plan review and approval.

Never treat a passing apply test as automatic authorization to apply to production. Sandbox tests and production deployments are separate activities with different permission scopes and goals.

## 22. Notes on Using Terraform Test in CI

Several practices keep pipelines reliable:

- Specify the Terraform CLI version explicitly.
- Lock provider versions with `.terraform.lock.hcl`.
- Install dependencies before running tests as required by the pipeline.
- Never share production credentials with ordinary test runners.
- Limit concurrency if tests create resources with shared names or quotas.
- Retain enough logs to identify which run failed.
- Do not print secrets or sensitive state to public artifacts.
- Distinguish assertion failures from provider/API failures.
- Capture cleanup diagnostics if an apply test fails.
- Use targeted retries for transient errors, never blind retries on configuration errors.

You can run:

~~~bash
terraform test
~~~

For more detail:

~~~bash
terraform test -verbose
~~~

Check the help output of your exact installed Terraform version to confirm supported CI options.

## 23. Reading and Handling Test Results

When a run fails, classify the error layer:

1. **Test configuration error:** syntax or reference error in the test file.
2. **Assertion failure:** configuration or result fails a test condition.
3. **Expected failure mismatch:** run did not fail as declared in `expect_failures` or failed on a different object.
4. **Provider error:** provider failed to read/create/update a resource.
5. **Credential/permission error:** runner lacks permissions or authentication failed.
6. **Quota/API error:** platform rejected due to quota, throttling, or service limits.
7. **Cleanup failure:** resource was created but could not be deleted after the test.

Do not alter assertions to make a test pass without understanding the cause. If the real provider returns an unexpected value, inspect the configuration and environment. If cleanup fails, identify remaining resources and follow sandbox cleanup procedures.

## 24. Common Anti-Patterns

| Anti-pattern | Problem | Improvement |
|---|---|---|
| Omitting `command` | Run may default to apply | Explicitly declare plan or apply in every run |
| Using apply to test every input | Slow and may create resources | Use plan/mock tests for configuration logic |
| Assuming plan tests never call providers | May still read data sources/refresh | Review providers and data sources in the configuration |
| Running apply tests in production | Can create, modify, or delete real resources | Use a dedicated sandbox |
| Omitting cleanup permissions | Test resources may be left behind | Design delete permissions and cleanup workflows |
| Assuming cleanup always succeeds | Can incur prolonged costs | Track cleanup and scan for leftover test resources |
| Mocking everything and calling it integration testing | Does not verify real APIs | Keep selected apply tests with real providers |
| Running unlimited parallel apply tests | Name, quota, and rate limit collisions | Limit concurrency and use unique names |
| Assertions on unknown values during plan | Condition cannot be verified | Move check to apply or redesign assertion |
| Mixing tests with production deployments | Hard to separate permissions and intent | Separate sandbox test and deploy pipelines |

## 25. Pre-Run Test Checklist

**For plan tests**

- Does every run declare `command = plan`?
- Do inputs reflect the scenarios that need testing?
- Do assertions rely on values known at plan time?
- Do providers/data sources require credentials or network access?
- Are both valid and invalid cases tested?

**For apply tests**

- Does every run declare `command = apply`?
- Is a separate sandbox/project being used?
- Do credentials have the required create/read/update and cleanup permissions?
- Do resources carry significant cost, quota, or provisioning time?
- Do names and tags clearly identify test resources?
- Are cleanup verification and leftover resource handling in place?

**For CI/CD**

- Are Terraform CLI and provider versions controlled?
- Are mock tests and integration tests separated into layers?
- Is concurrency appropriate for quotas and shared resources?
- Are logs informative without leaking secrets?
- Are test results stored and distinguishable per run?

## 26. Takeaways

Plan tests use `command = plan` to evaluate configuration and assertions on values Terraform knows during planning. They do not apply changes, though they may still call providers to read data or refresh. Apply tests use `command = apply` to verify outcomes after provider execution; with real providers, tests can create cloud resources and incur costs.

Terraform test defaults to apply if a run omits `command`, so declare `command` explicitly in each run. Mock providers let you test configuration flows without creating real cloud resources via mocked providers, but they do not replace integration tests. Apply tests require sandboxes, least-privilege credentials, quotas, cleanup, and monitoring for leftover resources. A strong strategy runs plan/mock tests frequently and selective apply integration tests for behaviors verifiable only through real deployment.
