# Concurrent Sessions — Managing Multiple Simultaneous Login Sessions

> **Chapter:** Session  
> **Topic:** Concurrent session

**Concurrent sessions** occur when a single identity holds multiple valid login sessions simultaneously—for example, a user opening a learning platform on a laptop, phone, and tablet. This is legitimate behavior in many products. However, each session is an independent access path to resources; if one session is stolen, left open on a shared device, or not revoked after credentials change, an attacker can continue accessing the account even after the user logs in again elsewhere.

Managing concurrent sessions means defining **how many sessions an account may hold, which sessions continue, which are replaced or revoked, and how those decisions take effect consistently when multiple requests happen concurrently**. Policies may allow unlimited sessions, cap the count, allow only a single session, or apply distinct rules by device and privilege level.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting credentials, MFA, passkeys, tokens, identity federation, and account recovery with the session lifecycle. Learners must distinguish multiple legitimate sessions from reusing a session token, understand race conditions during login/refresh/logout, and design reliable session revocation.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain concurrent sessions and distinguish them from multiple tabs or concurrent requests within the same session.
2. Choose policies allowing multiple sessions, capping session counts, enforcing a single session, or limiting by device/client.
3. Model a session registry and states: active, expired, revoked, and replaced.
4. Design atomic session creation and quota enforcement to prevent race conditions during simultaneous logins.
5. Manage access tokens, refresh tokens, cookies, logout, and session revocation across multiple devices.
6. Identify session fixation, session hijacking, refresh-token reuse, stale sessions, and shared-device risks.
7. Build interfaces to view/revoke sessions, audit events, and a test plan for concurrency scenarios.

## 2. What Is a Session and What Do Concurrent Sessions Mean?

After a verifier confirms credentials and authentication policy passes, the system can create an **authenticated session**. A session represents established access state for a principal over a given duration and scope. It is typically bound to a session ID or token sent by the client in subsequent requests.

A user may have:

- A session on a laptop browser;
- A session on a mobile app;
- A session on a home computer browser;
- A session on a shared lab computer;
- A separate administrative session with higher assurance.

These are concurrent sessions if the server manages them as separate sessions. By contrast, opening ten tabs in the same browser profile usually sends the same cookie and belongs to the same session; never assume each tab is an independent session.

### 2.1. Distinguishing Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Session** | Maintained authenticated/authorized access state | Browser session cookie |
| **Concurrent sessions** | Multiple valid sessions for the same principal | Laptop and phone logged in simultaneously |
| **Concurrent requests** | Multiple requests running concurrently within one session | Two tabs loading the course list simultaneously |
| **Multiple tabs** | Multiple tabs potentially sharing the same cookie/session | Grades tab and schedule tab |
| **Session reuse** | Reusing the same session credential | Browser sending the same cookie across requests |
| **Session hijacking** | Attacker obtaining and using another person's session credential | Stolen cookie |
| **Refresh-token family** | Sequence of consecutive refresh tokens in a rotation chain | Old token replaced by a new token |

A concurrent session policy must define the counting unit: per user, per tenant, per application/client, per device, or per session type. Without a clear definition, limits may block legitimate users or fail to stop risky sessions.

## 3. Why Manage Multiple Sessions?

Multiple sessions provide flexible UX, but also increase the number of credentials capable of accessing an account.

### 3.1. Benefits

- Users continue working across multiple devices;
- Mobile apps can stay signed in while browsers maintain separate sessions;
- Users do not have to re-login constantly when switching devices;
- Organizations can separate regular sessions from administrative sessions;
- Supports operations, kiosks, and integrated apps per policy.

### 3.2. Risks

- A stolen session can persist after the user changes their password;
- Public computers or old devices still retain login cookies;
- An attacker creates a new session and retains access alongside the real user;
- Non-atomic session caps allow limits to be exceeded;
- Client-only cookie deletion during logout leaves the server accepting the session;
- Concurrent refresh token usage triggers rotation errors or false-positive reuse;
- Old sessions continue carrying revoked roles or tenant memberships;
- Users are unaware that an unfamiliar device is logged in.

Managing concurrent sessions requires balancing **security, availability, and UX**. Forcing a single session may fit privileged accounts or kiosks, yet can cause friction and create DoS opportunities if an attacker repeatedly logs in to kick out the legitimate user.

## 4. Lifecycle Model of a Session

A session should have its own identifier, principal, timestamps, deadlines, status, and enough authentication context to enforce policy.

~~~mermaid
stateDiagram-v2
    [*] --> Created: Authentication meets policy
    Created --> Active: Session credential issued
    Active --> Active: Valid request / update last_seen
    Active --> Reauthenticated: Step-up or reauthentication
    Reauthenticated --> Active: Update assurance/auth_time
    Active --> Replaced: Replaced by new session per policy
    Active --> Revoked: Logout / admin revoke / compromise
    Active --> Expired: Idle timeout or absolute expiry
    Replaced --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

These states are a conceptual model. A system may track state via `revoked_at`, `expires_at`, `replaced_by`, or credential version instead of an enum column. What matters is that the server can determine whether a session is valid at request time.

### 4.1. Attributes to Manage

| Attribute | Purpose |
| --- | --- |
| **session_id** | Random, unpredictable identifier of the session |
| **subject_id** | User/service principal represented by the session |
| **tenant_id / client_id** | Organization and application scope |
| **created_at** | Creation timestamp |
| **last_seen_at** | Most recent activity |
| **idle_expires_at** | Inactivity expiration |
| **absolute_expires_at** | Maximum expiration from creation |
| **auth_time** | Most recent authentication timestamp |
| **auth_method / assurance** | Method used and assurance level achieved |
| **device_label / client_context** | Sanitized device label and signals |
| **status / revoked_at** | Revocation/invalidation status |
| **refresh_family_id** | Link to refresh token chain if applicable |
| **credential_version** | Credential/account state version for bulk invalidation |

Not every field must live in a single table. Store the minimum needed for validation, auditing, and policy enforcement. Device labels, IP, user-agent, and location are **contextual signals**, not absolute proof of identity.

## 5. Concurrent Session Policies

No single policy is optimal for every application. Choose based on account value, devices, business needs, and revocation capabilities.

| Policy | Behavior | Suitable Use Cases | Risks / Trade-offs |
| --- | --- | --- | --- |
| **Unrestricted** | Allows multiple sessions within operational limits | General consumer applications | Requires good device management and revocation |
| **Maximum N sessions** | Caps active sessions per principal | Services needing device count control | Must define which session is evicted when exceeding cap |
| **Single session** | Keeps only one session; new session replaces old | Kiosks or special accounts | Easy to abuse to kick out the real user |
| **Per-device** | One or a fixed number of sessions per registered device | Enterprise applications | Device identity can change or be spoofed |
| **Per-client/application** | Separate limits for web, mobile, API clients | Multi-client products | One principal can still hold multiple sessions across clients |
| **Risk-based** | Tightens controls on risky logins | Sensitive accounts | Requires strong signals and false-positive handling |
| **Privileged session** | Separate admin session, short TTL, step-up | Administration and sensitive actions | Higher UX and operational cost |

### 5.1. Defining the Counting Unit

Suppose a user has two browser sessions on two devices and one mobile session. If policy limits to four **active sessions**, define whether any session type is excluded. If limiting to four **devices**, multiple sessions on the same device might count as one. If limiting by **client_id**, browser and mobile sessions have separate quotas.

Never use IP as a device identifier: multiple users can share NAT, mobile IPs change, and VPNs alter locations. Browser fingerprints can also change or be spoofed; use them only as supporting policy signals.

### 5.2. Selecting Which Session Gets Replaced

When exceeding the cap, options include:

- Revoke the oldest session by `created_at`;
- Revoke the least recently active session by `last_seen_at`;
- Reject the new login and ask the user to terminate an old session manually;
- Require step-up before replacing;
- Let the user choose which session to sign out.

Never silently kick out a session actively executing a critical transaction without a safe policy. For financial or data-modifying actions, define commit points and how in-flight requests are handled.

## 6. Atomic Session Creation and Quota Enforcement

A common bug occurs when the server counts current sessions, sees remaining quota, and then inserts a new session. If two logins occur concurrently, both may read the same count before writing and both insert sessions, exceeding the limit.

~~~mermaid
sequenceDiagram
    participant A as Login request A
    participant B as Login request B
    participant D as Session database
    A->>D: Count active sessions = 2 (limit 3)
    B->>D: Count active sessions = 2 (limit 3)
    A->>D: Insert session A
    B->>D: Insert session B
    Note over A,B: Can result in 4 sessions without synchronization
~~~

### 6.1. Per-Principal Transaction or Lock

**Checking quota, selecting sessions to revoke, and creating the new session** must reside inside a consistent transaction or per-subject serialization mechanism. Example:

~~~text
create_session_after_authentication(principal, context):
    begin transaction

    lock session quota for principal
    active = load_active_sessions(principal)

    if policy is SINGLE_SESSION:
        revoke_sessions(active)
    else if active.count >= policy.maximum:
        selected = choose_sessions_to_replace(active, policy)
        revoke_sessions(selected)

    new_session = generate_high_entropy_session_id()
    insert_session(
        principal = principal,
        context = context,
        status = ACTIVE,
        created_at = now
    )

    commit transaction
    return new_session
~~~

Pseudocode illustrates the concept. Implementation may use row locks, advisory locks, serializable transactions, atomic counters, or a dedicated session service. Handle retries on transaction conflicts and avoid creating duplicate sessions on timeout retries.

### 6.2. Idempotency and Request Retries

If a client sends a login request, the server creates a session, and the response is lost, the client may retry. The system needs clear semantics: does retry create a new session, return the previous result, or require reauthentication? Do not keep a session ID reusable across unrelated transactions. A login transaction ID and consumption status can be attached to handle retries safely.

### 6.3. Multiple Instances and Eventual Consistency

If each API instance caches the session list locally, a session revoked on instance A may still be accepted on instance B. For rapid revocation requirements, session state needs a shared data source or invalidation with bounded latency.

Never claim that logging out all devices takes effect immediately if the system only updates an eventual-consistent cache with no propagation SLA. Measure and test actual revocation times.

## 7. Secure Session IDs and Cookies

A session ID is a bearer credential: anyone holding a valid value may be recognized as owning the session by the server model. Therefore, session IDs must be unpredictable and protected like secrets.

### 7.1. Generating and Storing Session IDs

- Use a CSPRNG with high entropy (e.g., at least 128 random bits in an appropriate design);
- Never embed user ID, email, timestamp, or role in the session ID;
- Never generate sequential IDs or hashes of public data;
- Transmit only over HTTPS;
- For server-side session stores, consider storing a hash/HMAC of the session token to reduce impact if the database is read;
- Never write raw session IDs to logs, URLs, analytics, or exceptions.

### 7.2. Browser Cookies

Session cookies generally require:

- **Secure:** send only over HTTPS;
- **HttpOnly:** JavaScript cannot read the cookie;
- **SameSite:** choose Strict/Lax/None suited to login and integration flows;
- **Path** and **Domain:** narrow scope;
- Lifetimes aligned with idle and absolute timeouts.

HttpOnly reduces script access to cookies, but does not prevent XSS from issuing requests on the user's behalf. CSP, XSS defenses, CSRF protection, and origin validation are still required.

### 7.3. Session Fixation

Upon successful login or privilege elevation, the server must **rotate the session ID**. If the pre-authentication session ID is retained, an attacker can fix a known ID and wait for the victim to log into it.

Rotation must invalidate or mark the old session per policy; never allow two session IDs to both hold elevated privileges after assurance rises. Sensitive changes such as reauthentication, password change, or principal switch also warrant rotation consideration.

## 8. Access Tokens, Refresh Tokens, and Multiple Sessions

An application session may be represented by an opaque cookie, a server-side session record, or tokens. Not all tokens are sessions, and each type has a distinct lifecycle.

| Component | Role | Concurrent Session Considerations |
| --- | --- | --- |
| **Opaque session cookie** | Points to server-side session record | Easy to list and revoke if every request checks state |
| **Access token** | Authorizes resource server calls within audience/scope and lifetime | Self-contained JWTs may remain valid until `exp` without state checks |
| **Refresh token** | Issues new access tokens | Rotation can race when multiple tabs/devices refresh simultaneously |
| **ID token** | Conveys user authentication info to OIDC client | Never use in place of access tokens for APIs |
| **Session registry** | Tracks active/revoked sessions | Data source for quotas, logout, and device management |

### 8.1. Refresh-Token Rotation

In refresh-token rotation, each use of a valid refresh token causes the authorization server to issue a new token and invalidate the old one. If the old token is reused after replacement, it may signal token duplication.

However, multiple tabs may send refresh requests nearly simultaneously. If request A consumes the old token and request B arrives right afterward, the server might treat B as reuse and revoke the entire token family even though it was a legitimate race.

Countermeasures:

- Client coordinates **single-flight refresh** so only one refresh request runs for the same token family;
- Tabs share refresh state via an appropriate synchronization mechanism;
- Server handles idempotency and transaction states explicitly;
- If using a grace window, bind it strictly to token, short duration, and issued result; never open a wide reuse window;
- When genuine reuse is detected, revoke the related token family/session and require reauthentication.

Never keep two old refresh tokens active long-term just to avoid concurrency errors. Test both legitimate races and cross-device reuse.

### 8.2. JWTs and Session Revocation

A JWT with a valid signature can still be accepted after a session logs out if the resource server only checks signature and `exp`. To achieve fast revocation:

- Use short access token TTLs;
- Check session/credential version or denylist at APIs;
- Use token introspection with the authorization server;
- Revoke refresh tokens to prevent minting new tokens;
- Bind tokens to sender/credential when appropriate.

Each option involves latency, availability, and consistency trade-offs. Clarify whether "sign out all devices" means stopping new token issuance or blocking already-issued access tokens as well.

## 9. Logout and Multi-Session Revocation

Logout has multiple scopes:

| Action | Scope |
| --- | --- |
| **Logout current session** | Revokes the session currently in use |
| **Logout this device** | Revokes sessions bound to the device via trusted mapping |
| **Logout all other sessions** | Keeps current session, revokes all remaining sessions |
| **Logout all sessions** | Revokes all sessions belonging to the subject |
| **Admin revoke** | Authorized actor revokes a subject's sessions per policy |
| **Compromise response** | Revokes sessions/tokens and potentially related credentials |

Deleting the cookie in the browser only removes the client-side copy. The server must mark the session revoked or invalidate the token family; otherwise, stolen cookie copies still work.

### 9.1. Current Logout

The server identifies the session from verified credentials, marks it revoked, revokes related refresh tokens, and deletes the cookie with matching Path/Domain attributes. Subsequent requests using the old cookie must be rejected.

### 9.2. Logout All Devices

An endpoint can increment the principal's **session/credential version** or mark all active sessions revoked. If using versioning, every verifier must check the new version or rely on cache invalidation; if self-contained JWTs skip version checks, old tokens remain valid.

### 9.3. Password Change and Logout

Changing a password does not automatically dictate that all sessions must be revoked. Policy should depend on context:

- Routine password change after strong reauthentication: may keep the current session and revoke other sessions;
- Suspected credential compromise: revoke all sessions and refresh tokens, and consider blocking unexpired access tokens;
- Recovery reset: typically revoke old sessions per policy since the user did not prove the current password;
- Admin reset or account suspension: apply organizational policy and audit clearly.

## 10. Managing Sessions Across Multiple Devices

Users need visibility into where their account is accessed and the ability to terminate unfamiliar sessions. A "Your sessions / Devices" UI should display sufficient info without pretending device metadata is infallible.

### 10.1. Displayable Information

- Device label or client type;
- Browser/app and OS at a general level;
- Login time and most recent activity;
- Approximate location if grounded, with an accuracy disclaimer;
- Authentication method and assurance level if appropriate;
- Current session clearly marked;
- Active, expired, or revoked status.

Never display session IDs, refresh tokens, access tokens, or technical details that facilitate session hijacking. Never claim a device is definitively "the user's iPhone" solely from user-agent; labels can be spoofed.

### 10.2. Revoking from the UI

When a user selects "Sign out" for a device, the server must verify they are authorized to manage that subject's sessions, check CSRF, and execute server-side revocation. When selecting "Sign out all other devices," preserve or revoke the current session strictly matching what the UI states.

After revocation, update the UI and send notifications where appropriate. If sessions span multiple systems, track propagation time and handle partial failures.

### 10.3. Shared Devices

Library computers, labs, kiosks, and shared family devices require shorter idle timeouts, no prolonged persistent login, explicit logout, and clearing sensitive local data upon sign-out. Browsers may store passwords/autofill separately; session management does not replace device policies.

## 11. Session Context and Authentication Assurance Level

Not all sessions carry the same assurance. A password-only session differs from one created with a passkey or password + MFA.

Session context can record:

- `auth_time`: when the user authenticated;
- `amr`: authentication methods used, if provided by protocol;
- `acr`: assurance level per IdP/RP contract;
- `auth_method`: internal method;
- `step_up_at`: when additional authentication completed;
- `purpose`: login, admin action, or specific transaction.

With OIDC, the RP must understand the claim semantics and issuer; never infer stronger assurance from `acr`/`amr` than the IdP contract warrants. For internal sessions, the server records verified verifier results itself.

### 11.1. Step-Up Within an Active Session

Users may maintain a normal session while needing reauthentication before:

- Viewing sensitive data;
- Bulk data exports;
- Changing password, email, or recovery channel;
- Adding/removing passkeys, MFA authenticators, or linked IdPs;
- Performing administrative or payment operations.

Step-up can elevate the current session's assurance or create a short-TTL privileged context. Opening an independent session for every operation is unnecessary, provided the result is bound to the exact principal, purpose, and timestamp.

### 11.2. Avoid Rigid IP Binding

IPs can change between requests due to mobile networks, VPNs, proxies, or Wi-Fi handoffs. Forcing a session to operate from one IP can repeatedly log out legitimate users while still failing to stop an attacker on the same network. IP should be an anomaly signal; stronger binding relies on credentials or appropriate sender-constrained mechanisms.

## 12. Timeouts: Idle and Absolute

A session can expire from inactivity or upon reaching its maximum age limit.

| Timeout Type | Meaning | Example Application |
| --- | --- | --- |
| **Idle timeout** | Expires after a period without valid activity | Accounts used on shared computers |
| **Absolute timeout** | Expires after maximum duration from creation, even if active | Admin sessions or sensitive data |
| **Reauthentication timeout** | Requires re-verifying after a duration since last auth | Credential-changing operations |
| **Step-up validity** | How long MFA/step-up result stays usable | Privileged actions |

Sliding expiration can update idle expiry on valid requests, but must not extend absolute expiry forever. Updating `last_seen` on every request can generate heavy load; it can be throttled over intervals provided the defined lag is acceptable.

Timeouts should reflect risk, privilege level, device, and business needs. No single value fits every application.

## 13. Account State and Session Consistency

A session may be created while an account is active, yet later the account is suspended, tenant membership is revoked, or roles change. If APIs only check session tokens, the user may retain old privileges.

Changes that must affect sessions:

- Account locked, suspended, or deprovisioned;
- User leaves a tenant;
- Membership or role is revoked;
- Password or authenticator reset due to compromise;
- Linked identity removed;
- Security policy changes.

Mechanisms include credential versions, account versions, session registries, token introspection, or online policy checks. Consider caching and consistency: if a role changes at 10:00 but a cache refreshes only every 15 minutes, old permissions persist during that window.

### 13.1. Decoupling Session State from Authorization State

A valid session indicates the principal authenticated and the session remains accepted. It does not mean every permission inside the session context stays valid forever. Authorization must evaluate current policies and resource state, especially for sensitive operations.

## 14. Risks and Mitigations

| Risk | Scenario | Control |
| --- | --- | --- |
| **Session hijacking** | Cookie/token stolen and used on another device | TLS, HttpOnly/Secure, XSS protection, TTL, revocation, sender constraint when appropriate |
| **Session fixation** | Attacker knows session ID before login | Rotate ID after login and privilege elevation |
| **Stale session** | Password/role/account state changes yet old session still works | Session version, revocation, policy checks |
| **Concurrent login race** | Simultaneous logins exceed quota due to non-atomic count/insert | Transaction/lock per principal |
| **Refresh-token race** | Multiple tabs refresh simultaneously causing false reuse | Single-flight, idempotency, rotation state |
| **Ineffective logout** | Only client cookie deleted, server still accepts token | Server-side revocation and status verification |
| **Shared-device exposure** | Session left open on shared machine | Idle timeout, explicit logout, session listing |
| **Cross-tenant session** | Session from tenant A accesses tenant B resources | Tenant binding and per-request authorization |
| **Session DoS** | Attacker repeatedly logs in to kick out real user | Rate limiting, re-auth, avoid arbitrary hard eviction |
| **Token leakage** | Token appears in URLs/logs/analytics | Never log secrets, keep tokens out of URLs, protect storage |

## 15. End-to-End Example: Multi-Tenant Learning Platform

An instructor uses the platform on a laptop and a phone. Each session binds to the same internal user ID with distinct client context. Policy allows up to four regular sessions; admin sessions require a passkey and have a shorter absolute timeout.

### 15.1. Illustrative Session Registry

~~~json
{
  "session_ref": "sess_ref_82a",
  "subject_id": "usr_417",
  "tenant_id": "school-a",
  "client_id": "learning-web",
  "created_at": "2026-11-22T08:00:00Z",
  "last_seen_at": "2026-11-22T08:35:00Z",
  "idle_expires_at": "2026-11-22T09:05:00Z",
  "absolute_expires_at": "2026-11-22T20:00:00Z",
  "auth_method": "password+mfa",
  "status": "active"
}
~~~

This is an illustrative record; never store raw session cookies in the registry or display session credentials to users. Store a hash/lookup reference for server identification.

### 15.2. Two Simultaneous Logins Near Quota

The instructor holds three sessions and two new devices log in simultaneously. With a quota of four, the system must serialize the decision. The first transaction claims the slot; the second reads updated state and enforces policy (reject or replace an old session). Never let both see one open slot.

### 15.3. Password Change After Spotting an Unfamiliar Device

The instructor reauthenticates with password + MFA, changes their password, and chooses "Sign out all other devices." The server updates the verifier, revokes other sessions and related refresh tokens, and keeps the current session with a new session ID if policy permits. If access tokens are self-contained JWTs, resource servers need state-checking mechanisms or accept the remaining validity window until `exp`; never claim instant revocation if not implemented.

### 15.4. Revoking Instructor Permissions in One Tenant

The instructor retains a valid account and session at School B, but loses membership at School A. A session must not be treated as global authorization. School A APIs must check current membership/tenant and deny School A resources; School B permissions are evaluated independently.

## 16. API and Session Data Implementation

### 16.1. Suggested Data Model

~~~sql
CREATE TABLE auth_sessions (
    session_ref          VARCHAR(80) PRIMARY KEY,
    subject_id           VARCHAR(80) NOT NULL,
    tenant_id            VARCHAR(80),
    client_id            VARCHAR(120),
    created_at           TIMESTAMP NOT NULL,
    last_seen_at         TIMESTAMP NOT NULL,
    idle_expires_at      TIMESTAMP NOT NULL,
    absolute_expires_at  TIMESTAMP NOT NULL,
    auth_time            TIMESTAMP NOT NULL,
    auth_method          VARCHAR(80),
    assurance_level      VARCHAR(80),
    status               VARCHAR(20) NOT NULL,
    revoked_at           TIMESTAMP,
    replaced_by          VARCHAR(80),
    refresh_family_id    VARCHAR(80),
    credential_version   BIGINT NOT NULL
);
~~~

This is a conceptual schema; data types, indexes, partitioning, and retention policies must fit the actual database. Never put raw cookies or access/refresh tokens in this table. Store hashed tokens or separate opaque references.

### 16.2. Checking Session on Requests

~~~text
authorize_request(session_cookie, request):
    token_hash = secure_lookup_hash(session_cookie)
    session = find_session(token_hash)

    if session is missing or session.status != ACTIVE:
        reject_unauthenticated()
    if now >= session.idle_expires_at:
        expire_session(session)
        reject_unauthenticated()
    if now >= session.absolute_expires_at:
        expire_session(session)
        reject_unauthenticated()
    if account_is_suspended(session.subject_id):
        revoke_session(session)
        reject_unauthenticated()

    principal = resolve_current_principal_and_membership(session)
    return evaluate_authorization(principal, request.action, request.resource)
~~~

Pseudocode illustrates the idea. In systems with JWTs or distributed caches, add checks for issuer/audience/signature/expiry, version, revocation, and consistency.

### 16.3. Revoking Sessions by Principal

A logout-all operation may perform:

~~~text
revoke_all_sessions(subject_id):
    begin transaction
    mark_active_sessions_revoked(subject_id)
    revoke_refresh_token_families(subject_id)
    increment_session_version(subject_id)
    commit
    publish_session_invalidation(subject_id)
~~~

If event publishing fails after commit, instances may continue using stale caches. Use retry/outbox mechanisms or check version against a shared source to ensure eventual revocation. Never rely solely on ephemeral events.

## 17. Testing Concurrent Sessions

Test in staging environments with test accounts and sessions. Include concurrent behavior, not only sequential requests.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Multi-device | Log in on browser and mobile | Each session recorded separately per policy |
| Multi-tab | Open multiple tabs in same browser profile | Shares same session cookie; does not spawn a new session per tab |
| Session cap | Create sessions exceeding max N | Correctly applies replacement/rejection choice |
| Concurrent login | Simultaneous logins near quota | Quota is not exceeded due to race |
| Single-session | Two nearly simultaneous logins | Only the winning session per policy remains active |
| Session fixation | Pre-login session ID kept | ID rotated after authentication |
| Logout current | Log out one session | Current cookie/session rejected on next request |
| Logout all | Revoke all sessions across multiple API instances | Old sessions/tokens blocked within defined SLA |
| Password change | Change password after reauthentication | Other sessions handled per policy |
| Account suspension | Suspend user while session is active | Subsequent requests rejected per policy |
| Tenant isolation | Tenant A session accesses tenant B resource | Authorization DENY |
| Refresh race | Two tabs use refresh token nearly simultaneously | No false reuse or uncontrolled token branching |
| Refresh reuse | Old token replayed from another client | Detected and family revoked per policy |
| Idle timeout | Inactive past limit | Session expires |
| Absolute timeout | Continuously active past max age | Requires re-login |
| Shared device | Logout on kiosk/shared machine | Server-side session revoked, local data handled |
| Device revoke | User revokes unfamiliar session from security page | That session can no longer access resources |
| Logging | Audit/tracing enabled | No raw session IDs, cookies, or tokens emitted |

### 17.1. Testing Race Conditions

Run concurrent logins for the same subject across multiple instances and measure:

- Active session count after all transactions complete;
- Whether any session was mistakenly revoked;
- Whether two sessions were simultaneously treated as the single session;
- Latency and consistency of cache invalidation;
- Whether orphan sessions remain if a transaction fails midway.

For refresh-token rotation, simulate two tabs and two devices; verify which request may retry, which token family is revoked, and whether the legitimate user must re-login.

## 18. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting sessions then inserting outside transaction | Concurrent logins exceed quota | Per-principal lock/transaction |
| Client-only cookie deletion on logout | Copied cookie still works | Server-side/token-state revocation |
| Retaining session ID after login | Session fixation | Rotate ID after auth and privilege elevation |
| Using JWT alone with no revocation strategy | Logout all does not take effect promptly | Short TTL, versioning/introspection/denylist |
| Using IP as device identifier | Locks out users sharing NAT or changing IPs | Use device context as signal, not sole key |
| Uncoordinated parallel refreshes | False reuse or token family revoked | Single-flight and state machine |
| Treating each tab as a session | Incorrect quota and poor UX | Count by session credential/client policy |
| No tenant binding | Valid session accesses wrong tenant | Tenant mapping and per-resource authorization |
| Account status unchecked | Suspended users keep using old sessions | Policy check/version/revocation |
| Storing raw session tokens | DB/log leak leads to session hijacking | Opaque random tokens, hash/reference, and redaction |
| Ignoring WebSocket/long-lived connections | Revoked session leaves socket open | Check/re-auth/revoke connections per policy |

## 19. Case Study Exercise

A learning platform allows at most two sessions per account. The backend performs:

1. Count active sessions;
2. If fewer than two, create a new session;
3. If already two, reject login.

Three login requests can reach three API instances simultaneously. Session IDs are stored in a 24-hour JWT; logout only deletes the browser cookie. On password change, the server does not revoke refresh tokens. The mobile app automatically refreshes tokens on every background request without coordinating between threads.

**Tasks:**

1. Identify race conditions and session hijacking/stale session risks.
2. Redesign two-session quota enforcement atomically.
3. Propose a session registry and handling for JWT/access/refresh tokens on logout.
4. Design refresh token coordination when multiple mobile threads run concurrently.
5. Design the "Sign out other devices" UX and how suspicious sessions are shown.
6. Write tests verifying three concurrent logins do not exceed quota and logout-all takes effect within SLA.

**Reference Hints:** Per-subject transaction/lock; revocable session state; self-contained JWTs need versioning/introspection/TTL; refresh rotation needs single-flight/idempotency; password changes must enforce revocation policy; device/IP are signals only; authorization still validates tenant and account state.

## 20. Concurrent Session Design Checklist

1. **Session unit:** Counted by subject, tenant, client, device, or assurance type?
2. **Policy:** Unrestricted, max N, single session, or risk-based? Clearly explained to users?
3. **Atomicity:** Are quota checks, revocations, and inserts inside a transaction/lock to avoid races?
4. **Session ID:** Random, unpredictable, free of personal info, and rotated after login/step-up?
5. **Storage:** Does the session registry store status, idle/absolute expiry, auth context, and credential version?
6. **Cookie/token:** Appropriate Secure, HttpOnly, SameSite, TTL, audience, and refresh policy?
7. **Refresh:** Single-flight, rotation state, replay detection, and concurrency handling present?
8. **Logout:** Clear semantics for current, device, other sessions, and all sessions; genuine server-side revocation?
9. **Consistency:** Do caches, instances, WebSockets, and auxiliary services receive invalidations within SLA?
10. **Account changes:** How do password resets, suspensions, role/tenant changes, and authenticator revocations affect sessions?
11. **User visibility:** Can users view and revoke unfamiliar sessions? Is metadata presented with appropriate confidence disclaimers?
12. **Privacy:** Are logs and telemetry free of session cookies/tokens, with device metadata minimized?
13. **Testing:** Have multi-tab, multi-device, concurrent login/refresh, races, logout, and false positives been tested?
14. **Recovery:** If all sessions are revoked or devices are lost, do users have a safe recovery path?

## 21. Key Takeaways

- **Concurrent sessions** are multiple valid sessions for the same principal; multiple tabs in one browser typically share a single session cookie.
- Policies can allow multiple sessions, cap at N, enforce a single session, or vary by client/device/risk.
- Quotas must be enforced **atomically**: counting, choosing sessions to revoke, and inserting new sessions must not execute separately under concurrent logins.
- Session cookies and tokens are stealable credentials. Logout must revoke state on the server; deleting cookies client-side is insufficient.
- Refresh-token rotation must handle races across tabs/devices; single-flight, idempotency, and reuse detection need clear semantics.
- Password changes, account suspension, MFA revocation, or membership changes require policies updating sessions/tokens and current permissions.
- A valid session does not guarantee authorization remains valid; APIs must verify tenant, resource, and current state.

Good multi-session management enables users to work across necessary devices while helping organizations see which sessions retain access, revoke suspicious sessions, and enforce limits consistently even when multiple logins or refreshes happen simultaneously.
