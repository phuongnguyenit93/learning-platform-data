# Sensitive Data That Can Appear in State

Infrastructure as Code (IaC) helps manage infrastructure with reviewable, reproducible configurations. However, to track created resources, tools like Terraform store many resource attributes in state. These attributes can include passwords, tokens, private keys, connection strings, server initialization data, or sensitive information returned by providers.

A value marked `sensitive` may be masked in certain Terraform outputs, but that does not mean the value is encrypted or excluded from state. Therefore, state and related artifacts such as saved plans must be protected like secret data. Securing state is an essential part of secrets management and CI/CD workflows.

## 1. Why can state contain sensitive data?

Terraform state stores the information required to link resource addresses in configuration to real resources and support subsequent plan/apply runs. Depending on the resource and provider, state may contain:

- Input attributes such as passwords, secret keys, tokens, or private keys.
- Attributes returned by provider APIs, such as connection strings or access credentials.
- User data, cloud-init scripts, or server bootstrap scripts.
- Data from data sources, including secret values read from a secret manager.
- Root module outputs, including outputs marked `sensitive`.
- Resource metadata, identifiers, internal addresses, and network topology that could help an attacker map the system.

For example, a database configuration might receive a password from a variable:

```hcl
variable "database_password" {
  description = "Database administrator password"
  type        = string
  sensitive   = true
}

resource "example_database" "app" {
  name     = "orders"
  username = "app_admin"
  password = var.database_password
}
```

`sensitive = true` instructs Terraform to suppress displaying the value in certain interfaces and messages. If the provider stores the `password` attribute in state, the actual value can still reside in state. Anyone with permission to read state can retrieve that value.

Some providers may omit certain secrets or implement special handling, but you should never assume this. Verify the behavior of the specific resource and provider, and design access permissions under the assumption that state can contain sensitive data.

## 2. `sensitive` masks display, not state storage

Terraform provides the `sensitive` attribute for input variables and outputs. Its primary purpose is to reduce the risk of accidentally displaying values in CLI output or UIs. It is not an encryption mechanism, does not create access control by itself, and does not guarantee a value will stay out of state or plans.

Output example:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

An output marked sensitive may be redacted in standard `terraform output` output. However, structured exports such as `terraform output -json` or reading state directly can expose the value. Operators must treat JSON outputs, debug logs, and state files as sensitive data whenever they may contain secrets.

Key points to remember:

- Marking a variable `sensitive` does not stop a provider from writing the value to state.
- Marking an output `sensitive` does not turn the output into a secret store.
- `terraform show -json` and `terraform output -json` may contain sensitive values in readable form.
- Saved plans can contain input values, computed values, and data needed for apply; protect them like state.
- Log masking does not replace restricting read permissions on files, artifacts, and backends.

Thus, `sensitive` should only be used as a display-risk reduction layer. Combine it with secret managers, secure backends, least privilege, and artifact handling procedures.

## 3. Where secrets can be stored or exposed

State is not the only place requiring protection. An IaC workflow can create multiple copies of sensitive data:

| Location | Data that may appear | Risk |
|---|---|---|
| Local state (`terraform.tfstate`) | Resource attributes, outputs, provider-stored secrets | Resides on workstation or runner; may be committed accidentally |
| Local state backups | Previous state versions | Older copies may still contain rotated or revoked secrets |
| Remote backend | Current state and version history | Overly broad backend permissions or weak storage configuration |
| Saved plans (`tfplan`) | Input values and data required for apply | May be downloaded, shared, or retained as artifacts too long |
| CLI output and JSON | Outputs, sensitive attributes, or decoded plans | Pipeline logs or consoles may be visible to many users |
| Debug logs (`TF_LOG`) | Requests, responses, and provider payloads | May log payloads or authentication credentials |
| Variable files and shell history | Passwords, tokens, or `-var` arguments | Saved in Git, shell profiles, or command history |
| User data/cloud-init | Bootstrap scripts that may contain credentials | Stored in metadata service, state, or machine logs |
| Secret manager data sources | Secret values read during plan/apply | Providers may write the read value into state |
| CI/CD artifacts | State, plans, JSON outputs, logs, and temp files | Anyone permitted to download artifacts can obtain secrets |

Rotating a secret in a secret manager does not automatically remove it from old state versions, old plans, logs, or saved artifacts. The lifecycle of all such copies must be managed.

## 4. Managing state backends securely

For shared team workflows, a remote backend is generally preferable to sharing local state. The backend must provide or be configured with appropriate security controls:

- **Encryption in transit:** use TLS connections to the backend and storage service.
- **Encryption at rest:** enable encryption at rest; if required, use organization-managed keys and control key usage permissions.
- **Least privilege:** grant state read/write access only to teams and pipelines that truly need it.
- **State locking:** prevent multiple processes from writing state uncoordinatedly when supported by the backend.
- **Versioning and backups:** support recovery when state is overwritten or corrupted, while also protecting historical versions.
- **Audit logs:** record who or which identity reads, writes, deletes, or changes backend configuration.
- **Network/access policies:** block public access and restrict access paths per platform capabilities.
- **Environment separation:** use distinct state keys, backends, or accounts/projects along trust boundaries.

Example S3 backend configuration:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

This is an illustrative configuration; a Terraform version and backend supporting `use_lockfile` are required. The bucket must be configured separately to enable versioning, block public access, enforce encryption policies, and restrict IAM permissions. `encrypt = true` does not replace those controls. Avoid placing backend credentials in source code; use short-lived identities or platform-supported authentication mechanisms.

### Why is versioning both useful and in need of control?

Versioning enables state recovery when a bad write occurs or state is corrupted. However, it also retains older state versions that may hold rotated passwords or tokens. Retention policies must balance recoverability against sensitive data retention limits. Version deletion permissions and expiration rules must be restricted, audited, and aligned with organizational backup requirements.

## 5. Minimizing secrets inside Terraform configurations

The best design avoids having Terraform receive or store secret values whenever possible. Several approaches help:

1. **Use workload identities instead of static credentials:** applications or servers receive an appropriate role/identity and access services using short-lived credentials.
2. **Pass secret references rather than secret values:** configuration stores an ARN, path, or secret name; the workload reads the value directly from the secret manager at runtime.
3. **Let applications fetch secrets at runtime:** avoid reading a secret into Terraform merely to pass it through a resource argument.
4. **Use short-lived issuance mechanisms:** temporary credentials limit the window of exposure if compromised.
5. **Minimize scope and lifetime:** grant secret read access only to the exact workload or job and revoke it when no longer needed.

For example, Terraform can attach a role to a server so the application reads its secret at startup:

```hcl
resource "example_workload_identity" "app" {
  name = "orders-app"
}

resource "example_instance" "app" {
  name        = "orders-app"
  identity_id = example_workload_identity.app.id
  secret_ref  = "production/orders/database"
}
```

The resource types above are illustrative names, not specific provider resources. The idea is that Terraform manages the identity and secret reference, while the application uses that identity to access the secret manager. If a provider or application must receive the secret value directly in a standard attribute, that value may be stored in state and must be protected accordingly.

### Caution with secret-reading data sources

A common pattern is using a data source to read a password from a secret manager and pass it into a resource:

```hcl
data "example_secret_version" "database" {
  name = "production/orders/database"
}

resource "example_database" "app" {
  name     = "orders"
  password = data.example_secret_version.database.secret_string
}
```

Marking the data source output or related variables as sensitive does not guarantee the secret value stays out of state. If the provider returns the secret value to Terraform and the resource persists that value, state or plans can contain the secret. Use this pattern only after understanding provider behavior; whenever possible, let the workload fetch secrets directly at runtime.

## 6. Ephemeral values and write-only arguments

Newer Terraform versions and some providers support ephemeral values, ephemeral resources, or write-only attributes. These mechanisms are designed to handle data needed only during execution without storing the value in state or plans in the traditional way.

Conceptual examples:

- An ephemeral input variable can accept a temporary value from the runtime environment.
- An ephemeral resource can supply data used only within an allowed execution scope.
- A write-only argument allows sending a value to a provider without requiring that value to be stored in state.

Availability depends on the Terraform version, resource type, provider, and expression context. Not every variable or attribute can be ephemeral; Terraform enforces rules preventing temporary values from flowing into persistent storage locations. Check documentation for your exact version and provider before designing around these features.

Even when a value is not stored in state, you must still protect the provisioning source, environment variables, process memory, logs, shell history, and target systems. Ephemeral mechanisms do not replace a secret manager or access controls.

## 7. Protecting saved plans and CI/CD pipelines

Saved plans separate the review step from the apply step, yet plan files can contain sensitive data. Do not treat `tfplan` as an ordinary artifact.

Controls to enforce:

- Store plans in an authenticated artifact store with strict authorization.
- Restrict who can download or consume plans; only approved apply jobs need read permission.
- Set short retention periods aligned with approval lifecycles and delete artifacts once no longer needed.
- Bind plans to a specific commit, environment, state, and pipeline run.
- Do not upload plans to issues, pull request comments, or public file shares.
- Avoid printing `terraform show -json`, `terraform output -json`, or state into pipeline logs.
- Do not enable `TF_LOG=TRACE` in routine pipelines; if debugging is necessary, restrict viewers, duration, and log storage.
- Never pass secrets via command-line flags if they may appear in process lists or logs.
- Use short-lived credentials and separate identities for plan/apply.

Basic command examples:

```bash
terraform plan -out=tfplan

# Only authorized users should inspect the saved plan
terraform show tfplan

# Apply the exact plan that was reviewed and approved
terraform apply tfplan
```

Pipelines must protect `tfplan` between jobs and delete artifacts per policy after completion. `terraform show` can expose sensitive data depending on the plan and invocation; avoid dumping full output to logs unnecessarily.

## 8. Access permissions and separation of duties

State often contains enough information to map out infrastructure and may hold credentials. Therefore, read access to state must be treated as a sensitive permission—not only apply access matters.

Separate roles:

| Role | Required permissions | Controls |
|---|---|---|
| Developer | Read code and propose changes; may run plan on permitted environments | No default read access to production state or production secrets |
| Reviewer | Inspect diffs, protected plans, and approve within scope | View only needed artifacts; avoid distributing plans containing secrets |
| CI plan job | Read state and query resources needed for planning | No apply permission if workflow supports separation |
| CI apply job | Read/write state and modify assigned resources | Protected environment, approvals, and short-lived credentials |
| State administrator | Manage backend, locks, backups, and recovery | Minimal personnel, full audit logging, controlled operations |

Separating state by environment reduces blast radius and limits who can read production data. However, if the same role has permission to read all buckets or state keys, splitting keys alone is insufficient. Audit actual backend permissions and pipeline identities.

## 9. Do not commit state, plans, or secrets to Git

Repositories should generally contain only IaC code, modules, non-sensitive sample variable files, policies, tests, and documentation. Generated Terraform files such as state, state backups, provider cache directories, and saved plans should not be committed.

Example `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
*.auto.tfvars
terraform.tfvars
```

Ignore rules should fit the repository. Some non-secret `.tfvars` files intentionally managed in Git may be committed; use template files like `terraform.tfvars.example` to show schema. `.terraform.lock.hcl` is usually committed to pin provider selections, as it is not state or a secret file under normal usage.

`.gitignore` only prevents untracked files from being added in normal circumstances. It does not remove files already committed, does not stop intentional force-adds, and does not scrub Git history. Use secret scanning and breach response workflows if secrets ever entered the repository.

## 10. Backup, recovery, and incident response for exposed state

State is vital to infrastructure management capability. When state is lost or corrupted, Terraform may lose accurate mappings between code and real infrastructure. Backups must therefore be protected and have a tested recovery workflow.

Good practices require:

- Enabling versioning or backups per backend capability.
- Encrypting backups and restricting read/restore permissions.
- Testing recoverability periodically via a controlled procedure.
- Recording timestamp, version, and operator during restoration.
- Never blindly restoring an old state if resources changed after the backup timestamp.
- Treating historical states, plans, and logs as sensitive data in retention policies.

If state or plan exposure is suspected:

1. **Restrict access:** revoke or temporarily disable affected identities and access paths; preserve audit logs for investigation.
2. **Identify potentially exposed data:** inspect involved resources, providers, outputs, and artifacts; avoid spreading state further during investigation.
3. **Rotate secrets:** revoke tokens, passwords, private keys, or credentials that may have appeared; issue new values and update workloads.
4. **Check for suspicious activity:** review audit logs of the backend, cloud APIs, secret manager, and pipelines.
5. **Handle copies:** identify state versions, backups, saved plans, logs, and artifacts to delete or expire per retention policy.
6. **Restore safe state:** if state was altered or corrupted, use backup/restore procedures or controlled state operations; do not hand-edit state JSON without understanding consequences.
7. **Review root cause:** adjust permissions, artifact lifetimes, logging, and pipelines to prevent recurrence.

Removing a value from current state does not automatically purge older versions, backups, or downloaded artifacts. If a secret was exposed, rotating or revoking the value is critical; cleaning up copies must align with retention policies and investigation needs.

## 11. State protection checklist

- [ ] Identified what sensitive data each resource/provider can write into state.
- [ ] Marked variables and outputs `sensitive` where appropriate to limit display.
- [ ] Not treating `sensitive` as encryption or removal from state.
- [ ] State stored in a backend with TLS, encryption at rest, authorization, and audit logging.
- [ ] State locking enabled if supported by the backend, with a lock-handling procedure.
- [ ] Versioning/backups protected with retention and tested recovery.
- [ ] State read permissions restricted like access to sensitive data.
- [ ] Saved plans, JSON outputs, and debug logs protected or not stored broadly.
- [ ] Secrets fetched from a secret manager; workloads use identities and short-lived credentials where possible.
- [ ] Evaluated whether data sources or resources persist secret values in state.
- [ ] State, plans, secrets, and sensitive variable files excluded from Git commits.
- [ ] Procedures in place for credential rotation and response to state/artifact exposure.

State enables IaC to manage resource lifecycles, yet it can also become a concentration point for sensitive data. Protecting state requires controlling what gets written, the backend, read/write access, plans, logs, backups, and historical copies. When secrets stay in a secret manager and are delivered to the right workloads only when needed—and state is guarded like a sensitive datastore—IaC workflows become both safer and easier to operate.
