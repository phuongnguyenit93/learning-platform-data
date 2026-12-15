# Federated Identity

## 1. What Is Federated Identity?

**Federated identity** is a model in which one system **trusts identity authentication outcomes provided by another system**, based on a pre-established trust relationship. This allows users to access applications in a different organization or administrative domain without that application directly verifying the user's password.

Example: a contractor holds an account at a partner company, but needs to use the enterprise's collaboration portal. Rather than creating an extra password on the portal, the enterprise configures the portal to trust the partner's **Identity Provider (IdP)**. When the contractor signs in, the partner's IdP authenticates the person and sends suitable authentication proof so the portal can decide whether to allow sign-in.

Within **Identity and Access Management (IAM)** identity lifecycle management, federation solves one specific question: **"Who can the receiving system trust to authenticate an identity, and how?"** It does not automatically solve account provisioning, authorization, approvals, reviews, or access revocation.

Key benefits:

- **Fewer credentials to manage:** users generally authenticate at their familiar IdP instead of maintaining separate passwords per application.
- **Centralized authentication policies:** the organization owning the IdP can enforce MFA, password policies, device checks, and login risk evaluation in one place.
- **Cross-organization access support:** partners, customers, and contractors can use identities from their home organization once trust relationships are established.
- **Coordination point for Joiner–Mover–Leaver:** identity status changes at the source can trigger login and permission updates across many apps, provided connections and lifecycle workflows are fully implemented.

However, **successful federated login does not mean the user is authorized to use every resource in the application**. Applications must still verify permissions for each business function and data object.

## 2. Components of the Federated Identity Model

| Component | Responsibility | Example |
|---|---|---|
| **Subject / Principal** | Human or entity requesting access | Employee, contractor, application account |
| **Identity Provider (IdP)** | Authenticates identities and issues protocol-compliant proofs or identity assertions | Parent company IdP, partner IdP |
| **Service Provider (SP)** | Application trusting the IdP's authentication outcome; common term in SAML | Contract management portal |
| **Relying Party (RP) / OIDC Client** | Application consuming identity claims issued by an OpenID Provider | Web app signing in via OIDC |
| **OpenID Provider (OP)** | IdP supporting OpenID Connect | Identity server issuing ID tokens |
| **Authoritative identity source** | Stores business data on relationships, statuses, or sponsors | HRIS, contract system, partner directory |
| **Applications and authorization systems** | Map users to local records, enforce roles, policies, and data rights | Reporting app, APIs, document stores |
| **SCIM / provisioning system** | Creates, updates, locks accounts, and syncs supported groups/rights at apps | Account sync service from IAM |

In a federation flow, parties must agree on the **trust relationship**, including which IdP is accepted, which apps may receive login assertions, verification keys/certificates, endpoints, and which identity attributes are transmitted.

```mermaid
flowchart LR
    H["HRIS / HR or partner source"] -->|"Lifecycle events"| I["IAM / IGA"]
    I -->|"Update identity and policies"| P["IdP / OpenID Provider"]
    U["User"] -->|"Request access"| A["App SP / RP"]
    A -->|"Redirect for authentication"| P
    U -->|"Authenticate, MFA"| P
    P -->|"Protocol assertion / token"| A
    I -->|"Provision via SCIM / API"| A
    A -->|"Check internal permissions"| R["Business resources"]
    A -->|"Login events, effective rights"| L["Logs / audit / reconciliation"]
```

This diagram highlights **two separate flows**: federated login between the app and IdP, and account/permission lifecycle synchronization between IAM and the app. An implementation might support only the first flow; if so, alternative controls are needed to revoke accounts and entitlements in the application.

### 2.1. Distinguishing Federation, SSO, Provisioning, and Authorization

| Concept | Question Answered | How Can It Operate? |
|---|---|---|
| **Identity federation** | Which system's authentication outcome does the app trust? | SAML or OIDC trust relationship between IdP and app |
| **SSO — Single Sign-On** | How does a user sign in once to enter multiple apps? | Reusing an IdP login session, often paired with federation |
| **Provisioning / deprovisioning** | Where are accounts, groups, and rights created, updated, and locked? | SCIM, admin APIs, workflows, or manual processing |
| **Authentication (AuthN)** | Has this identity been validly authenticated? | Password, MFA, passkey, IdP policies, and login proof |
| **Authorization (AuthZ)** | Which actions can this identity perform on which resources? | RBAC, ABAC, policy engines, or internal app permissions |

**SSO does not equal federation.** SSO can exist among internal apps within the same trust domain, whereas federation emphasizes exchanging identity proofs across systems with established trust relationships. Conversely, multiple federation connections can share an IdP session to deliver an SSO experience.

**SCIM is not a login protocol.** SCIM is commonly paired with SAML/OIDC to synchronize account lifecycles, groups, or app-supported attributes.

## 3. Common Identity Federation Protocols

Two common mechanisms are **SAML 2.0** and **OpenID Connect (OIDC)**. OAuth 2.0 is closely tied to OIDC, but OAuth 2.0 itself is primarily a **delegated authorization framework**, not an identity authentication protocol equivalent to OIDC.

| Criterion | SAML 2.0 | OpenID Connect (OIDC) |
|---|---|---|
| Identity proof format | XML SAML Assertion inside a SAML Response | ID token; typically JWT per OIDC spec |
| Receiver terminology | Service Provider (SP) | Relying Party (RP) / OIDC Client |
| Issuer | Identity Provider (IdP) | OpenID Provider (OP) |
| Common exchange | Browser redirected, then POSTs SAML Response to SP | Browser redirects; client gets authorization code and exchanges for tokens |
| Trust mechanism | Metadata, entity ID, endpoints, certificates, and signatures | Issuer, client ID, redirect URI, discovery metadata, JWKS, and token signatures |
| Typical context | Enterprise apps, SaaS supporting SAML | Modern web/mobile apps, API-integrated logins |
| Validation priorities | Signatures, assertion conditions, audience, recipient, timestamps, uniqueness | Issuer, audience, signatures, expiry, state, nonce, PKCE |

Never judge "SAML is old so it's insecure" or "OIDC uses JWT so it's always secure." **Security depends on implementation, configuration, and validation of received data.**

### 3.1. SAML 2.0: SP Trusts Assertions from the IdP

A typical **SP-initiated SAML SSO** flow:

1. The user accesses a protected resource on the SP.
2. The SP generates an authentication request (*AuthnRequest*) and redirects the browser to the SAML IdP.
3. The IdP authenticates the user, potentially requiring MFA per policy.
4. The IdP issues a **SAML Response** containing an identity assertion and relevant attributes; the browser posts the response to the SP's **Assertion Consumer Service (ACS)**.
5. The SP validates the signature against trusted config, issuer, audience, recipient destination, request binding, validity window, and conditions.
6. The SP maps the federated identity to its local account, checks permissions, and creates an application session.

SAML supports multiple bindings/profiles. Fields like **InResponseTo** and replay defenses must be validated matching the specific flow; never skip checks simply because a response has a valid signature.

Fields to identify:

- **Issuer:** system issuing the proof; must match the trusted IdP.
- **Audience:** application or entity the assertion is intended for; reject assertions issued for another SP.
- **NameID / user attributes:** data used for identity mapping; prefer stable values agreed upon by both sides.
- **Conditions:** time bounds and conditions governing assertion usage.
- **Signature / certificate:** proof of integrity and provenance; verify over the exact data elements the application actually consumes.

### 3.2. OpenID Connect: RP Verifies the ID Token

A typical **OIDC Authorization Code Flow** with PKCE:

1. The RP initiates login, generating appropriate **state**, **nonce**, and a **PKCE code verifier/challenge** pair.
2. The browser is redirected to the OpenID Provider's authorization endpoint.
3. The user signs in at the OP; the OP enforces MFA or corresponding auth policies.
4. The OP redirects the browser back to the registered redirect URI with an **authorization code** and state.
5. The RP checks state, then exchanges the authorization code for tokens via the token endpoint using PKCE and client authentication appropriate for the app type.
6. The RP validates the **ID token**: signature (if signed), issuer, audience, expiration, nonce, and protocol-specific requirements.
7. The RP maps the stable identifier pair to a local account, applies access policies, and creates an application session.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant RP as RP Application
    participant OP as OpenID Provider
    B->>RP: Access application
    RP-->>B: Redirect with state, nonce, PKCE challenge
    B->>OP: Sign-in request
    OP->>B: Authenticate and MFA if needed
    OP-->>B: Redirect back to RP with authorization code
    B->>RP: Send code and state
    RP->>OP: Exchange code with code verifier
    OP-->>RP: ID token and related tokens
    RP->>RP: Verify token, link account, check permissions
    RP-->>B: Establish application session
```

In OIDC:

- **ID token** is issued so the client can verify authentication event details and identity; the client must check exact **issuer** and **audience**.
- **Access token** is used to call resources/APIs per granted scopes; APIs must verify and interpret tokens according to the agreement between the authorization server and API.
- **Refresh token**, if issued, obtains new tokens per policy. Revoking a refresh token or IdP session **does not automatically invalidate all already issued access tokens**.
- **Scopes** like `openid`, `profile`, and `email` govern protocol info requests; they do not inherently grant read/write permissions to business data in the application.
- **Claims** are issued attributes such as `sub`, `iss`, `email`, or groups, depending on configuration and sharing permissions.

Illustrative example of a **decoded payload** of an ID token (not a valid signed token):

```json
{
  "iss": "https://idp.example.org",
  "sub": "member-7f29",
  "aud": "collaboration-portal",
  "iat": 1795400000,
  "exp": 1795400300,
  "email": "analyst@example.org",
  "email_verified": true
}
```

Timestamps in this example are illustrative only. In real systems, **never accept a payload merely because it decodes**. Applications must validate tokens per configuration and protocol—especially signature, issuer, audience, and expiration—otherwise anyone could forge arbitrary JSON strings.

## 4. Establishing and Operating Trust Relationships

A federated identity connection is a **bounded trust relationship**, not blanket trust in every external account or claim.

### 4.1. Parameters Requiring Alignment

| Configuration Group | Details to Manage | Risk If Misconfigured |
|---|---|---|
| IdP identifier | SAML entity ID or OIDC issuer | Trusting the wrong issuer |
| App identifier | SAML SP entity ID/audience or OIDC client ID | Accepting proofs meant for another app |
| Endpoints | SAML ACS, SSO URL; OIDC authorization/token endpoints and redirect URIs | Tokens/responses sent to wrong targets |
| Keys and certificates | SAML signing certs, OIDC JWKS keys; rotation procedures | Signature verification failures or accepting invalid keys |
| User mapping | Stable identifiers, tenants, attributes, account-linking rules | Account mismatch, privilege takeover |
| Security policies | MFA, auth assurance levels, session duration, logout | Weak sign-in or overly persistent sessions |
| Permissions and lifecycle | Groups, roles, provisioning, deprovisioning, revocation SLAs | Departed individuals retain access |
| Monitoring | Login logs, token errors, provisioning failures, config changes | Difficulty detecting incidents and reconciling |

For OIDC, applications should use **discovery metadata from the trusted issuer** to obtain endpoints and verification keys while supporting key rotation. For SAML, manage **IdP/SP metadata** and signing certificates, including overlap windows during certificate rotation.

If an application supports multiple IdPs, select the appropriate IdP using **controlled configuration rules**. Never trust an issuer simply because a user-entered URL or email string appears valid.

### 4.2. Who Owns the Identity?

In a federation model between two organizations, separate:

- **Source organization:** accountable for verifying the real person, employee/partner status, and login policies at their IdP.
- **Resource-providing organization:** accountable for deciding whether that person may access its systems, at what permission level, and for how long.
- **Internal sponsor:** often required for partners or contractors, accountable for confirming need and termination timing.

An external IdP can confirm "this is authenticated account `sub=partner-123`," but **cannot unilaterally decide** whether that person may view payroll, edit contracts, or export sensitive data of the host organization.

## 5. Identity Mapping: Avoiding Account Collisions

After authentication, applications typically link an **external identity** to a **local account** to store permissions, data, and activity history. Security flaws easily emerge here if mapping keys are unstable or fail to distinguish issuers.

### 5.1. Use Stable Identifiers Bound to the Issuer

For OIDC, the **`(iss, sub)`** pair is the right identifier for mapping a federated account. Never assume a `sub` value is globally unique across all issuers. For SAML, choose NameID or a stable identifying attribute per configuration agreement and combine it with the corresponding IdP identifier.

Illustrative data model example:

```text
FederatedIdentityLink
  issuer:        "https://idp.partner-a.example"
  external_id:   "user-4821"
  local_user_id: "local-user-906"
  tenant_id:     "partner-a"
  status:        "ACTIVE"
  linked_at:     "2026-11-20T09:00:00Z"
```

**Never use email as the sole linking key**. Emails can change, be recycled, or arrive unverified. Auto-linking an existing internal account simply because an external IdP returns a matching email address is especially dangerous.

### 5.2. Mapping Principles

1. **Bind issuers to configured tenants or organizations:** establish the exact trust domain before looking up users.
2. **Use identifiers independent of display names:** prefer persistent subject/NameID values or guaranteed-stable external IDs.
3. **Control linking to existing accounts:** when connecting a legacy account to a new IdP, require strong verification/approval instead of auto-linking by email.
4. **Never let arbitrary claims self-grant privileged roles:** group claims from an IdP must pass through allowlisted mappings and trust policies.
5. **Track federated link state:** when changing IdPs, splitting contracts, or ending partnerships, know which links must lock and which may migrate.

One person may have **multiple authentication methods or identity links**, yet rules must prevent two different individuals' identities from merging into a single privileged account.

## 6. Federated Identity in the Joiner–Mover–Leaver Lifecycle

Federation excels when users are managed by another organization. Still, **the party managing the identity and the party managing access rights are usually different entities**.

### 6.1. Joiner — Entering the Access Ecosystem

When a contractor starts a project:

1. Partner management or the sponsor confirms the contract, start date, unit, roles, and project scope.
2. The application accepts only **approved** partner IdPs with valid issuers/certificates/clients/endpoints.
3. The host organization sets up a local account via pre-login provisioning or **Just-in-Time (JIT) account creation** on first login, if policy allows.
4. The account receives only baseline required rights; sensitive access requires resource-owner approval.
5. The system logs external subject, issuer, local account, sponsor, duration, and grant outcomes.

**JIT provisioning** can create a profile on successful federated login, but must enforce eligibility conditions. Never treat "valid authentication at partner IdP" as sufficient for any partner account to auto-create internal users.

### 6.2. Mover — Changing Roles or Organizations

For example, a contractor moves from Project A to Project B:

- The authoritative source updates the project, sponsor, and effective date.
- IAM recalculates rights under **RBAC/ABAC** or triggers approvals, removing Project A document access if no longer needed.
- If groups are passed in assertions or ID tokens, the app must update effective rights while handling **stale sessions/tokens** that may still reflect old groups.
- If the app stores internal roles or groups, sync via SCIM/API or dedicated workflows; claim updates at the IdP **do not automatically update every local record**.
- Overlap permissions during handover require explicit durations and approvers.

A common mistake is only **adding new roles** across transfers. Over time, accounts accumulate obsolete permissions. Mover governance must pair **granting new rights** with **revoking old rights**.

### 6.3. Leaver — Ending Collaboration or Leaving the Organization

When a contract ends or a partner reports an employee departure:

1. Lock or stop accepting the **identity link** per policy; block new login sessions.
2. Disable the local account, revoke groups/roles, direct permissions, and exceptions.
3. Terminate active app sessions and revoke tokens, refresh tokens, API keys, or independent credentials as supported.
4. Disable or deprovision target applications via SCIM/API; handle non-integrated apps via controlled procedures.
5. Reconcile status at every target, preserve evidence, and raise alerts on revocation failures.

**Locking an account at the IdP does not guarantee immediate session termination at SPs/RPs.** Applications may retain local session cookies; issued access tokens may remain valid until expiry; other apps may hold standalone accounts or keys.

If a partner fails to send timely Leaver events, the resource-owning enterprise needs **sponsor expiration, periodic recertification, and proactive revocation** under its own agreements.

### 6.4. Table Mapping Federation to JML

| Event | IdP / Identity Source Side | App / Resource Side | Required Evidence |
|---|---|---|---|
| **Joiner** | Verify identity, valid status, MFA | Create/link local account, grant approved rights | Who sponsored, grant reason, actual rights |
| **Mover** | Update authoritative roles, groups, or attributes | Recompute rights, revoke old rights, handle stale sessions/tokens | Permission diff and revocation confirmation |
| **Leaver** | Lock identity or terminate trust relationship appropriately | Disable account, revoke roles/tokens/sessions, deprovision | Confirmation no invalid access paths remain |
| **Review** | Reconcile identity status and ownership | Verify effective rights, exceptions, and orphan accounts | Keep/revoke decision, timestamp, and approver |

## 7. RBAC/ABAC and Access Permissions in Federated Systems

Applications may receive group, organization, or department claims from an IdP, yet must **translate claims through explicit policies** to compute permissions. Successful sign-in establishes a level of identity assurance, not an authorization decision.

**RBAC** assigns permissions through roles accepted by the app or entitlement governance system. **ABAC** evaluates user, object, and context attributes. Both can combine to minimize residual access.

Illustrative policy pseudocode:

```text
allow(user, "read", document) when
    user.account_status == "ACTIVE"
    and user.sponsor_status == "ACTIVE"
    and user.tenant_id == document.tenant_id
    and user.project_id == document.project_id
    and "project_reader" in user.approved_roles
    and document.classification != "highly_restricted"
```

This is **illustrative pseudocode**. In implementation, apps must specify where each attribute originates, when it updates, and whether it is trustworthy enough for access decisions. For instance:

- `sub` can identify a subject within a trusted issuer.
- `email` is useful for display or contact, not sufficient for sensitive access grants.
- `groups` may be issued by an IdP, but must map only to roles in an approved catalog.
- `tenant_id`, `project_id`, or `sponsor_status` may need to come from internal authoritative governance systems rather than blindly trusting partner-supplied claims.

When a claim changes at the IdP, **stale tokens, permission caches, or app sessions** may not reflect the change yet. Authorization designs must align lifetimes, refresh mechanisms, denial conditions, and emergency updates with risk.

Alongside **least privilege**, roles may be constrained by **Separation of Duties (SoD)**: the person submitting a transaction must not also approve it. Federation does not eliminate SoD requirements.

## 8. Specific Security Risks and Controls

### 8.1. Accepting Authentication Proofs for the Wrong Target

Applications must accept assertions/tokens **only from the exact issuer, for the exact audience, and in the right request context**. Common flaws include skipping audience checks, overly broad redirect URIs, or omitting state/nonce/signature checks.

Controls:

- Verify signatures using keys/certificates of the **configured, trusted issuer**.
- Verify audience, issuer, expiration, access conditions, and request binding.
- Use **state** to protect OIDC redirects, **nonce** where required by protocol, and **PKCE** for appropriate authorization code flows.
- For SAML, verify destination/recipient, assertion conditions, replay protection, and XML signature wrapping over exact processed elements.
- Never deploy configurations that bypass TLS, signature, or token validation in production environments.

### 8.2. Account Linking Leading to Account Takeover

If two IdPs send the same email address, the application must never automatically treat both subjects as the same person. Linking rules must bind to issuer, stable identifiers, and appropriate verification steps.

### 8.3. Residual Permissions and Sessions

Federation primarily protects **new logins**, while applications may hold standalone session cookies, refresh tokens, or API keys. Design **session expiration, supported logout/revocation, deprovisioning, and actual permission reconciliation**. Back-channel logout, front-channel logout, or token introspection can help where supported, but never assume every app implements them uniformly.

### 8.4. Compromised IdP or Overly Broad Trust Configuration

If a trusted IdP is compromised, all linked apps can be impacted. Restrict which apps and users are allowed to federate, guard sensitive app rights, require strong MFA where appropriate, and monitor IdP/app configuration changes.

### 8.5. Uncoordinated Certificate or Key Changes

Key rotation can break authentication if SPs/RPs pin only one old key. Manage metadata/JWKS using standard mechanisms, prepare transition overlap windows, test before retiring old keys, and immediately revoke compromised keys per incident procedures.

### 8.6. Cross-Organization Identity Data Exposure

Claims and attributes can carry sensitive information. Release only necessary attributes, govern logs, restrict access to tokens/assertions, never place full tokens in URLs or insecure access logs, and comply with all parties' data protection policies.

## 9. Comprehensive Example: Linking Contractor Identities to a Project Portal

Suppose **Company A** provides a project document portal and **Company B** is a contractor with participating staff. Company A wants Company B staff to sign in using B-managed accounts while A retains access control on the portal.

**Initial design:**

- A configures B's IdP as a trusted issuer with valid issuer ID, metadata, endpoints, and keys/certificates.
- A stores account links by issuer and stable subject, along with contract ID, sponsor, and access expiry.
- A controls internal permissions: users assigned to a project view that project's docs; sensitive docs require separate approval.
- If both sides support SCIM, A syncs account/group lifecycles; otherwise, A implements verified update and revocation workflows.

**Scenario 1 — Joiner:** B verifies employee Linh, and A approves collaboration rights on Project P1. Linh signs in via B's IdP; A verifies the proof, links a local account, and allows viewing P1 documents. Holding a valid B account alone is insufficient: Linh must be authorized by A for P1.

**Scenario 2 — Mover:** Linh transfers to Project P2. A revokes P1 permissions, grants P2 permissions after approval, and checks old sessions/tokens. If A only accepts new groups from assertions while leaving P1 roles in its database, residual access remains unresolved.

**Scenario 3 — Leaver:** Linh's contract ends. A disables the local account and related rights, revokes sessions and credentials under A's control, reconciles target apps, and logs evidence. B locking the account at its IdP is a helpful signal, but does not replace A's revocation controls.

**Scenario 4 — Terminating the Relationship with All of Company B:** A can decommission B's federation trust after impact assessment while closing related local accounts, rights, and data per procedure. Simply deleting the IdP config may block new logins without ending active sessions or independent credentials.

## 10. Operational Observability and Auditing

To manage federation as part of the IAM lifecycle, systems must record **what occurred**, **which permissions remain effective**, and **who is accountable**.

A useful audit record typically includes:

| Data Group | Illustrative Fields | Meaning |
|---|---|---|
| Source and subject | `issuer`, `external_subject`, `local_user_id`, `tenant_id` | Identifies subjects across org boundaries |
| Authentication | `event_id`, `auth_time`, `method`, `result` | Traces logins, outcomes, and auth factors where permitted |
| Permissions | `resource`, `role`, `policy_decision` | Shows granted or denied access |
| Lifecycle | `jml_event`, `source_system`, `effective_at` | Links permission changes to trigger events |
| Approvals | `requester`, `approver`, `sponsor` | Establishes business accountability |
| Sync and revocation | `target_system`, `requested_state`, `observed_state`, `verified_at` | Separates dispatched commands from target verification |

Raw tokens or assertions do not need to be written into audit logs for auditability. Storing unnecessary sensitive material creates new risks.

Tracked metrics should include **federation config login failure rate**, **percentage of accounts lacking sponsors**, **overdue rights or accounts**, **post-Leaver revocation time**, **unrevocable sessions/tokens count**, and **target-verified sync rate**.

For external connections, clearly define SLAs for Mover/Leaver event delivery, incident owners, and fallback procedures during partner IdP outages.

## 11. Pre-Production Verification Test Cases

| Test Scenario | Expected Outcome |
|---|---|
| Valid user, correct issuer, approved rights | Login succeeds and sees only in-scope resources |
| Token/assertion with wrong audience | Application denies access |
| Invalid signature, expired, or untrusted cert/key | Application denies access |
| Two IdPs send same email with different subjects | Accounts are not auto-merged |
| Authenticated user lacking sponsor or approval | Business permissions are not auto-granted |
| User switches projects | Old rights revoked; new rights active only when conditions met |
| IdP disables account while app keeps active session | Dedicated revocation flow detects and handles sessions/tokens as supported |
| SCIM/API update fails or lags | Workflow logs error, retries/alerts, does not mark verified |
| IdP key or certificate rotated per procedure | Logins succeed with valid key, fail with revoked key |
| Contractor contract expires | Active accounts, rights, and connections reviewed/revoked per policy |

## 12. Key Principles to Remember

Federated identity is **a mechanism for establishing authentication trust across systems**. When applied in IAM lifecycle management, four layers of control must be maintained together:

1. **Trust the right sources:** restrict accepted IdPs, validate signatures/tokens, issuer, audience, and protocol constraints.
2. **Link the right identities:** use stable issuer-bound identifiers, isolate tenants, and avoid auto-merging accounts via email.
3. **Authorize based on need:** apps or IAM enforce RBAC/ABAC, approvals, durations, SoD, and resource-level rights.
4. **Revoke in reality:** coordinate JML, SCIM/provisioning, local account deactivation, sessions/tokens, and target-state verification.

**Core lesson:** "Able to sign in via a trusted IdP" answers only part of the IAM problem. A secure federation system must also know **where that identity may go, for how long, which rights vanish when roles change, and what evidence proves permissions were revoked**.
