# Credential Inventory in IAM and the Joiner–Mover–Leaver Identity Lifecycle

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **credential inventory** is and why organizations must know which credentials exist across **issuers, storage locations, and target systems**, not solely inside IAM catalogs.
2. Distinguish **identities, accounts/principals, credentials, tokens, authentication grants, authorization entitlements, and access sessions** to avoid inventorying the wrong artifacts.
3. Identify types requiring coverage: **service passwords, API keys, OAuth client secrets, refresh tokens, access token metadata, certificates, private key references, SSH keys, database logins, cloud access keys, PAM secrets, and workload federation trusts**.
4. Build a **credential registry** featuring stable IDs, owners, purposes, issuers, targets, environments, creation/expiry, rotation, revocation, usage, provenance, evidence, and risk classes **without storing raw secrets**.
5. Design a pipeline of **discovery → normalization → correlation → risk classification → attestation → remediation → readback** across multiple systems.
6. Detect **orphan, stale, shared, long-lived, unrotated, overprivileged, and cross-environment** credentials as well as credentials surviving Mover/Leaver/decommission.
7. Integrate inventory with **IdP, SSO, SCIM, RBAC/ABAC, PAM, KMS/HSM, PKI, and secrets managers**, separating metadata from actual effective privileges.
8. Build policies, pseudocode, checklists, KPIs, audits, and practical scenarios to reduce **residual access**.

## 1. What Is Credential Inventory?

**Credential inventory** is the process of **discovering, identifying, classifying, linking accountability, and maintaining state** for authentication or access artifacts issued, trusted, stored, or used by an organization.

A useful inventory can answer:

- **Which credentials exist?** API keys, client secrets, SSH keys, certificates, passwords, token grants, signing keys...
- **Who or what uses them?** Employees, service principals, workloads, devices, bots, SaaS integrations...
- **Which identity does each credential prove?** Corresponding identity/principal and target account.
- **Who is accountable?** Business sponsor, technical owner, application owner.
- **When was it issued, why, and when does it expire?** Issuance, purpose, approval, rotation, expiry.
- **Where is the credential accepted?** Issuer, audience, verifier, cloud account, tenant, API, database.
- **How far does it reach?** Grants/entitlements, RBAC roles, ABAC scopes, active policies.
- **Was it used recently?** Source and confidence of usage evidence.
- **How is it rotated/revoked?** Procedures, owners, dependent consumers, target readbacks.
- **When a workload or owner leaves/changes roles, which credentials must be handled?**

A list of secret names inside a vault **is not a complete inventory** unless you know which issuers/targets accept each credential, which principal it binds to, and where copies may sit.

### 1.1. Goal: Ability to Answer and Act

Suppose an alert flags a client secret leaked in a CI log. With a complete inventory, security immediately locates:

```text
Credential ID: CRED-20319
Type: OAUTH_CLIENT_SECRET
Principal: SPN-INVOICE-EXPORT-PROD
Workload: invoice-export
Owner: FINANCE-PLATFORM
Issuer: CORPORATE-AUTH-SERVER
Target audiences: INVOICE-API
Tenant: tenant-vn
Created at: ...
Expires at: ...
Next rotation due: ...
Known consumers: billing-job-prod, billing-worker-prod
Current status: ACTIVE
Risk: HIGH
Runbook: REVOKE-CLIENT-SECRET-V2
```

They can locate grants, execute rotation, block new tokens, inspect issued tokens, and reconcile targets. If the inventory says only `invoice-secret` lacking these links, incident response stalls and residual access easily slips through.

### 1.2. Inventory Is an Operational Control, Not a “One-Off” Spreadsheet

Credentials can be newly minted, rotated, copied elsewhere, deleted in a vault while staying valid at the issuer, or accumulate extra rights as workloads evolve. Thus inventories must **continuously refresh from actual source observations**, not just manual entry at issuance.

```text
Desired declarations / approvals
              │
              ▼
        Credential Registry
              ▲
              │ reconcile
              ▼
Issuer + PKI + KMS + Vault + Cloud + DB + SaaS + CI/CD
              │
              ▼
       Observed actual state
              │
              ▼
   Risk / owner / scope / expiry
              │
              ▼
   Rotate / Revoke / Attest / Remediate
```

## 2. Distinguishing Credentials from Related IAM Entities

### 2.1. Six Layers Not to Mix

| Layer | Question | Example | What Inventory Must Keep |
|---|---|---|---|
| **Identity** | Which human/workload/device? | `NHI-EXPORT-01` | Stable identity ID, type, lifecycle |
| **Account/principal** | By what ID does issuer/target know the subject? | OAuth client ID, cloud principal | Principal/tenant/issuer ID |
| **Credential** | With what proof does the subject authenticate? | API key, secret, private key | Credential ID/type/status/metadata |
| **Authentication grant/trust** | Under what conditions does issuer trust credential? | OIDC trust binding, client key registration | Trust policy, issuer, subject, audience |
| **Authorization entitlement** | What can the subject do? | `invoice.export` role | Grant/role/action/resource/provenance |
| **Token/session** | Which short-lived artifacts run at runtime? | OAuth access token, app session | Issuance/revocation/expiry metadata as needed |

A valid credential may authenticate a principal yet **grant zero data read rights** if the target lacks entitlements. Conversely, a broadly privileged account might remain reachable via a **second credential** after the first is revoked.

### 2.2. Inventory Does Not Mean “Hoarding Every Token”

For short-lived bearer access tokens, storing raw token values in inventory creates a massive theft target. Instead, capture:

- Issuance metadata by `clientId`, `subjectId`, `audience`, `scope`, `issuedAt`, `expiresAt`.
- Protected token family or grant/session identifiers when needed.
- Key IDs/issuer versions and revocation evidence.
- Aggregated metrics, avoiding one row containing a **raw token** per API request.
- Audits referencing tokens via safe identifiers (unusable to authenticate).

**Refresh tokens** are sensitive credentials typically outliving access tokens, so inventory **grant/family/client/session metadata** and revocation state without recording plaintext refresh tokens for easy search.

### 2.3. Credential Rotation Differs from Account Deprovisioning

Rotating a certificate or OAuth client secret may keep principal/roles intact while replacing **only the authentication proof**. Deprovisioning an account typically requires inspecting the full chain:

```text
Identity / workload lifecycle
  → Principal/account state
  → Credential set (multiple secrets, keys, certificates)
  → Trusted issuers and token grants
  → Authorization entitlements
  → Active tokens, sessions and connections
  → Actual target enforcement
```

Inventories must show operators **which layer to block** so access truly ends.

## 3. Scope of Credential Types to Inventory

### 3.1. Classification Table

| Group | Example | What Inventory Should Know | Never Store |
|---|---|---|---|
| **User password** | Personal account password | Principal, policy, last changed, credential status if source permits | Passwords, password hashes pulled from IdP |
| **Service password** | OS/database service login | Account, owner, vault reference, rotation, usage | Plain passwords |
| **API key** | SaaS integration key, gateway key | Key ID/safe prefix if policy allows, issuer, scopes, expiry, owner | Raw API keys |
| **OAuth client secret** | Confidential client secret | Client ID, credential ID, expiry, issuer, version | Secret values |
| **OAuth access token** | JWT/opaque token | Issuance/revocation/usage metadata, audience, grant family if needed | Bearer token strings |
| **OAuth refresh token** | Refresh-token family | Client, subject, device/session, family, expiry, rotation/reuse state | Raw refresh tokens |
| **Private key** | Client signing key, TLS key | Public-key fingerprint, key handle, owner, key use | Exported private keys |
| **X.509 certificate** | TLS server/client, mTLS | Serial, issuer, SAN, thumbprint, validity, deployment | Private keys |
| **SSH key** | Human automation, host keys | Key fingerprint, principal, allowed hosts, owner | SSH private keys |
| **Cloud access key** | Static machine key | Key ID, role/principal, age, last-use signal | Secret access keys |
| **KMS/HSM key** | Signing/encryption key handle | Key ID, state, aliases, key-use policy, owner | Raw key material |
| **Vault dynamic credential** | Leased DB login | Lease ID/status, target, lifetime, role mapping | Dynamic passwords |
| **Kubernetes token** | Projected ServiceAccount token | SA, namespace, issuer, audience, TTL, trust mapping | Raw projected tokens |
| **Workload federation binding** | CI OIDC subject-to-cloud role | Issuer, subject pattern, audience, role, version | Bearer subject tokens |
| **Device credential** | TPM/mTLS certificate, IoT credential | Device ID, cert/key handle, owner, attestation state | Device private keys |
| **Recovery/bootstrap credential** | One-time bootstrap token | Purpose, issuer, consumed/expiry, custody | Token values |
| **PAM credential** | Privileged secret/checkout | Account, vault item, rotation, checkout/audit status | Raw administrator passwords |

Not every type can be **enumerated** via API. Record **coverage limitations** instead of concluding “zero credentials exist” when a source lacks inventory support.

### 3.2. Related Artifacts That Are Not Credentials

- **Public keys and public certificates:** metadata/trust artifacts; the matching private key is the secret.
- **Key fingerprints:** key identifiers, never replacing private keys.
- **RBAC roles or directory groups:** entitlements/assignments, not authentication credentials.
- **Account usernames or client IDs:** identifiers, not secret proofs.
- **SSO assertions and ID tokens:** protocol tokens; not default bearer access tokens for other APIs.
- **PAM checkout requests:** governance/custody actions, never proving secret revocation.
- **Session cookies:** bearer credentials for app sessions; inventories usually track session metadata/state while avoiding raw cookies.

### 3.3. Track Credentials Not Issued by IAM

Unmanaged sources arise frequently:

1. API keys generated directly inside SaaS portals.
2. SSH keys added manually to `authorized_keys`.
3. Certificates issued by PKIs outside the enterprise CA.
4. Unregistered local database users and passwords.
5. Cloud service account keys downloaded by developers.
6. CI environment secret variables created ad hoc by teams.
7. User personal access tokens reused by automated jobs.
8. Partner credentials via federation.
9. Legacy scripts with hardcoded accounts.
10. Emergency credentials created during incidents.

**Shadow credentials** are a major reason discovery must pull from target systems and runtimes, not solely approval workflows.

## 4. Credential Inventory Data Architecture

A solid inventory uses a **relational design** rather than cramming all secrets and all permissions into one flat table.

### 4.1. Logical Entity Diagram

```mermaid
erDiagram
    IDENTITY ||--o{ PRINCIPAL : has
    WORKLOAD ||--o{ IDENTITY : represented_by
    PRINCIPAL ||--o{ CREDENTIAL : authenticates_with
    CREDENTIAL ||--o{ CREDENTIAL_VERSION : rotates_as
    PRINCIPAL ||--o{ AUTHORIZATION_GRANT : receives
    AUTHORIZATION_GRANT }o--|| TARGET_RESOURCE : scopes_to
    CREDENTIAL ||--o{ CREDENTIAL_EVIDENCE : observed_by
    PRINCIPAL ||--o{ AUTH_SESSION_GRANT : can_issue
    WORKLOAD }o--|| OWNER_TEAM : owned_by
    CREDENTIAL }o--|| ISSUER : issued_or_validated_by
```

Relationships represent a learning model. **Multiple workloads can share one principal** when explicitly designed and approved, though that must be a controlled decision due to blast-radius risk.

### 4.2. Core Credential Record Fields

| Field Group | Required Metadata |
|---|---|
| Identity | `credentialId`, `credentialType`, `credentialVersion` |
| Principal | `identityId`, `principalId`, `principalType`, `tenantId` |
| Ownership | `ownerTeamId`, `businessSponsorId`, `backupOwner` |
| Business | `workloadId`, `purpose`, `environment`, `riskClass` |
| Trust | `issuerId`, `trustPolicyId`, `audiences`, `publicKeyId` |
| Storage | `vaultItemReference`, `kmsKeyHandle`, or `managedIdentityReference` |
| Target | `targetSystemIds`, `resourceScopeRefs` |
| Timeline | `createdAt`, `notBefore`, `expiresAt`, `lastRotationAt`, `nextRotationDueAt` |
| Status | `issuerState`, `inventoryState`, `revokedAt`, `decommissionedAt` |
| Usage | `lastObservedAuthenticationAt`, `usageSource`, `usageCoverage` |
| Governance | `requestId`, `approvalId`, `policyVersion`, `exceptionId` |
| Evidence | `discoverySource`, `observedAt`, `sourceRevision`, `readbackEvidenceRef` |

A credential spanning multiple rotation versions must track **which version is active**, which sits in a cutover window, and which has been proven unusable at the target.

### 4.3. Illustrative JSON Record

```json
{
  "credentialId": "CRED-20319",
  "credentialVersion": 4,
  "credentialType": "OAUTH_CLIENT_SECRET",
  "principal": {
    "identityId": "NHI-INVOICE-EXPORT-PROD",
    "principalId": "OIDC-CLIENT-INVOICE-EXPORT",
    "tenantId": "corp-vn",
    "type": "WORKLOAD"
  },
  "ownership": {
    "technicalOwnerTeamId": "FINANCE-PLATFORM",
    "businessSponsorId": "FINANCE-DATA-OWNER"
  },
  "purpose": "Export approved invoices",
  "environment": "PRODUCTION",
  "issuerId": "CORPORATE-AUTH-SERVER",
  "audiences": ["INVOICE-API"],
  "vaultItemReference": "vault://finance/invoice-export/oidc-client",
  "createdAt": "2026-10-03T01:00:00Z",
  "expiresAt": "2027-01-03T01:00:00Z",
  "nextRotationDueAt": "2026-12-20T01:00:00Z",
  "issuerState": "ACTIVE",
  "lastObservedAuthenticationAt": "2026-11-22T03:30:00Z",
  "usageSource": "AUTH_SERVER_AUDIT",
  "observedAt": "2026-11-23T00:00:00Z",
  "riskClass": "HIGH",
  "approvalReference": "ACCESS-REQ-3811",
  "policyVersion": "credential-governance-v6",
  "rawSecretStoredInInventory": false
}
```

This is an **illustrative internal schema**, not a standard SCIM resource or OAuth response. Never allow `vaultItemReference` to auto-dereference secrets to every inventory viewer.

### 4.4. 1–n Relationships to Support

- One **service identity** has multiple principals (cloud/DB/SaaS).
- One **principal** has multiple active credentials during rotation overlaps.
- One **credential** may be copied across multiple consumers—detect and eliminate this.
- One **principal** receives multiple grants with varying provenance.
- One **workload** deploys across multiple environments with distinct trusts.
- One **token grant** spawns many access tokens over time.
- One **certificate** may deploy across multiple hosts; broad cert/key sharing requires risk assessment.

Never use display names or emails as sole join keys; use **`issuer + tenant + stable identifier`**.

## 5. From “Declared” to “Actual”: State Layers

### 5.1. Five States to Compare

```text
DECLARED:
  Service registry and managers declare this credential is needed.

APPROVED:
  Request/approval/exception permits issuing or retaining the credential.

ISSUED:
  Issuer/CA/AS created and trusts the credential.

DEPLOYED_OR_USED:
  Credential sits in runtime/vault or shows authentication events.

EFFECTIVE:
  Credential + current grant + target policy permit actions.
```

A credential marked `DECLARED` yet never issued is not an existing secret. A credential marked `REVOKED` in inventory while the issuer still accepts it is **state drift**.

### 5.2. Desired vs. Actual State

| Inventory / Desired | Issuer / Target Actual | Classification |
|---|---|---|
| Credential must be ACTIVE | Issuer ACTIVE, right scope | Compliant within verified scope |
| Credential RETIRED | Issuer ACTIVE | **Orphan/Residual credential** |
| One active key required | Issuer retains three active keys past rotation window | **Excess credentials** |
| Read-only role | API key bound to admin role | **Overprivileged grant** |
| Dev-only | Issuer trusts token in prod | **Cross-environment trust drift** |
| No employee passwords | Batch job uses personal token | **Shadow/human credential misuse** |
| Cert expired | Target still permits authentication | **Verifier/rotation failure** |
| Secret rotated | Old credential still used | **Residual key acceptance** |
| Cred has owner team | Team dissolved or contractor expired | **Unowned/invalid ownership** |
| Credential from source A | App keeps direct credential B | **Coverage gap** |

**Reconciliation** must cite actual sources and observation timestamps; if an issuer blocks listing active keys, never claim verification passed.

## 6. Inventory Data Sources and Reliability

### 6.1. Source Matrix

| Source | Can Provide | Limitations to Document |
|---|---|---|
| **IAM/IGA catalog** | Identities, owners, approvals, grants | Often blind to manually created credentials |
| **HRIS/contractor system** | Human owners, start/move/end dates | Not the source of truth for all workloads |
| **Service catalog/CMDB** | Workload purpose, environment, owner team | Can go stale on out-of-process deployments |
| **IdP/Authorization Server** | OAuth clients, secret metadata, keys, grants, token-family state | Rarely exposes raw token strings/target sessions |
| **PKI/CA** | Certificate issuance, serials, validity, revocation | Doesn't know everywhere certs are deployed |
| **KMS/HSM** | Key handles, key states, key-usage audits | Often unaware of every client verifier |
| **Vault/secrets manager** | Secret items, versions, rotation, ACLs | Blind to copies outside the vault |
| **Cloud IAM** | Access key IDs, principals, roles, last-use signals | Last-used telemetry has delays/gaps |
| **Kubernetes** | ServiceAccounts, secrets, trust bindings | Does not list runtime-minted tokens in all setups |
| **CI/CD** | Pipeline connections, secret references, OIDC trust configs | May hide unmanaged secret variables |
| **Database** | Users, auth methods, privileges, activity | DBs may share generic accounts |
| **SaaS APIs** | API keys, personal tokens, role assignments | Depends on provider APIs and connector scopes |
| **SSH host inventory** | Authorized keys, SSH CA policies | May miss offline hosts |
| **PAM** | Managed credentials, checkouts, rotations | Non-PAM credentials still exist |
| **SIEM/API audits** | Credential usage, anomalous access | Missing logs do not prove zero usage |

### 6.2. Source of Truth by Attribute

No single system is authoritative for every field:

- **HRIS:** valid status of employees/human owners.
- **Service catalog:** workload existence, business purpose, and technical owner.
- **Issuer/CA/AS:** whether a credential was issued and stays accepted by the issuer.
- **Target:** whether the credential/account/role is genuinely accepted at the target.
- **IGA:** approval/grant provenance and policy.
- **PAM/vault:** custody, rotation, checkouts within managed scope.

When sources conflict, enforce **precedence rules and exceptions**, never picking whichever source happens to report green.

### 6.3. Collect with Least Privilege

Inventory collectors typically need only **read/list metadata**, never permissions to export private keys, read plaintext secrets, or mint new credentials.

For example, a cloud collector lists access key IDs/statuses/last-use without creating users or admin roles. A certificate collector reads public cert metadata without exporting private keys.

## 7. End-to-End Inventory Workflow

```mermaid
flowchart TD
    A["Define scope: identities, apps, tenants, issuers"]
    B["Discover metadata from issuers, vaults, cloud, SaaS, DB, PKI"]
    C["Normalize and tag source/freshness"]
    D{"Sufficient coverage and collection integrity?"}
    E["Correlate credentials to principals/workloads/owners"]
    F{"Mapping certain?"}
    G["Classify type, risk, expiry, sharing, grants"]
    H["Reconcile desired, issued, deployed, and actual"]
    I{"Drift/orphan/expired/risk found?"}
    J["Owner review/attestation; plan remediation"]
    K["Rotate/revoke/reduce grants/decommission"]
    L["Read back issuer and target, verify runtime"]
    M["Record audit/KPIs, update inventory"]
    X["Data quality exception, add connector"]
    Y["Manual owner investigation, no auto-merge"]
    A --> B
    B --> C
    C --> D
    D -->|"No"| X
    D -->|"Yes"| E
    E --> F
    F -->|"No"| Y
    F -->|"Yes"| G
    G --> H
    H --> I
    I -->|"No"| M
    I -->|"Yes"| J
    J --> K
    K --> L
    L --> M
```

### 7.1. Stage 1: Scoping

Define:

1. Which environments/tenants/cloud accounts are in scope.
2. Which human/service/workload/device identities belong in scope.
3. Which issuers/targets expose inventory APIs.
4. Which credential types require tight governance by risk.
5. Which sources hold only on-premises or offline data.
6. Which systems lack connectors or known credential sources.
7. Collection, alerting, and response SLAs by risk tier.

Coverage denominators must rest on **reliable asset/system inventories**, not just API-returned counts.

### 7.2. Stage 2: Discovery

Fetch metadata via read-only APIs with pagination, filtering, tenant context, and tight permissions; record timestamps/source versions. Supplement with **secret scanning** across source code, images, artifacts, tickets, or CI logs under proper authorization. Scan hits are usually **exposure indicators**, not proof an issuer still accepts them.

### 7.3. Stage 3: Normalize

Map disparate source schemas into a common schema:

```text
CloudAccessKey.KeyId → credential.externalId
PKI.certificateSerial → credential.serial
OAuthClient.credentialKeyId → credential.keyId
Vault.secretVersion → credential.version
Target.ApiKeyId → credential.externalId

Always attach:
  sourceSystemId + sourceTenantId + observedAt + collectorVersion
```

Never force every credential type to hold `expiresAt`. Some keys have no expiry—record `NO_EXPIRY_SUPPORTED/NOT_CONFIGURED` honestly rather than guessing dates.

### 7.4. Stage 4: Correlation

Link:

```text
Credential
  → Issuer principal
  → IAM identity / target account
  → Service/workload or human
  → Owner/sponsor
  → Granted entitlements and intended consumers
  → Actual target usage
```

Ambiguous correlations must open a **case**. Never bind an API key to whoever happens to share an email prefix across multiple tenants or aliases.

### 7.5. Stage 5: Review and Remediation

Ownerless, expired, unused, shared, admin, or out-of-scope credentials require review. Actions include:

- Removing redundant credentials.
- Rotating secrets/certificates.
- Migrating to federation/managed identities.
- Assigning owners and tightening ACLs.
- Narrowing roles/scopes.
- Blocking personal tokens in automation.
- Revoking privileges after Leaver/retirement.
- Opening incidents on suspected compromise.

Never auto-delete production credentials solely because “last used” is blank; distinguish **unused** from **missing telemetry** and high-impact dependencies.

### 7.6. Stage 6: Readback and Closure

A successful revoke command must be verified per capability:

1. Issuer reports credential disabled/revoked.
2. Target or AS refuses new tokens from that credential.
3. Roles/grants no longer violate desired policy.
4. Existing tokens/sessions handled.
5. Appropriate negative authorization tests or telemetry.
6. Record evidence and exceptions where verification is impossible.

**An HTTP 2xx from a connector never proves access is gone.**

## 8. Discovery: Finding Credentials Across Sources

### 8.1. API-Based Inventory

Gather from admin APIs or SDKs of:

- OAuth client/credential registrations at AS.
- Cloud IAM access key listings.
- CA certificate issuance/revocation records.
- Vault metadata and secret versions.
- PAM managed account references.
- SaaS API tokens/app integrations.
- DB logins/catalogs and auth methods.
- Kubernetes ServiceAccounts and projected-token trust configurations.

Implement **pagination, rate-limit handling, bounded retries, checkpoints, and snapshot versions**. If a connector lacks permissions or pagination aborts mid-way, mark `PARTIAL`—never interpret 0 records as zero credentials.

### 8.2. Secret Scanning

Secret scanning detects credential-like strings in forbidden places:

- Source repositories and commit history within authorized scope.
- Container images/build artifacts.
- CI/CD variables/logs.
- Infrastructure-as-code and config files.
- Internal tickets/chats if permitted by policy.
- Backups or file shares under authorized access.

Classify findings carefully:

| Scan Finding | Interpretation |
|---|---|
| Pattern match | Not guaranteed to be a real credential |
| Entropy signal | Potentially a secret; issuer unknown |
| Known issuer format + context | Higher confidence |
| Matches credential ID/safe key prefix | Correlation feasible |
| Issuer metadata confirms key active | Strong proof of existence |
| Target authn success logged | Proof of runtime impact |
| Issuer lacks verification support | Leave `UNKNOWN`; never brute-force |

**Scanners must never push raw secrets into inventories, logs, or unapproved third-party tools.** Handle exposures under incident workflows and data minimization.

### 8.3. Never Self-Authenticate with Discovered Secrets

A discovered file credential must never be “tested” by calling production endpoints outside approved workflows: doing so risks unauthorized access, rate-limit lockouts, audit noise, or data harm.

Prefer **issuer status APIs and metadata**; if live validity checks are strictly required, use authorized safe test flows with clear accounts/targets and zero data mutations.

### 8.4. Collecting Certificates

Certificates are generally public data and can be gathered from:

- CA issuance databases.
- TLS endpoints and service inventories.
- Reverse proxies/load balancers.
- Service mesh identity management.
- Cloud certificate managers.
- Ingress/gateway configurations.
- Device enrollment systems.

A public certificate exposed on a TLS endpoint **does not prove its private key sits in the right place**, nor that every instance serves that exact certificate.

## 9. Identity Correlation and Deduplication

### 9.1. Stable Identifiers

Records should key on:

```text
Credential:
  sourceSystemId
  + issuerTenantId
  + issuerCredentialId (or serial/keyId stable in that source)

Principal:
  principalIssuerId
  + tenantId
  + immutablePrincipalId

Workload:
  workloadRegistryId
  + environment
  + deployment boundary
```

Names like `svc-finance` collide across tenants. Human owner emails change on Mover or rehire. Never auto-merge solely on display names.

### 9.2. Public-Key Fingerprints and Secret Fingerprints

- **Public key/certificate fingerprints** help spot cert/key reuse given sufficient issuer/serial/identity context.
- **Secret fingerprints**, if used to spot reuse, must be designed **never to expose secrets**. Raw hashes of low-entropy secrets (especially passwords) invite offline guessing.
- Keyed fingerprints/HMACs inside trusted zones with key controls and retention may be evaluated post-risk-assessment; never retain raw secrets to recompute arbitrarily.
- Never treat fingerprint matches as proof of exact ownership when credentials were copied widely.

### 9.3. Multiple Copies of One Credential

One OAuth client secret may sit across three CI pipelines. Inventory should store **one root credential** plus **consumer/deployment references**, exposing sharing across trust boundaries.

```text
CRED-20319
   |
   +-- registered at Authorization Server
   +-- stored in Vault version V4
   +-- consumed by invoice-worker-prod
   +-- consumed by settlement-cron-prod   <-- unexpected
   +-- copied into retired job config      <-- remediation needed
```

During rotation, migrate all known consumers; for uninventoried copies, **revoking at the issuer** provides the critical backstop.

### 9.4. Uncertain Correlation Cases

When a credential appears in an app without a known owner record:

```text
credential.ownerStatus = UNKNOWN
credential.correlationStatus = NEEDS_REVIEW
credential.riskClass = based on issuer/privileges/exposure
nextAction = owner investigation or controlled remediation
```

Never assign fake owners just to hit green KPIs, nor delete critical system credentials without a risk assessment.

## 10. Never Store Raw Secrets in Inventory

### 10.1. Strictly Avoid

Credential inventories are viewed by auditors, security, app owners, and operations. Storing raw secrets turns inventory into a **dangerous centralized credential honeypot**.

Never store:

- Plaintext passwords or secrets.
- Raw OAuth access/refresh tokens.
- `Authorization`/`Cookie` headers.
- Private keys or SSH private keys.
- OTP/recovery codes.
- Full database connection strings containing passwords.
- Intact signed JWT bearer tokens unnecessarily.
- Raw credentials scraped from Git/CI logs “for easy cross-checking.”

### 10.2. Replace with Non-Authenticating Metadata

| Never Store | Store Instead |
|---|---|
| `apiKeyValue` | Provider key ID, safe prefix if policy allows |
| `clientSecret` | Credential registration ID, expiry, and issuer |
| `privateKeyPem` | KMS handle, public fingerprint, key ID |
| `refreshToken` | Safe grant/family ID, lifecycle status |
| `sessionCookie` | Opaque/hardened session reference and revoke epoch |
| `passwordHashFromIdP` | Password policy/last rotation event where provided |
| `fullCertificatePrivateKeyBundle` | Public cert serial, issuer, SAN, `notAfter` |
| `sshPrivateKey` | Public key fingerprint, authorized host/role |
| `vaultSecretPlaintext` | Vault path/reference and version |
| `accessTokenJwtString` | Issuance metadata, audience, scope, expiry |

### 10.3. Public Metadata Still Needs Access Control

Certificate SANs, service names, cloud account IDs, key IDs, and vault paths reveal topology, role owners, business data, and target accounts. Never open inventory to everyone simply because raw secrets are absent.

Enforce least-privilege **read permissions**, row-level tenancy, audited exports, and role-based masking of sensitive metadata.

### 10.4. Why Not “Encrypt All Secrets in the Same Inventory DB”?

Encryption at rest helps yet **creates no functional boundary** if the inventory service holds decryption keys and broad user audiences query it. Keep secret custody inside a dedicated vault/KMS, while inventory holds only **references and states**.

## 11. Ownership and Inventory Accountability

### 11.1. Owners Are Not Simply Whoever Created the Key

A developer who generated an API key and switched teams is no longer a valid owner. Records must distinguish:

| Role | Accountable For |
|---|---|
| **Business sponsor** | Business need and purpose |
| **Technical owner/team** | Runtime, deploys, rotation, incidents |
| **Application/data owner** | Permissions and data scope |
| **Credential issuer owner** | Issuance/revocation/trust policies |
| **Risk/security owner** | Exceptions, sensitive credentials, SoD |
| **Inventory/IGA owner** | Correlation, evidence, and reconciliation |
| **Auditor** | Independent control checks, holding zero raw secrets |
| **Backup/on-call owner** | Coverage when primary owner is unavailable |

Accounts not representing individuals must still carry **team ownership** and escalation routes.

### 11.2. Ownership States

```text
OWNED:
  Valid owner team and business sponsor confirmed.

OWNER_TRANSFER_PENDING:
  Owner changed; transfer and exposure review underway.

UNOWNED:
  No confirmed owner.

OWNER_CONFLICT:
  Multiple sources declare conflicting owners.

RETIRED_WORKLOAD:
  Service gone yet credential still accepted by issuer.
```

These states are an internal model, not a mandatory IAM standard.

### 11.3. Risk-Based Owner Reviews

Privileged credentials, CA signing keys, admin API keys, and production credentials require more frequent owner reviews than lab test certificates. Yet **no single cadence fits every organization**; base intervals on policy, risk, and compliance obligations.

## 12. Joiner–Mover–Leaver and Credential Inventory

### 12.1. Joiner

When someone starts, IAM may provision accounts, MFA credentials, and workload operations rights. Inventory must:

- Bind personal accounts/credentials to the verified proofed identity.
- Block issuing credentials prior to eligibility/start dates if forbidden by policy.
- Never automatically hand raw service secrets to new hires.
- Separate personal credentials from permission to **administer service credentials**.
- Enforce SoD if someone can both create secrets and self-approve admin grants.

### 12.2. Mover: Residual Credential Risks

An engineer transferring from Payments to CRM may lose Payments entitlements while still retaining:

- Copies of old client secrets.
- SSH keys on jump hosts.
- Old Vault path read rights.
- Personal access tokens wired into CI.
- Unrevoked client certificates.
- Local database logins outside the IdP.

Inventory must link people to every workload/target they previously administered:

```text
HR Mover event
   → Remove human admin/vault/CI permissions
   → Find exposed/exportable credentials managed by person
   → Review ownership and handover
   → Rotate/revoke affected credential set by risk
   → Reconcile issuer, target and runtime access
```

**Do not automatically delete credentials of workloads still needed**; transfer ownership and rotate secrets while keeping services running.

### 12.3. Leaver

Once Leaver takes effect:

1. Disable human accounts/SSO/PAM access.
2. Revoke personal tokens, SSH keys, local accounts, and admin sessions.
3. Query inventory for credentials created, administered, checked out, or readable by that person.
4. Confirm owners for workloads still serving business needs.
5. Rotate/revoke shared/exportable credentials per risk and exposure.
6. Block paths re-issuing new credentials under the Leaver identity.
7. Reconcile app-local API keys/DB users/certificates.
8. Verify residual tokens/sessions at targets.
9. Log exceptions where sources lack early readback/revocation.

A Leaver event **never automatically expires independent service principal machine credentials**. Conversely, keeping a Leaver's personal credential alive because automation “needs it” is an anti-pattern; migrate to proper service identities.

### 12.4. Rehire

Rehired staff may share old emails or stable identity IDs, yet carry a new **engagement epoch**. Never blindly restore old access keys, refresh-token grants, SSH keys, or PAM checkouts from prior employment.

### 12.5. Contractors and Guests

Contractors hold credentials for contract-scoped access. Inventory needs `sponsor`, `contractValidUntil`/engagement state, and target grants. When contracts end, never let credentials stay active simply because tokens or certificates carry longer expiries.

## 13. Inventorying Credentials for Service/Workload Identities

### 13.1. Non-Human Identities Have Distinct Lifecycles

Service principals lack employee HR records. Authoritative sources include:

- Service catalog/CMDB.
- Deployment inventories/namespaces/cloud resources.
- Owner teams, business sponsors, on-call rotations.
- System dependencies.
- Credential methods/trust issuers.
- Application/data grants.
- Scheduled reviews and decommission plans.

### 13.2. One Workload Can Hold Many Access Paths

```text
invoice-export-prod
   ├─ OAuth confidential client: cert key K1
   ├─ Kubernetes ServiceAccount: billing/invoice-export
   ├─ Cloud IAM principal: data-read-role
   ├─ Database login: reporting_reader
   └─ Legacy SaaS API key: FIN-KEY-19
```

Disabling the OAuth client does not revoke the database login or legacy SaaS API key. Inventories must support **many principals/credentials/issuers per workload**.

### 13.3. Owner Leaver While Workload Keeps Running

If the creator of `nightly-backup` resigns:

- Do not delete the backup job before assessing business continuity.
- Revoke that person from CI/vault/PAM.
- Identify which secrets they exported or could view.
- Rotate per risk and transfer technical owner.
- Narrow backup grants; e.g., separate `create-backup` from `delete-backup`.
- Reconcile old keys at issuers/targets.

### 13.4. Retired Workloads

```text
Service catalog: RETIRED
Kubernetes deployment: absent
Cloud principal: ACTIVE
OAuth client: ACTIVE
Secret in vault: ACTIVE
SaaS API key: ACTIVE
```

This is a textbook **orphan credential**. Trace lingering dependencies, schedule revocation, and verify at targets. Never treat “no pods running” as proof all credentials are invalid.

## 14. IdP, SSO, OAuth, and Token Inventories

### 14.1. IdPs and Authorization Servers

IdPs/ASs typically track:

- Client registrations, client IDs, and service principals.
- Client secrets/key bindings.
- Token endpoint authentication methods.
- OAuth grants/consent.
- Refresh-token family/session metadata.
- Trusted issuers/federation mappings.
- Token signing keys and rotation schedules.
- Authentication/issuance logs.

Never assume an IdP exposes APIs listing **every active access token**, especially issued self-contained JWTs. Tailor inventory design to real capabilities with explicit coverage notes.

### 14.2. OIDC and SSO

SSO login sessions are **authentication sessions**; OIDC ID tokens are never API access tokens. Inventory must separate:

```text
IdP user/session metadata
  ≠ OAuth refresh token value
  ≠ OAuth access token value
  ≠ RP application cookie
  ≠ service client secret
  ≠ RBAC entitlement
```

When an IdP user is disabled, apps may retain local sessions/JWTs. Credential inventories surface linked **grants and token/session families**, yet do not replace RP/API session revocation.

### 14.3. Access Tokens: Metadata Rather Than Bearer Copies

For token issuance, inventory/telemetry can track:

```json
{
  "eventType": "ACCESS_TOKEN_ISSUED",
  "issuerId": "CORPORATE-AUTH-SERVER",
  "principalId": "OIDC-CLIENT-INVOICE-EXPORT",
  "audience": "INVOICE-API",
  "scopes": ["invoice.read_approved"],
  "issuedAt": "2026-11-22T03:10:00Z",
  "expiresAt": "2026-11-22T03:20:00Z",
  "credentialVersionReference": "CRED-20319-v4",
  "rawTokenStored": false
}
```

Available fields vary by provider. Never store raw tokens for auditing or reconciliation.

### 14.4. Refresh Token Inventory

Useful fields:

- Client/principal/subject.
- Grant/family reference.
- Device/session context where applicable.
- Issued/last rotation/absolute expiry timestamps.
- Status: active/revoked/expired.
- Reuse detections/alerts.
- Consent/grant/policy references.
- Last refresh metadata.
- Revocation evidence.

On user Leaver or grant revocation, process refresh-token families per AS capability. Blocking new refreshes does not make offline RSs reject old access JWTs instantly.

### 14.5. Federation Is Not “Credential-Less”

Workload federation eliminates static secrets yet still relies on:

- Trusted issuers and keysets/trust bundles.
- Subject/audience/tenant bindings.
- Short-lived identity tokens or assertions.
- Target IAM roles/grants.
- Trust-policy revocation/disabling.
- Runtime identity ownership.

Inventories must track **trust bindings and principal/grant metadata**, never labeling them `NO_CREDENTIAL` and ignoring risk.

## 15. SCIM, Directories, RBAC/ABAC, and Credential Inventories

### 15.1. SCIM 2.0 Solves a Different Problem

SCIM manages `User` and `Group` resources at supporting targets for provisioning/deprovisioning. SCIM provides no **universal inventory schema for all API keys, OAuth client secrets, private keys, cloud access keys, or certificates**.

A SCIM `User.active=false` disables a target account yet does not prove local tokens/sessions, app API keys, or trust bindings vanished. Dedicated collectors/APIs are needed where warranted.

### 15.2. Directories and Hosts

Directories often hold:

- Human/service accounts.
- Group memberships.
- Account statuses/password metadata (within permitted limits).
- Service principal names/delegation configs.
- Machine/computer accounts and certificate mappings.

Yet SSH keys on hosts, database credentials, or SaaS personal tokens live outside directories. Never run a single LDAP query and assume full inventory.

### 15.3. Authorization Must Link to Credentials

Credentials may only **authenticate**, while effective privileges stem from:

- RBAC roles and role hierarchies.
- Nested directory groups.
- Direct target entitlements.
- ABAC conditions (tenant, project, data classification).
- PAM/JIT privileged elevation.
- Delegated approvals or temporary grants.
- App-local ACLs.
- Current identity lifecycle status.

Example:

```text
OAuth client secret CRED-20319
  → Client principal OIDC-CLIENT-INVOICE-EXPORT
  → Role FinanceReportReader
  → Actions invoice.read_approved
  → Scope tenant-vn
  → No permission payment.approve
```

If that role later gains `payment.approve`, the credential hasn't changed yet **blast radius grew**. Inventory/risk analysis must update from grant sources and role definition versions.

### 15.4. SoD and Credential Administration

An operator permitted to:

1. Create OAuth client secrets.
2. Elevate the principal's grant to global admin.
3. Delete audit logs.

can bypass governance entirely. Enforce separation of duties, independent approvals, PAM/JIT, policy change controls, and independent audit sinks per risk.

### 15.5. Credential Inventories Do Not Replace Enforcement

Even if an inventory record states `owner=Team A` and `risk=LOW`, APIs must still validate tokens/certificates, principals, and resource authorization. Client-asserted inventory fields never grant `PERMIT`.

## 16. Inventorying Certificates, PKI, and Private-Key References

### 16.1. Certificate Inventory Differs from Secret Inventory

X.509 certificates hold public keys and CA-signed metadata. **Certificates are not private keys**, letting collectors gather cert metadata from CAs/endpoints without touching private keys. Inventory should track:

| Field | Meaning |
|---|---|
| `certificateId`/thumbprint | Public certificate identifier |
| `serialNumber` and `issuer` | Unique ID within CA context |
| `subject` and `subjectAltNames` | Bound identity/host/service |
| `notBefore`/`notAfter` | Validity window |
| `keyUsage`/`extendedKeyUsage` | Intended usage (client/server auth, etc.) |
| `publicKeyAlgorithm` | Public key algorithm |
| `privateKeyHandle` | KMS/HSM/vault reference, never key value |
| `certificateAuthorityId` | CA/trust anchor |
| `revocationState` | Status and check timestamp |
| `deploymentTargets` | Hosts, ingress, service mesh, clients |
| `ownerTeam`/`businessPurpose` | Accountability and business need |
| `renewalDueAt`/`lastObservedUseAt` | Renewal schedule and telemetry |

### 16.2. Issued Certificates Are Not Automatically Deployed

```text
CA:
  New certificate ISSUED, not expired

Vault:
  New certificate bundle SAVED

Load balancer:
  Still presenting old certificate

Monitoring:
  Client handshake still observes old cert
```

**Renewal is incomplete** even after the CA mints a new cert. Reconcile issuers, deployment stores, and live endpoint handshakes.

### 16.3. Private Keys and Certificates Have Distinct Lifecycles

One private key can be reused across successive certificates. If policy mandates **fresh key material**, renewing the certificate while keeping the old private key fails compliance. Inventories should track public-key fingerprints/key handles to verify keys rotated, without exporting private keys.

Rotating **leaf certificates**, rotating **key pairs**, and rotating **CA/trust anchors** are three distinct operations with different rollout plans and risks.

### 16.4. Revocation Layers to Observe

- **CA:** Is the certificate revoked/expired?
- **Verifier:** Does it enforce trust chains, intended usage, SANs, and revocation?
- **Deployment:** Which certificate is the endpoint actually presenting?
- **Runtime:** Do open TLS sessions or cert-bound access tokens stay usable?
- **Authorization:** Which grants/roles does the principal still hold post-authn?

Never assume marking a cert revoked at the CA makes every verifier drop connections instantly. CRL/OCSP lag, caching, offline clients, and live sessions extend usability.

### 16.5. SSH Credentials

For SSH, distinguish **SSH client public keys**, **SSH host keys**, and **SSH certificates**. Inventory fingerprints, principals, hosts/authorized principals, key validity, owners, and trust points.

A human key left in `authorized_keys` across servers post-Leaver is **residual access**, even after IdP disablement. Scan beyond single home directories to include bastions, Git servers, deploy bots, and SSH CA policies.

## 17. Vaults, KMS/HSM, and Federation Bindings

### 17.1. Secrets Managers Supply Metadata, Not Complete Proof

Vaults provide item paths, secret versions, ACLs, rotation schedules, and audits. Yet secrets may have been **copied outside the vault**.

```text
Vault secret version
  → Credential registration at issuer
  → Consumer workloads/deployments
  → Target authentication
  → Current grants / effective permissions
```

If a vault shows deleted while the Authorization Server still accepts the old client secret, inventory must flag **drift**, not `revoked verified`.

### 17.2. Key Management Inventory

KMS/HSM can supply:

- Key handles, owners, purposes (sign/decrypt/encrypt).
- Creation/rotation states, aliases, and versions.
- Key-use policies and principals allowed to call `Sign`/`Decrypt`.
- Key-usage audit/telemetry.
- Trust mappings across public keys, certificates, and verifiers.
- Disabled/revoked key evidence.

**Non-exportable private keys** do not make signing services invulnerable: an attacker permitted to call the signer abuses the key without ever reading raw key material.

### 17.3. Federation Also Carries Credential-Like Trust Assets

Workloads using OIDC federation instead of static secrets still rely on:

```text
Issuer:
  https://issuer.example.org

Allowed subject:
  repo:org/invoice-export:environment:production

Audience:
  cloud-token-exchange

Mapped role:
  invoice-export-prod-reader
```

Overbroad issuer/subject wildcards let unrelated workloads mint production tokens/roles. Inventory **trust policies, allowed audiences/subjects, issuer keys, role mappings, owners, and policy versions**.

### 17.4. Never Use Vault Paths as Sole Credential IDs

Paths get renamed/moved and hold multiple versions. Use stable credential IDs and source versions so renames aren't mistaken for revocations or newly written secrets at old paths mistaken for original credentials.

## 18. Privileged Credentials and PAM

### 18.1. High Privileges Demand Deeper Inventory

High-risk credentials include:

- Domain/cloud administrators.
- Database superusers.
- CA signing keys and cert issuer accounts.
- Secrets vault root/privileged operators.
- Backup deletion/restore credentials.
- Production CI/CD deploy principals.
- IAM role-management APIs.
- Break-glass credentials and emergency accounts.

Classify risk by **effective privileges**, not just whether `admin` appears in the credential name.

### 18.2. PAM-Managed Does Not Mean Every Access Path Is Governed

PAM may onboard an account and rotate its password while the same account retains:

- Separate SSH keys outside PAM.
- Local/API credentials created by another team.
- Personal access tokens.
- Downloaded cloud access keys.
- Active sessions/tokens with independent TTLs.
- Unvaulted emergency credentials.

Inventory must reconcile PAM-managed accounts against actual keys/roles at targets rather than mistaking PAM's list for full reality.

### 18.3. PAM-Specific Evidence

```text
Credential ID
  ├─ PAM vault item
  ├─ Target privileged account
  ├─ Checkout requester and approval
  ├─ Checkout time and expiration
  ├─ Rotation event / post-use controls
  ├─ Privileged session reference (if any)
  └─ Target/issuer readback
```

Never copy raw passwords or full session recordings into credential inventory; keep references to protected evidence stores.

### 18.4. JIT/JEA Still Needs Inventory

Just-in-Time (JIT) and Just-Enough-Access (JEA) shrink duration/scope, yet you must track:

- Which principals are eligible to activate?
- Who approves?
- Which tokens/leases are issued?
- When do privileges expire?
- Do privileged sessions keep running past expiry?
- Are SoD and actual auditing enforced?

An expired PAM lease never guarantees API keys created outside PAM were revoked.

## 19. Rotation: From Credential Inventory to Action

### 19.1. Every Credential Needs a Runbook

Actionable records must answer:

1. Which issuer accepts it and exposes revocation APIs?
2. How many consumers use it?
3. Can old/new run concurrently?
4. Who approves/owns it?
5. What is the cutover window limit?
6. How is the new credential tested?
7. How is the old credential verified rejected by the issuer?
8. How does compromise response differ from scheduled rotation?

### 19.2. End-to-End Rotation

```mermaid
flowchart TD
    A["Inventory detects due / incident"]
    B["Confirm issuer, owner, consumers, and grants"]
    C["Normal or emergency rotation?"]
    D["Issue new credential from trusted source"]
    E["Update consumers + canary/cutover"]
    F["Verify authn + authorization with new credential"]
    G{"New credential PASS?"}
    H["Revoke old credential at issuer"]
    I["Read back old state + monitor residual usage"]
    J{"Old credential unusable?"}
    K["Update registry/version/evidence; close"]
    X["Safe rollback / incident / exception"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G -->|"Yes"| H
    G -->|"No"| X
    H --> I
    I --> J
    J -->|"Yes"| K
    J -->|"No/Unknown"| X
```

On confirmed leaks, organizations may revoke immediately instead of waiting for graceful cutover, per authorized incident decisions.

### 19.3. Overlap Windows

During cutover, an OAuth client may temporarily hold two credential versions:

```text
Credential family: INVOICE-EXPORT-CLIENT

Version V3:
  state = RETIRING
  issuer still accepts = true
  old consumers = 2
  overlap window ends = 2026-12-03T12:00Z

Version V4:
  state = ACTIVE
  issuer accepts = true
  new consumers = 2

Closure:
  V3 issuer accepts = false
  V3 unexpected usage = none (per observation coverage)
```

Two active keys during an approved overlap are not automatically an error; leaving the old key alive forever while marking rotation complete is.

### 19.4. Credential Expiry Differs from Authorization Expiry

An OAuth client secret may stay valid for months while a JIT role lasts 30 minutes. Tokens hold their own lifetimes. Inventories must track **separate expirations** and never extend privileges simply because a credential rotated cleanly.

### 19.5. Rotation Does Not Fix Overbroad Roles

Rotating a secret mitigates old-secret leaks yet never removes `*:*` permissions. Link credentials to RBAC/ABAC grants and run dedicated least-privilege reviews.

## 20. Revocation and Readback: When Is It Done?

### 20.1. States Never to Collapse

| Status | What Happened |
|---|---|
| `REVOCATION_REQUESTED` | Revocation requested |
| `ISSUER_APPLIED` | Issuer received and processed command |
| `ISSUER_STATE_VERIFIED` | Issuer reports credential inactive |
| `TOKEN_ISSUANCE_BLOCKED` | Old credential can no longer mint new tokens |
| `TARGET_GRANTS_UPDATED` | Target entitlements/roles updated |
| `TARGET_READBACK_VERIFIED` | Target state read back |
| `ISSUED_TOKENS_HANDLED` | Already-issued tokens addressed per policy |
| `EFFECTIVE_ACCESS_DENIED` | Sensitive actions no longer Permit in test scope |
| `EXCEPTION_OPEN` | One or more steps could not be verified |

Some providers prohibit safely probing old credentials. Document **actual evidence and limitations** rather than fabricating verified events.

### 20.2. Deleting a Secret in Vault Does Not Revoke at the Issuer

```text
Vault:
  Secret item deleted

Authorization Server:
  Client secret registration still ACTIVE

Attacker:
  Has copy from old CI log

Result:
  AS can potentially issue access tokens.
```

Revoke client auth credentials at the issuer, and handle roles/grants and issued tokens per risk. Deleting CI logs or Git history never erases copies already held by attackers.

### 20.3. Surviving JWTs and Sessions

Disabling an OAuth client or revoking refresh tokens blocks new tokens, yet **issued access JWTs** may keep passing offline resource server validation until `exp` without live checks.

Depending on architecture, use:

- Short token TTLs.
- Introspection/current-state authorization.
- Revocation epochs/denylists.
- Sender-constrained tokens.
- Risk-based API checks on roles/tenants/lifecycles.
- Invalidating app/PAM sessions.

Inventories should tie credential revocation to **token/session families and target enforcement** without storing raw bearer tokens.

### 20.4. Certificate/SSH Revocation

PKI revoking a cert doesn't mean verifiers updated CRL/OCSP or closed open connections. Removing an SSH key on one host doesn't remove it from other hosts.

Inventory deployment/verifier scopes to know **where to read back**; never extrapolate across an entire fleet from one API response.

### 20.5. One Principal Holding Multiple Credentials

Revoking key V3 leaves the account usable if V2/V4 or another certificate stays active. Distinguish scope clearly:

- **Credential rotation:** swaps one authentication path.
- **Principal suspension:** blocks all credentials of that principal per policy.
- **Account deprovision:** removes account/grants and sessions at target.
- **Workload retirement:** cleans up all linked principals/issuers/targets.

## 21. Orphan, Dormant, Shadow, and Shared Credentials

### 21.1. Orphan Credentials

Credentials become orphaned when no valid owner/workload exists or the workload retired while the issuer still accepts them. Examples:

- API keys from closed projects.
- SSH public keys of departed Leavers.
- OAuth clients of deleted deployments.
- Sponsorless DB logins.
- Certificates of decommissioned servers.
- Cloud access keys lacking principal registry correlation.

### 21.2. Dormant Does Not Mean Orphan

“Zero usage in 90 days” might be a DR credential, an unlogged test system, or genuinely unused. **Last-used evidence carries sources and blind spots**; never blindly delete production credentials due to missing telemetry.

### 21.3. Handling Ownerless Accounts

1. Verify issuer still accepts the key.
2. Hunt correlation in service catalogs, apps, CI refs, and target logs.
3. Assess privilege/scope/data risk.
4. Assign an authorized reviewer/risk owner.
5. Assess dependencies and outage impact of revoking.
6. Apply temporary mitigations, owner, and deadline.
7. Transfer ownership or revoke/decommission.
8. Read back and archive evidence.

### 21.4. Shared Secrets Multiply Blast Radius

Sharing one credential across three workloads makes it hard to:

- Attribute which workload actually used the key.
- Contain compromises to a single target.
- Clarify ownership and approvals.
- Rotate without risking multi-team outages.
- Avoid cascading rotations when one person leaves.

Separate principals/credentials per workload or trust boundary where suitable, documenting time-bound exceptions and compensating controls while sharing persists.

## 22. Architecture for Collecting Credential Metadata

### 22.1. Components

```mermaid
flowchart LR
    AS["IdP / OAuth AS"] --> C["Read-only collectors"]
    PKI["PKI / Vault / KMS"] --> C
    CL["Cloud / K8s / CI"] --> C
    APP["SaaS / DB / PAM"] --> C
    SCAN["Exposure scanners"] --> C
    C --> N["Normalize + provenance"]
    N --> MAP["Identity/principal/workload correlation"]
    MAP --> DB["Credential metadata registry"]
    DB --> R["Risk & policy checks"]
    R --> CASE["Owner review / remediation cases"]
    CASE --> EXEC["Approved action executor"]
    EXEC --> VERIFY["Issuer/target readback"]
    VERIFY --> DB
    DB --> AUD["Audit / coverage / KPI"]
```

Collectors should be read-only; a separate **controlled action executor** handles revocations/rotations so inventory analysis bugs never wipe production accounts.

### 22.2. Collector Requirements

- Complete API pagination; never silently drop pages.
- Least-privilege per-source/tenant permissions.
- Bounded retries with backoff on 429/5xx.
- Checkpointing for interrupted runs.
- Idempotent upserts keyed by stable source IDs.
- Event ordering and source revisions.
- Snapshot start/end timestamps.
- Pre-ingestion data minimization/field allowlists.
- Zero logging of raw-secret request/response payloads.
- Monitoring source freshness and collection failures.
- Owned dead-letter/error queues.
- Tenant isolation and audited inventory reads.

### 22.3. Event-Driven + Periodic Reconciliation

```text
Event stream:
  Fast signal when client secret is created/revoked.

Periodic inventory snapshot:
  Catches missed events or out-of-band credential creation.

Target readback:
  Verifies remediation genuinely took effect.
```

Event streams give speed; periodic snapshots ensure coverage. Neither alone suffices for high-risk credential visibility.

### 22.4. Never Turn Collector Errors into Empty Inventories

On API timeout, record:

```json
{
  "sourceId": "CRM-SaaS",
  "collectionState": "FAILED",
  "coverageStatus": "UNKNOWN",
  "reason": "CONNECTOR_TIMEOUT",
  "lastSuccessfulSnapshotReference": "CRM-SNAP-20261120"
}
```

Never delete 100 existing key records after a failed scan and report “0 active API keys.”

## 23. Pseudocode: Normalization, Correlation, and Risk

### 23.1. Protected Metadata Collection

```text
function collectCredentials(source, tenant):
    verifyReadOnlyCollectorIdentity(source, tenant)
    nextCursor = INITIAL
    records = []

    do:
        page = source.listCredentialMetadata(
            tenant, nextCursor, approvedFieldAllowlist
        )

        if page.error:
            recordCollectionFailure(source, tenant, page.error)
            return INCOMPLETE

        for item in page.items:
            record = normalize(
                sourceId = source.id,
                tenantId = tenant,
                externalCredentialId = item.id,
                credentialType = item.type,
                issuerState = item.state,
                timestamps = item.timestamps,
                principalRef = item.principalRef,
                observedAt = trustedNow()
            )

            records.add(record)

        nextCursor = page.nextCursor
    while nextCursor exists

    commitSnapshotAndCoverageEvidence(records)
    return COMPLETE
```

Pseudocode, not a specific cloud or vault API. **Field allowlists** block raw secrets from entering at the source rather than ingesting everything and scrubbing later.

### 23.2. Identity Correlation

```text
function correlate(record):
    principal = findPrincipalByStableKey(
        record.issuerId, record.tenantId, record.principalRef
    )

    if principal missing:
        openException("UNMATCHED_PRINCIPAL", record.id)
        return UNKNOWN

    beneficiary = authoritativeIdentityOrWorkloadMapping(principal)

    if beneficiary ambiguous:
        openException("AMBIGUOUS_IDENTITY", record.id)
        return NEEDS_REVIEW

    owner = resolveCurrentOwner(beneficiary)

    if owner missing or no longer valid:
        openException("INVALID_OWNER", record.id)

    saveCorrelationWithSourceProvenance(record, principal, beneficiary)
    return CORRELATED
```

Never guess ownership from similar email display names or the last editor of a config file.

### 23.3. Explainable Risk Classification

```text
function classifyCredentialRisk(credential):
    signals = []

    if credential.hasPrivilegedEffectiveGrant:
        signals.add("PRIVILEGED")

    if credential.isLongLivedWithoutApprovedException:
        signals.add("LONG_LIVED")

    if credential.ownerUnknown:
        signals.add("UNOWNED")

    if credential.sharedAcrossTrustBoundary:
        signals.add("SHARED_CREDENTIAL")

    if credential.workloadRetiredAndIssuerStillActive:
        signals.add("ORPHAN_ACTIVE")

    if credential.exposureEvidenceExists:
        signals.add("POSSIBLE_COMPROMISE")

    if credential.targetStateUnverifiable:
        signals.add("UNKNOWN_COVERAGE")

    if credential.scopeExceedsApprovedPolicy:
        signals.add("EXCESS_PRIVILEGE")

    return riskPolicyWithVersion(signals)
```

No single mandatory risk scoring formula applies everywhere. Policies need owners, versions, thresholds, and escalation paths.

### 23.4. Retain History Rather Than Auto-Deleting

When a previously observed credential disappears from a fresh scan:

```text
previouslyObserved = true
currentSourceSnapshotComplete = true
presentNow = false
inventoryState = PENDING_REMOVAL_CONFIRMATION
lastSeenAt = previous timestamp
```

Account for source semantics and consistency. If a snapshot failed, **never** mark existing records removed. Retain history for incidents/audits.

## 24. Data Quality, Coverage, and Freshness

### 24.1. Data Quality Dimensions to Maintain

| Attribute | Question to Answer |
|---|---|
| **Completeness** | Collected all in-scope issuers/targets? |
| **Freshness** | When was data observed? |
| **Accuracy** | Are principals, key IDs, owners, tenants right? |
| **Uniqueness** | Any duplicate records from renames or path shifts? |
| **Consistency** | Do registry, issuer, and target agree? |
| **Traceability** | Source/version/timestamp/evidence tracked per field? |
| **Credential-type coverage** | API keys, certs, SSH, OAuth, DB covered? |
| **Environment coverage** | Dev, staging, production, DR covered? |
| **Human/NHI coverage** | Both personal tokens and machine keys visible? |
| **Actionability** | Right authorized people/runbooks available to revoke? |

### 24.2. “100% Owned” Does Not Mean Full Enterprise Inventory

Suppose collectors find 800 credentials and 790 have owners. Owner coverage across **observed records** is 98.75%. Yet if 200 SaaS API keys sit outside any connector, the organization cannot claim 98.75% enterprise owner coverage.

Reports must separate:

```text
Source coverage:
  Issuers and targets fully collected.

Observed credential owner coverage:
  Collected records with valid owners.

Unknown/unobservable sources:
  Systems lacking APIs/scanners/permissions.

Remediation verified:
  Findings resolved with target readback.
```

### 24.3. Risk-Based Freshness

A production signing key or global-admin API key needs near-real-time event signals and frequent metadata checks compared to a lab environment public certificate. No universal cadence applies everywhere; tune to risk, source capability, and revocation SLAs.

### 24.4. Owner Mapping Must Be Actionable

A non-empty `owner=team-old` where the team disbanded and nobody receives alerts is still an **ownership failure**. Verify escalation paths, backup owners, business sponsors, and transferability.

### 24.5. Never Paint `UNKNOWN` Green

```text
VERIFIED_ACTIVE
VERIFIED_REVOKED
EXPIRED_BY_POLICY
PENDING_REMEDIATION
UNKNOWN_SOURCE_UNAVAILABLE
UNKNOWN_TARGET_NO_READBACK
CORRELATION_AMBIGUOUS
UNOWNED_NEEDS_REVIEW
```

These labels are internal examples. Crucially, **`UNKNOWN` must never default to safe**, and reported statuses must never overclaim beyond source evidence.

## 25. Protecting the Credential Inventory System Itself

### 25.1. Inventory Is Also a Sensitive Asset

Even without raw secrets, inventories reveal:

- Service names, cloud tenants, API topologies.
- Lists of privileged principals.
- Key IDs and rotation schedules.
- Owner/on-call/emergency contacts.
- Systems lacking controls.
- Resource scopes and data connectivity paths.

Treat inventories as **sensitive operational metadata**, guarded by RBAC/ABAC, tenant isolation, access logging, retention, and export controls.

### 25.2. Component Permission Separation

| Component | May Do | Should Not Do |
|---|---|---|
| Collector | List/read metadata on authorized sources | Read plaintext secrets, revoke, grant admin roles |
| Correlation worker | Map identities and owners | Create target credentials |
| Inventory viewer | View metadata per role/tenant | Read all vault secret values |
| Risk reviewer | Attest owners/justifications and issues | Mutate issuer state directly |
| Remediation executor | Revoke/rotate per approval and scope | Alter approvals/evidence itself |
| Auditor | View appropriate evidence | Edit/delete inventory history |
| Platform admin | Operate pipelines | Disable auditing or unconditionally downgrade risk ratings |

### 25.3. Preventing Confused Deputy in Collectors

If a collector reads multiple tenants, users must not swap `tenantId` in API calls to inspect another tenant's metadata. Inventory backends must **authorize requesters by tenant and purpose**, not merely hide UI dropdowns.

### 25.4. Do Not Turn Registry into a Credential-Testing Endpoint

An endpoint saying “Check if this API key works” easily turns into an oracle for guessing or validating stolen secrets. Use **issuer status APIs**, metadata, and sandboxed negative tests; never send repo-discovered raw secrets against production endpoints.

### 25.5. Integrity and Change Control

Editing owners, lowering risk classes, or marking `REVOKED_VERIFIED` requires:

1. Authorized actor.
2. Reason and approval/policy version.
3. Trusted timestamp.
4. Unaltered original observation records.
5. Append-only auditing or suitable integrity controls.
6. Readback evidence when updating effective states.
7. Alerts or independent reviews for privileged credentials.

Never allow the custodian of an unreviewed secret to set `approved=true` and lower risk without an independent reviewer.

## 26. Audit Evidence and Investigations

### 26.1. Useful Events

```text
CREDENTIAL_DISCOVERED
CREDENTIAL_SOURCE_COLLECTION_COMPLETED
CREDENTIAL_SOURCE_COLLECTION_FAILED
CREDENTIAL_CORRELATED
CREDENTIAL_CORRELATION_FAILED
CREDENTIAL_OWNER_ASSIGNED
CREDENTIAL_OWNER_TRANSFERRED
CREDENTIAL_RISK_CLASSIFIED
CREDENTIAL_OUT_OF_POLICY_DETECTED
CREDENTIAL_ATTESTATION_REQUESTED
CREDENTIAL_ATTESTED_KEEP
CREDENTIAL_ROTATION_STARTED
CREDENTIAL_ROTATION_CUTOVER_VERIFIED
OLD_CREDENTIAL_REVOKE_REQUESTED
CREDENTIAL_REVOKED_AT_ISSUER
CREDENTIAL_TARGET_READBACK_VERIFIED
CREDENTIAL_RESIDUAL_USAGE_DETECTED
CREDENTIAL_ORPHAN_DETECTED
CREDENTIAL_EXCEPTION_OPENED
CREDENTIAL_EXCEPTION_CLOSED
```

### 26.2. Illustrative Audit JSON

```json
{
  "eventType": "CREDENTIAL_RECONCILIATION_DRIFT_DETECTED",
  "credentialId": "CRED-20319",
  "principalId": "OIDC-CLIENT-INVOICE-EXPORT",
  "issuerId": "CORPORATE-AUTH-SERVER",
  "targetSystem": "INVOICE-API",
  "environment": "PRODUCTION",
  "issuerObservedState": "ACTIVE",
  "desiredState": "REVOKED",
  "workloadLifecycleState": "RETIRED",
  "evidenceSource": "AUTH_SERVER_METADATA",
  "sourceRevision": "rev-205",
  "observedAt": "2026-11-23T00:00:00Z",
  "riskClass": "HIGH",
  "remediationCaseId": "SEC-INC-7031",
  "policyVersion": "credential-governance-v6",
  "rawCredentialStored": false
}
```

Educational schema only, not a SCIM/OAuth/OIDC standard or specific SIEM schema. Timestamps and IDs are hypothetical examples.

### 26.3. Evidence Stronger Than a “Revoked” Label

A user setting `credential.status=REVOKED` is merely a claim. Stronger evidence links:

- Request/approval.
- Issuer revoke action/response.
- Issuer state readback.
- Target role/grant readback.
- Token/session mitigation.
- Safe negative verification that out-of-policy actions fail, where feasible.
- Exception closures with owners.

### 26.4. Retention and Privacy

No single retention period fits every industry and credential type. Follow security policies, personal data rules, legal obligations, incidents, and legal holds. **Never retain raw tokens/secrets** just so auditors can “re-check them.”

## 27. KPIs and Alerting

### 27.1. Dashboard Aligned with Control Objectives

| KPI | Meaning |
|---|---|
| **Source coverage** | Share of issuers/targets fully collected |
| **Credential count by type** | Total credentials across keys/passwords/certs/token grants |
| **Unowned active credentials** | Active records lacking valid owners |
| **Orphan active credentials** | Retired workloads whose keys stay active |
| **Long-lived without exception** | Credentials violating age/expiry policies |
| **Rotation due/overdue** | Credentials needing or past rotation deadlines |
| **Old-key residual usage** | Old keys still authenticating post-cutover |
| **Expired-but-accepted** | Expired credentials still accepted by verifiers |
| **Privileged credential count** | Credentials tied to elevated rights |
| **Shared across trust boundaries** | Secrets shared across teams/tenants/environments |
| **Personal tokens in automation** | Human PATs driving jobs/services |
| **Cross-environment trust grants** | Dev/staging paths reaching production |
| **Discovery freshness** | Age of source observations |
| **Correlation success rate** | Share cleanly linked principal → workload → owner |
| **Unverified revocation cases** | Revocations lacking target readback |
| **Incident revoke latency** | From alert to issuer/target deny |
| **Post-Leaver credentials** | Unresolved credentials tied to Leavers |
| **Evidence completeness** | Records carrying issuer, principal, owner, grants, status, timestamps |

### 27.2. Context-Rich Alerting

```text
Alert:
  Credential still active after workload retirement

Credential:
  CRED-20319 (not raw secret)

Principal:
  OIDC-CLIENT-INVOICE-EXPORT

Risk:
  High; token audience INVOICE-API

Evidence:
  Issuer active at T
  Workload retired at T-2d

Owner:
  Finance Platform / IAM Security

Action:
  Assess dependency
  Revoke issuer key and affected grants
  Verify runtime denied or document residual risk
```

Never put raw credential values in alerts or tickets to “make checking easier for teams.”

### 27.3. Findings, Exceptions, Incidents, and Outage Risks

- **Policy finding:** overdue key with no signs of exposure.
- **Governance exception:** missing owner/approval.
- **Security incident:** signs of credential compromise or illicit use.
- **Operational risk:** expiring certificate risking an outage.
- **Coverage failure:** collector unable to scan source.

Separate categories to respond proportionally. Missing last-used logs do not prove compromise; a high-risk key with an owner and clean audit is still unsafe if leaked.

### 27.4. Never Report Beyond Coverage

If only 80% of sources are observed, having 100% owner coverage across that 80% **does not mean 100% of organization credentials are inventoried**.

## 28. Incident and Exception Runbooks

### 28.1. Secret Leaked in Git/CI Logs

1. Never copy raw secrets to chat/tickets or inventory.
2. Identify type/issuer/credential ID from trusted sources.
3. Correlate principal/workload/owner/target.
4. Check issuer state via metadata API.
5. Assess grants, privileges, token sessions, and exposure timeline.
6. Revoke/rotate credentials at issuer per severity.
7. Block new tokens; handle live tokens/sessions per risk.
8. Audit target actions, grant edits, and sibling credentials.
9. Clean/purge authorized copies without mistaking cleanup for revocation.
10. Read back issuer/target; run safe verification tests where feasible.
11. Record residual risk and owned exceptions.
12. Update inventory, controls, and evidence.

**Deleting secrets from commits never revokes stolen copies.**

### 28.2. Orphaned Credentials

1. Verify issuer still accepts the key.
2. Trace owner/workload via catalogs, CI, audits, and targets.
3. Classify privileges and blast radius.
4. Assess dependencies/outage impact if revoked.
5. Escalate to app/data/risk owners.
6. Constrain rights or tighten monitoring if needed.
7. Transfer authorized ownership or revoke/decommission.
8. Read back and close with evidence.

### 28.3. When Rotation Impacts Production

- Check old/new credential versions.
- Confirm all needed consumers migrated.
- Never extend old-key overlap indefinitely.
- Use risk-approved canary/rollback plans where suitable.
- Reconcile actual issuer state, sessions, and grants.
- On compromises, prioritize blocking old keys per incident policy despite disruption.

### 28.4. When Issuers Fail or Lack Readback

Inventory must record `UNKNOWN/EXCEPTION`, keep source timestamps, and evaluate extra mitigations. Never auto-“close” just because a revoke request fired or timed out.

## 29. Practical Scenario: Credential Inventory Is Green Yet Residual Keys Survive

### 29.1. Context

An enterprise uses HRIS, IdP/SSO, IGA, vault, Kubernetes, OAuth AS, cloud IAM, CRM SaaS, databases, and CI/CD. The IAM team inventories only vault secrets, counts 120 owned records, and reports 100% compliance.

However, three workloads exist: `invoice-export`, `crm-sync`, `backup-job`. Several credentials were created outside central workflows.

### 29.2. Timeline

```text
Nov 01  Vault inventory:
        120 records, 100% have owner fields.
        No source coverage report.

Nov 05  Developer An creates a CRM API key directly inside SaaS.
        Key holds contacts-export rights, outside vault.

Nov 07  invoice-export CI shares an OAuth client secret
        with backup-job to save setup effort.

Nov 09  Vault rotates old client secret and updates invoice-export.
        backup-job keeps the old secret in env config.

Nov 10  Inventory marks "rotation complete".
        Old secret stays ACTIVE at OAuth AS.

Nov 12  HR Mover: An transfers from Sales to Finance.
        An's vault access is removed; SaaS CRM key stays active.

Nov 15  Backup project closes; Kubernetes job deleted.
        Cloud principal and DB login survive.

Nov 17  Secret scanning spots old client secret in CI artifact.

Nov 18  OAuth AS still issues access tokens using old secret.
        API still carries role exceeding invoice-export's scope.

Nov 19  Auditor asks for proof credentials were revoked
        post-Mover and backup decommission.

Nov 20  Dashboard stays green because it only counts 120 vault secrets.
```

### 29.3. Analysis Questions

1. Why doesn't 100% owner coverage prove complete source coverage?
2. Which issuers/targets remain uninventoried?
3. What problem does An's direct CRM API key pose?
4. Why didn't vault rotation revoke the secret at the AS?
5. How must root credentials and consumers be modeled?
6. When the backup job is deleted, which credentials/principals can still operate?
7. What privilege and credential updates does An's Mover require?
8. Should scanners store raw secrets in inventory?
9. How can old-secret token-minting ability be verified safely?
10. Does disabling the OAuth client invalidate all JWT access tokens?
11. Which roles/grants govern the secret's blast radius?
12. Which evidence allows truthful case closure?

### 29.4. Resolution Path

**Step 1 — Fix coverage.** Add metadata collectors or controlled discovery across OAuth AS, SaaS API keys, cloud IAM, DBs, CI secret references, Kubernetes, and PKI/SSH in scope. Report **source coverage, observed owner coverage, and unknown sources** separately.

**Step 2 — Handle shadow API key.** Correlate the CRM key to its target principal, An, and the CRM business owner. Due to An's Mover event, evaluate personal rights and likely revoke the API key. Never equate vault group removal with SaaS credential revocation.

**Step 3 — Split shared client secrets.** Give `invoice-export` and `backup-job` separate principals/bindings per trust boundary. Map every consumer before cutover. A leak in backup must not endanger invoice privileges.

**Step 4 — Revoke at issuer.** After valid migration, revoke the old client secret at the OAuth AS, review issued access tokens, and read back state. Since the secret leaked, emergency revocation may override convenient overlap.

**Step 5 — Decommission backup.** Deleting the Kubernetes deployment didn't touch cloud principals, DB logins, vault secrets, or grants. Inventory ties workloads to every target to revoke and read back per system.

**Step 6 — Evidence.** Log credential IDs/versions, issuer status, owner decisions, HR Mover, workload retirement, OAuth issuance metadata, app role readbacks, token/session actions, and exceptions. Never store secrets in audits.

**Step 7 — Improve reporting.** Dashboards should track orphan counts, old-key residual usage, overdue rotations, source coverage, issuer/target readbacks, and post-Leaver exposure instead of merely counting named vault entries.

### 29.5. True/False Practice

1. “Credential inventory must know which principal owns a credential and which issuer accepts it.”
2. “A list of vault secret paths proves all API keys are governed.”
3. “Identity, account, credential, grant, and token/session carry distinct semantics.”
4. “One principal can hold multiple active credential versions.”
5. “Raw refresh tokens should be stored for easier auditing.”
6. “Access-token issuance metadata can be tracked without storing bearer token strings.”
7. “Public certificates and private keys must be protected identically.”
8. “A CA issuing a new certificate proves endpoints deployed that certificate.”
9. “Vault deletes a secret yet the AS can still accept a copied secret.”
10. “SCIM standardizes all OAuth client secrets/API keys across every SaaS.”
11. “Leavers may leave behind SSH keys and personal tokens outside the IdP.”
12. “Owner Mover may necessitate rotating secrets they knew.”
13. “A retired workload whose client secret stays active signals an orphan.”
14. “Zero last-used records prove a key was never used.”
15. “Key fingerprints aid correlation yet do not prove valid ownership.”
16. “Failed source collection should be recorded as zero keys.”
17. “Rotation completes only after old credentials are handled and verified.”
18. “Offline access JWTs may remain accepted by APIs after client secret revocation.”
19. “Credential risk depends on grants/roles and resource scopes.”
20. “Non-exportable HSM keys still risk abuse via unauthorized signing calls.”
21. “Onboarding an account into PAM does not automatically govern all SSH/API keys of that account.”
22. “`UNKNOWN` data quality should never be treated as healthy.”
23. “Secret scanners can produce false positives and do not prove active issuer state.”
24. “Sharing one secret across workloads expands blast radius.”
25. “Owner coverage must be reported alongside source coverage.”
26. “Inventory should separate read-only collectors from remediation action executors.”
27. “Removing raw secrets from Git history automatically revokes keys at issuers.”
28. “An HTTP 2xx response may require readback to confirm target state.”
29. “An approved credential does not prove API runtime privileges remain appropriate.”
30. “Owner records must carry actionable escalation routes.”

**Answers:** 1 True; 2 False; 3 True; 4 True; 5 False; 6 True; 7 False; 8 False; 9 True; 10 False; 11 True; 12 True; 13 True; 14 False; 15 True; 16 False; 17 True; 18 True; 19 True; 20 True; 21 True; 22 True; 23 True; 24 True; 25 True; 26 True; 27 False; 28 True; 29 True; 30 True.

## 30. Credential Inventory Implementation Checklist

### Before Building

- [ ] Clear scope across issuers, targets, tenants, environments, and credential types.
- [ ] Separated identities/principals/credentials/grants/tokens/sessions.
- [ ] Human lifecycle sources and service/workload catalogs established.
- [ ] Metadata schemas, source provenance, and stable identifiers defined.
- [ ] Read-only collectors with approved field allowlists.
- [ ] Zero raw passwords/tokens/private keys stored in inventory.
- [ ] Sources of truth defined per attribute.
- [ ] Owners, backup owners, sponsors, and escalation paths established.
- [ ] Risk classification and SoD/approval policies defined.
- [ ] Rotate/revoke/readback plans created per credential type.
- [ ] Dedicated security controls and audits governing the registry itself.

### During Collection and Reconciliation

- [ ] Complete API pagination with bounded retries/backoff.
- [ ] Source observations carry `observedAt` and collection status.
- [ ] Records never wiped due to connector timeouts.
- [ ] Correlation keyed by issuer/tenant/stable principal ID.
- [ ] Detects orphan/unowned/shared/long-lived credentials.
- [ ] Compares desired grants against actual issuer/target states.
- [ ] Links multiple versions and consumers.
- [ ] Never assumes blank last-used means genuinely unused.
- [ ] Alerts on exposed credentials or active keys post-retirement.
- [ ] Unknown coverage surfaced transparently.

### During Mover, Leaver, Rotation, or Decommission

- [ ] Personal access to vault/CI/PAM revoked.
- [ ] Ownership transferred to accountable people/teams.
- [ ] Keys potentially exported/exposed evaluated.
- [ ] Credentials rotated/revoked at issuers per risk.
- [ ] New token issuance blocked from old credentials.
- [ ] Surviving active tokens/sessions handled.
- [ ] Unneeded grants/roles/direct target access removed.
- [ ] Issuers and targets read back.
- [ ] Old callbacks/jobs blocked from re-granting.
- [ ] Critical workloads never deleted blindly without plans.
- [ ] Exceptions logged whenever runtime denials cannot be verified.
- [ ] Evidence retained without logging raw credentials.

## 31. Principles to Remember

1. **Credential inventory is knowing which credentials exist, whose they are, where they live, and whether they remain valid**, never just listing secret names.
2. **Identities, accounts/principals, credentials, tokens/sessions, and authorization grants are distinct layers** requiring accurate correlation.
3. **Never store raw secrets, passwords, refresh/access tokens, cookies, or private keys**; store metadata/key IDs/issuer/vault references only.
4. **Source coverage and owner coverage are not identical**; report unobservable gaps explicitly.
5. **One credential can have multiple versions and consumers**, so govern overlap, sharing, and off-vault copies.
6. **IdP/AS, PKI/CA, KMS/HSM, vault, cloud IAM, DB, SaaS, CI/CD, and PAM are distinct sources**; no single connector covers everything.
7. **SCIM and directory provisioning never replace inventorying all OAuth client secrets, API keys, SSH keys, or app-local sessions.**
8. **RBAC/ABAC/SoD and resource scopes drive blast radius**, so credential risk cannot be computed from key age alone.
9. **Joiner–Mover–Leaver and workload lifecycles must coordinate without conflation**; owner Leaver does not automatically mean deleting the workload.
10. **Shadow credentials, shared secrets, unowned/retired workloads, stale keys, and direct grants are actionable findings.**
11. **Public certificates and private keys differ**; issuance, deployment, trust, and custody must all be reconciled.
12. **Deleting secrets in vaults or repos never revokes secrets at issuers**, especially once raw values escaped.
13. **Rotation finishes only when new credentials work and old credentials are verified unusable across scope**, not just when a new key is generated.
14. **Issued JWTs/tokens/sessions can remain accepted after credential revocation**; apply runtime mitigations and log residual windows.
15. **Collectors should read metadata only, while remediation enforces approvals, version guards, audits, and readbacks.**
16. **`UNKNOWN`/`FAILED COLLECTION` must never report healthy**; evidence must substantiate conclusions.
17. **Audits must link credential IDs, principals, issuers, owners, grants, lifecycles, and target states** without storing raw secrets.
18. **The ultimate goal is zero out-of-policy access**, not merely turning an inventory dashboard green.

A **Credential Inventory** program within **Tokens and Credentials** enables enterprises to uncover human and workload authentication paths sitting outside central IAM, trace owners, and clean up residual keys after role changes. Combined with **Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, PAM, PKI/KMS, auditing, and service identities**, inventory directly curbs **privilege creep, orphaned credentials, and residual access**.
