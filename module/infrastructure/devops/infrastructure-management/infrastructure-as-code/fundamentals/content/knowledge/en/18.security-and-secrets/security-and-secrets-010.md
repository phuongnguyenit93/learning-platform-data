# Rotating, Revoking Credentials, and Handling Exposed Secrets

Infrastructure as Code (IaC) often creates and configures resources that rely on credentials: database passwords, API tokens, cloud access keys, SSH keys, TLS certificates, and encryption keys. These values allow an identity or service to perform authorized actions. If exposed, credentials can become a direct path into infrastructure and data.

Secret management therefore does not end at storing values in a secret manager. Teams must know which secrets exist, which systems use them, who owns them, when to rotate them, how to revoke them in emergencies, and how to verify old values are no longer accepted. When a secret is exposed, treat it as a security incident: contain usability, replace credentials, update consumers, investigate impact scope, and prevent recurrence.

This lesson distinguishes rotation, replacement, and revocation, guides controlled rotation workflows, and explains coordination across secret managers, IaC, CI/CD, and applications.

## 1. What Are Credentials and Secrets?

A **secret** is data requiring protection because anyone holding it can use it to authenticate, authorize, decrypt, or sign data. A **credential** is authentication material used to prove identity or access rights. In operations, the two concepts often overlap.

Common types include:

- **Passwords:** authenticate users, service accounts, or databases.
- **API tokens:** allow applications to call APIs within granted permission scopes.
- **Cloud access keys:** authenticate workloads or users to cloud accounts.
- **SSH private keys:** authenticate connections to servers or administrative systems.
- **TLS certificates and private keys:** authenticate endpoints and establish protected transport channels.
- **Signing keys:** sign artifacts, tokens, or messages so recipients can verify origin and integrity.
- **Encryption keys:** encrypt or decrypt data.
- **Connection strings:** may contain hostnames, usernames, passwords, or tokens for service connections.

Not every piece of configuration data is a secret. Resource names, regions, or public endpoints may not require protection like passwords. However, a connection string can contain both routing details and credentials, so classify based on actual contents.

## 2. Lifecycle of a Secret

A secret has a lifecycle from creation until it is no longer used and is safely revoked or destroyed.

~~~mermaid
flowchart TD
    A["Identify need and owner"] --> B["Generate credential"]
    B --> C["Store in secret manager"]
    C --> D["Grant to workload with least privilege"]
    D --> E["Monitor usage and expiration"]
    E --> F{"Rotation due or exposure suspected?"}
    F -- "Scheduled rotation" --> G["Generate new value and transition consumers"]
    F -- "Exposed / suspected exposure" --> H["Contain and emergency revoke"]
    G --> I["Verify consumers use new value"]
    H --> J["Issue replacement credential and investigate"]
    I --> K["Revoke old value"]
    J --> K
    K --> L["Log audit and update inventory"]
~~~

Each secret needs minimum management metadata:

| Attribute | Meaning |
|---|---|
| Secret identifier | Name or identifier in the secret manager |
| Owner | Responsible team |
| Purpose | Service or function using it |
| Consumers | Dependent applications, pipelines, or users |
| Scope | Account, API, database, or resources accessed |
| Created / last rotated | Creation and most recent rotation timestamps |
| Expiry / rotation policy | Validity limit or rotation rules |
| Access policy | Which identities may read, update, or revoke |
| Incident procedure | How to disable and re-issue during an incident |

Without knowing where a secret is used, rotation can disrupt services or leave behind a consumer still using old credentials. Inventory and dependency tracking form the foundation for controlled replacement.

## 3. Distinguishing Rotation, Replacement, and Revocation

Three operations are often mentioned together yet serve different purposes.

**Rotation** is the planned process of replacing the current value with a new value, transitioning consumers to the new value, and revoking the old value. Rotation can occur periodically or following a risk event.

**Replacement** is issuing a new credential or key to take the place of an old credential. Replacement is part of rotation, but can also occur when switching providers, changing algorithms, altering workload identities, or restructuring permissions.

**Revocation** is rendering an old credential unacceptable. It can be performed by deactivating keys, deleting tokens, disabling users, revoking certificates, or removing access permissions. Revocation is required when a secret is exposed or no longer authorized.

| Operation | Core Question | Example |
|---|---|---|
| Rotation | How do we safely transition consumers to a new value? | Scheduled database password change |
| Replacement | Which new credential takes over the old role? | Creating a new API key or issuing a new certificate |
| Revocation | How do we invalidate the old value? | Disabling an exposed access key |
| Expiration | When does a credential expire automatically? | Short-lived tokens |
| Deletion | When do we delete unneeded records or material? | Removing secret versions per retention after confirming non-use |

Deleting a secret from an admin UI or repository does not mean the credential is revoked. If the token remains valid in the issuing system, anyone holding the token can still use it.

## 4. Designing Rotation to Minimize Disruption

Rotation must account for how the target service authenticates credentials. Some systems allow multiple credentials to remain valid simultaneously for a window; others allow only one active password. Implementation must match the capabilities of the target system.

An overlapping rotation workflow typically includes:

1. Create a new credential in the issuing system.
2. Store the new value in the secret manager under a new version.
3. Allow both old and new credentials to operate during the transition window if supported.
4. Update consumers to fetch or use the new version.
5. Roll out across consumers sequentially and verify connectivity.
6. Inspect authentication logs to confirm no consumers still use the old credential.
7. Revoke the old credential.
8. Verify the old credential is rejected and the service remains operational.
9. Record timestamp, owner, version, and outcome.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant P as Provider / Identity System
    participant S as Secret Manager
    participant A as Application
    O->>P: Create new credential
    P-->>O: Return new credential
    O->>S: Store new version
    O->>A: Switch consumer to new version
    A->>P: Authenticate with new credential
    P-->>A: Authentication succeeds
    O->>P: Revoke old credential
    A->>P: Verify continued operation
~~~

Not every system supports two credentials concurrently. If only one credential is valid at a time, plan a maintenance window, fast cutover mechanism, or create a second service identity to execute the cutover.

### Example: Database Password Rotation

Some databases allow only one active password per user. Changing the password immediately can break un-updated applications. Two database users with equivalent permissions can be used during the transition:

- Create a new user with the minimum required permissions.
- Store the new credential in the secret manager.
- Update a subset of application instances to use the new user.
- Verify connection pools and queries function properly.
- Transition all remaining instances.
- Confirm no connections remain from the old user.
- Disable the old user and delete it per policy.

Both users must have equivalent permissions strictly matching application needs; never grant broad administrative privileges merely for rotation convenience. Check open transactions, connection pools, background jobs, and non-primary application consumers.

## 5. When Is Scheduled vs. Emergency Rotation Needed?

Scheduled rotation reduces the window during which an undetected copied credential can be abused. However, setting schedules too aggressively can increase operational errors if consumers do not support automated refreshes.

Rotation policies should be based on:

- Sensitivity of data accessed.
- Permissions and impact scope of the credential.
- Lifetimes supported by the issuing system.
- Availability of short-lived credentials.
- Ability to update consumers automatically.
- Regulatory, contractual, or internal policy requirements.
- Ability to detect anomalous usage and revoke quickly.

Emergency rotation must be triggered when:

- A secret appears in repositories, logs, tickets, or unprotected artifacts.
- Credentials were shared with the wrong person or sent over insecure channels.
- Signs of anomalous logins, API calls, or access appear.
- A pipeline host or secret-storing endpoint is compromised.
- Personnel or workloads are no longer authorized to use the credential.
- A vendor announces credential or algorithmic risk.

Do not wait for the next scheduled rotation if there is evidence or reasonable suspicion that a secret was exposed. An exposed credential must be treated as potentially copied.

## 6. Handling Exposed Secrets

When a secret leak is detected, the first priority is limiting usability of the credential. Removing the line containing the secret from a file or closing an issue does not invalidate the credential.

Response procedure:

### Step 1: Declare and Classify the Incident

- Open an incident or security ticket per procedure.
- Identify secret type, issuing system, owner, and permission level.
- Record where the secret appeared and the window during which it could have been accessed.
- Determine whether the secret could have been downloaded, forked, cached, or copied.
- Never paste the secret value back into tickets or messages for illustration.

### Step 2: Contain and Revoke

- Disable or revoke the exposed credential if it can be done safely.
- Block suspicious identities or sessions.
- Restrict permissions of related workloads or accounts.
- For keys capable of issuing other credentials, inspect and revoke derived credentials.
- If the service must stay online, issue a new credential via a trusted channel and switch consumers per emergency runbook.

When a credential holds very broad permissions, early revocation is often more important than waiting for a complete investigation. However, coordinate with service owners to avoid causing a worse outage. If the system permits, issue a new credential and cut over rapidly before disabling the old value; if immediate abuse risk exists, prioritize blocking access and recovering per the incident plan.

### Step 3: Determine Impact Scope

Inspect:

- API audit logs, identity logs, and access logs.
- Accounts, resources, and data accessible to the credential.
- Last usage timestamps and unusual source addresses.
- Other secrets stored nearby or accessible from the same workload.
- CI logs, build artifacts, Terraform plans/state, caches, images, and backups.
- Repository forks, pull requests, commit history, and mirrors.

Do not conclude a credential went unused simply because no event appears in one log. Logs may be incomplete, past retention, or fail to cover every API.

### Step 4: Issue New Credentials and Update Consumers

- Generate a new credential from a trusted issuing system.
- Store it using the secret manager.
- Update authorized workloads, pipelines, and users.
- Verify new permissions are scoped strictly to required tasks.
- Test applications, connections, and background jobs.
- Revoke all still-valid old credentials.

### Step 5: Remediate Leak Traces and Root Cause

- Remove secrets from files, logs, or artifacts per policy.
- If the secret resides in Git history, remediate history per repository procedures while keeping the exposed credential revoked.
- Scrub or restrict access to artifacts, caches, state versions, and backups where possible.
- Investigate how the secret entered the pipeline and why it was written out.
- Add secret scanning, least privilege, shorter lifetimes, and alerting.
- Record evidence, decisions, revocation timestamps, and post-incident lessons.

Rewriting Git history can reduce the chance of users accidentally seeing the secret in new history, yet it cannot recall existing clones or forks. Rotation/revocation is what invalidates the credential.

## 7. Managing Secrets in IaC and Terraform State

A key principle is that IaC code should describe how workloads receive secrets and secret access permissions, rather than containing raw secret values directly.

### Avoid Hardcoding Secrets

Never place passwords, tokens, or private keys directly in:

- Committed Terraform files.
- Variable `default` values.
- `.tfvars` files inside repositories.
- Outputs used for debugging.
- Shell commands or scripts recorded in logs.
- Dockerfiles, container images, or build artifacts.
- PR descriptions, issues, chat, or unprotected operational docs.

Environment variables or CI secret stores reduce accidental commit risk, yet are not automatically foolproof. Values can still appear in process environments, debug outputs, crash dumps, or logs if scripts print the entire environment.

### `sensitive` Does Not Mean Unstored

In Terraform, declaring variables or outputs as `sensitive` masks values in certain CLI outputs and interfaces. It does not guarantee values are omitted from state or saved plans.

Example:

~~~hcl
variable "database_password" {
  type      = string
  sensitive = true
}
~~~

The `sensitive` attribute helps reduce accidental display, yet teams must still protect the state backend, plan files, state backups, and read permissions. If a provider requires the secret value to create a resource, that value may be stored in state depending on the resource and provider.

Required safeguards:

- Use a remote backend supporting encryption at rest and in transit.
- Restrict state read permissions under least privilege.
- Enable versioning and enforce appropriate retention.
- Never put state files or saved plans into repositories/public artifacts.
- Protect logs and limit retention periods.
- Evaluate write-only or ephemeral inputs if Terraform and provider versions properly support the use case.
- Check provider documentation to understand whether secrets are written to state.

### Prefer Secret References Over Passing Values Through IaC

A commonly suitable pattern has IaC create the secret container, policies, and access permissions while workloads fetch values at runtime from the secret manager using their own identities.

Illustrative example:

~~~hcl
resource "aws_secretsmanager_secret" "database" {
  name = "production/orders/database"
}

resource "aws_iam_role_policy" "app_read_database_secret" {
  name = "read-orders-database-secret"
  role = aws_iam_role.application.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = aws_secretsmanager_secret.database.arn
    }]
  })
}
~~~

This example creates secret metadata and read permissions for the role. The secret value is generated, stored, and rotated through a dedicated secret manager workflow. The application uses its role or workload identity to read the secret at runtime. Add KMS decrypt permissions if the secret is encrypted with a key requiring separate authorization.

Never grant an application role permission to read every secret in an account. Scope by secret ARN, environment, and required function.

## 8. Granting Access Using Workload Identity and Short-Lived Credentials

Static credentials can persist long-term and are easy to copy. Where supported by the platform, use workload identities or federation mechanisms to issue short-lived credentials.

Examples:

- CI runners receive OIDC tokens to assume roles in the cloud.
- Pods in Kubernetes use service accounts linked to cloud identities.
- Virtual machines use managed identities or instance profiles.
- Applications obtain short-lived access tokens from an identity provider.

Benefits:

- Eliminates storing long-lived access keys in repositories or CI variables.
- Credentials have short lifetimes and expire automatically.
- Permissions can bind to repositories, branches, environments, or workload identities.
- Trust policies can be revoked or constrained without swapping a static key in multiple places.

Constrain issuer, audience, subject, and trust conditions. If a trust policy permits any repository or any branch, federation can still create overly broad access. Short-lived tokens must also be protected while valid.

## 9. Rotating API Keys and Cloud Access Keys

For API keys or cloud access keys, determine whether the system supports multiple active keys for the same identity.

A common workflow:

1. Create a second key while the current key remains active.
2. Store the new key in the secret manager.
3. Update consumers individually and deploy in batches.
4. Observe logs to confirm requests are using the new key.
5. Check legacy consumers, cron jobs, runners, and infrequently run scripts.
6. Deactivate the old key.
7. Monitor authentication errors after deactivation.
8. Delete the old key after a verification period if the system has a distinct deactivated state.

For cloud access keys, prefer migrating to workload identity or role assumption rather than continuing to rotate long-lived keys. When a key is exposed, inspect both actions the key performed and resources it may have created.

Do not swap keys solely in the main pipeline. A credential may be used across multiple repositories, runners, laptops, operational scripts, or integrated systems. Consumer inventories must cover all of these locations.

## 10. Rotating TLS Certificates and Signing Keys

Certificates and cryptographic keys follow different procedures than passwords.

### TLS Certificates

A certificate rotation typically involves:

1. Generate a new private key in an appropriate key-protection system.
2. Create a CSR and request a new certificate from the CA.
3. Update trust chains if the CA or intermediate changed.
4. Install the new certificate on endpoints or secret stores.
5. Roll out gradually and verify TLS handshakes, hostnames, chains, and expiration dates.
6. Confirm older clients still trust the chain during the transition window.
7. Revoke the old certificate if necessary and delete the old private key per policy.

When changing CAs or trust bundles, an overlapping trust period may be needed: deploy the new client trust bundle first, then swap server certificates. Removing the old CA too early can break un-updated clients.

### Signing Keys

Signing keys create signatures for tokens, artifacts, or messages. During rotation, systems generally must publish the new public key before signing with the corresponding private key. Consumers must trust both old and new public keys while old tokens or artifacts remain valid.

Once verification windows for old data expire and all consumers have transitioned, the old public key can be removed per policy. Old private keys must be protected or destroyed securely per audit requirements.

## 11. Rotating Encryption Keys

Encryption keys must be distinguished by role:

- **Key Encryption Key (KEK):** key used to encrypt or wrap data keys.
- **Data Encryption Key (DEK):** key used directly to encrypt data.
- **Master key or KMS key:** root key managed by a service, potentially participating in DEK protection mechanisms.

Rotating a KMS key does not necessarily mean all previously encrypted data is immediately re-encrypted with new key material. Some services support automatic key material rotation for new encryptions while still allowing decryption of older data with the appropriate key. With envelope encryption, DEKs may need rewrapping or data re-encryption depending on design.

Before disabling or deleting an old key, determine:

- What data is still encrypted with that key?
- Do backups, snapshots, and archives need the old key to decrypt?
- Are any consumers or regions un-updated?
- Is there a rewrap/re-encryption and decryption verification workflow?
- Does data retention exceed key lifecycles?

Losing a key can render data permanently undecryptable. Never delete or disable a key simply because the key was swapped in IaC configuration; verify all data and backups depending on the key first.

## 12. Managing Secrets in CI/CD

Pipelines often have access to repositories, cloud APIs, registries, and deployment environments. If a secret is printed to logs or stored in artifacts, anyone with build read access can use that credential.

Recommended practices:

- Prefer OIDC or workload identity over long-lived access keys.
- Fetch secrets from a secret manager at the moment needed.
- Grant secrets by environment and job; never share by default across all workflows.
- Restrict permission to run secret-bearing jobs to trusted branches or workflows.
- Never print environment variables or secret contents for debugging.
- Disable shell tracing when sensitive parameters risk exposure.
- Protect logs, caches, artifacts, and runner workspaces.
- Revoke credentials after jobs or ephemeral environments end when appropriate.
- Use secret scanning and policies to block commits containing credentials.
- Record audit logs of identities that read secrets.

CI masking mechanisms are only a display risk-reduction layer. They may fail to detect transformed, encoded, split, or differently formatted values. Never rely on masking to justify letting scripts print secrets.

## 13. Detecting Secrets in Git, Logs, State, and Artifacts

Secrets can leak in many places beyond current source files:

- Latest commits and Git history.
- Pull request diffs, review comments, and forks.
- CI logs, test reports, and debug output.
- Terraform state, state versions, and saved plans.
- Container image layers and package artifacts.
- Runner caches or workspace directories.
- Backups, snapshots, and data exports.
- Tickets, chat, email, or shared documents.
- Shell history and crash dumps on developer machines.

Once a secret enters Git, deleting the current line does not remove copies in history, forks, or clones. Rewriting history requires coordination since it changes commit hashes and affects collaborator copies. Revoke/rotate the credential first; then remediate history and copies per procedure.

Secret scanning should run at multiple stages:

- Pre-commit or local scans for early detection.
- Pull request scans to block new changes.
- Repository-wide scans to locate pre-existing secrets.
- Periodic scans for inspectable artifacts, images, or storage locations.
- Alerts when secret manager or identity logs show anomalous access.

If a scanner flags a secret-like string, verify the credential type and validity status without spreading that value further.

## 14. Scheduled Rotation Runbook

A standard runbook makes rotation repeatable and auditable.

### Before Rotation

- Identify owner, secret ID, consumers, and credential permissions.
- Check whether the issuing system supports overlap or requires cutover.
- Check expirations, quotas, and active credential limits.
- Verify the secret manager, audit logs, and rollback path.
- Announce a change window if disruption risk exists.
- Create a ticket or change record linked to the rotation.

### During Rotation

- Generate the new credential from the issuing system.
- Store the new version in the secret manager.
- Update consumers in dependency order.
- Roll out in batches if multiple instances exist.
- Verify authentication and business functionality.
- Monitor authentication errors, connection pools, and retries.

### After Rotation

- Confirm no consumers still use the old credential.
- Revoke/deactivate the old credential.
- Verify the old credential is rejected.
- Check audit logs and alerts.
- Update inventory, `last_rotated`, and owner.
- Revoke temporary copies and delete unneeded artifacts per retention.
- Document results and any issues encountered.

Do not mark rotation complete merely because the secret manager holds a new version. Verify consumers use the new value and the old credential is no longer accepted.

## 15. Emergency Rotation Procedure for Exposed Secrets

For exposed secrets, procedures may need streamlining to prioritize containment:

1. Open a security incident and assign an incident commander/owner.
2. Identify the credential, scope, issuing system, and potential exposure timeframe.
3. Revoke or disable the credential per runbook.
4. Block suspicious sessions, tokens, or identities if needed.
5. Generate a new credential via a trusted channel with least privilege.
6. Update legitimate consumers and verify service health.
7. Inspect audit logs to determine actions that may have occurred.
8. Inspect related credentials and permissions vulnerable to further abuse.
9. Remediate secrets in Git history, logs, state, artifacts, and caches.
10. Add preventive controls and verify no old access paths remain.
11. Record revocation timestamp, replacement version, owner, and investigation results.

If the credential can create or read other secrets, assess cascading exposure. For instance, a cloud access key with secret manager read permissions could have been used to fetch database passwords or signing keys. Remediation scope must match the credential's actual permissions, not just the location where the secret string was found.

Never include raw secret values in incident reports. Record secret identifiers, versions, safe fingerprints if policy allows, timestamps, principals, and related audit events.

## 16. Post-Revocation Verification

Successful revocation must be verified on both the issuing system and consumers.

Checks:

- The old credential is in revoked, disabled, or expired state at the issuing system.
- Attempt authentication with the old credential in a controlled setting to confirm rejection, if testing safely is possible.
- Authorized consumers function normally using the new credential.
- No long-lived sessions or tokens derived from the old credential remain if the system supports session revocation.
- Logs show no new requests from the old identity after revocation time.
- No usable old secrets remain in runtime configurations, pipeline variables, or caches.
- The secret manager records the new version and update timestamp.
- Backups, plans, and state containing the old value are protected per policy.
- Alerts and inventories are updated.

For short-lived tokens lacking instant revocation, understand the maximum remaining validity window and constrain permissions during that period. For certificates, check CRL/OCSP or whichever revocation mechanism clients actually enforce. For encryption keys, confirm historical data remains decryptable through an approved procedure.

## 17. Common Mistakes

**Removing the secret from a file means the issue is resolved.** The credential may remain valid and copies may persist in Git history, forks, logs, or artifacts. Revoke/rotate first, then remediate traces.

**Only creating a new version in the secret manager.** Consumers may still use old versions or cached values. Verify every consumer and revoke old credentials.

**Rotation always has to happen all at once.** Systems supporting overlap allow phased transitions that minimize downtime. Single-credential systems require proper cutover plans.

**`sensitive` in Terraform removes secrets from state.** `sensitive` primarily masks display; values can still persist in state or plans depending on resource and provider.

**CI masking guarantees logs do not leak secrets.** Transformed or differently formatted values may bypass masking. Not printing secrets is the primary defense.

**Issuing a new credential automatically invalidates the old one.** Many systems permit multiple active keys simultaneously. Actively revoke or deactivate old values.

**Rotating an encryption key always re-encrypts all data.** Behavior depends on KMS, envelope encryption, and storage services. Verify rewrap/re-encryption workflows before deleting old keys.

**Revoking a key is sufficient without investigating.** Credentials may have already been used to access data, create principals, or issue other credentials. Inspect audit logs and permission scope.

**Changing credentials without checking consumers.** Cron jobs, old runners, or rarely executed applications can keep using old values and fail after revocation.

## 18. Secret Management and Incident Response Checklist

Before provisioning a secret:

- Does the secret have a clear owner, purpose, and permission scope?
- Can workload identity or short-lived credentials replace static keys?
- Is the value stored in an encrypted, audited secret manager?
- Are consumers granted read access strictly to required secrets?
- Is there a consumer inventory and rotation procedure?
- Is the secret kept out of code, state, outputs, and artifacts?

During rotation:

- Does the issuing system support overlap or require cutover?
- Has the new version been generated and stored?
- Have consumers been updated and verified?
- Were any infrequently run consumers or background jobs overlooked?
- Has the old credential been revoked and verified?
- Have inventory, audit logs, and rotation timestamps been updated?

When a secret is exposed:

- Has an incident been declared and assigned an owner?
- Has the credential been disabled/revoked?
- Have derived sessions, tokens, and credentials been evaluated?
- Have access scope and performed actions been investigated?
- Have authorized consumers transitioned to the new credential?
- Have Git history, logs, state, plans, artifacts, caches, and backups been handled per policy?
- Was it verified that the old credential no longer works?
- Have root cause and preventive measures been documented?

Rotating and revoking credentials is part of the infrastructure lifecycle. When secrets have clear owners, scopes, inventories, and rotation procedures; when IaC references secrets safely rather than spreading raw values; and when leaks are handled through containment, revocation, replacement, and verification, teams reduce credential abuse windows and maintain more stable services.
