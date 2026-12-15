# Choosing session vs. stateless token

## Objectives

When designing authentication for an application or API, the development team must decide where login state will be maintained. With a **server-side session**, the server stores session state and the client holds a session identifier. With a **stateless access token**, the token carries signed claims so the resource server can verify it without looking up a session record on every request.

Both approaches carry different trade-offs regarding revocation, scalability, latency, operations, and attack surface. Picking JWT solely for scale, or picking sessions solely for security, can both lead to an ill-suited design.

After this lesson, you will be able to:

- Distinguish sessions, JWT access tokens, and opaque access tokens.
- Choose a model based on requirements for logout, revocation, scale, latency, and client architecture.
- Evaluate risks of CSRF, XSS, token theft, replay, and stale authorization.
- Design a hybrid model combining sessions, short-lived access tokens, and refresh tokens.
- Identify which state still needs to be stored server-side even when access tokens are JWTs.
- Write a decision record with clear criteria, trade-offs, and a testing plan.

## 1. Where is authentication state kept?

First, separate three concepts:

- **Authentication state:** evidence and status indicating whether the subject is logged in, whether the session is still valid, and whether it can continue to be used.
- **Access credential:** information the client sends on each request to prove access rights, such as a session cookie or a bearer access token.
- **Authorization state:** permissions, roles, memberships, account status, and policies that decide what the subject can do on which resources.

Sessions and stateless tokens differ primarily in where login state is stored and how the credential is verified.

### Server-side session

The server creates a session record after successful authentication. The browser receives a random session identifier, usually sent via cookie. Each subsequent request sends the cookie; the server queries the session store to check whether the session is still valid and which subject is logged in.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    B->>A: Login credentials
    A->>A: Authenticate user
    A->>S: Create session record
    S-->>A: Session ID
    A-->>B: Set-Cookie: session ID
    B->>A: Request + session cookie
    A->>S: Lookup session
    S-->>A: Principal + status
    A->>A: Authorization
    A-->>B: Response
~~~

The cookie should only contain an unpredictable random identifier, not the entire session object or sensitive data. The server-side session store holds the principal, creation timestamp, expiration timestamp, status, rotation info, and data required by policy.

### Stateless access token

The authorization server issues a signed token containing claims such as issuer, subject, audience, scope, and expiration time. The client sends the token to the resource server. The resource server verifies the signature and claims using trusted configuration; it does not need to look up a session record on every request unless required by the architecture.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Authorization Code + PKCE
    AS-->>C: Access token
    C->>API: Request + Bearer access token
    API->>API: Verify signature, iss, aud, exp, scope
    API-->>C: Response
~~~

JWT is commonly used for this model because claims can be read and verified locally. Signatures protect integrity, not payload confidentiality. Never put secrets or unnecessary PII into a JWT.

### Opaque token and introspection

An opaque access token is a string that carries no self-readable claims in a standardized format. The resource server calls the authorization server's introspection endpoint or a trusted service to learn whether the token is active and which subject, audience, and scope it belongs to.

Opaque tokens can require network lookups similar to sessions, but the ownership model and protocol differ: the authorization server manages the token; the resource server verifies via introspection rather than reading JWT claims locally.

| Model | Client-side credential | Primary state source | Verification method |
| --- | --- | --- | --- |
| Session | Random session ID, usually in cookie | Application's session store | Session lookup |
| JWT access token | JWT bearer token | Signed claims and resource-server policy/config | Verify signature and claims |
| Opaque access token | Opaque bearer token string | Authorization server/token store | Introspection or trusted lookup |

Do not conflate these three concepts: **session is a session management model**, **JWT is a token format**, and **opaque is a token representation that does not self-describe claims**. An application can use JWT inside a session or use opaque tokens backed by server-side state.

## 2. When is a session the right choice?

Sessions often fit first-party web applications, where both the browser and backend are controlled by the same organization and the application needs centralized session management.

Situations where sessions excel:

- Logout must take effect immediately on the very next request.
- Administrators need to lock a specific session or sign out a device.
- Permissions, account status, or memberships change frequently.
- The application is primarily a browser calling a backend, without needing to issue tokens for many independent resource servers.
- You want to keep the browser-side access credential as an `HttpOnly` cookie and manage sessions on the server.
- You need to investigate and control sessions by device, login time, MFA, or risk signals.

A session store lets the server change state immediately: delete the session, mark it revoked, downgrade permissions, require re-authentication, or rotate the session ID. This is a major advantage when immediate revocation is required.

### Sessions still scale

Sessions do not force an application to run on a single server. Sessions can be stored in Redis, a database, or a shared session service so multiple application instances can look them up.

Operational options:

- **Shared session store:** all instances use the same store. Easy to synchronize state, though it adds a dependency and network lookup.
- **Sticky sessions:** the load balancer attempts to route a client to the same instance. Can reduce state sharing, but creates coupling to routing, failover, and rebalancing; should not be the sole mechanism relied upon for availability.
- **Replicated/local cache:** reduces latency, but must solve invalidation, consistency, and revocation timing.
- **Centralized session service:** decouples session management from the application, at the cost of an extra service and operational dependency.

If the session store fails, the system needs a clear policy. For endpoints requiring authentication, it should generally fail closed when a session cannot be determined; never fall back to allowing requests simply because the store is unavailable.

### How must session cookies be protected?

Example header:

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure`: send cookie only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie via standard browser APIs.
- `SameSite`: reduces certain cross-site requests from automatically carrying cookies; choose `Lax`, `Strict`, or `None` per application flow.
- `__Host-` prefix: requires `Secure`, `Path=/`, and no `Domain`, helping scope the cookie to the host.
- Do not put session IDs into URLs, query strings, or logs.

Because cookies are automatically sent by the browser, the application still needs CSRF defenses. `SameSite` is one protection layer, not a reason to omit CSRF tokens or Origin/Referer checks per your threat model. If a cookie uses `SameSite=None`, `Secure` is mandatory and cross-site flows must be carefully evaluated.

`HttpOnly` reduces the ability of scripts to read cookies, but does not prevent XSS from executing requests under the user's session. You still need CSP, output encoding, dependency controls, and protection for sensitive operations.

## 3. When is a stateless access token the right choice?

JWT access tokens are useful when multiple resource servers need to verify credentials independently, especially in API-driven or distributed service systems.

Situations where stateless tokens excel:

- Many APIs need to check tokens without calling the authorization server on every request.
- APIs need to identify issuer, subject, audience, and scope under a clear token contract.
- There are diverse clients such as mobile apps, web backends, and service-to-service callers.
- You need to reduce dependence on central session lookups on the request path.
- Tokens are short-lived and policy accepts a revocation delay bounded by token lifetime.
- Resource servers can manage trust configuration, JWKS caching, key rotation, and validation consistently.

Example access token payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "iat": 1893456000,
  "exp": 1893456300
}
~~~

The resource server must verify the signature with a trusted issuer's key, exact `iss`, `aud` intended for the current API, expiration, token type, and required claims. Only then should it evaluate scope, roles, tenant membership, and resource permissions.

### Stateless does not mean zero state anywhere

Even when APIs verify JWTs locally, the system may still store:

- Refresh token families and rotation/reuse state.
- Lists of revoked tokens or sessions if revocation before `exp` is needed.
- Memberships, roles, account status, and dynamic policies.
- JWKS caches, issuer registries, key versions, and trust configurations.
- Idempotency keys or replay-protection state for special operations.

Thus, "stateless" usually only means **not looking up a session record for each access-token request**. Do not claim the entire system is completely stateless if other security state still exists.

### JWTs can cause stale authorization

If a token carries the `admin` role and that privilege is removed on the server, already-issued JWTs still hold the old claim until expiration, unless the resource server has an additional lookup/revocation mechanism. The longer the token lives, the longer stale permissions can be used.

For frequently changing permissions, avoid stuffing all fine-grained permissions into long-lived access tokens. You can use coarse scopes, check ownership/membership on the server, or shorten the TTL.

## 4. Comparison by decision criteria

| Criterion | Server-side session | Stateless JWT access token |
| --- | --- | --- |
| Revoking a single session | Can delete/mark immediately via store | Often requires waiting for `exp`, denylist, or extra lookup |
| Immediate logout | Natural if every request checks the store | Requires revocation mechanism or short token TTL |
| Request latency | Involves session lookup; can be cached | Local signature verification, though with crypto cost |
| Scalability | Needs shared store/replication or routing | Easier distributed verification; requires managing keys/config |
| Mid-session permission changes | Update session or query dynamic policy | Signed claims can stay stale until token expires |
| Credential size | Cookie containing session ID is small | JWT can grow large with many claims |
| Browser CSRF | Requires CSRF protection because cookie is auto-sent | If JWT is in a cookie, still requires CSRF protection |
| XSS and token theft | `HttpOnly` cookie is hard to read directly, but XSS still acts under session | Token in `localStorage` is easily read by scripts; cookie JWT still has CSRF |
| Offline verification | No, without checking session state | Possible, given trust config and keys |
| Multi-service | Needs session service or gateway propagation | Each service can validate its own audience/issuer |
| Key management | Less reliance on JWT signing for sessions | Requires JWKS, rotation, algorithm allowlist, and caching |
| Behavior when store fails | If session cannot be determined, usually deny | JWT can still verify locally if keys/config remain trusted |
| Privacy | Cookie holds only an opaque ID; server keeps data | Claims can be read anywhere the token is received |

Neither column wins in every scenario. The decision must be based on the business impact of each criterion on the product.

## 5. Revocation and logout: the key decision point

### Session: centralized revocation

When a user logs out:

1. The server authenticates the current session.
2. The server deletes or marks the session revoked in the store.
3. The server sends an expired cookie to the browser.
4. Subsequent requests fail to find a valid session and require re-login.

If there are multiple application instances, every instance must observe the revoked state within the published consistency bounds. Long-TTL local caches can delay logout enforcement; invalidation or an appropriate TTL is required.

### JWT: revocation bounded by design

Signed JWT access tokens can typically be verified independently until `exp`. Deleting a refresh token does not automatically invalidate already-issued access tokens. Options include:

- **Short-lived access tokens:** shrinks the window during which a token can be used after logout/revocation.
- **Denylist/revocation registry:** resource server checks revoked `jti` or token reference; adds a state lookup.
- **Introspection:** resource server queries the authorization server whether the token is still active; adds network dependency and latency.
- **Key rotation:** invalidates many tokens sharing a key, has a broad blast radius, and is subject to JWKS cache delays; should not be used to revoke a single user.
- **Sender-constrained tokens:** binds the token to a client key or certificate to reduce value if stolen, such as DPoP or mTLS; does not replace expiry/revocation policies.

Do not treat a `jti` denylist as a free solution: the registry must retain state at least until token expiration and must handle race conditions, stale caches, and replication delays.

### Refresh tokens require state

Even if access tokens are JWTs, refresh tokens should be managed as sensitive stateful credentials. Rotation, reuse detection, family revocation, client binding, and logout all require the authorization server to track the refresh token lifecycle.

A common pattern:

- Short-lived JWT access token containing only minimal claims.
- Opaque refresh token with rotation and secure hash/fingerprint stored at the authorization server.
- On logout or detected reuse, revoke the refresh token family.
- Already-issued access tokens remain valid at most until `exp`, unless resource servers have an additional revocation mechanism.

This is a hybrid model: access tokens can be verified locally, while long-lived session lifecycles remain stateful.

## 6. Browser: session cookie, bearer token, or BFF?

The browser is a special environment because cookies are sent automatically, while JavaScript can access certain token storage locations.

### Server-rendered web application

If the browser primarily calls a same-site backend, an `HttpOnly` session cookie is usually simple and easy to revoke. The backend keeps session state, and the browser does not need to manage long-lived access tokens.

Requirements:

- `Secure`, `HttpOnly`, and appropriate `SameSite` cookies.
- CSRF protection for state-changing requests.
- Session ID rotation after login, MFA, or privilege changes.
- Idle timeout and absolute timeout.
- Server-side logout/revocation.
- Re-authentication for sensitive operations.

### SPA calling APIs directly

SPAs typically use the Authorization Code Flow with PKCE. Access tokens can be kept in memory and sent as Bearer tokens. Avoid storing long-lived tokens in `localStorage` without a specific justification because XSS can read and exfiltrate them.

Even though access tokens are not auto-sent like cookies, XSS can still read tokens in memory or make API calls with the application's privileges. PKCE protects the authorization code exchange, not tokens after the client has received them.

### Backend-for-Frontend (BFF)

A BFF holds tokens on the server while the browser holds only a session cookie. The browser calls the BFF; the BFF calls APIs on the client's behalf and keeps access/refresh tokens server-side.

~~~mermaid
flowchart LR
    B["Browser"] -->|"HttpOnly session cookie"| F["BFF"]
    F -->|"Access token"| A["Resource APIs"]
    F --> S["Server-side token/session store"]
    A --> D["Business data"]
~~~

A BFF avoids placing bearer tokens in JavaScript/browser storage, but does not eliminate CSRF, XSS, or session hijacking. Cookies still need `Secure`/`HttpOnly`/`SameSite` and CSRF defenses; the BFF must protect its token store, outbound authorization, and session lifecycle.

### Pragmatic rule for browsers

If a single first-party backend serves the browser, a session cookie is usually the easiest to operate. If the browser needs to call multiple independent APIs, consider a BFF or a token architecture with clear audiences and scopes. Never put a JWT in a cookie and call that model completely stateless: cookies are still auto-sent credentials and resource servers may still need CSRF protection.

## 7. Mobile, desktop, and service-to-service

### Native mobile / desktop

Native apps typically use the Authorization Code Flow with PKCE via an external user-agent. Access tokens can be JWT or opaque depending on the authorization server and resource servers. Refresh tokens should be stored in platform secure storage, with rotation and reuse detection enabled per policy.

Never embed a shared client secret in the binary. If using JWT access tokens, APIs still need to verify issuer, audience, expiration, token type, and scope. If tokens are opaque, the app needs introspection or an appropriate gateway.

### Service-to-service

Services without an interactive user typically use OAuth Client Credentials or a workload identity mechanism. Workload credentials must be protected with a secret manager, certificate, or platform identity; do not use browser session cookies.

JWT access tokens can help APIs verify independently, provided they have:

- Dedicated audience for the target resource server.
- Minimal scope/permissions.
- Short token lifetime.
- Managed issuer and signing keys.
- Rotation/credential renewal.
- Sender-constrained credentials when required by the threat model.
- No forwarding of a gateway-audience token to every service.

### Microservices and trust boundaries

If a gateway validates a JWT and then calls downstream services, each service must clearly understand whether it trusts the gateway, trusts the original token, or receives a new token dedicated to it. Never treat a client-supplied `X-User-Id` header as an authenticated identity.

Options:

- Gateway forwards an access token whose audience includes the downstream API.
- Gateway uses token exchange to obtain a token for the target resource server.
- Service-to-service uses workload identity and passes user context via a signed/authenticated mechanism.
- Each service validates the token itself if it is an independent trust boundary.

Never use one overly broad JWT audience for all APIs just to simplify configuration. Audiences help prevent token substitution between resource servers.

## 8. Operational costs and risks

### Session store

Monitor:

- Store latency and availability.
- TTL cleanup, session expiration, and memory usage.
- Replication lag and invalidation upon revocation.
- Session fixation and session ID rotation.
- Backup/restore, encryption, and access control.
- Failover behavior and fail-closed policy.

A shared session store is a dependency on the request path. If the store slows down, session authentication slows down too. Caching can reduce latency, but revocation timing and consistency must be accounted for.

### JWT trust infrastructure

Monitor:

- JWKS endpoint availability and cache freshness.
- Signing key rotation, new `kid`, and overlap periods.
- Allowed algorithms; reject `alg=none` and algorithm confusion.
- Issuer allowlist and exact issuer matching.
- Each resource server's audience validator.
- Clock synchronization and clock skew.
- Token size, header limits, and claim minimization.
- Denylist/introspection latency if used.
- Token lifetime and revocation impact.

JWT eliminates per-request session lookups, but shifts key and policy management responsibilities onto every resource server. A misconfigured audience can let tokens meant for another API be accepted; an incorrect issuer trust can break the entire identity boundary.

### Observability

Measure appropriate signals:

- Session creation, active count, revocation, expiration, and lookup errors.
- JWT validation failures by reason enum: issuer, audience, signature, expiry, token type.
- JWKS refresh success/failure and unknown `kid`.
- Introspection latency/errors if using opaque tokens.
- Refresh rotation, reuse detection, and family revocation.
- Never write raw cookies, Authorization headers, or tokens into logs/metrics/traces.

Never use user IDs, session IDs, or token IDs as unbounded-cardinality metric labels.

## 9. Common hybrid models

You do not need to pick a single mechanism for the entire system. Different models can be used at different boundaries:

| Component | Suggested model | Rationale |
| --- | --- | --- |
| Browser → BFF | Session cookie | Centralized management of logout and browser sessions |
| BFF → Resource API | Short-lived JWT access token | API verifies issuer/audience/scope |
| Mobile → Resource API | Access token + rotating refresh token | Native app needs to call APIs and manage long-lived login |
| Service → Service | Workload identity + short-lived access token | Independent of user sessions |
| Admin console | Session + re-authentication/MFA | Sensitive permissions requiring session revocation |
| API needing instant revocation | Opaque token/introspection or JWT + revocation lookup | Checks server-side state |

Hybrid architectures can increase the number of components to operate. Clearly define who issues credentials, who holds refresh tokens, who verifies access tokens, and where the source of truth for sessions/revocation resides.

### Example hybrid browser BFF flow

1. Browser logs in via OIDC Authorization Code Flow with PKCE.
2. BFF receives callback, checks `state`, `nonce`, and ID token per OIDC.
3. BFF creates a server-side session and sends an `HttpOnly` cookie.
4. BFF stores access/refresh tokens in a server-side store.
5. Browser calls BFF using the cookie; BFF applies CSRF protection.
6. BFF calls APIs using an access token with the right audience and scope.
7. Logout deletes the session, revokes refresh tokens per policy, and clears the token store.
8. Already-issued access tokens may remain valid until `exp` if downstream has no revocation lookup.

## 10. Decision framework

Use these questions to determine the model:

1. **Who is the client?** First-party browser, SPA, native app, third-party client, or service?
2. **How fast must logout take effect?** Next request, a few minutes, or within token TTL?
3. **How many resource servers exist?** One backend or many independent APIs?
4. **Do permissions change frequently?** Can roles, tenant membership, or account status be revoked mid-session?
5. **Can the system tolerate network lookups?** Can a session store/introspection meet latency and availability targets?
6. **Who operates the trust infrastructure?** Are there consistent processes for JWKS, key rotation, issuer registries, and validators?
7. **What is the browser threat model?** Is cookie/CSRF or bearer token/XSS the primary risk?
8. **Are per-session/device audits required?** Do you need to revoke individual sessions or display a list of devices?
9. **Is offline verification needed?** Can resource servers verify locally without calling the issuer?
10. **Can a hybrid model be used?** Sessions for browsers and short-lived JWTs for services/APIs often satisfy different requirements.

### Directional matrix

| Priority condition | Direction to evaluate first |
| --- | --- |
| First-party browser, instant logout/revocation | Server-side session cookie |
| Many APIs needing independent verification | Short-lived JWT access token |
| Need centralized active/revoked token checks | Opaque token + introspection |
| Browser needs to call APIs while keeping tokens server-side | BFF + session cookie |
| Native mobile/desktop | Authorization Code + PKCE, access token and rotating refresh token |
| Rapidly changing permissions, strong revocation requirement | Session or token with state lookup/introspection |
| Service-to-service | Workload identity + short-lived audience-scoped token |

This is an initial evaluation guide, not a rigid rule. Verify against your threat model, latency budget, availability requirements, and operational capabilities.

## 11. Example decision record

An architectural decision should clearly state context and consequences. Example:

~~~text
Decision: Browser authentication uses server-side sessions via BFF.

Context:
- First-party application; browser primarily calls same-site backend.
- Requires fast logout and session revocation.
- BFF holds access/refresh tokens to call downstream APIs.
- Browser does not need to manage bearer tokens itself.

Chosen approach:
- OIDC Authorization Code Flow + PKCE at login.
- BFF generates random session ID, storing state server-side.
- Secure, HttpOnly, appropriate SameSite cookies; with CSRF protection.
- Downstream APIs receive short-lived access tokens with dedicated audiences/scopes.
- Refresh token rotation and reuse detection at the authorization server.

Consequences:
- Must operate a session/token store and handle failover.
- All BFF instances must observe consistent revocation state.
- Logout deletes the session and revokes the refresh token family.
- Downstream access tokens may remain valid until exp if there is no revocation lookup.
- Must test CSRF, session fixation, token theft, and logout propagation.

Rejected alternatives:
- Browser storing long-lived refresh tokens in localStorage.
- Long-lived JWT as browser session without a revocation policy.
- One shared audience for all downstream APIs.
~~~

A good decision record should also include owner, decision date, scope, assumptions, re-evaluation criteria, and rejected alternatives with reasons. When the threat model or logout requirements change, revisit the decision.

## 12. Common selection mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Choosing JWT assuming stateless automatically scales better | Ignores key management, caching, and revocation | Compare full operational costs |
| Using long-lived JWTs for simple logout | Tokens can still be used after logout | Short TTL or revocation lookup/introspection |
| Assuming sessions only scale on one server | Overlooks shared stores and session services | Evaluate shared stores, caching, and consistency |
| Putting the session object inside the cookie | Data exposure and bloated credentials | Cookie holds only an opaque session ID |
| Using JWT in a cookie and skipping CSRF | Browser sends cookies cross-site automatically | Apply CSRF defenses |
| Storing long-lived bearer tokens in localStorage | XSS can steal tokens | Memory/BFF/secure storage per client |
| Stuffing all roles into a long-lived JWT | Stale authorization | Minimal claims, short TTL, dynamic policies |
| Using one audience for all APIs | Token substitution across services | Dedicated audience per resource server |
| Deleting refresh token and assuming access tokens are invalidated | Old access tokens remain usable until exp | Understand revocation propagation |
| Using key rotation to revoke a single user | Broad blast radius and cache delays | Revoke by token/session/family |
| Not rotating session ID after login | Session fixation | Regenerate ID after authentication/privilege changes |
| Having no fail-closed policy | Store/IdP outage can open a bypass path | Define authentication errors and clear fallbacks |

## 13. Pre-finalization checklist

- [ ] Described client types and trust boundaries.
- [ ] Identified where authentication state and authorization state are stored.
- [ ] Defined requirements for logout, revocation, and maximum time a token remains usable.
- [ ] Selected session, JWT, opaque token, or hybrid per client/resource.
- [ ] Established appropriate cookie/CSRF or bearer token/XSS policies.
- [ ] Defined access token TTL and refresh token lifecycle.
- [ ] Specified issuer, audience, scope, token type, and key rotation.
- [ ] Defined how to revoke sessions/tokens/families.
- [ ] Configured fail-closed behavior when session store, introspection, or JWKS fails.
- [ ] Accounted for latency, availability, cache consistency, and operational cost.
- [ ] Identified which data is permitted in tokens/logs/metrics/traces.
- [ ] Included tests for logout, revocation, replay, stale permissions, CSRF, XSS assumptions, and audience mismatch.
- [ ] Documented decision record, trade-offs, owner, and re-evaluation conditions.

## Takeaways

- Sessions keep session state server-side; JWT access tokens let resource servers verify signed claims without looking up a session record on every request.
- Opaque tokens usually require introspection or lookup; they are not synonymous with server-side browser sessions.
- Stateless does not mean the entire system has no state: refresh rotation, revocation, memberships, and policies may still require state.
- Sessions can scale using a shared store; JWT trades session lookups for responsibilities around key management, claims, and revocation.
- Both session cookies and JWTs placed in cookies require CSRF consideration; bearer tokens in JavaScript require protection against XSS.
- Hybrid models are often suitable: sessions for browsers/BFFs, short-lived access tokens for APIs, and stateful refresh tokens.
- The right decision is the one that satisfies the system's threat model, logout/revocation needs, client architecture, and operational capabilities.

### Reference standards

- **RFC 6749 — OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, and authorization flows.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how to send bearer tokens and token exposure risks.
- **RFC 7519 — JSON Web Token:** JWT structure and standard claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking status of opaque/access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation mechanism.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth security practices.
- **RFC 7636 / RFC 8252:** PKCE and OAuth for native applications.
- **OWASP Session Management Cheat Sheet:** managing session IDs, cookies, timeouts, and session fixation.
- **OWASP CSRF Prevention Cheat Sheet:** protecting requests where browsers automatically send credentials.
