# Managing Working Directories, Environment Variables, and CLI Flags in Scripts

The Terraform CLI is typically invoked multiple times in a workflow: initializing the working directory, validating configuration, generating a plan, reviewing changes, and applying. When placing these commands into scripts or CI/CD, you must ensure each command runs against the right root module, receives the right input variables, and uses the same backend context, workspace, and locked dependencies.

A reliable Terraform script must make three things explicit: which directory the command runs in, where configuration values come from, and which flags are passed to each command. This lesson belongs to the Terraform module on managing infrastructure with HCL, providers, resources, state, and controlled deployment workflows; the examples below illustrate how to organize CLI usage for development environments and pipelines.

The HCL snippets and CLI commands in this lesson are scenario-based examples rather than a complete project to copy verbatim. Replace root paths, runner variables, child modules, and provider resources with your repository's actual structure.

## 1. Root Modules and Working Directories

Terraform reads `.tf` and `.tf.json` configuration files in a single working directory. The directory holding the top-level configuration is called the root module. Terraform does not automatically search subdirectories for configuration, so choosing the wrong directory can run commands against a different module or fail to find any configuration.

For example, a repository may organize multiple root modules:

```text
infrastructure/
  environments/
    development/
      main.tf
      variables.tf
      backend.tf
    staging/
      main.tf
      variables.tf
      backend.tf
    production/
      main.tf
      variables.tf
      backend.tf
  modules/
    network/
    application/
    monitoring/
```

The `development`, `staging`, and `production` directories are independent root modules. Each can have its own backend, input variables, and deployment lifecycle while calling shared modules inside `modules`.

When running Terraform, the shell's current directory is typically the root module. You can change directories before invoking commands:

```bash
cd infrastructure/environments/staging
terraform init
terraform plan
```

In scripts, calling `cd` changes the working directory of the entire shell process. If the script runs other commands afterward, their relative paths can also shift. Always identify the root module explicitly before performing Terraform operations.

## 2. Using -chdir to Select the Root Module

Terraform provides the global `-chdir` option to specify the working directory for a command without changing the shell's directory. This option must appear before the subcommand:

```bash
terraform -chdir=infrastructure/environments/staging init
terraform -chdir=infrastructure/environments/staging plan
```

You can use an absolute path in scripts to avoid depending on whichever directory the runner starts in:

```bash
TF_ROOT="/workspace/repository/infrastructure/environments/staging"

terraform -chdir="$TF_ROOT" init -input=false
terraform -chdir="$TF_ROOT" validate
terraform -chdir="$TF_ROOT" plan -input=false
```

In PowerShell:

```powershell
$TerraformRoot = (Resolve-Path ".\infrastructure\environments\staging").Path

terraform "-chdir=$TerraformRoot" init -input=false
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

terraform "-chdir=$TerraformRoot" validate
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

`-chdir` makes every Terraform command explicit about the root module it operates on. Relative paths for `-var-file`, plan files, and configured file paths are resolved relative to the directory Terraform works in after `-chdir` is applied.

### Distinguishing path.root, path.module, and path.cwd

In HCL, path expressions have distinct meanings:

| Expression | Meaning |
| --- | --- |
| `path.root` | Path to the root module directory |
| `path.module` | Path to the directory containing the current module |
| `path.cwd` | Original working directory where the Terraform process was invoked |

When using `-chdir`, `path.cwd` still reflects the original directory from which the command was called, whereas `path.root` reflects the root module Terraform is processing. For files located next to module configuration, prefer `path.module`; for files belonging to the root module, use `path.root`. This keeps configuration independent of where scripts invoke the CLI.

Example:

```hcl
locals {
  common_policy_path = "${path.module}/policies/common.json"
  environment_file  = "${path.root}/config/environment.json"
}
```

Avoid using `path.cwd` as a base for module input files if scripts may be invoked from different directories.

## 3. Separating Root Modules by Environment

Environments can be separated by root module directories, workspaces, or a combination of both. Whichever approach you choose, scripts must explicitly identify the environment before calling `init`, `plan`, or `apply`.

With separate root modules per environment:

```bash
ENVIRONMENT="staging"
TF_ROOT="$REPOSITORY_ROOT/infrastructure/environments/$ENVIRONMENT"

terraform -chdir="$TF_ROOT" init -input=false
terraform -chdir="$TF_ROOT" plan -input=false \
  -var-file="terraform.tfvars"
```

With workspaces, you can select the workspace via CLI:

```bash
terraform -chdir="$TF_ROOT" workspace select staging
```

Or set the `TF_WORKSPACE` environment variable to specify the workspace for Terraform commands in the process:

```bash
export TF_WORKSPACE="staging"
terraform -chdir="$TF_ROOT" plan -input=false
```

Workspaces separate state by workspace name within the same configuration/backend that supports workspaces. They do not automatically provide security boundaries, separate cloud accounts, access controls, or approval policies. For production environments requiring strict isolation, consider separate root modules, backends, credentials, and deployment permissions. Never select the production workspace via an implicit default inherited from the shell.

## 4. Passing Input Variables via Environment Variables

Terraform supports the `TF_VAR_name` convention to supply a value for an input variable named `name`. This is useful when scripts receive values from a CI/CD system or secret manager:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "instance_type" {
  description = "Application server instance type"
  type        = string
  default     = "t3.small"
}
```

In Bash or POSIX-compatible shells:

```bash
export TF_VAR_environment="staging"
export TF_VAR_instance_type="t3.medium"

terraform -chdir="$TF_ROOT" plan -input=false
```

In PowerShell:

```powershell
$env:TF_VAR_environment = "staging"
$env:TF_VAR_instance_type = "t3.medium"

terraform "-chdir=$TerraformRoot" plan -input=false
```

Environment variables remain effective only for the current process and child processes that inherit them. To clear variables in PowerShell:

```powershell
Remove-Item Env:TF_VAR_environment
Remove-Item Env:TF_VAR_instance_type
```

For complex variables like lists, maps, or objects, Terraform can parse the environment string into the declared type if formatted syntactically. However, prefer `-var-file` for large structures or multi-value configurations so they are easier to review and manage.

### Variable Value Precedence

Terraform has several sources for input variables. When a variable is set in multiple places, the higher-precedence source wins. In general order from lowest to highest:

1. `default` value in the variable declaration.
2. `TF_VAR_name` environment variables.
3. `terraform.tfvars` or `terraform.tfvars.json` files.
4. `*.auto.tfvars` or `*.auto.tfvars.json` files; if multiple exist, Terraform processes them in lexical filename order.
5. `-var` and `-var-file` flags on the command line; processed in the order passed.

Avoid declaring the same variable across multiple sources without good reason. In pipelines, establish one primary input source per configuration category, explicitly record which variable files are used, and keep environment values strictly separated.

## 5. Commonly Used Terraform Environment Variables

The Terraform CLI recognizes several environment variables to control inputs, workspaces, logging, local data paths, and argument handling:

| Environment Variable | Purpose | Notes |
| --- | --- | --- |
| `TF_VAR_name` | Supply input variable `name` | Data type must match variable declaration |
| `TF_WORKSPACE` | Select workspace for CLI commands | Must verify target workspace before plan/apply |
| `TF_INPUT` | Enable/disable interactive prompts | Set to `0` to suppress input prompts in automation |
| `TF_IN_AUTOMATION` | Inform Terraform it is running in automation | Adjusts certain output messages; does not replace approval controls |
| `TF_CLI_CONFIG_FILE` | Specify CLI configuration file | Can contain mirror settings and plugin cache config |
| `TF_DATA_DIR` | Specify Terraform working data directory | Must remain consistent across commands for the same working directory |
| `TF_PLUGIN_CACHE_DIR` | Specify provider plugin cache directory | Directory must exist with proper access permissions |
| `TF_LOG` | Enable diagnostic logging by level | Can expose sensitive data in logs |
| `TF_LOG_PATH` | Write diagnostic logs to a file | Takes effect when logging is enabled |
| `TF_CLI_ARGS` | Add default arguments for subcommands | Can cause hidden side effects if applied globally |
| `TF_CLI_ARGS_name` | Add default arguments for a specific subcommand | E.g., `TF_CLI_ARGS_plan` applies only to `plan` |

### Controlling Prompts and Automation Output

`TF_INPUT=0` disables prompts asking for variable values. Scripts must still supply all required variables; disabling prompts does not populate missing values automatically.

`TF_IN_AUTOMATION=1` tells Terraform it is running in an automated context and adjusts terminal guidance messages. This variable does not auto-approve changes and does not replace flags like `-input=false`.

Example:

```bash
export TF_INPUT=0
export TF_IN_AUTOMATION=1

terraform -chdir="$TF_ROOT" init -input=false -no-color
```

### Managing Terraform Data Directories

By default, Terraform stores local working data in the `.terraform` directory inside the root module. You can set `TF_DATA_DIR` to redirect this data elsewhere:

```bash
export TF_DATA_DIR="$RUNNER_TEMP/terraform-data/staging"
terraform -chdir="$TF_ROOT" init -input=false
terraform -chdir="$TF_ROOT" plan -input=false
```

You must use the same `TF_DATA_DIR` value for subsequent commands on the same working directory. If each command points to a different data directory, Terraform will fail to find initialized backend metadata or providers. `TF_DATA_DIR` is not how you configure remote state storage; the backend block still determines where state is stored.

`TF_PLUGIN_CACHE_DIR` serves a different purpose: caching copies of provider packages to reduce repeated plugin downloads. Do not confuse the provider cache with a root module's working data directory.

The cache directory must exist and have proper permissions. Avoid letting multiple concurrent Terraform processes write to a shared plugin cache if concurrency safety is not guaranteed; use per-runner caches or pre-populate caches via CI administrative workflows.

### Logging and Diagnostics

When troubleshooting errors, you can enable logging:

```bash
export TF_LOG="INFO"
export TF_LOG_PATH="$RUNNER_TEMP/terraform.log"

terraform -chdir="$TF_ROOT" plan -input=false -no-color
```

Common levels are `TRACE`, `DEBUG`, `INFO`, `WARN`, and `ERROR`. Detailed logs can contain paths, configurations, request payloads, or sensitive data depending on the provider. Enable logging only while investigating, restrict read access to log files, and delete or rotate logs per security policy. Never store debug logs in public artifacts.

## 6. Adding Default Arguments with TF_CLI_ARGS

`TF_CLI_ARGS` lets you inject default arguments into Terraform commands. Terraform inserts these arguments after the subcommand name and before arguments passed directly on the command line.

Example:

```bash
export TF_CLI_ARGS="-input=false -no-color"
terraform -chdir="$TF_ROOT" plan
```

You can target just the `plan` command with default arguments:

```bash
export TF_CLI_ARGS_plan="-lock-timeout=5m -parallelism=10"
terraform -chdir="$TF_ROOT" plan -var-file="terraform.tfvars"
```

Conceptually, the second command receives the arguments from `TF_CLI_ARGS_plan` before the explicit command-line arguments. Therefore, flags written directly on the command line can override identically named defaults. While convenient, this mechanism can create subtle behavior for anyone reading the script later.

Best practices:

- Pass explicit flags directly in scripts for critical settings like root module, workspace, var file, and plan output.
- Use `TF_CLI_ARGS` only for broad, stable defaults documented in the environment configuration.
- Avoid putting `-target`, `-destroy`, or `-auto-approve` in default argument variables because they can cause unexpected side effects across commands.
- Print or log non-sensitive settings so reviewers can see the execution context.
- Unset temporary variables once finished if the shell session will be reused for other tasks.

## 7. Common CLI Flags in Scripts

Flags should be chosen based on each subcommand's purpose:

| Flag | Common Subcommands | Purpose |
| --- | --- | --- |
| `-input=false` | init, plan, apply | Do not wait for interactive input prompts |
| `-no-color` | Many subcommands | Output without ANSI color codes, suited for CI logs |
| `-var-file=FILE` | plan, apply, and related commands | Load input variables from a file |
| `-var="name=value"` | plan, apply | Pass a single input variable |
| `-out=FILE` | plan | Save the execution plan |
| `-detailed-exitcode` | plan | Distinguish no changes, changes present, and errors |
| `-lock-timeout=5m` | plan, apply | Wait for state lock for the specified duration |
| `-parallelism=N` | plan, apply | Limit concurrent resource operations |
| `-lock=false` | Certain state commands | Disable state locking; use only with clear justification and exclusive control |
| `-upgrade` | init | Search for newer provider dependencies within constraints |
| `-lockfile=readonly` | init | Do not update the provider lock file |

Not every flag applies to every command. For example, `-out` belongs to `plan`; a saved plan is passed to `apply` as a positional argument.

### Loading Variable Files

Specify environment-specific variable files explicitly:

```bash
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -var-file="config/staging.tfvars"
```

The variable file must reside on a path readable by the runner. Never store files containing secrets in public repositories; use a secret manager or secured temporary files if sensitive data must be passed.

### Lock Timeout and Parallelism Limits

With locking backends, `-lock-timeout` tells Terraform to wait for a state lock for a specified duration before failing:

```bash
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -lock-timeout=5m \
  -parallelism=10
```

`-parallelism` caps the number of concurrent resource operations Terraform executes. Lowering it helps avoid API throttling or rate limits; raising it does not guarantee faster deployments if providers or target services impose limits.

Never use `-lock=false` to bypass lock contention in normal pipelines. Disabling locking when multiple processes modify state risks overwrites or state corruption.

## 8. Understanding terraform plan Exit Codes

When `-detailed-exitcode` is used, `terraform plan` returns three states:

| Exit Code | Meaning | Common Handling |
| --- | --- | --- |
| `0` | Plan succeeded, no changes | End the plan step successfully |
| `1` | Error creating plan | Stop pipeline and handle error |
| `2` | Plan succeeded, changes present | Save plan for review or advance to approval step |

If a script simply treats any non-zero exit code as a failure, it will mistake code `2` for an error. Handle this case explicitly.

Bash example:

```bash
set +e
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -no-color \
  -detailed-exitcode \
  -out="$PLAN_PATH"
PLAN_EXIT_CODE=$?
set -e

case "$PLAN_EXIT_CODE" in
  0)
    echo "No changes."
    exit 0
    ;;
  2)
    echo "Changes present; plan requires review."
    ;;
  *)
    echo "Terraform plan failed."
    exit "$PLAN_EXIT_CODE"
    ;;
esac
```

The script only classifies the plan result; whether apply proceeds must follow the pipeline's review and approval workflow.

## 9. Creating a Saved Plan and Applying That Exact Plan

In pipelines with review gates, separate planning from applying. Use `-out` to save the plan:

```bash
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -no-color \
  -var-file="config/staging.tfvars" \
  -out="$PLAN_PATH"
```

After the plan is reviewed and approved, apply that exact plan file:

```bash
terraform -chdir="$TF_ROOT" apply \
  -input=false \
  -no-color \
  "$PLAN_PATH"
```

When passed a saved plan file, Terraform executes the actions in that plan without generating a new interactive plan. There is no need to add `-auto-approve` for this invocation.

Plan files can contain sensitive configuration values and enough information to modify infrastructure. Store artifacts in an access-controlled location, set reasonable retention limits, never attach them to public logs, and ensure the apply step consumes the exact reviewed artifact. If configuration or state changes such that the plan is no longer valid, generate a new plan and review it again.

`-auto-approve` skips interactive confirmation when applying a fresh plan. Do not use it as a substitute for review; in production pipelines, use saved plans behind an appropriate approval gate.

## 10. Example Bash Script for a Plan Workflow

The following example selects the root module, loads environment variables, initializes dependencies in read-only lock file mode, and generates a plan. The script handles exit codes `0`, `1`, and `2` separately:

```bash
#!/usr/bin/env bash
set -euo pipefail

TF_ROOT="${REPOSITORY_ROOT}/infrastructure/environments/staging"
PLAN_PATH="${RUNNER_TEMP}/staging.tfplan"

export TF_IN_AUTOMATION=1
export TF_INPUT=0
export TF_VAR_environment="staging"

terraform -chdir="$TF_ROOT" init \
  -input=false \
  -no-color \
  -lockfile=readonly

terraform -chdir="$TF_ROOT" validate -no-color

set +e
terraform -chdir="$TF_ROOT" plan \
  -input=false \
  -no-color \
  -lock-timeout=5m \
  -var-file="config/staging.tfvars" \
  -detailed-exitcode \
  -out="$PLAN_PATH"
PLAN_EXIT_CODE=$?
set -e

case "$PLAN_EXIT_CODE" in
  0)
    echo "No changes."
    ;;
  2)
    echo "Plan created: $PLAN_PATH"
    echo "Pass artifact to review step."
    ;;
  *)
    echo "Plan failed with exit code $PLAN_EXIT_CODE."
    exit "$PLAN_EXIT_CODE"
    ;;
esac
```

`REPOSITORY_ROOT` and `RUNNER_TEMP` must be provided by the runner or calling step. The script only creates and classifies the plan; the apply step runs in a separate job after review.

## 11. Example PowerShell Script for a Plan Workflow

On Windows runners, use `$env:` to set environment variables and check `$LASTEXITCODE` after each Terraform command:

```powershell
$TerraformRoot = (Resolve-Path ".\infrastructure\environments\staging").Path
$PlanPath = Join-Path $env:TEMP "staging.tfplan"

$env:TF_IN_AUTOMATION = "1"
$env:TF_INPUT = "0"
$env:TF_VAR_environment = "staging"

terraform "-chdir=$TerraformRoot" init -input=false -no-color -lockfile=readonly
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

terraform "-chdir=$TerraformRoot" validate -no-color
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

terraform "-chdir=$TerraformRoot" plan -input=false -no-color -lock-timeout=5m -var-file="config/staging.tfvars" -detailed-exitcode "-out=$PlanPath"
$PlanExitCode = $LASTEXITCODE

switch ($PlanExitCode) {
    0 {
        Write-Output "No changes."
        exit 0
    }
    2 {
        Write-Output "Plan created: $PlanPath"
    }
    default {
        Write-Error "Terraform plan failed with exit code $PlanExitCode."
        exit $PlanExitCode
    }
}
```

If the apply step lives in another job, transfer the plan artifact through secure storage and verify the file exists before invoking:

```powershell
terraform "-chdir=$TerraformRoot" apply -input=false -no-color $PlanPath
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

The plan path in the example must point to the exact reviewed file. Do not regenerate a plan between approval and apply and treat it as the same change.

## 12. Managing Secrets and Sensitive Data

Secrets can be passed via `TF_VAR_name` environment variables supplied by a secret management system to the process. Never write secrets directly into scripts, committed variable files, command-line arguments, or logs.

Key principles:

- Use the CI/CD secret store to inject values into the job at runtime.
- Restrict read access to runner environment variables and artifacts.
- Avoid passing secrets in `-var="password=..."` because command lines can show up in logs or process listings.
- Set `sensitive = true` on input variables so Terraform redacts values in standard output.
- Understand that `sensitive` only controls display; values can still be stored in state or plans if used in resources.
- Protect remote state, plan files, logs, and temporary files at the appropriate sensitivity level.

Example declaration:

```hcl
variable "database_password" {
  description = "Database password provided by secret store"
  type        = string
  sensitive   = true
}
```

In a pipeline, the secret store can set `TF_VAR_database_password` for the Terraform process. After the job finishes, ensure the runner does not retain variables or temporary files beyond retention policies.

## 13. Managing Concurrent Processes and Working Directories in CI

Never allow multiple jobs to operate concurrently inside the same Terraform working directory. Concurrent `init` runs can overwrite local metadata; `plan`/`apply` runs can contend for backend locks or overwrite shared artifacts unexpectedly.

Organizational practices:

- Give each job its own checkout or directory workspace.
- Give each environment an explicitly defined root module and variable files.
- Use unique plan artifact paths per run; never reuse shared filenames across parallel jobs.
- Use backend locking to protect state when multiple processes may touch the same state.
- Use a dedicated Terraform data directory per job if setting `TF_DATA_DIR`.
- Do not share `TF_WORKSPACE` or secrets across jobs targeting different environments.

Backend locks coordinate operations on state; they do not protect local configuration files or plan artifacts from being overwritten. Pipelines must manage both layers.

## 14. Diagnosing Common Errors in Scripts

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Terraform cannot find configuration | Wrong working directory or wrong `-chdir` | Print root path, verify directory contains config files |
| Var file not found | Relative path evaluated from unexpected root module | Check path resolution after applying `-chdir` |
| Terraform prompts for values in CI | Missing input variable or prompt not disabled | Check `TF_VAR_*`, var files, and `-input=false` |
| Providers/backend uninitialized | `TF_DATA_DIR` changed between init and plan | Use the exact same data directory across all commands for a root module |
| Wrong workspace | `TF_WORKSPACE` variable inherited from environment | Print active workspace and select the right workspace explicitly |
| Pipeline fails plan despite changes | Exit code `2` from `-detailed-exitcode` unhandled | Distinguish codes 0, 1, and 2 |
| Apply differs from reviewed plan | Pipeline generated a new plan or used wrong artifact | Apply the exact approved plan file |
| State lock timeout | Another job holds the lock or old process hasn't finished | Check running jobs and backend lock; do not disable locks arbitrarily |
| Logs contain sensitive data | Overly verbose logging or permissive artifact access | Lower log level, restrict permissions, and scrub artifacts |

When debugging, log the root module, workspace, backend context, Terraform version, and input variable sources. Never print secrets to logs just to reproduce an error.

## 15. Standard Workflow for an Automated Terraform Run

A script workflow can follow this sequence:

1. Determine the repository root and root module using explicit paths.
2. Select the environment and workspace; verify they match the current job.
3. Load environment variables from configuration and secret stores.
4. Run `terraform init` with lock file handling matching policy.
5. Run `terraform validate` to check configuration validity.
6. Run `terraform plan` with variable files, lock timeout, and a dedicated plan output path.
7. Handle the plan exit code; stop on error, exit cleanly if no changes.
8. Store the plan artifact securely and pass it to the review/approval stage.
9. Apply the exact approved plan artifact.
10. Record execution results and clean up temporary data per policy.

Overall flow:

```mermaid
flowchart TD
  A[Select root module and environment] --> B[Load environment variables and secrets]
  B --> C[terraform init]
  C --> D[terraform validate]
  D --> E[terraform plan -out]
  E --> F{Exit code}
  F -->|0: No changes| G[Finish successfully]
  F -->|1: Error| H[Stop and diagnose]
  F -->|2: Changes present| I[Store plan artifact]
  I --> J[Review and approve]
  J --> K[Apply exact approved plan]
```

This workflow ensures every run is traceable to its configuration, environment, input variables, and approved plan. Approval gates and apply permissions must be configured in the CI/CD system according to environment risk level.

## 16. Common Misconceptions

**"Terraform runs every file in the repository."** False. Terraform processes the configuration of the root module in the chosen working directory; child modules are loaded only via module calls.

**"Setting `TF_VAR_name` is the only way to pass variables."** False. You can use variable files or `-var` flags; pick one clear source and understand precedence rules.

**"`TF_IN_AUTOMATION=1` auto-approves apply."** False. This variable only signals automation context; it does not replace review workflows or prompt-control flags.

**"`TF_DATA_DIR` is where remote state is stored."** False. It controls Terraform's local working data; the backend determines where state is stored.

**"Plan exit code 2 is an error."** False when using `-detailed-exitcode`; code 2 means the plan succeeded and changes are present.

**"You can re-apply an old plan artifact anytime."** False. Plans are tied to state and configuration at creation time; if state or relevant conditions change, Terraform may reject it or the plan may no longer reflect current intent.

**"Setting `-auto-approve` in an environment variable makes pipelines simpler."** Doing so can bypass essential controls. Use reviewed plan artifacts and an appropriate approval gate instead.

## 17. Self-Assessment Check

1. What is a root module, and from which directory does Terraform determine its configuration?
2. Where must `-chdir` appear in a Terraform command?
3. Distinguish `path.root`, `path.module`, and `path.cwd`.
4. How does `TF_VAR_name` supply input variables, and what is the precedence order of variable sources?
5. What problems do `TF_WORKSPACE`, `TF_INPUT`, and `TF_IN_AUTOMATION` address?
6. Distinguish `TF_DATA_DIR` from backend state and `TF_PLUGIN_CACHE_DIR`.
7. How does `TF_CLI_ARGS_plan` affect the plan command?
8. Why must scripts using `-detailed-exitcode` handle exit code 2 separately?
9. Why should you apply the exact saved plan that was reviewed?
10. Which data in the CLI workflow must be protected like secrets?

Once able to answer these questions, learners can organize root modules by environment, control Terraform via environment variables and CLI flags, write scripts with clear error handling, and connect `plan`/`apply` with a safe review workflow.