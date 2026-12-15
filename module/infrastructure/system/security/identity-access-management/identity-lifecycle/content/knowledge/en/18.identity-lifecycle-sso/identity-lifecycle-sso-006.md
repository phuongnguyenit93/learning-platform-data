# SSO Timeout in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **SSO timeout** is and why login session timeouts at the **Identity Provider (IdP)** differ from timeouts at **Service Providers/Relying Parties (SP/RP)**, applications, and APIs.
2. Distinguish **idle timeout**, **absolute session lifetime**, **SAML assertion** validity, **OIDC ID token**, **OAuth access token**, **refresh token** lifetimes, and **reauthentication** requirements.
3. Design timeout policies aligned with risk, user experience, **MFA/step-up**, **RBAC/ABAC**, and **Joiner–Mover–Leaver (JML)** states.
4. Analyze scenarios such as "app session expired without re-entering password", "token expired yet SSO still works", and "Leaver occurred yet old session remains valid".
5. Handle clock skew, asynchronous sessions, inconsistent logout, stale browser tabs, API error responses, and permission changes while a user is logged in.
6. Design observability, alerting, auditing, reconciliation, and test cases to curb **residual access**.
7. Avoid equating timeout with account disablement or credential revocation across IdP, SaaS, local apps, and workload identities.

## 1. What Is SSO Timeout?

**Single Sign-On (SSO)** allows users to authenticate via an **IdP** and access multiple trusted applications without re-entering credentials at each app per visit. After authenticating, the IdP may hold an **IdP login session**; each application may create its own **application session**. Simultaneously, SAML/OIDC and OAuth protocols use artifacts carrying their own lifetimes.

**SSO timeout** is a broad term for when a **session, authentication message, or authorization artifact** in an SSO flow is no longer valid under time and policy conditions. Because multiple layers exist, saying "SSO expires after 30 minutes" **is insufficient to accurately describe behavior**.

For example: Lan logs into the IdP at 09:00 and enters the HR portal. The HR portal times out after 15 minutes of inactivity; the IdP still holds a valid session. When Lan reopens the portal, the app may redirect to the IdP and obtain a fresh login result **without Lan re-entering a password**. Users assume the timeout failed, yet in reality **the app's timeout worked**, only the IdP still accepted its existing session.

Conversely, the IdP can expire its session while the application keeps a local login cookie. If the application does not re-query the IdP or check lifecycle state during sensitive actions, the user can keep using the application for a while.

### 1.1. Timeout is not equivalent to revocation actions

| Term | Meaning | What must not be inferred |
|---|---|---|
| **Session timeout** | Session becomes invalid after time/activity conditions | Does not prove the account is disabled |
| **Token expiration** | A token passes its issuer-specified lifetime | Does not mean the IdP session or refresh token also expired |
| **Reauthentication** | Requiring identity proof again via an appropriate method | Does not automatically erase granted permissions |
| **Logout** | Ending sessions at one or more parties per supported mechanisms | Does not guarantee all apps and tokens were revoked |
| **Account disable** | Blocking account use per policy at target system | Does not guarantee issued cookies/tokens invalidate instantly |
| **Deprovisioning** | Revoking necessary accounts, roles, groups, credentials, and access paths | Cannot be completed merely by shrinking a timeout |
| **Access review** | Reviewing whether permissions remain justified | Not a session termination mechanism |

**Timeout is a time-based control on authentication and sessions**, whereas identity lifecycle management decides **who is still allowed to hold accounts and permissions**.

## 2. Multiple Clocks in an SSO System

A system typically runs multiple "clocks" in parallel:

| Layer | Where managed | Purpose | When expired |
|---|---|---|---|
| **IdP SSO session** | IdP | Remembers the user authenticated with the IdP | When apps require fresh auth, IdP may prompt login |
| **SP/RP application session** | Application | Maintains local login session | App demands establishing a new session, often via SSO |
| **Idle timeout** | IdP or application | Limits valid inactivity duration | Session terminated/challenged per policy |
| **Absolute session lifetime** | IdP or application | Limits total session age regardless of activity | Forces session refresh or re-auth per policy |
| **SAML assertion validity** | Issued by IdP; checked by SP | Limits acceptance window of authentication message | New assertion or new SSO transaction may be needed |
| **SAML session information** | IdP/SP per implementation | Conveys info on the IdP authentication session | Does not automatically mean logging out all apps |
| **OIDC ID token expiration** | Issued by OpenID Provider; checked by RP | Window ID token is accepted per protocol/policy | RP must handle expired token per its role |
| **OAuth access token lifetime** | Authorization Server / API | Limits window token can call APIs | API rejects expired token; client needs a new valid token |
| **Refresh token lifetime/revocation** | Authorization Server | Allows client to obtain new access tokens if granted and valid | Client needs new grant flow or re-auth |
| **MFA/step-up freshness** | IdP/RP/policy engine | Limits time since sufficiently strong authentication | Forces appropriate reauthentication for sensitive actions |
| **Browser cookie validity** | IdP and applications | Session transport/binding mechanism | Expired cookie does not default-revoke server-side tokens |
| **Device trust/posture TTL** | MDM/IdP/conditional access | Validity duration of trusted device evaluation | May require re-evaluation or block access |

Values can differ because each layer addresses different risks. **Configuring a timeout in the IdP does not automatically alter every SaaS app's timeout**, and vice versa.

### 2.1. Lifetime relationship diagram

```mermaid
flowchart TD
    U["User / Browser"]
    IDP["IdP / OpenID Provider<br/>Separate SSO session"]
    APP["Application SP / RP<br/>Separate app session"]
    API["Resource API<br/>access token check"]
    MDM["Device posture / MFA<br/>Separate policy"]
    U -->|"Login / redirect"| IDP
    IDP -->|"SAML Response or OIDC flow"| APP
    U -->|"App cookie"| APP
    APP -->|"Valid access token if used"| API
    MDM -->|"Risk / assurance"| IDP
    MDM -->|"Policy context if supported"| APP
```

Illustrative diagram. Some apps only use backend cookies without calling APIs via OAuth directly, some SPAs use tokens, and some use both. Determine the **specific architecture** before setting timeout policies.

## 3. Idle Timeout, Absolute Timeout, and Sliding Expiration

### 3.1. Idle timeout

**Idle timeout** is the period during which a session lacks activity counted as valid. For instance, an app ends a session after 15 minutes without accepted activity.

The hard part is defining **valid activity**:

- User interacts with a feature actually needing authentication.
- App polls a background API every few seconds.
- Page auto-refreshes data without human interaction.
- Hidden tab emits periodic requests.
- Device is locked while the session cookie remains.

If every background request resets the idle clock, a dashboard can keep a session alive indefinitely even after the user leaves their desk. Therefore, design **activity signal sources and server-side checks** proportional to risk rather than relying solely on browser JavaScript timers.

### 3.2. Absolute session lifetime

**Absolute lifetime** caps a session's age from a defined authentication/creation time, even if the user remains active. It reduces the chance of a session stretching indefinitely via background calls or continuous interaction.

For example: an app session has a 15-minute idle timeout and an 8-hour absolute lifetime. A user interacting every 5 minutes can still be forced to renew their session upon reaching the absolute cap.

Distinguish **session renewal** from **genuine reauthentication**. If an app simply issues a new cookie using an old IdP session without checking authentication freshness, the app cookie's absolute limit might not trigger a fresh proof of identity.

### 3.3. Sliding expiration

With **sliding expiration**, each accepted activity extends the session deadline, typically still bounded by an absolute limit if safely designed.

```text
sessionCreatedAt = 09:00
lastAcceptedActivityAt = 09:12
idleTimeout = 15 minutes
absoluteLifetime = 8 hours

idleDeadline = 09:27
absoluteDeadline = 17:00
effectiveDeadline = earlier of the two deadlines
```

Example only illustrates policy. Never use unverified client-supplied browser timestamps as the decision source; the server must determine or verify valid timestamps and activities.

### 3.4. Session cookies and server sessions do not necessarily expire together

A cookie's `Expires` or `Max-Age` governs how long the browser sends the cookie. The server may hold its own session record, invalidation list, or stateless session scheme. Thus:

- A cookie being present **does not guarantee** the server accepts it.
- A cookie being deleted **does not prove** other tokens or sessions were revoked.
- Rotating a cookie while preserving the original session may not refresh authentication assurance.
- Sessions across multiple devices can have distinct ages and revocation rules.

Designs must ensure session identifiers are unpredictable, rotated when needed, and protected with appropriate cookie attributes (`Secure`, `HttpOnly`, `SameSite` per threat model), TLS, and CSRF controls on state-changing operations.

## 4. An Example with Multiple Concurrent Timeouts

Assume an **illustrative policy, not any IdP's default**:

| Object | Assumed value |
|---|---|
| IdP idle timeout | 60 minutes |
| IdP absolute lifetime | 10 hours |
| HR app idle timeout | 15 minutes |
| HR app absolute lifetime | 4 hours |
| OAuth access token | 10 minutes |
| Refresh token (if issued) | 7 days or revoked earlier per policy |
| Step-up freshness for sensitive actions | 5 minutes |

Timeline:

1. **09:00:** Lan authenticates to the IdP and HR portal. IdP and app create two separate session states.
2. **09:15:** Lan is inactive in the portal for 15 minutes; the app terminates its local session.
3. **09:20:** Lan reopens the portal. The app redirects for SSO. If the IdP session remains valid and policy does not force reauthentication, Lan re-enters without entering a password.
4. **09:30:** A previously issued API token expires; the app can obtain a new token through a valid flow if eligible. Token expiration **does not prove** the IdP session also expired.
5. **10:30:** If Lan is inactive at the IdP per IdP criteria and its idle session expires, the next redirect may demand authentication.
6. **13:00:** The 4-hour absolute limit of the app session created at 09:00 prevents extending **that exact session**. Creating a new session can still happen via the IdP per policy.
7. **When approving a payment:** the app demands a recent MFA step; SSO still working does not satisfy the 5-minute step-up requirement.

**These timing values are strictly for analysis practice.** In production, understand how the IdP, SP, browser, and token issuer define activity and handle refresh/silent login.

## 5. Timeout in SAML 2.0

With **SAML SSO**, the IdP sends a **SAML Response/Assertion** to the SP during authentication. The assertion carries timestamps and usage conditions, while the SP typically establishes an **application session** after accepting the assertion.

### 5.1. Relevant timestamps

| SAML element | Role | Accurate interpretation |
|---|---|---|
| `Conditions NotBefore` | Earliest time assertion is valid per conditions | SP rejects assertion before this time per policy/skew |
| `Conditions NotOnOrAfter` | Time when assertion is no longer valid per conditions | Does not mean the app session must close at this exact moment |
| `SubjectConfirmationData NotOnOrAfter` | Limit on using subject confirmation in bearer profile | Verify alongside Recipient/InResponseTo and related conditions |
| `AuthnStatement AuthnInstant` | Time an authentication event occurred | Supports evaluating authentication freshness |
| `AuthnStatement SessionNotOnOrAfter` | Protocol-level session boundary info | How SP enforces it on local sessions depends on design and profile/policy |
| `SessionIndex` | Session index useful for logout mechanisms when supported | Not a token usable arbitrarily to extend a session |

A SAML assertion may remain valid only briefly to limit replay. The SP checks the assertion on receipt, then creates its own session. **Do not look at an assertion's `NotOnOrAfter` and conclude the browser session definitely ends at the same time.**

### 5.2. Transaction depiction

```mermaid
sequenceDiagram
    actor U as Browser
    participant SP as SP / Application
    participant IDP as SAML IdP

    U->>SP: Access protected resource
    SP-->>U: Redirect / AuthnRequest
    U->>IDP: AuthnRequest per SAML flow
    IDP->>IDP: Check IdP session and policy
    alt Reauthentication needed
        IDP-->>U: Require auth / MFA
        U->>IDP: Complete auth
    end
    IDP-->>U: Signed SAML Response per config
    U->>SP: POST SAML Response
    SP->>SP: Check signature, audience, conditions, confirmation, and replay
    SP-->>U: Create separate app session
    U->>SP: Use app session for subsequent requests
```

The SP must check signature and trusted source, `AudienceRestriction`, recipient/destination, time conditions, request correlation via `InResponseTo` when applicable, and anti-replay controls. **Accepting expired assertions or checking only time while skipping other conditions is wrong.**

### 5.3. Clock skew

IdP and SP machines can experience clock drift. If two systems have differing times, an assertion may be flagged "not yet valid" or "expired" despite just being issued.

Recommendations:

- Synchronize server clocks using appropriate time-sync systems.
- Monitor clock drift on IdPs/SPs.
- Allow only a **small, intentional clock skew allowance** when permitted by protocol/platform.
- Do not indiscriminately widen assertion validity windows to hide large clock errors.
- Log reason codes and server timestamps from involved parties for investigation.
- Never use the user's local machine time to decide assertion validity.

**Clock skew allowance is not a user session extension mechanism**; it strictly handles clock offset during message verification.

## 6. Timeout in OpenID Connect and OAuth 2.0

**OpenID Connect (OIDC)** uses authentication outcomes from an **OpenID Provider (OP)** for an RP to establish login state; **OAuth 2.0** issues tokens for delegated resource access. They can be used together, yet their timing objects serve different functions.

### 6.1. Do not confuse the tokens

| Artifact | Primarily used for | When expired |
|---|---|---|
| **OIDC ID token** | Conveys authentication event and subject info to RP | RP must reject expired ID tokens in checks requiring a current token |
| **OAuth access token** | Calling APIs/resource servers per granted scope | Resource server rejects invalid/expired token |
| **Refresh token** | Requesting new access tokens if issued and valid | Client may need a new authorization/auth flow |
| **Authorization code** | Exchanged in authorization flow, short-lived and single-use | Cannot be reused or used past expiry |
| **IdP browser session** | Remembering user at OP | New authorizations may require login |
| **RP/app session** | Maintaining application session | Can persist or expire independently of tokens |

Notably, **an ID token is not an API-calling token**. APIs should verify access tokens by exact issuer, audience, scope/role, and lifetime. Avoid designs like "ID token still valid so API is permitted" or "access token expired means user logged out of IdP".

### 6.2. `exp`, `iat`, and `auth_time`

- `exp` is the expiration timestamp of the token bearing that claim. Verifiers must check against current time and mandatory conditions.
- `iat` indicates when the token was issued, not by default when the user last entered MFA.
- `auth_time` describes when user authentication occurred in OIDC when the claim is provided per request/rules.
- `max_age` in an OIDC authorization request lets the RP cap authentication age; when properly used, the RP must verify `auth_time` and corresponding protocol requirements.
- `prompt=login` can be used to request interactive re-login per capability/protocol, yet the app must still check the actual outcome and policy compliance.

**Renewing an access token does not prove MFA just occurred.** A refresh token can issue a new access token without interactive authentication. If an operation requires recent authentication proof, use mechanisms to request and verify **authentication freshness**, rather than checking only the new access token's `iat`.

### 6.3. Step-up policy example with OIDC

Suppose a user logged in via SSO at 09:00 and wants to approve a wire transfer at 10:00. The app requires strong authentication within the last 5 minutes.

Conceptual flow:

```text
1. RP checks session and context:
   - User ACTIVE?
   - Approval role still valid?
   - Auth method/assurance meets requirement?
   - Authn time fresh enough?

2. If unmet, RP initiates an authorization request requiring
   reauthentication/step-up compatible with IdP and policy.
   May use max_age, acr_values, or IdP-supported mechanisms.

3. Upon receiving result, RP validates issuer, audience, signature,
   nonce/state where applicable, auth_time, assurance claims, and
   token conditions; never rely solely on redirect success.

4. Only then evaluate authorization for the target action.
```

This is a conceptual example; not all IdPs support identical `acr_values`, `max_age`, or MFA claims. Support must be tested against actual products.

### 6.4. Refresh tokens and "persistent login"

A client may receive a refresh token with a longer lifetime than the access token. When the access token expires, the client can obtain a new access token if the refresh token is unrevoked and policy permits.

That **does not mean the browser session remains at the same trust level**:

- Refresh tokens can be revoked or expire.
- Refresh token rotation and reuse detection, when supported, help detect abuse.
- Public clients and confidential clients have distinct token storage models; match the threat model.
- Tokens can be blocked on account Leaver or access-condition changes, depending on issuer capabilities.
- A self-verifying JWT access token can remain valid until expiry if the API does not check revocation/lifecycle.

Timeouts must be evaluated with **combined refresh/session/token policies**, rather than picking arbitrary token durations and assuming risks are resolved.

## 7. Timeout, Logout, and Session Revocation Are Not Identical

### 7.1. Logging out from an app

A user clicks "Log out" in an app. The app can clear or invalidate its own **app session**. The IdP session and other apps may stay active.

When the user returns to the app, redirecting to the IdP can establish a new app session without prompting for a password. This is not necessarily a bug; it is a consequence of **independent SSO sessions**.

### 7.2. Logging out at the IdP

Ending the IdP session may cause new SSO attempts to prompt for authentication, yet **does not always destroy already-established app-local sessions**. Those sessions can persist until the app times out on its own or receives a logout signal it supports.

### 7.3. Single Logout (SLO) and limitations

- **SAML Single Logout** can use session-linked messages to notify participating parties, if compatibly configured and supported.
- **OIDC Front-Channel Logout** and **Back-Channel Logout** provide session termination notification mechanisms per OP/RP support.
- Front-channel depends on browser conditions, cookies, and ability to deliver requests.
- Back-channel can be more reliable for systems receiving valid messages, yet still requires proper implementation, source verification, and handling failures/latency.
- Not every SaaS integrates these mechanisms or handles every session/token type accordingly.

**SLO should not be treated as the sole proof of completed deprovisioning.** Read back account status, app sessions/tokens where feasible, and execute target-side revocation.

### 7.4. Why "log out everywhere" might not be immediate

| Access path | Typical issue | Remediation direction |
|---|---|---|
| Local app session | App does not receive or support SLO | Session revocation API or bounded TTL, check app |
| JWT access token | Resource server independently verifies signature and `exp` | Appropriate TTL, introspection/denylist/CAE if supported |
| Refresh token | Separate token can re-mint access tokens | Revoke, rotation/reuse detection, lifecycle-tied policy |
| Legacy local login | User still has app password | Disable local account or remove login path |
| Personal API token | Independent of browser sessions | Revoke at issuer/application |
| Device credential | Device certificate/key still trusted | Handle device registration, PKI, VPN/NAC |
| Session on other devices | Logging out one browser does not affect others | Per-user/device session management, admin revocation if needed |

Distinguish **session timeout to cap usage time** from **server-side revocation to handle a risk event**. For emergency Leavers, waiting for all tokens to expire naturally may fail requirements.

## 8. Configuring Timeouts by Risk Level and Application Type

No single universal configuration applies safely to every organization. Banks, HR apps, internal doc portals, admin consoles, and automated apps have different threat models.

Illustrative **hypothetical teaching policy table**:

| Application type | App idle timeout | App absolute lifetime | Reauthentication |
|---|---|---|---|
| Internal read-only portal | 30 minutes | 8 hours | When app session ends and IdP/policy demands |
| Sensitive HR records | 15 minutes | 4 hours | Step-up for data export/critical edits |
| Production admin | 5–10 minutes | 1–2 hours | Phishing-resistant method and high freshness |
| Kiosk/shared device | Short per shift risk | Not exceeding shift | Mandatory logout/session clear on user switch |
| Mobile app with offline storage | Per risk and OS capability | Separate bounded policy | Re-unlock/step-up, protect data at rest |
| Backend workload | No human browser SSO session | Dedicated token/credential lifetime | Federation/managed identity, no human idle timeout |

**These are not mandatory baselines or general standard recommendations.** Choose based on resources, risk, device type, MFA capability, operational conditions, and applicable laws/regulations.

### 8.1. Three policy tiers to coordinate

1. **IdP tier:** IdP session age, re-auth frequency, MFA, conditional access, device trust.
2. **SP/RP tier:** app session cookie, idle/absolute lifetime, step-up on sensitive actions, logout.
3. **API/resource tier:** access token TTL, token checks, permissions, and request-time authorization conditions.

A policy can set app sessions shorter than IdP sessions to protect unattended screens, yet must recognize users may silently re-SSO if the IdP session lives on. For operations truly requiring fresh identity proof, enforce **authentication freshness** at IdP/RP.

### 8.2. Factors to evaluate

- **Sensitive data:** financial, personal, customer records, or secrets present?
- **User privileges:** standard account, admin, help desk, service owner, or break-glass?
- **Devices:** corporate managed, BYOD, kiosk, shared device, or theft-prone?
- **Location/context:** accessing from trusted network or compliant device posture?
- **UI pattern:** continuous-interaction app, autosave, long-running tasks, or realtime sessions?
- **Revocation capability:** does the app support back-channel logout, API token revocation, introspection?
- **Business needs:** can abrupt timeouts cause data loss or disrupt critical work?

Chosen policies must balance **security, operability, and user experience**; one cannot simply shrink all timeouts to minimum values.

## 9. SSO Timeout in Joiner–Mover–Leaver

Timeout policies must support the identity lifecycle, yet **do not replace JML grant/revocation conditions**.

### 9.1. Joiner: sessions created only when account is eligible

In Joiner, IAM receives workforce info, verifies identity, and creates accounts per policy. Before allowing SSO, check:

- Does the identity have a trusted mapping to the account?
- Has proofing met requirements for target permissions?
- Has the account reached its effective date and been validly activated?
- Is the required MFA method enrolled?
- Are app roles/groups approved and properly provisioned?

A pre-provisioned account whose start date has not arrived **must not be granted access merely because the IdP can issue SSO tokens**. If the IdP account is disabled, apps must not have another login path that auto-enables that account.

Example: employee starts December 1. SSO session is created once Joiner conditions are met; subsequent timeouts only decide when reauthentication is needed, not whether the person is still employed.

### 9.2. Mover: old sessions may carry old permissions

When an employee transfers from Sales to Finance, IAM must revoke Sales permissions and grant approved Finance permissions. However, **old tokens or app sessions may continue carrying the role/group snapshot from login time**.

Risks:

- App uses group claims from an old token until token expiry.
- RP holds roles in server sessions without updating post-Mover.
- Authorization caches at APIs were not invalidated.
- User can re-SSO via a still-valid IdP session while group mappings have not synced via SCIM.

Controls:

1. Identify permission changes in the authoritative source system.
2. Provision/revoke groups, roles, and entitlements at target apps.
3. Revoke or refresh sessions/tokens holding stale claims when risk demands and systems support.
4. For sensitive actions, check current authorization on the backend rather than trusting long-lived claims blindly.
5. Read back **effective permissions** and observable token/session states.

**Reducing token TTLs** narrows the stale-permission window yet does not guarantee instant revocation. For high risk, revocation or direct policy checks are needed.

### 9.3. Leaver: never wait for timeout to revoke accounts

Leaver from HR or contract sources is an authoritative lifecycle event. Upon reaching the termination milestone:

- Disable accounts at IdP and related local apps.
- Revoke groups/roles/entitlements no longer valid.
- Revoke IdP sessions, refresh tokens, app sessions, API keys, and credentials where supported.
- Block logins via SSO and local/fallback paths.
- Handle privileged accounts, PAM, VPN, devices, and service credentials known to the leaver.
- Reconcile actual state; maintain owner-assigned exceptions if an app lacks instant revocation.

**An 8-hour absolute SSO session lifetime does not mean a departed person is permitted 8 more hours.** Timeout is a supplemental protective bound, not a Leaver SLA if revocation policy demands shorter timelines.

### 9.4. Example of Mover and Leaver occurring together

```text
09:00  Employee authenticates; token carries group SALES_READER.
10:00  HR updates Mover to Finance.
10:01  IAM removes Sales permissions and processes Finance grants.
10:02  API using old token still sees SALES_READER if reading claims only.
10:03  System executes policy-driven revoke/invalidation or
       API checks current permissions at authorization source.
17:00  HR emits effective Leaver.
17:01  IdP account disabled; sessions/tokens/API keys handled.
17:02  Reconciliation verifies apps blocked access.
```

Illustrative timeline. Some systems cannot instantly revoke issued JWTs; record the residual window and pick suitable risk mitigations rather than claiming at `17:01` all tokens are invalid solely because the IdP is disabled.

### 9.5. Rehire and retained accounts

Someone returning to the organization may still have a disabled account and historical session/token records. Upon rehire, **never auto-restore old sessions**. Verify identity mapping, proofing when needed, credentials/MFA, desired roles for the new job, and current account lifecycle.

Re-enabling an account **must not make tokens/sessions from a prior employment period acceptable again** if policy requires re-establishing authentication state.

## 10. Impact of MFA, Step-Up, and Assurance

SSO spares users from repeatedly entering credentials, yet some actions require **fresh authentication** or stronger MFA.

For example, a user logs in at 08:00 with password and MFA, then at 14:00 wants to alter IAM policies. The application can require:

- User remains active and holds valid admin permissions.
- App session and tokens remain accepted.
- Authentication method strength satisfies the action.
- Authentication proof is sufficiently **fresh** per policy limit.
- Current context such as device, IP, or risk remains appropriate.

If insufficient, the app requests **reauthentication/step-up** via the IdP and verifies valid claims. Do not rely solely on an app cookie having just been refreshed to infer MFA just occurred.

### 10.1. Short definitions of actions

| Action | Goal |
|---|---|
| **Silent SSO** | Relies on a valid IdP session to obtain SSO results without new interaction |
| **Reauthentication** | User re-performs authentication steps as required by IdP/RP |
| **Step-up MFA** | Achieves higher assurance for a sensitive task |
| **Session renewal** | Creates or extends an app session per policy |
| **Token refresh** | Obtains a new access token from a refresh token if allowed |
| **Authorization reevaluation** | Verifies the user still holds resource permissions at the current moment |

**Reauthentication does not equal reauthorization**. After MFA succeeds, the app must still check RBAC/ABAC, Leaver status, resource scope, and SoD.

## 11. Designing a Secure Timeout Policy

A system should manage policies at separate tiers with configuration evidence.

```yaml
# Conceptual internal model, not standard IdP/SSO syntax
policyId: sso-timeout-risk-v4
scope:
  accountType: HUMAN_INTERACTIVE
  application: HR_SENSITIVE_PORTAL
idp:
  idleMinutes: 60
  absoluteMinutes: 600
  phishingResistantMfaForHighRiskActions: true
applicationSession:
  idleMinutes: 15
  absoluteMinutes: 240
  renewOnAcceptedUserActivity: true
  ignoreBackgroundPollingForIdleRenewal: true
resourceAccess:
  accessTokenMinutes: 10
  verifyCurrentAccountStateForSensitiveOperations: true
sensitiveAction:
  reauthenticationFreshnessMinutes: 5
  requireApprovedAssuranceLevel: true
lifecycle:
  denyWhenIdentityNotActive: true
  invalidateSessionsOnConfirmedLeaver: true
  reconcileAppAccessAfterMover: true
audit:
  recordTimeoutReasonWithoutSecrets: true
  trackRevocationCompletion: true
```

**This is conceptual YAML**, not a file usable verbatim by an IdP. Values serve explanation only and must be approved by policy owners and tested against real applications.

### 11.1. Principles when designing rules

- Explicitly specify **which activity drives idle** and server-side calculation logic.
- Include **absolute lifetime** or forced re-auth matched to risk when using sliding sessions.
- Distinguish **cookie** lifetimes from **session record** and **token** lifetimes.
- Define which layers permit silent SSO and which require reauthentication.
- Define MFA freshness for sensitive operations.
- Specify how app sessions, tokens, and roles are handled when lifecycle shifts to Mover/Leaver.
- Plan for disconnects, autosave, and UX upon session expiration.
- Assign owners and versions to policies, with rollback/change reviews.
- Never use long refresh token timeouts as an excuse to skip account state checks.
- Never weaken session fixation or CSRF defenses solely to keep experience seamless.

### 11.2. Session renewal pseudocode

```text
function authorizeSessionRequest(request, now):
    session = loadServerSession(request.sessionId)

    if session is absent or session.revoked:
        return REQUIRE_LOGIN

    identity = loadAuthoritativeIdentity(session.identityId)
    if identity.lifecycleState != ACTIVE:
        revokeSession(session)
        return DENY_LIFECYCLE

    if now >= session.createdAt + policy.absoluteLifetime:
        revokeSession(session)
        return REQUIRE_NEW_SESSION_OR_REAUTH

    if now >= session.lastAcceptedActivityAt + policy.idleTimeout:
        revokeSession(session)
        return REQUIRE_NEW_SESSION_OR_REAUTH

    if request.action.requiresHighAssurance:
        if not session.assuranceMeets(request.action):
            return REQUIRE_STEP_UP

        if now - session.lastVerifiedAuthTime > policy.maxAuthAge:
            return REQUIRE_REAUTHENTICATION

    if not authorizeCurrentEntitlement(
        identity, request.action, request.resource
    ):
        return DENY_AUTHORIZATION

    if isAcceptedActivity(request):
        updateServerSideLastActivity(session, now)

    return ALLOW
```

Pseudocode does not depict every app architecture. Real implementations must account for concurrency, server time, distributed session stores, eventual consistency, risk policies, and background activity. **Never rely on browser-supplied lifecycle claims** to decide session validity.

### 11.3. Do not handle timeouts solely in the frontend

A JavaScript timer displaying "03:00 left" only aids UX. If the backend still accepts the cookie past expiry, hiding screens or redirecting in the frontend **provides no trustworthy security control**.

Servers/APIs must check actual session or token age. Clients should warn users and help save drafts near expiry, without deciding permission to sensitive resources.

## 12. Handling Errors When Sessions/Tokens Expire

A user may hit redirect loops, blank screens, or "SSO timeout" notices, yet technical causes reside in different layers.

| Symptom | Possible cause | How to check |
|---|---|---|
| App returns to login after 15 min | App idle timeout | Check session cookie/server last activity |
| Redirects to IdP then immediately back without password prompt | App timed out, IdP session alive | Check IdP session and login policy |
| Infinite login loop between app and IdP | Cookie not saved, wrong SameSite/redirect, broken session mapping | Check browser cookies, redirect URI, correlation/state |
| SAML reports assertion expired | Assertion validity, clock skew, delayed/replayed response | Check `NotOnOrAfter` and IdP/SP clocks |
| OIDC `invalid_token` / access token expired | API token expired | Check `exp`, audience, issuer, and refresh flow |
| Refresh token rejected | Refresh token expired/revoked/rotation conflict | Check issuer logs, reuse, and policy |
| Logged in successfully yet gets 403 | Authorization/role changed, not necessarily timeout | Check RBAC/ABAC and provisioning |
| Login succeeds yet app creates no session | Cookie blocked, session store error, cross-site flow | Check server logs/cookie attributes |
| Logged out on Mover | Policy refresh/risk changed, old token revoked | Check lifecycle event and audit |
| Leaver still enters app after IdP disable | App-local session or local login remains | Verify app session, account, and revoke |
| MFA prompted too frequently | Wrong step-up freshness, `auth_time` improperly checked/stored | Check OIDC claims and IdP policy |
| Active user gets logged out | Idle logic counts only one activity type; distributed session store | Check events, server timestamps, and caches |

### 12.1. Distinguishing HTTP 401, 403, and redirects

Typically:

- **401 Unauthorized** indicates the request lacks valid authentication credentials per the resource/API mechanism; the client may need a new token or re-login.
- **403 Forbidden** indicates the request is denied due to permissions/policy, not necessarily an expired session.
- **302/303 Redirect** is commonly used in browser flows redirecting to the IdP or login page; not every API call should receive an HTML login page.
- **429 Too Many Requests** may indicate rate limiting, not authentication timeout.
- **5xx** indicates a service error; do not label it "session expired" without evidence.

These are common interpretations; actual applications may use custom codes. Frontend APIs must distinguish **expired refreshable token** from **permission denial due to Mover/Leaver**, avoiding infinite redirect loops when an account is disabled.

### 12.2. Redirect loops caused by configuration and cookies

Common issues:

- Redirect URI/callback configured differently from real environment.
- `SameSite` or `Secure` cookie incompatible with protocol flow.
- Reverse proxy alters scheme/host, breaking callback paths.
- Session state across multiple nodes not consistently shared.
- OIDC `state`/`nonce` lost across tabs or load balancing.
- IdP policy requires MFA while app repeatedly requests an authentication context the IdP does not fulfill.
- SAML Response arrives past expiry due to bad clocks or slow processing.
- Disabled user causes app to auto-retry SSO instead of displaying an appropriate message.

When fixing, preserve CSRF, anti-replay, cookie, and signature controls. **Never disable `state`, `nonce`, SAML signatures, or widen clock skew indefinitely just to break a redirect loop.**

## 13. Fast Revocation Mechanisms and Timeout Limits

In sensitive systems, short timeouts are one risk-reduction layer, yet sometimes revocation before natural expiry is required.

### 13.1. Risk scenarios

- Security confirms a stolen access token or session cookie.
- An employee undergoes emergency termination.
- A user changes roles and loses payment-approval permissions.
- A device no longer satisfies posture/conditional access.
- An admin account is locked due to suspected compromise.

These scenarios require **server-side revocation or runtime authorization checks** if risk prohibits waiting for tokens to expire.

### 13.2. Implementation options

| Mechanism | Advantage | Limitation |
|---|---|---|
| **Short token TTL** | Narrows natural validity window | Does not revoke instantly before `exp` |
| **Token introspection** | Resource server queries token status source | Depends on availability and performance; not applicable to all tokens |
| **Denylist/revocation registry** | Blocks specific tokens/sessions on event | Needs synchronization, maintenance, and cache scoping |
| **Centralized session store** | Allows server-side session termination | Depends on app design and distributed latency |
| **Back-channel logout** | Browserless logout notification when supported | Requires proper SP/RP implementation, retry/ack/monitoring |
| **Per-request policy check** | Detects changed lifecycle/roles | Increases dependency on policy engine/latest state |
| **Continuous access / event-driven reevaluation** | Reacts rapidly to risk events when supported | Not present by default in every IdP/app or token type |

Select mechanisms based on applications, standards, and product capabilities. Never advertise "instant revocation of all JWTs" if target APIs only verify signatures and `exp` locally.

### 13.3. Reducing residual access from legacy applications

An app lacking SLO, lacking SCIM, and holding long sessions is a Leaver weak spot. Organizations can reduce risk by:

1. Inventorying local accounts and app authentication methods.
2. Integrating SSO or an appropriate gateway if feasible.
3. Shortening session lifetimes and blocking unneeded local logins.
4. Adding app-side session/account revocation capabilities or manual SLAs.
5. Restricting app privileges and monitoring post-Leaver activity.
6. Reviewing compensating controls when policy revocation timelines cannot be met.

This is **deprovisioning governance**; do not merely tweak a timeout value and declare the problem solved.

## 14. Secure Timeout Logging and Auditing

A timeout event must let operators pinpoint **which layer expired and why**, without broadcasting full tokens or session identifiers into general logs.

Example internal audit schema:

```json
{
  "eventType": "SSO_SESSION_TIMEOUT",
  "identityId": "IDN-1042",
  "applicationId": "HR_PORTAL",
  "sessionReference": "restricted-session-ref",
  "timeoutLayer": "APPLICATION_SESSION",
  "timeoutReason": "IDLE_LIMIT_REACHED",
  "sessionCreatedAt": "2026-11-23T01:00:00Z",
  "lastAcceptedActivityAt": "2026-11-23T01:10:00Z",
  "decisionAt": "2026-11-23T01:25:00Z",
  "policyVersion": "sso-timeout-risk-v4",
  "lifecycleStateAtDecision": "ACTIVE",
  "actionTaken": "LOCAL_SESSION_INVALIDATED",
  "correlationId": "AUTH-EVT-8821"
}
```

This is an **example schema**, not a standard format mandated by SAML or OIDC.

Record:

- Verified identity/account IDs and application/tenant.
- Timeout type: IdP session, app session, token expiration, assurance freshness, or revocation.
- Server-recorded timestamp, standard timezone, and policy version.
- Authenticator/assurance at necessary metadata level, without secrets.
- Outcome of reauthentication, logout, refresh, or revocation requests.
- Connector/back-channel logout errors, SLAs, and exceptions.
- Correlation ID for multi-service request chains.

**Never place raw SAML assertions, ID/access/refresh tokens, session cookies, private keys, recovery codes, or passwords into logs.** Those values enable replay or leak sensitive data.

### 14.1. Operational metrics

| Metric | Meaning |
|---|---|
| **IdP session timeout count** | Number of IdP sessions expiring per policy |
| **App idle timeout count** | Number of app sessions terminated for inactivity |
| **Absolute timeout count** | Sessions terminated by absolute age cap |
| **Reauthentication success rate** | Rate of valid users completing re-login/step-up |
| **Unexpected logout rate** | Rate of logouts while users are validly active |
| **SSO redirect loop rate** | Rate of requests trapped in redirect loops |
| **SAML assertion expiration failures** | Expiry/clock-skew failures in SAML messages |
| **Token refresh failure rate** | Errors minting new tokens, split by revoke/expiry/service |
| **Stale-authorization window** | Duration tokens/sessions still reflect old permissions post-Mover |
| **Leaver revocation latency** | From Leaver milestone until access paths are verified blocked |
| **Logout propagation coverage** | How many apps support and confirm federated logout |
| **App session exception age** | Time an unrevocable session remains under management |

Every KPI needs a denominator, system scope, policy version, measurement window, and definition of "verified". **Rising timeout counts do not automatically prove stronger security**: they may simply indicate misconfiguration hurting usability.

### 14.2. Valuable alerts

- Leaver effective yet an active app session still retains access capability.
- Disabled account still successfully refreshing access tokens.
- Role revoked in IGA yet long-lived token still used for sensitive actions.
- Spike in SAML assertion rejections due to `NotOnOrAfter`/clock skew.
- Refresh token reuse or session attempting continuation post-revocation.
- Sudden wave of concurrent user logouts after a policy change.
- App supporting SLO fails to confirm logout or shows sustained callback errors.
- Privileged account operating despite step-up freshness exceeding limits.

Alerts must match actual system observability. If a SaaS offers no way to inspect session status, report the **verification limitation** rather than concluding all sessions ended.

## 15. Testing SSO Timeouts Before Deployment

A timeout policy is trustworthy only when verified across both **normal SSO flows** and **JML/risk-driven exceptions**.

| Test | Expected outcome |
|---|---|
| App idle expired, IdP session remains | App starts new SSO flow; IdP can non-interactively SSO per policy |
| IdP session expired, app session remains | App checks local session per policy; never assume IdP logout closed the app |
| Absolute lifetime reached despite activity | Current session is not extended indefinitely |
| Continuous background polling | Does not extend idle inappropriately if policy requires user activity |
| Access token expired, refresh token valid | Client safely refreshes; API rejects old expired token |
| Refresh token revoked | Client cannot obtain new tokens using the revoked credential |
| SAML assertion expired | SP rejects assertion, preserving signature/condition checks |
| IdP/SP clocks skewed | Clear error, tight skew allowance; never disable time checks |
| App requires 5-minute auth freshness | Rejects old MFA even if cookie was just refreshed |
| User switches roles mid-session | Old permissions no longer enforced after defined revoke/reevaluation |
| Leaver while app session is active | Blocks access per policy, handles sessions/tokens, logs remaining exceptions |
| Two tabs logging out/in concurrently | Race conditions do not resurrect revoked sessions |
| App lacks SLO support | Alternative deprovisioning path and remediation SLA exist |
| Network drops during logout | Retries, pending/exception status, never auto-marked verified |
| 401 from expired token vs. 403 from missing permission | UI distinguishes them without infinite login loops |

Tests must cover browser cookies, session stores, API resources, and the IdP. Never include real tokens, production cookies, or sensitive assertions in public test docs.

## 16. Practical Scenario: "SSO Timeout" Yet User Still Enters App

**Context:** A company enforces IdP SSO for its finance portal. Portal policy states "15 minutes of inactivity logs out", while the IdP maintains an 8-hour session when policy allows. Employee Lan closes the tab at 09:00, returns at 09:30, is redirected to the IdP, and returns to the app in seconds without entering a password.

At 11:00, Lan transfers from Sales to Finance. IAM removes the Sales group at the IdP, yet the portal holds `sales-report-reader` in the earlier app session. At 12:00, HR abruptly emits an effective Leaver event; IAM disables the IdP account. However, another SaaS app keeps its local session until 17:00.

### 16.1. Analysis questions

1. Why could Lan re-enter at 09:30 despite a 15-minute app idle timeout?
2. Does this event prove the timeout is "broken"?
3. What risk arises from the app session holding `sales-report-reader` post-Mover?
4. Should one wait until 17:00 for the SaaS session to expire naturally when Lan became a Leaver at 12:00?
5. Which mechanisms should be evaluated to revoke permissions rapidly?
6. What evidence is needed to conclude each timeout/revocation layer completed?
7. Can sensitive actions needing fresh MFA rely solely on access token issuance time?

### 16.2. Solution approach

**Step 1 — Distinguish IdP and SP sessions.** At 09:30, the app may have ended its local session for inactivity. The new SSO flow succeeded non-interactively because Lan's IdP session remained valid. Thus distinguish **app idle expiration** from **IdP reauthentication**.

**Step 2 — Check technical evidence.** Inspect server-side app session timestamps and state, redirects, IdP auth events, new session ID, and policy. Do not conclude the app failed to time out based merely on "no password prompt".

**Step 3 — Handle stale authorization on Mover.** Evaluate session/role caches, perform revocation/invalidation if supported, and ensure the backend checks current permissions when accessing Sales reports. Do not merely remove the group on the IdP while ignoring app-local entitlements.

**Step 4 — Leaver must prioritize revocation.** IdP disablement at 12:00 does not mean the SaaS local session vanished. App owners must revoke sessions/accounts or block access via other feasible means rather than waiting until 17:00 if policy demands shorter timelines.

**Step 5 — Reconcile each layer.** Verify IdP account state, app sessions, token refresh, runtime access token policy, local logins, SCIM provisioning, and actual permissions. Each item tracks `REQUESTED`, `APPLIED`, `VERIFIED`, or owner-assigned exception.

**Step 6 — Fresh MFA cannot be inferred from token issuance.** Access tokens can refresh without fresh MFA. Apps must request and verify freshness of authentication/assurance events per protocol and policy.

### 16.3. True/False self-check questions

1. "IdP SSO sessions and app sessions always share the same expiration time."
2. "An app session timeout can redirect to the IdP and trigger silent SSO when the IdP session remains valid."
3. "An expired SAML assertion means every app session created from it expires immediately."
4. "Absolute lifetime can bound a session even when the user stays continuously active."
5. "A freshly refreshed API token always proves the user just performed MFA."
6. "OIDC `auth_time` can help an RP evaluate authentication freshness when used properly."
7. "Natural JWT expiration is an instant post-Leaver permission revocation mechanism."
8. "An app with a local session may retain access after the IdP session logs out."
9. "During Mover, role caches in an app can diverge from updated permissions in IGA."
10. "SAML `NotOnOrAfter` and SP app idle timeout are two separate conditions."
11. "Disabling signature checks or widening clock skew indefinitely is a valid fix for SSO errors."
12. "401 from an invalid token and 403 from missing permissions should be distinguished."
13. "Logging out of one application guarantees logging out of all other SaaS apps."
14. "On Leaver, do not wait for natural timeout if risk/policy requires early revocation."
15. "Readback and audit must specify whether IdP, app, token, permission layers were handled or if exceptions remain."

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 False; 6 True; 7 False; 8 True; 9 True; 10 True; 11 False; 12 True; 13 False; 14 True; 15 True.

## 17. Principles to Remember

1. **SSO timeout is not a single clock.** IdP sessions, app sessions, assertions, tokens, and MFA freshness have separate lifetimes.
2. **Idle timeout, absolute lifetime, and sliding expiration differ**; count only activity genuinely accepted by policy.
3. **SAML assertion validity does not equal app session age**; SPs must verify signatures, conditions, and anti-replay properly.
4. **OIDC ID tokens, OAuth access tokens, and refresh tokens have distinct roles**; never use token issuance time as proof of recent authentication.
5. **Silent SSO after app timeout can be valid behavior** while the IdP session remains active; to require fresh MFA, trigger appropriate reauthentication/step-up.
6. **Logging out in one place does not guarantee logging out everywhere.** SAML SLO, OIDC logout, and revocation must be implemented, monitored, and reconciled.
7. **Mover can leave stale roles/tokens inside sessions**; enforce actual permissions and narrow stale-authorization windows.
8. **Leaver requires disabling and revoking per policy, never waiting for natural timeouts** to clear residual access.
9. **Server-side validation, time synchronization, cookie security, and anti-redirect/anti-replay** matter more than UI timers.
10. **Layer-by-layer readback and auditing** distinguish legitimate timeouts, operational bugs, and remaining residual access.
11. **Workload identities need dedicated token/credential lifecycles**, never applying human browser idle timeouts to machine-to-machine flows.

Well-designed SSO timeouts balance security and seamless federated login. In **Joiner–Mover–Leaver** identity lifecycle management, policies must link session lifetimes to IdPs, applications, SAML/OIDC, MFA, RBAC/ABAC permissions, and real revocation mechanisms so sessions or credentials never remain active past permitted durations.
