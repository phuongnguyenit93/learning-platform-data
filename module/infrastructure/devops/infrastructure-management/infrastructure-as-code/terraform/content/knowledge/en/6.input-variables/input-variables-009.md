# Managing Per-Environment Variable Files Without Copying Secrets

## Objectives

A Terraform configuration is typically deployed across multiple environments such as development, staging, and production. Each environment may use different service names, instance counts, deployment regions, or resource sizes. Variable files separate configuration values from the HCL describing resources, making it possible to reuse the same configuration without copying the entire `.tf` directory for each environment.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. The module guides practical infrastructure management with Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph—while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. This lesson focuses on organizing variable files by environment and injecting sensitive information at runtime from a secret management source.

Upon completion, you will be able to:

- Separate shared configuration from per-environment values.
- Distinguish `terraform.tfvars`, `*.auto.tfvars`, and files passed with `-var-file`.
- Understand the precedence order when Terraform receives values for input variables.
- Pass secrets into Terraform at runtime without storing secrets in committed variable files.
- Understand the limits of `sensitive = true` and the risk of secrets appearing in state or plans.
- Configure `.gitignore`, template files, and review workflows to reduce the risk of secret leaks.

## Separating Configuration from Per-Environment Values

Suppose a web service is deployed in three environments. The service name and resource structure may be identical, while instance counts or machine types differ. Instead of creating three copies of `main.tf`, declare input variables once and pass corresponding values when running Terraform.

Example `variables.tf` configuration:

```hcl
variable "environment" {
  description = "Deployment environment name."
  type        = string
}

variable "instance_count" {
  description = "Number of service instances."
  type        = number
  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count must be an integer greater than or equal to 1."
  }
}

variable "instance_type" {
  description = "Instance type to use."
  type        = string
}

variable "service_name" {
  description = "Logical name of the service."
  type        = string
  default     = "orders-api"
}
```

Values used in `main.tf`:

```hcl
locals {
  common_tags = {
    Service     = var.service_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "example_instance" "app" {
  count        = var.instance_count
  instance_type = var.instance_type
  tags          = local.common_tags
}
```

`example_instance` is an illustrative resource name; in a real project, replace it with a resource provided by the provider you use. The main idea is that the same configuration reads values via `var.environment`, `var.instance_count`, and `var.instance_type`. Those values can change between runs without editing the resource block.

## Creating Separate Variable Files for Each Environment

Create `dev.tfvars`, `staging.tfvars`, and `prod.tfvars` in the root directory of the configuration. For example:

`dev.tfvars`:

```hcl
environment    = "dev"
instance_count = 1
instance_type  = "small"
service_name   = "orders-api"
```

`staging.tfvars`:

```hcl
environment    = "staging"
instance_count = 2
instance_type  = "medium"
service_name   = "orders-api"
```

`prod.tfvars`:

```hcl
environment    = "prod"
instance_count = 3
instance_type  = "large"
service_name   = "orders-api"
```

The values `small`, `medium`, and `large` are only illustrative examples. Replace them with valid instance types for the actual provider. These files only contain non-secret configuration, so they can be reviewed and managed in Git if project policy allows.

Run a plan for each environment by explicitly specifying the variable file:

```shell
terraform plan -var-file="dev.tfvars"
terraform plan -var-file="staging.tfvars"
terraform plan -var-file="prod.tfvars"
```

Once the right environment and changes have been reviewed, apply with the same variable file:

```shell
terraform apply -var-file="dev.tfvars"
```

If creating a saved plan, apply that exact plan file:

```shell
terraform plan -var-file="prod.tfvars" -out="prod.tfplan"
terraform show "prod.tfplan"
terraform apply "prod.tfplan"
```

A saved plan contains the input values used when generating the plan. There is no need to pass `-var-file` again when applying a plan file; Terraform applies the saved plan itself and verifies its validity before execution.

Naming files clearly and using explicit `-var-file` flags helps reviewers know which configuration is being used. Avoid giving production-specific files an `.auto.tfvars` suffix in a shared working directory if you do not want Terraform to auto-load that file on every run in that directory.

## Distinguishing Types of Variable Files

Terraform offers several ways to load input variable values:

| Input Method | How It Works | When to Use |
|---|---|---|
| `terraform.tfvars` | Auto-loaded if the file exists in the working directory | Shared default values of a working directory |
| `terraform.tfvars.json` | Auto-loaded, using JSON syntax | When values are generated by a JSON-based system |
| `*.auto.tfvars` | Auto-loaded for matching files, in lexical filename order | Non-secret values always needed in the working directory |
| `*.auto.tfvars.json` | Auto-loads variables in JSON format | Auto-generated non-secret configurations |
| `-var-file="name.tfvars"` | Loads only the file specified on the command line | Explicitly selecting an environment when running plan/apply |
| `-var="name=value"` | Passes a single value directly on the command line | Testing or overriding a small, non-sensitive value |
| `TF_VAR_name` | Reads the value from an environment variable prefixed with `TF_VAR_` | Runtime or CI/CD integration, especially when secrets are injected from a secret store |

Terraform applies precedence order to variable sources. Values passed on the command line via `-var` or `-var-file` have the highest precedence; next are `*.auto.tfvars`/`*.auto.tfvars.json` files in lexical order; then `terraform.tfvars.json`, `terraform.tfvars`, `TF_VAR_` environment variables, and finally `default` in the variable declaration. With multiple command-line flags, argument order also affects the final value. When multiple sources set the same variable, check higher-precedence sources to avoid confusion.

For example, if `instance_count` has a default of 1, `TF_VAR_instance_count` is set to 2, and `dev.tfvars` sets 3, running `terraform plan -var-file="dev.tfvars"` causes the value from the specified variable file to win over lower-precedence sources. Therefore, avoid setting the same variable in multiple sources unless there is a clear reason.

## Keeping Secrets Out of Committed Variable Files

Do not put database passwords, API tokens, private keys, or cloud credentials in `dev.tfvars`, `prod.tfvars`, `terraform.tfvars`, or `*.auto.tfvars` files committed to Git. Variable files are typically read as plain text; anyone with read access to the repository or artifacts containing the file can read the secret values.

Declare secret variables in HCL and mark `sensitive = true` so Terraform masks values in certain CLI messages:

```hcl
variable "database_password" {
  description = "Password used to connect to the database."
  type        = string
  sensitive   = true
}
```

The `sensitive = true` attribute reduces the risk of displaying values in normal outputs, but it is not a secret storage or encryption mechanism. Values can still be written into state and plan files if Terraform or the provider needs to persist them. Anyone with read access to state or plans can retrieve those values. Therefore, protect the state backend, plan artifacts, and logs as data that may contain secrets.

In CI/CD, store secrets in a platform-supported secret store and inject them into the Terraform process environment at runtime. For string input variables, Terraform can read an environment variable named `TF_VAR_database_password`:

```shell
# Illustrative example: value is supplied from the CI/CD secret store.
export TF_VAR_database_password="$DB_PASSWORD_FROM_SECRET_STORE"
terraform plan -var-file="prod.tfvars"
```

In PowerShell, you can set the environment variable for the current session as follows:

```powershell
$env:TF_VAR_database_password = $env:DB_PASSWORD_FROM_SECRET_STORE
terraform plan -var-file="prod.tfvars"
```

`DB_PASSWORD_FROM_SECRET_STORE` in the example is an environment variable supplied by the runtime environment; do not replace it with a password hardcoded directly in a script or repository. Ensure the secret is injected before running the Terraform command and is not printed to logs. Avoid passing secrets via `-var="database_password=..."` in automated environments whenever possible, because command lines may be stored in shell history or observed by processes with appropriate permissions.

`TF_VAR_` environment variables are an input channel and do not automatically make secrets safe. Permissions to read process environments, CI logs, and debug steps must also be controlled. If the provider supports obtaining credentials directly from environment variables or workload identity, prefer that authentication mechanism instead of passing credentials through Terraform input variables.

## Protecting State and Plans

Even when secrets are injected from a secret store and declared `sensitive = true`, Terraform or the provider can still write values to state. For example, a resource with a password attribute or a provider returning sensitive values can cause state to contain secret data. Saved plan files can also contain input values and sensitive information.

Apply the following principles:

- Use a remote backend with encryption at rest, access control, and proper auditing.
- Restrict which users and pipelines can read state; do not treat state as an ordinary configuration file.
- Do not commit `terraform.tfstate`, state backup files, or `*.tfplan` to Git.
- Do not print secrets using `output`, `terraform console`, debug commands, or shell commands in pipelines.
- Mask logs in CI/CD run steps and do not leave verbose debug logging enabled in environments with secrets.
- Enable state locking if the backend supports it to prevent multiple processes from writing state concurrently.
- Rotate or revoke credentials if a secret is suspected of being committed, logged, or shared outside its intended scope.

Marking `sensitive` on variables and outputs makes Terraform mask values in supported display locations, but it does not replace state encryption, access permissions, or secret lifecycle management.

## Setting Up .gitignore and Template Files

A basic `.gitignore` can exclude working files and local variable files:

```gitignore
# Terraform working directory and local state
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log

# Local variable files
*.tfvars
*.tfvars.json
```

Template files such as `dev.tfvars.example` or `prod.tfvars.example` do not match the `*.tfvars` pattern, so they can be committed. Template files must contain only dummy values or placeholders, never real secrets:

```hcl
# prod.tfvars.example
environment    = "prod"
instance_count = 3
instance_type  = "replace-with-approved-instance-type"
service_name   = "orders-api"
```

When new team members join, they can copy the template file to `dev.tfvars` or `prod.tfvars` and fill in approved configuration values. If the project needs a local secret file for testing, keep that file in `.gitignore`, restrict access permissions, and delete it when no longer needed.

Note: `.gitignore` does not automatically untrack files that Git was already tracking. If a file containing secrets was previously committed, adding an ignore pattern is not enough. Immediately revoke or rotate the secret, remove the file from tracking per team procedures, and handle repository history if policy requires it.

## Workflow for Selecting Environments in CI/CD

A pipeline can receive the environment name from a controlled configuration variable, select the matching `.tfvars` file, and generate a plan for review. Condensed shell example:

```shell
case "$DEPLOY_ENV" in
  dev)     VAR_FILE="dev.tfvars" ;;
  staging) VAR_FILE="staging.tfvars" ;;
  prod)    VAR_FILE="prod.tfvars" ;;
  *) echo "Unsupported environment"; exit 1 ;;
esac

terraform init
terraform validate
terraform plan -var-file="$VAR_FILE" -out="${DEPLOY_ENV}.tfplan"
```

The pipeline must validate `DEPLOY_ENV` from a trusted source, restrict who can run production jobs, and require review/approval before apply per organizational policy. Do not allow untrusted user input to choose the production backend or workspace.

After the plan is reviewed, the apply job can use the exact generated plan artifact:

```shell
terraform apply "${DEPLOY_ENV}.tfplan"
```

Plan artifacts must be stored and passed between jobs through channels with proper access permissions, short retention periods, and cleanup after completion. Because plans can contain sensitive data, do not make artifacts public or attach them to build logs.

`.tfvars` files select input values for the configuration, but do not select workspaces or backends. Manage backends, workspaces, and state access permissions independently per environment to avoid using the right variable file while accidentally writing to another environment's state.

## Common Errors and Fixes

| Symptom | Common Cause | Fix |
|---|---|---|
| Terraform uses an unexpected value | A variable is set in multiple sources and a higher-precedence source overrides it | Check `-var`, `-var-file`, auto-loaded files, `terraform.tfvars`, and `TF_VAR_` |
| Edited `dev.tfvars` but plan did not change | Did not pass `-var-file`, running in the wrong working directory, or overridden by a higher-precedence source | Check the command, working directory, and actual value sources |
| Production variable file is auto-loaded | File has an `.auto.tfvars` suffix inside the working directory | Name it `prod.tfvars` and pass it explicitly with `-var-file` |
| CI/CD reports missing input variable | Secret was not injected or `TF_VAR_` name does not match the variable name | Check the variable name and secret retrieval step without printing values to logs |
| Secret still appears in state or plan | `sensitive` only masks display; it does not guarantee removal from state/plan | Protect the backend and artifacts; reduce passing secrets into resources if unnecessary |
| Variable file still appears in Git despite being ignored | File was already tracked before adding `.gitignore` | Untrack it per workflow, rotate exposed secrets, and inspect history |
| Plan uses right variable file but impacts wrong environment | Backend or workspace points to another environment | Check workspace, backend, and state info before running plan/apply |

## Self-Check Exercises

1. Why should you use one shared set of `.tf` files and multiple per-environment `.tfvars` files?
2. How do `terraform.tfvars` and `dev.tfvars` differ in how Terraform automatically loads them?
3. If the same variable appears in `TF_VAR_`, `terraform.tfvars`, and `-var-file`, which source takes precedence?
4. Why is marking `sensitive = true` insufficient to protect secrets?
5. Why should state and plan files be ignored even when secrets are injected from CI/CD?
6. Does a `.tfvars` file select a backend or workspace? What should you check before applying to production?

You have completed this lesson when you can organize variable files by environment, select the right file with `-var-file`, explain the precedence order of variable sources, and describe how secrets flow from a secret store into the Terraform process without being written into the repository. You should also understand that state and plans can still contain sensitive data and must be protected as critical system assets.
