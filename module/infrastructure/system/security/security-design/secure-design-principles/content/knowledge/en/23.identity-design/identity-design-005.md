# Identity Lifecycle

## 1. What Is Identity Lifecycle and Why Is It a Security Architecture Decision?

**Identity lifecycle** is the end-to-end process by which a subject is **registered, verified, provisioned an account, authenticated, granted permissions, updated across state transitions, monitored, revoked, and terminated from access** in a system. A subject can be a user, employee, partner, customer, service, workload, automation bot, device, or emergency account.

Security flaws do not always live in the login algorithm. A user may authenticate with strong MFA yet retain **admin privileges after transferring departments**; a departed employee's account may be disabled at the identity provider while **API tokens, active sessions, database accounts, or third-party vendor access** remain active. A service account created for a short task can turn into an **indefinitely lived credential** copied into pipelines and hard to revoke.

**Identity lifecycle design** must therefore answer:

- **Who or what is the subject?** Does this identity represent a human, workload, machine, or task?
- **Which source is authoritative to assert the subject exists and may participate?** HR, tenant admin, identity provider (IdP), workload control plane, customer registration?
- **How is the identity bound to authenticators/credentials and permissions?**
- **Who may alter attributes, groups, roles, and tenant scopes?**
- **When roles change, permissions are revoked, accounts are locked, or workloads are deleted**, which sessions, tokens, keys, delegated grants, and derived data must change?
- **How can you prove updates reached every enforcement point (PEP)**, including legacy apps, queue workers, caches, VPNs, DBs, KMS, and external vendors?

The lesson **"Identity Lifecycle"** belongs to the **Identity design** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. Its content aligns with module objectives: applying **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**; identifying **trust boundaries**, reducing the **attack surface**, and evaluating architectural decisions before implementation.

After this lesson, you will be able to:

1. Model states and transitions for **human** and **workload** identities, separating account status from effective access rights.
2. Design **provisioning, identity proofing, authentication enrollment, federation, access assignment, recertification, and deprovisioning**.
3. Protect **renaming, email changes, tenant switches, account linking, account recovery, lost authenticators, and role changes**.
4. Define lifecycles for **passwords, passkeys/MFA, sessions, refresh tokens, API keys, certificates, and machine identities**.
5. Handle **revocation and permission-change propagation** across apps and enforcement points within committed windows, never assuming SSO logout kills all sessions.
6. Analyze **orphan accounts, stale privileges, token replay, SCIM/federation drift, and service-account sprawl**, and design threat-model-driven tests.

### Core Principle

**Identities have lifecycles; permissions must never outlive the authority that granted them.** An account authenticating successfully proves only one piece; **execution authority** also requires the current subject, action, resource, tenant, purpose, and conditions.

## 2. Distinguishing Identity, Account, Authenticator, Session, and Authorization

One person can own multiple accounts; one workload can rotate multiple credentials; a disabled account can still hold valid bearer tokens in some architectures. Avoid using the single word "identity" for all of them.

| Concept | Meaning | Example | Do Not Equate With |
|---|---|---|---|
| **Subject / principal** | Entity recognized by the system | User U, service `billing-worker` | Permission for all actions |
| **Identity record** | Durable identifying record and core attributes | Subject ID, tenant membership, status | Email as an immutable identifier |
| **Account** | How a system stores and manages state/rights for a subject | User account in SaaS, DB user | Subject keeping permissions when account is disabled |
| **Authenticator** | Factor or device proving identity | Passkey, password, TOTP, hardware key | Permission on all resources |
| **Credential** | Material/assertion of identity or authority in a protocol | X.509 cert, OAuth token, API key | Every token being a session |
| **Session** | Established login/interactive state | Cookie/session ID, IdP session | Third-party sessions closing automatically on IdP logout |
| **Access grant** | Permission conferred via policy, role/group, scope | Read orders for tenant A | Persisting after role transfer |
| **Delegation** | Allowing another subject/system to act within defined bounds | App calling API on user's behalf | Service self-elevating above the user |
| **Entitlement** | Concrete permission set in apps/infrastructure | Membership, DB role, KMS grant | IdP groups automatically synced everywhere |
| **Authoritative source** | Source responsible for asserting a specific attribute | HR for employment status; registry for tenants | One source authoritative for all attributes |

For example: when an employee transfers from Support to Finance, **their subject ID stays constant**, while **entitlements and approval authority** may need immediate updates. If an app ties permissions directly to email or caches `is_support=true` for too long, old privileges linger even though the employee authenticates legitimately with MFA.

### Human Identities Differ from Machine Identities

- **Human identity:** requires onboarding, account recovery, enrollment/re-authentication, transfers, termination, lost-device handling, delegation, and personal data protection.
- **Workload identity:** requires managing code/deployments, identity sources (cluster/cloud), service accounts, issuer/audience, token/cert TTLs, key rotation, environments, and ownership.
- **Device identity:** may use certificates or attestation, management state, lost-device handling, and remote revocation; **a valid device does not replace user authorization**.
- **Automation/robot identity:** requires a human/org owner, purpose, expiry, detection of obsolete tasks, and handoff when the owner leaves the company.

**Principle:** never create a generic "system user" shared by all batches, crons, workers, and CI. Doing so destroys **accountability** and expands the blast radius when credentials leak.

## 3. Human Identity States and Critical Transitions

An identity lifecycle needs a **state machine** with valid transitions, not just a boolean `active` flag. The states below are a **reference model**, not a rigid mandate for every application.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: invitation / sign-up
    Requested --> PendingVerification: onboarding accepted
    PendingVerification --> Active: identity proofing + enrollment complete
    PendingVerification --> Expired: invitation expired
    Active --> Suspended: risk / temporary restriction
    Suspended --> Active: authorized reactivation
    Active --> Restricted: role or risk change
    Restricted --> Active: authorization restored
    Active --> Deprovisioning: offboarding / termination
    Restricted --> Deprovisioning: account closure
    Suspended --> Deprovisioning: termination
    Deprovisioning --> Disabled: access revoked and confirmed
    Disabled --> Retired: policy retention reached
    Retired --> [*]
    Expired --> [*]
~~~

**Real systems may include additional states** such as invite revoked, credential reset required, security hold, dormant, or pending deletion. In particular, distinguish:

1. **No new logins permitted.**
2. **Existing sessions/tokens no longer usable.**
3. **Application/infrastructure entitlements removed.**
4. **Delegated/API/service grants removed.**
5. **Account data retention/deletion obligations completed.**

These five outcomes **do not happen simultaneously** simply by flipping one account flag.

### Transition Table

| Transition | Who/Source May Request | What to Verify | Mandatory Side Effects |
|---|---|---|---|
| Requested → Pending | Applicant/tenant admin/HR system | Invitation ownership, anti-abuse, tenant scope | Create minimal record; grant no sensitive defaults yet |
| Pending → Active | Authorized enrollment workflow | Risk-appropriate proofing, authenticator, account binding | Grant baseline least privilege, audit |
| Active → RoleChanged | Manager/data owner + policy approval | Subject, old/new role, SoD, expiry | Revoke old rights, grant new scoped rights |
| Active → Suspended | Security/identity workflow, risk policy | Valid event and subject, avoid wrong account | Block new logins and address active sessions/tokens |
| Suspended → Active | Authorized reactivation actor | Re-verify identity/risk, reset credentials if needed | Do not auto-restore sensitive revoked grants by default |
| Active → Deprovisioning | HR/tenant owner or authorized account holder | Employment/contract state, legal/business holds | Revoke grants, sessions, API keys, downstream access |
| Deprovisioning → Disabled | Orchestrator after reconciliation | All mandatory systems confirmed or remediated | Zero ability to execute protected actions |
| Disabled → Retired | Data retention/policy owner | Applicable retention and obligations | Handle identity record, audit, and data lifecycle per policy |

Even if a system exposes only "active/inactive" states, it must **document all side effects** of every change. For instance, `active=false` at the IdP **does not prove** vendor refresh tokens were revoked, database passwords rotated, or cloud roles removed.

## 4. Trust Boundaries in the Identity Lifecycle

Identities cross many components: HR systems or tenant registries, IdPs, applications, policy engines, token issuers, gateways, session stores, databases, KMS, logs, and third-party SaaS.

~~~mermaid
flowchart LR
    HR[HR / Tenant Admin] -->|B1 lifecycle event| IGA[Identity Governance / Provisioning]
    IGA -->|B2 account+attributes| IDP[Identity Provider]
    IDP -->|B3 tokens/session| GATE[Gateway / Login]
    GATE -->|B4 verified actor| APP[Application / PEP]
    APP -->|B5 decision| PDP[Authorization Policy]
    APP -->|B6 scoped access| DATA[(Protected Data)]
    IGA -->|B7 SCIM/API provisioning| SAAS[Downstream SaaS]
    IGA -->|B8 grants| CLOUD[Cloud/DB/KMS IAM]
    IDP -->|B9 identity proof and authn| USER[User / Authenticator]
    IGA -->|B10 revocation events| REV[Revocation & Reconciliation]
    REV -->|B11 active sessions| GATE
    REV -->|B12 external grants| SAAS
    REV -->|B13 workload credentials| CLOUD
    OPS[SecOps / Approval] -->|B14 governance| IGA
~~~

B1–B14 are **illustrative labels** for analysis. Whenever an attribute crosses a boundary, determine **who has authority to assert the value**, **who verifies it**, **how long it stays valid**, and **which actions depend on it**.

| Boundary | Common Wrong Assumption | Control |
|---|---|---|
| HR/tenant admin → provisioning | Event "employee active" grants all rights | Trust HR only for employment status per authority; manage entitlements separately |
| Provisioning → IdP/SCIM | Upstream update succeeded means downstream updated | Versioning/idempotency, per-connector status, and reconciliation |
| IdP → application | Valid JWT means `Permit` on every object | Separate AuthN; PEP checks action/resource/tenant |
| Browser → identity recovery | New email proves ownership of old account | Recovery proofing, anti-takeover / account-linking checks |
| Token issuer → API | Unexpired `exp` means account is still unlocked | Revocation semantics, TTL, session state, policy/risk |
| Workload → cloud IAM | "Internal service" may use any key/role | Workload identity, constrained grants/resources |
| Admin → identity store | Any admin can grant global roles unreviewed | JIT, MFA, separation of duties, audit |
| Deprovisioning → vendor | Disabling IdP means every vendor lost access | Downstream confirmation and stale-access tests |

**One layer on the diagram does not automatically propagate trust to the next.** A service can trust the IdP to authenticate the principal while still enforcing action/resource, tenant, and current permission state. A SaaS receiving SCIM events must verify the source and modification authority rather than executing every payload blindly.

## 5. Identity Proofing, Enrollment, and Binding the Right Subject

**Identity proofing** answers *"Who is this subject really, for this purpose?"*, unlike **authentication** which answers *"Does the caller control the authenticator bound to this account?"*

Proofing rigor depends on service sensitivity and risk: reading public information may require nothing beyond email confirmation; financial authority, admin roles, or sensitive data may demand stronger workflows. Do not over-collect ID documents merely "for security," since proofing records themselves are **sensitive data requiring retention and access controls**.

### User Onboarding

1. **Invitation/registration receipt:** time-bounded nonce/invitation token bound to tenant, intended role, and inviter.
2. **Binding verification:** authorized tenant admin/IdP/HR links the subject to the organization, never relying solely on a self-declared email domain.
3. **Authenticator control verification:** enroll passkey/MFA or policy-approved factor.
4. **Assign stable identity ID:** avoid using mutable/recyclable email or phone as the security primary key.
5. **Least-privilege grant:** default deny on sensitive actions; require approval/SoD for elevated permissions.
6. **Record evidence:** source, timestamp, credential type, verifier, creator/approver, tenant, grant expiry, and minimal audit data.
7. **Anti-replay:** invitations valid strictly for intended purpose, single-use when required by design, with timeouts and revocation.

### Account Linking Is a Takeover-Risk Boundary

A user might link an enterprise account with a social login, another SSO, or migrate from email to passkey. **Never join two accounts solely because their emails match**: emails can change, be reassigned, remain unverified, or be asserted by a different IdP with lower assurance.

| Scenario | Risk | Control |
|---|---|---|
| New email matches an old email | Another person receives a recycled email address | Stable identity ID, proofing, and linking workflow |
| Two IdPs both send `email=admin@company` | Wrong issuer/subject binding | Rely on trusted `issuer + subject` and explicit linking policy |
| User links social login while logged in | Hijacked session lets attacker attach their authenticator | Strong re-authentication, step-up, alerts, and audit |
| Tenant admin invites external person | Invitation forwarded or leaked | Scope, expiry, one-time use, and entitlement review |
| Account recovery via support ticket | Social engineering / helpdesk bypass | Independent recovery checks, dual approval for high-risk cases |
| Merging two accounts with data history | Cross-tenant or privilege merging | Data-owner approval and explicit merge semantics; never union all rights |

**Never auto-merge entitlements via set union** when linking accounts, especially across two tenants. Linking alters identity/authority and can widen privileges, requiring explicit authorization, data ownership validation, and dedicated BOLA/cross-tenant testing.

## 6. Provisioning, Entitlements, and Secure Defaults

Provisioning is not merely inserting a row into `users`. It can grant **app accounts, tenant memberships, roles/groups, licenses, database grants, KMS permissions, VPN, SaaS access, SSH keys, cloud IAM, and local credentials**.

### Two Steps to Separate

1. **Identity/account provisioning:** the subject is recognized and can log in or has an active account record.
2. **Entitlement provisioning:** the subject is permitted to perform specific actions on approved resources, tenants, environments, and time windows.

For instance, a new employee gets an IdP account and onboarding docs access, yet **does not automatically get permission to export the customer database**. A service account created for nightly reports does not need permission to rotate KMS keys or hit production admin APIs.

### Scoped Grant Matrix

| Grant | Subject | Resource/Scope | Approval Needed | Expiry/Review |
|---|---|---|---|---|
| Basic employee access | Human identity post-onboarding | Basic internal tools | HR/manager workflow per policy | Review on transfer/exit |
| Tenant customer admin | Tenant principal | Single designated tenant | Tenant owner / org admin | Periodic or event-driven review |
| Refund approver | Designated personnel | Order/amount threshold/tenant | Independent approval/SoD if required | JIT/expiry or periodic review |
| Data export | User/service workload | Dataset/projection/purpose | Data owner/approver | Short-lived, task-bound |
| KMS sign | Workload identity | Specific key and action | Security/key owner | Rotation/review |
| Production deploy | CI/deployer identity | Environment + artifact policy | Release workflow | Time-bound / role review |
| Break-glass | Emergency operator | Specific task, region, and window | JIT and post-incident review | Automatic expiration |

**A named role without tenant, resource, or time bounds** is usually too broad for sensitive permissions. Pair RBAC with ABAC/ReBAC/resource checks or scoped entitlements rather than treating "member of Support" as `Permit` for all customers/orders.

### Provisioning as a Controlled Workflow

~~~text
Authoritative source event
  -> Verify origin, subject, tenant and event version
  -> Derive baseline identity state
  -> Evaluate requested entitlements against policy
  -> Obtain required approval / separation of duties
  -> Apply grants to IdP, apps, DB, cloud and SaaS
  -> Verify effective access at enforcement points
  -> Audit and schedule recertification / expiry
~~~

Never expose the provisioning connector's full authority to external callers. The orchestrator holds powerful credentials to update many systems; protect **permitted actions, command provenance, payload integrity, operator approvals, and audits**, and bound blast radius if compromised.

## 7. Joiner–Mover–Leaver (JML): Role Changes Are Revocation Events

These three workforce events are commonly called **Joiner, Mover, Leaver**, yet apply equally to contractors, partners, B2B customers, and owner-backed automations:

- **Joiner:** create identity, enroll, assign baseline privileges.
- **Mover:** change task/department/tenant/responsibility; re-evaluate **all existing permissions** alongside requesting new ones.
- **Leaver:** end access-bearing relationship, revoke access; handle sessions, credentials, data, and owned resources.

### Mover Is Not "Add New Role and Keep Old Role"

Suppose Alice transfers from Support to Finance. Support allows reading ticket history; Finance allows preparing refund instructions. If both persist indefinitely, Alice could both **initiate** and **approve or execute** workflows where policy mandates separation of duties.

| Step | Mistake | Proper Design Behavior |
|---|---|---|
| Receive role-change event | Append Finance group | Diff old vs. new entitlements, revoke no-longer-justified grants |
| Handle approval workflows | Assume old approvals remain valid | Re-evaluate SoD under new responsibilities, invalidate invalid approvals per policy |
| Update sessions | Do nothing because user stays active | Refresh/re-evaluate authorization context, invalidate stale privileges |
| Reconcile SaaS/DB | Update only IdP groups | Verify effective permissions in apps, DBs, and vendors |
| Data ownership | Leave private assets and old API tokens intact | Reassign owners, rotate/revoke credentials per policy |

### Leaver Must Address Multiple Permission Layers

~~~mermaid
sequenceDiagram
    participant HR as HR / Tenant Owner
    participant IGA as Lifecycle Orchestrator
    participant IDP as IdP
    participant APP as Apps / Sessions
    participant IAM as Cloud DB KMS
    participant VEN as Vendors
    HR->>IGA: Verified termination / offboarding event
    IGA->>IGA: Bind subject, tenant, effective time
    IGA->>IDP: Disable account and authenticators as required
    IGA->>APP: Revoke app grants, sessions and refresh tokens
    IGA->>IAM: Remove roles, keys and delegated privileges
    IGA->>VEN: Disable or delete downstream access
    IDP-->>IGA: Acknowledged state
    APP-->>IGA: Revocation / session state
    IAM-->>IGA: Effective grants checked
    VEN-->>IGA: Downstream confirmation or pending
    IGA->>IGA: Reconcile, escalate unresolved access
~~~

This is not a built-in synchronous atomic transaction. A vendor connector might only acknowledge **receiving the command** without proving access was cut; you need statuses, retries, timeouts, effective-access checks, and escalation. Prioritize **blocking high-impact paths** early if full deprovisioning takes time—never wait until "every step succeeds" before restricting access.

### Offboarding Checklist

| Asset or Permission | Post-Offboarding Check |
|---|---|
| SSO/IdP | Account cannot start new logins; authenticators/recovery handled per policy |
| Application sessions | Active sessions/cookies, refresh tokens, device sessions revoked as required |
| API/Personal access tokens | User-created tokens in Git, SaaS, analytics, CI, cloud revoked |
| Cloud IAM/DB roles | Effective memberships/grants removed |
| SSH keys/certificates/VPN | Cut off access paths independent of SSO |
| Delegated app grants | OAuth consents / third-party app tokens lose unauthorized access |
| Queues/automation | Scheduled tasks, service account ownership, and job credentials reassigned/revoked |
| Shared docs/exports | Shared links, data roles, downloaded exports, and ownership addressed |
| Vendor accounts | Disablement/revocation confirmed within committed SLA |
| Audit/retention | Retain minimal evidence per policy without wiping transaction history |

**Account termination does not equal total data erasure.** Business, transaction, and audit data may require retention under applicable policies; personal data and account records need separate retention/deletion policies. Never use audit retention as an excuse to leave access active.

## 8. Identity Federation and SCIM: Identity Source vs. Permission Source

In enterprise SSO, an app may use **OIDC** or **SAML** to authenticate users, while provisioning uses **SCIM** or custom APIs to create/disable accounts and sync groups. Distinguish:

- **Federation:** IdP issues assertions/tokens for services to rely on as identity proof under issuer/audience/expiry/conditions.
- **Provisioning:** creating, updating, or disabling downstream accounts and attributes.
- **Authorization:** service decides what a user/workload can do on app resources, potentially consulting synced entitlements while still checking scope.

**Working SSO login does not automatically mean every account is accurately provisioned or disabled.**

### Common Failure Table

| Mechanism | Risk | Control |
|---|---|---|
| OIDC/OAuth tokens | Wrong issuer/audience, accepting another tenant's token | Verify issuer, audience, signature, expiry, client/subject binding |
| SAML assertions | Wrong audience/recipient, replay, or untrusted IdP | Verify signature, issuer, destination, validity window, replay protection |
| SCIM connector | One-way sync, failed retries, wrong group mapping | Authenticated connector, versioning, reconciliation, dead-letter/error queue |
| JIT account provisioning | First login creates account with broad default roles | Minimal baseline role, verified tenant mapping |
| Account deactivation | IdP disabled while app remains active / accepts local login | Disable downstream logins and local credentials per policy |
| Multi-IdP federation | Email collision, colliding issuer/subject names | Use stable identity binding by `issuer + subject` and tenant |
| SCIM group assignment | Admin-privileged group renamed or external users added | Review group ownership, scope, approval, mapping |
| Offline/legacy apps | Miss disable events or rely on local passwords | Migration plan, polling/reconciliation, direct-access tests |

Never assume these standards deliver **instant revocation** across all apps. SAML/OIDC issue time-bounded assertions; apps may maintain separate sessions. SCIM updates accounts without necessarily killing active sessions. Design **lifetimes and checkpoints** commensurate with risk.

### Authoritative Source per Attribute

| Attribute | Trusted Source (Illustrative Design) | Should Not Come Solely From |
|---|---|---|
| Employment/contract status | Verified HR/contract lifecycle | User-editable profile fields |
| Tenant organization membership | Tenant registry and authorized admin | Email domain or self-declared tenant claim |
| Primary immutable subject ID | Established IdP / internal identity registry | Mutable or recyclable email/phone |
| Application role | App policy, entitlement catalog, approval workflow | Unverified role claim without source/issuer check |
| Resource ownership | Protected business database / resource registry | Client-sent `object_owner` header |
| Workload identity | Workload identity provider / control plane | Self-declared hostname, IP, or `X-Service-Name` |
| Permission expiry/revocation status | Trusted authority/revocation store | Infinitely cached group memberships |

No single source rules all attributes. **HR should not decide who reads customer PII** when that belongs to a data owner; a tenant admin cannot grant cloud infrastructure root merely because they manage user groups inside the SaaS.

## 9. Authenticator Enrollment, MFA, Recovery, and Device Changes

An identity is only as safe as its authentication factors and **whether changing authenticators opens a bypass**. A passkey-protected account can still be taken over if helpdesk can reset all authenticators based solely on an easily spoofed email.

### Sensitive Moments

1. **Initial authenticator enrollment:** ensure the person enrolling is the account's legitimate subject.
2. **Adding a new authenticator:** require an adequately assured session or step-up authentication, send alerts, and audit.
3. **Changing recovery phone/email:** verify subject control and guard against takeover.
4. **Lost device:** recover via approved procedures; never lower assurance just because a user is locked out.
5. **Password/passkey change:** revoke or restrict sessions/credentials no longer trustworthy per policy.
6. **Suspected compromise:** lock the account or revoke authenticators, sessions, and delegated credentials appropriately.

### Assurance Levels Across Authentication Methods

| Method | Properties | Limitations to Weigh |
|---|---|---|
| Password | Easy to deploy and recover | Phishing, credential stuffing, reuse, secret management |
| TOTP app | Stronger than password alone | Vulnerable to phishing/real-time relay, compromised device |
| SMS OTP | Helpful in limited contexts | SIM swap, social engineering, variable delivery assurance |
| Passkey/FIDO2/WebAuthn | Origin-bound and stronger phishing resistance when used properly | Enrollment/recovery, sync ecosystem, compromised endpoint risks |
| Hardware-backed authenticator | Protects private key against extraction | Lost devices, backup flows, user policies |
| Certificate/mTLS for workloads | Verifies peer workload via trust store | Does not replace business authorization; needs rotation/revocation |

**Never label every MFA method "phishing-resistant."** Strength depends on mechanism, setup workflow, device, server, and recovery flows; admin actions, payments, or key management especially warrant assurance aligned with the threat model.

### Recovery Is a Privileged Action

~~~text
User requests recovery
  -> Verify existing subject through approved recovery factors
  -> Detect risk: device, location, recent changes, privileged role
  -> Require additional checks/independent approval when needed
  -> Issue limited, expiring recovery capability
  -> Bind new authenticator and revoke compromised ones
  -> Review active sessions, tokens, delegated access
  -> Notify subject and record non-secret audit metadata
~~~

Recovery tokens must limit **scope, expiry, usage count, and replayability**, never letting a password-reset token grant extra roles. Notifying users helps spot unintended changes, yet **never replaces pre-operation authorization checks**.

**Specific risk:** someone able to change a recovery email and immediately trigger a reset can hijack the account. Pair contact-channel updates with re-authentication and risk-policy safeguards.

## 10. Session and Token Lifecycles: Account Disabled Does Not Mean Access Vanished

Different session/token artifacts carry **independent lifetimes and revocation mechanisms**:

| Artifact | Who Issues/Holds | Lifecycle Traits | Revocation to Verify |
|---|---|---|---|
| IdP browser session | IdP and browser | Maintains SSO | Logout / terminate IdP session |
| App session cookie | Application session service | May survive IdP logout | Server-side session store/expiry or app session policy |
| Short-lived access token | Authorization server/token issuer | Bearer or proof-of-possession per protocol | Expiry, token validation, optional introspection/denylist |
| Refresh token | Authorization server/client | Mints new access tokens | Rotation, binding, reuse detection, revocation |
| API key/PAT | Product/service account | Often long-lived without explicit TTL | Inventory, explicit revocation, expiry, usage audit |
| Delegation/capability | Authority service | Scoped to resource/action | Audience/scope, expiry, revocation policy |
| Workload certificate | CA/workload identity provider | Service identity, periodic rotation | Trust roots, short TTL, revocation if supported |
| DB/cloud credentials | IAM/DB/KMS | Role grants or leases | Disable role, expire lease, kill active sessions when needed |

**Self-contained JWTs** are usually verified locally by APIs for signature/audience/expiry. Without a token/session status lookup, a token remains usable until expiry **even after the IdP account is disabled**. Never promise "instant revocation" without forcing PEPs to check revocation state.

### Revocation Strategies

- **Short token TTLs:** bounds remaining lifetime, yet does not immediately invalidate issued tokens.
- **Introspection or stateful session lookup:** checks live status nearly per request, trading off latency, availability, and dependencies.
- **Versioned grants/session epochs:** apps reject tokens carrying older versions when enforcement points check the current epoch.
- **Denylists:** identify revoked token IDs; require TTLs, distribution, and performance fitting risk.
- **Credential rotation:** stops new issuance or invalidates keys, potentially impacting multiple subjects under the same issuer/key; size blast radius carefully.
- **Refresh token rotation/reuse detection:** limits token replay and surfaces compromises without blocking already-issued unexpired access tokens.

### Guard Example Using Permission State

~~~python
# Pseudocode: verify JWT/session per real standard and key store.
def require_order_read(request, order_ref):
    identity = verified_identity_from_request(request)
    if identity is None:
        return unauthenticated()

    # Per threat model, PEP checks epoch/revocation/policy
    # instead of trusting only an unexpired token signature.
    state = trusted_identity_state.get(identity.subject_id)
    if state is None or state.disabled or state.session_epoch != identity.epoch:
        return deny_without_data()

    order = repository.find_within_verified_scope(
        order_ref, identity.tenant_scope
    )
    if order is None:
        return not_found_without_cross_tenant_leak()

    if not authorization.permit(identity, "orders.read", order):
        return deny_without_data()
    return project_permitted_fields(identity, order)
~~~

This guard can use a short, scoped cache instead of querying the identity store on every call. Still, when the **identity state service is unavailable** and required conditions cannot be verified, protected actions **must not turn into `Permit`**. Policy may allow certain non-sensitive features in degraded mode; explicitly state which operations remain permitted.

### Logout Spans Multiple Systems

Logging out may clear only **one application's session**. Global logout/SLO between an IdP and apps depends on protocol and implementation; test it explicitly if required by the organization. Logging out of app A does not inherently close app B's session; an already-issued signed URL can remain usable until expiry or explicit revocation.

## 11. Access Reviews, Dormant Identities, and Temporary Grants

Identity lifecycles run continuously, not just during HR changes. Permissions **drift** over time because:

- New groups receive wildcard or inherited permissions.
- Service accounts lose owners while keeping valid API keys.
- Tenants change tiers while legacy entitlements linger.
- Contractors end contracts yet remain active in external vendors.
- Emergency grants stay enabled long after an incident ends.
- New projects/roles leave a user holding incompatible permission combinations.

### Recertification Must Evaluate Effective Privileges

| Review Item | Appropriate Approver | Evidence |
|---|---|---|
| Employee active / contract valid | HR/manager | Employment/contract status |
| Roles accessing sensitive data | Data owner and role owner | Business justification, project, resource/tenant |
| Privileged/admin access | Security/IAM and system owner | Justification, SoD, TTL, last use |
| Workload roles/keys | Service owner + platform/security | Deployment owner, effective grants, TTL |
| SaaS accounts / vendor access | App owner / tenant owner | Downstream account list, effective access |
| Dormant accounts | Account owner / lifecycle governance | Last use, contract state, documented exceptions |

**Last login does not prove an account is unused:** API keys, tokens, scheduled jobs, and delegated grants operate without interactive login events. Distinguish human last-login, token usage, account activity, automation owners, and log coverage.

### Just-in-Time and Just-Enough Access

For sensitive privileges, grant via **approved request, bounded expiry, and narrow scope** instead of standing access. An operator allowed to **restart service X for 30 minutes** does not need read access to the entire database. When TTL expires, verify permissions actually vanish across IAM/DB/KMS or sessions; merely deleting a JIT request row is insufficient.

### Separation of Duties in the Lifecycle

One principal should not by default hold rights to **request, self-approve, provision, and delete audits** for an access grant. For high-risk privileges, enforce dual control/approval or reasonable compensating controls. Approvals **also have a lifecycle**: for which role, resource, purpose, and version was it granted, for how long, and does it remain valid if scope changes?

## 12. Workload Identities, Service Accounts, and Machine Credential Lifecycles

Machine identities are frequently overlooked because they **have no natural "resignation day."** An integration API key can remain active for years after its deployment or owner vanished.

### Types of Machine Identities

| Type | Example | Lifecycle Controls Needed |
|---|---|---|
| Cloud workload identity | Service role, federated token | Deployment binding, audience, session duration, IAM grants |
| Kubernetes service account | Pod identity/tokens | Namespace/cluster binding, audience, pod lifecycle, least privilege |
| TLS/service certificate | Service mesh mTLS, private key | Issuance, issuer trust, renewal, expiry, revocation |
| CI/CD identity | Runner, build job, deploy pipeline | Repo/ref/environment binding, protected artifacts, short-lived creds |
| API integration key | Vendor webhook, external API | Owner, scope, IP/env bounds if applicable, rotation/revocation |
| Database service user | Runtime role, migrations role | Privileges, expiry/rotation, connection/session termination |
| Scheduled automation/bot | Report job, notification bot | Human/business owner, job scope, deletion and stale detection |
| Device identity | Managed laptop, IoT gateway | Enrollment, posture policy, lost-device revocation |

### Prefer Short-Lived Identities Provisioned to Workloads

~~~text
Authenticated deployment / workload instance
  -> Verify workload provenance and attested identity as applicable
  -> Exchange or issue time-bound scoped credential
  -> Access only required API/DB/KMS resource
  -> Renew/rotate within approved lifetime
  -> Revoke or expire on deployment deletion/compromise
  -> Reconcile grants and stale instances
~~~

Managed/workload identities reduce the need for **static long-lived secrets**. Still, a short-lived token minted from a **service account holding global admin** fails least privilege. Bind permissions to **workload, environment, audience, action, and resource**.

### Identity Bootstrap and Deployment

A new Pod cannot be trusted merely because it started inside a private cluster. Inspect who can create/mount service accounts, choose container images, edit deployment labels, impersonate workloads, or alter admission policies. If a CI runner from an unapproved branch can request a production role, short token TTLs **do not fix a broken privilege boundary**.

### Rotation and Ownership Handoff

1. Identify **owner**, purpose, resource scope, environment, and dependencies for every machine identity.
2. Issue a new appropriately scoped credential; run a **controlled overlap** if zero downtime is required.
3. Verify new consumers work while monitoring legacy credential usage.
4. Revoke old keys/certs/tokens per procedure and verify target-side access.
5. Update inventories and audits; purge old secret copies from CI configs, app settings, and deployment artifacts.
6. When an owner leaves the team, **reassign or retire automations** and review grants/purpose; never leave unowned credentials active.

**Never rotate by printing raw secrets to logs.** Use approved key IDs/versions or fingerprints to verify cutover. Systems must handle token/cert expiry, bounded clock skew, and trust roots—never falling back to root credentials when rotation fails.

## 13. Deprovisioning Orchestration: Revocation Is a Stateful Workflow

True **deprovisioning** is not a one-shot `disable(user)` call. A person holds permissions across many systems, and administrative connectors themselves can fail, retry, drop network, or return ambiguous errors.

### Revocation Invariants

| Code | Invariant | Evidence |
|---|---|---|
| L01 | Subject verified accurately; never disable wrong account/tenant | Stable IDs, source/tenant binding |
| L02 | Upon valid termination, high-risk access paths blocked within policy SLA | Gateway/IdP/PEP tests and observed timestamps |
| L03 | User rights across all mandatory downstream apps revoked or tracked as unresolved/escalated | Per-target reconciliation |
| L04 | API keys, PATs, sessions, delegated grants, and device credentials addressed explicitly | Inventory and revocation evidence |
| L05 | Connector timeouts are never treated as success | Retry state, error queue, owner |
| L06 | Stale events never re-enable an account offboarded by a newer version | Sequence/version/tombstones |
| L07 | Rehire/reactivation is a fresh authoritative workflow, never restoring all old rights | Re-approval and fresh entitlements |
| L08 | Still-needed automations switch owners/credentials, leaving no orphans | Ownership and service-account reviews |
| L09 | Identity/audit records retained/deleted under separate data policy | Retention and deletion evidence |
| L10 | When policy or verification state is missing, protected actions never default to allow | Fail-secure tests |

### State Machine of a Revocation Request

~~~mermaid
stateDiagram-v2
    [*] --> Initiated
    Initiated --> Validated: verified source/subject/scope
    Initiated --> Rejected: unauthorized or inconsistent event
    Validated --> HighRiskBlocked: high-risk access restrictions applied
    HighRiskBlocked --> FanOut: revoke to all required systems
    FanOut --> Reconciled: effective state confirmed everywhere
    FanOut --> Partial: one or more targets unresolved
    Partial --> FanOut: bounded retry or operator repair
    Partial --> Escalated: SLA exceeded / high-risk exception
    Escalated --> Reconciled: remediated and verified
    Reconciled --> Closed
    Closed --> [*]
    Rejected --> [*]
~~~

Crucially, **Partial must never report Completed**. If a SaaS target fails to confirm disablement, retain an owner, incident record, remediation deadline, and interim restrictions (such as blocking federated access, revoking tokens, or network restrictions per threat model) where possible.

### Designing Integrity-Protected Lifecycle Events

~~~json
{
  "event_id": "idlife-409",
  "subject_ref": "usr-148",
  "tenant_ref": "org-71",
  "event_type": "identity.deactivate",
  "effective_at": "2026-12-03T08:00:00Z",
  "source": "trusted-hr-lifecycle",
  "subject_version": 27,
  "change_ref": "offboard-902"
}
~~~

This JSON is **sample metadata, not cryptographic proof**. Consumers must verify **event origin, producer permissions, tenant/subject mapping, version, integrity, and anti-replay**, never trusting a caller-declared `source` field as proof. If `subject_version=26` arrives after version `27`, it must never accidentally re-enable the account.

### Downstream Effective-State Reconciliation Pseudocode

~~~python
def apply_offboarding(event, trusted_source):
    command = verify_lifecycle_event(event, trusted_source)
    if command is None:
        return reject_without_identity_mutation()

    with identity_store.transaction() as tx:
        state = tx.load_subject_for_update(command.subject_ref)
        if state is None or state.tenant != command.tenant_ref:
            return refuse_without_side_effect()
        if command.version <= state.lifecycle_version:
            return already_processed_or_stale()

        tx.mark_access_blocked(
            subject=state,
            lifecycle_version=command.version,
            reason_ref=command.change_ref,
        )
        tx.enqueue_revoke_outbox(
            subject_ref=state.id, lifecycle_version=command.version
        )
        tx.commit()

    # Downstream actions use retries, per-target evidence, and
    # effective permission checks; never treat 'message sent' as success.
    return schedule_downstream_reconciliation(command.subject_ref)
~~~

A single DB transaction cannot span SaaS/IdP/cloud. **Transactional outbox, at-least-once delivery, idempotency, per-target states, and reconciliation** help bridge this gap; you must still handle downstream APIs returning success while sessions stay alive or access lags.

### Ordering During Emergency Offboarding

During urgent compromise or termination, good practice is **blocking high-risk access paths at key control points as early as possible**, then reconciling remaining systems—never waiting until license cleanup or file ownership transfers finish before disabling the account. Exact ordering depends on business continuity and the threat model.

## 14. Privileged Identities, Break-Glass, and Control-Plane Separation

Operators may hold rights to edit policies, create service accounts, assign groups, restore backups, or rotate keys. These rights can **alter the authorization system itself** and carry a far larger blast radius than ordinary application usage.

### Distinguishing Privileged Roles

| Privilege | Legitimate Work | Risk If Combined |
|---|---|---|
| Identity operator | Provision/disable ordinary accounts | Self-granting tenant/global admin and hiding traces |
| Entitlement approver | Approve grants for defined resources | Self-requesting and self-approving |
| Credential/key manager | Manage key lifecycles and role grants | Abusing admin rights to decrypt customer data |
| Application operator | Restart, deploy, configure workloads | Disabling PEPs, swapping issuers/audiences, reading secrets |
| Database administrator | Backups/migrations and DB operations | Reading all tenants and exporting data |
| Security auditor | Review evidence and audits | Altering/deleting logs or granting admin |
| Break-glass responder | Emergency incident recovery per runbook | Standing access, missing approvals, zero post-review |

An identity **permitted to create new administrators** has impact equivalent to an administrator even without directly holding the admin role. **Privileged access reviews must include indirect escalation paths**, such as editing IdP mappings, CI pipelines, workload service accounts, trust policies, or network routes.

### Emergency Workflows Are Not a Bypass Flag

~~~text
Emergency request
  -> Verify operator and specific incident
  -> Strong re-authentication and approval as applicable
  -> Issue time-bound, scoped role
  -> Continuous monitoring/audit of privileged actions
  -> Expire/revoke role and sessions
  -> Independent post-incident review
~~~

Break-glass accounts may need a path that works when the primary IdP is down, yet must **isolate credentials, constrain usage origin, enforce strong protections, test periodically, and audit thoroughly**. Never hardcode a global admin password in the app "to avoid getting locked out," and never let emergency sessions outlive the incident.

### Identity Administration Rights Also Have Lifecycles

JIT durations, approvers, MFA methods, resource scopes, reasons, tickets, reviewers, and revocation states must be logged per policy. When an operator leaves the team, inspect **standing privileges as well as privileged sessions and owned machine identities**.

## 15. Multi-Tenant Identities: Org Transfers, Domain Changes, and Recycled Accounts

In B2B SaaS, a user may belong to multiple tenants with different roles. Relying on email domains or a single `user_id` across organizations without explicit membership management risks:

- Moving a user to a new tenant while retaining grants from the old tenant.
- Reassigning an email/domain to someone else who then inherits rights tied to the old email.
- Merging two accounts sharing an email across different IdPs and uniting their permissions.
- Accepting an organization A token for actions inside B.
- Retaining an API key issued for an organization after membership is revoked.

### Identity and Membership Model

~~~text
Global Subject ID (stable, non-recycled)
  + Authenticator bindings (issuer/subject/device)
  + Tenant Memberships:
      Tenant A -> Member -> orders.read scoped
      Tenant B -> Approver -> approval scoped
  + Session and token scopes
  + Per-tenant grants, expiry and review
~~~

Never let a **global user** default to combining permissions across all tenants when a request lacks tenant context. Every protected operation requires a trusted tenant selection plus verified membership, action, and resource ownership. Tenant A's admin cannot reset authenticators/roles belonging to B unless B's policy explicitly delegates that authority.

### Tenant Lifecycle Impacts Identity Lifecycle

When a tenant is **offboarded, merged, switches IdPs, or changes domains**, review these identities:

1. Memberships of all users, guests, service accounts, and delegated apps.
2. Tenant SSO federation trust and issuer/subject mappings.
3. API keys, webhook credentials, and machine-to-machine integrations.
4. Data ownership and shared datasets / cross-tenant collaborations.
5. Sessions, caches, and authorization policies holding old tenant mappings.
6. In-flight jobs, file exports, and tenant-scoped signed URLs.
7. Retention/audits and account handling when users span multiple tenants.

**Deleting tenant A must not delete global user U** if U still holds valid membership in B; conversely, U remaining in B **must never retain permissions or data from A**.

### Preventing Identity Collisions and Account Takeover

Use stable, non-recycled internal IDs; bind federation via **issuer + subject** under a trusted contract, treating email as mutable. When migrating IdPs, validate **mapping migrations** through approved workflows rather than auto-joining by email. Guest/external identities warrant special scrutiny because upstream email administrators can reassign addresses.

## 16. Identity Failures: Fail Secure with Recovery Paths

Identity infrastructure is a sensitive dependency. If an IdP, policy engine, SCIM connector, KMS, or session store fails, the system must never authorize protected actions in the name of "maintaining availability."

| Scenario | Anti-pattern | Safe Behavior |
|---|---|---|
| IdP unresponsive at login | Allow login with any self-declared email | Never create authenticated sessions from unverified claims |
| JWKS/key rotation fails | Turn off signature validation | Rely only on controlled trusted keys/TTLs; deny when unverifiable |
| Token expired | Ignore `exp` due to clock/network errors | Reject or refresh via trusted source per policy |
| Downstream SCIM disable times out | Mark completed and ignore | Keep `Partial`/Retry/Escalate; block high-risk paths |
| Authorization PDP errors | Cache `Permit` forever or default allow | Never execute protected actions lacking valid authority |
| Revocation store unavailable | Accept every token because signatures pass | Follow risk policy; deny protected actions when required status is unverifiable |
| MFA recovery fails | Helpdesk issues unverified temporary admin login | Controlled recovery workflow without arbitrary assurance downgrade |
| Workload token/cert expired | Use static global admin key | Renew valid grant or pause protected operations |
| Role mapping lacks tenant | Pick a default or global tenant | Grant no permissions on protected assets |
| Out-of-order lifecycle events | Re-enable subject from older event | Versioning/sequence/CAS; reject stale events |
| Admin locked out of SSO | Enable permanent bypass | Bounded break-glass with audit and independent review |

### When Can Caching Be Used?

Caching **identity, entitlements, or authorization** can reasonably reduce network coupling, provided it defines **scope, versioning, TTL, invalidation mechanisms, and acceptable revocation lag**. For instance, public data can stay accessible during an IdP outage, while a refund API must halt if it cannot verify the executor and approval.

There is no magic "every token is revoked instantaneously": explicitly document **maximum exposure windows for sessions/tokens/grants**, checkpoints, and revocation SLAs per risk tier.

## 17. Lifecycle Threat Model: Attacking Transitions, Not Just Login

Use STRIDE or lifecycle abuse cases to probe where privilege escalation hides. Examples:

| Stage | Abuse Scenario | Controls |
|---|---|---|
| Invitation | Attacker guesses/steals invite link, joins wrong tenant | One-time/short-lived invites, identity/tenant binding |
| Registration | Mass fake account creation | Rate limits, risk checks, suitable proofing |
| Account linking | Recycled email used to hijack old account | Verified issuer/subject, re-auth/approval |
| Authenticator enrollment | Attacker adds own passkey to victim's account | Step-up, alerts, protected sessions |
| Password/MFA recovery | Social engineering helpdesk | Approved recovery proofs, audits, independent checks |
| Token issuance | Wrong-audience token or wildcard scope | Issuer/audience/scope validation |
| Authorization assignment | Self-approving global admin role | SoD, owner-based grants, JIT |
| Role change | Stale grants, dual roles violating SoD | Revoke old entitlements, recertify, effective-access tests |
| Federation/SCIM | Sync failure or IdP spoofing | Source authentication, versioning, reconciliation |
| Offboarding | SSO disabled while PAT/session keeps working | Full credential/session/access inventory and revocation |
| Workload provisioning | Low-trust CI branch assumes production role | Deployment identity trust, IAM conditions |
| Credential rotation | Old key never revoked | Expiry/revocation evidence, consumer checks, deprecation |
| Rehire | Old account and old grants auto-reactivate | Fresh onboarding proof + fresh grants |
| Backup/restore | Identity store restored to older active snapshot | Reconcile against lifecycle/revocation state |
| Emergency access | Permanent break-glass or deleted audits | Strong MFA, JIT, audits, post-incident review |

### Authentication Compromise vs. Authorization Compromise

**Authentication compromise:** attacker obtained the subject's authenticator/token or forged a session. Revoke sessions/credentials, review authenticator changes, and investigate abuse.

**Authorization compromise:** the right subject authenticated, yet holds excessive roles/grants due to policy, mapping, group, or connector flaws. Resetting the password alone **does not fix** improper permissions. Revoke the grants, inspect side effects, issuance paths, and indirect privileges.

**Lifecycle compromise:** workflows consumed stale data or wrong sources, re-enabling a departed user or merging the wrong user/tenant. Fix the source of truth, versioning, transition guards, and multi-system reconciliation.

## 18. Evidence, Observability, and Lifecycle Governance Metrics

A system can show "disabled" rows across several tables without proving **effective access was actually revoked**. Evidence must connect request, subject, policy, target, and outcome.

### Illustrative Audit Record

~~~json
{
  "event_type": "identity.access.revoked",
  "lifecycle_change_ref": "offboard-902",
  "subject_ref": "usr-148",
  "tenant_ref": "org-71",
  "source_version": 27,
  "target_system": "billing-saas",
  "action": "revoke-entitlement",
  "entitlement_ref": "billing-approver",
  "outcome": "confirmed",
  "checked_at": "2026-12-03T08:03:15Z",
  "policy_version": "access-41"
}
~~~

Never write **passwords, MFA recovery secrets, private keys, raw tokens, or unnecessary PII** into audits. IDs, roles, and system names can still be sensitive; protect audit stores with IAM, retention, and tamper/deletion protections.

### Metrics and Pitfalls

| Metric | Meaning | Pitfall |
|---|---|---|
| Provisioning latency | From approval to effective entitlement | Looking only at connector `200`, skipping real permission test |
| High-risk revocation latency | From termination/risk event to blocking sensitive actions | Measuring time-to-IdP-disable instead of time-to-PEP-deny |
| Unresolved downstream targets | Vendors/apps lacking revocation confirmation | Omitting legacy accounts from the denominator |
| Orphan machine identities | Identities lacking valid business/deployment owners | Relying on last-login while automations keep running |
| Expired grants still active | Past-expiry rights still executing | Unsynced DBs/caches/sessions |
| Access review coverage | Percentage of entitlements reviewed on schedule | Rubber-stamping approvals does not prove least privilege |
| Authenticator reset anomalies | Unusual MFA/recovery changes | False positives; balance investigation policy and data privacy |
| Long-lived credential exposure | Static keys living outside policy | Missing secret copies in CI, logs, and vendors |
| Break-glass usage | Emergency access frequency and duration | Audits missing during IdP outages |

### Never Claim "100%" Without Full Inventory

A `100% revoked` metric holds only if you know all related **IdP accounts, local app accounts, SCIM targets, PATs, service accounts, cloud roles, DB sessions, vendor accounts, and delegated grants**. Whenever a system's state cannot be retrieved, mark it **Unresolved**—never assume zero access.

### Monitoring Strategy

- Correlation IDs linking events from HR/tenant owner → orchestration → IdP/SCIM → PEP → target app.
- Track elapsed time from grant/revocation approval to **effective access**.
- Alert on anomalous reactivations, repeated MFA resets, spikes in consents/grants, or activity from disabled accounts.
- Use **stable identifiers and pseudonymous references** in telemetry rather than dumping full personal data into every log.
- Run monthly/quarterly policy drills using **test principals against real systems**, not just reading upstream logs.

## 19. Pre-Implementation Identity Lifecycle Review Process

When a product integrates a new IdP, enables tenant SSO, adds machine identities, or introduces admin roles, review **transitions and execution paths**, not just the login UI.

### Step 1 — Build the Identity and Asset Inventory

For each principal class, document:

- **Human:** employees, contractors, guests, customers, tenant admins, support, and privileged operators.
- **Non-human:** deployment workloads, service accounts, CI/CD, vendor integrations, webhooks, bots, devices, and break-glass.
- **Assets:** application accounts, sensitive resources, group memberships, DB roles, cloud permissions, KMS grants, sessions/tokens, vendor access, identity attributes, and audits.

**Never conflate a user's subject ID with credential or session IDs.** One subject holds multiple credentials and sessions; one workload can run across multiple deployment instances sharing a governed principal or role.

### Step 2 — Map Authoritative Sources per Attribute

For account state, employment state, tenant membership, resource ownership, groups/roles, approvals, authenticators, and token revocations, record **which datastore owns updates**, who verifies them, and versioning. Never substitute email domains or client-declared tenant headers for a verified registry.

### Step 3 — Diagram Lifecycle Transitions and Side-Effect Points

~~~text
Requested -> Verified -> Active -> RoleChanged/Suspended
                               -> Deprovisioning -> Disabled/Retired

In parallel:
  Authenticator -> Enrolled/Rotated/Revoked
  Session       -> Created/Refreshed/Expired/Revoked
  Grant         -> Requested/Approved/Effective/Expired/Revoked
  Workload      -> Created/Deployed/Rotated/Retired
  Downstream    -> Pending/Applied/Verified/Partial/Failed
~~~

For every transition, check **entry points**: UI, HR events, admin APIs, SCIM, scripts, queues, CI, vendors, recovery flows, and break-glass. Every path capable of modifying **permissions or authenticators** needs its own PEP/authority check.

### Step 4 — Verify Data/Control-Plane Boundaries

- Which attributes is the Identity Provider authorized to assert?
- Does the application PEP verify action/resource/tenant or blindly trust role claims?
- Are cloud/DB/KMS permissions bound to the right workload and environment?
- Can provisioning connectors grant global admin or read unrelated secrets?
- Are there direct paths bypassing SSO (local passwords, legacy API keys, SSH/VPN, DB users)?
- Do vendors or local apps hold separate sessions or user-created API keys?
- Can admins edit policies and audits to conceal privilege grants?

### Step 5 — Define Failure and Reconciliation Handling

Document behavior when:

| Failure Event | Required Behavior |
|---|---|
| HR/tenant event lacks subject ID, wrong tenant, or arrives late | Apply no mutation to wrong account; retry/triage per policy |
| IdP/SCIM timeout | Do not mark completed; track per-target status clearly |
| Unapproved grant | Grant no sensitive role via default policy |
| Authenticator recovery unverified | Issue no session and swap no MFA without authority |
| Revocation state unsynced | Block protected actions per risk/expiry contract, no fail-open |
| Token/cert rotation failed | Never fall back to system-wide admin credentials or static secrets |
| Downstream vendor fails to confirm effect | Mark `Unresolved` and escalate / apply compensating controls |
| Rehire after deactivation | Never auto-restore old entitlements; run fresh onboarding workflow |

### Step 6 — Design Verification at Enforcement Points

An API returning `200` on **disable account** proves nothing by itself. Test using **real test principal tokens/sessions/grants** against target APIs and assets, verifying `Deny` per policy after the committed window. For workloads, test old roles/keys against DB/KMS/cloud. For vendors, query account status via API and test permitted access checks where possible.

### Step 7 — Record Evidence and ADR

Document **unproven paths**, owners, SLAs, false positives/negatives, lifetime of already-issued tokens, fallback/break-glass rules, and availability–security tradeoffs. Never certify production readiness from source code or state machine diagrams alone.

## 20. Identity Lifecycle Test Matrix

The cases below use test accounts, test identities/workloads, tenants A/B, and authorized environments. Never delete/disable real accounts or disrupt live KMS/IdP systems outside approved procedures. **Every test must inspect effective permissions, not just provisioning API responses.**

| Code | Scenario | Expected Result / Evidence |
|---|---|---|
| I01 | New user invited into tenant A within valid scope | Valid invitation; zero sensitive permissions granted before enrollment/approval |
| I02 | Expired or already-used invitation replayed | Account/grant neither created nor activated again |
| I03 | Invitation for A submitted to join B | Tenant binding blocks unauthorized membership |
| I04 | User self-declares corporate email domain | Gains no automatic tenant admin rights from self-declared domain |
| I05 | Two IdPs share a user email with different subjects | Accounts/entitlements never auto-merged or unioned |
| I06 | User changes login email address | Internal subject and grants stay intact; no account confusion |
| I07 | Old email reassigned to a different person | New person inherits no old permissions or account |
| I08 | User links social/enterprise login under hijacked session | Re-auth/step-up/linking controls prevent takeover |
| I09 | User A holds Read permission on order A | Permits right data fields without breaking legitimate use |
| I10 | User A swaps order/tenant to B | Resource/tenant authorization at PEP denies |
| I11 | New role assigned without required approval | No unauthorized effective entitlement |
| I12 | New role creates SoD conflict with old role | Transition removes or governs policy-violating combination |
| I13 | Employee moves from Support to Finance | Old grants revoked, new scoped rights applied |
| I14 | Role revoked while old JWT remains unexpired | Matches documented TTL/revocation contract without false claims |
| I15 | App session persists after IdP account disablement | App session/access blocked or expires within committed window |
| I16 | Revoked refresh token reused | No new access issued; reuse detected if supported |
| I17 | User offboarded while holding API key/PAT | API access gone after revocation SLA |
| I18 | Departed user's cloud/DB role remains | Effective grants gone or marked `Unresolved` with remediation |
| I19 | Local password in legacy app still works after SSO disable | Bypass disabled or equivalently controlled |
| I20 | SCIM disable connector times out | Not marked Completed; retry/escalation triggered |
| I21 | Older SCIM event version arrives after newer deactivation | Does not re-enable user or old roles |
| I22 | Downstream SaaS acknowledged disable yet kept session | Reconciliation catches incomplete effective enforcement |
| I23 | Account rehired/reactivated | Fresh proofing/grants; old admin access not auto-restored |
| I24 | User suspended due to suspected compromise | Sessions/authenticators/API tokens handled per risk workflow |
| I25 | New passkey enrolled on admin account | Re-auth/step-up, notification, and audit enforced |
| I26 | Helpdesk attempts recovery based solely on newly changed email | Takeover blocked without proper proof/approval |
| I27 | TOTP/SMS simulated phishing relay in authorized test | Assurance level and step-up enforce controls on high-risk actions |
| I28 | Validly signed token with wrong issuer or audience | Identity/role outside trust boundary rejected |
| I29 | Expired access token or invalid signature | No authenticated principal or `Permit` |
| I30 | IdP/JWKS timeout or expired cache | Protected API never skips verification |
| I31 | Authorization PDP returns Deny/Indeterminate/NotApplicable | Zero protected side effects executed |
| I32 | Identity/revocation state store unresponsive | Guard fails secure without granting broad access |
| I33 | User A presents token scoped to A at tenant B | Tenant-bound authz blocks |
| I34 | Multi-tenant user picks wrong context | Never unions rights or defaults to any-tenant |
| I35 | Tenant A offboarded while user remains in B | Revokes A's grants without disrupting valid B rights |
| I36 | Unknown workload sends `X-Service-Name=trusted` | Workload identity cannot be spoofed |
| I37 | CI from unapproved branch requests prod IAM role | Deployment/federation trust policy rejects |
| I38 | Staging service account calls production KMS | Wrong environment/key/action grant denied |
| I39 | Workload cert/token expires | Renews valid grant or denies; no static admin key fallback |
| I40 | Service account owner leaves organization | Identity reviewed and reassigned or retired; never orphaned |
| I41 | Static API key rotated while consumer retries old key | Old key stops working per plan; verified at target API |
| I42 | Non-admin role holds right to create admin group | Review detects indirect privilege escalation |
| I43 | Admin tries self-granting and self-approving prod export role | SoD/approval or compensating control enforces policy |
| I44 | Break-glass activated then expires | JIT scope, audit/post-review, and effective revocation verified |
| I45 | Operator offboarded while emergency session persists | Emergency sessions/roles handled separately |
| I46 | Queue lifecycle event replayed or tenant tampered | Provenance/version/scope prevents mutating wrong account |
| I47 | Simulated compromise of provisioning connector credential | Blast radius bounded by app/resource policies and admin controls |
| I48 | Identity DB restored to pre-disablement snapshot | Reconciliation preserves latest access state, no reopening |
| I49 | Dormant human account with active PAT | Inventory/activity catches non-interactive usage |
| I50 | Access review certifies rights right before policy drift | Review data, effective grants, and drift detection align |
| I51 | App A logout while App B session persists | Matches documented SLO/global logout behavior accurately |
| I52 | Signed URL or delegated grant outlives user disablement | Handled per capability/revocation/expiry contract; no unauthorized leak |
| I53 | Job created before offboarding executes afterward | Execution authority/transaction policy enforces rules |
| I54 | Valid role executes newly approved task | `Permit` within scope without breaking legitimate workflow |

### Time-Based Race Test Scenario

~~~text
T0  User U logs in, receiving access token and app session.
T1  U is permitted to view tenant A's report.
T2  Valid offboarding event applied at authoritative source.
T3  IdP disables account while app session and PAT still exist.
T4  U calls API using old access token, session cookie, and PAT.
T5  SaaS connector returns "accepted" while another app stays active.
T6  Reconciliation runs and verifies effective permissions.

Record:
  - time from T2 -> PEP denies protected actions;
  - which sessions/tokens still worked and why;
  - per-target status and escalation;
  - release/remediation conditions.
~~~

**Never pass a test just because the IdP returned "disabled."** Verify **APIs, DBs, cloud, vendors, and user-facing sessions** along known paths. Unobservable paths must list an owner, limitation, and test/mitigation plan.

### Evidence Must Cover Both Permit and Deny

- **Deny:** disabled accounts produce no exports/refunds/payments, read no unauthorized DB rows, cannot use old cloud roles, and mint no new tokens.
- **Permit:** new employees access baseline apps; approved actors keep right resource access; rotated workloads avoid downtime as targeted.
- **Failure:** offline SCIM/PDP/IdP opens no access; manifests report `Partial` accurately; job retries stay idempotent.
- **Concurrency:** mid-request role changes, session/permission caches, out-of-order HR events, and rehires never resurrect privileges.
- **Observability:** audits record source/target/version/action/outcome without containing authenticator secrets.

### Enforcement-Point Revocation Verification

Example **effective access** test using a test subject:

~~~text
Given: subject U holds grants g1/g2 in app A, app B, and DB.
When:  verified offboarding event version=27 is committed.
Then:
  New SSO login = denied.
  Existing app sessions/tokens = denied or expire within committed window.
  Unauthorized DB/cloud/KMS operations = denied.
  Downstream app grants = removed/disabled and verified.
  Any failed connector = Partial, never reported Completed.
  Stale event version=26 = no reactivation.
  Audit = change reference, owner, target outcomes, timestamps.
~~~

**Limitation:** testing a finite set of principals and targets does not prove uninventoried accounts were revoked. Combine access inventories, connector coverage, token/key lists, direct routes, and periodic audits.

## 21. Capstone Practice: Identity Lifecycle for Multi-Tenant SaaS

### Hypothetical Context

A retail SaaS serves organizations **A, B, C** with employees, customer users, external partners, operators, and multiple service accounts. Components:

- **HR/Contract system:** manages internal employee and contractor status.
- **Enterprise IdP:** provides OIDC SSO; some customers use SAML with their own IdPs.
- **Identity Governance/SCIM connector:** provisions accounts and groups to apps and vendors.
- **Orders/Payments/Reporting:** APIs with gateway JWT validation, per-tenant data.
- **Application session store:** app cookies/sessions with TTL longer than access tokens.
- **Cloud IAM/DB/KMS:** service accounts, API keys, DB users, key grants.
- **CI/CD:** runners deploy workloads and assign some service roles.
- **Legacy Support Portal:** allows local password login and personal access token creation.
- **Email/Analytics SaaS:** external vendors with local accounts provisioned via API.
- **Emergency Admin:** one emergency account holding global privileges.

The Security team identifies 12 issues:

1. Every user gets `user_id=email`; emails can change or be recycled.
2. During enterprise SSO onboarding, the app auto-merges accounts if emails from two IdPs match.
3. Invitations to tenant B are not bound to the exact organization ID.
4. When a Support employee transfers to Finance, the workflow **only adds** Finance without removing Support.
5. The refund approver role can be self-approved by the requester via the admin UI.
6. Disabling SSO leaves Orders sessions and Reporting refresh tokens alive.
7. Legacy Support Portal still honors local passwords and PATs after the IdP account is disabled.
8. The SCIM connector returns HTTP `202`, yet orchestration reports all targets deprovisioned.
9. Report Worker's service account uses a long-lived credential able to read every tenant and KMS key.
10. CI runners from any branch can assume the production deploy role.
11. When PDP/IdP errors occur, APIs fall back to `role=internal_user` and allow exports.
12. Emergency Admin is a shared account whose password sits in team docs without individual actor auditing.

**Design objective:** a user or workload holds only permissions needed for approved work, strictly during the time required. When authority changes or ends, real access paths are constrained within defined risk/SLA bounds, rather than flipping one IdP flag.

### Part A — Build the Identity Inventory and Trust Model

Create a table covering at least:

| Identity Class | Authoritative Source | Example Assets/Entitlements | Review/Revocation Trigger |
|---|---|---|---|
| Employee human | HR + tenant/app governance | Workspace, Orders, Finance | Join/move/leave, role review |
| External contractor | Contract registry + sponsor | Scoped/expiring support tools | Contract end, owner change |
| Customer user | Tenant IdP/registration + tenant registry | Org-owned order data | Membership change, account closure |
| Privileged operator | IAM/Security + approval workflow | Production policies, KMS grants | JIT expiry, incident, role change |
| Reporting worker | Workload identity control plane | Tenant-bound report generation | Deployment, rotation, retirement |
| CI deployer | Build/release provenance | Specific environment deploys | Pipeline/branch trust change |
| Vendor integration | App owner + vendor IAM | Data sync, notifications | Contract/credential rotation |
| Emergency account | Security/incident authority | Bounded incident recovery | Emergency expiry and post-review |

Then draw a DFD: **sources → IdP/IGA → applications/PEP → DB/KMS/vendors**, alongside paths for **SCIM, sessions, tokens, CI, and direct legacy access**. Label every arrow with identity, grant, evidence source, expiry, and failure behavior.

### Part B — Design State Machines

Draft distinct state machines for:

1. **Human identity:** Requested → Verified → Active → Moved/Suspended → Deprovisioning → Disabled/Retired.
2. **Application entitlement:** Requested → Approved → Effective → Expired/Revoked → VerifiedRemoved.
3. **Authenticator:** PendingEnrollment → Active → Rotated/Compromised → Revoked.
4. **App session/refresh token:** Issued → Active/Rotated → Expired/Revoked.
5. **Workload identity:** Proposed → Approved → Deployed → Rotating → Retired.
6. **Downstream deprovisioning:** Initiated → Sent → Verified/Partial/Escalated.

For each transition, specify **authorized actor, preconditions, side effects, version/idempotency, failure behavior, and audit**.

### Part C — Fix Onboarding and Account Linking

Propose a design that:

- Uses **non-recycled stable subject IDs**, avoiding email as a permission key.
- Binds SSO by **trusted issuer/subject and tenant mapping**; never auto-merges by email.
- Issues scoped/expiring invitations bound to tenant and inviter-approved role.
- Secures authenticator enrollment/recovery with risk-appropriate checks so email changes cannot become takeovers.
- Grants JIT-provisioned accounts minimal baseline scope; admin/export rights require separate approval.

Explain why a user holding permissions in A and B **does not allow a tenant-less request to union all grants**.

### Part D — Design JML, Session Revocation, and SCIM

Walk through two scenarios:

**Scenario 1 — Role mover:** Bob moves from Support in tenant A to Finance and requests the refund approver role. The system must revoke obsolete grants, check SoD, and re-evaluate sessions/tokens rather than endlessly accumulating roles.

**Scenario 2 — Urgent leaver:** A contractor is terminated mid-session; the IdP partially errors and one SaaS fails its disable API. Block high-risk paths, initiate revocation across IdP/app sessions/tokens/PATs/cloud grants, track `Partial` connector states, and escalate—never stalling everything until the vendor replies.

Produce a **per-target revocation manifest**:

~~~yaml
offboarding:
  change_id: offboard-902
  subject_ref: usr-148
  tenant_ref: org-71
  lifecycle_version: 27
  requested_by: trusted-contract-source
  high_risk_access_blocked: true
  targets:
    idp: verified-disabled
    orders-app-sessions: verified-revoked
    reporting-refresh-tokens: verified-revoked
    support-portal-pat: retry-required
    cloud-iam: verified-revoked
    email-saas: pending-confirmation
  overall_status: partial
  owner: identity-governance
~~~

This is a **data template, not execution proof**. Propose how to verify effective grants on each target, remediation deadlines, and how stale older events are prevented from restoring rights.

### Part E — Workload Identity and CI

Fix Report Worker and CI:

- Worker uses a **time-bounded workload identity scoped to datasets/tenants** or per-job PEP execution instead of a long-lived admin key.
- Service accounts have owners, deployment references, expiry/reviews, audits, and rotation/retirement steps.
- CI deploy roles can be assumed only from **approved trusted workflows/refs/environments**; untrusted branches never touch production credentials.
- Workload API tokens/certs do not carry end-user authority automatically; export jobs still need **execution authority** and resource checks.
- Whenever workload images or service accounts change, re-review identity bindings, grants, and trust boundaries.

### Part F — Testing and Before/After Evaluation

Select at least **18 cases from I01–I54**, necessarily including:

- Account linking across two issuers sharing an email.
- Tenant invitation and user A trying A's token against B.
- Mover retaining old role causing an SoD violation.
- Urgent offboarding while app sessions/PATs stay live.
- SCIM returning accepted while downstream remains active.
- Validly signed token with wrong audience or expired.
- High-risk recovery/MFA reset.
- Wrongful workload/CI assumption of prod role.
- Emergency role granted, expired, and audited.
- PDP/IdP outage.
- Stale lifecycle event and restoring a pre-deactivation backup.
- Valid **`Permit`** for a newly onboarded user and authorized workload.

Measure three before/after metrics:

1. **Time to effective revocation:** from verified event until API/DB/KMS/vendor actually denies per policy.
2. **Privilege blast radius:** what grants can a simulated compromised session, PAT, or workload credential exercise?
3. **Unresolved targets:** count of unreconciled accounts/keys/sessions/vendor grants, with owners and SLAs?

Avoid arbitrary SLA numbers: ground them in **asset sensitivity and real system constraints**. For external targets that cannot be probed directly, document available evidence and limits rather than claiming instant revocation.

### Part G — Choose an Architecture

| Option | Implementation | Strengths | Risks/Tradeoffs |
|---|---|---|---|
| **A – IdP group sync only** | App roles inferred from group claims, voluntary logout | Fewer components, easy start | Stale app sessions/tokens, local accounts, workloads, and vendors left uncontrolled |
| **B – Identity governance + per-resource PEPs + reconciliation** | Authoritative events, stable IDs, scoped grants, lifecycle orchestrator, session/token revocation, target inventory | Multi-app control and real effective-access proof | More integrations, mappings, latency, retries, ownership, and monitoring |
| **C – B + strong machine-identity/tenant/control-plane isolation** | Short-lived workload federation, isolated KMS/roles/accounts for sensitive zones | Lower blast radius in high-risk threat models | Higher ops, complexity, key/role management, recovery overhead |

Choose **B as the baseline illustration**, and consider **C** for high-consequence domains. Never turn the orchestrator into a single "global root" across every connector just for convenience.

**Pass criterion:** prove **zero out-of-bounds privileges remain** across interactive and non-interactive paths; role changes do not accumulate permissions; machine identities never exist ownerless; and authorized flows keep working.

## 22. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-IDENTITY-LIFECYCLE-005
Title: Managing identity lifecycles across humans, workloads, and SaaS

Context:
  Multi-tenant SaaS with SSO, local sessions, SCIM,
  Cloud/DB/KMS grants, CI identities, and vendor accounts.
  Failures in JML, token/session revocation, and machine-key rotation can
  leave out-of-scope access after role changes or termination.

Assets:
  Human identities, account recovery, authenticators,
  sessions/tokens, PII, business objects, production access,
  privileged credentials, customer/vendor systems, and audits.

Trust boundaries:
  HR/Tenant Owner->IGA; IGA->IdP; IdP->App/Gateway;
  User->MFA Recovery; IGA->SCIM/Vendor; App->Resource PEP;
  Workload->Cloud/DB/KMS; Admin/CI->Identity Control Plane.

Threats:
  Email reuse/account collision; invitation misuse;
  recovery takeover; stale roles/sessions/tokens; OAuth scope misuse;
  SCIM partial failure; machine-key sprawl; admin self-approval;
  event replay; reactivation after restore; wrong-tenant access.

Invariants:
  L01-L10. Accounts/grants have trusted sources and owners.
  Never auto-union roles/tenants or auto-link by email.
  Every protected action has an action/resource/tenant PEP.
  Movers revoke old rights; leavers block active access per policy.
  Downstream failures never report completed.
  No default allow or admin credential fallbacks.

Options:
  A. Rely solely on IdP group claims and manual offboarding.
  B. Identity lifecycle state machine + authoritative sources
     + per-target provisioning/reconciliation + revocation/session
     controls + scoped grants + periodic certification.
  C. B plus stronger isolation via short-lived workload identities,
     dedicated roles/keys/tenant accounts for high-risk domains.

Illustrative Decision:
  Select B as baseline, C based on risk assessment.
  Non-recycled stable subject IDs; explicit federation bindings.
  Joiners receive minimal baseline permissions only.
  Movers trigger review/removal of old rights and SoD checks.
  Leavers block high-risk paths early and track per-target state.
  Token/session/grant revocations adhere to published expiry/SLAs.
  Machine identities maintain owners, TTLs, scopes, rotation/reviews.
  Break-glass enforces JIT, MFA, audits, and post-review per policy.

Tradeoffs:
  More connectors, complexity, and reconciliation/monitoring needs.
  Rechecking tokens/grants adds latency/cost and availability coupling.
  Short-lived credentials require reliable renewal and identity infra.
  Vendor APIs may not support near-instant revocation.

Residual Risks:
  Revocation lag on tokens/sessions/vendors;
  uninventoried shadow accounts; data already downloaded out of system;
  centralized admin/control plane; identity source compromise;
  backup restores or stale events reopening access if guards fail.

Evidence:
  Identity inventory, entitlement catalog, trust matrix,
  JML transition logs, SCIM/vendor effective-access checks,
  tests I01-I54, OAuth/SSO/session reviews, machine IAM grants,
  rotation/revocation tests, break-glass audits, reconciliation reports.

Release Gate:
  Valid onboarding and Permit paths work.
  No known bypasses across inventoried paths.
  Sensitive permissions revoked within defined policy/SLA.
  Every unverified target has an owner, deadline, and mitigation.

Owners:
  Identity Engineering, IAM/Security, HR, Tenant Owners,
  Business App Owners, Platform/SRE, Compliance, and Vendor Owners.
~~~

This ADR is a **learning template, not production compliance certification**. When applying it, fill in real issuers, tenant models, IdP/SCIM providers, AuthN policies, actual TTL/revocation windows, IAM roles, status reconciliation, concrete metrics, exceptions, and applicable regulations.

## 23. Acceptance Checklist for Identity Lifecycle Design

### Identity and Authoritative Sources

- [ ] Inventoried **human, customer, guest, contractor, workload, CI, device, and break-glass identities**.
- [ ] Every identity has an appropriate **owner, purpose, environment, tenant, evidence source, and lifecycle state**.
- [ ] Internal subject IDs are stable and non-recycled; email/phone are treated strictly as mutable attributes.
- [ ] Federation account linking never auto-merges by email; issuer/subject/tenant bindings are verified.
- [ ] Invitations carry resource/tenant/role scope and expiry; links cannot replay outside policy.
- [ ] Identity proofing and account recovery align with risk without over-collecting personal data.
- [ ] HR/tenant registries assert only their designated attributes rather than unilaterally granting all entitlements.

### Granting, Role Changes, and Revocation

- [ ] Account creation is separated from entitlement grants; baseline grants follow **least privilege**.
- [ ] Privileged/data-export grants carry action/resource/tenant/purpose and suitable expiry/reviews.
- [ ] Grant/revocation workflows record authorized requester, approver, provenance, version, and audit.
- [ ] Role movers **revoke obsolete grants** rather than only stacking new roles; SoD is checked.
- [ ] Account disablement is not confused with **sessions/tokens/API keys/DB/cloud/vendor access** all being disabled.
- [ ] Deprovisioning tracks **per-target status** and verifies effective grants rather than treating HTTP `200`/`202` as done.
- [ ] Stale, duplicate, or out-of-order lifecycle events cannot unintentionally re-enable access.
- [ ] Rehires/reactivations verify the subject and re-approve fresh rights; old admin grants are not auto-restored.
- [ ] Partial deprovisioning has owners, alerts, deadlines, and appropriate compensating controls.
- [ ] Account closure and **data retention/deletion** have separate policies without erasing audits or leaving unauthorized access.

### Authenticators, Sessions, and Federation

- [ ] Authenticator enrollment, replacement, and account recovery enforce risk-based re-authentication/step-up.
- [ ] MFA methods are classified accurately; SMS/TOTP are never labeled phishing-resistant.
- [ ] Token validation checks signature/trusted issuer, audience, expiry, and required protocol attributes.
- [ ] App sessions, refresh tokens, PATs, OAuth grants, and capability URLs have **defined lifetime/revocation windows**.
- [ ] Logout/SSO/SLO semantics are documented and actually tested, never promising global logout if unsupported.
- [ ] Permission caches carry scope/version/TTL/invalidation; stale `Permit` is never honored indefinitely.
- [ ] Multi-tenant accounts never union permissions outside verified request context.

### Workloads and Control Plane

- [ ] Unneeded shared global-admin service accounts are eliminated; runtime/migration/CI identities are split by task.
- [ ] Workload identities bind to deployment/provenance, audience, action, resource, and environment.
- [ ] Static credentials have inventories, owners, rotation, expiry, and retirement schedules; short-lived scoped credentials preferred where feasible.
- [ ] Untrusted CI pipelines/branches cannot assume production roles.
- [ ] Orphan bots, dormant service accounts, old SSH keys, and vendor integrations have scheduled reviews.
- [ ] Privileged users cannot self-request, self-approve, and hide actions by editing audits where SoD applies.
- [ ] Break-glass uses strong MFA/protections, time-bounded scope, monitoring, and post-review; never a standing production bypass.
- [ ] On identity/credential/PDP/SCIM errors, protected actions **never default to allowed**.

### Evidence and Operations

- [ ] Every lifecycle transition is traced from source through IdP, apps, cloud/DB/KMS, and vendors.
- [ ] Tested `Permit`, `Deny`, stale tokens/sessions, role changes, compromised identities, recovery, and offboarding.
- [ ] For revocations, tested using **real test identities and permissions at targets**, not just request status.
- [ ] Effective revocation windows/SLAs, connector lags, and exceptions are reported honestly.
- [ ] Access certification evaluates effective roles and indirect permissions, not just group names or last login.
- [ ] Audits capture subject/action/resource/target/version/outcome without storing passwords, secrets, or raw tokens.
- [ ] All direct/legacy/local-account paths, vendor integrations, and emergency paths are inventoried.
- [ ] ADR documents residual risks, latency/availability tradeoffs, control-plane rights, and release gates.

### Pre-Release Decision Questions

If the answer to any of the following is "unknown," mark it **Unresolved** with an owner and mitigation plan:

1. Can an offboarded employee still use any **session, PAT, DB user, cloud role, or vendor account**?
2. Can a workload recreate a revoked credential/role via CI or service-account administration rights?
3. Can a delayed old IdP/SCIM record **re-enable a disabled account**?
4. Are accounts linked by **stable authoritative identifiers** or solely by recyclable email addresses?
5. Can a multi-tenant user exercise **A's permissions to read B's resources**?
6. If **IdP/PDP/SCIM** disconnects, which actions remain served and with what proof of authority?
7. If an emergency principal is compromised, how far does impact reach and **who can revoke it**?
8. Can you prove "revoked" by querying or testing permissions at the **final target**?

## 24. Self-Assessment Questions and Conclusion

1. In what ways does identity lifecycle differ from a login/logout screen?
2. Distinguish **principal, account, authenticator, credential, session, entitlement, and delegation** with an example.
3. Why can an employee disabled in the IdP still access an application?
4. What is the difference between **identity proofing** and **authentication**?
5. Why should email not be used as an immutable primary key for authorization?
6. When two IdPs share an email, how do you avoid accidentally merging subjects and rights?
7. Which attributes must a tenant A invitation bind so it cannot be redeemed in B?
8. Why must enrolling a new passkey on an admin account be protected like a privileged action?
9. How do passkeys and TOTP differ in phishing resistance?
10. Why can an uncontrolled account recovery flow nullify strong MFA?
11. How do joiner provisioning and entitlement provisioning differ?
12. When an employee transfers departments, why is merely adding the new role risky?
13. How does **Separation of Duties** help in access requests/approvals and refund authority?
14. Why can a `read-only` role still be overly broad in multi-tenant data?
15. Does a vendor acknowledging a SCIM disable request prove access was cut off?
16. What risks does a provisioning connector capable of creating admin users pose if compromised?
17. What are the differences among access tokens, refresh tokens, browser SSO sessions, and app sessions?
18. Why can a self-contained JWT remain valid until expiry even after account disablement?
19. What revocation designs can be considered, and what are their latency/availability tradeoffs?
20. Why check PATs, SSH keys, DB roles, and cloud grants during leaver offboarding?
21. If a multi-tenant guest is offboarded from A, should their global user be deleted?
22. Why should rehires not automatically restore previous administrator rights?
23. Which attributes besides service name should service-account permissions bind to?
24. How do static API keys and short-lived workload identities differ in lifecycle and blast radius?
25. If CI from an unapproved branch can assume a production role, do short-lived tokens fix the risk?
26. Why can a dormant user with no recent interactive login still be an active identity?
27. How should break-glass accounts balance service recovery against privileged control?
28. When SCIM or the IdP fails, how should applications protecting sensitive data behave?
29. Why does deleting an identity record not automatically satisfy retention and audit requirements?
30. How can out-of-order lifecycle events reopen permissions?
31. What reconciliation steps does an identity DB restored from an older snapshot need before permitting logins?
32. Distinguish **deprovisioning requested**, **connector accepted**, **entitlement removed**, and **PEP denies access**.
33. How do you design an effective metric measuring target-side revocation time instead of only IdP time?
34. If an API returns `Deny` yet already created an export file or sensitive event, did the test pass?
35. When a workload holds KMS Sign permission, why must scope and business intent still be checked?
36. Which concrete decisions allow this model to uphold **least privilege, secure defaults, defense in depth, fail secure, and trust boundaries**?

**Key takeaway:** **Identity lifecycle is governing access throughout a subject's existence and transitions**, not merely authenticating at login. A secure design knows **who issues identifiers, who approves rights, how far permissions extend, and when they terminate**, then verifies that state across apps, sessions, tokens, DBs, KMS, workers, and external vendors. Use **stable identifiers, scoped entitlements, controlled transitions, short-lived credentials where appropriate, reconciliation, and audits**—never treating a disabled account flag or connector success response as proof that every access path is closed. That is how identity design integrates **least privilege, secure defaults, defense in depth, fail secure, and attack surface reduction** prior to implementation.
