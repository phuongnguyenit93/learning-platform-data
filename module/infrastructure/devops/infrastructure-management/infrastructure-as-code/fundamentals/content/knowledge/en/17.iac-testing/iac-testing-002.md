# Formatting, Syntax Parsing, and Configuration Validation

Infrastructure as Code (IaC) also needs to be checked before it is used to modify infrastructure. A missing brace, a misspelled attribute name, or an incompatible data type can halt a pipeline mid-run; hard-to-read configurations cause reviewers to miss critical changes. Therefore, initial verification should include code formatting, syntax parsing, and configuration validation.

These three activities serve distinct purposes. Formatting keeps code consistent and readable. Syntax parsing determines whether code conforms to the grammar of the configuration language. Validation verifies that the configuration is structurally consistent and conforms to the schemas provided by the tool and providers. They catch many defects early, before the team needs to inspect a plan or apply changes to real infrastructure.

In the `DEVOPS_IAC_FUNDAMENTALS` module, these checks form the foundation of the IaC testing workflow: configurations must be easy to review, reproducibly verifiable, and integrable into CI/CD. Examples use Terraform/HCL; OpenTofu and other IaC tools have similar commands, though exact syntax, options, and versions should be verified.

## 1. Three Initial Check Layers

| Activity | Question to Answer | Examples of Defects Caught |
|---|---|---|
| Formatting | Does the code follow a uniform presentation convention? | Inconsistent indentation, whitespace, or line-break styles |
| Syntax parsing | Does the code structure conform to the language grammar? | Missing `}`, mismatched quotes, unclosed blocks, or invalid expressions |
| Validation | Is the configuration consistent and aligned with tool/provider schemas? | Missing required attributes, wrong argument names, type mismatches, or invalid references |

These layers complement one another. A formatter does not prove business-logic correctness; a parser does not confirm resources can be provisioned on the cloud; validate does not replace reviewing a plan and target environment. Understanding the scope of each command prevents over-interpreting a PASS result.

## 2. Formatting Code with `terraform fmt`

Formatting standardizes presentation without changing configuration semantics. With Terraform, `terraform fmt` formats configuration files according to canonical HCL and Terraform style conventions.

Run inside the module directory:

```shell
terraform fmt
```

By default, the command finds Terraform configuration files in the current directory and rewrites them if formatting is needed. Useful options include:

```shell
# Check without modifying files
terraform fmt -check

# Show diffs if files are not properly formatted
terraform fmt -check -diff

# Recursively check subdirectories
terraform fmt -check -recursive
```

In CI, use `-check` so the job fails when files are unformatted. Developers can run `terraform fmt -recursive` locally, review the diff, and commit formatting updates alongside intentional code changes.

### Why Automate Formatting?

- Reduces unnecessary diffs in pull requests.
- Helps reviewers focus on logic and resource attribute changes.
- Minimizes debates over indentation or alignment styles.
- Keeps presentation consistent across modules written by multiple authors.
- Can be checked quickly in pipelines without accessing cloud APIs.

Example before formatting:

```hcl
resource "example_server" "api" {
name="api"
instance_type="small"
tags={environment="development",managed_by="terraform"}
}
```

After running the formatter, the code is presented in a cleaner, more readable structure:

```hcl
resource "example_server" "api" {
  name          = "api"
  instance_type = "small"
  tags = {
    environment = "development"
    managed_by  = "terraform"
  }
}
```

Resource names and attributes in this example are illustrative, not a specific provider's schema.

### Formatter Is Not a Validator

`terraform fmt` focuses on HCL formatting. It may report an error if it cannot parse a structure to format it, but a successful formatter run does not mean the configuration is schema-valid or deployable.

For example, a syntactically valid attribute that does not exist in a resource schema will still pass formatting. Thus, the formatter must be paired with `terraform validate` and other appropriate checks.

## 3. HCL Syntax Parsing

Syntax parsing is the process of reading code and verifying that tokens, expressions, blocks, and delimiters form a grammatically valid structure.

In Terraform, HCL uses elements such as:

- blocks, such as `resource`, `variable`, `output`, `provider`, and `module`;
- arguments in `name = expression` form;
- objects and lists;
- conditional expressions, operators, and functions;
- references to variables, locals, resources, and outputs;
- interpolated strings and templates.

Example configuration with a syntax error:

```hcl
resource "example_server" "api" {
  name = "api"
  tags = {
    environment = "development"
  # missing closing block brace
```

The parser may report a location near where the structure becomes invalid. When fixing, inspect both outer and nested blocks because a missing brace earlier in the file can cause the error message to appear on a later line.

### Common Syntax Errors

| Error | Invalid Example | How to Check / Fix |
|---|---|---|
| Missing closing brace | `{` block without matching `}` | Check brace pairs and block scope |
| Mismatched quotes | `name = "api` | Close strings and properly escape special characters |
| Invalid object/list syntax | Wrong delimiters used | Check `[]`, `{}`, commas, and expressions |
| Malformed expressions | Incomplete operator or conditional | Check operators, precedence, and data types |
| Argument outside block | Resource attribute placed at wrong nesting level | Place arguments inside the correct block per schema |
| Interpolation/template error | Template string with invalid symbols | Check `${...}`, directives, and escape sequences |

### Editor and Language Server Support

Editors with HCL support or the Terraform language server can provide syntax highlighting, attribute auto-completion, reference navigation, and real-time diagnostics while typing. This serves as a fast feedback loop during development.

However, editor results can vary depending on extension versions, language server versions, downloaded provider schemas, and workspace settings. Pipelines must still run standard verification commands for consistent, traceable results.

## 4. Initializing Dependencies Before Validation

Terraform needs the corresponding providers and modules to fully understand a configuration. Before running `terraform validate`, the working directory must be initialized with `terraform init`.

In CI, when only checking configuration structure without accessing backend state, you can run:

```shell
terraform init -backend=false -lockfile=readonly
terraform validate
```

Meaning:

- `terraform init` prepares the working directory, downloads or locates required providers/modules, and resolves dependencies.
- `-backend=false` skips backend initialization for static checking; it does not read or write state from the backend.
- `-lockfile=readonly` enforces using the existing dependency lock file and prevents CI from silently updating it.
- `terraform validate` checks syntax and consistency of the initialized configuration.

Init may still need network access to registries or module/provider sources. If dependencies are not cached, the runner must have appropriate network connectivity and access permissions. `-backend=false` does not mean all network operations are disabled.

### Managing Dependency Versions

Validation results can differ if machines use different provider or module versions. To reduce drift:

- declare `required_version` for Terraform when a module has version requirements;
- declare source and version constraints for providers;
- commit `.terraform.lock.hcl` for root modules when using Terraform;
- in CI, use `-lockfile=readonly` to detect unreviewed dependency changes;
- avoid running `terraform init -upgrade` in routine check jobs when the goal is reproducing locked dependencies;
- update providers/modules in dedicated changes, review release notes, and test compatibility.

Example:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    example = {
      source  = "vendor/example"
      version = "~> 4.2"
    }
  }
}
```

The constraints in this example are illustrative. Projects should choose versions compatible with their modules, providers, and actual deployment environments.

## 5. Validating Configuration with `terraform validate`

`terraform validate` checks Terraform configuration for syntax and internal consistency. It can catch issues such as:

- resources or data sources using arguments not present in the schema;
- missing required arguments according to the schema;
- incompatible data types;
- references to nonexistent resource names, variables, or locals;
- invalid block structures or expressions;
- provider/module configurations inconsistent with initialized dependencies.

Run:

```shell
terraform validate
```

If valid, Terraform returns a success confirmation. If errors exist, the output identifies the file, line, and diagnostic details for the developer to fix.

### What Does Validate Not Check?

`terraform validate` is not a trial deployment and does not prove that infrastructure can be created successfully. It does not replace checks that depend on the actual state and conditions of the target environment.

Typically, validate does not verify:

- whether current credentials have permissions to create resources in the target account;
- whether quotas or service limits are sufficient;
- whether a resource name is already in use by another object;
- whether a data source will return expected data at deployment time;
- whether actual environment-specific variable values satisfy all validations;
- whether changes are safe from an operational, cost, or security perspective.

Validate checks validation expressions and configuration structure, but it does not replace evaluating concrete input values for a given run. To verify real inputs and query providers, run plan in the proper environment with appropriate permissions.

## 6. Distinguishing Validate, Plan, and Apply

These commands have distinct roles in the workflow:

| Command | Purpose | Modifies Infrastructure? | Depends on Target Environment? |
|---|---|---|---|
| `terraform fmt -check` | Check formatting | No | No |
| `terraform validate` | Check syntax and configuration consistency | No | No target infrastructure access needed; requires initialized dependencies |
| `terraform plan` | Compute proposed changes based on config, state, and providers | Does not apply proposed changes | Usually yes, as it may read state and call provider APIs |
| `terraform apply` | Execute changes per the plan | Yes | Yes |

A configuration can pass `fmt` and `validate` yet still fail during plan due to permissions, quotas, data sources, state, or APIs. A plan can succeed yet apply can still fail if platform conditions change between the two steps.

Therefore, execute checks in order of increasing dependency: validate the code first, then use state and target environments to generate a plan. Apply should only proceed according to the appropriate review and approval process.

## 7. Checking Variables and Input Values

Declaring types and validation rules defines a module's contract. However, you must distinguish between checking expressions and checking actual values passed at runtime.

Example:

```hcl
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

variable "instance_count" {
  description = "Number of servers to create"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count must be a positive integer."
  }
}
```

`terraform validate` can check declaration structure and validation expressions. When running plan with real values, Terraform evaluates validation conditions against the provided values. If a variable has no value yet or depends on runtime data, evaluation timing depends on how the variable and expressions are used.

Do not pass secret values on the command line or in log files for convenience during checks. Use a secret manager or CI/CD sensitive variables, restrict access, and avoid printing values to the console.

## 8. Checking Modules and Directory Structure

In a repository with multiple modules, checks must run at the right scope. Each module may have different provider requirements, module sources, and lock files. Running a command at the repository root does not automatically validate subdirectories if they are independent root configurations.

Example structure:

```text
infrastructure/
  environments/
    development/
    production/
  modules/
    network/
    compute/
    database/
```

`environments/development` and `environments/production` may be two independent root modules; directories under `modules/` are child modules invoked from a root. You need to identify which modules are initialized and checked independently, and which are validated when called by a root.

One approach is to run init/validate in each root configuration. For shared child modules, you can create a small test configuration or call the module from a root test fixture to validate schemas and variable passing.

Do not assume a single `terraform validate` in a parent directory checks every subdirectory. Design the pipeline to iterate over the list of managed root modules and record results for each.

## 9. Combining Formatter, Validator, and Linter

Formatter and validator are baseline steps. Teams often add linters or static analyzers to check conventions and potential bugs.

| Tool | Common Role | Example Checks |
|---|---|---|
| `terraform fmt` | HCL formatting | Standard presentation rules |
| `terraform validate` | Structure and schema checks | Valid arguments, types, references, and blocks |
| TFLint | Lint Terraform configs against rules and plugins | Conventions, suspicious configs, or provider-specific attributes |
| Checkov or similar policy/static analysis tools | Analyze configs against security and compliance rules | Encryption, public exposure, overly broad permissions, or risky configs |
| Editor / language server | Feedback while authoring code | Syntax diagnostics, completion, and navigation |

Lint and policy tools differ in rule sets, versions, and coverage. Results must be tuned to the platform, risk level, and organizational standards. Do not enable a massive rule set without understanding warnings, as false positives can cause teams to ignore critical findings.

Linters and policies do not replace validate. They inspect complementary dimensions such as conventions, dangerous settings, or security requirements.

## 10. Integrating into CI/CD

Format, init, and validate steps are well-suited to run automatically whenever a pull request is opened or updated. They provide fast feedback and do not require permissions to apply changes to production infrastructure.

Conceptual pipeline example:

```yaml
jobs:
  validate-iac:
    steps:
      - checkout: source
      - setup: pinned_terraform_version
      - run: terraform fmt -check -recursive
      - run: terraform init -backend=false -lockfile=readonly
      - run: terraform validate
```

This is vendor-neutral pseudocode. Real configurations must use the respective CI/CD platform's job/step syntax and execute inside the exact root module directories.

### Job Design Principles

- Use a pinned CLI version recorded in the repository or runner image.
- Enforce lock files so dependencies cannot change silently in CI.
- Run the formatter in check mode so the job does not silently rewrite files.
- Initialize dependencies while skipping the backend if the step only validates configuration.
- Never grant production credentials to format/validate jobs.
- Preserve logs and diagnostics sufficient for developers to fix issues.
- Run checks for every root module affected by the change.
- Set timeouts and use controlled dependency caching for job stability.

### Machine-Readable Validate Output

Terraform supports `terraform validate -json` to output diagnostics in JSON format. Pipelines can parse validity status, error/warning counts, and diagnostic details to display annotations or summarize results.

```shell
terraform validate -json
```

When using JSON output, pipelines must inspect both the exit code and diagnostic contents. Do not merely grep for a string like `Success` in plain-text output, as wording can change and may not reflect all issues.

## 11. Troubleshooting Check Failures

When a step fails, address it at the appropriate layer rather than making random edits across the codebase.

1. **Formatter fails:** run the formatter locally, inspect the diff, verify changes are strictly stylistic, and commit.
2. **Parser reports an error:** inspect the error location and surrounding block structures; verify braces, quotes, and expressions.
3. **Init fails:** check provider/module sources, network connectivity, registry permissions, version constraints, and lock files.
4. **Validate fails:** read diagnostics, identify the offending resource/module and attribute, and compare against the schema of the pinned provider version.
5. **Plan fails after validate:** inspect backend, state, environment variables, API permissions, quotas, data sources, and real resource status.

Do not resolve errors by deleting the lock file or automatically upgrading all dependencies to the latest version. That can alter the test environment and mask the root cause.

## 12. Common Mistakes

| Mistake | Why It Happens | How to Improve |
|---|---|---|
| Running only `terraform fmt` and assuming config is correct | Formatter does not validate schemas or deployability | Run init and validate as well |
| Running validate before init | Required providers/modules are not yet downloaded or prepared | Initialize the working directory first |
| Not committing `.terraform.lock.hcl` | Different machines may pick different dependency versions within constraints | Commit lock files and enforce them in CI |
| Using `init -upgrade` in every pipeline | Dependencies may change unintentionally | Only upgrade in reviewed dependency-update changes |
| Treating validate as a production value check | Validate does not verify all runtime inputs or real environment state | Run plan with proper variables, state, and permissions |
| Checking only the root directory | Misses other root modules or independent modules | Iterate through affected root modules |
| Granting broad cloud permissions to validate jobs | Increases blast radius if job or dependencies are compromised | Use init `-backend=false` and avoid unnecessary apply permissions |
| Habitually ignoring linter warnings | Important warnings get overlooked | Categorize rules, set thresholds, and document justified exceptions |

## 13. Recommended Practice Workflow

For an IaC change, apply this baseline checking sequence:

1. Identify all root modules affected by the change.
2. Verify CLI versions and dependency lock files.
3. Run `terraform fmt -check -recursive`.
4. Run `terraform init -backend=false -lockfile=readonly` in each relevant root module.
5. Run `terraform validate` and collect diagnostics.
6. Run linters/static analysis per team rule sets.
7. Fix issues, re-run checks, and update the pull request.
8. Once static checks pass, proceed to plan with the proper backend, variables, and environment under a separate review process.

Format, init, and validate steps can run automatically on pull requests. State and cloud API access should only be granted to jobs that genuinely require them.

## 14. Self-Check

For a pull request modifying a network module, answer:

- What does `terraform fmt -check` verify, and what does it not verify?
- Which errors does the parser catch before the tool needs to read provider schemas?
- Why is `terraform init` required before `terraform validate`?
- What do `-backend=false` and `-lockfile=readonly` control in CI?
- Does validate prove the production account has enough quota and credentials have permission to create subnets?
- When should plan be run with actual environment variables?
- How do you ensure all affected root modules are checked?
- Why should format/validate jobs not hold production apply permissions?

By clearly distinguishing formatting, syntax, and validation, teams can detect configuration errors early, keep IaC consistent, and produce reliable check results for subsequent planning, review, and deployment stages.
