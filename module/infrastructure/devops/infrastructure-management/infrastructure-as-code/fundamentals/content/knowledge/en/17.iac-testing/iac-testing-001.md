# Tiered Testing from Configuration to Infrastructure Behavior

An Infrastructure as Code (IaC) configuration can be syntactically valid yet still provision infrastructure that fails requirements, lacks permissions, exposes insecure network ports, or cannot serve the application. Therefore, IaC testing must cover multiple layers: from code checks and module interfaces, change plan evaluation, and policy checks, to verifying real resources and post-deployment service behavior.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC describes the desired infrastructure state and manages dependencies, state, and configuration drift so environments can be reproduced consistently. A sound testing strategy provides evidence at every layer, helping detect errors early, reduce remediation costs, and control risk before changes reach production.

## Why Is Tiered Testing Necessary?

No single check proves that the entire infrastructure will work properly. Each type of check answers a different set of questions:

- Is the configuration syntactically valid and properly typed?
- Does the module satisfy its input/output contract and design rules?
- Does the plan create, modify, replace, or destroy the right resources?
- Do the changes violate security or governance policies?
- Can the platform's provider and APIs create the resources as intended?
- Can the resources connect and work together?
- Does the application actually function after the infrastructure is provisioned?

Testing layers differ in speed, cost, reliability, and detection scope. Static checks are typically fast and inexpensive, making them suitable for every pull request. Integration or end-to-end tests require accounts, permissions, and real resources, so they consume more time, cost, and cleanup effort. Tiering allows running fast checks frequently while reserving expensive tests for appropriate changes.

## The Tiered Testing Model

IaC testing can be organized into six primary tiers:

| Tier | Test Subject | Key Question | Example Tools / Practices |
| --- | --- | --- | --- |
| 1. Static checks | Syntax, formatting, types, and configuration structure | Is the code valid and consistent? | `terraform fmt`, `terraform validate`, TFLint |
| 2. Unit / module tests | Module inputs, outputs, expressions, and rules | Does the module fulfill its contract? | `terraform test` with mock providers, expression tests |
| 3. Plan and policy checks | Planned changes, before/after attributes, and organizational rules | Are the proposed changes safe and permitted? | Saved plan, JSON plan, OPA/Conftest, Sentinel |
| 4. Integration tests | Interactions between real resources and services | Are components created and connected properly? | Terraform test/apply in a test environment, Terratest |
| 5. Behavioral / end-to-end tests | Behavior of the service or application using the infrastructure | Can users or workloads complete their tasks? | Smoke tests, API tests, health checks, synthetic tests |
| 6. Continuous operational checks | Drift, health, and reliability after deployment | Does the infrastructure remain in the desired state? | Scheduled plan, drift detection, monitoring and alerts |

Tiers can run within the same pipeline or across separate stages. Not every change needs a full end-to-end test suite, but every change requires testing proportional to its scope and risk.

## Tier 1: Static Configuration Checks

Static checks do not require provisioning real resources. This is the first layer to run after modifying code.

### Code Formatting

With Terraform, `terraform fmt -check -recursive` checks the formatting of HCL files without modifying them:

```bash
terraform fmt -check -recursive
```

To standardize formatting in a development environment, you can run `terraform fmt -recursive` before committing. Pipelines typically use `-check` mode to detect unformatted files and require the author to update the code.

### Initializing and Validating Configuration

```bash
terraform init -backend=false
terraform validate
```

`terraform init` downloads required providers/modules and prepares the working directory. In static checks independent of remote state, `-backend=false` avoids initializing the actual backend. `terraform validate` checks syntax and internal consistency of the configuration once the required providers/modules are installed.

Validate does not prove that cloud credentials are valid, resources can be created, quotas are sufficient, or the application works. Those must be verified in later tiers.

### Linting and Configuration Analysis

TFLint can detect certain errors and warnings based on Terraform or provider rules, such as invalid attributes, error-prone configurations, and naming conventions. Security analysis tools like Checkov or Trivy can inspect configurations for risky patterns such as public storage, disabled encryption, or overly broad permissions.

General command examples:

```bash
tflint --init
tflint
```

```bash
checkov -d . --framework terraform
```

Linter and scanner rules must be configured to match the platform, provider versions, and organizational policies. Warnings should be triaged, resolved, or granted documented, time-bound exemptions; you should not disable all rules simply to make a pipeline green.

## Tier 2: Unit and Module Testing

An IaC module can be treated as a software component with an input contract, output contract, and invariants to maintain. Module testing focuses on verifying that contract without necessarily provisioning real resources.

For example, a network module might accept:

- `vpc_cidr`: CIDR range of the VPC.
- `private_subnet_cidrs`: list of private subnet CIDRs.
- `enable_flow_logs`: whether to enable flow logs.

And output:

- `vpc_id`: ID of the VPC.
- `private_subnet_ids`: list of created subnets.

What should be tested:

- Required inputs, data types, default values, and validation rules.
- Valid and invalid input combinations.
- Resource counts or instance structures driven by inputs.
- Whether outputs reference the right resources and preserve expected data types.
- Whether critical security rules are reflected in the configuration.
- Whether the module establishes proper dependencies and avoids circular dependencies.

### Example Input Validation

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR block for the VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}
```

Validation blocks invalid inputs as soon as Terraform evaluates the configuration. Tests can be added for both valid inputs and cases expected to raise errors.

### Using `terraform test`

Terraform includes a native testing framework via `.tftest.hcl` files. A test file can contain `run` blocks, set input variables, select the `plan` or `apply` command, and use `assert` to verify results.

Example module configuration:

```hcl
variable "environment" {
  type = string
}

resource "terraform_data" "metadata" {
  input = {
    environment = var.environment
  }
}

output "environment" {
  value = terraform_data.metadata.output.environment
}
```

Test file `module.tftest.hcl`:

```hcl
run "accepts_staging_environment" {
  command = plan

  variables {
    environment = "staging"
  }

  assert {
    condition     = output.environment == "staging"
    error_message = "The module must expose the requested environment."
  }
}
```

Run:

```bash
terraform test
```

This is a small example illustrating how to test inputs and outputs. In real tests, you must clearly identify which resources are mocked and which will call real APIs. Terraform supports `mock_provider` in newer versions; pin and verify the Terraform version before using it. Tests using mocks can verify configuration logic, but they do not prove that the cloud API can actually create the resources.

### Distinguishing Unit Tests from Real-Provider Tests

A `command = plan` test can verify expressions and expected outputs without performing an apply. A `command = apply` test can create real resources if the provider is not mocked. Therefore, before running `terraform test`, you must understand whether the test file uses real or mock providers, which workspace/backend is selected, and which resources may incur costs.

Mock providers are useful for fast, repeatable tests, but returned data may consist of synthetic values. Use mocks to verify structure, conditions, and module contracts; use integration tests to verify real provider and API behavior.

## Tier 3: Plan and Policy Checks

A valid configuration can still produce a dangerous change plan. Plan review is a critical layer before apply.

### Creating a Saved Plan

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Reviewers should check:

- Which resources are created, updated, replaced, or destroyed?
- Are there any unintended replacement or destroy operations?
- Which values remain unknown until apply?
- Are there changes to networking, IAM, encryption, public access, or retention?
- Are there data resources that require backup or migration?
- Was the plan generated from the right commit, workspace, backend, provider version, and input variables?

A saved plan is tied to the state and inputs at creation time. If state or configuration changes, the plan may no longer be applicable. Pipelines should apply the exact saved plan that was reviewed; if a plan must be regenerated, the new artifact must be reviewed again.

### Inspecting Plan JSON

A saved plan can be converted to JSON for automated inspection by a policy engine or script:

```bash
terraform show -json tfplan > tfplan.json
```

A policy can reject:

- Creating storage with public access outside an approved allowlist.
- Creating production resources in an unapproved region.
- Opening ingress from `0.0.0.0/0` to administrative ports.
- Destroying a database or storage holding data without additional approval.
- Creating an IAM policy with overly broad wildcard permissions.
- Disabling mandatory encryption, logging, or backups.

Conceptual policy check logic example:

```text
Read resource_changes from plan JSON
For each resource:
    Identify resource type and action
    Read after and before attributes
    If storage is public outside exceptions:
        Reject plan
    If database is destroyed:
        Require data approval
    If ingress opens administrative port to Internet:
        Reject plan
Return policy report and violating resource addresses
```

OPA/Conftest or Sentinel can enforce these policies depending on the tooling architecture. Both known values and `after_unknown` must be checked, because an unknown attribute may leave the policy with insufficient evidence to allow the change.

Plan JSON can contain sensitive values. Protect plan files, JSON plans, and logs with appropriate access controls, encryption at rest, limited retention, and avoid publishing them as public artifacts.

## Tier 4: Integration Testing with Real Infrastructure

Integration testing verifies that multiple resources and services can work together in a real environment. Unlike mocks, this tier uses real providers/APIs and typically creates temporary resources.

Scenarios worth testing:

- Creating a VPC, subnets, routes, and security groups in the right order.
- Creating IAM roles and verifying that workloads have the exact required permissions.
- Creating a database, checking its endpoint, and testing connectivity from application subnets.
- Creating a load balancer, registering targets, and confirming health checks.
- Creating storage with required encryption, versioning, and lifecycle policies.
- Destroying the test environment and confirming that temporary resources are cleaned up.

Use a dedicated test account, subscription, or project with restricted permissions. Resource names should include a unique identifier per run to avoid conflicts across tests. Every test must have a timeout, error handling, and a reliable cleanup step.

### Example Testing with Terratest

Terratest is a Go library commonly used to test infrastructure by running Terraform, reading outputs, and verifying real resources via SDKs/APIs or system commands.

Conceptual example:

```go
func TestNetworkModule(t *testing.T) {
    t.Parallel()

    options := &terraform.Options{
        TerraformDir: "../examples/network",
        Vars: map[string]interface{}{
            "environment": "test",
        },
    }

    defer terraform.Destroy(t, options)

    terraform.InitAndApply(t, options)

    vpcID := terraform.Output(t, options, "vpc_id")
    require.NotEmpty(t, vpcID)

    // Add API queries to confirm the VPC exists
    // and network attributes match requirements.
}
```

This example illustrates test structure; you need to add package imports, authentication setup, region, unique resource names, and real assertions before running. `defer terraform.Destroy` assists cleanup when a test exits normally, but you still need mechanisms to detect and clean up leftover resources if the runner is terminated abruptly or destroy fails.

Do not run integration tests against production state. Create separate test state or workspaces, restrict permissions, enforce quotas, and set budgets for created resources.

## Tier 5: Behavioral and End-to-End Testing

Successfully provisioned resources do not prove the system can serve users. Behavioral testing verifies real paths across network, identity, storage, and application layers.

For example, after deploying an API:

- DNS resolves the service name to the expected endpoint.
- The TLS certificate is valid and the hostname matches.
- Clients can connect through the load balancer or ingress.
- The health endpoint returns a ready status.
- The application can access the database using its granted identity and permissions.
- The application can read and write test data according to contract.
- Logs and metrics are delivered to the observability system.
- Unauthorized traffic flows are denied according to policy.

A smoke test can send requests to an endpoint and verify status codes, response schemas, or a small business operation. Tests should use non-sensitive, deletable data and avoid unintended mutations to production data.

### Testing Both Allowed and Denied Paths

Infrastructure testing does not only confirm valid access. It must also confirm that security boundaries work:

- The workload is allowed to read the in-scope bucket.
- The workload is denied from reading an out-of-scope bucket.
- Required ports are open from valid sources.
- Administrative ports are not open from the Internet if prohibited by policy.
- Identities are not granted broader administrative permissions than needed.
- Private endpoints cannot be reached from unauthorized networks.

Negative tests uncover overly permissive policies that positive tests cannot see.

## Tier 6: Post-Deployment Checks and Continuous Drift Detection

Testing does not end once apply succeeds. Resources can be modified manually, another controller may alter attributes, or an external service may experience an outage.

Continuous activities include:

- Running scheduled plans to detect differences between code, state, and real-world status.
- Monitoring resource status, health checks, and service connectivity.
- Collecting metrics, logs, and alerts for errors or anomalous changes.
- Checking backups and running scheduled restore tests.
- Verifying certificates, permissions, DNS, and endpoints before expiration or revocation.
- Recording out-of-band changes and identifying configuration ownership.

Terraform plan can help detect drift within the scope of state and what the provider can read. It does not detect every application behavior issue, every change in out-of-scope systems, or every attribute that the provider does not track. Combine IaC drift detection with monitoring and service testing.

## Designing Test Suites Based on Risk

Not every module needs the same testing depth. Increase testing for high-impact components:

| Change Type | Minimum Recommended Checks | Enhanced Checks for High Risk |
| --- | --- | --- |
| Rename variable or output | fmt, validate, unit/module tests | Module consumer compatibility tests |
| Add stateless resource | Static, plan, and policy | Integration test creating/destroying in test environment |
| Shared network change | Static, plan, policy, dependency review | Connectivity tests, staged rollout, and owner confirmation |
| IAM change | Static, plan, security policy | Positive/negative access tests and security review |
| Database/storage change | Static, plan, policy, and backup check | Restore tests, migration tests, data integrity tests |
| Module/provider version change | Validate, unit, and consumer plans | Integration tests across representative environments |
| Endpoint/DNS change | Plan and DNS configuration check | DNS resolution, TLS, traffic cutover, and rollback tests |

A useful principle is to test as close as possible to where errors can be detected. Syntax errors should be caught by static checks; module contract errors by unit tests; policy violations by plan policies; API or dependency errors by integration tests; and user-flow errors by end-to-end tests.

## Organizing CI/CD Pipelines for IaC Testing

A pipeline can be tiered in the following sequence:

```mermaid
flowchart TD
    A[Pull request] --> B[Formatting and static analysis]
    B --> C[Init and validate]
    C --> D[Unit/module tests]
    D --> E[Plan and policy checks]
    E --> F{Checks and approval passed?}
    F -- No --> G[Return errors and request fixes]
    F -- Yes --> H[Apply to target environment]
    H --> I[Integration tests]
    I --> J[End-to-end and smoke tests]
    J --> K{Behavior meets requirements?}
    K -- No --> L[Rollback or recover per runbook]
    K -- Yes --> M[Monitoring and drift detection]
```

A practical breakdown:

1. **Every pull request:** format, validate, lint, security scan, unit/module tests, and plan.
2. **Before production apply:** policy checks, detailed plan review, and risk-based approvals.
3. **After apply in staging or test environment:** integration tests, connectivity tests, and smoke tests.
4. **After production release:** health checks, metrics/logs, synthetic tests, and drift monitoring.

Integration tests can run on every pull request if environments and costs allow. Otherwise, run real tests selectively for changes affecting critical resources/providers, or run them on a schedule and prior to release. Never let expensive tests become an excuse to skip fast static checks.

## Managing State, Secrets, and Test Environments

IaC tests often require permissions to create resources and read state. This area requires strict controls:

- Use dedicated backends/state for tests; never share production state.
- Enable locking if the backend supports it and prevent concurrent tests from writing to the same state.
- Grant least-privilege permissions scoped to the resources and environments under test.
- Use workload identity or short-lived credentials instead of long-lived access keys whenever possible.
- Never commit secrets, private keys, or `.tfstate` files to Git.
- Protect saved plans, JSON plans, logs, and test outputs as they may contain sensitive data.
- Use synthetic or anonymized data; never copy production data arbitrarily.
- Apply identifying tags/labels to test resources and implement orphan cleanup mechanisms.
- Set quotas, timeouts, and budgets so tests do not incur unexpected costs.

If a test fails before cleanup, you need a way to trace resources by run ID or tag. Do not rely solely on `defer` or end-of-pipeline hooks, as runners can be terminated, lose connectivity, or time out.

## Evaluating Test Results

A useful test report should state:

- Commit, module, Terraform version, and provider versions tested.
- Environment, account/project, region, and state used.
- Which test tiers ran and which were skipped.
- Pass/fail results along with errors and relevant resource addresses.
- Traceable plan artifacts and policy decisions.
- Test resources created and cleanup outcomes.
- Remaining exceptions or risks, owners, and remediation deadlines.

Do not simply report "green pipeline." Reviewers need to know which tests actually ran, which used mocks, which called real APIs, and what remains unverified. A passing mocked unit test does not replace evidence from an integration test.

## Common Mistakes

- **Treating `terraform validate` as sufficient.** Validate checks configuration structure, not APIs or application behavior.
- **Testing only the happy path.** Negative tests uncover overly broad permissions and misconfigured network boundaries.
- **Using mocks and concluding the provider works.** Mocks do not test real API behavior.
- **Running integration tests in production.** This can incur costs, alter data, or cause outages.
- **Failing to clean up test resources.** Aborted runners can leave billable resources behind.
- **Skipping plan inspection.** Valid configurations can still delete or replace critical resources.
- **Not binding approvals to a saved plan.** A plan can change if state or inputs change.
- **Ignoring post-deployment drift.** Infrastructure can change outside IaC after the pipeline completes.
- **Storing plans/state/logs insecurely.** Test artifacts can contain sensitive information.
- **Ignoring cleanup failures.** Reporting pass while temporary resources remain active can generate costs and risks.

## Self-Check Exercise

A Terraform module creates a VPC, private subnets, security groups, an IAM role, and a database. Propose a tiered test suite before the module is used in production:

1. Which static check commands should run on every pull request?
2. Which inputs/outputs and validations should be tested using a mock provider?
3. Which actions in the plan require enhanced policy or approval?
4. Which integration tests need real resources to verify networking, permissions, and the database?
5. Which smoke test proves the application can connect to the database via the expected endpoint?
6. Which negative test proves the workload lacks out-of-scope permissions?
7. How should state, credentials, data, and cleanup be isolated for the test environment?
8. After production apply, which metrics, logs, and drift checks should continue to be monitored?

Hint: start with fmt, init, validate, lint, and security scanning; use `terraform test` with mocks to verify the module contract; inspect saved plans and policies prior to approval; then provision an isolated test environment to verify VPC, routes, IAM, and database connectivity. Run both positive/negative access tests, confirm cleanup, and protect artifacts. When deployed to production, continue monitoring health, logs, metrics, and drift.

An effective IaC testing strategy combines **static checks, module tests, plan/policy evaluation, integration tests, behavioral tests, and continuous monitoring**. Each tier provides a different form of evidence. By placing the right checks at the right stage, teams can catch defects early, approve changes based on evidence, and maintain consistent infrastructure throughout its operational lifecycle.
