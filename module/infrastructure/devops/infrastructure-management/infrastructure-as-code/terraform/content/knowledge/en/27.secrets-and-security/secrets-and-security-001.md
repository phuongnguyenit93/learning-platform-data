# Identifying Where Secrets Can Appear in Configuration, State, Plans, and Logs

## 1. Why Map Where Secrets Appear?

Terraform often needs credentials to call cloud APIs, passwords to configure services, tokens to connect to external systems, or keys to encrypt data. These values can flow through many components in the deployment lifecycle: HCL, input variables, providers, backends, state, plans, outputs, logs, and CI/CD artifacts.

A secret is not safe merely because it is placed in a variable named `password` or marked `sensitive`. The value can still be written to state, saved plans, backups, or debug logs. If an artifact is shared more broadly than access to the secret manager, anyone who can read the artifact may obtain the secret.

The goal of this lesson is to identify places at risk of storing or exposing secrets, understand Terraform's data masking mechanisms, and design a controlled workflow for injecting, storing, using, inspecting, and revoking secrets.

## 2. Map of Potential Secret Exposure Locations

| Location | Example Data | Why It Is Risky |
| --- | --- | --- |
| HCL and variable files | Hardcoded passwords, tokens, private keys | Can be committed to Git or appear in diffs/reviews |
| Input variables | `var.db_password`, `var.api_token` | Values may be written to plans/state depending on usage |
| Provider configuration | Access keys, client secrets, tokens | May reside in configuration, logs, or debug data |
| Backend configuration | Storage access keys, backend tokens | Terraform may store initialized backend configuration in the working directory and plans |
| Resource/data source | Secrets passed into resources or read from a secret store | Attributes may be stored in state or plans |
| State and backups | Resource values, outputs, metadata | State may contain sensitive values in readable form |
| Saved plan | Binary plans and plan JSON | May contain inputs, planned values, and sensitive data |
| Output | Passwords, connection strings, private endpoint tokens | May be displayed or exported as JSON |
| Log | Debug logs, provider diagnostics, shell traces | Values may appear in messages or executed commands |
| CI/CD artifact | Plans, state backups, logs, tfvars files | Artifacts may be downloaded or retained longer than intended |
| Provisioner/user data | Initialization scripts, cloud-init, command lines | Data may enter metadata, logs, or process history |

Not every value in every location is guaranteed to contain a secret. However, classify state, plans, debug logs, and artifacts as sensitive data until their contents and access controls are verified.

## 3. Hardcoded Secrets in HCL and Variable Files

Insecure example:

```hcl
variable "db_password" {
  type    = string
  default = "Example-Password-123!"
}

resource "example_database" "main" {
  username = "app"
  password = var.db_password
}
```

The default value containing the password is stored directly in the repository. Anyone who reads the source, commit history, pull requests, or repository clones can retrieve that value. Changing the password in a new commit does not remove the old value from Git history.

A `terraform.tfvars` or `*.auto.tfvars` file can also contain secrets. If the file is committed, sent over chat, included in an artifact, or stored on a shared machine, the scope of data exposure increases.

Principles:

- Do not place real passwords, tokens, private keys, or access keys in HCL.
- Do not use real secrets as a variable `default`.
- Do not commit tfvars files containing secrets.
- Use example files with placeholder values, such as `terraform.tfvars.example`.
- Add secret-containing files and state/plan files to `.gitignore`, and use secret scanning to detect accidental commits.
- Treat any committed secret as exposed; removing it from the current file does not replace rotating or revoking it.

## 4. Input Variables and the Limits of `sensitive`

Terraform allows marking sensitive variables:

```hcl
variable "db_password" {
  description = "Application password used to connect to the database"
  type        = string
  sensitive   = true
}
```

`sensitive = true` instructs Terraform to mask the value in certain terminal outputs, such as plan text. This is a mechanism to reduce accidental display, not encryption or data removal.

Sensitive values can still be stored in state and saved plans if used by a resource, data source, or output. Anyone with permission to read state or plans can extract the value. Therefore, backends, plan artifacts, and backups must be protected at the same sensitivity level as the secret itself.

Do not conclude a value is safe just because the terminal displays `(sensitive value)`. Treat `sensitive` as a display-control label, and design storage and access permissions separately.

## 5. Variable Injection Methods and Command-Line Exposure Risks

Terraform can receive inputs via `-var`, `-var-file`, `TF_VAR_name` environment variables, auto-loaded tfvars files, or orchestration systems. Each method has different risk characteristics.

Do not pass secrets directly on the command line:

```bash
# Avoid passing secrets this way
terraform apply -var="db_password=Example-Password-123!"
```

Depending on the operating system and runner, command-line arguments can appear in shell history, process lists, job logs, or process monitoring tools.

You can use environment variables injected by CI from a secret store:

```bash
export TF_VAR_db_password="$DB_PASSWORD_FROM_SECRET_STORE"
terraform plan
```

The example above illustrates mapping an environment variable; configure secure secret injection in CI and avoid printing variables to logs. Environment variables are not automatically safe either: child processes can inherit the environment, runners may record configurations, or debug jobs may dump the entire environment.

For critical secrets, prefer workload identity/short-lived credentials or appropriate secret manager integrations. Grant secrets only to jobs that genuinely need them and revoke them after use.

## 6. Secrets in Provider Configuration

Providers need authentication to call APIs. A provider configuration should not contain real access keys:

```hcl
provider "aws" {
  region = var.aws_region
}
```

The AWS provider can obtain credentials from the standard AWS SDK credential chain, profiles, environment, or runner-configured workload identity. For CI, use OIDC/assume role to obtain short-lived credentials instead of storing long-lived access keys in the repository.

Avoid configurations like this:

```hcl
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "AKIA_EXAMPLE_SECRET"
  secret_key = "example-secret-value"
}
```

Hardcoded credentials can be stored in Git, plans, logs, or configuration copies. Also avoid passing credentials through non-sensitive variables and referencing them in the provider.

Some providers may store configuration attributes or sensitive data in state/plans depending on how they are implemented. Read the provider's security guidance and treat Terraform artifacts as sensitive even when the provider uses a secret manager.

## 7. Secrets in Backend Configuration

The backend stores state and may require its own credentials. Do not place access keys, passwords, or tokens directly inside the backend block:

```hcl
# Avoid hardcoding credentials in backend config
terraform {
  backend "s3" {
    bucket     = "org-terraform-state"
    key        = "prod/network.tfstate"
    region     = "ap-southeast-1"
    access_key = "AKIA_EXAMPLE_SECRET"
    secret_key = "example-secret-value"
  }
}
```

Initialized backend configuration information can be saved in the root module's `.terraform` directory and included in saved plans. Consequently, credentials passed via backend arguments or backend configuration files also risk ending up in local artifacts.

Prefer letting the backend obtain credentials from the environment, profiles, workload identity, or the platform's standard authentication mechanisms. Do not pass secrets via `-backend-config` on the command line or in committed backend config files. If passing sensitive values via backend config is unavoidable, understand where Terraform stores the configuration and restrict permissions on the `.terraform` directory and plan artifacts.

Backend credentials and provider credentials are two distinct identities. A job may need read/write access to state while only needing read access to cloud resources; grant each permission separately according to the task.

## 8. Where Can State Contain Secrets?

Terraform state stores the data required to map resource addresses to real-world objects. Depending on the resource and provider, state may contain:

- Resource inputs or attributes containing passwords/tokens.
- Data returned from data sources that read secrets or connection details.
- Sensitive outputs.
- Connection strings, endpoints, usernames, or internal metadata.
- Values marked `sensitive` in the configuration.

Example of a sensitive output:

```hcl
output "database_password" {
  description = "Database password generated by the module"
  value       = example_database.main.password
  sensitive   = true
}
```

Terraform masks the value in certain CLI views, but the output is still saved in state for subsequent runs. Anyone with permission to download state or read the backend can access the data.

The `terraform state pull` command prints state to stdout. If redirected to a file, that file is a sensitive copy and must be encrypted, access-restricted, assigned a retention period, and deleted according to policy.

## 9. Protecting State and Backups

State must be protected like a sensitive data store:

- Use a remote backend with encryption at rest and TLS in transit.
- Restrict read, write, list, and delete permissions to only the necessary roles.
- Separate state by environment and appropriate scope of responsibility.
- Enable state locking to prevent concurrent writes.
- Use controlled versioning/backups for incident recovery.
- Restrict permissions to download backups and store local copies.
- Never commit `terraform.tfstate`, `terraform.tfstate.backup`, or state pull files.

State locking protects consistency when multiple processes write; it does not encrypt state or restrict who can read it. Encryption protects stored data; it does not replace IAM/RBAC. Combine multiple layers of control.

CLI workspaces are not security boundaries. If multiple workspaces share the same backend and backend permissions, anyone with backend access may have read scope broader than a single workspace. Sensitive environments should have separate backends/keys and roles when needed.

## 10. Secrets in Saved Plans and Plan JSON

A plan is created with `-out` to be applied later:

```bash
terraform plan -out=tfplan
```

A saved plan is a binary file containing the information Terraform needs to execute the computed plan. It can contain input values, planned values, and sensitive data. Do not treat `tfplan` as a harmless artifact simply because its contents cannot be read in a text editor.

When converting a plan to JSON:

```bash
terraform show -json tfplan > tfplan.json
```

JSON helps policy engines and review tools analyze the plan, but it can also make sensitive data easier to search and extract. Do not attach plan JSON to public tickets or store it in broadly accessible artifact stores.

If reviewers need to inspect a plan, use an artifact store with access controls, an appropriately short retention period, and download auditing. Share only with authorized reviewers/approvers. Once the retention window expires, delete the artifact and any unnecessary copies per policy.

## 11. Sensitive Outputs and Display Commands

Outputs can be marked `sensitive = true` to hide values in standard display output. However, operators must be careful with commands that export structured data.

Example:

```bash
terraform output
```

The standard command masks sensitive outputs. However, export modes such as `terraform output -json` or `terraform output -raw` can reveal the actual values. Do not redirect their output into logs, artifacts, or broadly shared files unless necessary and properly access-controlled.

Similarly, `terraform show -json` can contain sensitive values from plans or state. Downstream tools must handle the JSON under the same security standards as state.

Do not create secret outputs merely for debugging convenience. If a module must return sensitive connection details, mark them sensitive, limit consumers, and consider having the application fetch secrets directly from a secret manager instead of passing them through Terraform outputs.

## 12. Secrets in Terraform and Provider Logs

Logs can record data from the Terraform CLI, providers, provisioners, external data sources, or pipeline scripts. Risk increases when debugging is enabled:

```bash
TF_LOG=TRACE terraform plan
```

Verbose `TF_LOG` levels can produce massive logs that may contain requests/responses, resource attributes, or sensitive data depending on the provider. Do not enable TRACE routinely in production. Enable it only during controlled investigations, limit who can view it, set a short retention period, and inspect logs before sharing.

Other sources of log leaks:

- Shell tracing such as `set -x` displays commands and expanded variables.
- Scripts using `echo` or `Write-Host` to print secrets.
- Provider diagnostics or HTTP requests/responses.
- `local-exec`/`remote-exec` provisioners printing commands and outputs.
- CI runners logging environments or command lines.
- Crash logs and logs emitted when a provider encounters an error.

Do not assume Terraform will automatically mask every secret in logs. The `sensitive` mechanism cannot guarantee that providers or external scripts will not print values. Avoid putting secrets into commands/outputs, and treat log filters as an additional mitigation rather than a primary control.

## 13. Secrets in Provisioners, User Data, and Metadata

A common anti-pattern is passing passwords directly into `user_data` or server initialization commands:

```hcl
resource "example_instance" "app" {
  user_data = <<-EOT
    #!/bin/sh
    export DB_PASSWORD="${var.db_password}"
    /opt/app/configure
  EOT
}
```

The script snippet can be stored in state, plans, instance metadata, or cloud-init logs depending on the provider/platform. Anyone with access to metadata, state, or initialization logs can retrieve the password.

Do not pass long-lived secrets via user data, tags, resource names, outputs, or command lines. Instead, assign a workload identity to the machine/application so it can fetch secrets from the secret manager at runtime. If the platform supports secure secret injection or write-only arguments, verify exact storage behavior and provider/Terraform version requirements before using them.

Provisioners should be a last resort for server configuration. If needed, do not include secrets in command strings or logs; prefer dedicated configuration tools and workload identities.

## 14. Preventing Leaks in CI/CD and Artifacts

CI/CD concentrates many types of sensitive data in a single run: checkout tokens, cloud credentials, backend access, Terraform variables, plans, and logs. If artifact permissions are too broad, unauthorized users can download plans/state even without cloud permissions.

Measures to apply:

- Grant secrets only to jobs that need them, not to every step in the pipeline.
- Prefer OIDC/workload identity and short-lived credentials.
- Do not grant secrets to pull requests from forks or untrusted sources.
- Separate plan/read-only jobs and apply/write jobs where appropriate.
- Disable shell tracing in steps that handle secrets.
- Do not echo environments or commands containing secrets.
- Store plans/state/logs in an artifact store with RBAC and auditing.
- Set retention policies and automatically delete expired artifacts.
- Control download permissions, not just upload permissions.
- Mask secrets in logs, but do not rely solely on masking features.

Masking typically relies on matching registered strings; transforming, encoding, or splitting a secret can bypass the filter. The best approach is never printing secrets and minimizing the number of processes that can read them.

## 15. Secret Managers and Short-Lived Credentials

A centralized secret manager enables storing, access-controlling, auditing, and rotating secrets. Terraform can interact with a secret manager through providers/data sources, but you must understand that returned data can enter state or plans.

Example reading a secret from a secrets management service:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}
```

If you reference the data source's `secret_string` in a resource or output, the value can be written to state/plans. Fetching a secret from a secret manager does not automatically mean Terraform does not store it.

For long-running applications, it is usually safer if a workload identity lets the application fetch the secret itself at runtime. Terraform only creates the policy/role and configures the reference, without needing to read the secret value.

For Terraform operations requiring credentials, prefer short-lived credentials issued to the pipeline via OIDC/assume role. Time-limited credentials reduce impact if logs or runners are compromised, though tokens must still be protected while valid.

## 16. Ephemeral Values and Write-Only Arguments

Some Terraform and provider versions support ephemeral values or write-only arguments to prevent storing sensitive data in state/plans. These are useful tools, though they do not apply automatically to every resource or provider.

Before using them, verify:

- The minimum Terraform version supports the required feature.
- The provider/resource supports the corresponding ephemeral or write-only argument.
- Whether the value can be used in the intended context.
- Whether the cloud API stores the secret in metadata, user data, or separate logs.
- Whether tests and plans actually avoid storing the value as required.

Do not infer that a variable with `sensitive = true` is ephemeral. `sensitive` controls display; ephemeral/write-only has separate semantics for excluding certain values from state/plans. Read the documentation for the exact Terraform/provider versions before designing around them.

Even when Terraform does not store the value in state, the secret can still appear in the CI environment, process memory, provider requests, API audit logs, or the target application. Protect the entire path.

## 17. Managing Sensitive Files and Directories

Files that should generally not be committed to a repository:

```gitignore
# Terraform working directory and state
.terraform/
*.tfstate
*.tfstate.*

# Variable files that may contain secrets
*.tfvars
*.tfvars.json

# Saved plans and generated plan JSON
*.tfplan
tfplan
tfplan.json

# Crash and local debug output
crash.log
crash.*.log
terraform.log
```

This is a basic example; projects may need more specific rules. If you want to commit a tfvars file containing no secrets, use a clear template name like `example.tfvars.example` and review its contents before adding it.

`.gitignore` only prevents certain untracked files from being automatically added to Git. It does not remove already-committed files, does not block artifact uploads, and does not protect files on runner machines. Combine it with secret scanning, repository permissions, artifact policies, and an incident response process for exposed secrets.

## 18. Secret Scanning and Pull Request Controls

Secret scanning should run on pull request diffs and, if possible, the entire repository history. Patterns to detect include:

- Cloud access keys and secret keys.
- API tokens, personal access tokens, and webhook tokens.
- Private keys, certificate private material, and kubeconfig credentials.
- Database passwords and connection strings containing passwords.
- Secrets placed in `.tf`, `.tfvars`, YAML, JSON, or scripts.
- Sensitive values appearing in sample outputs, plan text, or logs.

When a scanner detects a secret, do not just delete the line and merge. Determine whether the secret has been committed, pushed to a remote, or included in artifacts; then rotate/revoke it and inspect access logs.

For untrusted pull requests, run static validation and mock tests without injecting secrets. Only protected jobs should receive credentials to run integration tests or apply changes. Branch protection and required reviewers should be enforced on workflow changes capable of reading secrets.

## 19. Response Process When a Secret Is Exposed

If a secret appears in Git, state, plans, logs, or artifacts, treat it as a security incident:

1. Identify the secret type, target system, permissions, and remaining validity window.
2. Revoke or rotate the secret; prioritize invalidating the exposed credential as soon as possible.
3. Inspect audit logs for anomalous access or usage.
4. Locate all copies: Git history, forks, clones, CI logs, artifacts, caches, state versions, backups, and runner machines.
5. Restrict access and delete/expire copies per retention policy after preserving necessary evidence.
6. Update the secret source to use the new value or short-lived credentials.
7. Check whether Terraform state/plans still contain the old value and handle them via supported procedures.
8. Re-run secret scanning and confirm no paths remain using the old secret.
9. Document the root cause, impact scope, and measures to prevent recurrence.

Removing a secret from a new commit does not invalidate the old secret. Removing a file from Git history does not revoke a credential that has already been copied. Rotating/revoking is the priority step; cleaning up history, artifacts, and backups handles residual data.

## 20. Common Misconceptions

| Misconception | Reality | How to Address |
| --- | --- | --- |
| `sensitive = true` encrypts the value | It mainly masks display; state/plans can still store the value | Protect state, plans, and backups with encryption/RBAC |
| Secrets from a secret manager stay out of state | Data sources/resources can write read values into state/plans | Have workloads fetch secrets at runtime if possible; check provider semantics |
| Saved plans are binary files so they are safe | Binary plans can contain sensitive data | Restrict downloads and retention just like state |
| Plan text hides the secret so the plan file has no secret | Terminal redaction does not remove values from the artifact | Protect both binary plans and JSON plans |
| Backend credentials only exist in the shell | Initialized backend config can be stored in `.terraform` and plans | Use environment/workload identity; protect directories and artifacts |
| CI masking prevents every leak | Masking can fail on transformations or unregistered strings | Never print secrets, restrict permissions, and minimize job scope |
| `.gitignore` removes sensitive files from Git | It does not untrack committed files or uploaded artifacts | Use secret scanning, rotate credentials, and clean history/copies |
| State locking protects secrets | Locking prevents concurrent writes; it does not encrypt or restrict reads | Combine encryption and access control |
| Removing the secret from HCL is enough | The secret may remain in state, plans, logs, caches, and history | Rotate/revoke first, then inspect all copies |

## 21. Checklist for Reviewing Where Secrets Can Appear

- [ ] No hardcoded secrets in HCL, provider, or backend blocks.
- [ ] No secrets set as variable defaults or committed in tfvars.
- [ ] Sensitive inputs/outputs are marked `sensitive` where appropriate.
- [ ] Understood that `sensitive` does not exclude values from state/plans.
- [ ] Providers use workload identity or short-lived credentials whenever possible.
- [ ] Backend credentials are not stored in config files or unprotected artifacts.
- [ ] State, backups, and state pulls are encrypted and access-restricted.
- [ ] Saved plans and plan JSON are protected like state.
- [ ] JSON/raw outputs are not written to public logs.
- [ ] TRACE or shell tracing is not enabled outside controlled investigations.
- [ ] Provisioners/user data do not contain long-lived secrets.
- [ ] CI grants secrets only to jobs that need them and never to untrusted PRs.
- [ ] Artifacts have appropriate RBAC, auditing, and retention.
- [ ] Secret scanning runs on pull requests and repositories.
- [ ] A rotate/revoke and copy-cleanup process exists for exposed secrets.

## 22. Conclusion

Secrets can appear across many layers of a Terraform workflow: HCL, input variables, providers, backends, resources, data sources, state, backups, saved plans, plan JSON, outputs, logs, and CI/CD artifacts. Marking values `sensitive` reduces accidental display but does not encrypt them or exclude them from state and plans. Similarly, reading a secret from a secret manager does not guarantee Terraform will avoid storing it if a data source or resource writes it into state.

Avoid hardcoding and passing secrets on the command line; prefer workload identity, short-lived credentials, and secret managers; protect backends, state, plans, and logs with encryption, least privilege, auditing, and retention policies. When a secret exposure is detected, rotate/revoke first, then trace copies across Git, state, plans, logs, caches, and artifacts. Mapping every exposure point thoroughly helps teams control secrets across the Terraform lifecycle and reduce credential leak risks.
