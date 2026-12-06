# Understanding Precedence of Variable Value Sources

## 1. Why Is Understanding Precedence Necessary?

Terraform uses input variables to accept values that vary by environment or deployment, such as cloud region, server size, network CIDR, bucket name, or instance count. With input variables, the same HCL configuration can be used for development, testing, and production environments without directly editing individual resources.

A variable can receive values from multiple places: the default value in the `variable` block, `TF_VAR_` environment variables, `.tfvars` files, and command-line flags. When the same variable is supplied by multiple sources, Terraform needs a rule to determine which value is used.

Understanding precedence helps operators explain why a `plan` run uses a different value than expected, design clear environment configurations, and prevent a production value from being overridden by another configuration source. This is also essential knowledge when organizing modules, managing state, and integrating Terraform into CI/CD.

## 2. Declaring Input Variables and Default Values

Input variables are declared with a `variable` block. For example:

```hcl
variable "region" {
  description = "AWS region where resources are deployed"
  type        = string
  default     = "ap-southeast-1"
}

variable "instance_type" {
  description = "Web server type"
  type        = string
  default     = "t3.micro"
}

variable "replica_count" {
  description = "Number of servers to create"
  type        = number
  default     = 1
}
```

In this example:

- `region`, `instance_type`, and `replica_count` are variable names.
- `type` declares the expected data type.
- `default` provides the value used when no other source assigns a value to the variable.
- `description` explains the purpose of the variable for module users.

If a variable has no `default`, Terraform requires the operator to provide a value through an appropriate input source. For interactive commands, Terraform may prompt for a value if none is provided. In automated workflows, pass variables explicitly or use `-input=false` to prevent pipelines from pausing for input.

The default value has the lowest precedence. It serves as a fallback, not a source capable of overriding values passed from the environment, variable files, or command line.

## 3. General Precedence Order

For a standard Terraform CLI run, variable value sources are evaluated from lowest to highest precedence as follows:

1. **Default value** in the `variable` block.
2. **Environment variables** prefixed with `TF_VAR_`.
3. **`terraform.tfvars` file**, if it exists.
4. **`terraform.tfvars.json` file**, if it exists.
5. **`*.auto.tfvars` and `*.auto.tfvars.json` files**, processed in lexical order of filename.
6. **`-var` and `-var-file` flags on the command line**, in the exact order they appear in the command.

A source appearing later can override the value of the same variable from an earlier source. Therefore, command-line flags usually have the highest precedence in the list above.

```mermaid
flowchart TD
    A[default in variable] --> B[TF_VAR_ environment variables]
    B --> C[terraform.tfvars]
    C --> D[terraform.tfvars.json]
    D --> E[*.auto.tfvars in filename order]
    E --> F[-var-file and -var in CLI order]
    F --> G[Final variable value]
```

The diagram shows the direction of increasing precedence. If a source does not assign a value to the variable in question, Terraform continues using the value received from the previous source. If no source supplies a value and the variable has no `default`, the variable is required and Terraform needs the user to supply a value.

## 4. TF_VAR_ Environment Variables

Terraform reads environment variables whose names start with `TF_VAR_` to assign the corresponding input variables. The name portion after the prefix must match the variable name in the configuration.

Given the declarations:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "replica_count" {
  type    = number
  default = 1
}
```

Values can be provided via the environment before running Terraform:

```bash
export TF_VAR_instance_type="t3.small"
export TF_VAR_replica_count=2

terraform plan
```

In this run, if there is no higher-precedence source, Terraform uses `t3.small` for `instance_type` and `2` for `replica_count`.

Environment variables are convenient when a CI/CD system or execution environment needs to pass values without placing them directly in the command. However, environment variables are still a configuration source that must be managed carefully: values may be inherited from the shell, runner, or host configuration and cause results to differ across runs.

For collections or objects, environment values must be expressed in syntax that Terraform can parse for that variable type. For example:

```bash
export TF_VAR_allowed_zones='["ap-southeast-1a","ap-southeast-1b"]'
```

```hcl
variable "allowed_zones" {
  type = list(string)
}
```

Do not assume every environment variable value is a plain string that can be assigned to any variable type. Terraform checks and converts values according to the type constraint; incompatible values can cause errors.

## 5. Auto-Loaded Variable Files

Terraform CLI automatically reads certain variable files in the root module working directory. Two files have fixed names:

- `terraform.tfvars`
- `terraform.tfvars.json`

Additionally, Terraform automatically reads files with the extensions:

- `*.auto.tfvars`
- `*.auto.tfvars.json`

These files help separate per-environment or per-run values from resource configurations.

### The terraform.tfvars File

This is an HCL file commonly used to supply values for a project run:

```hcl
# terraform.tfvars
region        = "ap-southeast-1"
instance_type = "t3.small"
replica_count = 2
```

If the file exists in the root module directory, Terraform automatically loads it when running appropriate commands such as `plan` or `apply`.

### The terraform.tfvars.json File

JSON can be used instead of HCL:

```json
{
  "region": "ap-southeast-1",
  "instance_type": "t3.small",
  "replica_count": 2
}
```

A JSON file named `terraform.tfvars.json` is also auto-loaded. Ensure the JSON values match the declared variable types.

### auto.tfvars Files

`*.auto.tfvars` and `*.auto.tfvars.json` files are auto-loaded after the two fixed-name files. If multiple files exist, Terraform processes them in lexical order of filename.

Example:

```text
terraform-project/
├── main.tf
├── variables.tf
├── terraform.tfvars
├── 10-common.auto.tfvars
├── 20-dev.auto.tfvars
└── 30-local.auto.tfvars
```

If all three `auto.tfvars` files assign the same variable, a file processed later can override the value from an earlier file. With the names above, `30-local.auto.tfvars` has higher precedence than `20-dev.auto.tfvars`, and `20-dev.auto.tfvars` has higher precedence than `10-common.auto.tfvars`.

Name files so their role and ordering are clear. Avoid relying on an ordering not reflected in the filenames, because operators need to predict which source will win when duplicate values exist.

## 6. -var and -var-file Flags on the Command Line

Values can be passed directly using the `-var` option:

```bash
terraform plan -var="region=ap-southeast-1" -var="instance_type=t3.large"
```

The `-var-file` option lets you load a specific variable file without renaming it to an auto-loaded file:

```bash
terraform plan -var-file="production.tfvars"
```

You can combine multiple files and direct values:

```bash
terraform plan -var-file="production.tfvars" -var="instance_type=t3.2xlarge"
```

`-var` and `-var-file` options are processed in the order they appear in the command. If the same variable is assigned multiple times via these options, the value from the last occurrence is used. Thus, in the example above, the `instance_type` value passed via `-var` overrides the same-named value in `production.tfvars`.

This is useful in pipelines: one step uses a shared variable file, then passes a few per-deployment overrides. Record the exact command and argument order so results can be explained or reproduced.

### Example with Multiple Sources on the Same Variable

Suppose the configuration declares:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.micro"
}
```

The following sources all assign `instance_type`:

| Source | Value |
|---|---|
| `default` in variable block | `t3.micro` |
| `TF_VAR_instance_type` | `t3.small` |
| `terraform.tfvars` | `t3.medium` |
| `20-dev.auto.tfvars` | `t3.large` |
| `-var-file="release.tfvars"` | `t3.xlarge` |
| `-var="instance_type=t3.2xlarge"` | `t3.2xlarge` |

When all of the sources above are applied in the same run according to their respective precedence order, the final value is `t3.2xlarge`. This value comes from the `-var` flag at the end of the command line.

The table helps identify the winning source when multiple sources provide the same variable. If a source does not contain that variable, it does not override the value from another source.

## 7. How Terraform Uses the Final Value

After receiving values from sources according to precedence order, Terraform validates the data type and uses the final value in expressions and resources.

Example:

```hcl
variable "environment" {
  type    = string
  default = "dev"
}

variable "instance_type_by_environment" {
  type = map(string)

  default = {
    dev  = "t3.micro"
    test = "t3.small"
    prod = "t3.large"
  }
}

locals {
  selected_instance_type = var.instance_type_by_environment[var.environment]
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = local.selected_instance_type

  tags = {
    Environment = var.environment
  }
}
```

The `environment` value can come from `TF_VAR_environment`, a variable file, or the command line. Terraform uses the final value to look up `instance_type_by_environment`. If `environment` is `prod`, the selected machine type is `t3.large`.

If the final value is not in the map, the lookup expression will report an error. Therefore, controlling value sources and validating inputs must work together.

## 8. Validating Input Variables to Control Values

Precedence determines **which source wins**, but does not guarantee that the value is valid for business rules. You can use `type` and `validation` to constrain inputs:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"

  validation {
    condition      = contains(["dev", "test", "prod"], var.environment)
    error_message  = "environment must be dev, test, or prod."
  }
}

variable "replica_count" {
  description = "Number of instances to deploy"
  type        = number
  default     = 1

  validation {
    condition      = var.replica_count >= 1 && var.replica_count <= 10
    error_message  = "replica_count must be between 1 and 10."
  }
}
```

If a high-precedence source supplies a value that does not satisfy the condition, Terraform reports a validation error. High precedence does not mean exemption from validation.

You can use `nullable = false` when a variable is not allowed to accept `null`:

```hcl
variable "region" {
  type        = string
  default     = "ap-southeast-1"
  nullable    = false
}
```

Distinguish between an unprovided variable and a variable assigned `null`. When no source assigns a variable, Terraform can use the default. If a higher-precedence source assigns `null`, that value can replace the earlier value; the final behavior also depends on `nullable` and the variable's rules. Therefore, `null` should not be used ambiguously to "let Terraform choose automatically."

## 9. Organizing Variable Sources by Environment

A project can share a common configuration while storing separate values per environment:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── environments/
│   ├── dev.tfvars
│   ├── test.tfvars
│   └── prod.tfvars
└── modules/
    └── application/
```

Files in the `environments` directory are not auto-loaded merely because they have a `.tfvars` extension. Operators must pass the appropriate file with `-var-file`:

```bash
terraform plan -var-file="environments/dev.tfvars"
terraform plan -var-file="environments/test.tfvars"
terraform plan -var-file="environments/prod.tfvars"
```

This organization keeps environment values distinct and makes it clear which file is used in each run. For production environments, pipelines or operational procedures should require specifying the variable file explicitly.

You can use `*.auto.tfvars` files if you want Terraform to auto-load them in the root module directory. However, when multiple auto files exist, control their names and ordering to prevent a local file from accidentally overriding another environment's values.

## 10. Notes When Using Input Variables in CI/CD and Modules

In CI/CD, variable values may come from runner environment variables, variable files generated during the pipeline, or CLI flags. For reproducible results, clearly identify the data source for each variable and keep the passing method consistent between `plan` and `apply` steps.

Some practical guidelines:

- Use separate variable files per environment and pass them explicitly with `-var-file`.
- Avoid having multiple sources assign the same variable unless there is a specific reason.
- Record the order of `-var` and `-var-file` arguments in pipeline scripts.
- Use validation to reject values outside the allowed range.
- Do not commit passwords, tokens, or access keys into regular variable files in Git.
- Use the CI/CD or execution platform's secret management mechanism when sensitive information must be passed.
- Do not rely on leftover environment variables from a previous shell session.

The `sensitive = true` attribute on an input variable helps Terraform mask the value in certain display outputs, but it is not an encryption mechanism or secret store. Sensitive values may still be stored in state or appear elsewhere depending on usage. Protect the backend, state access permissions, and pipeline logs.

In child modules, input variables receive values from the `module` block of the calling module. `TF_VAR_`, variable files, and CLI flags primarily supply values to the root module of the run; the calling module passes appropriate values down to the child module via arguments in the `module` block.

Example:

```hcl
module "application" {
  source = "./modules/application"

  environment   = var.environment
  instance_type = var.instance_type
}
```

The root module determines the values of `var.environment` and `var.instance_type` from its input sources. The child module receives those two values through the input variables it declares.

## 11. How to Check Which Value Is Being Used

When results do not match expectations, inspect in order:

1. Identify the variable name and `default` in the `variable` block.
2. Check whether the runtime environment sets `TF_VAR_<variable_name>`.
3. Identify `terraform.tfvars`, `terraform.tfvars.json`, and `*.auto.tfvars*` files in the root module directory.
4. Check `-var` and `-var-file` flags passed in the command.
5. Compare the order of sources and identify the last assignment.
6. Check type constraints and validations to verify whether the value is valid.

You can inspect values evaluated by Terraform in expressions or appropriate outputs. For example, in a development environment, you can declare an output for inspection:

```hcl
output "selected_environment" {
  value = var.environment
}
```

Do not expose variables containing secrets just for debugging. For sensitive values, choose inspection methods that do not leak data into logs or pipeline history.

`terraform console` can help evaluate expressions based on the current configuration and state, but it is not a tool for listing every source that assigned a variable. To find the winning source, inspect the environment, variable files, and actual command line of the run.

## 12. Common Misconceptions

- **"The default value always wins because it is in the source code."** Incorrect. The default is only used when no other source provides a value for the variable.
- **"Every `.tfvars` file in the project is automatically loaded."** Incorrect. Terraform auto-loads files with fixed names and files ending in `.auto.tfvars` or `.auto.tfvars.json` in the working directory; other files must be passed with `-var-file`.
- **"The filename of auto.tfvars does not affect order."** Incorrect. Multiple auto files are processed in lexical filename order, so a later file can override an earlier one.
- **"`TF_VAR_` always has higher precedence than variable files."** Incorrect. Auto-loaded variable files are processed after environment variables and can override them.
- **"`-var` and `-var-file` can be placed in any position without changing the result."** Incorrect when the same variable appears multiple times. These options are processed in the order they appear.
- **"Setting `sensitive = true` completely protects secrets."** Incorrect. State, access permissions, and logs must still be protected; this attribute mainly controls how values are displayed.

## 13. Key Takeaways

Terraform accepts input variables from multiple sources. `default` has the lowest precedence; next are `TF_VAR_` environment variables; `terraform.tfvars`, `terraform.tfvars.json`, and `*.auto.tfvars*` files are loaded in defined order; finally come `-var` and `-var-file` flags on the command line in the order they appear.

When a variable is assigned multiple times, the source with higher precedence determines the final value. Operators must examine all input sources, file ordering, and CLI flags to explain `plan` results. Combining precedence rules with type constraints, validation, secret management, and clear CI/CD workflows keeps Terraform configurations consistent across environments.
