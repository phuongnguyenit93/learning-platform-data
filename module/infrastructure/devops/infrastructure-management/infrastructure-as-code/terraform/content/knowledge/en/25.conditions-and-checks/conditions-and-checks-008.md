# Distinguishing In-Configuration Checks from Integration Tests and Organization Policies

## Objectives

A Terraform configuration can be syntactically valid yet still provision infrastructure for the wrong purpose: production using an unapproved machine type, a bucket missing encryption, a subnet outside the intended network range, or a post-deployment endpoint failing to respond. These risks require multiple layers of checks because each layer answers a different question.

Terraform provides validation for inputs, preconditions and postconditions for conditions tied to resources/data, and `check` blocks to observe operational conditions. Terraform tests and integration tests verify configuration behavior in test environments. Organization policies such as Sentinel, OPA, or CI/CD policy gates enforce rules spanning multiple repositories and teams. Using the right layer surfaces errors at the right moment and avoids mistaking a warning for a deployment-blocking gate.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph, while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. Within the `Conditions and Checks` chapter, this lesson focuses on distinguishing checks inside Terraform configurations from integration testing and organization policies, thereby designing a multi-layered control workflow.

After completing this lesson, you can:

- Choose the right place for conditions: variable validation, precondition, postcondition, or `check` block.
- Explain execution timing and blocking severity of each condition type.
- Distinguish configuration checks from Terraform tests and integration tests on real infrastructure.
- Design Terraform tests for plan and apply in test environments.
- Use policy-as-code to enforce shared rules across plans from multiple teams.
- Distinguish warnings, configuration errors, and mandatory policy gates.
- Combine check layers in CI/CD without duplicating or omitting responsibilities.
- Read check results, identify owners, and handle errors at the right layer.

## Why Are Multiple Layers of Checks Needed?

No single type of check can verify every aspect of infrastructure. For example, an `environment` variable may receive the valid value `prod`, yet the configuration might still create an unencrypted bucket; a resource might be created successfully, yet the application cannot be reached; a plan might be valid, yet violate an organization policy forbidding public IPs.

Check layers typically answer the following questions:

| Layer | Main Question | Scope |
|---|---|---|
| Input validation | Do input values have the right type and domain? | A single variable or set of module inputs |
| Preconditions | Are prerequisites before Terraform performs an operation satisfied? | Resource, data source, or related expression |
| Postconditions | Does the read/created result meet desired conditions? | Resource or data source once results arrive |
| `check` block | Is an operational or observational condition currently true? | An assertion that can emit warnings during plan/apply |
| Terraform test | Does the configuration/module produce expected results across test cases? | One or more runs in a test file |
| Integration test | Do infrastructure and services work when connected to real components? | An end-to-end flow across multiple components |
| Organization policy | Does the change comply with shared organization standards? | Multiple modules, repositories, teams, or workspaces |

Layers can examine the same topic while serving different purposes. For instance, variable validation confirms that the `region` input belongs to supported options; policy-as-code can forbid certain regions for production; integration tests verify that endpoints in that region actually serve requests.

## Checks Inside Terraform Configuration

### 1. Variable Validation: Checking Input Values

Variable validation fits when an input has a clear value domain or format. For example, a module allows only three environments:

```hcl
variable "environment" {
  description = "Deployment environment."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}
```

Another example: checking that a CIDR has a valid format and a subnet list is non-empty:

```hcl
variable "vpc_cidr" {
  description = "VPC CIDR block."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "private_subnet_cidrs" {
  description = "List of private subnet CIDRs."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_cidrs) >= 2
    error_message = "At least two private subnet CIDRs are required."
  }
}
```

Validation is evaluated when Terraform has sufficient values to check. If the condition is false, Terraform reports an error and halts the plan/apply process before modifying resources that depend on that input. This is the right place to verify value domains, formats, count limits, and invariants belonging to the module contract.

Do not use variable validation to verify that an external service is already operational. An `api_domain` input can have a valid format while the endpoint still fails DNS resolution or returns HTTP 500. Checking live operation belongs to integration/health tests.

### 2. Preconditions: Conditions That Must Hold Before an Operation

A precondition expresses a condition that must be satisfied before Terraform proceeds with operations on a resource or data source. For example, production must not use an experimental instance type:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition = (
        var.environment != "prod" ||
        var.instance_type != "t2.micro"
      )
      error_message = "Production cannot use t2.micro for API."
    }
  }
}
```

Preconditions fit rules depending on multiple values or resource/module conditions, such as ensuring an input is compatible with another resource. When the condition is false, Terraform reports an error and does not proceed with the corresponding resource operation.

Example checking that a data source found a suitable AMI:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["123456789012"]

  filter {
    name   = "name"
    values = ["company-approved-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "Selected AMI must support the x86_64 architecture."
    }
  }
}
```

The example uses a postcondition because the condition checks an attribute returned after the data source is read. If a condition needs to be checked before querying, place an appropriate precondition inside the data source's lifecycle.

### 3. Postconditions: Checking Results After an Operation

Postconditions verify results returned by a resource or data source. For example, after creating a bucket, verify that the provider returned an ARN:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  lifecycle {
    postcondition {
      condition     = self.arn != ""
      error_message = "Provider must return the ARN of the logs bucket."
    }
  }
}
```

Postconditions can check attributes of the object itself via `self` or data source results. When a postcondition fails, Terraform reports an error and prevents dependent resources from continuing based on the unsatisfactory result. Understand that the provider operation may already have occurred before the postcondition was evaluated; if a resource was just created, a postcondition error does not mean the resource was automatically deleted or rolled back.

Thus, postconditions are suitable for protecting the validity of results and downstream dependencies, not as an all-or-nothing infrastructure rollback transaction.

### 4. Check Blocks: Observing and Warning

A `check` block lets you declare assertions to observe operational conditions. Check blocks are supported starting in Terraform 1.5.0. Example checking a health endpoint:

```hcl
terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.0"
    }
  }
}

check "api_health" {
  data "http" "api" {
    url = "https://${var.api_domain}/health"
  }

  assert {
    condition     = data.http.api.status_code == 200
    error_message = "API health endpoint did not return HTTP 200."
  }
}
```

Check blocks evaluate assertions during plan/apply when Terraform can evaluate the necessary data. If an assertion fails, Terraform emits a warning and continues the workflow; a check block is not a blocking gate equivalent to variable validation, preconditions, or postconditions.

This is useful for observational conditions like endpoint health, connection status, or metrics needing warnings. If the organization requires an endpoint to be healthy before release, add a CI gate or integration test with explicit failure behavior; do not rely on check warnings as a mandatory policy.

### Comparing the Four In-Configuration Condition Types

| Mechanism | Checks What? | Timing | Behavior on Failure |
|---|---|---|---|
| Variable validation | Input values | When values are sufficient to evaluate in plan | Reports error, blocks continuation |
| Precondition | Pre-operation resource/data conditions | Before related operation | Reports error, blocks related operation |
| Postcondition | Results after resource/data is read or operated on | After results arrive | Reports error, blocks downstream dependencies; provider operation may have already happened |
| `check` assertion | Observational/operational conditions | During plan/apply once sufficient data exists | Warns, continues workflow |

Choose a mechanism based on the condition's meaning and the consequence of it being false. A mandatory rule should not be written solely as a `check` assertion if the pipeline can still apply when the assertion warns.

## Terraform Test: Checking Modules and Configurations with Test Cases

Terraform test was introduced in Terraform 1.6.0, using files ending in `.tftest.hcl` or `.tftest.json`. Test files declare variables, runs, and assertions to test configuration behavior.

Example testing a root module in plan mode:

```hcl
run "dev_uses_expected_tags" {
  command = plan

  variables {
    environment = "dev"
  }

  assert {
    condition     = aws_s3_bucket.logs.tags["Environment"] == "dev"
    error_message = "Logs bucket must have tag Environment=dev."
  }
}
```

This test verifies that the configuration plans to create the right tag. It does not prove a real bucket was created or that an application endpoint is reachable.

Running tests:

```shell
terraform test
```

Terraform test can run plan or apply depending on each run's `command`. With apply tests, Terraform can create real resources in a test environment and attempt to clean them up afterward. Use separate accounts/projects, test data, and cost limits, and avoid running apply tests against production state.

### When to Use Terraform Test?

- Verify that a module creates the right resource types and expected attributes.
- Test input variables and validation conditions.
- Verify outputs have the right structure or values.
- Ensure plans do not create out-of-scope resources.
- Test certain provider behaviors using apply tests in an isolated environment.
- Ensure module refactors do not alter critical behavior.

Terraform test fits automated tests close to the configuration. It does not replace end-to-end application testing, deep security audits, or organization-level policy-as-code.

## Integration Tests: Checking Multiple Components Working Together

Integration tests verify behavior when real components are connected together. After Terraform creates a VPC, load balancer, compute, and database, a test can verify:

- The application reaches the database over the intended network path.
- Health endpoints return HTTP 200.
- DNS resolves to the right endpoint.
- Security groups allow necessary traffic and block disallowed traffic.
- IAM roles allow the application to access the right secrets/objects.
- Backup/restore or failover works as required.

Example pipeline after applying a test environment:

```shell
terraform apply -auto-approve test.tfplan
./scripts/wait-for-api.ps1 -Url "https://test.example.internal/health"
./scripts/run-integration-tests.ps1 -Environment test
```

Script names are illustrative only. Integration tests need clearly defined environments, endpoints, test data, timeouts, cleanup, and failure-handling procedures.

Integration tests usually require real resources or services closely simulating production. They catch bugs static validation or plan assertions cannot see, but cost more time and money, depend on networks/credentials, and can be flaky in shared environments.

### Testing Must Not Automatically Delete Important Data

Apply tests can create resources and test cleanup can destroy them. Before running, use isolated accounts and states, apply test tags, restrict permissions, and ensure test resources never point to production databases or buckets. Maintain an independent cleanup process in case a test is interrupted mid-run.

## Organization Policies: Policy-as-Code

Policy-as-code enforces shared rules that individual modules should not decide on their own. For example:

- Production cannot create public resources without an approved exception.
- Storage must have encryption and logging enabled.
- Resources must have owner, cost center, and environment tags.
- Deployments are allowed only in approved regions.
- Instance types must belong to the standard catalog.
- Backup or audit logging must not be disabled on critical resources.
- IAM changes must not grant wildcard permissions outside approved exceptions.

Policies can run against plan JSON or inside a Terraform execution platform. Some platforms provide policy frameworks like Sentinel; other organizations use Open Policy Agent (OPA), Conftest, or CI/CD-integrated policy tools. Tools and languages may vary, yet the principle is checking change plans against shared standards.

### Example Mandatory Tag Policy

A policy checking that planned resources have `Owner` and `Environment` tags:

```rego
package terraform.policy

deny contains msg if {
  rc := input.resource_changes[_]
  rc.change.actions[_] == "create"
  tags := object.get(rc.change.after, "tags", {})
  not tags.Owner
  msg := sprintf("%s is missing tag Owner", [rc.address])
}

deny contains msg if {
  rc := input.resource_changes[_]
  rc.change.actions[_] == "create"
  tags := object.get(rc.change.after, "tags", {})
  not tags.Environment
  msg := sprintf("%s is missing tag Environment", [rc.address])
}
```

This is an illustrative Rego/OPA example and must be adapted to the organization's plan JSON schema and policy bundle. In practice, handle inherited tags, unknown values in plan, resource types that do not support tags, and approved exceptions.

### Policies Can Be Advisory or Mandatory

A policy can merely warn teams of risks, or act as a mandatory gate causing the pipeline/remote run to fail on violation. Behavior depends on the tool's enforcement configuration.

Organization policies should have:

- A policy owner and someone responsible for updates.
- Applicability scope: repository, workspace, project, account, or resource type.
- Enforcement level: advisory or mandatory.
- How to declare exceptions, approvers, and expiration dates.
- Test cases for policy pass/fail and unknown data.
- Versioning, rollout, and policy-change notification mechanisms.

Do not place all organization policies inside every individual module. Doing so causes duplication, makes updates harder, and can create divergent standards across teams. Modules should still provide inputs/validation for a good interface; policy-as-code checks shared rules at a broader level.

## Distinguishing the Four Layers: Configuration, Test, Integration, and Policy

| Criterion | Checks in HCL | Terraform test | Integration test | Organization policy |
|---|---|---|---|---|
| Target | Inputs, conditions, and resource attributes | Configuration/module behavior via runs/assertions | Behavior of deployed services and components | Change plan against organization standards |
| Data | Variables, expressions, provider/data sources | Test variables, plan/state, and providers | Live endpoints, APIs, networks, real data | Plan JSON or run metadata |
| Timing | Plan/apply | In test job | Post-deployment or in test environment | Before apply or in policy gate |
| Scope | Near resource/module | Single module/root module | Multiple components | Multiple teams/repositories/workspaces |
| Failure | Error or warning depending on condition type | Test run fails | Test pipeline fails | Advisory or blocking depending on enforcement |
| Cost | Low | Low to medium; apply tests can consume resources | Medium to high | Depends on tooling and policy scale |

Example of a database change:

1. Variable validation checks that `storage_gb` is a valid number within module limits.
2. Precondition checks that encryption is enabled when the environment is production.
3. Terraform test verifies the plan contains `storage_encrypted = true`.
4. Organization policy forbids production databases without encryption or missing backup tags.
5. Integration test verifies the application connects to the database after deployment and migrations succeed.

Each layer checks one slice of the requirements; combining them properly reduces control gaps.

## Designing a Multi-Layered Verification Pipeline

A Terraform pipeline can be organized in the following order:

```text
Pull request / commit
        |
        v
terraform fmt + validate
        |
        v
Variable validation + preconditions
        |
        v
terraform test (plan-oriented tests)
        |
        v
terraform plan -out=tfplan
        |
        v
Policy-as-code gate
        |
        v
Review + approval
        |
        v
terraform apply tfplan
        |
        v
Integration / smoke tests
        |
        v
Audit + report
```

This diagram is a reference organization. Variable validation, preconditions, postconditions, and check assertions are evaluated by Terraform during the corresponding plan/apply stages once data is ready; they are not an independent sequential job after apply. Pipelines should handle check warnings separately from blocking errors. Integration tests typically run after apply once endpoints and resources are ready.

### Suggested Job Separation

| Job | Contents | Required Permissions |
|---|---|---|
| Static validation | fmt, readonly init, validate | Read source and download providers/modules; no cloud apply permissions needed |
| Terraform tests | Run plan tests; apply tests only in test account | Plan tests may need read permissions; apply tests need permissions to create test resources |
| Plan and policy | Generate plan, pass plan JSON to policy engine | Read state and refresh resources; policy engine needs no resource write permissions |
| Apply | Apply approved saved plan | Permissions to modify resources and update state |
| Integration | Call endpoints, APIs, and services post-deployment | Scoped test credentials and service access permissions |
| Scheduled checks | Periodic health, drift, or policy checks | Read-only permissions if no modifications occur |

Separating jobs by permissions reduces blast radius. A job checking policies only does not need credentials capable of modifying infrastructure; integration tests only need permissions to call services and test data.

## Handling Unknown Values in Plan

Some values exist only after apply, such as the ID of a new resource. Conditions using those values may not be fully evaluated by Terraform at plan time. When encountering unknowns:

- Identify which resource the expression depends on.
- Check whether the condition can be evaluated after the provider returns results.
- Use preconditions for conditions that must block before an operation once sufficient data exists.
- Use postconditions to check results after an operation.
- Use integration tests or policy gates when verifying conditions across a wider scope.
- Do not replace unknowns with fake values just to make tests pass.

Policy engines must also handle unknowns in plan JSON. A mandatory policy should clearly define unresolved cases: fail closed, require approval, or route to review depending on risk level. Do not silently skip important unknown attributes.

## Managing Policy Exceptions

Not every exception is a violation. A workload might need a public endpoint, a legacy service might not yet support the latest encryption standard, or a time-bounded migration might require a temporary configuration.

Exceptions should include:

- Resource address or scope exempted from the policy.
- Business justification and assessed risk.
- Owner and approver.
- Compensating controls if any.
- Start and expiration dates.
- Ticket/record for auditing.
- Criteria for closing the exception and how it is verified afterward.

Avoid writing overly broad exceptions such as exempting an entire repository or every resource of a given type. Policy engines should support narrow, time-bound, traceable exceptions.

## Common Errors and Remedies

| Symptom | Common Cause | Remedy |
|---|---|---|
| Variable validation fails to catch endpoint errors | Validation only checks inputs, not live service calls | Use integration tests or post-deployment health checks |
| Precondition fails before creating resource | Input conditions or dependencies are unmet | Inspect input values, dependencies, and error message |
| Postcondition fails yet resource already exists | Provider action occurred before checking results | Inspect remote resource, handle remediation and downstream dependencies |
| `check` assertion fails yet pipeline continues | Check blocks emit warnings, not hard gates | Add integration tests or a mandatory CI policy gate if the condition must block release |
| Terraform test passes yet application fails | Test only verified plan/configuration, not live flows | Add post-apply integration tests |
| Integration tests are flaky | Dependence on external services, startup times, or shared data | Use dedicated test environments, bounded retries, health waits, and cleanup |
| Policy fails despite valid module | Org rules differ from module contract or do not handle unknowns | Review policy input/schema, align owners, and update test cases |
| Policy gates are frequently bypassed | Enforcement or exception process is too loose | Switch critical policies to mandatory, restrict bypass rights, and audit |
| Policies duplicated across modules | Org rules implemented locally | Move shared rules to policy-as-code and keep module validation for module inputs |
| Apply tests leave resources and incur costs | Cleanup failed or test was interrupted | Apply test tags, run a janitor/cleanup job, and check leftover resources |

## Checklist for Choosing the Right Check Layer

- [ ] Input values have appropriate type constraints and validation.
- [ ] Conditions that must hold before operations are placed in preconditions.
- [ ] Results after reading/creating resources have postconditions when needed.
- [ ] Check blocks are used only for assertions/observations suited to warning behavior.
- [ ] Modules have Terraform tests for critical configuration behavior.
- [ ] Multi-service connectivity flows have integration or smoke tests.
- [ ] Shared rules are enforced via policy-as-code.
- [ ] Critical policies have mandatory enforcement and an exception process.
- [ ] Unknown values are handled clearly in conditions and policies.
- [ ] Apply tests run in separate accounts/states and include cleanup.
- [ ] Credentials for each job are scoped to required permissions.
- [ ] Results, warnings, failures, and exceptions have owners and audit trails.

## Self-Check Exercises

1. How does variable validation differ from a precondition in purpose?
2. Can a postcondition fail after the provider has already created a resource? How does this affect remediation?
3. Why is a `check` block unsuitable as a hard gate for a mandatory policy?
4. What can Terraform tests check that integration tests do not necessarily need to check?
5. Why do integration tests need separate environments and data?
6. How does policy-as-code differ from validations placed inside individual modules?
7. When an attribute in a plan is unknown, how should a policy engine handle it?
8. What information should a policy exception contain to be auditable and time-bound?

You have completed this lesson when you can take an infrastructure control requirement, classify it as an input/configuration condition, behavioral test, integration test, or organization policy, and place the check at the right stage with the proper pass/fail behavior.

In Terraform modules, use validation and pre/postconditions to protect configuration contracts and results; use `check` blocks to observe and warn; use Terraform tests and integration tests to verify behavior; and use policy-as-code to enforce shared standards. Each layer needs a clear owner, scope, and failure-handling path so pipelines control changes without confusing warnings for mandatory conditions.
