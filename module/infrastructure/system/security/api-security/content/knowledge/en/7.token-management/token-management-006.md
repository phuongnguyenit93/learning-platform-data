# Revocation, introspection, and logout

A validly issued access token must not be trusted indefinitely. A user may log out, an account may be locked, a refresh token may be stolen, permissions may change, or a device may be lost. Systems need ways to stop credentials from being accepted and ways for APIs to know whether a current token is still valid.

Three commonly used mechanisms are **revocation**, **introspection**, and **logout**:

- **Revocation** asks the authorization server to revoke a token or related credential.
- **Introspection** lets a resource server ask the authorization server about a token's current status.
- **Logout** ends the login session at an application or Identity Provider (OP), and may also trigger token revocation depending on the architecture.

They are related, not synonymous. Deleting a browser cookie does not automatically revoke access tokens; revoking a refresh token does not necessarily invalidate JWT access tokens already held by a client immediately; introspection works only if APIs actually call it and handle the result properly.

## 1. Why are revocation, introspection, and logout needed?

Tokens are typically issued so clients can call APIs without re-authenticating on every request. This pattern is convenient and scalable, but creates an operational question: if a token leaks or permissions change before expiration, how does the system stop accepting it?

Common scenarios:

- A user clicks **Log out** on a shared device.
- An employee leaves the organization or an administrator disables an account.
- A user changes their password or authentication method after an incident.
- A refresh token is stolen and shows signs of use from another device.
- An API key or client credential is leaked.
- Roles, scopes, or tenant permissions are revoked.
- A login session must be terminated across all devices.
- A service must verify that an opaque token is still active before serving a sensitive request.

If a system relies solely on an access token's `exp`, issued tokens may continue being accepted until expiration even after the user logs out or the account is disabled. That trade-off may be acceptable in some low-risk systems, but it must be an explicit decision.

### 1.1. Distinguishing the three mechanisms

| Mechanism | Who performs it? | Purpose | Example |
|---|---|---|---|
| Revocation | Client requests authorization server; authorization server updates token state | Make a token or token family unacceptable | Revoking a leaked refresh token |
| Introspection | Resource server calls authorization server | Inspect token status and metadata | API asks whether an opaque token is still `active` |
| Logout | User, RP/client, or OP initiates per protocol | End login session and update session state | Clear local session, redirect to OIDC end-session endpoint |

A well-designed logout flow may invoke revocation, yet not every logout revokes every token in every system. A token verified offline lacks centralized state; in that case, another mechanism is needed if revocation before `exp` is required.

## 2. Token lifecycle and states to manage

Tokens typically pass through phases: issuance, usage, refresh, revocation, and expiration. Refresh tokens and access tokens have distinct roles, so their states must be managed separately.

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: token accepted
    ACTIVE --> REFRESHED: refresh succeeded / new token issued
    ACTIVE --> REVOKED: revoked or compromise detected
    ACTIVE --> EXPIRED: expired
    REFRESHED --> ACTIVE: new access token
    REVOKED --> [*]
    EXPIRED --> [*]
```

This diagram is simplified; in practice, refresh token rotation can produce a token family with multiple versions. An old token may transition to a consumed state rather than only `REVOKED`, and reusing an old token can trigger revocation of the entire family.

### 2.1. Access tokens

Access tokens are sent to resource servers to access APIs. They generally have shorter lifetimes than refresh tokens and are constrained by audience, scopes, or permissions. An access token may be:

- **JWT/self-contained token:** resource servers can verify signature and claims offline without querying the authorization server on every request.
- **Opaque/reference token:** a string carrying no directly readable claims; resource servers typically use introspection or a state-lookup mechanism to verify it.

JWTs reduce network dependency on the request path, but are harder to revoke immediately if resource servers check only signatures and expiration. Opaque tokens simplify centralized state management, yet introspection adds dependency, latency, and availability requirements.

### 2.2. Refresh tokens

Refresh tokens are used to request new access tokens and are generally never sent to resource APIs. They carry high value because anyone possessing a refresh token can keep obtaining access tokens within the granted scope.

Refresh tokens need stronger protection than access tokens:

- Send only to the authorization server's token endpoint over TLS.
- Bind to the client, user/session, and appropriate scope/resource policy.
- Enforce idle and absolute lifetimes or equivalent lifecycle policies.
- Use rotation and reuse detection for public clients where supported.
- Support revoking an individual token or an entire token family.
- Never write tokens to logs, URLs, analytics, or error reports.

### 2.3. Application sessions and Identity Provider sessions

An OIDC system typically has at least two session states:

- **RP session:** the relying party application's session, such as a login cookie at `shop.example`.
- **OP session:** the login session at the OpenID Provider/Identity Provider, such as an SSO session at `identity.example`.

Closing an RP session does not automatically close an OP session. A user may log out of one application while remaining signed in at the IdP and other applications. Conversely, an OP session may end while an RP still retains a local session if it does not receive or process a logout notification.

## 3. Revocation per RFC 7009

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to ask the authorization server to revoke a token. The endpoint is typically published in authorization server metadata or implementation documentation.

Example request:

```http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-value>&token_type_hint=refresh_token
```

`token_type_hint` is a hint about the token type, such as `access_token` or `refresh_token`; the authorization server must not rely on the hint as definitive proof of token type. Client authentication depends on client type and authorization server policy. Never place tokens in query strings because URLs are frequently recorded in logs and intermediaries.

### 3.1. What does the revocation endpoint do?

Upon receiving a request, the authorization server must:

1. Authenticate the client via the configured mechanism if required by the endpoint.
2. Validate the request and token parameter.
3. Identify which client/user/session owns the token and whether the caller is authorized to revoke it.
4. Mark the token or associated state as revoked/inactive.
5. Apply policy to related tokens, such as the refresh token family or grant.
6. Record required audit events without storing the raw token.

Per RFC 7009, a `200 OK` success response is returned even if the token was already revoked or is invalid/unrecognized. This keeps the endpoint idempotent and avoids creating an oracle allowing callers to probe whether a token exists. Client authentication errors or malformed requests may still return protocol errors.

Example response:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

Clients must not interpret `200` as proof that the token definitely existed. It means the authorization server processed the request according to revocation endpoint semantics.

### 3.2. Revoking access tokens and refresh tokens

When revoking a refresh token, the authorization server may need to invalidate the related token family or grant per policy. Revoking a refresh token prevents the client from obtaining new access tokens, yet already-issued access tokens may remain valid until `exp` if resource servers verify offline.

RFC 7009 further specifies the relationship among tokens under the same authorization grant: when revoking a refresh token, the authorization server **SHOULD** revoke access tokens issued based on that same grant if the server supports revoking access tokens. When revoking an access token, the server **MAY** revoke related refresh tokens. Specific implementation behavior must still be verified because resource servers validating JWTs offline may not notice the new state without introspection, denylists, or state checks.

When revoking an opaque access token, resource servers can detect its inactive state via introspection or server-side state. For JWT access tokens, the outcome depends on how resource servers check revocation: if they verify only signature and `exp`, they will not automatically know the token was revoked.

Therefore, when designing logout or incident response, explicitly state which token types are included in "revoking tokens" and how quickly APIs observe the change.

### 3.3. Revoking token families

With refresh token rotation, each successful refresh issues a new refresh token and marks the old one as used. These tokens are linked into a family/session. If an old token reappears, it may indicate the token was copied and used concurrently.

A common policy is revoking the entire family when reuse is detected. This may force the user to log in again on that device, but prevents an attacker from continuing to refresh. Store family relationships, consumed token states, and reuse events securely.

Not every failed refresh proves compromise. A client may retry due to a timeout and inadvertently resend an already-rotated token. Design idempotency/grace behavior carefully, without opening a wide reuse window that defeats rotation.

## 4. Introspection per RFC 7662

OAuth 2.0 Token Introspection (RFC 7662) lets a resource server ask the authorization server about a token's current state. This is a common choice for opaque/reference tokens, though it can also be used for JWTs if the architecture wants centralized status checks.

Example request:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-value>&token_type_hint=access_token
```

The introspection endpoint generally requires resource server/client authentication so arbitrary callers cannot query token states. The authorization server returns token metadata according to defined permissions and profiles.

### 4.1. The `active` response

Example active token:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "client_id": "web-store",
  "username": "user-42",
  "token_type": "Bearer",
  "exp": 1795005000,
  "iat": 1795001400,
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://identity.example.com"
}
```

Example inactive token:

```json
{
  "active": false
}
```

The resource server may trust metadata only after calling an authenticated introspection endpoint over a secure channel and validating the response against contract. `active: true` does not automatically authorize every object; the API still needs to verify audience, scopes, permissions, tenant, and object-level authorization per policy.

### 4.2. When is a token considered active?

The authorization server determines `active` state from policy and token management data. Criteria may include that the token was issued, has not expired, has not been revoked, belongs to a valid client/grant, and satisfies required conditions.

The resource server should verify attributes relevant to the API, such as:

- `active` must be `true`.
- `aud` matches the current resource server or API if provided by the profile.
- `iss` is a trusted issuer.
- `exp` has not passed if returned.
- `scope` or permissions satisfy the requested action.
- `client_id`/`sub` align with principal type and policy.

Do not assume every authorization server returns the exact same set of claims. Standardize the introspection profile between issuer and resource servers.

### 4.3. Introspection and caching

Calling introspection on every request reflects revocation status faster, but adds network calls and dependency on the authorization server. Many systems cache introspection results briefly.

Cache TTL introduces a trade-off:

- Long TTLs reduce load and latency, but revoked tokens may still be accepted during the TTL window.
- Short TTLs detect revocation faster, but raise load and sensitivity to outages.
- Never cache longer than the token's remaining lifetime.
- Event-driven cache invalidation may be needed when tokens/sessions are revoked.
- Cache keys must use a safe token fingerprint or appropriate internal key; never put raw tokens into logs or metrics.

For example, if an introspection cache has a 60-second TTL, a token revoked immediately after being cached as active may still be accepted for up to nearly 60 seconds, depending on refresh and invalidation design. This must be an explicitly accepted risk bound, not an overlooked detail.

### 4.4. When the introspection endpoint fails

If the authorization server does not respond, the resource server must have a clear failure policy. For sensitive APIs, fail closed is usually preferred: without a fresh verification result, reject or temporarily decline requests. Some systems may use cached results within a defined stale TTL; never fall back to trusting unverified tokens.

Apply timeouts, circuit breakers, bounded connection pools, and monitoring. The introspection endpoint is a critical security dependency; without proper capacity and HA design, it can become a bottleneck for the entire API.

## 5. JWT revocation and design options

JWT access tokens can be verified offline via signatures and claims. This provides performance and independence benefits, yet self-contained tokens do not automatically know the latest revocation state.

Common options:

| Approach | How it works | Trade-off |
|---|---|---|
| Short-lived access token | Wait for token expiry; revoke refresh token to stop new issuances | Simple, but not immediate revocation |
| Introspection | API queries authorization server for token status | Centralized, adds latency and dependency |
| Denylist by `jti` | API checks whether token ID is in a revoked list | Selective revocation; requires distributed store/cache and TTL |
| Token/session version | Compare token version against current user/session version | Revokes per user/session; requires state lookup |
| Signing key rotation | Remove a signing key to invalidate all tokens signed with it | Broad blast radius; unsuitable for revoking a single token |

### 5.1. Short-lived access tokens

A common design uses short-lived access tokens paired with protected, revocable refresh tokens. On logout, the client deletes the access token from storage and the server revokes the refresh token/session. Already-issued access tokens may continue working until `exp` if resource servers do not check centralized state.

Lifetimes must balance risk and user experience. Too long increases the abuse window; too short increases refresh traffic and IdP dependency. No single TTL fits every application.

### 5.2. Denylist by `jti`

If JWTs carry a unique `jti` claim, the authorization server can publish revocation events so resource servers add `jti` to a denylist. APIs check the denylist after verifying signature and claims.

Considerations:

- Trust `jti` only after the token has been verified.
- Denylist entries must persist at least until the token expires.
- Use distributed storage and consistent invalidation across instances.
- Never use raw tokens as keys; use an appropriate identifier/fingerprint.
- Have a fallback plan when the denylist store fails or is unreachable.

Denylists enable revoking individual tokens, yet introduce a state lookup on the request path, partially trading away JWT offline benefits.

### 5.3. Token version or session version

A user or session can maintain a `tokenVersion` or `sessionVersion`. Tokens carry the version at issuance; APIs compare it against the current version in a store. On logout-all-sessions, password change, or account lockout, the server increments the version so old tokens no longer match.

This works well when revoking many tokens per user or session, though it requires a cache or database lookup. If versions are cached for long periods, revocation is delayed accordingly. Define clearly whether versioning applies per user, per session, or per client.

### 5.4. Do not use signing key rotation for routine single-token revocation

Rotating or removing a signing key rejects many JWTs simultaneously. It is an emergency measure when a private signing key is compromised or must no longer be trusted—not a default mechanism to log out one user. Doing so can disrupt all clients and services using tokens signed by that key.

## 6. Application logout: ending local sessions

In web applications using session cookies, logout must invalidate the server-side session and clear the client-side cookie. Simply deleting the cookie in the browser is insufficient if the session ID was copied or an attacker already holds a copy.

A local logout flow:

1. Authenticate the current session.
2. Mark the session ID or session record as revoked/invalid in the session store.
3. Revoke associated refresh tokens or token families if used by the architecture.
4. Clear the cookie via `Set-Cookie` matching the original name, path, and domain while preserving security attributes.
5. Invalidate related caches/session state and record an audit event.
6. Redirect the user to a signed-out page or return an appropriate response.

Example:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Cookies must be cleared using attributes matching the original cookie. If sessions are stored in Redis or a database, delete or mark state server-side so old cookies stop working.

### 6.1. Logout and CSRF

If a logout endpoint relies on automatically sent cookies, evaluate CSRF and unwanted cross-site requests. Logout CSRF is usually less severe than financial actions, yet it can cause disruption or aid phishing. For endpoints modifying session or token state, apply CSRF protections appropriate to the cookie/session architecture.

Logout endpoints should have clear, idempotent semantics: repeated calls must not create security errors or restore sessions. Avoid using `GET` for logout actions whenever possible, as prefetches or crawlers can trigger unintended `GET` requests.

## 7. Logout with OpenID Connect

In OIDC, an application is typically the Relying Party (RP), and the Identity Provider is the OpenID Provider (OP). RP-Initiated Logout allows the RP to redirect the user to the OP's logout endpoint to end or request ending the OP session.

### 7.1. RP-Initiated Logout

The RP can obtain `end_session_endpoint` from OpenID Provider metadata. Logout requests may include:

- `id_token_hint`: a recent ID token so the OP identifies the relevant session/user.
- `post_logout_redirect_uri`: a pre-registered URI to redirect the user back to after logout.
- `state`: a value generated by the RP to correlate the response/redirect with the logout request.
- `client_id`: may be used per profile/implementation, especially when `id_token_hint` is omitted.

Illustrative example:

```http
GET https://identity.example.com/logout?
  id_token_hint=<id-token>&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Fsigned-out&
  state=<random-state>
```

`post_logout_redirect_uri` must be validated against registered URIs. Never accept arbitrary client-supplied redirect URLs, as that enables open redirects or sending users to phishing pages.

RP-Initiated Logout can use GET or POST depending on OP support. With GET, `id_token_hint` appears in the URL and risks appearing in access logs, browser history, or telemetry; redact at proxies/logs and avoid sending such URLs to analytics or third parties. Using a POST form when supported by the OP reduces token exposure in URLs, though requests and logs must still be protected.

The RP should terminate its local session and clear cookies before or during the logout redirect flow, depending on architecture. Upon returning, the RP verifies `state` if response/redirect binding applies per profile.

### 7.2. Logging out at the OP does not automatically revoke all access tokens

Ending the OP session may force interactive sign-in on the next SSO attempt, yet it does not automatically guarantee all issued access tokens are revoked immediately. Tokens may remain valid under `exp`, introspection state, or authorization server policy.

If logout must also revoke tokens, the RP needs to call the revocation endpoint or session/token management mechanisms provided by the authorization server. Explicitly specify which tokens are revoked: refresh tokens, access tokens, token families, or grants. Never promise "logged out everywhere" if only local cookies were cleared.

## 8. Front-channel logout and back-channel logout

OIDC defines mechanisms for the OP to notify RPs when a session ends. Two common approaches have distinct traits.

| Mechanism | Notification method | Advantages | Limitations |
|---|---|---|---|
| Front-channel logout | OP navigates or loads RP logout URLs via browser | Can leverage browser session/context | Depends on browser, iframe/cookie policies, and pages actually loading |
| Back-channel logout | OP sends a Logout Token directly to RP endpoint server-to-server | Does not depend on open browser pages | Requires server-to-server endpoint, Logout Token verification, and session mapping |

### 8.1. Front-channel logout

Front-channel logout typically uses the browser to notify RPs. Each RP must identify the corresponding session and end its local session. However, browsers may block third-party cookies, iframes, or cross-site content; users may close tabs or lose connectivity. Therefore, do not rely solely on front-channel logout when guaranteed server-side session revocation is needed.

### 8.2. Back-channel logout

Back-channel logout enables the OP to send a Logout Token to an RP endpoint over a server-to-server channel. The RP must verify the Logout Token per the OIDC Back-Channel Logout specification, including signature, issuer, audience, timestamps, and required claims/events.

Logout Tokens typically carry session/user correlation claims such as `sid` and/or `sub`, alongside the back-channel logout event claim. The RP uses verified values to locate and invalidate matching local sessions. Per the Back-Channel Logout specification, the token must include required claims such as `iss`, `aud`, `iat`, `jti`, `events`, and at least one of `sid` or `sub`; `nonce` must not be present. Never accept a plain POST containing only `userId` or `sid` sent by a caller without a valid Logout Token.

Principles:

- Verify issuer and audience match the RP.
- Verify signature using trusted OP keys and support key rotation.
- Check claims/events per specification; Logout Tokens have distinct rules and should not blindly reuse standard ID token validators.
- Require mandatory claims and reject Logout Tokens containing `nonce`.
- Verify `iat`, `jti`, and replay protection per policy.
- Map `sid`/`sub` to local sessions; revoke only the appropriate scope.
- Handle idempotently if the same Logout Token is delivered again.
- Record audits without logging raw tokens.

## 9. Logout all sessions and device management

Many applications offer "Log out of all devices" or a session management page. To implement this properly, the system must store relationships among user, session, refresh token family, and client/device.

A session record might include:

```text
sessionId
userId
clientId
createdAt
lastSeenAt
authTime
authenticationMethods
deviceLabel (if available and permitted to store)
status
refreshTokenFamilyId
```

Never store raw access/refresh tokens in session listings displayed to users. Use session IDs or internal identifiers, fingerprints, and minimal metadata.

### 9.1. Logging out one device

When a user logs out a single device, the server revokes the corresponding session/refresh token family, clears cookies/sessions on the current device if it is the active one, and publishes events so resource servers update caches/denylists as needed.

### 9.2. Logging out all devices

A logout-all flow may:

1. Verify current authentication and require step-up if policy mandates.
2. Increment session/token version or mark all active sessions as revoked.
3. Revoke associated refresh token families.
4. Publish invalidation events to interested services.
5. Terminate the current device's local session.
6. If needed, initiate OP logout or revoke grants per OIDC/OAuth mechanisms.
7. Record audits and notify the user.

If access tokens are offline-verified JWTs, logout-all may not immediately invalidate JWTs held on other devices unless APIs check version/denylist/introspection. Clearly document revocation propagation delay or use centralized state checks for sensitive APIs.

## 10. Propagating revocation state across multiple resource servers

In microservice architectures, the authorization server may revoke a token while multiple API instances still hold caches or self-verify JWTs. A mechanism is needed to propagate state changes.

An architecture may look like:

```mermaid
flowchart LR
    C[Client / User] --> AS[Authorization Server]
    AS -->|Revoke token/session| DB[(Token / Session Store)]
    DB --> EVT[Revocation Event / Outbox]
    EVT --> R1[Resource Server A]
    EVT --> R2[Resource Server B]
    EVT --> GW[API Gateway]
    R1 --> CACHE1[Local denylist/cache]
    R2 --> CACHE2[Local denylist/cache]
    GW --> CACHEG[Gateway cache]
```

Options:

- Direct or cached introspection.
- Event-driven invalidation to gateways/resource servers.
- Shared denylist/session store.
- Token/session versions checked via distributed cache.
- Short-lived access tokens to bound exposure if events are delayed.

### 10.1. Revocation events must be idempotent and reliable

Events may be duplicated, arrive out of order, or be delayed. Consumers should handle them idempotently by event ID/session/token identifier, tracking versions or timestamps so stale states never overwrite newer states.

If writing revocation state and publishing events are not atomic, use a transactional outbox: write token/session changes and events within the same database transaction, then let a worker publish events. Consumers should implement appropriate retries and dead-letter handling.

Never put raw access tokens or refresh tokens onto an event bus. Events only need internal identifiers, token family/session IDs, user/client references, event types, and timestamps.

### 10.2. Propagation lag

Define a revocation target—for instance, revoked tokens must be rejected within at most N seconds across sensitive APIs. Measure latency from revocation until every resource server enforces the new state.

If a service loses connectivity to the event bus or cache invalidation, provide self-healing: event replay, version checks, snapshot refresh, or introspection. Never assume every node always receives every event exactly once and in order.

## 11. Processing order for logout or credential revocation

A secure logout/revocation workflow must avoid windows where the client can keep using a session after the UI reports logout succeeded.

Reference order for a web app:

1. Authenticate the logout request and identify the local session.
2. Mark the server-side session as revoked so subsequent requests are no longer accepted.
3. Revoke refresh tokens/token families and related grants if required by policy.
4. Publish invalidation events or update shared state.
5. Clear browser cookies/sessions with matching attributes.
6. Redirect to RP/OP logout if SSO logout is needed.
7. Record audits and return a response without leaking credentials.

Exact order depends on protocol and UX. If calling OP logout first, the browser might be navigated away or closed mid-flow before the RP ends its local session. Therefore, local sessions must be reliably invalidated server-side rather than depending solely on a browser callback.

## 12. Protecting revocation, introspection, and logout endpoints

These endpoints directly affect authentication state and must be protected as sensitive endpoints.

### 12.1. Revocation endpoint

- Authenticate clients as required by the authorization server.
- Verify the token belongs to the client or grant the caller is authorized to revoke.
- Support idempotency per RFC 7009 semantics.
- Do not reveal whether a token exists via the response.
- Rate limit requests and audit by client/token identifier.
- Never log raw tokens or place tokens in URLs.

### 12.2. Introspection endpoint

- Allow only authorized resource servers/clients to call it.
- Verify the caller is authorized to introspect the matching token type/issuer.
- Limit returned data scope; omit unnecessary sensitive claims.
- Protect with TLS and appropriate client authentication.
- Apply rate limiting, timeouts, and monitoring to prevent oracle abuse or bottlenecks.
- Do not cache `active=true` longer than revocation requirements permit.

### 12.3. Logout endpoints and callbacks

- Verify the current session before ending a local session.
- Enforce CSRF protection when relying on auto-sent cookies.
- Redirect only to registered URIs.
- For back-channel logout, validate Logout Tokens and replay protection.
- Handle idempotently; never allow forged requests to log out other users.
- Never log ID tokens, Logout Tokens, or session cookies.

## 13. Common implementation mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Clearing only browser cookies | Server-side sessions or copied tokens remain usable | Invalidate sessions server-side and revoke related tokens |
| Logging out without revoking refresh tokens | Clients can obtain new access tokens | Revoke refresh tokens/families per policy |
| Assuming revoking a refresh token invalidates JWT access tokens immediately | Offline JWTs may keep working until `exp` | Use introspection, denylist/versioning, or short TTLs and document propagation |
| Introspection cache TTL too long | Revoked tokens stay active in cache | Short TTLs, invalidation events, and propagation measurement |
| Failing open on introspection timeout | Unverified tokens get accepted | Fail closed or use only valid cached entries per policy |
| Revoking a single token via signing key rotation | Breaks all tokens signed with that key | Use appropriate token/session revocation; rotate keys only on compromise |
| Ignoring refresh token reuse | Attackers and clients can both refresh | Rotation, family tracking, and reuse detection |
| RP logout without ending OP session | SSO remains signed in | Use RP-Initiated Logout when needed and understand scope |
| OP logout without RP receiving events | Local sessions remain active | Front/back-channel logout and local session invalidation |
| Trusting unsigned `sid`/`sub` in POST logout | Attackers can terminate arbitrary sessions | Verify Logout Tokens per OIDC Back-Channel Logout |
| Arbitrary logout redirect URIs | Open redirect/phishing | Registered URI allowlist |
| Logging tokens or Logout Tokens | Credentials can leak | Redact and log safe identifiers/correlation IDs |

## 14. Testing revocation, introspection, and logout

Testing must verify state across the authorization server, gateway, and all relevant resource servers, not just endpoint responses.

| Scenario | Expected outcome |
|---|---|
| Revoke valid refresh token | Authorization server marks token/family per policy; subsequent refreshes fail |
| Revoke already-revoked token | Idempotent request; does not reveal whether token existed |
| Revoke invalid token | Response follows RFC 7009 semantics; creates no token oracle |
| Revoke by non-owning client | Handled per policy; does not revoke another client's credentials |
| Introspect active token | Returns `active: true` and metadata per profile |
| Introspect expired/revoked/unknown token | Returns `active: false` |
| Unauthorized introspection caller | Rejected by authentication/authorization |
| Introspection server timeout | Resource server enforces failure policy; never auto-trusts new tokens |
| Cached active result then token revoked | Invalidation or TTL bounds delay to target |
| Local logout | Server-side session unusable; cookie cleared |
| RP-Initiated Logout | Local session ends; redirect goes only to registered URIs |
| Valid back-channel logout token | Session matching `sid`/`sub` is invalidated |
| Back-channel logout token with wrong issuer/audience/signature | Rejected; session stays active |
| Back-channel logout token missing required claims or having `nonce` | Rejected; session stays active |
| Replayed logout token | Handled idempotently with replay protection per policy |
| Logout all devices | Associated sessions/refresh families invalidated; propagation measured |
| JWT access token after refresh revoke | Behavior matches chosen strategy: offline until exp or blocked via state check |
| Duplicate/out-of-order revoke events | Consumer is idempotent; final state never regresses |

### 14.1. Testing revocation latency

A practical test:

1. Issue a token and call APIs successfully across multiple resource server instances.
2. Revoke the token at the authorization server.
3. Call the APIs again immediately after revocation and periodically during the target propagation window.
4. Record the timestamp when the last instance begins rejecting the token.
5. Repeat while caches, the event bus, or the introspection endpoint experience faults.

Results validate real revocation SLA. If policy demands revocation within seconds while cache TTLs are minutes, the design fails requirements.

## 15. Logging, auditing, and monitoring

Events that should be recorded:

- Tokens/sessions issued, refreshed, revoked, expired, or reuse detected.
- Which client requested revocation and processing outcome.
- Introspection successes/failures, latency, and active/inactive rates at appropriate aggregation levels.
- Local logout, RP-Initiated Logout, and front-channel/back-channel logout.
- Rejected Logout Tokens due to issuer, audience, signature, timing, or replay.
- Invalidation events published, received, retried, or dead-lettered.
- Latency from revocation until resource servers enforce the new state.

Never log raw access tokens, refresh tokens, ID tokens, Logout Tokens, session cookies, API keys, or private keys. Use session IDs/token family IDs or safely designed fingerprints to correlate events. Audit logs need restricted access, encryption, retention, and tamper protection.

Useful metrics:

- Revocation requests/second and error rates by client.
- Introspection latency p50/p95/p99, timeouts, error rate, and cache hit ratio.
- Active, revoked, and expired token/session counts by category.
- Refresh token reuse events.
- Logout completion and back-channel delivery success.
- Revocation propagation lag per resource server.
- Requests rejected due to revoked/expired/inactive tokens.

Trigger alerts when the introspection endpoint overloads, revocation events back up, propagation lag exceeds targets, refresh token reuse spikes unusually, or back-channel logout fails repeatedly.

## 16. Design checklist

- [ ] Clearly define where access tokens, refresh tokens, sessions, and OP sessions are managed.
- [ ] Provide an RFC 7009-compliant revocation endpoint or equivalent revocation mechanism.
- [ ] Revocation does not disclose token existence; handles calls idempotently.
- [ ] Define refresh token rotation, family tracking, and reuse detection.
- [ ] Decide whether JWT access tokens are revoked via short TTLs, introspection, denylists, or version checks.
- [ ] If using introspection, secure the endpoint and validate `active` and metadata per profile.
- [ ] Set timeouts, cache TTLs, failure policy, and invalidation for introspection.
- [ ] Local logout invalidates server-side sessions and clears matching cookies.
- [ ] Distinguish RP sessions from OP sessions; never assume logging out one ends the other.
- [ ] Use RP-Initiated Logout and registered redirect URIs when SSO logout is needed.
- [ ] If using back-channel logout, verify Logout Tokens, issuer, audience, signature, events, and replay.
- [ ] Support single-device logout and logout-all-sessions where product requirements demand.
- [ ] Propagate revocations to gateways/resource servers and measure propagation lag.
- [ ] Handle revoke events idempotently with retries and out-of-order protection.
- [ ] Never log tokens/secrets; audit with safe identifiers/fingerprints.
- [ ] Test revocation, introspection failures, caching, logout, replay, and propagation latency.

## 17. Key principles to remember

Revocation changes token or session state; introspection tells a resource server whether a token is still active; logout ends sessions at RP/OP and may coordinate revocation. Deleting cookies or redirecting to a signed-out page does not by itself invalidate all access tokens.

For offline-verified JWTs, immediate revocation requires an additional state mechanism such as denylists, token/session versioning, or introspection. Short-lived access tokens bound the risk window, yet do not replace revoking refresh tokens and sessions. For opaque tokens, introspection provides centralized state checks while requiring explicit cache TTLs, timeouts, and failure policies.

In OIDC, RP-Initiated Logout, front-channel, and back-channel logout have different scopes. Back-channel logout requires verifying Logout Tokens and matching the right sessions; OP logout does not guarantee every token is already revoked. Define propagation targets, test across every resource server, and never log credentials.

A concrete test is issuing a token, calling APIs across multiple instances, revoking the token, and measuring how long it takes until the last instance rejects it. If the outcome fails security requirements, adjust TTLs, introspection, event invalidation, or session versioning before considering logout/revocation complete.

## References

- RFC 7009 — OAuth 2.0 Token Revocation.
- RFC 7662 — OAuth 2.0 Token Introspection.
- OpenID Connect RP-Initiated Logout 1.0.
- OpenID Connect Front-Channel Logout 1.0.
- OpenID Connect Back-Channel Logout 1.0.
- RFC 6749 — The OAuth 2.0 Authorization Framework.
- RFC 6819 — OAuth 2.0 Threat Model and Security Considerations (foundational threat model document; consult current best current practices when implementing).
- OWASP Session Management Cheat Sheet — session lifecycle, invalidation, and logout.
- OWASP OAuth 2.0 Cheat Sheet — protecting tokens and OAuth/OIDC flows.
