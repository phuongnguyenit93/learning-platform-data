# Passing Values via -var, -var-file, and TF_VAR Environment Variables

## 1. Why Are Multiple Ways to Pass Input Variables Needed?

Terraform uses input variables to accept values that can change between deployments or across environments. For example, the same module can create networking for development, testing, and production environments, while each environment uses a different region, CIDR, server type, subnet count, and management tags.

Declaring variables separates reusable configuration from run-specific values. Terraform provides several ways to pass those values:

- `-var` passes a single value directly on the command line.
- `-var-file` loads multiple values from a variable file.
- Environment variables prefixed with `TF_VAR_` provide values from the shell, CI/CD system, or runtime environment.

All three methods supply values to variables declared in the Terraform configuration. They differ in how they are stored, reusability, convenience in automation, and precedence order when the same variable is assigned in multiple places.

## 2. Declaring Input Variables

Before passing values, a module needs to declare variables using a `variable` block. You can specify the type, description, default value, sensitivity, and validation rules.

```hcl
variable "aws_region" {
  description = "Region where infrastructure is deployed"
  type        = string
  default     = "ap-southeast-1"
}

variable "instance_type" {
  description = "Server type for the workload"
  type        = string
  default     = "t3.small"
}

variable "environment" {
  description = "Deployment environment name"
  type        = string

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment must be dev, test, or prod."
  }
}
```

`aws_region` and `instance_type` have default values, so users can omit them if the defaults are acceptable. `environment` has no default, so Terraform needs to receive a value from another source or prompt the user when running interactively. In CI/CD, explicitly pass all required variables so pipelines do not pause waiting for input.

Variables in the configuration are referenced via `var.<variable_name>`, such as `var.aws_region`. The variable name in the `-var` flag, in `.tfvars` files, and after the `TF_VAR_` prefix must match the declared name exactly.

## 3. Passing a Single Value with `-var`

The `-var` flag passes a `variable_name=value` pair directly to the Terraform command. Multiple `-var` flags can be passed in the same command:

```bash
terraform plan \
  -var='aws_region="ap-southeast-1"' \
  -var='instance_type="t3.medium"' \
  -var='environment="test"'
```

In this example, three variables are assigned for the current planning run. The value after `=` is parsed by Terraform as an HCL expression; for strings, wrap the value in double quotes inside the argument to explicitly represent a string type. For numbers and booleans, pass the corresponding expression such as `-var='replicas=3'` or `-var='enable_monitoring=true'`.

You can use `-var` with `terraform plan`, `terraform apply`, and other Terraform commands that support input variables. This approach is suited for quickly testing a value or overriding a few variables in a specific run.

### 3.1. Passing Complex Types with `-var`

List, map, and object values are written as HCL expressions:

```bash
terraform plan \
  -var='availability_zones=["ap-southeast-1a","ap-southeast-1b"]' \
  -var='tags={Environment="test",ManagedBy="Terraform"}'
```

For nested objects, expressions can become long and hard to read. When a value has many attributes, using `-var-file` is usually easier to maintain.

### 3.2. Notes When Using PowerShell

On Windows PowerShell, you can write the command on one line or use a backtick for line continuation:

```powershell
terraform plan `
  -var 'aws_region="ap-southeast-1"' `
  -var 'instance_type="t3.medium"' `
  -var 'environment="test"'
```

PowerShell uses the backtick for line continuation. When copying the command, do not leave whitespace after the backtick because it must be the last character on the line. Pay attention to shell quoting rules so values are passed intact to Terraform.

## 4. Passing Multiple Variables with `-var-file`

`-var-file` instructs Terraform to read variable values from a file. The file has a `.tfvars` or `.tfvars.json` extension and contains values keyed by declared variable names.

Example `environments/test.tfvars` file:

```hcl
aws_region    = "ap-southeast-1"
instance_type = "t3.medium"
environment   = "test"
replicas      = 2

tags = {
  Environment = "test"
  ManagedBy   = "Terraform"
  Owner       = "platform-team"
}
```

Run Terraform with that file:

```bash
terraform plan -var-file="environments/test.tfvars"
```

A `.tfvars` file uses HCL assignment syntax, not a full Terraform configuration file. Do not place `variable`, `resource`, or `provider` blocks in this file. The file only contains assignments such as `aws_region = "..."`.

### 4.1. Using JSON Files

Terraform also reads JSON variable files with the `.tfvars.json` extension. Example `environments/test.tfvars.json`:

```json
{
  "aws_region": "ap-southeast-1",
  "instance_type": "t3.medium",
  "environment": "test",
  "replicas": 2,
  "tags": {
    "Environment": "test",
    "ManagedBy": "Terraform",
    "Owner": "platform-team"
  }
}
```

JSON files are useful when values are generated automatically by another tool or managed in a pipeline. The JSON must be valid, use double quotes for property names and strings, and does not support comments like HCL.

### 4.2. Passing Multiple Variable Files

You can specify multiple `-var-file` flags in the same command:

```bash
terraform plan \
  -var-file="environments/common.tfvars" \
  -var-file="environments/test.tfvars"
```

Terraform reads the files in the order they appear on the command line. If a variable is assigned multiple times, the value from the higher-precedence source is used; among flags of the same kind, the value provided later overrides earlier ones. Therefore, you can put shared configuration in the first file and override certain environment-specific variables in the subsequent file.

## 5. Passing Values via `TF_VAR_` Environment Variables

Terraform accepts input values from environment variables named according to the pattern `TF_VAR_<variable_name>`. For example, the Terraform variable `aws_region` can be supplied using the `TF_VAR_aws_region` environment variable.

In Bash or compatible shells:

```bash
export TF_VAR_aws_region="ap-southeast-1"
export TF_VAR_instance_type="t3.medium"
export TF_VAR_environment="test"

terraform plan
```

In Windows PowerShell:

```powershell
$env:TF_VAR_aws_region = "ap-southeast-1"
$env:TF_VAR_instance_type = "t3.medium"
$env:TF_VAR_environment = "test"

terraform plan
```

These environment variables exist in the current shell environment and are typically passed to the Terraform process launched from that shell. When opening a new terminal, values temporarily set in the old terminal may no longer be present. This is useful when scripts or pipelines need to pass values without writing them on the command line.

### 5.1. Passing Complex Types via TF_VAR

For list, map, or object variables, the environment value must be represented in syntax compatible with HCL. JSON is a suitable subset for many simple structures.

Bash:

```bash
export TF_VAR_tags='{"Environment":"test","ManagedBy":"Terraform"}'
export TF_VAR_availability_zones='["ap-southeast-1a","ap-southeast-1b"]'
```

PowerShell:

```powershell
$env:TF_VAR_tags = '{"Environment":"test","ManagedBy":"Terraform"}'
$env:TF_VAR_availability_zones = '["ap-southeast-1a","ap-southeast-1b"]'
```

For nested objects, maintain the exact attribute structure and types required by the variable declaration. If the value originates from JSON, you can generate the JSON with an appropriate tool and pass that JSON string into the environment variable. When structures are complex or configurations need to be stored for review, `.tfvars` files are usually easier to read.

### 5.2. Removing Environment Variables After Use

To prevent values from a previous run from accidentally affecting subsequent runs, remove temporary environment variables when no longer needed:

Bash:

```bash
unset TF_VAR_aws_region
unset TF_VAR_instance_type
unset TF_VAR_environment
```

PowerShell:

```powershell
Remove-Item Env:TF_VAR_aws_region
Remove-Item Env:TF_VAR_instance_type
Remove-Item Env:TF_VAR_environment
```

If variables were set at the user or system level, remove them according to where they were created. The commands above only clear values in the current shell session.

## 6. Precedence Order When a Variable Is Passed from Multiple Sources

Terraform follows precedence rules to determine the final value when the same variable is assigned from multiple sources. From lowest to highest:

1. `TF_VAR_<name>` environment variables.
2. The `terraform.tfvars` file, if present.
3. The `terraform.tfvars.json` file, if present.
4. `*.auto.tfvars` and `*.auto.tfvars.json` files, processed in lexical order.
5. `-var` and `-var-file` flags on the command line, in the order they appear.

If a variable is assigned multiple times within the same source group, the value appearing later in processing order overrides the earlier value. `-var` and `-var-file` options are processed in the order they appear on the command line.

The `default` value in the `variable` declaration is used when no value is provided from the sources above. When a variable has no default and is unassigned, Terraform may prompt for interactive input; in non-interactive pipelines, missing required variables cause the command to fail.

For example, suppose the variable `aws_region` has the following values:

| Source | Value |
| --- | --- |
| `default` in `variable` | `us-east-1` |
| `TF_VAR_aws_region` | `ap-southeast-1` |
| `terraform.tfvars` | `ap-southeast-2` |
| `test.auto.tfvars` | `ap-southeast-3` |
| `-var-file="environments/test.tfvars"` | `ap-southeast-4` |
| `-var='aws_region="ap-southeast-5"'` | `ap-southeast-5` |

When all sources are applied together, the final value is `ap-southeast-5` because `-var` on the command line has the highest precedence. In practice, avoid intentionally setting the same variable in too many sources because it makes tracing the active value difficult.

## 7. Combining Variable Passing Methods by Environment

A common pattern is storing non-sensitive, infrequently changing values in per-environment variable files; using `TF_VAR_` to pass values from the runtime environment; and using `-var` to intentionally override a value during testing or deployment steps.

Example directory structure:

```text
terraform/
  main.tf
  variables.tf
  outputs.tf
  environments/
    dev.tfvars
    test.tfvars
    prod.tfvars
```

A planning run for the test environment:

```bash
terraform init
terraform plan -var-file="environments/test.tfvars"
```

If you need to change a value for a specific run, you can append `-var`:

```bash
terraform plan \
  -var-file="environments/test.tfvars" \
  -var='instance_type="t3.large"'
```

In this example, `instance_type` takes its value from `-var`, while other variables come from the test file or lower-precedence sources. Review `terraform plan` to confirm the region, server type, replica count, and critical values before applying.

## 8. Using the Same Input Values for plan and apply

A plan should be applied with the exact set of values used to generate it. If you run plan with one variable file and apply with another, infrastructure may be deployed differently from what was reviewed.

For simple interactive workflows, you can specify the same variable file in both commands:

```bash
terraform plan -var-file="environments/test.tfvars"
terraform apply -var-file="environments/test.tfvars"
```

For workflows with approval gates, save the plan:

```bash
terraform plan \
  -var-file="environments/test.tfvars" \
  -out="test.tfplan"

terraform show "test.tfplan"
terraform apply "test.tfplan"
```

The saved plan file stores the input values and the computed plan. When applying a saved plan, do not pass `-var` or `-var-file` flags again; Terraform uses the information stored in the plan file. Protect the plan file because it may contain sensitive data and infrastructure details.

If the configuration, state, or environment changes such that the saved plan is no longer valid, Terraform may refuse to apply it. In that case, generate a new plan with the current variable set, review the changes again, and obtain approval per the workflow.

## 9. Protecting Sensitive Data When Passing Variables

Not all input variables are public data. Passwords, tokens, API keys, connection strings, and secret values must be handled according to the system's security policy.

You can mark a variable as `sensitive`:

```hcl
variable "database_password" {
  description = "Database administrator password"
  type        = string
  sensitive   = true
}
```

Terraform will restrict displaying sensitive values in certain CLI outputs. However, `sensitive = true` does not encrypt values in state or plan files and does not prevent values from being logged by external tools. Anyone with read access to state or plans can access sensitive data.

Avoid passing secrets via `-var` on the command line because commands may be saved in shell history, CI/CD logs, or appear in process lists depending on the operating system. `.tfvars` files containing secrets should not be committed to the source repository. If using `TF_VAR_` for secrets, fetch values from a secret manager or CI/CD secrets mechanism, restrict access permissions, and unset variables from the environment after running.

For secret data, protect the state backend, state backups, plan files, and artifacts. Terraform configuration can mask values on screen, but it does not replace a secret management system.

## 10. Common Errors and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Terraform prompts for variable input when running | Variable has no default and was not passed from any source | Pass `-var`, `-var-file`, or `TF_VAR_` before running |
| Value does not change despite editing variable file | A higher-precedence source is overriding it | Check environment variables and command-line flags |
| `dev.tfvars` is not auto-loaded | Filename is not in the auto-loaded group | Use `-var-file="dev.tfvars"` or rename to `dev.auto.tfvars` if auto-loading is desired |
| Environment variable is not picked up | Wrong prefix or wrong variable name | Use the exact `TF_VAR_<variable_name>` pattern and check the Terraform process environment |
| List or object value reports type error | Expression syntax or structure does not match type constraint | Check brackets, quotes, and declared types |
| Value appears to be overridden | Same variable is assigned in multiple sources | Apply precedence rules and remove unnecessary sources |
| Apply does not use the same values as plan | Input values changed between runs | Use the same variable file or apply the reviewed saved plan |
| Secrets appear in logs | Values were passed via command line or a tool printed environment variables | Switch to a secret manager, restrict logs, and protect state/plans |

A common mistake is assuming Terraform auto-loads every file with a `.tfvars` extension. Terraform only auto-loads special filenames such as `terraform.tfvars`, `terraform.tfvars.json`, and `*.auto.tfvars` or `*.auto.tfvars.json`. Files with arbitrary names such as `dev.tfvars` must be specified with `-var-file`.

## 11. Verification and Practice Workflow

You can practice with a region variable, a server type, and a tag map. First declare the variables in `variables.tf`, then create `environments/test.tfvars` with test environment values.

```hcl
# variables.tf
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "environment" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}
```

```hcl
# environments/test.tfvars
aws_region    = "ap-southeast-1"
instance_type = "t3.medium"
environment   = "test"
tags = {
  Environment = "test"
  ManagedBy   = "Terraform"
}
```

Follow these steps:

1. Run `terraform fmt -check` to check formatting.
2. Run `terraform init` to initialize the directory and download providers/modules.
3. Run `terraform validate` to validate configuration syntax and structure.
4. Run `terraform plan -var-file="environments/test.tfvars"` and inspect the values used.
5. Set `TF_VAR_environment="dev"`, run plan with the same variable file, and observe which value is chosen according to precedence.
6. Add `-var='environment="prod"'` to the plan command and observe that the command-line value overrides lower-precedence sources.
7. Remove the temporary environment variable and omit `-var`, then re-run plan to confirm the result returns to the variable file.

This exercise only needs planning; there is no need to apply real resources to observe how Terraform receives input values. If expanding to a live deployment exercise, check costs and access permissions before applying.

## 12. Conclusion

`-var`, `-var-file`, and `TF_VAR_` environment variables are three common ways to pass input variables to Terraform. `-var` fits single values or quick overrides; `-var-file` fits per-environment configuration sets that can be stored and reviewed; `TF_VAR_` is convenient for scripts and CI/CD when values come from the runtime environment or a secret manager.

Understanding precedence accurately helps determine the value actually used, while using the same variable set for plan and apply ensures deployment matches the reviewed plan. Combined with type constraints, validation, and state protection, variable passing becomes clear, repeatable, and safer.
