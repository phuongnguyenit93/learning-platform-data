# Passing Values with terraform.tfvars and .auto.tfvars Files

Input variables allow a Terraform configuration to run across multiple environments without directly editing `.tf` files. Authors declare variable names, data types, and rules in the configuration; actual values are supplied when running Terraform. Two common ways to provide values are the `terraform.tfvars` file and files with the `.auto.tfvars` suffix.

Understanding how Terraform automatically loads these files and how they combine with environment variables and command-line arguments helps prevent deploying to the wrong environment or unexpectedly overriding values. This lesson also covers organizing files by environment, handling sensitive data, and making CI/CD workflows repeatable.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish between declaring a `variable` in a `.tf` file and assigning values in a `.tfvars` file.
- Create and use `terraform.tfvars`, `terraform.tfvars.json`, `*.auto.tfvars`, and `*.auto.tfvars.json`.
- Explain the precedence order when a variable receives values from multiple sources.
- Choose between auto-loaded files, `-var-file`, `-var`, and `TF_VAR_` environment variables.
- Organize values by environment without accidentally loading development and production configurations simultaneously.
- Pass inputs from a root module down to a child module.
- Protect sensitive values and inspect variables before running `plan` or `apply`.

## 2. Declaring Variables and Passing Values Are Two Separate Tasks

In Terraform, a `variable` block declares an input that a module accepts. A `.tfvars` file provides values for the declared inputs. Variable value files do not create new variables and do not replace type declarations.

Example declaration in `variables.tf`:

```hcl
variable "region" {
  type        = string
  description = "Region where resources are deployed"
}

variable "instance_type" {
  type        = string
  description = "Virtual machine type to create"
  default     = "t3.micro"
}

variable "instance_count" {
  type        = number
  description = "Number of virtual machines"
  default     = 1
}

variable "availability_zones" {
  type        = list(string)
  description = "Availability zones to use"
}

variable "common_tags" {
  type        = map(string)
  description = "Tags applied to resources"
  default     = {}
}
```

The variables `region` and `availability_zones` do not have a `default`, so the operator must provide values. `instance_type`, `instance_count`, and `common_tags` have defaults, so the configuration still has values if no other input source overrides them.

Values assigned in a variable file must be compatible with the declared type. Terraform can convert some compatible types, but it is best to write the intended type explicitly—especially for `number`, `bool`, `list`, `set`, `map`, and `object`—to avoid unpredictable results.

## 3. The `terraform.tfvars` File

### 3.1. Filename and Automatic Loading

Terraform automatically reads `terraform.tfvars` if it exists in the running root module directory. This file uses HCL value assignment syntax. Each entry is an input variable name and its corresponding value:

```hcl
region        = "ap-southeast-1"
instance_type = "t3.small"
instance_count = 2

availability_zones = [
  "ap-southeast-1a",
  "ap-southeast-1b",
]

common_tags = {
  Environment = "dev"
  ManagedBy   = "terraform"
  Team        = "platform"
}
```

Do not write `variable {}` blocks in a `.tfvars` file; only assign values. The names on the left side of `=` must match the variable names declared in the root module. If the file assigns an undeclared name, Terraform may warn that the value is unused.

The `terraform.tfvars` file is automatically loaded when running `plan`, `apply`, and other Terraform commands that require inputs in that root module. Therefore, if the file contains development-specific values, do not use that same file as-is for a production root module.

### 3.2. The `terraform.tfvars.json` File

You can use JSON instead of HCL syntax by naming the file `terraform.tfvars.json`. Terraform also loads this file automatically from the root module directory:

```json
{
  "region": "ap-southeast-1",
  "instance_type": "t3.small",
  "instance_count": 2,
  "availability_zones": [
    "ap-southeast-1a",
    "ap-southeast-1b"
  ],
  "common_tags": {
    "Environment": "dev",
    "ManagedBy": "terraform",
    "Team": "platform"
  }
}
```

A JSON file must follow standard JSON syntax: property names and strings use double quotes, there are no trailing commas at the end of lists or objects, and there are no comments. Use JSON when files are generated automatically by a system or when a team standardizes input data with JSON tooling.

### 3.3. If Both Default Files Exist

When both `terraform.tfvars` and `terraform.tfvars.json` exist, Terraform loads both in order: `terraform.tfvars` first, then `terraform.tfvars.json`. If both assign the same variable, the value in the JSON file loaded later overrides the earlier value.

To avoid confusion during reviews, a root module should normally have one primary default file source. Only keep both files simultaneously if the team has a clear reason and understands which variables are being overridden.

## 4. `*.auto.tfvars` Files

### 4.1. Auto-Loading Rules

In addition to the two default filenames, Terraform automatically loads every file in the root module directory whose name ends with `.auto.tfvars` or `.auto.tfvars.json`. These files are processed in lexical order of their filenames.

Example:

```text
terraform-project/
  main.tf
  variables.tf
  00-common.auto.tfvars
  10-region.auto.tfvars
  20-environment.auto.tfvars
```

`00-common.auto.tfvars`:

```hcl
common_tags = {
  ManagedBy = "terraform"
  Team      = "platform"
}
```

`10-region.auto.tfvars`:

```hcl
region = "ap-southeast-1"
```

`20-environment.auto.tfvars`:

```hcl
instance_type  = "t3.small"
instance_count = 2
common_tags = {
  ManagedBy   = "terraform"
  Team        = "platform"
  Environment = "staging"
}
```

Because `20-environment.auto.tfvars` is loaded after `00-common.auto.tfvars`, the `common_tags` value in the later file replaces the entire previous map value. Terraform does not automatically merge two maps for the same variable into a single map. If you want to combine maps, declare separate variables and use `merge()` in the Terraform configuration, or place the complete map in one file.

### 4.2. Using Prefixes to Show Order

Numeric prefixes such as `00-`, `10-`, and `20-` help readers recognize the loading order and purpose of each file. This is a naming convention, not a required syntax. If two files assign the same variable, the file whose name comes later in lexical order provides the final value.

Avoid relying on filename ordering to build an overly complex configuration system. When multiple files assign the same variable, tracing the source of the final value becomes harder. Keep each variable in a single primary source if possible and only override when there is a clearly documented reason.

### 4.3. Be Careful When Having Multiple Environment Files

All `.auto.tfvars` files in the same root module are loaded. If a repository contains both `dev.auto.tfvars` and `prod.auto.tfvars` in the same directory, Terraform will read both; the file appearing later alphabetically will override variables with the same name. This can easily lead to running against the wrong environment.

For mutually exclusive environment configurations, use one of two approaches:

- Separate each environment into its own root module/working directory, each with its own value file.
- Store files such as `dev.tfvars` and `prod.tfvars` and explicitly specify a single file with `-var-file` when running.

Do not rename all environment files to `.auto.tfvars` in the same directory hoping Terraform will automatically pick the right environment. Terraform has no rule to detect the environment from filenames.

## 5. Comparing Ways to Provide Inputs

| Source | How It Is Used | Auto-Loaded? |
|---|---|---|
| `default` value | Declared in the `variable` block | Yes, when no other source overrides it |
| `TF_VAR_name` environment variable | Set as an environment variable before running Terraform | Yes |
| `terraform.tfvars` | HCL file with the default name | Yes |
| `terraform.tfvars.json` | JSON file with the default name | Yes |
| `*.auto.tfvars` | HCL file with the `.auto.tfvars` suffix | Yes, in lexical order |
| `*.auto.tfvars.json` | JSON file with the `.auto.tfvars.json` suffix | Yes, in lexical order |
| `-var-file` | `terraform plan -var-file="staging.tfvars"` | No, must be specified |
| `-var` | `terraform plan -var="region=ap-southeast-1"` | No, must be specified |

Files such as `dev.tfvars` or `staging.tfvars` are not auto-loaded merely because they have the `.tfvars` extension. Only the default names and files ending in `.auto.tfvars` or `.auto.tfvars.json` are auto-loaded.

## 6. Precedence Order When Multiple Sources Assign the Same Variable

Terraform can receive a value for the same variable from multiple sources. A source loaded later has higher precedence and overrides earlier values. From lowest to highest precedence:

1. `default` value in the `variable` declaration.
2. Environment variables prefixed with `TF_VAR_`.
3. The `terraform.tfvars` file.
4. The `terraform.tfvars.json` file.
5. `*.auto.tfvars` and `*.auto.tfvars.json` files, in lexical order.
6. `-var` and `-var-file` flags on the command line, in the order they are passed.

For example, suppose `instance_type` has `default = "t3.micro"`, the environment variable sets `t3.small`, `terraform.tfvars` sets `t3.medium`, `10-prod.auto.tfvars` sets `t3.large`, and the command adds `-var="instance_type=t3.xlarge"`. The final value is `t3.xlarge` because command-line flags are processed after all other sources.

Illustrative table:

| Source | `instance_type` Value |
|---|---|
| `default` | `t3.micro` |
| `TF_VAR_instance_type` | `t3.small` |
| `terraform.tfvars` | `t3.medium` |
| `10-prod.auto.tfvars` | `t3.large` |
| `-var` on the command line | `t3.xlarge` |
| **Value Terraform uses** | **`t3.xlarge`** |

When multiple `-var` or `-var-file` flags assign the same variable, the flag appearing last in the command wins. Therefore, ordering in CI/CD scripts is part of configuration behavior and must be reviewed.

## 7. Using `-var-file` and `-var`

### 7.1. Selecting a File per Environment

For files whose names are not in the auto-loaded group, pass them explicitly with `-var-file`:

```text
terraform-project/
  main.tf
  variables.tf
  environments/
    dev.tfvars
    staging.tfvars
    prod.tfvars
```

Example running plan for staging:

```bash
terraform plan -var-file="environments/staging.tfvars"
```

Apply can also use the same file:

```bash
terraform apply -var-file="environments/staging.tfvars"
```

When a reviewable plan is needed beforehand, save the plan during the run where the variable file was specified:

```bash
terraform plan -var-file="environments/staging.tfvars" -out=staging.tfplan
terraform show staging.tfplan
terraform apply staging.tfplan
```

A saved plan contains the input values used at plan creation time. Protect the plan file as a sensitive artifact and apply the exact reviewed plan in the same environment.

### 7.2. Overriding a Value with `-var`

`-var` is suited for a few values that need quick adjustment or parameters passed directly by a pipeline:

```bash
terraform plan \
  -var-file="environments/staging.tfvars" \
  -var="instance_count=3"
```

This example takes most values from the staging file and overrides `instance_count` to `3`. When passing strings with spaces, quotes, or complex structures, quoting rules depend on the shell. For lists or objects, using a variable file is usually more readable and less error-prone.

### 7.3. Do Not Rely on Interactive Prompts in CI

If a required variable has no default and is not supplied by any source, Terraform may prompt the user to enter a value. In automated pipelines, use `-input=false` so Terraform does not wait for interactive input:

```bash
terraform plan -input=false -var-file="environments/staging.tfvars"
```

If a required variable is missing, the command will fail with an error rather than pausing for input. This helps pipelines fail fast and avoids out-of-band manual input.

## 8. Providing Values via `TF_VAR_` Environment Variables

Environment variable names follow the pattern `TF_VAR_<variable_name>`. For example, input `region` can receive its value from `TF_VAR_region`:

```bash
# Linux/macOS shell
export TF_VAR_region="ap-southeast-1"
export TF_VAR_instance_count=2
terraform plan
```

In PowerShell:

```powershell
$env:TF_VAR_region = "ap-southeast-1"
$env:TF_VAR_instance_count = "2"
terraform plan
```

Environment variables are convenient when CI fetches values from a secret store or when the Terraform runner already manages environment variables. However, environment variables have lower precedence than auto-loaded tfvars files and command-line flags. An `.auto.tfvars` file can override a `TF_VAR_` value that the operator assumed was being used.

For complex types, the `TF_VAR_` value must be formatted in syntax Terraform can parse. For example, a list can be passed as an HCL expression string. Because quoting and escaping differ across shells, prefer variable files for complex structures when the workflow allows.

## 9. Organizing Variable Files by Environment

### 9.1. One Root Module per Environment

A well-controlled approach is placing each environment in its own directory, with its own root module and backend:

```text
infrastructure/
  modules/
    application/
      main.tf
      variables.tf
      outputs.tf
  environments/
    dev/
      main.tf
      backend.tf
      terraform.tfvars
    staging/
      main.tf
      backend.tf
      terraform.tfvars
    prod/
      main.tf
      backend.tf
      terraform.tfvars
```

Each environment directory can call the shared module from `../../modules/application`, while keeping its own variable file, provider configuration, and backend. Running Terraform from the appropriate environment directory ensures `terraform.tfvars` and `.auto.tfvars` files are loaded within the intended scope.

### 9.2. One Root Module with Explicitly Selected Variable Files

For smaller projects or repositories with a unified structure, you can use a single root module and multiple external variable files:

```text
infrastructure/
  main.tf
  variables.tf
  environments/
    dev.tfvars
    staging.tfvars
    prod.tfvars
```

When running, explicitly specify the file to use with `-var-file`. This is a transparent approach when environments are mutually exclusive. Avoid putting all environment files under `.auto.tfvars` names in the same root directory, because Terraform will load all of them.

### 9.3. Do Not Mix Example Files with Auto-Loaded Files

Files like `terraform.tfvars.example` or `dev.tfvars.example` are often committed to illustrate the required variables. These names do not match the auto-loading rules, so users must copy them to an appropriate name or specify them with `-var-file` after filling in values.

Do not place a template file with an `.auto.tfvars` suffix inside the active working directory. Template files must have names that Terraform does not auto-load, such as `terraform.tfvars.example`.

## 10. Sensitive Variables and Secret Management

`.tfvars` files are plain text files. Terraform does not encrypt their contents automatically. If a file contains passwords, tokens, private keys, or access credentials, anyone with read access to the file can read those values.

Mark variables with `sensitive = true` to restrict displaying values in certain CLI outputs:

```hcl
variable "database_password" {
  type        = string
  description = "Database connection password"
  sensitive   = true
}
```

`sensitive` does not encrypt `.tfvars` files, does not remove values from state, and does not guarantee values never appear in any logs or artifacts. You must protect the value source, state, plan files, and CI system alike.

Practices to apply:

- Do not commit `.tfvars` files containing secrets to Git.
- Use a secret manager or CI secrets mechanism to supply values at runtime.
- Restrict read permissions on variable files, logs, state, and plan artifacts.
- Use short-lived identities or federation mechanisms where the platform supports them.
- Do not print sensitive variables to outputs, debug logs, or shell commands.
- Rotate secrets if files or logs have been exposed to unauthorized locations.

Basic `.gitignore` example:

```gitignore
*.tfvars
*.tfvars.json
!*.tfvars.example
!*.tfvars.json.example
*.tfstate
*.tfstate.*
*.tfplan
.terraform/
```

Template files can be committed if they only contain dummy, non-sensitive values. Verify `.gitignore` exceptions match the team's actual file naming conventions.

## 11. Input Variables in Child Modules

`terraform.tfvars` and auto-loaded files provide values for the input variables of the currently executing root module. They do not automatically assign values to the input variables of every child module.

Example of a root module with `region` and `instance_type` variables passing them to a child module:

```hcl
variable "region" {
  type = string
}

variable "instance_type" {
  type = string
}

provider "aws" {
  region = var.region
}

module "application" {
  source        = "../../modules/application"
  instance_type = var.instance_type
  region        = var.region
}
```

A child module must declare the variables it accepts in its own `.tf` files. The root module decides which values to pass down through the arguments in the `module` block. If the child module has a `default`, that value is used when the root module does not pass the corresponding input.

Do not place a `terraform.tfvars` file inside a child module expecting Terraform to auto-load it when the root module runs. To configure a child module, pass inputs from the root module or invoke it as a standalone root module in a separate run.

## 12. Verifying the Values Used by Terraform

When a variable can be assigned from multiple sources, verify the final value before applying changes.

Basic verification steps:

1. Locate the `variable` declaration to check its type, default, validation, and whether it is sensitive.
2. List auto-loaded files in the exact root module directory: `terraform.tfvars`, `terraform.tfvars.json`, and any matching `*.auto.tfvars*`.
3. Check the filenames and lexical order of `.auto.tfvars` files.
4. Check whether scripts or pipelines pass `-var`, `-var-file`, or `TF_VAR_`.
5. Run `terraform plan` and read how inputs affect the planned changes; do not guess from filenames.

You can use `terraform console` to evaluate an expression referencing a variable in the configuration, or use non-sensitive outputs to observe normalized values. Do not create debug outputs for secrets just to inspect inputs.

## 13. Recommended Workflow for Teams and CI/CD

A repeatable workflow should clearly specify the root module, variable file, backend, and identity used:

```bash
# Example in a staging pipeline
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -input=false \
  -var-file="environments/staging.tfvars" \
  -out="staging.tfplan"
terraform show "staging.tfplan"
```

After the plan is reviewed and approved, the pipeline applies the exact saved plan file in the same workspace and backend:

```bash
terraform apply -input=false "staging.tfplan"
```

Do not generate a plan with one environment's variable file and apply it to another environment. Do not edit variable files between `plan` and `apply` expecting the old plan to update automatically. If inputs, state, or configuration change, generate a new plan and review it again.

In CI, use `-input=false` to prevent prompts and explicitly configure the variable file to use. Do not rely on `.auto.tfvars` files that happen to sit on the runner, as that makes results dependent on directory state. Keep provider versions in the lock file and use a backend with locking to prevent concurrent jobs from writing to the same state.

## 14. Common Errors

| Situation | Cause | Resolution |
|---|---|---|
| `dev.tfvars` is not auto-loaded | Filename is not a default name and lacks the `.auto.tfvars` suffix | Pass with `-var-file` or rename intentionally according to convention |
| `prod.auto.tfvars` overrides development variables | Every `.auto.tfvars` file in the root module is loaded | Separate root modules or use environment files with `-var-file` |
| `TF_VAR_` value has no effect | A tfvars file or CLI flag has higher precedence | Inspect all input sources according to the precedence order |
| A map in a later file drops keys from an earlier file | Map variable values are replaced entirely, not merged automatically | Use `merge()` in the configuration or define the complete map in one source |
| Child module variable still uses its default | tfvars files only assign root module variables | Pass the value via the `module` block arguments |
| CI hangs waiting for variable input | Required variable is missing and interactive input is still enabled | Provide the file/value and use `-input=false` |
| A tfvars file with secrets is committed | Plain text files do not protect data on their own | Add gitignore rules, use a secret manager, and check Git history |
| Template file is loaded unintentionally | Template file was named to match auto-loading rules | Use a `.tfvars.example` name that does not match `.auto.tfvars` |

## 15. Practice Path

You can practice following these steps in a sandbox root module:

| Stage | Exercise | Expected Result |
|---|---|---|
| 1. Declare inputs | Create string, number, bool, list, and map variables | `terraform validate` accepts the configuration as valid |
| 2. Create default file | Assign values in `terraform.tfvars` | Plan uses the exact declared values |
| 3. Test JSON file | Create `terraform.tfvars.json` and observe override order | Understand how the default HCL and JSON files are loaded |
| 4. Test auto files | Create two `.auto.tfvars` files with ordering prefixes | Determine which file provides the final value |
| 5. Test CLI override | Pass `-var-file` and `-var` | Command-line values have the highest precedence |
| 6. Test environment vars | Set `TF_VAR_region` and compare against tfvars | Explain why files can override environment variables |
| 7. Separate environments | Create dev and staging with explicitly selected files | Avoid accidentally loading two value sets in one root module |
| 8. Test child module | Pass root variables down to a child module | Child module receives the expected inputs and outputs |

During practice, use `plan` and non-sensitive values to observe results. There is no need to create real resources just to verify variable file loading rules.

## 16. Pre-Plan/Apply Checklist

- [ ] Running from the correct root module directory.
- [ ] Input variables are declared with appropriate types, descriptions, defaults, and validations.
- [ ] Aware of which `terraform.tfvars` or `terraform.tfvars.json` files are auto-loaded.
- [ ] Checked all `.auto.tfvars` files and their lexical order.
- [ ] Auto-loaded dev and prod files are not placed side-by-side in the same root module if mutually exclusive.
- [ ] Custom-named files are explicitly specified with `-var-file`.
- [ ] Checked `TF_VAR_` environment variables and `-var`/`-var-file` flags in scripts.
- [ ] Understood which source overrides which if a variable appears multiple times.
- [ ] Child module inputs are explicitly passed from the root module.
- [ ] Files containing secrets, state, and plans are protected; template files have no real data.
- [ ] CI uses `-input=false` and explicitly selects the variable file per environment.
- [ ] Reviewed the plan before applying.

## 17. Self-Assessment Questions

1. How do the responsibilities of a `variable` block and a `terraform.tfvars` file differ?
2. Which filenames are automatically loaded by Terraform in a root module?
3. Why is `dev.tfvars` not auto-loaded while `dev.auto.tfvars` is?
4. If two `.auto.tfvars` files both assign `region`, which value does Terraform choose?
5. What is the precedence order among `TF_VAR_region`, `terraform.tfvars`, `.auto.tfvars`, and `-var`?
6. Why should `dev.auto.tfvars` and `prod.auto.tfvars` not be placed in the same root module?
7. How do you pass values from a root module down to a child module?
8. Is marking `sensitive = true` enough to protect secrets in tfvars files and state? Why or why not?

Learners are ready for the next lab when they can accurately predict the final value of each input variable, explain the source producing that value, and configure an isolated run for the target environment.
