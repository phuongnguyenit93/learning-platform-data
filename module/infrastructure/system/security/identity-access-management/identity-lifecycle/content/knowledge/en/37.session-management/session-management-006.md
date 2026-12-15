# Session Renewal in Session Management and the IAM Identity Lifecycle

## Learning Objectives

After studying this lesson, learners will be able to:

1. Explain **session renewal**, distinguishing it from **session creation, session rotation, reauthentication, session termination, OAuth access-token refresh**, and **refresh-token rotation**.
2. Identify boundaries between an **application session (relying party/application session)**, an **Identity Provider session (IdP/SSO session)**, **cookies**, **OIDC ID tokens**, **OAuth access tokens**, **refresh tokens**, and **PAM sessions**.
3. Design renewal policies governed by **idle timeout, absolute timeout, renewal timeout, authentication freshness, risk, and privilege level**, preventing any single operation from extending a session indefinitely.
4. Understand why renewal is allowed only when the **principal remains active, accounts/entitlements stay valid, the session is unrevoked, time caps are unmet, and authentication assurance stays appropriate**.
5. Implement renewal safely with **server-side sessions, cookie attributes, CSRF protection, anti-session-fixation, session ID rotation, concurrency controls, and multi-tab handling**.
6. Analyze renewal in OAuth/OIDC, including **refresh tokens, rotation, reuse detection, sender-constrained tokens, `auth_time`/`max_age`, `prompt=none`**, and logout boundaries.
7. Integrate with **Joiner–Mover–Leaver, IdP/SSO, SCIM, directories, RBAC/ABAC, PAM/JIT, and workload/service identities** to curb residual access.
8. Build telemetry, tests, runbooks, and incident scenarios verifying renewal never resurrects revoked permissions.

## 1. What Is Session Renewal?

**Session renewal** is the process of **continuing or extending an already established session state** while a user or principal remains eligible to keep working, governed by policies covering time, authentication, permissions, risk, and lifecycle status.

Example: employee Lan logs in to the financial system at 08:00. The system creates an application session with a **15-minute idle timeout** and an **8-hour absolute timeout**. Lan performs a valid operation at 08:10; the system may push the idle expiry from 08:15 to 08:25. Yet even if Lan works continuously, the session must not continue past the 16:00 absolute limit if policy requires creating a fresh authenticated session.

Renewing a session is a **security decision**, not merely incrementing an `expiresAt` variable.

### 1.1. What Must a Session Answer?

- Who is the authenticated subject/principal?
- When and through which IdP/credential/method were they authenticated?
- When and on which device/channel was the session created?
- When did the session last perform valid activity?
- What are the idle expiry, absolute expiry, renewal grace, and authentication freshness limits?
- Which permissions and scopes are in use, and might they have changed?
- Was the session revoked due to logout, Leaver, security incident, or user action?
- Is MFA step-up/reauthentication required before a sensitive operation?
- Which application holds the session, and how does it relate to IdP SSO/PAM/tokens?
- How do we prove renewal genuinely complied with policy?

### 1.2. Why Is Renewal Needed?

If every page forced re-login after a few minutes regardless of activity, usability and workflow continuity would suffer. Conversely, unbounded renewal lets stolen tokens/cookies maintain access for far too long.

Session renewal balances:

1. **Usability:** avoid interrupting legitimate active users.
2. **Security:** limit how long an attacker can exploit a compromised session.
3. **Access governance:** ensure permission and HR status changes take effect on time.
4. **Auditability:** explain why a session remained valid at any given moment.
5. **Resilience:** avoid dropping valid work across distributed systems, multiple tabs, or flaky networks.

## 2. Distinguishing Easily Confused Concepts

| Concept | What Actually Happens | Does Not Automatically Guarantee |
|---|---|---|
| **Session creation** | Creates a session after initial authentication | Permissions stay immutable for life of session |
| **Idle renewal** | Pushes idle expiry forward on valid activity | Pushes absolute expiry forward |
| **Absolute session expiration** | Invalidates session past maximum lifetime | Automatically terminates IdP SSO session |
| **Session ID rotation** | Replaces session identifier, preserving/migrating state safely | That the user just re-entered credentials |
| **Session reauthentication** | Re-verifies principal using required mechanisms | That all old refresh tokens are revoked |
| **MFA step-up** | Raises assurance for an action or time window | Automatically renews all sessions |
| **Access-token refresh** | Requests a new access token with a valid grant, often via refresh token | That the human user is currently present/reauthenticated |
| **Refresh-token rotation** | Replaces old refresh token with a new one per policy | Changing IdP/application session IDs |
| **SSO silent login** | Establishes a new app session while IdP session stays valid and policy allows | Keeping the old application session intact |
| **Logout** | Ends one or more session scopes per design | All apps/tokens across all devices vanish immediately |
| **Revocation** | Invalidates sessions, credentials, or grants at targets | That offline verifiers immediately reject issued JWTs |

**Key takeaway:** every operation has its own **authority, target object, and timestamps**.

### 2.1. Renewal Is Not Automatically Reauthentication

If a browser sends a valid cookie and the server extends idle expiry, **there is no proof the user just entered a password or MFA**. The request could come from automated browser traffic or an attacker wielding a stolen session.

For elevated privileges, policy may require sufficiently recent `auth_time` or step-up regardless of whether the session remains active.

### 2.2. Token Refresh Is Not Session Renewal

An SPA or native client may use a refresh token to fetch a new access token when a 5–15 minute token expires. That is **access-credential renewal**. The application may simultaneously maintain its own session or grant. Never lump both under "login extension" and skip separate limits.

### 2.3. Session Renewed While Permissions Change

Lan may remain logged in and continue editing documents during a Mover transition from Sales to Finance. Lan's authentication session staying valid **does not mean Sales permissions in token/session caches remain valid**. Authorization must be recomputed or caches invalidated per policy.

## 3. Session Map in an IdP/SSO System

A user opening three apps via SSO may hold multiple independent sessions:

```text
Browser / Device
    |
    +-- IdP SSO session
    |      identity=Lan
    |      auth_time=08:00
    |      idp_idle_expires=...
    |      idp_absolute_expires=...
    |
    +-- App A session (cookie A)
    |      created=08:03
    |      idle_expires=08:18
    |      absolute_expires=16:03
    |
    +-- App B session (cookie B)
    |      created=09:10
    |      idle_expires=09:25
    |      absolute_expires=...
    |
    +-- OAuth tokens for API C
           access_token: exp=...
           refresh_token: state/expiry/rotation policy=...
```

If App A idle-expires, the browser may redirect to the IdP to reauthenticate. If the IdP session remains valid, returning to App A may succeed without re-entering a password, **according to protocol and application policy**.

### 3.1. Different Governance Scopes

| System | Can Control | Usually Does Not Automatically Control |
|---|---|---|
| **IdP** | Central login sessions, authn, MFA, issuance, SSO logout per capabilities | Independent app-local sessions without integration |
| **Application/RP** | Session cookies/app state, idle/absolute timeouts, local logout | IdP sessions across all RPs |
| **Authorization Server** | OAuth clients/grants, refresh-token families, token issuance | All offline access tokens without extra controls |
| **Resource server/API** | Access token validation, RBAC/ABAC, resource authorization | Browser session state unless provided |
| **Directory/SCIM target** | Synced Account/Group/role memberships | Browser sessions/tokens across all apps |
| **PAM** | Privileged elevation/leases/sessions per platform | API keys/SSH sessions outside PAM |

### 3.2. SSO Login Does Not Automatically Sync Timeouts

App A has a 10-minute idle timeout; the IdP has another timeout; App B has its own policy. Never assume:

- App A logout logs out the IdP.
- IdP logout kills App B tokens instantly.
- Extending the IdP session extends App A's session.
- Renewing App A bypasses App C's MFA requirement.
- Sharing the label "session timeout" means governing the same object.

Design documents must state **each session's authority** and synchronization/revocation policies.

## 4. Time Milestones Controlling Renewal

### 4.1. Idle Timeout

**Idle timeout** caps periods **without policy-recognized activity**.

```text
createdAt         = 08:00
idleTimeout       = 15 minutes
lastMeaningfulUse = 08:10
idleExpiresAt     = 08:25
```

If the browser sends an authenticated request at 08:20 that qualifies under activity policy, idle expiry can shift to 08:35.

**Problem:** not every request reflects an active user. Polling, background sync, analytics beacons, heartbeats, or attacker-driven scripts can keep sessions alive indefinitely if renewal rules are too permissive.

### 4.2. Absolute Timeout

**Absolute timeout** sets a hard cap on session age **regardless of activity**, typically measured from creation or authentication per policy.

```text
createdAt         = 08:00
absoluteTimeout   = 8 hours
absoluteExpiresAt = 16:00

A request at 15:59 can be served if valid,
but must not automatically push absoluteExpiresAt to 23:59.
```

After absolute expiry, reauthentication or starting a new session is needed per policy. If IdP SSO stays valid, the new login might not prompt for credentials; policies on **`max_age`/`auth_time`** dictate what fresh proof is required.

### 4.3. Renewal Timeout / Session ID Renewal Interval

Some designs define a **renewal interval**: periodically issuing a **new session ID** for an active session to limit exposure of any one identifier, or to re-evaluate the authentication context.

Distinguish:

- **Idle extension:** pushing expiration forward due to activity.
- **Identifier rotation:** swapping the session identifier value.
- **Reauthentication interval:** requiring periodic identity re-verification.
- **Absolute timeout:** hard ceiling never to be exceeded.

Swapping a cookie value without checking principal/grants **is not reauthentication**.

### 4.4. Authentication Freshness

Sensitive actions may require authentication recent enough at time of use—for instance, a standard account views dashboards yet must perform fresh MFA step-up to change bank account details.

Relevant fields:

- `auth_time`: user authentication timestamp per OIDC semantics when provided and verified.
- `acr`/`amr`: authentication level/method details when issuer and app share contract semantics.
- `max_age`: maximum acceptable authentication age in appropriate OIDC requests.
- Local `stepUpAt`/`assuranceExpiresAt`: application-managed policy metadata.

**Never treat a fresh access token's `iat` as proof the user just reauthenticated.** Tokens can be minted via refresh tokens with zero user interaction.

### 4.5. Permission Windows

A privileged elevation with `validUntil=10:00` must not be stretched to 10:30 simply because the login session was renewed at 09:55. Grants and sessions maintain independent deadlines.

Example:

```text
User session:           08:00 → 16:00 (absolute)
PAM admin elevation:    09:30 → 10:00
Access token:           09:50 → 10:05
MFA assurance freshness 09:45 → 10:15 (policy window)

At 10:02:
  User may remain authenticated,
  but admin privilege must NOT be allowed to continue.
```

### 4.6. Validity Bounding Formula

Every session renewal must respect **all mandatory limits and states**:

```text
candidateIdleExpiry = trustedNow + idleTimeout

newIdleExpiry = min(
    candidateIdleExpiry,
    absoluteExpiry,
    sessionGrantExpiryIfApplicable
)

PERMIT renewal only when:
    trustedNow < currentIdleExpiry
    trustedNow < absoluteExpiry
    session not revoked
    account and identity active
    policy/assurance conditions pass
```

This is a conceptual model. Not every system persists `idleExpiresAt` in a DB, yet the **semantics must be enforced accurately**.

## 5. Activity Types Eligible for Session Renewal

### 5.1. Never Count Every HTTP Request as "User Activity"

| Event | Count Toward Idle Renewal? | Reason |
|---|---|---|
| User submits valid form | Usually yes | Intentional activity per policy |
| In-app click/navigation | Possibly | Real interaction |
| Authorized API request tied to UI | Consider carefully | Could be user-driven or background |
| Background poll every 30s | Usually not automatically | Can keep sessions alive forever |
| Health-check/monitoring | No | Not user activity |
| CDN/asset requests | No | Do not reflect authenticated interaction |
| Analytics beacon | No | Automated transmission |
| Browser tab timer "keep alive" | Do not trust unconditionally | Easily extends idle sessions indefinitely |
| WebSocket heartbeat | Not automatically | Runs even after user leaves desk |
| Sensitive admin action | Possibly, with step-up | Valid activity requiring separate assurance |

Each product must define **which server-side signals count**, never trusting an unguarded client-asserted `userActive=true` header.

### 5.2. Risk of "Infinite Keep-Alive"

If an app exposes `/session/ping` that extends sessions using only a cookie, a background script, browser extension, or cookie-holding attacker can ping indefinitely. Idle timeout then loses effectiveness.

Mitigate by:

- Renewing only on server-recognized meaningful requests.
- Enforcing an unbreakable absolute timeout.
- Bounding renewal/reauthentication intervals per risk.
- Checking session anomalies and IP/device context when policy requires.
- Never trusting browser-side countdowns as time authority.
- Curbing unnecessary background traffic.

### 5.3. Client Clocks Serve UX Only

Browser JavaScript can display "Session expires in 2 minutes," warn, or offer draft saving. Yet **the server decides expiration** using trusted time. Users can alter machine clocks or tabs can suspend.

Never grant access because a client timer claims the session is still alive.

## 6. Designing Server-Side Session Renewal

### 6.1. Session Cookie Carries Identifier; State Resides on Server

A common architecture:

```text
Browser:
  Cookie: __Host-session=<opaque random identifier>

Application:
  Session store:
    sessionIdHash
    subjectId
    createdAt
    lastMeaningfulActivityAt
    idleExpiresAt
    absoluteExpiresAt
    authenticatedAt
    assuranceContext
    sessionVersion
    revokedAt
    authorizationVersion
```

The cookie is strictly a **bearer session identifier** needing high randomness and protection. Never store plaintext passwords or sensitive refresh tokens inside app session cookies without a proper protection architecture.

### 6.2. Backend Renewal Flow

```mermaid
flowchart TD
    A["Authenticated request arrives with session cookie"]
    B["Lookup session and verify integrity"]
    C{"Session exists, active and within idle/absolute expiry?"}
    D["Check lifecycle/account/security hold"]
    E{"Principal still allowed?"}
    F["Evaluate session policy and meaningful activity"]
    G{"Renewal permitted?"}
    H["Update last activity / idle expiry with version guard"]
    I["Optionally rotate identifier and Set-Cookie"]
    J["Authorize requested resource with current grants"]
    K["Return response and audit decision"]
    X["Reject, revoke/expire and require appropriate flow"]
    A --> B
    B --> C
    C -->|"No"| X
    C -->|"Yes"| D
    D --> E
    E -->|"No"| X
    E -->|"Yes"| F
    F --> G
    G -->|"No"| J
    G -->|"Yes"| H
    H --> I
    I --> J
    J --> K
```

A request may still be **served** even without triggering session renewal, provided the session remains valid and authorized. Once idle/absolute expiry has elapsed, **never resurrect the session from a late request**.

### 6.3. Pseudocode Algorithm

```text
function processAuthenticatedRequest(cookie, request):
    session = sessionStore.findByOpaqueCookie(cookie)
    now = trustedServerTime()

    if session is missing or session.revoked:
        return UNAUTHENTICATED

    if now >= session.absoluteExpiresAt:
        revokeSession(session, "ABSOLUTE_EXPIRED")
        return REAUTH_REQUIRED

    if now >= session.idleExpiresAt:
        revokeSession(session, "IDLE_EXPIRED")
        return REAUTH_REQUIRED

    identity = loadCurrentAuthoritativeIdentity(session.subjectId)
    if identity.disabled or identity.lifecycleState == LEAVER:
        revokeSession(session, "LIFECYCLE_REVOKED")
        return UNAUTHENTICATED

    if session.isSuspiciousOrHeld:
        revokeOrRequireStepUp(session)
        return CHALLENGE_OR_DENY

    if request.meetsMeaningfulActivityPolicy:
        candidate = now + session.policy.idleTimeout
        newIdleExpiry = min(candidate, session.absoluteExpiresAt)
        sessionStore.compareAndUpdateExpiry(
            session.id,
            expectedVersion = session.version,
            newIdleExpiry = newIdleExpiry
        )

    decision = authorizeCurrentActionAndResource(
        identity, session, request
    )

    return enforce(decision)
```

**Pseudocode, not runnable production code.** Real implementations require race and session-fixation protections, timeout alignment, multi-node session stores, and reauthentication rules.

### 6.4. Optimizing Session Store Writes

Under high load, writing `lastSeen` on **every request** is not always required. Writes can be batched or thresholded while computing idle expiry accurately; never let stale caches extend sessions past limits.

For example, renew only when `idleExpiresAt - now < threshold`, where the threshold is a **write-reduction optimization**, not a policy extension. Cluster state must stay consistent enough to enforce boundaries.

## 7. Cookie Security for Session Renewal

Session cookies must be configured properly:

```http
Set-Cookie: __Host-session=<opaque-session-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This is an **illustrative header**, not a one-size-fits-all configuration for every website. `__Host-` requires `Secure`, `Path=/`, and no `Domain` where supported by browsers. `SameSite=Lax` fits many web flows, whereas cross-site SSO flows have specific constraints needing testing.

### 7.1. Role of Cookie Attributes

| Attribute | Objective | Limitation |
|---|---|---|
| `Secure` | Send cookie only over HTTPS per browser rules | Does not prevent XSS in-app |
| `HttpOnly` | Prevent JavaScript from reading cookie directly | Malicious scripts can still issue requests |
| `SameSite` | Mitigate certain CSRF scenarios | Does not replace CSRF tokens/origin checks where needed |
| `Path` | URL path scope for cookie | Not a strong security boundary across same-origin apps |
| `Domain` | Host scope | Can widen exposure to subdomains |
| `Max-Age` / `Expires` | Browser cookie storage duration | Server must enforce session expiry independently |
| `__Host-` cookie prefix | Enforces host/path constraints via browser | Relies on proper syntax and browser support |

If a cookie stays valid in the browser until tomorrow while the server session expires tonight, the server must reject it. **Client cookie lifetime must never govern security expiration instead of the backend.**

### 7.2. Protecting Against CSRF

A renewal or logout endpoint may mutate state. For cookie-authenticated apps, consider:

- Framework/policy-appropriate CSRF tokens.
- Origin/Referer validation handling valid cases accurately.
- Flow-compatible `SameSite` settings.
- Never mutating state on `GET` requests triggered by mail scanners/prefetches.
- CORS policies avoiding wildcards combined with credentials.
- Blocking requests from untrusted origins.

For cross-site cookies requiring `SameSite=None; Secure`, design strong corresponding CSRF defenses. Never rely on one cookie attribute and drop all other controls.

### 7.3. Never Leak Cookie Refreshes in Logs

Never write `Cookie`, `Set-Cookie`, bearer tokens, or session IDs to access logs or debug traces. Log **defined session ID hashes or opaque correlation IDs** so logs cannot be used to hijack sessions.

## 8. Session ID Rotation and Session Fixation Prevention

### 8.1. What Is Session Fixation?

Session fixation is the risk of an attacker forcing a victim to use a pre-known session ID; once the victim logs in, the server **reuses the same session ID** as the authenticated session. The attacker can then hijack the session via that ID.

Key defense: **generate a new session identifier upon successful authentication** and invalidate the old identifier, while protecting cookies and the session store.

### 8.2. When to Consider Rotating the Session ID

- Immediately after login/reauthentication per policy.
- After changes in assurance level or security context.
- When entering privileged contexts / JIT elevation if required by model.
- Periodically per a designed renewal interval.
- After security events casting doubt on the old identifier.

Rotation does not mean "swap the cookie on every request." Rotating too aggressively increases concurrency errors and hurts UX without careful design.

### 8.3. Safe Rotation Process

```text
oldSessionId (active)
    |
    +-- verify current session and lifecycle
    +-- generate cryptographically random newSessionId
    +-- atomically bind new identifier to approved session state
    +-- invalidate old identifier (or safe bounded transition)
    +-- return Set-Cookie new identifier
    +-- record rotation event (without raw IDs)
```

If allowing a **grace window** for in-flight requests, strictly bound it so attackers cannot keep using the old ID. Never leave the old ID open indefinitely just to support multiple tabs.

### 8.4. Rotation and Privilege Changes

After step-up, a session can move to higher assurance. The old session identifier should not silently inherit elevated assurance if policy requires defending against fixation/hijacking.

Likewise, on downgrading/revoking elevated context, clean up caches, session state, and live tokens so elevated access ends.

## 9. OAuth Access-Token Refresh and Refresh-Token Rotation

### 9.1. Access Tokens Differ from Refresh Tokens

- **Access token:** credential presented to a resource server to access APIs within granted scopes/lifetime.
- **Refresh token:** credential presented to an authorization server to obtain new access tokens when grant/client policy allows.
- **Session:** application/IdP state that may exist independently of tokens.

Not every OAuth grant or client gets a refresh token. For example, **client credentials** flows simply reauthenticate the client for new tokens; whether refresh tokens exist depends on authorization server and grant policy—never force one long-lived token onto all clients.

### 9.2. Refresh Token Flow

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>API: Access token near expiry
    API-->>C: Authorized while token valid
    C->>AS: Refresh grant + client validation
    AS->>AS: Verify refresh token, family, grant, lifecycle
    AS-->>C: New access token (+ rotated refresh token if policy)
    C->>API: New access token
    API->>API: Validate and authorize current resource
    API-->>C: Response
```

**Refreshing is a token-issuance mechanism**; it does not prove the user is actively using the app or just completed MFA.

### 9.3. Refresh-Token Rotation

**Refresh-token rotation** issues a new refresh token and renders the prior refresh token invalid for subsequent exchanges by design. This curbs replay and helps detect multiple parties using a copied refresh token.

Example:

```text
Token family F:
  RT-1 → exchange → AT-2 + RT-2
  RT-1 becomes used/invalid
  RT-2 → exchange → AT-3 + RT-3
  RT-2 becomes used/invalid
```

If `RT-1` reappears after exchange, it signals **potential replay or a concurrency/network-retry defect**. Investigate the cause and apply reuse detection/revocation per policy; upon signs of compromise, revoke the **token family/grant** rather than continuing issuance.

### 9.4. Sender-Constrained Refresh Tokens

Systems may use **sender-constrained tokens** bound to client keys via mTLS/DPoP depending on product and profile, making stolen tokens harder to replay from another client.

This does not remove the need for controls:

- The device or private key itself may be compromised.
- Token audience/expiry/grants still require validation.
- Client lifecycle and revocation must still function.
- Public/native clients carry different trust assumptions than confidential backends.
- Token binding must be enforced consistently by both AS and verifiers.

### 9.5. Refreshing Must Never Escalate Privileges

When a client refreshes:

- New scopes/roles must never exceed the grant/policy.
- User/beneficiary must not be Leaver or disabled per authoritative sources.
- App/client registration must remain active.
- Consent/approvals and risk policies must remain valid per model.
- Session/refresh grant must not be expired, revoked, or past absolute limits.
- New tokens must carry proper audience and constraints.

Never copy roles from an old refresh token into new tokens if the source experienced Mover/Leaver or admin role revocation.

## 10. Multi-Tab, Mobile, and Concurrent Renewal

### 10.1. Two Tabs Refresh Simultaneously

An SPA has two open tabs. Both notice the access token expiring and send the **same refresh token `RT-1`**:

```text
Tab A: POST refresh(RT-1)
Tab B: POST refresh(RT-1)

Server:
  A swaps RT-1 → RT-2
  B sees RT-1 already used
```

If the backend immediately flags Tab B as an attacker, legitimate users get logged out. If the backend keeps accepting `RT-1` freely, attackers can replay it.

Combine:

- **Client single-flight:** only one refresh runs at a time per session/client context.
- **Server atomic consumption** of refresh tokens.
- Reuse detection with policy handling races and risk.
- Appropriate idempotency/correlation in distributed systems.
- Avoiding storing refresh tokens in untrusted JavaScript environments when safer options exist.
- Avoiding blind retries using an already-consumed token.

### 10.2. Multi-Tab State Sync

If Tab A logs out, Tab B must not keep issuing requests just because local memory hasn't updated. Tabs can sync UI events, while **server-side revocation remains the authoritative source**.

If each tab holds a separate session, policy must define single-tab vs. all-session logout. Never infer access from one tab merely clearing in-memory variables.

### 10.3. Native/Mobile Clients

Mobile apps may use platform secure storage and background refresh mechanisms. Consider:

- Device binding / refresh token protection.
- App reinstallation and credential cleanup.
- Lost devices or remote wipe per policy.
- Offline networks, queued requests, and retries.
- Sign-out clearing local tokens and revoking server sessions.
- Reauthentication when devices fail risk posture.
- Absolute refresh/grant limits if defined by policy.

Never equate "app running in background" with "human user present" to extend sessions forever.

### 10.4. Distributed Backends

When session renewal runs across multiple nodes:

- Session stores/consistent caches must use versioned/atomic updates.
- Revocation events must propagate to every node.
- Node clocks must stay synchronized.
- Never rely on stale replicas to extend sessions past policy.
- Token rotation/reuse detection must use transactions or compare-and-swap.
- Handle failover: in-flight requests must never resurrect revoked sessions.

A per-node local memory session map may work in a demo, but fails failover and audit needs at scale.

## 11. Idle Renewal and Absolute Caps When Permissions Change

### 11.1. Mover Does Not Necessarily Force Global Logout

When a user switches departments, general login sessions may continue while **old permissions are removed on time**. Distinguish two issues:

1. The live authentication session may remain valid for the active identity.
2. The session's authorization context (roles/groups, scopes) may have gone stale.

Policy may allow the authentication session to stay alive while **refreshing authorization grants and requiring step-up for new roles**.

### 11.2. Leaver Blocks Renewal and Access

Once Leaver takes effect, at minimum:

- Stop renewing sessions for users whose access has terminated.
- Disable accounts/IdP per lifecycle policy.
- Block refresh tokens/SSO sessions within supported scope.
- Revoke app/PAM/direct grants.
- Handle unexpired access tokens at APIs.
- Verify at target systems, not just HR record flags.

**Never wait for idle/absolute expiry to end high-risk Leaver privileges** when policy mandates earlier cutoff.

### 11.3. Permission Deadlines Impact Session Renewal

A session has 6 hours remaining while a financial grant expires at 12:00. After 12:00, the server must deny `payment.approve` even though the cookie renewed at 11:59. Renewal must never delay entitlement expiration.

### 11.4. When Approvals or SoD Exceptions Expire

A payment SoD exception may be approved only until shift end. The app session may outlast the shift. The backend must evaluate **exception status, resource scope, independent approval, and expiry** at action time, not only at login.

### 11.5. How Do Workload/Service Identities Differ?

A workload using OAuth client credentials or mTLS can request new tokens without a human session; however:

- The service identity must remain ACTIVE in the service catalog.
- Credential/trust mappings must not be revoked.
- Workload owner/sponsor remains valid.
- Target permissions and resource scopes remain unrevoked.
- Decommissioned jobs stop receiving new tokens.

A **human owner becoming a Leaver** does not automatically require shutting down needed workloads; handle personal access, secret exposure, owner transfer, and workload lifecycle separately.

## 12. OIDC SSO Session Renewal and Authentication Freshness

### 12.1. OIDC ID Tokens and `auth_time`

In OIDC, the ID token informs the client about the authentication event. `auth_time`, when supplied and verified, indicates when the user authenticated per OIDC semantics.

For actions needing recent authentication, the RP may send an appropriate `max_age` request to the IdP and verify the returned `auth_time`; usage must conform to provider/profile rules and full validation.

**Never substitute a new ID token's `iat` for `auth_time`**, as a newly minted token does not prove a fresh user authentication event.

### 12.2. Silent Authentication

An RP may attempt an OIDC authorization request with `prompt=none` to check whether the IdP can complete login without user interaction.

Limitations:

- The IdP session may have expired or require MFA/consent.
- Browser privacy / third-party cookie restrictions can break silent flows.
- The IdP may return an error instead of a fresh ID token.
- The RP must never ignore errors and fabricate a session when ineligible.
- Silent login does not constitute fresh reauthentication.

### 12.3. Living IdP Sessions Do Not Erase RP Absolute Caps

If an RP mandates fresh reauthentication after 8 hours, redirecting to the IdP and seeing an active SSO session **does not automatically fulfill** that mandate. The RP must enforce its policy on auth age and assurance.

An application may let users open a new session after SSO without typing passwords, provided it explicitly records it as a **new RP session based on existing IdP authentication**, without pretending the user just passed MFA.

### 12.4. Session Renewal and Single Logout

SAML/OIDC logout supports front-channel/back-channel or session-management patterns depending on provider and deployment. Availability and reliability of logout signals vary.

Never assume:

- RP logout revokes refresh tokens at the AS across all providers.
- IdP logout vanishes all app-local cookies instantly.
- A browser missing a front-channel frame means the backend session was revoked.
- SCIM `active=false` terminates all local sessions automatically.

Applications need **server-side revocation** and/or **runtime authorization checks** matching risk, paired with logout signaling where supported.

## 13. Risk-Based Renewal and Step-Up

### 13.1. When Must Controls Tighten?

- User connects from an untrusted device.
- Session shows signs of token/cookie theft.
- Sudden geo/ASN/device shifts, per policy mindful of false positives.
- Sensitive data exports, payment approvals, key rotations.
- Role recently elevated.
- SoD exception or JIT activation begins.
- Security incident demands session reset.
- Reauthentication/MFA too old per policy.

### 13.2. Step-Up Does Not Extend MFA Forever

A system may keep a standard authentication session for browsing and demand MFA step-up for high privileges. Upon step-up success, store the event and an explicit **assurance window**.

Example:

```text
App session absolute expires: 18:00
MFA step-up at:               14:20
MFA freshness window ends:    14:35
Admin elevation ends:         14:40

At 14:38:
  user session is active,
  but MFA may no longer be fresh enough for another risky action.
```

Minutes shown are design examples, **not universal standards**. Policy must define exact assurance levels and genuine reauthentication rules.

### 13.3. Stopping Direct-API Step-Up Bypass

If the frontend pops a "Reauthenticate" modal while backend `POST /payments/approve` checks only the cookie, an attacker can call the API directly.

Guards must live on the server/PEP:

- Active principal.
- Action permission.
- Resource scope.
- SoD/maker-checker.
- Trusted fresh step-up event.
- Unrevoked session.
- Unexpired grant/elevation.
- Transaction version unchanged since approval.

### 13.4. Risk Changes While a Session Is Active

If a device is flagged compromised or a principal enters security hold, the renewal engine can:

1. Deny renewal.
2. Revoke or suspend the session.
3. Require step-up/reauthentication per risk.
4. Block sensitive actions even before session termination.
5. Log the reason event and notify appropriately.

Never allow a revoked session to resurrect simply because the browser sends another valid-looking request right after.

## 14. Protecting Sessions Against Concurrency and Replay

### 14.1. Race Between Expiry and Renewal

```text
Node A reads session at 10:00:00.999 (not yet expired).
Node B revokes session at 10:00:01.000 (Leaver).
Node A writes new idleExpiresAt at 10:00:01.050.
```

Without version/state guards, Node A can **overwrite the revocation**. Use conditional updates checking session version and `revokedAt`/state, or suitable transactional mechanisms:

```text
UPDATE sessions
SET idleExpiresAt = :candidate, version = version + 1
WHERE id = :id
  AND version = :expectedVersion
  AND revokedAt IS NULL
  AND idleExpiresAt > :now
  AND absoluteExpiresAt > :now
```

This is conceptual SQL; production requires suitable SQL dialects, transactions, and distributed IAM lifecycle validation.

### 14.2. In-Flight Requests After Logout

A long-running request may start before logout. Depending on the action and risk, specify **when authorization is rechecked before commit**.

For payments, data exports, and IAM permission grants, checking the session only at start and committing after revocation is risky. Add **pre-commit authorization/version guards** and idempotency where needed.

### 14.3. Concurrent Session Limits

Policy may cap active sessions per principal or device. On a new login, the system may revoke an older session per configured rule. Renewal must respect that status and never restore an evicted session.

Store `sessionVersion`, `sessionFamily`, or `revocationEpoch` to evaluate governed state from an authoritative source.

### 14.4. IP/Device Binding: Pros and Cons

Using IP as a risk signal can help, yet **rigidly pinning a session to one IP** breaks mobile users, NAT, proxies, and corporate networks. Device fingerprints can be spoofed and raise privacy issues.

If applying context binding, evaluate:

- Are IP/headers trustworthy behind reverse proxies?
- Likelihood of legitimate network roaming.
- False positives and reauthentication paths.
- Data minimization/privacy.
- Could attackers operate from the same device or network?

Never treat IP binding alone as sufficient defense against session hijacking.

## 15. Logout, Revocation, and the Session Lifecycle

### 15.1. Local Logout

A logout operation should:

1. Identify the session requested to close.
2. Revoke/invalidate session state on the server.
3. Clear the browser cookie with matching attributes.
4. Enforce CSRF protection for the state-changing call.
5. Audit `SESSION_TERMINATED` without storing raw cookies.
6. Clarify current-device vs. all-devices logout.
7. Execute token revocation/SSO logout where supported and required by policy.

Clearing cookies on the client **does not invalidate a server-side session identifier held by an attacker**.

### 15.2. Global Logout

"Logout everywhere" may span:

- All application sessions of the principal.
- IdP SSO sessions.
- Appropriate OAuth refresh-token families and grants.
- Application-local sessions across RPs.
- PAM privileged sessions.
- Tokens and API access where runtime revocation exists.

Not every platform can kill all offline JWTs immediately. Clearly **document enforcement scope, limitations, and latency**.

### 15.3. Revocation Does Not Remove All Entitlements

A user logging out of an app still holds IAM entitlements; on re-login they regain them if eligible. On Leaver, **remove entitlements and block login/token issuance**, not merely closing a browser tab.

### 15.4. When the Server Cannot Verify State

For high-risk actions, if the session store, PDP, or trusted lifecycle source is unreachable, enforce risk-appropriate **fail-safe** behavior—typically refusing to Permit unverifiable sensitive actions.

Never auto-extend sessions merely because "the IdP is slow" or "the authorization service timed out."

## 16. Session Renewal in Java/Spring Applications

### 16.1. Two Distinct Session Management Styles

In Java/Spring you may encounter:

- **Web apps with server-side sessions:** Spring Security paired with servlet sessions or Spring Session per architecture; the browser holds an opaque session cookie.
- **Stateless Resource Servers:** APIs receiving OAuth 2.0 bearer access tokens; the API itself usually **does not extend browser sessions**. Clients refresh tokens with the authorization server while the resource server validates fresh tokens.

Never apply one mechanism blindly to every app. An `Authorization: Bearer` API should not quietly issue new session cookies just because it received a valid token.

### 16.2. Configuring Session Timeouts in the Implementation Layer

Spring Boot or application servers let you configure HTTP session timeouts. However, that setting **does not automatically guarantee**:

- A separate absolute timeout.
- IdP SSO session expiration.
- Refresh-token lifetime.
- MFA reauthentication age.
- Leaver event propagation.
- JWT invalidation at resource servers.
- Session fixation protection across custom login flows.

Know **which component enforces each timeout** and test realistically after deployment.

### 16.3. Pure Java Policy Service Example

The snippet below illustrates **policy logic**, not a complete Spring API:

```java
import java.time.Duration;
import java.time.Instant;

record SessionPolicy(
        Duration idleTimeout,
        Duration absoluteTimeout,
        Duration renewalWriteThreshold) {}

record SessionSnapshot(
        String sessionId,
        String subjectId,
        Instant createdAt,
        Instant idleExpiresAt,
        Instant absoluteExpiresAt,
        Instant authenticatedAt,
        long version,
        boolean revoked) {}

final class SessionRenewalPolicy {

    boolean canUse(SessionSnapshot s, Instant now) {
        return !s.revoked()
            && now.isBefore(s.idleExpiresAt())
            && now.isBefore(s.absoluteExpiresAt());
    }

    Instant candidateIdleExpiry(
            SessionSnapshot s, SessionPolicy policy, Instant now) {

        Instant proposed = now.plus(policy.idleTimeout());
        return proposed.isBefore(s.absoluteExpiresAt())
            ? proposed
            : s.absoluteExpiresAt();
    }

    boolean shouldWriteRenewal(
            SessionSnapshot s, SessionPolicy policy, Instant now,
            boolean meaningfulActivity) {

        if (!meaningfulActivity || !canUse(s, now)) {
            return false;
        }

        Duration remaining = Duration.between(now, s.idleExpiresAt());
        return remaining.compareTo(policy.renewalWriteThreshold()) <= 0;
    }
}
```

**Limitations of this example:** omits active identity checks, permissions, session store CAS, revocation epochs, assurance/risk, clock sources, and distributed consistency. This illustrates policy reasoning; never copy it verbatim into production as a complete security solution.

### 16.4. Pseudocode in Servlet Filter / Security Chain

```text
OnAuthenticatedRequest:
  1. Extract secure session identifier.
  2. Lookup server-side session.
  3. Deny if revoked, idle expired or absolute expired.
  4. Load current lifecycle/account/security hold.
  5. If high risk, check fresh MFA/reauthentication.
  6. Renew idle expiry only for qualifying activity.
  7. CAS update; on conflict reload and revalidate.
  8. Optionally rotate session identifier at policy boundary.
  9. Evaluate current RBAC/ABAC for requested resource.
 10. Enforce Allow/Deny and record audit.
```

In Java frameworks, pick the **official integration point**, avoiding multiple custom filters independently renewing under conflicting activity definitions.

### 16.5. Cookie Headers and Reverse Proxies

If an app behind a reverse proxy misdetects the scheme, cookies can miss `Secure` or generate wrong redirect URIs. Verify **trusted forwarding headers**, TLS termination, and host/port validation.

Never trust arbitrary `X-Forwarded-*` headers from the Internet; accept them only from trusted proxies with matching framework config.

### 16.6. CSRF and Session Renewal Endpoints

An endpoint like:

```http
POST /api/session/renew HTTP/1.1
Host: app.example.org
Cookie: __Host-session=<opaque>
X-CSRF-Token: <non-secret-example-placeholder>
```

This is a conceptual example. **If renewal succeeds solely on the cookie, an attacker can prolong a stolen session.** The endpoint needs full authn, proper CSRF guards, and activity/absolute-cap rules; often no standalone endpoint is needed when the server renews on valid business actions.

## 17. Refresh-Token Families and Concurrency at the Authorization Server

### 17.1. Why Atomic Processing Is Mandatory

A refresh token may be submitted concurrently due to:

- Two browser tabs/contexts.
- Mobile app plus background worker.
- Retries after network timeouts.
- Load balancers hitting multiple AS nodes.
- An attacker using a copied token.

If a token is accepted twice out of policy, the AS can fork token families and lose replay detection.

### 17.2. Conceptual Data Model

```text
RefreshGrant:
    grantId
    clientId
    subjectId
    deviceOrSessionId
    createdAt
    absoluteExpiresAt
    revokedAt
    grantVersion
    currentRefreshTokenHash
    tokenFamilyId
    lastRotationAt
    authenticationContextRef
    authorizedScope
    securityHold
```

Store a **hash or protected representation** of the refresh token server-side where design permits; never print raw refresh tokens in logs. Protect both storage and transit.

### 17.3. Atomic Consumption Pseudocode

```text
function refreshTokenGrant(clientProof, presentedToken, now):
    client = authenticateAndAuthorizeClient(clientProof)
    tokenRecord = lookupRefreshTokenHash(presentedToken)

    if tokenRecord missing:
        return INVALID_GRANT

    atomically:
        family = lockTokenFamily(tokenRecord.familyId)

        if family.revoked or family.absoluteExpiresAt <= now:
            return INVALID_GRANT

        if tokenRecord.wasConsumed:
            triggerReuseInvestigationAndPolicyResponse(family)
            return INVALID_GRANT

        if not clientMatchesBinding(client, family):
            return INVALID_GRANT

        if not subjectAndCurrentGrantStillEligible(family):
            revokeOrRestrictFamily(family)
            return INVALID_GRANT

        markPresentedTokenConsumed()
        newRefreshToken = generateSecureToken()
        saveNewRefreshTokenHashAndVersion(newRefreshToken)

        newAccessToken = issueRestrictedAccessToken(
            client, family.subjectId, currentAllowedScopes(family)
        )

        commitTransaction()

    return newAccessToken, newRefreshToken
```

This is **pseudocode**, not detailing every OAuth provider implementation. Reuse handling must follow security policy and distinguish replay from races; never blindly allow reusing old tokens repeatedly.

### 17.4. Avoiding an "Infinite Refresh Chain"

Even with single-use refresh tokens, a family can rotate endlessly unless bounded.

Consider:

- Policy-defined absolute expiry for the refresh grant/family.
- Idle expiry for the refresh grant where appropriate.
- Authentication freshness / reauthentication intervals.
- Consent / access request / approval expiry.
- User lifecycle and account enabled state.
- Client app lifecycle.
- Revocation on incidents or credential changes.
- Risk-based step-up/reauthorization.

A fresh `exp` on a new token **never grants permanent authorization**.

## 18. Session Renewal and Effective RBAC/ABAC Permissions

### 18.1. Valid Authentication Does Not Mean Valid Authorization

```text
09:00 Lan logs in, app session active.
10:00 HR emits Mover; Lan leaves Project A.
10:05 Browser sends activity, app renews idle session.
10:06 Lan calls GET /projects/A/sensitive-data.
```

The session may remain valid for general app usage while Project A permissions are gone. The backend must return `DENY` for resource A despite successful session renewal.

### 18.2. Stale Token/Role Caches

If the app caches role `Project-A-Reader` inside the session at login, Mover changes may remain invisible until session expiry. Counter with:

- Authorization version / revocation epoch per principal.
- Invalidation events from IAM/IGA/HR.
- Short TTLs on authorization caches.
- Read-through PDP calls for high-risk actions.
- Tight token scopes and bounded lifetimes.
- Runtime resource ownership/ABAC checks.

Define the **maximum acceptable delay** for stripping permissions. Never assume "until next login" is always good enough.

### 18.3. State- and Resource-Based ABAC

An API policy might check:

```text
Subject:
  identityId = IDN-2048
  lifecycle = ACTIVE
  department = FINANCE
  session.active = true
  session.authnFreshEnough = true

Action:
  invoice.approve

Resource:
  tenantId = tenant-vn
  invoice.creatorIdentityId = IDN-701
  invoice.state = PENDING

Environment:
  trustedTime
  riskClass
  SoD exception validity

Permit only if every mandatory guard is satisfied.
```

For sensitive actions, renewal never turns `DENY` into `PERMIT`. The **PDP/PEP** decides from the latest entitlements.

### 18.4. Privilege Elevation and Downgrade

When a user elevates from viewer to admin via JIT:

- Authentication freshness must satisfy policy.
- Elevation scope has short expiry and owner/risk approval.
- Session token/identifier may require rotation or a separate privileged context.
- Elevation expiration must be enforced at the resource server.
- Continued regular login must not extend admin roles.
- Audit session renewal and privilege usage separately.

Never embed admin roles in a long-lived refresh-token grant that keeps reissuing them after the PAM lease ends.

## 19. Session Renewal Across Joiner–Mover–Leaver States

### 19.1. Joiner: When an Account Begins Operating

Accounts may be pre-provisioned before the start date. Never permit session renewal or silent SSO login while `lifecycleState` is not yet eligible, even if credentials exist early.

Guards:

- Identity proofing and account activation complete.
- HR/contractor source confirms start date.
- Entitlement grants approved or birthright per policy.
- Session assurance fits risk tier.
- No security hold or pending deactivation.

### 19.2. Mover: Reducing Permissions Without Killing All Sessions

On Mover:

1. Ingest authoritative HR change with source version.
2. Recompute desired entitlements.
3. Revoke old grants/assignments.
4. Push invalidations to authorization caches and token/session controls.
5. Evaluate whether subsequent session renewal needs step-up/reauth.
6. Ensure active sessions cannot use prior department permissions.
7. Reconcile target app roles and runtime access.

If the new role raises required assurance, the app can demand **fresh authentication** when the user begins operating in the new role.

### 19.3. Leaver: Block Renewal Before Waiting for Timeout

An effective Leaver must trigger:

- Account and IdP SSO disablement per policy.
- Revocation of app sessions/refresh-token families where supported.
- Blocking new token issuance.
- Removal of related roles, groups, API grants, and PAM leases.
- Handling app-local sessions, cached tokens, and unexpired signed JWTs.
- Target readback and effective authorization verification.
- Alerts if sessions stay active past the Leaver timestamp.

**An unexpired session cookie must never override the latest Leaver state.** For systems validating JWTs purely offline, document the residual window and apply risk-proportionate controls.

### 19.4. Rehire

A rehired person may retain the same stable ID, yet job period, manager, and roles are different. Never automatically restore:

- Old application sessions.
- Old refresh-token families.
- Old PAM elevations.
- Unapproved historical role/group grants.
- Session assurance from the previous tenure.

Use `employmentEpoch` or `engagementId` in lifecycle bindings per design so old tokens/sessions cannot bridge into the new tenure.

### 19.5. Contractor/Guest

Contractor expiry and sponsor validity may end earlier than the session's absolute timeout. Session renewal must respect contract/guest grant expiry. Federation from an external IdP proves identity under trust agreements, **not that an internal sponsor still authorizes access**.

### 19.6. Service/Workload Identities

A service using client credentials to fetch fresh tokens after its owner Moves does not need to halt if the workload remains valid and ownership transfers. Yet when a workload is retired/decommissioned:

- Disable client/trust.
- Revoke machine credentials and grants.
- Block new token issuance.
- Handle already-issued tokens at targets.
- Audit credential/session access and reconcile.

## 20. SCIM, Provisioning, and Session Revocation

### 20.1. SCIM User/Group Is Not a Session Protocol

SCIM 2.0 manages `User` and `Group` objects on supporting targets. A system can set `User.active=false` or remove Group memberships to deprovision.

Yet SCIM **does not standardize** how every app invalidates cookies, OAuth refresh tokens, PAM sessions, or JWTs. Thus:

```text
SCIM disable user:
    target account disabled?        verify
    target group removed?           verify
    app-local session terminated?   check separately
    OAuth refresh grants revoked?   check separately
    cached API token still works?   check separately
```

### 20.2. Eventual Consistency

A SCIM PATCH request may receive a 2xx acknowledgment while the app backend/role cache has not refreshed yet. If old tokens keep access during that gap:

- Define propagation/reconciliation SLAs.
- Use runtime current-state checks for high privileges where feasible.
- Audit requests allowed after a revocation event.
- Alert on residual access exceeding policy.
- Never report `REVOKED_VERIFIED` solely on connector success.

### 20.3. Direct Grants and Application-Local Roles

Someone may lose a directory group yet retain an app-local admin role; renewing cookies in the app keeps that role active. Reconciliation must fetch **actual target roles and sessions**, not just IdP/SCIM desired state.

### 20.4. Connector Failures

If a deprovision call times out or returns 429:

1. Never guess whether the command took effect.
2. Read back target state where possible.
3. Retry idempotently with bounded backoff.
4. Keep an open exception/incident with owner and SLA.
5. Block runtime renewal/auth via alternate mechanisms if risk warrants.
6. Close only with verified state evidence or explicit documentation of unobservable paths.

## 21. Separating Session Renewal from Operational Keep-Alives

### 21.1. WebSocket/Streaming

An app using WebSockets may send pings to keep the transport open. **Connection keep-alives do not prove an active user** and must never automatically extend absolute authentication sessions.

Policy should specify:

- Authn/authorization at connection open.
- Periodic/critical-operation rechecks.
- Closing streams on session/grant revocation.
- Reconnect/grace handling on flaky networks.
- Maximum connection lifetimes.
- Server-side cancellation for sensitive actions.

### 21.2. Long Jobs and Background Tasks

A user clicks "Export large report" at 09:00; the job runs 40 minutes. If session idle expires at 09:15, the job may continue under **checked job authorization and bounded scope**, without stretching the browser session to 09:40.

For sensitive data, decide when entitlements are rechecked prior to export/commit and how users download results once the session expires.

### 21.3. API Polling Must Not Renew Sessions

A dashboard polling every 10 seconds that shifts idle expiry keeps sessions active long after the user walks away. Classify routes/activities and enforce absolute timeouts.

### 21.4. UX: Pre-Expiration Reminders

The UI can:

- Warn before projected idle expiry.
- Offer draft saving.
- Let users click "Continue" when allowed by policy.
- Prompt for reauthentication/step-up when needed.
- Never auto-renew via infinite client timers.
- Hide sensitive security event details from unauthenticated parties.
- Handle accessibility and sleeping mobile browsers.

The server must still reject late requests past the deadline even if the UI hasn't refreshed.

## 22. Audit Evidence for Session Renewal

### 22.1. Events to Distinguish

```text
SESSION_CREATED
SESSION_ACTIVITY_ACCEPTED
SESSION_IDLE_RENEWED
SESSION_IDENTIFIER_ROTATED
SESSION_REAUTHENTICATION_REQUIRED
SESSION_REAUTHENTICATED
MFA_STEP_UP_COMPLETED
ACCESS_TOKEN_REFRESHED
REFRESH_TOKEN_ROTATED
REFRESH_TOKEN_REUSE_DETECTED
SESSION_IDLE_EXPIRED
SESSION_ABSOLUTE_EXPIRED
SESSION_REVOKED
TOKEN_GRANT_REVOKED
SSO_LOGOUT_RECEIVED
SESSION_RENEWAL_DENIED_LIFECYCLE
SESSION_RENEWAL_DENIED_RISK
PRIVILEGED_SESSION_EXPIRED
TARGET_ACCESS_DENIED_AFTER_REVOKE
```

You need not log every poll/request at INFO and flood storage. Capture sufficient audit trails to explain renewal decisions and anomalies, sampling/aggregating appropriately without dropping key security events.

### 22.2. Sample Event JSON

```json
{
  "eventType": "SESSION_IDLE_RENEWED",
  "sessionReference": "hashed-or-opaque-session-reference",
  "subjectIdentityId": "IDN-2048",
  "targetApplication": "FINANCE_PORTAL",
  "identityLifecycleVersion": 94,
  "sessionCreatedAt": "2026-12-05T01:00:00Z",
  "lastMeaningfulActivityAt": "2026-12-05T01:12:00Z",
  "previousIdleExpiresAt": "2026-12-05T01:15:00Z",
  "newIdleExpiresAt": "2026-12-05T01:27:00Z",
  "absoluteExpiresAt": "2026-12-05T09:00:00Z",
  "renewalPolicyVersion": "session-v5",
  "decision": "ALLOW",
  "correlationId": "APP-SESSION-90211",
  "eventTime": "2026-12-05T01:12:00Z"
}
```

This is an **illustrative internal schema**, not an OIDC, OAuth, SCIM, or SIEM product standard. Never log session cookies, raw refresh tokens, access tokens, passwords, OTPs, or private keys.

### 22.3. Evidence for Denied Decisions

Distinguish:

- `IDLE_EXPIRED`.
- `ABSOLUTE_EXPIRED`.
- `ACCOUNT_DISABLED`.
- `LEAVER_REVOKED`.
- `AUTH_FRESHNESS_REQUIRED`.
- `RISK_HOLD`.
- `REFRESH_REUSE_DETECTED`.
- `TOKEN_BINDING_FAILED`.
- `POLICY_UNAVAILABLE`.

Recording reason codes aids analysis, while API responses to clients need not disclose internal details to attackers. Map to appropriate protocol/UX errors.

### 22.4. Protecting Audits

Renewal audits require:

- Session references unusable as live credentials.
- Log integrity, access controls, retention, and ownership.
- Time synchronization and event sequencing.
- Correlation across IdP/RP/AS/API/HR.
- Access restrictions protecting IP/device metadata where collected.
- Alerts when a principal renews continuously from anomalous contexts.
- Retrieving Leaver revocation evidence without retaining raw tokens.

A log stating "session revoked" does not prove tokens became invalid at every verifier.

## 23. Operational Metrics and Alerts

| Metric | Meaning |
|---|---|
| **Active sessions per identity** | Session concentration and concurrent access |
| **Idle renewal rate** | Sessions extended by activity |
| **Absolute expiry enforcement** | Share of sessions never exceeding hard cap |
| **Reauthentication frequency** | Frequency of required re-verification per risk/policy |
| **Step-up completion/denial** | Whether users meet required assurance |
| **Refresh-token reuse detections** | Replay, concurrency defects, or compromise signals |
| **Refresh failure rate by reason** | Expired, revoked, client mismatch, network |
| **Mean refresh token family age** | How long grants persist |
| **Session revocation latency P50/P95** | From revoke event to real blocking |
| **Post-Leaver accepted requests** | Residual access after lifecycle termination |
| **Post-Mover old-role permits** | Stale authorization after role change |
| **Stale token/session acceptance count** | Tokens still accepted post-revocation |
| **Session store CAS conflict rate** | Concurrency/rotation contention |
| **Multi-tab duplicate refresh attempts** | Quality of client single-flight coordination |
| **SSO silent auth failure rate** | Shifts in IdP/browser behavior |
| **Unauthorized renewal attempts** | Renewal calls on expired/revoked sessions |
| **Cookie security attribute compliance** | `Secure`/`HttpOnly`/`SameSite`/prefix correctness |
| **Privileged elevation overrun** | Admin access active past TTL |
| **Logout scope verification** | Whether target sessions actually terminated |

Measure **denominators, failure breakdowns, and source coverage**. A high refresh success rate does not prove absence of session hijacking unless reuse, anomalous access, and post-Leaver permissions are measured too.

### 23.1. High-Priority Alerts

- Session idle-renewed past absolute expiry.
- Revoked session still receiving high-risk permits.
- Leaver silently SSO-logging back into targets.
- Mover exercising revoked roles in APIs.
- Refresh token reused from two distinct contexts.
- Refresh family outliving policy limits.
- PAM elevation used past `validUntil`.
- IdP logout events stuck in queue while app sessions stay active.
- Production cookies missing `Secure`/`HttpOnly`.
- Background polling keeping sessions alive endlessly.
- Auth service/authorization cache unavailable while app fails open.
- App minting new access tokens with roles stronger than approved grants.

Alerts need owners, severities, response SLAs, controlled suppression, and runbooks.

## 24. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Equating `refresh token` with session cookie | Revokes the wrong artifact | Separate AS grants, RP sessions, API tokens |
| Pushing absolute expiry on every request | Session lives forever | Immutable absolute cap per policy |
| Polling auto-renews idle | Fails to detect user absence | Count only meaningful activity |
| Treating new token `iat` as fresh MFA | Bypasses reauthentication | Check `auth_time`/step-up events |
| Not rotating session ID after login | Session fixation | Renew identifier and invalidate old ID |
| Rotating ID while keeping old ID forever | Wide replay window | Short transition, binding/risk controls |
| Renewing revoked session due to race | Resurrects revoked session | Atomic/CAS updates and state guards |
| Undetected refresh token reuse | Replay / forked token families | Atomic rotation and reuse policy |
| Overly strict reuse detection for multi-tab | False logouts under concurrency | Client single-flight + server controls |
| Copying roles on token refresh | Residual privilege post-Mover | Recompute current grants |
| Trusting offline JWTs too long | Leavers keep access | TTL/introspection/current-state guards |
| Treating IdP logout as app logout | App-local sessions survive | Back-channel/server revocation where supported |
| Treating SCIM 204 as session death | App still holds tokens/cookies | Readback and runtime verification |
| Clearing browser cookie only | Attacker-held copy stays active | Server-side invalidation |
| Missing `HttpOnly`/`Secure` on session cookies | Easy leakage and insecure transport | Cookie config and XSS defense |
| Frontend-only CSRF guards | Renewal/logout vulnerable to CSRF | Server-side guards |
| UI-modal-only reauthentication | API bypass | Enforce assurance at PEP |
| No absolute grant/family expiry | Overly long refresh chains | Bounded lifetime and risk review |
| Valid-issuer token with wrong audience | Cross-service token confusion | Validate audience and resource policy |
| Treating IP as identity | False positives / bypasses | Device/IP as risk signals only |
| Not checking authz before commit | In-flight privileged action post-revoke | Revalidation and transaction guards |
| Allowing access on session store error | Fail-open | Risk-aligned safe failure behavior |

## 25. End-to-End Session Renewal Testing

### 25.1. Timing Tests

| Test | Expected Result |
|---|---|
| Active session, meaningful request before idle deadline | Idle expiry extends per rule |
| Inactivity past idle timeout | Session no longer usable |
| Continuous polling without user activity | Does not keep session alive against policy |
| Continuous user activity up to absolute expiry | Forces reauth/new session per policy |
| Request at exact boundary `now == expiresAt` | Treated as expired per semantics |
| Client clock tampered with | Does not change server decision |
| Token refreshed after stale auth | Does not treat user as freshly MFA'd |
| JIT elevation expires before session | Admin permissions rejected |
| Refresh-token family reaches absolute expiry | Cannot keep rotating forever |
| Cookie `Max-Age` longer than server session | Server still rejects expired session |

### 25.2. Security Tests

| Test | Expected Result |
|---|---|
| Session ID retained across login | Rotated to prevent fixation |
| Missing/corrupt or random cookie | Unauthenticated |
| Stolen cookie used after revocation | Server rejects |
| Third-party `GET` link to renewal | Cannot bypass policy/CSRF |
| Cross-site request lacking required CSRF proof | Rejected |
| JWT invalid signature/issuer | Rejected |
| Validly signed JWT with wrong audience | Rejected |
| Used refresh token replayed | Reuse detection or rejection per policy |
| Refresh token presented by wrong client | Invalid grant |
| Disabled client uses old refresh token | Does not mint new tokens |
| Step-up expired on admin request | Reauthentication/deny |
| Same identity uses two accounts to bypass SoD | Policy enforces stable identity |
| App user under security hold | Renewal and actions blocked |
| Session identifier in logs/URLs | Tests detect leakage |
| Attacker sends forged `userActive=true` | Server ignores untrusted claim |
| API called with app-only token on user's behalf | Never drops user authorization checks |

### 25.3. Distributed and Concurrency Tests

| Test | Expected Result |
|---|---|
| Two tabs refresh same token | Atomic rotation; controlled race handling |
| Two nodes renew concurrently | Never overwrite `revokedAt`/version |
| Leaver arrives between validate and expiry update | Never resurrects session |
| Mover arrives before privileged action commit | Recheck entitlement and deny if lost |
| Stale session store replica | Cannot exceed policy |
| Refresh times out after AS rotated | Client recovery creates no replay hole |
| One tab logs out while another sends request | Server revocation still enforced |
| Refresh-token family revoked | All subsequent refreshes rejected |
| Back-channel logout arrives late | Detected and handled within limits/SLA |
| SCIM disable hits 429 | Retry/readback/exception; never falsely verified |
| Unrefreshed role cache | Test catches old-role permit |
| Background job runs after session expires | Never extends browser session; separate job guard |

### 25.4. JML and Permission Lifecycle Checks

- [ ] Joiners before start date hold no out-of-policy active sessions.
- [ ] Movers keep authentication sessions while losing old roles.
- [ ] Movers gaining high-risk roles satisfy fresh step-up.
- [ ] Leavers are blocked from renewal immediately per policy.
- [ ] IdP-disabled users cannot silent-login once ineligible.
- [ ] App-local cookies cannot exercise revoked roles.
- [ ] Residual offline access tokens have documented risk windows.
- [ ] Rehires do not reuse sessions/grants from prior employment epochs.
- [ ] Expired contractors cannot renew past entitlement expiry.
- [ ] Expired privileged grants/JIT are never extended by user activity.
- [ ] Retired workloads stop obtaining new tokens.
- [ ] Workload owner Leaver triggers ownership handover / risk-based credential rotation.

### 25.5. Observable Test Evidence

A PASS test should capture:

1. Safe-reference session/subject IDs.
2. Policy version and trusted timestamps.
3. Expected vs. actual renewal decisions.
4. Source lifecycle/grant versions.
5. Store/version guard outcomes.
6. Target API status/authorization outcomes.
7. Logs/metrics/correlation IDs.
8. Zero raw credentials in outputs.
9. Explicit exceptions if targets cannot prove runtime denial.
10. Documented residual-window risk where providers lack immediate revocation.

**Never replay real production tokens to "test" outside authorized testing procedures.**

## 26. Practice Scenario: Session Renewed After Mover and Leaver

### 26.1. Context

An enterprise runs HRIS, IdP SSO, IGA, SCIM, and a Finance web portal. The portal stores sessions in Redis, uses OIDC login, and holds OAuth refresh tokens for an auxiliary API.

Current design:

- Idle timeout: 15 minutes.
- Absolute timeout: 8 hours.
- Frontend calls `/session/ping` every minute.
- Backend extends the session on **every** HTTP request.
- Authorization roles are stored in the session at login.
- Logout only deletes the browser cookie.
- Resource server verifies JWTs offline without reading grant status.
- Token refreshes run from two tabs without single-flight.

Time values in this case are for learning only.

### 26.2. Timeline

```text
08:00  Lan logs in to IdP SSO and Finance Portal.
       App session created; role FINANCE_EXPORT cached.

08:05  Lan opens two dashboard tabs.
       Each tab sends /session/ping every minute.

09:00  Lan leaves desk without logging out.
       Browser tabs keep polling.

10:00  HR emits Mover: Lan moves Finance -> Operations.
       IGA removes FINANCE_EXPORT in directory.
       Portal keeps old role in Redis.

10:05  Refresh token RT-1 used by Tab A.
       AS issues RT-2. Tab B concurrently uses RT-1,
       gets flagged "reuse detected" and logged out.

10:10  IdP receives Mover notification but sends no
       logout event to Finance Portal.

11:00  Finance API still permits invoice.export using
       cached session role and old-scope JWT.

12:00  HR emits Leaver: Lan's departure is effective.
       IdP account and SCIM User disabled.

12:01  Portal still receives /session/ping and extends idle.
       Old JWT token remains unexpired.

12:05  Investigator holding Lan's browser cookie
       calls export API: request still Permits.

12:15  Help desk clicks "Logout everywhere", yet
       browser only deletes cookie; Redis session unrevoked.

16:00  Absolute cap from 08:00 session arrives, yet
       code accidentally slid absoluteExpiresAt on each ping.
```

### 26.3. Analysis Questions

1. Why shouldn't polling sustain the session under idle policy?
2. Which milestone must stay immutable during idle renewal?
3. Does cookie renewal prove Lan just completed MFA?
4. Why doesn't Mover necessarily end every authentication session, yet must revoke Finance rights?
5. Why could a pre-Mover JWT still allow export?
6. How should two tabs refreshing `RT-1` concurrently be handled?
7. Once Leaver takes effect, which sessions/tokens/grants must be evaluated?
8. Does SCIM `active=false` automatically invalidate cookies and JWTs at the Portal?
9. Why doesn't client-side logout stop someone holding an old cookie?
10. What logic bug pushed absolute expiry forward on every ping?
11. How must PEP/PDP, the Redis session store, and the AS change?
12. What evidence is needed to close this case honestly?

### 26.4. Step-by-Step Solution

**Step 1 — Identify bypassed controls.** `/session/ping` is background traffic, proving no intentional activity. Extending idle timeout on every request keeps sessions alive long after users leave. Define meaningful activity and an immutable absolute cap.

**Step 2 — Fix the timing model.** Persist `createdAt`, `idleExpiresAt`, and `absoluteExpiresAt` separately. Renewal moves idle expiry only to `min(now + idleTimeout, absoluteExpiresAt)`, leaving the absolute cap untouched. Reject requests past deadlines.

**Step 3 — Prevent fixation and races.** Rotate session identifiers after login/step-up per policy; use CAS/versioning in Redis or session storage so updates never overwrite revocations. Logout must invalidate the server-side session, not just clear cookies.

**Step 4 — Handle Mover.** IGA must propagate role changes and authorization versions to the Portal/API. The Portal may keep the authentication session, yet `invoice.export` must DENY once Lan lacks entitlement. Never rely on stale login-time role caches indefinitely.

**Step 5 — Fix refresh token rotation.** AS enforces atomic refresh-token family updates; clients coordinate single-flight across tabs. `RT-1` reuse is evaluated per policy, avoiding both replay holes and unnecessary false positives. On Leaver, revoke the family and block new tokens.

**Step 6 — Handle JWTs and APIs.** Resource servers must not blindly trust stale scopes if risk demands fast revocation. Use current-state authorization, introspection/revocation, or short token TTLs with compensating controls; disclose limitations if offline JWT verification remains.

**Step 7 — Leaver/SSO/SCIM.** Disable accounts, revoke IdP/RP sessions, refresh grants, app roles, and PAM sessions; perform target readback. Never treat SCIM disablement success as proof all tokens are dead.

**Step 8 — Verification and audit.** Reconstruct the timeline with trusted timestamps, HR event versions, safe-reference cookie/session IDs, AS token-family events, app logout/renewal decisions, resource-server authorization outcomes, and post-revoke DENY tests. Document exceptions for targets that cannot block immediately.

### 26.5. Desired Architectural Outcome

```text
Before:
  Polling → renew endlessly
  Session cache → keep old role
  Client logout → cookie removed only
  SCIM user disable → assumed all sessions dead

After:
  Meaningful activity → bounded idle renewal
  Immutable absolute expiry → required reauth
  Current lifecycle/grants → runtime authorization
  Atomic session renewal → cannot override revoke
  Server-side logout → session invalidation
  Refresh rotation + family revoke → controlled issuance
  IdP/SCIM/PAM/API coordination → validated outcomes
  Readback + test DENY → evidence of revocation
```

### 26.6. True/False Exercise

1. "Session renewal may extend idle expiry, not necessarily absolute expiry."
2. "An automated polling request is reliable proof a human is sitting at the computer."
3. "Session ID rotation and reauthentication are two different mechanisms."
4. "Access-token refresh via a refresh token proves the user just completed MFA."
5. "An IdP SSO session and an application RP session can have separate lifetimes."
6. "App A logout automatically guarantees App B and all API tokens are revoked immediately."
7. "An unexpired session cookie can still be rejected by the server if the session was revoked."
8. "A validly signed JWT automatically proves the user still holds current entitlements."
9. "Leaver should block renewal and audit residual tokens/sessions."
10. "Mover may require updating authorization without necessarily deleting all login sessions."
11. "An `HttpOnly` cookie blocks all CSRF requests sent by malicious JS."
12. "`SameSite` helps, yet does not always replace CSRF protection."
13. "An absolute timeout pushed forward on every request can create an endlessly living session."
14. "A new token's `iat` is always equivalent to a new `auth_time`."
15. "OIDC `max_age` can be used to request authentication freshness per OIDC semantics."
16. "Silent login via `prompt=none` always succeeds if the app still has a cookie."
17. "Refresh token rotation can assist in detecting token reuse."
18. "Two tabs refreshing simultaneously can cause false-positive reuse if uncoordinated."
19. "Servers must handle refresh token consumption atomically per design."
20. "A request arriving after idle expiry can resurrect the session without reauth."
21. "Browser cookie `Max-Age` determines whether the server session still holds permissions."
22. "Step-up must be enforced at the API for sensitive actions."
23. "SCIM `User.active=false` universally dictates how every SaaS deletes all JWTs."
24. "PAM JIT expiry does not automatically extend when the user's session renews."
25. "Logging out by clearing the client cookie suffices to invalidate an attacker-copied cookie."
26. "Role caches in sessions can become stale after Mover."
27. "Session renewal across multiple nodes must handle versions, clocks, and revocation propagation."
28. "A static IP is always strong enough identity binding for mobile users."
29. "Refresh-token families may require independent absolute expiry."
30. "Session renewal can coexist with denying an action via ABAC."
31. "Never log raw session cookies or refresh tokens."
32. "An HTTP 2xx from a SCIM connector suffices to conclude effective API access is gone."
33. "A Leaver should not silently log back into old apps merely because an IdP cookie lingers."
34. "Workload credentials need separate lifecycles even if the human owner switches roles."
35. "Final outcomes require readback and runtime deny checks within policy scope."

**Answers:** 1 True; 2 False; 3 True; 4 False; 5 True; 6 False; 7 True; 8 False; 9 True; 10 True; 11 False; 12 True; 13 True; 14 False; 15 True; 16 False; 17 True; 18 True; 19 True; 20 False; 21 False; 22 True; 23 False; 24 True; 25 False; 26 True; 27 True; 28 False; 29 True; 30 True; 31 True; 32 False; 33 True; 34 True; 35 True.

## 27. Session Renewal Implementation Checklist

### Before Releasing the Feature

- [ ] Clearly define IdP sessions, RP sessions, tokens/grants, and PAM sessions.
- [ ] Separate idle, absolute, renewal/rotation, and reauth policies.
- [ ] Ensure absolute caps cannot be renewed past limits.
- [ ] Ensure meaningful activity excludes routine polling/heartbeats.
- [ ] Ensure session identifiers are sufficiently random and rotated post-login per policy.
- [ ] Verify cookie `Secure`, `HttpOnly`, `SameSite`, `Path`/`Domain`.
- [ ] Implement CSRF, origin checks, and XSS protections appropriately.
- [ ] Ensure API renewal/authz does not rely solely on the frontend.
- [ ] Define session store/version guards and revocation behavior clearly.
- [ ] Client token refresh uses single-flight; AS uses atomic rotation.
- [ ] Refresh tokens/client grants have absolute expiry/revocation policies.
- [ ] Risk-based MFA step-up applies to sensitive actions.
- [ ] JML event, current entitlement, and SoD checks in place where needed.
- [ ] Logout/revocation plan covers IdP, RP, AS, and PAM.
- [ ] Never log raw cookies/tokens/credentials.

### During Operations

- [ ] Renewal never extends absolute expiry.
- [ ] Node clocks and authoritative sources remain trustworthy.
- [ ] Background polling does not continuously renew against policy.
- [ ] Role/entitlement caches invalidate after Mover/Leaver.
- [ ] Refresh-family reuse/anomalous events are monitored.
- [ ] Access-token audience, issuer, scope, and current grants are validated.
- [ ] Concurrent sessions are managed per risk.
- [ ] Multi-tab/mobile offline/retry paths leave no replay holes.
- [ ] Leavers can no longer renew at targets.
- [ ] Privileged/JIT sessions never outlive their lease.
- [ ] Session revocation latency and residual access are measured.
- [ ] IdP silent-auth failures do not fail open.
- [ ] Unavailable lifecycle/PDP sources fail safely.

### On Logout, Revocation, or Incidents

- [ ] Server-side session is invalidated.
- [ ] Refresh token family/grant is revoked per required scope.
- [ ] Cookies are cleared without relying solely on client-side cleanup.
- [ ] Unexpired access tokens are handled per risk and provider capability.
- [ ] App-local and directory groups/roles are reconciled.
- [ ] PAM elevations and separate sessions are addressed.
- [ ] In-flight high-risk actions are rechecked prior to commit.
- [ ] Auditing covers session/actor/lifecycle/authorization thoroughly.
- [ ] Negative tests run after revocation.
- [ ] Transparent exceptions opened if targets lack runtime proof.
- [ ] Queued events or stale callbacks cannot re-grant access.

## 28. Principles to Remember

1. **Session renewal is valid only while the session remains permitted to continue**; it is not an automatic entitlement on every request.
2. **Idle timeout and absolute timeout are two independent bounds.** Extending idle must never push the absolute limit.
3. **Session ID rotation, reauthentication, MFA step-up, and OAuth token refresh are distinct mechanisms.**
4. **IdP SSO sessions, app RP sessions, refresh-token grants, and PAM sessions have separate owners and lifetimes**; govern their boundaries explicitly.
5. **Never count background polling or client timers as absolute proof of user activity.**
6. **Protect cookies, enforce expiration server-side**, and rotate session identifiers at proper security boundaries to stop fixation.
7. **Refresh-token rotation must prevent replay and handle concurrency**, especially for multi-tab, mobile, and distributed AS setups.
8. **Newly issued tokens do not prove fresh user authentication**; use `auth_time`/`max_age`/step-up appropriately.
9. **OAuth access-token refresh must never escalate permissions beyond the grant**, and grants/token families need expiration/revocation policies.
10. **Offline JWT validation can create residual access windows**; apply current-state checks or risk-proportionate controls.
11. **Mover must strip old permissions even while login sessions remain active**, whereas Leaver must stop renewal and revoke access per policy.
12. **SCIM/IdP/SSO/logout events do not automatically delete every session or token across all apps**; readback and enforcement are required.
13. **RBAC/ABAC, SoD, JIT, and resource scopes are evaluated at execution time**, never trusting login-time cached roles indefinitely.
14. **Session store / refresh grant updates must prevent races** so renewal events never overwrite revocations or resurrect old sessions.
15. **Audits must distinguish renewal, rotation, reauth, token refresh, revocation, and effective denial**, containing zero raw secrets.
16. **When current state cannot be sufficiently verified, never fail open on sensitive operations.**
17. **Security outcomes must be verified across IdP/RP/AS/API/PAM within scope**, never solely from an HTTP status or browser UI.

Governing **Session renewal** within **Session management** preserves smooth user workflows without turning a cookie, refresh token, or old SSO login into perpetual access. By tying session policies to **Joiner–Mover–Leaver, IdP/SSO, IAM/IGA, SCIM, RBAC/ABAC, PAM, auditing, and service/workload identities**, organizations renew **the right session, at the right time, at the right assurance, with current permissions**, curbing **session hijacking, privilege creep, and residual access**.
