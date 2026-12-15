# Session Revocation – Revoking Sessions in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners will be able to:

- Define **session revocation** and distinguish **revoking a session** from logout, timeout, locking an account, revoking access tokens, refresh tokens, cookies, and credentials.
- Describe session layers across **browsers, applications, IdP/SSO, APIs, OAuth 2.0/OIDC, SAML, PAM, remote desktop, databases, and service-to-service**.
- Analyze mechanisms including **server-side session invalidation, OAuth token revocation (RFC 7009), token introspection (RFC 7662), JWT denylist/session versions, refresh-token rotation, and OIDC logout**, along with each mechanism's capabilities and limitations.
- Design revocation scoped to **one session, all sessions of an identity, per device, per tenant, per client, or by risk factor**, and verify effectiveness at each resource.
- Apply revocation workflows across **Joiner–Mover–Leaver**, account compromise incidents, credential resets, security blocks, contract terminations, and privileged access changes.
- Explain why **IdP disabled, SCIM deactivation, JWT expired, RBAC role removed, or logout** do not always mean every access path is immediately blocked.
- Design **PDPs/PEPs, revocation events, race-condition guards, cache/propagation controls, audits, reconciliation, and SLAs** to reduce residual access.
- Apply **Java/Spring Security** examples, real-world scenarios, checklists, and negative test suites for difficult edge cases.

## 1. What Is Session Revocation?

**Session revocation** is the process of **invalidating the ability to continue using an existing session or authentication/authorization state**, so subsequent requests or actions are no longer accepted within the scope that must be revoked.

A session is typically created after an identity proves its credentials; the system may store the session server-side, issue a session cookie, mint access tokens, or maintain state at an IdP, API, or target system. When access must end before natural expiration, the organization needs **revocation mechanisms matched to each layer**.

For example, a contractor's agreement ends at 18:00. HRIS emits a **Leaver** event, and the IdP disables the account at 18:01, yet the person still holds:

- An already logged-in SaaS session.
- A JWT API access token with 10 minutes left.
- A refresh token on a mobile device.
- A VPN and SSH session to a server.
- An ERP role granted directly outside SSO groups.

**Disabling the IdP is only one part of offboarding.** Session revocation must account for every place that can **continue enforcing permissions**, along with the ability to invalidate those access paths.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this lesson belongs to the **Session management** chapter and links **Joiner–Mover–Leaver** governance with **HRIS/identity proofing, IdP, SSO, OAuth/OIDC, SAML, SCIM, RBAC/ABAC, PAM, service accounts, auditing, and residual access reconciliation**.

### 1.1. Practical Objectives of Revocation

Rather than simply flipping a `revoked=true` flag, answer:

1. **What is revoked?** Browser session, refresh token, API access token, IdP session, PAM session, or credential?
2. **Whose?** Human identity, service principal, device, target account, or delegated actor?
3. **Where?** Issuer, relying party, resource server, SaaS, gateway, database, VPN, cloud console, or host?
4. **When does it take effect?** Immediately, after propagation, after cache TTL, or at token expiration?
5. **What evidence confirms it?** State at the issuer, outcome at the PEP, and re-attempting the operation on the target?
6. **Are other paths open?** Issued tokens, active TCP connections, refresh-token families, local roles, or direct logins?

**Successful revocation is an assertion about effective access within a scope**, not merely an HTTP 200 from a control API.

## 2. Sessions, Tokens, Cookies, Credentials, and Entitlements Differ

| Concept | Function | Example | Corresponding Revocation |
| --- | --- | --- | --- |
| **IdP session** | Remembers login state at identity provider | Browser already SSO'd into IdP | Destroy IdP session; coordinate app logouts |
| **Application session** | Remembers login in an app | Session stored in Redis/DB | Delete/invalidate server session; check session middleware |
| **Session cookie** | Carries session ID or protected state | `HttpOnly`, `Secure` cookie | Clear in browser and invalidate server state/keys |
| **OAuth access token** | Authorizes calling resource APIs per audience/scope | JWT or opaque token | Revocation/introspection/denylist/TTL per architecture |
| **OAuth refresh token** | Obtains new access tokens | Token retained in app | Revoke grant/family; check rotation and replay |
| **OIDC ID token** | Carries user authentication info for client | Claims from OIDC issuer | Do not use as access token; handle session/logout separately |
| **Credential** | Login proof / key | Password, passkey, client secret, private key | Rotate/revoke credential and inspect issued sessions |
| **Entitlement** | Actionable permission | `invoice.approve`, `cloud.admin` | Remove role/group/grant; check PEP and caches |
| **Transport connection** | Network or remote session | SSH, RDP, VPN, WebSocket | Drop connection / terminate process; check credentials |
| **PAM/JIT activation** | Time-bound elevated privilege | 30-minute DB admin | Revoke elevation and running sessions |

### 2.1. Logout Is One Case of Revocation, Not All Revocation

**Logout** is typically initiated by the user to close one session. **Revocation** can originate from security, HRIS, IAM admins, policy, or risk events without any user interaction.

For instance, when a user clicks Logout in an OIDC application:

- The app cookie may be deleted.
- The IdP session may remain alive.
- Access tokens already issued for another API may still work.
- Other devices may still hold sessions.
- An independent SSH session stays unaffected.

Thus **"Logged out" does not mean "all sessions revoked."**

### 2.2. Tokens Differ from Sessions

A self-contained JWT can be accepted by a resource server based solely on signature, issuer, audience, lifetime, and claims. If the server **never checks current state**, the issuer marking the session `REVOKED` does not necessarily block that JWT before `exp`.

Conversely, a session ID pointing to server state can be invalidated faster if every request queries the source of truth; however, multiple replicas/caches or bypass paths can still introduce latency.

## 3. Why Session Revocation Is a Multi-Layer Problem

A user may traverse:

~~~mermaid
flowchart LR
    U["User / Device"] --> B["Browser cookie"]
    B --> APP["Application session"]
    APP --> IDP["IdP / SSO session"]
    APP --> API["API access token"]
    API --> PEP["Resource API / PEP"]
    IDP --> SAAS["Federated SaaS session"]
    U --> VPN["VPN session"]
    VPN --> SSH["SSH / DB / PAM session"]
    IGA["IAM / JML / Security event"] --> REV["Revocation orchestration"]
    REV --> IDP
    REV --> APP
    REV --> PEP
    REV --> SAAS
    REV --> VPN
    REV --> SSH
    REV --> AUD["Audit / Reconciliation"]
~~~

This is a logical diagram; not every app uses all of these session types. Some environments issue access tokens directly from the IdP to the frontend, others use a **backend-for-frontend (BFF)** keeping tokens server-side, or opaque sessions at an API gateway.

### 3.1. There Is No Universal "Revoke Everything" Button

An IdP API may revoke **IdP refresh tokens** without directly closing a **SaaS local session**. SCIM may disable a user in SaaS without terminating an SSH connection. PAM may kill a shell without deleting an API key the user generated earlier.

Design requires a **matrix of session type × target system × supported mechanism × effective latency × verification method**, never promising instant revocation where platforms lack support.

### 3.2. Key Trust Boundaries

- **Identity source:** HRIS and identity registry define subject status.
- **Authentication issuer:** IdP/Authorization Server owns sessions, grants, and tokens it issues.
- **Relying party/client:** application consuming SSO results with its own session.
- **Resource server/PEP:** API deciding whether to accept requests at execution time.
- **Target authorization:** SaaS, database, cloud roles, or local ACLs.
- **Runtime connections:** VPN, RDP, SSH, WebSocket, gRPC streams.
- **Audit/reconciliation:** compares desired state against effective permissions.

Durable revocation requires checking **both authentication issuers and enforcement points**.

## 4. Session Revocation Triggers

| Event | Scope to Consider | Additional Requirements |
| --- | --- | --- |
| **User logout** | Current session | Clear cookie, invalidate state; coordinate IdP per context |
| **Sign out all devices** | Sessions for same subject/client | Account for devices, apps, refresh families |
| **Password reset** | May need to close old sessions per risk | Never assume all tokens/SSO auto-revoke |
| **Credential compromise** | All related sessions and tokens | Containment, incident handling, credential rotation |
| **MFA reset/recovery** | Sessions with prior assurance | Step-up/re-auth; review recovery methods |
| **Security block** | Policy-forbidden access paths | Block at PEP/gateway and revoke tokens |
| **Joiner canceled** | Preboarding accounts/sessions opened | Cancel pending grants and active sessions |
| **Mover** | Sessions/rights tied to old role, group, tenant | Recompute entitlements; deny stale permissions |
| **Leaver** | Sessions belonging to ended relationship | IdP, SaaS, PAM, VPN, service delegation |
| **Temporary elevation expiry** | PAM/JIT sessions and elevated roles | Block ongoing privileged operations |
| **Device lost/compromised** | Sessions and tokens bound to device | Revoke credentials and account/device bindings |
| **App/client retired** | Client sessions and grants | Remove client registration and refresh families |
| **Owner-driven revoke** | Specific entitlement or resource | Role removal + session/claim refresh |
| **Mass incident** | Group of users/tenants or signing key | Guarded bulk revocation and availability plan |

### 4.1. Mover Revocations Differ from Full-Session Termination

Someone transferring from Sales to Finance remains an ACTIVE employee. The organization may only need to block Sales permissions and refresh stale-claim sessions, **without necessarily killing every session in every application**.

Conversely, when **session hijacking** is suspected, broader revocation, forced reauthentication, and recovery-factor checks are appropriate.

### 4.2. Risk-Based Scoping

Select the right **minimum effective scope**, avoiding disrupting all employees for one compromised device while also avoiding scoping so narrowly that an attacker still uses a refresh token on another device.

## 5. Session and Identity Data Model

A reliable session record should tie to a **persistent identity ID**, session issuer, and relevant boundaries.

| Field | Example | Role |
| --- | --- | --- |
| **`sessionId`** | `sid-80f1` | Key identifying a session at an issuer/app |
| **`issuerId`** | `corporate-idp` | Authoritative source |
| **`subjectIdentityId`** | `person-1042` | Identity in registry |
| **`subjectIssuerAndSub`** | `iss + sub` | Email-independent federation identity link |
| **`relationshipId`** | `employment-A-1042` | Basis of access under JML |
| **`clientId`** | `finance-portal` | Consuming app/client |
| **`tenantId`** | `tenant-a` | Tenant scope |
| **`deviceRef`** | `managed-laptop-77` | Device binding if applicable |
| **`authTime`** | Timestamp | Original authentication time |
| **`assuranceContext`** | `acr`/`amr` or profile | May require step-up |
| **`issuedAt`/`lastSeenAt`** | Timestamp | Freshness monitoring |
| **`absoluteExpiry`** | Timestamp | Absolute time cap |
| **`idleExpiry`** | Timestamp | Inactivity time cap |
| **`revokedAt`** | Timestamp or null | When revocation decision was issued |
| **`revokeReason`** | `LEAVER`, `SECURITY` | Cause |
| **`revocationVersion`** | Monotonically increasing number | Defeats stale tokens/sessions |
| **`policyRevision`** | `session-policy-v6` | Checks applied policy |

These fields are an **illustrative schema**, not a universal standard claim set across all products. An application's `sessionId` can differ from the IdP's `sid`, and the two must not be assumed identical without verified mapping.

### 5.1. Does a Session Belong to a Person or a Relationship?

A person can hold multiple relationships: full-time employee and consulting contractor, or access across two legal entities. When relationship A ends, the system should know which sessions/rights derive from A.

If sessions lack `relationshipId`, use **role/access-grant provenance** to evaluate. Never blindly delete valid rights of relationship B without checking basis.

### 5.2. Is `sessionId` a Secret?

When a **session ID serves as a bearer credential**, protect it as a secret: never log raw values or expose them in URLs or telemetry. Audits can use **non-authenticating references, suitable hashes, or separate correlation IDs** so logs never become a session-hijack vector.

## 6. Session Lifecycle and Revocation States

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> ACTIVE: Authentication and policy PASS
    ACTIVE --> IDLE_EXPIRED: Idle deadline reached
    ACTIVE --> ABSOLUTE_EXPIRED: Max lifetime reached
    ACTIVE --> REVOKE_REQUESTED: Logout / JML / incident
    REVOKE_REQUESTED --> REVOKING: Dispatch to affected systems
    REVOKING --> REVOKED: Local invalidation confirmed
    REVOKING --> PARTIAL: Some targets unavailable
    PARTIAL --> REVOKING: Controlled retry
    REVOKED --> VERIFIED_DENIED: PEP/target denies use
    IDLE_EXPIRED --> VERIFIED_DENIED: PEP respects expiry
    ABSOLUTE_EXPIRED --> VERIFIED_DENIED: PEP respects expiry
    VERIFIED_DENIED --> [*]
~~~

This is an **educational** state machine. In a stateless system, there may be no matching session object per API; instead use grant state/`jti` denylists, epochs, or current-state policy checks.

### 6.1. Critical Invariants

- `REVOKE_REQUESTED` **does not equal** `VERIFIED_DENIED`.
- A `REVOKED` session must never become active again due to retries or replication lag.
- Reauthentication must create a **new state**, never "un-ban" an active security block while policy still Denies.
- Old events must never overwrite newer revocations; enforce versioning/`effectiveAt`.
- A `tenant-a` session must never collide with an identical ID in `tenant-b`.
- An **UNKNOWN** target must never be marked `SUCCESS` just because a revocation API timed out.
- A Leaver user must not receive a new session post-effective-time through another JIT path.
- An acknowledgment from an issuer differs from enforcement at every resource server.

### 6.2. Decision, Dispatch, Applied, and Verification

~~~text
Decision:       revoke because LEAVER
Dispatch:       event sent to IdP and SaaS
Applied:        IdP session invalidated
Target result:  SaaS app session still ACTIVE
Effective:      SaaS API still PERMIT
Conclusion:     PARTIAL / RESIDUAL_ACCESS
~~~

Never collapse a multi-system workflow into a single boolean `success`.

## 7. Server-Side Session Invalidation

An application keeping session state on the server (DB/Redis/session store) can block a session by deleting or marking the record **invalid**.

### 7.1. Basic Flow

~~~text
Browser -> App: Cookie sessionId = sid-80f1
App -> Session store: lookup(sid-80f1)
Session store -> App: ACTIVE, identity=person-1042
App -> PEP: Check current authorization
PEP -> Browser: PERMIT

Security revokes sid-80f1:
  Session store: mark REVOKED / delete
  Subsequent lookup: INVALID
  App: respond 401/redirect to login as appropriate
~~~

### 7.2. Deleting Cookies and Invalidating Server State Are Two Steps

Sending an expired `Set-Cookie` instructs the browser to drop the cookie, yet **does not invalidate stolen cookie copies** if the server still accepts `sessionId`.

Conversely, invalidating the server session renders any remaining cookie on the user's machine **useless for authentication**. In normal logout flows, perform both.

### 7.3. Distributed Session Stores

With multiple replicas:

- Every replica must observe the **same revocation state**, or caches must invalidate promptly.
- Redis/DB replication lag can leave a window accepting old sessions.
- Never let one instance store isolated local state that misses revocations from another instance.
- Prevent **session fixation** on re-login or assurance elevation: rotate session identifiers per policy.
- Enforce TTLs, idle timeouts, and absolute timeouts consistently.
- When the session store is unavailable, sensitive endpoints must never fabricate an "authenticated session" from unverified cookies.

### 7.4. Deleting on One Node Is Not Cluster-Wide Revocation

`invalidate(sessionId)` succeeding on server A while a subsequent request to B still gets PERMIT is a **revocation propagation failure**. Tests must hit multiple instances, regions, or gateways to expose this.

## 8. JWT Access Tokens: Why Immediate Revocation Is Hard

A **JWT access token** is typically a signed token carrying claims such as `iss`, `aud`, `sub`, `iat`, `nbf`, `exp`, and scopes. A resource server can validate it **offline** without querying the issuer on every request.

### 8.1. Illustrative JWT Payload Example

~~~json
{
  "iss": "https://id.example.invalid",
  "sub": "person-1042",
  "aud": "finance-api",
  "iat": 1795431600,
  "exp": 1795432500,
  "scope": "invoice.read",
  "sid": "idp-session-80f1",
  "jti": "token-9a12",
  "tenant": "tenant-a"
}
~~~

This JSON illustrates **claims**, not a signed token. The names and presence of `sid`, `jti`, and `tenant` depend on the issuer/token profile; never assume every JWT contains them.

### 8.2. Scenario Where Revocation Does Not Take Effect Immediately

~~~text
09:00  JWT issued, exp = 09:15
09:02  Security locks user and revokes refresh token
09:03  Resource API checks only JWT signature + exp
09:04  API can still PERMIT using the old JWT
09:15  JWT expires and is finally rejected for exp
~~~

**Revoking a refresh token prevents obtaining new tokens**, yet does not automatically cause resource servers to reject already-issued JWT access tokens immediately.

### 8.3. Strategies to Shrink the Residual Window

| Mechanism | Benefit | Trade-off |
| --- | --- | --- |
| **Short-lived access token** | Caps how long a leaked token stays usable | Does not guarantee instant revocation |
| **`jti` denylist** | Blocks specific tokens before `exp` | Requires store/cache and propagation |
| **Session/grant epoch** | Blocks all older tokens of a session/identity | Requires online or cached lookup at PEP |
| **Introspection/reference token** | Centralized active-status check | Increases issuer dependency and latency |
| **Gateway/PDP current-state check** | Blocks when lifecycle/role/security block changes | Adds availability/caching considerations |
| **Emergency key rotation** | Can invalidate many tokens signed by old key | Huge blast radius; not a routine logout tool |
| **Sender-constrained token** | Curbs replaying stolen tokens elsewhere | Does not replace revocation if process/key is compromised |

### 8.4. Choosing Based on Security Requirements

Public-data read APIs may tolerate short TTLs aligned with risk. Financial admin or IAM privilege APIs may need **near-real-time active session/grant/security-block checks** or introspectable tokens.

Designs must state **exact guarantees**: "revoked within seconds while control plane is healthy," "bounded by token TTL," or "no guarantee of closing pre-existing sessions." Never promise guarantees the platform hasn't verified.

## 9. Opaque Access Tokens and OAuth Introspection

An **opaque token** is typically a string without self-readable claims; resource servers must ask the issuer or a trusted internal service whether the token remains valid.

**RFC 7662** defines **OAuth 2.0 Token Introspection** so authorized resources can inspect token status and metadata.

### 9.1. Model

~~~text
API receives opaque access token
  -> authenticated call to introspection endpoint
  -> token active? audience? scope? subject? client?
  -> local resource/tenant authorization
  -> PERMIT or DENY
~~~

### 9.2. Illustrative Response Example

~~~json
{
  "active": true,
  "scope": "invoice.read",
  "client_id": "finance-portal",
  "sub": "person-1042",
  "aud": "finance-api",
  "exp": 1795432500
}
~~~

Actual fields depend on the authorization server and profile. **`active=true` is still insufficient to PERMIT** if the token has the wrong audience, lacks scope, the subject is under security hold, or the target object belongs to another tenant.

### 9.3. Caching Introspection Slows Down Revocation

If an API caches `active=true` for 5 minutes, immediate issuer revocation still leaves a 5-minute stale window at the resource. Bound cache TTLs per risk, emit invalidation events, or query real-time state for highly sensitive actions.

When the introspection endpoint is unreachable, **never default to `active=true`**. Handle `INDETERMINATE` per fail-safe policy with runbooks if availability is critical.

## 10. OAuth 2.0 Token Revocation – RFC 7009

**RFC 7009** defines how a client submits a token to an authorization server's **revocation endpoint** to invalidate it. It is commonly used with **refresh tokens** and may apply to access tokens depending on the provider.

### 10.1. Model Request Example

~~~http
POST /oauth2/revoke HTTP/1.1
Host: id.example.invalid
Content-Type: application/x-www-form-urlencoded

token=<token-value>&token_type_hint=refresh_token
~~~

In real systems:

- Requests must use **HTTPS**.
- Client authentication/authorization with the endpoint must follow issuer configuration.
- Never log raw tokens, even if replaced by placeholders in examples.
- `token_type_hint` is a **hint**, not authoritative proof of token type; the server decides.
- A response must not be read as proof every target has stopped Permitting.

### 10.2. Understanding Response Semantics

A revocation endpoint may return **HTTP 200** even when the token was already invalid or never existed, to avoid leaking token status. Clients must not assume "200 means the token was found and just deleted."

Revoking a refresh token may also revoke access tokens under the same grant **if supported and performed by the issuer**; never assume uniform cascading across all providers. Conversely, revoking one access token does not automatically invalidate associated refresh tokens.

**For real revocation, verify provider capabilities and enforcement at resource servers.**

### 10.3. Revocation Is Not Global User Logout

An OAuth app revoking its own client tokens does not automatically erase:

- SSO login sessions at the IdP.
- Cookies of another relying party.
- PAM/RDP/SSH sessions.
- Independent service account credentials.
- Access tokens issued to other clients/devices.

Define the command scope explicitly: **token, grant, token family, user session, or all sessions**.

## 11. Refresh-Token Rotation, Families, and Replay

A **refresh token** lets an app request new access tokens. Some issuers implement **refresh-token rotation**: on every exchange, the old refresh token is replaced by a new one; reuse of an old token signals potential theft.

### 11.1. Token Family Example

~~~text
Client login:
  refresh token R1 -> issue access token A1

Normal refresh:
  R1 exchanged -> R1 invalidated -> R2 issued + A2

Later:
  R1 unexpectedly used again
  -> possible replay or client concurrency defect
  -> policy may revoke token family/grant and require reauth
~~~

**Reaction on replay detection** depends on issuer and settings: some revoke the family, some raise risk signals, others require extra steps. Verify actual behavior.

### 11.2. Two Concurrent Refresh Flows

A browser app may fire two refresh requests with the same `R1` due to concurrency, causing one to look like replay. Synchronize refreshes on the client/BFF, use appropriate SDKs, and handle reauthentication errors; never disable replay protection just to hide concurrency bugs.

### 11.3. Revoke One Device or the Whole Token Family?

If a phone is lost, revoke **that device's refresh family/grant** if the issuer distinguishes devices. On signs of full-account credential compromise, revoke all grants/sessions and mandate reauthentication.

Never guess that `revoke(R2)` automatically covers `R1` or all access tokens; verify how the system manages families/rotation and session mappings.

### 11.4. Mobile/Desktop Sessions Differ from Browsers

Native apps may hold refresh tokens in OS-protected storage without browser cookies. Clearing web sessions **does not automatically revoke native tokens**. Systems need client/device/grant inventories and matching endpoints.

## 12. OIDC Logout: RP-Initiated, Front-Channel, Back-Channel

**OpenID Connect (OIDC)** provides logout mechanisms enabling **Relying Parties (RPs)** and **OpenID Providers (OPs)** to coordinate ending sessions. Each method has specific deployment requirements and limits.

### 12.1. RP-Initiated Logout

An RP can ask the OP to end the OIDC login session via the **end-session endpoint** if supported. This does not guarantee resource servers revoked access tokens or other apps cleared local sessions.

### 12.2. Front-Channel Logout

Logout can be signaled through the **browser** to RPs; this is sensitive to cookie policies, third-party cookie blocking, closed tabs, network drops, and browser behavior.

### 12.3. Back-Channel Logout

The OP can send a server-to-server **logout token** to registered RPs notifying which session/subject must end. The RP must **validate issuer, audience, signature, event type, lifetime, and `sid`/`sub` per profile**, then invalidate matching **local RP sessions**.

Never confuse an **OIDC back-channel logout token** with an **OAuth access token**, nor accept a logout token as authorization for business APIs.

### 12.4. Illustrative Sequence

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP1 as App A / RP
    participant OP as IdP / OP
    participant RP2 as App B / RP
    participant API as Resource API

    U->>RP1: Logout / security event
    RP1->>RP1: Invalidate local session
    RP1->>OP: End-session request if supported
    OP->>OP: End OP session
    OP->>RP2: Back-channel logout notification if configured
    RP2->>RP2: Verify token; invalidate matching RP session
    Note over OP,API: API token revocation is a separate concern
    RP2->>API: Old access token may still be presented
    API-->>RP2: DENY only if token/policy no longer valid
~~~

### 12.5. Why OIDC Logout Is Not Enough Alone

- Other RPs may not implement the logout profile.
- Notifications may fail or arrive late.
- App sessions may lack `sid` mapping.
- Resource APIs may validate JWTs offline.
- Native apps may maintain separate refresh families.
- PAM/VPN sessions outside OIDC remain untouched.

Combine logout with **grant/token revocation, policy enforcement, and reconciliation** when full access cutoff is required.

## 13. SAML SSO and Single Logout (SLO)

In **SAML**, users sign in via an IdP and Service Providers (SPs) create local sessions. **SAML Single Logout (SLO)** helps coordinate logout when parties support proper configuration.

### 13.1. Limits to Keep in Mind

- An SP may not support SLO or may support only one binding.
- Notifications fail if an SP is offline.
- SP sessions may stay open if the SP fails to process logout.
- Some apps mint independent API tokens, local accounts, or cookies.
- A previously issued SAML assertion **is not a control handle over post-login sessions**.

### 13.2. `SessionIndex` and Identity Linking

SAML may pass session handles like **`SessionIndex`** during SLO, requiring accurate mapping to SP local sessions and verified subjects. Never use email as the sole key if identities can change or collide across tenants.

### 13.3. Test Every SaaS Individually

Do not mark `SAML_SLO_SUPPORTED` just because the IdP shows a logout button. Verify target apps genuinely destroy local sessions and reject further requests across scenarios: SP online, SP offline, stale cookies, multiple browsers, multiple sessions.

## 14. Session Revocation in SaaS Applications and SCIM

**SCIM (System for Cross-domain Identity Management)** can provision, update, and disable users/groups in SaaS apps per provider capabilities.

### 14.1. Disabling an Account Does Not Automatically End Sessions

A SaaS may support `active=false` on user accounts, yet:

- Already-issued browser sessions may stay alive until the SaaS rechecks status.
- Local access/refresh tokens may carry independent lifetimes.
- Mobile app sessions may be managed separately from web.
- User-created API keys may persist.
- The SaaS side may have sync or queue lag.

Maintain a capability table: **SCIM disable + session termination API + revoke API keys + observed login tests**, not a single provisioning call.

### 14.2. Reading Back State

After calling SCIM/APIs:

1. Check response and correlation ID.
2. Read back account status/groups/roles at the target.
3. Call session termination APIs if available.
4. Check issued tokens/API keys and login paths.
5. Attempt a previously Permitted action at the target using safe controlled tests.
6. Mark **VERIFIED_DENIED** or **PARTIAL/UNKNOWN** with an owner.

### 14.3. SaaS Without a Session Termination API

When a target cannot revoke sessions on demand, document **risk acceptance, TTL/timeout settings, conditional access/inbound controls, vendor escalation, and compensating controls**. Never claim immediate revocation solely because an admin UI shows the account disabled.

## 15. Session Revocation and RBAC/ABAC/PBAC

Revoking an **entitlement** and revoking a **session** are related yet distinct actions.

### 15.1. Stale RBAC Role Claims

A user transfers from Sales to Finance. The IdP group removes `SalesAdmin`, yet an earlier JWT still carries the old group. If the API checks only JWT `roles` until `exp`, Sales access lingers.

Mitigations include:

- Withdrawing affected sessions/tokens.
- Checking current entitlements at the PEP.
- Using short-lived tokens or role/entitlement versions.
- Adding deny rules on old resources/roles immediately on Mover effective time.
- Waiting out propagation while explicitly tracking residual risk.

### 15.2. ABAC: Checking Current Context

~~~text
PERMIT invoice.approve WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.relationshipId == permission.relationshipId
    AND subject.tenantId == invoice.tenantId
    AND session.isActive
    AND NOT session.securityRevoked
    AND subject.hasCurrentEntitlement("invoice.approve")
    AND session.assuranceSatisfiesPolicy
    AND NOT sod.conflicts(subject, invoice)
ELSE DENY
~~~

This is pseudocode. Attributes must come from **verified sources**, never from caller-supplied headers/JSON.

### 15.3. PBAC and Policy Changes

Policy may shift from standard MFA to mandatory step-up. Older low-assurance sessions may need **step-up/reauth** rather than full revocation; however, signs of compromise may require termination.

### 15.4. Session Termination Does Not Delete Entitlements

If a user logs out while still holding the `Admin` role, their next login restores that role if eligible. To **remove privileges permanently**, revoke the entitlement/role or change policy in addition to revoking sessions.

## 16. Session Revocation in the Joiner Lifecycle

**Joiner** marks when a person starts an employment relationship. Accounts and preboarding sessions may exist prior to `effectiveAt`, yet sensitive access should not activate early.

### 16.1. Valid Joiner

1. HRIS confirms identity/relationship/`effectiveAt`.
2. Identity proofing and IdP establish credentials/sessions scoped to onboarding.
3. IGA separates preboarding permissions from production permissions.
4. At start time, the system grants production rights per approval/eligibility.
5. PEP checks current session/entitlements and time-of-use policies.

### 16.2. Cancelled Joiner

If the candidate declines or never joins:

- Cancel pending grants and disable matching accounts.
- Revoke preboarding IdP/application sessions.
- Revoke refresh grants/token issuance per capability.
- Block queued production JIT/provisioning tasks.
- Remove provisioned SaaS accounts and check local sessions.
- Reconcile all access paths; retain audits per retention rules.

### 16.3. Rehire Never Restores Old Sessions

Upon rehire, a person may keep a linked `identityId` yet holds a **new relationship**. Never reuse refresh grants, device sessions, or permissions granted to the old relationship without passing current policy.

## 17. Session Revocation in the Mover Lifecycle

**Mover** changes department, manager, job, project, legal entity, or duties. Main risks are **privilege creep and stale sessions**.

### 17.1. Example

~~~text
09:00  User holds JWT with group SalesAdmin, exp = 10:00
09:15  HRIS records Mover to Finance
09:16  IGA removes SalesAdmin, grants FinanceReader per approval
09:17  IdP group claims updated
09:18  Sales API still trusts previously issued SalesAdmin JWT
~~~

The system must block stale access at the PEP or revoke/expire sessions/tokens within defined assurance SLAs.

### 17.2. Scoped Revocation by Privilege Rather Than Global Logout

Some cases only need to **revoke sessions holding specialized Sales rights** and issue fresh tokens for Finance. For particularly dangerous privileges, force reauthentication or block old entitlements immediately.

### 17.3. Manager Change Does Not Close Every Session

Changing managers may impact approval chains or SoD rather than basic login validity. Evaluate **basis of access**, rather than assuming every Mover must log out org-wide.

### 17.4. Moving Across Tenants or Legal Entities

If an identity moves from `tenant-a` to `tenant-b`, tokens or sessions issued in `tenant-a` must not operate in `tenant-b`. Revoke old grants and enforce resource isolation. Never reuse `sub` or email to bridge two tenants without trusted identity linking.

## 18. Session Revocation in the Leaver Lifecycle

**Leaver** is the classic case requiring **closing multiple access paths simultaneously**, not merely denying new logins.

~~~mermaid
flowchart TD
    HR["HRIS: Leaver event + effectiveAt"] --> IGA["IGA: compute affected identity and grants"]
    IGA --> IDP["Disable IdP and revoke OP sessions / grants"]
    IGA --> RP["Revoke RP/local application sessions"]
    IGA --> SCIM["SCIM/API: disable and remove target roles"]
    IGA --> PAM["Terminate PAM/JIT/SSH/VPN sessions"]
    IGA --> DEV["Revoke device/native refresh families"]
    IDP --> REC["Reconciliation"]
    RP --> REC
    SCIM --> REC
    PAM --> REC
    DEV --> REC
    REC --> Q{"All required paths effectively denied?"}
    Q -->|"No / unknown"| EX["Exception, owner, containment and retry"]
    Q -->|"Evidence PASS"| DONE["Leaver session closure verified"]
    EX --> REC
~~~

### 18.1. Order of Priority

For sensitive privileges, prioritize **controls that block execution immediately**: security blocks at PEP/gateways, revoking active sessions/grants, terminating privileged connections. SCIM/account cleanup and verification follow systematically; parallelize safely where possible.

### 18.2. Late Leaver Events

If HRIS reports a Leaver at 18:10 with `effectiveAt=18:00`, audit sessions/grants and actions occurring between 18:00–18:10, opening incidents/exceptions if warranted. System clocks need explicit timezones and semantics.

### 18.3. Revocation Does Not Stop at the IdP

- SaaS local sessions need capability-matched termination.
- VPN/RDP/SSH may hold live open connections.
- Native app refresh tokens may still be valid.
- Cloud consoles/API keys, local accounts, and delegated tokens can be independent.
- JIT elevations may still have TTL left even after employee Leaver.
- Bots/service identities that previously used the departing person's credentials need separate review.

### 18.4. Multiple Relationships

If someone ends a contract with entity A while remaining a valid partner of entity B, identify **which entitlements/sessions derive from relationship A**, block per policy, and avoid mistakenly deleting legitimate rights of B. However, during an identity-wide security compromise, scope may need to expand.

## 19. PAM/JIT, SSH, RDP, VPN, and Privileged Sessions

Privileged sessions can alter production, read secrets, or rewrite IAM policies. Revoking at the IdP **does not necessarily sever already-established privileged sessions**.

### 19.1. Session Types Requiring Management

| Type | Control Point | Risk If Only IdP Is Revoked |
| --- | --- | --- |
| **PAM broker session** | Gateway/proxy/session manager | Connected session remains open |
| **JIT/PIM activation** | Temporary privilege issuer | Elevation stays ACTIVE under its own TTL |
| **SSH session** | Host/process and key/account | Open shell keeps running |
| **RDP/remote desktop** | Remote host/session service | Connection not logged off |
| **VPN session** | VPN gateway/NAC | Tunnel still passes network traffic |
| **Database session** | DB session manager | Open transactions or connection pools remain |
| **Cloud console session** | Cloud IAM/session service | Separate console/tokens may remain |
| **Kubernetes admin context** | API tokens/certificates/RBAC | Client keeps credentials despite user logout |
| **Long-running job** | Scheduler/worker/host | Already-launched task may continue |

### 19.2. Disabling JIT Does Not Kill Shells

For instance, a DBA activates production privileges for 30 minutes and opens an SSH/DB session. After 30 minutes, the JIT grant expires yet **already-spawned processes may continue** depending on platform. Decide to:

- **Terminate** active connections when grants expire.
- **Reauthorize** new commands at the PEP.
- **Revoke credentials** and session-specific keys/tokens.
- Check **background jobs, scheduled tasks, forwarded ports/tunnels** spawned by the session.
- Audit and verify no effective permissions remain.

### 19.3. Session Recording Differs from Session Termination

PAM recording provides evidence, yet **does not cut connections automatically**. You need active session control at the broker/target or emergency runbooks.

### 19.4. Challenge of In-Flight Mutating Commands

If a data-modifying command committed before revocation, session revocation **does not roll back** that change. When business guarantees are required, add **commit-time authorization, transaction controls, compensation, and auditing**, rather than promising revocation rewinds history.

## 20. WebSockets, gRPC Streams, and Long-Lived Connections

Many apps check access tokens **only at connection setup**. If privileges are revoked later, open connections can keep streaming data.

### 20.1. WebSocket Example

~~~text
10:00  User opens WebSocket with a valid token.
10:05  Security revokes the session.
10:06  Server keeps WebSocket open without rechecking permissions.
10:07  Channel continues streaming sensitive data.
~~~

### 20.2. Feasible Controls

- Tag connections with **`identityId`, `sessionId`/grant, tenant, and `policyRevision`**.
- On revocation events, proactively **close matching connections**.
- For sensitive streams, recheck authorization at **message/action boundaries**.
- Bound maximum duration and require appropriate reauthentication/reconnect.
- Recheck permissions when subscription/resource scope changes.
- Inspect connections traversing **gateways, load balancers, regions, and replicas**.
- Never merely hide the UI while leaving the backend data stream open.

### 20.3. gRPC Streaming and Message Consumers

gRPC supports long-lived streams. A peer authenticated by mTLS initially does not lose access when trust/roles change unless enforced. Use **stream cancellation, reauthorization checkpoints, and credential rotation**, especially on privileged streams.

For queue consumers, **message handlers** can run after a user's/delegation's rights were revoked. Distinguish user-delegated jobs from system jobs and verify current state at processing time.

## 21. Service Accounts, Workload Identities, and Bot Sessions

Not every session belongs to a human employee. **Service-to-service, service accounts, RPA bots, and CI/CD workloads** can hold OAuth grants, access tokens, certificates, cloud sessions, or DB connections.

### 21.1. Non-Human Principal Lifecycle

A workload may:

1. Register a principal with an owner/purpose.
2. Receive credentials via cloud identity, mTLS, SPIFFE, or OAuth.
3. Call APIs/targets repeatedly.
4. Change owner, scope, environment, or credentials.
5. Undergo a security block or project retirement.
6. Revoke trust/client credentials/roles/tokens and check lingering connections.

**Deleting a container or stopping a bot job does not automatically revoke its identity.** Client registrations, certificates, DB accounts, access tokens, and cloud IAM grants can remain.

### 21.2. Owner Leaver

A service account manager becoming a Leaver does not mean production services must halt immediately. Must:

- Remove the departing person's access across IdP, PAM, vaults, CI/CD, and cloud IAM.
- Transfer ownership and alert contacts.
- Audit secrets the former owner knew or minted.
- Rotate/rekey based on risk without unscheduled service outages.
- Check active OAuth grants, client certificates, and long-running sessions.
- Reconcile workload principals against current resource-owner approvals.

### 21.3. Attended Bots vs. Delegated User Sessions

An attended bot using user context loses access when the user leaves or sessions are revoked. An unattended bot using an **independent identity** may keep running if its business purpose/owner remain valid, yet it must never retain a **departed person's delegated refresh token** to act as them.

### 21.4. Client-Credentials JWTs Also Have Residual Windows

Revoking a client secret stops **new token issuance**, yet already-issued service access tokens can stay accepted until `exp` without deny mechanisms. For high privileges, apply **current-state enforcement** and bounded token lifetimes.

## 22. Device-Scoped and Client-Scoped Session Revocation

Users log in across laptops, phones, and multiple browsers. A "Sign out all devices" button needs a clearly specified scope.

### 22.1. Revocation Scopes

| Scope | Desired Action | Caveat |
| --- | --- | --- |
| **Current session** | Ends current browser/app session | Does not revoke other devices |
| **Device session** | Revokes grants/sessions tied to one device | Device may not be fully bound |
| **Client/application** | Revokes sessions/grants of one client | RP/SaaS local sessions may stay independent |
| **User all sessions** | Invalidates all manageable sessions/grants | External systems may lack support |
| **Tenant-scoped** | Blocks sessions from a specific tenant | Must preserve other valid relationships |
| **Privilege-scoped** | Blocks elevated roles/activations | Read-only sessions may continue if allowed |
| **Security incident** | Broad revocation, forced reauth, credential review | Needs safe account recovery path |

### 22.2. Device Binding Must Be Trustworthy

Never rely solely on `User-Agent`, IP, or client-supplied device names to target grants. Where platforms support it, use **trusted device IDs/registrations, client IDs, session IDs, and proofs**, while noting attribution limits.

### 22.3. "Sign Out Everywhere" Must Report Honestly

If some SaaS apps lack session-termination APIs, the UI must not claim "signed out of all apps on all devices" just because the IdP revoked grants. State clearly **what was requested, what succeeded, and what remains pending/unsupported**.

## 23. Security Events, CAEP/RISC, and Distributed Revocation

In distributed environments, lifecycle updates must reach **IdPs, RPs, resource servers, gateways, and SaaS apps**.

### 23.1. Event-Driven Approach

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HRIS / Security
    participant I as IGA / Revocation coordinator
    participant EV as Trusted event channel
    participant IDP as IdP / OAuth server
    participant API as API gateway / PEP
    participant SaaS as SaaS connector
    participant AUD as Audit / Reconciliation

    H->>I: Leaver / security block + identityRef
    I->>I: Validate authority, scope, effectiveAt
    I->>EV: Revocation command/event (versioned)
    EV->>IDP: Revoke session/grants
    EV->>API: Invalidate active-session/epoch caches
    EV->>SaaS: Disable/terminate target access
    IDP-->>AUD: Applied outcome
    API-->>AUD: Enforcement outcome
    SaaS-->>AUD: Applied / unknown
    AUD->>I: Desired vs observed/effective status
    I->>EV: Controlled retry / escalation if incomplete
~~~

### 23.2. Events Must Be Authenticated

A message like `revokeAll(person-1042)` has high impact. Receivers must verify:

- **Event source/issuer** and sender authorization.
- **Event signature/authenticity** or protected transport channel.
- Subject mapping, tenant, relationship, and intended scope.
- Event ID, version, timestamp/`effectiveAt`.
- Replay/duplicate suppression.
- Latest state before mutating.
- Audit/correlation for traceability.

Never consume unsigned events from public queues to revoke or grant access.

### 23.3. CAEP and RISC

The **Continuous Access Evaluation Protocol (CAEP)** and **Risk and Incident Sharing and Coordination (RISC)** specifications under the **Shared Signals Framework** enable exchanging access/risk signals where supported.

**They do not magically make every token instantly revocable.** Receivers must understand events, map identities/sessions, apply policy, and enforce results. Verify which signals each vendor supports and their SLAs; never assume every SaaS implements CAEP/RISC.

### 23.4. Idempotency and Ordering

An older event may arrive after a newer one:

~~~text
v11: User ACTIVE / session S1 created
v12: User BLOCKED / revoke S1
v13: User recovered / new session S2 created

Late delivery of v11 or v12 must not re-enable S1.
New session S2 must be checked against current policy.
~~~

Use **monotonic revocation epochs/state versions** and transactional/state guards rather than comparing unsynchronized timestamps alone.

## 24. Designing a Revocation API with Per-Target Evidence

A revocation orchestration API should return a **tracking reference** and per-system status, rather than pretending one endpoint call cleared every system.

### 24.1. Illustrative Request Contract

~~~json
{
  "revocationRequestId": "rev-8842",
  "subjectIdentityId": "person-1042",
  "relationshipId": "employment-A-1042",
  "scope": {
    "mode": "ALL_SESSIONS_FOR_RELATIONSHIP",
    "tenantId": "tenant-a"
  },
  "reason": "LEAVER",
  "effectiveAt": "2026-11-23T18:00:00+07:00",
  "sourceEventRef": "hris-leaver-1881",
  "expectedIdentityVersion": 42
}
~~~

This JSON is a design pattern only. Never trust actor/scope assertions from unauthorized callers; validate fields server-side.

### 24.2. Illustrative Status Response

~~~json
{
  "revocationRequestId": "rev-8842",
  "accepted": true,
  "targetOutcomes": [
    {
      "system": "corporate-idp",
      "status": "APPLIED",
      "verifiedAt": "2026-11-23T18:00:05+07:00"
    },
    {
      "system": "finance-saas",
      "status": "PENDING",
      "verifiedAt": null
    },
    {
      "system": "vpn-gateway",
      "status": "UNKNOWN",
      "verifiedAt": null
    }
  ],
  "overallStatus": "PARTIAL"
}
~~~

`accepted=true` confirms only intake of the command; **it never implies all targets now deny access**. Status names are illustrative, not a vendor API standard.

### 24.3. Per-Target States

| State | Meaning |
| --- | --- |
| **PENDING** | Not yet processed or waiting |
| **SENT** | Request dispatched; no verification result yet |
| **APPLIED** | Target reports local session/grant updated |
| **VERIFIED_DENIED** | Confirmed evidence that access is blocked in scope |
| **UNKNOWN** | Unable to read/verify state |
| **PARTIAL** | Only a subset of sessions/targets processed |
| **FAILED** | Processing failed; needs remediation |
| **NOT_SUPPORTED** | Target does not support the specific action |
| **EXCEPTION_ACCEPTED** | Risk formally accepted by authority with due date |

Never relabel **NOT_SUPPORTED** or **UNKNOWN** as **VERIFIED_DENIED** just to meet SLA metrics.

## 25. Java/Spring Security: Server-Side Session Invalidation

In Java apps using `HttpSession`, logout typically **invalidates the local session** and clears security context and cookies.

### 25.1. Illustrative Example for the Current Session

~~~java
// Illustrative sample for a stateful servlet application.
// Omits full CSRF, logout handlers, OIDC, or distributed storage.
@PostMapping("/session/logout")
public ResponseEntity<Void> logout(
        HttpServletRequest request,
        HttpServletResponse response) {

    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }

    SecurityContextHolder.clearContext();

    Cookie expired = new Cookie("JSESSIONID", "");
    expired.setMaxAge(0);
    expired.setHttpOnly(true);
    expired.setSecure(true);
    expired.setPath("/");
    response.addCookie(expired);

    return ResponseEntity.noContent().build();
}
~~~

**Technical notes:**

- Spring Security provides built-in logout handlers/configs; use **framework-supported mechanisms** in production rather than rolling your own.
- Cookie deletion succeeds only when **name/path/domain** match the original cookie; the snippet above is intentionally minimal.
- Protect logout/mutation endpoints against CSRF in browser apps, and configure `SameSite`, `Secure`, and `HttpOnly` properly.
- This snippet **only revokes the current app's session**; it does not invalidate JWTs for other APIs, OP sessions, mobile sessions, or cloud tokens.
- For stateless JWT apps, `HttpSession.invalidate()` does not revoke access tokens.

### 25.2. Revoking All Sessions with Spring Session

In distributed apps using **Spring Session** with a shared store, a principal-indexed repository can find and delete matching sessions.

~~~java
// PSEUDOCODE: structural guide; types depend on Spring Session version/store.
void revokeSessionsForPrincipal(
        String principalName,
        AuthorizedRevocationRequest request) {

    requireRevocationAuthority(request, principalName);

    Map<String, Session> sessions =
        indexedSessionRepository.findByPrincipalName(principalName);

    for (String sessionId : sessions.keySet()) {
        indexedSessionRepository.deleteById(sessionId);
        audit.recordLocalSessionInvalidation(
            request.id(), principalName, sessionId
        );
    }
}
~~~

Checks required:

- Confirm the repository maintains a **principal index** and tracks active sessions.
- Index by stably linked principal identity rather than reusable usernames/emails.
- New sessions can appear between listing and deletion; pair a **session version/deny guard** so security blocks leave no gaps.
- Never write raw `sessionId` values to audits if they act as credentials; use safe references.
- Other instances must observe invalidations promptly.
- Test both in-flight requests started before revocation and new post-revoke requests.

### 25.3. User Logout Endpoints vs. Admin Revocation Endpoints

Users logging out act only on **their own sessions**. Security admins may revoke others' sessions per policy. Never expose `DELETE /sessions/{id}` to any authenticated user without checking **subject, tenant, owner, and role**.

## 26. Java/Spring Security: Rejecting Revoked JWTs

Spring Security Resource Server validates JWT signatures/issuers/expiry; supporting early revocation requires adding a **revocation-aware** check at the right trust boundary.

### 26.1. Illustrative Validator

~~~java
// PSEUDOCODE integrating with JwtDecoder; not a standalone app.
// Standard signature/issuer/audience checks must be configured separately.
final class RevocationAwareJwtValidator
        implements OAuth2TokenValidator<Jwt> {

    private final SessionRevocationStore revocationStore;

    RevocationAwareJwtValidator(
            SessionRevocationStore revocationStore) {
        this.revocationStore = revocationStore;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        String issuer = jwt.getIssuer().toString();
        String subject = jwt.getSubject();
        String tokenId = jwt.getId();

        if (revocationStore.isTokenRevoked(
                issuer, subject, tokenId)) {
            OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "Access token revoked",
                null
            );
            return OAuth2TokenValidatorResult.failure(error);
        }

        return OAuth2TokenValidatorResult.success();
    }
}
~~~

This snippet illustrates only **one hook point**; production needs null-safe issuer/subject handling, session epochs, `aud`, scopes, tenants, and fail-safe handling when the store is down. Always pair this validator with **standard JWT validation**; never replace signature/expiry checks with `isTokenRevoked()`.

### 26.2. Denylist Design Rules

- Lookup keys should incorporate **issuer, token ID or session/grant ID**, and appropriate scope; `jti` may be absent.
- Retain entries **only as long as needed** until tokens definitely expire including leeway.
- For user-wide revocation, use a **revocation epoch/`sessionVersion`** instead of enumerating millions of tokens.
- If cached, enforce invalidation and bounded staleness.
- When the store is unavailable, respond per risk policy; never default to **`NOT_REVOKED`**.
- For sender-constrained tokens, still validate client proof/certificate binding per profile.

### 26.3. Never Decode a Token and Blindly Return 200

An API calling `JwtDecoder.decode()` while skipping `resource/action/tenant` authorization can still grant improper access even if revocation works. Enforce **AuthN + active session/token + AuthZ**.

## 27. Coordinator Pseudocode: Multi-System Revocation

~~~text
revokeAccess(authoritativeEvent):
    validate source, signature, tenant, relationship, version
    identity = identityRegistry.resolve(authoritativeEvent.subject)

    require caller has authority to initiate this scope

    action = revocationStore.createIdempotentCommand(
        requestId = authoritativeEvent.id,
        identity = identity,
        scope = authoritativeEvent.scope,
        reason = authoritativeEvent.reason,
        effectiveAt = authoritativeEvent.effectiveAt
    )

    stateGuard.raiseRevocationEpoch(identity, action.scope)
    denyPolicy.applyImmediateBlockWhereSupported(identity, action.scope)

    for target in targetRegistry.sessionsFor(identity, action.scope):
        enqueueOutbox(
            action.id, target.id,
            operation = target.supportedRevocationMethod
        )

    for targetResult in asyncResults:
        record applied status and observed state
        if target still permits:
            open residual-access exception with owner

    close only when required targets VERIFIED_DENIED
        or scoped exceptions are transparently recorded
~~~

**This is architectural pseudocode.** Raising the revocation epoch and writing to the outbox require proper transactional consistency. For Leavers, the system must prevent **new issuance by queued older tasks**, not merely clean existing sessions.

### 27.1. Common Race Condition

~~~text
18:00:00  Security revokes sessions for user A
18:00:01  IGA queries existing sessions
18:00:02  Old login task creates a new session
18:00:03  IGA deletes only sessions from snapshot
18:00:04  New session survives although A is blocked
~~~

Place a **policy gate on session creation**, checking identity status, current revocation epoch, and transaction ordering. "Delete every session in the current list" is insufficient.

### 27.2. Idempotent Retries

Outbox messages may deliver at-least-once with duplicates. `revoke(session)` must handle already-deleted sessions safely. Yet **idempotency must never let stale events downgrade security state**. Use versions and compare-and-set/monotonic guards.

### 27.3. Two Distinct Forms of Success

- **Control plane:** revocation command dispatched and marked at issuer.
- **Data plane:** PEP/target actually rejects requests/tokens/sessions.

Track both, especially where resource servers cache or validate JWTs offline.

## 28. Reauthentication, Step-Up, and Session Revocation

Not every trigger demands killing the entire session. Sometimes **step-up authentication** or higher-assurance reauthentication suffices.

### 28.1. When Does Step-Up Make Sense?

- User transitions to a high-risk operation.
- Too much time passed since the last MFA event.
- Device posture or network risk shifted without confirmed compromise.
- Approving a privileged transaction needs authentication freshness.
- New policy requires a phishing-resistant factor for a specific action.

### 28.2. When Is Revocation More Appropriate?

- Suspected theft of session/cookie/token.
- Identity blocked or Leaver.
- Underlying grant/role no longer valid.
- Recovery factor compromised.
- Device lost control.
- Explicit logout-all-sessions event.

### 28.3. Step-Up Does Not Purge a Compromised Session

Forcing MFA on privileged actions curbs impact, yet a stolen session can keep hitting endpoints **that do not require step-up**. In serious security incidents, revoke sessions/tokens and run credential recovery—do not just ask for another OTP.

### 28.4. `auth_time`, Assurance, and Role Freshness

In OIDC, use `auth_time`, `acr`, `amr`, and `max_age` where supported by providers to judge freshness. **An ID token carrying `auth_time` does not automatically revoke access tokens.** Each PEP must enforce security state and assurance per policy.

## 29. Caching, Timing, and Propagation Guarantees

A major reason revocation isn't instantaneous is **caching** across issuers, gateways, apps, CDNs, authorization engines, DB pools, and replicas.

### 29.1. Residual Windows

One way to model them:

~~~text
Issued access token lifetime: 15 min
PDP entitlement cache TTL:    2 min
SCIM propagation delay:       variable
SaaS session invalidation:    provider-dependent
Active SSH session:           until terminated or disconnects

Cannot infer "revoke complete in 2 min"
from a single component's TTL.
~~~

If a PEP checks only token `exp`, residual exposure can approach the **remaining token lifetime**. If an SSH session lacks forced termination, exposure may **not be bounded by token TTL at all**.

### 29.2. Bounded Staleness

Define **maximum acceptable latency** by action risk rather than picking arbitrary TTLs:

- Low-risk reads may tolerate short caches.
- `role.grant`, `payment.approve`, PII exports, or production admin may need near-real-time state checks.
- PEPs must ingest invalidation events or query trusted sources for especially sensitive operations.
- When event channels fail, use fallback polling/readback and exception reporting.

### 29.3. Clock Skew

`exp`, `nbf`, `iat`, `auth_time`, `effectiveAt`, and `revokedAt` rely on trustworthy clocks/timezones. Token validation leeway must be **small and deliberate**; never widen leeway excessively to hide severe clock drift.

### 29.4. Consistency Differs from Availability

Adding online token introspection shrinks revoked-token acceptance windows while coupling resource servers to issuer availability. Design fail-safes, capacity, timeouts, circuit breakers, and outage runbooks rather than defaulting blindly to "fail open."

## 30. Audit Trails, Privacy, and Incident Evidence

Every revocation needs enough evidence to determine **cause, scope, initiator, decisions, each target, and when access actually stopped**.

### 30.1. Illustrative Event

~~~json
{
  "eventType": "SESSION_REVOCATION_REQUESTED",
  "revocationRequestId": "rev-8842",
  "sourceEventRef": "hris-leaver-1881",
  "reasonCode": "LEAVER",
  "subjectIdentityId": "person-1042",
  "relationshipId": "employment-A-1042",
  "tenantId": "tenant-a",
  "scope": "ALL_SESSIONS_FOR_RELATIONSHIP",
  "initiatorType": "TRUSTED_LIFECYCLE_WORKFLOW",
  "actorIdentityRef": "iam-lifecycle-processor",
  "effectiveAt": "2026-11-23T18:00:00+07:00",
  "acceptedAt": "2026-11-23T18:00:02+07:00",
  "identityVersion": 42,
  "policyRevision": "session-revocation-v5"
}
~~~

### 30.2. Illustrative Target Outcome

~~~json
{
  "eventType": "SESSION_REVOCATION_TARGET_OUTCOME",
  "revocationRequestId": "rev-8842",
  "targetSystemId": "finance-saas",
  "targetSessionRef": "non-secret-session-reference",
  "operation": "TERMINATE_SESSION",
  "result": "VERIFIED_DENIED",
  "lastAllowedObservedAt": "2026-11-23T17:59:40+07:00",
  "firstDeniedObservedAt": "2026-11-23T18:00:08+07:00",
  "verificationMethod": "SAFE_AUTHZ_PROBE",
  "verifiedAt": "2026-11-23T18:00:09+07:00",
  "evidenceRef": "audit-evidence-7721"
}
~~~

These are sample payloads, not rigid standard schemas. **Never assign `VERIFIED_DENIED` without confirmed measurements or evidence.**

### 30.3. Data to Keep Out of Logs

- Raw session cookies/session IDs usable for authentication.
- Access/refresh tokens, passwords, OTPs, private keys.
- Full ID tokens or signed assertions if replayable or exposing PII.
- Business/customer payloads unnecessary to prove revocation.
- Overly granular device fingerprints lacking privacy justification.

Use **non-authenticating correlation IDs**, evidence-store references, and retention/access controls.

### 30.4. Key Investigative Data

A typical audit question: "Were any requests PERMITTED after Leaver `effectiveAt`?" Correlate **HRIS event times, issuer revokes, PEP decisions, API/target action outcomes, clock skew, log ingestion delays, and session identities**. Reading a single `user.disabled=true` line is insufficient.

## 31. Reconciliation and Proving Access Has Ended

**Reconciliation** compares **desired session/access state** from IAM/JML against **observed session/token/role state**, while testing **effective authorization** where feasible.

### 31.1. Reconciliation Matrix

| Desired State | Observed / Effective State | Conclusion |
| --- | --- | --- |
| Session S1 revoked | S1 DENIED by PEP | **MATCH / VERIFIED_DENIED** |
| IdP session revoked | SaaS local session still ACTIVE | **RESIDUAL_SESSION** |
| Refresh grant revoked | Old access JWT still PERMITS | **TOKEN_RESIDUAL** |
| User Leaver | VPN tunnel remains connected | **NETWORK_SESSION_RESIDUAL** |
| PAM elevation expired | SSH session keeps admin rights | **PRIVILEGED_RESIDUAL** |
| Mover removed `SalesAdmin` | Old token keeps Sales rights | **ROLE_CLAIM_STALENESS** |
| Device revoked | Native client keeps refresh family | **DEVICE_GRANT_GAP** |
| User blocked | New login still creates sessions | **SESSION_CREATION_BYPASS** |
| SCIM disable acknowledged | SaaS API serves next request | **TARGET_ENFORCEMENT_GAP** |
| Target returns no state | Unknown whether access remains | **UNKNOWN**; never auto-mark PASS |
| Service decommissioned | Client credential still mints tokens | **ORPHANED_GRANT** |

### 31.2. Sources to Reconcile

- **HRIS/Identity Registry:** relationships, lifecycle statuses, `effectiveAt`.
- **IdP/Authorization Server:** OP sessions, client grants, token families, revocation/epochs.
- **Application session stores:** cookie-backed sessions and local grants.
- **SCIM/Target management APIs:** accounts, groups, roles, active flags.
- **API gateways/PDPs/PEPs:** token acceptance decisions and current permissions.
- **PAM/VPN/OS/DB:** active sessions, open connections, jobs/tunnels.
- **Cloud IAM/workload registries:** role sessions, clients, keys, and token issuance.
- **SIEM/Audit:** correlation, target actions, and exceptions.

### 31.3. "Revocation Tests" Must Be Safe

To verify a session is blocked, use **non-destructive checks**, such as calling an approved read-only API or test endpoint with proper permissions. Never run dangerous transactions just to prove an old token still works.

A 401/403 test must distinguish **invalid token, API outage, network failure, or unrelated resource denial**. Evidence must match the claim.

### 31.4. When Is It Complete?

A workflow completes with **VERIFIED_DENIED across all mandatory targets**, or **PARTIAL** with owner/SLA-tracked exceptions where platforms prevent full verification. Never report `SUCCESS` while security knows an RDP session remains open.

## 32. Incident Response: Compromised Tokens/Sessions

### 32.1. Indicators

- Tokens appearing in logs, repositories, or unauthorized locations.
- Session activity from unfamiliar locations/devices.
- Refresh-token reuse detected by the issuer.
- Concurrent use of one session from implausible regions.
- Unusual API calls under sensitive roles.
- User reporting a lost device or unrecognized login.
- Sessions continuing to execute past security blocks/Leavers.
- Fresh token issuances despite a revoked grant.

### 32.2. Response Procedure

1. Identify identity, issuer, client, target, tenant, and token/session scope.
2. Open an incident; preserve evidence without leaking secrets.
3. Apply **deny/security blocks** at PEPs/gateways wherever needed and feasible.
4. Revoke sessions, refresh families, and access tokens/grants per threat model.
5. Terminate related PAM/VPN/SSH or privileged sessions.
6. Audit MFA recovery methods, credentials/passwords, device trust, and delegated grants.
7. Review activity since suspected compromise: actions, data reads, role grants, persistence.
8. Rotate/rekey affected credentials and protect new token issuance.
9. Reconcile all targets; verify old tokens fail and no bypass paths remain.
10. Restore valid accounts/sessions per policy and close incident after review.

### 32.3. Never "Re-enable" Too Early

After revoking for compromise, allowing reauthentication with the old password, compromised MFA factor, or uncleaned device lets attackers open a new session right away. Recovery must follow **identity proofing/recovery and refreshed trust** per risk.

## 33. Case Study: Leaver in SSO + SaaS + API Ecosystem

An organization runs HRIS, OIDC IdP, a cookie-backed portal, SCIM-enabled ERP SaaS, and a JWT-protected API gateway.

### 33.1. Before Leaver

~~~text
Identity: person-1042
Employment relationship: employment-A-1042
IdP browser session: ACTIVE
Portal session: ACTIVE
ERP SaaS local session: ACTIVE
Refresh grant on mobile: ACTIVE
Finance API JWT: exp in 20 minutes
VPN: connected
~~~

### 33.2. Leaver Effective at 18:00

1. HRIS emits event; IGA verifies identity/relationship.
2. IGA records a versioned revocation command and raises security/epoch guards where supported.
3. IdP disables new logins and revokes sessions/grants per capability.
4. Portal deletes local sessions for the subject.
5. SaaS connector disables the user and calls separate session termination APIs if available.
6. Finance API gateway/PEP blocks old JWTs via current-state check/denylist.
7. VPN disconnects and confirms tunnel closure.
8. Audits log per-target outcomes; reconciliation probes high-risk paths.
9. One ERP local session remains ACTIVE → `RESIDUAL_SESSION`; security opens an exception and remediates.
10. Operations close properly only once required targets deny access or transparent exceptions are tracked.

### 33.3. Common Pitfall

Organizations declare "Offboarding complete" simply because the IdP shows disabled and SCIM returned 200, while the portal, VPN, and ERP retain live sessions. That is the **gap between control-plane completion and effective access**.

## 34. Case Study: Mover and Stale JWT Role Claims

**An** transfers from Sales to Finance at 09:15. An earlier JWT access token carries role `SalesAdmin` expiring at 10:00.

### 34.1. Without a Revocation-Aware PEP

The API verifies only signature and `exp`; from 09:15–10:00 An can still execute `sales.discount.approve` even though IAM removed the role.

### 34.2. With a Revocation-Aware PEP

IGA bumps `entitlementVersion` or updates deny policy; the Sales API checks version/current entitlements on sensitive actions. The old token is rejected or forced to reauthenticate.

### 34.3. Trade-Off

Checking live state carries network/cache/availability costs. If the organization accepts up to a 5-minute window, **measure and document it**; if privileged actions require immediate cutoff, a 45-minute offline JWT TTL cannot be used alone.

## 35. Session Revocation Test Matrix

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Logout current session | Current app cookie | Cookie/session invalidated; next request rejected |
| Stolen cookie reused | Server session revoked | No longer accepted |
| Logout one device | Other device holds separate grant | Only exact scope blocked |
| Logout all devices | Multiple clients/devices | In-scope sessions/grants handled |
| IdP logout | Another RP keeps local session | Gap detected; do not claim all revoked |
| OIDC back-channel | Valid logout token | RP invalidates matching local session |
| Forged logout token | Wrong issuer/audience/signature | Rejected and audited |
| Front-channel blocked by browser | RP never receives logout | Classified PARTIAL |
| SAML SLO target offline | SP session remains | Do not claim SLO complete |
| OAuth revocation 200 | Token nonexistent | Do not infer token was ever active |
| Refresh revoked | Unexpired old JWT | Resource denies per design or documents window |
| Refresh token replay | `R1` reused after rotation | Detected/handled per policy |
| Two refresh requests race | Same token sent concurrently | SDK/concurrency handled; detection not disabled |
| JWT wrong issuer | Signed by another issuer | Rejected |
| JWT wrong audience | API-A token sent to API-B | Rejected |
| JWT expired | Past `exp` | Rejected |
| JWT `jti` denied | Token already revoked | Rejected at PEP |
| Revocation store unavailable | Cannot determine state | Risk-aligned fail-safe |
| Cached introspection `active=true` | Token just revoked | Bounded TTL/invalidation; measure staleness |
| Leaver `effectiveAt` | Old login task runs late | Does not create a new session |
| Mover role change | Old-role token remains | Revoked action never PERMITTED |
| Owner-driven revoke | Entitlement removed | Session/resource loses that action |
| SCIM disable success | SaaS local session remains | `RESIDUAL_SESSION` |
| PAM JIT expiry | SSH session stays open | Terminated/revalidated per policy |
| VPN revoke | Tunnel connected | Disconnected and verified |
| WebSocket connection | Session revoked mid-stream | Closed / per-message revalidated |
| DB pooled connection | Credential revoked | Reuse/reconnect blocked per target capability |
| Service account retired | OAuth client token still used | Detected/revoked/expired and API verified |
| Bot uses old delegated user token | User Leaver | Out-of-policy tasks blocked |
| Duplicate revoke | Duplicate event | Idempotent; no duplicate audit side effects |
| Old event arrives late | Stale version | Does not resurrect session/permissions |
| Cross-tenant same username | Different relationships | Revokes only valid scope or expands per incident policy |
| Bulk revoke wrong target | Unauthorized caller | DENY |
| Revoked token behind alternate gateway | Backend bypasses main PEP | Blocked uniformly |
| API unreachable during verification | Cannot prove denial | `UNKNOWN`, exception |
| Key rotation | Stale JWKS cache | Bounded rollout and trust validation |
| Session ID in logs | Logs contain usable cookies | Test fails; redaction applied |
| Retest after reauthentication | Security block still active | Cannot open a new session |
| Access denied due to network error | Token wasn't verified | Never mark `VERIFIED_DENIED` |

### 35.1. End-to-End Test

~~~text
Authoritative event / user logout
  -> Revocation authority and scope validated
  -> Session/grant/identity version updated
  -> Commands delivered to IdP, RP, SaaS, API and PAM
  -> Revocation effects visible at all relevant PEPs
  -> Old session/token/connection denied or terminated
  -> No stale task can create unauthorized new session
  -> Evidence and residual exceptions recorded
~~~

A test checking only HTTP 200 from the revoke endpoint **is insufficient**; verify execution at targets and measure stale-token acceptance windows.

## 36. KPIs and Monitoring

| KPI | Meaning | Notes |
| --- | --- | --- |
| **Revocation request-to-apply latency** | Decision until targets report applied | Differs from effective denial |
| **Revocation-to-effective-denial latency** | Event until old requests are denied | Critical risk metric |
| **Residual sessions after Leaver** | Sessions surviving `effectiveAt` | Segment by IdP/SaaS/PAM |
| **JWT stale-token acceptance** | Revoked tokens still PERMITTED | Measure by token TTL/PEP |
| **Refresh-family compromise response time** | From replay alert to containment | Not just revoking one token |
| **SSO logout propagation coverage** | RPs supporting and executing logout | Never treat SLO as omnipotent |
| **SCIM deactivation effectiveness** | Disable + session/role outcome | Don't count 200s alone |
| **Session creation after block** | New logins despite blocked subject | PEP/issuer guard |
| **Long-lived privileged session count** | PAM/SSH/VPN left open post-revoke | Needs runtime termination |
| **Revocation event delivery lag** | Queue/cache/region delay | Track by failure domain |
| **UNKNOWN / unsupported targets** | Unverifiable targets | Assign owner and SLA |
| **Audit correlation completeness** | Subject, target, decision, outcome present | Zero raw secrets |
| **Revocation retry success** | Transient failures remediated | Don't hide persistent failures |
| **Cross-tenant scope errors** | Wrongly revoked or missed tenants | Check identity mapping |
| **Access-recertification triggered revokes** | Rights stripped post-review | Verify effective removal |
| **False-positive global logout rate** | Overly broad revokes causing outages | Reduce unnecessary disruption |

No single SLA fits every system. Organizations must define **latency thresholds by risk tier, platform capability, and JML trigger**, then measure against real evidence.

## 37. Implementation and Operations Checklist

| Question | Evidence |
| --- | --- |
| Have IdP, RP, SaaS, PAM, VPN, and API sessions been inventoried? | Session/target matrix |
| Are app cookies, IdP sessions, access tokens, and refresh tokens distinguished? | Architecture and token inventory |
| Is logout/revocation scope defined by user/device/client/tenant? | API contracts |
| Is identity linking using issuer+subject and relationship? | Identity registry |
| Is the authority of actors requesting revocation verified? | Authorization tests |
| Are revocation endpoints protected against CSRF/caller spoofing? | Backend PEP |
| Are sessions/credentials tracked across multiple browsers/devices? | Grant/session registry |
| Are distributed session stores and invalidations consistent? | Multi-node tests |
| Are TTL/idle/absolute timeouts appropriate? | Config and expiry tests |
| Do JWTs have early revocation mechanisms for sensitive privileges? | Denylist/epoch/current-state checks |
| Do APIs validate issuer, audience, signature, `exp`, and scope? | JWT/introspection tests |
| Is issuer RFC 7009 revocation behavior verified? | Provider capability tests |
| Are refresh-token families and replay handled? | Rotation tests |
| Is introspection cache staleness measured? | Test results and TTL policy |
| Are OIDC RP/back-channel logouts verified? | RP logout evidence |
| Is actual SAML SP SLO support confirmed? | SaaS capability matrix |
| Does SCIM disablement include session termination where needed? | Target readback |
| Are PAM/JIT/SSH/RDP/VPN active sessions terminated/handled? | Runtime termination tests |
| Are WebSocket/gRPC streams severed on revocation? | Streaming tests |
| Do non-human principals have separate trust/token/key revocation? | Workload inventory |
| Do cancelled Joiners purge preboarding sessions? | JML integration tests |
| Do Movers block stale role/tenant claims? | Resource-level authorization tests |
| Do Leavers block stale login tasks from creating new sessions? | Version/race tests |
| Are event source validation and idempotency enforced? | Message signing/version guards |
| Are SENT, APPLIED, VERIFIED_DENIED, and UNKNOWN distinguished? | State machine/audit schema |
| Is revocation scoped by risk without logging everyone out blindly? | Scoped policy |
| Are fallbacks defined when issuer/PDP/SCIM is unavailable? | Fail-safe runbooks |
| Are sessions/cookies/tokens checked after password/MFA resets? | Recovery tests |
| Are raw tokens/session IDs kept out of logs? | Privacy controls |
| Is session revocation tested across multi-region setups? | Propagation tests |
| Are SLAs, owners, and escalation defined for residual access? | Incident/remediation tracking |
| Are desired/observed/effective access reconciled? | Evidence dashboard |

## 38. Common Misconceptions

1. **"Logout means revoking all sessions on every device."** Scope depends on the app and supported mechanisms.
2. **"Disabling a user at the IdP instantly invalidates all API JWTs."** JWTs may be verified offline until `exp`.
3. **"SCIM `active=false` terminates SaaS sessions."** The two capabilities are not identical.
4. **"Deleting the browser cookie blocks stolen cookie copies."** The server must invalidate session state.
5. **"Revoking a refresh token kills all old access tokens immediately."** Depends on issuer and resource PEP.
6. **"OAuth RFC 7009 returning 200 proves all sessions closed."** It carries no such guarantee.
7. **"OIDC logout is the same as OAuth access-token revocation."** They are distinct mechanisms.
8. **"SAML SLO must work across every SP."** Vendor support and configurations vary.
9. **"Valid JWT signature means permissions remain valid."** Check audience, revocation, and current authorization.
10. **"Short-lived access tokens ensure instant revocation."** Unexpired tokens remain usable.
11. **"Revoking a JIT grant auto-closes SSH/RDP sessions."** Separate termination/reauthorization is needed.
12. **"PAM recording blocks actions automatically."** Recording is evidence, not a PEP.
13. **"Session revocation rolls back already-committed commands."** Separate business compensation is required.
14. **"A Mover user must log out of all apps."** Depends on permissions and risk; targeted revocation often suffices.
15. **"Leavers can just wait out token TTLs."** Sensitive privileges may require immediate cutoff.
16. **"Refresh-token rotation never hits races."** Concurrency must be managed.
17. **"Caching `active=true` doesn't affect revocation speed."** It introduces staleness.
18. **"With CAEP/RISC, every SaaS revokes in real time."** Receivers must support and enforce signals.
19. **"An event sent means the target received and applied it."** Delivery/outcome/readback are required.
20. **"Session IDs are just metadata so logging raw values is fine."** They are typically sensitive bearer credentials.
21. **"Closing the browser kills WebSockets and background jobs."** Active streams/jobs can persist.
22. **"Service principals lack human sessions so they need no revocation."** They have tokens, certs, grants, and connections.
23. **"A `jti` denylist covers all tokens."** Tokens may lack `jti`, come from multiple issuers, or hit caches.
24. **"Once a user is locked, queued old tasks can't create sessions."** Gate session creation on current state.
25. **"TARGET UNKNOWN can count as SUCCESS if no error occurred."** Unverified is not verified.
26. **"Rotating signing keys is the best way to log out one user."** Massive blast radius and complexity.
27. **"Any 401 proves the token was revoked."** Could reflect network/config/different endpoint failures.
28. **"Reauthentication clears a security incident automatically."** Recovery requires authorization and refreshed trust.
29. **"Revoking an entitlement equals revoking a session."** Each layer has distinct state and lifetime.
30. **"A dashboard showing 100% dispatched means all access is gone."** Verify effective access.

## 39. Self-Assessment Questions

1. How does session revocation differ from logout, session expiration, and entitlement removal?
2. Why does one person hold multiple sessions across IdP, RPs, SaaS, VPN, and PAM?
3. Distinguish cookie-backed sessions, JWT access tokens, and refresh tokens.
4. Why isn't deleting a cookie enough to stop a stolen session cookie?
5. Under what circumstances can a validly signed JWT still PERMIT after IdP revocation?
6. Name at least three strategies to revoke JWTs before `exp` and their trade-offs.
7. How do RFC 7009 and RFC 7662 serve different objectives?
8. Why can a revocation endpoint return 200 when the token does not exist?
9. Does revoking a refresh token always invalidate existing access tokens immediately?
10. How does refresh-token rotation detect replay?
11. How do OIDC RP-initiated, front-channel, and back-channel logout differ?
12. Why isn't an OIDC logout token an access token?
13. What limitation does SAML SLO face when an SP is offline?
14. Why doesn't SCIM user disablement prove SaaS sessions are blocked?
15. During Mover, how do you handle JWTs still carrying old roles?
16. During Leaver, why must old login tasks be blocked from creating new sessions?
17. An employee holds two relationships: how do you revoke only the right tenant/roles?
18. A PAM JIT grant expires while an SSH session stays open: how is that handled?
19. Must an authenticated WebSocket check for revocation after connecting?
20. Why doesn't stopping a service pod revoke its OAuth client credentials?
21. What distinguishes control-plane `APPLIED` from data-plane `VERIFIED_DENIED`?
22. How do you design idempotency and versioning for out-of-order revocation events?
23. When introspection is unavailable, what risks come with "fail open"?
24. In stateful Spring Security, what does `HttpSession.invalidate()` handle and what does it miss?
25. In a Spring Security JWT Resource Server, what must be added to revoke JWTs early?
26. Which audit fields are needed to investigate a PERMIT request after Leaver?
27. Distinguish desired, observed, and effective session state in reconciliation.
28. Give three key negative tests for SSO logout, token caches, and PAM.
29. Why must raw session IDs or tokens never be logged?
30. Which KPIs reflect real revocation effectiveness better than counts of dispatched commands?

## 40. Key Takeaways

**Session revocation** is the process of **invalidating the ability to continue using an issued session or access state**, scoped accurately to **identity, client, device, tenant, employment relationship, privilege, and time**. Distinguish **logout, server-session invalidation, OAuth grant/refresh-token revocation, blocking JWT access tokens, OIDC/SAML logout, removing RBAC entitlements, and terminating PAM/SSH/VPN/streaming connections**. No single mechanism governs every access path by default.

Within IAM **Joiner–Mover–Leaver**, **HRIS/identity registries** establish lifecycle basis, **IdP/SSO** governs logins/grants, **SCIM/APIs** manage portions of accounts/roles, **RBAC/ABAC/PBAC and PEPs** decide whether operations remain permitted, and **PAM, event-driven revocation, auditing, and reconciliation** close and verify residual access. **Disabling an account does not mean all sessions closed; revoking refresh tokens does not guarantee old JWTs stopped working; dispatching a command does not prove resources DENY.** Sound design requires **clear scope and authority, race/replay defenses, cache synchronization, handling open connections, bounded residual windows, `VERIFIED_DENIED` evidence, and explicit accountability for every exception**.
