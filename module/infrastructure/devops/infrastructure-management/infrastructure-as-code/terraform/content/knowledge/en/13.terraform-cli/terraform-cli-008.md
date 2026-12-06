# Understanding Non-Interactive Mode, -input=false, and Exit Code Handling

## Objectives

Terraform often runs in an interactive terminal: the CLI can prompt for input variable values, confirmation to apply, or how to handle backend changes. In CI/CD, containers, or automated tasks, no human is waiting to answer those prompts. A pipeline must know its input data ahead of time, disable interactive prompts, distinguish a no-change plan from a plan with changes, and handle Terraform process exit codes accurately.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. This lesson focuses on non-interactive execution mode, using `-input=false`, the difference between input prompts and approval, and reading exit codes so pipelines do not mistake planned changes for execution errors.

After completing this lesson, you will be able to:

- Distinguish interactive and non-interactive Terraform command execution.
- Explain what `-input=false` does and what it does not do.
- Supply input variables and backend/provider authentication to automated runs.
- Distinguish `-input=false` from `-auto-approve`.
- Explain exit codes `0`, `1`, and `2` when using `terraform plan -detailed-exitcode`.
- Write safe exit code handling branches in Bash and PowerShell.
- Design pipelines that apply only after a plan with changes has been reviewed and approved.
- Protect saved plans, state, and logs in CI/CD workflows.

## Why Do Pipelines Need Non-Interactive Mode?

In a personal terminal, Terraform can prompt the user when an input variable is missing or confirmation is required. This is convenient when learning and experimenting, but unsuitable for automated pipelines because processes can hang waiting for input or fail when no interactive terminal is attached.

Situations that can trigger prompts include:

- An input variable lacks a `default` and has not been supplied a value.
- `terraform apply` needs an operator to confirm the plan.
- `terraform init` detects a backend change and needs confirmation on how to handle state.
- A CLI option or backend requires a value the pipeline has not supplied.

A CI/CD job should receive all inputs from reviewed configuration, environment-appropriate variable files, environment variables, or a secret store. When required data is missing, the job must fail fast with a clear error rather than waiting for user input.

## What Does `-input=false` Do?

`-input=false` instructs Terraform not to prompt the user for interactive input during the running command. It can be used with commands such as `init`, `plan`, and `apply`:

```shell
terraform init -input=false
terraform plan -input=false
terraform apply -input=false
```

When input is disabled, Terraform relies on values already supplied by configuration or flags. If a required input variable has no value, Terraform errors out instead of displaying a prompt. Depending on the situation, operations requiring interactive confirmation such as backend migration also cannot wait for a response and will fail unless resolved via configuration or appropriate flags.

`-input=false` does not generate default values, supply credentials, ignore configuration errors, or auto-approve changes. It solely disables interactive prompting in that command.

You can set the `TF_INPUT=0` environment variable to disable input prompts for Terraform commands in the current environment. When explicit clarity is needed per pipeline step, passing `-input=false` directly on the command line makes the non-interactive behavior visible at the point of invocation.

## Supplying Input Variables Before Running

Suppose a configuration declares variables:

```hcl
variable "environment" {
  description = "Deployment environment."
  type        = string
}

variable "instance_count" {
  description = "Number of instances to create."
  type        = number
  default     = 2
}
```

`environment` has no default, so Terraform must be supplied a value. For non-interactive runs, you can use a variable file:

```hcl
# prod.tfvars
environment    = "prod"
instance_count = 3
```

Then run:

```shell
terraform plan -input=false -var-file="prod.tfvars"
```

Terraform reads values from the file without prompting the user. Common variable sources include:

| Source | Example | Notes |
|---|---|---|
| `default` value in variable | `default = 2` | Used when not overridden by another source |
| Auto-loaded variable files | `terraform.tfvars`, `*.auto.tfvars` | Terraform loads these automatically by filename rules |
| Explicitly specified file | `-var-file="prod.tfvars"` | Makes the target environment explicit |
| CLI flag | `-var="environment=prod"` | Good for small, non-sensitive values; avoid secrets on command line |
| Environment variable | `TF_VAR_environment=prod` | Useful when CI/CD injects values at runtime |

When the same variable is set in multiple sources, Terraform follows input variable precedence rules. Avoid setting the same variable in multiple places unnecessarily; pipelines should have one clear source of truth for easy review.

## Supplying Credentials for Providers and Backends

`-input=false` does not log into the cloud or backend for you. Providers and backends must authenticate using an execution-platform-appropriate mechanism such as workload identity, IAM roles, service principals, or secrets injected from a secret manager.

For example, when running in an AWS environment with an assigned IAM role, the provider can use the default credential chain:

```hcl
provider "aws" {
  region = var.aws_region
}
```

The pipeline does not need access keys written in HCL. For other platforms, use the corresponding provider and backend authentication mechanism. Ensure the job has the least-privilege permissions required to read dependencies, access state, and apply approved changes.

Avoid passing passwords or tokens via `-var` flags whenever possible, because command lines can show up in shell history, logs, or process listings. If sensitive input variables are needed, inject them via a secret store and protect state, plan artifacts, and logs; `sensitive = true` only redacts certain displays and does not exclude secrets from state.

## Distinguishing `-input=false` and `-auto-approve`

These two options govern two distinct forms of interaction:

| Option | Controls What? | Effect |
|---|---|---|
| `-input=false` | Input data prompts | Terraform does not prompt for values; missing required inputs fail |
| `-auto-approve` | Apply confirmation prompt | Skips the plan approval prompt and allows direct apply |

Example:

```shell
terraform apply -input=false
```

This command disables input data prompts. If a direct apply requires confirmation without a saved plan, Terraform does not prompt the user and treats confirmation as declined, so changes are not applied.

```shell
terraform apply -input=false -auto-approve
```

This command both disables input prompts and skips the apply confirmation step. Use it only when the pipeline already enforces clear approval gates and deployment permissions. Never add `-auto-approve` just to get a job to pass; without a review gate, erroneous changes could be applied automatically.

An alternative workflow creates a saved plan, reviews the artifact, and applies the exact saved plan:

```shell
terraform plan -input=false -out=tfplan
terraform show tfplan
terraform apply -input=false tfplan
```

When passing a saved plan file to `terraform apply`, Terraform executes that exact stored plan without asking for confirmation again. A saved plan can therefore pass through a dedicated review or approval step before apply. Plan files must be protected because they can contain sensitive data.

## Basic Terraform Exit Codes

An exit code is the numeric status returned by a process to the shell or CI/CD system when a command finishes. Typically, code `0` indicates successful completion and non-zero indicates an error or a command-defined special status.

For many Terraform commands like `init`, `validate`, and `apply`, pipelines commonly treat `0` as success and `1` as failure. However, always check the conventions of the specific command and flags being run; never apply a single blanket rule across all commands and options.

Of special importance is `terraform plan -detailed-exitcode`:

| Exit Code | Meaning with `-detailed-exitcode` | How Pipelines Should Interpret It |
|---:|---|---|
| `0` | Plan succeeded, no changes | No apply needed |
| `1` | Error creating plan | Stop job and report error |
| `2` | Plan succeeded, changes present | Save plan, proceed to review/approval |

Without `-detailed-exitcode`, a successful plan normally returns `0` whether changes exist or not. Therefore, pipelines needing to distinguish "no changes" from "changes present" must enable this option and treat code `2` as a valid status requiring review rather than a technical error.

## Combining `-detailed-exitcode` with a Saved Plan

You can create a plan file and receive detailed exit codes in the same command:

```shell
terraform plan -input=false -detailed-exitcode -var-file="prod.tfvars" -out="prod.tfplan"
```

If the return code is `0`, the configuration has no changes to apply. If the code is `2`, Terraform produced a plan with changes; `prod.tfplan` can be passed to the review step. If the code is `1`, planning failed and the pipeline must stop.

Do not apply automatically just because the return code is `2`. This code only means changes exist; it does not confirm that those changes are safe or approved. Inspect contents with `terraform show`, run policy checks if available, and only then permit the apply step.

When applying a saved plan, state may have changed since the plan was created. Terraform may reject a stale saved plan; in that case, generate a new plan and re-review instead of forcing an old artifact.

## Handling Exit Codes in Bash

In Bash, `$?` holds the exit code of the most recently executed command. Capture this code immediately after the Terraform command, before running `echo`, `cat`, or any other command that would overwrite `$?`.

Example handling `terraform plan -detailed-exitcode`:

```bash
if terraform plan -input=false -detailed-exitcode -out=tfplan; then
  plan_rc=0
else
  plan_rc=$?
fi

case "$plan_rc" in
  0)
    echo "No changes detected."
    ;;
  2)
    echo "Changes detected. Review the saved plan before apply."
    ;;
  *)
    echo "Terraform plan failed with exit code $plan_rc."
    exit "$plan_rc"
    ;;
esac
```

The `if ... else` construct captures code `2` as a handleable branch. If a script uses `set -e`, write an intentional check branch like the example so code `2` does not abort the shell before the pipeline classifies it.

If the plan has changes, the next steps should store the artifact, require review/approval, and apply only after authorization:

```bash
terraform apply -input=false tfplan
```

When applying a saved plan, you do not need to add `-auto-approve` to bypass a confirmation prompt for the stored plan. Permission to run the apply step and the approval gate must still be enforced by the CI/CD platform.

## Handling Exit Codes in PowerShell

In PowerShell, `$LASTEXITCODE` holds the exit code of the most recent native program, such as `terraform.exe`. Read this variable immediately after the Terraform command:

```powershell
terraform plan -input=false -detailed-exitcode -out=tfplan
$planExitCode = $LASTEXITCODE

switch ($planExitCode) {
    0 {
        Write-Host "No changes detected."
    }
    2 {
        Write-Host "Changes detected. Review the saved plan before apply."
    }
    default {
        Write-Error "Terraform plan failed with exit code $planExitCode."
        exit $planExitCode
    }
}
```

`$?` and `$LASTEXITCODE` are not the same. `$?` reports the boolean success status of the last PowerShell command; `$LASTEXITCODE` holds the numeric exit code of the native process. When you need to distinguish `0`, `1`, and `2` accurately from Terraform, always use `$LASTEXITCODE`.

In PowerShell 7, `$PSNativeCommandUseErrorActionPreference` can affect how non-zero native exit codes interact with error preferences. Regardless of PowerShell version, check and capture `$LASTEXITCODE` immediately after the Terraform command so branching never relies on parsing text output.

## Controlled CI/CD Flow Pattern

A pipeline can be structured into these steps:

~~~mermaid
flowchart TD
    A[Checkout configuration] --> B[Inject identity and input variables]
    B --> C[terraform init -input=false]
    C --> D[terraform validate]
    D --> E[terraform plan -detailed-exitcode -out=tfplan]
    E --> F{Exit code?}
    F -->|0: no changes| G[Mark plan succeeded, skip apply]
    F -->|1: error| H[Stop pipeline and report error]
    F -->|2: changes| I[Publish plan artifact securely]
    I --> J[Review and approval]
    J --> K[terraform apply tfplan]
    K --> L[Post-check and record outcome]
~~~

Condensed Bash pattern for the plan portion:

```bash
set -e

terraform init -input=false
terraform validate

if terraform plan -input=false -detailed-exitcode -var-file=prod.tfvars -out=tfplan; then
  plan_rc=0
else
  plan_rc=$?
fi

if [ "$plan_rc" -eq 0 ]; then
  echo "No infrastructure changes."
elif [ "$plan_rc" -eq 2 ]; then
  echo "Plan artifact is ready for review."
  # Pipeline stores tfplan and awaits approval in a separate job.
else
  echo "Plan failed with exit code $plan_rc."
  exit "$plan_rc"
fi
```

The snippet above only illustrates planning and classification. Real pipelines must transfer the `tfplan` artifact over a secure channel, bind approval to the exact commit and environment, and run apply in a job with deployment permissions. Never reuse a plan artifact after configuration or state has changed.

## Common Errors in Non-Interactive Mode

| Symptom | Common Cause | Resolution |
|---|---|---|
| Job fails due to missing input variable | Variable lacks a default and was not provided | Use variable files, `TF_VAR_`, or a controlled input source |
| Job fails during backend init | Missing credentials, backend config, or unanswerable migration prompt | Supply identity/config before init; specify `-reconfigure` or `-migrate-state` explicitly |
| Apply fails due to missing confirmation | `-input=false` disables prompts but does not auto-approve direct apply | Use a saved plan behind an approval gate, or `-auto-approve` only where policy permits |
| Pipeline treats a plan with changes as an error | Treating every non-zero code as failure | When using `-detailed-exitcode`, distinguish code `2` from code `1` |
| Pipeline reports success despite plan failure | Parsing text output only, or overwriting `$?`/`$LASTEXITCODE` before saving | Capture the exit code immediately after the Terraform process |
| Pipeline applies an old plan | Artifact used after state or configuration changed | Generate a new plan and re-review when a saved plan becomes invalid |
| Secrets appear in logs | Printing environment variables, enabling debug logs, or passing secrets on CLI | Use a secret store, masking, restrict logging, and protect state/plans |

## Review Checklist Before Enabling Non-Interactive Mode

- Every required input variable has a clear source.
- Backend and provider authenticate using an identity or securely injected secret.
- Terraform commands use `-input=false` in appropriate automated steps.
- Apply workflow enforces an approval gate; `-auto-approve` is used only where authorized by policy.
- If `-detailed-exitcode` is used, the pipeline handles codes `0`, `1`, and `2` separately.
- Exit codes are saved immediately after the native command, never inferred from screen messages.
- Saved plans and state are protected as data that may contain secrets.
- Plan artifacts are tied to the exact commit, workspace, backend, and environment.
- Jobs fail clearly when inputs or credentials are missing or when planning errors occur.

## Self-Check Questions

1. What does `-input=false` do when Terraform is missing a required input variable?
2. Why is `-input=false` not equivalent to `-auto-approve`?
3. When using `terraform plan -detailed-exitcode`, what does code `2` indicate?
4. Why must a pipeline capture `$?` in Bash or `$LASTEXITCODE` in PowerShell immediately after the Terraform command?
5. When plan returns code `2`, what steps must happen before apply?
6. Why must saved plans be protected and not reused after state has changed?

You have completed this lesson when you can configure a Terraform command to run non-interactively, supply all required variables and credentials, distinguish input prompts from approval prompts, and write accurate exit code handling for `terraform plan -detailed-exitcode`.

In the Terraform module, non-interactive mode keeps CI/CD runs reliable without hanging for input. Pipeline quality relies on controlled inputs, reviewing saved plans, and handling exit codes according to command semantics; a process exiting with code `2` means changes need review, and must never be mistaken for an error or auto-applied blindly.