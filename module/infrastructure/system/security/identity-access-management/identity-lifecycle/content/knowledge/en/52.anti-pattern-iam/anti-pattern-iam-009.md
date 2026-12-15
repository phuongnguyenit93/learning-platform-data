# Uncontrolled Federation: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. What Is Federation and Why Must Trust Boundaries Be Controlled?

In **Identity and Access Management (IAM)**, *identity federation* is a model where one system accepts authentication assertions or identity confirmations from another trust domain. For example, Company A uses its **Identity Provider (IdP)** to sign users into Application B via **SAML 2.0** or **OpenID Connect (OIDC)**. Application B does not manage separate passwords for those users; instead, B evaluates messages/tokens from an IdP configured as a trusted issuer.

**Uncontrolled federation** is the anti-pattern where a trust relationship is configured too broadly or maintained without verifying **who is trusted, which messages are accepted, which identities are linked, what permissions are granted, for how long, and when trust must end**. An organization may enforce strong passwords and MFA at the IdP, yet a flawed trust configuration can still turn out-of-scope users into valid—or even highly privileged—users.

Terms to distinguish:

| Component | Function | What it does NOT automatically guarantee |
|---|---|---|
| **IdP** | Authenticates subjects and issues assertions/tokens | Subject is authorized for every downstream resource |
| **Service Provider (SP) / Relying Party (RP)** | Consumes assertions/tokens and establishes sessions | Trusted claims equal sufficient business authority |
| **Trust configuration** | Defines issuer, keys/certificates, audience, endpoints, and rules | Trust relationship remains valid throughout partnership lifecycle |
| **Federated identity** | Identity linked across trust domains | Account is governed under receiving organization's JML |
| **SSO** | Centralized login flow into applications | All app sessions and tokens revoke immediately on IdP state change |
| **SCIM / provisioning** | Syncs accounts, groups, and attributes supported by target | Authenticating logins or killing all sessions |
| **RBAC/ABAC** | Decides permitted actions on resources | Input claims are automatically accurate, fresh, and authoritative |

Federation can serve **internal employees**, **external contractors/partners (B2B)**, **SaaS applications**, and **workloads** such as CI/CD pipelines exchanging OIDC assertions for temporary credentials. These cases share related protocols yet carry different lifecycle risks; never equate all federation with human SSO.

This lesson in the **IAM Anti-Patterns** chapter focuses on **Joiner–Mover–Leaver (JML)** lifecycle governance, IdP/SSO/SCIM controls, RBAC/ABAC, service accounts, auditing, and residual access. The goal is designing federated links with **owners, narrow scope, explicit trust conditions, time bounds, evidence, and revocation points**.

## 2. Indicators of Uncontrolled Federation

An insecure trust can appear to function normally for months before an incident strikes. Common signs include:

| Indicator | Example | Risk |
|---|---|---|
| **Overly broad issuer trust** | Accepting assertions/tokens from any tenant or syntactically valid IdP | Out-of-scope issuers can sign in |
| **Missing audience/recipient validation** | Token issued for App X accepted by App Y | Token replay or cross-resource boundary misuse |
| **Identity linking by email alone** | Matching users solely on unverified display email | Account takeover on email collision or reuse |
| **Over-broad privileged claim mapping** | Anyone in partner's `admins` group becomes internal admin | Grants internal authority based on external group names |
| **Auto-creating and privileging on first login** | Just-in-Time account creation grants sensitive roles by default | Unapproved/unsponsored users gain access |
| **Never reviewing trust metadata/keys** | Stale certificates, ownerless keys, trust outliving partnership | Poor control over issuance and revocation |
| **Disconnected from JML events** | Departed partner contractor keeps local account and sessions | Residual access in receiving system |
| **Unvalidated redirects/responses** | Callback or SAML endpoints lack strict binding checks | Assertions/codes risk delivery to wrong destinations |
| **Uninventoried workload federation** | CI from multiple repositories can assume production roles | Over-trusted workflows can mint privileged credentials |
| **Missing logs and owners** | Logs show only "SSO login success," obscuring which trust authorized access | Hard to trace or disable trust in incidents |

**MFA at the IdP is vital, yet cannot fix an over-broad trust policy.** Users may authenticate strongly at an unauthorized IdP, or authenticate validly yet receive privileges far beyond business need.

## 3. Illustrative Scenario: Partner Logs In After Contract Ends

A learning platform hires an external agency to manage content. Engineers configure SAML federation so agency staff use their corporate accounts to access the ops portal. To ship quickly, the app auto-creates users on first login and maps anyone carrying `role=manager` from the partner to `content-admin`.

Timeline:

1. **Joiner:** Partner user Minh joins the agency, authenticates via the partner IdP, and the portal auto-creates a local account granting admin via claim mapping.
2. **Mover:** Minh moves to another client project. The partner team updates internal groups, yet the portal retains the admin role as a local assignment.
3. **Leaver:** The contract between the two companies ends. Nobody internally owns disabling the federation trust, there is no list of accounts to revoke, and portal sessions stay valid.
4. **Discovery:** A former partner account still modifies data; logs show only `login via SAML` with no chain of evidence from sponsor and contract to role decision.

Multiple independent flaws coexisted: **trust stayed open after partnership end; claim mapping lacked authorization boundaries; JIT user creation granted excess rights; local roles went unreconciled; sessions and audits lacked control**.

Proper remediation goes beyond blocking the partner's email domain. Identify the **exact permitted IdP/tenant/issuer and subjects**, inventory created accounts, revoke entitlements, handle related sessions/tokens, retire the trust cleanly, and verify target application state.

If a partner holds a separate active contract where some accounts still need access, decide based on **partnership scope, sponsor, resource, and current policy**; never assume every user from one email domain shares the same access rights.

## 4. Trust Boundaries Must Be Explicitly Engineered

A federation flow crosses at least three boundaries:

1. **Identity issuance boundary:** which system may assert "this is subject X"? Requires a trusted configured issuer, valid keys/certificates, and signature validation.
2. **Message acceptance boundary:** **for which application, session, and timeframe** was this assertion/token issued? Validate audience, recipient, endpoints, and protocol-appropriate replay/session-binding defenses.
3. **Authorization boundary:** what may the authenticated subject do on internal resources? Requires subject mapping, RBAC/ABAC, owners, SoD, and lifecycle checks.

```mermaid
flowchart LR
    USER[Employee / partner] --> IDP[IdP in Domain A]
    IDP --> ASSERTION[SAML assertion or OIDC token]
    ASSERTION --> TRUST[App B: verify trust and session]
    TRUST --> LINK[Map internal subject]
    LINK --> AUTHZ[RBAC / ABAC / SoD / sponsor]
    AUTHZ --> RESOURCE[Resource B]
    HR[HR / contract / sponsor] --> LIFE[Joiner - Mover - Leaver]
    LIFE --> LINK
    LIFE --> AUTHZ
    LIFE --> REVOKE[Deprovision / revoke / review]
    REVOKE --> RESOURCE
    RESOURCE --> AUDIT[Audit / reconciliation]
    AUDIT --> LIFE
```

**Cross-domain authentication does not equal cross-domain authorization.** A partner can prove someone works for them, yet holds no authority to decide whether that person may export your data, administer your IAM, or enter your production environment.

## 5. SAML 2.0: Validate Assertion Context, Not Just "Signed"

SAML is widespread in enterprise SSO. An SP accepts assertions/responses from an IdP under a configured trust. Implementations must check **exact context, exact recipient, and exact subject**—not signatures alone.

| Check | Purpose | Common mistake |
|---|---|---|
| **Issuer / IdP metadata** | Trust only the IdP configured for that specific app/tenant | Accepting unknown issuers or ungoverned metadata |
| **Signature and trust chain** | Confirm signed assertion/response integrity | Partial signature checks not covering data actually consumed |
| **AudienceRestriction** | Assertion targets this exact SP | Accepting an assertion meant for another SP |
| **Recipient / Destination** | Assertion/response delivered to expected endpoint | Accepting at unintended endpoints or lax validation |
| **InResponseTo** | Binds response to login request when required by flow | Failing to tie responses to corresponding sessions/requests |
| **NotBefore / NotOnOrAfter** | Enforces assertion validity window | Accepting expired assertions or huge clock skew |
| **NameID / subject mapping** | Links accurately via stable identifier | Matching solely on reusable email addresses |
| **Replay protection** | Blocks assertion reuse per policy | Accepting one assertion multiple times unexpectedly |
| **AuthnContext / claims** | Interprets authentication strength when required | Assuming every claim guarantees MFA occurred |

Required checks depend on profile/binding and SP-initiated vs. IdP-initiated flows; **never mechanically require `InResponseTo` on every response**. For unsolicited (IdP-initiated) logins, carefully evaluate whether to allow them and enforce platform binding/mitigation controls; never leave them enabled by default without need.

A real-world threat is **XML signature wrapping** or node confusion: a library validates the signature on one XML element while application code reads a subject/attribute from another. Prevent this by using updated, trustworthy SAML libraries with strict settings, extracting data strictly from semantically verified parts.

### 5.1. Metadata and Signing Certificate Governance

Signing certificates and metadata are core trust artifacts. Assign an owner, trusted metadata source, secure update channel, overlapping key-rollover plan, expiration alerts, and emergency key-compromise procedures. Never disable signature verification as a "quick fix" for expired certificates.

When offboarding a partner, removing a certificate in an admin UI may leave **existing sessions** or local accounts intact. Pair it with deprovisioning and access verification.

## 6. OIDC/OAuth 2.0: A Valid Token Must Be Valid for the Exact Audience

**OpenID Connect (OIDC)** adds an identity layer over OAuth 2.0; an OIDC ID token proves authentication to the intended RP/client. An **OAuth access token** typically authorizes API calls within granted scopes. Never use an ID token as an API access token, or treat an access token issued for API A as login proof for App B.

Key checks depending on token and flow:

- **`iss` (issuer):** must match the trusted configured issuer; never infer trust from a user's email domain.
- **`aud` (audience):** token must be issued for the receiving client or API; `azp` may also require validation depending on multi-audience ID tokens and protocol rules.
- **Signature/keys/algorithms:** allow only trusted algorithms and key sources; never let untrusted token headers dictate key lookup locations; handle JWKS/key rotation safely.
- **`exp`, `nbf`, `iat`:** enforce timestamps per token type and issuer rules; allow only tight controlled clock skew, never disable expiry checks.
- **`nonce` and `state`:** bind login requests/responses when required by flow to prevent session confusion and CSRF; **PKCE** protects authorization code exchanges, especially for public clients.
- **Authorization code / redirect URI:** use appropriate flows and exact registered callbacks; never leak credentials or sensitive tokens in unprotected URLs/logs.
- **`sub`:** subject identifier scoped to the issuer; link users by `(iss, sub)` pair rather than email alone.
- **Scopes/claims:** make authorization decisions only from clearly defined, verifiable, authoritative claims.

For APIs receiving access tokens, verification depends on token format: JWTs validate signature/issuer/audience/time per config, whereas opaque tokens may require introspection. Never configure an API to accept any validly signed JWT from any arbitrary IdP.

**Illustrative** JWT payload showing fields needing validation; this is not a real token and holds no authentication value:

```json
{
  "iss": "https://idp.partner.example/tenant-a",
  "sub": "partner-user-841",
  "aud": "customer-portal-client",
  "exp": 1795184400,
  "iat": 1795180800,
  "nonce": "example-bound-to-login-request",
  "email": "person@partner.example",
  "groups": ["external-content-reviewers"]
}
```

A `groups` claim does not automatically authorize resource access. The RP must verify that this issuer is trusted for this app, `(iss, sub)` maps validly, which groups may influence which permissions, and whether the user still has an active sponsor/contract. **A valid signature on a token does not give its contents authority over the receiver's data.**

## 7. Identity Mapping: Why Matching by Email Alone Is Dangerous

Linking external IdP users to internal accounts is federation's most sensitive junction. Emails change, get recycled, act as aliases, or lack independent verification. Two separate tenants can emit identical email claims.

Principles:

1. Use consistent linking keys, such as **`issuer + subject`** in OIDC, or a properly IdP-scoped stable identifier in SAML; never use display names alone.
2. Never auto-merge a federated identity into an internal admin account solely on matching email.
3. When linking to existing accounts is required, use an approved *account linking* workflow verifying both the target account relationship and IdP identity.
4. Retain history of IdP, tenant, subject, or email changes; treat identifier changes as reviewable events rather than silently merging identities.
5. Enforce uniqueness per tenant and application boundary; never assume subject IDs are globally unique across issuers.
6. Guard against identifier reuse after Leaver: a new subject or recycled email must never inherit un-reapproved legacy roles.

Identity link data example:

```yaml
federatedIdentityLink:
  localSubjectId: "guest:crm-2491"
  externalIssuer: "https://idp.partner.example/tenant-a"
  externalSubject: "partner-user-841"
  trustId: "trust:partner-a-crm"
  sponsorId: "person:internal-owner-12"
  linkedAt: "2026-10-01T08:00:00Z"
  linkEvidence: "TICKET-5921"
  lifecycleStatus: "ACTIVE"
  reviewDueAt: "2026-12-01T08:00:00Z"
```

This is an **illustrative internal schema**, not a SCIM schema or standard OIDC structure. A valid `externalIssuer/externalSubject` pair is a technical prerequisite, yet the account still requires governed sponsorship, permissions, and time limits.

## 8. Governing Claim-to-Role Mapping and Effective Permissions

An external IdP may authenticate its users reliably, yet **holds no inherent authority to assign their roles inside your internal systems**. When mapping claims to roles, distinguish:

- **Identity claims:** subject, issuer, and verified identifiers for account linking.
- **Organizational attributes:** groups, departments, or titles within the issuing IdP's domain; informative, yet not necessarily aligned with internal policy.
- **Authorization decisions:** permissions granted on specific resources by owners, RBAC/ABAC, SoD, and lifecycle status.

| Mapping rule | Risk | Alternative |
|---|---|---|
| Partner `groups=admin` → internal `global-admin` | Group names mean different things across organizations | Ban direct mapping to sensitive roles; require independent scoped approval |
| Email domain `partner.example` → read all projects | Email domain does not prove assignment to every project | Link accounts and sponsors; authorize per resource/project |
| First-time login → auto-grant data export | JIT provisioning becomes uncontrolled JIT authorization | Create minimal-privilege accounts; require separate entitlement approval |
| Missing group claim → default to `admin` to avoid errors | Fail-open | Deny sensitive rights, log, and route to an owner |
| Internal roles rely only on stale tokens | Roles stay unchanged after Mover/Leaver | Re-evaluate policies/TTL and revoke sessions per target capability |
| Ignoring group nesting/role inheritance | Indirect privileges hidden from reviews | Reconcile **effective permissions** in target applications |

On critical resources, prefer **default deny**, minimal baseline roles, and separately owned, time-bound entitlements; require JIT/PAM/PIM and SoD checks for high privileges. Never let *self-asserted* or non-authoritative claims authorize production access.

## 9. Federation Is Not Provisioning; SCIM Is Not Session Revocation

When someone logs in via SSO for the first time, an application may perform **JIT local account creation**, yet account creation is **not** proof of approved permissions, nor does it guarantee the account disappears when the person leaves.

Mechanisms to keep distinct:

| Mechanism | Scope | What to verify |
|---|---|---|
| **SAML/OIDC SSO** | Verifies login via trusted IdP | App sessions, blocking new logins, trust state |
| **JIT user provisioning** | Creates accounts on valid login | Account owner, baseline roles, local rights, cleanup |
| **SCIM** | Creates/updates/disables supported users and groups | `active` flag, group mappings, connector errors, direct grants |
| **RBAC/ABAC** | Determines permitted actions and resources | Claim source, attribute freshness, effective permissions |
| **Session/token management** | Terminates previously issued tokens or sessions | TTLs, refresh tokens, platform-supported logout/revocation |
| **IGA/access review** | Decides ongoing need and approvals | Reviewers, rationale, removal reconciliation |

In SCIM 2.0, `active=false` is commonly sent to deactivate users on supported targets. However, **some applications retain local sessions, API tokens, or standalone rights** until handled via separate APIs/connectors. Audits must separate command sent, API response, and actual permission revocation.

When ending a partner relationship, actions may include **disabling local accounts, revoking entitlements, suspending or closing the trust, handling sessions/tokens, and verifying at targets**. Closing a trust blocks **new SSO logins** without guaranteeing existing sessions immediately die.

## 10. B2B Partner Federation: Sponsors and Contract Bounds

For guests, contractors, and partner users, the partner IdP knows whether they are active at the external organization, yet **does not necessarily know** when access to your systems must end. Receiving organizations therefore need internal governance sources: sponsors, contracts, projects, and data owners.

A governed B2B record should specify:

- Which partner/tenant/issuer is trusted for which specific application.
- Active internal sponsor, business owner, and backup.
- Approved user or group list—not merely an email domain.
- Permitted resources and entitlements, scoped by project/unit.
- Start date, end date, renewal rules, and review cadence.
- Notification processes for partner staff changes, offboarding, and revocation.
- Runbook to sever trust/access if the partner is compromised, contracts end, or IdPs change.
- Agreed MFA and authentication assurance requirements; verification methods rather than blind trust.

"Trust the entire partner company" fits only when risk, purpose, and permission boundaries genuinely permit it; **never assume** everyone able to log into a partner IdP is authorized in your receiving system.

### 10.1. Sponsor Departure or Role Change

If an internal sponsor hits **Mover/Leaver**, review all guest accounts they sponsored, assign a new authorized sponsor, or revoke access per policy. Locking the sponsor's internal IdP account does not touch partner users directly; ownership and lifecycle must be connected via workflow.

## 11. Workload Identity Federation: Trust Can Fail Even Without Passwords

Humans are not the only federation users. A CI workflow can fetch an OIDC token from its build platform and exchange it for **short-lived cloud credentials**, avoiding static cloud access keys in repositories. This is the preferred design where supported, yet **overly broad trust policies** can let unauthorized workloads claim production privileges.

Anti-pattern examples:

- Trusting any repository/project in an organization without restricting branch or environment.
- Checking only issuer while ignoring audience or allowed subjects.
- Allowing workflows triggered by untrusted pull requests to assume production deploy roles.
- Granting cloud-wide `owner` instead of single-service deploy rights.
- Leaving trusts ownerless and unrevoked after repositories, branches, projects, or environments retire.
- Issuing short-lived tokens while leaving **token-exchange eligibility** unreviewed indefinitely.

The illustrative policy below states **control intent**, not copy-paste syntax for AWS, Azure, GCP, or CI providers:

```yaml
workloadFederationTrust:
  trustId: "trust:payments-deploy-prod"
  trustedIssuer: "https://ci.example/oidc"
  requiredAudience: "cloud-token-exchange"
  allowedSubject:
    repository: "team/payments-api"
    environment: "production"
    ref: "refs/heads/main"
    workflow: "deploy.yml"
  targetRole: "role:payments-deployer"
  allowedResources:
    - "production/payments-api"
  credentialMaxDurationMinutes: 30
  businessOwnerId: "team:payments"
  technicalOwnerId: "team:platform"
  reviewDueAt: "2027-01-01T00:00:00Z"
```

In real platforms, verify **how the issuer formats the `sub` claim and custom claims**. Some platforms do not pack repository, branch, and environment into one claim; never assume illustrative policies apply verbatim. If subject patterns support wildcards, never allow unbounded wildcards for production roles.

### 11.1. Constrain Both Trust and Post-Exchange Role

Two independent control layers:

1. **Who may exchange tokens?** Issuer, audience, subject, workload environment, repository/ref rules, and execution source.
2. **What may they do afterward?** Least-privilege role actions on specific resources, environment scope, and TTL.

A 15-minute token **does not sufficiently cut risk** if attackers can endlessly mint fresh tokens from an uncontrolled workflow, or if the target role administers the entire tenant. Govern both issuance trust and effective role scope together.

### 11.2. Service Accounts Require Dedicated Lifecycles

Workloads lack direct HR managers. Bind trusts to workloads, business/technical owners, and resources; when creators depart, **hand over ownership** and revoke personal rights without blindly breaking live production identities. When pipelines close or repositories retire, revoke trusts, roles, and credentials and verify no valid consumers remain.

## 12. Trust Registry Model: Documenting Who Trusts Whom, Why, and Until When

Instead of scattering federation configs across consoles, maintain a trust catalog with governance metadata:

| Field | Meaning and checks |
|---|---|
| `trustId` / `trustType` | SAML SP, OIDC RP, B2B, workload federation |
| `issuer` / `tenantId` | Exact issuer and organizational boundary |
| `audience` / `relyingPartyId` | Receiving application/resource |
| `metadataSource` / `jwksUri` | Approved metadata/key source over secure channels |
| `allowedSubjectRules` | Permitted identities, groups, or workloads within explicit scope |
| `claimMappingPolicyVersion` | Versioned claim-to-role mapping rules |
| `businessOwnerId` / `technicalOwnerId` | Accountable parties for business need and operations |
| `sponsorId` / `contractId` | B2B relationship and business basis (where applicable) |
| `validFrom` / `reviewDueAt` / `validUntil` | Validity start, review schedule, partnership expiration |
| `status` | ACTIVE, SUSPENDED, RETIRING, REVOKED... |
| `approvalId` / `lastVerifiedAt` | Approval reference and trust verification evidence |
| `revocationRunbookId` | Steps to retire trust and clean local accounts/sessions/tokens |

**Never store verbatim private keys, access tokens, or client secrets in the registry.** If secrets are involved, store only version IDs or secrets-manager references and audit vault access.

`validUntil` is a strong control for project-bound B2B trusts, provided technical enforcement actually disables expired trusts; storing a date in a database without a revocation job will not block SSO.

## 13. Joiner–Mover–Leaver Must Span Both Identity Domains

### 13.1. Joiner: Link the Right Person and Grant Minimal Access

When an external person begins collaborating, the receiving system must record:

1. Authentication source and **approved issuer/tenant**.
2. Stable subject identifier linked to the local account/guest identity.
3. Internal sponsor and resource owner confirming need.
4. Entitlements, resource scope, groups/roles, and expiration date.
5. Authentication rules such as MFA, device posture, or required assurance level.
6. Audit and deprovisioning triggers when access expires.

If JIT account creation is enabled, create **minimal-privilege accounts only**. Never auto-grant privileged roles, data export rights, or global admin from a partner-controlled claim. First-time login satisfies identity creation, **not access authorization**.

### 13.2. Mover: Role Changes on Either Side Require Review

Someone may switch projects at the partner or change duties inside your organization. Every relevant change must feed the lifecycle:

- Re-evaluate roles/entitlements against the new purpose.
- Revoke old project/group permissions, including direct SaaS grants.
- Review claim mappings if the partner IdP alters group structures.
- Verify JIT/SCIM state and permissions inherited via nested groups.
- Check SoD conflicts from combined old and new rights.
- Transfer sponsor/owner if the previous accountable person no longer fits.

**Issuer group edits do not guarantee the receiver removes every entitlement.** When target roles were assigned directly or cached in tokens/sessions, orchestrate revocation and reconcile effective access.

### 13.3. Leaver: Partner Departures and Contract Ends Are Both Revocation Triggers

Two transitions are commonly missed:

- **An individual leaves the partner:** their IdP may disable the account, yet the receiver must still revoke local entitlements and standalone sessions/tokens per policy—even before receiving partner HR events.
- **The entire partnership ends:** even if partner accounts remain active in their IdP, access to your systems must stop. Close or restrict the trust, revoke guest accounts/roles, and verify all entry paths.

**Closing trust ≠ deprovisioning all permissions.** Users may hold local accounts, personal tokens, API rights, active sessions, or workload credentials outside new SSO flows. Reconcile target systems rather than merely deleting an issuer link in a console.

### 13.4. Rehires, Provider Switches, or Tenant Migrations

A returning user may receive a new subject. Never auto-link by old email and restore historical entitlements. When a partner migrates IdPs/tenants, run a governed migration verifying old–new mappings and current permissions; this is an approved **trust change**, not merely swapping an issuer URL until login works.

## 14. Federation Lifecycle Control and Audit Flow

```mermaid
sequenceDiagram
    participant S as HR / sponsor / contract
    participant G as IGA / trust registry
    participant I as IdP / token issuer
    participant A as RP / SP application
    participant P as Policy engine
    participant R as Deprovision / reconciliation
    S->>G: Joiner/Mover/Leaver or partnership change
    G->>G: Check owner, trust, subject, and access limits
    I-->>A: SAML assertion / OIDC token
    A->>A: Validate issuer, signature, audience, time, context
    A->>G: Resolve identity link and lifecycle state
    G-->>A: Internal subject + allowed entitlements
    A->>P: Evaluate RBAC/ABAC/SoD and scope
    P-->>A: Allow / deny + policy version
    A->>A: Create session if permitted
    Note over S,R: Mover / Leaver / contract expiration
    S->>G: Request update / revocation
    G->>R: Deactivate, revoke, review trust
    R->>A: Remove entitlements, handle sessions/tokens
    A-->>R: Actual state
    R->>G: Effective evidence / exceptions
```

In production, not every app calls IGA on **every login**. The diagram expresses **controls that must be connected via data or policy**, without mandating a specific synchronous architecture. Applications may cache appropriately, provided policy defines data freshness, TTLs, invalidation, and residual risks.

### Trust Relationship Lifecycle States

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Reviewed: Verify issuer, owner, scope, policy
    Reviewed --> Active: Approved and tested
    Active --> ReviewRequired: Due date or IdP/claim/owner change
    ReviewRequired --> Active: Re-approved and tested
    ReviewRequired --> Suspended: Failed controls
    Active --> Suspended: Incident or urgent termination
    Suspended --> Active: Authorized restoration
    Active --> Retiring: Project end / replacement
    Suspended --> Retiring: Termination decision
    Retiring --> Revoked: Close trust + revoke + reconcile
    Revoked --> [*]
```

This state machine is illustrative. **Retiring** must clean up local accounts, entitlements, and sessions; **Revoked** should be confirmed only after verification within design scope. Where targets remain uncheckable, record owned exceptions with deadlines instead of falsely marking completion.

## 15. Tokens, Sessions, and Lifetimes: No Default "Global Logout"

After successful SAML/OIDC login, **RPs/SPs usually maintain their own sessions**. Disabling a user at the IdP or stopping new token acceptance does not automatically kill existing sessions. In some architectures, self-contained JWT access tokens stay accepted by APIs until expiry unless extra revocation checks run.

For federation, explicitly design controls for:

| Object | What to control |
|---|---|
| SAML assertion / OIDC ID token | Issuer, signature, audience, timestamps, nonce/request binding, appropriate replay protection |
| RP/SP local session | TTL, idle timeout, supported logout/session revocation, re-authentication rules |
| OAuth access token | API audience, scope, expiry, signature/introspection/revocation by token type |
| Refresh token | Issuance rules, rotation/revocation, client binding, lifetime |
| Local API key / PAT | Whether mintable outside SSO; owner, scope, TTL, revocation path |
| Privileged/JIT session | Activation TTL, PAM/PIM, SoD, command audits, target teardown |
| Trust credentials/metadata | Certificate updates/revocation, key rollover, blocking untrusted issuers |

Never assume every system supports SAML Single Logout or OpenID logout with equal reliability. Test **actual capabilities of IdPs, applications, and APIs**, especially for high-risk revocations. Shorter session TTLs, resource-side authorization re-checks, or dedicated invalidation may be required.

### 15.1. Token Replay and Audience Confusion

A properly signed token accepted by the **wrong application or context** remains a serious flaw. An API must confirm tokens were issued **for that specific API**, by the right issuer under policy—never accepting any decodable JWT or verifying signatures using arbitrary keys embedded in token headers.

For login flows, prevent Session A's callback from accepting Session B's response by enforcing `state`/`nonce`/`InResponseTo` per protocol and deployment. Cookie protection, CSRF defenses, and strict redirect URI validation are also mandatory RP/SP controls.

## 16. Auditing Federation: Trace Trust, Subject, and Access Decisions

Audits should connect **external issuer/subject → local identity → resource/entitlement → authorization policy → session → outcome**. A `LOGIN_SUCCESS` event lacking `trustId` or `issuer` cannot prove which approved trust admitted the user.

**Illustrative internal** event example, not a standard SAML/OIDC schema:

```json
{
  "eventType": "FEDERATED_ACCESS_DECISION",
  "eventId": "fed-evt-1208",
  "occurredAt": "2026-11-10T09:15:00Z",
  "correlationId": "login-flow-5302",
  "trustId": "trust:partner-a-crm",
  "protocol": "OIDC",
  "externalIssuer": "https://idp.partner.example/tenant-a",
  "externalSubject": "partner-user-841",
  "localSubjectId": "guest:crm-2491",
  "relyingPartyId": "customer-portal-client",
  "resourceId": "customer-crm",
  "requestedEntitlement": "customer-read",
  "decision": "ALLOW",
  "policyVersion": "partner-access-v7",
  "sponsorId": "person:internal-owner-12",
  "decisionReason": "SPONSOR_AND_PROJECT_ACTIVE",
  "sessionId": "session-ref-902",
  "source": "customer-portal"
}
```

**Never log raw SAML assertions, JWTs, bearer tokens, cookies, or secrets.** If token correlation is required, log only safe identifiers or fingerprints alongside access-controlled metadata. Minimize PII, protect log integrity, govern retention, and alert if audit pipelines stop.

Events to capture:

- Creation, approval, modification, or termination of trusts/metadata/claim mappings.
- Changes to issuers, endpoints, audiences, redirect URIs, JWKS/certs, or policy versions.
- Linking/unlinking federated identities to local subjects.
- Login successes/failures and safe-level validation denial reasons.
- Role/entitlement decisions; JIT or SCIM local account creation.
- Mover/Leaver events, contract expirations, sponsor changes, deprovisioning, and reconciliation.
- Workload token exchanges, role activations, and expirations, without storing real tokens.
- Detected drift or active permissions surviving trust closure.

**Audit evidence must answer**: who was trusted, why they received access, when, on which resource, and whether that access stopped working once the relationship ended.

## 17. Reconciliation: Valid Trusts Can Still Leave Residual Access

Periodic or event-driven reconciliation must combine multiple sources:

1. **Desired:** trust registry, contracts/sponsors, JML, approved roles/entitlements, policy versions.
2. **Actual:** local accounts and SaaS rights, IdP group mappings, direct grants, PIM eligible roles, token/session inventories where targets support them.
3. **Differences:** sponsorless users, inactive accounts holding permissions, expired trusts still ACTIVE, baseless direct grants, workload trusts for deleted repos.
4. **Remediation:** dispatch removals at the true grant source, assign owners, log attempts, and retry errors.
5. **Verify:** re-read effective target permissions; close findings only with proper evidence.

Example:

```text
Trust: trust:partner-a-crm
Contract: EXPIRED
Federated user: guest:crm-2491
Desired entitlements: NONE
Actual CRM entitlements: customer-export
Local session: ACTIVE
Finding: RESIDUAL_ACCESS_AFTER_TRUST_EXPIRY
Owner: crm-data-owner
Required actions: revoke entitlement, invalidate session, close trust
Verification: actual entitlement absent; session no longer usable
```

If a partner source does not emit timely Leaver events, **never claim access revokes instantaneously based solely on their IdP**. Add tight TTLs, periodic sponsor confirmations, contract-aligned expirations, and receiving-app controls to narrow the gap.

## 18. Illustrative SQL to Detect Risky Trusts and Permissions

Assume internal tables `federation_trusts`, `federated_links`, `external_sponsorships`, `target_entitlements`, and `workload_trust_rules`. Queries use PostgreSQL-like syntax and are **not a standard schema** of IdP/SCIM.

### 18.1. Active Trusts Overdue for Review or Past Expiration

```sql
SELECT trust_id, issuer, relying_party_id,
       business_owner_id, review_due_at, valid_until
FROM federation_trusts
WHERE status = 'ACTIVE'
  AND (
    business_owner_id IS NULL
    OR review_due_at < CURRENT_TIMESTAMP
    OR (valid_until IS NOT NULL AND valid_until < CURRENT_TIMESTAMP)
  );
```

An overdue review does not prove compromise, yet signals a need to **verify ownership and block baseless extensions**. Resolve active owners rather than checking only non-null fields.

### 18.2. Guests Retaining Rights Despite Invalid Sponsor or Contract

```sql
SELECT l.local_subject_id, l.trust_id, s.sponsor_id,
       s.contract_status, e.resource_id, e.entitlement_id
FROM federated_links l
JOIN external_sponsorships s
  ON s.local_subject_id = l.local_subject_id
JOIN target_entitlements e
  ON e.subject_id = l.local_subject_id
WHERE e.actual_state = 'ACTIVE'
  AND (
    s.contract_status <> 'ACTIVE'
    OR s.sponsor_status <> 'ACTIVE'
  );
```

This is an **investigation list**. A partner may hold multiple contracts and sponsors; production queries must tie **each entitlement to its exact project/contract** to avoid revoking valid rights under another active relationship.

### 18.3. High-Privilege Claim Mappings Without Explicit Approval

```sql
SELECT trust_id, source_claim, source_value,
       target_role, approval_id
FROM federation_role_mappings
WHERE target_role_risk = 'HIGH'
  AND status = 'ACTIVE'
  AND approval_id IS NULL;
```

A missing approval ID could reside in another system; verify policy basis and authority before concluding non-compliance. For admin roles, also check self-approval, SoD, and JIT bounds.

### 18.4. Workload Trusts With Over-Broad Subject Scope

```sql
SELECT trust_id, issuer, subject_pattern, audience,
       target_role, last_reviewed_at
FROM workload_trust_rules
WHERE status = 'ACTIVE'
  AND (
    subject_pattern IN ('*', 'repo:*', 'project:*')
    OR audience IS NULL
    OR target_role_risk = 'HIGH'
  );
```

This depends on how policy expressions are stored. A wildcard may be valid alongside other constraining claims, so never flag every match blindly. Evaluate **the full trust expression and target role scope**, not one column in isolation.

### 18.5. Revoked Trusts Where Local Accounts Still Hold Access

```sql
SELECT t.trust_id, l.local_subject_id,
       e.resource_id, e.entitlement_id, e.actual_state
FROM federation_trusts t
JOIN federated_links l ON l.trust_id = t.trust_id
JOIN target_entitlements e
  ON e.subject_id = l.local_subject_id
WHERE t.status = 'REVOKED'
  AND e.actual_state = 'ACTIVE';
```

This is a key signal for **residual access after trust termination**. Check whether access was re-approved under another trust, and whether standalone sessions/tokens remain accepted.

## 19. Responding to Suspected Misconfigured or Abused Federation

When encountering unknown issuers, mismatched audiences, abnormal account mappings, or unauthorized workload roles:

1. **Scope the trust:** identify ID, issuer, RP/SP, tenant, metadata/keys, claim-to-role policies, and impacted identities/resources.
2. **Validate evidence:** examine RP/SP, IdP, and API logs plus permission queries, separating denied logins from permitted sessions.
3. **Stop new access issuance:** suspend impacted trusts/role mappings or block token exchange under authorized procedures while coordinating with owners to protect vital services.
4. **Invalidate residual access:** revoke local entitlements, sessions, tokens, credentials, and JIT/PAM access per platform capabilities.
5. **Investigate abuse:** trace subjects, timestamps, IP/device context if available, roles, data actions, newly minted tokens/roles, and configuration edits.
6. **Restore trust safely:** fix issuer/audience/subject mappings, permission policies, and keys/metadata; run negative tests before re-enabling.
7. **Hand over and prevent:** add owners, review deadlines, drift alerts, approval evidence, JML links, and revocation drills.

Do not **disable all organizational federation** over one narrow trust flaw if doing so destroys recovery paths or critical services. Tailor containment to risk and architecture. Conversely, never leave an abused trust active out of fear of config updates: follow incident procedures and compensating controls.

### 19.1. Note on Compromised Signing Keys/Metadata

Compromising an IdP/issuer signing key can affect multiple RPs or APIs. Coordinate with the issuer owner, scope previously issued tokens/assertions, execute key rollover/revocation per runbook, restrict impacted token endpoints, and verify targets updated trust configs. **Swapping a certificate in the IdP does not ensure every RP immediately rejects old tokens/assertions** if stale trusts or active sessions persist.

## 20. Process to Build Controlled Federation

### Phase 1 — Inventory and Classify Trusts

Catalog SAML/OIDC apps, tenants, issuers, B2B partners, workload/CI trusts, owners, metadata sources, role mappings, expirations, and target scopes. Separate **human SSO trusts** from **workload token-exchange trusts**.

### Phase 2 — Standardize Approval Policies

Define who can create/edit trusts, business/risk owners, entitlement rules, SoD controls, and exception paths. Changes to issuers, audiences, redirect URIs, claim mappings, and key sources must be governed as security changes with impact assessments.

### Phase 3 — Harden Protocol Verification and Identity Mapping

Use vetted SAML/OIDC libraries and strict settings: issuer, signature, audience, timestamps, response binding, flow-appropriate state/nonce/PKCE, and exact redirect URIs. Map stable trust-scoped subjects; ban auto-merging internal accounts by email alone.

### Phase 4 — Decouple Authentication From Authorization

Design minimal baseline roles, owned claim mappings, authoritative RBAC/ABAC, and approved/JIT privileges. Reconcile effective target permissions including direct grants and nested groups. For workloads, constrain both trust expressions **and** target roles.

### Phase 5 — Connect Lifecycles and Deprovisioning

Bind HR JML, sponsors, contracts, project ends, and workload lifecycles to local accounts, SCIM, sessions/tokens, and trust statuses. Never wait for review cycles to revoke Leavers or expired relationships.

### Phase 6 — Audit, Reconcile, and Alert

Log trust/subject/policy/login/grant/revoke events, protect logs, reconcile expected vs. actual state, and address out-of-band edits. Track overdue trusts, inactive owners, sponsorless partner accounts, workload wildcard trusts, and post-Leaver sessions.

### Phase 7 — Drill Trust Retirement and Recovery

Test contract endings, issuer disabling, certificate rollovers, tenant migrations, Mover/Leaver, and archived CI repos. Verify sequence of steps, dependencies, actual-permission checks, approved rollbacks, and completion evidence.

## 21. Acceptance Testing and Negative Tests

Federation testing must cover both **valid flows and expected denials**, not just "SSO login success":

| Scenario | Expected result |
|---|---|
| Assertion/token from approved issuer, right client, valid user | Authenticates if other conditions pass |
| Token from untrusted issuer/tenant | Denied; no local account auto-created |
| Token audience mismatches RP/API | Denied despite valid signature |
| Expired or not-yet-valid assertion/token | Denied per tight clock-skew policy |
| OIDC callback with bad state/nonce or bad PKCE exchange | Denied per applicable flow |
| SAML response with wrong recipient/request binding or signature | Denied; unverified attributes ignored |
| Email claim matches internal admin, yet external subject differs | Never auto-merged or granted admin rights |
| Partner `admins` group appears in token | Never auto-mapped to internal global admin |
| Valid SSO user lacking sponsor/entitlement | Denied access to sensitive data |
| SCIM deactivation on Leaver | Local account/rights updated and reconciled |
| Trust closed while local sessions remain active | Sessions/tokens handled per policy, not assumed gone |
| Partner or internal owner Mover/Leaver | Access and sponsorship reviewed, handed over, or revoked |
| CI token from disallowed branch or repo | Denied production target role |
| Valid CI token calling out-of-scope resource | Denied by target RBAC/ABAC |
| Valid certificate/JWKS rotation | Cutover never disables signature checks; bad tokens still fail |
| Expired trust or closed contract | Trust and related access handled with outcome evidence |
| Connector fails or target lacks session revocation | Surfaces owned exception, never false completion |
| User holds access via two separate trusts | Correct source revoked and remaining effective access checked |

Test using **test identities, assertions, and credentials in authorized environments**. Never paste real tokens into issues/logs or test using real people's accounts. For legacy apps lacking APIs, document verification limits and compensating controls.

## 22. Design and Operations Checklist

- [ ] Every trust has business/technical owners, target app, purpose, and approval basis.
- [ ] Exact issuer/tenant configured; metadata, certificates/JWKS, and rotation governed.
- [ ] SAML checks signature, issuer, audience, recipient/response binding, and time per profile.
- [ ] OIDC/OAuth checks issuer, audience, signature, time, state/nonce/PKCE per flow; separates ID and access tokens.
- [ ] Identity mapping never relies on email alone; tracks subject/issuer changes and linking workflows.
- [ ] Claim-to-role mappings approved; default deny for sensitive rights; SoD and scope checked.
- [ ] JIT account creation never auto-grants high privileges.
- [ ] Partner users have active internal sponsors, contract/project bounds, and reviews.
- [ ] Mover/Leaver triggers entitlement, account, session/token revocation and verification.
- [ ] Workload trusts bound issuer/audience/subject, repo/env, and target role with owners.
- [ ] API/connector/SCIM responses logged without equating them to verified revocation.
- [ ] Audits tie trust, subject, policy, resource, approval, correlation ID, and outcome.
- [ ] Actual-permission reconciliation catches drift and non-SSO local accounts.
- [ ] Incident controls cover suspending/closing trusts, key rollover, and recovery tests.
- [ ] Logs exclude raw assertions, bearer tokens, private keys, and excess personal data.

## 23. KPIs to Detect Over-Broad Federation

| Metric | Meaning |
|---|---|
| **Trust inventory coverage** | % of federated apps/workloads registered with owners and policies |
| **Overbroad trust count** | Trusts with wide issuer/subject/audience or unapproved high-risk role mappings |
| **Expired trust still active** | Expired partnerships/reviews still permitting logins or token exchanges |
| **External identity without sponsor** | Guests/contractors holding rights with inactive or unknown sponsors |
| **Residual access after trust termination** | Local entitlements, sessions, or tokens still usable after trust ends |
| **Federation revocation latency** | Time from Leaver/contract-end until target effective access ends |
| **Federation audit completeness** | % of login/access decisions recording trust, subject, policy, target, and outcome |
| **High-risk claim mapping** | External claims mapped to sensitive internal rights needing approval and review |
| **Workload federation least-privilege coverage** | % of workloads constraining both subject and scoped target role |
| **Failed validation anomaly** | Unusual spikes in issuer/audience/signature/nonce/replay failures |

Interpret metrics by inventory coverage and platform logging support. Expanding detection often raises recorded misconfigurations without actual posture worsening. What matters is **reducing permissions truly obtainable and usable by out-of-scope actors**.

## 24. Self-Assessment Scenarios

**Scenario A.** An app receives a validly signed JWT from a partner IdP, yet `aud` targets a different application. Should login proceed because the signature matches?

**No.** Verify issuer and audience match the receiving RP/API, alongside protocol context, timestamps, and subject. A valid signature is only one requirement.

**Scenario B.** A SAML IdP emits `groups=admins` for its staff. The receiving app maps it to `GlobalAdmin`. What is the conceptual flaw?

**Confusing partner authentication/attributes with internal authorization authority.** Sensitive roles require receiving-side policy, approvals, narrow scope, SoD, and privilege controls.

**Scenario C.** After deleting a partner federation config, local sessions and PATs for former partner users remain in the app. Can the deprovisioning ticket close cleanly?

**No.** Closing trust usually stops only new logins/token exchanges; entitlements, sessions, PATs, and effective target permissions must be checked.

**Scenario D.** A company links guest accounts by email; a partner changes tenants and reuses an email address. Can the new identity auto-link to the old account?

**Not by default.** Verify subject, new issuer, account linking relationship, sponsor, and approved permissions; never inherit roles via email collision.

**Scenario E.** Production deploy CI uses a 10-minute OIDC token, yet the target role has tenant-wide owner rights and the trust allows any branch. Is it safe thanks to short token life?

**No.** Restrict both **who may request tokens** (issuer/audience/subject, repo/branch/environment) and **what tokens may do** (least-privilege target role).

**Scenario F.** An internal sponsor leaves the company while the partner IdP still validly authenticates the guest. What must IAM do?

**Review/hand over sponsorship and entitlements.** Without a valid sponsor or business basis, revoke or manage as a governed exception; never treat partner login status as permission to continue access.

**Scenario G.** An app enables SCIM, receives `active=false`, and returns HTTP 200; a browser session still accesses the CRM. What should be concluded?

**Revocation is not proven effective.** Check SCIM target semantics, session/token revocation, and actual permissions.

**Scenario H.** Ops fixes a SAML signing error by disabling signature checks until a new certificate is imported. Is this acceptable?

**No.** Turning off signature validation destroys assertion trust. Manage certificate rollovers and safe recovery; emergencies must follow controlled exceptions without accepting unverified assertions.

**Scenario I.** A user holds access via Trust A and Trust B. Contract A ends, role removal from A completes, yet the user keeps access via B. Is this always a bug?

**Not automatically.** Verify whether Trust B has valid need and approval. Processes must explain **effective permission paths** rather than assuming removing one group revokes everything.

## Conclusion

**Uncontrolled federation is an IAM anti-pattern because trust boundaries between systems can widen into access for the wrong subjects, wrong resources, or past valid lifetimes.** Good design does not stop at "SSO works": it validates **issuer, signature, audience, subject, and session context**, maps identities cleanly, governs **claim-to-role mappings**, enforces **RBAC/ABAC and least privilege**, and manages lifecycles across owners, sponsors, trusts, local accounts, sessions, and workloads. Connecting those controls to **Joiner–Mover–Leaver, IdP, SSO, SCIM, auditing, and effective-permission reconciliation** lets organizations eliminate residual access when staff change roles, depart, or end partnerships—without trading control for federation convenience.
