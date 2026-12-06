# Preventing Secret Leaks via Outputs, Provisioners, and Debug Logs

## Objectives

A secret can be marked `sensitive` and still appear in JSON outputs, plan files, provisioner commands, shell traces, or provider debug logs. Risk typically surfaces when a team needs to debug an apply run, print outputs for an application, or run server-configuration scripts. A single step that writes a value to logs or artifacts can leave the secret stored longer than the credential's intended lifetime and accessible to far more people than expected.

This lesson focuses on three common leak paths in Terraform: outputs, provisioners, and debug logs. You will learn how to design secret-free outputs, handle raw/JSON export data safely, pass inputs to provisioners while minimizing command-line exposure, control logs and artifacts in CI/CD, and respond when a secret has appeared out of scope.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module teaches practical infrastructure management using Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs—while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `Secrets and Security` chapter, the focus is on protecting secrets across output paths, provisioner execution, and log collection.

After completing this lesson, you will be able to:

- Explain when `sensitive` redacts outputs and what its limitations are.
- Identify `terraform output`, `terraform show`, and state inspection commands that can return sensitive data.
- Design outputs to publish only metadata or secret references rather than secret values.
- Avoid passing secrets directly in provisioner commands or shell arguments.
- Use `environment`, `quiet`, and wrapper scripts within their proper boundaries.
- Recognize the risks of `TF_LOG`, `TF_LOG_PATH`, TRACE logging, and shell tracing.
- Protect logs, saved plans, JSON outputs, and CI artifacts with proper access controls and retention.
- Respond to exposed secrets through rotation, auditing, and cleaning up copies per procedure.

## Through Which Paths Can Secrets Leak?

During a Terraform plan/apply run, data can flow through several places:

```text
Variable / provider / resource
          |
          +------> Terraform output
          |             |
          |             +--> CLI / JSON / CI log
          |
          +------> Provisioner
          |             |
          |             +--> command line / environment / script output
          |
          +------> Provider diagnostics
                        |
                        +--> TF_LOG / TF_LOG_PATH / CI artifact
```

| Leak Path | Example | Why It Needs Attention |
|---|---|---|
| Output | `terraform output -json` | JSON format can expose sensitive values in plaintext |
| Plan/state inspection | `terraform show -json`, `terraform state pull` | Raw data for automation can contain secrets and sensitive metadata |
| Provisioner | `local-exec` with token in command | Secrets can appear in command echoes, process arguments, or shell traces |
| Provisioner output | Script printing env vars or responses | Process output can be captured by Terraform and CI |
| Debug log | `TF_LOG=TRACE` | Logs can contain requests/responses, provider config, or sensitive data |
| CI artifact | Plans, JSON, logs, crash reports | Copies persist after the job and may be broadly shared |
| Shell tracing | `set -x`, PowerShell transcript | Variable-expanded commands can be written to logs |

Treat raw outputs, state, plans, and debug logs as sensitive data whenever they may contain values from providers or resources. Seeing `(sensitive value)` in the terminal does not prove other copies are masked.

## Protecting Outputs

### Marking Sensitive Outputs

If a module genuinely must export a secret value, mark the output as sensitive:

```hcl
output "bootstrap_password" {
  description = "Bootstrap password marked as sensitive."
  value       = var.bootstrap_password
  sensitive   = true
}
```

Terraform hides sensitive outputs in standard display commands. For instance, `terraform output` may display:

```text
bootstrap_password = <sensitive>
```

Redaction reduces the chance of a secret accidentally appearing in terminals or routine logs. It does not remove the value from state and is not an encryption mechanism. If a sensitive output is stored in root module state, anyone with permission to read raw state can retrieve the actual value.

Do not create secret outputs merely for convenience for end users or pipelines. Prefer publishing secret references such as ARNs, resource IDs, or secret manager names; workloads fetch secrets directly at runtime using their own identities.

### Be Careful with `terraform output -raw` and `-json`

The `-raw` and `-json` options are built for automation and can print sensitive values in plaintext. Examples:

```shell
terraform output -raw bootstrap_password
terraform output -json
```

Never run these commands in public pipeline logs, step summaries, pull request comments, or recorded terminals when outputs may contain secrets. If automation genuinely requires a raw value, pass it over a secure channel and never echo it to stdout.

Risky shell example:

```shell
# Avoid: the value is printed into the job log.
terraform output -raw bootstrap_password
```

If a script needs a non-sensitive value, retrieve only that specific output and follow least privilege. If it needs a secret, consider having the workload read directly from the secret manager instead of routing secrets through Terraform outputs.

### `terraform show -json` and State Inspection

`terraform show -json` exports plan/state data in JSON for policy engines or automation tools. Sensitive values can still appear inside the JSON; sensitivity metadata helps consumers recognize sensitive fields without stripping the values themselves.

```shell
terraform show -json tfplan
```

Similarly, `terraform state pull` fetches raw current state, and state inspection commands can display sensitive attributes. Avoid running them into logs, sharing their output, or storing JSON in unprotected artifacts.

If a policy engine needs plan JSON:

- Pass JSON over a pipe or temporary file with restricted read permissions.
- Never use `tee` to copy JSON into job logs.
- Protect temporary files and artifacts with access control, encryption, and retention.
- Delete temporary files per policy once policy evaluation finishes.
- Verify policy reports do not include sensitive values in error messages.

### Publishing Metadata Instead of Secret Values

Instead of outputting passwords, tokens, or private keys, publish the secret's identifier:

```hcl
output "database_secret_arn" {
  description = "ARN for the workload to locate the secret in the secret manager."
  value       = aws_secretsmanager_secret.database.arn
}
```

The application uses its workload identity to call the secret manager and read the secret when needed. Terraform manages only the secret resource, access policy, and reference; it does not need to read secret contents to publish them as outputs.

Do not confuse a secret ARN/reference with a secret value. A reference alone is normally insufficient to read the secret contents when IAM policies are properly configured, though it remains internal metadata and should not necessarily be published publicly.

### Outputs from Child Modules and Remote State

Child modules must mark outputs `sensitive` if they carry sensitive values. Root modules must preserve sensitivity when forwarding them. Still, sensitivity controls only display; raw state can still contain the data.

When another module uses `terraform_remote_state`, avoid placing secret values in outputs for sharing. Consumers may require read access to the state object, which can grant broader access than just reading one output. Use a secret manager with a dedicated policy or publish non-sensitive references instead of secrets.

## Provisioners as a Leak Surface

Provisioners run commands or scripts while Terraform creates, updates, or destroys resources. Common types:

- `local-exec`: runs commands on the machine executing Terraform.
- `remote-exec`: runs commands on a remote machine over a `connection` block.
- `file`: copies files from the machine executing Terraform to the remote machine.

Provisioners can help with certain bootstrap steps, yet Terraform recommends preferring native platform mechanisms, image baking, cloud-init, configuration management, or dedicated deployment systems whenever possible. Provisioners introduce dependencies on the runner machine, SSH/WinRM, operation ordering, and error handling; they also create extra paths for secrets to flow through commands, environments, and outputs.

### Avoid Interpolating Secrets Directly into Commands

Insecure example:

```hcl
resource "terraform_data" "configure_app" {
  provisioner "local-exec" {
    command = "deploy-tool login --token '${var.api_token}'"
  }
}
```

Interpolated values can appear in executed commands, process arguments, shell traces, or tool logs. Even when Terraform masks part of its output, child processes or scripts can still record the secret elsewhere.

Never place passwords, tokens, or private keys into command strings, URLs, command-line arguments, or error messages. Specifically avoid enabling `set -x` in scripts handling secrets.

### Passing Data via `environment` When `local-exec` Is Unavoidable

If a provisioner is strictly necessary, pass values via `environment` instead of interpolating them into the command:

```hcl
resource "terraform_data" "configure_app" {
  provisioner "local-exec" {
    command = "./scripts/configure-app.sh"

    environment = {
      API_TOKEN = var.api_token
      APP_NAME  = var.app_name
    }
  }
}
```

The script reads `API_TOKEN` from the environment without printing it to stdout/stderr. This keeps the secret off the command line directly, though it does not eliminate all risk: sufficiently privileged processes on the same host can inspect the environment, child processes may log variables, and Terraform/providers may still store data depending on context.

A script should only verify the variable is present without printing its value:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${API_TOKEN:?API_TOKEN is required}"
deploy-tool login --token-stdin <<EOF
${API_TOKEN}
EOF
unset API_TOKEN
```

Use `--token-stdin` only if the tool actually supports it. Do not assume every CLI accepts secret input on stdin. If a tool accepts secrets only via arguments, reconsider the integration and process inspection risks before using it.

Scripts must never enable shell tracing (`set -x`) while secrets are in the environment. If the script invokes child tools, verify whether those tools log requests, commands, or environment variables. `unset` shortens lifetime in the current shell, but does not erase copies already logged by other processes.

### Understanding `quiet` in `local-exec`

`local-exec` supports `quiet = true` so Terraform omits printing the executed command in normal output:

```hcl
resource "terraform_data" "configure_app" {
  provisioner "local-exec" {
    command = "./scripts/configure-app.sh"
    quiet   = true
  }
}
```

`quiet` is not a secret vault and does not encrypt commands. It does not prevent the script itself from printing secrets, does not block shell tracing, does not protect the process environment, and does not sanitize debug logs. Use `quiet` as an extra display-reduction measure, never as a substitute for secure secret delivery.

Provisioner output can be displayed during apply. Keep stdout/stderr minimal; print only sanitized success/failure statuses and error codes. Never print environments, command responses, or file contents holding secrets.

### `remote-exec` and `connection` Blocks

`remote-exec` typically requires connection details such as host, user, password, or private key. Example:

```hcl
resource "terraform_data" "remote_setup" {
  connection {
    type        = "ssh"
    host        = var.host_address
    user        = var.ssh_user
    private_key = var.ssh_private_key
  }

  provisioner "remote-exec" {
    inline = [
      "sudo install -d -m 0750 /opt/app",
      "sudo systemctl restart app"
    ]
  }
}
```

This is a structural example, not a recommendation to commit private keys in HCL or tfvars. When SSH is unavoidable, issue short-lived keys via a secure CI/secret manager mechanism, restrict permissions on the runner and target host, avoid printing connection details, and revoke keys afterward.

Never pass private keys on the command line. Do not place key contents into `inline` commands, file provisioners, or user data if those components get stored in state, plans, API metadata, or logs. Prefer Session Manager, managed identities, or keyless connection mechanisms when supported by the platform.

### File Provisioners and User Data Are Not Secret Stores

A file provisioner copies file contents to the target machine. If a file contains secrets, copies may remain on the runner, in artifacts, on the target machine, or in backups. Restrict file permissions, transfer over secure channels, delete per procedure, and avoid putting secrets in repositories.

Cloud-init or user data often suits bootstrapping, but is not safe by default for carrying long-lived secrets. User data can be stored in state or service metadata, read via API by authorized identities, and captured in bootstrap logs. Use user data to configure workload identities or secret retrieval agents, letting the application fetch secrets at runtime from a secret manager.

## Limiting Provisioners and Choosing Alternatives

Prefer alternatives suited to the platform:

| Need | Alternative to Consider | Security/Operational Benefit |
|---|---|---|
| VM bootstrapping | Image baking, cloud-init with non-secret data | Reduces commands run from runners and keeps secrets out of user data |
| Delivering application secrets | Workload identity + secret manager | Applications read secrets at runtime; Terraform manages only policies/references |
| OS installation and configuration | Configuration management or image pipelines | Better lifecycle tracking and dedicated logging |
| Running commands on cloud VMs | SSM/managed sessions or audited admin tools | Reduces reliance on long-lived SSH keys |
| Application deployment | CI/CD or deployment controllers | Decouples application lifecycle from infrastructure provisioning |
| Generating configuration data | Native resources/providers or secret-free templates | Easier to review with fewer shell dependencies |

Provisioners should not store or transport long-lived secrets. If used, bound the task, permissions, and lifetime, and ensure scripts do not generate logs containing secrets.

## Protecting Terraform Debug Logs

Terraform has a logging system controlled via environment variables. When debugging is enabled, logs can capture internal details of Terraform core and providers, including request/response payloads or configuration values related to secrets.

Common variables:

| Variable | Role |
|---|---|
| `TF_LOG` | Enables logging and sets verbosity such as `ERROR`, `WARN`, `INFO`, `DEBUG`, `TRACE`, or `JSON` as supported by the version |
| `TF_LOG_CORE` | Controls log level for Terraform core |
| `TF_LOG_PROVIDER` | Controls log level for providers |
| `TF_LOG_PATH` | Writes logs to the specified file when logging is enabled |

`TRACE` is highly verbose and should not be enabled in routine pipelines or production environments without justification and protective controls. JSON logs can still contain sensitive data; a machine-readable format does not make data safer.

Example enabling controlled debugging in an isolated session:

```bash
export TF_LOG=DEBUG
export TF_LOG_PATH="./terraform-debug.log"
terraform plan
unset TF_LOG TF_LOG_PATH
```

This is purely an operational example. Before enabling logs, verify the destination directory has restricted read access, short retention, and is not synced to shared folders. Once collected, disable logging and handle the file per policy. Never send raw logs to public issues or unclassified chat.

### Use the Lowest Log Level Needed to Diagnose

- Start from standard error messages and provider diagnostics.
- Increase to `INFO`/`DEBUG` only when more detail is required.
- Use `TRACE` only for targeted scenarios, briefly, and within an isolated scope.
- If an issue belongs to one provider, consider `TF_LOG_PROVIDER` instead of tracing all of Terraform core.
- Never keep `TF_LOG` or `TF_LOG_PATH` in default runner configurations.
- Unset environment variables after debugging and confirm subsequent jobs do not inherit them.

Do not assume Terraform redacts every value inside provider debug logs. Providers may independently log requests, responses, headers, or payloads. Treat debug logs as sensitive data even if you do not see secrets in the terminal.

### Protecting `TF_LOG_PATH`

When using `TF_LOG_PATH`, the file can persist after Terraform exits. Ensure you:

1. Write to a temporary directory with restricted access permissions.
2. Never point the path into a workspace published as a default artifact.
3. Never use filenames containing secrets or personal data.
4. Set short retention and securely delete files per runner policy.
5. When sharing is required, create a manually reviewed and redacted copy while keeping the original restricted.

Deleting a file from the workspace does not guarantee it was purged from earlier caches, snapshots, backups, or artifact uploads. Inspect every place the pipeline stores files.

## Shell Tracing and Child Tool Output

Secrets can leak outside Terraform. For instance, a shell script using `set -x` prints commands after variable expansion:

```bash
set -x
deploy-tool --token "$API_TOKEN"
```

Never enable tracing in sections handling secrets. If tracing is needed elsewhere, disable tracing around sensitive sections and ensure no trap/error handler dumps the environment:

```bash
set +x
deploy-tool --token-stdin < "$TOKEN_FILE"
```

This example applies only if the tool supports stdin and the file is protected. Avoid creating secret files; when unavoidable, use minimal permissions, a dedicated temp directory, no artifact uploads, and delete right after use.

PowerShell transcripts, verbose mode, command history, and CI shell tracing can also record expanded commands or data. Disable transcripts/verbose logging in sensitive sections per runner policy, never echo variables, and inspect error outputs before forwarding them.

## Controlling Logs and Artifacts in CI/CD

A pipeline can produce many copies of data:

- Logs from Terraform commands and provisioners.
- `tfplan` files and JSON generated via `terraform show -json`.
- Debug logs written via `TF_LOG_PATH`.
- Test outputs, crash reports, and shell transcripts.
- Caches, workspace snapshots, and uploaded artifacts.
- Automated summaries/comments posted on pull requests.

Apply these safeguards:

| Control | How to Apply |
|---|---|
| Least privilege | Only required jobs read secrets/state; separate plan and apply identities |
| Secret masking | Register secrets with CI masking, without relying on masking as the sole defense |
| Output minimization | Never echo raw outputs; print only status, resource addresses, and sanitized error codes |
| Artifact access | Restrict who can download plans/logs/JSON and require authentication |
| Retention | Set the shortest retention aligned with audit needs |
| Encryption | Encrypt artifacts and storage; protect keys separately |
| Redaction review | Inspect reports/comments before posting to broader audiences |
| Runner isolation | Use isolated runners for secret-handling jobs and clean workspaces afterward |
| Auditing | Log who ran jobs, downloaded artifacts, approved runs, and which identity applied |

CI masking matches only registered values and can miss secrets that are encoded, concatenated, truncated, or transformed. The best defense is keeping secrets out of outputs from the start.

### Example Pipeline That Avoids Printing Secret Outputs

Avoid:

```yaml
- name: Print Terraform outputs
  run: terraform output -json
```

Instead, export only non-sensitive outputs needed by subsequent steps, or use a narrowly scoped step to read secrets from a secret manager when workloads need them. If metadata must be passed along, extract only the exact field and verify it is not a secret value.

## Designing Safe Error Messages

Error messages should provide enough context to fix problems without exposing secrets. In HCL, use `error_message` to describe conditions and expected values without interpolating tokens/passwords:

```hcl
variable "api_token" {
  type      = string
  sensitive = true

  validation {
    condition     = length(var.api_token) > 0
    error_message = "api_token must be supplied via secret manager or CI secret store."
  }
}
```

Never write:

```hcl
# Avoid: error message can expose the value.
error_message = "Invalid token: ${var.api_token}"
```

Scripts/provisioners should return error codes and correlation/ticket IDs rather than printing payloads or credentials. When request debugging is required, store originals in an access-restricted location and share only sanitized copies.

## Responding When a Secret Has Appeared in Outputs or Logs

If a password/token/private key is discovered in outputs, provisioner logs, debug logs, or CI artifacts:

1. **Restrict access:** stop sharing logs/artifacts and narrow read permissions immediately.
2. **Determine scope:** identify secret type, target system, credential permissions, and every location where copies were written.
3. **Rotate/revoke:** revoke or replace the credential at the target system; deleting logs does not replace this action.
4. **Inspect audits:** check whether the credential was used unexpectedly.
5. **Handle copies:** inspect CI logs, artifacts, caches, runner disks, Git history, backups, and debug paths per policy.
6. **Update secret delivery:** move to workload identity, secret managers, ephemeral values, or write-only arguments if applicable.
7. **Verify:** re-run the workflow with minimal logging and confirm the new secret does not appear in outputs.
8. **Record incident:** document owner, timestamps, scope, rotation, and preventive measures without putting real secrets in the report.

If an unauthorized party could have accessed the credential, treat it as a security incident per organizational procedures. Never wait to finish deleting artifacts before rotating credentials.

## Checklist for Reviewing Outputs, Provisioners, and Debug Logs

- [ ] Outputs publish only metadata or secret references whenever possible.
- [ ] Outputs carrying secrets are marked `sensitive` yet still treated as residing in state.
- [ ] `terraform output -raw` or `-json` is never used in public logs when outputs may hold secrets.
- [ ] `terraform show -json`, state pull, and state inspections are treated as sensitive data.
- [ ] Secrets are never interpolated directly into provisioner commands, URLs, or arguments.
- [ ] When `local-exec` is needed, `environment` or tool-supported stdin is used; scripts never echo secrets.
- [ ] `quiet = true` is treated strictly as reduced command display, not comprehensive protection.
- [ ] `remote-exec` connections use short-lived credentials without keys/passwords in source.
- [ ] User data, file provisioners, and script artifacts do not contain long-lived secrets.
- [ ] `set -x`, PowerShell transcripts, and verbose tracing are disabled during sensitive steps.
- [ ] `TF_LOG`/`TF_LOG_PROVIDER` are enabled only when needed and at the lowest useful level.
- [ ] `TF_LOG_PATH` points to an access-restricted file with short retention.
- [ ] CI artifacts, plans, JSON, and logs have encryption, access controls, and retention.
- [ ] CI masking is treated strictly as a supplement; outputs are minimized at the source.
- [ ] A rotate/revoke and copy-inspection procedure exists when secrets leak.

## Self-Check Questions

1. Why can an output marked `sensitive = true` still be exposed via `terraform output -json`?
2. How should `terraform show -json` and `terraform state pull` be protected?
3. Why is interpolating a token directly into `local-exec.command` riskier than passing it via `environment`?
4. Does `local-exec` `quiet = true` stop a script from printing secrets to stdout?
5. Why should user data or file provisioners not be used as secret stores?
6. What risks do `TF_LOG=TRACE` and `TF_LOG_PATH` introduce in CI?
7. Why can CI masking not replace output minimization?
8. When a secret appears in logs, what steps are required beyond deleting the log file?

You have completed this lesson when you can audit a Terraform pipeline, pinpoint where outputs/provisioners/debug logging can leak secrets, redesign the data flow, and verify that logs and artifacts contain only necessary information.

In Terraform modules, outputs, provisioners, and debug logs require tight control because they can create secret copies outside state and backends. Prefer publishing references instead of secret values, avoid passing secrets on command lines, minimize provisioner usage, and enable debugging only inside isolated scopes. Protect all JSON, plans, logs, and artifacts as sensitive data; if exposure occurs, rotate credentials and check every copy.

## References

- [Terraform: Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Output command](https://developer.hashicorp.com/terraform/cli/commands/output)
- [Terraform: Provisioners](https://developer.hashicorp.com/terraform/language/resources/provisioners/syntax)
- [Terraform: Debugging](https://developer.hashicorp.com/terraform/internals/debugging)
