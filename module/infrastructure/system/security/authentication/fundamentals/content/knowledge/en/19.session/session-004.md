# Session Renewal — Renewing Authentication Sessions

## Learning Objectives

A user logs in once and continues working for several hours. If the session expires after a few minutes, they must repeatedly log in and may look for ways to bypass policies. If the session is extended indefinitely on every request, a stolen cookie or refresh token can remain valid for a very long time.

**Session renewal** is the process of updating the lifetime or replacing the session credential so a user can continue using the system after authenticating. Renewal must be based on session state, initial authentication level, recent activity, risk policy, and revocation capability. Renewal is not a fresh authentication event and must never automatically elevate assurance.

This lesson belongs to the **Session** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Session renewal connects initial authentication results with maintaining secure access throughout the account lifecycle.

After this lesson, you will be able to:

- Distinguish session renewal, reauthentication, session rotation, access-token refresh, and refresh-token rotation.
- Design idle timeouts, absolute lifetimes, and time limits for elevated-assurance sessions.
- Explain sliding expiration and why continuous activity must not extend a session indefinitely.
- Rotate session IDs or refresh tokens without creating replay windows or concurrency errors.
- Detect refresh-token reuse, revoke token families, and handle multi-tab/multi-device retries.
- Preserve or downgrade assurance context on renewal; require reauthentication before sensitive actions.
- Design secure renewal for cookie sessions, OAuth tokens, web apps, and multi-service systems.
- Test expiration, revocation, account suspension, race conditions, clock skew, and session fixation.

## 1. What Is Session Renewal?

After a verifier validates login credentials, the application typically creates a **session**. A session represents the established access state: which principal authenticated, by what method, at what time, until when it is allowed to be used, and whether it has been revoked.

**Session renewal** updates a currently valid session or issues the next session credential so the user can continue working without repeating the full login. Implementation depends on architecture:

- With server-side sessions, the server updates idle expiry and may rotate the session ID.
- With short-lived access tokens, the client uses a refresh token to request a new access token.
- With combined cookie and token systems, the server can renew the cookie/session while also managing token lifecycles.
- With sessions nearing their absolute lifetime or needing higher assurance, the system can require reauthentication instead of renewing.

An important point: **renewal only continues previously granted access within policy limits**. It does not turn a password login into a passkey login, does not make an old session phishing-resistant, and does not grant additional business permissions.

### Distinguishing Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Session renewal** | Extending or replacing credentials to continue a valid session | Updating idle expiry or issuing a new session ID |
| **Sliding expiration** | Idle expiry pushed forward upon qualifying activity | Session has 30-min idle timeout; valid activity resets the idle mark |
| **Absolute lifetime** | Maximum duration counted from initial auth or policy anchor | Even with activity, session cannot live beyond 12 hours |
| **Reauthentication** | Re-verifying the user with an authenticator | Requiring passkey/MFA before changing recovery email |
| **Session rotation** | Replacing current session ID/credential with a new value | Rotating ID after login or privilege elevation |
| **Access-token refresh** | Requesting a new access token from the authorization server | Using a refresh token to obtain an access token with new expiry |
| **Refresh-token rotation** | Each refresh issues a new refresh token and invalidates the old one per policy | Old token marked consumed; new token replaces it |
| **Revocation** | Rendering a session or token no longer acceptable | Logout, account suspension, or detected token reuse |

Renewal and reauthentication solve different problems. Renewal relies on a session that remains trustworthy under policy; reauthentication produces fresh proof of authenticator control. When risk increases or fresh assurance is needed, you cannot simply renew the session as a substitute for reauthentication.

## 2. Why Renew Sessions?

An overly short session interrupts the user experience, whereas an overly long session increases the time an attacker can use a stolen cookie/token.

### Without Appropriate Renewal

- Users must re-enter passwords/MFA too frequently.
- Long tasks such as drafting forms, downloading reports, or processing transactions may be interrupted mid-flight.
- Users may share accounts, store credentials insecurely, or try to disable controls.
- Mobile apps must re-login frequently, increasing support burden and reducing completion rates.

### If Renewal Is Too Permissive

- Stolen cookies can be used for prolonged periods.
- Malware or an attacker holding a refresh token can keep minting new access tokens.
- An attacker maintains a session after the user logs out on one device if revocation is not synchronized.
- Suspended accounts can continue accessing resources via unexpired tokens.
- Old sessions can persist after credentials, permissions, or tenant membership change.

**The goal is to keep the session alive while still eligible, while capping access lifetime and renewability.** Policies must balance risk, application type, data sensitivity, device, and action.

## 3. Idle Timeout, Absolute Lifetime, and Sliding Expiration

These three concepts must be configured separately.

### 3.1. Idle Timeout

Idle timeout is the maximum duration a session is permitted without qualifying activity. If the user is inactive beyond this limit, the session expires.

For example, an application sets a 30-minute idle timeout. The user has valid activity at 10:00, setting the idle expiry mark to 10:30. If valid activity continues at 10:20, the mark can move to 10:50.

Not every request should count as valid activity. Background pings, polling, image loads, analytics, or automated script requests can reset the idle timer if the backend updates the mark on every request. That keeps the session alive even when the user is no longer actually active.

Clearly define which requests count as activity:

- Authenticated requests permitted under policy.
- Containing user interaction or an appropriate business action, if the application requires that criterion.
- Excluding health checks, telemetry, static assets, or unnecessary background polling.
- Never allowing failed requests or attacker requests to extend the session automatically.

### 3.2. Absolute Lifetime

Absolute lifetime is the maximum duration a session is allowed to exist from the authentication timestamp or a policy-defined anchor. When reached, the session must end or require reauthentication.

For example, 30-minute idle timeout, 12-hour absolute lifetime. A continuously active user can keep the session for 12 hours, but cannot exceed that limit without reauthenticating.

Absolute lifetime limits scenarios where an attacker keeps a stolen session alive by generating synthetic activity. It also creates periodic checkpoints for the system to re-evaluate the account, credentials, permissions, and risk.

### 3.3. Sliding Expiration

Sliding expiration pushes the idle expiration timestamp forward upon qualifying activity. This is a common way to avoid forcing users to log in again while actively working.

Never use sliding expiration without an absolute lifetime. If every request simply sets expiry to `now + 30 minutes`, a session can live indefinitely as long as background requests or an attacker keep sending requests.

### Illustrating Both Expiry Types

```mermaid
flowchart LR
    A["09:00 authenticate"] --> B["09:10 valid activity"]
    B --> C["Idle expiry 09:40"]
    C -. "09:35 valid activity" .-> D["New idle expiry 10:05"]
    D --> E["No activity"]
    E --> F["Idle timeout reached"]
    A --> G["Absolute expiry 17:00"]
    G -. "Fixed limit" .-> H["No extension past mark"]
```

In the example, each valid activity refreshes the idle expiry. However, the absolute lifetime remains fixed at 17:00. Specific durations are illustrative only, not thresholds for every system.

### 3.4. Time Calculation Rules

This can be modeled as:

```text
idleExpiresAt = lastEligibleActivityAt + idleTimeout
absoluteExpiresAt = authenticatedAt + absoluteLifetime

effectiveExpiresAt = min(idleExpiresAt, absoluteExpiresAt)
```

The session remains valid only if the current time is earlier than both marks and all other conditions are met. If a separate limit exists for the most recent strong authentication, the system must also check that limit when performing sensitive actions.

### 3.5. Clocks and Consistency

Time is checked on the server; do not trust the client clock. In distributed systems:

- Synchronize clocks across nodes using a trusted time source.
- Define a small and consistent clock skew tolerance.
- Store timestamps in UTC or epoch; avoid relying on user timezones.
- Use server/database time as the authoritative source for expiry and token consumption.
- Avoid two nodes calculating different expirations due to clock drift or stale caches.
- For critical renewal/revocation operations, perform conditional updates with appropriate consistency.

## 4. Renewal Policies by Session Type

Not all sessions carry the same risk.

| Session Type | Risk / Characteristics | Suggested Policy |
| --- | --- | --- |
| Low-sensitivity content app | Lower impact from session compromise | Moderate idle timeout, clear absolute lifetime |
| Employee dashboard | Contains internal data | Shorter sessions, policy-based MFA, reauthentication for security changes |
| System administration | Broad permissions, high impact | Short idle, bounded absolute lifetime, phishing-resistant step-up for privileged operations |
| Financial application | Transactions and sensitive data | Action-based reauthentication, transaction binding, rapid revocation |
| Mobile application | May run in background and switch networks | Protected refresh tokens, rotation/reuse detection, managed device and session state |
| Workload / service | No interactive user | Short-lived certificates/tokens, automatic rotation, narrow workload identity and authorization |

Timeout values must be chosen according to the threat model, business requirements, and applicable standards. Never pick a single value and apply it uniformly to all users, services, and actions.

## 5. Renewing Server-Side Sessions

With server-side sessions, the browser holds a random session ID in a cookie. The server stores session state in a database/cache or session store.

### Attributes to Store

| Field | Purpose |
| --- | --- |
| `sessionIdHash` | Hash/HMAC of the session ID for safer lookup |
| `subjectId` | Authenticated user |
| `authenticatedAt` | Initial authentication timestamp |
| `lastEligibleActivityAt` | Most recent activity allowed to refresh the idle timer |
| `idleExpiresAt` | Inactivity expiration timestamp |
| `absoluteExpiresAt` | Absolute expiration timestamp |
| `authMethods` / `assuranceContext` | Verified methods and context |
| `authTime` / `stepUpAt` | Most recent authentication or step-up timestamp |
| `status` | ACTIVE, REVOKED, EXPIRED, SUSPENDED |
| `sessionVersion` | Version supporting rotation/revocation |
| `deviceContext` | Minimal info for session management, not proof of identity |
| `createdAt`, `updatedAt` | Lifecycle tracking and audit |

Avoid storing plaintext session IDs where possible; the cookie still needs to hold a random value for the server to look up via hash/HMAC. Hashing the session ID does not substitute for high entropy and cookie protection.

### Renewal Workflow

1. Receive cookie over HTTPS.
2. Look up session from verified session ID.
3. Check session status, account status, and revocation status.
4. Check idle expiry and absolute expiry.
5. Check session version, credential/tenant changes, and risk policy.
6. If the request is eligible to renew, update `lastEligibleActivityAt` and `idleExpiresAt` without exceeding `absoluteExpiresAt`.
7. If rotation is needed, generate a new session ID and invalidate the old ID in the same atomic operation.
8. Issue the new cookie with appropriate security attributes.
9. Audit the renewal/rotation event without logging the session ID or token.

### Session Rotation and Session Fixation

After login or privilege elevation, the session ID must be rotated to prevent an attacker from fixing an ID beforehand and having the victim log into that same ID (session fixation). During renewal, the session ID may be rotated periodically or upon security changes, depending on architecture.

When rotating a session ID:

- Generate a new ID using a CSPRNG.
- Transfer the verified context to the new session.
- Mark the old ID unusable.
- Perform the state transition atomically so two requests do not create two independent sessions.
- Handle in-flight requests or network retries via idempotency.
- Do not allow the old cookie to remain accepted indefinitely as an alias.

### Cookies Must Be Protected

- `Secure`: transmit only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite`: select based on application/SSO flows and still evaluate CSRF.
- `Path` and `Domain`: narrow cookie scope appropriately.
- `__Host-` prefix when cookie conditions meet that prefix's requirements.
- Do not place session IDs in URLs, query strings, or logs.
- Rotate session IDs after login, reauthentication, or significant permission changes.

Browser-side cookie expiry only controls when the client sends the cookie; **server-side expiry is the authoritative source**. A cookie still present in the browser does not make an expired session valid.

## 6. Access Token and Refresh Token Renewal

In OAuth 2.0, access tokens are typically short-lived to limit exposure time if leaked. Refresh tokens allow the client to request a new access token without prompting the user to re-enter credentials every time.

### Role of Each Token

| Token | Used For | Protection |
| --- | --- | --- |
| Access token | Calling resource servers within granted scope/audience | Short lifetime, narrow audience/scope, signature or introspection per profile |
| Refresh token | Sending to authorization server to request new tokens | Secure storage, client binding when appropriate, rotation/reuse detection |
| ID token | Conveying user authentication result to OIDC client | Verify issuer, audience, signature, expiry, nonce per flow |
| Session cookie | Maintaining browser session with application | Cookie flags, CSRF, server-side state/expiry, and revocation |

Do not send refresh tokens to resource servers as bearer access tokens. Do not use ID tokens in place of access tokens to call APIs.

### Refresh-Token Rotation

A common policy is **refresh-token rotation**: on every successful refresh, the authorization server issues a new access token and a new refresh token; the old refresh token is marked consumed or invalidated.

Flow:

1. Client sends current refresh token to the token endpoint.
2. Authorization server verifies token, client binding, expiry, status, and family.
3. Server consumes the current token atomically.
4. Server issues a new access token along with the next refresh token.
5. Client stores the new refresh token securely and deletes the old token.
6. If the old token is reused after rotation, the server treats this as reuse potentially indicating token duplication; it may revoke the entire token family and require re-login.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource API
    C->>AS: Refresh token R1
    AS->>AS: Verify R1, client binding, family, and status
    AS->>AS: Consume R1 atomically
    AS-->>C: Access token A2 + refresh token R2
    C->>API: Request with A2
    API->>API: Verify issuer, audience, scope, expiry
    C->>AS: Reuse old R1
    AS->>AS: Detect reuse in family
    AS->>AS: Revoke family per policy
    AS-->>C: invalid_grant / require reauthentication
```

### Refresh-Token Reuse Detection

Reuse may result from an attacker stealing a token, or from a race condition: two refresh requests both using R1, or a client retrying because the first response was lost.

The design must intentionally distinguish and handle this:

- A single-use refresh token allows only one request to consume it successfully.
- The client should coordinate refreshes so only one request is in flight per session/token family.
- The server uses transactions/CAS to prevent two requests from rotating the same token.
- If a response is lost after the server already issued R2, the client cannot simply resend R1 and expect to receive new R2s indefinitely.
- A very narrow idempotency/retry window may be designed, bound to client/session and storing the issued result; avoid turning the old token into a freely reusable token.
- If reuse cannot be safely distinguished from a legitimate retry, apply a clear policy: revoke the family and require reauthentication while supporting user recovery.

### Opaque or JWT Refresh Tokens?

Refresh tokens should typically be opaque random credentials whose state is managed by the authorization server. This makes rotation, reuse detection, and revocation easier to implement. If using JWT refresh tokens, a server-side state/rotation registry is still needed to control reuse and revocation; a JWT signature alone does not manage lifecycle.

### Storing Refresh Tokens

- Browser public clients: prefer architectures that reduce JavaScript access to refresh tokens, such as Backend-for-Frontend (BFF) keeping tokens server-side while the browser uses only a session cookie.
- Native apps: use OS secure storage, restrict backup/export, and protect per platform guidelines.
- Confidential clients: protect tokens in server-side secret storage; never send through logs or telemetry.
- Use sender-constrained tokens (mTLS or DPoP) when profiles and clients support them to reduce off-device token misuse.
- Never store refresh tokens in URLs, analytics, `localStorage` when safer alternatives exist, or shared configuration files.

## 7. Renewal Must Preserve the Exact Assurance Context

An authentication event achieves a specific assurance level at `auth_time`. When a session is renewed, the method must not be silently changed nor the assurance level elevated.

For example, a user logs in with password + TOTP, then refreshes the access token. The new token can reflect the same MFA context verified under policy, but must not claim passkey or phishing-resistant status without corresponding evidence.

### Attributes to Preserve

- Subject (`sub`) and issuer.
- Method used (`amr`) by convention.
- Assurance class (`acr`) if issuer and relying party share a contract.
- Authentication time (`auth_time`); do not overwrite it with the refresh time as if the user just reauthenticated.
- Most recent step-up timestamp and step-up purpose.
- Audience, scope, client, and session/token family.
- Account, credential, tenant membership, and revocation status.

If a new access token is issued after refresh, the user authentication timestamp claim must retain its true meaning. `iat` is when the token was issued; `auth_time` is when the user authenticated. These two fields are not interchangeable.

### Renewal Does Not Reset the Reauthentication Timer

Suppose granting admin permissions requires phishing-resistant authentication within the last 10 minutes. The user logs in with a passkey at 09:00 and refreshes the token at 09:08. Refreshing does not change `auth_time` to 09:08. If the operation occurs at 09:15, the system must enforce policy against the true authentication time, likely requiring step-up.

## 8. When to Renew vs. When to Reauthenticate?

| Situation | Recommended Behavior |
| --- | --- |
| Normal user activity, session unexpired, risk unchanged | Renew per idle policy |
| Approaching idle expiry with remaining absolute lifetime | Renew if request is eligible |
| Absolute lifetime reached | End session or require reauthentication |
| Password change or adding/removing authenticator | Appropriate reauthentication; rotate session ID and evaluate revoking other sessions |
| Changing recovery email/phone | Step-up, notify old channel, optionally restrict actions after change |
| Granting admin privileges or sensitive transactions | Sufficiently strong and fresh reauthentication; optionally bind transaction details |
| Device or session shows strong signs of compromise | Deny renewal, revoke/block, and handle incident |
| Account SUSPENDED/DELETED | Do not renew; block sessions and tokens per policy |
| Refresh token reused | Revoke token family, evaluate related sessions, and require reauthentication |
| User logs out | Revoke session/refresh token; prevent background requests from recreating session |

Do not demand reauthentication solely because an IP changed or a user opened a new tab; those are signals to evaluate contextually, not standalone proof of attack. Conversely, revoked tokens or suspended accounts must be handled per policy even when IP and device look familiar.

## 9. Renewal Across Multiple Services and Multiple Devices

A user may hold multiple sessions across a laptop, phone, and different browsers. Renewing one session should not automatically renew all sessions.

### Session Registry

A per-account registry can be maintained:

- Each session has a session ID, device/session label, `createdAt`, `lastActivityAt`, `absoluteExpiresAt`, and `status`.
- Users can view and revoke specific devices/sessions.
- Current logout revokes the current session; logout everywhere revokes the entire session family per policy.
- On password change or suspected account takeover, revoke other sessions if policy requires.
- Every service must validate the token/session context against the proper audience and status, never trusting unprotected gateway-declared headers.

### Caching and Distribution

If session state is cached across multiple nodes, revocation may experience lag. Define:

- Maximum cache TTL.
- Invalidation mechanisms for logout/suspension/revocation.
- Behavior when cache is unreachable.
- Synchronization of session version/auth epoch.
- Whether introspection or server-side checks are needed for sensitive actions.

Self-contained JWTs can be verified offline, yet are hard to revoke immediately without server-side state. Choose trade-offs based on risk; never treat `exp` as the sole revocation mechanism.

### Multiple Tabs and Concurrent Refreshes

Multiple tabs can simultaneously detect that an access token is about to expire and send refresh requests. If both use the same single-use refresh token, the second request may be flagged as reuse.

Solutions:

- Coordinate refreshes client-side via shared workers, BFF, or an appropriate single-flight mechanism.
- Server uses transactions/CAS so only one request succeeds in rotating the token.
- Client stores the new token atomically before resuming subsequent requests.
- For browsers, consider a BFF to keep refresh tokens server-side and share the session cookie.
- If using a retry grace window, strictly constrain time, retry count, client binding, and replayed result; never reopen old tokens unboundedly.

## 10. Java Example: Calculating Expiry and Making Renewal Decisions

The example below models policy for a server-side session. It does not implement cookie parsing, cryptographic token verification, distributed locking, or database transactions.

```java
import java.time.Duration;
import java.time.Instant;

enum SessionStatus {
    ACTIVE, REVOKED, EXPIRED, SUSPENDED
}

record SessionState(
        String subjectId,
        Instant authenticatedAt,
        Instant lastEligibleActivityAt,
        Instant idleExpiresAt,
        Instant absoluteExpiresAt,
        SessionStatus status,
        long version
) {}

enum RenewalDecision {
    RENEW,
    KEEP,
    REAUTHENTICATE,
    DENY
}

class SessionRenewalPolicy {
    private static final Duration IDLE_TIMEOUT = Duration.ofMinutes(30);

    RenewalDecision decide(
            SessionState session,
            Instant now,
            boolean eligibleActivity,
            boolean accountActive,
            boolean takeoverSuspected) {

        if (session == null || now == null
                || session.idleExpiresAt() == null
                || session.absoluteExpiresAt() == null
                || session.status() != SessionStatus.ACTIVE
                || !accountActive
                || takeoverSuspected) {
            return RenewalDecision.DENY;
        }

        if (!now.isBefore(session.absoluteExpiresAt())) {
            return RenewalDecision.REAUTHENTICATE;
        }

        if (!now.isBefore(session.idleExpiresAt())) {
            return RenewalDecision.REAUTHENTICATE;
        }

        return eligibleActivity
                ? RenewalDecision.RENEW
                : RenewalDecision.KEEP;
    }

    Instant nextIdleExpiry(SessionState session, Instant now) {
        Instant candidate = now.plus(IDLE_TIMEOUT);
        return candidate.isBefore(session.absoluteExpiresAt())
                ? candidate
                : session.absoluteExpiresAt();
    }
}
```

In this example, `decide` only determines whether the session remains eligible to continue; actual renewal must persist last activity and idle expiry to the state store using a version-conditional update. When there is no eligible activity, do not extend the idle timer just for a background request. A production implementation must also distinguish `RENEW` from "no expiry change needed" and verify idle expiry before processing business requests.

### SQL Pseudocode for Updating Idle Expiry

```sql
-- SQL pseudocode: use server/database time and appropriate transaction.
UPDATE sessions
SET last_eligible_activity_at = :now,
    idle_expires_at = LEAST(
        :now + :idle_timeout,
        absolute_expires_at
    ),
    version = version + 1
WHERE session_id_hash = :session_id_hash
  AND subject_id = :subject_id
  AND status = 'ACTIVE'
  AND idle_expires_at > :now
  AND absolute_expires_at > :now
  AND version = :expected_version;
```

The application considers renewal successful only if one record is updated. The query must use the verified session principal, not a subject ID taken from the request body. If zero rows are updated, the session may have expired, been revoked, been updated by another request, or belong to a different subject.

### SQL Pseudocode for Refresh-Token Rotation

```sql
-- Pseudocode: refresh tokens are stored as hash/HMAC, not plaintext.
BEGIN;

UPDATE refresh_tokens
SET status = 'CONSUMED',
    consumed_at = :now
WHERE token_hash = :presented_token_hash
  AND family_id = :family_id
  AND status = 'ACTIVE'
  AND expires_at > :now
  AND client_id = :client_id;

-- Only if exactly one row was updated:
-- generate next token, store hash, bind same family/client/session,
-- then commit in the same transaction.

COMMIT;
```

If no row was updated, do not issue a new token. The authorization server must determine whether the token does not exist, expired, was already consumed, belongs to the wrong client, or belongs to a revoked family; reuse of a consumed token can trigger family revocation per policy.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Sliding expiration only | Sessions can live indefinitely via background requests | Combine idle timeout and absolute lifetime |
| Every request resets idle timer | Polling/attacker keeps session alive | Count only eligible activity |
| Unexpired cookie treated as valid session | Server revoked it, yet client still sends cookie | Server-side expiry/status is authoritative |
| Refresh tokens without rotation | Stolen token works long-term | Rotation or sender-constrained tokens per profile |
| No refresh-token reuse detection | Attacker retains session after token duplication | Token families and reuse detection |
| Two tabs refresh simultaneously | Legitimate token flagged as reuse or creates two branches | Single-flight, CAS, bounded idempotency |
| Retry after lost response | Client resends old token; server behaves inconsistently | Constrained retry/idempotency protocol |
| Renewal updates `auth_time` | Old session treated as freshly authenticated | Preserve actual authentication timestamp |
| Renewal upgrades `amr`/`acr` | New token claims unachieved assurance | Inherit exact verified assurance context |
| Account status not checked | Suspended accounts continue refreshing/renewing | Check status before every significant renewal |
| Other sessions not revoked when needed | Attacker retains session after credential change | Session registry, auth epoch, and revocation policy |
| ID not rotated after login/step-up | Session fixation or stale privileges persist | Atomic rotation and old ID invalidation |
| Relying solely on JWT expiry | Token remains valid after logout or suspension | Risk-appropriate revocation/versioning/introspection |
| Using refresh tokens on resource APIs | Token holds wrong-purpose privileges | Separate token endpoint and resource server |
| Storing refresh tokens in logs/insecure local storage | Token theft | Secret storage/BFF/secure storage and redaction |
| Revocation cache lives too long | Revoked tokens/sessions remain accepted | Bound TTL and invalidate within SLA |

## 12. Session Renewal Test Matrix

| Case | Action / Input | Expected Result |
| --- | --- | --- |
| Valid session, legitimate activity | Valid business request | Extend idle expiry without exceeding absolute expiry |
| Valid session, background polling only | Continuous heartbeats sent | Do not extend idle timer if polling is ineligible |
| Idle timeout exceeded | Request after period of inactivity | Require re-login |
| Absolute lifetime exceeded | User continuously active past limit | Reauthentication or end session |
| Browser cookie valid, server session revoked | Send old cookie | Reject |
| Account SUSPENDED | Refresh/renew session | Reject and enforce revocation |
| Pre-login fixed session ID | Log in with old ID | Rotate ID; old ID loses privileges |
| Concurrent renewal requests | Same session version | Atomic update; no uncontrolled session branching |
| Valid refresh token | Use ACTIVE token | Issue new access token and next refresh token |
| Consumed refresh token | Resend old token | Detect reuse, handle family per policy |
| Two tabs refresh simultaneously | Same refresh token | Single-flight/CAS; do not issue two branches |
| Lost refresh response | Client retries | Idempotent result or reauthentication per policy |
| Wrong client sends refresh token | Different client submits token | Reject |
| Expired refresh token | Sent after expiry | Reject |
| Current logout | Revoke session and related refresh token | Subsequent requests rejected |
| Logout everywhere | Revoke registry/family per policy | Other devices cannot continue renewing |
| Password change | Credential changed | Revoke or re-evaluate old sessions per policy |
| Reauthentication via TOTP | Step-up completed | Do not automatically set phishing-resistant flag |
| Access token refresh | Request new token | New `iat`, but `auth_time` reflects true authentication event |
| Unexpired JWT with stale auth epoch | Call API after revocation | Reject via revocation/versioning mechanism |
| Clock skew between two nodes | Renew on node with drifted clock | Consistent decision using server/database time |
| Service cache lacks revocation yet | Request hits stale node | Blocked within defined revocation SLA |

Beyond unit tests, integration tests are needed for multiple tabs, multiple devices, timeout retries, cache invalidation, node restarts, database failovers, and key/token rotation. Verify that logs never contain session IDs, access tokens, refresh tokens, or cookies.

## 13. Renewal Design Checklist

Before shipping a session renewal policy, answer:

1. **Session type:** Server-side cookie session, OAuth token, or hybrid model?
2. **Idle timeout:** Which requests count as activity? Does polling/background traffic accidentally keep sessions alive?
3. **Absolute lifetime:** Is there an activity-independent cap on session age?
4. **Reauthentication:** Which actions require fresh proof? Is `auth_time` preserved accurately?
5. **Rotation:** On login, step-up, or refresh, are session IDs/tokens replaced and old ones invalidated?
6. **Concurrency:** How are two tabs/devices refreshing simultaneously handled? Is CAS/transaction/single-flight used?
7. **Reuse detection:** How are token families managed and revoked when an old token is reused?
8. **Assurance:** Could renewal accidentally elevate `amr`, `acr`, or falsely mark phishing-resistant?
9. **Revocation:** Do logout, password change, account suspension, and credential compromise block renewal?
10. **Distributed state:** What is the cache/replica revocation lag? How does the system behave when the state store is unreachable?
11. **Client storage:** How are cookies/refresh tokens protected per platform and threat model?
12. **Observability:** Are renewal successes/failures, timeouts, reuse, revocation latency, and retries measured without logging secrets?

## 14. Practice Exercise

An internal application issues a session cookie with a 20-minute idle timeout. Every request, including background polling every 30 seconds, resets idle expiry to `now + 20 minutes`. There is no absolute lifetime. The cookie has a 30-day lifetime. When a user changes their password, the system only updates the password hash without revoking old sessions. The mobile app uses a 90-day refresh token without rotation. Two tabs can refresh access tokens simultaneously.

**Tasks:**

1. Identify at least six risks in the current policy.
2. Redesign idle timeout and absolute lifetime; define which requests qualify to refresh the idle timer.
3. Propose session rotation after login/step-up and session revocation upon password change or account suspension.
4. Design refresh-token rotation, token families, reuse detection, and handling for two tabs refreshing concurrently.
5. Explain how to preserve accurate `auth_time`, `amr`, and `acr` when issuing new access tokens.
6. Write tests covering polling, idle expiry, absolute expiry, logout, password change, token reuse, concurrency, and account suspension.

**Self-Check Hints:** Cookie expiry does not replace server-side expiry; sliding expiration needs an absolute lifetime; refresh tokens must be managed as high-privilege credentials; renewal is not reauthentication; and refreshing must never automatically elevate assurance.

---

**Key Takeaway:** Session renewal must be governed by **idle timeout, absolute lifetime, revocation status, and verified authentication context**. For cookie sessions, manage server-side state and rotate IDs securely; for OAuth, protect refresh tokens, rotate them, and detect reuse. Never let background requests extend sessions indefinitely, never refresh `auth_time` merely on token refresh, and never renew sessions for suspended or revoked accounts.
