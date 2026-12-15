# Concurrent Sessions: Managing Multiple Simultaneous Sessions in the IAM Identity Lifecycle

> **Chapter: Session management.** A **concurrent session** is a situation in which one identity holds **multiple valid login or access sessions at the same time**, potentially across different browsers, devices, applications, networks, or administrative channels. Concurrent session management determines **how many sessions may exist, which types count, and which sessions must be blocked or terminated when thresholds are exceeded**, while ensuring those limits are **genuinely enforced** at the IdP, applications, and Resource Servers. In IAM identity lifecycle management, concurrent sessions connect directly to **Joiner–Mover–Leaver (JML)**, IdP/SSO, OIDC/SAML, SCIM, RBAC/ABAC/PBAC, PAM, service identities, auditing, and reducing residual access.

## Learning Objectives

After this lesson, you will be able to:

1. Define concurrent sessions and distinguish **IdP sessions, RP/application sessions, browser sessions, tokens, token families, devices, and network connections**.
2. Design policies covering **maximum session counts, counting scopes, eviction, privileged-session priority, trusted devices, idle/absolute timeouts, and token lifetimes**.
3. Explain why **blocking new logins at the IdP** does not automatically terminate all previously issued app sessions, tokens, and PAM sessions.
4. Implement **safe session creation, renewal, replacement, and termination** in distributed apps; handle races, timeouts, retries, caches, and multiple tabs.
5. Analyze risks including **session fixation, cookie theft, token replay, session hijacking, account sharing, impossible travel, and session sprawl**, without treating multiple sessions as inherently malicious.
6. Handle **JML, role transitions, suspensions, account revocations, lost devices, and privileged access/JIT** so old sessions cannot continue using out-of-policy permissions.
7. Apply separate evaluation models for **non-human identities, service accounts, workload tokens, and long-lived credentials** rather than forcing human User session caps onto them.
8. Build pseudocode, test matrices, monitoring, and **desired–observed–effective session access** evidence.

## 1. What Is a Concurrent Session?

Suppose employee Lan logs in to the work portal on an office laptop. Lan then opens the app on a mobile phone and logs in again on a tablet to handle work. All three places may hold **separate valid sessions or tokens**. That is an everyday example of **concurrent sessions**, not automatically abuse.

In another case, an administrator holds a PAM session modifying production alongside a session from an unfamiliar browser. If policy allows only **one active admin session** or requires administrators to use managed devices, the system must be able to **detect and enforce** those rules.

### Concepts That Must Not Be Equated

| Object | What It Represents | Is It a Concurrent Session? |
| --- | --- | --- |
| **IdP/SSO session** | A User's authentication session at the Identity Provider. | Yes, if policy counts IdP sessions. |
| **RP/application session** | A User's session within a specific application. | Yes, though distinct from the IdP session; one SSO login can spawn many RP sessions. |
| **Browser tab** | One browser UI tab. | **Not necessarily**; multiple tabs often share the same cookie and app session. |
| **Device** | Laptop, phone, kiosk, managed endpoint. | Not synonymous with a session; one device can hold multiple sessions and Users. |
| **Access token** | Authorization credential for a Resource Server per audience/scope/expiry. | Not synonymous with a session; one session can mint many access tokens. |
| **Refresh token/token family** | Mechanism to obtain fresh access tokens per policy. | Not strictly a login session, yet affects how many sessions can keep minting tokens. |
| **HTTP/TCP/WebSocket connection** | A transport or application connection. | Can belong to a session; do not count every connection as a login. |
| **PAM/JIT privileged session** | Elevated privilege session/window at a broker or target. | Yes, carrying a different risk profile from routine User sessions. |
| **Service-to-service credential** | Machine/workload token/key/certificate. | Needs dedicated workload policy; never measure via browser session counts. |

### Key Distinction: "Usable" Differs from "Active"

A session may be:

- **Active/usable:** token/session can currently be accepted when calling resources.
- **Idle:** no recent action yet unexpired, still usable.
- **Suspended/restricted:** retained in storage yet barred from policy-restricted actions.
- **Revoked/terminated:** should no longer be usable; requires verification at enforcement points.
- **Expired:** past lifetime; unusable if all parties enforce expiry properly.
- **Unknown:** system lacks data to decide, such as sessions on unintegrated apps.

A **concurrent** policy must specify whether it counts **usable sessions, `ACTIVE` registry records, or recently active sessions**. Those three sets can differ; a report stating "2 active sessions" does not prove only two effective access paths exist.

## 2. Structure of a Session and IDs to Distinguish

A session can be represented in an application store as a logical record:

~~~json
{
  "sessionId": "sess-8e4f",
  "subjectIdentityId": "IAM:ID-LAN-2041",
  "accountRef": "idp-a/sub-2041",
  "clientId": "finance-portal",
  "tenantId": "tenant-b",
  "deviceRef": "uem:tenant-b:device-882",
  "authTime": "2026-12-01T08:15:00+07:00",
  "createdAt": "2026-12-01T08:15:00+07:00",
  "lastActivityAt": "2026-12-01T08:40:00+07:00",
  "absoluteExpiresAt": "2026-12-01T20:15:00+07:00",
  "idleExpiresAt": "2026-12-01T09:10:00+07:00",
  "privilegeTier": "STANDARD",
  "state": "ACTIVE",
  "policyVersion": "session-standard-v4",
  "sessionEpoch": 12
}
~~~

This is an **illustrative internal schema**, not an OAuth, OIDC, SCIM, or IdP vendor standard. Session IDs and fields vary; never record secret cookies, raw refresh tokens, or private keys in logs or analytics tables.

### Dimensions Defining Session Scope

| Dimension | Question | Reason |
| --- | --- | --- |
| **Identity** | Which person or workload owns the session? | Count accurately per subject despite aliases/admin accounts. |
| **Account** | Which IdP/local account initiated it? | Login investigations and account governance. |
| **Client/RP** | Which application created the session? | A 2-session cap in Finance need not restrict HR portal. |
| **Tenant** | Which org/legal entity owns the session? | Avoid merging sessions across unrelated tenants. |
| **Device** | Which device and current trust state? | Can cap one session per device or block lost devices. |
| **Privilege tier** | Standard, sensitive, privileged? | Admin policies are normally tighter. |
| **Authentication assurance** | When was the latest MFA/step-up? | Sensitive privileges may demand fresh reauth. |
| **Token/session linkage** | Related token families, session handles, and RP sessions? | Revoke the right paths without locking everything indiscriminately. |
| **Lifecycle/policy version** | Which HR/IGA/IdP state backed the decision? | Block retries from issuing sessions after Mover/Leaver. |

### One Identity Can Hold Sessions Across Multiple Layers

~~~text
IAM identity: IAM:ID-LAN-2041
  IdP session: idp-sso-001 (Laptop)
    RP Finance session: finance-sess-77
    RP CRM session: crm-sess-34
    OAuth access token: token-A (aud=Finance API)
    OAuth access token: token-B (aud=CRM API)
  IdP session: idp-sso-002 (Phone)
    RP Finance session: finance-sess-81
  Privileged activation:
    PAM session: pam-operator-003
~~~

One IdP session can spawn multiple RP sessions; one RP session can mint multiple tokens. **Do not count every access token as a separate login session** or assume deleting one token kills every session.

## 3. Why Do We Need Concurrent Session Policies?

### Security Goals

1. **Curb session sprawl:** reduce the number of places an account stays usable when tokens/devices leak.
2. **Detect anomalous access:** fresh sessions from unfamiliar devices/locations, token replay, or shared accounts.
3. **Protect privileges:** prevent an admin from keeping unchecked parallel admin sessions or conflicting contexts.
4. **Targeted revocation:** allow Users to inspect and close specific sessions after losing a device.
5. **Enforce JML:** prevent old sessions from outliving HR status shifts or role removals.
6. **Control resources:** cap session consumption on costly apps when policy and capacity warrant.
7. **Satisfy organizational controls:** protect sensitive apps, kiosks/terminals, and production administration.

### UX and Continuity Goals

Forcing everyone to **hold at most one session system-wide** creates friction and even operational hazards:

- Users constantly switching between laptop and phone keep kicking out their other session.
- An SSO layer may break running apps even when business workflows require multi-device use.
- Apps lacking instant session revocation behave inconsistently.
- Service accounts shared across replicas fail if a mechanical `"max sessions = 1"` rule is applied.

**Tailor policies by risk, principal type, application, session type, and environment**, rather than treating a single-session cap as universal best practice.

## 4. Common Concurrent Session Policy Patterns

| Policy Pattern | Example | Benefit | Considerations |
| --- | --- | --- | --- |
| **Unlimited, monitored** | Allow multiple standard sessions with anomaly alerts. | Multi-device flexibility. | Requires strong token security and session inventory. |
| **Max N sessions per identity** | At most 3 usable web sessions in tenant B. | Bounds live session footprint. | Handling limit breaches and session/token counting rules. |
| **One session per client/app** | One admin session for ProductionConsole. | Strict on high-risk apps. | RP session must enforce independently of IdP. |
| **One session per device** | Device keeps one session per identity/client. | Avoids redundant duplicate sessions. | Multiple browser profiles can create separate sessions. |
| **Device-aware max N** | Allow laptop and phone; block unmanaged devices. | Distinguishes trusted devices. | Device identity must be verified, not self-asserted headers. |
| **Privilege-tier policy** | Standard 5, admin 1, break-glass per runbook. | Focuses friction on high risk. | Must re-evaluate tier when roles change. |
| **Risk-adaptive policy** | Gate sessions by risk, IP/device, step-up. | Reduces friction for normal Users. | Risk of false positives and stale risk signals. |
| **Named/kiosk session policy** | Short sessions; always log out on User switch. | Reduces leftover access on shared terminals. | Device must prevent session reuse and secret persistence. |
| **PAM-mediated exclusivity** | Only one operator session on a critical resource. | Audits and controls admin changes. | Does not auto-block direct SSH/cloud sessions outside PAM. |

### Counting Scope Must Be Explicit

A rule saying `"maxSessions=2"` lacks context. Specify clearly:

~~~yaml
policyId: FINANCE-CONCURRENT-SESSION-V4
subjectType: HUMAN
counterScope:
  identityNamespace: IAM
  tenant: tenant-b
  application: finance-portal
  privilegeTier: STANDARD
  sessionCategory: APP_INTERACTIVE
maxConcurrentUsableSessions: 2
onLimit: REJECT_NEW_SESSION
idleTimeoutMinutes: 30
absoluteTimeoutHours: 12
requiredDeviceTrust: MANAGED_FOR_SENSITIVE_ACTIONS
~~~

This is a **simulated schema**, not a standard IdP or SaaS config format. If a system counts cookie sessions only on a single node, report that exact scope rather than claiming cluster-wide enforcement.

### Why Should "Identity" Use a Stable Key?

Lan may hold both a standard account and an admin account, change email addresses, or hold accounts across issuers/tenants. For **per-person** policies, resolve to a **stable IAM identity**. Conversely, **per-application-account** policies deliberately count each account separately. Document the scope to avoid both **undercounting** and **locking out the wrong User**.

## 5. IdP Sessions, RP Sessions, and Tokens: Who Is Responsible?

An SSO environment typically has at least **three layers** affecting concurrent sessions:

1. **Identity Provider (IdP):** maintains authentication/SSO sessions and serves protocol logins.
2. **Relying Party/Service Provider (RP/SP):** maintains application sessions, cookies, or backend sessions after authentication succeeds.
3. **Resource Server/API:** validates access tokens and enforces endpoint permissions; may be independent of cookies/IdP sessions.

~~~mermaid
flowchart LR
    U["User + device"] --> I["IdP SSO session registry"]
    I --> F["Finance RP session"]
    I --> C["CRM RP session"]
    F --> A["Finance API"]
    C --> B["CRM API"]
    T["Access / refresh token family"] -.-> A
    T -.-> B
    P["IAM lifecycle + policy"] -.-> I
    P -.-> F
    P -.-> C
    P -.-> A
    P -.-> B
~~~

### Example Where Limiting at the IdP Is Not Enough

The IdP limits a User to at most two SSO sessions. The User logs into Finance RP, then the IdP terminates an older SSO session. **Finance RP may still hold an unexpired cookie** unless it handles back-channel logout or checks current session validity. Thus the accurate statement is **the IdP session terminated**, not **every application disconnected**.

### OAuth 2.0 and OIDC

- **OIDC** provides authentication and user/session info per profile; ID tokens are not by default the sole **session registry**.
- **OAuth 2.0 access tokens** authorize Resource Server calls per scope/audience/expiry; they do not equal login sessions.
- **Refresh tokens** let clients obtain fresh access tokens; revocation/rotation and token-family semantics depend on the Authorization Server.
- **RFC 7009** defines a token revocation endpoint, yet its impact on various token types and resources depends on implementation.
- **RFC 7662** defines token introspection so Resource Servers can query token status where supported; APIs are not required to introspect every JWT.
- OIDC logout supports **RP-Initiated, Front-Channel, Back-Channel, and Session Management**, with varying **adoption and termination reach**.

Never infer that `max concurrent OIDC sessions = 2` automatically revokes all access tokens across all APIs when a User opens a third session.

### SAML 2.0

SAML SPs typically establish a **local application session** upon consuming an assertion, optionally using `SessionIndex` for Single Logout depending on IdP/SP support. **SAML SLO is not guaranteed to succeed across every SP**; offline SPs, direct sessions, and non-SLO apps need separate handling.

### When an App Does Not Support Global Logout

If a SaaS app lacks session listing/revocation APIs or compatible back-channel logout, disclose the **control limitation** and rely on TTLs, narrowed scopes, account/role disablement, and monitoring/compensating controls. Never claim "global single-session policy enforced" when only the IdP enforces it.

## 6. Counting and Creating Sessions: Must Prevent Races

A concurrent session cap can be bypassed if two logins occur nearly simultaneously:

~~~text
Limit N = 2
Current active sessions = 1

Login A reads count = 1 -> allowed
Login B reads count = 1 -> allowed
Both create new sessions

Final usable sessions = 3 -> policy violated
~~~

This is a **check-then-act** race. Reading the count and inserting a session as two non-atomic steps is **insufficient**.

### Server-Side Principles

1. Authenticate and resolve the exact IAM identity/tenant/client/device before counting.
2. Compute a policy-aligned **counter key**, never trusting client-supplied values.
3. Clean up or exclude sessions **genuinely expired/revoked per authoritative sources**, not merely idle-looking records.
4. Use **transactions, per-key locks, optimistic concurrency/versioning, or atomic store operations** to reserve/create sessions.
5. When a session is committed yet the response fails, retries need **idempotency** to prevent duplicates.
6. When a session is replaced, update the registry/epoch and **notify/check at relevant RPs/Resource Servers**.
7. Ensure cluster nodes read/write consistently with published guarantees.
8. Test simultaneous logins, retries, failovers, and stale caches.

### Limitations of Local Counters

If an app runs three instances keeping session lists in local RAM, a limit of **N=2 per instance** allows six real sessions. Sticky sessions on load balancers do not solve global policy enforcement. A **shared session registry** or explicit distributed enforcement mechanism is needed.

## 7. On Exceeding the Limit: Reject, Replace, or Allow Exceptions?

| Policy | Behavior | Suitable Use Cases | Risks |
| --- | --- | --- | --- |
| **Reject new** | Keep existing sessions; reject new login. | Admin/high-risk sessions or protecting live work from eviction. | Users losing a device may lock themselves out without recovery/revocation flows. |
| **Replace oldest** | Terminate the earliest-created session, then admit the new one. | Standard multi-device UX when acceptable to the org. | An attacker logging in can kick out the legitimate user. |
| **Replace least recently used** | Terminate the least recently active session. | Minimizes disruption to active work. | Timestamps may be stale or skewed by background traffic. |
| **Let user select** | Display active sessions/devices and require choosing one to close. | Multi-device Users able to authenticate the choice. | Never trust client selection without authn/session binding. |
| **Step-up/reauth before replace** | Require strong verification before opening a new session or evicting an old one. | Sensitive apps at takeover risk. | Needs fallback when the MFA device is lost. |
| **Time-bound policy exception** | Permit exceeding N with proper authority and audit. | Special support/recovery cases. | Must never turn into a permanent bypass. |

### Replacing Oldest Session Example

~~~text
Before:
  S1 Laptop       ACTIVE, created 08:00
  S2 Phone        ACTIVE, created 08:30
Policy:
  MAX = 2; onLimit = REPLACE_OLDEST

At 09:00:
  New device S3 requests login.
  Atomic transaction marks S1 REVOKED.
  Transaction commits S3 ACTIVE.

Required:
  Request using S1 is denied by app/PEP when session state is checked.
  Token/session artifacts from S1 are revoked or bounded appropriately.
~~~

**Marking S1 `REVOKED` in the registry** is only part of the job; if the app or Resource Server still accepts the old cookie/access token, the policy is not fully enforced. State **revocation latency** or system bounds clearly.

### Do Not Let Untrusted New Logins Evict Live Sessions Immediately

A **replace-oldest** policy can enable **denial-of-service** if an attacker holding credentials repeatedly logs in to evict the legitimate user. For sensitive access, combine step-up, device trust, anomaly detection, notifications, and rate limiting before replacing sessions. Log devices/IPs/timestamps adequately for investigation without exposing secrets.

## 8. Session Lifecycle: Idle Timeout, Absolute Timeout, and Rolling Expiration

Concurrent session caps are meaningful only when **session expiration** is well defined. Failing to purge expired sessions from a registry locks Users out even with zero usable sessions left; purging too early undercounts.

| Term | Meaning | Common Mistake |
| --- | --- | --- |
| **Idle timeout** | Expires after a period lacking policy-counted activity. | Background polling accidentally keeps sessions from ever idling. |
| **Absolute timeout** | Hard maximum lifetime from creation/authn or policy milestone. | Sliding TTL makes sessions live forever. |
| **Sliding/rolling expiration** | Extends idle/session TTL on valid activity. | Extending without checking absolute expiry/risk/JML. |
| **Authentication freshness** | Elapsed time since sufficiently strong authentication. | User has a session yet lacks fresh reauthentication for admin. |
| **Access token lifetime** | When APIs stop accepting a specific token. | Treating token expiry as ending all RP sessions. |
| **Refresh token lifetime** | Window during which new tokens can be requested per policy. | Letting refresh tokens survive Leaver/account disablement. |
| **Privileged activation TTL** | Window JIT/PAM role remains active. | Ending role while admin session/credential retains rights. |

### Lifetime Calculation Example

~~~text
session.createdAt       = 08:00
lastActivityAt          = 08:20
idleTimeout             = 30 minutes
absoluteTimeout         = 8 hours

idleExpiresAt           = 08:50
absoluteExpiresAt       = 16:00

At 08:55:
  session expired by idle, even though absolute expiry is 16:00.
~~~

When a client sends subsequent requests, APIs must check **session state, idle/absolute expiry, and authorization policy**. Never rely solely on closing a browser tab or cookie disappearance to treat a server session as expired.

### Which Activities Update Idle?

Define clearly: does an intentional User API call, automated heartbeat, refresh token call, or WebSocket ping count as activity? Counting every background ping defeats idle timeout. Failing to record legitimate work logs active Users out. Design depends on risk and UX, yet must be consistent and tested.

## 9. Browser Tabs, Browser Profiles, and Cookie Sharing

Many systems miscount sessions by equating every tab with a session, or assuming one device equals one session.

### Common Scenarios

| Behavior | Likely Result | How Should It Count? |
| --- | --- | --- |
| Open Finance Portal in two tabs of same browser profile. | Both tabs share the same session cookie. | Normally **one** RP session if sharing the same session ID. |
| Open the app in two separate browser profiles. | Each profile has an independent cookie jar. | Can create **two** RP sessions. |
| Open an incognito window and log in again. | Separate cookie jar from regular window. | Likely a second session; govern per policy. |
| SSO from same device to Finance and CRM. | Both apps create distinct RP sessions. | Count per app or per defined cross-app policy. |
| Re-login after cookie loss while old server session unexpired. | Creates a new session while old session lingers. | Require cleanup/revocation flows; never assume missing cookie = expired server session. |
| Restore tabs/browser after crash. | Session cookie may stay valid. | Depends on server-side session and cookie lifetime, not just UI. |
| Same laptop used by two HR accounts. | Two separate identities and contexts. | Never merge User A and User B under a single device ID. |

### Session Cookies Must Be Protected

For web session cookies, apply:

- **`Secure`** flag to restrict transmission to suitably protected channels.
- **`HttpOnly`** flag to limit script reads of cookies; does not stop all XSS abuse.
- **`SameSite`** matching app flows and CSRF defenses, without treating `SameSite` as complete CSRF protection.
- Tight **`Domain`/`Path`** and app-scoped cookies; avoid overly broad sharing.
- **High-entropy, unpredictable session IDs**, persisted safely server-side.
- **Rotate session IDs** after authentication, privilege elevation, and sensitive context shifts to prevent session fixation.
- Defend against CSRF and XSS at appropriate points; never expose tokens/session IDs in URLs, logs, or analytics.

**Never create a rule "max tabs = max sessions"** when tabs share one session handle. To limit devices, build an accurate device-aware model rather than guessing from tabs or IPs.

## 10. Token Lifecycles, Token Families, and Session Limits

One session can spawn many **access tokens** across audiences and times; refresh-token rotation emits sequential tokens. Thus a `"2 sessions"` policy should count appropriate **session handles or login grants**, not every minted access token.

### Illustrative Token Lifecycle

~~~text
Login S1:
    IdP session sid-1
    RP app session rp-1
    Refresh token family F1
    Access token A1 exp 09:00
    Access token A2 exp 09:10 (refreshed from F1)

Login S2:
    IdP session sid-2
    RP app session rp-2
    Refresh token family F2

Policy max concurrent RP sessions = 2:
    S1 and S2 => 2 sessions
    A1 and A2 do not automatically count as 2 separate sessions.
~~~

### When Replacing Session S1

1. Mark **RP session S1** revoked or increment the corresponding version/epoch.
2. Invalidate **refresh token family F1** per Authorization Server capabilities so no new tokens issue from that grant.
3. Evaluate and handle **access tokens A1, A2**: introspection/revocation/short TTL/central policy lookup or other supported mechanisms.
4. Send logout notifications to related RPs if an IdP-level session ended and compatible protocols exist.
5. Check whether WebSockets, background jobs, local sessions, or external tokens remain usable.
6. Record outcomes per location; never assume all targets revoked merely because one API succeeded.

### Refresh Token Reuse and Session Hijacking

An Authorization Server can support **refresh token rotation** and detect reuse of older tokens to mitigate token theft. Reuse signals may trigger family revocation or step-up per policy. However, do not equate **two valid concurrent refresh requests** (e.g., multiple tabs, network retries) with confirmed theft; clients should coordinate refreshes and servers need clear race/reuse semantics.

### Token Binding and Proof-of-Possession

In environments supporting token binding or proof-of-possession, copying a bearer token elsewhere is harder. Yet **if the bound device or process itself is compromised**, an attacker can still wield its permissions. Keep checking device posture, audience, scope, and resource authorization separately.

## 11. Session Inventory and "Logged-In Devices/Sessions" UI

A user-facing system may offer a **managed active-sessions list** to spot unfamiliar devices and close sessions proactively.

### Fields to Display

| Field | Purpose |
| --- | --- |
| App/channel type | Finance web, mobile, CRM, admin console. |
| Verified device or hint label | Distinguish laptop/phone without equating User-Agent with device proof. |
| Creation and last activity timestamps | Help Users recognize stale sessions, with freshness clarified. |
| Network region / login signal | Aid anomaly spotting, noting IP/location can be inaccurate. |
| Status | Active, expired, revoked, pending, unknown per system. |
| Authentication tier | Standard vs. privileged/step-up, revealing no secrets. |
| Current session marker | Prevent Users from accidentally logging out their active session unintentionally. |
| Termination action | Log out a specific session or all manageable sessions. |

### "Log Out of All Devices" Must Be Phrased Accurately

If the system can only revoke **IdP sessions**, the UI must not claim "logged out of all apps and API tokens" while RP sessions, PATs, or SAML SPs stay open. State scope accurately, e.g., **"ended sessions at your central account; some app sessions may stay active until expiry or separate handling"** when that matches implementation.

### Securing Session Management Endpoints

Session management APIs are themselves targets:

- A User may list/revoke only their own sessions unless explicitly holding helpdesk/security authority.
- Never trust client-supplied `sessionId` without verifying **ownership + tenant + current authn context**.
- Prevent **IDOR/BOLA**: never let one User inspect or delete another User's session IDs.
- Closing all sessions or privileged sessions may require **reauthentication/step-up**.
- Apply CSRF protection for web actions; handle revoking the caller's own active session cleanly.
- Never return refresh tokens, raw cookies, access tokens, or session secrets in listing APIs.
- Audit actor, targeted session family, scope, status, and actual outcome.

### Self-Service Recovery When a Device Is Lost

Someone losing a laptop may sign in from a trusted device to revoke the laptop session. If the sole MFA factor sat on the lost laptop, provide **secure proofed account recovery**. Never let max-N caps block safe recovery paths—yet never allow arbitrary MFA bypasses just to "free a slot."

## 12. Enforcing Concurrent Sessions in Distributed Systems

Multi-instance applications must align on **where session state lives, counting algorithms, and revocation outcomes**.

~~~mermaid
flowchart TD
    U["User login S3"] --> G["Auth gateway / app"]
    G --> I["Verify identity, lifecycle,<br/>device, client and policy"]
    I --> K["Determine counter scope key"]
    K --> T["Atomic reserve / session transaction"]
    T --> Q{"Max N reached?"}
    Q -->|No| C["Create ACTIVE session"]
    Q -->|Yes| P["Apply reject/replace policy"]
    P -->|Reject| D["DENY + recovery guidance"]
    P -->|Replace| E["Revoke chosen old session<br/>update epoch / token linkage"]
    E --> C
    C --> R["Commit session ID + TTL"]
    R --> A["Every app node/API checks<br/>session state or revocation contract"]
    A --> V["Audit and verify active sessions"]
~~~

### Session Store Options

| Architecture | Pros | Risks and Conditions |
| --- | --- | --- |
| **Central relational DB** | Transactions, unique constraints, optimistic locks. | Throughput/latency, multi-region behavior, and expiry cleanup. |
| **Distributed key-value store** | Fast access, TTLs, atomic scripts/transactions per product. | Replica lag, failover, consistency, key expiration races. |
| **Single-region authoritative session service** | Easy ordering and global counters within one region. | Single failure/latency domain; needs fallback plan. |
| **Eventual-consistent multi-region registry** | High availability and proximity to Users. | Can exceed N during simultaneous cross-region logins. |
| **Local in-memory session registry** | Simple for single-node apps. | Cannot enforce cluster-wide caps across multiple instances. |

Across multiple regions or partitions, explicitly decide whether to **prioritize strict concurrency caps or availability**. You cannot simultaneously guarantee "strict global max sessions" and "every region admits logins independently during partitions" without coordinated protocols.

### Counter Keys and Sensitive Data

~~~text
counterKey = (
    trustedIamIdentityId,
    tenantId,
    applicationId,
    sessionCategory,
    privilegeTier
)

Do NOT use:
    unverified email address,
    source IP alone,
    user-agent string,
    client-supplied device ID without proof
~~~

A per-human policy may sum sessions across linked accounts; a per-account policy will not. Scoping must be an **explicit design choice**, tested across admin aliases, tenant memberships, and identity migrations.

## 13. Pseudocode: Atomic Session Creation

The example below illustrates a **logical transaction**. Isolation levels, distributed locks, session keys, and TTLs vary by technology; never copy verbatim as production code.

~~~text
startInteractiveSession(loginResult, client, device):
    authn = validateLoginResult(loginResult)
    identity = resolveTrustedIamIdentity(authn.issuer, authn.subject)
    if authn invalid or identity unresolved:
        return DENY

    lifecycle = loadCurrentLifecycle(identity)
    policy = resolveSessionPolicy(identity, client, device, authn)
    if not lifecycle.eligible or not policy.requiredGuardsPass:
        return DENY

    scopeKey = calculateTrustedCounterScope(identity, client, policy)
    requestKey = deriveIdempotencyKeyForLoginAttempt(authn, client)

    with SERIALIZABLE_TRANSACTION_OR_EQUIVALENT(scopeKey):
        if existing = lookupCommittedLoginAttempt(requestKey):
            return existing.safeSessionOutcome

        sessions = loadCurrentSessions(scopeKey)
        sessions = filterTrulyUsableSessions(sessions, now)

        if sessions.count >= policy.maxSessions:
            if policy.onLimit == REJECT_NEW:
                auditLimitReached(identity, scopeKey, sessions.count)
                return DENY_LIMIT_WITH_RECOVERY

            if policy.onLimit == REPLACE:
                victim = chooseSessionUnderApprovedPolicy(sessions, policy)
                if victim not safelyReplaceable:
                    return DENY
                markRevokedAtomically(victim)
                bumpSessionEpochOrRevokeLinkedGrant(victim)

        newSession = createUnpredictableSessionHandle(
            identity, client, device, policy,
            absoluteExpiry = now + policy.absoluteTimeout
        )
        persistSessionAndAttempt(newSession, requestKey)
        commit()

    asynchronouslyPropagateRevocationWithTrackedOutcome(victim)
    return issueSessionCookieOrHandle(newSession)
~~~

### Easy Mistakes

1. **Never issue session cookies/refresh tokens before committing session creation**, unless compensation and inactive-token guards exist.
2. Under **reject new**, old sessions stay untouched, yet a valid recovery flow is essential if a device is lost.
3. Under **replace old**, registry updates may be atomic while **revoking at other RPs/Resource Servers** runs asynchronously; track propagation status and verify.
4. If a login response times out after commit, retries must return the **same outcome** or prevent duplicate sessions cleanly.
5. Never let a delayed logout callback for S1 accidentally kill the new S3 session by sharing an unversioned/non-session-ID cache key.
6. Define usable-session filtering explicitly, especially `REVOKE_PENDING`, stale session tokens, and expiration.

### API-Side Verification

~~~text
authorizeRequest(sessionHandle, resource, action):
    session = loadCurrentSessionState(sessionHandle)
    if session unresolved or session.state != ACTIVE:
        return DENY
    if session.isIdleExpired or session.isAbsoluteExpired:
        return DENY
    if session.epoch < currentIdentitySessionEpoch:
        return DENY

    subject = loadTrustedCurrentIdentityLifecycle(session.subject)
    if not subject.eligible:
        return DENY
    if not deviceAndRiskPolicySatisfied(session, resource):
        return DENY
    if not currentAuthorizationPolicyPermits(subject, action, resource):
        return DENY

    return PERMIT
~~~

This reflects a **server-side session state** model. For APIs accepting only self-contained JWTs without session lookup, immediate enforcement differs (TTLs, token introspection, denylists, session/version claims, or API-side revocation). Never pretend this pseudocode automatically covers all resource servers.

## 14. Session Security: Fixation, Hijacking, Replay, and Account Sharing

Concurrent session policies reduce certain risks yet **never replace authentication/token protection and authorization checks**.

### Session Fixation

An attacker tricks a victim into authenticating with a pre-known session ID. If the app fails to **rotate the session ID after login or privilege elevation**, the attacker uses that fixed ID. Merely setting **`maxSessions=1`** does not fix this.

### Session Hijacking / Cookie Theft

Cookies or tokens get stolen via malware, XSS, leaked logs, insecure storage, or lost devices. Attackers reuse the **victim's existing session**, so the registry's session count **does not increase**. A system reporting "User has exactly one session" can still be compromised.

### Token Replay

Copied bearer tokens remain usable within their validity window unless constrained, revoked, or flagged by anomaly detection. Systems must evaluate **audience, scope, expiry, binding, and context**; counting login records alone misses replay.

### Account Sharing

Multiple people sharing one account can generate sessions across devices. Yet legitimate Users also use multiple devices or VPNs shifting apparent locations. Concurrent usage from multiple places **does not by itself prove account sharing**. Prioritize **named identities, MFA, credential hygiene, and evidence-based investigation**.

### Session Race Abuse

Attackers repeatedly log in to:

- Evict the victim's legitimate session (under replace-oldest policies).
- Exhaust slots and lock out the User.
- Exploit concurrent logins to exceed caps where check-then-act is weak.
- Abuse an unrevoked old session after a new session activates.

Rate limiting, login risk scoring, step-up, session ID rotation, atomic creation, revocation, and per-action authorization mitigate these risks.

### "Impossible Travel" Is Not an Automatic Verdict

Two sessions for the same User from distant geographies within a short span may suggest compromise, yet VPNs, mobile carrier routing, proxies, and GeoIP errors also cause false positives. Treat it as a **combined risk signal**, not sole grounds to kill all accounts or lock production unprocedurally.

## 15. Concurrent Sessions in Joiner

For a **Joiner**, accounts may be pre-provisioned and enrolled in IdP/SSO prior to start date, yet business access must respect **`startAt`, roles, tenants, and activation policies**.

### Controls

- New hires pass proofing and bind to the exact HR identity without accidentally reusing stale emails/accounts.
- Sessions created during onboarding may access only an **onboarding preparation portal**, never automatically Finance or Production.
- Early device enrollment does not grant business access before `startAt`.
- Session registries must store **`identityId` and lifecycle `sourceVersion`**, not merely usernames.
- If a Joiner is cancelled or `startAt` postponed, **all sessions and tokens carrying business access** must be blocked per policy.
- Post-start sessions still require least-privilege authorization and compliant devices.

### Example

~~~text
HR startAt = 2026-12-01 09:00 +07:00
Identity prepared = 2026-11-28
Device enrolled = 2026-11-29
Onboarding portal session = ACTIVE on 2026-11-29

Permitted:
  onboarding checklist per limited policy

Not permitted before startAt:
  finance.export
  production.admin
~~~

**A valid onboarding session does not grant access to every resource.** Resource Servers must evaluate action and lifecycle per resource, never relying on `loggedIn=true` alone.

### Cancelled Joiner and Delayed Jobs

~~~text
v21 HR creates Joiner
v22 Portal session issued
v23 HR cancels onboarding
v24 Delayed token issuance job from v21 runs

Required:
  no new business session/token from stale v21 job;
  existing access restricted/revoked per current policy.
~~~

## 16. Concurrent Sessions in Mover

**Mover** changes roles, departments, managers, or tenants. A User may hold several sessions **issued with old privileges** while IAM provisions permissions for the new role.

### Example: Finance → Support

| Component | Before Mover | Desired After Mover | Risk |
| --- | --- | --- | --- |
| IAM desired roles | `FinanceExporter` | `SupportReader` | Old permissions no longer justified. |
| IdP Group | `FinanceExporters` | Group removed | Old tokens still hold Group claim. |
| Finance RP session | Active on laptop | Cannot `finance.export` | App fails to update role/cookie. |
| Finance RP session | Active on phone | Cannot `finance.export` | Each session has its own TTL. |
| Support RP session | None yet | Created with right scope | New role might open before old role closes. |
| PAM admin session | Opened under old role | Loses old role rights if policy forbids | Privileged sessions may survive outside Groups. |

### Mover Does Not Always Require Logging Out Every Session

If apps support **fresh per-request authorization lookups**, Users can keep sessions while losing unauthorized actions. Yet if permissions were **snapshotted into tokens/cookies/role caches**, **revoke, reauthenticate, refresh claims, or block actions** per system capabilities.

**The goal is removing invalid effective access**, not necessarily forcing Users to re-login to every app if runtime controls suffice.

### Toxic Combinations and Admin Sessions

Moving from vendor creation to payment release can trigger a **SoD conflict** if an older session keeps `VendorEditor` while a newer session holds `PaymentReleaser`. Must:

1. Compute new desired permissions.
2. Revoke or isolate old privileges prior to/simultaneously with granting new ones where overlap must be avoided.
3. Inspect **all RP sessions, tokens, and PAM activations** able to exercise old rights.
4. Revalidate authorization at APIs per transaction/resource, not just role assignment.
5. Track **verified revocation** and `PARTIAL_FAILURE` states.

## 17. Concurrent Sessions in Leaver

**Leaver** requires clearly distinguishing **disabling accounts**, **revoking credentials**, and **ending all effective access**.

### Coordinated Steps

1. HR/contract source emits authoritative Leaver with `identityId`, `effectiveAt`, and `sourceVersion`.
2. IAM updates eligibility; IdP blocks new sign-ins or account access per policy.
3. Revoke **IdP sessions**, refresh grants, and supported tokens/sessions.
4. Propagate logout/revocation to integrated RPs/SPs; record per-system outcomes.
5. SCIM/connectors/APIs revoke roles, Groups, and local account rights.
6. PAM/PIM terminates privileged activations/sessions, credential checkouts, and secret access per policy.
7. Audit independent PATs, SSH keys, VPN sessions, device certs, and service credentials usable by the departing user.
8. Verify effective authorization at sensitive resources within measurable **revocation boundaries**.
9. Prevent retries of stale jobs from recreating sessions or grants post-Leaver.
10. Document all unverified paths with owners, deadlines, and containment actions.

### Processing Diagram

~~~mermaid
flowchart TD
    L["Authoritative Leaver<br/>identityId + effectiveAt"] --> I["Mark subject ineligible<br/>and block new sessions"]
    I --> S["Revoke IdP SSO sessions<br/>and refresh grants"]
    S --> R["Propagate RP/SP logout<br/>where supported"]
    R --> A["Revoke app-local sessions,<br/>PATs, permissions, PAM"]
    A --> T["Check tokens/claims/devices<br/>at Resource Servers"]
    T --> Q{"Required access paths<br/>no longer usable?"}
    Q -->|Yes| V["VERIFIED + audit"]
    Q -->|No or unknown| F["PARTIAL_FAILURE<br/>owner, containment and retry"]
~~~

### Never Confuse "Account Disabled" with "All Sessions Gone"

~~~text
17:00 HR Leaver effective
17:01 IdP denies new authentication
17:02 Refresh token family revoked
17:03 Finance RP cookie remains active
17:04 Finance API accepts old access JWT until 17:30

If policy requires immediate denial:
  Leaver revocation is not yet VERIFIED.
~~~

In systems using **offline JWT validation** without instant status updates, never promise "immediate revocation across all APIs" unless real enforcement exists. Disclose and minimize latency based on risk.

### Preventing Session Resurrection

If SSO workers or refresh jobs maintain queues, a stale Joiner event arriving after Leaver can **re-mint tokens or mark sessions ACTIVE**. Every issuance task must verify the **latest lifecycle and session revocation epoch** before committing, with proper race handling.

## 18. Suspension, Rehire, Contractors, and Owner Changes

### Suspension

Depending on policy, accounts may stay preserved for evidence or return to work, yet sessions granting sensitive access may require **revocation or restriction** during suspension. Never equate suspension with Leaver across every domain, nor assume sessions stay fully usable.

### Rehire

When former employees return, historical identity links may be used after proofing, yet **sessions and tokens from prior contracts must never regain validity**. Issue fresh sessions/credentials under current roles and policies without relaxing guards just because the User used to be ACTIVE.

### Contractor/Vendor

Contractors may hold multiple devices or app sessions; caps must account for **sponsors, contract `endAt`, tenant/resource scopes, partner IdPs, and session propagation**. Once `endAt` takes effect, linked sessions lose permissions even if the partner IdP still considers the User ACTIVE.

### Owner Changes

When an application/resource owner Moves or Leaves, they lose authority to manage others' sessions or approve "extra session" exceptions. Update **authority**, not merely the logged-in User's Groups.

### Account Recovery

When a User suspects session compromise, recovery may require **revoking all in-scope sessions, resetting/binding authenticators, assessing devices, and issuing fresh credentials**. Old sessions should not auto-recover simply because a password reset finished; define design behavior explicitly.

## 19. Concurrent Sessions with Privileged Access, PAM/PIM, and Break-Glass

Privileged sessions carry far greater blast radius than standard sessions. Concurrency caps must weigh **activated permissions, access points, actions/resources, and auditability**, not merely login counts.

### Three Lifetimes to Watch

| Type | Example | Limitation Alone |
| --- | --- | --- |
| **PIM/PAM eligibility** | Lan is eligible to request `GlobalAdmin`. | Does not mean privilege is active; represents future activation ability. |
| **Privileged role activation** | `GlobalAdmin` active 15 minutes via JIT. | Already-open cloud/SSH sessions may outlive activation unless target blocks. |
| **Privileged session** | A PAM broker, RDP, SSH, console, or cloud API session. | Not all direct sessions go through PAM. |

### Illustrative Policy

~~~yaml
policyId: PROD-ADMIN-CONCURRENCY-V2
principalType: HUMAN
sessionCategory: PRIVILEGED_INTERACTIVE
scope: "production/tenant-b"
maxConcurrentSessions: 1
newLoginHandling: REJECT_NEW_UNLESS_EXISTING_REVOKED
authentication: "phishing-resistant MFA / step-up per policy"
activation: JIT_REQUIRED
absoluteTimeoutMinutes: 30
idleTimeoutMinutes: 10
independentApproval: RISK_DEPENDENT
sessionEvidence: REQUIRED_WHEN_SUPPORTED
~~~

This is a policy example, not a live PAM config file. For incidents requiring **multiple admins coordinating simultaneously**, do not enforce a rigid global one-session cap if it harms availability or breaks four-eyes controls. Count **one session per operator**, pair with SoD, and scope resources.

### One Person Holding Multiple Admin Accounts

One individual may hold a standard account and separate admin accounts; a "one privileged session per person" cap may need to **aggregate by IAM human identity** rather than admin username. Simultaneously, log **actual actor/account, resource, role, justification, and incident/request reference**.

### Break-Glass Follows Separate Policy

Emergency access activates when primary SSO/PAM fails. Never adopt **"IdP concurrency store unreachable → permit all emergency sessions."** Prepare break-glass paths beforehand with custody, scope, TTL, alerts, and post-incident audits; counting and monitoring can use an **independent channel**. Built-in emergency accounts often lack RP-style session revocation, so document limitations.

### Step-Up Upon Privilege Elevation

If a User holds standard sessions across multiple devices and elevates to admin on their laptop, evaluate **elevation scope**: does admin bind to **one specific session** or the entire account? For sensitive administration, prefer session-bound elevation where platforms support it; never let every old session inherit `GlobalAdmin` just because another session stepped up.

## 20. Machine Identities and Workloads: Concurrency Is Not Misuse

A backend app running **10 replicas** under one workload identity processes queues concurrently, each replica fetching short-lived tokens and opening connections. Imposing a web-style `"maxSessions=1"` breaks the application without delivering real security value.

### Distinguishing Non-Human Credentials

| Form | How Concurrency Works | Key Controls |
| --- | --- | --- |
| **Service account with password/API key** | Multiple connections share one credential; no browser login session. | Owner, secret rotation, scope, rate/abuse monitoring, expiry. |
| **Workload identity federation** | Each instance requests tokens per workload subject, trust, and audience. | Trust conditions, workload attestation, token TTL/audience, namespace. |
| **mTLS client certificate** | One certificate can establish multiple TLS connections. | Private key custody, PKI revocation, endpoint policy, instance identity. |
| **Kubernetes service account** | Multiple pods run under one identity; token issuance varies by platform. | Namespace, pod identity binding, RBAC, resource scope. |
| **Machine-to-machine OAuth client credentials** | Each token request can issue a fresh token for the client. | Client authn, audience, scope, token lifetime, rate limits. |
| **Long-running batch worker** | One job holds one or more connections for hours. | Workload health, token refresh, no standing admin, monitoring. |

### Never Confuse Token Counts with Workload Instance Counts

One workload instance may fetch access tokens for multiple audiences. Conversely, multiple instances may share one service identity. When capping concurrency, define the real target:

- **Max active jobs** or **max authenticated connections** for a service?
- **Max tokens issued per window** to curb issuance abuse?
- **Max parallel privileged operations** on a sensitive resource?
- **One unique identity per workload instance** when attribution is needed?

These are **different policies** and cannot be inferred from a web login counter.

### When a Workload Is Compromised

If a node authorized to request new tokens is compromised:

1. Identify workload identity, token issuer, trust conditions, audience, and affected host.
2. Restrict/revoke **trust or issuance paths** as needed, not just already-known tokens.
3. Address exposed credentials, active sessions, and resource entitlements.
4. Spin up clean instances/credentials in a trusted environment with least privilege.
5. Verify old tokens/connections fail per policy while legitimate workloads keep running.

A **service owner departing** does not mean the machine/service must halt. Transfer ownership, revoke the departing human's personal access, rotate shared secrets they knew, and review service grants.

## 21. Compromised/Lost Devices and Concurrent Sessions

When a laptop is lost or suspected compromised, the User may still have sessions on a phone or desktop. Policy must **revoke the affected paths accurately**, avoiding blindly locking every device when evidence is confined to one device.

### Example

~~~text
Human identity: IAM:ID-LAN-2041
Session S1: Laptop dev-882, FINANCE, ACTIVE
Session S2: Phone dev-311, FINANCE, ACTIVE
Session S3: Laptop dev-882, CRM, ACTIVE

Incident:
    dev-882 reported STOLEN

Desired:
    Block device trust dev-882
    Revoke/contain S1 and S3 and related credentials
    Evaluate risk to human identity and token exposure
    Retain S2 only if device/account still trusted under policy
~~~

### Device Binding Must Be Proven

Browser fields like `User-Agent`, `deviceName`, or custom headers **can be spoofed**. Relying on `deviceRef` in security decisions requires **verified device registration, cryptographic binding, posture attestation, or an equivalent trusted source**.

### When Sessions Cannot Be Mapped to a Device

Never guess device bindings from IP/UA alone. Depending on sensitivity:

- Require reauthentication/step-up on potentially affected sessions.
- Revoke entire session families/IdP sessions if credential compromise is evident.
- Block sensitive actions until device trust is re-verified.
- Explicitly log **`UNKNOWN_DEVICE_BINDING`** alongside containment actions.

### Remote Wipe Does Not Replace Session Revocation

Offline devices may not receive wipe commands promptly. Cookies/tokens may have been copied prior to wipe. Enforce protections at the **IdP, apps, token issuers, APIs, and PKI/PAM**, while tracking wipe status separately.

## 22. Session Policy in RBAC, ABAC/PBAC, and Runtime Authorization

**RBAC** governs which roles may create admin sessions. **ABAC/PBAC** incorporates identity, device, session, risk, time, and resource attributes. None of these replace verifying **effective permissions** at the API.

### Pseudo-Policy

~~~text
PERMIT finance.export WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.hasCurrentEntitlement("FinanceExporter")
    AND subject.tenantId == resource.tenantId
    AND session.state == ACTIVE
    AND session.isWithinIdleAndAbsoluteWindow
    AND session.epoch >= currentIdentityEpoch
    AND session.authnFreshness meets resource.requiredFreshness
    AND device.trust meets resource.requiredDeviceTrust
    AND subject.currentSoDConstraintsSatisfied(resource)
    AND resource.currentPolicyAllows(action)

ELSE: NO_PERMIT
~~~

This pseudocode is not XACML or a specific PBAC engine's syntax. **The Permit decision must be enforced by the PEP prior to side effects**, not merely checked in UI rendering or at login.

### When Roles Change Mid-Session

A session can remain valid while a **role is revoked**. If the system checks roles only at login, the User keeps old privileges. Architectural options:

1. Query current entitlements per request or on sensitive operations.
2. Use session/permission versions to stale-out tokens/sessions holding old claims.
3. Issue short-lived tokens and block refresh grants per policy.
4. Revoke/replace app sessions on Mover/Leaver, proactively log out, and verify.

**No single approach fits every app**; set **revocation latency targets** by risk and measure reality.

### PDP Failures and Fail-Open

If a PIP cannot read lifecycle or session state, a sensitive API must not **default to Permit merely because the User previously logged in**. Define valid fail-safe and degraded-mode contracts; low-risk/offline or emergency operations may have tailored policies, yet **must be pre-designed and approved**, never turning timeouts into blanket access.

## 23. Cross-Application Logout and Revocation: Capability Matrix

| Mechanism / Artifact | What It Typically Handles | What Must Not Be Assumed |
| --- | --- | --- |
| **Local RP logout** | Destroys cookie/server session in one app. | That all IdP SSO sessions ended. |
| **IdP logout** | Ends session at Identity Provider. | That every RP has working back-channel logout. |
| **OIDC RP-Initiated Logout** | RP asks OP to process logout per protocol capability. | That all access tokens or all RP sessions are revoked. |
| **OIDC Front-Channel Logout** | Notifies logout via user agent. | That browser loads all RPs and succeeds when offline. |
| **OIDC Back-Channel Logout** | OP sends logout token to compatible RPs. | That offline or failing RPs process it cleanly. |
| **OIDC Session Management** | Tracks session state changes at OP. | Replaces API revocation mechanisms. |
| **SAML Single Logout** | Attempts to close linked sessions at supporting IdP/SPs. | That all SPs, local accounts, or API tokens disconnect together. |
| **OAuth token revocation** | Requests revoking matching tokens/grants at Authorization Server. | That self-contained JWTs cached at Resource Servers fail immediately. |
| **SCIM `User active=false` or Group removal** | Updates account/membership status at target. | That cookies/sessions, PATs, or local roles auto-revoke. |
| **PAM session termination** | Ends brokered privileged session. | That direct SSH/cloud console sessions disconnect too. |
| **Device trust revocation** | Blocks via device trust sources where enforced. | That sessions on other devices or unbound tokens changed. |

### Imperfect Logout Propagation Chain

~~~mermaid
sequenceDiagram
    actor U as User / Security Operator
    participant OP as IdP / OP
    participant RP1 as Finance RP
    participant RP2 as CRM RP
    participant AS as Authorization Server
    participant API as Finance API
    U->>OP: Revoke selected/all IdP sessions
    OP->>OP: Mark IdP session revoked
    OP-->>RP1: Back-channel logout if configured
    RP1-->>OP: Ack
    OP--xRP2: Logout delivery fails / RP unavailable
    OP->>AS: Revoke applicable token grants
    AS-->>OP: Status of supported revocation
    U->>API: Call with previously issued access token
    API->>API: Evaluate expiry, revocation and current policy
    API-->>U: Permit/Deny based on actual enforcement
~~~

**Key point:** Track **delivery status and target verification** instead of equating "sent logout event" with "all sessions genuinely terminated."

### Varying Session Lifetimes Across Layers

An app session has a 12-hour absolute TTL, the IdP session 8 hours, and access tokens 15 minutes. Logging out of the IdP at hour 3 does not automatically stop the app session unless the RP checks SSO state. Account for **per-layer policies and propagation mechanisms**.

## 24. Distributed Failures and Concurrency Policy Consistency

### Key Failure Modes

| Incident | Risk | Handling / Testing |
| --- | --- | --- |
| Session store timeout at login | Skipping limit N and admitting new sessions. | Never silently bypass strict limits; use defined degraded mode or ask to retry. |
| Session store timeout at API authorize | API trusts stale session despite Leaver. | Apply risk-aligned hard guards/fail-safes. |
| Cross-region replica lag | Both regions see open slots and exceed N. | Define authority/atomicity per policy scope; detect and reconcile split-brain. |
| Network partition | Global active count unknown. | Publish availability/consistency trade-offs; never promise exact N if impossible. |
| Lost logout event | RP session stays active. | Retries/backoff, idempotency, dead-letter queues, target readback. |
| Duplicate logout callback | Deletes a newer session sharing the same key. | Session ID/generation, idempotent terminal state. |
| Clock skew | Nodes evaluate expiry inconsistently. | Trusted time, bounded skew, conservative policy on sensitive rights. |
| Delayed Redis/DB TTL cleanup | Expired sessions still occupy slots. | Check expiry in transactions rather than waiting for background purges. |
| Repeated browser refreshes | Duplicate login/grant records. | Per-attempt idempotency and session reuse per contract. |
| Concurrent token refresh across tabs | Refresh reuse detection blocks valid Users. | Client coordination and clear server semantics; evaluate replay per policy. |
| Concurrency cap drops from 5 to 2 | 4 sessions already active. | Define immediate vs. gradual revocation; notify and protect admins. |
| Resource Server lacks revocation lookup | Old JWTs stay valid. | TTL/compensating guards, verify window, disclose limitation. |
| Session registry full or attacked | Slow or bypassed login/authz. | Capacity planning, rate limits, bounded storage, fail-safes. |
| App offline during global logout | Misses logout signal. | Track missing ACKs, token/session TTLs, reconcile on recovery. |

### Revocation State Updates Must Be Monotonic

Once S1 is `REVOKED`, a stale heartbeat or late login callback **must never flip S1 back to `ACTIVE`** just because it arrived later. Use **session generation, monotonic revocation epochs, event ordering, and terminal states** per session.

~~~text
Session S1 stateVersion=42 REVOKED
Old event stateVersion=40 ACTIVE arrives late

Required:
    ignore/supersede old event
    do not resurrect S1
~~~

### Re-Logging In After Revocation

A system may allow creating a new session S3 after S1 was revoked and the User completes fresh authentication. Verify **S3 is permitted under current JML/policies**. Revoking one session does not forbid all future sessions; distinguish **permitted new logins** from **restoring revoked old sessions/tokens**.

## 25. Changing Session Cap Policies While Users Are Online

Suppose policy lowers N from 5 to 2 when an app is reclassified high-risk. Key decisions:

1. **Apply immediately or at next login?** Sensitive resources may need immediate action.
2. **Which sessions get evicted?** Oldest, least recently active, untrusted devices, or manual user choice.
3. **Are privileged sessions exempt from standard eviction?** Avoid unguarded admin lockouts and PAM races.
4. **Are already-issued tokens/sessions revoked?** If APIs lack support, state the residual window.
5. **Are Users notified?** Alerts should help spot strange sessions without leaking sensitive details.
6. **Ensure policy rollbacks never auto-restore revoked sessions.** Raising N back up must not resurrect S1.
7. **Does it affect service identities?** Never accidentally apply per-human caps to workload replicas.

### Reconciling When N Decreases

~~~text
Policy v4: max 5 sessions, usable = {S1,S2,S3,S4}
Policy v5: max 2 sessions, onChange = KEEP_MOST_RECENT_TRUSTED

Evaluation:
    pick at most 2 eligible sessions under policy v5
    mark others REVOKED with generation/version
    propagate logout/token handling
    verify actual usable count or report partial failure
~~~

Updating a number in a policy store does not **immediately reduce effective sessions**; run remediation and verify at targets.

## 26. Audit Trails for Concurrent Sessions

Session governance must prove **who opened a session, where, under which policy, which session closed, and until when permissions remained usable**—not merely log raw counts.

### Essential Fields

| Field | Purpose |
| --- | --- |
| **`eventType` and `correlationId`** | Links login, session creation, logout, revocation, and API checks. |
| **`identityId`/`accountRef`** | Identifies the real Human/Workload without email-alias confusion. |
| **Non-secret `sessionId` or reference** | Traces a session across systems. |
| **`clientId`, `tenantId`, `applicationId`** | Shows counting policy scope. |
| **`deviceRef` and trust source** | Investigates lost/non-compliant devices. |
| **`policyId`/version, `maxN`, `counterScope`** | Explains why a session was admitted, denied, or evicted. |
| **Auth method/assurance and `authTime`** | Distinguishes routine logins from privileged step-up. |
| **`createdAt`, `lastActivityAt`, idle/absolute `endAt`** | Verifies expiration and staleness. |
| **`stateVersion`, `sessionEpoch`** | Investigates races, late events, and blocks session resurrection. |
| **`replacedSessionRef`, `reasonCode`** | Shows which session was revoked on cap breach. |
| **JML `sourceVersion`/`effectiveAt`** | Explains Mover/Leaver effects on sessions. |
| **Revocation propagation/result** | Tracks how far IdP, RP, PAM, and API enforcement reached. |
| **`verifiedAt` and target evidence ref** | Proves effective permissions were addressed. |
| **`actor`/`authority`** | Separates self-logout, helpdesk revoke, and Security ops. |

### Sample Session Creation Event

~~~json
{
  "eventType": "IAM_CONCURRENT_SESSION_CREATED",
  "correlationId": "login-flow-711",
  "subjectIdentityId": "IAM:ID-LAN-2041",
  "sessionRef": "finance:sess-8e4f",
  "counterScope": "tenant-b/finance-portal/standard",
  "clientId": "finance-portal",
  "deviceRef": "uem:tenant-b:dev-882",
  "policyVersion": "session-standard-v4",
  "maxConcurrentSessions": 2,
  "observedUsableCountBefore": 1,
  "decision": "CREATE_SESSION",
  "createdAt": "2026-12-01T08:15:00+07:00",
  "absoluteExpiresAt": "2026-12-01T20:15:00+07:00",
  "sessionEpoch": 12
}
~~~

### Sample Revocation Event

~~~json
{
  "eventType": "IAM_SESSION_REVOKE_PROPAGATION",
  "correlationId": "security-revoke-405",
  "subjectIdentityId": "IAM:ID-LAN-2041",
  "targetSessionRef": "finance:sess-8e4f",
  "reason": "DEVICE_LOST",
  "registryState": "REVOKED",
  "registryVersion": 43,
  "targets": {
    "idpSession": "REVOKED",
    "financeRpSession": "REVOKED",
    "crmRpSession": "PENDING",
    "apiTokenEffective": "UNKNOWN"
  },
  "overallResult": "PARTIAL_FAILURE",
  "observedAt": "2026-12-01T09:20:00+07:00"
}
~~~

Both examples are **educational internal audit schemas**, not mandatory IdP/OIDC formats. **Never write raw session cookies, bearer access/refresh tokens, passwords, private keys, OTPs, or MFA recovery secrets into audits.**

### Privacy and Retention

Session telemetry can reveal IPs, device fingerprints, inferred locations, working hours, and personal patterns. Collect only what security/operations require, restrict viewer permissions, enforce retention caps, protect logs from tampering, and follow organizational policy.

## 27. Operational KPIs and Control Assurance

| KPI / Metric | Meaning | Interpretation Caveat |
| --- | --- | --- |
| **Concurrent usable sessions per identity/app** | Sessions considered usable within policy scope. | State sources and coverage; don't count cookies alone. |
| **Limit enforcement violations** | How often actual count exceeded N. | Missing RP sessions from the registry undercounts violations. |
| **Atomic admission conflict rate** | Contention during simultaneous logins. | Spikes may indicate client retries or attacks. |
| **Session creation/replacement failure rate** | Login UX and consistency. | Never raise success rates by bypassing guards. |
| **Logout propagation latency** | From revocation until RP/SP handles it. | Ack does not mean API tokens lost access. |
| **Effective revocation latency** | From revocation decision until actions are Denied. | Specify target resources and test methods. |
| **Stale sessions after Mover/Leaver** | Sessions retaining usable stale claims/roles. | Measures residual access risk. |
| **Orphan session count** | Sessions unlinked from valid owners/identities. | Bad identity mapping makes counts unreliable. |
| **Privileged session overlap time** | Intervals where 2+ admin sessions violate policy. | Include direct sessions outside PAM. |
| **Unknown device session rate** | Sessions lacking trustworthy device binding. | Browser UA alone is not valid binding. |
| **Unverified session revocations** | Sessions/tokens marked for revoke without confirmation. | Never report as Verified Closed. |
| **Token refresh reuse anomalies** | Suspicious refreshes / suspected replay. | Could be retries or racing tabs; investigate. |
| **Policy/version drift across nodes** | Instances running mismatched limits/guards. | Can enable concurrency bypasses. |
| **Session store availability and consistency** | Serviceability and policy strictness. | Disclose partition trade-offs honestly. |
| **User recovery success after lost device** | Users safely regaining legitimate access. | Avoid turning recovery into an auth bypass. |

### Distinguishing Completion from Verification

Suppose Security triggers logout for 100 sessions. The IdP reports 100 revoked, RP A receives 95 notifications, RP B receives 70, and the API has no visibility into self-contained JWTs. That means **100% of revocation commands succeeded at the IdP**, NOT **100% of access ended across all RPs/APIs**.

### Risk-Aligned SLOs

Low-sensitivity apps may tolerate letting old tokens expire naturally within an approved window; production admin resources may demand immediate termination or seconds-level cutoff. Tie **revocation latency** to **risk tiers, expected boundaries, and real verification**, rather than an unenforceable global target.

## 28. Concurrent Session Testing Matrix

Tests should use **authorized test identities, devices, and resources**, checking both allowed behaviors and denials. When testing session hijack/replay, use simulated tokens in controlled environments—never capture others' cookies.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| CS-01 | User has 1 valid session, cap N=2, logs in again. | Second session created; registry/PEP reflect exact count. |
| CS-02 | User has N sessions, `REJECT_NEW` policy. | New session rejected; valid old sessions keep working. |
| CS-03 | User has N sessions, `REPLACE_OLDEST` policy. | Oldest selected accurately, versioned revoke runs, new session active. |
| CS-04 | Two simultaneous logins compete for last slot. | Never exceeds N if strict global limit promised. |
| CS-05 | Three app nodes each keep local session stores. | Reveals inability to enforce global limits without shared registry. |
| CS-06 | Network partition between two regions. | Follows defined trade-off; never silently bypasses strict N. |
| CS-07 | Login commits then response times out; client retries. | Idempotency prevents duplicate sessions. |
| CS-08 | Session idle-expired yet not purged by cleanup job. | Does not occupy usable slot if policy treats as expired. |
| CS-09 | Absolute TTL reached despite continuous API calls. | Never extends past absolute expiry. |
| CS-10 | Continuous background heartbeats. | Does not defeat idle policy contrary to user-activity rules. |
| CS-11 | User opens 5 tabs sharing one cookie. | Does not count as 5 sessions if sharing one session ID. |
| CS-12 | Two browser profiles on the same laptop. | Handled per defined per-device/per-session scope, not UA guesses. |
| CS-13 | Two Human identities on a shared kiosk. | Isolated session ownership; User A logout leaves User B intact. |
| CS-14 | User tries revoking another User's session by `sessionId`. | API blocks IDOR/BOLA with zero side effects. |
| CS-15 | Session cookie swapped before authentication. | Server rotates ID to stop fixation. |
| CS-16 | Token replayed within same session handle. | Count cap alone is insufficient; binding/risk/policy enforced. |
| CS-17 | User holds linked admin and standard accounts. | Per-human policy correlates identities accurately. |
| CS-18 | Standard role elevates to privileged. | Elevation properly scoped and stepped-up; other sessions stay standard. |
| CS-19 | PAM broker closes session while direct SSH stays open. | Reports residual access / partial failure, not fake VERIFIED. |
| CS-20 | IdP session logged out while RP cookie stays active. | Gap detected; handled per RP integration and TTL. |
| CS-21 | OIDC back-channel logout fails because RP is offline. | Retried and tracked unverified; never assumes all RPs closed. |
| CS-22 | SAML SP lacks Single Logout support. | Limitation documented; local session handled separately. |
| CS-23 | Refresh token revoked while JWT access token unexpired. | Resource Server checked; never falsely claims token died. |
| CS-24 | Two tabs trigger refresh token rotation together. | Deterministic handling; no uncontrolled errors or false compromise flags. |
| CS-25 | Joiner holds onboarding session before `startAt`. | Business entitlements blocked prior to activation date. |
| CS-26 | Cancelled Joiner while stale login job retries. | No new business session created. |
| CS-27 | Mover from Finance to Support; Finance session still open. | `finance.export` blocked per current policy. |
| CS-28 | Mover creates toxic privilege overlap across admin sessions. | Old rights blocked/revoked or DSoD/guards enforced per policy. |
| CS-29 | Leaver holds multiple IdP/RP/PAM sessions. | Revoked/blocked per boundary with per-target readback. |
| CS-30 | Leaver blocked at IdP yet old JWT accepted offline. | Test flags residual access; not marked verified. |
| CS-31 | Suspension with policy exception. | Enforces restricted state rather than keeping full access by default. |
| CS-32 | Rehire returns with same identity and stale prior sessions. | Never resurrects old sessions/refresh grants. |
| CS-33 | Contractor `endAt` passed while partner IdP remains ACTIVE. | Resource session loses access per contract policy. |
| CS-34 | Laptop lost holding S1/S3 while phone holds trusted S2. | Device-linked sessions/tokens contained without blind mass wipe. |
| CS-35 | Client spoofs `deviceId` header for extra quota. | Untrusted self-asserted device context rejected. |
| CS-36 | Multi-replica workload requests tokens across audiences. | Never misapplies human web session limits. |
| CS-37 | Workload host compromised while federation keeps minting. | Trust/issuance paths and token scopes blocked per incident. |
| CS-38 | Cap N drops while stale event marks revoked S1 ACTIVE. | Version guard blocks resurrection. |
| CS-39 | Session registry/PIP fails during admin API call. | Fail-safe policy refuses to automatically Permit privileges. |
| CS-40 | Logout API returns success yet Resource Server commits action. | Test FAILS; PEP enforcement inadequate. |
| CS-41 | User logs out one chosen session of their own. | Only that session revokes; other sessions' secrets stay private. |
| CS-42 | User triggers logout-all while one RP is unreachable. | Reports pending/unverified clearly with retry/correlation. |
| CS-43 | Tenants A and B share an email belonging to distinct identities. | No cross-tenant counting/eviction unless policy dictates. |
| CS-44 | Attacker repeatedly logs in to evict legitimate sessions. | Rate/step-up/risk controls trigger with appropriate alerts. |
| CS-45 | Late logout callback for S1 collides with key of new S3. | Never deletes S3; distinguished by generation/session ID. |
| CS-46 | Session listing API returns raw refresh tokens. | Security test FAILS; return safe metadata only. |

### Given–When–Then

~~~gherkin
Feature: Concurrent session limits are consistent and lifecycle-aware

  Scenario: Simultaneous logins never bypass a strict limit
    Given User Lan has one active session under a maximum of two
    And two independent login attempts are authenticated at the same time
    When both attempts try to reserve the last session slot
    Then at most one new session becomes usable
    And the other attempt is rejected or handled by the configured replacement policy

  Scenario: A browser tab is not necessarily a new login session
    Given the browser uses one shared application session cookie
    When Lan opens the same application in three tabs
    Then the session registry does not count three distinct login sessions

  Scenario: A mover cannot use a stale role from another active session
    Given Lan had FinanceExporter before moving to Support
    And a Finance application session was created before the role change
    When Lan calls finance.export after the Mover effective time
    Then the Resource Server denies access according to current policy
    And stale grants or sessions are reconciled

  Scenario: Leaver prevents stale session creation jobs
    Given an old login flow was queued while Lan was ACTIVE
    And a trusted Leaver event became effective
    When the queued login job is retried
    Then no new usable session or refresh grant is created
    And the job is marked superseded by lifecycle state

  Scenario: Revoked IdP sessions do not imply all RP sessions are gone
    Given Finance and CRM have separate application sessions
    And one application does not receive the logout event
    When Security revokes the linked IdP session
    Then the workflow tracks partial logout propagation
    And no all-applications-verified claim is produced without evidence

  Scenario: A lost laptop loses device-bound sessions
    Given Lan has sessions from a laptop and a trusted phone
    And the laptop is confirmed lost
    When Security revokes that laptop's device trust
    Then relevant laptop sessions and credentials are contained
    And unrelated trusted sessions are handled according to risk policy

  Scenario: Repeated token issuance is not the same as distinct logins
    Given one authorized refresh token family belongs to one session
    When the client obtains two access tokens at different times
    Then the login session counter is not automatically incremented twice
~~~

### PASS Criteria Beyond Status Codes

- HTTP **403/401** passes only if **no unauthorized side effects** occurred.
- Marking a session `REVOKED` in the registry is not **effective denied** if old apps/tokens still pass boundaries.
- Test active counts across **simultaneous nodes/regions**, not just sequential happy paths.
- For admin sessions, verify **direct privileged paths** outside brokers and evidence sources.
- For logout-all, track **application/Resource Server coverage** and pending states.
- After Mover/Leaver, test **effective permissions**, not merely registry counts or IdP account flags.

## 29. Practice Scenarios

### Scenario A — Three Tabs Yet Policy Allows Two Sessions

**Context:** Lan is logged into Finance Portal on a laptop and opens two more tabs in the same browser profile. The concurrency monitor alerts "3 sessions, exceeding threshold 2" even though all three tabs share one session cookie.

**Question:** Where is the counting logic wrong?

**Hint:** The system is counting **tabs/page views** rather than **actual login sessions**. Track stable RP `sessionId` and browser profile semantics; opening a tab does not inherently create a new session.

### Scenario B — Third Login Evicts an Active Session

**Context:** Policy max N=2, `onLimit=REPLACE_OLDEST`. An attacker learns Minh's password and logs in repeatedly, forcing Minh's live sessions closed.

**Question:** Why is "replace oldest" risky here?

**Hint:** It enables **session denial-of-service** and masks takeovers. Sensitive apps should combine MFA/step-up, device trust, login risk/rate limiting, alerts, and proper session controls.

### Scenario C — IdP Keeps Two Sessions Yet Finance Still Logs In

**Context:** The IdP closes an old SSO session when a User hits the cap, yet Finance Portal keeps its local cookie session and lacks back-channel logout support.

**Question:** Can we report "the entire system enforces max two sessions"?

**Hint:** No. Enforcement was proved only at the **IdP**, not at Finance RP. Address logout propagation, session lookups, or cookie/TTL bounds, and report scope accurately.

### Scenario D — Two Concurrent Logins Exceed N

**Context:** A User holds N-1 sessions. Two logins hit different nodes concurrently; both read the old count and create sessions, yielding N+1.

**Question:** Which mechanism is missing?

**Hint:** Missing **atomic reservation/transactions/conditional versions** on the counter scope. Test under concurrency and distribution, not just sequentially on one node.

### Scenario E — Mover With Session Carrying Old Role

**Context:** Lan transfers from Finance to Support. The `FinanceExporter` group is removed at the IdP, yet the Finance API accepts an unexpired JWT carrying scope `report.export`.

**Question:** How do we shrink the stale-access window?

**Hint:** Depending on system support, use revocation/introspection, per-request policy/entitlement lookups, entitlement versioning, short token TTLs, and active session invalidation; measure **effective revocation latency**, not just group removal.

### Scenario F — Leaver Holds a PAT Independent of SSO

**Context:** An employee leaves; IdP and SSO sessions are revoked. Yet a developer-portal PAT still calls APIs.

**Question:** Which requirement failed?

**Hint:** Offboarding missed **out-of-band credentials outside SSO**. Inventory PATs, API keys, and app-local roles, and verify at Resource Servers. "0 IdP sessions" does not mean "0 effective access."

### Scenario G — Laptop Lost While Phone Stays Trusted

**Context:** Minh holds Finance sessions on a laptop and a phone. The laptop is lost, with compromise indicators limited to the laptop.

**Question:** Must every session of Minh be terminated?

**Hint:** Depends on evidence/credential scope. At minimum revoke/contain **device-linked sessions and tokens**, assess account compromise, and protect recovery; the phone session may remain if policy and device trust hold.

### Scenario H — Mobile App Refreshes Tokens Continuously

**Context:** A mobile session fetches new access tokens several times a day. The system counts every new token as a "concurrent session" and locks the User out.

**Question:** Why is that wrong?

**Hint:** Access-token issuance does not create a new login session. Count **login grants, RP sessions, or token families** per policy, not every access token.

### Scenario I — Admin Rights Activated Yet Another Session Gains Admin Too

**Context:** Lan holds normal sessions on phone and laptop, then steps up to activate `ProductionAdmin` on the laptop. The phone session inadvertently gains admin access because the system checks only a User-wide admin flag.

**Question:** How should privilege be scoped?

**Hint:** Where supported, bind JIT/step-up to the **verified privileged session**, resource scope, and TTL rather than a user-wide global flag. Verify non-participating sessions gain zero admin rights.

### Scenario J — PAM Closes While SSH Session Stays Open

**Context:** Security kills a PAM broker session, yet a direct SSH session into a production host remains live.

**Question:** Is the revocation fully enforced?

**Hint:** No, if policy requires ending all admin access. Check direct/broker paths, target credentials/sessions, and effective permissions, marking `PARTIAL_FAILURE` for unhandled paths.

### Scenario K — SSO Logout When CRM Is Offline

**Context:** A User triggers "Log out everywhere." OIDC logout to CRM RP fails because the service is offline.

**Question:** What should UI and audits report?

**Hint:** Confirm what finished at IdP and reachable RPs, mark CRM **pending/unverified**, and track retries/TTLs; never promise all apps logged out without evidence.

### Scenario L — Multi-Replica Workload With Single-Session Cap

**Context:** A service runs 20 replicas, each using workload federation to mint access tokens. Security applies `maxSessions=1` designed for browser Users.

**Question:** What is the design flaw?

**Hint:** Conflating **Human interactive sessions** with **workload token issuance/connections**. Bound by audience, trust, resource actions, job/instance counts, or dedicated rate limits without breaking legitimate services.

### Scenario M — Token Reuse From Two Concurrent Tabs

**Context:** Two tabs of the same client call refresh nearly simultaneously. The server triggers refresh-token rotation reuse detection and revokes the token family.

**Question:** Can we conclude token theft with certainty?

**Hint:** No. It could be a benign race or replay. Coordinate client refreshes, enforce safe server semantics, and examine telemetry/binding before declaring compromise.

### Scenario N — Rehire Resurrects Old Session

**Context:** An employee left last month; their IdP account is re-enabled on rehire. Due to a bug, an old refresh token family resumes issuing tokens.

**Question:** Why is this dangerous?

**Hint:** It revives credentials tied to a **prior employment lifecycle** without fresh approvals, proofing, and new roles. Enforce session generations/epochs and fresh credential issuance.

### Scenario O — Client Spoofs Device via Header

**Context:** An app allocates a quota of "two sessions per device" based on a client-sent `deviceId` header. An attacker changes `deviceId` on every login to open unlimited sessions.

**Question:** What is the fix?

**Hint:** Never trust self-asserted client device identifiers. Use verified device registrations/bindings when enforcing per-device caps, backed by atomic identity/client counters.

## 30. Common Implementation Mistakes

1. **Counting browser tabs as sessions.** One session cookie serves many tabs.
2. **Counting every access-token issuance as a login.** One token family mints many tokens.
3. **Using IP or User-Agent as a stable device identity.** Easily broken by NAT/VPN/proxies or spoofing.
4. **Using email to merge sessions across tenants.** Emails change or collide; correlate identities by policy.
5. **Enforcing N only in single-node memory.** Multi-node clusters exceed the global limit.
6. **Non-atomic check-count-then-insert.** Simultaneous logins create N+1 sessions.
7. **Skipping login retry/idempotency handling.** Response timeouts create duplicate sessions.
8. **Failing open when the session registry errors.** Privileged APIs bypass revocation.
9. **Evicting old sessions without revoking downstream tokens/sessions.** Registry looks clean while APIs keep Permitting.
10. **Logging out only the IdP and assuming all RPs/APIs logged out.** Local sessions and self-contained tokens remain valid.
11. **Removing SCIM Groups and assuming app sessions lost access.** SCIM does not standardize session/logout handling.
12. **Allowing infinite sliding TTLs.** Violates absolute timeouts and reauthentication.
13. **Counting background heartbeats as human activity unconditionally.** Defeats idle timeout.
14. **Not rotating session IDs after login or privilege elevation.** Increases fixation exposure.
15. **Exposing raw session tokens in session-list APIs.** Creates hijacking vectors.
16. **Omitting ownership checks in session revocation APIs.** Introduces IDOR/BOLA and session disruption.
17. **Applying Human admin caps to workload replicas.** Breaks services or encourages unsafe workarounds.
18. **Watching only new logins while ignoring token replay on existing sessions.** Session counts stay flat while hijacked.
19. **Ignoring concurrent sessions during Mover.** Old roles stay inside RP cookies or JWTs.
20. **Only disabling the account on Leaver.** PATs, PAM sessions, app-local cookies, and refresh grants stay alive.
21. **Letting rehires restore old sessions/tokens.** Decouples credentials from the new lifecycle.
22. **Automatically evicting old sessions from unrecognized devices.** Enables DoS against legitimate Users.
23. **Deleting sessions using mismatched aliases.** Locks out wrong people or misses admin accounts.
24. **Letting late logout callbacks mutate fresh state.** Can delete S3 or resurrect S1.
25. **Reporting "all sessions revoked" from one HTTP 200/204.** Lacks readback and effective verification.
26. **Failing to distinguish UNKNOWN from REVOKED.** Produces falsely clean dashboards.
27. **Omitting policy versions from audits.** Cannot explain why N=2 applied at a given time.
28. **Providing no MFA/device-loss recovery path.** Turns max-N caps into unsafe lockouts.

## 31. Self-Check Questions

**1. What is a concurrent session?**

Multiple access or authentication sessions valid simultaneously within a **defined scope** (identity, application, tenant, session category, etc.). Multiple tabs do not automatically equal multiple sessions.

**2. How many RP sessions can one IdP session create?**

It can create multiple sessions across different apps depending on SSO flows and RP design; there is no mandatory one-to-one rule.

**3. Should every new access token count as a separate session?**

Not by default. One session/refresh-token family can mint many access tokens; count according to the policy's defined model.

**4. Why doesn't `maxSessions=1` automatically prevent session hijacking?**

An attacker can reuse **the existing session's cookie/token** without increasing the session count.

**5. Are two tabs sharing the same cookie two concurrent sessions?**

Normally no, when they share the exact same server session ID. If each tab opens its own app-managed token/session, inspect the real model.

**6. Why are transactions/atomic reservations required during session creation?**

To stop two simultaneous logins from both seeing a free slot, creating sessions, and exceeding cap N.

**7. How do `REJECT_NEW` and `REPLACE_OLDEST` differ?**

`REJECT_NEW` preserves old sessions and blocks the new one; `REPLACE_OLDEST` revokes the selected older session before admitting the new one per policy. Weigh DoS risks and token revocation.

**8. How does idle timeout differ from absolute timeout?**

Idle bounds periods without qualifying activity; absolute is a hard maximum cap independent of activity per policy.

**9. Should background heartbeats always extend idle sessions?**

No. Define qualifying activity carefully so you neither nullify idle timeout nor log active Users out unfairly.

**10. If IdP logout succeeds, do RP sessions vanish automatically?**

Not by default. RPs require logout propagation, status checks, or session TTLs; not every RP or SAML SP supports full SLO.

**11. Does SCIM `active=false` guarantee all app cookies/PATs lose access?**

No. Target apps must enforce it, revoke local sessions/credentials, and undergo effective-access verification.

**12. On Mover, is logging out every session always mandatory?**

No, if runtime authorization updates promptly and blocks old privileges. With stale token/role caches, reauthentication, session revocation, or fresh lookups may be needed.

**13. A Leaver holds two sessions and a PAT; is "zero IdP sessions" enough?**

No. PATs and app-local tokens/sessions still need inventory and policy handling.

**14. When a laptop is lost, must all other User devices always be locked?**

Not necessarily. Scope by evidence; broad credential compromise may warrant revoke-all, while device-specific incidents can target that device's paths.

**15. Why do privileged sessions need stricter policies than standard sessions?**

Higher blast radius and SoD/production-change risks; require step-up, JIT, scoping, TTLs, PAM monitoring, and checking direct access paths.

**16. Does `MaxSessions=1` fit a service running 20 replicas?**

Not by default. Workload token/connection concurrency has different semantics from Human login sessions; bound by workload trust, scope, audience, and operational goals.

**17. May a duplicate logout callback delete a User's newer session?**

No. Use session IDs/generations and idempotent terminal states so stale callbacks never touch new sessions.

**18. If the session registry fails, may N enforcement be skipped for admin APIs?**

Not automatically. Follow pre-approved fail-safe/degraded modes; store timeouts never authorize admin actions.

**19. Why do registry session counts differ from effective access?**

Because RP cookies, offline JWTs, direct PAM sessions, PATs, and resource policies can keep allowing actions even after registry revocation.

**20. What must a "Verified logout" decision prove?**

Within the defined verification scope, required sessions/tokens/paths were blocked at enforcement points; unchecked paths stay marked pending/unknown rather than Verified.

## 32. Operations and Design Checklist

Use this checklist when selecting or testing concurrent session controls for an IAM/SSO application. Mark each item pass/fail/not applicable with justification.

| Item | Verification Question |
| --- | --- |
| **Quota scope** | Are counters scoped by identity, account, tenant, app, device, or privilege tier? |
| **Session definition** | Which of RP sessions, IdP sessions, PAM sessions, or token grants are counted? |
| **Limit and UX** | What is max N and why, and how are limit breaches handled? |
| **Concurrency atomicity** | Can simultaneous logins across nodes/regions exceed N? |
| **Idempotency** | Do timeout retries generate duplicate sessions? |
| **Timeout policy** | Are idle, absolute, and authentication freshness separated? |
| **Cookie/session security** | `Secure`/`HttpOnly`/`SameSite`, ID rotation, CSRF/XSS guards? |
| **Token handling** | Refresh token families, access token TTLs, revocation/introspection/binding? |
| **SSO propagation** | Are IdP/RP/SAML/OIDC logout capabilities verified per app? |
| **Authorization runtime** | Do APIs check JML, roles, resources, tenants, and session state as needed? |
| **JML guards** | Are Joiner pre-start, Mover role removal, Leaver/revoke, and rehire handled accurately? |
| **PAM/privileged** | JIT, direct SSH/cloud sessions, SoD, and session monitoring? |
| **Device trust** | Can device loss revoke/contain sessions mapped to verified identities? |
| **Workload policy** | Do service identities have separate designs rather than unsuitable browser quotas? |
| **Recovery** | Do Users losing a device/MFA have safe self-service/helpdesk proofed recovery? |
| **Audit and privacy** | Are session ref/actor/correlation/version captured without leaking secrets, with retention? |
| **Revocation verification** | Are denials verified and partial failures/latencies logged? |
| **Incident resilience** | Are fail-safe contracts clear on store/PDP/IdP timeouts and network partitions? |
| **Policy rollout** | Do changes to N/roles/tenants include migration, versioning, and race tests? |

### Example Acceptance Criteria

~~~text
Policy: max 2 Finance interactive sessions per IAM identity in tenant B

ACCEPT if:
  1) Two simultaneous logins at N-1 never create 3 usable sessions.
  2) New session at N follows configured reject/replace behavior.
  3) RP session and IdP session scopes are named correctly.
  4) Mover removes effective finance.export from all old sessions.
  5) Leaver blocks new sessions and required API actions.
  6) Lost-device revoke is targeted and verified in affected RPs.
  7) Logout errors produce PENDING/PARTIAL_FAILURE, not VERIFIED.
  8) No sensitive session secret appears in audit or listing APIs.
  9) Workload access is assessed under a different approved policy.
~~~

**Completing this lesson does not mean a specific IAM product has been tested.** These criteria serve only as design and verification guidance during implementation.

## Key Takeaways

- **Concurrent sessions** refer to **multiple simultaneously usable sessions** within a clear policy scope; **browser tabs, devices, IdP sessions, RP sessions, access tokens, and refresh token families are distinct entities**.
- Define **counter scopes, max N, reject/replace rules, idle/absolute timeouts, authentication freshness, and privilege tiers**. Never force "one session for all" mechanically across Human Users and workloads.
- In multi-node apps, **atomic admission, idempotency, session IDs/generations, shared authoritative state, and stale-event guards** prevent breaching caps or resurrecting revoked sessions.
- **IdP logout does not guarantee all RPs/SPs/APIs logged out**; OIDC/SAML logout, SCIM, OAuth token revocation, and PAM termination each carry **separate scopes and limits**. Verify whether **sessions/tokens remain accepted by Resource Servers**.
- **Joiners** must not access business rights early; **Movers** must clear stale roles/claims across living sessions; **Leavers** must block new issuance and revoke live paths; **rehires, contractors, and lost devices** need policies anchored to authoritative state.
- **Privileged/JIT sessions** demand strong protections, SoD, scoping, and lifetimes; **machine/service identities** need bounds by workload, audience, credentials/trust, never treating every access token or connection like a browser session.
- **Desired–observed–effective session access, concurrency testing, readback, revocation latency, secret-free audits, and honest `PARTIAL_FAILURE`/`UNKNOWN` reporting** form the foundation for reducing residual access across the IAM identity lifecycle.
