# Distinguishing Sensitive Marking from Encryption or Secret Protection

In Infrastructure as Code (IaC), configurations often contain values that must not appear publicly: database passwords, tokens, private keys, connection strings, or internal identifiers. Many tools let you mark a variable or output as sensitive to restrict displaying the value in standard UIs and logs. However, marking a value as sensitive does not automatically encrypt data, restrict all read permissions, or manage a secret's lifecycle.

This is a critical distinction when organizing IaC inputs and outputs. A value hidden on screen can still be stored in state, plan files, tool logs, or the CI system. To truly protect secrets, teams must combine data classification, access control, encryption, appropriate storage, and processes for provisioning, rotating, and revoking secrets.

In the DEVOPS_IAC_FUNDAMENTALS module, understanding this boundary helps manage inputs and outputs safely, protect state and plans, and design auditable CI/CD pipelines without leaking credentials.

## 1. What does marking sensitive mean?

Marking sensitive tells the tool that a value should be treated as sensitive data when displayed. For example, Terraform allows marking input variables and outputs with sensitive = true.

~~~hcl
variable "database_password" {
  description = "Password for the application account"
  type        = string
  sensitive   = true
}

resource "example_database_user" "application" {
  username = "application"
  password = var.database_password
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
~~~

This declaration causes Terraform to redact the value in certain standard CLI outputs and signals that the data requires protection when displayed. It helps lower the risk of accidentally exposing secrets when operators read plan or apply output.

However, sensitive is primarily a classification label and display rule. It does not turn a password string into ciphertext, does not generate an encryption key, does not restrict who can read state, and does not stop other programs from retrieving the value.

Therefore, separate two questions:

- **Should this value be displayed?** Marking sensitive masks the value in supported tool outputs.
- **Who can obtain the value, and how is the data protected at rest and in transit?** Answering this requires encryption, access control, secrets management, and storage system controls.

## 2. Four commonly confused mechanisms

| Mechanism | Purpose | What the mechanism does not guarantee on its own |
| --- | --- | --- |
| Sensitive marking or masking | Restricts displaying values in supported CLIs, UIs, or logs | Does not encrypt data and does not replace access control |
| Encryption | Protects confidentiality when data is stored or transmitted | Does not stop authorized users with valid keys from reading the data |
| Access control | Restricts which identities can read, write, or use data | Does not protect data if copied to an uncontrolled location |
| Secrets management | Stores, provisions, rotates, revokes, and audits secret usage | Does not automatically prevent applications or pipelines from logging secrets |

These mechanisms complement one another. A well-protected secret typically resides in an appropriate system, is encrypted at rest and in transit, is issued only to necessary identities, and is masked when displayed.

### 2.1. Masking is not encryption

Masking replaces the real value with asterisks or placeholder text in display output. For instance, a UI may show ******** instead of a password. The original value still exists wherever the tool stores or uses it.

Anyone with access to state, plan files, or the original data source may still retrieve the real value. Seeing asterisks on screen does not prove that data is encrypted.

### 2.2. Encryption does not replace access control

Encryption transforms data into a form that cannot be read directly without the appropriate key. When a system or user has permission to decrypt, the data returns to plaintext.

If a pipeline has both state read permission and permission to use the decryption key, that pipeline can still extract the secret. Therefore, encryption must be paired with authorization, identity controls, key management, and access logging.

### 2.3. Hashing serves a different purpose

Hashing produces a one-way digest, typically used to verify data integrity or store passwords in authentication systems. Hashing is not encryption: hashed data cannot be decrypted back to the original value.

An application that must send a password or token to a target service usually needs the original secret, so it requires a suitable storage and provisioning mechanism. You cannot replace a connection password with a hash and expect the target service to authenticate as before, unless the protocol is explicitly designed for that mechanism.

## 3. Sensitive values can still reside in state and plans

This is a key limitation to understand when using Terraform. Marking a variable or output as sensitive does not mean Terraform strips the value from its managed data.

### 3.1. State can hold values in readable form

State stores the mapping between configuration and live resources, along with attributes tracked by providers. If a sensitive attribute is passed to a resource and the provider records that attribute in state, the value can appear in state in plaintext.

This means:

- Local state files can contain passwords, tokens, or sensitive data.
- Remote backends can store state along with those values.
- State backups can also contain the same values.
- Anyone with read permission on state can obtain sensitive information, depending on what the provider stores.

Marking sensitive = true limits display output, but does not eliminate storage risk. Treat state as sensitive data even when CLI screens hide values.

### 3.2. Plan files must also be protected

A plan saved for review or handed off from a check step to an apply step can contain configuration data, including sensitive values. A plan file should never be treated as an ordinary artifact suitable for broad sharing.

If a pipeline generates a plan file, you should:

- Restrict read and download permissions on the artifact.
- Set appropriate retention periods.
- Never place plans in source code repositories or public shares.
- Protect storage with encryption and access policies.
- Never print plan contents or sensitive data into uncontrolled logs.

### 3.3. Machine-readable outputs can reveal values

Some structured export commands or tool APIs return actual values for automated programs, even when standard CLI output masks them. For example, JSON outputs intended for machine processing can contain sensitive content.

Accordingly, do not send raw terraform output -json, terraform show -json, or state contents directly to logs, dashboards, or analytics systems without assessing how they handle sensitive data. If an automated step needs a value, restrict permissions, usage scope, and where results are stored.

## 4. Encrypting data at rest and in transit

Encryption must cover both where data is stored and communication paths between components.

### 4.1. Encryption at rest

Encryption at rest protects data on disks, object storage, databases, or state backends. For IaC, areas to examine include:

- Remote state backends.
- State and plan backups.
- CI/CD artifacts containing configurations or deployment results.
- Temporary config files, caches, and runner working directories.
- Log and audit data stores.

Remote backends may support server-side encryption and integration with key management services such as KMS. Verify actual encryption settings, coverage for backups, and key usage permissions. When using local state, do not assume a file is encrypted just because the operating system or disk has another protection mechanism; evaluate device policies, disk encryption, and access controls.

### 4.2. Encryption in transit

When IaC tools communicate with backends, secret managers, or provider APIs, connections must be protected with TLS and proper certificate verification.

Encryption in transit mitigates eavesdropping or tampering over the network. However, TLS does not protect data once it is written to logs, state, plans, or temporary files at an endpoint. Every storage point still needs its own protection.

### 4.3. Encryption key management

Encryption keys must be protected and authorized as critical assets. Teams must determine:

- Which identities are permitted to use keys to encrypt or decrypt?
- Who manages the keys and in which system?
- Is key usage logged and alerted on?
- What are the procedures for key rotation, disabling, and recovery?
- Can backups still be decrypted if an old key is revoked?

If decryption keys are granted too broadly, encryption may only protect data against outsiders lacking system access rather than users who can read the backend and use the key.

## 5. Managing secrets with a secret manager

A secret manager is a dedicated system for storing, issuing, and managing credentials such as passwords, tokens, private keys, and certificates. Instead of hardcoding secrets into IaC code or variable files, pipelines or workloads can fetch secrets when needed using an assigned identity.

A reference flow:

~~~mermaid
flowchart TD
    A["Pipeline or workload identity"] --> B["Authenticate with secret manager"]
    B --> C{"Authorized to retrieve secret?"}
    C -->|No| D["Deny and log event"]
    C -->|Yes| E["Issue secret within required scope"]
    E --> F["Application or provider uses secret"]
    F --> G["Do not write secret to logs"]
    G --> H["Revoke or expire per policy"]
~~~

Secret managers typically provide capabilities such as:

- Centralized secret storage and access control.
- Data encryption and key management.
- Logging identity, timestamp, and access activity.
- Secret rotation and version management.
- Issuing short-lived or dynamic credentials when supported by the system.
- Revoking secrets when no longer needed or upon suspected exposure.

Using a secret manager does not make everything secure automatically. If a pipeline fetches a secret and then prints it to logs, writes it to an artifact, or stores it in state, the secret can still leak. Design the entire data path from retrieval to usage and clear temporary data once no longer needed.

## 6. Passing sensitive inputs into IaC

### 6.1. Never commit secrets to source code

Never put passwords, tokens, or private keys directly in .tf files, committed .tfvars files, scripts, or example configurations. Source repositories keep commit history; deleting a value in a new commit does not erase it from earlier history.

If a secret has been committed, treat it as compromised: revoke or rotate the secret, assess blast radius, and clean repository history according to the organization's security process. Merely deleting the line from the current file is not enough.

### 6.2. Environment variables are not a secret store

Terraform supports passing input variables via environment variables prefixed with TF_VAR_. While convenient for CI workflows, environment variables do not encrypt values and can leak via runner configs, child processes, diagnostic dumps, or scripts that print environment variables to logs.

If using environment variables, restrict job identity and scope, protect logs, avoid enabling unnecessary debug modes, and never pass secrets via command-line arguments that may appear in shell history or process lists.

### 6.3. Fetching secrets directly from a secret management system

Another option is using provider integrations or platform authentication mechanisms to retrieve secrets. Note that if a secret is placed into a resource attribute managed by Terraform and the provider persists that attribute in state, the value can still appear in state.

Therefore, fetching secrets from a secret manager solves secret sourcing and lifecycle management, but does not by itself decide whether a secret is written into state. Check provider behavior, resource attributes, and tool capabilities.

### 6.4. Ephemeral values and usage limits

Some Terraform versions support ephemeral inputs or ephemeral resources in permitted contexts. Ephemeral values are designed not to be persisted into state or plans according to the feature's rules. However, not every variable or resource attribute supports ephemeral values; availability depends on the Terraform version and reference context.

Do not assume that marking sensitive makes a value ephemeral. Sensitive controls display; ephemeral controls persistence in supported contexts. Consult the documentation for your specific version and verify whether the provider supports that data flow.

## 7. Protecting outputs and logs

Outputs can be consumed by other modules, pipelines, or operators. Before exporting a value, confirm whether it is genuinely required in the next step.

Example:

~~~hcl
output "database_endpoint" {
  description = "Endpoint for application connections"
  value       = example_database.main.endpoint
}

output "database_password" {
  description = "Application account password"
  value       = var.database_password
  sensitive   = true
}
~~~

An endpoint may be routine configuration data depending on architecture; a password must be protected. Even if an output is marked sensitive, if callers do not require it, the safer choice is not to export the password as an output at all. Let the application fetch the secret directly from the secret manager using its own identity.

In CI/CD, treat logs as a potential data leak vector. Common leak sources include:

- Printing all environment variables or configurations while debugging.
- Enabling trace mode that exposes commands containing secrets.
- Printing API response bodies or Terraform JSON data.
- Saving plan files, state, .tfvars files, or outputs into broadly accessible artifacts.
- Writing secrets into error messages, exceptions, crash dumps, or telemetry.
- Sharing logs with external systems without data-filtering policies.

CI masking can redact certain registered values, yet cannot guarantee catching every encoding, substring, or transformation of a secret. Do not rely solely on the CI platform's masking feature.

## 8. Access permissions and secret lifecycle

A secret should only be issued to the identity that needs it, with minimal scope and duration.

Key principles:

- **Least privilege:** pipelines should only read secrets needed for the job; workloads should only read secrets belonging to their service.
- **Identities over long-lived secrets:** prefer workload identities, roles, or short-lived credentials when the platform supports them.
- **Environment isolation:** staging and production secrets must have separate access boundaries.
- **Rotation:** change passwords, tokens, and keys on a schedule or upon incident; update consumers cleanly without disruption.
- **Revocation:** disable secrets when no longer needed, when personnel or workload permissions change, or when compromise is suspected.
- **Auditing:** record which user or workload accessed a secret, when, and from where.
- **Avoid duplication:** do not copy secrets across multiple config files, CI variables, and stores when they can be fetched from one authoritative source.

Secret rotation must be coordinated with applications. Rotating a password on the target service before the application receives the new value can break connections. You can maintain two active versions during a transition window if the service supports it, then revoke the old version.

## 9. Workflow for handling a secret in CI/CD

Suppose a pipeline needs to create an application account in a database and configure a service to connect.

1. The pipeline authenticates using a workload identity or federated CI identity.
2. That identity is only permitted to retrieve secrets or generate credentials within the corresponding environment scope.
3. The secret manager issues the required value; the pipeline never writes it to logs or artifacts.
4. IaC receives the input using a mechanism suited to the tool and provider. The team checks whether the resource attribute causes the secret to be written into state or plans.
5. If the tool must store a sensitive attribute in state, the state backend must be protected with encryption, least-privilege access, locking, and controlled backups.
6. The application fetches the secret directly from the secret manager if the architecture allows, avoiding exporting secrets through Terraform outputs.
7. The pipeline runs connectivity tests without printing connection strings or credentials.
8. Secrets are rotated or revoked according to their lifecycle; access logs are retained for auditing.

This workflow must be tested for both success and failure paths. For example, when the secret manager denies access, the pipeline must fail safely without printing input values or sensitive responses.

## 10. Analysis of common scenarios

| Scenario | Why marking sensitive is not enough | Additional controls needed |
| --- | --- | --- |
| Password marked sensitive but stored in local state | State file can still hold plaintext values on disk or in backups | Proper backend, disk or backend encryption, access control, and secure backups |
| Plan saved as an artifact downloadable by all project members | Plan can hold sensitive data even though CLI masked display | Restrict download permissions, retention, encryption, and sharing controls |
| CI reads secret from environment variable and enables debug | Scripts or traces may print values to logs | Disable unnecessary tracing, limit job permissions, filter logs, and use secure secret delivery |
| Password output marked sensitive | Tool may return real values via machine-readable interfaces or state | Avoid exporting secrets if unneeded; let consumers fetch from secret manager |
| Secret manager issues token but app logs it | Secure sourcing does not control how consumers handle data | Implement log redaction, testing, and short token lifetimes |
| Encrypted backend where many users hold read and decrypt access | Authorized users can still read plaintext data | Least privilege, separation of duties, auditing, and key controls |

## 11. Pre-deployment review checklist

- Have all variables and outputs containing sensitive data been identified?
- Which values genuinely need to be exported as outputs and which can be fetched directly from a secret manager?
- Has sensitive marking been applied to outputs that require display redaction?
- Could state, plans, backups, or artifacts contain secrets?
- Does the state backend have proper encryption, locking, backups, and access controls?
- Do connections to backends, secret managers, and APIs use TLS with certificate verification?
- Do pipeline and workload identities follow least privilege and per-environment scoping?
- Could logs, traces, JSON outputs, or error messages expose data?
- Do secrets have rotation, revocation, and auditing procedures?
- If the secret manager or backend denies access, does the pipeline fail safely?

## Conclusion

Marking sensitive limits data display in supported tool outputs. Encryption protects data at rest or in transit; access control restricts which identities can read and use it; secret managers handle storing, issuing, rotating, and revoking secrets. Each mechanism solves a different piece of the problem.

In IaC, sensitive values can still appear in state, plans, machine-readable outputs, and logs if workflows are left unprotected. Therefore, minimize where secrets flow, avoid exporting unnecessary secrets, protect backends and artifacts, enforce least privilege, manage keys properly, and verify how pipelines handle data. When these control layers work together, IaC inputs and outputs can be operated securely and audited clearly.
