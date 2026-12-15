# Credential Rotation for Non-human Accounts in the IAM Identity Lifecycle

## 1. What Is Credential Rotation?

**Credential rotation** is the **controlled process of replacing authentication material currently used by a non-human account** with new authentication material, distributing it to the right workloads/consumers, verifying operations with the new value, and then **invalidating the old value where authentication is verified**.

A **non-human account (NHA)** is an account or principal representing a machine, application, service, bot, scheduled job, CI/CD pipeline, integration, workload, or device rather than an interactively logged-in human user. NHAs may authenticate via passwords, API keys, OAuth client secrets, private keys, certificates, short-lived tokens, or workload identity mechanisms.

For example, job `invoice-sync` uses API key A to connect to the invoicing system. Under safe rotation, the organization does not merely create key B. It must confirm:

1. Key B was **created for the exact NHA, environment, tenant, and scope**.
2. The target system **accepts B**.
3. Every instance of the job has **switched to B**.
4. No consumer still depends on A.
5. Key A has been **invalidated at the target**.
6. A's rejection and B's operation have been **verified**.
7. Audits and inventory reflect the current credential version.

**Core point:** `NEW_CREDENTIAL_CREATED` differs from `CONSUMERS_UPDATED`, which differs from `OLD_CREDENTIAL_REVOKED`, which differs from `ROTATION_VERIFIED`.

### 1.1. Position in the IAM Identity Lifecycle

Credential rotation is part of managing identity and access lifecycles:

- **Joiner:** new hires may receive NHA administration permissions, without receiving default plaintext secret viewing.
- **Mover:** when an owner transfers teams, hand over ownership and assess secrets they previously had access to.
- **Leaver:** revoke personal access, transfer workload ownership, and rotate/revoke exposed or at-risk credentials.
- **Service onboarding:** register service identity, owner, targets, permissions, and authentication method.
- **Service operation:** manage TTL, expiry, renewal, rotation, auditing, and reliability.
- **Service decommission:** revoke credentials, roles, and sessions, and prevent credentials from being re-issued.

Rotation shortens the window during which an exposed secret can continue being exploited, yet **does not replace least privilege, secret protection, or real revocation capability**.

## 2. Why Are Non-human Credentials Often Harder to Govern Than Human Passwords?

An NHA can run continuously across many replicas without a human interactively logging in to change passwords, and may span multiple systems.

| Characteristic | Impact During Rotation |
|---|---|
| Runs automatically 24/7 | Changing a secret incorrectly can cause widespread outages |
| Multiple instances/replicas | Some pods run on A while others have moved to B |
| Distributed dependencies | Must know all consuming apps, batch jobs, and connectors |
| No interactive MFA | Needs suitable machine/workload identity mechanisms |
| Secret copied in many places | Hard to prove copy A vanished from every location |
| High privileges | One leaked key enables lateral movement or tenant takeover |
| Unclear ownership | No one to coordinate and approve changes |
| Credentials may not expire | Old secrets stay usable unless explicitly revoked |
| One account serves multiple consumers | Rotation impacts lesser-known consumers |
| Heterogeneous target APIs | Creation, activation, overlap, and revocation differ by system |

A sound design balances **confidentiality, least privilege, availability, auditability, and revocability**. "Rotate as often as possible" is not the sole criterion if swapping secrets leaks credentials or triggers constant outages.

## 3. Distinguishing Account, Identity, Credential, Secret, and Role

| Concept | Definition | Example |
|---|---|---|
| **Non-human identity** | Governed logical identity for a workload | `svc-invoice-sync` |
| **Service account** | Account used for authN/authZ on a platform | DB user `svc_invoice` |
| **Credential** | Proof establishing identity | Client secret, key pair, token |
| **Secret** | Value that must remain confidential | Password, private key, API key |
| **Credential version** | One revision of authentication material | `invoice-key-v7` |
| **Role/entitlement** | Permissions granted to an identity or account | `invoice:read` |
| **Authorization policy** | Conditions determining PERMIT/DENY | Tenant A only, read only |
| **Lease/TTL** | Validity duration of an issued credential/permission | 15-minute temporary DB user |
| **Secret reference** | Path or identifier pointing to a vault secret | `vault://prod/invoice/reader` |
| **Owner** | Person/group with business/technical accountability | Finance Platform |

**Rotation changes credentials**, not necessarily service identities, accounts, or permissions. Swapping API key A for B while B still holds `tenant:admin_all` leaves **overprivilege risk untouched**.

### 3.1. Access Tokens Are Not Long-Lived Passwords

Access tokens usually expire automatically and are re-fetched from an issuer. For short-lived credentials, operational focus shifts toward **issuance, renewal, expiry, and revocation** rather than running fixed shared-password swap workflows. Specify **which component is being rotated**: client auth keys, access tokens, certificates, cloud role sessions, or database secrets.

## 4. NHA Credentials Requiring Rotation Governance

| Type | Where Used | Typical Replacement Mechanism |
|---|---|---|
| Static service password | DB, LDAP bind, legacy ERP | Change password at target, update consumers |
| API key | SaaS, payments, observability APIs | Create new key, shift traffic, revoke old key |
| OAuth client secret | Authorization server | Register new secret, switch client, invalidate old secret |
| Private key for client assertion | OAuth confidential client | Generate new key pair, update JWK/cert registration |
| mTLS certificate/private key | Service mesh, API gateway | Rekey/renew, update trust, retire old cert |
| SSH private key | SFTP, automated host access | Install new public key, switch client, remove old key |
| Cloud access key | Legacy cloud integrations | Create scoped new key, disable/delete old key |
| Database dynamic credential | Vault/secret engine | Issue temporary role/account, TTL/revoke |
| CI/CD token or PAT | Pipelines, repositories, deployments | Create scoped new token, update secret store, revoke old |
| Signing key | JWT/service assertions | Manage key IDs/JWKS; transition signer/verifiers per protocol |
| Encryption key | KMS/application data | **Key rotation and re-encryption** are distinct problems, not always auth credential rotation |

### 4.1. Never Assume Every API Supports Two Active Credentials Simultaneously

Some services allow **multiple active keys**, some allow **only one active password**, some support **dual-password**, and some immediately invalidate the old key on change. Read the target contract and test before picking a rotation sequence.

## 5. Security Objectives and Operational Objectives

A good rotation design should meet these criteria:

1. **Right principal:** new key belongs to the exact service account/tenant/target.
2. **Least privilege:** new key never escalates privileges beyond policy.
3. **Secret confidentiality:** neither A nor B leaks into logs, Git, tickets, or artifacts.
4. **Controlled distribution:** only approved consumers receive B.
5. **Application continuity:** legitimate work keeps running within availability thresholds.
6. **Old credential retirement:** A loses validity at the target system.
7. **Verifiability:** evidence shows B works and A is denied.
8. **Auditability:** tracks actor, owner, key version, task, and policy.
9. **Failure containment:** timeouts/partial failures do not spray unlimited keys.
10. **Lifecycle governance:** owner changes, workload decommissioning, and JML impacts are handled.

### 5.1. Failing One Criterion Leaves Rotation Incomplete

For example, B works while A stays active is **dual-credential exposure**, not `ROTATION_VERIFIED`. Conversely, A is revoked while half the replicas still lack B is an **availability incident**, even if blocking the old key succeeded.

## 6. Reference Architecture for Credential Rotation

```mermaid
flowchart TD
    HR["HRIS / VMS: JML owner events"] --> CATALOG["Service catalog / CMDB"]
    OWNER["Business / Technical Owner"] --> CATALOG
    CATALOG --> IAM["IAM / IGA desired account + permissions"]
    IAM --> ORCH["Rotation orchestrator / policy engine"]
    PEP["RBAC / ABAC / PBAC / SoD"] --> ORCH
    ORCH --> ISS["Vault / PKI / OAuth AS / Cloud IAM"]
    ISS --> STORE["Secret reference + version metadata"]
    ORCH --> TARGET["Target DB / API / Cloud / SaaS"]
    STORE --> DEP["Authorized consumers / agents"]
    DEP --> APP["Pods / VMs / Jobs / Services"]
    APP --> TARGET
    TARGET --> REC["Target readback + negative test"]
    APP --> REC
    REC --> ORCH
    ORCH --> AUD["Audit / incident / metrics"]
    REC --> AUD
```

This diagram is a **logical architecture**. A vault product may double as the rotation engine; a cloud provider may issue short-lived credentials directly without a second secret store.

### 6.1. Three Critical Boundaries

- **Issuer/target:** creates or accepts credentials, and is where A must be disabled.
- **Distribution:** where consumers read or load B (vault paths, sidecars, agents, SDKs).
- **Authorization:** backend/API/DB validating service principal, action, tenant, and resource.

Never equate success at one boundary with completing all three.

## 7. Pre-Rotation Inventory

You cannot safely rotate a credential if **you do not know who owns it or where it is used**.

A minimum inventory needs:

| Field | Role |
|---|---|
| `service_identity_id` | Stable logical principal |
| `account_id`, `target_system` | Account authenticated at target |
| `credential_ref` | Secret/credential identifier, never plaintext |
| `credential_type` | Password, API key, certificate, OAuth client secret |
| `issuer` and `key_id/version` | Issuing authority and version |
| `owner_team` / `business_owner` | Accountable parties |
| `purpose` | Actual business task |
| `environment` / `tenant` | Production/staging, organizational boundary |
| `granted_actions` | Effective permissions per policy |
| `consumer_refs` | Consuming deployments/jobs/hosts |
| `issued_at` / `expires_at` | Lifecycle timestamps |
| `last_rotated_at` | Most recent rotation |
| `rotation_strategy` | Dual-key, single-secret, dynamic lease |
| `rotation_connector` | Executing API/agent mechanism |
| `verification_capability` | Whether key status can be read and safely tested |
| `decommission_event` | Trigger ending NHA need |

**Never store plaintext secrets in the inventory.** Use version IDs, fingerprints, or access-controlled references.

### 7.1. Owner–Credential Relationship

A service account may have separate operational, security, and business owners. Clarify who can **approve key issuance**, who can **update secrets**, and who can **revoke old keys**. Do not let one person edit policy, mint admin keys, and self-approve exceptions where SoD forbids it.

## 8. Mapping Dependencies and Consumers

One secret may be read by multiple consumers:

```text
credential: invoice-api-key-v7
  target: invoice SaaS, tenant-company
  owner: Finance Platform
  consumers:
    - invoice-sync (production, 6 replicas)
    - nightly-invoice-export (production, scheduled)
    - invoice-reconciliation (production, every weekend)
    - legacy-batch-bridge (unknown owner -> blocker)
```

When swapping A for B at 10:00, always-on pods may update right away, yet a weekend-only batch job **may not have loaded B yet**.

### 8.1. Questions to Answer

- Who uses the secret directly?
- Is the secret loaded **per request**, at **startup**, or **cached in-process**?
- Can consumers reload configuration without restarting?
- Are there long-lived connection pools or sessions?
- Are there deployments in offline/air-gapped network zones?
- Are there unmanaged replicas or rarely run cron jobs?
- Do third-party connectors hold the credential outside our refresh control?
- Is backward compatibility needed during an overlap window?
- Which consumers acknowledge the key version and report readiness?

### 8.2. Unknown Consumers Cannot Be Ignored

If `legacy-batch-bridge` lacks an owner, rotation can trigger an outage. **Investigate, test, and define a swap/disable plan** before declaring readiness—unless emergency revocation is required due to compromise.

## 9. Selecting a Rotation Strategy by Target Capability

| Strategy | When Appropriate | Primary Risk |
|---|---|---|
| **Dual active credentials** | API allows A and B active temporarily | Forgetting to revoke A |
| **Single active credential** | Target allows only one active password/key | Consumers must cut over synchronously; potential disruption |
| **Two service accounts** | Blue/green accounts with controlled equal rights | Account creep, SoD drift, and duplicate permissions |
| **Dynamic short-lived credential** | Vault/target supports issuance/leases | Managing TTLs, renewals, and target revocation |
| **Certificate overlap/rekey** | mTLS/SSH/PKI | Trust updates, CA chains, residual sessions |
| **Signing key rollover** | JWT assertions/token signing | KID/JWKS propagation, verifier caches |
| **Managed workload identity** | Cloud/Kubernetes/CI federation | Trust policies, issuer/key rotation, session TTLs |
| **Emergency immediate revoke** | Secret/host compromised | Potential availability loss; containment comes first |

Never run one "rotate all credentials" job with a single algorithm. Maintain a **strategy registry** keyed by credential type and target semantics.

## 10. State Machine for a Rotation Run

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> PRECHECKING: Start approved rotation
    PRECHECKING --> BLOCKED: Unknown owner / dependency / policy
    PRECHECKING --> NEW_ISSUED: Authenticated issuance
    NEW_ISSUED --> TARGET_READY: New credential accepted by target
    TARGET_READY --> DISTRIBUTING: Publish protected version
    DISTRIBUTING --> CONSUMERS_VERIFYING: Consumers switch/reload
    CONSUMERS_VERIFYING --> OLD_REVOKING: All required consumers ready
    CONSUMERS_VERIFYING --> PARTIAL_FAILURE: Consumer outage / uncertain version
    OLD_REVOKING --> OLD_REVOKED: Target confirms old inactive
    OLD_REVOKING --> UNKNOWN: Timeout / status unknown
    OLD_REVOKED --> VERIFYING: Test new works and old denied
    VERIFYING --> VERIFIED: Evidence meets defined scope
    VERIFYING --> PARTIAL_FAILURE: Drift / stale sessions
    PARTIAL_FAILURE --> PRECHECKING: Controlled remediation
    UNKNOWN --> VERIFYING: Readback before retry
    BLOCKED --> PRECHECKING: Owner resolves blocker
    VERIFIED --> [*]
```

### 10.1. States Worth Keeping Distinct

- `NEW_ISSUED`: key B exists; not yet proven accepted by target.
- `TARGET_READY`: B accepted; not yet proven consumers switched.
- `CONSUMERS_VERIFYING`: checking every in-scope consumer.
- `OLD_REVOKING`: revocation command in flight.
- `OLD_REVOKED`: target confirms A is inactive.
- `VERIFIED`: B executes valid actions, A is rejected, and all scoped checks pass.
- `PARTIAL_FAILURE`: partially failed or unverified.

**Never mark `VERIFIED` merely because the vault stored B.**

## 11. Pre-Rotation Preflight Checklist

Before a scheduled rotation:

1. Service identity is active and purpose remains valid.
2. Owner/backup owner confirmed; change ticket/policy valid.
3. Target account and tenant map accurately; never key solely on email.
4. Credential type and target connector identified.
5. Current permissions follow least privilege; do not escalate roles when creating B.
6. Consumer inventory and dependencies have assigned owners.
7. Overlap/single-active mechanism and switch deadline are clear.
8. Alerts, health checks, and safe rollback plan prepared.
9. Evidence of current version A recorded, **without logging A's value**.
10. Issuer/target API permissions for the rotation worker tested; no broad admin granted.
11. Plans exist for network loss, rate limits, timeouts, and partial failures.
12. Safe negative test ready for A and positive test for B.
13. Guard prevents stale rotation jobs from running post-decommission.
14. Maximum overlap duration for A and B enforced.
15. Audit/correlation ID and accountable owner assigned to close the run.

### 11.1. Preflight Must Not Block Emergency Revocation

During a **key compromise**, you may need to **disable A or block it at the gateway immediately**, even if the dependency inventory is incomplete. Emergency runbooks must classify risk and prioritize containment rather than delaying indefinitely for a perfect preflight.

## 12. Dual-Key Rotation Flow to Minimize Disruption

Assume the target supports two concurrent API keys.

```mermaid
sequenceDiagram
    autonumber
    participant O as Rotation orchestrator
    participant T as Target API / Issuer
    participant V as Vault / Secret store
    participant C as Workload consumers
    participant R as Readback / Audit
    O->>O: Precheck identity, owner, policies, dependencies
    O->>T: Create key B (same scoped principal)
    T-->>O: B created, key reference and status
    O->>V: Store B under new version
    V-->>O: Protected version reference
    O->>C: Rollout config/reload to B
    C->>T: Authenticate and perform safe allowed operation with B
    T-->>C: Accepted
    C-->>R: Version/health evidence
    R-->>O: Required consumers ready
    O->>T: Disable/revoke old key A
    T-->>O: Old key status inactive
    O->>R: Verify A rejected and B accepted
    R-->>O: VERIFIED or exception
```

### 12.1. Dual-Key Overlap Must Be Bounded

Overlap is a **transition mechanism**, not a permanent state. If B is distributed yet A remains active past the deadline, raise a `STALE_CREDENTIAL` alert to the owner.

### 12.2. What Permissions Should Key B Hold?

A rotation is never an excuse to create a key with `admin_all` because key A occasionally errored. Preserve or **narrow** permissions to desired access, reviewing roles if current scope is too wide.

### 12.3. Consumer Health Must Be Meaningful

Readiness means more than a `Running` pod. Test a **valid non-destructive connection/operation** using B while confirming auth error rates do not spike.

## 13. Single-Active Passwords: Rotation Requires a Transition Plan

Some databases, LDAP bind accounts, or legacy software support **only one active password**.

### 13.1. Options to Consider

- Swap the password when consumers support **fast refresh/reconnect**.
- Use an approved **maintenance window** with planned downtime.
- Use a **second service account** with identical approved scope, migrate consumers, then retire the old account if policy/target allow.
- Gradually migrate to dynamic credentials or workload identities instead of shared passwords.
- Use a broker/agent that coordinates updating secrets and connections.

Never promise zero downtime if the target **has no way to run A and B concurrently**.

### 13.2. Single-Active Password Procedure

1. Inventory every workload and connection using the account.
2. Verify target behavior, replication, and connection pooling.
3. Choose the timing and accountable owner.
4. Generate B with adequate entropy; protect the secret upon creation.
5. Change the password on the target via an appropriately scoped API/connector.
6. Update the secret reference and trigger consumers to load B.
7. Verify connectivity and application actions with B.
8. Verify A cannot **authenticate new connections**.
9. Handle open connections/sessions created with A if needed.
10. Record outcomes, latency, exceptions, and plans to avoid future outages.

### 13.3. When Rotation Fails Mid-Way

If the target switched to B while the vault still holds A, jobs may fail. Distinguish `TARGET_UPDATED` from `VAULT_UPDATED`, using **idempotent recovery/readback** where possible. Never blindly keep randomizing passwords after timeouts.

## 14. Two Alternating Accounts Strategy (Blue/Green)

Where targets permit two independent accounts `svc-invoice-blue` and `svc-invoice-green`, single-secret downtime can be avoided by:

1. Ensuring both accounts have equivalent owners, policies, and **approved permissions**.
2. Creating/rotating credentials on Green and verifying authorization.
3. Switching consumers to Green and monitoring.
4. Disabling/retiring Blue on schedule.
5. Repeating in reverse next cycle or recreating per policy.

### 14.1. Risks of Two Accounts

- Two concurrent principals can **increase blast radius**.
- Role permissions can drift between Blue and Green.
- Audits must clearly show which account a consumer used.
- Some apps bind data/ownership to account ID; swapping accounts breaks logic.
- SoD and licensing policies may limit duplicate accounts.
- Never leave Blue alive indefinitely post-switch.

**Blue/green is a conditional design**, not a trick universally applicable to every system.

## 15. OAuth Client Secret Rotation

In OAuth 2.0, a confidential client may use a **client secret** to authenticate with the authorization server. Secret rotation happens at **client registration/the authorization server**, then updates all token-requesting workloads.

### 15.1. Logical Steps

1. Identify `client_id`, issuer, tenant, auth method, and consumers.
2. Issue secret B via an authorized management API.
3. Store B in the secret manager; never send via email/chat.
4. Switch token clients to B.
5. Test client authentication at the token endpoint and verify issued tokens carry exact audience/scope.
6. Invalidate secret A at the authorization server.
7. Verify A can no longer obtain **new tokens**.
8. Handle **previously issued access tokens** per expiry/revocation policy.
9. Audit final state and close rotation.

### 15.2. Issued Tokens Are Not Necessarily Invalidated

**Revoking client secret A does not automatically revoke access tokens issued before A was disabled.** Access tokens may remain valid until TTL expiration or until resource servers/issuers enforce specific revocation mechanisms.

### 15.3. ID Tokens vs. Client Credentials

**OIDC ID tokens** serve authentication in OIDC flows for the client audience; they **do not replace access tokens** for calling resource APIs. Rotating a client secret also does not mean rotating the issuer's signing keys or all token validation keys.

## 16. Private Key JWT and Key-Pair Rotation

Instead of shared secrets, a client can use **`private_key_jwt`** or private-key proof of possession.

Components to govern:

- Private key in protected storage.
- Public JWK/certificate registered with the issuer.
- `kid`/key identifier and key version.
- JWT client assertion containing compliant `iss`, `sub`, `aud`, `exp`, and `jti`.
- Validation of allowed signing algorithms, issuer/audience, and replay protection.

### 16.1. Rollover Flow

```text
Generate key pair B securely
  -> Register public key B with issuer
  -> Verify issuer accepts assertion signed by B
  -> Switch workloads to private key B
  -> Stop using A
  -> Deregister/revoke public key A (when safe)
  -> Verify assertion signed by A rejected
```

If a service runs multiple instances and the issuer supports two keys during transition, allow a brief overlap. Otherwise schedule the cutover and manage availability.

### 16.2. JWT Signing Keys vs. Client Authentication Keys

If a service **issues tokens to others**, rotating its signing key impacts **verifier caches/JWKS**. If a service **authenticates itself** with `private_key_jwt`, update its public key registration at the authorization server. Never merge both use cases into one runbook.

## 17. mTLS Certificate and Private Key Rotation

With mTLS, a service proves possession of the **private key** matching an X.509 certificate trusted by a CA/trust chain.

### 17.1. Procedure

1. Identify service identity, SAN/SPIFFE ID, issuer, EKU, and target trust domain.
2. Generate key pair B securely; if A may be exposed, **never reuse private key A**.
3. Issuer issues cert B for the verified identity.
4. Update workloads, and trust stores if changing CA/issuer.
5. Shift new connections to B.
6. Verify certificate chain, SAN, EKU, expiry, and authorization.
7. Revoke/retire cert A per PKI/mesh mechanisms.
8. Verify relying parties **stop accepting A** within scope.
9. Address long-lived TLS sessions/connection pooling when risk requires.

### 17.2. Certificate Renewal Does Not Auto-Revoke the Old Certificate

A CA can issue a new B while A remains unexpired. On **key compromise**, enforce certificate revocation/deny policies; on routine renewal, bound when A stops being trusted.

### 17.3. Never Assume CRL/OCSP Exists Everywhere

Some workload PKIs/meshes prefer **short-lived certificates** and omit leaf-cert CRL/OCSP checks. If immediate blocking is needed, use **principal denial, trust updates, quarantine, and session termination** per real capabilities.

## 18. Automation SSH Key Rotation

SFTP/batch jobs may use long-lived SSH private keys. Rotate in sequence:

1. Generate key pair B using policy-approved algorithm/key size.
2. Distribute **public key B** to the exact account/host; never transmit private keys.
3. Update secret manager with private key B.
4. Test SSH/SFTP with B using proper host key verification.
5. Migrate all jobs to B, including rarely run cron jobs.
6. Remove **public key A** from `authorized_keys` or corresponding auth system.
7. Verify logins with A are denied while B succeeds within scope.
8. Review existing sessions and independent access paths if needed.

### 18.1. Never Disable Host Key Verification

SSH errors during rotation can stem from server host keys or CAs. Never work around them in production with `StrictHostKeyChecking=no`; govern trust and verify hosts properly.

### 18.2. One Key Across Multiple Hosts

If private key A accesses many systems, find **every system trusting public key A**. Removing A from one server leaves A valid on all others.

## 19. Database Passwords and Dynamic Credentials

For database service accounts, targets may support:

- Vault-managed static username/password rotated periodically.
- Two alternating accounts.
- Lease-based dynamic DB users/roles.
- Cloud/identity-based database authentication.
- Certificate-based auth per DB capability.

### 19.1. Dynamic Credential Workflow

```text
Workload identity -> Vault/DB credential issuer
  -> Issue short-lived DB principal with read-only role
  -> Service opens connection with TTL-bound credential
  -> Lease expires or explicit revoke
  -> Target account/role revoked or expired as supported
  -> Reconciliation verifies expected state
```

**Vault TTLs do not guarantee open DB connections close.** Session termination or role checks may be required for sensitive permissions.

### 19.2. Connection Pooling

A pool may keep connections opened while A was valid even after password A changes. Designs need:

- Maximum connection age.
- Credential refresh when opening new connections.
- Health checks covering both auth failures and query permissions.
- Planned pool drain/restart.
- Distinguishing new-connection auth from privileges on already-open sessions.

### 19.3. Password Rotation Is Not Schema Migration

Changing a DB password must never bundle new DDL/admin grants. Credential B must hold only the service's required permissions for its current deployment.

## 20. Workload Identity and Reducing Static Secret Needs

An improvement path is adopting **managed identities or workload identity federation**, avoiding long-lived app API keys.

Examples:

- Kubernetes projected service account tokens with matching audiences.
- CI/CD OIDC assertions bound to repository/workflow/environment.
- Cloud managed identities obtaining short-lived role sessions/tokens.
- SPIFFE/SPIRE X.509-SVIDs or JWT-SVIDs issued/rotated automatically.

### 20.1. What Rotates in This Model?

- Short-lived tokens/credentials **renew/reissue** before expiry.
- SVID certificates rotate automatically in runtime.
- Issuer **signing keys**, CAs/trust bundles, and trust policies follow their own lifecycles.
- Cloud/service role assignments still require recertification and lifecycle revocation.
- You no longer rotate a shared password the service never stored.

### 20.2. Avoid "Secret Zero"

If an app still hardcodes a vault root token to fetch other keys, **secret bootstrap is not eliminated**. Prefer runtime authentication via workload identity, attestation, or tightly scoped/bounded bootstrap mechanisms.

### 20.3. Federation Does Not Automatically Solve Authorization

An issuer can accurately authenticate a workload while an overly broad trust policy lets **any pipeline in the org** exchange tokens for production admin. Bound issuer, subject, audience, environment, tenant, and roles per least privilege.

## 21. Vault/Secret Manager: Versioning, Protection, and Auditing

Secret managers/vaults typically provide:

- Encryption at rest and over TLS in transit.
- Versioning, aliases, and metadata.
- Read/write policies by workload/namespace/tenant.
- Dynamic credential issuance or rotation plugins.
- Access/rotate/revoke audits.
- Controlled TTLs/leases and refresh.

### 21.1. Secret Reference vs. Secret Value

Apps should receive **references or identity-bound access**; never commit password values into YAML. Illustrative configuration:

```yaml
service:
  name: invoice-sync
  environment: production
  identity: workload/invoice-sync

credentials:
  provider: secret-broker
  reference: prod/invoice-api/client
  refresh_mode: reload_on_version_change

target:
  endpoint: https://invoice-api.example.org
  tenant: tenant-a
  required_scope: invoice.read
```

This is a **hypothetical configuration model**, not a standard config file for any specific vault or framework.

### 21.2. Rotating Vault Encryption Keys Does Not Rotate Target Credentials

Rotating KEKs/DEKs encrypting secrets inside a vault does not invalidate an **exposed password/API key A** at the DB/SaaS. Separate **encryption key management** from **external authentication credential rotation**.

### 21.3. Vault Policy Does Not Replace Target Policy

Removing read access to secret A in the vault stops **future retrievals of A**. If an attacker already copied A, you still must **revoke A at the issuer/target** and handle related tokens/sessions.

## 22. Distributing New Secrets to Kubernetes, VMs, and Batch Jobs

Each environment updates differently.

| Environment | How Secret Is Received | Rotation Pitfalls |
|---|---|---|
| Kubernetes mounted Secret volume | File inside container | Values update asynchronously; app must reload |
| Kubernetes env vars | Values at container startup | Usually requires pod restart/rollout to read new value |
| Secret CSI/sidecar/provider | Files, sockets, or SDKs | Depends on driver, sync, and retries |
| VM agent | File updated via agent | File permissions, ownership, reload signals |
| Java/Spring process | Credential provider/cache | Refresh tokens/DB pools must not stick to stale env |
| Batch/cron | Read at job start | Infrequent jobs may go untested with B |
| CI/CD pipeline | Federated identity or secret store | In-flight jobs may still use version A |
| Third-party connector | Credential stored in SaaS/plugin | Requires vendor API updates and verification |

### 22.1. Kubernetes Does Not Guarantee Apps Load New Secrets

If a mounted file updates while a Java process reads it only at startup, the consumer keeps using A. With **environment variables**, values inside running processes normally never change when a Kubernetes Secret updates.

### 22.2. Controlled Rollout

- Update secret references or versions per deployment capabilities.
- Perform rolling restarts/reloads aligned with availability requirements.
- Verify every instance loads B.
- Monitor auth failures and health checks.
- Do not revoke A while valid consumers have not switched, unless responding to compromise.
- Enforce an overlap deadline so A does not linger indefinitely.

## 23. Java Service: Credential Provider and Refresh

For Java services, use **trusted SDKs/providers** to fetch credentials by workload identity or reference. Avoid ad-hoc classes reading password files and caching them forever.

### 23.1. Java Pseudocode

```java
// PSEUDOCODE — interfaces are named for illustration, not a standard Java SDK.
public final class InvoiceApiClient {
    private final WorkloadAuthenticator authenticator;
    private final ScopedCredentialProvider credentials;
    private final HttpTransport transport;

    public InvoiceResponse fetchInvoice(String invoiceId) {
        WorkloadAssertion identity =
            authenticator.attest("invoice-api");

        ScopedCredential credential =
            credentials.obtain(identity, "invoice.read", "tenant-a");

        try {
            return transport.getInvoice(
                credential.protectedHandle(),
                invoiceId,
                "tenant-a"
            );
        } finally {
            // SDK manages TTL/release per protocol; never print tokens.
            credential.closeIfSupported();
        }
    }
}
```

### 23.2. Required Properties

- Cache tokens strictly by **audience, scope, tenant, and principal**.
- Never use a token past `expires_at`.
- Refresh ahead of expiry with jitter so replicas do not stampede.
- Handle `401`/`403` by root cause; never loop indefinitely with stale secrets.
- Never log `Authorization` headers, private keys, or tokens.
- Measure credential version **without exposing secrets**.
- DB connection pools must open new connections using the new credential.
- Credential revocation must execute at the target, not merely clear an object cache.

### 23.3. Never Print Credential B to Logs for Debugging

Wrong:

```text
logger.info("Rotated API key={}", apiKeyB)
```

Right direction:

```text
logger.info(
    "Credential version changed: serviceId={}, credentialRef={}, version={}",
    serviceId, credentialRef, versionId
)
```

Logs should include only permitted references/versions and never secrets.

## 24. Rotation Scheduling: When Should Credentials Change?

Triggers may include:

1. Policy-mandated rotation interval reached.
2. Credential approaching expiration.
3. Suspected key/secret exposure.
4. Secret detected in Git/logs/artifacts.
5. Mover/Leaver of someone who knew the secret or held admin rights.
6. Service changes tenant/environment or owner.
7. Account/role down-scoped and needs a matching scoped key.
8. Credential discovered shared across too many consumers.
9. CA/issuer/trust policy change or authentication method upgrade.
10. Workload decommissioning.
11. Unknown issuer, stale key, or missing owner found in access review.
12. Compliance/internal controls requiring re-issuance.

### 24.1. Do Not Apply Human Password Schedules to Every Workload

Short-lived auto-issued credentials and legacy static secrets need different policies. Base schedules on **revocability, risk, operational impact, and target contracts**, rather than quoting a universal 30/90-day number for every NHA.

### 24.2. When to Rotate Ahead of Schedule

If evidence shows key exposure, **emergency revoke/rekey** takes precedence over maintenance windows. Weigh business continuity risk against active attacker usage risk.

## 25. Approvals, SoD, and Rotation Administration Rights

A rotation engine typically needs high privileges to **create, swap, and revoke** secrets, making it an escalation target if compromised.

| Permission | Purpose | Risk |
|---|---|---|
| `credential:issue` | Mint new credential versions | Path to impersonate services |
| `credential:read` | Read plaintext secrets | Credential leakage |
| `credential:rotate` | Swap credentials at issuer/target | Outages or rotating to attacker-known keys |
| `credential:revoke` | Invalidate credentials | Service disruption |
| `policy:update` | Change who may use credentials | Expanding privileges |
| `owner:change` | Transfer accountable party | Can hijack management control |
| `audit:read` | View evidence | Can reveal system topology |
| `breakglass:activate` | Emergency recovery | Bypasses normal flow if unmonitored |

### 25.1. Least Privilege in Rotation Automation

A job rotating the `invoice-sync` key does not need read access across the entire vault or rights to edit production IAM roles. Scope by **service identity, target, namespace, operation, and time**.

### 25.2. SoD in Rotation

For privileged credentials, separate:

- Requester/proposer of rotation.
- Owner approving the change.
- Executing orchestrator/connector.
- Independent reconciliation verifier.
- Security inspecting incidents/exceptions.

Automation can execute routine rotation under pre-approved policy, yet never let one actor self-escalate or arbitrarily change owners.

## 26. Joiner: Who Is Allowed to Administer NHA Credentials?

When a new employee joins an engineering team:

1. HRIS confirms identity, assignment, and effective date.
2. IAM/IdP provisions account, MFA, and operational groups per policy.
3. IGA derives appropriate service-management roles.
4. Service owner approves scoped config/rotation permissions.
5. PAM/Vault grants **bounded** operational access, preferring JIT when needed.
6. New hire does not automatically gain rights to export plaintext secrets or mint root keys.
7. Audit all NHA management actions.
8. Reconcile actual groups/roles at issuers and targets.

### 26.1. Management Access Does Not Equal Sharing Credentials

Someone can run a rotation job via PAM **without ever seeing** the API key. Hiding plaintext shrinks the set of people considered exposed during Mover/Leaver.

## 27. Mover: Owner or Task Changes

Mover events for NHA operators raise risk if they keep old credential management rights.

Example: An transfers from Finance Platform to Data Platform:

| Subject | Before Mover | Desired State Post-Mover |
|---|---|---|
| An's personal permissions | Can rotate Finance keys | Remove if duties ended; grant new approved roles |
| NHA owner | An/Finance team | Hand over to approved owner |
| Previously viewed secrets | API key A was exported by An | Evaluate rotating/revoking A |
| Workload `invoice-sync` | Running | Keeps running if purpose remains valid |
| CI/CD deploy permissions | An can edit Finance pipelines | Remove or narrow to new assignment |
| Target entitlements | `invoice.read` | Review scope per service function |
| Audit | Old ownership/approvals | Record events and readback |

### 27.1. Do Not Break Workloads Just Because Owners Changed

If the service remains production-critical, **hand over ownership and reduce personal rights** instead of deleting machine accounts. However, if a static credential was viewable or copied by the departing person, treat exposure/rotation based on risk.

### 27.2. Mover of the Service Itself

When a workload moves from tenant A to tenant B, new credentials must bind strictly to **tenant B, environment, and roles**. Credential A must be revoked once unjustified; never let a service retain both A and B scopes out of policy.

## 28. Leaver: Revoking Human Access and Protecting Valid Services

When an employee becomes a Leaver:

1. Disable IdP/SSO accounts and personal PAM/Vault roles per policy.
2. Revoke personal access tokens, SSH keys, and CI/CD credentials.
3. List service credentials the person could **read, export, create, or rotate**.
4. Identify known or at-risk keys needing emergency or scheduled rotation.
5. Hand over business/technical ownership for valid NHAs.
6. Review privileged roles of NHAs and management pipelines.
7. Monitor in-flight rotation jobs so they do not stall without an owner/approver.
8. Update reviewer/approval chains.
9. Reconcile removed human rights and target NHA credential states.
10. Keep services running when purpose remains valid; decommission only from authoritative triggers.

### 28.1. Leaver Does Not Mean Every Key They Created Must Be Deleted Instantly

If An generated a service key at an issuer using a **non-exportable key**, An may never have seen the private key. That risk differs from an exposed plaintext API key. Assess **accessibility, management roles, exposure, and security rules** rather than applying a blind rule to all credentials.

### 28.2. Multiple Contracts/Assignments

If a contractor ends engagement P1 while retaining a valid assignment P2, IAM must remove P1 rights and evaluate P1-linked credentials **without mistakenly locking out P2 workloads/identities**.

## 29. Decommission: Ending NHA and Credential Lifecycles

When service `invoice-sync` retires:

1. Service owner approves retirement date and scope.
2. Inventory all deployments, keys, client secrets, certificates, DB users, roles, and tokens.
3. Stop jobs/traffic per plan.
4. Block new issuance/renewals for the retired identity.
5. Revoke API keys, OAuth client secrets/certificates, and cloud access keys.
6. Disable/delete DB/service accounts per target policy.
7. Remove RBAC/ABAC/PBAC roles and direct grants.
8. Revoke vault leases; close live sessions or connections.
9. Verify targets reject old credentials.
10. Archive audit/metadata per retention, then retire catalog record.

### 29.1. Prevent Old Jobs from Re-Issuing Keys

A rotation job may have been queued before the service retired. **Before issuing/renewing**, workers must read current status/policy/source version and mark stale jobs `SUPERSEDED`.

### 29.2. Deleting Secret Store Entries Is Insufficient

An API key sitting in a container, backup, or laptop can still call APIs until the target blocks it. **Revocation must execute at the issuer/target and be verified.**

## 30. Retries, Idempotency, and Timeout Handling

Rotation spans multiple APIs and networks; you cannot assume every request responds immediately.

### 30.1. Partial Failure Scenario

```text
10:00  Rotation orchestrator requests new key B
10:01  Target creates B
10:01  HTTP response is lost (timeout)
10:02  Worker sees UNKNOWN
10:03  Blind retry creates key C
10:04  Another retry creates key D
10:05  Inventory only knows A, C, D, while B remains active
```

This is **credential sprawl** caused by blind retries.

### 30.2. Handling Strategy

- Use **idempotency keys** when supported by target APIs.
- Attach `rotation_run_id`, `credential_ref`, `target_account_id`, `target_tenant`, and version.
- On timeout, **read back status/version/key list** where supported before retrying.
- Use backoff with jitter and a retry budget.
- Cap active keys; avoid creating ownerless keys.
- Revoke A only once B is distributed/or emergency policy mandates.
- Record `UNKNOWN` when verification fails.
- Assign owners and deadlines to exceptions.
- If an API is non-idempotent, use reconciliation rather than assuming exactly-once.

### 30.3. Idempotency Does Not Override Current Policy

An `ISSUE_KEY` request may be a valid technical duplicate yet **no longer permitted** after the service was suspended/retired or its owner lost rights. Every grant/issuance must check the latest desired state.

## 31. Concurrency and Rotation Event Ordering

Typical conflicts:

- Two rotation jobs run simultaneously.
- Owner Mover changes policy mid-key-creation.
- Leaver invalidates an approver while a job awaits approval.
- Incident demands revoking A right as scheduled rotation switches to B.
- One instance reads the new secret version while another rolls back.
- Service decommissions while a queue still issues new tokens.

### 31.1. Safety Rules

1. Lock or apply optimistic concurrency on **credential/account/target scope**.
2. Every rotation run carries a **version/epoch**.
3. Enforce a single rotation leader or safe concurrent semantics per secret.
4. Incident revocation takes precedence per policy.
5. Never allow old rotation jobs to **restore** a revoked A.
6. Every state transition logs actor, timestamp, and source event.
7. When versions change, workers reload and re-evaluate.
8. Avoid publishing secret metadata before the target accepts it.
9. Check current state before every step that **creates or grants access**.
10. Reconcile after races rather than trusting orchestrator caches.

### 31.2. Safe Orchestration Pseudocode

```text
function rotateCredential(credentialRef, expectedVersion):
    record = loadCredentialRecord(credentialRef)
    identity = loadCurrentServiceIdentity(record.serviceId)

    if record.version != expectedVersion:
        return CONFLICT_RETRY_WITH_FRESH_STATE

    if identity.status in {SUSPENDED, RETIRED}:
        markRotation(SUPERSEDED)
        return DENY_ISSUANCE

    assertAuthorizedOwnerAndPolicy(identity, record)
    assertKnownTargetAndConsumerInventory(record)
    acquireScopedRotationLease(record.issuer, record.accountId)

    state = readTargetCredentialState(record)
    if state == UNKNOWN:
        markRotation(NEEDS_RECONCILIATION)
        return

    candidate = issueNewCredentialIdempotently(record)
    publishProtectedVersion(candidate)
    verifyRequiredConsumers(candidate)

    revokeOldAtTarget(record.currentVersion)
    verifyOldRejectedAndNewAccepted(candidate, record)
    markRotation(VERIFIED)
```

This is **conceptual pseudocode**, not complete production code: real systems need transactions/outbox, failure compensation, source version checks at every step, and target-specific semantics.

## 32. When Rotation Fails: Rollback vs. Forward Recovery

You cannot always "roll back" by re-enabling key A.

| Situation | Appropriate Response |
|---|---|
| B creation fails, A remains safe | Keep A within approved validity, fix bug, and retry |
| B active, consumer failed to update | Safely switch consumer/roll back deployment if A is uncompromised |
| A revoked, B broken | **Forward recovery**: fix consumer or mint key C; never assume A can return |
| A exposed | **Never restore A** to fix an outage |
| Unknown if target accepted B | Read back; do not rotate endlessly |
| Single-active password swapped, app breaks | Use safe recovery runbook; assess exposure |
| CA/trust mTLS rollover breaks | Fix trust bundle/certificate chain; never disable TLS verification |
| One replica still uses A | Isolate/restart properly; do not mark VERIFIED |
| Legacy consumer lacks owner | Open incident/exception with deadline and risk mitigation |

### 32.1. Distinguish Code Rollback from Credential Rollback

You can roll back an application build without **rolling secrets back to A**. Ensure redeployed older builds fetch the **current credential B** instead of hardcoding A.

### 32.2. Never "Fix" Outages by Widening Permissions

Never temporarily grant `vault:admin` or `target:all_access` to every pod just to keep a job running. If break-glass is used, follow bounded approval/monitoring, post-review, and revocation.

## 33. Secret Exposure Incident: Emergency Rotation

Suppose a pipeline is breached and API key A of `invoice-sync` leaks in build logs.

### 33.1. Response Flow

1. **Triage:** identify key ID, target, scope, consumers, and exposure window.
2. **Contain:** block key/identity at target/gateway if supported; accept controlled disruption to cut risk.
3. **Revoke A:** invalidate at issuer/target, not merely deleting vault entries.
4. **Issue B:** issue only to still-trusted workload identities with minimal permissions.
5. **Distribute:** update secret managers/consumers via protected channels.
6. **Verify:** test A is denied and B works within scope.
7. **Investigate:** hunt for unauthorized A usage and affected tokens/roles.
8. **Clean up:** purge/remediate Git/logs/artifacts/backups per incident policy.
9. **Root cause:** fix pipeline secret printing, runner rights, and DLP/secret scanning.
10. **Post-incident:** measure time from detection to effective revocation; save audits.

### 33.2. When a Private Key Leaks

Generate a **brand-new key pair**. Requesting a new certificate signed over the already-compromised private key A does not stop impersonation.

### 33.3. When the Issuer Is Compromised

If a CA, token issuer, or vault control plane is compromised, evaluate **all related credentials/trust roots**, not just one service key. You may need to rotate CAs/keys, halt issuance, update trust bundles, and audit unauthorized credentials.

## 34. Audits and Rotation Evidence

Audits must answer: **Who/what triggered rotation, which credential changed, which target, which consumers, where and when did the old key stop working?**

### 34.1. Useful Metadata Fields

| Field | Purpose |
|---|---|
| `rotation_run_id` | Identifies one rotation execution |
| `service_identity_id` | Workload principal |
| `credential_ref` | Secret reference, containing no value |
| `issuer_id` / `target_system` | Where issued and where verified |
| `target_account_id` / `tenant` | Account and boundary |
| `old_version_id` / `new_version_id` | Tracks A → B |
| `rotation_reason` | Scheduled, key compromise, owner Leaver |
| `initiated_by` / `approved_by` | Actor, owner, approval |
| `policy_version` / `source_event_id` | Authoritative basis |
| `issued_at` / `distributed_at` | Issuance and distribution timestamps |
| `consumer_check_refs` | Per-consumer evidence |
| `old_revoked_at` | Target confirms A inactive |
| `verified_at` / `verification_scope` | Proof target accepts B and denies A |
| `result` / `error_code` | Status and redacted errors |

### 34.2. Audit JSON Example

```json
{
  "event_id": "rotation-evt-2026-0181",
  "rotation_run_id": "ROT-2026-0192",
  "service_identity_id": "svc-invoice-sync",
  "credential_ref": "prod/invoice-api/client",
  "target_system": "invoice-saas",
  "target_account_id": "client-invoice-sync",
  "tenant": "tenant-a",
  "old_version_ref": "key-v7",
  "new_version_ref": "key-v8",
  "reason_code": "SCHEDULED_ROTATION",
  "policy_version": "NHA-CRED-V4",
  "issued_at": "2026-11-23T09:00:00Z",
  "consumers_verified": 6,
  "consumers_expected": 6,
  "old_revoked_at": "2026-11-23T09:15:00Z",
  "verification": {
    "new_credential": "ACCEPTED_WITH_EXPECTED_SCOPE",
    "old_credential": "REJECTED",
    "target_sessions": "ASSESSED"
  },
  "verified_at": "2026-11-23T09:17:00Z",
  "result": "VERIFIED"
}
```

IDs and timestamps are **hypothetical**. **Never record API keys, passwords, OAuth access tokens, client secrets, private keys, JWT assertions, or session cookies** in audit logs.

## 35. Reconciliation: Verifying the Old Credential Truly Lost Effect

A `deleteSecretVersion(A)` call in the vault can succeed while the target API still accepts A. Reconcile across:

- **Desired state:** per service catalog, policy, and rotation plan.
- **Issuer/target credential state:** active, disabled, revoked keys.
- **Consumer state:** which version workloads are actually running.
- **Effective access:** whether the target still permits A to perform actions.
- **Session/token state:** whether issued sessions/tokens stay alive.

### 35.1. Discrepancy Example

```text
Desired:
  svc-invoice-sync uses key B only
  key A revoked
  all production replicas ready with B
  no production_admin entitlement

Observed:
  Vault current version = B
  5/6 replicas use B
  1 replica still uses A
  Target API key A = ACTIVE
  Target role production_admin = PRESENT

Result:
  ROTATION_PARTIAL_FAILURE
  UNEXPECTED_PRIVILEGE
  Remediation owner + deadline required
```

### 35.2. Never Test Sensitive APIs with Real Transactions

Negative tests for A should hit **auth test endpoints, non-destructive APIs, or authorized test environments**. Never verify key revocation by executing real payments, deleting data, or running destructive commands.

### 35.3. Multiple Grants

A principal may hold credentials A/B plus an **independent key C**. Revoking A does not revoke C. During decommissioning or key compromise, inventory every credential and access path.

## 36. Availability, HA/DR, and Break-Glass

Rotation can amplify outages if issuers/vaults/targets fail.

### 36.1. Failure Modes to Prepare For

| Failure | Risk | Mitigation |
|---|---|---|
| Vault unavailable | Workloads cannot fetch B | HA, bounded caching, and fail-safe |
| Target API rate limit | Cannot create/disable keys in time | Backoff, retry budgets, and SLAs |
| Credential issuer outage | Cannot issue tokens/certs | Redundant issuers where feasible, runbooks |
| Cluster rollout fails | Old pods remain on A | Staged rollouts, health/readiness probes |
| Slow secret-store replication | One region misses B | Version-skew monitoring |
| DR restores old secret snapshot | A can get reloaded | Reconcile target state and restore controls |
| Rotation loses its owner | Task stalls unhandled | Backup owners/escalation |
| KMS key unavailable | Cannot decrypt secret B | DR/key governance |
| CA trust rollover fails | mTLS handshakes break | Test trust bundles and controlled overlap |
| Emergency disable causes outage | Valid consumers stop | Incident commander, forward recovery, compensating controls |

### 36.2. Break-Glass Is Not a Permanent Root Token

If recovery access is needed when the vault/issuer fails, emergency accounts must be **strictly limited in count, separately protected, audited, alerted, tested, and rotated post-use**. Never store a permanent root token in a repo as "backup."

### 36.3. DR Can Resurrect Old Secrets

Restoring a backup holding secret A does not authorize reusing A. Before letting workloads run post-DR, check **current key version, issuer/target revocation state, and policy**.

## 37. KPIs/SLOs for a Credential Rotation Program

| KPI | Purpose |
|---|---|
| **Inventory coverage** | % of NHA credentials with owner, target, expiry, and consumer map |
| **Rotation due compliance** | % of credentials processed within policy deadlines |
| **Verified rotation rate** | % of runs with evidence A denied / B accepted |
| **Overlap duration** | Time both keys A and B remain active |
| **Stale credential count** | Old keys remaining active off-plan |
| **Unverified revocation age** | Aging of revocation tasks lacking verification |
| **Consumer convergence latency** | Time for all instances to switch to B |
| **Rotation-induced outage count** | Availability incidents caused by rotation |
| **Emergency response latency** | Time from exposure detection to effective revocation |
| **Orphan credential count** | Secrets/keys lacking owners/purposes |
| **Static credential exposure** | Number/share of services still using shared long-lived secrets |
| **Short-lived identity coverage** | Share of workloads using federation/managed identities |
| **Cross-environment key reuse** | Secrets shared across prod/staging |
| **Failed rotation retries** | Frequency of errors and uncertain states |
| **Repeat findings after Mover/Leaver** | NHA credentials retaining stale human admin paths |
| **Unverified decommission access** | Residual permissions post-service retirement |

### 37.1. Do Not Measure Raw Rotation Counts Alone

Frequent rotations do not equal better security if old keys keep getting left active. Prioritize **verified outcomes, least privilege, fewer static secrets, and shorter exposure windows**.

### 37.2. SLOs Must Match Risk Tiers

A cloud-wide admin credential and a single-schema DB reader have vastly different blast radii. Do not apply identical time thresholds/exceptions without considering risk policies and target capabilities.

## 38. End-to-End Example: `invoice-sync` Migrating from API Key to Workload Identity

Suppose an enterprise runs `svc-invoice-sync` with a static API key A against an invoicing SaaS, deployed on Kubernetes and operated by Finance Platform.

### 38.1. Current State

- Service runs 6 replicas plus a scheduled job.
- Key A holds `invoice.read` for tenant A.
- Key A sits in a vault and several containers read it only at startup.
- Owner has a rotation schedule but lacks readback.
- SaaS supports 2 concurrent active keys.
- Next app release plans to support federated workload identity.

### 38.2. Short-Term Rotation

1. Owner identifies all 7 consumers and running app versions.
2. Orchestrator creates key B with identical scope `invoice.read`.
3. Vault stores B by version; no values logged.
4. Kubernetes performs a rolling rollout for 6 replicas; cron job is tested separately.
5. Health checks call a non-destructive read endpoint.
6. Key A is disabled at the target API, then negative test confirms A is denied.
7. Audit records version refs, consumer evidence, and `VERIFIED`.

### 38.3. Owner Mover

Employee An transfers teams. IAM removes An's personal vault/CI permissions, appoints a new owner, and checks whether An ever read plaintext A/B. If risk exists, schedule early rotation under proper controls, **without deleting the still-needed service**.

### 38.4. Long-Term Shift to Workload Federation

Instead of continually storing static API keys, the service presents workload assertions for short-lived tokens once supported by the SaaS/identity broker. Trust policies bind **issuer, subject, namespace, environment, and audience**. Post-migration, revoke old API keys, reconcile roles, and audit token issuance.

### 38.5. Leaver and Decommissioning

When the owner becomes a Leaver, the workload keeps running under the new owner while personal access is removed. When the service officially retires, IAM/Platform block new issuance, remove roles, revoke remaining credentials, and verify targets no longer accept the old NHA.

**Lesson:** short-term rotation shrinks active secret exposure; **migrating to workload identity** reduces long-lived secret storage, while still requiring lifecycle, policy, and audits.

## 39. Credential Rotation Testing Matrix

| Scenario | Expected Result |
|---|---|
| NHA has no registered owner | BLOCKED/NEEDS_INVESTIGATION |
| Target account mapped to wrong tenant | Never issue or mistakenly revoke |
| Key B granted broader scope than A against policy | Rejected |
| Issuer returns B yet vault write fails | Keep partial state and reconcile |
| Vault holds B yet target rejects it | Do not report TARGET_READY |
| 5/6 replicas on B, one still on A | Do not revoke under routine plan while consumer depends on it, barring emergency policy |
| Cron job has not run since switch | Needs dedicated verification/evidence |
| A and B both active past overlap deadline | Alert stale key |
| Target disabled A yet old session persists | Assess session/token per risk |
| API key A leaked | Emergency revoke/rotate and incident response |
| Private key A leaked | Generate new key pair; never reuse A |
| OAuth client secret A revoked yet old token works | Handle token lifetime/revocation separately |
| Resource API receives token with wrong audience | DENY |
| Token has right scope, wrong tenant | DENY via ABAC/resource checks |
| Staging workload requests production credential | DENY |
| PR CI pipeline requests prod deploy role | DENY |
| Kubernetes Secret volume updates, app fails to reload | Detect via version/health checks |
| Kubernetes env still holds A post-Secret update | Controlled restart/rollout; never assume auto-update |
| Java connection pool keeps using A post-rotation | Drain/recreate connections per policy |
| Single-password target lacks overlap | Maintenance/recovery plan; no false zero-downtime promise |
| Blue/green accounts have mismatched roles | Block switch; evaluate SoD/permissions |
| Vault root token hardcoded in app | Security check fails |
| Logs contain key B | Incident and re-rotate if exposed |
| Target Create Key times out after creating key | Readback/idempotency avoids creating C/D |
| Two workers rotate same account | Concurrency guard blocks conflict |
| Scheduled rotation arrives post-decommission | SUPERSEDED; do not issue |
| Owner Mover while service stays active | Handover, revoke personal permissions |
| Owner Leaver previously viewed static secret | Assess/rotate per risk |
| Multiple valid assignments | Never mistakenly revoke still-justified access |
| DB lease TTL expires while DB user stays active | UNVERIFIED and revoke at target |
| Target rejects A yet B fails | Partial failure; not complete |
| Target lacks readback | UNVERIFIED + owner; do not guess |
| Old app build rolled back containing A | Never re-enable revoked/exposed credentials |
| Service credential restored via backup | Do not resurrect A; reconcile issuer |
| Cert B valid yet wrong SAN | mTLS DENY |
| Cert A revoked yet mesh skips check | Log limitation; use deny/trust/session controls |
| Bot holds `vault:read_all` | SoD/least-privilege failure |
| Cross-env secret reuse | Separate credentials by environment |
| JWT signing rollover with stale JWKS cache | Verify verifier convergence |
| Audit record holds plaintext secret | Test fails; redact/trigger incident |
| Rotation run marked VERIFIED while key A active | Validation failure |
| Service account lost purpose | Decommission and target revocation |
| Issuer outage | Fail-safe; never grant default access |

## 40. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking updating the vault completes rotation | Target still accepts A | Revoke A at issuer and run negative test |
| Creating B without revoking A | Credential sprawl | Overlap deadline and reconciliation |
| Revoking A before consumers are ready | Outage | Dependency map and staged rollout |
| Using one key across the whole system | Huge blast radius | Dedicated credential per service/target/env |
| Forgetting rarely run cron jobs | Job breaks after overlap | Consumer inventory and testing |
| Using email/job name as sole ID | Misidentified principals | Stable service ID, target account ID, tenant |
| Skipping least privilege when issuing B | Overprivileged credential | Current policy evaluation |
| Hardcoding secrets or root tokens | Secret-zero and Git leaks | Workload identity / scoped vault auth |
| Auto-retrying after timeout without readback | Spawns unmanaged duplicate keys | Idempotency and reconciliation |
| Assuming vault TTL closes DB sessions | Residual access | Target/session verification |
| Assuming OAuth secret revocation kills all access tokens | Unexpired tokens persist | Separate token lifecycle controls |
| Assuming a new cert invalidates the old cert | Old cert/key still works | Revocation and target enforcement |
| Running rotations under a departed owner | Lacks authority | Owner handoff and approval guards |
| Deleting bots when human owners become Leavers | Breaks valid services | Separate owner JML from NHA lifecycle |
| Not separating prod/staging | Staging breach hits prod | Environment isolation |
| Deleting keys in secret manager, ignoring SaaS | Attacker still holds copied A | Target-side revocation |
| Measuring rotation success from HTTP 200 | Unverified whether B works / A fails | Verified state + audit |
| Ignoring backups/rollbacks | Resurrects old secrets | Restore reconciliation |
| Leaving service accounts ownerless | Cannot handle incidents | Service catalog/CMDB |
| Ignoring PATs/SSH keys outside the vault | NHA keeps hidden paths | Full credential inventory |
| Disabling TLS/host checks to keep jobs running | MITM/impersonation | Fix trust/PKI properly |

## 41. NHA Rotation Implementation Checklist

Before enabling rotation in production:

- **Inventory:** Are service ID, account ID, credential ref, owner, issuer, tenant, and environment complete?
- **Purpose:** Does the service still have a valid task? Do roles exceed need?
- **Strategy:** Does the target support dual keys, single password, or dynamic issuance?
- **Dependencies:** Are all pods, VMs, crons, and third-party consumers identified?
- **Triggers:** Scheduled, expiry, Mover/Leaver, compromise, or decommission?
- **Security:** Do policies for issuing new keys and revoking old ones enforce proper SoD/approvals?
- **Secret zero:** Do workers/CI use workload identity or protected bootstrap?
- **Distribution:** How do apps reload secrets? Are any instances stuck on stale env vars?
- **Positive test:** Does B succeed on exact allowed actions/resources?
- **Negative test:** Is A rejected at the target? Is B denied out of scope/tenant?
- **Session control:** Are connection pools, tokens, TLS sessions, and live leases handled?
- **Timeout handling:** Are idempotency, readback, and retry budgets in place?
- **Concurrency:** Are simultaneous rotation jobs and stale post-retirement issuances blocked?
- **Rollback:** If A is exposed, is a safe forward-recovery plan ready?
- **Monitoring:** Do alerts catch active old keys, consumer auth failures, deadlines, and SLO breaches?
- **Auditing:** Do logs record version refs, actors, reasons, approvals, and verification without leaking secrets?
- **JML:** Are owner changes handed over cleanly without breaking valid services?
- **Decommission:** Are issuance blocked, keys/roles revoked, and targets verified?
- **DR:** Do restores avoid re-enabling old keys?
- **Closure:** Marked VERIFIED only with full evidence, or exception assigned an owner.

## 42. Principles to Remember

**Credential rotation for non-human accounts is a controlled transition of active authentication identity from an old version to a new version, paired with consumer management and verified revocation at the target system.** It is never merely generating a new secret string.

Key principles:

1. **Separate identity from credentials:** one NHA may cycle through many keys/tokens/certs over time.
2. **Inventory before changing:** know owners, issuers, consumers, targets, and actual permissions.
3. **Pick strategies per target:** dual-key, single-secret, blue/green, dynamic credentials, and federation differ.
4. **Never escalate when issuing B:** rotation never means widening RBAC/ABAC/PBAC.
5. **Protect both A and B throughout:** never commit to Git, logs, tickets, or artifacts.
6. **Switch consumers with evidence:** Kubernetes envs, config reloads, crons, DB pools, and third-party connectors need tailored handling.
7. **Bound overlap:** old keys must not linger indefinitely after workloads move.
8. **Revoke at issuer/target:** deleting a vault entry does not invalidate copied A.
9. **Verify both directions:** B accepted in scope, A rejected at target; handle sessions/tokens separately.
10. **Handle timeouts/retries carefully:** idempotency, readback, and concurrency guards prevent key sprawl.
11. **Never restore compromised keys:** prioritize forward recovery and incident containment.
12. **Prefer workload identities:** reduce long-lived secrets while still governing issuers/trusts/TTLs.
13. **Connect owner JML:** Joiners receive scoped management rights, Movers hand over, Leavers lose human access and trigger exposure reviews.
14. **Govern service lifecycles independently:** never delete valid workloads just because an owner departed; base decommissioning on separate decisions.
15. **Measure verified outcomes:** stale active keys, revocation latency, coverage, rotation incidents, and residual access matter far more than raw swap counts.
16. **Record verification limits explicitly:** targets lacking readback are UNVERIFIED/exceptions, never assumed safe.

**Conclusion:** a credential rotation succeeds only when **legitimate workloads keep authenticating with the new credential at proper least privilege, while old credentials can no longer open unauthorized access paths**. Coordinating **IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC, Vault/PKI, PAM, service catalogs, auditing, and Joiner–Mover–Leaver** lets enterprises keep automated services running while cutting **residual credentials and residual access**.
