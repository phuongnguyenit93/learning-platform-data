# Logout from All Devices

## 1. What Is Logout from All Devices?

**Logout from all devices** is the operation that instructs the system to terminate all active login sessions of an account across devices and browsers, including the current session if required by policy. It is a server-side session management action: the system must mark sessions invalid, revoke or invalidate associated refresh tokens, update trusted-device state if defined by policy, and propagate the revocation status to services that might otherwise continue accepting old sessions.

Example: Minh is signed in to an email account on a work laptop, a personal phone, and a shared tablet. Minh discovers the phone is missing and selects "Sign out from all devices." The server invalidates the account's sessions, revokes the corresponding refresh-token families, increments the account's authentication version, and emits revocation events to services. When the laptop or tablet sends its next request, the old session is rejected and the user must sign in again.

Deleting cookies in the current browser only makes that browser forget its cookie. It does not automatically sign out the other phone, revoke issued refresh tokens, or make a self-contained JWT expire immediately. Therefore, logout all devices must be executed on the server and backed by revocation state checks.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this operation connects sessions, cookies, access tokens, refresh tokens, federation, passkeys, and account recovery. The goal is to restore account control when a device is lost, a session is suspected stolen, or the user wants to end all prior sessions.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish current logout, single-device logout, and logout all devices.
- Design a session registry model and bind sessions to refresh-token families.
- Revoke sessions server-side and handle JWTs and opaque tokens properly.
- Coordinate logout across multiple services, resource servers, and IdPs.
- Understand the limitations of front-channel logout, back-channel logout, and OAuth token revocation.
- Prevent CSRF, replay, refresh-token race conditions, and reuse of revoked sessions.
- Design auditing, notifications, user experience, and testing for logout all devices.

## 2. Distinguishing Types of Logout

The term "logout" can refer to several distinct actions. Before designing APIs or UIs, define the exact scope:

| Action | Scope | Expected Outcome |
|---|---|---|
| Logout current session | Current session on the browser/app | Current session invalidated; local cookies/tokens deleted |
| Logout this device | Sessions bound to a specific device | Sessions of that device revoked |
| Logout all devices | All sessions of the account across all devices | All active sessions of the account invalidated |
| Logout at IdP | Login session at the Identity Provider | IdP session ends per IdP capability |
| Federated logout | Sessions across multiple linked RPs/SPs | Parties coordinate session termination per protocol |
| Revoke connected app | Grant/authorization of a third-party app | App can no longer use the corresponding grant/tokens |
| Remove passkey | Registered sign-in credential | That passkey is no longer accepted for new authentication |

Logout all devices does not mean deleting passkeys, deleting passwords, deleting recovery codes, or revoking all OAuth consents. Credentials are authentication mechanisms; sessions are established login states. A user may retain their passkeys after logging out all sessions so they can sign back in when needed.

Similarly, signing out of an organization's app does not guarantee sessions at the IdP or other apps have ended. Explicitly state the scope in the UI so users do not misunderstand.

## 3. What Is a Session and Where Does It Live?

A session is state maintained by the system after successful authentication. Sessions are usually bound to an account, authentication time, authentication method, device or client, authorization/assurance context, and expiration.

A session model may store:

| Field | Purpose |
|---|---|
| Session ID | Random identifier of the session; must be unpredictable |
| Account ID | Owner of the session |
| Created at | Creation timestamp |
| Last activity | Most recent activity |
| Authenticated at | Most recent authentication timestamp |
| Authentication context | Method, MFA/UV, assurance, and required details |
| Device/client label | Display label and minimal needed device info |
| Status | Active, revoked, expired, or other state |
| Expires at | Absolute or idle expiration |
| Session version | Authentication version at creation time, if using generation/versioning |
| Refresh-token family | Link to the chain of refresh tokens issued for the session |

### Stateful Sessions

With stateful sessions, the browser usually holds a cookie containing a random session ID; session data resides in a server-side store. Upon receiving a request, the server looks up the session ID and checks status, expiration, and account.

The advantage of this model is that the server can revoke a session immediately by marking the record revoked or deleting it. Deleting cookies in the browser is merely client cleanup; validity decisions remain on the server.

### Stateless Tokens/JWTs

With self-contained JWTs, resource servers can verify signatures and claims without querying a session store. If the token is unexpired and its signature is valid, it may continue to be accepted after the user clicks logout all devices unless the architecture adds revocation checks.

Common options:

- Short-lived access tokens with server-managed/revocable refresh tokens.
- Introspection or session lookup so resource servers query current state.
- Token denylist by `jti` or session identifier, with a TTL until token expiration.
- Account/session version checked during request verification.
- Sender-constrained tokens where supported by the ecosystem, reducing stolen-token value.

No mechanism is free: per-request state checks increase store/service dependency; caching increases revocation latency; short token TTLs reduce abuse windows but increase refresh frequency.

## 4. Logout All Devices Architecture

A common design combines a session registry, refresh-token families, and an account session version:

1. Each login creates a server-side session record.
2. Each session can be linked to a refresh-token family.
3. Every access token/session can carry the corresponding session ID or version.
4. Logout all devices increments the account session version or revokes all session records.
5. Refresh tokens of related families are revoked.
6. Services receive revocation events and update caches/denylists.
7. Subsequent requests from old devices are rejected when the server checks state.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / App
    participant A as Auth API
    participant S as Session Store
    participant T as Token Service
    participant R as Resource Server
    U->>B: Select Logout from all devices
    B->>A: POST /sessions/revoke-all
    A->>A: Verify session, CSRF, and reauthentication policy
    A->>S: Increment session version, revoke sessions
    A->>T: Revoke refresh-token families
    S-->>A: Updated state
    T-->>A: Token families revoked
    A-->>B: Success
    A-->>R: Emit session revocation event
    B->>B: Clear local cookies/tokens
    Note over R: Subsequent requests check new state
```

This is a logical diagram. In distributed systems, the session store, token service, and resource servers may be separate components. A transaction/outbox or retry mechanism is needed so revocation events are not lost between database commit and message publishing.

## 5. Why Must Revocation Happen on the Server?

A browser's cookie or token may have been copied elsewhere. If logout only deletes the cookie in the current browser, the copy still works. Likewise, the user may be signed in across multiple devices, each holding its own refresh token.

Logout all devices must address:

- Active server-side sessions.
- Refresh tokens and rotated token descendants.
- Unexpired access tokens if resource servers can check state.
- Remembered-device/trusted-device state if required by policy.
- Sessions at internal applications or linked RPs per protocol capability.
- Session/token caches across instances and gateways.

**Deleting a cookie is not revoking a session.** It only deletes a single client reference. The server must reject that session ID even if an attacker still possesses the cookie.

## 6. Session Registry and Session Version

### 6.1. Per-Account Session Registry

The session registry stores active sessions by account ID. Logout all devices queries the account's sessions, marks them revoked, and revokes related token families.

A device list can be displayed so users can sign out individual sessions. Details like browser, OS, last activity time, and approximate location should be shown only when well-founded and clearly labeled as estimates.

### 6.2. Account Session Version

A complementary approach stores `sessionVersion` or `authEpoch` on the account. When creating a session/token, the system records the current version in the session/token. Logout all devices increments the account's version. When verifying requests, the server compares the session/token's version against the current version.

Example:

- Account currently has `sessionVersion = 12`.
- Three devices hold sessions with version 12.
- Logout all devices increments the account version to 13.
- All sessions carrying version 12 are rejected on version check.
- New logins create sessions carrying version 13.

Versioning only works if resource servers actually check it. If versions are cached for too long or JWTs are accepted without querying state, old sessions can keep working until tokens expire.

### 6.3. Combining Registry and Version

The registry supports managing individual sessions, displaying devices, logging out a single device, and auditing. Versioning provides a compact account-wide revocation point checkable across many services. Sensitive systems can use both: increment the version for broad invalidation while updating the registry and token families for granular management.

## 7. Revoking Refresh Tokens and Access Tokens

### 7.1. Refresh-Token Rotation

When refresh tokens rotate, the old token is invalidated and a new token is issued. Tokens belonging to the same chain are typically managed as a **token family**. If an old token is reused after rotation, the system can detect signs of token theft and revoke the entire family per policy.

Logout all devices must revoke all families belonging to the account. Revoking only the current refresh token in the active browser is insufficient if other devices hold their own families.

### 7.2. Opaque Access Tokens

With opaque access tokens, resource servers can use introspection or state lookups per the Authorization Server's mechanism. Once a token is revoked, introspection can return inactive. Immediate effectiveness depends on caching and how resource servers enforce the result.

### 7.3. JWT Access Tokens

A JWT with a valid signature does not automatically know the account logged out of all devices. Strategies:

- Short TTLs to bound the usage window.
- `sid` or version claims tied to the session/account and checked at resource servers.
- Denylisting `jti` or session IDs until token expiration.
- Introspection or centralized session checks for sensitive APIs.
- Revoking refresh tokens to prevent new access token issuance.

Revoking refresh tokens alone does not make an unexpired JWT access token disappear. If near-instant revocation is needed, resource servers must have a way to observe revocation state.

### 7.4. OAuth Token Revocation Endpoint

OAuth Token Revocation (RFC 7009) defines an endpoint for clients to ask the Authorization Server to revoke tokens. How access tokens, refresh tokens, and related tokens are revoked depends on server implementation and policy. Applications should not assume a single revocation request automatically terminates every local session or sessions across every resource server.

If multiple issuers or tenants exist, call the exact revocation endpoint of the issuer that minted the token and authenticate the client properly. Never send tokens to unverified endpoints.

## 8. Logout Across Multiple Applications: OIDC and SAML

### 8.1. OpenID Connect RP-Initiated Logout

OIDC RP-Initiated Logout lets an RP redirect the user to the OP's logout endpoint to terminate the OP session per supported mechanisms. RPs typically need `id_token_hint` and can use a registered `post_logout_redirect_uri`. After handling local logout, the RP can initiate logout at the OP.

This does not guarantee every other RP ended its session immediately. Understand the Front-Channel Logout or Back-Channel Logout setup and how the OP binds sessions to each RP.

### 8.2. OIDC Back-Channel Logout

The OP sends a Logout Token to the RP via back channel. The RP verifies the Logout Token per OIDC Back-Channel Logout, validating issuer, audience, the logout event, expiration, and session claims such as `sid`/`sub` per profile. The RP uses this information to find and revoke matching sessions.

Back-channel is generally more reliable than depending on the browser having each app open, though it requires secured endpoints, token verification, idempotent/duplicate handling, and retries. A valid Logout Token must also bind to the right session; never revoke all users just because a subject/issuer was imperfectly resolved.

### 8.3. OIDC Front-Channel Logout

Front-channel logout uses the browser to invoke RP logout URLs. It can be affected by browser privacy controls, third-party cookie restrictions, closed tabs, or network failures. RPs must handle calls idempotently and not treat browser navigation through a URL as sole proof that all sessions were revoked.

### 8.4. SAML Single Logout

SAML Single Logout (SLO) allows the IdP and SPs to exchange `LogoutRequest`/`LogoutResponse` messages to end related sessions. Practical effectiveness depends on bindings, endpoints, session indexes, and each party's support. SLO can fail partially; applications still need local session revocation and independent revocation state.

### 8.5. Federation Does Not Replace Local Logout

When a user selects logout all devices in an application, the application must revoke local sessions first or within a consistent workflow. Redirecting to the IdP cannot replace revoking local sessions. Conversely, logging out at the IdP may not delete sessions created at RPs without notification mechanisms or appropriate TTLs.

## 9. Designing a Logout All Devices API

An API might look like:

```http
POST /api/v1/sessions/revoke-all
Cookie: __Host-session=...
X-CSRF-Token: ...
Content-Type: application/json

{}
```

The server identifies the account from the authenticated session, never accepting an arbitrary account ID from the body to revoke someone else's sessions. If API tokens/mobile clients are supported, clearly define which credentials can call the endpoint and how requests authenticate.

### Server-Side Processing Steps

1. Authenticate the current session and verify the account is still active.
2. Validate CSRF/`Origin` and reauthentication policy.
3. Determine scope: all sessions including current, or keep current session per explicit option.
4. Inside a transaction, increment the account session version or create a new revocation generation.
5. Mark all old sessions revoked and revoke refresh-token families.
6. Record audit/outbox events in the same transaction.
7. Commit changes.
8. Emit events to caches, gateways, resource servers, and federation connectors; retry on downstream errors.
9. Clear local cookies/tokens; if the current session is within revocation scope, require signing in again.
10. Send a security notification over a verified channel.

### API Response

The API can return `204 No Content` once revocation state is committed in the authoritative system. If downstream propagation is eventual, API documentation and UX must distinguish "revocation requested" from "enforced by all resource servers." Do not claim comprehensive success if critical services can still accept old sessions indefinitely.

Repeated requests should be safe (idempotent): calling `revoke-all` multiple times must not corrupt state or restore old tokens/sessions.

## 10. CSRF, Reauthentication, and Anti-Abuse

Logout all devices changes the security state of the entire account. If the endpoint lacks CSRF protection, an attacker could trick a signed-in browser into sending the logout request. This typically causes denial of service or work disruption; in some flows, an attacker can exploit logout to steer the victim into a spoofed login flow.

Controls:

- Use POST/DELETE, never GET for state changes.
- For cookie-based sessions, validate CSRF tokens and `Origin`/`Referer` per policy.
- Use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies; `__Host-session` cookie prefix when conditions are met.
- Require reauthentication or step-up before high-impact operations, especially from older sessions or elevated risk.
- Rate-limit and audit unusual repeated requests.
- Do not let clients arbitrarily specify account IDs or session owners.
- Clearly show that the action will sign out all devices and may require signing back in.

Reauthentication does not have to be a password if the account uses passkeys. The system can require fresh authentication with an authenticator per policy and bind the result to that exact logout operation.

### Preventing Attackers from Using Logout to Hide Activity

If an account is compromised, an attacker might trigger logout all devices to lock the legitimate owner out of every device. Therefore:

- Send alerts via verified contact channels.
- Audit actor/session/IP/device context as needed.
- Provide recovery support procedures if the user did not perform the action.
- Do not purge session history or events before investigation.
- For privileged accounts, approvals or heightened alerts may be needed per policy.

## 11. Race Conditions and Distributed Consistency

Logout all devices often runs concurrently with refresh token requests, API calls, and session validations. Without careful ordering and atomicity, issues can arise:

- A refresh token is used at the exact moment of revocation, minting a new token post-logout.
- An instance continues using a stale active session cache.
- A revoke event is published before database commit, leaving downstream reading uncommitted state.
- Database commits, but message publishing fails, leaving services unaware of revocation.
- Two concurrent logout or refresh requests corrupt token family state.

### Controls

- Execute revocation and session version updates inside a database transaction.
- Use a transactional outbox to durably publish events after commit.
- Verify session version/state immediately before issuing new tokens.
- Use atomic consume/rotation for refresh tokens; forbid revoked tokens from spawning descendants.
- Define propagation SLAs and maximum allowed active-cache duration.
- For extremely sensitive operations, check authoritative state or use stronger synchronization.
- Design idempotent events; duplicate deliveries must not corrupt state.

### Race Between Refresh and Revoke

Suppose request A is exchanging a refresh token while request B runs logout all devices. If A mints a new token after B revoked the family, the device could continue its session. The token service must synchronize family state and account session version in a consistent order. One approach checks the version before and after rotation inside a transaction/compare-and-set; if the version changed, abort the token response.

## 12. User Experience Design

The UI should explain the exact scope:

- "Sign out of this device" revokes only the current/selected device session.
- "Sign out of all devices" revokes all registered sessions for the account.
- Users will need to sign in again on their devices.
- Registered passkeys and login methods remain intact unless the user explicitly removes them.
- Third-party apps or IdP sessions may require separate revoke/logout actions if not coordinated by the system.

### Device Management Page

Can display:

- Device or browser label.
- Creation and last activity timestamps.
- Approximate location if well-founded and labeled as an estimate.
- Current session clearly highlighted.
- Buttons to log out individual sessions and log out all devices.

Never display session IDs, cookies, refresh tokens, or access tokens. User-agent/IP details should not be presented as verified device identity.

### Should the Current Device Be Kept?

Some products offer "Sign out all other devices." That is a different action from "Sign out everything, including this device." Both API and UI must clearly indicate scope; the server determines the current session from verified credentials rather than trusting an unbound client-sent `keepCurrent=true` flag.

If logout all devices includes the current session, the server must complete revocation and return the response before the browser deletes cookies/redirects to the login page. Do not depend on a subsequent request using the already-revoked session to finish the workflow.

## 13. Recovery After Logout All Devices

Users often run logout all devices after losing a device or suspecting account takeover. Logout only ends sessions; it does not resolve the root cause of compromise.

An incident response checklist may include:

1. Logout all devices and revoke refresh-token families.
2. Review recent activity, devices, and suspicious sessions.
3. Change password if it might be exposed; prefer using a clean device.
4. Inspect and remove unfamiliar passkeys/authenticators after verifying the account owner.
5. Check recovery email/phone, recovery codes, and MFA methods.
6. Revoke suspicious OAuth grants, app passwords, API keys, or third-party tokens.
7. Check email forwarding rules, authorized apps, and other security changes if applicable.
8. Sign back in on a trusted device and register backup methods.

Do not automatically delete all passkeys or recovery methods during logout all devices. Doing so can lock out the legitimate owner and requires a separate credential revocation flow. However, if there is evidence an attacker added a credential, have a timely verification and revocation workflow.

## 14. Java Example Modeling Revoke-All

The following example illustrates service boundaries. Database operations must share a transaction; event emission should use an outbox to avoid losing notifications after commit.

```java
import java.time.Instant;

record AccountSecurityState(
    String accountId,
    long sessionVersion
) {}

record RevocationEvent(
    String eventId,
    String accountId,
    long newSessionVersion,
    Instant occurredAt
) {}

interface AccountSecurityRepository {
    AccountSecurityState lockByAccountId(String accountId);
    void updateSessionVersion(String accountId, long newVersion);
}

interface SessionRepository {
    void revokeAllOlderThanVersion(
        String accountId,
        long newVersion,
        Instant revokedAt
    );
}

interface RefreshTokenFamilyRepository {
    void revokeAllForAccount(String accountId, Instant revokedAt);
}

interface RevocationOutbox {
    void append(RevocationEvent event);
}

interface TransactionRunner {
    <T> T inTransaction(java.util.function.Supplier<T> work);
}

final class LogoutAllDevicesService {
    private final AccountSecurityRepository accounts;
    private final SessionRepository sessions;
    private final RefreshTokenFamilyRepository refreshTokens;
    private final RevocationOutbox outbox;
    private final TransactionRunner transactions;

    LogoutAllDevicesService(
            AccountSecurityRepository accounts,
            SessionRepository sessions,
            RefreshTokenFamilyRepository refreshTokens,
            RevocationOutbox outbox,
            TransactionRunner transactions) {
        this.accounts = accounts;
        this.sessions = sessions;
        this.refreshTokens = refreshTokens;
        this.outbox = outbox;
        this.transactions = transactions;
    }

    long revokeAll(String authenticatedAccountId, Instant now) {
        if (authenticatedAccountId == null
                || authenticatedAccountId.isBlank()
                || now == null) {
            throw new IllegalArgumentException("authenticated account and time are required");
        }

        return transactions.inTransaction(() -> {
            AccountSecurityState state =
                    accounts.lockByAccountId(authenticatedAccountId);
            if (state == null) {
                throw new IllegalStateException("account not found");
            }

            long newVersion = Math.addExact(state.sessionVersion(), 1);
            accounts.updateSessionVersion(authenticatedAccountId, newVersion);
            sessions.revokeAllOlderThanVersion(
                    authenticatedAccountId, newVersion, now);
            refreshTokens.revokeAllForAccount(authenticatedAccountId, now);

            outbox.append(new RevocationEvent(
                    java.util.UUID.randomUUID().toString(),
                    authenticatedAccountId,
                    newVersion,
                    now
            ));
            return newVersion;
        });
    }
}
```

Limitations of the example:

- `authenticatedAccountId` must come from the server-verified principal/session; never from the request body or query parameters.
- The endpoint calling the service needs CSRF protection if using cookies, reauthentication policy checks, authorization, and actor/session auditing.
- `TransactionRunner` must ensure all repositories and the outbox participate in a real database transaction.
- `revokeAllOlderThanVersion` must mark all old sessions, even those without refresh tokens.
- The token service must check the account session version before refreshing and when resource servers verify tokens/sessions.
- The outbox publisher needs retries, idempotency, and dead-letter handling; resource servers must have an SLA for cache/denylist updates.
- Including the current session in all-devices logout means the current cookie is also invalidated; the response must be sent before the client clears cookies.

## 15. Testing Logout All Devices

| Test Case | Expected Result |
|---|---|
| Account with multiple sessions across devices | All old sessions marked revoked |
| Current browser within revocation scope | Cookie deleted and next request must re-login |
| Another device's refresh token used post-revoke | Token endpoint rejects |
| Refresh token rotation concurrent with revoke-all | No descendant token issued after new version/revoke |
| Opaque access token revoked | Introspection/status returns inactive per SLA |
| Unexpired JWT after revoke | Resource server rejects via version, denylist, introspection, or designed mechanism |
| One instance cache holds stale state | Cache invalidated within SLA; sensitive actions verify authoritatively |
| Outbox publisher temporarily fails | Events retried; no events lost after database commit |
| Revoke event delivered twice | Consumer handles idempotently |
| Missing/invalid CSRF token | Endpoint rejects |
| Different account ID sent in body | Ignored or rejected; does not revoke another account |
| User not reauthenticated per policy | Step-up required or rejected |
| OIDC Back-Channel Logout Token invalid signature/audience | RP rejects token |
| OIDC/SAML logout fails on one side | Local session still revoked; downstream failure logged/retried |
| User logs out all devices while passkey remains valid | Passkey can still be used for a new login |
| Third-party OAuth grant not yet revoked | UI does not claim grant was revoked; handled via separate flow |
| Repeated revoke-all request | Idempotent result, does not restore sessions |
| Revoked session with token cached at API gateway | Gateway rejects after receiving new state per SLA |

### Auditing and Monitoring

Record account ID, current actor/session, timestamp, logout scope, count of revoked sessions/token families, and propagation outcomes. Never log cookies, raw session IDs, refresh tokens, or access tokens.

Monitor time from database commit until resource servers enforce revocation, count of sessions still active post-operation, outbox failures, refresh-token reuse, and anomalous `revoke-all` calls. These metrics verify that logout is genuinely enforced across the system.

## 16. Implementation Checklist

- [ ] Distinguished logout current session, this device, all devices, IdP logout, and revoke connected app.
- [ ] Have a server-side session registry or equivalent versioning/revocation mechanism.
- [ ] Revoke all sessions and refresh-token families of the account.
- [ ] Unexpired access tokens have revocation/validation mechanisms meeting SLA.
- [ ] JWT validation checks session/account version or denylist/introspection when needed.
- [ ] Check revocation state before issuing new tokens.
- [ ] Execute version update, session revocation, token revocation, and outbox in a consistent transaction.
- [ ] Consumers handle events idempotently, retry, and update caches within SLA.
- [ ] POST/DELETE endpoint has CSRF protection, authentication, and reauthentication policy.
- [ ] Account ID comes from the server-side principal; never trust client-supplied account IDs.
- [ ] Explicitly define whether to keep or revoke the current session.
- [ ] OIDC/SAML logout integration exists if needed, while local revocation still runs.
- [ ] UI explains passkeys/credentials and OAuth grants have separate lifecycles.
- [ ] Notifications, auditing, and recovery exist when users suspect account compromise.
- [ ] Tested refresh races, unexpired JWTs, stale caches, event failures, and partial logouts.

## 17. Summary

Logout from all devices revokes an account's login state across every device. It must be performed on the server via a session registry, account session version, or equivalent revocation mechanism, while handling refresh-token families and propagating state to resource servers. Deleting cookies in one browser is insufficient, and unexpired JWTs may continue to be accepted unless the system checks revocation status.

In multi-application environments, OIDC/SAML logout and OAuth token revocation coordinate across parties without replacing local session revocation. A sound design protects endpoints against CSRF, handles race conditions and distributed caches, provides auditing and notifications, and clearly explains that logging out sessions does not delete passkeys or third-party app authorizations.
