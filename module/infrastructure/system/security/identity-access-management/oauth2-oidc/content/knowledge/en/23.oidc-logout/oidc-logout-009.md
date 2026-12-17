# Why Logout Does Not Automatically Revoke All Access Tokens

Users often understand logout as "ending all access." In OAuth 2.0 and OpenID Connect (OIDC), logout can terminate several different states: the session at the application (Relying Party - RP), the SSO session at the OpenID Provider (OP), sessions on browsers/devices, grants issued to clients, refresh tokens, and already-issued access tokens. These states are related, yet they are not a single object. Consequently, clicking Logout in an application does not automatically cause every access token issued for every API to lose validity immediately.

A key reason is that access tokens can be verified independently at the Resource Server (RS). With JWT access tokens, the RS typically checks signature, issuer, audience, and expiration without querying the Authorization Server (AS) on every request. Once a token is issued, logging out at the RP or OP cannot alter the contents of a token sitting on a client or immediately inform every RS that the token was revoked. To make revocation take effect quickly, systems need state-checking mechanisms, denylists, introspection, distributed revocation events, or appropriately short access token lifetimes.

This lesson sits within general OAuth 2.0/OIDC scope for web apps, SPAs, native apps, APIs, and services; it does not depend on Java, Spring, or Spring Security. The goal is to properly distinguish logout layers, understand token revocation limits, and design verifiable revocation behavior.

## 1. Logout Has Multiple State Layers

In a system with RPs, an OP, an AS, and multiple RSs, a single login can create multiple independent states:

| State Layer | Managing Component | What Can Logout Do? | What Should Not Be Assumed |
| --- | --- | --- | --- |
| RP local session | Web app / backend | Delete or invalidate the application's session cookie and server-side session. | Does not automatically end the SSO session at the OP. |
| OP SSO session | Identity Provider / OpenID Provider | End the user's login session at the OP per supported capabilities. | Does not automatically erase all sessions across all RPs without coordination mechanisms. |
| Other browser/device sessions | Other browsers or apps | May receive logout signals if front-channel/back-channel or custom sync is implemented. | Not every tab, device, or app automatically knows the session ended. |
| Client grant/consent | AS/OP | Revoke granted permissions or related grants per policy. | Revoking a grant does not necessarily invalidate issued JWT access tokens at every RS immediately. |
| Refresh token/token family | AS | Reject subsequent refresh attempts and potentially revoke the related token family. | Does not erase copied tokens and does not guarantee issued access tokens are blocked immediately. |
| Access token | AS and RS | Can be revoked, introspected, or blocked via centralized/distributed state. | RSs verifying JWTs offline may keep accepting the token until expiration if they do not check state. |
| Business session at API | Application/API | Cancel tasks, sessions, or business permissions per custom policy. | Does not necessarily coincide with the OAuth/OIDC session. |

### 1.1. RP Session

The RP session is the user's login state at the currently used application. For example, a user logs into an HR portal with OIDC; the HR portal creates its own session cookie. When the user selects Logout, the RP can delete the cookie, invalidate the server-side session, and stop session-bound tasks.

This is the step the application must execute regardless of whether it sends a logout request to the OP. If it merely redirects to the OP while leaving the session cookie and server-side session intact at the RP, the user can return to the application and still be treated as logged in.

### 1.2. OP/SSO Session

The OP session is the SSO login session at the identity provider. When the RP requests RP-Initiated Logout, the OP may end the SSO session and redirect the user to a registered address. This affects whether the OP will continue authenticating the user silently on subsequent login attempts.

Ending the OP session does not mean every RP received a notification, every local cookie was cleared, or every access token was invalidated. Other RPs may keep local sessions until they naturally expire or receive a logout signal via a deployed mechanism.

### 1.3. Grants and Tokens

A grant represents the permissions the AS granted to a client. A refresh token allows the client to request new access tokens within the grant's scope. An access token is accepted by an RS to access APIs. A system may revoke a grant or refresh token without having an instantaneous mechanism to notify every RS that already-issued access tokens must be rejected.

Accordingly, logout UIs and operational documentation should state clearly which states logout terminates. Never promise "log out of all devices and revoke all tokens immediately" unless the system has mechanisms guaranteeing that outcome.

## 2. Why Can Access Tokens Remain Valid After Logout?

Access tokens are issued for RS consumption. Once issued, the AS and RS may operate independently. There are two common verification models:

- JWT access token: the RS verifies the signature and claims locally using trusted public keys, usually fetched from JWKS.
- Opaque access token: the RS calls token introspection or an equivalent state mechanism to ask the AS whether the token is still active.

The two models exhibit different revocation behaviors.

### 2.1. JWT Access Tokens Verified Offline

A JWT can embed issuer, audience, scope, subject, and expiration. Once the RS holds the appropriate public key, it can verify the signature and claims without calling the AS on every request.

Timeline example:

~~~text
10:00  AS issues JWT access token, exp = 10:30
10:05  User clicks Logout at RP
10:05  RP clears session cookie and ends local session
10:06  Client or RP requests refresh token revocation
10:07  Attacker still holds a previously captured copy of the access token
10:08  RS verifies signature, iss, aud, exp using local data
10:08  If RS does not check state/revocation, the token may still be accepted
10:30  Token expires per exp; RS rejects after this point
~~~

A JWT signature proves the token was signed by the issuer holding the corresponding key and its content has not been tampered with. The signature does not tell the RS that a logout event just happened at another RP. If the RS does not check token/grant state, a cryptographically valid JWT can still be accepted until expiration.

### 2.2. Opaque Access Tokens and Introspection

With opaque tokens, the RS typically calls the AS's introspection endpoint. The AS can return active/inactive status and associated info. If the AS revoked the token and introspection reflects the updated state, the RS can reject the token before its original expiration.

However, revocation effectiveness still depends on:

- Whether the RS introspects on every request or caches results.
- How long the cache TTL is and whether cache invalidation exists.
- How quickly the AS updates revocation state.
- Whether the RS can reach the AS and what policy handles connection failures.
- Whether other gateways/services use the same mechanism.

If an RS caches introspection responses for 5 minutes, a freshly revoked token may still be accepted during the cache lifetime. Thus, opaque tokens do not automatically guarantee instant revocation; they simply enable centralized state checking.

### 2.3. Logout Is Not a Default Broadcast Message

Deleting a cookie on one domain does not cause browsers to delete cookies on other domains. An RP ending its session does not automatically emit an event to all APIs. OAuth/OIDC have specific revocation and logout mechanisms, yet systems must implement, configure, and wire them together. No single default logout operation governs all states across the entire ecosystem.

## 3. Distinguishing Logout and Token Revocation

Logout is the action of terminating an interactive or application session. Token revocation is the action of asking the AS to invalidate tokens or related permissions. A product may execute both when a user clicks Logout, though that is an architectural and policy decision.

| Action | Primary Target | Expected Outcome |
| --- | --- | --- |
| RP local logout | RP session | Application cookie/session can no longer be used. |
| RP-Initiated Logout | OP session and RP/OP interaction | OP handles the request to end the SSO session per OIDC. |
| Front-Channel Logout | RP sessions in the browser | OP navigates/loads RPs' logout URIs via browser if supported. |
| Back-Channel Logout | RP sessions at the backend | OP sends a Logout Token to RP backends so RPs terminate related sessions. |
| OAuth token revocation | Access token or refresh token sent to revocation endpoint | AS invalidates tokens per deployed capabilities and policies. |
| Grant/consent revocation | Permissions granted to a client | AS prevents further use of grant/refresh tokens per policy. |
| Device/session management | Specific session or device | User/admin terminates the selected session. |

### 3.1. RP-Initiated Logout

OIDC RP-Initiated Logout allows an RP to redirect the user agent to the OP's logout endpoint, typically published via metadata. The request can carry parameters such as:

- `id_token_hint`: previously issued ID token, helping the OP identify the associated session/context.
- `post_logout_redirect_uri`: URI the RP wants the browser to return to after logout; the URI must be registered/checked per OP rules.
- `state`: value the RP uses to correlate the response/redirect with the initiated logout request.

Parameter support and requirements depend on the OIDC RP-Initiated Logout profile and the OP. The RP must still terminate its own local session without waiting for the OP to do it. `id_token_hint` is not an access token and not a command to revoke all user tokens.

### 3.2. Front-Channel Logout

Front-Channel Logout uses the browser as a notification channel to RPs. The OP can load an RP's front-channel logout URI inside the browser context so the RP clears the corresponding session.

Limitations:

- Browser privacy controls, third-party cookie blocking, and iframe restrictions can prevent notifications from arriving.
- Running logout in the browser does not guarantee all devices or backend sessions are updated.
- The RP must locate the related session and clear state safely.
- Front-channel logout must not be treated as proof that access tokens at all RSs have been revoked.

### 3.3. Back-Channel Logout

Back-Channel Logout allows the OP to send a Logout Token directly to the RP's back-channel logout endpoint. The RP verifies the Logout Token per OIDC Back-Channel Logout, then locates and terminates corresponding sessions, typically based on `sid` and/or `sub` alongside the issuer.

The advantage is independence from an open browser or third-party cookies. However:

- The RP must verify signature, issuer, audience, timestamps, and mandatory logout claims.
- The RP must process `jti` against duplicate execution and `events` per spec.
- The session store must be indexed to locate sessions by subject/session identifier.
- The Logout Token is merely a signal to terminate related OIDC sessions; it does not automatically replace OAuth token revocation or RS access token checks.

## 4. OAuth 2.0 Token Revocation Endpoint

RFC 7009 defines the token revocation endpoint. The client sends the token to revoke and an optional token type hint; the AS processes the request per policy and returns a result. The client must authenticate at the endpoint if required by client type/registration method.

Illustrative request example:

~~~http
POST /revoke HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
~~~

For public clients, client identification may differ; never embed shared client secrets into browser/mobile apps. Endpoints, client authentication methods, and parameters must follow AS metadata/documentation.

### 4.1. A Revocation Response Does Not Prove All RSs Stopped Accepting the Token

RFC 7009 uses a success response for revocation requests and is designed so clients cannot distinguish an already-invalid token from a freshly revoked one. Clients should not infer from the response that every cache, gateway, and RS across the system has updated state immediately.

Clarify explicitly:

- Whether the AS supports revoking refresh tokens, access tokens, or both.
- Whether revoking a refresh token revokes related tokens/token families.
- Whether the grant/consent is revoked alongside it.
- How already-issued self-contained access tokens are handled.
- How long revocation state takes to reach introspection caches and RSs.
- Which RSs verify offline and do not receive revocation events.

### 4.2. Revocation and Token Families

A refresh token may belong to a token family rotated across multiple refreshes. When revoking a refresh token, the AS may revoke the current token, refresh tokens in the same family, or the related grant. Exact semantics depend on the AS. Never assume revoking one token always terminates every session of the user across all clients.

If aiming to "log out this device," the token family/grant bound to that device must be identified. If aiming to "log out all devices," an intentional account/consent/grant administrative action is needed, along with the ability to find all related sessions/token families.

## 5. Mechanisms for RSs to Recognize Revoked Access Tokens

No single mechanism fits all architectures. Options are commonly combined:

| Mechanism | How It Works | Revocation Latency | Trade-off |
| --- | --- | --- | --- |
| Short access token lifetime | Wait for the token to expire shortly. | Up to roughly the token's remaining lifetime. | Increases token issuance frequency; does not block immediately. |
| Introspection | RS queries AS whether token is still active. | Per query timing and caching. | Depends on AS/network, increases latency. |
| Denylist/token status store | RS checks revoked token ID/JTI or reference. | Per store update latency. | Requires storage, synchronization, and data cleanup. |
| Event-driven revocation | AS emits revoke events to gateways/RSs. | Per message delivery and processing latency. | Requires handling retries, ordering, duplicates, and disconnections. |
| Centralized gateway enforcement | Gateway checks status before forwarding requests. | Per gateway cache/state. | Does not protect paths bypassing the gateway; still needs service policies. |
| Sender-constrained tokens | DPoP/mTLS binds tokens to client keys. | Not revocation; reduces ability to reuse stolen tokens elsewhere. | Requires key/proof management and does not solve every compromise scenario. |

### 5.1. Short Access Token Lifetimes

Short-lived tokens limit the window during which an exposed token can be used if no state-checking mechanism exists. This is a simple measure compatible with offline JWT verification.

A short lifetime is not revocation. If a token remains valid for 10 minutes, an attacker can keep using it during that window unless the RS adds state checks. Balance risk level, token issuance load, latency, and user experience.

### 5.2. Introspection per RFC 7662

Token introspection allows the RS to ask the AS about token state. The RS can receive `active: false` after the AS revokes the token or when the token is expired/unacceptable.

Conceptual response example:

~~~json
{
  "active": true,
  "iss": "https://identity.example.com",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1796400000,
  "client_id": "orders-portal"
}
~~~

When a token is revoked, the AS can return `active: false` on the next introspection call. However, if the RS caches `active: true` results, the token may remain accepted until the cache expires or is invalidated.

The introspection endpoint must be protected: the RS must authenticate, introspect only necessary tokens, transmit over TLS, rate-limit, and avoid logging raw tokens. End clients should not be authorized to call this endpoint on the RS's behalf.

### 5.3. Denylist or Token Status Store

For JWT access tokens, the AS/RS can use `jti` or a token reference for denylist lookups. Upon revocation, the AS records the identifier; the RS checks the denylist before accepting a token.

Design considerations:

- `jti` must be unique within the appropriate issuer scope and never used as a credential.
- Denylist entries must persist at least until token expiration.
- Determine how state is distributed across all RSs/regions.
- If caching the denylist, TTLs must align with revocation goals.
- Never log raw tokens; use safe identifiers/references.
- Decide fail-open vs. fail-closed behavior when the status store is unavailable based on risk level.

### 5.4. Event-Driven Revocation

The AS can emit events when a token, grant, refresh family, or user session is revoked. Gateways/RSs consume the events and update local state.

This is an architecture-driven mechanism, not something automatically present in every OAuth deployment. Ensure:

- Event producer authentication and transport channel protection.
- Events carry an ID, timestamp, issuer, and revoked entity type.
- Consumers are idempotent so duplicate events do not fail.
- Retries, dead-letter queues, and consumer lag monitoring are in place.
- State resynchronization exists after consumers go offline.
- Ordering or versioning prevents stale events from overwriting newer state.

If an RS misses an event, it may continue accepting tokens until another mechanism catches it. Thus, event delivery requires SLAs and disconnect testing.

## 6. Why Revoking a Refresh Token Does Not Mean Revoking an Access Token

Refresh tokens and access tokens have different purposes, usage locations, and lifecycles:

- Refresh tokens are sent to the token endpoint to obtain new access tokens.
- Access tokens are sent to the RS to access APIs.
- Revoking a refresh token blocks subsequent refreshes once the AS updates state.
- Already-issued access tokens may have been copied to clients, gateways, or caches and can be verified independently by RSs.

Example:

1. Client holds refresh token RT-1 and access token AT-1.
2. User logs out; RP revokes RT-1.
3. AS refuses to issue new access tokens from RT-1.
4. AT-1 is still unexpired and the RS verifies JWTs offline.
5. If the RS does not introspect or check state, AT-1 can continue being accepted until `exp`.

This does not make revocation pointless. Revoking the refresh token stops attackers from minting new tokens. To block already-issued access tokens, combine state checking or short lifetimes.

## 7. Logout by Client Architecture

### 7.1. Web Application Using a BFF

With a BFF, the browser usually holds only an opaque session cookie; access/refresh tokens stay on the backend.

Logout should:

1. Validate the logout request and enforce CSRF protection per cookie session design.
2. Invalidate the server-side session immediately at the BFF.
3. Send `Set-Cookie` to delete the cookie with the matching name/path/domain and attributes.
4. Revoke the refresh token/grant if policy requires.
5. Invoke RP-Initiated Logout if the user wants to end the OP SSO session.
6. Record outcome and revocation status; do not claim all access tokens are invalidated if RSs have not verified state.

Because the backend controls the session, the BFF can reject new requests even if downstream access tokens remain unexpired. However, if a token was leaked and used directly against another RS, local BFF logout is not enough to block it.

### 7.2. SPA Holding Access Tokens in the Browser

The SPA needs to:

- Remove access tokens, ID tokens, and refresh state from memory/storage.
- Stop refresh timers, background requests, and related workers.
- Call the revocation endpoint for the refresh token if supported and required by policy.
- Coordinate logout across other tabs using signals free of credentials.
- Redirect to OP logout if ending SSO is needed.

Clearing tokens from storage only removes the current app's copy. If a token was exfiltrated by XSS or malware, that copy still exists. Therefore, combine revocation, short access token lifetimes, and RS status checks based on risk.

### 7.3. Native Apps and Devices

Native apps must delete tokens from secure storage, halt background tasks, and call revocation when possible. If the user selects "log out this device," the AS needs a way to bind token families/sessions to the device to revoke the exact scope. If a device is lost, users should have a device management page on another trusted device to end sessions and revoke related grants.

Apps cannot be assumed able to call the revocation endpoint when uninstalled, offline, or wiped. Thus, server-side expiry, inactivity timeouts, and remote session management remain essential.

### 7.4. Workload / Service-to-Service

Workloads typically lack browser sessions. "Logout" may mean stopping a process, clearing runtime credentials, or ending a job; those actions do not automatically revoke client credentials, grants, or issued access tokens.

When a workload is decommissioned or credentials leak:

- Disable the client or revoke credentials per AS procedures.
- Revoke refresh tokens/grants if the workload uses refresh tokens.
- Revoke or block issued access tokens per system capabilities.
- Update RS/gateway policies and workload allowlists.
- Rotate keys/certificates/secrets under controlled procedures.
- Inspect audits to identify requests occurring after the incident timestamp.

## 8. Front-Channel and Back-Channel Logout Do Not Replace Revocation

OIDC logout protocols focus on terminating sessions at the OP/RP. They do not specify that all OAuth access tokens must be revoked and immediately rejected by all RSs.

| Mechanism | Can End RP Session? | Can Request OP to End SSO Session? | Guarantees Access Tokens Blocked at All RSs? |
| --- | --- | --- | --- |
| RP local logout | Yes | Not necessarily | No |
| RP-Initiated Logout | RP handles local session itself; OP processes logout request | Yes, per OP support | No |
| Front-Channel Logout | Can notify RPs via browser | Is an OP logout-coordination mechanism | No |
| Back-Channel Logout | Yes, via server-to-server Logout Token | Is an OP-to-RP notification mechanism | No |
| OAuth token revocation | Does not automatically clear RP sessions | Does not automatically end browser SSO sessions | Only when RSs can recognize revocation state |

RPs must implement both session logout and proper token lifecycles. Never substitute Front-Channel/Back-Channel Logout for RFC 7009 when the goal is token revocation; likewise, never substitute token revocation for deleting RP sessions and cookies.

## 9. Logging Out One Device vs. Logging Out All Devices

These two operations have different scopes:

- **Log out this device:** ends the RP/device session and token family linked to the current device.
- **Log out all devices:** ends all user sessions/device sessions, revokes grants/token families per policy, and updates state across RSs.

To execute accurately, the AS/RP needs an inventory or mapping across user, client, device, session ID, grant, and token family. Not every provider offers a standardized device list or revoke-all endpoint; dedicated administrative APIs may be needed.

### 9.1. Device-Scoped Token Families

If each device has its own token family, revoking the laptop's family can keep the phone session active. If the AS shares one grant/family across multiple devices, revocation can have broader impact. Verify provider semantics and test in staging.

### 9.2. Centralized Session Management

Device management pages should show at minimum the device/application name, last activity timestamp, and revocation action. Avoid displaying raw tokens, session cookies, or identifiers directly usable to hijack sessions. Revoke actions require appropriate confirmation and auditing.

## 10. Revocation Latency and Propagation

An "immediate revocation" goal should be defined by the maximum time a revoked token can remain accepted. For example:

| Component | How State Is Checked | Possible Latency |
| --- | --- | --- |
| AS token endpoint | Checks refresh token/grant on refresh | State updates once the revoke transaction commits. |
| Introspection service | Returns active/inactive | Cache, replication, or consistency delay. |
| API gateway | Caches token/JWT validation or status | Cache TTL, event consumer lag. |
| RS service A | Offline JWT verification | Potentially until `exp` if lacking denylist/status check. |
| RS service B | Per-request introspection | Depends on service latency and caching. |
| RS service C | Event-driven denylist | Depends on event delivery/consumer availability. |

### 10.1. Defining a Revocation SLA

An operational requirement must specify:

- Token types to revoke: refresh, access, family, or grant.
- Scope: one device, one client, one user, or entire organization.
- RSs/gateways that must receive the state.
- Maximum duration before all RSs reject the token.
- Behavior when the AS, message bus, or status store is unavailable.
- How post-revocation state is verified.

Never claim instant revocation without measuring propagation across all reachable access paths.

### 10.2. Fail-Open vs. Fail-Closed

If an RS cannot check token state, the decision depends on risk:

- Fail-closed: reject requests when state cannot be verified; increases security at the cost of availability.
- Fail-open: temporarily accept tokens based on signature/expiration; increases availability but risks accepting revoked tokens during dependency outages.

There is no universally right default for all APIs. For financial transactions or highly sensitive data, fail-closed may be more appropriate. For lower-risk APIs, short TTLs or bounded fallbacks may be acceptable. Document the decision as policy and test it.

## 11. Role of Key Rotation and JWKS

A common misconception is that rotating the signing key revokes all issued JWT access tokens. In reality:

- RSs may cache JWKS and retain old keys in cache.
- The issuer may keep publishing the old key during an overlap period so existing tokens still validate.
- Removing a key from JWKS causes *all* tokens signed with that key to be rejected after caches refresh, not just one user's token.
- Key rotation has broad blast radius and can cause outages if done improperly.
- An RS may not fetch new JWKS immediately or may enforce its own cache/refresh policy.

Key rotation is a key management measure and an incident response control when a signing key is compromised, not a routine user logout mechanism. Never rotate the entire signing key just to end a single user session. Use token revocation/session state or appropriate token lifetimes for that goal.

## 12. Auditing and Observing Logout/Revocation

Systems should record necessary events to verify which layers logout actually affected:

- RP local session terminated.
- OP logout request initiated/completed or failed per provider.
- Front-channel/back-channel logout received and verification succeeded/failed.
- Refresh token/grant revocation requested/result.
- Token family/session/device revoked.
- Introspection returned inactive.
- RS/gateway updated denylist or processed revocation event.
- Request rejected due to revoked/expired token.

Audits should contain issuer, client ID, subject reference, session/family reference, event ID, timestamp, correlation ID, and outcome. Never write raw access tokens, refresh tokens, ID tokens, session cookies, or Logout Tokens into regular logs.

### 12.1. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Logout request success/failure | Measures session termination at RP/OP. |
| Revocation request success/failure | Tracks revoke requests at the AS. |
| Time to inactive at introspection | Measures time from revoke until introspection reports inactive. |
| Revocation event delivery lag | Measures event distribution delay to gateways/RSs. |
| Rejected revoked-token count | Number of requests blocked due to revoked state. |
| Active sessions per user/client/device | Supports session control and anomaly detection. |
| Logout propagation coverage | Percentage of RSs/gateways that received updated state. |

Do not infer system-wide success solely from the RP returning HTTP success at its logout endpoint. Measure state at the target layers.

## 13. End-to-End Example: Logging Out of a Shopping Portal

A browser app uses OIDC to log in at an OP. The RP creates its own session cookie; its backend holds the refresh token. The orders API accepts JWT access tokens valid for 10 minutes and verifies them offline.

When the user clicks Logout:

1. The RP invalidates the server-side session and clears the cookie.
2. The RP sends a revocation request for the refresh token per policy.
3. The RP redirects to the OP logout endpoint to end the SSO session if the user chooses.
4. The OP processes logout; other RPs may receive Back-Channel Logout if registered.
5. The orders API may still accept the old JWT access token until `exp` if it does not introspect/check a denylist.
6. If security requirements demand immediate blocking, the AS/RS must have state-checking mechanisms or confirmed propagation of events/denylists.

This example shows logout can be complete at the RP while old access tokens remain accepted at the RS. This is predictable behavior from an offline-verification architecture, not necessarily an implementation bug. The bug occurs when a product promises instant revocation without mechanisms to enforce and verify that commitment.

## 14. Common Pitfalls

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| Treating RP logout as revoking all tokens | Issued access tokens may still be accepted by RSs. | Separate local session logout, OP logout, grant, and token revocation. |
| Clearing only browser cookies | Server-side sessions may stay active or stolen cookies remain usable. | Invalidate sessions server-side and clear cookies. |
| Logging out OP only, without clearing RP session | App may still treat the user as logged in. | Terminate RP sessions independently. |
| Revoking refresh token without checking access token | Old JWT access tokens remain valid until `exp`. | Use introspection, denylist/events, or short TTLs as required. |
| Assuming Front-Channel Logout reaches all RPs | Browser privacy controls can block notifications. | Use Back-Channel Logout when server-to-server reliability is needed and verify results. |
| Treating Back-Channel Logout as token revocation | RSs can continue accepting access tokens. | Pair session logout with OAuth revocation/status checks. |
| Treating RFC 7009 response as proof of system-wide update | Caches and offline RSs may not yet have the updated state. | Measure propagation and test at RSs. |
| Using key rotation to log out one user | Causes broad impact and potential outages. | Revoke specific grants/token families or session states. |
| Failing to distinguish single-device vs. all-device revocation | Over-revocation or missed sessions. | Manage user-client-device-session-family mappings. |
| Caching introspection for too long | Revoked tokens remain accepted during the cache window. | Set TTLs per SLA and use invalidation/events. |
| No revocation auditing | Cannot prove which layers logout affected. | Log events/references/correlation IDs and propagation metrics. |
| Logging raw tokens for troubleshooting | Logs become a stealable credential store. | Use token references/hashes and redaction. |

## 15. Design and Testing Checklist

**Logout Layering**

- [ ] RP local sessions are invalidated on the server on logout.
- [ ] Cookies are cleared with matching attributes and scope.
- [ ] OP SSO logout is invoked when requested and supported by the provider.
- [ ] Front-Channel/Back-Channel Logout is implemented per profile if needed.
- [ ] Single-device logout and all-device logout have clear scopes.

**Token Revocation**

- [ ] Identify which refresh tokens, access tokens, and grants the AS supports revoking.
- [ ] Verify token family/reuse semantics per provider.
- [ ] Determine how long already-issued access tokens remain accepted.
- [ ] If fast revocation is needed, choose introspection, denylist, or event-driven state.
- [ ] Set access token lifetimes aligned with risk levels.
- [ ] Never treat key rotation as a routine logout mechanism.

**Resource Servers and Propagation**

- [ ] Identify which RSs verify JWTs offline and which use introspection.
- [ ] Measure cache TTL, replication lag, and event delivery lag.
- [ ] Establish an SLA for the maximum time revoked tokens remain accepted.
- [ ] Define fail-open/fail-closed behavior when status dependencies fail.
- [ ] Test revoked tokens across all gateway/API paths.
- [ ] Provide a resync mechanism when RSs miss revocation events.

**Audit and Experience**

- [ ] Log RP logout, OP logout, token revocation, and RS propagation separately.
- [ ] Never log raw tokens, cookies, or Logout Tokens.
- [ ] UI clearly states whether the current logout applies to this device or all devices.
- [ ] Provide a session/device management page if required by the product.
- [ ] Do not claim "instant revocation of all tokens" without technical verification.

OIDC logout ends interactive sessions via RP/OP mechanisms; OAuth token revocation handles tokens/grants at the AS; Resource Servers need ways to recognize revocation state. Offline-verified JWTs can remain valid until expiration if the RS does not check state. Design logout in layers, clarify scope and revocation SLAs, combine session termination with revocation/introspection or denylists/events when needed, and test propagation times across all RSs.
