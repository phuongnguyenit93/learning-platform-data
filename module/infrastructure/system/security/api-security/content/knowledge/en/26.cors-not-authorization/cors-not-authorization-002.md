# Authorization Must Be Checked on the Server

CORS (Cross-Origin Resource Sharing) specifies whether a browser is permitted to allow JavaScript at one origin to read a response from another origin. CORS does not identify who the caller is, does not decide whether they have permission to view an order or perform an administrative action, and does not block all non-browser clients. Therefore, authorization must always be enforced on the server for every endpoint, action, and resource.

An API can have a very strict CORS configuration and still be accessed via curl, Postman, a mobile app, another backend, or a program running outside a browser. Conversely, CORS may allow a frontend to read a response while that frontend's user still must be authenticated and authorized on the backend. The two mechanisms solve different problems.

## 1. Distinguishing CORS, authentication, and authorization

| Mechanism | Question | Primary enforcement point | Example |
|---|---|---|---|
| CORS | Which origin's JavaScript is allowed to read cross-origin responses? | Browser based on response headers | Allowing `https://app.example.com` to read API responses |
| Authentication | Which user, client, or workload does the request represent? | Server or trusted identity provider | Verifying an access token, session, or mTLS identity |
| Authorization | What is the authenticated principal allowed to do on which resource? | Server at endpoint/service | Only a user belonging to the tenant owning an order may read that order |
| CSRF protection | Was the request initiated legitimately from the logged-in user's context? | Server and application defenses | CSRF token, SameSite cookie, and Origin checks per threat model |

CORS does not replace the other three mechanisms. `Access-Control-Allow-Origin` is only part of how the browser handles responses. The server must not infer permissions from the `Origin` header or permit requests merely because the origin is in an allowlist.

## 2. What does CORS control?

An origin is the tuple of scheme, host, and port. For example:

- `https://app.example.com` and `https://api.example.com` are two different origins.
- `https://app.example.com` and `http://app.example.com` have different origins due to different schemes.
- `https://app.example.com` and `https://app.example.com:8443` have different origins due to different ports.
- Two different paths on the same scheme, host, and port still share the same origin.

When JavaScript sends a cross-origin request, the browser applies CORS to decide whether to allow the script to read the response. For certain non-simple requests, the browser sends an `OPTIONS` preflight request first to ask the server whether it accepts the intended origin, method, and headers.

Example CORS response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"status":"ok"}
```

This response allows JavaScript at the stated origin to read the response according to browser policy. It does not mean every user of that website has permission to access all data in the API.

### 2.1. Preflight is not a business permission check

A preflight request may look like this:

```http
OPTIONS /api/orders/ORD-42 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,content-type
```

The browser asks the server whether the origin can send a `DELETE` request with the headers listed above. The server might respond:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
```

In this example, `DELETE` is not advertised as an allowed method for the origin. However, even if preflight allowed `DELETE`, the actual request must still pass authentication and authorization. Preflight does not prove the user has `orders:cancel`, has permission on `ORD-42`, or that the order is in a cancellable state.

### 2.2. Simple requests can be sent even if the response cannot be read

Not every cross-origin request triggers a preflight. Certain simple requests can be sent by the browser, even though JavaScript may be unable to read the response if the CORS headers do not match.

This is critical for APIs with side effects. Never assume "CORS blocks frontends from other origins, so the request cannot reach the server." The server may have already received and processed the request before the browser blocks the script from reading the response.

Therefore, CORS is neither a protection layer against unauthorized data writes nor a complete CSRF defense. With cookie-based sessions, CSRF must be evaluated separately because the browser can automatically send cookies with requests in certain contexts.

## 3. Why can't you rely on CORS for authorization?

CORS is a policy enforced by the browser. Many clients are not subject to this control:

- `curl`, Postman, and HTTP testing tools.
- Mobile or desktop applications.
- Backend services calling the API over the network.
- Scripts running directly on a server or an attacker's machine.
- A browser extension or environment with special privileges.
- Requests sent directly to the backend if network policy allows.

For example, the server may allow only `https://app.example.com` to read responses. An attacker can still send:

```bash
curl -i https://api.example.com/api/admin/users \
  -H "Authorization: Bearer <attacker-token>"
```

`curl` does not need to ask CORS for permission. If the server relies solely on the origin not being in the allowlist without authenticating the token and checking permissions, the endpoint can still return data or execute the action.

The `Origin` header is not a trustworthy identity either. Non-browser clients can set or omit this header at will. The server must not treat `Origin: https://app.example.com` as proof that the user belongs to that application or holds administrative privileges.

## 4. Always enforce authorization on the server

Every business endpoint must define the actor, action, resource, and corresponding policy. A typical pipeline:

```mermaid
flowchart TD
    A[Receive request] --> B[Enforce size limits and safe parsing]
    B --> C[Authentication]
    C --> D{Valid identity?}
    D -->|No| E[401 Unauthorized]
    D -->|Yes| F[Function authorization]
    F --> G{Has permission?}
    G -->|No| H[403 Forbidden]
    G -->|Yes| I[Load resource within tenant scope]
    I --> J[Object/property authorization]
    J --> K{Access allowed?}
    K -->|No| L[403 or 404 per policy]
    K -->|Yes| M[Business rule and state validation]
    M --> N[Execute business operation]
    N --> O[Output filtering and audit]
```

The exact order can be adjusted to avoid disclosing resource existence or to protect resources early, but all side effects must occur after mandatory security checks. CORS can be handled in the filter chain or gateway as a separate concern; it does not replace any authorization step.

### 4.1. Function-level permission checks

Function permissions determine whether an actor is allowed to invoke an action. Do not use a single generic permission such as `authenticated` or `user` for all sensitive endpoints.

| Endpoint | Required permission |
|---|---|
| `GET /api/orders` | `orders:read` |
| `POST /api/orders` | `orders:create` |
| `PATCH /api/orders/{id}` | `orders:update` |
| `POST /api/orders/{id}/cancel` | `orders:cancel` |
| `POST /api/payments/{id}/refund` | `payments:refund` |
| `POST /api/users/{id}/roles` | `roles:assign` |

Read permission does not automatically include update, cancel, or approve permissions. Each method and business action needs an appropriate policy.

### 4.2. Object-level permission checks

Having `orders:read` does not mean a user is allowed to read every order. The server must verify that the order belongs to the tenant, owner, or relationship the actor is authorized to access.

Example:

```java
public Order getOrder(UUID orderId, AuthenticatedActor actor) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(NotFoundException::new);

    authorization.requireCanReadOrder(actor, order);
    return order;
}
```

Tenant-scoped queries help narrow data access from the start. The policy still needs to evaluate ownership, support roles, or sharing permissions if the business domain includes those cases. Do not accept `tenantId` from query/body as the sole basis for a decision.

### 4.3. Property-level and state-level permission checks

An actor may be allowed to read an order but not view full payment details; they may edit notes while the order is `DRAFT` but not change the address once it is `SHIPPED`.

The server must verify which fields may be returned, which fields may be updated, whether the current state permits the action, whether a state transition requires additional approval, and whether write operations are protected against race conditions.

Hiding a button on the frontend or omitting a field in a form does not prevent a client from sending a direct request containing that field.

## 5. A CORS allowlist is not a user allowlist

A CORS-allowed origin only means the browser may let scripts from that origin read responses under policy. One origin can serve many users, including users without permission to read data or perform operations.

For example:

- `https://app.example.com` is allowed to read API responses.
- User A has an access token and the `orders:read` permission.
- User B is signed in but only has `profile:read`.
- User C has no token.

All three can access the same origin, yet the server must return different results based on identity and permissions. CORS does not distinguish among A, B, and C.

Do not write logic like:

```java
if (allowedOrigins.contains(request.getHeader("Origin"))) {
    allowAdminAction(); // Wrong: origin does not prove admin privileges.
}
```

Instead, verify the principal and permissions:

```java
authorization.requirePermission(actor, "users:lock");
authorization.requireCanManageUser(actor, targetUser);
userService.lock(targetUser);
```

CORS checks and authorization can coexist in the same request pipeline, but each mechanism must have its own purpose and tests.

## 6. Configuring CORS properly while preserving authorization

CORS should use a specific origin allowlist and advertise only the required methods/headers. Illustrative Spring configuration example:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "Idempotency-Key"));
    config.setExposedHeaders(List.of("X-Request-Id"));
    config.setAllowCredentials(false);
    config.setMaxAge(3600L);

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

This is only an example. If cookies/sessions are used, `allowCredentials` and cookie policies must be configured according to the architecture; wildcard origins cannot be used with credentials in an invalid way. If using a bearer token in `Authorization` explicitly sent by JavaScript, that header must be permitted in CORS, yet the token must still be verified on the server.

A `SecurityFilterChain` can enable CORS and authorization simultaneously:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("orders:read")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("orders:update")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("orders:cancel")
            .anyRequest().denyAll()
        )
        .build();
}
```

In a real application, ensure `CorsConfigurationSource` is registered properly, method matchers are not shadowed by broader rules ahead of them, and the service layer still enforces object-level authorization. `OPTIONS` preflight requests may need to be handled before the step requiring authentication depending on the framework, but that does not exempt business requests from authorization.

## 7. CORS is not CSRF protection

CSRF (Cross-Site Request Forgery) occurs when the browser sends a request to a site where the user is logged in, accompanied by automatic credentials such as cookies, while the user did not intend to perform that action.

CORS does not fully solve CSRF because certain simple requests can be sent without preflight; the browser can send the request while blocking JavaScript from reading the response; and CSRF typically exploits credentials automatically attached by the browser.

For cookie-based authentication, assess CSRF according to the threat model and apply appropriate measures:

- A CSRF token bound to the session or a properly implemented double-submit mechanism.
- Appropriate cookie `SameSite` (`Lax`, `Strict`, or `None; Secure` as required).
- `Secure` and `HttpOnly` for session cookies where appropriate.
- Checking `Origin` or `Referer` as an additional defense layer, not as authorization.
- Not using `GET` for state-changing operations.
- Checking content type and custom headers by design, without treating a custom header alone as sufficient in every architecture.

With bearer tokens stored and explicitly attached by JavaScript, CSRF risks may differ from cookie-based sessions, yet tokens still need protection against XSS and leakage. No single CORS configuration resolves all browser-side authentication risks.

## 8. Be careful with wildcard origins and credentials

Do not reflect arbitrary `Origin` values into `Access-Control-Allow-Origin` without checking an allowlist. Configurations that "read Origin and echo that same Origin back" can let malicious websites read responses.

Some rules:

- Do not use `Access-Control-Allow-Origin: *` for responses requiring credentials.
- If credentials are enabled, allow only specific, trusted origins.
- Do not use overly broad origin regexes such as `.*example.com` if they can match `evil-example.com` or unintended domains.
- Match scheme, host, and port using a standard origin parser, not substring checks.
- Expose only the response headers the frontend genuinely needs.
- Add `Vary: Origin` when the CORS response changes by request origin and can be cached.
- Do not allow the `null` origin arbitrarily; sandboxed documents or file origins can produce a `null` origin.

CORS misconfiguration can expose responses to other websites, but fixing CORS does not eliminate the need for authorization. Likewise, proper authorization does not mean a broad CORS configuration is harmless: if the browser is allowed to read sensitive data using the user's credentials, a malicious origin can exploit that access.

## 9. Gateway, backend, and direct access

An API gateway can enforce CORS, authenticate tokens at the edge, and block requests lacking scopes. However, the backend may be called over the internal network, service-to-service, by queue consumers, or via another ingress.

Therefore:

- The gateway must not be the only place enforcing authorization.
- The backend must verify tokens or trusted identity context coming from an authenticated gateway/workload.
- The backend must not trust `X-User-Id`, `X-Role`, or `X-Tenant-Id` headers sent directly by the client.
- Network policies/mTLS can restrict direct call paths but do not replace business authorization.
- Each service must check permissions and resource scope before creating side effects.
- CORS should be handled at a clearly designated layer to avoid conflicting response headers.

If the gateway verifies a token and forwards identity via internal headers, it must strip client-supplied headers of the same name before setting trusted values. The backend must only trust context from an authenticated internal channel and check appropriate audience or integrity protection.

## 10. Responses when authentication or permission is missing

Typically:

- `401 Unauthorized`: missing or invalid credentials.
- `403 Forbidden`: authenticated, but lacking permission to perform the action.
- `404 Not Found`: may be used to conceal resource existence under a consistent policy.

Do not return `200` simply because the origin is allowed by CORS. Also do not return `403` simply because the origin is not allowlisted if the request arrives from a non-browser client; CORS policy and authorization policy are two separate decisions.

For example, a user has a valid token but lacks permission to cancel an order:

```http
POST /api/orders/ORD-42/cancel HTTP/1.1
Authorization: Bearer <read-only-token>
Origin: https://app.example.com
```

The server must deny the request due to missing `orders:cancel`, even though the origin is permitted by CORS. If the `403` response includes appropriate CORS headers, the frontend is allowed to read the error message. If the origin is not permitted, the browser may prevent the script from reading the response; that does not change the server-side authorization decision.

## 11. Testing CORS and authorization separately

Do not run a single "CORS works" test and assume the API is secure. Browser policy, authentication, and authorization tests must be separated.

| Test | How to run | Result to verify |
|---|---|---|
| Allowlisted origin | Send browser request from valid origin | Response has correct CORS headers; server still checks token/permissions |
| Non-allowlisted origin | Send browser request from unknown origin | Browser cannot read response; server does not rely on Origin to grant access |
| Missing token | Call endpoint from valid origin | Server returns `401` or contract-defined response |
| Valid token missing scope | Call sensitive endpoint | Server returns `403`; CORS grants no extra permissions |
| Valid scope, wrong tenant/owner | Access out-of-scope resource | Object authorization denies |
| Read-only user calling PATCH/DELETE | Use read-only token | Denied; data unchanged |
| Call via curl/Postman | Omit Origin or set custom Origin | Authorization still works normally |
| Preflight for sensitive method | Send OPTIONS with `Access-Control-Request-Method` | Responds only with CORS; runs no business logic |
| Simple cross-origin request | Send a request that may skip preflight | If request reaches server, authorization/CSRF still protects side effects |
| Cookie-based session | Test cross-site request | CSRF protection works independently of CORS |
| Wildcard + credentials | Inspect config and response | No invalid or overly broad config emitted |
| `null` origin and fake subdomains | Send special/lookalike origins | Does not unintentionally match allowlist |
| Direct backend access | Call backend bypassing gateway | Backend still authenticates and authorizes |
| Forged identity header | Send `X-Role: ADMIN` | Does not alter principal or effective permissions |

### 11.1. Testing the server with curl

Example testing an endpoint with a read-only token:

```bash
curl -i -X POST \
  "https://api.example.com/api/orders/ORD-42/cancel" \
  -H "Authorization: Bearer $READ_ONLY_TOKEN" \
  -H "Origin: https://app.example.com" \
  -H "Content-Type: application/json"
```

The result must be denial due to missing permission, regardless of whether the origin is in the CORS allowlist. You can repeat the request without sending `Origin` to verify authorization does not depend on this header.

Preflight can be tested separately:

```bash
curl -i -X OPTIONS \
  "https://api.example.com/api/orders/ORD-42/cancel" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

`curl` only displays the response; it does not simulate whether the browser allows JavaScript to read the response. To test full CORS behavior, integration tests in a real browser or browser automation are needed. To test authorization, direct HTTP tests against the server are appropriate.

## 12. Monitoring and auditing

Logs should record the two decisions separately:

- CORS decision or origin policy outcome at the browser-facing/gateway layer when needed.
- Authentication and authorization decisions on the server, including actor, action, resource, permission, and outcome.

Useful metadata includes route template, method, principal/client ID, tenant, status code, policy ID, correlation ID, and denial reason code. Do not log access tokens, cookies, API keys, or sensitive request/response bodies.

Monitor for requests to sensitive endpoints with missing tokens or mismatched scopes, cross-tenant object access attempts, unknown origins sending state-changing requests, spikes in preflight/CORS errors, gateway-allowed but backend-denied requests, and requests without Origin performing privileged functions.

Requests without an Origin header are not inherently suspicious: curl, mobile apps, and backend clients commonly omit this header. Do not use the presence or absence of Origin as a criterion for granting permissions.

## 13. Implementation checklist

- [ ] CORS is understood and configured as a browser cross-origin policy, not authorization.
- [ ] Every business endpoint authenticates the principal on the server.
- [ ] Each method/action has appropriate function permissions.
- [ ] Object-level authorization checks owner, tenant, or access relationships.
- [ ] Property authorization and business state are checked before reading/writing sensitive fields.
- [ ] Client-supplied `Origin` or custom headers are not trusted as proof of identity/permission.
- [ ] `OPTIONS` preflight executes no side effects and grants no business permissions.
- [ ] Simple requests remain protected by authorization and CSRF protection when needed.
- [ ] Cookie-based authentication has a dedicated CSRF strategy.
- [ ] CORS origins use an exact allowlist; credentials, methods, and headers are restricted.
- [ ] Gateway and backend both protect requests; direct backend access cannot bypass policy.
- [ ] Tests cover browser, curl, under-privileged tokens, wrong tenant, and requests without Origin.
- [ ] Logs distinguish CORS outcomes from authorization outcomes without exposing credentials.

## 14. Design principles

CORS helps browsers control whether JavaScript can read cross-origin responses. It does not authenticate users, grant permissions, check owners or tenants, or replace CSRF protection. Requests can still reach the server from clients that do not enforce CORS; certain simple requests can even be sent by the browser even when scripts cannot read the response.

Authenticate callers on the server, verify permissions by method and function, check access on resources/tenants/properties, and apply business rules before any side effect. Configure a specific CORS allowlist to protect data in browsers while maintaining separate CSRF defenses for cookie-based sessions. **An allowed Origin only indicates the browser may read the response; only server-side authorization decides what the caller is permitted to do.**
