# Distinguishing `sensitive` from Encryption and Actual Data Protection

## Objectives

In Terraform, marking a value as `sensitive` masks that value from most CLI and plan display outputs. However, this label does not encrypt data on its own, does not prevent anyone with state read permissions from obtaining the secret, and does not protect plan files, logs, or backups. Confusing redaction with encryption can lead teams to inadvertently store passwords, tokens, or private keys in places accessible to many people.

This lesson distinguishes three concepts that are frequently confused: masking values on display, encrypting data at rest/in transit, and controlling who is permitted to read or use a secret. You will learn how to minimize sensitive data entering state/plans, protect backends and artifacts, use secret managers alongside short-lived credentials, and determine when ephemeral values or write-only arguments are needed.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module teaches practical infrastructure management using Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs—while helping you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `Secrets and Security` chapter, the focus is on protecting sensitive data across the entire Terraform lifecycle, from inputs, providers, state, and plans to backends, CI/CD, and operations.

After completing this lesson, you will be able to:

- Explain what `sensitive = true` does and does not do.
- Distinguish redaction, encryption, access control, and minimizing secret persistence.
- Identify places where Terraform can store or expose sensitive data.
- Protect state, saved plans, logs, backups, and backends using layered controls.
- Deliver secrets via a secret manager or short-lived credential mechanisms.
- Understand the limitations of reading secrets through provider data sources.
- Recognize ephemeral values and write-only arguments according to Terraform/provider version capabilities.
- Design CI/CD workflows that reduce the risk of secrets appearing in source, logs, and artifacts.
- Respond to committed or exposed secrets without confusing file deletion with credential revocation.

## Four Concepts to Distinguish

| Mechanism | Purpose | Example | What It Does Not Solve |
|---|---|---|---|
| Redaction (`sensitive`) | Mask values in Terraform display outputs | CLI prints `(sensitive value)` | Does not encrypt state or plans; does not block users who can read state |
| Encryption | Make data unreadable without the appropriate key | Backend state encryption with KMS; TLS in transit | Does not prevent authorized users from reading the secret after decryption |
| Access control | Limit who can read, write, decrypt, or use data | IAM roles, RBAC, bucket policies, secret policies | Does not encrypt copies that have already been downloaded or committed |
| Data minimization / ephemeral | Limit secrets persisting long-term in state/plans | Short-lived credentials, ephemeral values, write-only arguments | Does not replace access controls or data protection during use |

These layers complement one another. A secret should be masked when displayed, encrypted at rest and in transit, granted only to necessary identities, and kept out of state/plans if Terraform does not need to store that value.

## What Does `sensitive` Actually Do?

Terraform lets you mark input variables and outputs as sensitive:

```hcl
variable "database_password" {
  description = "Initial password for the database."
  type        = string
  sensitive   = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

When a sensitive value is used in a resource or expression, Terraform tracks its sensitivity and masks the value in standard CLI outputs. For example, a plan may show:

```text
password = (sensitive value)
```

This reduces the chance of someone accidentally seeing the secret in a terminal, pull request review, or CI log. However, the value can still be saved in Terraform state or a plan file if it is used as a stored resource/provider argument.

`sensitive` is a display-control label, not an encryption directive. It does not automatically enable encryption for local state, remote backends, saved plans, crash logs, or backups.

### What `sensitive` Does Not Guarantee

- Does not prevent users with state read permissions from retrieving the original value.
- Does not encrypt `terraform.tfstate` or binary plan files.
- Does not remove secrets from Git history, shell history, logs, or generated artifacts.
- Does not stop the provider from sending the value to the target platform's API.
- Does not automatically revoke or rotate credentials during an incident.
- Does not make a secret safe if embedded in resource names, tags, URLs, or error messages.

Therefore, never treat `sensitive = true` as standalone proof that data is protected.

## Where Can Secrets Appear in a Terraform Workflow?

A secret can pass through multiple components:

```text
Secret manager / CI identity
          |
          v
Input variable / environment
          |
          v
Terraform expression and provider
          |
          +------> Provider API / target service
          |
          +------> Plan and state (if the attribute is persisted)
          |
          +------> CLI output, debug log, test artifact
          |
          +------> Backup, cache, CI artifact, local disk
```

Areas to audit:

| Location | Risk | Mitigation |
|---|---|---|
| `.tf` source | Hardcoded secrets in the repository | Never place literal secrets; use variables or a secret manager |
| `.tfvars` | Files containing passwords/tokens get committed | Keep outside the repository, restrict file permissions, and configure ignore rules |
| Environment variables | Secrets exposed via process inspection or script logs | Restrict runners, avoid echoing, and use short-lived identities |
| CLI arguments | Secrets can enter shell history or process lists | Avoid passing secrets directly via the command line |
| Provider configuration | Credentials embedded in config or logs | Use workload identity/credential chains and least privilege |
| Terraform state | Resource/data source attributes may be stored in plaintext | Encrypt backend, restrict read access, enable versioning and auditing |
| Saved plan | May contain inputs and sensitive data needed for apply | Protect artifacts, restrict downloads, and set short retention |
| Debug/crash log | May contain requests, responses, or sensitive values | Do not enable broad debugging in CI; protect logs and expire per retention |
| Backup/cache | Copies may outlive the primary state | Apply encryption, access controls, and deletion/retention policies |

State and plans are sensitive data even when the CLI masks values. Assume anyone who can read raw state or plans can obtain the values Terraform stored inside them.

## Example: Sensitive Values Still Reside in State

Suppose a database resource accepts a password:

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}

resource "example_database" "main" {
  name     = "orders"
  password = var.db_password
}
```

The CLI can mask the password when displaying the plan. But if the provider/resource schema stores this attribute in state, Terraform must keep the value to manage the resource on future runs. Anyone authorized to read raw state or access the backend can obtain the password.

Do not assume marking a variable `sensitive` will make the provider skip persisting the attribute. Check the resource/provider documentation and argument schema. If the provider supports a write-only argument or Terraform supports an appropriate ephemeral flow, consider using them to avoid storing the secret in state/plans.

### Be Careful with Outputs

Outputs can be marked sensitive to hide values in the CLI:

```hcl
output "service_token" {
  value     = var.service_token
  sensitive = true
}
```

Sensitive outputs can still reside in state. Operations that export outputs in raw/JSON form or read state directly can return the actual value. Do not create secret outputs merely for debugging convenience or sharing between modules; publish only data that consumers genuinely require.

## Encryption: Protecting Data at Rest and in Transit

Encryption at rest protects data residing on storage. Encryption in transit protects data moving between Terraform, backends, providers, and services.

### Encryption in Transit

- Use HTTPS/TLS for connections to remote backends, registries, secret managers, and provider APIs.
- Verify TLS certificates; do not disable TLS verification to work around connection errors.
- Avoid passing secrets via URLs or query strings since URLs may appear in logs/proxies.
- Use endpoints and network paths approved by the organization.

### Encryption at Rest

- Enable encryption for remote backends and choose customer-managed keys when organizational requirements demand it.
- For an S3 backend, configure server-side encryption using SSE-S3 or SSE-KMS per policy; restrict permissions to use the KMS key.
- For Azure Storage or Google Cloud Storage, verify encryption at rest, key policies, and account/project scope.
- Encrypt local disks, workspaces, runner volumes, and backup storage locations.
- Protect plan files, logs, and artifacts according to the appropriate data classification level.

Encryption at rest does not replace access control. If a role has permission to read an object and use the decryption key, that role can still read the state contents. Separate object read permissions, KMS key usage permissions, and apply permissions to limit access scope.

## Protecting the Remote State Backend

A remote backend often centralizes state for many environments. Configure multiple layers:

1. **Encryption:** encrypt stored data and enforce TLS in transit.
2. **Identity:** use dedicated roles/service identities for pipelines or operators.
3. **Least privilege:** grant access only to the specific bucket/key/container/workspace a job requires.
4. **Locking:** enable state locking to prevent concurrent writes to the same state.
5. **Versioning/backup:** retain recoverable versions or backups according to retention policies.
6. **Audit:** log who reads, writes, or deletes state or uses encryption keys.
7. **Network boundary:** restrict endpoints or access paths when the platform supports it.

Illustrative S3 backend configuration example:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "orders/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

`encrypt = true` requests server-side encryption for the object per backend capabilities; configure bucket policies/default encryption and a dedicated KMS key if fine-grained control is needed. `use_lockfile = true` enables native S3 lock files in supported Terraform/backend versions. Access to both the state object and lock object must be granted according to backend documentation.

Backend encryption protects the state object in storage. It does not automatically protect local plan files downloaded to disk, CI logs, or state copies exported to a personal machine.

## Access Control and Separation of Duties

Not everyone who needs to view a plan needs to read raw state; not everyone who can read state needs permission to apply. Separate roles by responsibility:

| Role | Required Permissions |
|---|---|
| Pull request validation | Read source, download providers/modules; no permission to modify infrastructure |
| Plan job | Read state and read resources from providers; backend permissions scoped to the exact state |
| Apply job | Update resources and write state; runs only after approval |
| State administrator | Manage backups, versioning, recovery, and backend policies |
| Security/audit | Read audit logs and necessary metadata; does not require raw secrets in state by default |

Use separate identities per environment or state when isolation is needed. For instance, a development job should not have permission to read production state merely because both states reside in the same bucket.

With KMS, separate object access permissions from decryption permissions when possible. With a secret manager, grant read permission only to the exact secret/path needed rather than the entire vault/project.

## Managing Secrets with a Secret Manager

Do not store long-lived passwords, API tokens, or private keys in HCL. Use a secret manager such as AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or an internal platform to provide data when needed.

Two common approaches exist:

- Terraform only configures references or policies so the workload reads the secret at runtime. This is typically the best way to reduce secrets flowing through Terraform state.
- Terraform needs the secret during provisioning, such as setting an initial database password. In that case, check whether the value enters plans/state, choose ephemeral/write-only if supported, and protect state if persistence cannot be avoided.

Example preferring runtime secret retrieval by the workload:

```hcl
resource "aws_iam_role_policy" "app_read_secret" {
  role = aws_iam_role.app.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = var.database_secret_arn
    }]
  })
}
```

Terraform manages access permissions and the secret ARN; the application retrieves the secret value at runtime using its workload identity. This eliminates the need for Terraform to read the secret contents to create application resources.

If you use a data source to read a secret into Terraform, the value may be written to state. For instance, reading `secret_string` and passing it into a resource can cause the secret to appear in state and plans, even if the variable or output is marked sensitive. Check provider documentation and state behavior before choosing this approach.

## Short-Lived Credentials and Workload Identity

Prefer short-lived credentials over long-lived access keys:

- CI/CD uses OIDC federation to assume a cloud role.
- Cloud workloads use instance profiles, managed identities, or service accounts.
- Developers use organization-managed SSO/profiles.
- Secret managers issue temporary tokens or dynamic database credentials.

Short-lived credentials reduce the usable window if exposed and avoid storing long-lived keys in repositories. However, temporary tokens can still leak via processes, logs, or plans while valid; runners must still be protected and permissions restricted.

Do not embed access keys in provider blocks:

```hcl
# Do not hardcode credentials in configuration.
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "EXAMPLE_ACCESS_KEY"
  secret_key = "EXAMPLE_SECRET_KEY"
}
```

Instead, let the AWS provider use the environment credential chain or securely assumed roles. Do not write secrets into `terraform.tfvars`, the command line, or committed example files.

## Ephemeral Values: Avoiding Temporary Data in State/Plans

Terraform supports ephemeral values starting in version 1.10.0. An ephemeral value exists only during the Terraform operation and is designed not to be written into state or plan files. An input variable can be marked `ephemeral = true`:

```hcl
variable "bootstrap_token" {
  description = "Temporary token used during bootstrap."
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

`sensitive` and `ephemeral` solve two different problems:

- `sensitive = true`: masks the value when Terraform displays it.
- `ephemeral = true`: excludes the value from state and plan persistence according to ephemeral rules.

Ephemeral values can only be used in contexts that allow temporary values, such as provider configurations, provisioner connections, ephemeral resources, or supported write-only arguments. You cannot pass an ephemeral value into a regular resource attribute and expect Terraform to store the resource without recording the value in state.

Example using a temporary token in a provider configuration:

```hcl
provider "example" {
  token = var.bootstrap_token
}
```

Exact usability depends on the provider and context. Verify that the schema/argument accepts ephemeral values; if Terraform reports that an ephemeral value cannot be used in that location, do not remove `ephemeral` just to make the configuration run without evaluating the impact of the secret entering state.

## Write-Only Arguments: Sending Secrets Without Persisting Values

Some providers/resources support write-only arguments. Terraform sends the value to the API during the required operation without saving it to state or plans as a readable attribute. This is an appropriate mechanism for password/token fields when supported by the resource schema.

Terraform supports write-only managed resource arguments starting in version 1.11.0; actual availability depends on the specific provider and resource. Some resources use an attribute pair such as `password_wo` and `password_wo_version`: one field accepts the secret to write, and the version field tells Terraform when to resend a new value without storing the password itself.

Conceptual example:

```hcl
variable "db_password" {
  type        = string
  sensitive   = true
  ephemeral   = true
  description = "New password assigned to the database."
}

variable "db_password_version" {
  type        = string
  description = "Secret version to trigger writing a new password."
}

# Illustrative argument names; must use the exact write-only names
# supported by the actual provider resource.
resource "example_database" "main" {
  name                 = "orders"
  password_wo          = var.db_password
  password_wo_version  = var.db_password_version
}
```

The write-only argument example requires Terraform 1.11.0 or later. Do not copy illustrative argument names into real resources if the provider does not define them. Check the locked provider version's documentation to see which resources offer write-only arguments, data types, limitations, and update triggers.

If a provider does not support write-only arguments, evaluate alternatives: let the workload fetch the secret at runtime, use an ephemeral resource/flow if applicable, or accept state storage while strengthening encryption, access control, retention, and rotation.

## `nonsensitive` and the Risk of Stripping Protection Labels

Terraform provides the `nonsensitive` function to remove the sensitive label from a value when the configuration author confirms that piece of data is no longer sensitive:

```hcl
locals {
  masked_identifier = nonsensitive(var.service_identifier)
}
```

Use it only when the value is genuinely non-secret. Never apply `nonsensitive` to passwords, tokens, or objects containing secrets just to make Terraform print the value in a plan. Stripping the label can expose data in the CLI, logs, policy outputs, and reviews.

The `issensitive` function checks whether a value currently carries a sensitive label, which is helpful when writing expressions or modules that verify data flows. However, checking the label does not replace verifying whether data is actually a secret and stored securely.

## Protecting Plan Files, Logs, and Artifacts

A saved plan is an artifact that must be protected. It can contain input values, state data, and collected provider information. Even if terminal output is redacted, never treat a plan file as public data.

Operational rules:

- Do not commit `*.tfstate`, `*.tfstate.*`, saved plans, `.tfplan`, or `.tfvars` files containing secrets.
- Add these files to `.gitignore`, remembering that `.gitignore` does not remove files already tracked by Git.
- Restrict pipeline artifact read permissions and set short retention periods.
- Do not upload plans/state to issues, public chat, or unclassified logs.
- Do not enable `TF_LOG=TRACE` in routine pipelines; debug logs can contain sensitive requests/responses.
- When debugging is needed, use an isolated environment, restrict duration and log read access, and delete artifacts per policy afterward.
- Protect crash logs, caches, and backups like state if they could contain the same data.

Minimal `.gitignore` example:

```gitignore
*.tfstate
*.tfstate.*
*.tfplan
*.plan
*.tfvars
*.tfvars.json
.terraform/
crash.log
crash.*.log
```

This reduces the risk of accidental commits; it is not an encryption or authorization mechanism. If a file is already tracked, clean Git history and revoke secrets per the incident process.

## State Backups, Versioning, and Rotation

State can contain secrets for years if there is no retention policy. When protecting a backend:

1. Enable versioning or a recoverable backup mechanism.
2. Encrypt both primary state and backups.
3. Restrict who can read/restore state.
4. Log audits for read, write, delete, and restore operations.
5. Review retention periods and data deletion rules.
6. Drill restores to confirm backups are usable.
7. When a secret is exposed, rotate credentials in the target system; then update Terraform/secret manager and evaluate old state/plan versions.

Removing a value from HCL does not mean the secret has vanished from state history, object versions, backups, or old plan artifacts. Rotation replaces the credential in the live system; deleting files is only one part of cleaning up traces.

## Responding When a Secret Has Been Exposed

If a secret is committed, appears in logs, or is downloaded out of scope:

1. Identify the credential type, resource/service, and permission scope.
2. Revoke or rotate the credential on the target system as soon as possible; do not merely delete the line from HCL.
3. Inspect audit logs to determine if unauthorized usage occurred.
4. Provision new credentials via secret manager or workload identity.
5. Update Terraform and the pipeline; generate a new plan to verify.
6. Restrict access to state, plans, logs, artifacts, and backups containing the old secret.
7. Handle Git history and artifacts per organizational procedure; assume old copies may still exist.
8. Record the incident, owner, rotation timestamp, and measures to prevent recurrence.

Do not re-share the exposed secret in tickets or reports. Record only the secret identifier, where it appeared, and rotation status; use secure channels to exchange required details.

## Designing a Secure CI/CD Workflow

A Terraform pipeline should separate check, plan, and apply jobs while using distinct identities:

```text
Pull request
    |
    v
Static validation (no production secrets needed)
    |
    v
Plan job (read state + read cloud, restricted identity)
    |
    v
Policy / review / approval
    |
    v
Apply job (write resources + state, short-lived credentials)
    |
    v
Post-deploy verification
```

Key principles:

- Use OIDC/workload identity to issue short-lived credentials to runners.
- Do not put secrets into source, command lines, or pipeline outputs.
- Use a secret manager when a job genuinely requires a secret value.
- Use `sensitive` to reduce display; use ephemeral/write-only where appropriate to reduce persistence.
- Protect saved plans with artifact permissions and retention; apply only reviewed plans.
- Separate the plan role and apply role when architecture allows.
- Restrict state access by backend key/workspace and environment.
- Do not share production credentials with test/mock jobs.
- CI log masking is a supporting layer, not a substitute for keeping secrets out of logs.
- Audit who generated the plan, who approved it, and which identity executed apply.

## Common Misconceptions

| Misconception | Reality |
|---|---|
| `sensitive = true` encrypts passwords | It mainly masks values in display output; state/plans can still store values |
| Remote backends are automatically secure | Requires encryption, IAM, locking, versioning, auditing, and network controls |
| Using a secret manager means Terraform never stores secrets | If Terraform reads a secret into a data source and passes it to a regular resource argument, state can store the value |
| `.gitignore` protects state | It only prevents certain new files from being added accidentally; it does not encrypt or untrack existing files |
| Removing the secret from Git is enough | Credentials must be rotated; old copies may persist in history, caches, artifacts, and backups |
| CI log masking prevents all leaks | Secrets can be transformed, encoded, logged by other tools, or appear in artifacts |
| Ephemeral values work in every attribute | They can only be used in ephemeral contexts permitted by Terraform |
| Every provider resource has write-only arguments | Requires specific provider/resource support and documented arguments |

## Practical Data Protection Checklist

- [ ] No hardcoded passwords, tokens, private keys, or access keys in HCL.
- [ ] Sensitive inputs/outputs marked `sensitive` to limit display.
- [ ] Verified whether resources/providers store secrets in state or plans.
- [ ] Prefer workload identity and short-lived credentials.
- [ ] Secret manager used with read permissions scoped to required secrets/paths.
- [ ] Ephemeral values or write-only arguments evaluated when supported by Terraform/providers.
- [ ] Backend state encrypted at rest and in transit.
- [ ] State, plans, backups, logs, and artifacts have appropriate access controls and retention.
- [ ] State locking, versioning, and auditing enabled per backend requirements.
- [ ] Plan/apply identities separated and permission-scoped.
- [ ] State, plans, and tfvars with secrets never committed; `.gitignore` configured.
- [ ] Credential rotation and incident response processes exist for exposed secrets.
- [ ] State restoration practiced and retention policies verified.

## Self-Check Questions

1. How does `sensitive = true` differ from encryption at rest?
2. Why can a password redacted in plan output still reside in state?
3. Who can read secrets from raw state, and how should those permissions be controlled?
4. Why does reading a secret via a provider data source not automatically keep the secret out of state?
5. How do ephemeral values differ from sensitive values?
6. How do write-only arguments help reduce data stored in state/plans?
7. Why does backend encryption not replace IAM and KMS key policies?
8. When a secret is committed to Git, why must the credential be rotated instead of just deleting the file?

You have completed this lesson when you can accurately explain what `sensitive` protects visually, pinpoint where secrets are actually stored, design encryption and access controls for state/plans, and choose ephemeral/write-only mechanisms or runtime secret retrieval to minimize long-lived secret persistence.

In Terraform modules, treat `sensitive` as a display-masking layer, not a comprehensive data security control. Protect state, plans, logs, and backups with encryption and access control; prefer short-lived credentials and secret managers; minimize secret storage via runtime retrieval, ephemeral values, or write-only arguments when supported. When a leak occurs, rotate credentials and address all remaining copies.

## References

- [Terraform: Sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Ephemeral values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
- [Terraform S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3)
