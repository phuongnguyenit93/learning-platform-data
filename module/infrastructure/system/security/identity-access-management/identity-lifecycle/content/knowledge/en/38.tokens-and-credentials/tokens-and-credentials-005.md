# Credential Vaults in Managing Tokens, Credentials, and IAM Identity Lifecycles

## 1. What Is a Credential Vault?

A **credential vault** is a specialized system or service designed to **store, protect, control retrieval of, issue, rotate, revoke, and audit secret authentication information**. Managed secrets can include **service account passwords, API keys, OAuth client secrets, refresh tokens, private keys, signing keys, and database or infrastructure access credentials**. Depending on the product, a vault can also **issue temporary credentials** rather than merely storing a static secret.

For example, the **payments-api** service must write transactions to the **payments-db** database. An insecure approach is placing database usernames/passwords in Git, container images, or team-shared configs. With a credential vault, the application **authenticates its workload identity**, passes policy evaluation, and receives only a credential scoped to that exact database. The vault logs an audit event for secret issuance; governance maintains **rotation, expiry, and revocation** workflows.

**A credential vault is not a place to store all access permissions inside one encrypted file.** Storing secrets does not automatically create **least privilege**, prove a client is authorized to read a secret, or guarantee a credential has been revoked at the target system.

This lesson belongs to the **Tokens and Credentials** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module explores identity lifecycles under **Joiner–Mover–Leaver (JML)**—from verification, account creation, and entitlement provisioning through reviews and revocation on role changes—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**. With a vault, you must govern **both the humans allowed to operate the vault** and **the workloads consuming credentials**.

### Learning Objectives

After this lesson, learners should be able to:

1. Explain credential vaults and distinguish **secrets, credentials, tokens, keys, certificates, and entitlements**.
2. Describe **vault architecture, encryption, identity authentication, policy evaluation, secret delivery, and auditing**.
3. Design read/issue/rotate permissions following **least privilege, RBAC/ABAC/PBAC, tenant, and environment**.
4. Distinguish **static secrets**, **dynamic credentials**, **leased secrets**, and **short-lived tokens**.
5. Understand the limits of **rotation, revocation, caching, sessions, and already-issued tokens**.
6. Integrate vaults with **Kubernetes, CI/CD, cloud, PKI, PAM/JIT, IdP/SSO, and SCIM**.
7. Manage **owners, service identities, and Joiner–Mover–Leaver** without breaking legitimate workloads.
8. Design **auditing, backups, disaster recovery, reconciliation, tests, and incident runbooks**.

## 2. Distinguishing Secrets, Credentials, Tokens, Keys, and Access Rights

| Concept | Meaning | Example | Do Not Misunderstand |
|---|---|---|---|
| **Secret** | Confidential data needing protection | DB password, signing private key | Every secret is a password |
| **Credential** | Proof used to authenticate or prove control | API key, certificate + private key | Having a credential grants all rights |
| **Access token** | Proof presented when calling a resource server | OAuth token for payments API | Token works across all audiences |
| **Refresh token** | Credential allowing a client to obtain new access tokens when allowed | Integration refresh token | Deleting local copy means revoked |
| **Private key** | Confidential cryptographic key material | mTLS or private-key JWT key | Public certificates must be hidden like private keys |
| **Certificate** | Document binding a public key to an identity | X.509 TLS leaf certificate | Certificate grants business authorization on its own |
| **Entitlement** | Permission to perform an action on a resource | `payments.write` in tenant A | Vault read grant equals DB write grant |
| **Vault access token** | Credential used to call the vault | Token or workload-auth session | Safe to write into logs |
| **Lease** | Validity window and governance metadata of an issued secret/credential | 30-minute DB credential | Lease expiry always invalidates target immediately |
| **Identity** | Identified human/workload entity | `person-2046`, `service:payments-api` | Username/email is always an immutable ID |

**A vault can protect a credential yet is not the sole source of truth for authorization.** For instance, a vault stores a SaaS API key; the SaaS provider itself decides whether that key remains active and what it may do. True revocation requires **revoking at the SaaS and reconciling**.

### Should User Login Passwords Be Stored in a Vault?

Normally, **do not store user passwords in decryptable form** for application logins. Authentication systems should store properly **hashed and protected password verifiers**, or use passwordless/federation. A credential vault fits **reusable technical secrets for workloads** or **policy-governed privileged credentials**, not storing plaintext passwords of every employee.

## 3. Why Use a Credential Vault Instead of Configuration Files?

An uncontrolled config might contain:

~~~yaml
# ANTI-PATTERN EXAMPLE: never use in production.
payments:
  db:
    username: shared-admin
    password: EXAMPLE-INSECURE-PLACEHOLDER
  thirdPartyApiKey: EXAMPLE-PLAINTEXT-PLACEHOLDER
~~~

Once real values enter Git or images, they spread across **branches, forks, build caches, CI logs, backups, developer workstations, and container registries**. Even after removal from the newest version, history and copies can remain.

### What Problems Does a Vault Solve?

- **Centralizes lifecycle management** of secrets within a defined scope.
- **Encrypts and restricts read access** by human/workload identity.
- **Audits:** who requested which secret, when, and under which policy.
- **Rotation and versioning** for secrets supported by backends.
- **On-demand credential issuance** instead of sharing one org-wide key.
- **Separates environments/tenants** to reduce blast radius on leaks.
- **Coordinated revocation and incident response** with clear accountability.
- **Secret inventory and ownership** supporting access reviews/JML.

### What a Vault Cannot Fix Alone

An app permitted to read a secret **can still leak it via bugs or compromise**. Nor can a vault fix a database role granted **DROP ALL TABLES** when only SELECT is required. Security requires combining **workload identity, target permissions, network isolation, key protection, monitoring, and runtime authorization**.

## 4. Security Objectives of a Credential Vault

| Property | Requirement | Failure Example |
|---|---|---|
| **Confidentiality** | Only authorized principals read secrets | Developer reads production keys outside duties |
| **Integrity** | Prevent unauthorized tampering with secrets/policies | Attacker swaps payment gateway key |
| **Availability** | Legitimate apps fetch credentials when needed | Vault outage prevents all services reaching DB |
| **Authentication** | Verify who is calling the vault | Trusting self-asserted `x-workload-name` headers |
| **Authorization** | Enforce rights over secret paths/actions/versions | Permitted in dev yet reads prod |
| **Accountability** | Sufficient auditing for investigation | Shared root token obscures who retrieved secrets |
| **Lifecycle control** | Create, rotate, revoke, retire on time | Old secrets stay usable after Leaver |
| **Least privilege** | Issue credentials with exact scope and TTL | One global admin key used by every service |
| **Recoverability** | Controlled backup/DR plan | Unable to recover unseal/recovery keys |
| **Verifiability** | Reconcile rights at targets, not just vault | Entry deleted yet API key still works |

Vault security must balance **availability and revocation**. Long caches help survive outages yet extend credential exposure windows; ultra-short TTLs without refresh/retry can trigger outages.

## 5. High-Level Architecture of a Credential Vault

~~~mermaid
flowchart TD
    HR[HRIS / Contract / JML] --> IAM[IAM / IGA / Policy]
    REG[Workload / Asset Registry] --> IAM
    APP[Application / CI Job / Human Admin] --> AUTH[Vault Authentication]
    IDP[IdP / Workload Issuer] --> AUTH
    AUTH --> PDP[Policy Evaluation]
    IAM --> PDP
    PDP -->|Permit| VAULT[Secret Engine / Credential Vault]
    PDP -->|Deny| DENY[Access Denied]
    VAULT --> STORE[(Encrypted Secret Storage)]
    VAULT --> KMS[KMS / HSM / Seal Keys]
    VAULT --> TARGET[Database / Cloud / SaaS / PKI]
    VAULT --> AUDIT[Audit and Metrics]
    TARGET --> OBS[Target Readback / Reconciliation]
    OBS --> IAM
    AUDIT --> IAM
~~~

This is a **reference model**, not a required description of one specific product. Deployments may include multiple secret engines, clusters, HSMs, KMSs, token issuers, proxies, or policy evaluation points.

### Three Boundaries Not to Confuse

1. **Who may call the vault?** Authenticated via human SSO/MFA or trusted workload identity.
2. **Which secrets may they operate on?** Vault policy, path/resource scope, actions, and conditions.
3. **What do retrieved credentials permit?** Privileges at **databases, clouds, SaaS, APIs, or targets**.

**Vault Permit to read a secret does not prove the target Permits every action.** And a **new vault Deny** does not automatically invalidate secrets the client already retrieved earlier.

## 6. Credential Vault vs. KMS, HSM, Password Manager, and IdP

| Component | Focus | Relationship to Credential Vault |
|---|---|---|
| **Credential vault/Secrets manager** | Secret lifecycle, policies, delivery, rotation, leases, auditing | Center of secret lifecycle |
| **KMS** | Encryption keys and cryptographic operations | Can protect vault master/wrapping keys |
| **HSM** | Hardware/boundary protecting and executing key ops | Can hold root keys; does not necessarily store every API key |
| **Password manager** | Managing user/team passwords | Usually focuses on human-retrieved credentials |
| **PAM vault** | Protecting privileged credentials and admin sessions | Can be a form of credential vault with session controls |
| **IdP/SSO** | Identity authentication/federation | Issues assertions to vault; does not store all DB passwords |
| **STS/Token service** | Issues temporary tokens/credentials from trust policies | Can integrate with or replace static secrets |
| **PKI/CA** | Issues, signs, and manages certificates | Vault may store private keys or integrate a PKI engine |
| **IAM/IGA** | Identity, entitlements, reviews, and JML | Decides who/which workloads get vault permissions |

### Encrypting Data Does Not Equal Secret Management

A KMS can encrypt a config file, yet if apps decrypt it and get **the same admin password** across every pod, **shared credentials and lack of lifecycle** persist.

### Secret Managers and Password Managers May Overlap

An organization may use a password vault for break-glass admins and a secrets manager for workload API tokens. Define **purpose, audience, operation rights, auditing, and rotation mechanisms** for each rather than assuming one tool is the source of truth for everything.

## 7. Classifying Secrets Requiring Management

| Secret/Credential | Consumer | Specific Requirements |
|---|---|---|
| **Database password** | Service or DBA | Narrow role, password rotation, pool refresh |
| **Cloud access key** | Legacy workload | Prioritize migrating to federation/temporary roles |
| **OAuth client secret** | Confidential client | Scoped to right client; rotate/revoke at AS |
| **OAuth refresh token** | Authorized app/connector | Protect rotation/reuse detection and token family |
| **SaaS API key/PAT** | Integration/bot | Scope, owner, vendor-side expiry/revocation |
| **SSH private key** | Automation/admin | Key custody, `authorized_keys`/cert expiry |
| **TLS private key** | Web server/mTLS workload | CA issuance, rotation, certificate chain |
| **Code-signing private key** | Release pipeline | Artifact signing, key protection/SoD |
| **Encryption key/wrapping key** | Data encryption service | KMS/HSM separation and key policies |
| **PAM root/admin password** | Privileged session | Checkout approval, rotation, session auditing |
| **Webhook signing secret** | Service integration | Request verification, dual-key rotation window |
| **Device bootstrap credential** | Device enrollment | One-time/bound credentials, expiry |
| **Service account token** | Kubernetes/workload | Audience, projected/short-lived tokens |
| **Secret-less configuration** | App using managed identity | Avoids storing static passwords |

**Not every environment variable is a secret.** Ports, timeouts, or public endpoints do not belong in a vault just to add complexity. Still, assess **any values capable of authenticating or decrypting data**.

## 8. Secret Inventory and Authoritative Metadata

Operations need to know **who owns a secret, what it serves, and on which target**, not just a path holding bytes.

~~~json
{
  "secretId": "secret:payments-db-writer",
  "vaultPath": "teams/payments/prod/db/writer",
  "ownerTeamId": "payments-platform",
  "consumerWorkloadIds": ["service:payments-api"],
  "targetSystem": "payments-db",
  "environment": "production",
  "tenantId": "org-vn",
  "secretType": "DATABASE_CREDENTIAL",
  "lifecycleState": "ACTIVE",
  "riskTier": "HIGH",
  "rotationPolicyRef": "db-prod-rotation-v3",
  "lastRotatedAt": "2026-11-23T02:00:00Z",
  "nextReviewAt": "2027-01-15T00:00:00Z",
  "sourceVersion": 7
}
~~~

This is an **illustrative metadata schema**, not a required format for a specific vault. Never put raw passwords or private keys into the catalog.

### Metadata to Maintain

- Stable **Secret ID**, path, and namespace.
- **Owner team / sponsor**, accountability relationships, and escalation.
- **Target service** and account/role controlled by the credential.
- Specific **consumer identities**; not just an “all-services” group.
- **Environment, tenant, region, and data classification**.
- **Credential type**, privilege level, and purpose.
- **Expiry/rotation, revocation method, and dependencies**.
- **Source of truth and source version**.
- **Audit policy and access review frequency**.
- **Status**: proposed, active, suspended, retiring, retired.

### Ownership Does Not Mean Reading Raw Secrets

An **owner team** can review policies and request rotations without direct read access to production private keys. This enforces separation of duties and lowers risk.

## 9. Authenticating to the Vault: Human, Workload, and Machine

Before a vault issues credentials, clients must prove their identity.

| Subject | Typical Method | What Must Be Verified |
|---|---|---|
| **Human administrator** | IdP/SSO + MFA | Subject, groups, auth context, current employment |
| **CI/CD job** | OIDC job assertion/federation | Issuer, repository, environment, ref/workflow, audience |
| **Kubernetes workload** | ServiceAccount bound token/identity federation | Cluster/issuer, namespace, workload, audience |
| **Cloud VM/serverless** | Managed/instance identity | Platform-issued proof, workload role binding |
| **mTLS client** | Certificate/identity attestation | Trust chain, SAN/SPIFFE ID, EKU, and validity |
| **Legacy app** | AppRole/secret-based bootstrap per product | Protect bootstrap credential, TTL, binding, rotation |
| **Device** | Device certificate/attestation | Asset, owner, trust domain, and state |

### The Bootstrap Problem

A tough question: **where does an application get its very first credential to access the vault?** If a **long-lived vault root token must sit in Git**, the system has merely relocated the security problem.

A better option when supported is using **platform-verified workload identity** to obtain short-lived vault tokens. If a bootstrap secret is unavoidable, govern its issuance channel, one-time/bound usage, TTL, rotation, and stronger protections than the target credential.

### Logging In Does Not Grant Secret Read Rights

An employee authenticated cleanly by the IdP cannot automatically read every secret in the vault. The vault must also check **authorization over path/action and JML status**.

## 10. Vault Authorization: Least Privilege by Action and Resource

A vault may support distinct operations:

- **Read** secret or credential response.
- **List** metadata/paths if permitted.
- **Create/Update** versions or configuration.
- **Delete/Destroy** versions per deployment model.
- **Generate** dynamic credentials.
- **Renew/Revoke** leases/tokens if authorized.
- **Manage policies/auth methods**.
- **Rotate** secrets or backend role configs.
- **Audit/administrative operations**.

**Do not bundle read, write, policy admin, and audit-admin into one shared role** simply because a user “manages the service.”

### Illustrative Policy Matrix

| Principal | Path/Scope | Permissions | Conditions |
|---|---|---|---|
| **payments-api prod** | `payments/prod/db/writer` | Generate/Read as needed | Workload identity + prod |
| **reports-job prod** | `reports/prod/storage/reader` | Read/Generate | No payments access |
| **Payments owner** | `payments/prod` metadata | List/Review/Request rotation | Human SSO + MFA |
| **Security approver** | Privileged secret policy | Approve exceptions | No self-checkout bypassing SoD |
| **Vault operator** | Platform health/HA | Operate | No default secret content read |
| **Auditor** | Redacted audit events | Read audit | No raw credential read |
| **CI staging** | `payments/staging/deploy` | Limited read | Cannot access production |

### Reference Policy (Not Product Syntax)

~~~yaml
policyId: payments-prod-db-read-v2
subject:
  workloadId: service:payments-api
  environment: production
resource:
  namespace: teams/payments
  path: prod/db/writer
actions:
  - generateCredential
conditions:
  ownerTeamActive: true
  workloadState: ACTIVE
  audience: vault.production.example.org
  maxLeaseSeconds: 1800
denyIf:
  - crossTenant
  - suspendedOrRetired
~~~

**The policy above is a conceptual model.** Map it to real syntax and verify conditions are actually enforced by the engine; writing `ownerTeamActive` in YAML without a PIP/PEP checking it has zero security effect.

## 11. Namespaces, Paths, Environments, and Tenant Isolation

Structured paths clarify ownership and scope:

~~~text
org-vn/
  teams/
    payments/
      prod/db/writer
      prod/api/webhook-signing
      staging/db/reader
    analytics/
      prod/reports/storage-reader
~~~

### Naming and Namespace Rules

1. Separate **production, staging, and development** by policy and trust boundaries.
2. Separate **tenants/customers** if required by risk or obligations.
3. Separate **service purposes**; never share one credential across unrelated workloads.
4. Attach **owner** and lifecycle metadata, not just folders.
5. Avoid arbitrary paths embedding emails, credentials, or unnecessary PII.
6. Never rely on path naming to authenticate principals; still enforce **vault policies**.
7. Check which paths **wildcard/prefix access** actually reaches.
8. Restrict **list permissions**, because sometimes even secret names are sensitive.

### Failure Example

A policy granting all workloads under `teams/payments/` read access including `payments/prod/admin/root-key` can exceed business needs. Path names are not security by themselves; permissions must follow **exact resource scope and required actions**.

### Multi-Layered Tenant Isolation

Vault path policies do not replace tenant isolation in **databases, APIs, and clouds**. A tenant A credential accepted by a target for tenant B's data is an authorization bug at the target, even if the secret lived in the right vault path.

## 12. Encryption at Rest, Encryption in Transit, and Envelope Encryption

**Encryption at rest** protects stored data against access lacking proper keys. **Encryption in transit** protects communication with the vault and targets, typically via TLS/mTLS.

### Envelope Encryption Model

~~~mermaid
flowchart LR
    S[Plaintext secret in protected processing zone] --> ENC[Encrypt with Data Encryption Key]
    DEK[DEK] --> ENC
    ENC --> CT[(Encrypted secret blob)]
    DEK --> WRAP[Wrap DEK with KEK]
    KEK[KMS/HSM Key Encryption Key] --> WRAP
    WRAP --> WDEK[(Wrapped DEK)]
    CT --> REC[Stored record]
    WDEK --> REC
~~~

In this model:

- **Data Encryption Key (DEK)** encrypts secrets.
- **Key Encryption Key (KEK)** protects the DEK.
- **KMS/HSM** can manage the KEK or required cryptographic operations.
- The vault enforces policy/authn/audit before decrypting/serving data.

This is a conceptual diagram; real products vary in key handling, transactions, and storage engines.

### What Encryption Does Not Solve

- An authorized principal gets compromised and reads secrets.
- Vault policy permits too many readers.
- Secrets are delivered to an app and then logged.
- Passwords were copied into out-of-scope backups.
- Credentials remain active at targets after vault deletion.
- Vault root/admin tokens are leaked.

**Encryption must pair with authorization, secure delivery, auditing, and revocation**, not serve as standalone proof that secrets are safe.

## 13. Key Custody, Unseal, and Recovery

Some vault systems require **seal/unseal** or equivalent mechanisms to control when root keys can decrypt data. Depending on the product, implementations may use **KMS auto-unseal, HSMs, recovery keys, or multi-share threshold governance**.

### Principles

- Never store all **unseal/recovery material** together in one unprotected place.
- Separate infrastructure operators from key-recovery custodians under SoD where needed.
- Maintain **tested recovery procedures**, not just encrypted data backups.
- Minimize how often operators view key material.
- Block logs, screenshots, and tickets containing recovery material.
- Control permissions to edit **KMS key policies, vault auth methods, and audit configurations**.
- Define handling when KMS access drops, keys are disabled, or HSMs are unavailable.
- Require approved, audited changes for operations affecting the trust root.

### Backing Up Data Does Not Guarantee Vault Recovery

Backing up encrypted storage without **decryption keys or trust/auth config** can leave backups unusable. Conversely, storing ciphertext alongside recovery keys in the same place amplifies impact on compromise.

**Backup/DR procedures must test end-to-end recovery**, without turning test environments into unprotected copies of production secrets.

## 14. Secret Engines: Storing Static Secrets vs. Issuing Dynamic Credentials

Two common patterns:

| Pattern | How It Works | Key Risks |
|---|---|---|
| **Static secret storage** | Vault stores an existing secret and returns it to authorized principals | Secret copied; rotation must update target |
| **Dynamic credential issuance** | Vault/backend creates fresh credentials per request/role | Depends on target APIs, lease/revocation, and capacity |
| **Brokered access** | Vault/PAM mediates operations without exposing passwords to users | Broker/session controls require protection |
| **Cryptographic operation as a service** | Client requests sign/decrypt without exporting keys | Policies on operations/keys must be tight |
| **PKI/Certificate issuance** | CA/engine issues short-lived certificates per profile | Mis-issuance, trust, and revocation behavior |
| **Token exchange/federation** | Uses workload assertions to obtain target credentials | Overly broad issuer/subject/audience trust |

### Static Credential Example

A service uses a managed database credential stored in the vault. The vault enforces read access and serves the current version. On rotation, the system must **change the password at the database** and ensure the service picks up the new version.

### Dynamic Credential Example

When a service needs database reads, the vault uses authorized backend privileges to create a **temporary DB user/credential**, scoped by role and TTL, and issues it to the service. When the lease expires, the vault attempts to revoke the credential at the database via engine mechanisms.

**Dynamic does not automatically mean absolute safety**: if the temporary role is overly broad, the secret leaks, or backend revocation fails, risk remains.

## 15. Static Credential Lifecycle

A static secret typically passes through:

~~~mermaid
flowchart TD
    P[Propose credential] --> OWN[Owner, target, scope and policy]
    OWN --> CREATE[Generate securely / create at target]
    CREATE --> STORE[Store protected version in vault]
    STORE --> USE[Authenticated workload fetch]
    USE --> ROT[Scheduled or risk-triggered rotation]
    ROT --> DEPLOY[Update consumers / target]
    DEPLOY --> VERIFY[Verify active credential and old one denied]
    VERIFY --> USE
    USE --> RETIRE[Retire service / revoke access]
    RETIRE --> DISABLE[Disable credential at target]
    DISABLE --> CLEAN[Remove copies, cache, vault entry as appropriate]
~~~

### Key Steps

1. Identify **target account/role**, not just a secret name in the vault.
2. Generate credentials per policy, avoiding shared or predictable values.
3. Record vault metadata and owner without putting passwords in tickets.
4. Grant **read** only to authorized principals.
5. Design rotations with **rollback plans that never broaden rights**.
6. Identify which consumers still depend on old credentials.
7. On retirement, **disable/delete credentials at the target** prior to or alongside cleanup.
8. Verify target Denies old credentials via safe tests.

**Deleting a key from the vault cannot erase prior copies in pods, CI artifacts, or backups.** To cut access, revoke where the credential is verified.

## 16. Dynamic Credentials and Service Privileges

A dynamic secret engine can issue **expiring database usernames/passwords**, or cloud credentials under approved roles.

### Typical Flow

~~~mermaid
sequenceDiagram
    participant APP as payments-api
    participant ID as Workload Identity
    participant V as Credential Vault
    participant DB as Database
    APP->>ID: Obtain workload assertion for right audience
    ID-->>APP: Short-lived assertion
    APP->>V: Authenticate with assertion
    V->>V: Check subject, path, role, lifecycle
    APP->>V: Request DB credential for payments role
    V->>DB: Create restricted temporary database principal
    DB-->>V: Credential / account metadata
    V-->>APP: Credential + lease metadata (protected channel)
    APP->>DB: Authorized queries
    V->>DB: Revoke/expire credential per lease policy
    DB-->>V: Revoke outcome
~~~

### Benefits

- Avoids multiple services sharing one DB password.
- **Per-workload/per-lease identity** improves traceability.
- Narrows the useful lifetime of credentials.
- Issues the exact needed role.
- Reduces carrying permanent secrets in deployments.

### Limitations

- **Backend role mapping** must be exact: temporary users must not get DBA roles if read-only suffices.
- Database user/connection counts have limits; capacity planning is needed.
- Lease expiry does not guarantee **in-flight queries or connection pools** terminate immediately in every product.
- If the engine fails to revoke due to network/permission errors, target credentials can linger.
- Must handle service restarts, renewals, and credential refreshes without cascading outages.

**Dynamic credentials work best alongside per-target authorization, reliable revocation, and readback.**

## 17. Leases, TTLs, Renewal, and Revocation

A **lease** tracks authorization to use a vault-issued secret/credential, typically including **lease ID, expiration, renewable flag, and policy**.

### Distinct Milestones

| Milestone | Meaning |
|---|---|
| **IssuedAt** | Credential generated or returned |
| **Vault token expiry** | Token permitting client to call the vault expires |
| **Secret lease expiry** | Engine-managed credential lease expires |
| **Target account expiry** | Target stops accepting the credential |
| **Consumer cache expiry** | App must stop using cached copy |
| **Application session expiry** | App/TLS/DB connection session ends |
| **Owner relationship expiry** | Human/workload subject loses basis |

**These milestones do not always align.** For instance, the vault lease expires at 10:00 yet the target fails to drop the DB user due to a connector error; connection pools keep running. Never read lease state alone and conclude access is gone.

### Renewal Operations

A service can request lease renewal while eligible and supported by the backend. The system must verify **workload lifecycle, identity version, and current policy** before renewing; never let continuous refreshes turn a lease into infinite access.

### Revocation

- Revoke **vault login token**: blocks client from calling the vault further.
- Revoke **lease**: instructs secret engine to clean up target credential.
- Revoke **target account/API key**: verifier will reject the credential.
- Terminate **sessions/connections**: cuts existing sessions using the credential.
- Revoke **entitlement**: reduces permissions/roles exploitable by the credential.

**These are distinct actions**, requiring verification according to each system's capabilities.

## 18. Secure Credential Retrieval Flow for Workloads

A workload should use a platform-verified identity to fetch temporary credentials.

~~~text
1. Workload instance is deployed from an approved source.
2. Platform/issuer issues a workload assertion with exact audience.
3. Workload presents assertion to vault over TLS.
4. Vault verifies issuer, signature, subject, audience, and validity.
5. Vault maps identity to approved policy.
6. Workload requests only the scoped secret/role.
7. Vault checks path/action/tenant/environment/lifecycle.
8. Vault returns credential over protected channel and logs audit metadata.
9. Workload uses credential at target under separate RBAC/ABAC.
10. On lease expiry/retirement/incident, revoke credential and verify target.
~~~

### What Not to Do

- Embed **root tokens** or wildcard cloud admin keys in images.
- Share the same vault credential across all pods in a cluster.
- Pass **raw vault tokens** in URL query parameters.
- Print responses containing private keys into CI logs.
- Cache secrets in local files without ownership/TTL.
- Trust identities from client-supplied headers or environment variables.
- Grant vault read on **`prod/`** to a pipeline running only staging.

**Workload authentication and secret authorization are separate checks.** A valid ServiceAccount does not automatically get to read another service's database credentials.

## 19. Secure Delivery: How Do Secrets Reach Applications?

The vault must deliver secrets to consumers, which is a **high-risk boundary**.

| Method | Advantages | Risks / Limitations |
|---|---|---|
| **API fetch on demand** | Fetches when needed, manages TTL/version | Token/client SDK and network must be protected |
| **Ephemeral file/volume** | App reads like a file, easy reload | File permissions, mount lifecycle, cleanup |
| **Sidecar/agent** | Offloads auth/renewal/templating to agent | Sidecar compromise, shared volume, token trust |
| **Environment variable** | Simple, supports legacy apps | Can leak via debug/process inspection/dumps |
| **Kubernetes Secret sync** | Many apps already consume K8s Secrets | Secret becomes a copy with separate lifecycle/permissions |
| **In-memory integration** | Minimizes disk writes | Memory dumps and in-process XSS/bugs still pose risk |
| **Brokered operation** | Avoids exporting credentials when possible | Broker must enforce actions/SoD and audit |

### A Generally Sound Path

Workload uses platform identity to authenticate to vault → agent/SDK receives TTL-scoped credential → delivers to process via **the least-exposed channel supported by the app** → app refreshes before expiry → target revokes or updates rights when basis ends.

### There Is No “Completely Invisible Secret” Once Given to an App

If a process can read a secret, code running inside that process, a privileged debugger, or an attacker compromising the process can use or steal it. **Hardening, runtime isolation, permissions, egress controls, detection, and rotation** are required.

## 20. Vaults and Kubernetes: ServiceAccounts, CSI, and Kubernetes Secrets

In Kubernetes, workloads can use **bound ServiceAccount tokens** or workload identity federation to authenticate to a vault.

### Common Integration Patterns

- **Vault agent/sidecar** fetches secrets and writes to a controlled shared volume.
- **Secrets Store CSI Driver/provider** mounts external secrets as volumes per provider capabilities.
- **External Secrets operator** syncs secrets into Kubernetes Secrets.
- **Application SDK** calls the vault directly when needed.
- **Workload identity + STS** minimizes static bootstrap tokens.

### Diagram

~~~mermaid
flowchart LR
    POD[Pod: payments-api] --> SA[Projected SA token]
    SA --> V[Vault Auth Method]
    V --> P[Scoped Vault Policy]
    P --> AGENT[Agent / CSI / SDK]
    AGENT --> APP[App Credential Use]
    APP --> DB[(Target Database)]
    K8S[Kubernetes API / RBAC] --> AGENT
~~~

### Specific Checks Needed

1. Which Kubernetes **ServiceAccount** attaches to the pod, and in which namespace/cluster?
2. Does the vault verify token **issuer, audience, and subject**?
3. Which pods are permitted to mount secret volumes?
4. Can users with **Kubernetes Secret read** access inspect secret copies?
5. Are **etcd encryption at rest**, Kubernetes RBAC, and auditing enforced for Secrets?
6. Is reload/rotation from external vault to pod implemented properly?
7. When a pod is deleted, **is the target credential revoked** or does it linger?
8. Can staging workloads read production secrets via wildcard policies?
9. Do admission policies prevent pods from arbitrarily attaching privileged ServiceAccounts?
10. Are secrets in volumes unintentionally backed up or snapshotted?

**A Kubernetes Secret is not equivalent to a complete credential vault.** It is a sensitive data object in Kubernetes that can be encrypted at rest and RBAC-controlled, yet still requires external rotation, ownership, target revocation, and additional auditing depending on the system.

## 21. Vaults in CI/CD: Keeping Secrets Out of Pipeline Logs

Pipelines often need tokens to **pull private dependencies, sign artifacts, or deploy**. This is a frequent leak point across logs, build artifacts, and runners.

### Control Model

1. CI platform issues a **job identity** assertion with trusted claims.
2. Vault verifies **issuer, audience, repository, workflow, ref/environment** per policy.
3. Job receives secrets or credentials **only for the step needing them**.
4. TTL never exceeds job duration needs.
5. Secrets are never printed to logs, `set -x`, exception stacks, or uploaded to artifacts.
6. Runners isolate **trusted deploy jobs** from **untrusted pull requests**.
7. After the job, credentials expire/revoke per target capability.
8. Audits correlate requests to pipeline/job/commit and authorized actors.

### Conceptual Policy Example for a Deploy Pipeline

~~~yaml
policyId: deploy-payments-prod
principal:
  issuer: https://ci.example.org/oidc
  subject: repo:example/payments:environment:production
  audience: vault.production.example.org
allowed:
  - action: generateCredential
    resource: teams/payments/prod/deploy
conditions:
  trustedEnvironment: production
  approvedWorkflow: deploy-payments
  ttlSecondsMax: 900
  changeApprovalRequired: true
~~~

This policy is **illustrative**, not syntax for GitHub Actions, GitLab CI, or a specific vault product. In practice, verify which claims are **signed and guaranteed by the issuer**; never trust self-declared workflow inputs.

### Special Risk of Forks/PRs

An untrusted pull request can execute attacker code. If that job is permitted to fetch production credentials, the vault becomes an authorization dispenser for untrusted code. **Block via identity claims/trust policies and pipeline permissions**, not merely hiding secrets in logs.

## 22. OAuth, OIDC, and Tokens in a Credential Vault

An integration may use:

- **OAuth client secret** to authenticate a confidential client.
- **Private-key JWT signing key** instead of a shared client secret where appropriate.
- **Refresh token** to obtain new access tokens.
- Short-lived **access token** to call APIs.
- **OIDC ID token** in login federation, generally not stored in vaults as shared credentials.

### Distinguishing Stored Tokens vs. On-Demand Issued Tokens

| Type | Appropriate Strategy by Use Case |
|---|---|
| **OAuth client secret** | Store in vault; rotate/revoke at authorization server |
| **Private-key JWT key** | Keep in KMS/HSM/vault-backed signing where possible |
| **Refresh token** | Strong protection; rotation, reuse detection, revocation, and client binding |
| **Access token** | Short TTL; controlled caching, never shared in logs |
| **ID token** | RP validates exact issuer/audience; never use as API bearer |
| **Vault access token** | Separate TTL/scope; never treat as app user token |

### An Important Example

The vault deletes a **CRM connector's refresh token**, yet the authorization server never received a revocation. If an attacker already copied it earlier, they can keep minting new access tokens **if the AS still accepts the token**.

Thus **deleting a stored copy is not revoking at the issuer**. Similarly, revoking a refresh token does not automatically invalidate unexpired access tokens at resource servers. Evaluate **token families, rotation, introspection, audience, expiry, and resource-side authorization**.

### ID Tokens Differ from Access Tokens

**OIDC ID tokens** are primarily for clients to verify an authentication event; never send them to APIs as arbitrary bearer credentials. OAuth access tokens target resource servers and must still verify **scopes, audiences, and per-resource rights**.

## 23. PKI, SSH, and Private Keys in a Vault

A credential vault may manage or integrate with a **Certificate Authority/PKI, KMS, HSM, or SSH certificate service**.

### Approaches

| Use Case | Approach | What Must Be Checked |
|---|---|---|
| **TLS/mTLS private key** | Local non-exportable key, vault/KMS-backed key, or cert issuance | SAN/EKU, identity, key protection |
| **X.509 certificate** | CA issues certificate per CSR/attestation | Enrollment authorization and expiry |
| **SSH automation** | Short-lived SSH certificates or governed key pairs | Host/user principals, TTL, authorized roles |
| **Code signing** | Private signing key in HSM/KMS/vault-backed crypto | SoD, artifact provenance, auditing |
| **Encryption key** | KMS/HSM/key engine | Key usage, versions, rotation, and access policies |

### Certificates Are Not Secrets in the Same Sense as Private Keys

A leaf certificate usually holds a **public key and metadata**; its paired private key is the secret needing special protection. Production private keys should not be stored as arbitrarily downloadable files if keys can be generated/held in hardware or where used.

### PKI Issuance Differs from Secret Fetching

A workload can **submit a CSR** to receive a certificate **without uploading its private key to the vault**. A better approach when feasible is keeping the private key on the workload/hardware and exchanging only the public key/CSR with the CA. The vault can govern policies, issuers, and certificate lifecycles without holding every service's keys.

### Revocation

When a certificate is revoked, check **CRL/OCSP or trust/authorization controls**, along with already-established TLS connections. For SSH certificates, verify trusted CAs/principals/expiry and open sessions. **Deleting a private key from the vault does not automatically drop open connections.**

## 24. Credential Vaults and PAM/JIT

**Privileged Access Management (PAM)** often relies on credential vaults to protect privileged accounts and constrain access sessions.

### Typical Modes

| Mode | How It Works | Credential Exposure Level |
|---|---|---|
| **Credential checkout** | Approved user retrieves password/key for a limited period | User can view and copy it |
| **Brokered session** | PAM applies credential in backend; user connects via broker | Can reduce user visibility of secrets |
| **Password rotation after use** | Changes credential after checkout/session | Reduces reuse capability |
| **JIT/PIM activation** | Activates role for a limited window per policy | Can avoid standing credentials |
| **Break-glass access** | Pre-controlled emergency path | Requires alerts, limits, and post-review |

### Separation of Duties

- The person **requesting** access should not be the **approver** if SoD prohibits it.
- Someone permitted to **edit vault policies** should not automatically be able to **read all secrets**.
- CA/root key administrators must not bypass approval controls unilaterally.
- Security approvers assess risk/guardrails; resource owners verify business need.
- Auditors can inspect **metadata/audits** without extracting credentials.

### Does a Closed PAM Session Mean the Secret Is Safe?

If the user viewed or copied the password earlier, **closing the PAM session alone** does not prove the old password is unusable. You may need to **rotate/revoke target passwords**, close local SSH/RDP/DB sessions, and verify rights.

## 25. Break-Glass: Emergency Access When Vault/IdP Is Down

**Break-glass** is a fallback mechanism for recovering infrastructure when normal login paths fail.

### Objectives to Balance

- **Ability to recover** when IdP, vault cluster, or network fails.
- **No permanent unmonitored backdoor**.
- **Owner, approver, or multi-party control** where appropriate.
- **Usage duration limits, alerts, auditing, and post-incident reviews**.
- Credentials protected with post-use rotation procedures.
- Periodically tested under simulated outage conditions.

### Example

The production vault suffers an outage and its key-storage component needs a restart. Security pre-designed **separately governed recovery credentials**. Authorized operators execute the runbook, recording actor and justification. Once service recovers, the team **reconciles, rotates any exposed credentials if needed, revokes temporary rights, and audits**.

**Never paste a root token into a public wiki as “break-glass.”** Nor should emergency recovery depend entirely on the very IdP/vault that is down if its goal is recovering those services.

## 26. Rotation: Zero Disruption Without Infinite Old Secrets

**Rotation** replaces credentials/secrets on schedule, on owner change, on suspected exposure, or per policy.

### Safe Workflow for Static Database Passwords

~~~mermaid
flowchart TD
    START[Rotation scheduled or risk-triggered] --> PRE[Verify target, owner, consumers]
    PRE --> CREATE[Create new credential / second account if supported]
    CREATE --> STORE[Store new version securely]
    STORE --> ROLL[Roll out to consumers]
    ROLL --> TEST[Test connectivity and required permissions]
    TEST -->|Pass| CUT[Disable old credential at target]
    TEST -->|Fail| FIX[Diagnose without logging secret]
    FIX --> ROLL
    CUT --> OBS[Readback / negative test old credential]
    OBS --> CLEAN[Expire old cache and controlled cleanup]
~~~

### Decision Points

1. Does the target support **two concurrent credentials**?
2. If only one password exists, how to prevent outages between target change and app reload?
3. Do **connection pools or long-running jobs** still hold the old credential?
4. Does the new secret have the **exact desired permissions**, not accidentally broader?
5. Is there a rollback plan that **never restores compromised credentials**?
6. Do owners/Security need to approve production signing key changes?
7. When must the old credential be cut and verified unusable?
8. Is there auditing from rotation event through verification?

### Rotation Does Not Equal Revocation

Rotation can create a **new version** while the old credential remains active. Without a **target disable/revoke step** at cutover, multiple active keys enlarge the attack surface.

### Signing Key Rotation

For JWT signing keys or certificate trust, manage **key identifiers, distribution windows, token TTLs, and verification behavior**. Never delete public verification keys immediately while valid tokens remain in flight; yet never keep old private signing keys too long or continue signing with compromised keys.

## 27. Secret Versioning, Rollback, and Concurrency

A vault storing static secrets may retain multiple **versions** for rotation, recovery, or audit.

### Metadata to Distinguish

- **Current version:** version apps should fetch.
- **Previous version:** prior version, potentially needed during cutover.
- **Disabled/deleted version:** vault disallows fetching per policy.
- **Destroyed version:** version data permanently purged if supported by product.
- **Target state:** is the corresponding credential still active at the database/SaaS?
- **Consumer observed version:** version actually loaded and used by the app.
- **Rotation generation:** fencing marker preventing stale jobs from overwriting new versions.

### Dangerous Rollback Bug

- 09:00 old key detected leaked, rotated to version 8.
- 09:05 target revokes version 7.
- 09:10 a deployment rollback pulls **version 7** from cache/backups.
- 09:11 the app breaks—or worse, the system is reconfigured to reactivate the old key.

**Application rollbacks must never roll back security state.** Enforce versions, target revocations, and policies before redeploying.

### CAS/Optimistic Concurrency

When two rotation jobs update a secret simultaneously, use **compare-and-set/version checks** per product capabilities to avoid lost updates or promoting stale versions back to current.

## 28. Revocation: Deleting a Secret from the Vault Is Not Revoking the Credential

When revoking, identify **where the credential is verified and where permissions are enforced**.

| Revoked Entity | Effect | Remaining Steps Needed |
|---|---|---|
| **Vault token** | Blocks principal from calling vault with that token | Check retrieved secrets and issued leases |
| **Vault ACL/policy** | Blocks new vault operations | Old credentials at targets may persist |
| **Static API key entry** | Vault stops returning the key | Revoke key at SaaS/API issuer |
| **Database user/password** | Target rejects new logins | Handle live connections/sessions |
| **Dynamic lease** | Engine requests target credential revocation | Read back actual target state, check errors |
| **OAuth refresh token** | AS stops issuing new access tokens | Handle unexpired access tokens |
| **OAuth access token** | RS must reject per mechanism | Introspection/denylist/short TTL per architecture |
| **TLS/SSH private key** | Stops issuing/reading key in vault | Revoke certificates, trust/`authorized_keys`, sessions |
| **Cloud role** | Current permissions removed | Assumed credentials/sessions may stay valid |
| **Human vault entitlement** | Person can no longer fetch new secrets | Rotate secrets that person might have known |

### Principle for Judging Success

**Revocation success** must rest on **observed access at the target**, not merely task queues, API acknowledgments, or vault entries.

For example, a Leaver employee previously read a production API key. Even if vault policy is removed instantly, copied keys stay usable until **the SaaS issuer revokes the key and resource servers reject requests**. Thus, **Leaver can entail rotation and target revocation** based on risk.

## 29. Vaults and Human Joiner–Mover–Leaver Lifecycles

### Joiner

When an employee joins:

1. HRIS/contract source specifies **`personId`, `relationshipId`, department, and `effectiveAt`**.
2. IdP/SSO and MFA enroll per policy.
3. IAM grants **vault metadata/read/rotate** duties as needed, never default root access.
4. Production secret access requires explicit **business/security approvals**.
5. SoD checks conflicts across **requesting/approving/reading/editing policies**.
6. Audits record entitlement grants; never email secrets during onboarding.

### Mover

When changing roles/teams:

- Revoke permissions on old namespaces and secrets.
- Update secret ownership if duties transfer.
- Review secrets the person previously could read.
- If warranted, **rotate target credentials** to end copy usability.
- Grant new permissions via valid access requests/approvals.
- Prevent old and new roles from accumulating into dual-domain production read access unnecessarily.

### Leaver

When a relationship terminates:

1. **Disable IdP/SSO**, stopping new logins.
2. Revoke **vault sessions/tokens, policy grants, and credential checkouts** tied to the ended relationship.
3. Identify production secrets the person **could have read or exported**.
4. Rotate/revoke at **targets** based on risk and capability, not just deleting vault ACLs.
5. Close PAM/JIT sessions; handle separately issued API/SSH keys.
6. Transfer ownership and escalation for remaining valid systems.
7. Reconcile residual rights across vault, apps, cloud, and local systems.

### Rejoiners and Multiple Relationships

A returning person does not automatically regain prior vault read permissions, even with the same email. Anchor on **stable `personId` and new `relationshipId`**. If someone holds multiple contracts, bind permissions to the right basis and prevent cross-tenant/relationship bleed.

**Admin Leaver does not mean deleting all secrets of production services.** Cut the departing person's access while valid workloads continue under new owners and protected credentials.

## 30. Workload Lifecycle: Create–Change–Retire and Owner Handoff

**Workload identities** such as microservices, bots, pipelines, or devices have their own technical lifecycles:

| Event | Vault Tasks | Target Tasks |
|---|---|---|
| **Create/Register** | Bind workload ID, owner, allowed paths | Create narrow role, required secrets |
| **Activate** | Allow auth from trusted issuer and issue credentials | Permit exact actions/resources |
| **Scale/Redeploy** | Short-lived tokens/leases for new instances | Never open global access just for scaling |
| **Change scope** | Review policy, remove old paths, version | Update target permissions |
| **Owner Mover** | Transfer owner/approval route, review secret exposure | Confirm workload still needs rights |
| **Owner Leaver** | Revoke human access and rotate when needed | Do not blindly delete live services |
| **Suspend/Compromise** | Block token/lease issuance | Deny risky actions and revoke creds |
| **Retire** | Disable auth binding, stop renewals, clean versions | Drop accounts/revoke API keys, close sessions |
| **Recreate with new identity** | Fresh enrollment and approvals | Never inherit old workload rights by default |

### Common Mistake

A workload is marked **RETIRED**, yet an automation job from an old manifest keeps generating **new vault tokens** and re-provisioning DB accounts. Check **current `sourceVersion`, generation/fencing, and idempotency** before granting/renewing.

### Human Admin Rights Differ from Workload Runtime Rights

An engineer may own `payments-api` without needing to read raw production DB passwords. The workload has permission to generate DB credentials, while the human only has rights to **review policies/rotate/diagnose** per SoD.

## 31. IdP, SSO, SCIM, and Access Reviews in Vault Governance

### IdP/SSO

The IdP authenticates vault admins and may pass groups and assurance. Yet **an active IdP session does not prove the user can still read secrets** after Mover/Leaver. The vault must update policies and terminate sessions via supported mechanisms.

### SCIM Provisioning

SCIM syncs **Users/Groups** with supporting apps. A vault product may integrate groups/entitlements via custom connectors, yet **SCIM is not a secret-management or universal API-key revocation protocol**. Disabling a SCIM User in a SaaS app does not automatically invalidate vault tokens issued to automation.

### Access Requests

Reading production secrets may require manager, resource owner, and Security approvals. Valid requests should state **secret category, purpose, scope, duration, and revocation method**.

### Access Reviews

Periodically confirm:

- Who still holds **read/list/write/rotate** rights on secrets?
- Which workloads still receive tokens/leases?
- Which secrets are dormant or ownerless?
- Are there root/wildcard or cross-tenant permissions?
- Do secrets have local/CI/Kubernetes copies?
- Are access exceptions still valid?
- Are credentials retired in the vault yet still active at targets?

**A review decision of RETAIN must not reinstate vault access revoked by Leaver.** Verify current versions and active relationships.

## 32. SoD, Approvals, and Exception Policies

Credential vaults hold assets capable of unlocking high privileges, requiring proper separation of duties.

### Sensitive Permission Pairs

| Combination | Risk | Control |
|---|---|---|
| **`editVaultPolicy` + `approveOwnPolicy`** | Self-escalating permissions | Independent review/SoD |
| **`manageKMSKey` + `disableAudit`** | Covering up key tampering | Guardrails and immutable auditing |
| **`checkoutRootCredential` + `approveOwnCheckout`** | Uncontrolled root access | Independent PAM approval |
| **`modifyTargetAccount` + `certifyOwnAccess`** | Creating and legitimizing grants | Resource owner certification |
| **`editCIWorkflow` + `readProdDeploySecret`** | Untrusted code reading secrets | Trust-bound CI identity and SoD |
| **`issueSigningKey` + `publishArtifact`** | Bypassing release controls | Signing approval and provenance |

**A combination is an SoD conflict only when policy defines it by scope and accountability.** Not every pair of adjacent actions must be universally banned.

### Controlled Exceptions

An exception needs:

- Authorized **risk owner/approver**.
- **Subject, secret scope, target action, and duration**.
- Business justification and why a narrower option fails.
- **Compensating controls**: session brokers, dual control, enhanced auditing, JIT.
- **Automatic expiry/review** mechanisms.
- Verification it does not breach hard security guardrails.

**`PENDING_EXCEPTION` must never be treated as `APPROVED`.** Expired exceptions must not be extended by stale jobs simply because the secret still exists.

## 33. Auditing: Who Read a Secret and What Effect Did It Have?

A useful vault audit record should describe:

- **Actor identity**: `personId` or `workloadId` and owning team.
- **Authentication method** and assurance sufficient for investigation, without raw credentials.
- **Action**: `read`/`list`/`generate`/`renew`/`revoke`/`modifyPolicy`.
- **Secret ID/path**, namespace, tenant, version/role.
- **Lease metadata** or operation reference where appropriate.
- **Policy version and decision** (`Permit`/`Deny`).
- **Timestamp, correlation ID, origin metadata** per privacy policy.
- **Target outcome** from connector if available.
- **JML source event/version** when revoked due to Mover/Leaver.
- **Exception/approval reference** if applied.

### Illustrative JSON Event

~~~json
{
  "eventId": "vault-audit-20261123-042",
  "eventType": "DynamicCredentialIssued",
  "principalId": "service:payments-api",
  "ownerTeamId": "payments-platform",
  "authenticationMethod": "WORKLOAD_OIDC",
  "secretRole": "payments-db-writer",
  "vaultPath": "teams/payments/prod/db/writer",
  "targetSystem": "payments-db",
  "tenantId": "org-vn",
  "leaseReference": "lease-audit-reference-not-a-token",
  "ttlSeconds": 1800,
  "policyVersion": "payments-db-access-v5",
  "decision": "PERMIT",
  "occurredAt": "2026-11-23T09:10:00+07:00",
  "correlationId": "corr-vault-2c19"
}
~~~

This is an **illustrative schema**, not a standard event of any specific product. **`leaseReference`** is not a usable secret lease token. Audits must never contain **raw passwords, API keys, tokens, private keys, one-time bootstrap material, or secret-bearing response bodies**.

### Audits Must Be Protected

- Restrict read and modify access to logs.
- Enforce tamper-evidence or immutability controls where needed.
- Prevent a vault admin from **disabling auditing without leaving a trace**.
- Enforce retention per policy, minimizing PII.
- Correlate vault audits with **target activity** to see what retrieved credentials actually did.

**Auditing “vault returned secret” does not mean the target accepted it**, nor prove only one process used that copy afterward.

## 34. Threat Model: Common Attack Vectors

| Threat | Manifestation | Controls |
|---|---|---|
| **Root token leakage** | Root token in CI/logs | Never embed; scoped auth, short TTL, incident rotation |
| **Wildcard ACL** | One service reads all prod secrets | Path/action/tenant least privilege |
| **Auth method spoofing** | Client self-asserts workload ID | Verify issuer/subject/audience/attestation |
| **Privilege escalation** | Reads policy then edits role to grab secrets | SoD, policy-admin separation |
| **Secret exfiltration** | App prints key to logs/artifacts | Redaction, egress controls, secret scanning |
| **Compromised workload** | Legitimate pod fetches secret for attacker | Short-lived creds, runtime isolation, detection |
| **Static key reuse** | Multiple apps share one key | Per-workload/per-target identities |
| **KMS key misuse** | Attacker alters wrapping/key policy | KMS/HSM guardrails and auditing |
| **Vault storage theft** | Copies encrypted storage + key access | Encryption/key separation, access controls |
| **Snapshot/backup exposure** | Backup holds plaintext/unseal keys | Encrypted backups, scoped restores |
| **Secret version rollback** | App reloads compromised key | Generation/version checks |
| **Token replay** | Vault token/JWT replayed | TTL, token binding where supported, detection |
| **SSRF/metadata abuse** | App steals workload credential via metadata | SSRF defense, platform metadata protection |
| **Cross-tenant read** | Tenant A identity reads tenant B prod secret | Tenant-aware authorization |
| **Policy drift** | New role broader than catalog | Reconciliation and policy tests |
| **Stale lease** | Vault says expired, DB user stays active | Target readback and remediation |
| **Audit suppression** | Admin disables audit to hide checkout | Independent logging, SoD |
| **Untrusted CI code** | Fork PR reads production credentials | Trust claims, environment approvals |
| **Owner Leaver** | Departed staff keeps key copy | Target rotation/revocation per exposure risk |
| **Orphan secret** | No owner, nobody handles rotation | Inventory, ownership reviews, controlled retirement |

### One Exposed Secret Raises Two Separate Questions

1. **Where can the credential authenticate?** Databases, clouds, APIs, CAs, or the vault?
2. **Which actions and scope does it unlock?** Read, write, admin, rotate, grant, export?

Address **both credential validity and target permissions**, not just deleting the discovered copy.

## 35. Backup, High Availability, and Disaster Recovery

A credential vault is critical infrastructure capable of impacting vast numbers of services.

### Operational Architecture Considerations

- **High availability** for auth, policy, secret engines, and storage.
- Multi-zone/region or DR configurations aligned with approved RTO/RPO.
- Replication of secret data with explicit scopes and access rights.
- Backup encryption and **independent recovery key governance**.
- Ability to restore **policies/auth methods/metadata** consistently with secret data.
- Vault token/lease consistency after failover.
- Quotas/rate limits and retry/backoff to prevent cascading failures.
- Network segmentation and restricted privileged administration.
- Tested recovery in protected environments without exposing production secrets.

### Key DR Questions

1. When the vault is unreachable, **how long can workloads continue using cached credentials**?
2. If cache TTL expires, does the system fail closed or use controlled break-glass?
3. When restoring an older snapshot, could **revoked secrets** or removed policies come back?
4. Are leases issued prior to failover still tracked and revoked cleanly?
5. If KMS/HSM keys are unavailable, can backups still be decrypted?
6. Is the DR environment trusted to handle production credentials?
7. Are **Deny-after-revocation** tests executed post-recovery?

**Restoring vault data must never be treated as rolling back authorization state.** Reconcile with current JML sources, credential issuers/targets, and rotation generations before permitting access.

## 36. Failure Modes: When the Vault or Target Is Unavailable

| Failure | Impact | Handling |
|---|---|---|
| **Vault down** | Apps cannot fetch new secrets | HA/DR, bounded caching, fail-safe behavior |
| **IdP down** | Humans cannot log into vault | Pre-approved recovery procedure |
| **OIDC issuer outage** | Workloads cannot fetch assertions | Retry/backoff; avoid shared root fallbacks |
| **Target API down during rotation** | Cannot change credential | Keep operation pending, read back later |
| **Target revocation fails** | Out-of-policy credential stays usable | Open finding, block target resource, escalate |
| **Lease refresh fails** | App may lose connectivity | Renewal jitter/backoff, restart-aware handling |
| **KMS disabled** | Vault cannot decrypt data | KMS policy, DR tests, security incident protocol |
| **Bad policy rollout** | Many workloads Denied or overprivileged | Versioned policies, canary, and auditing |
| **Certificate expires** | mTLS to vault fails | Rotation/monitoring; never disable TLS validation |
| **Stale secret cache** | App uses old credential | Version checks, refresh, forced invalidation |
| **Clock skew** | Tokens/leases wrongly rejected as expired | Time synchronization and bounded skew |
| **Rate limit 429** | Retry storm | Backoff, appropriate circuit breakers |
| **Unknown outcome after timeout** | Unclear if credential created/revoked | Idempotency and target readback |

### Handling Unknown Operation Outcomes

If the vault sends a DB user-creation request and loses connection before receiving a response, **never blindly retry** creating new usernames each attempt. Use operation/correlation IDs, check target state, determine whether a principal was created, and resolve ambiguous outcomes per runbook.

### Guarding Against Dangerous Fallbacks

When the vault fails, never automatically fail back to a **database superuser key baked into the image**. Such a fallback turns an availability outage into a severe security breach.

## 37. Reconciliation: Vault Desired State vs. Target Access

A system may concurrently have:

- **Desired secret state:** which secrets may exist per catalog/JML/policy.
- **Vault state:** which versions/tokens/leases/policies are active.
- **Consumer state:** which copies/versions pods/jobs/apps currently hold.
- **Target state:** which accounts, API keys, roles, and sessions remain valid.
- **Runtime observed access:** which actions still receive Permit.

~~~mermaid
flowchart TD
    DES[Desired State: IAM / Workload Registry] --> REC[Reconciliation Engine]
    VA[Vault: Paths / Versions / Leases] --> REC
    CONS[Consumers: Active Secret Versions] --> REC
    TAR[Target: DB / Cloud / SaaS / PKI] --> REC
    REC --> DIFF{Matches policy?}
    DIFF -->|Yes| VERIFIED[Verified]
    DIFF -->|No| FIND[Finding with owner, severity, SLA]
    FIND --> REM[Revoke / Rotate / Narrow / Investigate]
    REM --> REC
~~~

### Types of Drift Findings

| Finding | Example | Action |
|---|---|---|
| **`ORPHAN_SECRET`** | No active owner | Investigate, transfer owner, or retire |
| **`OVERPRIVILEGED_VAULT_POLICY`** | Staging CI reads prod credentials | Narrow policy |
| **`VAULT_TOKEN_AFTER_LEAVER`** | Departed user's token still accepted | Revoke token and assess secret exposure |
| **`EXPIRED_LEASE_ACTIVE_TARGET`** | DB user still logs in past lease expiry | Revoke in DB, find root cause |
| **`REVOKED_KEY_STILL_ACCEPTED`** | SaaS API key still makes calls | Revoke at issuer/target |
| **`STALE_CONSUMER_VERSION`** | Pod runs version 4 after rotation to version 5 | Refresh/redeploy and deny old credential |
| **`UNKNOWN_API_KEY`** | Active key at SaaS missing from inventory | Owner mapping/incident |
| **`CROSS_TENANT_SECRET`** | Tenant A workload fetches tenant B secret | Block policy, review scope |
| **`ROOT_TOKEN_UNTRACKED`** | Privileged token lacks owner/audit | Incident/rotation/root governance |
| **`CI_ARTIFACT_SECRET_COPY`** | Raw token inside build artifact | Revoke, purge copies, investigate |
| **`RESTORED_REVOKED_VERSION`** | Old snapshot holds compromise-rotated secret | Never reactivate target credential |
| **`PAM_CHECKOUT_NOT_ROTATED`** | Checked-out password left unchanged afterward | Rotate and review session |

**Complete reconciliation cannot be claimed if target APIs lack inventory/readback.** Document coverage, data freshness, and compensating controls.

## 38. Metrics, Alerts, and Operational Governance

| Metric | Meaning | What to Avoid |
|---|---|---|
| **Secrets with valid owner** | Share of secrets with an active owner | Assigning nominal figurehead owners |
| **Long-lived static credentials** | Static keys not rotated periodically | Extending TTLs just to silence alerts |
| **Dynamic credential adoption** | Usage level of per-lease credentials | Failing to scope temporary roles |
| **Rotation success and verified cutover** | New secret used, old secret Denied | Counting vault writes alone as success |
| **Outstanding revocation failures** | Uncut target credentials | Closing findings purely on ticket age |
| **Expired lease target mismatches** | Gaps between leases and DB/cloud states | Trusting vault metadata alone |
| **Cross-environment access denies** | Blocking staging → prod | Missing alternative bypass paths |
| **Overprivileged policies** | Wildcard/root-like ACLs | Counting role names only |
| **Unauthorized fetch attempts** | Signals of illicit access | Could be misconfig; triage carefully |
| **Owner JML handoff backlog** | Secrets left unowned after Mover/Leaver | Deleting valid running services |
| **Secret exposure findings** | Leaks in Git/logs/backups | Deleting files without revoking |
| **Time to revoke after Leaver** | From `effectiveAt` to target Deny | Measuring IdP disable alone |
| **Vault auth failure rate** | Broken workload/IdP trust | Disabling auth to clear errors |
| **Audit coverage** | Tracing read/lease to target actions | Logging raw secrets |
| **DR restore verification** | Restoring safely while preserving revocations | Blindly restoring stale secret copies |
| **Secrets without expiry/review** | Credentials lacking lifecycle governance | Forcing identical TTLs on everything |

### Metrics Must Reflect Real Risk

A dashboard showing **100% secrets encrypted** is meaningless if every service can read the production root token. Combine **coverage, least privilege, target revocation, auditing, ownership, and negative tests**.

## 39. Testing Credential Vaults and Secret Lifecycles

| Test Case | Scenario | Expected Result |
|---|---|---|
| **Human SSO active** | Employee with valid rights and MFA | Permitted only allowed actions/paths |
| **Human Leaver** | Relationship ended | Cannot log in or read new secrets |
| **Workload OIDC valid** | Valid issuer, subject, audience | Evaluated by vault policy; no auto-root |
| **Wrong audience** | Token for another API sent to vault | Deny |
| **Wrong namespace** | `reports-job` requests `payments/prod` | Deny |
| **Staging → production** | Staging CI requests prod secret | Deny |
| **List vs. Read** | Principal has list only | Cannot read raw credentials |
| **Policy admin != secret read** | Operator edits health config | Cannot read secrets if policy forbids |
| **Vault token expired** | Token past TTL | No further secrets issued |
| **Secret lease expired** | DB user expired | Target genuinely rejects login |
| **Rotation** | New credential deployed | Old credential no longer usable |
| **Version rollback** | Consumer rolls back to old key | Compromised credential never restored |
| **Revoke token only** | Raw API key already copied | Target still requires key revocation |
| **OAuth refresh reuse** | Rotated refresh token replayed | AS handles theft/revocation per policy |
| **Kubernetes secret access** | Another pod tries reading secret volume | Denied via RBAC/mount isolation |
| **Untrusted CI PR** | Fork job requests prod secret | Denied by trust claims |
| **Secret in logs** | App/agent attempts to print token | Detected/redacted and incident handled |
| **Dynamic credential privilege** | Temp DB role has SELECT, tries DROP | Deny |
| **Multiple leases** | Two services get separate DB creds | No shared admin password |
| **Target revoke unavailable** | DB API fails during revocation | Finding OPEN and containment |
| **Vault store outage** | Secret lookup fails | Never fail-open to root rights |
| **KMS unavailable** | Vault cannot unseal/unwrap | Recover via DR; never skip encryption |
| **Backup restore** | Old snapshot holds revoked version | Does not re-grant target privileges |
| **Owner Mover** | Old dev rights remain in vault | Revoke old rights; remove wildcards |
| **Owner Leaver** | Service stays valid | Transfer owner, rotate exposure, keep service |
| **Workload Retire** | Stale renewal job requests DB cred | `sourceVersion`/fencing blocks issuance |
| **Concurrent rotation** | Two jobs update same secret | CAS/version prevents lost updates |
| **Secret path injection** | Client alters path to another tenant | Server-side resource validation and policy |
| **PAM checkout** | Approved user views admin password | Audited, TTL-bound, rotated/revoked post-use |
| **Break-glass** | IdP/vault down | Tested fallback flow, post-review |
| **Runtime negative test** | Revoked credential reused | Target Deny |
| **Audit** | User/workload reads secret | Metadata logged accurately without raw value |

### Required Test Categories

1. **Authn tests:** IdP, workload issuers, mTLS, and bootstrap.
2. **Policy tests:** path/action/tenant/environment, wildcards, and SoD.
3. **Secret engine tests:** static/dynamic, leases, renewals, versioning.
4. **Target integration tests:** databases, SaaS, cloud, PKI/PAM.
5. **JML tests:** Joiner, Mover, Leaver, Rejoiner, workload Retire.
6. **Concurrency/failure injection:** retries, timeouts, parallel rotation, stale events.
7. **Adversarial tests:** SSRF, issuer spoofing, token replay, secret exfiltration.
8. **DR tests:** encrypted backups, key custody, secure restores.
9. **Negative authorization tests:** valid credentials executing wrong actions must Deny.
10. **Audit/reconciliation tests:** complete evidence without leaking raw secrets.

## 40. Runbooks: Vault Failures, Credential Leaks, and Failed Revocations

### A. Workload Cannot Retrieve a Secret

1. Verify workload is **ACTIVE**, with the right owner and environment.
2. Safely check issuer, audience, subject, and expiry of the workload assertion.
3. Check vault auth method and identity-to-policy mapping.
4. Check path/action/namespace/tenant accuracy.
5. Check vault availability, network, KMS/unseal, and rate limits.
6. Check lease quotas or backend secret-engine errors.
7. Never fix by pasting a root token into env vars or widening wildcard ACLs.
8. Record operation ID, trace, and owner for resolution.

### B. Vault Returns Credential, Yet Target Returns 401/403

1. Separate **invalid credential** from **missing target permission**.
2. Check credential version, lease expiry, and target account state.
3. Check database role, SaaS scope, cloud policy, or PKI trust.
4. Check whether the app cached an old credential after rotation.
5. Check exact environment/tenant/resource scope.
6. If revoked by JML, never re-issue using old copies.
7. Align desired permissions and verify at target.

### C. An API Key/DB Password Leaks

1. Identify **secret ID, target issuer/account, scope, and anyone/workload that could read it**.
2. **Block risky actions** at target/PEP immediately where feasible.
3. Revoke/disable the credential at the target; issue a properly scoped replacement if needed.
4. Check copies in logs, Git history, CI artifacts, backups, and runtimes.
5. Rotate related secrets potentially impacted.
6. Revoke vault sessions/tokens if the leak vector implicates them.
7. Check issued tokens/sessions/connections and whether old credentials survive.
8. Audit behavior within the exposure window and reconcile.
9. Never close the incident solely because the secret was deleted from Git/vault.

### D. Rotation Breaks Application Connectivity

1. Determine when the target switched keys/passwords.
2. Check current secret version, consumer caches, and rollout state.
3. Check connection pools, process reloads, or SDK refreshes.
4. If re-cutover is needed, use an **approved safe procedure**—never grant global admin.
5. Never revert to a compromised credential.
6. Restore service with a valid, narrowly scoped credential.
7. Once stable, verify old credential Denies and update the rotation runbook.

### E. Leaver Can Still Fetch or Use Credentials

1. Verify HRIS `effectiveAt`, `relationshipId`, and latest JML source.
2. Revoke IdP/SSO sessions, vault tokens, and policy grants tied to the ended relationship.
3. Inventory secrets the person could access.
4. Identify **target API keys/passwords/private keys** needing rotation/revocation.
5. Block PAM/JIT sessions, SSH/PATs, and local access.
6. Purge credential caches/copies where possible; never change vault metadata alone.
7. Run controlled negative tests on risky actions.
8. Open an owned/SLA finding if real access isn't cut yet.

### F. Vault Needs Backup Restoration

1. Ensure restore environment sits inside the right trust/security boundary.
2. Verify encrypted backup, KMS/HSM/recovery material, and operator rights.
3. Verify policies/auth methods/secret metadata post-restore.
4. Reconcile against current sources: JML, retired workloads, revoked secrets.
5. **Never re-issue old tokens/leases or keys** violating current policy.
6. Check target accounts, active sessions, and duplicate dynamic principals.
7. Run positive/negative tests for critical roles/tenants.
8. Record post-recovery findings and update DR plans.

## 41. End-to-End Walkthrough: `payments-api`, CI/CD, and JML

Suppose an enterprise runs **`payments-api`**, **`reporting-batch`**, and pipeline **`deploy-payments`** on Kubernetes and cloud. IAM manages staff via HRIS, IdP/SSO, and SCIM; the credential vault protects secrets and generates temporary database credentials.

### Phase 1 — Registration and Baseline Permissions

Payments Platform registers **`service:payments-api`**, owning team, production environment, target database, and needed actions. Security approves a policy to **generate database writer credentials** exclusively for this workload. `reporting-batch` holds a separate **read-only** role; the deploy pipeline gets only a limited deploy role.

### Phase 2 — Workload Authentication

`payments-api` pods present a **bound workload identity assertion** scoped to the vault. The vault verifies issuer, subject, audience, and workload state, then issues a short-leased DB credential granting only necessary INSERT/UPDATE rights. The app stores no DB root password in container images.

### Phase 3 — Isolated CI/CD

The `deploy-payments` pipeline authenticates with an OIDC job identity. Only an approved production workflow may retrieve deploy credentials; fork PRs cannot read production secrets even within the same org. Audits link credential issuance to job ID, repo, and change approvals.

### Phase 4 — Employee Team Transfer (Mover)

Engineer Minh moves from Payments to Analytics. IAM removes Minh's personal access to production vault paths, CI secrets, and approvals. `payments-api` stays running because **service identity differs from human identity**. The team evaluates secrets Minh could read and rotates as risk dictates; the owner registry is updated.

### Phase 5 — Secret Rotation

A legacy integration's static DB credential requires replacement. The rotation job creates a new version, updates targets and consumers, and verifies connectivity. The old version is then disabled at the database, and a negative test confirms rejection. If only deleted from the vault while the target still accepts it, the finding remains OPEN.

### Phase 6 — Token Exposure Incident

A CI job accidentally writes a deploy token into an artifact. Security identifies issuer, scope, and TTL, revokes the token/role at the verifier where possible, deletes the artifact/copies, and investigates activity. **Redacting the log line later is insufficient**, since the token might already have been copied.

### Phase 7 — Leaver and Owner Handoff

Minh later leaves the company. The IdP blocks login, IAM revokes vault tokens tied to Minh's relationship, handles PAM, and reviews accessible secrets. The workload still serves customers under a valid owning team. **Never delete `payments-api`'s DB credentials just because an employee left**, nor leave Minh holding usable key copies.

### Phase 8 — Workload Retirement

`reporting-batch` is replaced. The registry marks it RETIRED; the vault halts new leases; IAM/targets revoke old DB users, cloud roles, and API keys. A queued job from an old deployment is blocked by `sourceVersion`/fencing. Reconciliation verifies **previously issued credentials no longer permit out-of-policy actions**.

### Scenario Conclusion

**A credential vault helps organizations protect and orchestrate secrets**, yet is only secure when anchored in **identity, ownership, sources of truth, least-privilege target permissions, rotation, revocation, and runtime observation**. **Human** and **workload** lifecycles must be governed separately yet tightly coupled inside **Joiner–Mover–Leaver**.

## 42. Secure Credential Vault Implementation Checklist

1. **Concepts:** Have vault, KMS/HSM, password manager, and IdP been distinguished?
2. **Inventory:** Does every secret have an owner, purpose, workload, target, and risk tier?
3. **Scope:** Do namespaces isolate prod/dev/staging, tenants, and sensitive resources?
4. **Identity trust:** Are human SSO/MFA and workload issuer/subject/audience verified?
5. **Bootstrap:** Do workloads avoid embedding long-lived root tokens in code/images?
6. **Vault RBAC/ABAC/PBAC:** Are path/action/version/scope least-privilege?
7. **SoD:** Are requesters, approvers, policy admins, and auditors separated where needed?
8. **Secret encryption:** Is data at rest/in transit protected per policy?
9. **Key custody:** Do KMS/HSM/recovery/unseal materials have owners and controls?
10. **Secret inventory:** Is metadata free of raw passwords/private keys?
11. **Static secrets:** Are rotation and real target revocation enforced, not just new versions?
12. **Dynamic secrets:** Do temporary roles have tight scope/TTL, with lease revocations reconciled?
13. **Secret delivery:** Are API/sidecar/CSI/file/env chosen per threat model?
14. **Kubernetes:** Are ServiceAccounts, volumes, Kubernetes Secrets/RBAC, and etcd checked?
15. **CI/CD:** Do OIDC trust policies block fork/PR or staging access to prod credentials?
16. **Tokens:** Do OAuth client secrets, refresh tokens, and vault tokens have distinct lifecycles?
17. **PKI/SSH:** Are private keys, certificates, and signing/SSH credentials protected and rotated?
18. **PAM/JIT:** Do privileged checkouts/sessions enforce approvals, expiry, and auditing?
19. **Break-glass:** Does a safe recovery path exist when IdP/vault are unavailable?
20. **Caching:** Are secrets cached no longer than needed, with invalidation/cleanup?
21. **Target permissions:** Are database/cloud/SaaS roles no broader than required?
22. **Rotation:** Are dual credentials/cutovers used where supported, with negative tests on old keys?
23. **Versioning:** Are rollbacks prevented from reactivating compromised credentials?
24. **Revocation:** Is revoking a vault token distinguished from revoking target API keys/DB accounts?
25. **Joiner:** Is human vault access granted only after proper proofing/approval?
26. **Mover:** Are old namespaces removed, secret exposure reviewed, and new roles narrowly scoped?
27. **Leaver:** Is human vault access cut and known target secrets rotated/revoked by risk?
28. **Rejoiner:** Are old privileges prevented from reviving based on email/historical relationships?
29. **Workload owner JML:** Do owner transitions avoid deleting valid live services?
30. **Workload Retire:** Are issuance stopped, leases revoked, target grants removed, and verified?
31. **Concurrency:** Do `sourceVersion`/fencing/idempotency block stale-job regrants?
32. **Outage:** Are HA/DR and fail-safe behaviors present, avoiding root-secret fallbacks?
33. **Backups:** Are encrypted backups and key recovery tested independently?
34. **Auditing:** Are actors/paths/decisions/leases traced without logging raw secrets?
35. **Privacy:** Are logs and metadata minimized/access-restricted?
36. **Metrics:** Are orphans, overprivilege, long-lived creds, revoke latency, and coverage measured?
37. **Testing:** Are cross-tenant, replay, XSS/log leak, role, and target denial cases tested?
38. **Reconciliation:** Are desired, vault, consumer, and target access reconciled?
39. **Incident response:** Do runbooks cover secret leaks, credential rotation, PAM, and DR?
40. **Closure:** Is completion declared only when **actual privileges are properly revoked** across verified scope?

### Key Takeaway

**A credential vault is the foundation for protecting and managing authentication secrets, including service passwords, API keys, tokens, and private keys.** Security value comes from **authenticating humans/workloads accurately, governing paths/actions under least privilege, encryption, safe secret delivery, issuing temporary credentials, rotation, auditing, and verified revocation**. **A vault token is not an API access token; deleting a secret in the vault does not mean targets reject old credentials; lease expiry does not automatically prove connections closed.** In **IAM Identity Lifecycle**, human vault rights must follow **Joiner–Mover–Leaver**, while secrets and service accounts follow **workload Create–Change–Retire**. Only by combining **IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM/JIT, target authorization, and reconciliation** can an organization curb **residual access** after identity or privilege changes.
