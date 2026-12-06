# Preventing Secrets from Entering Git, Previews, and CI/CD Result Bundles

Infrastructure as Code (IaC) often requires credentials, passwords, tokens, API keys, and sensitive configuration data to create or connect resources. If these values enter Git, pull request previews, Terraform plans, logs, or CI/CD artifacts, they can persist longer than intended and become accessible to more people or systems than necessary.

Protecting secrets in an IaC workflow must cover the entire change lifecycle: where secrets are created and stored, how pipelines acquire identities, how code references secrets, how pre-commit checks run, how plans are generated, how review results are displayed, and how artifacts are stored. A secret absent from code files can still leak via state, plan JSON, outputs, debug logs, or test reports.

This lesson focuses on preventing secrets from entering Git, previews, and CI/CD result bundles; it also explains Terraform's limitations when handling sensitive values and how to respond if a secret has already been committed.

## 1. Identifying Where Secrets Can Appear

Secrets do not reside solely in configuration files. They can appear at multiple points across the development and deployment chain:

| Location | Example | Risk |
|---|---|---|
| Source code | Password written directly in HCL, shell scripts, or YAML | Anyone who can read the repository can obtain the secret |
| Variable files | `terraform.tfvars`, `*.auto.tfvars`, `.env` | Files can be accidentally committed or uploaded to artifacts |
| Git history | Secret removed from newer commits but still in older commits | Clones, forks, and caches can still hold the value |
| Pull request preview | Comment containing the entire plan or output | Users without production access can read sensitive data |
| Terraform state | Secret values saved by resources or data sources | Anyone with state read access can retrieve the value |
| Saved plan | `.tfplan` file or JSON representation of the plan | Artifacts can contain sensitive values |
| CI logs | `echo`, shell tracing, debug logs, or test reports | Secrets stored in logs and search indexes |
| CI artifacts | Plans, output files, bundles, or reports | Download permissions may be broad or retention too long |
| Runner caches and workspaces | Temporary files, environment variables, or working directories | Secrets remain behind after the job ends |

A secure workflow must consider input data, generated data, and intermediate copies. Removing a secret from current files does not make copies in Git history, state, artifacts, or logs vanish automatically.

## 2. Classifying Data Before Introducing It into IaC

Not every configuration value is a secret. Classification helps determine appropriate storage, transmission, and access controls.

| Data Type | Example | Management Approach |
|---|---|---|
| Resource identifiers | VPC ID, subnet ID, ARN | Can be stored in config or outputs if policy permits |
| Non-secret configuration | Region, instance type, CIDR | Can be managed in Git and reviewed |
| Restricted internal info | Account ID, internal names, private endpoints | Limit publication scope per policy |
| Secrets | Passwords, API tokens, private keys | Secret manager or secure issuance mechanism |
| Pipeline credentials | Cloud access tokens, session credentials | Short-lived identities, least privilege |
| Sensitive data | PII, customer data, database contents | Never put into fixtures, logs, or test artifacts |

A value might not be a password yet still require restricted disclosure. For instance, account IDs or ARNs are typically not authentication secrets, yet they can help outsiders map infrastructure. Organizational policy determines how broadly such details may be shared.

## 3. Do Not Write Secrets Directly in Code or Committed Variable Files

Insecure example:

```hcl
variable "database_password" {
  type = string
}

resource "example_database" "main" {
  username = "app_user"
  password = "CorrectHorseBatteryStaple"
}
```

A password written directly in HCL enters Git when the file is committed. Even if the secret is placed in `terraform.tfvars`, that file can still be accidentally committed or attached to a pull request.

Separate non-sensitive configuration from secrets:

```hcl
variable "database_secret_arn" {
  description = "ARN of the secret the application reads at runtime"
  type        = string
}

variable "app_instance_profile" {
  description = "Instance profile granting the application permission to read the secret"
  type        = string
}
```

The root module passes only the secret identifier and necessary access permissions for the workload. The application uses its workload identity or instance role to fetch the value from the secret manager at runtime. This keeps Terraform from needing to read password contents merely to configure the application.

If a resource provider requires Terraform to send a password during resource creation, check whether the provider supports write-only fields or appropriate ephemeral mechanisms. If a secret must pass through Terraform, carefully evaluate storage in state and plans, restrict read permissions, encrypt the backend, and bound artifact retention.

## 4. Use a Secret Manager and Short-Lived Identities

A secret manager stores, controls access to, logs reads of, and supports rotation for sensitive values. Depending on the platform, organizations can use AWS Secrets Manager, AWS Systems Manager Parameter Store (SecureString), Azure Key Vault, Google Secret Manager, or an internal secret management system.

Implementation principles:

- Each environment has its own secrets; avoid sharing production secrets with development or staging.
- Grant read permissions scoped to specific workloads or pipelines.
- Read secrets only when genuinely needed and at the moment needed.
- Use rotation and a revocation process when secrets are exposed.
- Prefer having applications fetch secrets at runtime via workload identity.
- Never print secret values in logs, exceptions, metric labels, or traces.
- Record audit logs of identities and timestamps accessing secrets.

For CI/CD, prefer OIDC or federation mechanisms so pipelines obtain short-lived credentials from the cloud provider. Trust policies should restrict which repositories, branches, workflows, and environments may assume the role.

Never use a single long-lived access key with account-wide admin permissions across all pipelines. Short-lived credentials limit the exploitation window if a token leaks; least privilege limits the scope of affected resources.

## 5. Understanding Terraform's `sensitive` Attribute Properly

Terraform lets you mark variables and outputs as sensitive:

```hcl
variable "database_password" {
  description = "Database password supplied from secret manager"
  type        = string
  sensitive   = true
}

output "database_connection_secret" {
  value     = var.database_password
  sensitive = true
}
```

The `sensitive = true` attribute instructs Terraform to mask the value in certain CLI outputs and messages to reduce accidental exposure. However, this is not an encryption mechanism and does not mean the value is excluded from state or saved plans.

Key limitations to remember:

- Sensitive values can still be stored in Terraform state.
- Saved plans can contain sensitive values.
- Commands exporting plans or outputs to JSON can reveal actual values alongside metadata marking them sensitive.
- Anyone with permission to read state or artifacts can access data masked by the standard CLI UI.
- Secrets can leak if code explicitly prints them to logs or passes them to an unprotected tool.

For example, `terraform output -json` and `terraform show -json` must be treated as sensitive data when configurations involve secrets. Never post full JSON results into pull request comments, public logs, or broadly accessible storage systems.

`sensitive` is a mechanism to reduce accidental display. It does not replace a secret manager, backend encryption, least privilege, or artifact controls.

## 6. Ephemeral Values and Write-Only Arguments

Starting with Terraform 1.10.0, ephemeral input variables allow using certain values strictly during execution without writing them to plans or state in contexts permitted by Terraform.

Declaration example:

```hcl
variable "bootstrap_token" {
  description = "Token used temporarily during bootstrap"
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

Ephemeral values have usage restrictions. They cannot be passed into arbitrary regular resource attributes with the expectation that Terraform will persist them. They may only be used in supported ephemeral contexts, such as certain provider configurations, provisioners, or compatible write-only arguments.

Some providers and resources support write-only arguments to accept secrets without saving those values in state. Syntax and support depend on the provider and version; check the documentation for the specific resource before designing around it.

Do not assume that merely adding `ephemeral = true` makes every secret safe. If the provider does not support an appropriate write-only path, choose another architecture—such as runtime secret retrieval by the workload—or explicitly evaluate state and plan risks.

## 7. Protecting Terraform State and Backends

Terraform state can contain many sensitive attributes returned by providers, even values marked `sensitive`. Therefore, state backends must be protected like a secret data store.

Key measures:

- Use a remote backend with authentication and encryption at rest.
- Enable encryption in transit and encryption at rest using appropriately managed keys.
- Restrict state read permissions by root module, environment, and owning team.
- Separate production state from development and staging when strong permission boundaries are needed.
- Enable locking to prevent multiple processes from writing to the same state concurrently.
- Enable versioning or backups and test recovery capability.
- Record audit logs for backend access and modifications.
- Never commit `*.tfstate`, state backups, or state copies to Git.
- Never put state into artifacts or tickets unless following an approved, protected procedure.

State read permission must be treated as a sensitive permission. A pipeline needing only a VPC ID may not need read access to the entire network state. When sharing a few values, consider publishing them via a Parameter Store or registry with narrower read permissions than remote state.

## 8. Preventing Secrets from Entering Git

### 8.1. Using `.gitignore` Intentionally

An example `.gitignore` for a Terraform repository:

```gitignore
# Terraform working directory
.terraform/

# Terraform state and backups
*.tfstate
*.tfstate.*

# Saved plans and crash output
*.tfplan
*.plan
crash.log
crash.*.log

# Local variable files
*.tfvars
*.auto.tfvars
!*.example.tfvars
!*.sample.tfvars

# Local override files
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# Environment files
.env
.env.*
!.env.example

# Private keys and local credentials
*.pem
*.key
credentials/
secrets/
```

Do not ignore `.terraform.lock.hcl`. The lock file records selected provider versions and should generally be committed so subsequent initializations use consistent dependencies.

Example files like `staging.example.tfvars` must contain only dummy or non-sensitive values. Never copy production passwords into template files, even if the filename ends in `.example.tfvars`.

`.gitignore` only prevents untracked files matching those patterns from being added by Git. It does not untrack already-committed files and does not remove secrets from Git history. If a file is already in the index, the team must fix its tracked status and investigate prior copies.

### 8.2. Checking Before Committing

Before committing, inspect the staged file list:

```bash
git status --short
git diff --cached --name-only
git diff --cached
```

Read the diff to inspect both file contents and newly added files. Checking filenames alone is insufficient to catch a secret pasted into an ordinary HCL, YAML, or documentation file.

Run a secret scanner across changes or the entire repository. For example, Gitleaks and TruffleHog help detect many known credential and secret patterns. Scanner configurations must be kept current, false positives handled in a controlled manner, and results reviewed.

Pre-commit hooks can catch secrets early prior to commit, yet local hooks can be bypassed or left uninstalled. Therefore, run independent secret scanning in CI and protect main branches with check requirements.

### 8.3. Screening Staged Files

You can screen staged filenames against common patterns using PowerShell:

```powershell
git diff --cached --name-only | Select-String -Pattern "\.env|credentials|\.tfstate|\.tfplan|\.pem$|\.key$"
```

This command only screens filenames. An empty result does not prove staged contents are safe. Combine it with diff reviews and content-inspecting scanners.

## 9. Preventing Secrets from Appearing in Pull Request Previews

Pull request previews help reviewers understand plans before approving. However, posting an entire plan to a comment or preview page can broaden read access to sensitive data.

Design previews around the principle of displaying only necessary information:

- Show counts of resources to be created, updated, replaced, or destroyed.
- Display resource addresses and non-sensitive attributes needed for review.
- Mask or strip secret values before generating comments.
- Never attach state, raw plans, or plan JSON to public pull requests.
- Restrict preview read access by repository and environment.
- Avoid printing sensitive outputs in job summaries.
- Link to a controlled private artifact if reviewers are authorized to access it.

Do not write a naive filter that merely searches for lines containing "password" or "token" and deletes them. Secrets can reside in other fields, nested structures, or provider-returned data. A secure preview should leverage Terraform's sensitivity metadata and an allowlist policy of permitted display fields, while still treating raw JSON as sensitive data.

If reviewers must inspect the full plan, provide it through a dedicated artifact system with authentication, role-based access control, and appropriate retention.

## 10. Protecting Saved Plans and CI/CD Artifacts

Saved plans are useful because apply jobs can execute the exact reviewed plan. However, plan files can contain configurations, variable values, and sensitive data.

Example plan creation:

```bash
terraform plan -out="production.tfplan"
```

Do not treat `production.tfplan` as harmless simply because Terraform masks secrets on screen. Protect plan artifacts similarly to state:

- Store in a private, encrypted artifact store requiring authentication.
- Grant download permissions only to authorized reviewers and apply jobs.
- Never attach raw plans to public pull requests or issues.
- Set short retention limits matching review and deployment needs.
- Delete artifacts upon expiration and avoid copying them into shared caches.
- Bind artifacts to commit SHA, root module, environment, and pipeline run.
- Verify the applied artifact matches the reviewed run and target environment.
- Never write full plan JSON to logs or public reports.

The following command outputs the JSON representation of a plan:

```bash
terraform show -json production.tfplan
```

JSON output can contain sensitive values in plaintext, even when metadata also marks those fields as sensitive. Do not treat `terraform show -json` as an automatic redaction step. If a policy tool must analyze JSON, process it in a separate tightly scoped job, avoid logging contents, and output only results filtered by an allowlist.

## 11. Protecting Logs, Environment Variables, and Runner Workspaces

CI logs are often retained long-term, indexed, and shared across teams. A single debug command accidentally printing a secret can create a copy that is hard to purge.

Operational rules:

- Never use `echo` or `Write-Output` to print secrets.
- Never enable shell tracing such as `set -x` in sections handling secrets.
- Never print all environment variables.
- Never place secrets directly in command-line arguments where they can appear in process listings or logs.
- Never enable Terraform debug logging (`TF_LOG`) routinely in pipelines; when needed for investigation, restrict access and retention.
- Never print `terraform output -json` or `terraform show -json` to logs.
- Never put secrets into resource names, tags, commit messages, test assertions, or exceptions.
- Clean up temporary files and runner workspaces after jobs per policy.
- Use dedicated runners or isolated environments for production deployments when appropriate.

CI variables marked masked only obscure certain strings in logs according to platform rules. Masking does not stop scripts from reading variables, sending secrets over the network, or writing them to artifacts. Combine variable protection with job permissions, runner network policies, and pipeline code reviews.

## 12. Structuring a Secure Pipeline

An IaC pipeline can be structured into stages:

```mermaid
flowchart TD
    A["Pull request"] --> B["Secret scan and diff check"]
    B --> C["fmt, validate, and tests"]
    C --> D["Acquire short-lived identity via OIDC"]
    D --> E["Generate plan in protected runner"]
    E --> F["Save plan in private artifact store"]
    F --> G["Generate filtered preview"]
    G --> H["Review and approval"]
    H --> I["Apply exact approved artifact"]
    I --> J["Post-deployment verification"]
    J --> K["Expire and delete artifact"]
```

The pipeline must ensure:

- Pull requests from forks never automatically receive production secrets.
- Production workflows run only from authorized branches/tags and protected environments.
- Roles hold only permissions required for the root module and environment.
- Plan and apply use the exact reviewed artifact with provenance checks.
- Artifacts and logs have appropriate access controls, encryption, and retention.
- Failed jobs still trigger cleanup of temporary files and runners.
- Secret scanning runs on new changes and periodically across repositories.
- Steps capable of printing sensitive data run in restricted environments.

Do not pass production secrets into jobs that only need to run `terraform fmt`, `validate`, or tests with mock providers. Separating credential-free jobs from plan/apply jobs reduces the number of components with access to secrets.

## 13. Handling Secrets Already Committed or Present in Artifacts

If a secret exposure is detected, prioritize disabling usability of the secret before addressing Git history.

Reference response workflow:

1. **Identify secret type and scope:** which secret leaked, and in which repository, branch, commit, log, PR preview, or artifact.
2. **Revoke or rotate immediately:** disable tokens, change passwords, replace keys, or revoke certificates per service capabilities.
3. **Audit access:** inspect audit logs, login activity, API calls, and resources showing signs of modification.
4. **Contain copies:** revoke access to exposed artifacts/logs, delete uploads per policy, and notify owners.
5. **Remediate Git history:** if the secret entered commits, coordinate history rewriting when necessary and notify teams with clones/forks to resynchronize.
6. **Re-scan:** run secret scanners across branches, history, and related artifacts for other copies.
7. **Update provisioning source:** migrate to a secret manager or safer identity mechanism.
8. **Document incident:** record timestamps, scope, revocation actions, and recurrence-prevention measures without copying the secret into reports.

Removing the secret line in a new commit does not invalidate the old secret. Rewriting Git history also does not revoke an exposed credential; the secret must still be rotated or revoked. Clones, forks, caches, logs, and artifacts may continue holding copies.

If a secret appeared in a plan or state, handle both the artifact and the backend per security procedures. Do not download state or plans to personal machines to share in tickets or chat for secret verification.

## 14. Checklist Before Publishing PR Previews and Artifacts

Before publishing pipeline outputs, reviewers or operators can verify:

- [ ] No secrets written directly in HCL, YAML, shell, or config files.
- [ ] `tfvars`, `auto.tfvars`, `.env`, state, backup, and saved plan files are not committed.
- [ ] Example files contain only dummy or non-sensitive data.
- [ ] `.terraform.lock.hcl` is retained in Git per dependency policy.
- [ ] Secret scanners ran on diffs and repositories per policy.
- [ ] Pull requests from forks receive no production credentials.
- [ ] Pipelines use OIDC or short-lived credentials with least privilege.
- [ ] State backend is encrypted, locked, and read-restricted.
- [ ] Previews show only permitted fields; raw plans or JSON are never posted.
- [ ] Plan artifacts are stored privately, encrypted, download-restricted, and time-limited.
- [ ] Logs do not print secrets, environment variables, or sensitive JSON.
- [ ] Workspaces and temporary files are cleaned up after jobs.
- [ ] Rotate/revoke procedures are ready when secret leaks are detected.

## 15. Common Mistakes When Protecting Secrets in IaC

- **Relying solely on `.gitignore`:** tracked files can still be committed and old secrets remain in history.
- **Assuming `sensitive = true` removes secrets from state:** this attribute primarily controls display.
- **Posting the entire plan to a PR:** plans and JSON can contain sensitive data.
- **Believing masked CI variables are enough:** scripts can still read and exfiltrate secrets.
- **Storing plans in public artifacts:** users without deployment rights can download sensitive data.
- **Putting secrets in command-line arguments:** values can leak via process listings or logs.
- **Enabling debug logs in production:** verbose logs can contain sensitive requests, responses, or configs.
- **Only removing the secret in a new commit:** old history, forks, caches, and artifacts retain copies.
- **Only rewriting Git history without rotating:** exposed credentials remain usable.
- **Having Terraform read secrets just to pass them to an application:** values can enter state or plans even when the application only needs an ARN or secret name.

## Conclusion

Preventing secrets from entering Git, previews, and CI/CD result bundles requires protecting both inputs and data generated during IaC execution. Store secrets in a secret manager, prefer short-lived identities, let workloads fetch secrets at runtime, protect state and saved plans as sensitive data, scan for secrets in Git, and publish previews only via allowlists. `sensitive = true` masks display but does not remove values from state or plans; ephemeral values and write-only arguments help only in supported contexts. When a secret is exposed, rotate or revoke first, then clean up Git history, logs, and artifacts to minimize lingering copies.
