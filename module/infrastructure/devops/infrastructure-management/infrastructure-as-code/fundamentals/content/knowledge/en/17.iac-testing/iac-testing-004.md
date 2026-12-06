# Testing Expressions, Modules, and Input/Output Contracts

An Infrastructure as Code (IaC) module may provision the right resources in a single deployment yet still contain bugs in how it computes names, CIDRs, replica counts, or how it accepts and exports data. A malformed input variable can cause resources to be provisioned in the wrong scope; an altered output structure can break downstream modules or pipelines that consume it.

IaC testing must verify multiple layers: computational expressions, input validity conditions, module behavior, and the contract between the module and its callers. Terraform provides mechanisms such as type constraints, variable validations, preconditions, postconditions, and `terraform test`; these can be combined with static checks, mock providers, and integration tests in isolated test environments.

This lesson focuses on testing expressions, modules, and input/output contracts so configurations remain reusable, safe to refactor, and lower-risk before real infrastructure is deployed.

## 1. What Needs to Be Tested in an IaC Module?

A module may accept variables, compute intermediate values, provision resources, and export data for other components. Each layer should be tested according to its purpose.

| Test Layer | What to Verify | Examples |
|---|---|---|
| Expressions | Computed results match expected logic for inputs | Name normalization, subnet CIDR math, Availability Zone map generation |
| Inputs | Values match expected types and valid domains | Valid CIDR, subnet count matches AZ count |
| Module behavior | Resources and attributes are declared correctly | Creates private subnets, disables automatic public IP assignment |
| Output contract | Exported data has a stable structure and semantics | Number of subnet IDs equals requested subnet count |
| Integration | Module works with real providers and other modules | Root module passes VPC ID and subnet IDs correctly |
| Policy | Configuration complies with security requirements | No public storage created, encryption enabled |

Not every check requires creating cloud resources. Many defects can be caught via syntax checks, expression checks, validations, and plan tests using mock providers. Cloud integration tests should be confined to test accounts or projects with controlled permissions and budgets.

## 2. Distinguishing Static Checks, Expression Testing, and Module Testing

Static commands verify that a configuration is structurally valid and parseable by Terraform:

```bash
terraform fmt -check
terraform init -backend=false
terraform validate
```

- `terraform fmt -check` checks HCL formatting.
- `terraform init -backend=false` initializes dependencies without connecting to a real state backend.
- `terraform validate` checks syntax, references, and internal configuration validity.

These commands do not prove that expressions produce right values for all inputs, nor do they verify actual provider behavior. Consequently, tests with concrete input data must be added.

You can use `terraform console` to quickly explore expressions:

```bash
terraform console
```

Example expressions to evaluate:

```hcl
lower(replace(trimspace("Orders Staging"), " ", "-"))
cidrsubnet("10.40.0.0/16", 8, 1)
```

The respective results are `orders-staging` and `10.40.1.0/24`. The console is useful for exploring expressions, but manual checks do not replace automated tests that run repeatedly in CI.

## 3. Testing Expressions by Extracting Logic into Locals and Outputs

Complex expressions should be broken into clearly named intermediate values. This makes the computation's intent readable and lets tests assert results directly.

For example, a network module accepts an environment name, a CIDR, and a list of Availability Zones. The module normalizes the name, builds a CIDR map keyed by AZ, and computes the number of subnets to create:

```hcl
variable "name" {
  type = string
}

variable "availability_zones" {
  type = list(string)
}

variable "private_subnet_cidrs" {
  type = list(string)
}

locals {
  normalized_name = lower(replace(trimspace(var.name), " ", "-"))

  subnet_cidr_by_az = {
    for index, az in var.availability_zones :
    az => var.private_subnet_cidrs[index]
  }

  subnet_count = length(local.subnet_cidr_by_az)
}

output "network_name" {
  value = local.normalized_name
}

output "subnet_count" {
  value = local.subnet_count
}

output "subnet_cidr_by_az" {
  value = local.subnet_cidr_by_az
}
```

With inputs:

```hcl
name                 = "Orders Staging"
availability_zones   = ["ap-southeast-1a", "ap-southeast-1b"]
private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
```

Expected results:

| Expression / Output | Expected Result |
|---|---|
| `local.normalized_name` | `orders-staging` |
| `local.subnet_count` | `2` |
| `local.subnet_cidr_by_az["ap-southeast-1a"]` | `10.40.1.0/24` |
| `local.subnet_cidr_by_az["ap-southeast-1b"]` | `10.40.2.0/24` |

This snippet illustrates the expression and output portion. In a complete module, declare each variable only once; the next section presents full variable definitions with validation. Ensure the two lists have matching lengths and AZs contain no duplicates before building the map; otherwise, the expression may hit an out-of-bounds index or duplicate map keys.

When testing expressions, include both normal and boundary cases:

- Strings with leading/trailing whitespace or uppercase characters.
- Single-element and multi-element lists.
- Empty lists if business logic allows or must reject them.
- CIDRs of supported prefix sizes.
- Duplicate or mismatched inputs.
- Boundary values such as minimum and maximum counts.

## 4. Defining Input Contracts with Type Constraints and Validation

Inputs form the contract between a module and its callers. A well-designed module specifies data types, defaults, validity conditions, and helpful error messages.

Example:

```hcl
variable "vpc_cidr" {
  description = "VPC CIDR"
  type        = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "availability_zones" {
  description = "Availability Zones to use"
  type        = list(string)

  validation {
    condition = (
      length(var.availability_zones) > 0 &&
      length(distinct(var.availability_zones)) == length(var.availability_zones)
    )
    error_message = "At least one Availability Zone is required and values must be unique."
  }
}

variable "private_subnet_cidrs" {
  description = "Private subnet CIDRs ordered by Availability Zone"
  type        = list(string)

  validation {
    condition = (
      length(var.private_subnet_cidrs) == length(var.availability_zones) &&
      alltrue([
        for cidr in var.private_subnet_cidrs :
        can(cidrhost(cidr, 0))
      ])
    )
    error_message = "Each Availability Zone requires one valid private subnet CIDR."
  }
}
```

These mechanisms serve distinct roles:

- Type constraints enforce types such as `string`, `number`, `bool`, `list(string)`, or object shapes.
- Variable validation enforces business rules on input values.
- Default values define behavior when the caller omits the variable, if optional.
- `nullable = false` can be used when the variable must not accept `null`.

Validation should enforce the conditions the module actually depends on. For instance, validating CIDR syntax alone does not prove subnets do not overlap or fit inside the VPC CIDR. If those invariants matter, add appropriate checks or policies.

In the example above, the validation for `private_subnet_cidrs` references `var.availability_zones`. Allowing input variable validations to reference other objects is supported starting in Terraform 1.9.0. For older CLIs, check cross-variable relationships using preconditions or tests, and keep variable validation referencing only the variable being validated.

Error messages should state clearly which input is invalid and how to fix it. A message like "Invalid value" is far less helpful than "Number of private subnet CIDRs must equal the number of Availability Zones."

## 5. Using Precondition, Postcondition, and Check Blocks Appropriately

Terraform provides condition checks at different stages:

| Mechanism | Timing and Scope | When Condition Fails |
|---|---|---|
| Variable validation | Checks input variable values | Terraform raises a validation error |
| `precondition` | Checks prerequisites of a resource, data source, or output | Halts the related operation on failure |
| `postcondition` | Checks attributes after reading or creating an object | Halts execution on failure |
| `check` block | Evaluates assertions for continuous monitoring | Emits a warning; does not block deployment |

Example using a precondition to validate an application port:

```hcl
resource "aws_security_group" "app" {
  name   = var.service_name
  vpc_id = var.vpc_id

  ingress {
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidr_blocks
  }

  lifecycle {
    precondition {
      condition = (
        var.app_port >= 1 &&
        var.app_port <= 65535
      )
      error_message = "app_port must be between 1 and 65535."
    }
  }
}
```

Preconditions fit well when a rule depends on resource context or relationships across multiple values. For simple single-variable checks, variable validation usually expresses the contract more clearly.

A postcondition can verify an attribute of a resource after the provider returns a result. For instance, if a module requires a resource to be provisioned inside a specific VPC, you can assert the VPC ID attribute after creating or reading the resource. Choose attributes that the provider actually returns and that can be evaluated at that stage.

`check` blocks suit observational assertions such as whether an endpoint responds or an operational invariant holds. Because a check failure produces a warning rather than blocking apply, do not use `check` blocks in place of validations or preconditions for mandatory invariants.

## 6. Testing Modules with terraform test

Terraform includes an integrated testing framework via the `terraform test` command. It reads test files ending in `.tftest.hcl` or `.tftest.json`, executes runs, and evaluates assertions.

The `terraform test` framework was introduced in Terraform 1.6.0, and mock providers were added in Terraform 1.7.0. Verify the CLI version pinned by your project locally and in CI before relying on these features.

A run can execute `plan` to verify configuration without provisioning real resources, or `apply` to verify behavior in a test environment. Tests using real providers require a dedicated test account/project, least-privilege permissions, isolated data, and a resource cleanup plan.

### 6.1. Network Module Example

Suppose the module defines subnet resources using `for_each` over Availability Zones:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = local.subnet_cidr_by_az

  vpc_id                  = aws_vpc.main.id
  availability_zone       = each.key
  cidr_block              = each.value
  map_public_ip_on_launch = false
}

output "vpc_id" {
  value = aws_vpc.main.id
}

output "private_subnet_ids" {
  value = [
    for az in var.availability_zones :
    aws_subnet.private[az].id
  ]
}
```

This configuration references the VPC's ID when creating subnets, so Terraform automatically infers the implicit dependency. The subnet ID output preserves the order of the input Availability Zones list so callers can predict the result structure.

### 6.2. Writing Tests with a Mock Provider

Create `tests/network.tftest.hcl`:

```hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id = "vpc-test"
    }
  }

  mock_resource "aws_subnet" {
    defaults = {
      id = "subnet-test"
    }
  }
}

run "creates_one_private_subnet_per_az" {
  command = plan

  variables {
    name                 = "Orders Staging"
    vpc_cidr             = "10.40.0.0/16"
    availability_zones   = ["ap-southeast-1a", "ap-southeast-1b"]
    private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
  }

  assert {
    condition     = output.network_name == "orders-staging"
    error_message = "Network name must be normalized to orders-staging."
  }

  assert {
    condition     = output.subnet_count == 2
    error_message = "Module must create exactly one subnet per AZ."
  }

  assert {
    condition     = length(output.private_subnet_ids) == 2
    error_message = "Output must contain two subnet IDs."
  }
}

run "rejects_duplicate_availability_zones" {
  command = plan

  variables {
    name                 = "Orders Staging"
    vpc_cidr             = "10.40.0.0/16"
    availability_zones   = ["ap-southeast-1a", "ap-southeast-1a"]
    private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
  }

  expect_failures = [
    var.availability_zones
  ]
}
```

The mock provider simulates provider responses so tests can run plans without creating VPCs or subnets on AWS. Default values assigned to resource attributes in the mock allow assertions to validate outputs against test data.

The first test verifies the normalized name, subnet count, and output list length. The second test verifies that validation rejects duplicate Availability Zones. `expect_failures` specifies which condition is expected to fail; if the run fails due to an unexpected error, the test still fails.

Run tests:

```bash
terraform init -backend=false
terraform test
```

Specific test and mock syntax must match your chosen Terraform version. For Terraform versions prior to mock provider support, you can use real providers in a test account or structure tests to validate pure logic without API calls.

## 7. Testing Input and Output Contracts

A module contract defines what callers must supply and what the module commits to returning. When the contract changes, root modules, downstream consumer modules, and pipelines using it may break.

### 7.1. Input Contract

A clear input contract should document:

- Variable names and meanings.
- Data types.
- Whether variables are required or have defaults.
- Value domains or validation rules.
- Units and formatting expectations.
- Relationships across variables.
- Which values are sensitive and how to pass them securely.

For example, the network module requires the count of subnet CIDRs to equal the count of AZs. This constraint is part of the contract, not an internal implementation detail. If the module switches from lists to maps, documentation, tests, and all consumers must be updated.

### 7.2. Output Contract

Outputs form the interface consumed by root modules or other modules. Keep output names and semantics stable, and clearly document element ordering and when values may remain unknown before apply.

Example:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Subnet IDs ordered according to input availability_zones"
  value = [
    for az in var.availability_zones :
    aws_subnet.private[az].id
  ]
}
```

Terraform outputs do not enforce type constraints the way variables do. Consequently, tests should check the shape, count, and semantics of output values. In this example, the contract guarantees `private_subnet_ids` is a list matching the AZ count and preserving the input AZ order.

Outputs can be verified with assertions in `terraform test`:

```hcl
assert {
  condition = (
    length(output.private_subnet_ids) ==
    output.subnet_count
  )
  error_message = "Number of subnet IDs must match the number of Availability Zones."
}
```

If an output contains sensitive data, mark `sensitive = true` and avoid printing it in logs or test reports. Never put secrets inside assertion messages or fixtures.

## 8. Compatibility Testing for Reused Modules

Shared modules may be invoked by many root modules. A seemingly minor change to an input or output can break other consumers.

For example, a module previously accepted:

```hcl
private_subnet_ids = ["subnet-a", "subnet-b"]
```

Then the team changes the interface to:

```hcl
private_subnets = {
  az_a = "subnet-a"
  az_b = "subnet-b"
}
```

This is a breaking input structure change. Every consumer passing `private_subnet_ids` will need updating. Before releasing a new version, the team should:

1. Identify all root modules and services using the module.
2. Write tests for the new interface and critical behaviors.
3. Consider retaining the legacy input during a transition period if backward compatibility is needed.
4. Update consumers incrementally and run integration tests.
5. Remove legacy inputs/outputs only in a version with an announced breaking change.
6. Document the module version and upgrade instructions.

Module tests should verify both expected outputs and invalid input cases. A test that only checks "plan succeeded" can miss logic bugs or breaking interface changes.

## 9. Integration Testing with Real Providers

Mock providers enable fast testing, but they do not emulate full cloud API behavior. Aspects requiring real-provider verification include:

- Whether APIs accept resource attributes and relationships.
- Whether IAM or service identities hold sufficient permissions for planned actions.
- Whether resources are created in the right account, region, and network.
- Whether actual outputs have expected formats and reference the right resources.
- Whether destroy, replace, and update behaviors meet requirements.
- Whether security policies are enforced as intended.

Integration tests should use dedicated accounts/projects, non-sensitive data, identifying resource tags, and least-privilege permissions. A post-test cleanup plan and cost limits are mandatory. Never run apply tests in production just to validate a module.

Reference pipeline:

```mermaid
flowchart TD
    A["Pull request"] --> B["fmt and validate"]
    B --> C["Policy and secret checks"]
    C --> D["Unit tests for expressions and validations"]
    D --> E["Module tests with mock provider"]
    E --> F["Integration tests in test account"]
    F --> G["Target environment plan"]
    G --> H["Review and approval"]
    H --> I["Apply via pipeline"]
```

Not every pull request needs to provision real resources. Mock tests can run frequently, while integration tests can run on a schedule or for changes affecting providers, resource lifecycles, or interfaces.

## 10. Testing Error Conditions and Boundary Cases

A module may work with sample inputs yet fail on boundary values. Tests should cover:

| Case | Expected Outcome |
|---|---|
| Valid CIDR | Validation accepts |
| Malformed CIDR | Validation rejects with a clear message |
| Empty AZ list | Rejected if the module requires at least one AZ |
| Duplicate AZs | Rejected to avoid duplicate map keys |
| Subnet CIDR count mismatches AZ count | Rejected |
| Name with whitespace or uppercase letters | Normalized according to contract |
| Output has wrong element count | Test assertion fails |
| Consumer using legacy output | Compatibility check or upgrade required |

Catch errors at the right layer. Invalid inputs should be stopped by validations; resource prerequisites should be expressed via preconditions; module behavior and outputs should be verified via tests. Letting an error surface only during a provider API call slows feedback and complicates diagnosis.

## 11. Bringing Tests into CI/CD

CI should run the same baseline check suite on every pull request so results remain comparable and reproducible.

A minimal test setup might run:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
```

In repositories with multiple root modules, pipelines must run commands inside each root module's directory. Do not run `terraform init` against a production backend solely to run syntax checks.

Pipelines should record test results, Terraform version, lock files, and commit SHA. If tests fail, the pull request must not be considered passing. For integration tests, isolate test credentials and backends from real environments.

Tests should be reliable:

- Do not depend on production resources.
- Do not require real secrets for mock tests.
- Use reproducible fixtures and non-sensitive data.
- Do not rely on execution order between tests unless explicitly declared.
- Clean up test resources and handle cleanup failures.
- Keep assertions focused on contract behavior rather than fragile internal details.

## 12. Common Mistakes When Testing IaC Modules

- **Running only `terraform validate`:** a valid configuration does not prove logic or outputs are correct.
- **Testing only one input set:** misses boundary errors, duplicates, or missing values.
- **Not testing outputs:** consumers might receive empty lists or wrong ordering.
- **Confusing check blocks with blocking gates:** check failures are warnings; mandatory constraints require validations or pre/postconditions.
- **Mocking too many details:** tests may assert synthetic data that fails to reflect real APIs.
- **Using real providers for every test:** makes suites slow, costly, and environment-dependent.
- **Ignoring compatibility:** interface changes break root modules pinned to older assumptions.
- **Letting tests provision in real accounts:** can incur costs or unintended impacts.
- **Printing sensitive values in logs:** test reports can become secret-leakage vectors.
- **Asserting only that a run succeeded:** tests must verify concrete outputs and critical invariants.

## 13. Module Test Review Checklist

Before releasing a module or modifying its interface, reviewers can confirm:

- [ ] Data types and descriptions for all inputs are clear.
- [ ] Validations cover invalid values and cross-variable relationships.
- [ ] Key expressions have tests for normal and boundary cases.
- [ ] Resources include preconditions/postconditions where invariants are mandatory.
- [ ] Check blocks are used only for warnings/monitoring, not in place of validation.
- [ ] Outputs have clear descriptions, stable shapes, and predictable ordering.
- [ ] Tests verify output counts, values, and semantics.
- [ ] Module tests run with mock providers where appropriate.
- [ ] Integration tests use isolated test accounts/projects and perform cleanup.
- [ ] Tests neither print secrets nor depend on production data.
- [ ] Interface changes have been evaluated against existing consumers.
- [ ] CI runs tests using the pinned Terraform version and locked dependencies.

## Conclusion

Testing expressions, modules, and input/output contracts catches defects before configurations impact real infrastructure. Type constraints and variable validations protect inputs; preconditions and postconditions enforce resource conditions; `terraform test` verifies expressions, module behavior, and outputs via assertions, optionally paired with mock providers to avoid cloud API calls. Integration testing remains necessary for behaviors relying on real providers, but it should run in controlled test environments. When tests cover normal, boundary, error, and interface-compatibility cases, IaC modules become far easier to reuse and safer to evolve.
