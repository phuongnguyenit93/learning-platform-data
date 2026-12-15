# Session Timeout: Limiting Session Lifetime, Controlling Residual Access, and Enforcement in IAM

**Session timeout** is the mechanism that limits **how long an authentication/access session remains accepted by the system**. Once the defined time conditions are exceeded, the system must require reauthentication, terminate the session, or deny actions no longer permitted under policy. Timeouts reduce the window during which an attacker can exploit a compromised session, limit abandoned sessions on unattended devices, and ensure permissions do not persist longer than needed.

**Core point:** A timeout **is not merely redirecting the UI back to the login screen**. You must know whether **servers, IdPs, applications, APIs, tokens, connections, and resource-level permissions** still accept the session. A hidden browser window or an expired client-side cookie does not prove that other sessions or tokens have been revoked.

This lesson belongs to the **Session management** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, examining identity lifecycle management across **Joiner–Mover–Leaver (JML)**: verification, account creation and provisioning, review, and revocation upon role change or departure. The content connects **IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, service accounts, auditing**, and the goal of **reducing residual access**.

**Principle:** Timeout policies must be tied to the **risk of the session, data, action, and subject type**. **Idle timeout, absolute timeout, token expiration, credential lifetime, and event-driven revocation** solve different problems; they must never be treated as a single clock.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **session timeout** and distinguish **idle/inactivity timeout, absolute/session lifetime, reauthentication, token expiry, cookie expiry, and logout**.
2. Explain **sliding expiration** and why automated activity or background requests must not arbitrarily extend human sessions.
3. Identify session layers: **IdP/SSO, application, backend server, API, access token, refresh token, PAM session, database connection, and WebSocket**.
4. Understand why **JWT expiration** does not mean all SSO sessions have ended, and **application logout** does not always end the IdP session.
5. Design **server/Resource Server-side** time checks, handling clocks, multi-device, concurrency, and current effective permissions.
6. Configure different timeouts by **risk, environment, account type, and authentication assurance**, rather than using one arbitrary number for everyone.
7. Distinguish human user timeouts from **workload credential/token lifetimes**, long-running jobs, and service accounts.
8. Connect timeouts with **Joiner, Mover, Leaver, access reviews, PAM/PIM, SCIM, and event-driven revocation**.
9. Design logging/monitoring and negative tests to prove **sessions can no longer exercise permissions**.
10. Analyze typical defects: **session fixation, unbounded TTLs, endless auto-refresh, stale authorization, unexpired tokens, and client-side-only timeouts**.

## 2. What Is a "Session" in the IAM Context?

A **session** is a continuous context that a system uses to recognize an authenticated subject and apply state, permissions, or policies across subsequent interactions.

Sessions can take many forms:

- **Application web session:** Browser sends a session cookie; server looks up session state.
- **Identity Provider session:** IdP tracks that the user is authenticated to support SSO across multiple applications.
- **API authentication context:** Client sends a bearer access token; the API decides based on the token and policy.
- **Mobile app session:** App uses access/refresh tokens and local login state.
- **Privileged session:** SSH/RDP/DB/cloud console session using administrative privileges, potentially brokered by PAM.
- **Machine-to-machine context:** Workload uses access tokens/client credentials to call APIs, with no equivalent "human sitting at a screen."
- **Long-lived connection:** WebSocket, SSH, VPN, or database connections that live beyond a single HTTP request.

One person can log in via an IdP once and simultaneously hold **multiple sessions across multiple applications**. Those sessions do not necessarily share the same start time, timeout, or revocation mechanism.

### 2.1. Sessions Differ from Authentication and Authorization

| Concept | Question | Example |
|---|---|---|
| **Authentication** | Who is requesting, and how did they prove their identity? | MFA at the IdP |
| **Session** | Which authentication event's context is being maintained? | CRM session cookie |
| **Authorization** | Is this action on this resource currently allowed? | `invoice.read@project-A` |
| **Timeout** | Until when does the context remain valid? | Idle beyond limit triggers reauthentication |
| **Revocation** | Must it be invalidated early due to an event? | Employee becomes a Leaver |
| **Reauthentication** | Does identity/assurance need fresh proof? | Step-up before an admin operation |

**A still-valid session does not mean authorization is unchanged.** A Mover user may keep their session, yet old project permissions must be re-evaluated and denied at the API.

## 3. Five Commonly Confused Time Boundaries

| Term | Starts Counting From | End Condition | Does Not Automatically Mean |
|---|---|---|---|
| **Idle timeout** | Last valid activity | No qualifying activity within the specified interval | Other tokens were revoked |
| **Absolute timeout** | Baseline session start / reauthentication per policy | Hard deadline reached, even while active | Account must be deleted |
| **Authentication freshness** | Most recent valid authentication | Requires reauthentication/step-up per assurance level | All sessions in other apps are cleared |
| **Access token lifetime** | Token issuance / `nbf` | `exp` or additional verification policy | IdP SSO session ended |
| **Refresh token/credential lifetime** | Issuance of refresh token or credential | Expiration/rotation/revocation | Already-issued access tokens become invalid immediately |

There are also **cookie lifetime**, **PAM session TTL**, **JIT role TTL**, **network connection timeout**, and **account/engagement validity**. Never use a single generic variable named `timeout` for lifetimes with different meanings.

### 3.1. Illustrative Example

~~~text
08:00  User authenticates via IdP
08:02  CRM creates application session
08:10  User interacts inside CRM
08:12  API issues a 10-minute access token
08:20  No further valid interaction
08:25  CRM idle timeout of 15 minutes from 08:10 triggers
10:00  IdP session may still be valid under its own policy

Result:
  CRM session timed out ≠ IdP logged out.
  The user may SSO back into CRM if the IdP still has a session,
  unless CRM requires fresher reauthentication.
~~~

Values like **10 minutes and 15 minutes** are solely for illustrating timing relationships, **not general security recommendations**.

## 4. Idle Timeout: Expiring on Inactivity

**Idle timeout** bounds the duration from the **most recent system-recognized activity** until the current request. If this interval exceeds the threshold, the session must be treated as invalid per policy.

Example:

~~~text
idleLimit = 15 minutes (example)
lastEligibleActivity = 14:00
14:10: genuine action -> lastEligibleActivity = 14:10
14:25:01: next request -> session expired if policy
           checks > 15 minutes
~~~

### 4.1. "Activity" Must Be Defined

Not every HTTP request proves a human is still present:

- Intentional clicks, data entry, form submissions, or navigation **may** count as activity when verified by the backend.
- Auto-save, dashboard polling, analytics beacons, health checks, or browser heartbeats **should not by default** extend a human user's session.
- A background script calling APIs with the user's cookie could keep the session alive forever if the backend updates `lastActivityAt` on every request.
- Multiple tabs of the same application may share one cookie; policy must define which tabs' activity counts.
- WebSocket ping/pong is a sign of a **live connection**, not proof of human interaction.

### 4.2. The Server Must Enforce Idle Timeout

A JavaScript countdown displaying a "Your session is about to expire" modal helps UX, but **must never be the final decision point**. If a user disables JavaScript, modifies the browser clock, or sends requests directly, the backend must still reject an idle-timed-out session.

### 4.3. Idle Timers and Unsaved Input

When nearing expiration, an application can display a warning, allow renewal via valid interaction, or save drafts safely. Never let fear of data loss keep sessions alive forever. **Renewal must occur before the session expires**, and once expired, reauthentication per policy is required—never resurrect a session via a late request.

## 5. Absolute Timeout: Hard Maximum Time Limit

**Absolute timeout** sets a **maximum termination boundary** for a session or authentication context, **even if the user continues interacting continuously**. Unlike idle timeout, clicking or calling APIs does not push the absolute deadline forward.

Illustrative example:

~~~text
Session issuedAt   = 08:00
Idle limit          = 15 minutes
Absolute limit      = 8 hours
Absolute expiresAt  = 16:00

15:59: user acts -> may extend idle timer
16:00: absolute expiry -> session must still end
                          or require reauthentication per policy
~~~

### 5.1. Why Is an Absolute Limit Needed?

With only an idle timeout, a continuously polling tab or a session actively used by an attacker might never go idle. Absolute timeout imposes an **upper bound** on how long an authentication context stays valid without re-verification.

Depending on the platform, **successful reauthentication** may start a new authorization/session lifetime. Whether a new session ID is created or the timestamp refreshed depends on architecture, but it must be **explicitly defined and audited**, never silently extended forever.

### 5.2. Absolute Timeout Is Not Maximum Account Age

Employees still keep an ACTIVE account after a session expires and can log back in properly. Account lifecycle, contracts, and authorization policies belong to a separate layer.

## 6. Sliding Expiration: Bounded Renewal

**Sliding expiration** shifts the idle deadline forward upon valid activity, for example:

~~~text
effectiveIdleExpiry = lastEligibleActivity + idleLimit
effectiveExpiry = min(effectiveIdleExpiry, absoluteExpiresAt)
~~~

This formula is a **simplified model**; production environments also involve revocation state, authentication freshness, privilege TTLs, parent sessions, and additional policies.

### 6.1. Three Common Pitfalls

1. **Extending via background traffic:** Polling/keep-alives keep an abandoned session from ever expiring.
2. **Extending after expiration:** A late request overwrites `lastActivityAt` before checking expiry.
3. **Resetting absolute lifetime:** Refreshing a cookie sets `issuedAt=now` without genuine reauthentication.

### 6.2. Controls

- Backend checks **idle and absolute expiry before updating activity**.
- Only policy-accepted activity updates last activity.
- Keep **`absoluteExpiresAt` immutable** for the lifetime of that session.
- Enforce authorization/reauthentication checks for sensitive operations.
- Use concurrency controls so parallel requests cannot resurrect a session.

## 7. Timeout, Logout, Revocation, and Account Disable

These four concepts are not synonymous:

| Action | Triggered By | Expectation | Still Must Check |
|---|---|---|---|
| **Timeout** | Idle/absolute/auth freshness limit reached | Session is no longer usable as before | Other tokens/sessions |
| **Logout** | User or application explicitly | Specific session ends | IdP session and other applications |
| **Session revocation** | Admin/security/JML | Session invalidated early | Propagation, caches, and other target paths |
| **Account disable** | IAM/HR/VMS/security | Block authentication/authorization per policy | Issued tokens, local accounts, service credentials |
| **Permission revoke** | Mover/review/expiry | Action no longer permitted | Other roles, ACLs, tokens, sessions |
| **Credential rotation** | Security/key change | Old credential unusable at target once revoked | Old access tokens and other credentials |

**Timeout is a supplementary control, not the sole strategy for Leavers or compromised accounts.** A departing employee must not be allowed to continue exercising permissions until an "8-hour absolute session" runs out if policy requires revocation at the Leaver timestamp.

## 8. Multi-Layer Session and Timeout Architecture

~~~mermaid
flowchart TD
    U["Human user<br/>Browser / Mobile"] --> IDP["IdP / SSO session<br/>Auth time + reauth policy"]
    IDP --> APP["Application session<br/>Idle + absolute timeout"]
    APP --> API["API / Resource Server<br/>Token + current authorization"]
    API --> RES["Resource / Tenant / Data"]
    AS["Authorization Server<br/>Access/refresh token lifecycle"] --> API
    IDP --> AS
    HR["HR / VMS<br/>Joiner–Mover–Leaver"] --> IAM["IAM / IGA<br/>Desired access + JML events"]
    IAM --> IDP
    IAM --> APP
    IAM --> P["PAM / PIM<br/>Privileged role + session TTL"]
    P --> API
    IAM --> RECON["Reconciliation<br/>Session + token + grant readback"]
    API --> RECON
    APP --> RECON
    IDP --> RECON
    P --> RECON
    RECON --> AUD["Audit + Security monitoring"]
~~~

The diagram is a **logical model**; not every system uses the exact same products or cookies/tokens. What matters is that each layer knows **its own timeout and revocation enforcement duties**, plus the signaling mechanisms between layers.

### 8.1. Why IdP Timeout Is Not Enough

The IdP may end its SSO session while an application's internal session or access token remains active. If the application **does not check current status** or does not receive logout/revocation events, IdP expiration alone will not remove application access.

### 8.2. Why Application Timeout Is Not Enough

A browser app may redirect to login while **APIs accept another token**, or a tab/mobile app holds its own refresh token. You must identify every **access path that must be blocked** after timeout.

## 9. IdP/SSO Sessions and Application Sessions

**SSO (Single Sign-On)** lets users authenticate once with an IdP and then access multiple applications. However, the IdP session and each application maintain **separate cookies/sessions and policies**.

### 9.1. "Timed Out Yet Logged Right Back In" Scenario

1. User logs in to IdP at 08:00.
2. CRM creates a session at 08:02.
3. CRM hits idle timeout at 08:30.
4. User accesses CRM and is redirected to the IdP.
5. IdP still has an active SSO session, so it does not prompt for password/MFA.
6. CRM creates a new session upon receiving a valid authentication response.

This may be **SSO working as designed**, but if an operation requires higher **authentication freshness**, the application must demand **appropriate reauthentication**, not merely bounce through a redirect.

### 9.2. Define Logout Scope

- **Local logout:** Ends one application's session.
- **IdP logout:** Ends the session at the IdP per product mechanism.
- **Single Logout (SLO) / OIDC logout integration:** Attempts to notify or close multiple related sessions, depending on standards/config and each RP's capability.
- **Global security revoke:** May need to terminate all sessions/devices/tokens of the subject per policy, not just local logout.

**Never promise "logged out of all applications" if only one RP's cookie was deleted.** Test across all in-scope applications.

## 10. OIDC: `auth_time`, `max_age`, and Session Freshness

In **OpenID Connect (OIDC)**, an application may need to know whether the user authenticated **recently**.

- **`auth_time`**: Timestamp of user authentication, when provided under the appropriate flow/conditions.
- **`max_age`** in the authentication request: Specifies the maximum allowable age of authentication before reauthentication is needed; must be honored by the IdP per OIDC.
- **`prompt=login`**: Requests the IdP to reauthenticate the user per OIDC semantics.
- **`acr`/`amr`**: May describe authentication context/methods, depending on IdP and policy.
- **ID Token `exp`**: Expiration of the **ID token**, not automatically the session TTL of the application or IdP.

### 10.1. A Fresh ID Token Does Not Prove Fresh MFA

An application must not infer that "an ID token issued seconds ago" means the user just completed MFA. The IdP may mint a fresh token from an **existing SSO session**. To evaluate freshness, rely on **claims and policies with the right semantics**, along with how the IdP handles the request.

### 10.2. Step-Up for Sensitive Actions

For example, a user has a normal report-reading session but wants to **modify IAM policy or export sensitive data**. Require reauthentication/step-up and check authorization at the API, rather than forcing users to log in again on every request.

**Step-up authentication does not grant admin roles.** It only increases confidence in the authentication context; permissions must be checked separately by RBAC/ABAC/PBAC.

## 11. Cookie Expiration Differs from Session Expiration

For web applications, browsers may store a **session cookie** holding a session ID or token. Cookies have their own security attributes and lifetimes.

| Component | Role | Caution |
|---|---|---|
| **Cookie `Max-Age`/`Expires`** | When the browser stops sending the cookie per cookie rules | Client can be tampered with; not a server check |
| **Session ID** | Reference to server-side session | Must have sufficient randomness and reveal no state |
| **Server session record** | Owner, status, `issuedAt`, `lastActivity`, expiry | Server must check on every protected request |
| **`Secure` cookie flag** | Send cookie only over secure transport per browser semantics | Does not replace TLS and session validation |
| **`HttpOnly`** | Restricts JavaScript from reading the cookie | Does not stop CSRF, XSS, or all session theft |
| **`SameSite`** | Reduces cross-site cookie sending per browser policy | Does not replace full CSRF controls |
| **Cookie path/domain** | Restricts where the cookie is sent | Avoid overly broad scopes |
| **Server invalidation** | Marks the session invalid | Account for replicas/caches and other tokens |

### 11.1. Browser "Session Cookie" Is Not a Security Lifetime

Cookies without `Expires`/`Max-Age` are considered browser session cookies, yet browsers can **restore browsing sessions**. Never rely on "closing the tab/browser" as the sole security boundary.

### 11.2. Deleting Cookies Differs from Invalidating Session IDs

If the server still accepts a stolen session ID, a legitimate browser clearing its cookie is insufficient. Logout/timeout must **mark the session invalid server-side or ensure tokens are no longer accepted by the corresponding mechanism**.

## 12. Access Token Expiry and Refresh Token Lifecycle

A common architecture uses:

- **Access token:** Sent to APIs with a bounded lifetime.
- **Refresh token:** When supported and issued by the flow, allows the client to request new access tokens per policy.
- **Authorization Server session/grant:** Determines whether the refresh token may still be used.
- **Resource Server:** Responsible for validating access tokens and resource authorization.

### 12.1. Short-Lived Access Tokens Do Not Guarantee "User Timed Out"

If an access token expires after 10 minutes yet a refresh token continues obtaining new tokens without enforcing the application's idle/absolute policy, the user can maintain access for a very long time.

### 12.2. Refresh Token Rotation Differs from Session Renewal

Rotation reduces refresh token reuse risk by swapping tokens where appropriate. However, **not every refresh should count as human activity**, nor does it necessarily reset the session's absolute deadline.

### 12.3. JWTs and Immediate Revocation

Self-contained JWT access tokens are often checked by Resource Servers using signature, issuer, audience, and expiry. If the API **does not check updated state** or lacks a dedicated revocation mechanism, the token may remain accepted until `exp` even if the user Moved/Leavered or logged out.

**Select token TTLs, introspection/status checks, denylists/token versions, or event-driven enforcement** based on risk and platform capability. Do not assume one mechanism fits every system.

## 13. Server-Side Session: Time-Bounded Data Model

A session record may include:

~~~json
{
  "sessionId": "SES-example-8f2",
  "subjectId": "P-2048",
  "accountId": "crm-user-2048",
  "applicationId": "crm",
  "tenantId": "tenant-A",
  "issuedAt": "2026-12-01T08:00:00+07:00",
  "authenticatedAt": "2026-12-01T08:00:00+07:00",
  "lastEligibleActivityAt": "2026-12-01T08:40:00+07:00",
  "idleLimitSeconds": 900,
  "absoluteExpiresAt": "2026-12-01T16:00:00+07:00",
  "authenticationContextRef": "AUTHCTX-11",
  "credentialVersion": 4,
  "authorizationStateVersion": 19,
  "status": "ACTIVE",
  "revokedAt": null
}
~~~

This is an **educational example**, not a standard schema or real record. The `sessionId` value is a placeholder; real session IDs must be generated using a strong cryptographic random source and protected like credentials.

### 13.1. Distinguishing Timestamps

- `issuedAt`: Time the session was created.
- `authenticatedAt`: Time of meaningful authentication or reauthentication.
- `lastEligibleActivityAt`: Last activity eligible to extend the idle timer.
- `absoluteExpiresAt`: Hard deadline that does not slide.
- `revokedAt`: Early revocation event timestamp.
- `verifiedAt`: Time the system verified access was lost per criteria; distinct from `revokedAt`.

### 13.2. State Names Should Be Meaningful

~~~text
CREATED
  └─ ACTIVE
       ├─ IDLE_EXPIRED
       ├─ ABSOLUTE_EXPIRED
       ├─ REAUTH_REQUIRED
       ├─ REVOKED_BY_USER
       ├─ REVOKED_BY_SECURITY
       └─ REVOKED_BY_JML
            ↓
       TERMINATED / NOT_ACCEPTED
            ↓
       AUDITED / CLEANED_UP
~~~

Some systems do not persist an "expired" state and instead compute it dynamically from timestamps; this can still be safe if **every authorization path shares the exact same correct logic**.

## 14. Server-Side Timeout Algorithm (Pseudocode)

The Python example below illustrates only check ordering; **it is not a production session library**.

~~~python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

@dataclass
class Session:
    subject_id: str
    issued_at: datetime
    last_activity_at: datetime
    absolute_expires_at: datetime
    revoked: bool
    state_version: int

def validate_session(session, now, subject_state, activity_is_eligible):
    # Timestamps must be normalized to UTC/offset and sourced from the server.
    if session is None or session.revoked:
        return {"allow": False, "reason": "REVOKED_OR_MISSING"}

    # JML/incident state or policy deny can invalidate a session
    # before any time-based timeout.
    if not subject_state.currently_eligible:
        return {"allow": False, "reason": "SUBJECT_INELIGIBLE"}

    if now >= session.absolute_expires_at:
        return {"allow": False, "reason": "ABSOLUTE_EXPIRED"}

    idle_limit = timedelta(minutes=15)  # Illustrative only.
    if now >= session.last_activity_at + idle_limit:
        return {"allow": False, "reason": "IDLE_EXPIRED"}

    # Re-authentication freshness and resource authorization
    # must be handled separately per policy.

    if activity_is_eligible:
        # Production requires atomic compare-and-update and versioning.
        session.last_activity_at = now

    return {"allow": True, "reason": "SESSION_VALID"}
~~~

**Critical limitations:** This example does not validate cookies/tokens, session fixation, device binding, concurrency, negative caches, token timing, multi-region consistency, policy combining, or atomic read-modify-write. **Do not use it directly to protect production APIs.**

### 14.1. Order Matters

1. Verify session ID/token is **valid and trusted**.
2. Check revocation/JML/security state as required.
3. Check absolute expiry.
4. Check idle expiry based on verified server timestamps.
5. Check authentication freshness for the action.
6. Check current authorization on **action/resource/tenant**.
7. Only when appropriate, update last activity per policy.

If activity is updated **before checking expiry**, a request arriving after the deadline can revive the session.

## 15. Using Server Clocks and Boundary Accuracy

A timeout policy must specify **UTC/offset and boundary comparison rules**.

~~~text
idleLimit = 900 seconds
lastEligibleActivity = 10:00:00 UTC

10:14:59 UTC -> Under 900 seconds
10:15:00 UTC -> Reached 900 seconds; expires if policy uses now >= deadline
10:15:01 UTC -> Expired
~~~

### 15.1. Do Not Trust Client Time

Clients can drift or alter local clocks; UI countdowns are purely **informational for users**. The server must decide using trusted timestamps and current policy.

### 15.2. Multi-Node and Clock Skew

In multi-node clusters, requests may hit server A then server B. Requirements:

- Clock synchronization and drift monitoring.
- Session state store with consistency sufficient for the risk level.
- Atomic `lastActivityAt` updates or monotonic max updates.
- Prevent replicas reading stale state from **resurrecting revoked/expired sessions**.
- Watch cache/replication TTLs and regional consistency.
- Log timestamps, server/region, and policy version in audits.

Never add large ad-hoc "grace" windows to expired sessions just to mask clock bugs; any tolerance must be explicitly modeled in policy and threat models.

## 16. Race Conditions and Concurrent Requests

Suppose two requests arrive together:

~~~text
lastActivityAt=10:00; idleLimit=15 minutes.

Request A: arrives 10:14:59; valid.
Request B: arrives 10:15:01; sees stale record.

If DB write from A arrives late:
  B may consider it expired.
If server B updates before checking:
  session gets wrongly resurrected.
~~~

Consistent rules are required:

- **Validate eligibility** before updating.
- Atomic state transitions or versioned compare-and-set.
- Never allow stale requests to overwrite `REVOKED` or `EXPIRED`.
- Update `lastActivityAt = max(old, trustedActivityTime)` when policy allows and the record is still active.
- When ending a session, delete/invalidate so all nodes reject per consistency requirements.
- Define boundary behavior at the deadline and test under concurrency.

### 16.1. Expiring Mid-Long-Running Request

If a request was authenticated before the deadline yet processes past the deadline, the system must define **whether permissions must be rechecked before commit/sensitive actions**. High-risk transactions or streams may require rechecking at **execution time**, not only at request start.

## 17. Human Idle Timeout vs. Background Traffic

Modern applications constantly send background traffic:

- Dashboard polling.
- Auto-refreshing access tokens.
- WebSocket heartbeats.
- Autosave and background sync.
- Service workers or mobile push.
- Analytics/telemetry.

If every request updates the idle timestamp, an abandoned tab can keep the session alive.

### 17.1. Classifying Activity

| Activity | Should It Extend Human Idle Timer? | Reason |
|---|---|---|
| User actively views, searches, submits | Usually yes, per policy | Demonstrates interaction to protect |
| Mouse movement every second | Not by default | Easy to spoof; does not prove presence |
| Periodic API polling | Not by default | App behavior, not human |
| Automatic token refresh | Not by default | Maintains token only; does not reauthenticate human |
| WebSocket ping/pong | No | Only proves transport liveness |
| Draft auto-save | Policy-dependent; not automatically | May run without human present |
| Scripted API calls using cookie | Not by default | Does not prove human presence |
| Controlled reauthentication | Can initialize new context | Must genuinely authenticate as required |

### 17.2. Multiple Browser Tabs

If tabs share a session, valid interaction in tab A may extend the session serving tab B **by design**. Communicate this clearly and prevent tab B from executing sensitive actions based on stale data/permissions without backend checks.

## 18. Pre-Timeout Warnings and User Experience

Timeouts affect usability: lost form input, forced re-login mid-work, or interrupted long jobs.

Practical measures:

1. Show pre-expiration warnings using **server-sourced timestamps**.
2. Clarify the cause: "Inactivity" vs. "Session reaching maximum lifetime."
3. Let users save drafts or complete their current step safely.
4. Do not extend the session merely because a warning modal is displayed.
5. A "Continue" button only extends if the server confirms the session is still valid and the action is permitted.
6. After expiration, require reauthentication before submitting sensitive actions.
7. Ensure accessibility: keyboard/screen reader support and clear messages.
8. Do not leave sensitive data visible on abandoned screens long after timeout; consider masking content when locked.
9. Avoid unexpected data loss when protected draft-saving exists.
10. Never turn UX convenience into a bypass for absolute timeout or JML revocation.

### 18.1. Desynchronized UI Countdowns

A countdown may still show 2 minutes left when the server already revoked the session due to a Leaver/security incident. The system must **defer to backend decisions**; the UI can update its message, but must never permit actions based on local timers.

## 19. Risk-Based Timeouts

Do not apply one fixed number across all contexts. Build policies based on:

- **Resource sensitivity:** internal dashboards, customer data, financial systems, key management.
- **Privilege level:** standard user, admin, PIM eligible/active, break-glass.
- **Authentication assurance:** MFA/phishing-resistant mechanisms, recency of authentication.
- **Device/channel:** managed device, shared kiosk, untrusted network.
- **Action:** read, edit, export, delete, policy change.
- **Session type:** browser, mobile, API, SSH/RDP, service workload.
- **Business continuity:** long operational tasks, on-call, incident recovery.
- **Regulatory/organizational requirements:** verify policies against applicable rules.
- **JML/security signals:** engagement ended, account suspended, suspicious activity.
- **Revocation capability:** whether the target supports session kill, token introspection, or event propagation.

### 19.1. Illustrative Matrix (Not a Mandatory Standard)

| Context | Idle Limit (Illustrative Only) | Absolute Limit (Illustrative Only) | Additional Controls |
|---|---:|---:|---|
| Routine business web app | 30 minutes | 8 hours | Server-side validation |
| Production admin console | 10 minutes | 1 hour | Step-up, PAM/PIM, action audit |
| Shared kiosk terminal | 5 minutes | 30 minutes | Privacy screen, local logout |
| Sensitive data viewing UI | 10–15 minutes | 2 hours | Scope/reauth for export |
| Emergency admin session | Incident-scoped, short and controlled | Per activation/policy | Monitoring, post-hoc break-glass review |
| Machine-to-machine API | Do not apply human idle directly | Token TTL per policy | Separate credential/identity lifecycle |

**Numbers in this table only illustrate policy differentiation**; do not treat them as benchmarks or SLAs. Organizations must set parameters based on risk, platform capability, and applicable requirements, then measure effectiveness.

## 20. Privileged Session Timeouts and PAM/PIM

**Privileged access** can modify others' permissions, read secrets, alter production, or disable monitoring. Three clocks must be separated:

1. **PIM/JIT eligibility/activation TTL:** When the subject is allowed to hold the privilege.
2. **PAM/brokered session TTL:** How long the SSH/RDP/DB session stays open.
3. **Target session/credential/token TTL:** Until when the target system accepts the privilege.

### 20.1. Example: Grant Expired While Session Retains Privilege

~~~text
20:00  PIM activates production_admin until 20:30
20:10  PAM opens database session
20:30  PIM reports role expired
20:45  Database session still allows DDL because target never rechecks

Problem:
  Activation TTL ≠ guaranteed effective access TTL.
~~~

Policy must specify whether to **terminate the session, downgrade privileges, re-evaluate at the target, revoke credentials**, or apply another suitable control. Never assume safety from a PIM dashboard alone.

### 20.2. Idle Timeout Does Not Replace SoD

Someone holding an admin role without basis after a Mover event still needs revocation. Short timeouts only bound **one session**; they do not remove **the ability to re-activate privileges** if eligibility remains.

### 20.3. Break-Glass Should Not Operate Indefinitely

Emergency sessions may require survivability if IdP/PAM fails. Require **conditional recovery paths, monitoring/fallback, time limits, post-incident review, and revocation**. Too strict a timeout hinders recovery; unlimited access inflates risk. Policy must explicitly govern emergency conditions and support procedures.

## 21. Session Timeout in the Joiner Lifecycle

**Joiner** covers identity onboarding and initial provisioning. For session management:

- Accounts created before start date must not automatically allow business permissions before `effectiveAt`.
- New hires enroll authenticators/MFA; post-login sessions must bind to the right canonical identity.
- Baseline roles are granted per duties, yet sessions must not exceed scope.
- Separate admin accounts or elevated profiles need risk-aligned timeouts/reauth.
- Never copy a predecessor's session/token/credential into a new account.
- Upon account activation, test sessions or pre-onboarding tokens may need invalidation.
- Audits record who logged in, which app, authentication context, and timeout/revoke outcomes.

**A valid Joiner session does not turn an unapproved role into a granted permission.** APIs must verify roles and status against current policy.

## 22. Session Timeout in the Mover Lifecycle

**Mover** occurs when an employee changes department, project, location, function, or engagement while accounts and sessions may still exist.

Example:

~~~text
Before Mover:
  Person P-2048 belongs to Sales Project-A
  Permission: crm.export@A

After Mover:
  Person P-2048 belongs to Finance Project-B
  Desired permission: invoice.read@B

Problem:
  Browser CRM session is still ACTIVE;
  old token still carries crm.export scope.
~~~

### 22.1. Do Not Wait for Idle Timeout to Revoke Old Permissions

Steps required:

1. HR/VMS emits a Mover event with canonical identity and effective time.
2. IAM/IGA recomputes **desired entitlements** for the new role.
3. Revoke roles/groups/direct ACLs and eligibility lacking basis.
4. Evaluate whether to **revoke or refresh the authorization state of sessions/tokens**.
5. API/PEP validates tenant/resource/action with sufficiently fresh data.
6. Target readback verifies CRM export is no longer permitted.
7. Retain valid Project-B permissions if the person holds multiple engagements.

**A session may be allowed to continue using new non-sensitive permissions** if the architecture supports **authorization re-evaluation**, but it must never continue executing old out-of-policy permissions merely because the session has not expired.

### 22.2. Sessions Must Reference Current Permissions

If roles are cached in a session for days, a Mover can retain stale claims. Use **authorization state versions, short cache TTLs, event invalidation, or server-side policy lookups** per risk. Convergence time must be defined and measured.

## 23. Session Timeout in the Leaver Lifecycle

**Leaver** is when a user or engagement no longer has a basis for access. This requires **event-driven revocation**, not waiting for routine timeouts.

~~~mermaid
flowchart TD
    HR["HR/VMS<br/>Leaver effective event"] --> IAM["IAM/IGA<br/>Canonical identity + targets"]
    IAM --> IDP["IdP/SSO<br/>Disable authentication + revoke sessions"]
    IAM --> APP["Application sessions<br/>Invalidate subject sessions"]
    IAM --> TOK["Authorization Server<br/>Refresh grants/token revocation"]
    IAM --> PAM["PIM/PAM<br/>Eligibility + active sessions"]
    IAM --> TAR["Target accounts / SCIM / ACL<br/>Remove rights"]
    IDP --> V["Readback + authorized negative tests"]
    APP --> V
    TOK --> V
    PAM --> V
    TAR --> V
    V --> Q{"Effective access<br/>meets required state?"}
    Q -->|Yes| C["Close with audit evidence"]
    Q -->|No/Unknown| E["Exception + owner + mitigation<br/>Escalate until verified"]
~~~

### 23.1. Why Disabling at the IdP Alone Is Insufficient

- CRM holds a **local session cookie** that does not query the IdP on every request.
- Resource Server accepts an **unexpired JWT access token**.
- Client holds an **unrevoked refresh token/authorization grant**.
- Local database/VPN accounts remain active.
- PAM sessions or PIM eligible roles remain.
- API keys/PATs/SSH keys are decoupled from employee lifecycle.
- Role caches retain old permissions after disablement.
- A contractor holds multiple engagements; only the ended portion should be revoked.

### 23.2. Precedence Rule

If policy requires a Leaver to have no access starting at 17:00, **an 8-hour absolute timeout of a session started at 15:00 must not allow access until 23:00**. Event-driven revocation/current deny or an enforcement architecture meeting the cutoff requirement is necessary.

### 23.3. Verifying Revocation

Do not merely read `session.status=REVOKED` in IAM; check whether targets/Resource Servers **reject actions** after the revocation deadline. Use safe negative tests and readback data, clearly documenting any untested access paths.

## 24. Do Service Accounts and Workloads Have "Session Timeouts"?

They **have authentication/authorization lifetimes**, but **human-style sitting-at-a-keyboard idle timeouts must not be applied mechanically** to all non-human identities.

A job running for 6 hours may continuously call APIs and must ensure:

- Workload identity is properly authenticated.
- Short-lived tokens are issued/exchanged per policy.
- Resource Server verifies `aud`, `exp`, scopes, and resources.
- Workload/owner remains ACTIVE and permissions remain justified.
- Credential rotation/revocation mechanisms prevent jobs from "borrowing" old tokens indefinitely.
- Retired deployments leave behind no principals, keys, or roles.
- Long-lived sessions/connections check for permission changes or high-risk action boundaries.

### 24.1. OAuth Client Credentials Are Not Human Sessions

Client Credentials usually represent **client/workload authorization**, not an employee's interactive login session. Using `idleSinceLastMouseClick` to block a service principal is a modeling error. Manage separate **token lifetimes, workload eligibility, owner/purpose, and API permissions**.

### 24.2. Human Owner Mover/Leaver

If the engineer who created a service principal leaves, the workload may still need to run. Must:

- Transfer technical ownership.
- Revoke the human's administrative access to the principal/vault/CI/CD.
- Assess exposed secrets and rotate based on risk.
- Keep valid workloads running with least privilege or decommission if obsolete.
- Do not confuse disabling a human account with revoking all workload tokens.
- Audit and read back both human and machine paths.

## 25. WebSockets, SSE, and Long-Lived Connections

Session timeouts are typically designed for short HTTP requests, whereas **WebSockets, Server-Sent Events (SSE), streaming APIs, SSH, VPN, and DB connections** can persist for long periods.

### 25.1. WebSocket Issues

WebSocket handshakes are authenticated when the connection opens. If authorization changes afterward, the server might keep pushing data if it **never revalidates**.

Determine:

- When are tokens/sessions checked during the handshake?
- Are expiry/authorization rechecked when important messages arrive?
- Is the socket closed when the session is revoked/Mover/Leaver?
- Do heartbeats count as human activity? Usually **they should not**.
- Does reconnecting require a fresh valid token/session?
- If resource/tenant subscriptions change, does the socket unsubscribe old channels?
- Are open/close events, reasons, and permission denials logged?

### 25.2. Streaming and Long Transactions

A long-running export may begin while a session is valid yet finish after expiration. Depending on risk, policy may require **reauthorization before data export, before commit, or at checkpoints**. Never let "checked at start" silently validate post-Leaver operations.

### 25.3. Connection Idle Timeout vs. User Idle Timeout

A load balancer dropping an idle TCP connection is merely a **network timeout**. It does not necessarily invalidate the application session ID, token, or user permissions. Timers must have distinct names and responsibilities.

## 26. Session Fixation, Hijacking, and Timeout

Timeouts limit the window of abuse, but cannot by themselves prevent:

- **Session fixation:** Attacker forces victim to use a known session ID before login.
- **Session hijacking:** Stealing cookies/tokens or abusing an unlocked device.
- **Credential stuffing/phishing:** Taking over an account and starting a fresh session.
- **Replay:** Reusing a still-valid bearer token.
- **CSRF/XSS:** Submitting actions under the user's session if other controls fail.
- **Concurrent account takeover:** Attacker opens another session after victim logs out.

### 26.1. Additional Controls

- Generate session IDs with a secure random source and **rotate/regenerate after authentication or major privilege changes** per architecture.
- Protect cookies with TLS, `Secure`, `HttpOnly`, appropriate `SameSite`, and CSRF controls.
- Never place session IDs/tokens in URLs, analytics logs, or repositories.
- Scope tokens by audience and TTL.
- Allow revoking sessions per device / all sessions where appropriate.
- Monitor unusual logins, token reuse, or unexpected concurrent sessions.
- Require reauthentication/step-up for high-risk actions.

**Do not rely on short timeouts as the sole compensation for easily stolen session/token mechanisms.**

## 27. Timeout Policy: Structured Definition

A policy should separate **human sessions, privileged sessions, workload tokens**, and authentication freshness.

~~~yaml
# Educational example; not a standard configuration for a specific product.
policyId: session-timeout-policy-v1
timezone: UTC
humanWeb:
  idleTimeoutSeconds: 900
  absoluteTimeoutSeconds: 28800
  activityDefinition: TRUSTED_INTERACTIVE_ACTIONS
  idleEnforcedOnServer: true
  absoluteExpiresAtImmutableWithoutReauth: true
  backgroundPollingRefreshesIdle: false
  revokeOnLeaverEvent: true
  reevaluateAuthorizationOnMover: true
privileged:
  idleTimeoutSeconds: 600
  absoluteTimeoutSeconds: 3600
  reauthenticationForSensitiveActions: true
  requireJitGrantValidity: true
  terminateTargetSessionWhenGrantEnds: POLICY_DEFINED
workloadApi:
  useHumanIdleTimeout: false
  requireTokenAudienceAndExpiry: true
  requireCurrentWorkloadAuthorization: true
  credentialLifetimePolicy: MANAGED_SEPARATELY
verification:
  readbackRequiredForJmlRevoke: true
  sessionAndTokenCoverageTracked: true
  missingEvidenceState: PENDING_VERIFICATION
~~~

Values **900/28800/600/3600 seconds are illustrative only** and not universal recommendations. Real policies must specify **validity periods, activity logic, exceptions, risk tiers, and target capabilities**.

### 27.1. Never Set `timeoutMinutes=15` for Everything

A single field fails to distinguish **idle, absolute, access token, refresh token, IdP session, or PAM connection**. Misconfiguration can make the frontend believe a session ended while the API still permits actions, or break overnight production jobs under "employee idle" rules.

## 28. Impact of Changing Timeout Policies

Modifying production timeouts affects many users and applications:

1. **Inventory:** Which apps/sessions fall under the policy?
2. **Compatibility:** Do SSO, mobile, WebSocket, or API clients assume old lifetimes?
3. **Session migration:** Do existing sessions keep old expirations or get shortened immediately?
4. **Rollout:** Canary/feature flags and a rollback plan in case of outages.
5. **Communication:** Are users warned about long-running work losing sessions?
6. **Security review:** Do not relax TTLs while ignoring MFA/SoD/JML risks.
7. **Metrics:** Track timeout errors, login loops, user abandonment, and residual sessions.
8. **Evidence:** Verify server/API enforcement after the change.
9. **Cache consistency:** Do all nodes use the same policy version?
10. **Exception handling:** Long tasks need dedicated task/credential designs, not global bypasses.

### 28.1. Extending One Task Must Not Extend All Privileges

Someone doing long data entry can be supported with **draft saving** or pre-submit reauthentication; there is no need to lengthen **admin sessions** too. Segment policies by session/action instead of raising all timeouts.

## 29. Session Timeout and SCIM

**SCIM** can provision/deprovision users/groups in supported applications. On Mover/Leaver, IAM can push updates via SCIM. However, SCIM **is not a general session timeout or token revocation protocol**.

Example:

~~~text
HR: Employee Leaver
IAM: Disable user, remove group
SCIM: PATCH user.active=false or groups removed per target contract
Application:
  Account status updates
  Yet local web sessions and tokens may need separate handling
Resource Server:
  Must deny actions per current policy
~~~

**A successful SCIM response reflects only the operation defined by the target contract.** Verify whether the app terminates sessions, invalidates refresh tokens, or checks account state on every request.

### 29.1. Sync Delays Must Not Legalize Stale Access Windows

If policy requires immediate revocation at Leaver while a SCIM connector runs in periodic batches, design compensating controls or convergence paths meeting requirements. Never use idle timeouts to cover improper access windows.

## 30. Timeout and RBAC/ABAC/PBAC

Timeout answers **"Can this session still be used?"**, while authorization answers **"Is this action on this resource allowed right now?"**

Example:

~~~text
Session:
  subject = P-2048
  status = ACTIVE
  absoluteExpiresAt > now

Authorization:
  action = invoice.export
  resource.tenant = tenant-B
  subject.allowedTenant = tenant-A

Result:
  DENY even though the session has not timed out.
~~~

### 30.1. Policies Based on Current State

With ABAC/PBAC, attributes can change immediately on Mover/Leaver: department, project, `accountStatus`, `riskState`, group membership. If the API uses only an attribute snapshot from login, policy decisions can turn stale after events.

Check:

- Are attributes loaded at login or queried per request?
- Cache TTL and invalidation mechanisms?
- Are deny policies enforced when JML state becomes invalid?
- Do other direct grants keep access alive?
- Can stale token claims be used past policy boundaries?

**APIs do not have to call HR on every request**, but **freshness and revocation mechanisms** must meet the risk level.

## 31. Timeout and Access Review/Recertification

During an access review, a reviewer may choose **REVOKE** for a subject's role. Yet if sessions/tokens still allow actions, remediation is incomplete.

| Evidence | Shows | Does Not Prove |
|---|---|---|
| Reviewer selects REVOKE | Business decision | Target removed the permission |
| IAM/IGA updates desired state | Desired permissions changed | Application synchronized |
| IdP session terminated | IdP no longer holds that session | Local app sessions ended |
| App session record revoked | Record marked | Other tokens/replicas stopped |
| SCIM role removal | Target processed role update | Whether active sessions/APIs still hold access |
| Access token `exp` passed | That token expired per RS validation | Other refresh tokens/sessions ended |
| Target permission negative test | In-scope action denied at test time | Out-of-scope paths were tested |
| PIM grant expired | Role activation expired | PAM/target session terminated |

### 31.1. Reviews Do Not Replace Event-Driven Revocation

Reviewers may certify permissions quarterly, whereas Mover/Leaver must trigger immediately upon events. Session timeout is an **additional bounding layer**, not the sole mechanism to stop improper permissions until the next review cycle.

## 32. Monitoring and Auditing Session Timeouts

Events worth recording:

| Event | Required Attributes | Notes |
|---|---|---|
| **SESSION_CREATED** | Subject, app, session ref, auth context, time | Do not log session secrets |
| **SESSION_ACTIVITY_ACCEPTED** | Session ref, trusted timestamp, type | Reduce noise; omit redundant data |
| **IDLE_EXPIRED** | Last activity, idle limit, detection time | Distinguish expiry time vs. log time |
| **ABSOLUTE_EXPIRED** | `issuedAt`, `expiresAt`, policy version | Do not confuse with logout |
| **REAUTH_REQUIRED/PASSED** | Reason, context, time | Never log OTP/password |
| **SESSION_REVOKED** | Actor/reason, subject, scope, time | JML/security/user logout |
| **TOKEN_REVOKED** | Token/grant reference, effect | Never log raw tokens |
| **PRIVILEGED_SESSION_TERMINATED** | PAM/session ID, target, outcome | Verify target session separately |
| **AUTHORIZATION_DENIED** | Action, resource, decision reason | Limit data leakage and cardinality |
| **RECONCILIATION_RESULT** | Target, scope, verified/unknown | Never report complete without evidence |

### 32.1. Never Log Raw Session IDs, Cookies, or Tokens

A session ID is a **bearer credential** in many applications. If logs contain session IDs, anyone with log read access can hijack sessions. Use **opaque references/secure design-time hashes** or correlation IDs, paired with log access controls and retention limits.

### 32.2. Metrics to Track

- **Idle/absolute timeout rate** by application and role.
- **Time to detected expiry** compared to intended expiry.
- **Sessions surviving JML events** and time until denial.
- **Stale role/authorization cache exposure.**
- **Access tokens accepted after required revoke**, if observed.
- **Reauthentication/step-up success/failure** by risk.
- **Logout/revocation propagation latency** across IdP/app/RS.
- **Privileged target sessions active after JIT expiry.**
- **Background refreshes keeping human sessions alive.**
- **WebSocket/long-lived connection cleanup.**
- **Mobile login loops and timeout-related data loss.**
- **Unverified session paths** where inventory is incomplete.

**Never optimize simply by raising timeouts infinitely to reduce login errors.** Balance security, usability, and operational impact.

## 33. Testing Session Timeouts

A minimum test suite needs both positive and negative cases:

| Test | Expectation |
|---|---|
| Request 1 ms before idle deadline | Evaluated per policy/authorization |
| Request at exact idle deadline | Handled consistently per boundary rule |
| Request 1 ms after idle deadline | Rejected; does not revive session |
| Valid activity before idle deadline | Extends idle, leaves absolute unchanged |
| Continuous polling/heartbeat, no human | Does not keep human session alive forever |
| Continuous interaction past absolute deadline | Session expires/requires reauth despite activity |
| Frontend timer disabled | Backend still blocks expired session |
| Cookie valid in browser, server session revoked | Backend rejects |
| Server session active, cookie deleted | Client must reauthenticate; server session needs cleanup |
| IdP session active, app session timed out | Can re-SSO per policy |
| App session active, IdP session logged out | Verify integration and expected behavior |
| Expired JWT | Resource Server rejects that token |
| Revoked refresh token | Cannot mint new tokens via revoked grant |
| Mover removes role during active session | Old action denied per policy |
| Leaver before absolute deadline | Revoked per JML without waiting for timer |
| PAM JIT expires mid-DB session | Target loses out-of-policy privileges |
| WebSocket connected when token expires | Revalidates/closes per design |
| Concurrent requests around deadline | No session resurrection or stale overwrites |
| Multi-region with cache lag | Meets consistency/revocation requirements |
| Workload token expires | Job handles credentials per policy; no stale token reuse |
| Policy changes with existing sessions | Defined migration behavior |
| User with two engagements | Blocks invalid engagement access without deleting valid engagement |

### 33.1. Safe Negative Testing

To prove revocation, avoid destructive actions in production. Use **trusted authorization-check endpoints, permitted read-only requests, target permission state readback, staging environments, or security-approved expected-deny checks**. Record **scope, timestamp, token/session context, outcome, and evidence limitations**.

## 34. Scenario A: Polling Keeps a Session From Ever Going Idle

**Context:** A financial dashboard sends `GET /notifications` every 30 seconds. The backend updates `lastActivityAt` on every request. A user closes their laptop without closing the browser; the next morning the session is still active.

**Root cause:** Background polling was treated as human activity.

**Remediation:**

1. Define `eligible activity` explicitly in policy.
2. Separate background requests from valid interactive actions.
3. Verify absolute timeout cannot be refreshed.
4. Enforce timeouts on the server.
5. Test an abandoned tab scenario while polling continues.
6. Reconcile that sessions are genuinely rejected after the deadline.
7. Check effects on other tabs/apps sharing the session.

**Lesson:** **Ongoing network traffic does not prove an active human user.**

## 35. Scenario B: CRM Times Out Yet SSO Logs Right Back In

**Context:** CRM idle timeout is 20 minutes. After 20 minutes, CRM redirects to the IdP; the IdP still holds an SSO session and returns a valid authentication result, so CRM immediately logs back in without MFA.

**Assessment:** CRM timed out properly while the IdP session stayed alive; this may be intended behavior. However, if sensitive operations require fresh authentication, a simple redirect is insufficient.

**Remediation:**

- Clarify whether the requirement is **session termination** or **reauthentication freshness**.
- Configure OIDC `max_age`/`prompt` and inspect `auth_time` per application.
- Verify whether the IdP supports reauthentication at the required assurance level.
- Maintain separate authorization checks at the API.
- Test re-login after idle and when initiating admin actions.

**Lesson:** **SSO sessions and application sessions are two separate scopes.**

## 36. Scenario C: Leaver Still Holds a JWT Access Token

**Context:** An employee leaves at 17:00. The IdP disables the account immediately, yet the Reporting API uses a self-contained JWT issued at 16:50 with `exp` at 17:50. The API does not check account state and continues allowing `report.export`.

**Risk:** Out-of-policy access can persist for another 50 minutes after HR termination.

**Remediation:**

1. Establish Leaver `effectiveAt` and access cutoff timing requirements.
2. Evaluate API token validation/denylist/introspection/status checks.
3. Revoke associated refresh grants and sessions.
4. Remove target roles/direct ACLs.
5. Shorten token lifetimes and apply compensating controls if needed.
6. Verify the API denies export past the cutoff via safe testing.
7. Record readback and observed latency, not just the IdP disable event.

**Lesson:** **Account disablement does not immediately invalidate already-issued tokens.**

## 37. Scenario D: PIM Role Expires While DB Session Remains Admin

**Context:** An engineer receives 30-minute JIT DBA access. PIM marks the role expired, yet a DB connection opened earlier in the session continues executing privileged commands.

**Problem:** The target checks privilege only at connection time or caches session state; activation TTL is unsynchronized with target-session controls.

**Remediation:**

- Define policy requirements for effective access after JIT expiry.
- Use PAM/DB session termination or re-evaluation as appropriate.
- Check privileges per action, not just initial role activation status.
- Keep grants narrow with realistic durations.
- Monitor unterminated sessions with owners and escalation.
- Read back that target DB privileges are gone.

**Lesson:** **PAM/PIM session timeouts must bind to real target sessions and effective permissions.**

## 38. Scenario E: WebSocket Continues Streaming Data After Mover

**Context:** A user keeps a live customer feed page open. After transferring from Project A to B, IAM removes Group A, yet the previously opened WebSocket continues delivering Project A customer events.

**Problem:** Authentication/authorization was checked only at handshake, lacking per-resource rechecks or revocation events.

**Remediation:**

1. Bind WebSocket subscriptions to subject, tenant, and resource scope.
2. On Mover, invalidate or re-evaluate permissions.
3. Close the connection or unsubscribe Project A data per policy.
4. Verify reconnects cannot use old tokens/roles.
5. Audit policy update timestamp vs. data stream stop timestamp.
6. Verify Project B remains usable if covered by another engagement.

**Lesson:** **An open connection must never preserve revoked authorization.**

## 39. Scenario F: Service Principal Subjected to Human Timeouts

**Context:** An invoice-processing workload runs non-interactively. Engineers reuse shared middleware applying a "15-minute no-click" idle timeout even to OAuth Client Credentials. Overnight jobs intermittently fail needing browser SSO.

**Root cause:** Confusing **machine-to-machine token lifetime** with **human interactive sessions**.

**Remediation:**

- Classify the subject as `WORKLOAD` with appropriate client authentication.
- Issue access tokens per policy and refresh/reissue via supported flows.
- Use managed identity/workload federation where applicable.
- Scope audience, permissions, and environment; never simulate mouse clicks.
- Maintain owner, auditing, rotation, and decommission lifecycle.
- Verify the service runs continuously with **valid permissions**, while expired tokens are rejected.

**Lesson:** **Do not use human login UX as a universal model for service accounts.**

## 40. Scenario G: Mobile Refresh Token Sustains Infinite "Session"

**Context:** A mobile app sets short access token TTLs, yet refresh tokens have no idle/absolute/revocation checks. The user logs out in the UI, while the refresh token stays stored and can still mint new tokens.

**Remediation:**

1. Define logout scope and refresh grant state.
2. Revoke the refresh token/grant or invalidate the session per product capabilities.
3. Protect tokens in secure storage.
4. Define mobile absolute/idle policies and meaningful interactions.
5. Evaluate refresh token rotation and reuse detection where supported.
6. Test that no new access tokens can be minted after logout/revocation.
7. Track how long already-issued access tokens remain accepted.

**Lesson:** **Short token expiry cannot compensate for unbounded renewal mechanisms.**

## 41. Scenario H: Browser Timer Expires Yet API Continues Allowing Access

**Context:** JavaScript hides the UI after 10 minutes; the session cookie keeps getting sent and APIs continue processing write requests because the backend never checks `lastActivityAt`.

**Problem:** Timeout exists solely in the frontend with no security enforcement.

**Remediation:**

- Move session validation into the backend/PEP.
- Check idle and absolute expiry before processing actions.
- Invalidate the session upon expiration.
- Test the API directly with the same cookie after timeout.
- Review cookie flags, CSRF, and session fixation controls.
- Never mark PASS solely because the login screen appeared.

**Lesson:** **Frontend countdowns are UX, not authorization boundaries.**

## 42. Scenario I: Timeout Causes Loss of Long Form Data

**Context:** An employee is drafting a long report. Absolute timeout triggers per policy when they hit Submit, losing their data; operations considers disabling timeouts org-wide.

**Appropriate solution:**

- Treat the session as genuinely expired and require reauthentication.
- Use draft autosave that **does not improperly extend the session**.
- Store draft data with proper access/retention controls, avoiding arbitrary secret storage.
- Warn before the absolute deadline.
- After reauthentication, recheck permissions before allowing submit.
- Never extend admin/production sessions org-wide because of one form.

**Lesson:** **Improving UX does not require disabling time controls across all privileges.**

## 43. Self-Check Questions

**Q1.** How does idle timeout differ from absolute timeout?

**Hint:** Idle measures from the last qualifying activity; absolute is a hard cap on session lifetime even during active use.

**Q2.** Should a 30-second polling API automatically extend a human user's session?

**Hint:** Not by default; polling does not prove a user is interacting.

**Q3.** The IdP SSO session is still valid while the app session timed out. What can happen?

**Hint:** The app may re-SSO silently; if fresh reauthentication is required, request/verify freshness per policy.

**Q4.** Is the ID Token `exp` the application's absolute timeout?

**Hint:** No. ID Token expiration and session lifetime are distinct concepts.

**Q5.** Why don't `HttpOnly`/`Secure` automatically create a session timeout?

**Hint:** Cookie flags protect how cookies are transmitted/accessed, not backend time/state validation.

**Q6.** Leaver at 17:00 yet a JWT expires at 17:50. Can we wait for `exp` if policy requires cutoff at 17:00?

**Hint:** No. Additional system-appropriate enforcement/revocation is needed.

**Q7.** PIM JIT role expired, target DB session still has admin. Is revocation complete?

**Hint:** No, if effective permissions can still be exercised against policy.

**Q8.** Should browser idle timeouts be applied to OAuth Client Credentials workloads?

**Hint:** Not using human models; use workload token/credential/identity lifecycle and authorization.

**Q9.** Why must the server check expiry before updating `lastActivityAt`?

**Hint:** To prevent requests arriving past expiry from resurrecting the session.

**Q10.** A WebSocket is open when resource permissions are removed. What must be examined?

**Hint:** Revalidation, subscription scope, close events, token expiry, and Mover/Leaver triggers.

**Q11.** Does logging out of one app automatically log out all other SSO apps?

**Hint:** No; it depends on SLO/logout integration and must be verified per scope.

**Q12.** An active employee switches projects; can the session continue?

**Hint:** Possibly per policy, but actions on the old project must be denied once authorization basis ends.

**Q13.** IAM session record shows REVOKED, yet the API still allows requests. Next step?

**Hint:** Inspect targets/sessions/tokens/caches and run readback/negative tests; do not close early.

**Q14.** Why can't "closed the browser" guarantee secure logout?

**Hint:** Browser session restore and server sessions/tokens may persist; server-side lifecycle is required.

## 44. Session Timeout Design Checklist

- [ ] **Scope:** Distinguished IdP, app, API, cookie, access token, refresh token, PAM, workload, and long-lived connections?
- [ ] **Idle:** Defined trusted eligible activity so polling/heartbeats cannot mis-extend?
- [ ] **Absolute:** Hard deadline present and never reset on cookie/token refresh?
- [ ] **Reauthentication:** Defined when freshness/step-up is required for sensitive actions?
- [ ] **Server enforcement:** Every protected action validates session/token and state on the backend?
- [ ] **Cookies:** `Secure`/`HttpOnly`/`SameSite`, scoping, and CSRF controls in place?
- [ ] **Session ID:** High entropy, rotated on auth/privilege transitions per policy?
- [ ] **Tokens:** Issuer, audience, expiry, scope, and client identity validated?
- [ ] **Refresh grants:** Appropriate expiration/revocation/rotation and logout testing?
- [ ] **SSO:** Local vs. IdP logout/SLO and authentication freshness clearly understood?
- [ ] **Clocks:** Server time, UTC/offset, skew checks, and exact boundaries enforced?
- [ ] **Concurrency:** Stale requests cannot resurrect sessions; revocations are atomic?
- [ ] **Multi-node:** Replication/cache consistency matches revocation requirements?
- [ ] **User experience:** Warnings, secure draft saving, reauth before submit on expiry?
- [ ] **Risk policy:** Timers tailored to resource, action, assurance, device, and privileged context?
- [ ] **PAM/PIM:** JIT TTL, broker sessions, and target permissions handled separately?
- [ ] **WebSocket/streaming:** Rechecked or closed when tokens/sessions/permissions change?
- [ ] **Joiner:** Accounts and sessions respect `effectiveAt`, roles, and identity mapping?
- [ ] **Mover:** Old permissions removed and sessions/tokens invalidated/re-evaluated per policy?
- [ ] **Leaver:** Never waits for idle/absolute TTL when immediate revocation is mandated?
- [ ] **Service accounts:** No human idle applied to M2M; clear credential lifecycle and owner?
- [ ] **SCIM:** `user.active=false` never treated as proof all sessions/tokens are dead?
- [ ] **RBAC/ABAC:** API checks current action/resource/tenant, not just login-time roles?
- [ ] **Revocation:** User/logout/security/JML events route to all necessary targets?
- [ ] **Readback:** Safe target permission checks/negative tests run after revocation?
- [ ] **Coverage:** Never claim 100% if local apps, JWTs, PATs, or DB sessions remain unchecked?
- [ ] **Audit:** Logs timeout, revocation, failed authorization, and policy version without leaking tokens?
- [ ] **Monitoring:** Measures residual access latency, stale caches, and post-expiry privileged sessions?
- [ ] **Testing:** Boundaries, background traffic, multi-tab, concurrency, multi-region, mobile, and JML?
- [ ] **Exceptions:** Unrevoked paths have owner, risk rating, compensating controls, and due date?
- [ ] **Change control:** Timeout config changes include rollout/rollback and impact checks?
- [ ] **Conclusion:** Sessions expire in context and **effective access** genuinely ends when policy demands?

## 45. Conclusion

**Session timeout is a control bounding how long a session may be used, not merely a browser logout timer.** To be security-effective, distinguish **idle timeout, absolute timeout, authentication freshness, cookie lifetime, access/refresh token lifetimes, and session revocation**. **IdP/SSO, applications, APIs, PAM/PIM, and workloads** may maintain distinct contexts; each layer must enforce its own policy.

Sound design requires **server-side enforcement, trusted activity, absolute bounds, token audience/expiry checks, resource-level authorization, race prevention, monitoring, and verification**. For sensitive privileges, combine **MFA/reauthentication, JIT, PAM session management, and credential handling** instead of arbitrarily extending timeouts.

Within the **Joiner–Mover–Leaver** lifecycle, timeouts **do not replace event-driven revocation**: joiners access permissions only at the right milestone, movers lose stale privileges, and leavers are blocked at the policy-mandated moment. **SCIM, RBAC/ABAC, IdP/SSO, and service account governance** must work together to eliminate **residual access**, including lingering tokens, stale sessions, and direct grants. **A session is safely terminated only when in-scope access paths are no longer accepted and that result is backed by verifiable evidence.**
