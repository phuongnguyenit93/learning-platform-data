# Federation Logout: Signing Out in Federated Identity Systems

In **identity federation**, users can sign in to multiple applications using an identity authenticated by an **Identity Provider (IdP)**. An application relying on an IdP is commonly called a **Relying Party (RP)** in OpenID Connect (OIDC) or a **Service Provider (SP)** in SAML. **Single Sign-On (SSO)** reduces repeated credential prompts, yet introduces a critical question: **when a user clicks "Sign out," which sessions actually end?**

**Federation logout** is the set of mechanisms and workflows to terminate or signal termination of **federated authentication sessions** between the IdP and participating applications. It may include signing out of one application, ending the central sign-in session at the IdP, notifying other applications, and handling related tokens/sessions. **Not every application receives or executes logout the same way**, so "signed out of SSO" does not automatically mean every SaaS session, API token, and access permission disappears.

This lesson belongs to the **Federation** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Within **Joiner–Mover–Leaver (JML)** identity lifecycle management, federation logout connects to IdP/SSO, SCIM, RBAC/ABAC, session management, service accounts, auditing, and the goal of reducing residual access. The focus is understanding the **technical boundaries of logout**, choosing suitable mechanisms, and verifying actual outcomes rather than merely displaying a "You are signed out" screen.

After this lesson, you can distinguish local logout, IdP logout, and federated Single Logout; describe common OIDC and SAML mechanisms; design session correlation, logout message validation, and error handling; and explain why Leavers still require deprovisioning and permission revocation at each target system.

## 1. Which Sessions Exist When Using SSO?

Suppose an employee opens three apps: CRM, reporting system, and project management tool. All three share an IdP. When signing into CRM, the employee authenticates with the IdP; later when opening the reporting system, the IdP may recognize the active authentication session and complete SSO without prompting for credentials again.

Such a system can hold **multiple independent states**:

| Component | Created Where? | Purpose | What Happens on Logging Out of One App? |
| --- | --- | --- | --- |
| **IdP / SSO session** | IdP, typically via browser cookie/session | Records that the user authenticated at the IdP | May persist if only the app session is deleted |
| **RP/SP session** | At each app: CRM, reports, projects | Maintains local app login state | Must be destroyed or expire at that exact app |
| **OIDC ID token** | Issued by IdP to RP | Delivers authentication result and identity info within client scope | Not a mechanism to log out all apps; distinct from access token |
| **Access token** | Issued by authorization server per OAuth flow | Enables client to call APIs within granted scope and lifetime | May remain accepted by APIs until expiry or blocked via dedicated mechanisms |
| **Refresh token** | Issued by authorization server if flow/policy allows | Requests new access tokens | Requires dedicated revocation/issuance controls if goal is to stop minting tokens |
| **Role/entitlement** | IAM, IdP, or target system | Decides permitted actions/resources | Not automatically deleted just because the user clicked Logout |
| **Third-party app session** | Another federated application | Maintains that app's state | Invalidated only if it receives/executes logout or uses other controls |

A **local logout** in CRM may clear CRM cookies, yet if the IdP session persists, reopening CRM can trigger instant SSO re-login. Conversely, when the IdP session ends, **a previously created reporting session** may keep running unless the app receives a logout notification or re-checks state.

That is why three layers must be separated: **IdP session**, **application session**, and **API/token access**. Never use a single `loggedOut=true` flag to describe the entire federation ecosystem.

## 2. Local Logout, IdP Logout, and Federated Logout

| Concept | Target Scope | What Is Achieved | Limitations |
| --- | --- | --- | --- |
| **Local logout** | One RP/SP or one session inside an app | Destroys app session/cookies in chosen scope | IdP session and other apps may stay active |
| **IdP logout** | Central login session at the IdP | Prevents current SSO session from being reused for silent re-login | Does not automatically delete all RP/SP sessions or access tokens |
| **Federated Single Logout (SLO)** | Participating federation parties supporting coordinated logout | Notifies or requests apps to end related sessions | Depends on protocol, config, reachability, and how RPs/SPs execute |
| **Logout all sessions / all devices** | Multiple sessions or devices of the same subject | Typically requires dedicated central session management and scope policies | Cannot be inferred from a single logout request in the current browser |
| **Account disable / deprovisioning** | Identity, accounts, and access rights | Blocks new logins, removes or disables permissions per JML | Still requires handling tokens, sessions, and target accounts as needed |

**Single Logout is a coordination goal, not an absolute guarantee.** Some apps implement local logout only; some support OIDC RP-Initiated Logout without front-channel/back-channel logout; some SPs support SAML SLO per specific metadata and bindings. Operators must **verify each integration**, never assuming support just because SSO works.

### "Sign out" and "Sign out everywhere"

A normal **Sign out** button should state its scope clearly. For example, "Sign out of this application" differs from "Sign out of linked applications in this browser" and differs from "End all sessions on all devices." Display a message claiming signed out everywhere only when the system truly has the **mechanisms, scope, and evidence** to accomplish it.

## 3. Federated Logout Model Across IdP and Multiple Apps

```mermaid
flowchart LR
    U[User] --> A[App A / RP]
    U --> B[App B / RP]
    U --> C[App C / RP]
    A -->|SSO| I[Identity Provider]
    B -->|SSO| I
    C -->|SSO| I
    A -->|Logout request| I
    I -.->|Logout notification when supported| B
    I -.->|Logout notification when supported| C
    A -->|Destroy session A| SA[(Session A)]
    B -->|Destroy session B if notification received/verified| SB[(Session B)]
    C -->|Destroy session C if notification received/verified| SC[(Session C)]
```

Dashed arrows represent **capabilities**, not guarantees. If B lacks federated logout support, B may retain its session until expiration. If system C is temporarily unreachable, IdP logout may succeed while C has yet to destroy its session. Discrepancies must be recorded and handled, especially for sensitive resources.

A solid design must answer: **who initiates logout**, **which sessions exist at IdP and RPs/SPs**, **over which channels logout messages travel**, **which sessions apps verify and destroy**, **how failures are reported and retried**, and **how users are informed of the actual scope**.

## 4. OIDC RP-Initiated Logout: Application Requests IdP to End Session

In **OpenID Connect**, a common approach is **RP-Initiated Logout**: the application holding a user's session starts logout by redirecting the browser to the **logout endpoint** of the OpenID Provider (OP, acting as IdP). The OP handles session termination per configuration and may redirect the user to a registered post-logout address.

### Conceptual Flow

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant RP as Application / RP
    participant OP as IdP / OpenID Provider
    U->>RP: Select Sign out
    RP->>RP: Destroy local session, state, and related cookies
    RP-->>U: Redirect to OP logout endpoint
    U->>OP: RP-Initiated Logout request
    OP->>OP: Verify request and process IdP session per policy
    OP-->>U: Redirect to registered URI if appropriate
    U->>RP: Land on post-logout page
```

The diagram illustrates a typical sequence only. Some systems prompt user confirmation, or handle logout differently across browsers. The IdP ending its session **does not prove** all federated apps destroyed their sessions; that depends on separate notification and enforcement mechanisms.

### Common Parameters

| Parameter | Purpose | Security Notes |
| --- | --- | --- |
| `id_token_hint` | Hint about the session/ID token the RP received, helping OP identify logout context | May contain identity details; shield from logs, referrers, and URL exposure |
| `post_logout_redirect_uri` | Destination to send browser after logout handling | Must validate against list registered with OP; reject arbitrary redirects |
| `state` | Value generated by RP to bind request with post-logout response | Generate unpredictably, verify on return; never use as auth token |
| `client_id` | Identifies RP, needed in certain configs or when token hint is absent | Must belong to registered client and match OP rules |
| `logout_hint` | Additional hint about session or user per OP mechanism | Must never be used alone as proof of authority to log out |

Not every OP supports the same parameter set and policies, so consult the provider's discovery document and configuration docs. Some environments call this endpoint `end_session_endpoint`.

Conceptual example, **not real URLs to copy into production**:

```text
OP logout endpoint: https://idp.example.org/oidc/logout
  id_token_hint              = <ID_TOKEN_ISSUED_TO_THIS_RP>
  post_logout_redirect_uri   = https://app.example.org/signed-out
  state                      = <UNPREDICTABLE_CORRELATION_VALUE>
```

Parameters must be URL-encoded properly in real requests. Never set `post_logout_redirect_uri` from an unvalidated user-supplied URL parameter: doing so creates an **open redirect**. Also never log raw `id_token_hint` or sensitive logout flow data.

### Local Logout at the RP Remains Vital

The RP should destroy its local session and clear corresponding cookies securely, **without waiting for a redirect back from the IdP to consider the RP session ended**. If a user closes the browser mid-flow, the local session should not stay usable. Other sessions of the same user at the RP are terminated only if session policy and management mechanisms support it.

## 5. OIDC Front-Channel Logout: Notifications via Browser

**Front-Channel Logout** uses the browser to deliver notifications from the OP to supporting RPs, such as loading registered logout URIs. Upon receiving the notification, each RP attempts to destroy the matching session.

```mermaid
sequenceDiagram
    participant U as Browser
    participant OP as OpenID Provider
    participant A as RP A
    participant B as RP B
    U->>OP: Perform logout at OP
    OP-->>U: Page/flow containing logout URIs
    U->>A: Access front-channel logout URI A
    U->>B: Access front-channel logout URI B
    A->>A: Locate and destroy matching session
    B->>B: Locate and destroy matching session
```

This method feels natural in browsers, yet depends on **the browser actually loading those URIs**. Third-party cookie restrictions, iframe/browser policies, closing tabs prematurely, or network errors can stop an RP from receiving sufficient context or matching the session.

Implementations must verify how they use session identifiers like `iss` and `sid` when available, RP ability to map to local sessions, endpoint URL controls, and vendor security requirements. **Never treat front-channel logout as a guaranteed channel**, especially for urgent blocking of privileged accounts.

## 6. OIDC Back-Channel Logout: IdP Sends Direct Notification to RP

**Back-Channel Logout** lets the OP send a **Logout Token** to an RP's backend endpoint, independent of whether the user's browser stays open or loads iframes. This is generally more reliable for notifying backend-enabled apps to end sessions, yet still requires **the RP to be online, receive the message, and execute session destruction properly**.

### Conceptual Flow

```mermaid
sequenceDiagram
    participant U as User
    participant OP as OP / IdP
    participant RP as RP backend
    participant Store as RP session store
    U->>OP: Request logout or session terminated
    OP->>RP: POST Logout Token to backchannel_logout_uri
    RP->>RP: Verify token and prevent replay
    RP->>Store: Look up session by iss + sid/sub and invalidate
    Store-->>RP: Updated state
    RP-->>OP: Delivery result per protocol
```

A Logout Token is a **JWT for logout events**, **not an access token for business APIs**. The RP must validate attributes per federation config and applicable spec, including:

- **Valid signature and accepted algorithm**, verified against configured trusted keys; never accept unverified JWTs.
- **`iss` (issuer)**: matches trusted OP; never match a different issuer merely sharing `sub`.
- **`aud` (audience)**: contains the client ID of the logout-receiving RP.
- **`iat` and `jti`**: valid issuance timestamp and token identifier to detect duplicates/replay per policy.
- **`events`**: contains the protocol-defined logout event, not an arbitrary caller-supplied event.
- **`sid` and/or `sub`**: session or subject linking data to identify exact sessions to end.
- **No `nonce`** inside the Logout Token per back-channel mechanism requirements.

**Illustrative payload example**, not a real signed JWT:

```json
{
  "iss": "https://idp.example.org",
  "aud": "reports-client",
  "iat": 1795399200,
  "jti": "logout-event-9b3e",
  "sub": "user-8af2",
  "sid": "op-session-a92d",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

The RP must use a **session mapping mechanism** stored at login: which RP session was created from which `(issuer, subject, sid)`. If the message supplies `sid`, scope may be a specific OP session; if it supplies `sub` without `sid`, the RP handles subject sessions per protocol rules and RP policy. **Never use username or email alone as the revocation key**, as they can change, collide, or be recycled.

### Back-Channel Logout Processing Pseudocode

```text
onBackchannelLogout(logoutJwt):
    claims = verifySignedLogoutToken(
        logoutJwt,
        trustedIssuer,
        expectedClientId,
        configuredAlgorithmsAndKeys
    )

    requireValidIssuedAtAndRequiredClaims(claims)
    requireLogoutEventClaim(claims.events)
    requireNoNonceClaim(claims)
    require(claims.sid exists OR claims.sub exists)

    if replayStore.alreadyProcessed(claims.iss, claims.jti):
        return SUCCESS_ALREADY_HANDLED

    atomicallyMarkProcessed(claims.iss, claims.jti)
    sessions = findLocalSessionsByIssuerAndSidOrSubject(claims)
    revokeMatchedLocalSessions(sessions)
    auditWithoutTokens(claims.iss, claims.jti, sessions.count)
    return SUCCESS
```

This pseudocode illustrates conceptual controls only. Production implementations must address atomicity between marking the event and destroying sessions, network faults, post-incident recovery, `jti` retention limits, concurrency, retries, and full spec compliance. **Never trust `sid` or `sub` sent to a logout endpoint before verifying the token.**

If an RP only clears browser cookies, it cannot process Back-Channel Logout because no browser participates. The RP needs **server-side session state or an enforceable token/session invalidation mechanism**. With self-contained session JWTs, suitable strategies are required—such as short lifetimes, backend-checked session versions, or risk-appropriate revocation lists; sending a Logout Token alone does not make old JWTs vanish.

## 7. SAML Single Logout (SLO)

In **SAML 2.0**, the application is typically called a **Service Provider (SP)** and the authenticating system an **Identity Provider (IdP)**. SAML defines **Single Logout** using messages such as `LogoutRequest` and `LogoutResponse`. A session may be identified using details like **NameID** and **SessionIndex** depending on implementation and prior assertions.

### Two Common Initiation Directions

- **SP-initiated SLO:** user signs out at an SP; the SP ends its local session and sends a SAML Logout request to the IdP per binding/config. The IdP may coordinate notifications to other SPs.
- **IdP-initiated SLO:** user or admin ends a session at the IdP; the IdP sends logout requests to relevant SPs per federation capability and config.

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as SP A
    participant I as SAML IdP
    participant B as SP B
    U->>A: Select Sign out
    A->>A: End application A session
    A->>I: SAML LogoutRequest per proper binding
    I->>B: LogoutRequest to SP B when supported
    B->>B: Verify and destroy matching session
    B-->>I: LogoutResponse
    I-->>A: LogoutResponse / result per flow
    A-->>U: Display logout scope
```

Bindings (e.g., redirect/POST and appropriate mechanisms), signatures, SLO endpoints, and multi-SP coordination depend on metadata and trust config. **Not every IdP/SP implements full SAML SLO**, and a logout chain may complete only partially if another SP times out or lacks support.

### Control Points for SAML SLO

1. Trust only messages from configured federation partners; verify **Issuer, signature, certificates/keys, and binding requirements**.
2. Check **Destination, InResponseTo, time/context, and session identifiers** per flow and configuration.
3. Use NameID/SessionIndex semantically to locate sessions to destroy; avoid colliding subjects with similar display names.
4. Prevent replay or duplicate processing; repeated logout messages must not recreate sessions.
5. If an SP fails to respond, never report full federation logout succeeded; record per-SP status and remediation steps.

**A valid LogoutRequest is not an order to delete user accounts or business data.** SAML SLO primarily coordinates session termination, whereas entitlement changes and deprovisioning are separate workflows.

## 8. OIDC, SAML, and API Tokens: Scope Comparison

| Mechanism | Primary Flow | Receiving Component | Strengths | Notable Limitations |
| --- | --- | --- | --- | --- |
| **OIDC RP-Initiated Logout** | RP redirects browser to OP logout endpoint | OP/IdP | Lets app request IdP session termination | Does not automatically destroy other RP sessions |
| **OIDC Front-Channel Logout** | OP notifies via browser | Registered RPs | Fits certain web applications | Affected by cookies/iframes/browsers, network, and closed tabs |
| **OIDC Back-Channel Logout** | OP posts logout JWT to RP backend | RP endpoint | Independent of open browsers | RP must verify tokens and support session revocation; network faults possible |
| **SAML SLO** | LogoutRequest/LogoutResponse per federation config | IdP and related SPs | Built into SAML ecosystem | Binding, feature, and response-chain differences across products |
| **OAuth token revocation** | Client asks server to revoke token if supported | Authorization server | Controls certain refresh/access tokens per platform | Does not guarantee APIs reject already-issued JWT access tokens immediately |
| **SCIM deprovisioning** | IAM updates user/group status at app | SCIM service provider | Manages accounts/entitlements per JML | Not an SLO protocol; does not automatically kill all sessions |

**A system can employ multiple mechanisms simultaneously.** For example, when a user clicks Sign out, the RP kills its local session and invokes RP-Initiated Logout. The IdP may execute back-channel logout so other RPs close sessions. On Leaver, IAM adds SCIM deactivation, role removal, refresh token revocation, and local account reconciliation. These steps have **different purposes and event sources**.

## 9. Logout, Tokens, and Effective Permissions After Status Changes

### 9.1. ID Tokens Are Not Access Tokens

In OIDC, an **ID token** describes an authentication outcome for a specific client; an **access token** authorizes access to resources/APIs. Using an ID token at an API as an access token is a design flaw. An RP passing `id_token_hint` to the OP does not mean API access tokens are revoked.

If an access token is a self-contained JWT, an API checking only signature, `aud`, `exp`, and claims can keep accepting the token until expiration despite IdP logout. To shrink the risk window, designs may use short-lived tokens, introspection/status checks, denylists, session version bumps, or other fitting mechanisms. **Immediate revocation capability must be verified per system**, not inferred from logout notifications.

### 9.2. RBAC/ABAC Permissions Can Change While Sessions Stay Active

For example, an employee holds `project.editor` at login, then Movers to another department and loses that right. If the app fetches roles once at login and caches them long-term, the old session can keep holding edit rights. **Logout can force re-login**, yet to handle permissions promptly, apps also need authorization/claim refresh policies, bounded cache TTLs, API-side checks, or session invalidation upon sensitive permission changes.

Never treat logout as a **substitute for role deprovisioning**. Rights assigned directly inside an application can persist and reappear in a new session unless explicitly revoked.

### 9.3. Signing Out on One Device Does Not Guarantee Other Devices Lost Sessions

An IdP may maintain multiple sessions across devices, browsers, and users. `sid` in OIDC can target a specific session, yet logging out "all devices" requires a central session registry, appropriate revocation, and token-blocking policies at applications. **Ending one IdP session does not automatically end every IdP session of that subject.**

## 10. Security Design for Logout Endpoints

A logout endpoint can become a security vulnerability or denial-of-service vector if implemented carelessly.

### Mandatory or Necessary Checks by Flow

| Risk | Design Control |
| --- | --- |
| **Logout CSRF**: external site triggers unwanted logout | For user-initiated logout, enforce CSRF controls and avoid unprotected GET actions; keep distinct from protocol-defined OP-to-RP logout endpoints |
| **Open redirect** after logout | Allow only registered/verified redirect URIs; validate `state` and bind to request |
| **Forged back-channel logout** | Verify JWT, issuer, audience, signature, event claims, and replay before touching sessions |
| **Forged SAML LogoutRequest** | Check signature/binding, issuer, destination, and session relationship per partner metadata |
| **Destroying wrong session** | Match `iss + sub + sid` or proper session key, avoiding email/username alone |
| **Token leakage in logs** | Strip `id_token_hint`, logout JWTs, session cookies, and sensitive data from logs and out-of-scope URLs |
| **Retries causing bad state** | Handle logout idempotently: repeated messages for an already-disabled session must never reactivate it |
| **Target system offline** | Monitor, controlled retries, session TTLs, alerts, and outcome verification |
| **Cookies not cleared properly** | Delete cookies with exact name, path/domain, security flags; more importantly, invalidate server-side sessions |
| **Logout message treated as delete-user command** | Separate session logout, account disablement, and data retention cleanly |

Specifically, **back-channel endpoints must never rely on browser cookies** since no browser participates in the request. Conversely, **user-clicked logout endpoints** need defense against external websites triggering unwanted logouts. Both cases must be designed separately, never combined into an unchecked hybrid endpoint.

### Verify Actual Sessions, Not Just Cookies

Clearing browser cookies is insufficient if the backend still honors an old session ID or bearer token. For server-side sessions, mark the session invalidated and verify on every request. For self-contained tokens, establish risk-appropriate invalidation mechanisms. New cookies minted from the same IdP session must also be prevented if the goal is stopping immediate SSO re-entry.

## 11. Error Handling, Retries, and Partial Logout Completion

Federation typically involves **multiple independently operating systems**. There is no distributed atomic transaction guaranteeing all apps terminate sessions at the exact same instant.

A tracking model can separate **IdP status** and **per-RP/SP status**:

```yaml
logoutEventId: logout-event-0028
issuer: https://idp.example.org
subjectId: user-8af2
sessionId: op-session-a92d
initiatedBy: RP_A
requestedAt: "2026-11-23T03:10:00Z"
idpSessionState: TERMINATED
overallStatus: PARTIAL
targets:
  - app: crm
    requestedAction: END_SESSION
    observedState: TERMINATED
    verified: true
  - app: reports
    requestedAction: END_SESSION
    observedState: PENDING_RETRY
    verified: false
  - app: project
    requestedAction: END_SESSION
    observedState: UNSUPPORTED
    verified: false
```

This is an **illustrative schema**, not an OIDC/SAML technical contract. `overallStatus: PARTIAL` reflects reality: IdP and CRM completed, reports is unverified, and project lacks support. Never announce "signed out of all applications" while such states exist.

### Error Handling Principles

1. **End controllable sessions as soon as practical:** RP destroys its own session; IdP terminates its session upon valid request.
2. **Never treat HTTP success responses as proof all sessions vanished:** apps must handle sessions properly and allow verification where possible.
3. **Use idempotency:** repeated logouts on an already-dead session must be safe, never recreating sessions or altering rights.
4. **Controlled retry/backoff:** especially for back-channel/server-to-server calls, avoiding infinite loops or congestion.
5. **Classify failures:** unsupported endpoint, invalid token, timeout, missing snapshot, or session genuinely unblocked are distinct root causes.
6. **Risk-based alerting:** a surviving privileged session after an emergency Leaver demands higher priority than a nearly-expired standard session.
7. **Transparent messaging:** if logging out only of the current app, UI should state the exact scope and explain how to end other sessions when needed.

Seeing no further requests from an app **does not prove the session ended**: the user might simply be idle. Reconciliation needs proper observation signals (session state, API results, authorized test probes, or app-owner confirmation).

## 12. Federation Logout in Joiner–Mover–Leaver

### 12.1. Joiner: Establishing Session Links and Logout Expectations Early

When a new hire is verified, IAM can provision IdP and app accounts via SCIM/APIs. For SSO apps, integration teams must configure **session lifetimes, RP-initiated logout, back-/front-channel where supported, URIs, and trusted keys**, and test logout before broad rollout.

**Example:** A Joiner signs into CRM then opens the reporting system via SSO. The user clicks sign out in CRM. If the design only implements local logout, reopening CRM may bounce through IdP SSO and sign right back in. That might align with policy, yet **UI and user documentation must reflect actual scope**.

### 12.2. Mover: Permission Changes Do Not Update All Sessions Automatically

When a user switches departments, RBAC/ABAC and entitlements must be recalculated. If apps cache permissions in old sessions, logout or session revocation can serve **as a supporting measure** to refresh the authentication context. Still, the mandatory step remains **revoking ungrounded rights in target systems** and verifying enforcement.

**Example:** An employee leaves finance and loses approval roles. The IdP updates groups, yet the FinanceApp session keeps stale claims. IAM must verify whether FinanceApp checks rights per request, supports back-channel logout, or needs dedicated cache/session invalidation. Never rely on the user clicking Sign out as a trustworthy privilege-revocation control.

### 12.3. Leaver: Logout Is Only One Piece of Offboarding

When HRIS or an authoritative source confirms Leaver, IAM must distinguish **when access must stop** from **the state of each access path**. A workflow may:

1. Reconcile `sourcePersonId`, `identityId`, and account IDs at IdP and apps; confirm `effectiveAt`.
2. **Disable or block new authentication** at the IdP/directory per policy.
3. **Terminate IdP sessions, app sessions, refresh tokens, and authenticators** within enforceable bounds.
4. **Dispatch federation logout notifications** via supported mechanisms, handling unreachable RPs/SPs.
5. **SCIM/API deprovision** accounts, remove groups, direct grants, privileged roles, and local login paths.
6. Handle API keys, technical credentials, and service accounts owned by the departing user via handover workflows.
7. **Reconcile effective access at each target**, log gaps, and remediate urgently per risk before closing the ticket.

**A successful SLO response does not replace deprovisioning.** It may clean up only one set of linked sessions without removing app rights or all issued bearer tokens. Conversely, SCIM `active=false` does not inherently kill every open session either.

### 12.4. Partners/Contractors and Cross-Organization Federation

A partner may sign into company apps through an **external organization's IdP**. When that person leaves the partner organization, the external IdP may disable their account, yet the company's app must still manage its own sessions, rights, and access terms.

Integration contracts must specify: **which Leaver event source is trusted**, who is responsible, whether federated logout is supported, acceptable latency, deprovisioning mechanisms, and residual access controls at the SP/RP. Never rely completely on a partner IdP sending timely logouts without internal app access limits and reconciliation.

## 13. Service Accounts and Workload Identity: No Browser Logout

A background service calling APIs via **OAuth client credentials**, managed identity, certificates, or API keys normally **has no browser session and no Sign out button**. Hence, interactive OIDC front-channel, RP-initiated logout, and SAML SLO **do not replace** workload credential lifecycles.

For service accounts or service principals:

- Assign **owners**, apps/environments, APIs, and permitted scopes.
- Use short-lived credentials or workload federation where appropriate; protect secrets in a vault/secret manager.
- Revoke or rotate secrets/certificates/refresh tokens per situation, rather than merely logging out a human operator.
- Disable roles and integrated apps when workloads retire; track active bearer tokens.
- When an owning engineer leaves, transfer accountability and review secrets they could access, rather than recklessly deleting machine accounts needed by production.

**Never simulate federation logout by sharing one person's password or TOTP for automated jobs.** Workload authentication must be designed independently with least privilege and proper revocation.

## 14. Auditing and Operational Logout Metrics

A logout record should preserve **enough evidence to explain scope and outcomes** without storing sensitive tokens or cookies. Useful fields include `logoutEventId`, issuer, stable subject ID, RP client ID, hashed or controlled session reference, initiation method, timestamps, per-RP/SP status, and failure reasons.

| Metric | What to Measure | Purpose |
| --- | --- | --- |
| Local logout success rate | RP sessions invalidated after valid requests | Ensure apps stop accepting logged-out sessions |
| Logout notification handling rate | Confirming/enforcing RPs/SPs ÷ total in-scope RPs/SPs | Detect missing integrations or protocol errors |
| Logout latency per target | Time from valid event until target session ends | Measure residual access window |
| Back-channel/SAML SLO errors | Timeouts, invalid signatures, wrong session mapping, replay | Improve security and implementation reliability |
| Sessions/tokens active past Leaver | Count of sessions/accounts unblocked after `effectiveAt` | Prioritize high-risk remediation |
| Share of apps lacking SLO | Apps with local logout only or custom mechanisms | Guide integration improvements and risk reduction |
| Post-Mover permission drift | Legacy roles or rights still active despite session changes | Reinforce that authorization and logout are tracked separately |
| Unintended logout incidents | CSRF, redirect loops, deleting wrong sessions | Improve UX and correctness |

Do not measure only "number of Logout clicks." More meaningful KPIs are **protocol coverage, per-session handling capability, verification latency, and remaining risk**. A system emitting many logout notifications yet failing to block old sessions cannot be considered secure.

## 15. Practical Walkthrough: Three Applications, Two Logout Types

Suppose employee **An** signs into CRM, FinanceApp, and Reports via a central IdP. CRM supports OIDC RP-Initiated Logout and back-channel; FinanceApp supports local logout only; Reports supports back-channel logout yet occasionally drops connections.

| Time | Event | Observable Outcome | Assessment |
| --- | --- | --- | --- |
| 09:00 | An signs into CRM then opens FinanceApp and Reports via SSO | IdP and all three apps hold distinct sessions | SSO does not merge sessions into one single record |
| 10:00 | An clicks local logout in FinanceApp | FinanceApp destroys current session | IdP session may still permit silent SSO re-entry |
| 11:00 | An triggers federated logout from CRM | CRM destroys session and redirects to OP; OP ends SSO session | Other RPs end sessions only if notified and executed |
| 11:01 | OP sends back-channel to Reports, but endpoint times out | No proof Reports destroyed its session | Logout status **PARTIAL**; retry/reconcile needed |
| 17:00 | HR notifies An's departure | IAM blocks account, revokes permissions and related access paths | Must inspect FinanceApp, Reports, sessions/tokens, and local accounts |

### Analysis

**First**, FinanceApp will not sign out automatically just because the IdP session ended if it lacks logout receivers or active re-checks. **Second**, Reports supports back-channel, yet a network glitch can leave sessions open, requiring tracking and verification. **Third**, Leaver must also handle accounts and business rights: full security accountability cannot rest on a Sign out button.

### Acceptance Tests

1. Does local logout prevent the old RP session ID from being accepted on subsequent access?
2. When RP-Initiated Logout finishes, does the corresponding IdP session actually terminate? Is `post_logout_redirect_uri` validated against registration?
3. If an RP lacks front-/back-channel logout support, does the system accurately state limits instead of claiming full logout?
4. Are back-channel logout JWTs with bad signatures, issuers, audiences, or missing events rejected before touching sessions?
5. Are duplicate logout messages with the same `jti` handled idempotently with replay protection?
6. Could matching `sid` values across two different issuers collide onto the same session?
7. If an app is offline when the IdP emits logout, are approved retries/alerts or compensating controls triggered?
8. After a user clicks Sign out, do issued access tokens remain accepted by APIs? If so, what are their lifetimes and risk mitigations?
9. When Mover removes sensitive rights, does the app re-evaluate RBAC/ABAC rather than trusting stale session claims?
10. On Leaver, if the IdP account is disabled while a FinanceApp session persists, is the case kept open for remediation?

## 16. Self-Check Questions

**Question 1.** A user signs out of CRM, then reopens CRM and is immediately signed back in via SSO. Why?

**Answer:** Likely only the **CRM local session** was cleared while the IdP session remained valid, allowing the IdP to mint a new CRM session. Ending the IdP session as well requires implementing an appropriate flow.

**Question 2.** What is the key difference between OIDC Back-Channel Logout and Front-Channel Logout?

**Answer:** Back-channel sends a **Logout Token directly between the OP and RP backend**, independent of browser URI loading. Front-channel relies on the browser to deliver notifications, subjecting it to cookie/iframe limits, connectivity, and closed tabs.

**Question 3.** Can sessions be destroyed by `sub` from an unverified Logout Token?

**Answer:** No. The token must be verified against the trusted partner, issuer, audience, logout event, and required attributes before determining which sessions to destroy.

**Question 4.** Does a successful SAML LogoutResponse mean all SPs and API tokens have been revoked?

**Answer:** One cannot conclude that. Scope, per-SP status, and separate token mechanisms must be checked. SAML SLO does not replace SCIM deprovisioning or OAuth token revocation.

**Question 5.** A Mover employee no longer holds finance roles; forcing them to sign out—is that enough to revoke approval rights?

**Answer:** No. Roles/entitlements must be removed, RBAC/ABAC enforced at the app, and effective permissions reconciled. Logout is only a supporting control to invalidate old sessions/claims.

**Question 6.** A departed employee is disabled at the IdP, yet an unexpired JWT token is still accepted by an API. Is Leaver complete?

**Answer:** The access-blocking goal cannot be considered complete yet. Token revocation/blocking mechanisms, residual lifetimes, mitigations, and verification at the target API are needed.

## Conclusion

**Federation logout is the process of ending and coordinating termination of authentication sessions between an IdP and federated applications**, yet effectiveness depends on protocols, session scope, per-RP/SP capabilities, and system token designs. **OIDC RP-Initiated Logout** lets RPs ask OPs to end sessions; **Front-Channel/Back-Channel Logout** notify RPs; **SAML SLO** coordinates via LogoutRequest/LogoutResponse. None of these automatically replace **account deprovisioning, RBAC/ABAC permission revocation, access/refresh token handling, or Leaver reconciliation**. Only by correlating sessions properly, validating trusted messages, tracking per-target errors, and governing permissions across Joiner–Mover–Leaver can an organization reduce residual access while delivering clear, auditable sign-out experiences.
