# Multi-Application SSO — Design and Deployment Case Study

## Context and Objectives

An enterprise operates multiple applications for employees and partners: an HR portal, finance management, CRM, customer support desk, document vault, and several SaaS services. Each application currently has its own login mechanism. Some use internal passwords, one integrates SAML with an Identity Provider (IdP), another uses OpenID Connect (OIDC), while some legacy systems maintain separate sessions and manual account lists.

Users must remember multiple passwords, IT struggles to revoke access uniformly when employees leave, the security team cannot enforce MFA consistently, and login logs are scattered. When an employee transfers departments, permissions in several applications update slowly. Some applications use email as the account linking key; when emails change or are recycled, the risk of mislinking identities emerges.

The enterprise wants to deploy **Single Sign-On (SSO)** so users authenticate once against a central identity system and access multiple applications according to granted permissions. Goals include reducing standalone passwords, enforcing centralized MFA and access policies, standardizing onboarding/offboarding, improving auditability, and lowering operational overhead.

SSO does not mean all applications share one session cookie, trust every claim, or that one login grants unlimited access. Each application must still verify assertions/tokens intended specifically for it, establish a local session per policy, enforce authorization, and support revocation. The IdP centralizes authentication and issues assertions; applications remain responsible for protecting their own resources.

This case study builds a multi-application SSO architecture from discovery through rollout, operations, and incident handling. Organization names, applications, domains, and data below are fictional examples illustrating design principles.

After this lesson, you will be able to:

- Distinguish SSO, federation, authentication, and authorization.
- Choose OIDC or SAML based on client type, integration capability, and system requirements.
- Model the IdP, relying party, client, resource server, and trust boundaries.
- Design OIDC Authorization Code Flow with PKCE and SAML Service Provider integration.
- Map stable identities, claims, groups, roles, scopes, and tenants.
- Manage MFA, step-up, sessions, tokens, logout, and revocation.
- Organize provisioning/deprovisioning via SCIM or equivalent workflows.
- Prevent improper account linking, confused deputy attacks, replay, and cross-application token substitution.
- Plan migrations for legacy applications and SaaS.
- Build an SSO test matrix, runbooks, audits, and operational criteria.

## 1. Enterprise Problem Statement

### Fictional Current State

Sao Mai has roughly 4,000 employees, 300 partners, and six core applications:

| Application | User Group | Current State | Need |
| --- | --- | --- | --- |
| People Portal | Employees | Separate password accounts | OIDC, MFA, and automated provisioning |
| Finance Hub | Finance, approvers, auditors | SAML with legacy IdP | New OIDC or SAML federation, step-up |
| CRM | Sales, support | Local accounts and email links | SSO, role mapping, tenant boundary |
| Support Desk | Staff and vendors | SaaS supporting SAML | SAML SSO, SCIM deprovisioning |
| Document Vault | Employees, partners | OIDC for some groups | OIDC, group/role mapping, and audit |
| Legacy ERP | Operations team | LDAP/password, separate sessions | Constrained federation gateway or adapter |

An employee may use multiple applications on the same day. Accounts are manually provisioned in several places; when an employee leaves the company, IT must lock each application individually. Some sessions have long lifetimes with no centralized revocation mechanism.

### Problems to Solve

1. Users have multiple passwords and inconsistent MFA experiences.
2. Slow onboarding/offboarding; permissions persist after job changes.
3. Each application implements its own login, password reset, and session policy.
4. Identities are mapped by unstable emails or usernames.
5. Tokens/claims lack unified audience, scope, and role conventions.
6. Logging out of one application does not terminate remaining sessions.
7. Security lacks centralized visibility into logins, MFA, and account changes.
8. Legacy applications do not support modern protocols.
9. SaaS providers vary in provisioning and logout capabilities.
10. An IdP outage can affect multiple applications simultaneously.

### Desired Outcomes

- One central IdP as the authentication source for in-scope applications.
- OIDC as the default choice for new and well-supported applications.
- SAML retained for SaaS/apps requiring federation per vendor capabilities.
- Each application has its own client registration, audience, and redirect/ACS endpoints.
- MFA and assurance policies managed centrally, with step-up for sensitive actions.
- Automated provisioning/deprovisioning with reconciliation.
- Each application retains its own authorization policy based on verified claims and internal permission data.
- Clear session/token lifetimes, revocation, and logout semantics.
- Standardized audit events without secret logging.
- Per-application migration and rollback plans.

## 2. How Do SSO, Federation, and Authorization Differ?

**Single Sign-On** allows users to access multiple applications through a single authentication against a trusted login domain, within policy and session bounds. Users may still need to re-authenticate or step up when sessions expire, devices show risk, or actions require higher assurance.

**Identity federation** is the trust relationship between an Identity Provider and a relying party/service provider. The IdP issues assertions or tokens; the application verifies the issuer and context before creating a local session.

**Authentication** verifies identity or authentication proof. **Authorization** decides which actions a principal may perform on which resources. SSO does not automatically grant permission to read all data across all applications.

### Architectural Roles

- **Identity Provider (IdP):** Authenticates users, enforces MFA/risk policy, and issues assertions/tokens.
- **Relying Party (RP) / Service Provider (SP):** Application that trusts the IdP, verifies responses, and establishes sessions.
- **OIDC client:** Application initiating authorization requests and receiving OIDC responses.
- **Authorization Server:** Issues access tokens per grant, client, scope, and audience.
- **Resource Server:** API receiving access tokens and enforcing authorization.
- **Directory/HR source:** Authoritative source of personnel, groups, and employment status.
- **Provisioning service:** Syncs accounts/groups to applications, e.g., via SCIM.
- **Session service:** Manages central sessions or supports revocation/status.
- **Audit pipeline:** Collects authentication, provisioning, authorization, and administrative events.

### SSO Does Not Mean One Shared Session

Each application can create its own local session after verifying tokens/assertions. The IdP also maintains its own session within its domain. When a user opens a second application, the browser may redirect to the IdP; the IdP recognizes the valid session and returns new assertions/tokens without prompting for a password again.

This delivers the SSO experience while preserving cookie and session boundaries across domains. Never share the IdP's session cookie across all applications.

## 3. Choosing a Protocol: OIDC or SAML?

OIDC and SAML both support federation, but differ in message, token, and integration models. Never pick a protocol solely because it is "newer"; consider client, IdP, SP, SaaS capabilities, and operational requirements.

| Criterion | OpenID Connect (OIDC) | SAML 2.0 |
| --- | --- | --- |
| Assertion type | JWT ID tokens and OAuth-profile access tokens | XML assertions inside SAML responses |
| Common clients | Web apps, mobile apps, SPAs via suitable architecture, API ecosystems | Enterprise SaaS, long-standing enterprise applications |
| Typical flows | Authorization Code Flow, PKCE for public clients | SP-initiated or IdP-initiated SSO |
| Identity data | Claims in ID token/UserInfo | Attributes in assertion |
| API authorization | Access tokens, scopes, audiences | Typically needs separate API token mechanisms |
| Key discovery | OIDC discovery and JWKS via trusted issuer | Metadata, signing certificates, and rollover |
| Logout | RP-initiated/front-channel/back-channel as supported | SAML Single Logout per implementation |
| Operations | JSON/JWT, OAuth ecosystem | XML signatures, metadata, and canonicalization |

### Case Study Decisions

- People Portal, CRM, and Document Vault support OIDC well: use OIDC Authorization Code Flow.
- Support Desk provides only SAML enterprise integration: use SAML 2.0.
- Finance Hub supports both: select OIDC if features, assurance, and logout meet requirements; otherwise, retain SAML initially.
- Legacy ERP lacks federation support: place an adapter/gateway in an isolated zone permitting only a subset of functions; plan replacement or upgrade.

Do not force all applications onto one protocol if vendors do not support the proper profile. However, identity mapping, provisioning, MFA policy, audit schemas, and governance should be standardized across protocols.

### Avoid Mixing Tokens Across Protocols

ID tokens are for OIDC clients; access tokens are for resource servers/issued audiences. SAML assertions are for designated SPs/audiences and recipients. Never use a SAML assertion as an arbitrary API bearer token; never use an ID token as an access token merely because both are JWTs or contain a subject.

## 4. Target Architecture

The proposed architecture places the IdP as the central authentication point while each application retains decision-making authority over its resources.

```mermaid
flowchart TB
    HR[HR / Directory Source] -->|Joiner mover leaver| P[Provisioning Service]
    P -->|SCIM or connector| APP[Enterprise Applications]
    U[Employee / Partner] --> B[Browser or Native Client]
    B --> IDP[Central Identity Provider]
    IDP -->|OIDC tokens| OIDC[OIDC Applications]
    IDP -->|SAML assertions| SAML[SAML SaaS / SP]
    OIDC --> API[Resource APIs]
    API --> DATA[(Application Data)]
    IDP --> AUDIT[Central Audit and Risk Pipeline]
    OIDC --> AUDIT
    SAML --> AUDIT
    P --> AUDIT
    ADMIN[Identity Administrators] --> IDP
```

### Components and Responsibilities

| Component | Primary Responsibility | Key Controls |
| --- | --- | --- |
| IdP | Primary authentication, MFA, federation | Phishing-resistant MFA, risk policy, issuer/key governance |
| OIDC client | Initiates login, checks state/nonce, handles callback | PKCE, exact redirect URI, secure token handling |
| SAML SP | Generates AuthnRequest, verifies Response/Assertion | Signature, issuer, audience, recipient, replay defense |
| API/resource server | Validates access tokens and authorization | Issuer, audience, scope, tenant, resource policy |
| Directory | Stores subject, employment status, groups | Unique immutable ID, lifecycle source |
| Provisioning | Creates, updates, disables accounts | SCIM auth, reconciliation, deprovision SLA |
| Session store | Manages local sessions and revocation | Rotation, TTL, revocation propagation |
| Audit pipeline | Correlation and evidence | Redaction, access control, retention |

### Trust Boundaries

- User/browser to IdP: clients cannot self-assert identity or assurance.
- IdP to OIDC client: tokens must match issuer, audience, nonce, and transaction.
- IdP to SAML SP: responses must match issuer, audience, recipient, and request context.
- Client to API: access tokens must match audience/scope; APIs still check resource permissions.
- HR/directory to provisioning: only authorized sources may alter employment/group state.
- Provisioning to SaaS: integration credentials have narrow scopes and rotate.
- Admin to IdP: administrative actions require phishing-resistant MFA, JIT privileges, and auditing.

Never treat a private network, DNS name, or TLS alone as proof of authorization. Every boundary must verify peer, message, context, and permissions.

## 5. Identity Model: Stable Identifiers Across Applications

One of the most critical decisions is how to recognize the same person across multiple applications. If email is used as the primary key, email changes can create duplicate accounts or mislink profiles.

### Federation Identity Key

In OIDC, the issuer and subject pair (`iss` + `sub`) identifies a subject within an issuer's scope. Subjects are typically opaque identifiers and should not be derived from email. An IdP may use pairwise subjects so different clients cannot easily correlate the same individual.

In SAML, use a persistent `NameID` or a stable identifying attribute per federation contract. Never assume email addresses are unique, immutable, or always verified.

### Internal Principal ID

Applications should map federated identities to a stable internal principal ID:

| Field | Role |
| --- | --- |
| `internal_subject_id` | Stable internal ID of the principal |
| `issuer` | IdP issuing the identity |
| `external_subject` | `sub` or `NameID` per protocol |
| `identity_type` | `employee`, `contractor`, `partner`, `service` |
| `status` | `active`, `suspended`, `terminated` |
| `tenant/org` | Organization or data domain |
| `linked_at` | Timestamp when linked |
| `last_verified_at` | Most recent verification |

The mapping enforces a unique constraint on `issuer` + `external_subject` within the identity contract. If an IdP changes subject formats or issuers, a verified migration plan is required; never auto-merge accounts solely because emails match.

### Account Linking

If a user already has a local account and logs in via the IdP for the first time, account linking must prove ownership of both identities per policy. For example, require the user to sign in to the existing account, then authenticate with the new IdP and confirm the link. Sensitive accounts require step-up or admin approval.

Never link accounts solely on an `email` claim, even when `email_verified` is present, unless the application explicitly defines semantics, issuer trust, and collision handling. When unlinking, ensure users cannot lose their last access method or open an account takeover path.

### Employee, Partner, and Service Identities

Separate principal types for clear policies:

- Employee: lifecycle sourced from HR directory.
- Contractor: has a sponsor, expiration date, and scoped access.
- Partner: has an organization/tenant and contract.
- Service/workload: uses workload identity, certificates, or suitable client credentials; never impersonates a user.
- Break-glass admin: separate identity, specially managed and monitored.

Never put service principals under human interactive MFA policies. Services need short-lived credentials, minimal audience/scopes, and rotation.

## 6. OIDC Flow for Web and Native Applications

New applications should use the Authorization Code Flow. Public clients like mobile apps require PKCE; confidential web clients hold client credentials server-side and can still use PKCE for defense in depth.

### End-to-End Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as App Client
    participant I as Identity Provider
    participant T as Token Endpoint
    participant A as Application Backend
    U->>C: Select login
    C->>C: Generate state, nonce, PKCE verifier
    C->>I: Authorization request
    I->>U: Authentication and MFA if required
    U->>I: Complete authentication
    I-->>C: Redirect with authorization code and state
    C->>C: Match state to transaction
    C->>T: Code + PKCE verifier
    T-->>C: ID token and access token
    C->>C: Validate ID token and nonce
    C->>A: Create local session / call API
    A-->>C: Session or access result
```

### Mandatory Controls

1. Use a configured, trusted issuer; never take an arbitrary issuer from the request.
2. Register exact redirect URIs; avoid wildcards or open redirects.
3. Generate a random `state`, bind it to the browser/app transaction, and consume it once.
4. For OIDC, generate a `nonce` and match the claim in the ID token.
5. Public clients use PKCE with a random verifier; challenge uses `S256`.
6. Authorization codes are exchanged once, matching client, redirect URI, and PKCE context.
7. Verify the ID token signature using keys belonging to the trusted issuer.
8. Validate `iss`, `aud`, `exp`, `iat`, and `nonce`; handle `azp`/multiple audiences per profile.
9. Never confuse ID tokens with access tokens.
10. Store and transmit tokens per platform security guidance.
11. Error callbacks or expired transactions must terminate; never reuse `state`/`nonce`.
12. Protect against authorization server mix-up and check `iss` in the response when supported by profile.

### Native Apps

Native apps should use the system browser or OS-provided authentication sessions—never collect passwords in embedded webviews. Use Authorization Code + PKCE, registered redirect URIs/app links, and `state`/`nonce`. Refresh tokens reside in Keychain/Keystore-backed storage; access tokens stay in memory where architecture permits.

### SPAs

SPAs are public clients and cannot keep client secrets. Consider a Backend-for-Frontend (BFF) with server-side token handling and `HttpOnly`, `Secure`, `SameSite` cookies. If an SPA calls token endpoints directly, use a maintained OIDC library, PKCE, appropriate token storage, and XSS/CSRF defenses. Never treat `localStorage` as secure storage for long-lived refresh tokens.

## 7. SAML Flow for SaaS and Enterprise Applications

SAML remains common in SaaS and enterprise applications. In this case study, Support Desk uses SAML to receive identities from the central IdP.

### SP-Initiated Flow

1. User accesses Support Desk.
2. SP generates an `AuthnRequest` and stores the request context.
3. Browser redirects to the IdP.
4. IdP authenticates the user and enforces MFA policy.
5. IdP sends a SAML Response to the Assertion Consumer Service (ACS).
6. SP verifies signature, issuer, audience, recipient, destination, `InResponseTo`, and validity period.
7. SP consumes the assertion/response ID to prevent replay.
8. SP maps `NameID`/attributes to an internal account.
9. SP creates a local session and enforces its own authorization.

### Assertion Checks

- Trust only configured metadata/trust anchors.
- Verify the signature on the exact node and reference.
- Verify issuer, audience restriction, recipient, destination, and ACS.
- Match `InResponseTo` against a pending request in SP-initiated flow.
- Check `NotBefore`/`NotOnOrAfter` with bounded clock skew.
- Prevent replay using assertion ID/response ID and a shared state store.
- Parse XML safely; use a maintained SAML library.
- Never disable signature validation to work around compatibility issues.
- Metadata/certificate rollover requires an overlap procedure and auditing.

### IdP-Initiated SSO

IdP-initiated flows can be convenient but lack certain bindings to an SP-generated request. If used, strictly evaluate unsolicited responses, replay, `RelayState`, audience, and account mapping. Prefer SP-initiated flows whenever the application and business process permit.

### Never Use SAML Assertions as Shared Sessions

Assertions are federation proof intended for a specific SP/audience. The SP must create its own local session and must not forward assertions to APIs or other applications unless an explicit protocol/token exchange is designed.

## 8. Claims, Groups, Roles, and Scopes

The IdP can issue claims for subject, email, name, groups, organization, and assurance. Send only necessary claims; excess data increases privacy risk and tight coupling between applications and directory schemas.

### Minimal Claims

Example claims that may be needed:

- `sub`: subject identifier scoped by issuer.
- `iss`: issuer.
- `aud`: client or resource audience.
- `email`/`email_verified`: only when needed by the application and trust semantics are clear.
- `name`/`display_name`: for display only, never as an authorization key.
- `groups` or entitlement reference: when an explicit contract exists.
- `auth_time`/`amr`/`acr`: authentication context per profile.
- `tenant`/`org` reference: when managed by the issuer and verified by the app.

Do not broadcast full HR attributes to every application. Never use email or display name as an authorization subject.

### Group Mapping

IdP groups can be mapped to application roles, provided there are:

- Clear namespaces and owners.
- Allowlists of groups accepted by the application.
- Rules for handling deleted or renamed groups.
- No arbitrary prefix matching.
- Group claim size checks and token limits.
- Reconciliation when older tokens/sessions retain previous groups prior to revocation.

### Roles and Scopes

Roles describe business roles within an application; scopes describe client/token permission boundaries per an API contract. A token with a read scope does not automatically grant an administrative role. Applications must combine principal, role, scope, resource, tenant, and policy.

Example:

| Application | Group/Entitlement from IdP | Internal Role |
| --- | --- | --- |
| People Portal | `employees` | `employee` |
| Finance Hub | `finance-approver` | `payment_approver` |
| CRM | `sales-emea` | `sales_agent` |
| Support Desk | `support-tier-2` | `support_agent` |
| Document Vault | `legal-readers` | `document_reader` |

Never grant roles from a browser-supplied claim. The backend uses claims only after verifying the token/assertion and applying mapping policy.

### Audience Isolation

Every application/API needs an appropriate audience. Never issue a single bearer token with an overly broad audience shared across all applications. If one application needs to call another API, use token exchange or narrow-scoped client credentials per trust contract.

## 9. Centralized MFA and Assurance

The IdP is the right place to enforce consistent MFA policies, but policies must align with risk and application capabilities.

### Policies by Group

- Regular employees: baseline MFA; prefer passkeys or security keys.
- Administrators: phishing-resistant MFA, step-up, and re-authentication for privileged actions.
- Finance approvers: step-up bound to sensitive transactions or actions.
- Contractors/partners: policy per contract, tenant, and device.
- Services/workloads: workload identity, mTLS, or machine-to-machine credentials; never synthetic interactive MFA.
- Break-glass: dedicated credentials, JIT controls, alerts, and post-event review.

### Authentication Context

OIDC can convey authentication context via supported claims/profiles, such as `acr`, `amr`, and `auth_time`. Applications must understand the semantics from the IdP contract; never infer assurance levels from an arbitrary string alone.

An application may request `max_age` or `acr_values` per profile when recent authentication or specific assurance is needed. The IdP must enforce policy and return verifiable results. Backends must still check context for sensitive actions.

### Step-Up

For example, Finance Hub requires payout approval. The user completed SSO an hour ago, but the action is high risk. The application requests step-up via the IdP with a phishing-resistant factor, binds the request to the action/transaction, and verifies freshness. One step-up must not be reused to approve another transaction if policy mandates transaction binding.

### Fallback

If a passkey/MFA provider is unavailable, fallbacks must be pre-defined: alternate authenticators, recovery, or pausing actions. Never automatically downgrade admins to password-only because of a provider outage. Low-risk reads may be permitted while blocking approvals, exports, or credential changes.

## 10. Sessions and Tokens in an SSO Architecture

SSO introduces at least two session layers: the session at the IdP and local sessions at each application. An application may also hold access/refresh tokens for APIs. Each type must be inventoried.

| Component | Owner | Purpose | Controls |
| --- | --- | --- | --- |
| IdP browser session | IdP | Recognizes authenticated user | Idle/absolute timeout, MFA freshness, revocation |
| App local session | Application | Maintains app login state | Cookie flags, rotation, idle/absolute expiry |
| Access token | Authorization server | Calls specific audience APIs | Short lifetime, scope, audience, validation |
| Refresh token | Authorization server | Requests new access tokens | Rotation, reuse detection, secure storage |
| SAML assertion | IdP | Establishes SP session | Short validity, audience, recipient, replay cache |
| Device key | OS/keystore | Proof-of-possession or device auth | Non-exportable, access control, revocation |

### Session Lifetimes

Not all applications need identical timeouts. Finance Hub may enforce a short idle timeout and step-up for approvals; Document Vault may allow longer sessions while restricting downloads/exports. IdP sessions should not remain alive indefinitely simply because one app emits background requests.

### Logout Semantics

Must be specified individually:

- **Local logout:** terminates one application's session.
- **IdP logout:** terminates the session at the identity provider.
- **RP-initiated logout:** application requests IdP logout per OIDC profile.
- **Front-channel/back-channel logout:** notifies relying parties of logout where supported.
- **SAML Single Logout:** exchanges logout messages per federation configuration.
- **Global session revoke:** revokes multiple sessions/tokens by account or risk incident.

Deleting browser cookies does not revoke cookies copied by an attacker. Session revocation must occur server-side and propagate to all nodes/regions.

### Self-Contained Access Tokens

An issued JWT access token may still be accepted until `exp` if resource servers only validate signatures and claims locally. Revoking a refresh token prevents new token issuance but does not automatically invalidate still-valid JWTs. Use short access token lifetimes, introspection/status checks, denylists, or session epochs for sensitive actions depending on consistency and availability requirements.

## 11. Multi-Application Provisioning and Deprovisioning

SSO solves authentication; provisioning solves account existence and granted permissions across applications. With SSO alone and no lifecycle sync, departed employees might still retain local accounts, API keys, or data access.

### Source of Truth

In this case study, the HR directory is the source of employment and organizational state. The identity platform syncs changes to the IdP; the provisioning service pushes accounts/groups to SaaS apps via SCIM or connectors. Individual applications may hold local business attributes, but must never alter source-of-truth employment state.

### Joiner, Mover, Leaver

- **Joiner:** Create principal, verify attributes, assign role-based groups, provision required applications.
- **Mover:** On department transfer, recompute groups/entitlements; revoke old permissions and grant new ones per approval.
- **Leaver:** Disable identity, revoke IdP sessions, refresh-token families, app sessions, API keys, and related certificates; deprovision accounts across applications.

### SCIM and Connectors

SCIM can support creating, updating, and deactivating users/groups. Not every provider supports full SCIM or shares identical semantics. Verify:

- Provisioning connector authentication.
- Minimal scopes/permissions.
- Idempotency and retries.
- Immutable ID mapping.
- Deactivation semantics.
- Group membership propagation.
- Rate limits and pagination.
- Reconciliation and drift detection.
- Auditing for create/update/disable/delete.
- Behavior during provider outages.

### Deprovisioning SLA

Define a maximum time from an HR termination event to login disablement and access revocation in every app. Measure propagation, alert on SLA breaches, and maintain an audited manual fallback if connectors fail. For privileged accounts or incidents, emergency revocation may be needed alongside the standard pipeline.

### Beyond Disabling Login

For leavers, check API keys, personal access tokens, OAuth grants, app passwords, device certificates, scheduled jobs, delegated access, shared mailboxes, and service ownership. A user disabled in the IdP whose API key remains active can still leave an access path open.

## 12. Account Linking and Migrating Existing Accounts

When enabling SSO, users already possess local accounts. Linking old accounts with federated identities must prevent collisions and account takeover.

### Safe Linking Workflow

1. User logs into their existing local account using an already-trusted method.
2. Require re-authentication/step-up if the account is sensitive.
3. User initiates IdP linking.
4. Client executes a fresh federation flow with `state`/`nonce`.
5. Backend verifies issuer, subject, and transaction.
6. Check that the new identity is not already linked to another account.
7. Confirm the user owns both the local account and federated identity.
8. Record the link with audit, timestamp, and actor.
9. Notify via verified channels.
10. Provide a controlled unlink/rollback workflow.

### Handling Duplicate Emails

Emails can change, use aliases, represent shared mailboxes, or be recycled. Never auto-link by email without identity proof and collision policies. If the directory supplies an employee ID, subject ID, or immutable identifier, use controlled mapping without unnecessarily exposing internal identifiers.

### Cohort-Based Migration

Start with a verified pilot cohort, retaining time-boxed local login fallback with clear policy. Once the cohort stabilizes, expand application by application/group by group. Avoid enforcing SSO globally before testing recovery, break-glass, and support readiness.

## 13. Integrating Legacy Applications

Legacy ERP in this case study does not support OIDC/SAML. Three common approaches exist:

1. Upgrade the application to support modern protocols.
2. Place a controlled federation gateway/reverse proxy in front of the application.
3. Keep separate authentication for a limited period under time-bound exception management.

### Federation Gateway

A gateway can verify SAML/OIDC and emit internal headers/assertions to the legacy app. This is a sensitive trust boundary:

- The gateway must strip client-sent identity headers before inserting trusted headers.
- The backend accepts traffic only from the gateway over an authenticated channel.
- Network ACLs do not replace mutual authentication.
- Headers require appropriate integrity protection or channel binding.
- The gateway must map subjects/roles against an allowlist.
- Never pass intact access tokens if the backend is not the intended audience.
- Legacy app sessions must have timeouts and a revocation path.
- Audits must retain the original caller and gateway identity.
- Maintain a plan to retire the adapter when the application is upgraded.

### Confused Deputy Risk

If the gateway holds broad service credentials, it might perform actions exceeding the user's permissions. The backend needs to know subject, actor, and delegation context; the gateway must check caller permissions before exercising service privileges. Never assume requests coming from the gateway are automatically authorized.

### Controlled Exceptions

If a legacy app cannot yet support MFA or token validation, exceptions must have an owner, scope, risk assessment, compensating controls, expiry, and remediation plan. Never waive MFA for all users just because of one legacy application.

## 14. Multi-Tenant and Partner Federation

Multiple applications serving multiple organizations may share a central IdP or federate with tenant-specific IdPs. Identity namespaces, tenant contexts, and authorizations must stay isolated.

### Tenant Discovery

Domain hints or organization selectors can route to an IdP, but domains/emails are not final proof of tenant membership. The backend must verify issuer/tenant mapping and membership.

### Tenant Isolation

- Issuers and external subjects map within the proper namespace.
- Token audiences target only required applications/APIs.
- Tenant claims originate from trusted sources and are checked against resources.
- Group/role mappings are never shared out of scope.
- Cross-tenant account linking requires dedicated policy.
- Admins of tenant A cannot manage tenant B.
- Logs/audits segregate tenants with appropriate access controls.

### Partner Federation

Partners may use their own IdPs. Establishing trust requires metadata/issuer allowlists, certificate/key rotation, attribute contracts, MFA assurance expectations, deprovision contacts, and incident processes. Never trust any IdP solely because it returns a validly signed assertion; the signature must chain to a configured trust anchor with the right audience.

## 15. Resilience and IdP Operations

The IdP is a critical dependency. An outage can block new logins across many applications, though active local sessions may continue per policy. Behavior during IdP unavailability must be explicitly designed.

### Availability and Failure Modes

- Multi-zone/region per provider architecture.
- DNS/TLS/certificate renewal and JWKS/metadata caching.
- Database/session store resilience.
- Backup/restore and disaster recovery.
- Rate limiting and login flood protection.
- MFA/email/SMS/push provider dependencies.
- Clock synchronization.
- Key rotation and rollback.
- Runbooks for IdP or federation provider outages.

### Cached Keys and Metadata

Resource servers may cache JWKS/metadata per policy to verify tokens during transient endpoint failures. Support safe key rollover, bound stale cache lifetimes, and reject arbitrary keys. On encountering an unknown `kid`, refresh metadata with rate limiting; never fetch JWKS URLs supplied inside the token itself.

### Fail-Open or Fail-Closed?

There is no single answer for every action:

- For low-risk read actions within an already-verified session, continuation within a policy window may be permitted if the local session remains valid.
- For payout approvals, recovery method changes, or admin operations, fail closed or require step-up.
- For deprovisioning events during an IdP outage, provide an emergency disable path or restrict access.
- Never create new sessions from unverified assertions/tokens just to preserve UX.

Document degraded mode, permitted actions, duration, and approvers.

### SLOs

Track IdP availability, authorization endpoint latency, token endpoint errors, federation callback success, MFA provider latency, session revocation propagation, and provisioning lag. SLOs must distinguish user errors from service errors.

## 16. IdP Configuration Security and Governance

The IdP becomes a critical control plane. A compromised admin can alter redirect URIs, signing keys, MFA policies, group mappings, or federation trusts across many applications.

### Secure Administration

- Admins use phishing-resistant MFA and appropriate privileged workstations.
- JIT elevation and approvals for sensitive changes.
- Separate duties across tenant admins, app admins, identity admins, and security admins.
- Never use shared admin accounts.
- Audit all changes to client registrations, redirect URIs, issuers, signing keys, claim mappings, and policies.
- Periodically review unused clients/secrets/certificates.
- Rotate client secrets and provisioning credentials.
- Protect signing keys in an HSM/KMS or equivalent service.
- Maintain key rollover, emergency revocation, and metadata publication procedures.
- Test restores and break-glass admin access.

### Client Registration

Each application needs its own client ID, specific redirect URI/ACS endpoints, allowed grant/response types, audiences, scopes, logout URIs, and owner. Never share one confidential client across multiple applications if doing so undermines least privilege or investigation.

### Secret Management

Client secrets apply only to server-side confidential clients. Never embed secrets in mobile apps, SPAs, or desktop binaries. Use a secret manager, rotation, and least privilege. Public clients use PKCE rather than pretending to keep a client secret.

## 17. Java: Modeling OIDC Client Registration and Identity Mapping

This example illustrates a client allowlist and mapping an external identity to an internal principal. It is not a full OIDC library; signature verification, discovery, token parsing, and protocol validation must use vetted implementations.

```java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record OidcClientPolicy(
        String clientId,
        String issuer,
        String redirectUri,
        String expectedAudience,
        boolean publicClient,
        boolean pkceRequired
) {}

record FederationIdentity(
        String issuer,
        String subject,
        String email,
        boolean emailVerified
) {}

record InternalPrincipal(
        String principalId,
        String identityKey,
        String accountStatus
) {}

interface PrincipalRepository {
    Optional<InternalPrincipal> findByIdentityKey(String identityKey);
}

final class FederationIdentityMapper {
    private final PrincipalRepository principals;

    FederationIdentityMapper(PrincipalRepository principals) {
        this.principals = Objects.requireNonNull(principals);
    }

    Optional<InternalPrincipal> map(FederationIdentity identity) {
        if (identity == null
                || blank(identity.issuer())
                || blank(identity.subject())) {
            return Optional.empty();
        }

        // Identity key must use a canonical, configured issuer and immutable subject.
        String identityKey = identity.issuer() + "|" + identity.subject();

        return principals.findByIdentityKey(identityKey)
                .filter(principal -> "ACTIVE".equals(principal.accountStatus()));
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}

final class OidcClientRegistry {
    private final Map<String, OidcClientPolicy> clients;

    OidcClientRegistry(Map<String, OidcClientPolicy> clients) {
        this.clients = Map.copyOf(clients);
    }

    OidcClientPolicy requireClient(String clientId) {
        OidcClientPolicy policy = clients.get(clientId);
        if (policy == null) {
            throw new IllegalArgumentException("Unknown OIDC client");
        }
        return policy;
    }

    void validateRedirect(String clientId, String redirectUri) {
        OidcClientPolicy policy = requireClient(clientId);
        if (!policy.redirectUri().equals(redirectUri)) {
            throw new SecurityException("Redirect URI mismatch");
        }
        if (policy.publicClient() && !policy.pkceRequired()) {
            throw new SecurityException("Public client requires PKCE");
        }
    }
}
```

In production, `issuer` must be canonicalized against trusted metadata and never taken from unverified payloads. Identity keys should have a unique constraint in the database; issuer migrations require an approved, evidence-backed linking process. Never use email to silently replace `subject`. OIDC validation must check signature, `iss`, `aud`, `exp`, `nonce`, `azp` when needed, token type, and transaction context before invoking the mapper.

### Illustrative Client Configuration

```yaml
clients:
  - client_id: people-portal
    protocol: oidc
    issuer: https://id.example.test
    redirect_uris:
      - https://people.example.test/oidc/callback
    post_logout_redirect_uris:
      - https://people.example.test/signed-out
    audiences:
      - people-api
    scopes:
      - openid
      - profile
      - email
      - people:read
    client_type: confidential_web
    pkce: required
    owner: people-platform

  - client_id: support-desk
    protocol: saml
    entity_id: https://support.example.test/saml/metadata
    acs_urls:
      - https://support.example.test/saml/acs
    name_id_format: persistent
    audience: https://support.example.test
    signing_certificate_ref: secret://sso/support-signing-cert
    owner: enterprise-apps
```

The illustrative configuration contains no real secrets. In deployment, client registrations require schema validation, owners, environments, key references, change approvals, exact redirect/ACS matching, and auditing. OIDC scopes `openid`/`profile`/`email` request authentication/claims; business scopes must follow separate API contracts.

## 18. Phased Rollout Plan

Never enforce mandatory SSO across the entire enterprise at once. Cohort-based rollout uncovers identity mapping, provisioning, MFA, and recovery defects before broad expansion.

### Phase 0 — Discovery

- Inventory applications, owners, user populations, and authentication methods.
- Identify OIDC/SAML/LDAP/local login capabilities.
- List service accounts, API keys, and integrations.
- Determine data sensitivity, admin roles, and compliance obligations.
- Assess session/logout/revocation behavior.
- Identify identity sources and group/role mappings.
- Map dependencies and outage impact.

Deliverables: application inventory, trust map, protocol matrix, risk register, and migration owners.

### Phase 1 — Foundation

- Configure IdP, domains, signing keys, and admin roles.
- Enable phishing-resistant MFA for admins.
- Define immutable identity mappings.
- Standardize client registrations, audiences, scopes, and claims.
- Set up auditing, monitoring, SLOs, and break-glass.
- Build provisioning/deprovisioning pipelines.
- Test backup, restore, key rollover, and incident response.

Deliverables: IdP baseline, federation standards, identity schema, and operational runbooks.

### Phase 2 — Pilot

Select a small group and an application with strong OIDC support. Verify:

- Login, logout, and session timeouts.
- MFA enrollment and recovery.
- Account linking and duplicate identities.
- Role/group provisioning.
- Token validation and API audiences.
- Device/browser compatibility.
- Support workflows and auditing.
- Time-boxed rollback to local login if needed.

Never include org-wide admin accounts in the pilot before break-glass and recovery are validated.

### Phase 3 — Expand

Expand by cohort and application:

1. People Portal.
2. Document Vault.
3. CRM.
4. Finance Hub.
5. Support Desk via SAML.
6. Legacy ERP via adapter or migration plan.

Every expansion requires an owner, test evidence, rollback criteria, and support readiness. Track login success, MFA completion, provisioning lag, and ticket volume.

### Phase 4 — Enforce and Retire Legacy

- Enforce SSO by cohort once migration stabilizes.
- Disable local password logins after verifying zero remaining dependencies.
- Revoke legacy passwords/app credentials.
- Retire unused client registrations.
- Remove legacy group mappings.
- Reconcile accounts and permissions.
- Test leaver workflows and global revocation.
- Close time-bound exceptions and verify baseline.

Never delete local accounts or data before completing mappings and retention requirements.

## 19. Rollback and Business Continuity

Since SSO is a central dependency, rollback must be designed before rollout.

### When Rollback Is Needed

- IdP outage exceeding SLO.
- Widespread redirect/callback or token validation failures.
- Faulty identity mapping causing account mix-ups.
- MFA provider outage preventing users from completing flows.
- Faulty provisioning inadvertently disabling many accounts.
- Logout/revocation propagation missing SLAs.
- Compromised client registration.

### Safe Rollback

- Disable rollout for the affected cohort.
- Retain local login fallback only when controlled and time-bound.
- Do not automatically re-enable weak password flows for admins.
- Revoke wrongly issued tokens/sessions.
- Restore known-good client registrations/configs.
- Reconcile accounts/groups and audit changes.
- Notify users via official channels.
- Open an incident if unauthorized access is possible.

Rollback must never restore revoked credentials or reopen unowned bypass paths.

## 20. Operations, Monitoring, and Auditing

### Operational Metrics

| Metric | Meaning |
| --- | --- |
| `sso_login_started_total` | Number of login transactions started |
| `sso_login_completed_total` | Number of transactions finished by outcome |
| `sso_federation_latency_seconds` | Federation round-trip duration |
| `sso_oidc_callback_failures_total` | OIDC callback errors by reason category |
| `sso_saml_validation_failures_total` | SAML response/assertion validation failures |
| `sso_mfa_challenges_total` | MFA challenges by outcome |
| `sso_session_revoke_propagation_seconds` | Time for revocations to reach verifiers |
| `sso_provisioning_lag_seconds` | Account/group sync delay |
| `sso_deprovision_failures_total` | Deprovisioning connector failures |
| `sso_identity_link_conflicts_total` | Collisions during identity linking |
| `sso_token_audience_denials_total` | Tokens rejected due to audience |
| `sso_unknown_client_requests_total` | Requests to unknown client registrations |

Labels should stay bounded: `protocol`, `app_class`, `client_type`, `result`, and `environment`. Never place usernames, emails, session IDs, tokens, raw IPs, or arbitrary tenant IDs into metric labels.

### Audit Events

Record these events:

- Authentication started/succeeded/failed.
- MFA challenge issued/approved/denied.
- Federation assertion/token accepted/rejected.
- Client registration or redirect URI changed.
- Group/role mapping changed.
- User provisioned/deactivated.
- Session created/revoked.
- Refresh token reuse detected.
- Account linked/unlinked.
- Recovery started/completed.
- Admin role/policy/key changed.
- Break-glass access used.

Every event should include actor, subject, client/app, action, target, outcome, reason category, timestamp, correlation reference, and policy version. Never log raw passwords, OTPs, assertions, authorization codes, tokens, or private keys.

### Dashboards and Alerts

- Login success/failure by protocol and application.
- MFA challenge completion and provider latency.
- Callback validation errors.
- Provisioning/deprovisioning lag.
- Session revocation propagation.
- Unknown clients/redirect URIs.
- Identity linking conflicts.
- Admin/config changes.
- Refresh-token reuse and session anomalies.
- IdP dependency availability.

Alerts require an owner, runbook, thresholds/baselines, and a way to distinguish user errors from provider outages or attacks.

## 21. Multi-Application SSO Test Strategy

Tests must validate protocol conformance, authorization, lifecycle, resilience, and operational branches—not merely whether a user can sign in.

| Test Group | Scenario | Expected Result |
| --- | --- | --- |
| OIDC state | Callback has wrong or missing state | Rejected |
| OIDC nonce | ID token nonce mismatches | Rejected |
| PKCE | Wrong or missing verifier on public client | Token exchange fails |
| Redirect URI | URI not in allowlist | Rejected |
| Issuer | Token from untrusted issuer | Rejected |
| Audience | Token intended for a different API | Resource server rejects |
| ID/access token | Calling API with an ID token | Rejected per token profile |
| JWKS rotation | New key published properly | Valid tokens verify; unknown keys rejected |
| SAML signature | Assertion/response lacks valid signature | Rejected |
| SAML audience | Wrong audience/recipient | Rejected |
| SAML replay | Assertion ID reused | Rejected |
| Identity mapping | Linked issuer + subject | Maps to exact principal |
| Email collision | Two identities share the same email | No auto-link |
| Group mapping | Group outside allowlist | Role not granted |
| MFA | Admin login fails to meet phishing-resistant factor | Admin session not issued |
| Step-up | Sensitive action with stale `auth_time` | Re-authentication required |
| Session | Pre-auth session ID sent after login | Old session ID no longer valid |
| Local logout | Logout of one application | Local session revoked |
| Global logout | IdP/global revocation | RPs enforce within committed SLA |
| JWT expiry | Self-contained access token still valid after refresh revoke | Check denylist/status/short expiry policy |
| SCIM provision | HR creates an employee | Correct account and groups created |
| SCIM mover | Employee changes department | Old permissions revoked; new ones per approval |
| SCIM leaver | HR terminates employee | Disabled and revoked within SLA |
| Connector outage | SaaS fails to receive deprovision | Retries, alert, and manual runbook |
| Legacy gateway | Client sends spoofed identity header | Gateway strips and builds trusted context |
| Tenant isolation | Tenant A token/claim accesses tenant B resource | Rejected |
| Confused deputy | Gateway exercises service permissions beyond caller | Backend rejects |
| Account linking | Linking unverified new identity | Rejected |
| Recovery | Replayed or expired email link | No session created |
| IdP outage | Dependency unavailable | Degraded mode per action risk |
| Break-glass | Emergency admin usage | Alert, audit, TTL, and post-event review |
| Secret leakage | Scan logs/traces | No raw credentials/tokens |
| Multi-region revoke | Revoke in region A, request hits region B | Rejected within propagation SLA |

### Acceptance Criteria

Before enforcing mandatory SSO:

- All client registrations have owners and redirect/ACS allowlists.
- Identity mapping does not depend on mutable emails.
- Token/assertion validation is protocol-tested.
- MFA and recovery are tested across key user groups.
- Session/local logout/global revocation semantics are documented.
- Deprovisioning SLA is measured and alerted.
- Break-glass and rollback procedures have been drilled.
- Audits contain no secrets and include sufficient actor attribution.
- Support has runbooks and official contact channels.
- Zero Critical/High findings remain unresolved or unaccepted by proper authority.

## 22. Case Study Decision Matrix

| Decision | Choice | Rationale and Conditions |
| --- | --- | --- |
| IdP | Single central IdP | Consistent MFA, lifecycle, and audit policies; requires HA and break-glass |
| New apps | OIDC Authorization Code + PKCE | Fits modern web/native; separate registration per client |
| Legacy SaaS | SAML 2.0 | Per vendor capabilities; verify signature/audience/replay |
| Legacy ERP | Isolated adapter and migration plan | Prevent gateway from becoming a confused deputy |
| Identity key | Issuer + immutable subject | Never use email as primary key |
| Provisioning | SCIM/connectors from HR source | Auditable and reconcilable joiner/mover/leaver |
| Admin MFA | Phishing-resistant MFA | Reduces phishing and credential replay |
| API authorization | Audience + scope + internal policy | SSO does not replace authorization |
| Sessions | Per-app local sessions | Preserves cookie boundaries and revocation capability |
| Logout | Clear local, RP/IdP, and global semantics | Never falsely claim system-wide logout scope |
| Tokens | Narrow audience, short lifetime, refresh rotation | Limits blast radius if tokens leak |
| Recovery | Risk-based proofing and step-up | Never turn recovery into an MFA bypass |
| Rollout | Pilot then cohort expansion | Reduces enterprise-wide migration risk |

## 23. Practical Exercise

A company has five applications: HR Portal supports OIDC, Finance SaaS supports SAML, CRM supports OIDC but maps roles by email domain, Document Store uses local passwords, and Legacy ERP accepts only a username header from a reverse proxy. The company wants mandatory SSO within 60 days. Employees use email as username; contractors may change emails; admins currently use TOTP; CRM refresh tokens live 90 days; logout only clears local cookies. HR can send SCIM deactivations, but connectors occasionally fail without alerting.

**Tasks:**

1. Diagram the target architecture and trust boundaries for the five applications.
2. Decide the protocol for each application and justify why.
3. Design stable identity mapping when emails change or contractors switch organizations.
4. Propose client registrations, redirect/ACS allowlists, PKCE, `state`, and `nonce`.
5. Build allowlisted group/role mappings with distinct audiences and scopes.
6. Design MFA/step-up for admins, finance approvers, and regular users.
7. Define session/token lifetimes, refresh rotation, and logout/revocation semantics.
8. Design SCIM joiner/mover/leaver, retries, reconciliation, and deprovision SLAs.
9. Propose a secure adapter for Legacy ERP preventing header spoofing and confused deputy attacks.
10. Design account linking and recovery for existing local accounts.
11. Create a 60-day pilot/cohort rollout, rollback, and support readiness plan.
12. Write tests for email collisions, OIDC nonce mismatches, SAML replay, cross-tenant access, stale sessions, SCIM outages, and global revocation.
13. Define acceptance criteria before turning off local password login.

**Self-assessment hints:** HR Portal and CRM can use OIDC; Finance SaaS uses SAML if the provider supports proper profiles; Document Store needs federation integration or migration; Legacy ERP must accept identities only from the gateway over an authenticated channel, stripping client-sent headers. Email is not an identity key. SSO does not replace authorization, deprovisioning, session revocation, or recovery.

---

**Remember:** Multi-application SSO is a federation and lifecycle system, not a shared login button. A secure design requires **a trusted IdP, dedicated client registrations, full protocol validation, stable identity mappings, clear MFA/assurance, per-application authorization, provisioning/deprovisioning, session/token revocation, and end-to-end auditing**. Cohort-based rollouts, testing failure branches, and preparing rollback before enforcement reduce enterprise-wide risk.
