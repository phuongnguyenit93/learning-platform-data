# Using CORS as Authorization

In the **Anti-pattern** chapter of the `SECURITY_API_SECURITY` module, a dangerous mistake is using CORS configuration to decide who is allowed to read, modify, or delete data through an API. CORS (Cross-Origin Resource Sharing) is a mechanism for browsers to control whether JavaScript on one origin may read responses from another origin. It does not authenticate users, does not verify object permissions, and does not stop non-browser clients from sending requests to the server.

If an API relies solely on CORS to protect data, non-browser clients can call endpoints directly; simple requests from malicious websites can still be dispatched by the browser even if JavaScript cannot read the response; and a CORS misconfiguration can let an untrusted website read responses carrying logged-in session data. Authentication and authorization must be enforced server-side on every request based on principal, action, object, tenant, and business state.

## What does CORS actually protect?

Browsers enforce the Same-Origin Policy (SOP) to restrict how documents or scripts access resources on another origin. An origin consists of three parts: **scheme, host, and port**. For example, `https://app.example.com` and `https://api.example.com` are two distinct origins; `http://app.example.com` is also distinct from `https://app.example.com`.

CORS lets a server declare which origins the browser may allow to read responses. When JavaScript on `https://app.example.com` calls `https://api.example.com`, the browser sends an `Origin` header. The server may return `Access-Control-Allow-Origin` and related headers. The browser inspects those headers before deciding whether to expose the response to JavaScript.

```mermaid
sequenceDiagram
    participant JS as JavaScript on app.example.com
    participant B as Browser
    participant API as api.example.com
    JS->>B: fetch API
    B->>API: HTTP request + Origin
    API-->>B: HTTP response + CORS headers
    alt Valid CORS policy
        B-->>JS: Allow reading response
    else Invalid CORS policy
        B-->>JS: Block JavaScript from reading response
    end
```

Key point: the server may have already received and processed the request before the browser blocks JavaScript from reading the response. CORS primarily governs response readability inside the browser; it is neither an endpoint firewall nor a data policy engine.

## Why is CORS not authorization?

Authentication answers "who is the caller?". Authorization answers "is this principal permitted to perform this action on this resource in the current context?". CORS answers a different question: "may JavaScript on this origin be permitted by the browser to read the response?".

| Mechanism | Role | Cannot replace |
|---|---|---|
| Authentication | Verifies user, API client, or workload identity | Per-object read/write permissions |
| Function-level authorization | Checks permission to invoke a function, e.g., `invoice:export` | Permissions on individual invoices |
| Object-level authorization | Verifies owner, tenant, relationships, and object state | Whether browsers expose cross-origin responses |
| CORS | Browser checks origin and response-reading rights | Authentication, authorization, CSRF protection, network firewalls |
| CSRF protection | Stops browsers from being abused to send state-changing actions with the victim's session | Business permissions on objects |

An API must verify permissions independently even when requests come from a valid origin. Origin is merely metadata about the page initiating a browser request; it does not prove the user is logged in, which tenant they belong to, or whether they own the resource.

### Clients are not always browsers

CORS is a browser-enforced policy. `curl`, Postman, mobile apps, backend services, Python scripts, or arbitrary programs are not governed by browser SOP/CORS. These clients can call endpoints directly and set any `Origin` header they wish.

Consequently, the following check is not authorization:

```java
// Wrong: Origin may be absent, spoofed, or fail to prove data permissions.
if ("https://app.example.com".equals(request.getHeader("Origin"))) {
    return invoiceRepository.findById(invoiceId);
}
```

A non-browser caller can send `Origin: https://app.example.com`. Conversely, legitimate server-to-server requests might omit the `Origin` header altogether. Using Origin to grant access can both admit attackers and break legitimate integrations.

## Common anti-pattern scenarios

### 1. Assuming CORS blocks requests from malicious websites

Suppose a victim is logged into `api.example.com` via cookies. The site `evil.example` executes JavaScript sending a request to the API. If the request qualifies as a simple request under CORS rules, the browser dispatches it without a preflight. If the server performs a state-changing action, blocking JavaScript from reading the response does not undo that action.

```mermaid
sequenceDiagram
    participant V as Victim's Browser
    participant E as evil.example
    participant API as api.example.com
    V->>E: Victim opens malicious website
    E->>V: JavaScript sends cross-origin request
    V->>API: Request with cookie if cookie policy allows
    API->>API: Processes request without proper CSRF/authz
    API-->>V: Response without CORS permission
    Note over V: JavaScript cannot read response
    Note over API: Side effect may already have occurred
```

This is why CORS does not replace CSRF protection. For cookie-authenticated APIs, use CSRF tokens or equivalent anti-CSRF mechanisms, intentionally configured `SameSite` cookies, `Origin`/`Referer` checks where appropriate, and never use `GET` for state changes. More importantly, the server must still enforce functional permissions and object-level authorization.

### 2. Reflecting every Origin and enabling credentials

A dangerous configuration reads `Origin` from the request and echoes that exact value back with `Access-Control-Allow-Credentials: true` without an allowlist:

```http
Access-Control-Allow-Origin: https://evil.example
Access-Control-Allow-Credentials: true
```

If the API relies on cookies or browser-managed credentials and cookies are sent in that context, JavaScript on the attacker's origin can read private responses. The browser accepts the reflected specific origin; unvalidated reflection turns every website into a trusted origin.

A related variant uses loose string matching:

```java
// Insecure: a spoofed hostname can end with the trusted string.
if (origin.endsWith("example.com")) {
    allowOrigin(origin);
}
```

This condition accepts `https://evil-example.com`. Checks using `contains`, overly broad regexes, or suffix matching that fail to parse scheme/host/port accurately are similarly prone to bypass.

### 3. Using wildcard for APIs serving private data

`Access-Control-Allow-Origin: *` lets any origin read responses in applicable CORS scenarios. Browsers reject wildcards for credentialed requests with credentials mode `include`; yet that does not turn wildcards into authorization. For private data, the API requires server-side authentication and authorization regardless of how CORS is configured.

Wildcards can fit genuinely public resources independent of cookies or caller permissions, such as public images or public lookup data. Never use wildcards simply so any frontend can call the API. When an API serves user-, tenant-, or role-scoped data, enforce authentication/authorization plus a tailored CORS policy matching frontend needs.

### 4. Checking CORS only at the gateway

A gateway may have strict CORS rules while the backend remains directly reachable from internal networks, other services, or secondary ingresses. CORS does not stop another service from calling the backend directly. If the backend skips object-level authorization assuming the gateway protects it, gateway-bypassing requests can read or modify unauthorized data.

Gateways can handle preliminary authentication, TLS, route allowlists, and rate limiting. Data-owning services must still verify caller/service identity and enforce permissions across objects, tenants, and workflows. Network policies should restrict backend ingress paths, yet network segmentation does not replace authorization either.

## Preflight is not an authentication gate

Browsers send an `OPTIONS` preflight before certain cross-origin requests, such as non-safelisted methods or custom headers. The preflight asks the server whether the intended origin, method, and headers are permitted.

Example:

```http
OPTIONS /api/invoices/123 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type,x-csrf-token
```

The server may respond:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Preflight is not a business request and usually carries no credentials from the actual request. Never require session cookies to answer preflight requests, and never trigger side effects inside `OPTIONS`. CORS middleware must execute early enough so preflight requests are not wrongly blocked by authentication filters.

If preflight succeeds, the browser then sends the actual request. That actual request still requires authentication, authorization, validation, CSRF protection if using cookies, and business checks. Allowing an origin to invoke `PATCH` does not mean users from that origin may modify every invoice.

## Proper design: CORS is browser configuration, authorization is server policy

Separate the two decisions into two independent layers.

### 1. Configure CORS with an exact allowlist

For registered frontends, verify exact origins matching scheme, host, and port. Never blindly reflect Origin, never use `*` on credentialed endpoints, and never treat `Origin: null` as trusted by default.

Spring example:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of(
        "https://app.example.com",
        "https://admin.example.com"
    ));
    cors.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE", "OPTIONS"));
    cors.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "X-CSRF-Token", "Idempotency-Key"
    ));
    cors.setExposedHeaders(List.of("Location", "X-Request-Id"));
    cors.setAllowCredentials(true);
    cors.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

Enable CORS integration inside `SecurityFilterChain` so preflight runs in the right order:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .build();
}
```

This is a baseline configuration. Add authentication mechanisms, CSRF policies, and granular endpoint authorization. If using cookie sessions, never disable CSRF simply because CORS is configured. If using frontend-attached bearer tokens, still verify tokens server-side and constrain scopes/resources.

When returning dynamic origin responses, include `Vary: Origin` so caches do not reuse one origin's CORS response for another origin. When preflight responses depend on requested methods/headers, consider adding `Vary: Access-Control-Request-Method` and `Vary: Access-Control-Request-Headers`. CORS headers should be consistent across success and error responses for valid origins, without adding wildcards to error responses.

### 2. Authenticate principals on the server

APIs must verify credentials on every request using appropriate mechanisms:

- JWT: verify signature, issuer, audience, lifetime, signing key, and required claims.
- Opaque tokens: introspect or verify via the authorization server per design.
- Session cookies: validate session state, expiry, revocation, and CSRF protection.
- API keys: map key IDs to registered clients/services; never treat Origin as client identity.
- Service-to-service: use workload identity, mTLS, or dedicated-audience tokens.

Never infer identity from `Origin`, `Referer`, `User-Agent`, IP, or custom client headers. Those signals can aid risk detection but never replace verified credentials.

### 3. Enforce function-level and object-level authorization

After authentication, check function permissions and object permissions. For example, the service extracts tenant from the verified principal and queries objects scoped to that tenant:

```java
@GetMapping("/api/invoices/{invoiceId}")
InvoiceResponse getInvoice(
        @PathVariable UUID invoiceId,
        @AuthenticationPrincipal ApiPrincipal principal
) {
    Invoice invoice = invoiceRepository
        .findByIdAndTenantId(invoiceId, principal.tenantId())
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

    authorizationService.require(principal, "invoice:read", invoice);
    return InvoiceResponse.from(invoice);
}
```

This example uses a tenant-scoped query to reduce the chance of fetching another tenant's object. `authorizationService.require` must further check owner/relationships, roles, business state, and other access rules. Never read `tenantId` from request body/headers in place of principal context. For list, export, nested resource, or batch endpoints, check permissions per object or constrain queries right at the data access layer.

### 4. CSRF protection for cookie-based APIs

When browsers automatically attach session cookies, attackers can trick browsers into sending requests on behalf of victims. Enforce CSRF tokens or framework-appropriate protections, `Secure` and `HttpOnly` cookies, and deliberate `SameSite` settings. `SameSite=None` generally requires `Secure` and may face third-party cookie restrictions in browsers.

Checking `Origin`/`Referer` can serve as an extra defense layer for state-changing requests, but does not replace CSRF tokens or authorization. Never use a CORS denial as proof that a request could not reach the server.

## Example of a properly protected API flow

Suppose the frontend `https://app.example.com` submits a payment request:

1. The browser sends the request; the CORS allowlist allows only registered frontends to read the response.
2. The authentication filter validates the access token/session and establishes a trusted principal.
3. The rate limiter checks IP, identity, and tenant policies.
4. Authorization checks that the principal has `payment:create` permission and rights to use the source account.
5. Business validation checks amount, currency, account state, idempotency key, and limits.
6. The service records the transaction/outbox without trusting client-sent `ownerId` or `tenantId`.
7. The response is returned; the browser exposes it to JavaScript only if the CORS policy passes.

If CORS rejects the response, it does not roll back the committed transaction. If authorization rejects the request, no side effects occur even when the origin is allowlisted. Test both controls independently.

## Testing to prove CORS is not used instead of authorization

Tests must include both browser and non-browser clients. `curl` can send an `Origin` header to inspect server responses, yet it does not enforce SOP/CORS; therefore, curl cannot prove browsers will block or expose responses.

| Scenario | Expected result |
|---|---|
| Valid origin, principal authorized on object | Browser reads response; server logs authorization allow |
| Valid origin, principal unauthorized on object | Server returns deny/404 per policy; CORS does not grant data access |
| Invalid origin, valid credential | Browser blocks reading response; server still enforces authz without trusting origin |
| Request without Origin from server-to-server client | Authentication/authorization still governs access |
| Caller manually sets valid Origin via curl | No privileges granted if credential/principal lacks permission |
| Simple request from malicious site using cookies | CSRF protection prevents side effects; CORS is not relied on alone |
| Valid preflight | OPTIONS returns CORS headers without requiring cookies or triggering side effects |
| Invalid preflight | Browser withholds actual request per policy; server still blocks direct requests |
| Direct backend call bypassing gateway | Service still authenticates caller and checks object/tenant authorization |
| CORS wildcard on public resource | Used only when data is genuinely public and credential-free |
| Dynamic origin response | Exact allowlist, `Vary: Origin`, and appropriate cache policy |
| `null` origin or lookalike hostname | Rejected unless explicitly evaluated and approved |

### Browser testing

Set up two test origins: one allowlisted and one disallowed. Use browser automation to verify:

- Allowlisted origins can read responses per policy.
- Non-allowlisted origins cannot read responses.
- Credentialed requests succeed only with exact origins and valid credential settings.
- Cookies are transmitted according to `SameSite`, `Secure`, third-party cookie policies, and credentials mode.
- Simple requests dispatch without preflight; CSRF tokens/policies still block unauthorized mutations.
- Preflight caching does not keep stale policies alive longer than intended.

### Server authorization testing

Call endpoints directly using integration tests, MockMvc, or HTTP clients independent of CORS:

- Missing/invalid/expired tokens are rejected per authentication contract.
- Valid tokens lacking function permissions are denied.
- Tenant A users cannot read/modify Tenant B objects.
- Same-tenant non-owners cannot bypass object-level policies.
- Service accounts access only their granted resource scopes.
- Denied requests produce zero database changes, messages, payments, or notifications.
- Spoofed Origin headers do not alter authorization decisions.

## Common mistakes

- Using `Origin` or `Referer` as proof of user permission.
- Assuming that if the browser blocks the response, the server never processed the request.
- Treating preflight as an authentication handshake.
- Using CORS to block `curl`, Postman, mobile apps, or server-to-server requests.
- Reflecting all Origins while enabling credentials.
- Using suffix/substring/broad regexes to allowlist domains.
- Using wildcard origins for user- or tenant-scoped data.
- Configuring CORS only at the gateway while omitting authorization in services.
- Replacing CSRF protection with CORS for cookie sessions.
- Skipping object-level authorization because the frontend renders buttons by role.
- Testing only with curl without testing browser behavior and server side effects.
- Treating a CORS error in the browser as proof data was neither altered nor leaked through other channels.

## Implementation checklist

- [ ] CORS is treated strictly as a browser read policy, never as authentication or authorization.
- [ ] Every endpoint enforces appropriate authentication and function-level authorization.
- [ ] Object-level authorization verifies owner, tenant, relationships, and business state.
- [ ] Origin is never used as an identity or sole condition to grant data access.
- [ ] CORS allowlists exact origins; never reflects arbitrarily and never allows `null` by default.
- [ ] Wildcards are used only for genuinely public, credential-free resources.
- [ ] Credentialed requests specify exact origins and proper credential settings.
- [ ] Preflight runs early, causes no side effects, and permits only required methods/headers.
- [ ] Cookie-based APIs enforce CSRF protection and proper cookie attributes.
- [ ] Backends cannot be called bypassing the gateway to skip authentication/authorization.
- [ ] Dynamic origin responses include `Vary: Origin` and proper caching policies.
- [ ] Browser tests cover CORS/credentials/CSRF and server tests cover authorization/objects/tenants.
- [ ] Tests confirm denied requests cause zero side effects.

CORS only decides whether a browser lets JavaScript read a cross-origin response. APIs must independently authenticate callers and enforce function, object, tenant, and business authorization on the server. Separating these two layers allows CORS to support frontends safely without turning into a false security boundary for data and workflows.
