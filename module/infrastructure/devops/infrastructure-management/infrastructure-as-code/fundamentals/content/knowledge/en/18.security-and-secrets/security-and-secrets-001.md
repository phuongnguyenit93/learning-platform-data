# Identifying Secrets in Inputs, Outputs, State, and Logs

Infrastructure as Code (IaC) describes infrastructure using code and brings resource creation and updates into an auditable workflow. However, this process often requires credentials and sensitive data: database passwords, API tokens, private keys, client secrets, cloud credentials, or connection strings. Those values can enter Terraform through variables, configuration files, environment variables, or a secret manager; they can then appear in plans, state, outputs, logs, and CI/CD artifacts.

**Identifying secrets in the IaC lifecycle means pinpointing where secrets are introduced, passed through, stored, or surfaced out of the tooling, thereby controlling their path and limiting where they can be read.** Marking a variable as `sensitive` helps mask the value in certain Terraform outputs, but it does not automatically remove the value from state or plans. Therefore, the entire data chain must be protected, not just the point where the secret is entered.

In the DEVOPS_IAC_FUNDAMENTALS module, secret management is part of organizing IaC code and integrating secure CI/CD. The goal is to keep credentials out of source code, limit secrets passing through channels that can be logged, protect state and plans as sensitive data, and maintain the ability to detect and respond when a secret is exposed.

## What Is a Secret in IaC?

A secret is data whose access must be restricted because if exposed, someone else could authenticate, access resources, read data, or perform actions on behalf of the system.

Common types include:

- Database passwords, service accounts, and administrative passwords.
- API keys, access tokens, refresh tokens, and OAuth client secrets.
- Private keys, SSH keys, signing keys, and certificates with private keys.
- Cloud access keys, service principal secrets, and service account credentials.
- Connection strings containing usernames/passwords or tokens.
- Recovery codes, bootstrap tokens, webhook secrets, and signing secrets.
- Internal configuration values that can open up access, such as administrative endpoints or sensitive identity details.

Not all sensitive data is a credential. Some data such as internal addresses, account names, network configurations, or customer information may not allow direct login, yet still needs protection. Processes must classify both secrets and other sensitive data based on the impact of exposure.

## Map of a Secret's Path

A secret can pass through multiple layers within a single deployment:

```mermaid
flowchart TD
    A[Secret source: vault / secret manager / identity] --> B[Input: variable, env, file, provider]
    B --> C[Terraform evaluation]
    C --> D[Plan and plan JSON]
    C --> E[Provider API request]
    D --> F[Apply and state]
    E --> G[Cloud resource or target service]
    F --> H[State backend / version history]
    D --> I[CI artifact and review UI]
    C --> J[CLI, debug log, crash log]
    F --> J
    G --> K[Runtime secret store / workload]
    I --> L[Artifact retention and download]
    H --> M[Backup, restore and audit]
```

This is a conceptual map; some flows may differ depending on the provider, backend, and how the pipeline is implemented. The key point is that a secret does not only exist at the point of ingestion. It can be written to state, plans, or logs before reaching the target resource, and can persist in artifact history or backups even after rotation.

When evaluating a design, ask:

1. Where is the secret created or retrieved from?
2. Who and which processes can read it?
3. Through which variables, files, arguments, or APIs is the secret passed?
4. Does the tool write the value into plans, state, logs, or outputs?
5. Where are artifacts stored, for how long, and who can download them?
6. How do we revoke, rotate, and verify an exposed secret?

## Through Which Channels Do Secrets Enter Terraform?

### Hardcoded Values in Code

Placing secrets directly in HCL is a high-risk practice:

```hcl
resource "example_database" "app" {
  username = "application"
  password = "plain-text-password"
}
```

The value can enter Git history, pull requests, code reviews, clones, CI caches, archives, or repository backup systems. Deleting that line in a new commit does not remove the value from earlier history.

Do not place secrets in:

- Resource arguments, locals, outputs, or variable defaults.
- Committed `.tf`, `.tfvars`, YAML, JSON, or template files.
- Comments, examples, test fixtures, or documentation.
- Cloud resource tags/labels, resource names, or URLs.
- User data, startup scripts, or rendered configurations if the content can be read via API, metadata, or state.

If a secret has already been committed, treat it as exposed: revoke or rotate it first, then address Git history and artifacts according to the incident response process. Simply removing the line in the working tree is not enough.

### Variable Files `.tfvars` and `-var-file`

Variable files help separate configuration by environment, but they do not protect values on their own. A file like `production.tfvars` can contain passwords or tokens in plain text. If the file is committed, sent over chat, or stored in an unprotected artifact, the secret can be accessed unintentionally.

You should:

- Commit non-sensitive variable files or example files containing only placeholders.
- Store files containing secrets in a protected storage source and do not commit them.
- Restrict read permissions by environment and role.
- Do not upload production variable files to shared artifacts.
- Delete temporary files after use and avoid keeping copies in long-lived workspace directories.
- Check `.gitignore`, but do not rely on `.gitignore` as a protection mechanism if the file is already tracked.

Example of a template file that can be committed:

```hcl
environment       = "development"
database_username = "application"
# Secret values are provided from a secret store at runtime.
```

Do not put real passwords into example files or test fixtures. Placeholders must be clear so they are not accidentally used as real credentials.

### Command-Line Arguments

Passing secrets directly via `-var` can expose values through shell history, process listings, command logs, or command auditing systems:

```bash
terraform apply -var="db_password=real-secret-value"
```

Do not use this method for real credentials in CI/CD or shared terminals. If the tool needs input variables, prefer platform-supported secret injection mechanisms or protected environment variables. Also avoid writing full commands to logs via shell tracing.

### `TF_VAR_...` Environment Variables

Terraform can receive input variables via environment variables prefixed with `TF_VAR_`:

```powershell
$env:TF_VAR_db_password = $secretValue
terraform plan
```

Or in a POSIX-compatible shell:

```bash
export TF_VAR_db_password="$DB_PASSWORD_FROM_SECRET_STORE"
terraform plan
```

Environment variables generally avoid writing secrets directly into the Terraform command line, but they are not an absolute secret vault. Child processes can inherit the environment; runners, debug tools, or users with privileges on the same machine can read variables; scripts might accidentally print them to logs. Limit runner permissions, restrict variable lifetime, and do not enable tracing mode when handling secrets.

### Provider Credentials

Providers often need to authenticate with cloud APIs. Do not embed access keys or client secrets directly in a provider block. Prefer:

- Workload identity or federation, such as OIDC from a CI runner to a cloud role.
- Managed identity or instance/task roles when running inside a cloud platform.
- Short-lived credentials issued by an identity provider.
- Standard provider credential chains backed by a protected secret source.

Static credentials should only be used when no better mechanism is available, and must have minimal scope, expiration/rotation, auditing, and a revocation process. Do not share the same access key across developer workstations, CI, and production services when identities can be separated.

## What Does Declaring a Variable as `sensitive` Do?

Terraform allows marking an input variable as sensitive:

```hcl
variable "db_password" {
  description = "Application password used to connect to the database"
  type        = string
  sensitive   = true
}
```

When a value is passed into this variable, Terraform restricts displaying the value in certain CLI outputs and messages. This helps reduce the risk of accidentally exposing the secret when viewing plans or normal logs.

However, `sensitive = true` **does not encrypt the value, does not prevent it from being stored in state, and does not protect every data output path**. Terraform still needs the value for evaluation and can write it to a plan or state if the resource/provider needs to store that attribute. Anyone with permission to read state or plans can retrieve the sensitive data.

The following example still stores the value in resource state if the provider persists the password attribute:

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}

resource "example_database_user" "app" {
  username = "application"
  password = var.db_password
}
```

Marking something as sensitive is a display masking layer, not a secret storage solution. It must be combined with a protected backend, least-privilege state read permissions, plan artifact management, and appropriate secret delivery mechanisms.

## Secrets in Outputs and Command Results

Outputs can inadvertently leak secrets out of a module or pipeline:

```hcl
output "database_password" {
  value     = var.db_password
  sensitive = true
}
```

Marking an output as `sensitive` restricts displaying the value in standard output. However, the value can still reside in state. Certain intentional output retrieval commands such as `terraform output -raw` or `terraform output -json` can display sensitive values in plaintext. Therefore, do not create secret outputs if consumers can fetch secrets directly from a secret manager or via runtime identity.

The following commands should be treated as capable of revealing sensitive data:

- `terraform output -raw` and `terraform output -json`.
- `terraform state show` and `terraform state pull`.
- `terraform show -json` on a plan or state.
- `terraform console` when expressions access secrets.
- Custom scripts that print objects/resources or environment variables.

Run these commands only in protected environments, by individuals with a clear need to access them. Do not copy raw output into tickets, chat, pull requests, or shared logs.

Good designs typically export only non-secret information such as hostnames, resource IDs, or endpoints. Applications fetch passwords/tokens at runtime using an identity and a secret manager rather than receiving secrets through Terraform outputs.

## Secrets in Terraform State

Terraform state stores bindings between resource addresses and remote resources along with the attributes needed to manage them. If a resource has a password, token, or credential attribute, that value can be written to state even when the variable or output is marked `sensitive`.

For example, a resource may require a password to create a user or database. Terraform must store the attribute state according to the provider schema to track the resource. Masking the value in the terminal does not mean state does not contain it.

### Why Must State Be Protected?

Anyone who can read state can obtain:

- Secret values stored in resource or data source attributes.
- Resource names, accounts, networks, endpoints, and internal topology.
- User, role, bucket, and database identifiers as well as dependency relationships.
- Configuration values that the organization does not want made public.

Local state files, remote backends, state versions, backups, caches, and downloaded copies are all risk surfaces. Do not commit state to Git and do not attach state to tickets or public artifacts.

### State Backend Controls

A secure backend requires appropriate safeguards:

- Encryption at rest and in transit.
- RBAC/IAM restricting read and write permissions by workspace/environment.
- State locking to prevent concurrent writes and corruption.
- Versioning or backups to recover when state is written incorrectly.
- Audit logs recording who accessed or modified state.
- Separation of production state from development and sandbox state.
- Retention limits on copies and secure handling during decommissioning.
- Restricted state download permissions; grant access strictly on a need-to-know basis.

Not every backend provides the same level of protection by default. Verify the encryption, identity, locking, versioning, and audit configurations of the backend in use. Simply using a remote backend does not prove that state is adequately protected.

### State Backups and Old Copies

Rotating a secret in the cloud does not automatically remove old values from state history or backups. If an older state version contains a revoked credential, it remains sensitive data and requires controlled access. Retention policies must balance state recovery requirements against sensitive data retention limits.

When state is exposed, evaluate the current version, state history, backups, and any downloaded copies of state. Do not merely delete the latest file and consider the incident resolved.

## Secrets in Plans and Plan JSON

A Terraform plan can contain before-and-after values for changes, including sensitive values. Some values are masked in the terminal but may still exist in the plan file or the JSON representation of the plan.

Common commands:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

`tfplan` and `tfplan.json` must be treated as sensitive artifacts. They can contain secrets, infrastructure identifiers, security configurations, or data that should not be shared broadly. Do not commit these files, do not upload them to public artifact stores, and do not attach them verbatim to pull requests.

If a pipeline needs to save a plan for reviewers to inspect and apply later:

- Store it in an artifact store with access restricted by repository, environment, and job.
- Encrypt at rest and in transit.
- Set a short retention period and delete it after deployment completes or expires.
- Bind the artifact to the commit SHA, workspace, backend, provider, and environment.
- Do not allow unrelated jobs or users to download production plans.
- Generate only a filtered summary for routine review.
- Do not reuse an old plan after state or inputs have changed; generate a new plan and re-run checks.

Plan JSON is useful for policy engines, but parsers should not log entire objects when a policy fails. Output only the resource address, policy ID, and a secret-scrubbed message.

## Secrets in Logs and Diagnostics

Logs help investigate failures, but they are also one of the easiest places for secrets to be copied outward.

Log sources to review:

- Terraform output in terminals and CI jobs.
- Debug/trace logs from Terraform core or providers.
- Shell tracing such as `set -x` or PowerShell transcripts.
- Wrapper scripts printing variables, commands, or request payloads.
- Provider/API errors that include request details.
- Crash logs, stack traces, and temporary files.
- Logs from secret injection actions, runners, or remote execution platforms.
- Logs from applications or services configured via user data/templates.

### Terraform Debug Logs

Terraform provides environment variables to control logging such as `TF_LOG` and `TF_LOG_PATH`. Debug/trace levels can record detailed evaluation steps, requests, or data processed by providers. Do not enable verbose logging in production pipelines by default.

If debugging is required:

1. Use a test environment and non-sensitive data if possible.
2. Limit the duration for which debugging is enabled.
3. Restrict who can read the log files.
4. Do not upload raw logs to public ticketing systems.
5. Inspect and redact before sharing.
6. Delete temporary logs after investigation according to retention policy.

Do not rely solely on CI masking. Masking typically only replaces registered strings; secrets that are encoded, truncated, transformed, or appear in different structures may not be masked.

### Shell Tracing and Command Logging

`set -x` can print commands after variables have been expanded. If a script invokes a tool with a secret in an argument, shell tracing can write the value to logs. PowerShell transcripts or terminal logging can also capture command contents.

Do not enable tracing around code that retrieves or passes secrets. If tracing is needed elsewhere, turn it off before sensitive operations and avoid command lines containing secret values.

## Secret Managers and Identity Federation

Secret managers centralize storage, access control, auditing, and credential rotation. Examples include AWS Secrets Manager, AWS Systems Manager Parameter Store (SecureString), Azure Key Vault, Google Secret Manager, and HashiCorp Vault.

A sound pattern typically works as follows:

1. The CI runner authenticates using workload identity or OIDC federation.
2. The identity is only permitted to read the exact secrets needed during execution.
3. Secrets are delivered directly to the consuming process with a short lifetime.
4. Applications fetch runtime secrets from the secret manager using their own identity.
5. Secrets are not written to outputs, state, logs, or artifacts unnecessarily.

### Reading Secrets via Terraform Data Sources

Terraform can read a secret from a secret manager via a data source. However, if the data source returns the secret value and Terraform uses it in a resource argument, the value can be written to the plan or state depending on the provider schema. Marking the data source or variable as `sensitive` primarily controls display; it does not guarantee the secret will not be stored.

Therefore, before using a data source to fetch a password, check:

- Does the provider store the value in state?
- Does the target resource have a write-only attribute or a mechanism that avoids storing the value?
- Can the secret be fetched directly by the application at runtime?
- Does Terraform actually need to read the secret contents, or does it only need to reference an ARN/name/version?

In many architectures, IaC should only create the secret container, policies, and access permissions; the application uses its workload identity to retrieve the value at runtime. This avoids passing secret values through Terraform when unnecessary.

### Dynamic Secrets and Short-Lived Credentials

Dynamic secrets are generated on demand and have a time limit, such as database credentials issued specifically for a workload. Short-lived credentials reduce the window of abuse if exposed. However, you must still control where they are issued, cached, logged, and revoked.

Do not store dynamic credentials in state just because they are generated automatically. If Terraform creates a credential and the provider stores the value in state, a short lifetime does not make state any less sensitive. Prefer runtime identity mechanisms or appropriate ephemeral/write-only features.

## Ephemeral Values and Write-Only Arguments

Some Terraform and provider versions support ephemeral values or write-only arguments. These mechanisms are designed to pass sensitive data through certain steps without storing the value in state or plans like regular attributes.

Conceptual example of an ephemeral input variable:

```hcl
variable "bootstrap_token" {
  type      = string
  sensitive = true
  ephemeral = true
}
```

`sensitive` controls display; `ephemeral` restricts persisting the value in contexts Terraform supports. An ephemeral value cannot be used arbitrarily in every expression or resource argument. It is only valid in locations and flows permitted by Terraform.

A provider may offer write-only arguments for certain resources. In that case, Terraform sends the value to the API but does not read it back or persist it as a normal attribute. This capability depends on the provider and resource schema. Before relying on it, verify the Terraform/provider versions, resource documentation, and test plans/state to confirm the secret is not stored in unintended places.

Do not assume that adding `ephemeral = true` or `sensitive = true` to a variable automatically makes every value passed through it vanish from state. You must verify the entire usage path and the feature's limitations.

## Secrets in Rendered Files and User Data

IaC can use `templatefile`, `local_file`, `cloud-init`, user data, or resource arguments to generate configuration files. If a template contains secrets, the rendered value can appear in plans/state or be written to the target machine.

Example risk:

```hcl
locals {
  rendered_config = templatefile("${path.module}/app.conf.tftpl", {
    database_password = var.db_password
  })
}
```

If `rendered_config` is passed to a resource argument, saved to a local file, or put into user data, determine where the provider and resource store that content. User data can often be read via API or metadata services depending on the platform and configuration; do not use it as a default secret store.

Prefer giving workloads an identity to retrieve runtime secrets from a secret manager. If rendering a secret to a file is unavoidable, use filesystem protections, access controls, encryption, avoid logging the content, enforce retention limits, and delete temporary files after use.

## Controlling Secrets in CI/CD

Pipelines must protect secrets from retrieval until the process ends.

Key measures:

- Use OIDC/workload identity instead of long-lived access keys when the platform supports it.
- Separate identities for plan, apply, scanner, and runtime workloads.
- Grant permissions scoped to specific environments and secrets; do not use a single organization-wide shared secret.
- Inject secrets only into jobs that need them, rather than placing them at a broad workflow/repository level when unnecessary.
- Do not pass secrets via command arguments or write them into workflow YAML.
- Disable shell tracing and do not echo environment variables.
- Use masking as a secondary risk-reduction layer, not as the sole protection mechanism.
- Protect plan/state artifacts and restrict downloads.
- Do not run code from untrusted pull requests with production credentials.
- Clean up variables, temporary files, and credentials after the job completes.
- Log audit records of the identity, secret version, or secret reference used without logging the value itself.

### Separating Plan and Apply Permissions

Plan typically needs to read state and query providers; apply needs permission to modify resources. Not every job that can read code should be granted apply permissions. Separating identities reduces impact if a lint, test, or untrusted pull request step is compromised.

For production, require approval before the apply job obtains write credentials. Credentials should only be issued after the plan has been reviewed and policy checks have passed.

### Keeping Secrets Out of Pipeline Logs

Examples of operations to avoid:

```bash
echo "$DB_PASSWORD"
env
printenv
set -x
terraform apply -var="db_password=$DB_PASSWORD"
```

These commands can write secrets or environments containing secrets to logs, shell history, or process information. Log only statuses such as `secret retrieved` or sanitized secret versions/references—never log the values.

## Detecting Secrets Before Merging

Secret scanning should run across multiple layers:

- Pre-commit hooks on developer machines for early detection.
- Pull request scanners to block new secrets before merging.
- Scheduled repository scanning to find old or missed secrets.
- CI log/artifact scanning in accordance with security policy.
- Checking Terraform files, `.tfvars`, YAML, JSON, templates, shell scripts, and workflows.
- Scanning Git history when a secret is suspected to have been committed previously.

Common tools include GitHub secret scanning, Gitleaks, TruffleHog, and scanners built into DevSecOps platforms. Rules, allowlists, and scan scopes must be configured appropriately. An overly broad allowlist can let real credentials slip through; every exception should have a justification and an owner.

Secret scanners can produce false positives. Reviewers must verify safely without copying the suspected value into comments or tickets. If there is a chance it is a real secret, treat it as a potential incident until proven otherwise.

### Preventing Accidental Commits with `.gitignore`

Example:

```gitignore
*.tfstate
*.tfstate.*
*.tfplan
*.tfplan.*
*.tfvars
*.auto.tfvars
crash.log
```

This list is only an example and should be adapted to the repository. Some non-sensitive variable files may be committed if policy allows; files containing secrets must be protected separately. `.gitignore` only prevents Git from adding untracked files under normal usage. It does not remove already-committed files from history and does not replace secret scanning.

## When a Secret Exposure Is Detected

If a secret appears in Git, plans, state, logs, or artifacts, assume the credential may have been accessed. Removing the value from the screen or in a new commit does not revoke the permissions the secret grants.

Response procedure:

1. **Identify type and scope:** which secret, belonging to which account/service, appearing in which files, commits, state, plans, logs, or artifacts.
2. **Assess permissions:** determine what actions the secret can perform, when it was exposed, and which groups/people have access to its location.
3. **Revoke or rotate:** disable the old token/key, generate a new credential, and update workloads through a controlled process.
4. **Verify:** check that the old credential no longer works and that applications operate normally with the new credential.
5. **Clean up storage locations:** restrict access and remediate Git history, state versions, plan artifacts, logs, caches, and copies per incident procedures.
6. **Check for abuse:** inspect audit logs, API activity, unusual logins, and resource changes.
7. **Prevent recurrence:** fix the secret provisioning source, permissions, pipeline, scanner, or logging that caused the incident.
8. **Record evidence:** document timestamps, owners, decisions, scope, credential versions, and outcomes without storing the raw secret.

Prioritize revocation/rotation before cleaning up history. If you delete a file or rewrite Git history while the old credential remains active, the risk persists. If the secret is in state backups or artifact retention, handle it according to the retention and access control procedures of that system.

## Example: Provisioning a Database Password Without Putting It in the Repository

Suppose an application needs a database password at deployment time. A common mistake is putting the password in `production.tfvars`, accidentally committing the file, or passing it via `-var` in a CI command.

A better design:

1. IaC creates the database, secret container, and policy for the workload identity.
2. CI authenticates to the cloud using OIDC/workload identity without long-lived access keys.
3. The pipeline passes only the secret reference or required metadata; it does not print secrets to logs.
4. The runtime workload uses its service identity to read the password from the secret manager.
5. The application keeps the secret in memory as needed and does not write it to logs.
6. Rotation is performed at the secret manager and database in a coordinated workflow; the workload picks up the new version.
7. Terraform state stores only the necessary management attributes and the secret reference if appropriate, avoiding storing the password value when the architecture/provider permits.

If the provider/resource forces Terraform to send a password to create a user and stores the value in state, you must acknowledge state as a secret-bearing store. In that case, protecting the backend, plans, read permissions, and history is mandatory; consider providers/resources with write-only arguments or an alternative runtime bootstrap mechanism if appropriate.

## Checklist for Reviewing Inputs, Outputs, State, and Logs

Before promoting a module or pipeline to production, verify:

**Inputs**

- No hardcoded secrets in HCL, `.tfvars`, YAML, JSON, templates, or workflows.
- No secrets passed via command arguments or shell history.
- Sensitive variables are marked `sensitive` to reduce accidental display.
- Provider credentials use appropriate identity federation/credential chains and least privilege.
- Secrets are retrieved from a managed source with an owner, rotation, and auditing.

**Outputs and Artifacts**

- No secret outputs created if consumers can fetch from a secret manager.
- Sensitive outputs are marked and access permissions are controlled.
- Plans, plan JSON, and artifacts are encrypted, access-restricted, and subject to retention limits.
- State, plans, raw outputs, or rendered files containing secrets are never made public.
- Old plans are not reused after inputs or state have changed.

**State and Backend**

- Remote state is encrypted at rest and in transit.
- IAM/RBAC restricts reading, writing, and downloading state.
- Locking, versioning, backups, and auditing are configured.
- State is separated by environment and never committed to Git.
- A procedure exists to handle state versions/backups if a secret is exposed.

**Logs and CI/CD**

- No echoing secrets, dumping environments, or enabling shell tracing around sensitive operations.
- Terraform debug/trace logs are not enabled in routine pipelines.
- Logs and crash artifacts have appropriate access controls, retention, and redaction.
- Scanners run on source code, PRs, and Git history when needed.
- Untrusted pull requests never receive production credentials.
- Plan/apply jobs use separate identities and receive only required permissions.

**Rotation and Incidents**

- Each credential type has an owner and a revocation/rotation procedure.
- The secret reference/version used can be identified without logging the value.
- A procedure exists to check Git history, state history, plan artifacts, and logs upon exposure.
- There is a way to verify old credentials are disabled and workloads operate with new ones.

## Common Mistakes

- **Thinking `sensitive = true` removes secrets from state:** it primarily masks display; state/plans can still contain the value.
- **Fetching a secret from a manager via data source and assuming it is safe:** values read into Terraform can end up in state or plans. Check schemas and consider runtime retrieval.
- **Putting secrets in `.tfvars` and only adding `.gitignore`:** tracked or committed files remain in history. Use secret stores and scanning.
- **Passing passwords via `-var`:** can be exposed in history, process lists, and logs. Use safer injection mechanisms.
- **Believing CI masking covers every case:** encoded, transformed, or split values may bypass masking. Do not print secrets in the first place.
- **Enabling `TF_LOG=TRACE` in production to investigate:** verbose logs can contain sensitive data. Debug with strict limits and inspect before sharing.
- **Exporting secrets via outputs for other modules to consume:** outputs can be stored in state. Prefer secret managers or runtime identities.
- **Sharing plans/state for review convenience:** artifacts can contain secrets and internal topology. Grant restricted access and generate filtered summaries.
- **Removing a secret from a new commit and considering the incident over:** old credentials still work and history holds copies. Revoke/rotate first, then remediate artifacts.
- **Sharing one credential across multiple jobs/teams:** makes limiting blast radius and tracing hard. Separate identities, scopes, and lifecycles.
- **Treating dynamic secrets as non-sensitive:** if saved in state or logs, they can still be abused while valid. Protect the entire path.
- **Putting secrets in user data or rendered files without assessing storage:** contents may be readable via API, metadata, filesystem, or state. Prefer runtime retrieval.

## Conclusion

Secrets in IaC can enter through code, variable files, command-line arguments, environment variables, providers, or secret managers; they can subsequently surface in outputs, plans, state, rendered files, and logs. Marking `sensitive` reduces accidental display but does not replace protecting stored data. State and plans must be treated as sensitive artifacts, while logs/diagnostics must be restricted and reviewed.

Secure design starts with short-lived identities and secret managers, avoiding hardcoded or command-line secrets, minimizing Terraform's need to read values when workloads can fetch secrets at runtime, and verifying ephemeral/write-only support where appropriate. Combining least privilege, protected backends, artifact retention, secret scanning, rotation, and incident procedures enables teams to control secret paths across the entire IaC lifecycle.
