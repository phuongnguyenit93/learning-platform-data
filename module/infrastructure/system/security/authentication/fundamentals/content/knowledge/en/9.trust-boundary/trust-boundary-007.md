# Control Plane and Data Plane in Authentication Systems

> **Chapter:** Trust boundary  
> **Topic:** Control plane and data plane  
> **Scope:** Security Authentication Fundamentals — separating where identities, credentials, policies, and keys are managed from where authentication, sessions/tokens, and access decisions are enforced at runtime.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **control plane** and **data plane** in authentication architectures, defining each plane's responsibilities and trust boundaries.
2. Classify operations such as creating accounts, enrolling passkeys, updating policies, verifying passwords, minting tokens, revoking sessions, and checking permissions.
3. Design distribution of configurations/policies/keys from the control plane to the data plane with source verification, versioning, integrity, and staleness bounds.
4. Analyze the blast radius when either the control plane or data plane is compromised, and how to contain impact.
5. Define behavior when the control plane is unreachable, policies or keys are revoked, caches go stale, and disable events arrive late.
6. Build tests and operational metrics proving the data plane enforces authentication policies across every access point.

## 1. Why Separate the Two Planes?

An authentication system handles two distinct categories of work:

- **Control plane:** manages how the system is configured and changed. It governs who can register, which credentials are accepted, MFA policies, trusted keys, per-tenant configurations, and which administrators may alter those settings.
- **Data plane:** processes live traffic at runtime. It verifies credentials, runs challenges, mints or validates sessions/tokens, enforces policies at APIs, and responds to user or service requests.

Example: an administrator enables a passkey requirement for staff in the management console. That change is authored and approved in the **control plane**. After the configuration is validated and distributed, the **data plane** enforces that requirement when employees log in or call sensitive APIs.

Without clear separation between these two planes, a login endpoint could accidentally gain policy-modification privileges, or an admin API could process regular business traffic with excessive privileges. An attacker compromising a low-privilege flow could then escalate to modifying system-wide configuration.

### Quick Visual Overview

```mermaid
flowchart TB
    subgraph CP["CONTROL PLANE — Management and Configuration"]
        ADM["Admin / IAM operator"]
        MGMT["Management API"]
        CFG[("Identity, credential registry, policy")]
        KMS["KMS / HSM / trust anchors"]
        ADM --> MGMT
        MGMT --> CFG
        MGMT --> KMS
    end
    subgraph DP["DATA PLANE — Verification and Enforcement"]
        CLIENT["User / service"]
        AUTH["Authentication verifier"]
        TOK["Session / token service"]
        API["Resource API / policy enforcement"]
        CLIENT --> AUTH
        AUTH --> TOK
        CLIENT --> API
    end
    CFG -->|"Verified, versioned policy/config"| AUTH
    KMS -->|"Key operation or public key"| TOK
    TOK -->|"Token / session context"| API
```

This diagram shows that the two planes may share underlying storage or infrastructure platforms, yet **privileges and responsibilities** must remain separate. Each plane does not have to be an isolated cluster; the degree of isolation depends on risk, scale, and architecture.

## 2. Responsibilities of the Control Plane

The control plane mutates **authoritative state** and distributes rules that the data plane must obey. In an authentication platform, it typically handles:

| Function Group | Example Tasks | Risk If Compromised |
| --- | --- | --- |
| **Identity lifecycle** | Create, disable, re-enable accounts; manage tenants and memberships | Unauthorized account creation, identity hijacking, or recovery |
| **Credential lifecycle** | Enroll/revoke passkeys, TOTP, certificates, API keys | Registering attacker authenticators or retaining leaked credentials |
| **Policy management** | Configure password rules, MFA, session TTL, step-up, risk rules | Lowering authentication requirements, opening bypasses |
| **Trust configuration** | Manage IdPs, issuers, redirect URIs, RP IDs, CAs, JWKS, trust anchors | Accepting forged tokens/certificates or rogue identity sources |
| **Key management** | Create, rotate, revoke, and authorize key usage | Forging tokens, breaking inter-service trust |
| **Administrative access** | Admin permissions, approvals, break-glass, and auditing | Over-scoped privileges, unmonitored changes |
| **Provisioning / federation setup** | SCIM, SSO connections, group/role mappings | Mis-synchronizing roles or granting broad privileges |

The control plane usually receives **fewer requests than the data plane**, yet holds very high privileges. A single misconfigured issuer or signing key can affect millions of subsequent requests. Security therefore cannot be judged merely by request volume or endpoint complexity.

### Changes Requiring Strengthened Protection

- Creating or altering **trust anchors**, CAs, issuers, JWKS, or signing keys.
- Disabling MFA, lowering assurance, changing TTLs, or broadening redirect URIs.
- Adding credentials to admin accounts, altering recovery channels, or linking new IdPs.
- Modifying group/role mappings, tenant scopes, or service account privileges.
- Minting administrative API keys or service credentials.
- Bulk disabling, re-enabling accounts, or changing account-lockout policies.

These actions may require step-up authentication, multi-party approval, bounded validity windows, out-of-band notifications, and tamper-resistant audit records that the actor cannot delete.

## 3. Responsibilities of the Data Plane

The data plane receives and processes **live requests**. Depending on architecture, it encompasses verifiers, login services, token/session issuers, API gateways, resource servers, and policy enforcement points.

| Function Group | Example Tasks | Required Checks |
| --- | --- | --- |
| **Primary authentication** | Verify password hashes, WebAuthn challenges, OTPs, or certificates | Credential matches account, is active, challenge is valid |
| **MFA / step-up** | Verify additional factors, push approvals, user verification | Sufficient factors per policy, anti-replay, attempt limits |
| **Session / token issuance** | Create session cookies, issue access or refresh tokens | Issue only after full verification; appropriate audience, scope, TTL |
| **Session validation** | Verify cookies, session state, and revocation | Session belongs to subject, unexpired, unrevoked |
| **Token validation** | Verify JWTs or introspection responses | Signature, issuer, audience, lifetime, scope, and status |
| **Authorization enforcement** | Allow/deny requests against resources | Permissions on exact action/resource/tenant |
| **Abuse controls** | Rate limits, credential stuffing detection, replay defense | Reliable signals, attempt caps, and risk policies |

The data plane must serve high throughput, low latency, and high availability. Yet **performance must never excuse skipping mandatory security checks**. If caches or policy engines fail, the system must have predefined fallback behavior matched to action sensitivity.

### A Login Request Crossing Both Planes

1. The control plane has configured the account, permitted authentication methods, trusted keys, and MFA policies.
2. The data plane receives the login request, looks up the credential, and verifies the proof.
3. If policy requires step-up, the data plane creates and validates the additional challenge.
4. Once conditions pass, the data plane issues a session/token per configuration.
5. APIs continue verifying tokens/sessions and permissions prior to resource access.
6. If an admin disables the account or revokes a credential, the control plane records the authoritative change and emits events so the data plane stops accepting related contexts.

## 4. Classifying Operations: Control or Data?

Some operations sit along the boundary between planes. Classify them by **purpose and where authoritative decisions live**, not merely by endpoint name.

| Operation | Primary Plane | Explanation |
| --- | --- | --- |
| Admin creates tenant or account | Control plane | Mutates authoritative identity/configuration state |
| Admin mandates MFA policy | Control plane | Defines rules the data plane will enforce |
| User submits password to log in | Data plane | Runtime authentication request |
| Verifier validates WebAuthn signature | Data plane | Processes proof of a login transaction |
| Enrolling a new passkey | **Both** | Data plane may execute the ceremony; control plane persists and governs credential lifecycle |
| User changes own password | **Both** | Data plane verifies session and current password; control plane updates authoritative credential |
| Issuing access token after login | Data plane | Runtime outcome of verification |
| Creating/rotating signing keys | Control plane / KMS | Manages key lifecycle; signing operations may be invoked by data plane via HSM |
| Verifying JWT signature at API | Data plane | Per-request token validation |
| Admin revokes all user sessions | Initiated in control plane, enforced in data plane | Admin decision propagated to session stores/verifiers |
| API checks account status | Data plane | Enforces access policy at request time |
| Editing IdP role/group mapping | Control plane | Configures authority source; live requests still require enforcement |

**Passkey enrollment example:** the user initiates enrollment in the UI; the data plane verifies the current session and generates a challenge. The authenticator creates a credential. The data plane verifies the attestation/registration response per policy and submits valid results to the credential store. Recording credentials, auditing, status, and revocation governance belong to the control-plane lifecycle. Exact splits vary by implementation, but clients must never write public keys directly to accounts without verification.

## 5. Secure Policy and Configuration Distribution

The data plane must learn about new policies without blindly executing arbitrary configuration blobs. A sound pipeline can include:

```mermaid
flowchart LR
    A["Admin edits policy"] --> B["AuthZ check and approval"]
    B --> C["Schema and semantic validation"]
    C --> D["Version / sign artifact"]
    D --> E["Publish via trusted channel"]
    E --> F["Data plane verifies source and signature"]
    F --> G["Check version / rollback policy"]
    G --> H["Load atomically as last-known-good"]
    H --> I["Enforce on requests"]
    I --> J["Telemetry / audit / drift detection"]
```

### Required Properties

**1. Schema validation:** Check types, mandatory fields, bounds, tenant scope, and invalid combinations—for instance, rejecting a policy requiring MFA while leaving the allowed-methods list empty.

**2. Semantic validation:** Evaluate the meaning of changes. For instance, verify new redirect URIs belong to approved domains, TTLs stay within allowed bounds, and issuer updates carry matching key sets and mappings.

**3. Versioning:** Each configuration snapshot carries a monotonically increasing version or explicit revision, issuance timestamp, and target scope. The data plane must not accept an older snapshot simply because it arrived late.

**4. Integrity and authenticity:** Delivery channels need appropriate mutual authentication; artifacts can be signed by a trusted publisher. The data plane verifies signature, signer, tenant/scope, version, and expiration.

**5. Atomic activation:** Load and validate the new config completely before switching atomically. Never let in-flight requests read half old policy, half new policy.

**6. Last-known-good:** Retain the last verified valid snapshot to handle temporary control-plane unavailability. Enforce maximum staleness limits and separate rules for emergency changes such as key revocation.

**7. Controlled rollback:** Reverting to an earlier version must be an authorized, audited action that never resurrects trust anchors or credentials revoked during an incident.

### Example Policy Artifact

```yaml
policy_id: workforce-login
tenant: tenant-42
version: 108
issued_at: "2026-11-22T04:00:00Z"
expires_at: "2026-11-22T06:00:00Z"
login:
  allowed_methods:
    - passkey
    - password_totp
  require_phishing_resistant_for_admin: true
session:
  idle_timeout_seconds: 900
  absolute_timeout_seconds: 28800
  refresh_rotation: true
```

This is an **illustrative example**, not a canonical schema. The data plane must verify the artifact was issued by the control plane for the right tenant and version, and check policy validity against application rules. Never trust `tenant`, `version`, or timestamps solely because they appear in YAML; bind them to a verified publisher.

## 6. Key Management: Control Plane Owns Lifecycle, Data Plane Uses Proof

Token signing keys, encryption keys, TOTP secrets, and passkey private keys serve different roles; never lump them into a single generic “secret.”

| Key / Secret Type | Primary Management Location | Data Plane Usage |
| --- | --- | --- |
| JWT signing keys | KMS/HSM with control-plane lifecycle management | Requests signing via KMS/HSM APIs or authorized mechanisms |
| Verifier/WebAuthn public keys | Protected credential store | Verifies assertion signatures |
| TOTP shared secrets | Protected secret store with restricted access | Computes/validates OTPs during authentication |
| Password hashes | Credential store | Compares passwords against stored algorithms |
| Passkey private keys | User's authenticator | Signs challenges on-device; never sent to server |
| Certificates and trust anchors | PKI/KMS/trust configuration | Verifies chains and connection identities |

### Separating Signing Rights from Key Admin Rights

A good design pattern:

- The control plane is authorized to **request** key creation, rotation, disabling, or revocation under approval workflows.
- The data plane receives permission only to invoke specific operations (e.g., sign with a given key ID) within allowed apps/tenants.
- Key administration APIs must never be exposed on the public Internet alongside login endpoints.
- Never export private keys into application configs or files when an HSM/KMS can retain them.
- Separate permissions to read public-key metadata from permissions to invoke private-key operations.

If the data plane is compromised, an attacker can abuse the signing rights it holds. Restrict keys by purpose, issuer, environment, and lifetime; monitor signing rates; and maintain rapid key revocation or isolation capabilities.

### Key Rotation and Revocation

1. Control plane generates a new key in KMS/HSM and verifies metadata.
2. Publish the new public key (e.g., JWKS) with a unique key ID; data plane and resource servers fetch, validate, and update caches.
3. After the scheduled cutover time, new tokens are signed with the new key.
4. Keep the old public key only as long as needed to verify previously issued valid tokens per TTL and policy.
5. If an old key is compromised, trigger emergency procedures: stop signing with it, mark it compromised, distribute revocation status, and decide to reject tokens signed with that key.

**Emergency compromise revocation differs from routine rotation.** Never keep a compromised public key active merely so old tokens keep working. During an incident, emergency policy must prioritize blocking forged signatures; users may need to reauthenticate.

## 7. Trust Boundaries and Threat Model

The two planes expose distinct assets and attack surfaces.

```mermaid
flowchart TB
    subgraph CONTROL["Control plane trust domain"]
        ADMIN["Admin identity"]
        MAPI["Management API"]
        POLICY[("Policy / account / credential metadata")]
        KMS["KMS / HSM"]
        ADMIN --> MAPI
        MAPI --> POLICY
        MAPI --> KMS
    end
    subgraph DATA["Data plane trust domain"]
        USER["User / workload"]
        VER["Verifier"]
        SESSION["Session / token service"]
        RESOURCE["Resource server"]
        USER --> VER
        VER --> SESSION
        USER --> RESOURCE
    end
    POLICY -->|"Signed versioned policy"| VER
    POLICY -->|"Credential status / public keys"| RESOURCE
    KMS -->|"Restricted crypto operation"| SESSION
    SESSION -->|"Token"| RESOURCE
```

### If the Control Plane Is Compromised

An attacker can:

- Lower MFA requirements or allow weak authentication methods.
- Add rogue IdPs, malicious redirect URIs, untrusted CAs, or untrusted public keys.
- Enroll new passkeys/credentials onto privileged accounts.
- Alter group/role mappings, expand tenant scopes, or create admin accounts.
- Sign tokens with broad-privilege keys or tamper with trust configuration.
- Delete/suppress logs or carve out exceptions hiding activity.

**Impact:** the data plane still enforces policy faithfully, yet the policy itself was maliciously altered. Control-plane integrity therefore underpins every data-plane decision.

### If the Data Plane Is Compromised

An attacker can:

- Bypass credential/MFA verification or forge verification results.
- Steal password hashes, TOTP secrets, session cookies, refresh tokens, or access tokens within process scope.
- Issue unauthorized sessions/tokens if holding issuer privileges.
- Skip account-disabled, audience, or authorization checks.
- Misuse KMS permissions granted to the data plane to sign or decrypt beyond intended scope.
- Forge telemetry or suppress suspicious request logging.

**Impact:** even sound policies cease to be enforced. Runtime hardening, secret isolation, scoped service identities, independent resource-server checks, and behavioral monitoring are essential.

### Cross-Plane Threats

| Threat | Affected Plane | Control |
| --- | --- | --- |
| Admin phishing / session hijacking | Control plane | Phishing-resistant MFA, step-up, session binding, least-privilege admin rights |
| Policy tampering | Control plane → data plane | Approvals, signed artifacts, monotonic versioning, independent audit |
| Config rollback | Control plane → data plane | Reject stale versions, require approval for rollbacks |
| Credential stuffing | Data plane | Rate limits, MFA, abuse detection, safe responses |
| Token theft/replay | Data plane | TTL, audience, sender constraints where applicable, revocation |
| KMS privilege escalation | Inter-plane interface | Per-key/per-action permissions, workload identity, signing audits |
| Event injection or spoofed disable | Control plane → data plane | Publisher authentication, signature/transport trust, schema and version checks |
| Cache poisoning | Data plane | Accept data only from verified sources, TTLs, integrity checks |
| Audit log deletion | Both | Append-only/immutable logs, separated read/write roles, off-host shipping |

## 8. Protecting Communication Channels Between Planes

Never assume two planes are implicitly trusted just because they share an “internal network.” Connections between them are **trust boundaries** requiring authentication and authorization.

### Workload Identity and mTLS

Every service needs a distinct machine identity verifiable via workload certificates or workload identity mechanisms. When the data plane fetches policies, it must prove it is the authorized service for that environment/tenant. When the control plane sends revocation commands, consumers must verify source and scope.

Principles:

- Use **mTLS or equivalent mechanisms** for service-to-service links where appropriate.
- Never share one static admin-privileged API key across all nodes.
- Bind permissions to **service identity, environment, tenant, action, and resource**.
- Grant the data plane read access only to required policy/credential metadata; forbid direct writes to management policies.
- Verify issuer/audience and privileges on service tokens; never accept internal tokens based on signature alone.
- Restrict outbound networking; prevent verifiers from making arbitrary calls to management endpoints or metadata services.

### Network and Interface Separation

Management APIs may reside in a dedicated management network requiring managed admin devices/identities and rejecting traffic from public ingress. Public login endpoints belong to the data plane. Both still need independent authentication, authorization, rate limiting, and logging.

Some organizations share an API gateway or cluster, yet must prove via **route policies, service identities, network policies, and database permissions** that public requests can never reach management functions.

## 9. Caching, Freshness, and Control-Plane Unavailability

The data plane often caches policies, public keys, account states, or credential metadata to cut latency. Caching boosts performance yet raises a critical question: **after the control plane changes a decision, how long may the stale data plane keep enforcing the old one?**

### Classifying Data by Sensitivity

| Data | Cacheable? | Controls Required |
| --- | --- | --- |
| Infrequently changing login policies | Yes, with version and expiration | Max staleness, atomic reload, audit running version |
| Token verification public keys | Yes | JWKS refresh, key IDs, handling new and compromised keys |
| `ACTIVE`/`DISABLED` account status | Depends on sensitivity and SLA | Invalidation, short TTL, versioning, live checks at sensitive points |
| Revoked credential state | Depends on architecture | Propagation speed, denylist/introspection, failure behavior |
| Token signing private keys | Never distributed as config caches | KMS/HSM, non-exportable, minimal signing rights |
| TOTP secrets/password hashes | Accessed only via protected credential store | No arbitrary replication; strict access controls and encryption |

### Three Disconnection Scenarios

**A. Control plane temporarily down while data plane holds a valid policy**

- Continue serving within verified **last-known-good** bounds and defined maximum staleness.
- Never automatically accept unverified new configurations.
- Monitor policy age, alert before limits expire, and plan behavior once bounds are exceeded.

**B. Data plane cannot verify account or credential status**

- For high-impact actions, typically **fail closed**: deny or require an approved fallback method.
- Never turn a backend lookup error into a default `"account active"` assumption.
- Low-sensitivity features may use bounded degraded modes, explicitly defining eligible resources and durations.

**C. Signing key or trust anchor suspected compromised**

- Never rely indefinitely on stale caches merely to preserve availability.
- Maintain emergency channels to distribute revocation status, lock data-plane components, or block specific issuers/keys.
- When compromise status cannot be verified, sensitive actions must opt for safe denial policies.

### Fail-Open / Fail-Closed Decision Matrix

| Scenario | Typically Appropriate Action | Rationale |
| --- | --- | --- |
| Unable to fetch new policy; old verified policy still within bounds | Use last-known-good within limits | Preserves controlled availability |
| Policy exceeds maximum staleness | Block sensitive actions or use approved fallback | Avoids enforcing overly stale rules |
| Cannot check account status for money-transfer API | Fail closed | Prevents accepting disabled accounts |
| Cannot verify revocation status of a suspected leaked key | Fail closed for affected issuer/key | Forged signatures could be accepted if trusting stale cache |
| Telemetry collector temporarily down while verifier works | Follow operational policy with safe buffering and alerts | Not every logging fault matches a verification fault; still prevent silent loss of mandatory audits |

There is no single fail-open/fail-closed answer for all requests. Classify by **asset, impact, sensitivity, data source, and SLA**, then thoroughly test dependency failure behaviors.

## 10. Cross-Plane Revocation and State Changes

When an admin disables an account or revokes a credential, the control plane commits the decision. The data plane must apply it across everything currently in flight:

1. The account cannot start new authentications.
2. Verifiers reject revoked credentials or credentials belonging to disabled accounts.
3. Token issuers halt minting/refreshing tokens for that subject.
4. Session stores and resource servers revoke or check active sessions/tokens.
5. Downstream jobs, delegated access, and account-bound service credentials are handled per policy.
6. Every consumer acknowledges the new version; processing backlogs and errors are monitored.

### Event-Driven Propagation

```mermaid
sequenceDiagram
    autonumber
    participant CP as Control plane
    participant DB as Account store
    participant Bus as Event bus
    participant V as Verifier / Token service
    participant R as Resource APIs
    CP->>DB: Commit DISABLED, status_version = 52
    DB-->>CP: Commit + outbox event
    CP->>Bus: Publish ACCOUNT_DISABLED v52
    Bus-->>V: Event v52
    Bus-->>R: Event v52
    V->>V: Block login/refresh, revoke sessions
    R->>R: Update cache / deny state
    V-->>CP: ACK applied_version=52
    R-->>CP: ACK applied_version=52
```

An event bus accelerates propagation yet **should not be the sole source of truth**. Consumers may go offline, and events can arrive duplicated or out of order. Required safeguards:

- Transactional outbox or equivalent mechanism guaranteeing events are not lost after commit.
- Idempotent consumers comparing `status_version` to discard stale events.
- Retry/backoff, dead-letter queues, backlog alerts, and reconciliation jobs.
- Resource servers checking authoritative state at sensitive boundaries per SLA.
- Audits recording **request time**, **per-consumer application time**, and **actual enforcement cutoff time**.

### Do Not Restore Old Tokens on Re-Enable

When an account is re-enabled, previously revoked sessions/tokens should not automatically come back to life. Re-enabling is a control-plane decision; users typically must reauthenticate to establish a fresh context. If credentials were suspected compromised, require re-enrollment or rotation via secure workflows.

## 11. Control-Plane and Data-Plane Authorization

**Least privilege** applies equally to human users and services:

| Principal | Permissions It Should Have | Permissions It Should Not Have by Default |
| --- | --- | --- |
| Public user | Submit login requests, use own sessions | Edit policies, create admins, read other users' credentials |
| Resource API | Verify tokens and query policy decisions | Alter trust anchors, add IdPs, reset admin MFA |
| Authentication verifier | Read required credential metadata, check proof, invoke permitted KMS ops | Self-modify roles, disable audits, export private signing keys |
| Policy publisher | Publish approved policies | Read passwords/TOTP secrets, call business APIs as users |
| IAM operator | Manage identities/credentials within assigned scope | Unrestricted access across all tenants and all keys |
| KMS administrator | Administer key lifecycles per assignment | Arbitrarily sign application payloads without audits |
| Break-glass operator | Recover services under bounded emergency conditions | Standing unmonitored privileges |

Separation of duties may require that the person proposing a change cannot approve it; key managers cannot unilaterally deploy policies; and operators cannot delete audit trails of their own actions.

In multi-tenant systems, every management action must bind **tenant context** server-side. Never trust `tenantId` in a request body unless the principal is authorized for that tenant. The data plane must likewise check tenant scope when mapping credentials, sessions, issuers, and resources.

## 12. Observability, Auditing, and Measuring Enforcement

A policy existing in the control plane does not guarantee every data-plane node enforces it accurately. You must measure **drift between configured state and runtime enforcement**.

### Suggested Audit Events

| Event / Field | Purpose |
| --- | --- |
| `policy_change_requested` | Requester, scope, justification, and change ID |
| `policy_change_approved` | Approver, step-up verification, version |
| `policy_published` | Version, hash/artifact reference, issuer, timestamp |
| `policy_applied` | Which data-plane node/service applied which version, timestamp |
| `policy_apply_failed` | Schema/signature/version/transport reason or runtime error |
| `key_created`/`rotated`/`revoked` | Key lifecycle audit, key ID, and reason |
| `credential_enrolled`/`revoked` | Credential updates by account reference |
| `auth_verification_result` | Method, outcome, reason code, transaction reference |
| `token_issued`/`rejected` | Issuer/key ID/audience/scope and policy outcome |
| `account_disable_propagation` | Version and consumer ACKs |

Never write passwords, OTPs, TOTP seeds, private keys, session cookies, or raw tokens to audit logs. Use controlled reference identifiers, restrict log read access, protect integrity, and retain appropriately.

### Operational Metrics

- **Policy convergence time:** duration from policy publish until all in-scope nodes/consumers acknowledge the new version.
- **Policy version drift:** count of nodes running a version different from the currently approved one.
- **Stale policy exposure:** count of sensitive requests handled under policies past maximum staleness.
- **Revocation propagation latency:** elapsed time from committing revoke/disable until verifiers and resource APIs reject related credentials/sessions.
- **Unauthorized management attempts:** count of control-plane requests rejected for missing privileges or wrong tenant.
- **Key usage anomaly:** signing rate or caller deviations from baseline.
- **Data-plane policy violation:** count of access decisions violating published policy yet permitted.
- **Control-plane availability / change failure rate:** evaluates change management health; track alongside policy freshness so stale risks aren't hidden.

Example: if 100 data-plane nodes receive policy version 108 yet 4 nodes remain on version 106 past the committed convergence window, dashboards should flag **4 drifted nodes** and identify which sensitive requests still hit them. Never declare “policy deployed” just because the control plane returned HTTP `200` on publish.

## 13. Design Scenario: Enterprise-Wide MFA Policy Change

An enterprise operates three components:

- **IAM Admin Console:** where admins edit MFA policies.
- **Authentication Cluster:** handles login, WebAuthn, TOTP, and session issuance.
- **Business APIs:** validate access tokens before revealing data or approving refunds.

An admin wants to mandate **passkeys or phishing-resistant MFA** for all administrator accounts. One policy update is accidentally targeted at the wrong tenant, and one Authentication Cluster node fails to receive the new version.

### Failure Modes That Can Occur

1. The stale node keeps permitting password + SMS OTP, leaving a weak authentication branch open.
2. Another tenant receives the unintended policy, causing lockouts or altering assurance behavior.
3. Admins alter configurations without step-up/approval, letting a hijacked admin session downgrade policy.
4. Business APIs trust any validly signed JWT without checking account status or scope; old tokens retain access.
5. Without per-node/version telemetry, operations misses the configuration drift.

### Redesigning Safely

1. Admins authenticate with phishing-resistant MFA and are authorized strictly on the target tenant.
2. Policy edits undergo validation, approval, versioning, and signing by a trusted publisher.
3. Each node verifies signature, tenant, version, and schema prior to atomic activation.
4. Nodes lacking the new policy are marked stale; past the staleness threshold, they refuse admin logins under the old policy.
5. Business APIs check issuer, audience, scope, account status, and required access conditions.
6. Dashboards reconcile expected vs. actual per-node versions, alert on drift, and emit independent audits.
7. Any required rollback is executed as a newly approved change; never silently revert to weak policies or compromised keys.

### Data-Plane Decision Flow

```mermaid
flowchart TD
    A["Login / API request"] --> B["Resolve tenant and principal"]
    B --> C{"Policy artifact valid?"}
    C -- "No" --> X["Reject or approved degraded mode"]
    C -- "Yes" --> D{"Version within freshness bound?"}
    D -- "No" --> X
    D -- "Yes" --> E["Verify credential/token and account status"]
    E --> F{"Proof and policy satisfied?"}
    F -- "No" --> Y["Deny / step-up"]
    F -- "Yes" --> G["Check resource permissions"]
    G --> H{"Allowed?"}
    H -- "No" --> Y
    H -- "Yes" --> I["Execute and write audit"]
```

## 14. Acceptance Test Suite

| Case | How to Test | Expected Result |
| --- | --- | --- |
| **Public login calls management API** | Send request to create IdP/policy with regular user session | Rejected; configuration unchanged |
| **Wrong-tenant admin** | Tenant A admin tries editing tenant B policy | Rejected server-side |
| **Policy artifact with invalid signature** | Tamper with a field after signing | Data plane rejects and logs reason code |
| **Stale policy version** | Replay a superseded version | Rejected or handled strictly via authorized rollback |
| **Invalid policy schema** | Set negative TTL or empty allowed methods violating policy | Blocked from publishing/activating |
| **Node receives duplicate event** | Replay the same version | Consumer is idempotent with zero side effects |
| **Out-of-order events** | Deliver version 108 then 107 | Node does not unexpectedly roll back |
| **Control plane temporarily unreachable** | Sever management channel | Data plane uses last-known-good within bounds or defined degraded mode |
| **Overly stale policy** | Pin node on old version past max staleness | Sensitive actions blocked/alerted per policy |
| **KMS key revoked** | Mark key compromised | Stop signing with key; resource servers handle existing tokens per emergency procedure |
| **Data plane loses KMS access** | Revoke service signing rights | Signing fails safely without falling back to hardcoded private keys |
| **Account disable propagation** | Disable account while active sessions/JWTs exist | Login/refresh/APIs blocked within SLA |
| **Cache invalidation failure** | Drop event or leave cache `ACTIVE` | Reconciliation detects drift; sensitive endpoints do not trust stale state indefinitely |
| **Audit tampering** | Operator who made a change tries deleting logs | Prevented or detected via independent log store |
| **Policy enforcement drift** | One node intentionally skips MFA | Tests/telemetry catch non-compliant node |

Testing should cover **both happy paths and failure modes**, multi-node, multi-tenant, duplicate events, out-of-order events, and race conditions. A management API returning success alone does not prove data-plane enforcement.

## 15. Control-Plane and Data-Plane Design Checklist

- **Boundaries:** Which operations mutate authoritative config? Which process runtime requests? Do any APIs or databases share overly broad privileges?
- **Identity:** Do admins, users, and services have distinct identities, appropriate authentication, and least privilege?
- **Policy:** Do policies enforce schema, semantic validation, versioning, signing, tenant scope, and approval workflows?
- **Distribution:** Does the data plane verify source, signature, version, expiration, and activate atomically?
- **Credentials/keys:** Do password hashes, TOTP secrets, public/private keys, certificates, and KMS operations have separate lifecycles and permissions?
- **Runtime:** Does the data plane verify credentials, challenges, tokens, account status, and permissions at the right boundaries?
- **Revocation:** Do disable/revoke flows have propagation, ACKs, retries, reconciliation, and explicit SLAs?
- **Caching/failures:** Are max staleness, last-known-good, risk-aligned fail-open/fail-closed rules, and emergency kill switches defined?
- **Isolation:** Are management APIs separated from public login ingress/networks/identities? Does service-to-service use mTLS/workload identity?
- **Auditing:** Are immutable/independent logs kept for policy, key, credential changes, and access decisions?
- **Monitoring:** Are policy drift, stale exposure, revocation latency, and key usage anomalies tracked?
- **Testing:** Are cross-tenant, rollback, event injection, stale node, KMS failure, and policy bypass cases tested?

### Self-Assessment Questions

1. Why does the control plane receive fewer requests yet pose a broader impact if compromised than the data plane?
2. Does passkey enrollment belong to the control plane or data plane? Point out ceremony execution vs. credential lifecycle management.
3. If the data plane runs policy version 106 while the control plane published version 108, what checks are needed before allowing sensitive requests?
4. Why do signing policy artifacts and checking versions not replace schema/semantic validation?
5. When a JWT signing key is compromised, why is retaining the old public key in cache indefinitely dangerous?
6. If the control plane goes down, should the data plane halt every request? Analyze using last-known-good, max staleness, and resource types.
7. How do you prove an account disable command took effect across every resource API rather than merely being written to a database?
8. Why do workload identity and mTLS not replace API authorization for service-to-service calls?

## Conclusion

**The control plane governs identities, credentials, policies, trust, and key lifecycles; the data plane verifies proof and enforces those decisions on live requests.** Separating the two planes constrains privileges, closes paths from public login to admin functions, and clarifies accountability when configurations change. Yet this boundary works only when policies are source-authenticated, versioned, and atomically distributed; the data plane validates credentials, account status, tokens, and permissions; and revocation, caching, key rotation, and connectivity failures all have defined behaviors. A secure system must prove that **approved configurations reached the right places, run at the right versions, and never let requests bypass checks merely because another component trusted them**.
