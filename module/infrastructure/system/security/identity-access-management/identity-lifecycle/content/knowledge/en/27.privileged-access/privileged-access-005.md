# Vault Credentials in Privileged Access Management and IAM Identity Lifecycle

## 1. What Is a Vault Credential?

A **vault credential** is authentication information or a secret that is **stored, protected, and authorized for use through a secret storage system (credential vault/secret vault)** rather than placed arbitrarily in source code, configuration files, runbooks, or sent directly between users. In **Privileged Access Management (PAM)**, vaults typically protect credentials capable of opening sensitive access such as administrative accounts, production systems, databases, network devices, and infrastructure services.

A **credential** can be a password, SSH private key, API key, client secret, token, or appropriately managed certificate/key. Vaults typically combine capabilities:

- **Protection at rest**: encryption and strict read/write restrictions on secrets.
- **Authentication and authorization**: verifying which human or workload may use which secret.
- **Controlled issuance**: retrieving credentials, receiving temporary credentials, or opening privileged sessions via a broker.
- **Rotation**: changing credentials on a schedule, event, or risk basis.
- **Revocation**: invalidating credentials/leases/access where used, per practical capability.
- **Audit**: logging access, issuance, modifications, and revocations without exposing secrets.
- **Safe operations**: managing expiration, state, owners, recovery, and incidents.

**A vault is not equivalent to a “password box.”** The security goal is **controlling the lifecycle of credential usage rights**, reducing long-term secret copying, and providing evidence of who was granted privileged access capability.

### 1.1. A Brief Example

Administrator An needs to fix an issue on a production server. Instead of using a `root` password sent over chat:

1. An logs into the IdP with appropriate MFA.
2. PAM checks role, ticket, justification, and approved window.
3. PAM/vault allows An to open a privileged session or check out the credential **only when policy approves**.
4. Where feasible, the system uses a **session broker** so An operates without seeing the password.
5. The session is time-bound, audited, and records sensitive actions per policy.
6. When work ends, PAM closes the session and executes corresponding rotation/revocation.
7. IAM reconciles administrative rights, preventing retained access after Mover or Leaver.

Key point: **revoking vault read access does not automatically render an exposed password useless**. If An previously saw a static secret, you must **rotate the credential on the target system** and check issued sessions/keys.

## 2. Why Do Privileged Credentials Need a Vault?

Privileged credentials can create a massive **blast radius** if exposed:

- Domain admin passwords can affect numerous machines and accounts.
- Root/database admin passwords can grant access to sensitive data.
- Cloud-admin API keys can provision resources or open access.
- SSH private keys grant entry to production hosts.
- A service account's client secret may live for years and be used by many jobs.
- Broadly scoped tokens/PATs can bypass human SSO controls.

If these credentials reside in repositories, shared `.env` files, spreadsheets, tickets, or chats, organizations struggle to know **who copied them**, **who retains old copies**, **when to rotate**, and **which permissions to revoke on role changes**.

A vault reduces this risk without eliminating it entirely. A credential returned in plaintext can be copied, screenshotted, captured in memory dumps, or logged. Therefore, design **secretless/non-display mechanisms**, short-lived credentials, least privilege, and target-side rotation where suitable.

### 2.1. Security Objectives

| Objective | Meaning | Verification Question |
|---|---|---|
| **Confidentiality** | Only authorized principals can use or read secrets | Can anyone steal it from logs/backups? |
| **Integrity** | Secrets and policies cannot be altered unauthorized | Who can modify credentials or mappings? |
| **Availability** | Applications needing secrets continue running safely | If vault fails, how do workloads behave? |
| **Least privilege** | Credentials open only required scope | Does a secret hold unneeded tenant-wide admin? |
| **Traceability** | Evidence of requests/issuance/revocation exists | Can it tie to person, workload, ticket? |
| **Revocability** | Capability to invalidate access | Can tokens be revoked or target passwords changed? |
| **Lifecycle governance** | Owners and expirations are managed | When owner leaves, who is accountable? |

## 3. Distinguishing Secret, Credential, Vault, and PAM

| Term | Definition | Example |
|---|---|---|
| **Secret** | Information that must remain confidential | Password, API key, private key |
| **Credential** | Proof or material used to authenticate/authorize | Username + password, certificate + private key, bearer token |
| **Vault** | Store/mechanism governing secrets and credentials | Secret manager or PAM password vault |
| **PAM** | Platform/process controlling privileged access | Approval, session brokering, checkout, rotation |
| **Identity Provider (IdP)** | Service authenticating and issuing SSO login context | OIDC/SAML and MFA |
| **Key Management Service (KMS)** | Manages encryption keys and cryptographic operations per capability | Protects keys encrypting secrets |
| **Hardware Security Module (HSM)** | Device/medium protecting and operating on cryptographic keys | Prevents key export within supported bounds |
| **Secret rotation** | Replaces valid secrets and redistributes to dependents | Changing a database service account password |
| **Dynamic credential** | Short-lived credential generated on demand | Temporary DB user with TTL |
| **Session broker** | Intermediary establishing sessions and enforcing controls | RDP/SSH broker without displaying passwords |
| **Break-glass** | Governed emergency access path | Recovery credentials when IdP/PAM fails |

**Not every vault supports dynamic credential generation, session recording, or automatic rotation.** Specific features and semantics depend on the product, connectors, and target systems. This lesson presents **general principles**, not assuming every product includes every feature.

## 4. Which Credentials Are Commonly Placed in a Vault?

| Type | Example | Risks and Governance Needs |
|---|---|---|
| **Shared privileged password** | Legacy server admin account | Users can copy; requires checkout and rotation |
| **Local administrator password** | Workstation/server local admin | Needs unique per-host credentials where feasible to limit reuse |
| **Database credential** | DB read/write or admin user | Can issue short-lived credentials scoped per workload |
| **SSH private key** | Production host login key | Protect private key, passphrase, scope, and lifecycle |
| **Cloud API key** | Cloud resource access key | Prefer workload identity/short-lived credentials if available |
| **OAuth client secret** | Confidential client secret | Never distribute to public clients; manage rotation |
| **Personal access token (PAT)** | SaaS automation token | Minimal scope, owner, and expiration |
| **TLS private key / certificate** | Server or mTLS client key | Secure distribution, certificate renewal/termination |
| **Service account password** | Batch job/connector account | Manage owner, dependencies, non-disruptive rotation |
| **Break-glass credential** | Approved emergency account | Dedicated protection, approval/monitoring, and testing workflows |

**Do not put everything into a vault simply because it is a string.** Classify data sensitivity, purpose, encryption needs, and lifecycle capabilities per credential type.

### 4.1. Static vs. Dynamic Credentials

- **Static credential:** value outlives a single session or request; e.g., fixed service account password. Vaults can store and rotate it.
- **Dynamic credential:** generated on demand, usually carrying a **lease/TTL** and bounded rights; e.g., temporary DB user for a processing job.
- **Brokered credential:** secret used by PAM to open sessions on a user's behalf without directly showing the secret.
- **Certificate/identity-based authentication:** some systems use short-lived certificates or tokens instead of shared passwords.

Never assume from naming alone that **all dynamic credentials are invalidated immediately upon TTL**; inspect the target engine and actual revocation behavior.

## 5. Reference Architecture: IAM, PAM, Vault, and Target Systems

```mermaid
flowchart TD
    HR["HRIS / VMS / Service catalog"] --> IAM["IAM / IGA: JML, role, SoD"]
    IAM --> IDP["IdP: MFA / SSO"]
    IAM --> POLICY["PAM / Vault policy"]
    U["Administrator"] --> IDP
    W["Workload / CI/CD"] --> AUTH["Workload identity / Attestation"]
    IDP --> PAM["PAM: request, approval, JIT"]
    AUTH --> VAULT["Vault / Secret manager"]
    PAM --> VAULT
    POLICY --> VAULT
    VAULT --> CRYPTO["KMS/HSM / Cryptographic protection"]
    VAULT -->|"Dynamic credential / check-out / rotation"| TARGET["Database / Host / Cloud / SaaS"]
    PAM -->|"Session broker / privileged session"| TARGET
    VAULT --> AUDIT["Audit / Security Monitoring"]
    PAM --> AUDIT
    TARGET --> REC["Readback / Reconciliation"]
    REC --> IAM
    REC --> AUDIT
```

Components may be integrated within a single platform. **Vaults do not necessarily call KMS/HSM directly on every read**, and workloads may access vaults via separate protocols/agents. The diagram is a **logical architecture**, not a mandatory topology.

### 5.1. Two Boundaries to Verify

1. **Who is permitted to request credentials?** IdP/PAM/vault policies decide which principals can retrieve or use secrets.
2. **What does the credential allow at the target?** Target databases, OSes, or APIs enforce actual permissions.

Someone permitted to read `/vault/prod/db` **does not automatically gain full DB administration**, if the issued credential only holds read rights. Conversely, a secret holding a full-privilege admin account turns an overbroad vault policy into a critical flaw.

## 6. How Does a Vault Protect Credentials?

A vault may use **encryption at rest**, TLS in transit, access controls, and auditing. However, exact designs vary by product.

### 6.1. Encryption at Rest

A common model is **envelope encryption**:

1. Secret data is encrypted with a **data encryption key (DEK)**.
2. The DEK is protected by a **key encryption key (KEK)** or equivalent key-management mechanism.
3. The KEK may be stored/protected via KMS/HSM or controlled key systems.
4. When an authorized principal reads, the vault decrypts inside its secure boundary and returns the secret or acts on the client's behalf.

**Encryption does not replace authorization.** An account allowed to read all secrets after logging in remains a risk regardless of strong disk encryption.

### 6.2. Secret Transmission and Handling

- Use **TLS** with certificate/hostname verification.
- Never write plaintext secrets to access logs, error traces, metric tags, or analytics.
- Minimize secret residence time in memory and restrict where memory dumps can be read.
- Never place secrets in URLs, query parameters, or easily logged command-line arguments.
- Use secure delivery channels for containers/VMs and avoid printing secrets while debugging.
- Protect vault backups and replicas at equivalent sensitivity levels.

### 6.3. Encryption Keys and Secrets Can Have Separate Lifecycles

**KEK/DEK rotation** differs from **target credential rotation**. Rotating the vault's encryption keys does not invalidate an exposed database password. Conversely, rotating a database password does not mean vault backups containing the old secret are purged under retention policies.

## 7. Authenticating to the Vault: Avoiding “Secret Zero”

A critical question: **How does an application prove it is legitimate when fetching secrets from the vault?** If a long-lived vault password must sit directly in source code, the system merely **relocates the risk**.

Authentication options by environment:

| Principal | Preferred Approach When Supported | What to Evaluate |
|---|---|---|
| Operations staff | IdP/SSO + strong MFA | HR status, role, device, phishing resistance |
| CI/CD pipeline | Workload identity/OIDC federation from build platform | Audience, issuer, repository/branch/environment claims |
| Pod/container | Orchestrator workload identity or short-lived token | Service account namespace, audience, cluster trust |
| VM / instance | Infrastructure-issued identity | Instance identity, scope, anti-metadata spoofing |
| External services | mTLS/certificates or approved machine identification | Issuance, revocation, key protection |
| Legacy integrations | Protected bootstrap credential, rotation, narrow scope | Plan to retire long-lived shared secrets |

### 7.1. Properties to Verify

- Authentication proves the **real principal/workload**, not merely knowledge of an easily copied string.
- Vault-access tokens have explicit **audience, TTL, scope, and policy**.
- Never reuse one vault token across all environments.
- Reject workload impersonation attempts altering `service_name` in requests.
- Revocable when workloads, machines, or staff stop operating.
- Log exact identity and workload instance without logging raw tokens.

**Workload identity reduces reliance on static bootstrap secrets**, yet does not remove all risks: control trust configurations, issuers, and permission scopes.

## 8. Authorization in the Vault: RBAC, ABAC, and Policies

Vaults must enforce **least privilege** per secret, namespace, path, operation, and environment.

A logical policy may evaluate:

- **Subject**: employee ID, workload ID, role, group, JML status.
- **Resource**: credential ID, secret path, owner, environment, classification.
- **Action**: read, issue, rotate, revoke, create, delete, update policy.
- **Environment**: time, MFA freshness, managed device, ticket, risk signal.

### 8.1. Distinguishing Actions

| Action | Meaning | Impact |
|---|---|---|
| `secret:read` | Reads stored secret value | Can expose credential if returned plaintext |
| `credential:issue` | Issues fresh credential per role/policy | Creates new access rights at target |
| `credential:checkout` | Borrows secret/session for a set duration | Requires scope bounds and tracking |
| `credential:rotate` | Changes value at vault and target | Can disrupt dependencies on failure |
| `credential:revoke` | Invalidates credential/lease | Must verify target system blocked it |
| `policy:update` | Changes who can access secrets | Can escalate rights en masse |
| `secret:delete` | Deletes secret or version | Can destroy recovery capability |
| `audit:read` | Accesses audit events | Must not leak excessive secrets/PII |

**Read permission does not imply rotation or policy-edit permission.** In particular, `policy:update` and secret-edit rights can form privilege escalation paths.

### 8.2. Conceptual Policy Example

```text
PERMIT credential:issue IF
    subject.type == WORKLOAD
    AND subject.workload_id == "report-processor"
    AND subject.environment == "production"
    AND resource.secret_role == "report_readonly"
    AND environment.attestation == VERIFIED

PERMIT credential:checkout IF
    subject.type == HUMAN
    AND subject.employment_status == ACTIVE
    AND subject.pam_role == "database-operator"
    AND request.approval_state == APPROVED
    AND request.expires_at > now
    AND environment.mfa_freshness == SATISFIED

DENY OTHERWISE
```

This is **pseudocode**, not executable policy for any specific vault. Distinguish a genuinely **approved request** from client-declared `approval_state`; policies must fetch states from trustworthy approval systems.

## 9. From Request to Privileged Session: Checkout and Check-In

**Credential checkout** is the process of borrowing usage rights for a protected credential during an approved time window/session.

```mermaid
sequenceDiagram
    autonumber
    actor U as Administrator
    participant I as IdP / MFA
    participant P as PAM / Approvals
    participant V as Vault
    participant T as Target System
    participant A as Audit
    U->>I: Log in and prove MFA
    I-->>P: Subject + trusted auth context
    U->>P: Request session for resource and duration
    P->>P: Check role, SoD, ticket, duration, policy
    alt Policy not met
        P-->>U: DENY
        P->>A: Log denial
    else Approved
        P->>V: Checkout credential / request brokered session
        V-->>P: Credential handle / controlled access
        P->>T: Privileged connection via supported mechanism
        T-->>U: Controlled session
        P->>A: Log session grant, account, request ID
        U->>P: Finish task
        P->>T: Close session / revoke access per capability
        P->>V: Check-in / rotate if policy requires
        P->>A: Log session closure and verification outcome
    end
```

### 9.1. Check-In Does Not Always Mean Revoked

For static passwords once displayed, users can **memorize or copy** the credential. A `CHECKED_IN` flag merely notes the borrowing workflow ended; **target-side rotation** or secret-hiding session brokering is required to eliminate continued usage rights.

### 9.2. Session Bounds

A sound checkout binds:

- Authenticated identity/workload.
- Approved target account/resource.
- Valid ticket or purpose.
- Start time, expiration, and renewal history.
- MFA/approval and approver trail.
- States `REQUESTED`, `APPROVED`, `ACTIVE`, `EXPIRED`, `REVOKED`.
- Blocking plan upon Leaver/incident.
- Audit/session recording retention and protection policy.

## 10. Never Showing Secrets: Session Brokering and Credential Injection

**Brokered access** lets users run privileged sessions **without seeing passwords, keys, or tokens**. PAM can act as an intermediary establishing SSH, RDP, or similar sessions depending on the product.

Benefits:

- Reduces secret copying to personal machines.
- Easily restricts targets, durations, and session policies.
- Supports auditing and recording where suitable.
- Can terminate sessions per policy.

However, the broker itself becomes a **highly privileged component**, needing network segmentation, access controls, recorder/log protection, and hardening. Compromising a broker can lead to abusing many credentials.

### 10.1. Limits of Session Recording

Recording may show in-session actions yet cannot guarantee detecting every data exfiltration channel. It can also capture **PII, confidential info, or screens showing secrets**. Viewing permissions, encryption, retention, and redaction policies are essential.

### 10.2. When Secrets Must Be Revealed

Some legacy systems require displaying or manually entering credentials. When so:

1. Assess privilege level and use time-bound checkouts.
2. Require appropriate MFA/approval.
3. Tie secrets to specific accounts/targets without broad sharing.
4. Audit who viewed them and when.
5. Rotate secrets immediately after duration/session where capable.
6. Check alternative access paths like surviving sessions or secondary keys.

## 11. Static Credentials, Dynamic Credentials, and Leases

### 11.1. Static Credentials

**Static credentials** are managed in a vault yet may remain long-lived passwords or keys on target systems.

Example: account `svc-legacy-sync` logs into a database with a vault-protected password. The vault provides that value to an authorized workload. Key questions:

- How many deployments use the secret?
- Can the service stay running when the password changes?
- Does it require expiring sessions or refreshing connections?
- Are there a clear rotation schedule and owner?

### 11.2. Dynamic Credentials

**Dynamic credentials** are issued on demand, typically with short TTLs and specific rights.

Example: a reporting job requests temporary DB user `report_reader_temp` able to read one schema during an approved window. Once the lease expires or is revoked, the vault/DB plugin removes the user/role or blocks rights per supported features.

```text
Workload report-processor
        |
        v
Vault issue credential:
    target = reporting-db
    role = report_readonly
    ttl = 15 minutes
        |
        v
DB credential scoped to read-only operations
        |
        v
Workload completes request
        |
        v
Lease expires / explicit revoke
        |
        v
Verify DB credential is no longer usable
```

**TTL is a governance requirement, not magic:** verify the issuer, secret engine, and target system genuinely enforce revocation on that schedule.

### 11.3. Illustrative Lease Metadata

```json
{
  "lease_id": "lease-82d1",
  "credential_reference": "db-readonly-issue-82d1",
  "subject_id": "workload-report-processor",
  "target_system": "reporting-db",
  "authorized_role": "report_readonly",
  "issued_at": "2026-11-23T10:00:00Z",
  "expires_at": "2026-11-23T10:15:00Z",
  "renewable": false,
  "status": "ACTIVE"
}
```

This is an **audit/metadata model**, not a standard product response. Contains no real passwords or tokens.

## 12. Credential Lifecycle: From Creation to Revocation

A credential has **its own lifecycle**, distinct from its owner's or user account's lifecycle.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Policy + approval met
    REQUESTED --> REJECTED: Ineligible
    APPROVED --> ISSUED: Create/store valid credential
    ISSUED --> ACTIVE: Synced at target and verified
    ACTIVE --> ROTATING: Scheduled / incident / owner change
    ROTATING --> ACTIVE: New credential verified; old revoked
    ACTIVE --> SUSPENDED: Risk or temporary lock
    SUSPENDED --> ACTIVE: Authorized restoration
    ACTIVE --> REVOKING: Lease expiry / Leaver / decommission
    SUSPENDED --> REVOKING: Revoke per policy
    REVOKING --> REVOKED: Target confirms invalidated
    REJECTED --> [*]
    REVOKED --> [*]
```

### 12.1. Intermediate States Matter

Do not record `REVOKED` immediately after firing a revocation API call without checking. States needed may include:

- `ROTATION_PENDING`: rotation started, dependencies unconfirmed.
- `REVOKE_PENDING`: revocation requested, target has not responded.
- `REVOKE_FAILED`: error requiring handling.
- `UNKNOWN`: timeout with unknown outcome.
- `VERIFIED_REVOKED`: evidence from appropriate target confirmed.

### 12.2. Credential and Account Mapping

Each credential should record:

- Credential ID and version (without secrets in logs).
- Account/target, tenant, environment, and actual permissions.
- Business owner and technical owner.
- Secret type and creation/rotation/revocation mechanism.
- List of dependent apps/connectors.
- Issuance, expiration, and last rotation timestamps.
- Approvals/exceptions and policy version.
- Readback/verification evidence.

If a credential lacks a clear owner or purpose, it is an **object requiring review**, never permitted to exist indefinitely by default.

## 13. Rotation: Why and When?

**Credential rotation** replaces valid authentication values so old secrets **become unusable** per target capabilities and contracts. Rotation may happen:

- Per lifecycle policy of a credential type.
- After a credential was checked out/displayed.
- Upon suspected exposure or theft.
- When someone potentially knowing the credential becomes **Mover/Leaver**.
- Upon owner change, workload migration, or environment change.
- Upon discovering secrets in source code, logs, or backups.
- When restructuring permissions to swap in less privileged credentials.

**Never impose an arbitrary rotation schedule uniformly across all credential types**: short-lived credentials with TTLs/auto-issuance behave differently from legacy static passwords. Base decisions on risk, technical capability, and policy requirements.

### 13.1. Database Password Rotation

A safe workflow may:

1. Identify **owner, target account, and consuming workloads**.
2. Verify connector has proper rotation and admin permissions.
3. Generate sufficiently random new secret from a secure source.
4. Change credential on the target system via supported interface.
5. Store and distribute new value via vault, avoiding plaintext in logs.
6. Have workloads reload secret and verify real connections/jobs.
7. Invalidate old credential; if the system supports dual credentials, perform controlled cutover.
8. Reconcile that the new secret works and the old secret is invalid.
9. Log event, status, timestamp, and operation owner.

### 13.2. Avoiding Outages When Rotating Secrets

Some DBs/apps allow only **one active password per account**. Swapping values can break connection pools or jobs that have not reloaded the new secret. Some systems support multiple concurrent credentials for a **bounded overlap**.

Never assume dual-key or zero-downtime rotation is always available. Inspect **target APIs**, dependencies, and rollback plans beforehand.

### 13.3. Rotation Rollback Is Not Restoring Exposed Secrets

If an old secret was exposed, **never re-instate the exposed old secret** just to fix a deployment error. Generate a subsequent new secret, fix dependencies, or switch to an approved safe fallback credential.

## 14. Issuing Short-Lived Tokens and Credentials

For many modern systems, **short-lived tokens or workload identities** are preferable to static credentials when deployable.

Examples:

- OAuth access tokens with bounded audience and scope.
- Cloud role session credentials via temporary mechanisms.
- Time-bound SSH certificates.
- Dynamic database users created per lease.
- mTLS client certificates issued/rotated by trusted platforms.

### 14.1. Short Lifetime Does Not Mean Absolute Safety

A token valid for 5 minutes can still be abused if stolen. Therefore, enforce:

- Proper audience/scope/resource binding.
- Transmission over protected channels, minimizing logs/copies.
- Trustworthy issuance sources and anti-workload spoofing.
- TTL short enough for risk without causing operational failures.
- Resource-server revocation or blocking mechanisms where supported.
- Auditing issuance and sensitive target actions.

### 14.2. Lease Renewal

Some vaults allow renewing leases. Renewal must verify the **workload/subject remains valid**, avoiding infinite extensions for retired jobs or Leaver accounts. Policies may impose **max TTL**, renewal counts, and re-authentication conditions.

## 15. Privileged Sessions and Effective Access Limits

Vaults and PAM commonly add **session controls** so special rights exist only while needed.

An access flow should check:

| Control | Question |
|---|---|
| **Role eligibility** | Does the person belong to groups permitted to request this privilege? |
| **Reason/ticket** | Is the incident fix or change request valid? |
| **MFA / step-up** | Does auth assurance meet sensitive resource requirements? |
| **Approval / SoD** | Who approves? Any self-approval or role conflict? |
| **Time bound** | From when until when is the session granted? |
| **Target scope** | Exact server, DB, tenant, and environment? |
| **Session control** | Broker, command policy, or recording where needed? |
| **Termination** | Is there a real session termination mechanism? |
| **Verification** | Are credentials/sessions invalidated and evidence recorded? |

**PAM check-in or closing a user's terminal does not prove all sessions ended.** Inspect surviving connections, issued tokens, and target session termination mechanics.

## 16. Just-in-Time Access and Credential Vaults

**Just-in-Time (JIT) privileged access** minimizes how long an identity holds privilege. Systems can:

- Grant a privileged role only upon a valid request.
- Open time-bound sessions to resources.
- Issue dynamic credentials or short-lived tokens.
- Auto-remove roles/leases upon expiration.
- Audit and review operations.

Distinguish:

- **Standing privilege**: special rights always existing even when unused.
- **Eligible privilege**: user permitted to request rights per policy.
- **Activated privilege**: actual rights activated/granted for a window.
- **Effective privilege**: rights the target genuinely permits, including via old sessions or credentials.

An **eligible** user is not implicitly **active**. Conversely, JIT expiration on a dashboard does not prove **effective privilege** at the target was revoked.

## 17. Joiner Lifecycle and Vault Access Rights

When new staff join, **never issue privileged credentials by default simply because an account was created**.

### 17.1. Recommended Joiner Flow

1. HRIS confirms worker ID, relationship, department, and start date.
2. Identity proofing verifies the right person receives the identity.
3. IAM/IdP creates account and appropriate MFA enrollment.
4. IGA calculates **role eligibility** from duties without auto-granting broad privileges.
5. Resources carry owners; admin roles require separate approvals.
6. PAM/vault assigns policies for exact **approved** namespaces/credentials or roles.
7. When work requires, the user requests checkout/JIT with approval.
8. Post-session, audit and revocation/rotation are verified.
9. Reconciliation verifies no out-of-scope rights were granted.

### 17.2. Pre-Provisioning Differs From Secret Issuance

An incoming hire may receive an IdP account prior to start date to obtain equipment. However, **account existence does not mean permission to read production vaults**. Check `effective_at`, HR state, MFA, and approvals before opening rights.

### 17.3. Do Not Use Shared Admin Credentials as “Onboarding Access”

Giving new hires shared admin passwords creates risks of **lost action attribution** and difficult revocation when someone departs. Use individual identities, JIT, and brokers where feasible.

## 18. Mover Lifecycle: Updating Vault Permissions and Related Secrets

Mover covers role, project, department, legal entity, or management scope changes. Adding new vault permissions without revoking old ones causes **privilege creep**.

Example: engineer moves from Infrastructure Team A to Data Team B:

| Component | Before Mover | Desired After Mover |
|---|---|---|
| IdP groups | `infra-operators` | Remove if assignment ended; add `data-operators` per approval |
| Vault policy | Can check out host A secrets | Remove A rights, allow only needed B secrets |
| PAM eligible roles | `host-admin` | Revoke old eligibility, add valid new roles |
| Viewed credentials | Host A password previously exposed to user | Rotate host A if policy requires |
| Active sessions | Potential lingering SSH/RDP session A | Terminate/reassess per risk |
| Service ownership | Possibly pipeline A owner | Hand over admin rights and dependent credentials |

### 18.1. Computing Desired vs. Actual Delta

```text
desired_vault_access =
    evaluate(current_active_assignments, approvals, SoD)

observed_vault_access =
    read(vault_policies, PAM_eligibility, outstanding_leases)

access_to_revoke = observed_vault_access - desired_vault_access
access_to_grant  = desired_vault_access - observed_vault_access

for credential_previously_exposed:
    evaluate_rotation_and_target_session_revocation()
```

If a user retains **valid assignments A and B**, do not strip A just because another team-transfer event fired. Compute access from **all approved engagements**.

### 18.2. Time-Bound Handover Access

Overlapping access may be needed during handover. Maintain tickets, owners, scopes, `expires_at`, and revocation mechanisms rather than leaving old vault access indefinitely.

## 19. Leaver Lifecycle: End-to-End Privileged Revocation

**Leaver** is the point where departed individuals must be stopped from reusing privileged credentials or sessions.

### 19.1. Coordinated Steps

1. HRIS/VMS/sponsor emits authoritative termination event with `effective_at`.
2. IAM confirms identity ID, linked accounts, and any remaining valid engagements.
3. Disable or restrict IdP account per policy to block new authentication.
4. Remove **vault policies**, PAM eligible roles, and active approvals.
5. Revoke **vault tokens, leases, checkout sessions** owned by that individual where capable.
6. Close active privileged sessions at targets.
7. **Rotate static passwords/keys** the person could have seen or held as needed.
8. Revoke standalone PATs, API keys, SSH keys, and off-vault credentials.
9. Deprovision app/directory/SCIM rights and inspect nested/direct grants.
10. Read back vault, PAM, and target states; mark `VERIFIED` within scope.

### 19.2. Revoking Vault Access Is Not Enough

A person may:

- Have saved the admin password into a personal password manager.
- Have a running SSH session.
- Hold an API token on an off-vault client.
- Hold an independently issued cloud credential.
- Belong to a SaaS admin group outside PAM.
- Have an un-disabled local account.

Thus, **deprovisioning inside the vault is one part of Leaver, not proof all privileges ceased**.

### 19.3. Multiple Active Engagements

If a contractor ends project P1 while contract P2 stays active, **revoke exact P1 vault paths/roles** without wrongly disabling the entire identity. However, credentials previously used for P1 may still need rotation if no longer authorized to be known.

## 20. Service Accounts: Owners Who Are Not Direct Operators

**Service accounts, CI/CD runners, bots, scheduled jobs, and workload identities** typically access vaults automatically. Their source of truth is not necessarily HRIS.

A service account record should contain:

| Field | Meaning |
|---|---|
| `workload_id` / `service_account_id` | Stable technical identifier |
| `owner_team` / `business_owner` | Accountable team |
| `environment` / `tenant` | Deployment scope |
| `purpose` | Why credentials are needed |
| `required_actions` | Least privilege at target |
| `vault_role` / `secret_refs` | Permitted secrets/credentials |
| `rotation_strategy` | Non-disruptive credential change plan |
| `credential_ttl` | Expiration if supported |
| `decommission_event` | Workload retirement event |
| `audit_owner` | Handler for exceptions and drift |

### 20.1. Owner Becomes Leaver

An owner departing **does not mean running workloads must stop**. Proper workflow:

1. Find workloads/secrets owned by that person.
2. Execute approved ownership handover.
3. Revoke **personal admin rights** on vaults and pipelines.
4. Assess credentials/keys they knew; rotate if needed.
5. Verify workloads keep running with least privilege.
6. Upon valid decommission event, revoke credentials and clean secrets per policy.

### 20.2. Avoid Sharing Human TOTP With Machines

Machines must use **workload identities, client certificates, role sessions, or dynamic credentials**—never take a human account with MFA and distribute OTPs across bots. That breaks auditing and makes offboarding hazardous.

## 21. IdP, SSO, SCIM, and Vault Do Not Replace Each Other

| Component | What Can It Do? | Critical Limit |
|---|---|---|
| **IdP** | Authenticate staff, MFA, sessions, OIDC/SAML | Does not automatically know which secrets were copied |
| **SSO** | Lets multiple apps trust AuthN outcomes | Does not revoke all static target credentials |
| **SCIM** | Create/update/disable users/groups in apps | Not a standard protocol to manage vault private keys/token leases |
| **Directory** | Manages accounts, groups, and attributes | Disabling directory does not close external sessions |
| **RBAC/ABAC** | Decides who may do what per roles/attributes | Must be accurately enforced in vault/PAM/target |
| **PAM** | Approvals/JIT/checkout/session controls | Features depend on target integrations |
| **Vault** | Protects, issues, rotates, or revokes secrets per capability | Does not inherently know all SaaS/app permissions |
| **IGA/Reconciliation** | Approvals, SoD, desired/observed access, and auditing | Depends on readable source/target states |

### 21.1. MFA Opens the Vault, Not Every Workload

Human access to privileged credentials normally requires **strong MFA and recent authentication** per policy. Machine-to-machine workloads authenticate via **workload identities and runtime attestation**, without requiring human OTP entry per request.

### 21.2. SSO Tokens Differ From Vault Tokens

An OIDC ID token proves login results to the right audience; **do not use it as a master credential to read all secrets**. Vaults need configured authentication validating issuer/audience/policy and issuing scoped, time-bound tokens when design demands.

## 22. Design Pattern: Java Service Accessing Credentials Safely

Suppose Java service `report-processor` needs to connect to a database. Design should use **secret references** or workload identity instead of hardcoding passwords into repositories.

An **illustrative** configuration:

```yaml
service:
  name: report-processor
  environment: production

database:
  host: reporting-db.internal
  name: reports
  credential_mode: short_lived
  vault_role_ref: reporting-readonly

vault_auth:
  method: workload_identity
  audience: vault-report-processor
```

**Never place `db_password: ...` or static vault tokens in the same config file.**

### 22.1. Product-Independent Java Pseudocode

```java
public final class ReportingJob {
    private final WorkloadIdentityProvider identityProvider;
    private final CredentialBroker broker;
    private final DatabaseClient db;

    public void run() {
        WorkloadAssertion assertion =
            identityProvider.obtainAudienceBoundAssertion("vault-report-processor");

        ScopedCredentialLease lease =
            broker.issueCredential(assertion, "reporting-readonly");

        try {
            db.withEphemeralCredential(lease.handle(), connection -> {
                // Run only queries permitted by the read-only account.
                runApprovedReadOnlyQueries(connection);
            });
        } finally {
            broker.closeOrRevoke(lease.leaseId());
            // Ensure credentials are never printed to logs/exceptions.
        }
    }
}
```

This is **illustrative pseudocode**, not a compilable Java library. In practice:

- Use trusted SDKs from your vault/DB provider.
- Verify identity and vault TLS endpoints.
- Never store or log plaintext secrets from `lease.handle()`.
- Handle timeouts, lease expiry, pooling, retries, and revocation semantics properly.
- Do not assume `closeOrRevoke()` immediately severs all active DB connections.
- Define behavior when the vault is unavailable and whether caching is allowed.

### 22.2. Never Print Secrets in Java to “Debug”

Wrong in principle:

```text
logger.info("DB password={}", secretValue)
```

Better:

```text
logger.info(
    "Credential issued: leaseId={}, role={}, ttlSeconds={}",
    leaseId,
    role,
    ttlSeconds
)
```

Even audit metadata should bound IDs/tenants appropriately to avoid exposing unnecessary infrastructure details.

## 23. Credential Issuance API: Illustrative Request and Response

There is no single uniform HTTP endpoint across all vaults. The example below shows a **hypothetical Credential Broker API contract**, not an endpoint callable directly on a product.

```http
POST /api/credential-leases HTTP/1.1
Host: credential-broker.example.org
Authorization: Bearer <redacted-workload-assertion>
Content-Type: application/json

{
  "workload_id": "report-processor",
  "target": "reporting-db",
  "role": "report_readonly",
  "requested_ttl_seconds": 900
}
```

A controlled response may return a **credential handle**, avoiding passing plaintext to the application if the broker supports it:

```json
{
  "lease_id": "lease-82d1",
  "credential_handle": "opaque-handle-82d1",
  "role": "report_readonly",
  "issued_at": "2026-11-23T10:00:00Z",
  "expires_at": "2026-11-23T10:15:00Z"
}
```

**These fields are illustrative only**, not asserting every system provides opaque handles. Some vaults issue secrets directly to clients; in those cases, design to minimize plaintext/secret exposure.

### 23.1. Clients Must Not Self-Select Permissions Beyond Policy

Even if a client sends `role=database_admin`, the server/broker must verify **workload identity, environment, target, approved rights, and max TTL**. Never allow escalating from read-only to admin merely by editing JSON.

## 24. Rotation and Credential Changes With Many Dependent Systems

One static password may be shared across dozens of services. Rotating without dependency management easily causes outages or leaks new secrets.

### 24.1. Dependency Map

Example:

```text
Credential: svc-reporting-db
    |
    +-- report-processor (production)
    +-- nightly-reconciliation (production)
    +-- reporting-maintenance (staging? check isolation)
    +-- legacy-batch-job (unknown owner -> exception)
```

Before rotation, verify **environment separation**. Never share one production credential across staging/test without explicit justification and controls.

### 24.2. Rotation States to Track

| State | Known | Not Yet Guaranteed |
|---|---|---|
| `PLANNED` | List of targets/dependencies and owners ready | No new secret |
| `ISSUED_NEW` | New secret generated | Target accepts it |
| `TARGET_UPDATED` | Credential changed at target | All clients reloaded |
| `CONSUMERS_VERIFIED` | Required clients work properly | Old credential invalidated |
| `OLD_REVOKED` | Old secret revoked at target | Sessions opened with old secret closed |
| `VERIFIED` | Tested within defined scope | Systems outside scope are also safe |

### 24.3. When Rotation Fails

- Never print old/new secrets into error logs.
- Determine whether the target actually changed the password.
- On timeout, **perform safe readback or controlled connection checks**, avoiding repeated blind rotations that cause drift.
- Never auto-restore an exposed secret.
- Keep `ROTATION_FAILED` with owner, deadline, and runbook.
- For high privileges, apply compensating controls and handle per incident severity.

## 25. Failure Modes: Vault Unavailable

The vault is critical infrastructure; losing availability can impact workload startups or incident recovery.

| Scenario | Risk | Design Behavior |
|---|---|---|
| Vault API timeout | Job cannot fetch secret | Bounded retry/backoff, never fall back to hardcoded plaintext |
| Credential lease expired | New queries/connections fail | Re-authenticated, bounded renewal/re-issuance |
| Vault encryption/keys inaccessible | Cannot decrypt secrets | Controlled HA/DR and key recovery |
| Vault access key compromised | Attacker can steal secrets | Revoke token, scope investigation, rotate affected secrets |
| Target DB disallows revocation | Credential survives | Track exception and block other target access where possible |
| Workload identity issuer fails | Apps cannot authenticate | Fail-safe, never use shared super-tokens |
| Service account loses owner | Nobody coordinates rotation | Ownership governance and alerting |
| Inconsistent backup/restore | Old secrets accidentally restored | DR testing, reconcile versions and rotation states |
| PAM session broker fails | Privileged sessions un-terminable | Block new sessions and provide target-side termination path |
| Audit sink fails | Missing complete evidence | Resilient buffering/auditing or block sensitive actions per policy |

### 25.1. Should Credentials Be Cached?

Caching some credentials may prevent instant workload outages. However, caching **extends how long secrets live outside the vault**.

If approved:

- Bound TTL and cacheable credential types.
- Protect memory and storage environments.
- Do not serve cached secrets past policy when revoked.
- Distinguish rotated secrets from secrets still valid at targets.
- For admin accounts or severe Leaver cases, prioritize **fail-closed** or live validity checks.

Never turn a vault failure into justification for falling back to high-privilege **hardcoded emergency credentials**.

## 26. Break-Glass and Restoring Administrative Capability

**Break-glass** is the emergency access path when IdP, vault, or PAM fails. Because it can bypass normal workflows, it needs strict governance.

A safe mechanism typically requires:

1. Limited count of emergency accounts/credentials.
2. Clear owners and recovery custodians.
3. Credential protection independent of potentially failing components per DR design.
4. Conditional access, observers/approvers per risk and situation.
5. Immediate notifications/alerts upon use.
6. Full auditing and post-incident review.
7. Rotation or re-sealing of credentials post-incident.
8. Periodic drills verifying the plan **genuinely works**.
9. Never using break-glass as daily operational accounts.
10. Never deleting emergency accounts merely when an individual custodian leaves; enforce **governance handover**.

### 26.1. Balancing Urgency and SoD

During major outages, some approval steps may need streamlining without losing auditability. Policies may impose **short expirations, mandatory logging, observers, and independent post-use reviews** when standard flows are unusable.

## 27. Threats to Credential Vaults

| Threat | Mechanism | Risk Mitigation |
|---|---|---|
| **Credential theft** | Secret copied from client/logs/repos | Hide secrets where possible; rotation, DLP/secret scanning |
| **Vault token theft** | API token leaked in CI/CD or workstations | Workload identity, TTL/scope, revocation, and audit |
| **Overprivileged policy** | Single role reads all production secrets | Least privilege, namespaces, and ABAC |
| **Malicious policy change** | Attacker opens read/rotate access to themselves | SoD, reviews, versioning, audit |
| **Secret-zero** | App stores super-token to enter vault | Federation/attestation and scoped bootstrap |
| **Stale permission** | Mover/Leaver retains vault access | JML events, grant revocation, readback |
| **Stale credential copy** | Former checkout holder keeps old password | Target-side rotation and session termination |
| **Privilege escalation through automation** | Pipeline has write access to secret/admin paths | Pipeline least privilege and approval |
| **Lateral movement** | Shared secret reused across hosts | Unique per-target secrets, JIT, segmentation |
| **Token replay** | Short-lived token copied and replayed | Audience/scope, binding if supported, transport security |
| **Insider misuse** | Legitimate admin pulls secrets needlessly | Approval, session broker, monitoring, recertification |
| **Backup compromise** | Vault backup exposes secrets | Backup encryption, access controls, and restore testing |
| **Audit manipulation** | Deleting checkout/rotation trails | Log forwarding, access segregation, and retention |
| **Availability attack** | Locking vault halts workloads | HA/DR, rate limits, and recovery plans |

### 27.1. Zero Trust Does Not Mean “Re-Fetch Passwords Every Time”

Zero Trust emphasizes **explicit principal verification, context evaluation, least privilege, and assumed breach**. In vaults, this appears via short-lived credentials, JIT, workload-scoped policies, and continuous auditing—not forcing humans to manually type passwords into every system “for extra security.”

## 28. Auditing and Credential Usage Evidence

Audits must answer: **which human or workload requested which secret, from where, under which policy, with what impact, and is the credential still valid?**

| Audit Field | Purpose |
|---|---|
| `event_id` / `correlation_id` | Links request, approval, and target steps |
| `initiator_id` / `subject_type` | Requesting human or workload |
| `credential_id_ref` / `secret_path_ref` | Reference ID without logging real secrets |
| `target_system` / `target_account_id` | Target system and account accessed |
| `action` | Issue, read, checkout, rotate, revoke, session_open/close |
| `policy_version` / `approval_ref` | Decision basis |
| `issued_at` / `expires_at` / `revoked_at` | Lifecycle milestones |
| `lease_id` / `session_id_ref` | Trace leases/sessions without leaking tokens |
| `source_event_id` / `source_version` | Joiner/Mover/Leaver linkage |
| `result` / `reason_code` | Success, denial, error, or unknown |
| `verification_scope` / `verified_at` | What was verified at the target |
| `risk_signals` | Anomalies needing monitoring per policy |

Audit record example:

```json
{
  "event_id": "pam-2026-0187",
  "subject_id": "identity-1042",
  "subject_type": "HUMAN",
  "action": "CREDENTIAL_CHECKOUT",
  "credential_ref": "prod-db-operator",
  "target_system": "reporting-db",
  "approval_ref": "change-7710",
  "policy_version": "PAM-V4",
  "mfa_requirement": "SATISFIED",
  "issued_at": "2026-11-23T10:00:00Z",
  "expires_at": "2026-11-23T10:30:00Z",
  "result": "APPROVED",
  "correlation_id": "request-9342"
}
```

The record **contains no passwords, private keys, bearer tokens, recovery codes, or sensitive session payloads**.

### 28.1. Safe Auditing Does Not Mean Logging Everything

- Collect only data necessary for security/investigations and compliance.
- Control log read access, retention, and data residency.
- Session recordings may contain personal data, requiring separate governance.
- Audit vault policy reads/changes, not just secret reads.
- Implement tamper-evident/deletion protections aligned with policy.

## 29. KPIs and Tracking Residual Privileged Access

| Metric | Meaning |
|---|---|
| **Standing privileged credential count** | Count of long-lived admin credentials |
| **Dynamic credential coverage** | Share of use cases properly using ephemeral credentials |
| **Vault secret owner coverage** | Share of secrets with accountable owners |
| **Privileged checkout duration** | Duration of per-session special access grants |
| **MFA/approval compliance** | Share of checkouts/issuances meeting policy |
| **Rotation success rate** | Share of rotations verified at targets and consumers |
| **Expired lease revocation latency** | Delay from TTL expiration until target blocks access |
| **Mover privileged-access cleanup time** | Time to strip old vault rights after role change |
| **Leaver privileged-access revocation time** | Time to revoke special access after Leaver |
| **Exposed credential remediation time** | Time from exposure detection to invalidation and verification |
| **Orphan privileged accounts** | Privileged accounts missing owners/purpose |
| **Unverified revocation count** | Revoke calls sent without target readback |
| **Break-glass usage** | Emergency account uses and post-review status |
| **Direct target bypass count** | Non-PAM admin paths where policy mandates PAM |

**More credentials stored in a vault does not automatically mean better governance.** What matters is least privilege, revocability, auditing, and **reducing residual access at targets**.

## 30. Reconciliation: Verifying State in Vault and Target Systems

A protocol-level success for `revoke lease` or `rotate password` may **not prove** the credential lost validity at the target.

### 30.1. Desired State vs. Observed State

```text
Desired state (Leaver identity-1042):
  vault_policy_access = NONE
  PAM_checkout_eligibility = NONE
  active_privileged_sessions = NONE
  credentials_known_by_user = ROTATED_OR_REVOKED

Observed:
  vault roles = removed
  PAM session = closed
  production DB password = not yet rotated
  SSH key grant = still present on one legacy host

Result:
  PARTIALLY_APPLIED
  LEAVER_PRIVILEGED_ACCESS_UNVERIFIED
  Open remediation with target owner and deadline
```

### 30.2. Verification Levels

| Status | Evidence |
|---|---|
| `REQUESTED` | IAM/PAM issued revocation request |
| `ACCEPTED` | Vault/connector accepted request |
| `APPLIED` | Target API reports state changed |
| `VERIFIED` | Sufficient check evidence confirms access is invalid |
| `UNVERIFIED` | Unable to verify adequately; needs owner/exception |
| `FAILED` | Operation errored or target still accepts access |
| `SUPERSEDED` | Stale task invalidated by newer source/policy |

**Verification scope must be explicit:** vault token revoked differs from target session closed; password rotated differs from independent API key revoked.

### 30.3. Preventing Stale Events

An old Joiner/Mover secret-issuance request sitting in a queue might replay after Leaver. Before granting:

1. Verify `identity_id` or `workload_id` matches the right account.
2. Read **current** source version and business relationships.
3. Recompute desired vault policy/role.
4. Cancel `SUPERSEDED` grants rather than replaying unconditionally.
5. If credentials were issued against policy, revoke/rotate and verify at targets.

## 31. End-to-End Example: Administrator Changes Roles and Later Leaves

Assume the enterprise runs:

- **HRIS** managing employee relationships.
- **IdP/SSO + MFA** authenticating humans.
- **IGA/PAM** managing eligibility, SoD, and privilege approvals.
- **Vault** storing/opening admin credentials with rotation support.
- **Databases/hosts** executing privileged operations.
- **Service catalog** governing workloads and owners.

Employee **Ha**, `identity_id=I-1042`, is a systems engineer.

### 31.1. Joiner — Eligible Without Standing Rights

HRIS activates Ha's engagement. IGA assigns `ops_engineer` and allows requesting host troubleshooting sessions via tickets. Ha logs into the IdP with strong MFA and submits a PAM request. After approval, PAM opens a time-bound brokered SSH session.

Ha **does not receive shared admin passwords over chat**, nor indefinite standing privilege.

### 31.2. Mover — Transfers to Data Team

Ha transfers to Data Platform. IAM:

1. Removes `ops_engineer` rights and obsolete host vault paths.
2. Grants new database operator eligibility post-approval.
3. Terminates old host sessions per policy.
4. Evaluates rotating static credentials Ha previously viewed.
5. Hands over ownership of old service accounts/connectors.
6. Reads back vault and target host permissions.

If an old host credential was copied, removing vault policy alone is **insufficient**; change passwords/keys on the host.

### 31.3. Leaver — Leaving No Residual Privileges

When Ha leaves, IAM disables IdP, PAM strips eligibility, vault revokes tokens/leases, closes open sessions, and handles credentials issued to Ha. Engineering verifies:

- No remaining SSH/RDP sessions for Ha.
- No remaining personal PATs, API keys, or SSH keys.
- Exposed static credentials rotated per risk.
- Still-needed service accounts have new owners and right scope.
- All critical targets reconciled.

If one legacy host cannot verify SSH key removal, mark **UNVERIFIED** with an accountable owner rather than recording Leaver completely done.

## 32. Essential Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Unproofed/inactive user requests checkout | Denied |
| User lacks PAM role | Denied despite knowing secret path |
| Valid role missing MFA step-up | Denied or prompts step-up |
| User injects `approval_state=APPROVED` | Distrust client data; verify approval source |
| Checkout credential from another tenant | Denied |
| Check-in of previously displayed secret | Do not assume invalid; assess rotation |
| Session broker fails to close target session | Report error/UNVERIFIED, never REVOKED |
| Valid-identity workload requests read-only credential | Issues exact scope/TTL if policy permits |
| Workload alters request role to admin | Denied by policy |
| Vault token compromised | Revoke token, investigate, and rotate at-risk secrets |
| Invalid vault TLS certificate | Reject connection, never disable verification |
| Secret appears in application logs | Detect and trigger exposure/rotation per policy |
| Vault API times out after issuing lease | Check issuance/readback, avoid infinite duplicate leases |
| Lease expires yet DB user stays active | Never mark VERIFIED; continue revocation/reconciliation |
| Lease renewal from decommissioned workload | Denied and revoked |
| Target password rotation succeeds yet app hasn't reloaded | Alert dependency, never mark rotation complete |
| Rotation fails after old secret exposed | Never restore exposed secret; run incident workflow |
| Vault backup restore contains old credentials | Check versions/rotation, never resurrect invalid rights |
| Mover lost vault rights yet SSH session persists | Terminate or manage exception per risk |
| Old Mover credential job executes post-Leaver | SUPERSEDED, never issues grant |
| Leaver disabled in IdP yet standalone PAT persists | Detected and PAT revoked |
| Contract P1 ends, P2 remains | Revoke only unjustified P1 scope, do not lock P2 wrongly |
| Service account owner leaves | Transfer owner, rotate as needed, avoid auto-deleting workload |
| Break-glass used | Alert, audit, bounds, and post-use review |
| Vault policy altered to allow read-all | SoD/review blocks overprivilege |
| Staging workload reads production secret | Denied via environment isolation |
| Connector lacks secret-rotate permissions | Report permission error; never self-elevate to admin |
| Audit logs contain passwords/private keys | Redaction/secret scanning and incident handling |
| Vault role revoked only, target credential unrotated | Partial/unverified status |
| JIT TTL expires while session stays open | Handle session, not just eligibility tables |
| Token issued for wrong audience | Rejected by vault |
| User holds direct target admin outside PAM | Reconciliation detects bypass |

## 33. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Thinking storing passwords in a vault is 100% safe | Credentials copied post-checkout stay usable | Brokers, rotation, target-side checks |
| Sharing one admin password across multiple hosts | Easy lateral movement and no individual attribution | Unique credentials or per-target JIT |
| Hardcoding vault root token in repositories | High-risk secret zero | Workload identity and narrow token scopes |
| Allowing CI/CD account to read entire vault | One compromised pipeline exposes many apps | Namespace/tenant/environment isolation |
| Failing to assign owners to service accounts | Nobody handles rotation/offboarding | Service catalog/CMDB and owner reviews |
| Rotating vault encryption key instead of target password | Exposed secret stays valid at target | Distinguish key rotation from credential rotation |
| Removing only vault roles on Leaver | Credentials, sessions, and PATs survive | Revoke/rotate and end-to-end reconciliation |
| Treating check-in as password revoked | User still knows static password | Target-side rotation |
| Assuming vault TTL means DB blocked the account | Depends on plugin/target | Revocation readback |
| Forcing simultaneous rotation ignoring dependencies | Workload outages | Dependency maps, staged rotation, verification |
| Logging credentials to debug | Widespread secret leakage | Redaction, metadata-only auditing |
| Using owner's personal MFA for bots | Fragile and hard to offboard | Workload identity |
| Lacking tested break-glass | Unable to recover when IdP/vault fails | DR drills and governance |
| Turning break-glass into an everyday account | Loses SoD and oversight | Alerts, time bounds, post-use reviews |
| Deleting workloads automatically when owner leaves | Production disruption | Hand over owners and check dependencies |
| Blindly retrying issuance after timeouts | Duplicate credentials or leases issued | Idempotency/readback and latest policy |
| Conflating credentials, sessions, and entitlements | False revocation status reported | Separate audit and verification scopes |
| Marking `VERIFIED` on HTTP 2xx alone | Unhandled residual privileges | Target readback and exception workflows |

## 34. Principles to Remember

**A credential vault is an authentication-material and secret lifecycle control layer, especially vital for privileged access.** When implementing it in the IAM lifecycle, core principles include:

1. **Know the objective:** protect secrets, restrict issuance, support rotation/revocation, and provide audits—not merely store passwords.
2. **Authenticate the right principal:** humans via appropriate IdP/MFA; workloads via machine identities and trusted evidence.
3. **Eliminate secret zero:** never hardcode vault super-tokens in apps or CI/CD.
4. **Enforce least privilege:** limit secrets/roles/paths, tenants, actions, and access duration; separate read, issue, rotate, revoke, and policy-update permissions.
5. **Minimize plaintext exposure:** favor session brokers, dynamic credentials, or handle/identity-based access where feasible.
6. **Govern checkout and JIT:** approvals, MFA freshness, SoD, tickets, time bounds, and session termination.
7. **Separate lifecycles:** vault access, target credentials, tokens/leases, and sessions can be independent.
8. **Rotate/revoke at target:** removing vault access is insufficient if users saw passwords/keys or tokens stay valid.
9. **Coordinate with JML:** Joiner gives minimal eligibility, Mover strips obsolete rights and reviews exposed secrets, Leaver blocks all unjustified privileged paths.
10. **Handle service accounts distinctly:** owners, dependencies, workload identities, secret rotation, and decommissions do not rely solely on HRIS.
11. **Protect availability:** HA/DR, break-glass, error handling, and restores that do not resurrect old credentials.
12. **Track effective rights:** audit, readback, reconciliation, and owner-assigned exceptions when revocation is unverified.
13. **Prevent stale grants:** every credential or access task must check current engagements and policies before retrying.
14. **Do not confuse vaults with IdP/SCIM/RBAC:** each system protects one slice; end-to-end orchestration is required.

**Conclusion:** A credential stored in a vault is genuinely secure only when **the right human or workload uses it for the right purpose, within the right scope, at the right time**, and that credential or session **can be invalidated with clear evidence** when roles change or engagements end. Combining vaults with **PAM, IdP, MFA, SSO, SCIM, RBAC/ABAC, service account governance, and JML auditing** dramatically lowers the risk of **residual privileged access**.
