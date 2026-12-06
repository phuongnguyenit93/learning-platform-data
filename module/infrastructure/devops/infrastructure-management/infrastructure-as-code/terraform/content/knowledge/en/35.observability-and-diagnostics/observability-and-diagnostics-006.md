# Using TF_LOG and TF_LOG_PATH with Sensitive Data Controls

Terraform can record detailed logs covering initialization, configuration evaluation, planning, and provider communication. These logs help find root causes when a resource is not created as expected, an API returns errors, or a provider runs slowly. However, high-verbosity logs can also contain configuration values, input data, authentication details, or request and response payloads. Therefore, enabling logging must be paired with scoping, log file protection, and procedures to disable, archive, or remove data after diagnosis.

Within the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module, this content belongs to the **Observability and Diagnostics** chapter. When operating Terraform through `plan`, `apply`, and CI/CD, practitioners need to know how to gather sufficient evidence to troubleshoot errors while protecting state, backends, credentials, and managed system data.

## Learning objectives

After this lesson, you can:

- Explain the roles of `TF_LOG` and `TF_LOG_PATH`, as well as the relationship between the two environment variables.
- Select an appropriate log level and scope the duration, Terraform command, and components to observe.
- Enable logging in a controlled session on Bash or PowerShell.
- Identify sensitive data that may appear in logs and protect log files on both personal workstations and pipelines.
- Disable logging after diagnosis, handle collected logs, and respond when secrets are at risk of exposure.

## 1. How does Terraform logging work?

Terraform CLI and providers can emit diagnostic information at multiple levels. When logging is enabled, this information reveals what happens inside a Terraform command, such as:

- Terraform loading configuration, initializing the backend, or preparing providers.
- A resource being read, created, updated, or deleted.
- A provider sending requests to a platform API and receiving responses.
- An operation being retried, waiting, or terminating with an error.
- A component encountering a configuration, authentication, network connectivity, or data processing error.

Logs add visibility into execution flow. They do not replace Terraform state, plans, outputs, provider error messages, or target system logs. Each source of evidence answers a different question: state shows which resources Terraform tracks; plans describe proposed changes; logs provide an execution trace; target service logs show how the platform application or API processed requests.

### `TF_LOG`: enabling and choosing verbosity

The `TF_LOG` environment variable enables Terraform logging. You can choose from the following common levels:

| Level | Purpose | Usage |
|---|---|---|
| `TRACE` | Very detailed execution trace | Use when deep investigation is needed and scope is already narrowed |
| `DEBUG` | Debugging information | Reasonable starting point for many diagnostic scenarios |
| `INFO` | General informational events | Track progress when deep traces are unnecessary |
| `WARN` | Warnings about unusual conditions | Inspect issues that may affect results |
| `ERROR` | Recorded errors | Focus on incidents that occurred |

Level names are usually uppercase. `TRACE` generates large volumes of data and can record sensitive details during processing. Start with a less verbose level such as `DEBUG`; only escalate to `TRACE` when existing evidence is insufficient and a secure log storage location is prepared.

To disable logging, unset or remove the `TF_LOG` variable from the Terraform process environment. Do not leave this variable set persistently in shell profiles, workstation configurations, or shared runner environments.

### `TF_LOG_PATH`: specifying where logs are written

`TF_LOG_PATH` specifies the destination log file. This variable takes effect when logging is enabled via `TF_LOG`. If `TF_LOG_PATH` is unset, logs may be written to standard output or standard error of the process depending on how it is invoked and the environment.

Example:

```bash
TF_LOG=DEBUG TF_LOG_PATH=/secure/temp/terraform-debug.log terraform plan
```

The command above enables `DEBUG` level, directs logs to the chosen path, and applies those environment variables only to the invoked Terraform process. The illustrative path must be replaced with a private directory with appropriate access permissions. Do not place logs inside a committed source code directory or a public artifact directory.

`TF_LOG_PATH` only determines the output location. It does not encrypt logs, automatically mask sensitive values, set retention limits, or control who can download the file.

### Global vs. per-component logging

Some Terraform versions support `TF_LOG_CORE` and `TF_LOG_PROVIDER` to tune log levels separately for core and providers. They are useful once the area to investigate is identified, such as needing detailed provider interaction without raising log verbosity for every component.

Example in a version supporting these variables:

```bash
TF_LOG_CORE=INFO TF_LOG_PROVIDER=DEBUG terraform plan
```

Check the documentation for the Terraform version in use before applying. Not every environment or version has identical logging behavior. When setting multiple log control variables simultaneously, understand each variable's precedence and scope to avoid collecting more data than intended.

## 2. Why can logs contain sensitive data?

A Terraform command can process many types of data beyond the configuration lines operators see. During execution, the CLI and providers may log details related to:

- Input variable values, resource attributes, and rendered template data.
- Account names, email addresses, private IP addresses, hostnames, project names, or resource identifiers.
- Credentials, access tokens, API keys, session info, and request headers.
- Cloud provider API request or response bodies.
- Backend connection info, provider configurations, or paths containing internal data.
- Command contents, environment variables, or error messages containing passed-in data.

The degree of exposure depends on Terraform, the provider, versions, operations, and how each component logs. You cannot assume a value will always be masked just because it is declared sensitive in configuration.

### The `sensitive` attribute is not a log-redaction mechanism

Example:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}
```

The `sensitive = true` attribute makes Terraform hide the value in certain CLI outputs and UI displays. It does not encrypt the value in state, does not guarantee providers will not log the value, and does not replace access controls, encryption, or data retention policies.

Similarly, using a secret manager to supply credentials does not eliminate all risks. Secrets can be read into the process, passed to providers, or appear in requests if logging components do not handle them safely. Control the secret source, how secrets are passed, process logs, and artifact storage locations.

### Classifying data before enabling logs

Before enabling logging, identify what data types logs may contain and who is permitted to view them. A practical classification:

| Data group | Examples | Handling |
|---|---|---|
| Authentication secrets | Passwords, access tokens, private keys, session cookies | Do not share raw logs; if exposed, consider revoking or rotating |
| Personal data | Emails, usernames, addresses, or identifiers | Restrict viewers, retention time, and shared content |
| Internal info | Private IPs, cloud account names, project IDs, hostnames | Store only in authorized locations; strip unnecessary parts before sharing |
| Operational info | Resource names, timestamps, error codes, request IDs | Useful for investigation; still require access controls and context |

You do not need to collect the entire log to prove an error. Prioritize timestamps, error codes, request IDs, component names, and lines directly tied to the failing operation.

## 3. Controlled log-enabling workflow

A safe workflow can be divided into six steps:

1. Define the question to answer, e.g., why the provider failed to create a security group or why the backend failed authentication.
2. Choose a command that reproduces the issue, such as `terraform plan`, and pick the lowest sufficient log level.
3. Create a private log directory with restricted permissions and a unique filename for the run.
4. Enable `TF_LOG` along with `TF_LOG_PATH` scoped to a single process or temporary session.
5. Run the exact operation to diagnose, recording exit code and failure timestamp.
6. Disable logging, inspect the log in a secure place, strip unnecessary data, and delete temporary copies per retention policy.

Avoid enabling `TRACE` across every command for an entire workday. If the issue occurs during `terraform plan`, start with that exact command. Only run `apply` when investigating behavior that appears solely during actual modifications and with corresponding operational approval.

### Bash: enabling for a single command only

The following example creates a private temporary directory, sets restrictive default file permissions, and passes log variables only to the `terraform plan` command:

```bash
umask 077
log_dir="$(mktemp -d "${TMPDIR:-/tmp}/terraform-log.XXXXXX")"
log_file="$log_dir/terraform-plan.log"

TF_LOG=DEBUG TF_LOG_PATH="$log_file" terraform plan
terraform_exit_code=$?

printf 'Terraform exit code: %s\n' "$terraform_exit_code"
printf 'Log file: %s\n' "$log_file"

exit "$terraform_exit_code"
```

`umask 077` restricts default permissions on files created by the process in POSIX environments. A dedicated temporary directory avoids filename collisions across runs. Verify actual directory permissions on the OS and runner in use; do not assume every platform enforces permissions identically.

The example intentionally keeps the log file so the operator can inspect it inside the protected directory. Afterward, delete or move the log to an approved archive per policy. Do not auto-delete before collecting needed evidence.

### PowerShell: enabling in a diagnostic session

On Windows, environment variables can be set within the current PowerShell process:

```powershell
$logDir = Join-Path $env:TEMP ("terraform-log-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $logDir | Out-Null

$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = Join-Path $logDir "terraform-plan.log"

terraform plan
$terraformExitCode = $LASTEXITCODE

Remove-Item Env:TF_LOG
Remove-Item Env:TF_LOG_PATH

Write-Host "Terraform exit code: $terraformExitCode"
Write-Host "Log file: $logDir\terraform-plan.log"
exit $terraformExitCode
```

The directory in the example sits under the user's temp directory. In corporate environments, use a managed directory and verify ACLs allow reading only by required operators or runner accounts. If the PowerShell session already had `TF_LOG` or `TF_LOG_PATH` set beforehand, save and restore prior values instead of blindly removing them. You can run the example in a temporary PowerShell process to avoid affecting other sessions.

### Choosing log level by objective

| Scenario | First step | When to increase verbosity |
|---|---|---|
| Terraform stops at initialization | Read error message and use `DEBUG` if needed | When internal core or provider traces are needed |
| Provider returns API error | Use `DEBUG` and save private log | Use `TRACE` briefly if full request/response sequence is needed |
| Backend connection fails | Check endpoint, permissions, and backend config | Increase logs when separating init, auth, and connectivity errors |
| Resource retries or waits long | Record timestamps and use `DEBUG` | Increase logs to find slow steps or retry loops |
| Cannot reproduce error | Collect versions, timestamps, and run conditions | Enable deep logging only on a controlled reproduction run |

## 4. Protecting logs on personal workstations and CI/CD

Log files should be treated as operational data that may contain secrets. Protect them from creation to deletion:

- Use a dedicated directory with read access restricted to required operators or runner accounts.
- Generate a unique filename per run to prevent overwriting or mixing incidents.
- Do not write logs into repositories, public directories, broadly shared workspaces, or default artifacts.
- Do not send raw logs over email, chat, public tickets, or source repositories.
- Set short retention periods aligned with investigation needs and organizational policy.
- If centralized storage is required, use an approved system with access control, encryption, access auditing, and appropriate retention.
- Consider logs from the shell, runner, providers, and secret management systems; protect each separately.

### In pipelines

If log collection is needed in CI/CD, enable it only in the specific job and for the shortest possible duration. Illustrative shell example:

```bash
log_file="$RUNNER_TEMP/terraform-plan-debug.log"
TF_LOG=DEBUG TF_LOG_PATH="$log_file" terraform plan
terraform_exit_code=$?

# Upload logs only to a protected artifact store after checking policy.
exit "$terraform_exit_code"
```

`RUNNER_TEMP` is an example variable in some CI environments; replace it with the private temp directory of the runner in use. Do not upload logs to artifacts with unrestricted viewing or long retention. If a pipeline automatically saves artifacts on job failure, check that policy before enabling logging.

Integration considerations:

- Do not set `TF_LOG=TRACE` at the organization, project, or shared runner level when only one job needs diagnosis.
- Do not put secrets into command-line arguments or debug commands just for easier observability.
- Do not treat CI masking as a guarantee. Masking may fail to recognize encoded, transformed, split values, or values appearing in unexpected contexts.
- Do not print log contents to the console if console output is retained longer or accessible to more people than a private log file.
- Unset log variables in every job exit branch and verify artifact upload steps are properly restricted.
- Record Terraform, provider, runner versions, and execution timestamps so logs can be correlated with the reproduction environment.

### Do not confuse logs with state and plans

Protecting logs does not replace protecting other Terraform files. State can contain sensitive data even when outputs are marked `sensitive`. Saved plans can also contain configuration data and computed values. These files need protection under dedicated policies for backends, encryption, access control, locking, and retention.

Do not bundle state, plans, logs, and configuration files containing secrets into a single artifact simply because they were produced in one job. Each data type needs appropriate recipients, purposes, and retention periods.

## 5. Analyzing logs and sharing evidence safely

Detailed logs are often long and can contain many unrelated lines. When investigating:

1. Start from the time the command failed and the Terraform exit code.
2. Find the first relevant error, then read the lines immediately before and after it to understand the sequence of events.
3. Record provider/resource names, API operations, HTTP or error codes, request IDs, and timestamps if available.
4. Correlate with CLI error messages, resource status, plans, and target service logs.
5. Narrow the cause down to a category such as authentication, access permissions, networking, API limits, input data, or provider bug.
6. Create a minimal excerpt for sharing; keep the original in a protected location if policy permits.

Do not treat the last line of the log as the root cause. The final error may be a consequence of an earlier authentication or connection error. Nor should you assume every request reached the API just because a log line shows an operation starting; verify actual responses and outcomes.

### Redacting data before sharing

Before sending logs to colleagues, vendors, or support systems:

- Identify fields containing tokens, passwords, private keys, cookies, auth headers, personal data, and internal details.
- Replace values with consistent placeholders such as `<REDACTED_TOKEN_A>` to preserve the ability to trace the same value across lines.
- Retain timestamps, error codes, operation names, and request IDs if they are not classified as sensitive.
- Inspect encoded content, base64 strings, URLs with query strings, error messages, and response bodies as well.
- Re-read the entire redacted copy before sharing to ensure no secrets or out-of-scope data remain.

Do not rely on a single simple regex and assume the log is safe. Secret values can appear in many representations or unexpected fields. If redaction cannot be verified, share a textual error description and selected lines instead of a raw file.

## 6. Disabling logging and handling suspected secret exposure

After collecting sufficient evidence:

- Remove `TF_LOG`, `TF_LOG_PATH`, and other log-control variables from subsequent process environments.
- Check shell profiles, startup scripts, runner-level variables, and job configs to ensure logging does not remain unexpectedly enabled.
- Move logs that must be kept into an approved storage location; delete temporary copies and unnecessary artifacts per policy.
- Check sharing history, access permissions, and download timestamps if logs were stored in a shared location.
- Document the incident and scope of collected data so risk can be assessed.

If tokens, passwords, private keys, or credentials are found in logs that were shared or accessed outside authorized scope, treat it as a secret exposure incident:

1. Restrict access to the log copy and stop further sharing.
2. Identify which secrets were exposed, which systems use them, and the window of potential access.
3. Revoke or rotate credentials per organizational procedures.
4. Inspect access logs of affected services for signs of anomalous usage.
5. Delete or quarantine log copies per incident response procedures while preserving necessary evidence.
6. Adjust how logging is enabled, storage permissions, and sharing workflows to prevent recurrence.

Deleting a file from a workstation does not mean all copies are gone. Copies may remain in CI artifacts, caches, backups, download histories, or centralized logging systems. Handle every actual storage location according to organizational response policy.

## 7. Scenario example

A pipeline runs `terraform plan` and receives an error stating the provider cannot establish a session with the cloud API. The CLI message indicates an authentication error, yet it is unclear whether the cause is an expired credential, misconfigured profile, or the runner failing to receive a token.

A controlled investigation approach:

1. Confirm the runner, workspace, Terraform version, and provider version in use.
2. Check the identity provisioning mechanism and credential expiration without printing secrets to the console.
3. Re-run the exact `terraform plan` with `TF_LOG=DEBUG` and `TF_LOG_PATH` pointing to a private runner directory.
4. Look for timestamps, provider components, authentication operations, and response codes. Do not copy headers or payloads that might contain tokens into tickets.
5. If logs are insufficient, consider `TRACE` for a bounded run after assessing data exposure risk.
6. Determine whether the issue is an expired credential, bad profile config, or connectivity failure; fix the identity source or required permissions.
7. Disable logging, retain the inspected log for the required period, and delete temporary copies.

If the error stems from an expired credential, broadening role permissions or creating new tokens without justification increases risk. Identify the exact identity the runner uses, its expiration, and granted permissions before changing configuration.

## 8. Pre- and post-logging checklist

| Timing | Question to verify |
|---|---|
| Before enabling | Is the diagnostic goal clear? Can it be reproduced with a narrower command? |
| Before enabling | Is a lower log level sufficient without needing `TRACE`? |
| Before enabling | Does the log directory have restricted access and proper retention? |
| During run | Is logging enabled only for the exact required process or job? |
| During run | Are secrets kept out of console output and public artifacts? |
| After run | Were exit code, versions, and timestamps recorded? |
| After run | Were environment variables unset and the runner environment checked? |
| Before sharing | Was every sensitive piece of data inspected and redacted across the entire excerpt? |
| At completion | Were originals, excerpts, and artifacts archived or deleted per policy? |

## Self-check

1. Why is setting `TF_LOG_PATH` without enabling `TF_LOG` insufficient to make Terraform write logs to a file?
2. Does `sensitive = true` guarantee a value will not appear in provider logs? Explain.
3. An error only occurs during `terraform apply`. How would you scope and time-bound enabling logging?
4. Why is CI masking insufficient to guarantee logs are safe to share?
5. If a log containing a token was uploaded to an artifact accessible by many people, what response steps should be taken?

A solid answer should identify which environment variables are enabled, process scope, log level, storage location, types of data at risk of appearing, and how logs are handled after diagnosis.
