# Formatting Code with terraform fmt and Checking with terraform validate

Terraform provides two fundamental commands to keep HCL configurations consistent and catch errors before planning deployments: `terraform fmt` and `terraform validate`. `fmt` standardizes the formatting of Terraform files; `validate` checks whether the configuration is syntactically valid and structurally consistent.

These two commands commonly appear at the start of local workflows and in CI. They help teams catch errors early, make diffs easier to review, and keep Terraform modules aligned with shared conventions. However, a passing `validate` result does not guarantee that infrastructure can actually be deployed: you still need to check inputs, permissions, actual state, and the plan.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain the purpose and scope of `terraform fmt` and `terraform validate`.
- Format a single file or an entire directory tree using `terraform fmt`.
- Use `-check`, `-diff`, and `-recursive` to verify formatting without modifying files.
- Initialize a configuration for validation using `terraform init -backend=false`.
- Read and resolve syntax, reference, data type, and module structure errors.
- Validate individual root modules and standalone examples in a repository.
- Organize the order of fmt, init, validate, and plan in CI.
- Distinguish static checks from checks that require provider APIs, credentials, or infrastructure state.

## 2. Configuration Verification Workflow

A basic verification loop typically consists of:

1. Formatting HCL files so diffs are easy to read.
2. Initializing providers and modules required by the current configuration.
3. Running validate to catch structural and reference errors.
4. Fixing errors, re-running checks, and reviewing the diff.
5. Proceeding to `terraform plan` when input values and infrastructure changes need to be checked.

```mermaid
flowchart TD
  A[Edit Terraform files] --> B[terraform fmt]
  B --> C[Review formatting diff]
  C --> D[terraform init -backend=false]
  D --> E[terraform validate]
  E --> F{Configuration valid?}
  F -- No --> G[Fix HCL or reference errors]
  G --> B
  F -- Yes --> H[Review and run terraform plan]
```

`fmt` and `validate` complement each other. A file can be formatted properly yet still reference a nonexistent resource. Conversely, a configuration can pass validation while having inconsistent formatting.

## 3. Formatting Code with `terraform fmt`

### 3.1. What Does `terraform fmt` Do?

`terraform fmt` reads Terraform configuration files and rewrites them according to canonical HCL/Terraform formatting rules. The command typically standardizes:

- Indentation inside blocks and objects.
- Whitespace around `=` signs.
- Vertical alignment of consecutive assignments within a block.
- Presentation of lists, maps, arguments, and multi-line expressions.
- Certain other formatting details depending on the Terraform CLI version.

Example before formatting:

```hcl
resource "aws_instance" "app" {
ami=var.ami_id
instance_type="t3.small"
tags={Name="orders-api",Environment="dev"}
}
```

After running `terraform fmt`, the configuration may be formatted as follows:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
  tags = {
    Name        = "orders-api"
    Environment = "dev"
  }
}
```

Formatting does not change expression meaning or the intended behavior of the configuration. The goal is to bring presentation to a common standard so readers can focus on substantive changes.

### 3.2. Formatting the Current Directory

Run the command inside the root module directory:

```bash
terraform fmt
```

The command formats Terraform files in the current directory and writes changes back to those files. Because this operation modifies files, review `git diff` afterward to confirm only expected formatting changes occurred.

```bash
git diff -- "*.tf" "*.tf.json"
```

Do not run the command from an unclear directory scope. If a repository contains multiple modules or examples, identify the target directories beforehand to avoid unintended diffs.

### 3.3. Recursive Formatting with `-recursive`

When a repository contains child modules or examples across multiple directories, use `-recursive` so Terraform finds and formats files inside subdirectories:

```bash
terraform fmt -recursive
```

Example repository:

```text
terraform-project/
  main.tf
  variables.tf
  outputs.tf
  modules/
    network/
      main.tf
      outputs.tf
    security/
      main.tf
  examples/
    minimal/
      main.tf
    complete/
      main.tf
```

Running `terraform fmt -recursive` from `terraform-project/` formats Terraform files throughout that directory tree. This is useful when standardizing the entire repository before opening a pull request.

`-recursive` only expands the file search scope for formatting. It does not merge all subdirectories into a single root module; each configuration directory retains its module boundaries according to Terraform rules.

### 3.4. Checking Formatting Without Modifying Files: `-check`

In CI, you usually want to detect unformatted files and require the author to fix them on the working branch. Use `-check` to verify formatting without rewriting files:

```bash
terraform fmt -check
```

For repositories with multiple directories:

```bash
terraform fmt -check -recursive
```

If any file does not match the canonical format, the command returns a non-zero exit code so CI marks the check step as failed. `-check` does not modify files automatically. The author can run `terraform fmt -recursive` locally, review the diff, and commit the formatting changes.

### 3.5. Showing Differences with `-diff`

You can combine `-diff` with `-check` to display what Terraform wants to change:

```bash
terraform fmt -check -diff -recursive
```

`-diff` is helpful in CI because the logs show which lines are improperly formatted. It helps reviewers identify the issue without running file-writing commands on the runner.

### 3.6. Commonly Used Options

| Option | Purpose | Modifies Files? |
|---|---|---|
| `terraform fmt` | Format files in the current directory | Yes |
| `-recursive` | Search for files in subdirectories | Depends on combined flags |
| `-check` | Check whether files are properly formatted | No |
| `-diff` | Display formatting diffs | Follows write mode of the command; combine with `-check` to only inspect |
| `-list=false` | Suppress printing the list of changed filenames | Does not determine whether files are written |

You can view the options supported by your current CLI with:

```bash
terraform fmt -help
```

### 3.7. When Should You Format?

Appropriate times include:

- After creating or editing `.tf`/`.tf.json` files.
- Before committing changes.
- Before opening a pull request.
- In CI to ensure all changes adhere to the same convention.
- When upgrading the Terraform CLI version if updated formatter rules produce diffs.

The formatter's output can change between Terraform versions. Teams should standardize the CLI version used on developer machines and in CI, for example via a version manager or a pinned runner image.

## 4. Validating Configuration with `terraform validate`

### 4.1. What Does `terraform validate` Check?

`terraform validate` checks whether the Terraform configuration in the current working directory is syntactically and structurally valid. Checks typically include:

- HCL syntax and block structure.
- Whether resource, data source, and module names and references are properly declared.
- Whether attributes or arguments match the installed provider schemas.
- Whether expressions can be parsed and type-checked within the available data.
- Whether module calls and provider configurations are structurally valid.

Example error referencing a nonexistent local value:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = local.instance_szie
}
```

`local.instance_szie` is misspelled relative to the intended local value. Validate can detect the invalid reference before the configuration is used to create a plan.

### 4.2. Initializing Before Running validate

Normally you need to run `terraform init` before `terraform validate` to download the required providers and modules. In configuration-checking environments, you can skip backend initialization with `-backend=false`:

```bash
terraform init -backend=false
terraform validate
```

`-backend=false` instructs Terraform to initialize the working directory without connecting to or configuring a remote backend. The command can still download providers and modules from registries or declared sources, so the runner needs network access to those sources.

For configurations using a provider lock file, manage `.terraform.lock.hcl` in the repository according to team policy. This file records selected provider versions and checksums so initializations remain consistent. Do not edit the lock file manually.

### 4.3. Running validate

In an initialized root module directory:

```bash
terraform validate
```

When the configuration is valid, the CLI returns a success message. If there are errors, the message usually points to the file, line, and relevant location. Fix errors near their source, then re-run validate to confirm.

### 4.4. Reading Error Messages

A validate error typically contains these parts:

- Error type or summary message.
- File path and line/column numbers.
- The relevant configuration snippet.
- An explanation of why the expression or structure is invalid.

Illustrative syntax error example:

```text
Error: Missing required argument

  on main.tf line 12, in resource "aws_instance" "app":
  12: resource "aws_instance" "app" {

The argument "ami" is required, but no definition was found.
```

When encountering an error, check the indicated block first, then check related variables, modules, or provider schemas. Do not fix errors by adding arbitrary values just to make validate pass; values must meet actual infrastructure requirements.

## 5. What `terraform validate` Does Not Guarantee

Validate is a static configuration check within an initialized context. It does not replace `terraform plan` or integration testing.

| What validate Can Check | What validate Cannot Prove |
|---|---|
| HCL syntax and structure | Whether resources can be successfully created on the cloud |
| References to variables, locals, resources, and modules | Whether the caller has sufficient API permissions |
| Installed provider schemas | Whether remote resource names or IDs exist |
| Validity of many expressions in the configuration | Whether real quotas, billing, or policies allow deployment |
| Module structure within the configuration | Whether the resulting plan is safe or zero-downtime |

For example, `validate` may accept a configuration using `var.ami_id` that is valid as an expression. It does not guarantee that the AMI exists in the selected region or that the account has permission to use it. Those conditions must be checked when running a plan with the appropriate provider and credentials.

Specific input values and value-dependent validation rules are typically evaluated when Terraform has actual values, usually during a plan. Therefore, a configuration can pass `terraform validate` and still fail during plan due to missing variables, wrong value types, or failed variable validations.

## 6. Checking Multiple Modules and Examples

### 6.1. Distinguishing Module Sources from Root Modules

Terraform treats the current working directory as the root module. A subdirectory is only processed as a child module when called from the configuration via a `module` block and `source`.

When running `terraform validate` in the root module, Terraform validates the root configuration and the child modules called by that configuration. However, standalone example directories are usually separate root modules; each example must be initialized and validated individually.

### 6.2. Example Commands for Each Root Module

Suppose the repository has this structure:

```text
terraform-module/
  main.tf
  variables.tf
  outputs.tf
  examples/
    minimal/
      main.tf
    complete/
      main.tf
  modules/
    network/
      main.tf
```

You can validate the root module:

```bash
terraform init -backend=false
terraform validate
```

Then validate the minimal example:

```bash
terraform -chdir=examples/minimal init -backend=false
terraform -chdir=examples/minimal validate
```

And the complete example:

```bash
terraform -chdir=examples/complete init -backend=false
terraform -chdir=examples/complete validate
```

`-chdir` tells Terraform to run the command in the specified directory. Each root module can have its own set of providers, modules, and lock file; do not assume that running init at the repository root automatically initializes every standalone example.

### 6.3. Do Not Confuse `fmt -recursive` with Recursive validate

`terraform fmt -recursive` has a recursive flag to format files across a directory tree. `terraform validate` has no equivalent `-recursive` option to automatically walk through all standalone root module directories.

For repositories with multiple examples, explicitly list the directories to check in CI or use a job matrix. This makes it clear which root modules were initialized and validated successfully.

## 7. Organizing Verification Steps in CI

### 7.1. Basic Pipeline

A basic CI job can run commands in this order:

```bash
# 1. Check formatting across the entire repository
terraform fmt -check -diff -recursive

# 2. Initialize the root module without configuring the remote backend
terraform init -backend=false

# 3. Validate the configuration
terraform validate
```

The `fmt` step needs neither providers nor credentials. The `init` step may require network access to download providers/modules. The `validate` step uses the components prepared by init.

### 7.2. Example GitHub Actions Workflow

The following example illustrates a root module verification job. In real projects, pin action and Terraform CLI versions according to your team's security and dependency update policies:

```yaml
name: Terraform checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8

      - name: Check formatting
        run: terraform fmt -check -diff -recursive

      - name: Initialize without backend
        run: terraform init -backend=false

      - name: Validate configuration
        run: terraform validate
```

The version in the example is an illustrative value; choose a version supported by the project and keep it synchronized across developer machines, CI, and deployment environments. When changing the Terraform version, review any diffs produced by the formatter and re-run checks.

### 7.3. Checking Multiple Examples in CI

For a module repository, you can create separate steps for each example:

```yaml
- name: Validate minimal example
  working-directory: examples/minimal
  run: |
    terraform init -backend=false
    terraform validate

- name: Validate complete example
  working-directory: examples/complete
  run: |
    terraform init -backend=false
    terraform validate
```

When adding a new example, add that directory to the check list. If there are many examples, use a job matrix so each root module is initialized and validated independently.

Do not pass production credentials into a job that only runs fmt/validate. If you need to check a plan or call real APIs, create a separate job with least-privilege permissions, a sandbox environment, and an appropriate approval workflow.

## 8. Combining fmt, validate, and plan

These three steps verify different layers:

| Command | Question Answered |
|---|---|
| `terraform fmt -check` | Are the files following canonical formatting? |
| `terraform validate` | Is the configuration syntactically and structurally valid? |
| `terraform plan` | Given the current inputs, providers, credentials, and state, what changes does Terraform intend to make? |

A more complete workflow might look like:

```bash
terraform fmt -check -diff -recursive
terraform init
terraform validate
terraform plan -out=review.tfplan
terraform show review.tfplan
```

At the plan step, the backend and authentication credentials typically must be configured for the target environment. Plan can query APIs, read remote state, and detect real-world changes. Therefore, do not use plan as a blanket replacement for validate on every pull request if the pipeline lacks appropriate permissions or environment access.

For jobs that only check HCL quality, `init -backend=false` is usually more suitable. For deployment or plan-checking jobs, use the proper backend and apply controlled access permissions.

## 9. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Running `terraform validate` before init | Providers or modules are not installed yet | Run `terraform init -backend=false` first |
| Thinking fmt checks logic | The formatter only standardizes layout | Also run validate and plan as appropriate |
| Running `fmt -check` expecting files to be fixed automatically | `-check` only checks formatting | Run `terraform fmt` to write formatting changes |
| Only formatting the root directory | Misses files in modules or examples | Use `-recursive` from the appropriate repository directory |
| Thinking validate checks cloud APIs | Validate does not verify permissions, quotas, or remote resources | Run plan in an appropriate environment with valid credentials |
| Validating only the root module while skipping examples | Standalone examples are separate root modules | Init and validate each example separately |
| CI uses a different Terraform version than developer machines | Formatter or schemas may differ | Pin and synchronize the CLI version |
| Init in CI unexpectedly changes the lock file | Runner picks a newer provider or lock file is unmanaged | Review the lock file and follow an intentional dependency workflow |
| Using production credentials for validate | Static checks do not require production deployment permissions | Separate validate jobs from plan/apply jobs |

## 10. Recommended Troubleshooting Workflow

When CI fails, handle it in order:

1. Identify which step failed: fmt, init, or validate.
2. If fmt failed, run `terraform fmt -recursive` in the development environment.
3. Review the diff to confirm only formatting changes exist, then commit.
4. If init failed, check `required_providers`, module sources, the lock file, network connectivity, and registries.
5. If validate failed, read the reported file/line and fix the HCL or reference error.
6. Re-run with the same Terraform version and the same root module scope.
7. Once fmt/init/validate pass, proceed to review the plan if the change requires checking infrastructure impact.

Do not fix errors by deleting CI checks or bypassing validate. If a provider or module does not yet support the current CLI version, determine the compatible version and update constraints in a controlled manner.

## 11. Practice Roadmap

You can practice on a sandbox Terraform repository:

| Step | Practice | Expected Result to Verify |
|---|---|---|
| 1. Create an unformatted file | Intentionally omit indentation and spaces in a block | See the diff from `terraform fmt -check -diff` |
| 2. Format the file | Run `terraform fmt` | File is standardized and diff is clean |
| 3. Format recursively | Add an unformatted file inside `modules/` | `terraform fmt -recursive` handles subdirectories too |
| 4. Check syntax | Introduce a controlled HCL error | `terraform validate` pinpoints the error location |
| 5. Check references | Reference a nonexistent local or output | Validate reports a reference error |
| 6. Initialize without backend | Run `terraform init -backend=false` | Providers/modules are prepared without initializing a remote backend |
| 7. Validate examples | Run init and validate inside each `examples/` directory | Each standalone root module is validated |
| 8. Integrate into CI | Add fmt and validate to pull requests | Pull request fails on formatting or configuration errors |

## 12. Pre-Merge Checklist

- [ ] Terraform CLI version matches across developer machines and CI.
- [ ] `terraform fmt -check -diff -recursive` succeeds.
- [ ] Diff contains no unintended formatting changes outside scope.
- [ ] Root module was initialized before running validate.
- [ ] `terraform validate` succeeds in the correct directory.
- [ ] Standalone examples and other root modules have been checked separately.
- [ ] Provider requirements and `.terraform.lock.hcl` are managed intentionally.
- [ ] CI does not require production credentials for fmt/validate steps.
- [ ] Validation errors are fixed at the source, not bypassed.
- [ ] If plan is needed, the environment's proper backend, inputs, and credentials are used.

## 13. Self-Assessment Questions

1. What aspects of an HCL file does `terraform fmt` standardize?
2. What is the difference between `terraform fmt -recursive` and `terraform fmt -check`?
3. When should `-check` be combined with `-diff`?
4. Why is `terraform init -backend=false` needed before `terraform validate`?
5. What can validate check, and what can it not guarantee about real infrastructure?
6. Why must each standalone example in `examples/` be initialized and validated separately?
7. Why should CI use the same Terraform version as the development environment?
8. When do you need to proceed from validate to plan?

Learners are ready to apply the CLI workflow when they can format an entire repository, read and fix validate errors, explain the limits of static checks, and configure CI to catch errors before changing infrastructure.