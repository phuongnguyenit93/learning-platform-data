# Backend for Frontend with Server-Side Token Management

## Goals and Context

A web application can use a Backend for Frontend (BFF) to handle OIDC login and API calls on the server side. The browser uses an application session cookie; the BFF retains access tokens and refresh tokens, attaching the appropriate access token when calling downstream APIs.

This model fits when development teams want to centralize OAuth/OIDC and token management responsibilities at the backend. It also introduces operational responsibilities into the BFF: session protection, CSRF defense, token safeguarding, proxy controls, and multi-node state synchronization.

After this lesson, learners can:

- Describe the login and API call flow through a BFF with Keycloak.
- Separate browser sessions, application sessions, and token lifecycles.
- Design cookies alongside a server-side session store.
- Handle refresh, logout, errors, and scalability without exposing tokens to the frontend.
- Identify pitfalls involving CSRF, arbitrary proxying, and substituting machine tokens for user permissions.

The examples are language- and framework-agnostic.

## 1. BFF Acting as the OIDC Client for the Frontend

In the model under consideration, the BFF has three primary responsibilities:

1. Participating in the login flow with Keycloak as a confidential client.
2. Managing access tokens and refresh tokens tied to the user's session on the server.
3. Forwarding authorized API operations to resource servers with the right token.

This is the BFF pattern described in [RFC 10017, Backend for Frontend section](https://www.ietf.org/ietf-ftp/rfc/rfc10017.html#section-6.1).

An easily origin-controlled deployment layout is:

```text
https://portal.example.test/              frontend
https://portal.example.test/bff/login     initiate login
https://portal.example.test/bff/callback  OIDC callback
https://portal.example.test/bff/orders    BFF API serving frontend
```

The BFF calls internal or configured APIs, such as `https://orders-api.internal.example.test`. The browser does not need to be issued access tokens to call those APIs directly in this model.

| Component | Authentication Data Held |
|---|---|
| Browser | Application's opaque session cookie; anti-CSRF data per chosen mechanism |
| BFF | Tokens, session state, and confidential client credentials |
| Keycloak | Identity, SSO session, and client/realm configuration |
| Downstream API | Access token validation configuration and business authorization policies |

The opaque cookie contains only a random reference ID to the session. Packing access tokens and refresh tokens into a cookie, even an encrypted cookie, is not the server-side token storage model taught in this lesson.

## 2. Login Flow from Browser to Keycloak

An Authorization Code flow with PKCE can proceed as follows:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant BFF as Backend for Frontend
    participant KC as Keycloak
    participant Store as Server session store
    User->>Browser: Choose login
    Browser->>BFF: Start login transaction
    BFF->>Store: Save state, nonce, PKCE, and transaction correlation
    BFF-->>Browser: Redirect to Keycloak
    Browser->>KC: Authorization request
    KC-->>Browser: Authenticate, MFA if policy requires; return code
    Browser->>BFF: Callback containing code and state
    BFF->>Store: Verify transaction correlation
    BFF->>KC: Exchange code using PKCE and client authentication
    KC-->>BFF: ID token, access token, refresh token if issued
    BFF->>Store: Create new session and store protected tokens
    BFF-->>Browser: Application session cookie and redirect to page
```

Critical actions at the callback:

- Accept only responses matching this browser's login transaction.
- Use state, nonce, and PKCE per the chosen library/flow.
- Validate the OIDC result: issuer, signature, audience, expiration, and related conditions.
- Do not reuse an unauthenticated session ID as the logged-in session if doing so introduces session fixation.
- Allow post-login redirects only to internal destinations or destinations on an allowlist.

Use a maintained OIDC library to handle the protocol. Code that "decodes the ID token and reads sub" does not replace callback validation.

The frontend does not need to receive `access_token`, `refresh_token`, or `id_token` in callback JSON. The callback should conclude by establishing the server session and redirecting to a clean UI URL, avoiding leaving codes or sensitive error info in URLs/logs for long.

## 3. Configuring the Keycloak Client for the BFF Role

A conceptual configuration:

```text
Realm: workforce
OIDC client: portal-bff
Client authentication: enabled for confidential client
Standard Flow: enabled for Authorization Code
Redirect URI: https://portal.example.test/bff/callback
Post-logout redirect URI: specific registered destination
PKCE: S256 per deployment capability and policy
Scope: openid and necessary scopes
Access token audience: downstream APIs authorized to receive the token
```

Names and URLs are examples, not Keycloak defaults. `portal-bff` credentials are kept in the server environment via an appropriate secret management mechanism; never place them in frontend code or public repositories.

You can start from realm discovery:

```text
https://id.example.test/realms/workforce/.well-known/openid-configuration
```

OIDC endpoints are published by Keycloak in its [OIDC endpoints guide](https://www.keycloak.org/securing-apps/oidc-layers).

Do not assume a token for client `portal-bff` automatically includes the audience of every API. Actual access token claims must be configured and verified so target APIs validate properly. Scopes and roles must also be restricted to the functions the BFF serves.

Do not enable `offline_access` merely so users "don't get logged out." Offline grants and interactive sessions have different purposes, lifecycles, and revocation requirements; grant them only when a designed need exists.

## 4. Session Cookies and Server-Side Token Storage

Example session cookie header:

```http
Set-Cookie: __Host-bff-session=<random-opaque-id>; Path=/; Secure; HttpOnly; SameSite=Strict
```

Meaning:

- `Secure`: browser sends the cookie only over HTTPS.
- `HttpOnly`: JavaScript cannot directly read the session cookie.
- `SameSite`: restricts certain cases where cookies are sent from cross-site contexts.
- `__Host-` prefix: requires Secure, Path=/, and no Domain attribute, helping confine the cookie to the host that set it.

This is an example of session protection attributes, not every detail of middleware configuration. An OIDC transaction redirecting from Keycloak back to the application may require a temporary correlation cookie or separate transaction mechanism with appropriate SameSite behavior. Test the login/callback flow on real browsers; do not arbitrarily weaken session cookie protections when encountering a login loop.

OWASP details cookie attributes and session fixation defenses in the [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

A server-side session record may contain these groups of fields:

```json
{
  "session_id_hash": "opaque-reference-hash",
  "issuer": "https://id.example.test/realms/workforce",
  "subject": "user-minh",
  "client_id": "portal-bff",
  "identity_session_reference": "issuer-scoped-session-reference",
  "protected_token_bundle": "server-managed-protected-data",
  "access_token_expires_at": "2026-11-30T09:10:00Z",
  "created_at": "2026-11-30T09:00:00Z",
  "last_activity_at": "2026-11-30T09:05:00Z",
  "absolute_expires_at": "2026-11-30T17:00:00Z",
  "version": 7,
  "status": "active"
}
```

This is an illustrative application schema. It is not a token payload or Keycloak's default session structure; timestamps are likewise illustrative.

The session store must protect both access and data at rest. Do not let an exposed cache become a place where all refresh tokens can be read. Restrict service permissions, secure connections, manage keys if encrypting, and avoid placing tokens in logs or support dumps.

Session responses and personal data require proper caching policies—for example, never letting a CDN share cached `/bff/session` responses across multiple users.

## 5. Calling APIs: Cookie Inbound, Access Token Outbound

A browser request may look like:

```http
GET /bff/orders
Cookie: __Host-bff-session=<opaque-id>
```

After validating the session, the BFF calls the target API:

```http
GET /orders
Host: orders-api.internal.example.test
Authorization: Bearer <user-session-access-token>
```

The BFF does not forward the raw session cookie to APIs that do not need that cookie. Nor does it trust an `Authorization` header added by the frontend to override the session-bound token, unless the architecture intentionally supports another authentication mechanism with clear boundaries.

Framework-agnostic pseudocode:

```text
function listOrders(request):
    session = requireActiveServerSession(request.cookie)
    requireAllowedFrontendRequest(request)

    token = tokenManager.getUsableUserAccessToken(
        session = session,
        resourceServer = "orders-api"
    )

    response = trustedHttpClient.send(
        destination = configuredOrdersApi,
        method = GET,
        path = "/orders",
        headers = { Authorization: "Bearer " + token }
    )

    return mapAllowedResponse(response)
```

`getUsableUserAccessToken` is a conceptual responsibility, not a built-in Keycloak API. It must preserve the exact subject, issuer, audience, and session; never fall back to a broad-privilege machine token when the user's token is unusable.

Downstream APIs still must validate access tokens and check permissions on specific orders, tenants, and actions. The BFF can add UX-layer checks, but that does not remove the API's data-protection responsibility.

## 6. BFF Needs CSRF Defense Because Browsers Send Cookies Automatically

Keeping OAuth tokens on the server reduces token exposure to JavaScript, but the session cookie is still sent automatically by the browser. A malicious site could try to make the browser send requests to create orders, change details, or log out against the BFF.

A design for state-changing operations typically combines:

- Framework CSRF protection or a session-bound synchronizer token.
- Origin verification and request signal checks against an allowed-origins list.
- Appropriate SameSite attributes.
- Using state-changing methods strictly for corresponding operations; never create orders or delete data via GET.
- Strict CORS configuration if frontend and BFF reside on different origins.

OWASP notes that SameSite is a defense-in-depth layer and usually cannot replace full CSRF protection. See the [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Example frontend request carrying a CSRF token per the chosen mechanism:

```javascript
await fetch('/bff/orders', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken
  },
  body: JSON.stringify({ productId: 'p-101', quantity: 1 })
});
```

The BFF must verify that token against the session before calling the API. `csrfToken` is not an OAuth access token and must not be used as a downstream credential.

CORS primarily governs whether scripts can read or initiate certain requests via the browser; it should not be treated alone as complete CSRF protection. Also distinguish same-site from same-origin: different subdomains can be same-site, so an untrusted subdomain still affects cookie and CSRF design.

The BFF does not eliminate XSS either. Malicious script running directly inside the application's origin can instruct the BFF to perform actions and read data just like the legitimate frontend. XSS prevention, an appropriate CSP, and controls on sensitive operations remain necessary.

## 7. Refresh Tokens Must Be Coordinated as Shared State

The BFF can refresh tokens slightly before access token expiration based on a small configured threshold. Do not run an infinite refresh schedule keeping all sessions alive forever, even after the user has left the application.

A conceptual processing flow:

```text
Read active session and current token.
If access token has sufficient remaining lifetime: use token.
If refresh is needed:
    Acquire refresh lock for the session via appropriate synchronization.
    Re-read state to avoid duplicate refresh.
    Call token endpoint with current refresh token.
    If successful: atomically update token bundle.
    If session was closed or version no longer matches: do not resurrect old session.
    If refresh is permanently rejected: terminate session and require re-login.
```

When refresh token rotation or corresponding revocation/reuse policies apply, reusing an old refresh token can trigger errors or protective responses from the identity server. RFC 9700 describes protection requirements and usage constraints in [Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

Across multiple nodes, per-process in-memory locks are insufficient if two nodes refresh the same session concurrently. Use coordination or version-checked updates in the shared store. When the token endpoint returns new tokens, store them atomically alongside related state; prevent a slow node from writing back an old token.

Distinguish error types:

| Situation | Handling Approach |
|---|---|
| Refresh rejected because token is no longer valid | Close the corresponding session, require re-login via a clear flow |
| Timeout or transient network error | Handle transiently with bounded retries; do not assume user access was revoked |
| Access token still usable per policy | Can continue within its designed lifetime |
| No eligible token to call API | Do not execute protected operation |

Do not automatically retry every business command after a token error. For order creation or payment, retries can duplicate side effects; determine whether the request reached the API and use appropriate idempotency mechanisms.

## 8. Separating BFF Session, Token, and Keycloak SSO Lifetimes

There are at least three lifecycles:

| Lifecycle | Managed By | Meaning |
|---|---|---|
| BFF session | Application | Whether the cookie still points to an active session; idle and absolute timeouts |
| Access/refresh token | Keycloak and client per protocol | Whether tokens remain usable or refreshable |
| SSO session and client session | Keycloak | Centralized login relationship and realm/client session limits |

An existing cookie does not prove the refresh token is still valid. An unexpired access token also does not automatically prove the BFF session is still permitted for use. The BFF must check its own session state before calling APIs.

Keycloak allows administering session and token timeouts; a logout action does not automatically make every issued JWT access token vanish instantly at APIs doing offline-only verification. See [user session management in Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_user-sessions).

Therefore, document post-logout/revocation behavior and corresponding latency bounds. For sensitive operations, context re-evaluation or fresh user authentication per policy may be needed rather than simply extending the local session.

### Local Logout and SSO Logout

An application logout operation should:

1. Be protected against forged requests appropriately.
2. Mark the server session closed and remove tokens from usable scope.
3. Clear the cookie with matching attributes.
4. Perform RP-Initiated Logout at Keycloak if the product requires ending the SSO session as well.
5. Redirect only to allowed URLs.

If supporting back-channel logout, the BFF must validate the Logout Token and locate the right session using issuer context and session/subject identifiers per the protocol. Never trust a bare POST carrying `user_id` to delete sessions. The mechanism is specified in [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Concurrent logout and refresh handling must ensure a refresh cannot resurrect a session that has already been closed.

## 9. Do Not Build the BFF as an Arbitrary Proxy

An endpoint like the following is very dangerous if it automatically attaches user tokens to a caller-selected URL:

```text
/bff/proxy?url=https://caller-chosen.example/resource
```

A caller could trick the BFF into sending tokens or data to unintended destinations. A safer design defines explicit routes:

| BFF Route | Configured Target | Allowed Methods |
|---|---|---|
| `/bff/orders` | Orders API, path `/orders` | GET, POST per contract |
| `/bff/orders/{id}` | Orders API, validated resource ID | GET per contract |
| `/bff/profile` | Profile API, defined path | GET, PATCH per permissions |

Restrict scheme, host, port, path, and method architecturally. Control HTTP client redirects so tokens are never accidentally forwarded to another host; do not arbitrarily forward caller-supplied cookies, Authorization headers, or internal headers.

When multiple APIs exist, select the token matching each API's audience. Never use a single broad-privileged access token for all upstreams merely because the same BFF calls them.

In multi-tenant setups, the tenant in the route is only the resource the caller wants to access. The BFF and API must verify the subject's permissions on that tenant, never switching issuer/client config solely based on an arbitrary tenant string from the request.

## 10. Operating a BFF Across Multiple Nodes

Because the BFF holds sensitive state, availability and recovery must be designed:

- Shared session store or deliberate distribution mechanism, with clear expiration and access controls.
- State, nonce, and PKCE transactions accessible if the callback lands on a different node.
- Refresh and logout coordination not confined to a single process.
- Distribution, rotation, and revocation plans for data/cookie protection keys and client credentials.
- Reverse proxy producing accurate public URLs and trusting forwarding headers only from configured sources.
- Health checks, timeouts, and request limits that never fail open into granting access.

Sticky sessions can reduce certain cross-node transitions but do not replace a session store model and node-failure handling.

Monitor metrics such as callback errors, session-not-found counts, refresh errors, refresh conflicts, upstream latency, and rejection rates. Logs should use correlation IDs and internal identifiers sufficient for investigation; never log bearer tokens, refresh tokens, secrets, or full session cookies.

Because the BFF sits in the path of many requests, account for resources, upload/download size limits, streaming, and timeouts. If caching exists, never allow a response private to one subject/tenant to be served to another.

## 11. Scenarios to Verify Before Deployment

This table lists design verification criteria, not test results from a specific deployment within this lesson.

| Scenario | Expected Result |
|---|---|
| Successful login | Browser receives session cookie; OAuth tokens are not returned to JavaScript |
| Callback with wrong state or invalid transaction | No authenticated session created |
| Tampered cookie or expired session | Downstream is not called with that session's tokens |
| POST missing/invalid CSRF token | Blocked before API operation |
| Request from disallowed origin | Session is not used to execute unauthorized action |
| Concurrent requests needing refresh | Tokens updated consistently without unintended duplicate refresh chains |
| Refresh rejected | Session handled cleanly without falling back to a service account |
| Callback or request hitting another node | Does not lose correlation checks or use the wrong token |
| Caller tries changing proxy host | Tokens are not sent outside the allowed destination list |
| Tenant A user requests tenant B resource | Rejected per resource authorization |
| Logout during refresh | Closed session is not resurrected |
| Keycloak or session store temporarily fails | Does not bypass authentication and authorization |

A BFF moves OAuth token management onto the server and provides a clean integration boundary for the frontend. The effectiveness of the pattern depends on protecting session cookies, crafting constrained downstream calls, preserving exact user identity, and operating consistently across the entire session lifecycle.