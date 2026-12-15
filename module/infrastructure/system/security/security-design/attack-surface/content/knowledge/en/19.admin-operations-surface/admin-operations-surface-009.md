# Secret Manager: Managing Secret Lifecycles and Access Permissions

A secret manager is a service or system dedicated to storing, issuing, controlling, and monitoring sensitive values required by applications or operators. Secrets may include database passwords, API keys, OAuth client secrets, access tokens, refresh tokens, SSH private keys, certificate private keys, webhook signing secrets, connection strings, or service account credentials. Instead of embedding these values in source code, configuration files, container images, or pipeline logs, workloads retrieve secrets from a vault protected by identity and policy.

A secret manager is a high-value asset within the **admin and operations attack surface**. If attackers gain read access to secrets, they can access databases, cloud APIs, mailboxes, CI/CD systems, or partner services. If attackers gain write access or can create new versions, they can replace credentials used by applications. If attackers gain administrative control over the secret store, they can alter policies, change replication, disable auditing, or delete recovery data. Therefore, a secret manager must be protected as a distinct control plane with independent identities, permissions, change processes, and auditing.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, secrets must be inventoried by owner, purpose, consumer, scope, credential type, storage location, provisioning method, expiration, rotation, auditing, and revocation capability. The objective is to know which secrets exist, which workloads need them, which principals can read or modify them, where secrets have been distributed, and how to replace/revoke them during an incident. A secret manager mitigates risks of ad-hoc storage, but does not automatically protect a secret once a workload receives the plaintext or token.

## 1. What is a secret and what problem does a secret manager solve?

A secret is information a human or system can use to prove access rights, authenticate identity, sign data, or decrypt resources. A secret can take many forms:

- **Passwords:** database passwords, service accounts, or integration accounts.
- **API keys:** credentials for email providers, payment gateways, SaaS, or internal APIs.
- **OAuth client secrets and refresh tokens:** credentials used to obtain or refresh access tokens.
- **Access tokens:** tokens carrying access permissions to APIs or resources.
- **Private keys:** keys used for signing, SSH/TLS authentication, or encryption.
- **Certificate material:** certificate chains and corresponding private keys.
- **Webhook secrets:** keys for verifying HMAC or event signatures.
- **Connection strings:** strings potentially containing hostnames, usernames, passwords, and database names.
- **Recovery codes or bootstrap credentials:** information used to recover or initialize trust.

A secret manager provides a centralized management point for these values. Depending on the product, the service may support encryption at rest, IAM/RBAC, versioning, rotation, replication, audit logs, secret leases, dynamic credentials, and APIs/SDKs for workload access.

### 1.1. How do secrets, configurations, and encryption keys differ?

| Data type | Examples | Appropriate management |
|---|---|---|
| Standard configuration | Feature flags, log levels, public endpoints, service names | Configuration store or version-controlled config files |
| Secrets | Database passwords, API keys, OAuth client secrets | Secret manager, restricted read access, and rotation |
| Encryption/signing keys | KMS keys, HSM keys, certificate private keys | KMS/HSM or certificate/key management; store only references in secret manager if appropriate |
| Public material | Public certificates, public keys, CA bundles | Can be distributed more broadly, still requiring integrity and version controls |

Not every value named "key" is a secret. Public keys do not require confidentiality like private keys, though integrity must still be assured. Encryption keys have special lifecycles and administrative operations; do not store private keys or master keys as ordinary secret strings when a suitable KMS/HSM is available.

A config file may contain both public values and secrets. Separate sensitive portions so access permissions and rotation workflows are not coupled to the entire file.

### 1.2. A secret manager is not a personal password manager

Password managers are designed for individuals or teams to store login credentials with a user interface. Secret managers for workloads typically provide APIs, identity integration, policies, auditing, and version lifecycles. An organization may need both, but personal vaults should not serve as production credential stores for applications without automated controls and proper auditing.

## 2. Where does a secret manager sit in the architecture?

A typical secret access flow:

~~~mermaid
flowchart LR
    Admin["Security / platform admin"] --> Policy["Secret manager control plane"]
    Policy --> Store["Encrypted secret versions"]
    Workload["Application / job / CI runner"] --> Identity["Workload identity"]
    Identity --> Authz["Authentication + authorization"]
    Authz --> Store
    Store -->|Secret value or lease| Workload
    Store --> Audit["Access and admin audit"]
    Audit --> SIEM["Independent logging / SIEM"]
    Admin --> Rotation["Rotation workflow"]
    Rotation --> Store
    Rotation --> Consumer["Database / API / downstream service"]
~~~

The architecture has two planes of operation:

- **Control plane:** creating secrets, editing metadata, assigning permissions, configuring replication, rotation, version states, and policies.
- **Data plane:** reading secret values, creating leases, renewing/revoking credentials, or performing operations that retrieve sensitive data.

Some products combine both planes in the same API or UI. Even then, distinguish which principals hold permissions to administer the secret store versus which principals are permitted only to read a specific secret. Someone able to edit policies or create new versions can affect many consumers even without reading secret values directly.

### 2.1. Mapping the full secret flow

A secret can pass through many stages:

1. An administrator or automation creates a secret in the secret manager.
2. The secret manager encrypts and stores a version.
3. The workload authenticates using workload identity, service principal, certificate, or bootstrap credential.
4. The workload calls the API to fetch the secret.
5. The secret is placed into memory, environment variables, files, sidecars, or SDK caches.
6. The application uses the secret to connect to a database/API.
7. The secret may appear in crash dumps, debug logs, process listings, traces, or support bundles if mishandled.
8. A rotation workflow creates a new credential and updates consumers.
9. The old credential is revoked after verifying consumers have transitioned.

The trust boundary does not end at the secret manager. Once plaintext leaves the vault, every process, node, operator, and observability system able to access it falls within the scope requiring protection.

## 3. Inventorying secrets and consumers

A secret without a clear owner or consumer is very difficult to rotate and revoke. Inventories must describe secrets alongside every place they are used, not merely secret names in the vault.

| Field | Content to record |
|---|---|
| Secret ID | Identifier/reference in the secret manager |
| Secret type | Password, API key, token, private key, certificate, or webhook secret |
| Business purpose | Services and business functions needing the secret |
| Owner | Business owner, technical owner, and operations team |
| Environment | Development, test, staging, production, or sandbox |
| Consumer | Workloads, jobs, pipelines, services, or users allowed to use it |
| Identity | Principal used to read the secret |
| Access scope | Specific secret/version, operations, and access conditions |
| Source system | Where the credential was issued, e.g., database or SaaS provider |
| Secret reference | Resource path/identifier; do not store plaintext |
| Version state | Current, pending, disabled, revoked, or destroyed |
| Created/expiry | Creation timestamp, expiration, and review date |
| Rotation | Rotation method, cadence, triggers, and accountable person |
| Revocation | How to invalidate at the source system and secret manager |
| Distribution | API, SDK, CSI, sidecar, file mount, or pipeline |
| Replication | Target regions/accounts/projects/tenants and policies |
| Audit | Data access, admin changes, alerts, and retention |
| Recovery | Backup/recovery owner, dependencies, and recovery procedures |
| Evidence | Policy snapshots, access reviews, rotation tests, and verification date |

Never record secret values, tokens, private keys, or connection strings containing passwords in the inventory. Use secret resource IDs, key IDs, version IDs, credential owners, and links to the authoritative management system.

### 3.1. Where to find secrets

- Cloud secret managers, Vault, or internal credential management systems.
- CI/CD secret variables, deployment environments, and runner configurations.
- Repositories, commit history, pull requests, issues, and wikis.
- Container images, build artifacts, Helm values, and Kubernetes Secrets.
- VM startup scripts, user data, cloud-init, and environment files.
- Configuration management, backups, snapshots, and IaC state files.
- Monitoring, tracing, crash dumps, debug outputs, and support bundles.
- Emails/chats/tickets used to share credentials manually.
- Service account keys, SSH authorized keys, certificates, and webhook integrations.
- Local developer machines, shell histories, and credential caches.

Secret scanning helps detect certain credential patterns, but does not prove no exposed secrets remain. A secret may be encoded, split, renamed, or embedded in binaries. When a secret is found in a repository, treat it as potentially compromised: identify the source, revoke/rotate it, and review access history.

## 4. Threat model for secret managers

Secret managers are attractive targets because broad read access can unlock many downstream systems. Threat modeling must examine reading, modifying, issuing, distributing, deleting, and covering tracks.

| Asset/access path | Threat | Impact |
|---|---|---|
| Admin identity | Phishing, token theft, or overly broad privileges | Read secrets, alter policies, create versions, or delete vaults |
| Workload identity | SSRF, runtime compromise, or token theft | Read secrets beyond workload needs |
| CI/CD identity | Runner/repository compromise | Expose production secrets or alter deployment secrets |
| Secret value | Logs, crash dumps, env dumps, or wrong file permissions | Credentials copied and reused |
| Rotation workflow | Consumers not updated or old credentials unrevoked | Outages or attacker maintaining access |
| Secret manager API | Misconfigured endpoints, token scopes, or authorization | Unauthorized access or API abuse |
| Replication/backup | Weak destination policies or unavailable keys | Data exposure or loss of recovery capability |
| Audit pipeline | Logs disabled, deleted, or missing details | Inability to detect or investigate access |
| Bootstrap identity | Initial secret to access secret manager exposed | Compromise loop hard to break |
| Vendor/provider | Integration credentials or overly broad support access | Access beyond organizational scope |

### 4.1. Core questions

- Who can read secret values and who can alter policies?
- Which identity do workloads use to authenticate to the secret manager?
- Can workloads read secrets from other environments or tenants?
- Are secrets exported out of the vault into files, env vars, or logs?
- Does rotation update both source systems and consumers?
- Are old credentials genuinely revoked?
- Are audits stored in an independent administrative scope?
- When the secret manager or KMS fails, how do services recover?

## 5. Identity and least privilege

Secret managers should authenticate principals using platform identities or federation rather than requiring workloads to hold a master password to read all secrets. Read access must bind to specific workloads and secrets.

### 5.1. Separating identities by workload

Do not share one service account across all applications. If multiple workloads share an identity or credential, one compromised workload can access other workloads' secrets and obscure source attribution.

Recommendations:

- Create distinct workload identities per application, function, or privilege boundary.
- Separate production identities from staging/development identities.
- Grant read permissions strictly to specific secrets/versions and operations.
- Do not grant vault-wide list permissions if a workload only needs one resource reference.
- Separate secret-reading permissions from secret creation, editing, rotation, or deletion.
- Use short-lived tokens/federation instead of static access keys where possible.
- Review impersonation and token-minting privileges.
- Revoke identities when workloads are decommissioned.

### 5.2. Administrative vs. usage privileges

Separate roles:

- **Secret consumer:** reads only required secrets.
- **Secret publisher:** creates new versions through permitted workflows.
- **Secret administrator:** manages metadata, policies, and lifecycles.
- **Security auditor:** reads audits/policies and verifies compliance without reading values.
- **KMS administrator:** manages key policies and key lifecycles.
- **Break-glass operator:** handles incidents under audited procedures.

One person or service may require multiple roles in certain cases, but combined privileges must be reviewed. In particular, someone able to modify access policies and delete audits should never simultaneously be the sole controller of access evidence.

### 5.3. Controlling list and metadata permissions

Permission to list secret names or read metadata can disclose system names, environments, tenants, databases, and integrations. Even though metadata is not the secret value, it aids reconnaissance. Grant list permissions only when consumers genuinely require discovery; applications should generally use fixed resource references.

### 5.4. Just-in-time and break-glass

Admin privileges to read production secrets should be granted temporarily with clear tasks, approvals, and auditing if supported by the platform. Break-glass identities require separately protected credentials, strong MFA, owners, alerts on every use, and periodic testing. Never create a master account used daily to bypass policies.

## 6. Secret managers and KMS/HSM

Secret managers typically encrypt stored data and may integrate with a Key Management Service (KMS) or Hardware Security Module (HSM). Secrets and encryption keys serve different purposes:

- Secret managers manage credential values and issuance.
- KMS manages keys used to encrypt/decrypt or sign data according to policy.
- HSMs provide protected environments for key material and cryptographic operations in certain architectures.

### 6.1. Separating secret and key permissions

One principal may hold permission to read a secret without permission to administer keys; another principal administers keys without needing to read secrets. Separating these permissions limits blast radius and enforces separation of duties.

Check:

- Whether the secret manager uses provider-managed or customer-managed encryption keys.
- Who can use keys, change key policies, disable keys, or schedule destruction.
- Whether the KMS key resides in the same region/account/project as the secret.
- Whether secret replication requires keys at destinations.
- Whether key rotation impacts reading older secret versions.
- Whether key usage audits are shipped to an independent system.

Never disable or delete a key merely because the secret manager throws errors. A disabled key can render all dependent secrets unreadable. Maintain recovery plans and test restorability.

### 6.2. Encryption at rest does not solve all risks

Encryption at rest protects data stored on disk, but the secret manager must decrypt to return values to authorized principals. If a workload identity is compromised or an application logs plaintext, encryption at rest will not prevent that exposure.

### 6.3. Client-side encryption

Some architectures encrypt secrets prior to sending them to the store. This can reduce storage provider privileges but complicates key distribution, rotation, recovery, and searchability. Evaluate who holds wrapping keys and how workloads decrypt without introducing a weaker bootstrap secret.

## 7. Versioning and secret lifecycles

Secrets change over time. Versioning enables creating new versions without immediately overwriting old values, supporting controlled rollouts and rollbacks.

Common states (naming varies by product):

- **Current/active:** version currently used by consumers.
- **Pending:** newly created version not yet verified or switched over in consumers.
- **Disabled:** version no longer issued newly, though potentially retained for rollback.
- **Revoked:** credential invalidated at the source system.
- **Destroyed:** data/version deleted per provider semantics.

Not every secret manager shares the same state machine. Some products use version numbers, labels/stages, leases, or rotation statuses. Inventories must record actual states and reflect provider behavior.

### 7.1. Process for creating a new version

1. Identify the reason for change and impacted consumers.
2. Create a new credential at the source system if issued externally.
3. Store the new version in the secret manager via a narrowly scoped workflow.
4. Verify consumers can read and authenticate using the new version.
5. Shift traffic/workloads to the new credential.
6. Monitor authentication errors, connection pools, and provider responses.
7. Revoke the old credential at the source system after confirming zero remaining consumers.
8. Mark the old version disabled/destroyed per retention policy.
9. Record audit, ticket, owner, and outcome.

Simply creating a new version in the secret manager does not invalidate the old credential. If the old database password is still accepted, an attacker holding the old copy can still log in. Rotation must encompass both the issuing system and consumers.

### 7.2. Scheduled vs. event-driven rotation

Rotation can occur on schedule, prior to expiration, or upon triggers:

- Personnel/vendors leave the organization.
- A secret appears in a repository, log, or support ticket.
- A credential is used from an anomalous source.
- Malware or workload compromise is detected.
- Permissions, ownership, or providers change.
- Certificates approach expiration.
- Compliance policies mandate maximum lifetimes.

No single rotation interval fits every secret. Short-lived credentials expire automatically; legacy database passwords may be harder to rotate due to many consumers. Set cadences based on threat models, automation capability, and operational impact.

### 7.3. Overlap and zero-downtime rotation

Some systems allow two credentials to be valid simultaneously during transition. In that case:

1. Create the new credential.
2. Update the secret manager and consumers.
3. Verify every instance/pod/job has switched.
4. Monitor usage of the old credential.
5. Revoke the old credential after the defined overlap window.

Overlap periods must have a deadline. Leaving old credentials active indefinitely to avoid disruption means rotation is incomplete and leaked credentials remain valid.

## 8. Dynamic secrets and leases

Dynamic secrets are credentials generated on demand with bounded lifetimes, typically issued by a secret manager via plugins or integrations with databases, cloud providers, or other systems. Instead of storing one shared long-lived password, workloads request unique credentials and receive a lease with a TTL.

Example:

- The secret manager creates a database user with read-only permissions on one schema.
- The workload receives the username/password and a 30-minute lease.
- When the workload finishes or the lease expires, the secret manager revokes the user or credential.

### 8.1. Benefits

- Credentials have short lifetimes.
- Each workload or session can use a distinct credential.
- Easy attribution to the principal/lease that created the credential.
- Reduces sharing static passwords across multiple applications.
- Revocable by lease or policy.

### 8.2. Risks and limitations

- The secret manager backend requires privileges to create/revoke users in the source system.
- If revocation fails, credentials may remain active past their TTL.
- Consumers may cache credentials longer than the lease.
- Connection pools may keep sessions authenticated with old credentials.
- Source systems may have limits on user/credential counts or API rates.
- Secret manager outages can block workloads from obtaining new credentials.
- Overly short TTLs can cause churn and impact availability.

Dynamic secrets do not automatically enforce least privilege. Roles created in the database/cloud must still be scoped to workload needs. Verify lease renewals, revocation, orphan credentials, and recovery when plugins fail.

## 9. Secret distribution to applications

Secret managers can deliver values to workloads via API/SDK, environment variables, file mounts, CSI drivers, sidecar agents, or platform integrations. Each method has distinct characteristics.

| Distribution method | Advantages | Risks/controls needed |
|---|---|---|
| Direct API/SDK | Workloads explicitly fetch exact secrets and versions | Token identity, caching, retries, logging, and error handling |
| Environment variables | Easy integration with legacy apps | Can leak via process inspection, dumps, debugging, child processes, or crash diagnostics |
| File mounts | Apps read files via filesystem permissions | File permissions, symlinks, mount scope, backups, and rotation/reload |
| CSI drivers | Mount secrets from providers into Pods via volumes | Driver/node identity, sync behavior, RBAC, and rotation propagation |
| Sidecar/agent | Separates secret-fetching logic from app | Sidecar trust, local endpoints, shared volumes, tokens, and dependencies |
| CI/CD injection | Supplies secrets during build/deploy steps | Runner logs, artifacts, forked PRs, caches, and pipeline permissions |

No distribution method is completely immune if the workload or node is compromised. Choose methods based on runtime, reload capability, access controls, and rotation requirements.

### 9.1. Direct API/SDK

Workloads authenticate using platform identities and call the secret manager API. This is often the clearest way to limit resource scope and avoid storing long-lived credentials in workloads.

Practices:

- Use TLS endpoints and official, updated SDKs.
- Verify identity and policy before reading secrets.
- Request only required secrets; never dump the entire vault.
- Never log responses or exceptions containing secrets.
- Cache with appropriate TTLs; never cache indefinitely.
- Handle throttling, timeouts, and retries with backoff.
- Define safe behavior when the secret manager is temporarily unavailable.

### 9.2. Environment variables

Environment variables are convenient for apps, but secrets can be inherited by child processes and appear in debug tools, process inspection, crash dumps, or diagnostic bundles. Risks depend on OS, user privileges, and how runtimes manage processes.

If forced to use them:

- Restrict host/container access and process inspection.
- Never dump environments in logs or error reports.
- Do not pass secrets to unnecessary child processes.
- Separate secrets by process/service.
- Avoid env vars for secrets needing instant rotation if the app cannot reload them.

### 9.3. File mounts

If using files:

- Mount read-only where appropriate.
- Set minimal owner/group and filesystem permissions.
- Avoid mounting into directories served publicly by web servers.
- Never bake secret files into image layers or unprotected backups.
- Use atomic updates/reload strategies when versions change.
- Verify the app does not write secrets to temp files or logs.
- Restrict other containers from accessing the same volume.

### 9.4. Kubernetes Secrets and external secret stores

Kubernetes `Secret` objects store data as base64 in manifest/API representations; base64 is not encryption. Enable encryption at rest for etcd per cluster config, restrict RBAC, protect backups, and limit who can list/watch Secrets.

External secret managers can integrate via CSI drivers or Secret-syncing controllers. When doing so, verify:

- Which node/workload identity reads the secret.
- Which Pod service accounts can access which secrets.
- Whether secrets are copied into Kubernetes `Secret` objects or mounted directly.
- Whether RBAC allows reading/listing/watching Secrets across broad namespaces.
- Whether the driver/controller holds cluster-wide permissions or only required namespaces.
- Whether mounted files auto-update on version changes.
- Whether applications reload secrets and connection pools.
- Whether secrets appear in Helm values, rendered manifests, or GitOps diffs.

External stores do not eliminate risk if controllers sync plaintext into Kubernetes Secrets with broad access rights. Inspect the entire delivery chain down to the Pod.

## 10. Secret zero and bootstrap identity

To read the secret manager, a workload needs an initial identity or credential. This is the **secret zero** problem: how to issue the first credential without embedding another long-lived secret in code or images?

Options:

- Cloud runtime managed identities/service accounts.
- Workload identity federation from Kubernetes or CI providers.
- Platform-signed instance identities/documents verified by workloads.
- TPM/HSM-backed identities or certificate bootstrapping in appropriate environments.
- Short-lived certificates issued by an internal CA.
- One-time initialization credentials stored in a secure provisioning system and revoked post-bootstrap.

### 10.1. Workload identity federation

Federation allows workloads to exchange identities from a trusted issuer for short-lived credentials from the secret manager/cloud. No long-lived API keys need to be embedded in containers.

Restrict:

- Trusted issuers and signing keys.
- Token audiences.
- Subjects, namespaces, service accounts, repositories, branches, or environments.
- Token lifetimes and acceptance windows.
- Who can edit trust relationships.
- Issuer key/certificate rotation processes.

A federation rule accepting any subject from an issuer can let unintended workloads obtain credentials. Trust conditions must be specific and audited.

### 10.2. Lifecycle-managed bootstrap credentials

If managed identities/federation cannot be used, bootstrap credentials must:

- Be scoped strictly to registering or obtaining one specific identity.
- Be short-lived with an assigned owner.
- Be issued over a protected provisioning channel.
- Never appear in images, repositories, or logs.
- Be revoked once the workload obtains a durable identity.
- Trigger alerts if used past expiration.

Do not solve secret zero by creating a shared master key for all workloads; that merely shifts risk from one secret to one with a far larger blast radius.

## 11. CI/CD and secret managers

Pipelines often need credentials to publish artifacts, deploy workloads, migrate databases, or call provider APIs. Pipelines may run on organization-managed or external runners, so secret distribution must be scoped by repository, branch, environment, and job.

Controls:

- Use OIDC/workload federation instead of static cloud keys where possible.
- Separate credentials by repository, project, and environment.
- Never supply production secrets to pull requests from forks or untrusted branches.
- Inject secrets only into jobs that use them.
- Do not enable shell tracing or command echoing that exposes arguments/environments.
- Log masking is a risk-reduction layer, not an absolute guarantee.
- Restrict secret read access on runners and clean workspaces/caches after jobs.
- Never package secrets into build artifacts, container images, or test reports.
- Review who can edit workflows, pipeline variables, and environment approvals.
- Audit secret access by pipeline run ID and commit.

### 11.1. Build-time vs. runtime secrets

Secrets needed at build time and secrets needed at runtime have different lifecycles. Do not put runtime database passwords into build images merely for configuration convenience. Images should hold code and non-sensitive configs; runtime identities fetch secrets at deployment or startup.

If builds need package registry tokens, supply them only in the build step using read-only credentials, and revoke/rotate per policy. Never leave tokens in layer caches or build logs.

## 12. Secrets in source code, IaC, and artifacts

Secrets can be written into repositories, Terraform state, Helm values, deployment manifests, image layers, packages, logs, or backups. Deleting a secret line from a new file does not erase it from Git history or published artifacts.

### 12.1. Preventing secrets from entering repositories

- Use secret manager references instead of plaintext in configs.
- Enable secret scanning in local hooks, pull requests, and repository servers.
- Enforce policies blocking commits containing detected credentials.
- Never place real-looking secrets in example configs or test fixtures.
- Use fake/test credentials for documentation and automated tests.
- Restrict access to repositories and artifacts.

### 12.2. If a secret has been committed

1. Identify the secret type, source system, scope, and potential exposure window.
2. Revoke or rotate the credential at the issuing system; never merely delete the line from Git.
3. Inspect audit logs and usage during the relevant period.
4. Search for copies in branches, tags, forks, caches, build artifacts, and issues/PRs.
5. Scrub the secret from history per repository governance if needed, while still treating the old credential as compromised.
6. Update the secret manager and consumers.
7. Record the incident, owner, and recurrence-prevention measures.

Rewriting Git history can disrupt other users and does not replace rotation. Never unilaterally rewrite history or force-push shared repositories outside governance procedures.

### 12.3. IaC state and plans

Some IaC tools store sensitive values in state or plan files even when variables are marked sensitive. Requirements:

- Use remote state backends protected by IAM, encryption, versioning, and auditing.
- Restrict who can read state/plans.
- Avoid putting plaintext secrets into resource attributes if providers support secret references.
- Never attach plans/states to tickets or public chats.
- Enforce retention and cleanup for temporary files.
- Audit state backups and replication.

## 13. Dynamic configuration, caching, and reloads

Workloads may read secrets at startup and hold them in memory. When secrets rotate, applications need to know when to fetch new versions and update connections/clients.

Strategies:

- **Read on startup:** simple, though old secrets persist until the next restart.
- **Periodic refresh:** workloads re-read on a TTL, balancing freshness and API load.
- **Watch/event notification:** provider signals new versions; consumers must still verify and handle events reliably.
- **Lease-based:** consumers renew leases or fetch new credentials before old leases expire.
- **On-demand:** fetch when needed, though this adds latency and secret manager availability dependency.

### 13.1. Safe caching

- Set TTLs appropriate to secret type and revocation needs.
- Do not cache longer than credential lifetime without justification.
- Restrict memory/process access.
- Never dump caches in diagnostics.
- Clear caches on logout, tenant changes, or identity revocation where applicable.
- Provide cache invalidation mechanisms for incidents.
- Never share cache keys that could mix secrets across tenants.

Short cache TTLs update faster but increase requests and service dependency. Long TTLs reduce load but extend how long old credentials remain usable. Choose based on availability, rotation, and revocation requirements.

### 13.2. Zero-disruption reloads

When secrets change, apps may need to build new connection pools, verify new credentials, shift traffic, and close old connections. For TLS certificates, listeners may need reloading. Never overwrite files or variables mid-read; use atomic file replacement or safe reload APIs.

## 14. Rotation orchestration and dependencies

Rotation is a multi-system change, not merely updating one value. A database secret may be used by web services, background workers, analytics jobs, migration pipelines, and disaster recovery tools. Updating only one consumer breaks the others.

Before rotation:

- List all consumers and owners.
- Identify the source system issuing the credential.
- Check whether two credentials can be active simultaneously.
- Identify required downtime/connection draining.
- Check backups, failovers, and disaster recovery.
- Choose the timing window and rollback plan.

After rotation:

- Verify consumers work with the new version.
- Monitor authentication failures and connection pools.
- Confirm the old credential is no longer used.
- Revoke the old credential at the source system.
- Close or mark old versions disabled.
- Update the inventory and rotation evidence.

Never roll back by reactivating a credential suspected of compromise without investigating root cause. Issuing a third credential may be required instead of reverting to the old one.

## 15. Auditing and monitoring secret managers

Secret managers must log both value reads and control-plane changes. Audit logs answer who accessed which secret, under which identity, when, and whether it succeeded.

### 15.1. Events to record

- Creation of secrets and metadata.
- Reading secret values or creating leases.
- Creating new versions, disabling, enabling, destroying, or scheduling deletion.
- Changes to IAM/RBAC, policies, ACLs, or access conditions.
- Changes to replication, regions, or KMS key references.
- Configuration of rotation schedules and rotation functions.
- Creation/revocation of service identities, federation trusts, or API credentials.
- Secret access denials, throttling, and anomalous requests.
- Changes to audit configurations, sinks, retention, and exports.
- Break-glass access and administrative overrides.

### 15.2. Protecting audits

- Ship audits to a separate security account/project.
- Separate secret-reading permissions from audit modification/deletion permissions.
- Restrict rights to alter log sinks and retention.
- Enable immutability/retention locks where appropriate.
- Synchronize clocks and record principal, secret ID, version ID, request ID, and result.
- Never log secret values, tokens, or private keys in audit logs.
- Monitor for audit disablement or destination changes.

### 15.3. Anomalous signals

- Workloads reading secrets outside their consumer list.
- One identity reading many secrets or environments in a short time.
- Human admins reading production secrets outside change windows.
- Creating new secrets/versions without tickets or owners.
- Read/list permissions broadened or policies relaxed.
- Bulk secret exports or access from unusual regions/sources.
- Old credentials still used after rotation.
- KMS keys disabled or policies altered.
- Audit logs disabled, retention lowered, or sinks redirected.
- CI runners reading production secrets from unapproved branches/repositories.
- Sudden surge in secret access after a workload exploit.

A new workload may legitimately read secrets during deployment. Correlate pipeline runs, identities, resources, time windows, and change records before drawing conclusions. Tailor alerts to secret sensitivity and per-principal baselines.

## 16. Replication, backups, and recovery

Secret managers may support multi-region replication or backups/exports. This improves availability but expands sensitive data footprint and requires destination keys/policies.

Controls:

- Replicate secrets only to approved regions/accounts/projects.
- Inspect destination IAM and KMS key policies.
- Separate replication management permissions from secret-reading permissions.
- Document data residency and compliance requirements.
- Protect backups with encryption, access policies, and retention.
- Verify backups include required version history and metadata.
- Test restores in controlled environments.
- Ensure restores do not inadvertently reactivate revoked credentials.

A backup of a secret value should not be assumed to hold a still-valid credential. When restoring, reconcile state at the source system and verify the secret has not been revoked. If an old password was rotated, restoring an old secret version can break apps or recreate an unaccepted credential.

### 16.1. Recovery when the secret manager is unavailable

Availability designs must define:

- Whether running workloads continue using cached credentials.
- Whether new workloads may start without fetching secrets.
- Whether replicas/other regions exist and how consistency is verified.
- Whether KMS or identity providers share common dependencies.
- How break-glass operates and who approves.
- How to restore secret versions without reactivating revoked credentials.

Never fall back to shared plaintext files or environment variables merely because the secret manager has a transient outage. If emergency credentials are needed, they require owners, scopes, expirations, and auditing.

## 17. Common secret management platforms

Exact names and features vary by provider, though common platform groups include:

| Platform | Services/tools | Areas to review |
|---|---|---|
| AWS | AWS Secrets Manager, Systems Manager Parameter Store `SecureString`, IAM, KMS | Secret resource policies, rotation Lambdas, cross-account access, CloudTrail, and replication |
| Google Cloud | Secret Manager, IAM, Cloud KMS, Workload Identity Federation | Secret versions, IAM bindings, replication policies, audit logs, access levels, and service accounts |
| Microsoft Azure | Key Vault secrets, managed identities, Azure RBAC/access policies, Key Vault diagnostic logs | Vault scopes, secret versions, soft delete/purge protection, private endpoints, role assignments, and diagnostic settings |
| HashiCorp Vault | KV, dynamic secrets, auth methods, policies, leases, and audit devices | Auth methods, token TTLs, policy paths, lease revocation, seal/unseal, HA, audit devices, and storage backends |
| Kubernetes ecosystem | External Secrets Operator, Secrets Store CSI Driver, and native Secrets | Controller/driver identities, namespace scopes, sync behavior, etcd encryption, RBAC, and node access |

Do not assume a given product supports every feature listed in the table. For example, dynamic database credentials depend on plugins/providers; rotation may require custom functions or workflows; replication may have limits per region or secret type. Verify the exact version, service tier, and configuration in use.

## 18. Controlled secret manager review procedure

A review should progress from inventory and identity through consumers, rotation, and auditing:

1. **Lock scope:** vaults/secret stores, accounts/projects/tenants, environments, workloads, and providers authorized for inspection.
2. **Build inventory:** secret IDs, types, owners, purposes, consumers, source systems, versions, expirations, and replication.
3. **Inspect identities:** humans, service accounts, managed identities, CI runners, federation, and break-glass.
4. **Assess effective access:** permissions to read values, list metadata, create versions, edit policies, rotate, and destroy.
5. **Inspect encryption:** KMS/HSM, key policies, regions, replication, and recovery.
6. **Trace distribution:** API/SDK, env, files, CSI, sidecars, pipelines, caches, and diagnostics.
7. **Verify rotation:** source credentials, consumer coverage, overlap, revocation, and orphan credentials.
8. **Verify dynamic secrets:** lease TTLs, renewals, revocation, connection pools, and orphan users.
9. **Inspect CI/CD/IaC:** OIDC, secret scopes, state files, log masking, artifacts, and forked PRs.
10. **Inspect auditing:** read events, admin changes, sinks, retention, alerts, and redaction.
11. **Verify recovery:** replication, backups, restores, KMS dependencies, and break-glass.
12. **Model attack paths:** identity → secret manager → secret → downstream system → data/control plane.
13. **Remediate and verify:** narrow permissions, rotate test credentials, and confirm consumers adopt new versions.

Prefer reading policies, metadata, and audits. Perform rotation or revocation only on test secrets within approved scope; never read/export production plaintext solely to prove access. Never intentionally disable KMS keys or make production secret managers unavailable.

## 19. Example: application using a database password in production

A web app and worker both connect to the same database. Initially, the database password was stored in a config file, copied into container images, and shared across development, staging, and production. When staff needed to debug, the password was sent over chat. There was no rotation schedule, and all workloads used the same service account to read the vault.

The review identified:

- Secrets appeared in images and could persist in registries/caches.
- Credentials were shared across multiple environments.
- Workloads held permissions to read many unrelated secrets.
- Rotation risked disrupting both web and worker because consumers were untracked.
- Sharing via chat created uncontrolled copies.

Improved design:

1. Create distinct secrets per environment and workload, each with an owner.
2. Assign distinct workload identities for the web service and worker.
3. Grant read access strictly to the corresponding database secret; remove vault-wide list access.
4. Applications fetch secrets via SDK or protected file mounts, never baked into images.
5. Where supported by the database, use dynamic credentials or two overlapping credentials for zero-downtime rotation.
6. Rotation workflows update the secret manager, verify both web/worker, drain old connections, then revoke the old password.
7. Enable read auditing and ship logs to an independent security project.
8. Block secrets in repositories/CI logs and scan images/artifacts.
9. Configure appropriate cache TTLs and reload strategies; never log plaintext during debugging.
10. Periodically review identities, versions, consumers, and unused credentials.

When a workload is compromised, attackers can only request secrets within that identity's scope. Other environments' credentials and vault admin rights are not automatically granted. The secret manager also provides evidence showing which workload read which version.

## 20. Security baseline for secret managers

| Domain | Recommended baseline |
|---|---|
| Ownership | Every secret has an owner, purpose, consumers, and review date |
| Identity | Dedicated workload identities, short-lived credentials, and narrow federation conditions |
| Access | Least privilege by secret/version/operation; separate read, write, admin, and audit |
| Secret values | Never stored in source, images, logs, tickets, or plaintext configs |
| Encryption | At-rest encryption, TLS, and KMS/HSM policies with separation of duties |
| Versioning | Clear version states, controlled current versions, and rollbacks |
| Rotation | Workflows updating source systems, consumers, and revoking old credentials |
| Dynamic secrets | Lease TTLs, renewals/revocation, and orphan credential monitoring |
| Distribution | Secure API/SDK or mounts; constrain env, files, caches, and diagnostics |
| CI/CD | OIDC/federation, repo/branch/environment scoping; no secrets for untrusted forks |
| Kubernetes | etcd encryption, narrow RBAC, node/driver identities, and namespace scopes |
| Auditing | Read/admin events shipped independently; never log plaintext |
| Replication | Approved destinations, regions, IAM, and KMS |
| Recovery | Tested backup/restore and source-system validity verification |
| Incident response | Revoke, rotate, review access, and check persistence |
| Lifecycle | Decommission consumers, revoke identities, and destroy versions per retention |

Exceptions require an owner, justification, scope, expiration, and compensating controls. Never use one shared master secret across all applications or environments.

## 21. Common mistakes

- **Assuming a secret manager solves every risk:** plaintext can still leak after workloads receive secrets.
- **Sharing one identity across workloads:** one compromise opens read access to many secrets.
- **Granting vault-wide list/read permissions:** increases reconnaissance and exfiltration risk.
- **Separating secret stores without separating credentials:** the same password remains reused across environments.
- **Creating new versions without revoking old credentials:** old secrets still log into source systems.
- **Rotating without knowing consumers:** some workloads keep using old credentials or suffer outages.
- **Caching secrets indefinitely:** revocation and rotation fail to take effect promptly in consumers.
- **Embedding secrets in images or build artifacts:** secrets persist in registries and caches past workload lifecycles.
- **Trusting log masking unconditionally:** shell tracing, exceptions, or custom loggers can leak values.
- **Using Kubernetes Secrets without protecting etcd/RBAC:** base64 is not encryption.
- **Using env vars without assessing process diagnostics:** secrets can appear in dumps or child processes.
- **Using dynamic secrets without tracking leases:** credentials can survive past expiration.
- **Letting secret admins also delete audits:** impairs detection and investigation.
- **Replicating secrets to unapproved regions/accounts:** expands data residency and access scope.
- **Falling back to plaintext files during vault outages:** creates a weaker secret distribution path.
- **Forgetting Git history and artifacts after a leak:** deleting the latest file leaves old credentials valid.

## 22. Testing checklist

| Scenario | Expected outcome |
|---|---|
| Workload A reads Workload B's secret | Denied |
| Developer reads production secret outside duties | Denied or requires JIT/approval |
| Consumer needing one secret holds vault-wide list access | Detected and narrowed |
| Secret committed to repository | Credential rotated/revoked and history/artifacts reviewed |
| Pipeline from fork requests production secret | Not issued |
| New secret version created | Consumers switch to new version and verify successfully |
| Old credential after rotation | Revoked at source system |
| Dynamic lease expires | Credential revoked or alerts raised if revocation fails |
| Secret manager temporarily unavailable | Workloads follow availability policy without ad-hoc plaintext fallbacks |
| KMS key policy modified | Audited/alerted with separation of duties |
| Secret read from unfamiliar region/identity | Alerted per baseline |
| Secret mounted into Pod | Accessible only by authorized containers/workloads |
| Kubernetes Secret stored in etcd | Encryption at rest and RBAC verified |
| Logs/traces/crash dumps | Contain no secret values or tokens |
| Replication destination | Approved owner, region, IAM, and KMS policies |
| Backup restore | Does not reactivate revoked credentials |
| Break-glass access | MFA, alerts, approval/evidence, and post-review |
| Secret consumer decommissioned | Unused identities and credentials revoked |

Record mock secret IDs, test identities, version IDs, request IDs, policy outcomes, and timestamps. Never save secret values, tokens, or private keys in evidence.

## 23. Self-check

1. What problem does a secret manager solve, and why does it still not protect plaintext after a workload receives a secret?
2. How do secrets, configurations, and encryption keys differ?
3. Why must secret consumers, publishers, administrators, and auditors be separated?
4. How does workload identity federation solve the secret zero problem?
5. Why is creating a new version in a secret manager insufficient to complete rotation?
6. What are the benefits and limitations of dynamic secrets and leases?
7. What distribution risks apply to environment variables, file mounts, CSI, and APIs/SDKs?
8. How does Kubernetes Secret base64 differ from encryption at rest?
9. How should CI/CD control secrets by repository, branch, and environment?
10. How do cache TTLs and reload strategies affect rotation/revocation?
11. Which events should audit logs record, and why is an independent storage location required?
12. What must be verified for backup/replicated secrets prior to restoring?

Once you can answer these questions, you can inventory secrets by owner and consumer, design least-privilege access, solve secret zero, implement verified rotation, and track distribution across runtimes/CI. Effective secret management requires treating the secret manager as a privileged operational asset with independent auditing, recovery procedures, and credential revocation across the entire lifecycle.
