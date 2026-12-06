# Identifying sensitive data that may be stored in state

## Objectives

Terraform state is critical data that Terraform uses to map resources in configuration to real-world resources. State also stores many attributes read or returned by providers after creating and updating resources. Some attributes may contain passwords, tokens, internal endpoints, certificates, identity details, or operational data that should not be exposed publicly. Therefore, operators must know what data can enter state, where state is stored, and which paths can leak its contents.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. In the `Terraform State` chapter, this lesson focuses on identifying sensitive data that may be stored in state and related copies, understanding the limits of `sensitive`, and selecting appropriate measures to minimize storage and protect state.

Upon completion, you can:

- Explain why Terraform state can contain sensitive data.
- Identify secrets in resource attributes, data sources, outputs, plans, and backups.
- Distinguish masking values in the CLI with `sensitive` from preventing values from being stored in state.
- Recognize commands and artifacts that can output sensitive data.
- Protect local state, remote backends, state versions, and saved plans.
- Reduce secret storage using ephemeral values and write-only arguments when supported by Terraform/providers.
- Handle incidents when secrets have appeared in state, logs, or repositories.

## What does Terraform state store?

Terraform state is a structured record of the objects a configuration manages. State typically contains:

- Resource addresses and mapping information to real-world resource IDs.
- Resource attributes stored or returned by providers, such as names, IDs, configurations, endpoints, and metadata.
- Values of root module outputs.
- Data read from data sources and stored along with status needed for subsequent runs.
- Auxiliary information such as state version, lineage, and serial.

Providers may return more attributes than what configuration authors write directly. Some attributes are marked sensitive in the provider's schema, yet still need to be stored for Terraform to manage or re-read resources. Consequently, state must be treated as data that can contain secrets, even when HCL files contain no hardcoded passwords.

For example, a database resource may receive a password from an input variable. The provider needs this value to create or update the database; depending on the schema and provider behavior, that value or corresponding data may be stored in state. Another resource may return a connection string or bootstrap token after creation. These values also need to be examined when evaluating state contents.

Not every input variable is automatically stored as an independent entry in state. Risk arises when values are used in resources/data sources/outputs or stored in saved plans and Terraform auxiliary data. Evaluate the data path from its source to stored components, rather than only looking for variables named `password`.

## Types of data to treat as sensitive

Common categories include:

| Category | Examples | Risk if exposed |
|---|---|---|
| Passwords and secrets | Database password, bootstrap password, API token | Unauthorized access to services or accounts |
| Cloud credentials | Access key, client secret, service principal secret | Compromised control over cloud resource operations |
| Keys and certificates | Private key, TLS private key, certificate bundle with key | Service spoofing, decryption, or unauthorized connections |
| Connection information | Connection string with user/password, URL containing token | Access to internal systems or databases |
| Bootstrap and recovery tokens | Join token, recovery code, initial admin token | Taking administrative control or joining system clusters |
| Internal data | Private IP, internal hostname, network configuration, policies | Exposing architecture and attack surface |
| Operational metadata | Username, account ID, bucket name, cluster name | Assisting reconnaissance or linking internal systems |

Not every ID or hostname is a secret to the same degree. However, they may be sensitive under organizational policy and when combined with other data. Classify them by the impact if unauthorized users can view or use that data.

## How does sensitive data enter state?

### Values passed into resources

A password variable can be passed directly into a resource attribute:

```hcl
variable "database_password" {
  description = "Database administrator password."
  type        = string
  sensitive   = true
}

resource "aws_db_instance" "primary" {
  identifier        = "orders-primary"
  engine            = "postgres"
  instance_class    = "db.t3.micro"
  allocated_storage = 20
  username          = "dbadmin"
  password          = var.database_password
}
```

`sensitive = true` helps Terraform mask the value in certain CLI outputs, but does not prevent the value from being sent to the provider or stored in state if the resource/provider needs to store it. The resource example above only illustrates the password path; a real-world database configuration also needs networking, encryption, backup, and appropriate security settings.

### Resources generating secrets

A resource may generate a password or token itself. For example, with the Random provider:

```hcl
resource "random_password" "database" {
  length           = 24
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

output "database_password" {
  value     = random_password.database.result
  sensitive = true
}
```

The output is marked sensitive to limit display in normal CLI output. However, the `random_password` resource must store the result to keep the password stable across plan/apply runs; therefore, the value remains in state. If someone with read access to state obtains its contents, they can retrieve the password.

### Data sources reading secrets or sensitive configuration

Data sources can read secrets from external systems, such as a secret manager or parameter store. Even though Terraform did not create the secret, the read data may be stored in state if the data source result is recorded. Read only the necessary fields, restrict read permissions, and consider how data is forwarded to resources or outputs.

### Outputs publishing values

Outputs can store values in state for parent modules or root module consumers to access. Marking `sensitive = true` masks the value in certain CLI commands, yet the output may still be stored in state. Do not create outputs for secrets merely for debugging convenience or data passing when less risky alternatives exist.

### Saved plans and auxiliary files

A saved plan stores data required for Terraform to apply the exact plan generated. Plans can contain input values, sensitive attributes, and data needed for the apply operation. State backups, backend-versioned state copies, debug logs, and CI/CD artifacts can also contain or expose similar data.

Therefore, protecting state while neglecting plan files, logs, or backups still leaves leakage paths open.

## `sensitive` masks display, does not prevent storage

Declaring a variable as sensitive:

```hcl
variable "api_token" {
  description = "Token used to configure the API integration."
  type        = string
  sensitive   = true
}
```

Or marking an output:

```hcl
output "service_token" {
  value       = some_resource.service.token
  description = "Service token."
  sensitive   = true
}
```

Terraform uses sensitive metadata to limit displaying the value in CLI output and regular plan/apply messages. Sensitivity also propagates through many expressions when sensitive values participate in computations.

However, remember:

- `sensitive = true` does not encrypt the value in state.
- It does not stop the provider from receiving the value to make API calls.
- It does not guarantee the value disappears from saved plans.
- It does not replace backend access permissions, storage encryption, or artifact controls.
- Anyone with read access to state or machine-readable data can obtain the sensitive value.

Do not use `nonsensitive()` just to make outputs easier to read or to bypass warnings. This function actively removes the sensitive marker from a value; if misused, secrets can appear in logs, plans, or display interfaces. Only declassify after confirming the value is no longer sensitive and there is a clear reason.

## Commands that can expose values

Several commands are designed to output state or outputs in machine-readable formats. They are useful for operations but can expose secrets in cleartext:

| Command | Data that may be output | Safe usage |
|---|---|---|
| `terraform state pull` | Entire current state in JSON format | Run only when truly needed; do not pipe to logs or shared folders |
| `terraform show -json` | State or plan in JSON format, including sensitive values | Handle as secret data; restrict permissions and retention |
| `terraform output -json` | Root module outputs in JSON format; sensitive values may be shown | Use only in controlled jobs and do not print the entire result |
| `terraform output -raw <name>` | Value of a single output, including sensitive outputs when requested this way | Do not use for debugging in public terminals/logs |
| `terraform plan -out=<file>` | Saved plan that may contain sensitive data | Protect the file like state and delete per retention policy |

For example, the following command creates a JSON state copy that may contain secrets:

```shell
terraform state pull > state-backup.json
```

Do not run this command in routine pipelines just for quick checks. If state backup or diagnostics are needed, use an approved backup procedure, store in an encrypted location, and restrict access permissions. Do not attach state JSON files to issues, chats, pull requests, or public artifacts.

`terraform state list` only lists resource addresses rather than dumping all attributes like `state pull`, yet resource names, environment names, and addresses can still be sensitive metadata under internal policy. Be mindful of log contents even with commands that appear to display only summary information.

## Protecting local state and remote backends

### Local state

When using the local backend, state typically resides in the `terraform.tfstate` file in the working directory. Terraform may also create backup copies when updating state. These files are usually plaintext JSON and should not be considered safe simply because they sit on a developer workstation.

Basic measures:

- Add `*.tfstate`, `*.tfstate.*`, and plan files to `.gitignore`.
- Restrict read permissions on the project directory and disk storing state.
- Do not sync state into personal cloud folders or uncontrolled shared locations.
- Do not send state files over email, chat, or tickets without access controls.
- Delete temporary copies according to retention policies once work is complete.

`.gitignore` only prevents Git from adding untracked files; it does not remove already-committed files from repository history. If state was ever committed, it must be handled as a sensitive data exposure incident.

### Remote backend

A remote backend centralizes state and typically provides access control, encryption, auditing, and locking depending on the platform. S3 backend example:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "application/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

The example uses native S3 state locking from Terraform 1.10 and later. The bucket, IAM policies, encryption, and lock file operation permissions must be configured according to backend requirements and the Terraform version in use. Do not put access keys or secrets in the backend block.

With a remote backend, you must:

- Enable encryption at rest and use TLS in transit.
- Scope IAM or equivalent permissions down to the exact bucket, key, workspace, and required operations.
- Use KMS or an appropriate key management mechanism if the organization requires encryption key control.
- Enable audit logs and monitor state access.
- Use state locking to prevent concurrent operations on the same state when supported by the backend.
- Protect version history, backups, and recovery copies with permissions equivalent to the current state.
- Separate state by environment and ownership scope to reduce the number of principals needing read access.

Encryption at rest does not replace access control. Users or roles with permission to decrypt and read the state object can still extract secrets. State locking protects write consistency, does not hide state contents, and does not replace authorization.

## Risks when sharing remote state

`terraform_remote_state` allows one configuration to read outputs from another root module's state. However, the backend permissions required to read remote state may grant access to read the entire state object, not only the outputs referenced by the consuming configuration.

For example:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "network/prod/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}
```

The consumer only needs `vpc_id`, but the credentials accessing state can read the state object containing many more attributes. When needing to share a few non-secret values, consider publishing them via Parameter Store, a service catalog, or a registry with narrower access controls. Do not put passwords, tokens, or private keys into outputs just so other modules can retrieve them.

## Reducing stored data with ephemeral values

Starting in Terraform 1.10, certain input variables can be declared as ephemeral so their values are not written to plan files or state. This approach suits data needed only during execution time, though Terraform restricts where ephemeral values can be used.

For example:

```hcl
variable "bootstrap_token" {
  description = "Temporary token used during bootstrap."
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

Ephemeral values can be used in permitted contexts, such as provider configurations or appropriate write-only arguments. They cannot be used arbitrarily in ordinary resource attributes if that value must be stored for Terraform to track state. Check the constraints of your Terraform version and usage context.

Ephemeral and sensitive solve two different goals:

| Mechanism | Goal | Prevents storing value? |
|---|---|---|
| `sensitive = true` | Mask value in certain CLI outputs | No, if the value is used in state/plan data that must be stored |
| `ephemeral = true` | Keep value within permitted execution scope without writing to state/plan | Yes, in supported ephemeral contexts |

## Write-only arguments of resources

Starting in Terraform 1.11, Terraform supports write-only arguments for resources when the provider declares the corresponding schema. A write-only attribute accepts a value to send to the API without requiring the provider to return or store that value in state the way ordinary attributes do.

Conceptual example:

```hcl
resource "example_service" "app" {
  name          = "orders-api"
  bootstrap_key = var.bootstrap_key
}
```

In this example, `bootstrap_key` is only an illustrative name for a write-only argument. Not every resource/provider supports write-only attributes; check the provider documentation and locked version before using. When supported by the provider, combine write-only arguments with ephemeral input variables to reduce the chance of secrets entering state and plans.

Write-only does not mean the secret has zero risk. The value still passes through the Terraform process, provider, and target API; it may appear in environment variables, debug logs, secret store systems, or the receiving service. Those components still need protection.

## Incident response when a secret is found in state

If a password, token, or private key is found stored in state, treat it as data that could potentially have been accessed by every principal with read access to state or its copies.

Handling procedure:

1. **Restrict access:** Identify the backend, object, workspace, state versions, backups, and roles with read access. Temporarily narrow permissions if needed.
2. **Assess scope:** Determine the type of secret, related resources, lifetime, and places where state/plans/logs may have been copied.
3. **Rotate or revoke:** Change passwords, revoke tokens, replace private keys/certificates, or revoke exposed credentials. Do not merely delete the string from the file and consider the incident closed.
4. **Fix the data path:** Update the configuration to reduce secret storage; consider ephemeral values and write-only arguments if supported.
5. **Handle copies:** Per retention policy, handle old state versions, backups, saved plans, artifacts, and logs. Old copies may still contain the old values.
6. **Verify:** Generate a new plan, confirm the old credential is no longer in use, and record updated access permissions.
7. **Document the incident:** Record details needed for audit without copying the secret into tickets or reports.

Do not directly edit state JSON with an editor to remove a sensitive field. State has its own structure and metadata; manual edits can break mappings or cause Terraform to misinterpret resources. Use supported state operation procedures and coordinate with the backend owner.

If a secret was committed to Git, adding `.gitignore` does not remove contents from commit history or others' clones. Prioritize revoking/rotating the secret immediately, then clean repository history and copies following security procedures.

## Checklist for protecting sensitive data

- [ ] Identify which resources, data sources, and outputs may contain secrets.
- [ ] Check provider schemas to see which attributes are marked sensitive or write-only.
- [ ] Mark inputs/outputs sensitive to reduce accidental display.
- [ ] Do not create secret outputs unless clearly required.
- [ ] Prefer secret managers/workload identity over hardcoded secrets.
- [ ] Use ephemeral variables and write-only arguments when supported by version/provider and appropriate for context.
- [ ] Protect local state, remote state, state backups, and state versions.
- [ ] Enable encryption, access control, auditing, and locking appropriate for the backend.
- [ ] Restrict backend read permissions; remote state consumers should only have necessary permissions.
- [ ] Do not leave state, plans, or JSON outputs in Git, logs, or public artifacts.
- [ ] Limit permissions and retention periods of saved plans and CI artifacts.
- [ ] Maintain a procedure to rotate/revoke credentials when a secret is found exposed.

## Common errors and solutions

| Symptom | Common cause | Solution |
|---|---|---|
| Secret exposed despite variable having `sensitive = true` | Sensitive only masks display; value is still stored when required by resource/provider | Protect state/plans and consider ephemeral or write-only if supported |
| `terraform output` shows masked values but JSON has cleartext | JSON output is machine-readable and may include sensitive values | Do not write JSON output to logs; restrict permissions and treat as secrets |
| Remote state consumer can read more data than expected | Backend permissions allow reading the entire state object | Use a narrower value-sharing channel or separate states and access permissions |
| Secret still remains after password rotation | Old state versions, backups, plan artifacts, or logs still hold the value | Address all copies per retention and access policy; verify rotation/revocation |
| `.gitignore` exists but state is still in Git | File was previously tracked or committed | Remove from tracking/history per procedure and rotate exposed secrets |
| Cannot use ephemeral variable in a resource attribute | That context requires the value to be stored in state | Use a write-only argument if provider supports it or redesign the secret flow |
| State locking is enabled but unrelated users still read state | Locking controls concurrent writes, not read permissions | Fix IAM/backend access policies and audit access permissions |

## Self-check questions

1. Why can Terraform state contain passwords even when passwords are not written directly in `.tf` files?
2. How does `sensitive = true` differ from `ephemeral = true`?
3. Why must saved plans and state backups also be protected like the primary state?
4. Which commands can output sensitive values in JSON or raw text?
5. Why can `terraform_remote_state` broaden read permissions beyond the outputs a consumer uses?
6. When a secret has appeared in state or Git history, why is rotating/revoking more important than just deleting the file?
7. What conditions from Terraform and providers does a write-only argument require to reduce secret storage?

You have completed this lesson when you can trace the path of a secret from input or provider to resources, outputs, plans, and state; accurately explain the limits of `sensitive`; and propose ways to protect the backend and related copies.

In the Terraform module, state is operational data that can contain credentials and internal configurations. Assume by default that state, backups, and saved plans require protection; minimize stored sensitive data when appropriate mechanisms exist; and maintain rotation/revocation procedures to handle exposed secrets.
