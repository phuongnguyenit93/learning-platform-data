# Refresh Tokens in OAuth 2.0, OIDC, and IAM Identity Lifecycle

> **Chapter: OAuth and OIDC.** A **refresh token** is a credential issued by an Authorization Server (AS) to a client to request a **new access token** when the previous access token expires or is no longer suitable. It sustains application usability without forcing users to log in repeatedly for every API call. Yet if a refresh token is stolen, an attacker can keep minting new tokens. Therefore, in IAM under **Joiner–Mover–Leaver**, refresh token governance must tie into sessions, clients, permission scopes, identity status, rotation, replay detection, revocation, and auditing.

## Learning Objectives

After this lesson, you can:

1. Distinguish **refresh tokens**, **access tokens**, **ID tokens**, IdP login sessions, and local application sessions.
2. Explain when an Authorization Server issues refresh tokens, how **`refresh_token` grant** works, and constraints on clients, scopes, lifetimes, and policies.
3. Design **refresh token rotation**, anti-replay, reuse detection, concurrency handling, and lost network response recovery.
4. Select token storage and protection strategies by client type: backend/confidential clients, SPAs, mobile apps, and desktop apps.
5. Analyze the impact of **Joiner–Mover–Leaver**, SSO, SCIM, RBAC/ABAC, session revocation, and residual access.
6. Build a test matrix, reconciliation plan, operational metrics, and audit evidence for the refresh token lifecycle.

## 1. What Problem Does a Refresh Token Solve?

Suppose an employee logs into a work management app at 08:00. The app receives a short-lived access token to call APIs. When that token expires, the user does not necessarily need to re-enter passwords and MFA if the client holds a valid refresh token and the Authorization Server still permits its use.

Common flow:

1. The user authenticates at the IdP/Authorization Server per policy.
2. The client receives an access token and **may** receive a refresh token if client type, grant, scope, and policy permit.
3. The client uses the access token to call a Resource Server.
4. When needed, the client sends the refresh token to the **Authorization Server's token endpoint**, never sending it as a credential to business APIs.
5. The Authorization Server validates the token, client, and current conditions, then may issue a new access token; some configurations also issue a new refresh token.
6. When a refresh token expires, is revoked, or is no longer accepted, the client must handle the error and may need to restart authorization/reauthentication.

**Key point:** a refresh token does not directly grant API access. It grants the capability to **request another access token**, controlled by the Authorization Server.

### Distinguishing Components

| Component | Where Used? | Purpose | Limitations to Remember |
| --- | --- | --- | --- |
| **Access token** | Intended Resource Server/API. | Authorizes API calls per scope, audience, and policy. | Time-bounded; does not represent an endless login session. |
| **Refresh token** | Authorization Server's token endpoint. | Requests new access tokens when permitted. | Sensitive credential; never send to business APIs or logs. |
| **ID token (OIDC)** | OIDC Relying Party/Client. | Conveys authentication outcome and subject info per OIDC contract. | Never use arbitrarily as an access token; refresh does not mean reauthentication. |
| **IdP/SSO session** | IdP / OpenID Provider. | Maintains centralized login state. | Can expire independently of refresh tokens. |
| **App session** | The RP/SP application itself. | Maintains app session, often via cookie or session store. | Can outlive the IdP session unless synchronized/revoked. |

Example: a web app has a valid local session, an expired refresh token, and an access token with a few minutes left. The app can use the current token per policy until it expires, yet **cannot assume** it can fetch a new one. Conversely, a successful refresh does not prove the user just completed MFA.

## 2. How Refresh Tokens Appear in OAuth 2.0 and OIDC

**OAuth 2.0** is an authorization framework among clients, Authorization Servers, and Resource Servers. **OpenID Connect (OIDC)** adds an authentication/identity layer on top of OAuth 2.0. Refresh tokens are an OAuth mechanism; OIDC can use them in appropriate flows.

### Core Roles

| Role | Responsibility |
| --- | --- |
| **Resource Owner / User** | Subject delegating access or participating in authentication, depending on context. |
| **Client** | Application receiving and using tokens under an approved grant. |
| **Authorization Server (AS)** | Issues, validates, and revokes access/refresh tokens per policy. |
| **Resource Server (RS)** | API validating access tokens and enforcing resource access decisions. |
| **OpenID Provider (OP)** | In OIDC, the party authenticating users and issuing ID tokens to RPs. |

One IdP product may act as both Authorization Server and OpenID Provider, yet the concepts are not identical.

### Token Acquisition and Renewal Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server / IdP
    participant API as Resource Server
    U->>C: Open application
    C->>AS: Authorization Code + PKCE (when used)
    AS->>U: Login/MFA if needed
    U-->>AS: Complete
    AS-->>C: Authorization code
    C->>AS: Exchange code with client binding
    AS-->>C: Access token (+ refresh token if issued)
    C->>API: Access token
    API-->>C: Result after permission checks
    Note over C,AS: Access token expired or needs renewal
    C->>AS: grant_type=refresh_token + refresh token
    AS->>AS: Validate client, token, expiry, grant, and policy
    AS-->>C: New access token (+ new refresh token if rotated)
    C->>API: New access token
    API-->>C: Result per current permissions
~~~

*Illustrative flow. How clients authenticate and how tokens are bound depend on client type, protocol, and policy. Refresh tokens are not required to be issued in every flow.*

### Example Request to the Token Endpoint

Simplified HTTP representation with masked values; exact endpoints vary by provider:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REDACTED&client_id=work-app
~~~

If the client is **confidential**, it must use the **client authentication** mechanism required by the Authorization Server, such as a protected client secret, `private_key_jwt`, or mTLS per configuration. The HTTP snippet above **does not** depict full client authentication and is not a template for every system.

A successful response may look like:

~~~json
{
  "access_token": "REDACTED_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "REDACTED_NEW_REFRESH_TOKEN",
  "scope": "profile tasks.read"
}
~~~

When **rotation** is enabled, the server issues a new refresh token replacing the used one; the client must store and update the new token safely. In other deployments, the response may **omit** a new `refresh_token` field. Do not assume the response always includes an ID token, or that the new access token always retains the exact same permissions as before.

### OIDC and `offline_access`

In OIDC, the **`offline_access`** scope signals a request for access when the user is not present; acceptance depends on the OpenID Provider's rules and policies, including consent/authorization conditions where applicable. **Requesting `offline_access` does not guarantee the client will receive a refresh token.** Equally, holding a refresh token does not entitle a user to retain access past their termination date.

Some clients receive refresh tokens without the exact same scope or OIDC setup as above, depending on the Authorization Server and supported grants. Verify the documentation and configuration of the target system.

## 3. Lifecycle of a Refresh Token

A refresh token may pass through internally modeled states such as:

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Client permitted to use
    ACTIVE --> ROTATED: Refresh succeeded and new token issued
    ACTIVE --> EXPIRED: Absolute or idle timeout reached
    ACTIVE --> REVOKED: Revoked by user/admin/policy
    ACTIVE --> COMPROMISED: Reuse or leak signal
    ROTATED --> REUSE_DETECTED: Old token presented again
    REUSE_DETECTED --> FAMILY_REVOKED: Handled per rotation policy
    COMPROMISED --> FAMILY_REVOKED: Entire grant/token family evaluated
    ROTATED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    FAMILY_REVOKED --> [*]
~~~

This is an **internal governance model**, not mandatory standard state names of OAuth or any specific Authorization Server. Systems can store token hashes, grant IDs, and token family states instead of raw token strings.

### Attributes to Manage

| Attribute | Purpose |
| --- | --- |
| **Grant/authorization reference** | Identifies the underlying authorization so the whole grant can be withdrawn when needed. |
| **Client ID and client type** | Prevents tokens from being used by unauthorized clients. |
| **Subject/identity mapping** | Links the token to the right person and JML state. |
| **Issuer, tenant, audience/resource** | Prevents misuse across wrong sources or resource boundaries. |
| **Permitted scope** | Bounds new token privileges; prevents expanding beyond approved rights. |
| **`IssuedAt`/`LastUsedAt`/`ExpiresAt`** | Tracks validity, idle/absolute lifetimes. |
| **Rotation family/generation** | Traces token chains and detects reuse of old tokens. |
| **Sender-binding reference (if any)** | Verifies the token is presented by the bound holder/key/certificate. |
| **Revocation reason/`sourceVersion`** | Supports Leaver, security incidents, and auditing. |

### Common Lifetimes

**Access token lifetime**, **refresh token lifetime**, **idle/inactivity expiry**, **absolute expiry**, and **IdP session lifetime** can all differ. No single fixed value fits every case:

- **Short-lived access tokens** limit how long a leaked token works, yet do not solve immediate revocation alone.
- **Idle-timeout refresh tokens** expire if unused for a configured period.
- **Absolute-lifetime refresh tokens** expire even if actively used; rotation must not indefinitely extend past the server's ceiling.
- **Expired IdP sessions** may force reauthentication on new authorization requests; valid refresh tokens may still be accepted or rejected by policy depending on the system.
- **`EmploymentEndAt`/`LeaverEffectiveAt`** is a business milestone enforced by policy to stop access regardless of remaining token TTL.

To claim “logging out of the IdP revokes refresh tokens too,” an organization must **implement and test that policy**, never inferring it from the word logout alone.

## 4. Refresh Token Rotation and Reuse Detection

**Refresh token rotation** is a mechanism where on each valid refresh, the Authorization Server issues a subsequent refresh token and invalidates the one just spent. Presenting a superseded token again signals either token copying or a concurrency bug.

### Why Is Rotation Needed?

Suppose refresh token `R1` is stolen. If `R1` can be reused endlessly, an attacker can keep minting access tokens indefinitely without knowing the password. With rotation:

1. Legitimate client presents `R1`.
2. AS issues access token `A2` and refresh token `R2`, marking `R1` spent/invalid.
3. If `R1` is presented again, AS detects **reuse** and reacts per policy.
4. Depending on the model, AS can revoke the **active token family/grant** to stop whoever holds a token from renewing further.

~~~mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant X as Party Holding Copy of R1
    C->>AS: Refresh(R1)
    AS->>AS: R1 spent, mint R2
    AS-->>C: Access A2 + Refresh R2
    X->>AS: Refresh(R1) again
    AS->>AS: Detect R1 reuse
    AS-->>X: Reject
    AS->>AS: May revoke active family/grant per policy
    Note over C,AS: Client may need to re-login/re-authorize
~~~

**Rotation cannot by itself identify which party is legitimate** when reuse is detected. The AS knows reuse occurred, not necessarily whether the victim or the attacker spent `R1` first. Thus, incident policies, risk bounds, alerting, and clean re-login UX are needed.

### Reuse from Concurrency Bugs Is Also Real

Not every reuse stems from an attack:

- Two requests in the same app see an expired access token simultaneously and both spend `R1`.
- Client sends refresh, AS mints `R2`, yet the response drops; client retries `R1`.
- Multiple instances of an app share a refresh token store without locking.
- Client fails to persist `R2` to storage, restarts, and reuses `R1`.

If family-wide revocation triggers whenever `R1` reappears, **client race conditions can force legitimate users to re-login**. This trade-off must be accounted for in design; never disable reuse detection to “fix” concurrency bugs.

### Designing Rotation-Safe Clients

1. **Single-flight refresh:** for a given user/client/session, allow only one refresh operation at a time.
2. **Atomic update:** persist the new refresh token and version/generation consistently so two workers never overwrite `R2`/`R3`.
3. **Compare-and-set/lease:** if multiple instances serve one session, coordinate via locking or a centralized token manager.
4. **Deliberate timeout handling:** if a response drops, do not blindly retry the old token assuming safety; check whether the provider's API supports recovery, idempotency, or grace handling.
5. **Handle `invalid_grant` cleanly:** avoid infinite refresh loops; transition to reauthentication and log the event appropriately.
6. **Never log `R1`/`R2`:** use token references, fingerprints, or masked identifiers for debugging.

Some Authorization Servers provide a short tolerance window or dedicated mechanism for valid retries. If present, understand its **exact semantics and replay risk**; never invent an arbitrary client-side “grace period” that defeats reuse detection.

## 5. Sender-Constrained Refresh Tokens and Theft Protection

A **bearer refresh token** can be used by anyone holding the string unless extra bindings apply. One way to strengthen protection is **sender-constraining**, tying token usage to a client's key or certificate.

| Mechanism | Concept | Limitations |
| --- | --- | --- |
| **Refresh token rotation** | Replaces spent token on every valid use; detects reuse. | Requires concurrency control; cannot tell who holds the token. |
| **DPoP (Demonstrating Proof of Possession)** | Client proves key possession when presenting a DPoP-bound token. | Must verify proofs, key bindings, replay, and key management; cannot stop full device compromise. |
| **mTLS sender-constrained token** | Binds token to a client certificate per protocol/config. | Suited to environments supporting certificate management and mTLS connections. |
| **Client authentication** | Confidential client proves identity to AS at token endpoint. | Does not replace protecting stolen tokens; requires managing client secrets/keys. |
| **Protected token storage** | Reduces risk of theft from browsers, logs, or disk. | Does not replace rotation, issuance/revocation policy, and abuse detection. |

For **public clients**, which cannot safeguard a client secret like a confidential backend, modern security policy typically requires replay protections such as **rotation** or **sender-constraining** when issuing refresh tokens. Exact implementation must follow the security profile and capabilities of the chosen Authorization Server.

**PKCE does not bind refresh tokens in place of rotation.** PKCE primarily protects authorization code exchange in applicable flows; a stolen refresh token still needs dedicated controls against unauthorized use.

### Scope and Resource Binding

Refresh tokens must bind to permitted scopes/permissions and Resource Servers; refreshing **must never turn a narrow grant into broader privileges** simply because the client requests new scopes.

For example, `R1` granted for `tasks.read` must not mint an access token with `payroll.admin` without valid authorization and policy. Moving into a sensitive role may require approvals, stronger authentication, or a fresh authorization flow rather than adding scopes during a refresh request.

## 6. Storing Refresh Tokens by Client Type

Since refresh tokens outlive access tokens, theft impact can be greater. Storage depends on application type and trust boundaries.

### Confidential Server-Side Client

Backend apps can store refresh tokens **server-side** in a secret vault or encrypted store, scoped strictly by user/session/client with tight access controls. The browser holds only a **secure session cookie**, never receiving refresh tokens unnecessarily.

The **Backend for Frontend (BFF)** pattern keeps tokens away from frontend JavaScript:

~~~mermaid
flowchart LR
    BR["Browser<br/>HttpOnly Secure session cookie"] --> BFF["Backend for Frontend<br/>session validation"]
    BFF --> VAULT["Protected token store<br/>refresh token"]
    BFF --> AS["Authorization Server<br/>token endpoint"]
    BFF --> API["Resource Server<br/>access token"]
    AS --> BFF
~~~

**BFF does not eliminate all risks.** You still need cookie protections, CSRF defenses, session fixation protections, XSS/SSRF defenses, token-store access control, and safe on-behalf-of logic. The BFF must also handle rotation and concurrent refreshes safely.

### Browser-Based Single-Page Application (SPA)

JavaScript in an SPA is a challenging environment for keeping long-lived secrets. If a refresh token is readable by JavaScript, XSS or compromised third-party scripts can steal or abuse it.

Options to evaluate:

- Prefer BFF architecture or server-side token storage where feasible.
- If the provider issues refresh tokens directly to browser public clients, require rotation or sender-constraining and tight lifetime/scope bounds.
- Never assume `localStorage` is safe storage for refresh tokens; an XSS flaw can read any JavaScript-accessible store.
- Keep tokens out of URLs, browser history, analytics, error reports, console logs, and uncontrolled cross-origin messages.
- Control third-party scripts and Content Security Policy per design, without treating them as replacements for token protection.

### Mobile and Desktop Applications

Native clients can use OS-provided secure storage where appropriate, yet still face malware, rooted/jailbroken devices, backups, and inter-app data sharing. Verify:

1. Tokens bind properly to the application/client ID and account.
2. Data uses platform-protected storage; never store plaintext in easily copied locations.
3. Logout, device loss, and user switching trigger proper token deletion/revocation.
4. Refresh tokens are not synced to other devices outside policy.
5. Concurrent refreshes are coordinated and rotation survives crashes cleanly.

### Authorization Server Storage

On the AS side, manage grants, states, and reuse-detection evidence. Where design allows, the AS can store **hashes/token references** rather than raw bearer tokens to reduce breach impact. **Clients must still be able to present a valid credential** when using refresh tokens; an irreversible hash alone cannot act as the client's token unless a specific protocol is designed that way.

## 7. Relationship to SSO Sessions, OIDC, and Reauthentication

**A refresh token is not an IdP login session.** The two can be linked by Authorization Server policy, yet their lifecycles do not automatically match.

### Common Scenarios

| Event | IdP/SSO Session | Refresh Token | What to Verify |
| --- | --- | --- | --- |
| Successful login | May create IdP session. | May be issued per grant/policy. | Right client, scope, subject, lifetime. |
| Browser closed | Session cookie may persist or drop per config. | May remain in backend/native client. | Session behavior upon reopening app. |
| IdP session expired | Requires reauthentication for new IdP interactions. | May stay valid or be constrained by policy. | Does AS permit continued refreshes? |
| Logout at one app | App session destroyed per design. | May require separate revocation. | Do tokens linger at client/server? |
| Global logout per policy | Scoped sessions must end. | May require revoking grant/refresh token family. | Was revocation effective on each channel? |
| MFA reset or security incident | May force reauthentication. | May require revoking all related grants. | Can any old refresh token still work? |
| Leaver effective | No new logins allowed. | Must be blocked from minting new access against policy. | Do apps/APIs still hold old access/sessions? |

### Refresh Does Not Mean the User Just Reauthenticated

In OIDC, a refresh token grant can yield new tokens per provider capabilities and rules. However:

- A client successfully exchanging a refresh token **does not prove the user just entered a password, used a passkey, or passed MFA**.
- Never update the user's **authentication time** to the refresh timestamp as if fresh interactive authentication happened.
- For sensitive resources requiring recent authentication or phishing-resistant MFA, the RP/Resource Server must inspect trusted auth context and force reauthentication/step-up flows as needed.
- A newly minted ID token (if issued) does not automatically make HR attributes, roles, or managers up to date; verify data provenance and freshness.

For instance, an employee holding yesterday's refresh token should not receive production admin rights this morning **just because a refresh succeeded**. PAM/step-up policies and approvals must be checked separately.

## 8. Refresh Tokens and Joiner–Mover–Leaver

In identity lifecycle governance, HR/contract sources and IAM/IGA decide **who remains eligible**, while the Authorization Server decides **which tokens remain acceptable**. Both layers must connect via reliable events and policies.

| Event | Refresh Token Risk | Expected Control |
| --- | --- | --- |
| **Joiner before activation date** | Client receives refresh token before identity is permitted business access. | Block grant issuance/usage against policy; permit only limited approved onboarding scopes. |
| **Eligible Joiner** | Token linked to wrong user/tenant or overly broad scope. | Verify identity proofing, account mapping, client, scope, lifetime, and MFA. |
| **Mover changing departments** | Refresh keeps minting access tokens with old roles/scopes. | Recompute authorization, revoke or update grants when needed; block residual entitlements. |
| **Mover to privileged role** | Old refresh silently mints new admin-scoped tokens. | Never auto-elevate scopes/assurance; enforce approvals and step-up/PAM per policy. |
| **Suspension** | Token still grants access after suspension decision. | Block new refreshes, handle old access tokens/sessions, record effective time. |
| **Effective Leaver** | Refresh token still works despite disabled IdP user. | Revoke grant/family, block new tokens, reconcile APIs and target accounts. |
| **Rehire** | Resurrecting grants, tokens, or scopes from prior employment. | Link identity to the right person; issue new grants and rights for current role. |
| **Contractor expiry** | Token works past contract end date. | Enforce `endAt` in issuance/usage decisions and revoke on time. |

### Joiner: Staging Accounts Does Not Mean Issuing Tokens

IdP/SCIM may create accounts ahead of the start date. Yet **pre-provisioning does not confer automatic authority to issue refresh tokens usable against business APIs**. If new hires are allowed to enroll MFA or sign onboarding docs before day one, limit access scopes and lifetimes explicitly per policy.

An important test is: can a `PENDING_ACTIVATION` user spend an old refresh token to obtain access tokens for business APIs? If so against policy, review state sources and how the AS checks grants.

### Mover: Addressing Entitlement Drift and Stale Scopes

Suppose Lan moves from support to accounting:

1. HR updates her department with an effective date.
2. IAM recomputes roles and entitlements under RBAC/ABAC.
3. IdP/SCIM updates accounts and groups across relevant targets.
4. The Authorization Server must evaluate whether the active refresh grant remains suitable; if not, revoke or restrict minting new tokens per policy.
5. The Resource Server still checks authorization at usage time, since **unexpired already-issued access tokens** may hold old permissions.

Do not assume changing department in HR automatically invalidates refresh tokens. That requires explicit integration and rules.

### Leaver: Revoking Refresh Tokens Is Insufficient If Access Tokens Remain Valid

When a Leaver takes effect, the workflow should:

1. Verify the event from the authoritative source: `identityId`, effective timestamp, and `sourceVersion`.
2. Disable/suspend new logins per policy across IdP and apps.
3. **Revoke the departing user's refresh tokens and related grants** per Authorization Server capabilities.
4. End IdP sessions and RP/SP sessions where possible, handling local auth and standalone credentials.
5. Revoke permissions/accounts in target systems via SCIM/connectors/APIs and verify actual state.
6. Assess issued-but-unexpired access tokens; enforce status checks, revocation/denylists, or TTL bounds aligned with revocation SLAs.
7. Reconcile evidence per application/API, explicitly reporting paths not yet verifiable or immediately revocable.
8. Prevent stale Joiner/Mover retries from re-issuing grants or re-enabling rights under outdated `sourceVersion`s.

**Blocking new refreshes stops future access tokens from being created, not automatically revoking unexpired access tokens.** This distinction is crucial when cutting residual access.

## 9. Revocation, Introspection, and Effective API Permissions

OAuth provides mechanisms and profiles for revoking or inspecting tokens; however, **effectiveness depends on whether every component actually integrates them**.

### Token Revocation

A client can send a request to the **revocation endpoint** when supported by the Authorization Server per protocol/config. Illustrative example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: login.example.org
Content-Type: application/x-www-form-urlencoded

token=REDACTED_REFRESH_TOKEN&token_type_hint=refresh_token
~~~

Real requests require client authentication per Authorization Server rules. By protocol design, a successful revocation response **is not proof** that all access tokens, cookies, or sessions across every app have been destroyed. Impact on sibling tokens or token families depends on policy and product; verify through testing.

### Token Introspection

For access tokens checked via **introspection**, the Resource Server can ask the Authorization Server about token status. Post-Leaver access prevention depends on:

- Does the Resource Server actually run introspection or equivalent status checks?
- Does introspection report the token inactive once the grant/identity is revoked?
- Does the API cache `active=true` results for too long?
- Are any API paths still verifying JWTs offline without checking Leaver status?
- Are scopes, audiences, and resource authorization checked independently?

### Comparison Table

| Verification Path | What It Can Do | What It Does Not Guarantee Without Extra Controls |
| --- | --- | --- |
| AS rejects refresh token | Stops minting new access tokens via that refresh grant. | Old tokens at APIs expire immediately. |
| Revoke grant/token family | Terminates refresh tokens within policy scope. | App-local sessions, PATs, or API keys in other apps are gone. |
| API-side introspection | API can update decisions from server state. | Every API calls introspection or caches briefly enough. |
| Offline JWT validation | API verifies signature and expiry without calling AS directly. | Immediate revocation when HR emits Leaver. |
| SCIM `active=false` | Apps update User/Group status per capability. | Access tokens, sessions, or non-SCIM credentials are invalidated. |
| RP/SP logout | Destroys sessions within supported logout scope. | All other clients' tokens are revoked. |

**Revocation must be understood as changing the state of a credential/grant within a defined scope**, not an ecosystem-wide kill switch for all access.

## 10. Designing AS Refresh Grant Checks Around JML

To avoid minting tokens from stale HR states, the Authorization Server or supporting policy engine needs a trusted source of **current lifecycle and entitlement status**.

The pseudocode below illustrates conceptual checks:

~~~text
refresh(request):
    client = authenticateOrValidateClientByType(request)
    grant = resolveRefreshGrant(request.refreshToken)

    if grant is absent or grant.revoked or grant.expired:
        return OAUTH_ERROR("invalid_grant")
    if not grant.belongsTo(client.id):
        return OAUTH_ERROR("invalid_grant")
    if grant.senderConstrained and not validSenderProof(request, grant):
        return DENY_AND_AUDIT
    if grant.isRotatedOrReused:
        handleReuseAccordingToPolicy(grant.familyId)
        return OAUTH_ERROR("invalid_grant")

    identity = resolveIdentityByTrustedSubject(grant.issuer, grant.subject)
    current = loadTrustedLifecycleState(identity.sourceKey)

    if current is unavailable:
        return applyDocumentedRiskPolicyWithoutPrivilegeEscalation()
    if current.status in [TERMINATED, SUSPENDED]:
        revokeGrantFamily(grant.familyId)
        return OAUTH_ERROR("invalid_grant")
    if now() < current.accessActivationAt:
        return OAUTH_ERROR("invalid_grant")
    if current.endAt exists and now() >= current.endAt:
        revokeGrantFamily(grant.familyId)
        return OAUTH_ERROR("invalid_grant")

    allowed = intersection(
        grant.originallyApprovedScopes,
        currentPolicyAndApprovals(identity, client)
    )
    if allowed is empty or grant.noLongerAuthorized:
        revokeGrantAsPolicyRequires(grant)
        return OAUTH_ERROR("invalid_grant")

    result = atomicallyIssueAccessAndRotateIfConfigured(
        grant,
        client,
        allowed
    )
    writeAuditWithoutSecrets(grant, current.version, result)
    return result
~~~

**This is pseudocode for learning design, not complete OAuth implementation code.** It omits full grant types, authentication context checks, key-possession protocols, transactions, and error details. A production system need not query HR directly on every refresh; it can rely on a **trusted, sufficiently fresh** IAM/Policy Engine state with outage handling designed.

### Three Separate Checkpoints

1. **Authorization Server:** can new tokens still be minted from that grant?
2. **Client:** does it hold and spend refresh tokens cleanly without rotation races or credential leaks?
3. **Resource Server:** are received access tokens valid and authorized for the current action/resource?

A test proving only (1) **does not** prove (2) and (3) are secure.

## 11. Error Handling, Timeouts, and Concurrency

Real applications routinely refresh access tokens at or near expiration. Poor error handling can corrupt refresh token families, loop endlessly, or trigger unauthorized request storms.

| Situation | Possible Cause | Desired Behavior |
| --- | --- | --- |
| `invalid_grant` | Token expired, revoked, wrong client binding, or already superseded. | Stop using broken token; trigger reauthorization/login and audit per risk. |
| `invalid_client` | Confidential client failed authentication with AS. | Fix client config/credentials; do not loop with wrong secret. |
| Connection timeout | AS may have completed rotation while client missed the response. | Do not retry blindly; use AS-supported recovery/idempotency to avoid false reuse. |
| Two requests refresh together | Multi-tab, multi-thread, multi-pod sharing `R1`. | Single-flight, locking, or centralized token manager with CAS on new generation. |
| Server returns 5xx/rate limit | System overloaded or degraded. | Bounded backoff; avoid request storms. |
| Leaver mid-refresh | HR/IAM state changes during in-flight transaction. | Check version and policy at issuance, then reconcile active tokens/rights. |
| Scope changed after Mover | Old grant no longer matches current rights. | Downscope or revoke; require new grant with approvals when needed. |
| Device lost or app uninstalled | Token on device may be out of control. | Revoke grant/session server-side; never rely on app uninstallation. |

### Pattern for Storing Refresh Tokens with Generations

A server-side token manager can use a logical structure:

~~~json
{
  "sessionRef": "session-882",
  "identityId": "ID-LAN-2041",
  "clientId": "work-app-bff",
  "tokenFamilyRef": "family-31",
  "generation": 7,
  "refreshTokenSecretRef": "vault://work-app/session-882/refresh",
  "lastRotatedAt": "2026-12-01T09:05:00+07:00",
  "state": "ACTIVE"
}
~~~

This is illustrative data, **not an OAuth/OIDC schema**. `secretRef` must reference an access-controlled secret store, never a public URL serving bearer tokens. Across multiple instances, combine transactional updates/locks so two nodes never spend the same generation simultaneously.

## 12. Refresh Tokens for Workloads and Service Accounts

Machine identities can use the **client credentials grant**, workload federation, mTLS, or similar mechanisms. **In standard `client_credentials` flows, refresh tokens are typically not issued**, because the client can authenticate directly via its credentials/trust relationship to obtain a new access token.

Do not issue refresh tokens just to “keep a session” for service accounts without genuine need or proper mechanisms. More important controls are:

- Verify the workload actually exists along with its service owner, deployment environment, and trust relationship.
- Limit audience, scope, resources, access token lifetime, and permissions per least privilege.
- Use short-lived credentials, workload identity federation, or rotation as supported by the platform.
- Revoke service principals, secrets/certificates, and grants when the workload retires or changes owner per policy.
- Do not tie a developer's departure to **auto-deleting every production service account**; transfer ownership and rotate secrets the departing person knew.

**Do not apply human identity-proofing paperwork to “verify a machine.”** For workload identities, verify issuer provenance, deployment, owner, and technical attributes of the machine principal.

## 13. Testing Refresh Tokens

Tests must cover **happy paths**, **denial paths**, rotation/concurrency faults, and **JML states**. Use synthetic clients, tokens, and identities in authorized environments; never log real refresh tokens in test logs.

### Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| RT-01 | Client holds valid grant and unexpired refresh token. | AS issues access token matching current scope/policy. |
| RT-02 | Invalid or nonexistent refresh token. | Rejected; no usable access token issued. |
| RT-03 | Expired or revoked refresh token. | `invalid_grant` or equivalent error; no new token issued. |
| RT-04 | Token belonging to client A presented by client B. | Rejected per client binding. |
| RT-05 | Sender-constrained token presented with wrong key/cert. | Rejected; audited per risk. |
| RT-06 | Token `R1` refreshed yielding `R2`; `R1` presented again. | Reuse detected and handled per rotation policy. |
| RT-07 | Two concurrent requests spend `R1`. | System does not mint independent rogue generations; client manages race cleanly. |
| RT-08 | AS completes refresh yet response drops. | Client avoids infinite reuse loops; handles ambiguous state safely. |
| RT-09 | Grant permits only `tasks.read`, client requests `payroll.admin`. | Cannot escalate scope beyond grant/approval. |
| RT-10 | User has not reached activation date. | No business access tokens issued against policy. |
| RT-11 | HR emits Mover revoking a role. | New tokens do not re-grant old rights; also test old access tokens at API. |
| RT-12 | Mover into admin role without step-up/approval. | Old refresh does not auto-grant admin permissions. |
| RT-13 | Leaver takes effect just as client prepares refresh. | New refresh rejected per policy; issued tokens bounded by revocation boundary. |
| RT-14 | Leaver followed by stale Joiner retry. | Grants/tokens are not reactivated against newer `sourceVersion`. |
| RT-15 | Single-device logout vs. global logout. | Revocation scope matches policy and is verified across affected clients. |
| RT-16 | Rehire after old grant was revoked. | Old refresh tokens/grants are not restored automatically. |
| RT-17 | AS temporarily unavailable. | Client does not send tokens elsewhere or fall back to weaker grants. |
| RT-18 | Unexpired JWT access token after refresh grant revoked. | Accurately record Resource Server behavior and bound residual access. |
| RT-19 | Browser hits XSS in test environment. | Token storage design limits refresh token extraction per threat model; secrets unlogged. |
| RT-20 | Contractor grant reaches expiration date. | Token cannot continue minting new access past allowed term. |

### Given–When–Then Test Cases

~~~gherkin
Feature: Refresh tokens follow identity lifecycle

  Scenario: Valid rotation replaces the previous refresh token
    Given a test client holds refresh token R1
    And the authorization grant is active
    When the client refreshes using R1
    Then it receives a valid access token
    And it receives R2 when rotation is configured
    And reusing R1 is rejected and handled by policy

  Scenario: Leaver cannot renew API access
    Given an identity has an active authorization grant
    And a Leaver event becomes effective
    When the client uses its previously issued refresh token
    Then the Authorization Server rejects renewal
    And previously issued access is assessed against revocation policy

  Scenario: Mover cannot gain unapproved administrator scope
    Given the grant permits only tasks.read
    And the identity changes to a privileged job role
    When the client refreshes and requests payroll.admin
    Then no unapproved administrator scope is issued
    And step-up and approval requirements remain enforced
~~~

Scenarios use synthetic data. Concrete implementations must account for OAuth profile, client type, and rotation/revocation policy to write accurate assertions; **do not assume every response includes a new `refresh_token`** if the system does not use rotation.

### Testing Concurrency and Leaver

~~~text
test("Leaver wins over stale refresh retry"):
    identity = createSyntheticActiveIdentity()
    grant = createTestGrant(identity, client = "work-app")

    taskA = startControlledRefresh(grant.currentRefreshToken)
    event = emitAuthoritativeLeaver(
        identity.sourceKey,
        effectiveAt = controlledClock.now,
        sourceVersion = 43
    )
    completeControlledRace(taskA, event)

    assert currentIdentityState(identity) == TERMINATED
    assert anySubsequentRefresh(grant).isDenied
    assert staleJoinerRetryCannotCreateNewGrant(identity)

    tokens = inspectTestAccessTokensIssuedNearEvent(identity)
    assert tokens.followDocumentedRevocationBoundary
    assert auditContainsSourceVersionAndCorrelationId(event)
~~~

In practice, a token could be issued **before** Leaver takes effect yet arrive at the client **after** that timestamp. Define the business boundary and policy for already-issued tokens rather than relying purely on response arrival order.

## 14. Auditing, Metrics, and Operations

### What to Audit

| Data | Purpose |
| --- | --- |
| Grant/token family reference | Trace rotation chains and revocations without exposing tokens. |
| Identity ID, issuer, client ID, tenant | Confirm the right person/client/scope. |
| Permitted scopes/resources | Detect privilege escalation or out-of-policy issuance. |
| `IssuedAt`, `rotatedAt`, `expiresAt`, `lastUsedAt` | Analyze lifetimes and activity history. |
| Rotation generation and reuse flag | Investigate concurrency, token theft, and family revocations. |
| JML event, `effectiveAt`, `sourceVersion` | Prove refresh decisions reflect current lifecycle state. |
| Result and error classification | Distinguish expired tokens, broken clients, replays, or failed connections. |
| Revocation action and `verifiedAt` | Measure time to stop new issuance and remaining access. |
| Correlation ID and owner | Link AS, IAM, RP, and API; assign remediation owners. |

Internal event example:

~~~json
{
  "eventType": "OAUTH_REFRESH_DENIED",
  "identityId": "ID-LAN-2041",
  "clientId": "work-app",
  "tokenFamilyRef": "family-31",
  "grantRef": "grant-882",
  "sourceEvent": "LEAVER",
  "sourceVersion": 43,
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "decision": "DENY_REFRESH",
  "reason": "IDENTITY_TERMINATED",
  "observedAt": "2026-12-01T17:00:02+07:00",
  "correlationId": "leaver-2041-v43"
}
~~~

This is an illustrative schema, not a protocol standard. **Never log raw refresh tokens, access tokens, passwords, client secrets, private keys, cookies, or cryptographic proofs**. To identify a token during an incident, use a protected token reference/fingerprint per policy with restricted audit access.

### Key Operational Metrics

| Metric | Helps Detect |
| --- | --- |
| **Refresh success/failure rate by client** | Misconfigured clients, outages, or policy changes. |
| **Rotation reuse detections** | Potential token theft or race/storage write bugs. |
| **Token family revocations** | Incident blast radius and how often users must re-login. |
| **Refresh-after-Leaver attempts** | Old grants or clients still attempting renewals past termination. |
| **Time to stop renewal** | Lag from `effectiveAt` until AS stops minting new access tokens. |
| **Residual access after revocation** | How long old tokens/API sessions keep working. |
| **Unexpected scope increase** | Privileges granted beyond grant/approval or current policy. |
| **Inactive but unexpired grants** | Refresh tokens/grants no longer needed yet still valid. |
| **Client concurrency conflict rate** | Frequency of same-token refresh races causing replay errors or forced re-logins. |
| **Revocation coverage** | Share of clients/grants within verifiable revocation scope. |

Never use “high refresh success count” as a security measure. A system with a high success rate could still be issuing tokens to Leaver identities or preserving overly broad scopes without policy checks and auditing.

## 15. Common Design Mistakes

1. **Sending refresh tokens to Resource Servers** alongside access tokens. This widens exposure and violates protocol roles; refresh tokens are solely for the AS/token endpoint.
2. **Storing refresh tokens in logs or unassessed browser storage.** A single log entry or XSS bug turns into prolonged access.
3. **Omitting rotation/sender-constraining for public clients** when required by policy, allowing copied tokens to remain usable.
4. **Using rotation without concurrency handling.** Two simultaneous requests spending `R1` trigger reuse detection and revoke the entire family.
5. **Treating refresh tokens as proof the user just passed MFA.** Refreshing mints tokens from an existing grant, not interactive reauthentication.
6. **Assuming IdP logout or SCIM `active=false` revokes all tokens.** App sessions and offline access tokens can survive.
7. **Skipping Leaver checks at refresh time.** Old tokens can keep generating fresh access after contracts end.
8. **Auto-adding scopes/admin rights on Mover.** Role changes never authorize expanding grants outside approvals and step-up.
9. **Blindly retrying on timeouts.** The AS may have rotated already; retrying `R1` triggers unnecessary reuse revocations.
10. **Marking revocation complete merely because the revocation endpoint returned success.** Readback and checks across Resource Servers, app sessions, and standalone credentials in scope are required.

## 16. Practical Scenarios

### Scenario A — Two Tabs Refresh Simultaneously

**Context:** An SPA holds `R1`; two tabs simultaneously detect the access token is about to expire. Both send `refresh(R1)`. Tab 1 receives `R2`, while Tab 2 triggers a reuse error.

**Question:** Why can login break even with no attacker present?

**Hint:** Rotation enforces generational token usage. Uncoordinated tabs trigger reuse handling and revoke the grant/family. Use a token manager, single-flight/locking, and consistent generation storage; never disable replay checks to work around this.

### Scenario B — Leaver, Yet API Still Accepts JWT

**Context:** HR emits Leaver at 17:00; AS blocks refreshes from 17:01. However, a JWT access token issued at 16:59 expires at 17:14 and the API verifies signatures offline.

**Question:** Does stopping refresh satisfy immediate revocation requirements?

**Hint:** No. You need token validation/denylist/introspection mechanisms or TTL policies and risk-aligned compensating controls. Measure residual access at the Resource Server, not just AS status.

### Scenario C — Mover Gains Admin Scope Automatically

**Context:** Lan moves to the admin team; her old refresh token was granted only `tasks.read`; the client sends a refresh requesting `cloud.admin`.

**Question:** Should the AS allow it simply because HR updated her title?

**Hint:** No. Actual approved permissions, scope/grant policy, and proper assurance/step-up are required. If new authorization is needed, run the proper flow; never self-upgrade old grants.

### Scenario D — Backend Loses `R2` Response

**Context:** AS processes `R1` and issues `R2`, yet the network times out before the backend receives the response. The backend still holds only `R1`.

**Question:** Why is unconditional retrying dangerous?

**Hint:** `R1` has already been superseded. Retrying can trigger reuse detection and revoke the whole family. Implement an ambiguous-state recovery strategy supported by the AS rather than assuming the prior request failed.

### Scenario E — Web Logout Leaves Mobile App Active

**Context:** Lan clicks Sign out in her browser. The web IdP session ends; the native mobile app still holds a valid refresh token.

**Question:** Is this necessarily a bug?

**Hint:** Check whether the product promises single-device, single-client, or global session/grant logout. If policy mandates global logout, revoke the mobile grant and verify it; never infer revocation from clearing browser cookies.

### Scenario F — Service Account Issued a Refresh Token

**Context:** A CI/CD job uses `client_credentials`, yet developers plan to add long-lived refresh tokens to “avoid calling the token endpoint.”

**Question:** Does that make sense?

**Hint:** In standard `client_credentials`, the client uses its credentials or workload federation to acquire new access tokens; refresh tokens are usually unneeded and unissued under the standard model. Optimize token caching and protect client credentials and scopes rather than creating unnecessary long-lived bearer secrets.

## 17. Self-Check Questions

**1. Should a refresh token be sent in the `Authorization` header to business APIs?**

No. It belongs at the Authorization Server's token endpoint to request new access tokens; business APIs consume appropriate access tokens.

**2. After a successful refresh, can we infer the user just re-completed MFA?**

No. A refresh typically mints tokens under an existing grant, not a new interactive authentication.

**3. What scenarios does refresh token rotation help detect?**

Reuse of an already-superseded token. That may indicate token theft or concurrency/timeout bugs; investigate and apply family revocation policies.

**4. Can PKCE replace rotation or sender-constraining for refresh tokens?**

No. PKCE protects authorization code exchange; refresh tokens require dedicated safeguards and lifecycles.

**5. Why shouldn't refresh tokens be stored directly in `localStorage` without a risk assessment?**

Because any JavaScript on the same origin can read it via XSS or compromised third-party scripts; consider BFF or suitable storage/protections.

**6. If a refresh token is revoked, are unexpired JWT access tokens automatically rejected by APIs?**

Not by default. If APIs check only signature and `exp` offline, tokens remain usable until expiry without extra controls.

**7. After Mover, can a client automatically request new admin scopes using an old refresh token?**

It must not expand beyond granted approvals and policy even if the job title changed; a fresh authorization and step-up may be required.

**8. Leaver is effective, yet a stale Joiner retry attempts to re-issue tokens. What prevents this?**

Checking lifecycle state, `effectiveAt`, `sourceVersion`/grant state, idempotent execution, and reconciliation between IAM and the Authorization Server.

**9. Should refresh tokens be used for every service account calling APIs?**

No. With standard `client_credentials`, clients authenticate to request fresh access tokens; govern workload credentials and grants properly rather than minting unneeded long-lived secrets.

## Key Takeaways

- **Refresh tokens** are credentials used at the **Authorization Server** to request new access tokens; distinct from access tokens, ID tokens, IdP sessions, and app sessions.
- **Rotation, sender-constraining, protected token storage, and reuse detection** curb stolen-token risks; clients must manage concurrency/timeouts to avoid breaking token families.
- **Refreshing is not MFA reauthentication**, never self-escalates permission scopes, and does not prove ongoing eligibility after workforce changes.
- **Joiner** must not use grants before allowed activation; **Mover** requires re-evaluating scopes/permissions and assurance; **Leaver** must block refreshes, revoke grants/sessions, and verify residual access paths.
- **IdP/SSO, SCIM, RBAC/ABAC, and Resource Servers** hold separate responsibilities; stopping new issuance does not prove old access tokens, app cookies, or PATs are revoked.
- **Readback, negative testing, out-of-order event handling, secret-free auditing, and measuring residual latency** keep refresh tokens smooth for users while compliant with the IAM lifecycle.
