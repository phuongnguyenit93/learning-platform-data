# Do Not Let Clients Decide the Tenant via CORS

In multi-tenant applications, a single API often serves multiple organizations on the same system. Each tenant may have its own data, users, configurations, and frontend domain. CORS (Cross-Origin Resource Sharing) is commonly configured to allow only a tenant's frontend to call the API from a browser. However, **CORS does not authenticate users and does not decide which tenant a user belongs to**.

`Origin` indicates which web page initiated the request in a browser context. Browsers use CORS to decide whether JavaScript may read a cross-origin response. `Origin` is not a credential, does not prove tenant ownership, and is untrustworthy as an authorization source. A non-browser client can set the `Origin` header itself; a request can be sent to the server even if the browser subsequently prevents JavaScript from reading the response.

Therefore, do not use a CORS allowlist, `Origin`, or a tenant value derived from `Origin` as an authorization mechanism. The tenant must be determined by a controlled server-side rule, after which the server authenticates the principal and checks membership, roles, object scope, and business permissions within that tenant.

## 1. What problem does CORS solve?

A web page's origin is defined by the tuple of scheme, host, and port. For example:

```text
https://app.example.com
https://tenant-a.example.com
http://localhost:3000
```

These three origins are distinct. A page at `https://app.example.com` calling an API at `https://api.example.com` is a cross-origin request even though both hosts belong to the same root domain.

The browser's Same-Origin Policy restricts JavaScript from reading responses from another origin. CORS is the mechanism by which the server advertises which origins are allowed to read responses and under what conditions. Example response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"items": []}
```

The browser checks `Access-Control-Allow-Origin` to decide whether to allow scripts at the requesting origin to read the response. CORS is not a firewall for the API and is not a step that verifies the caller's identity.

## 2. CORS is not authentication or authorization

The three mechanisms answer different questions:

| Mechanism | Question | Example |
|---|---|---|
| CORS | Which origin's JavaScript does the browser allow to read the response? | `https://app.tenant-a.example` is allowed to read API responses |
| Authentication | Who is calling the API? | Access token identifies user `user-42` |
| Tenant authorization | Which tenants and data is the user allowed to access? | `user-42` is a member of `tenant-a`, allowed to read orders belonging to that tenant |

An origin being in the CORS allowlist only means the browser is permitted to read responses under CORS policy. It does not mean every user from that origin may access every tenant. Conversely, a request not permitted by CORS can still be sent to the server by curl, backend services, mobile apps, or certain browser request types.

If the server relies on CORS to permit sensitive operations, non-browser clients can bypass that restriction completely. The API must still require authentication and authorization for every endpoint.

## 3. Why must you not derive the tenant from `Origin`?

An insecure implementation often looks like this:

```java
// Insecure: Origin is not proof of tenant membership.
String origin = request.getHeader("Origin");
Tenant tenant = tenantRepository.findByFrontendOrigin(origin)
    .orElseThrow(AccessDeniedException::new);

return orderService.listOrders(tenant.getId());
```

This code treats `Origin` as the basis for selecting the tenant. This creates multiple problems:

- Non-browser clients can send `Origin: https://tenant-a.example.com` directly.
- A legitimate user of tenant A can try changing `Origin` to tenant B.
- `Origin` may be absent on non-browser requests or in certain same-origin flows.
- The value `null` can appear with opaque origins such as sandboxed documents or certain special schemes.
- A frontend domain may be shared by multiple tenants; the origin does not determine user membership.
- A single tenant may have multiple frontend origins, custom domains, or partner applications.

Even though standard browsers manage `Origin` themselves and JavaScript cannot arbitrarily modify this header, the server cannot assume every caller is a standard browser. Headers are request data, not signed credentials.

`Origin` may be used to apply CORS policy or as a secondary signal in browser flow controls. Never use it as the sole source to select a tenant, grant roles, bypass tokens, or decide object permissions.

## 4. Do not equate a CORS allowlist with a tenant list

Two datasets may be related but carry different meanings:

| Data | Purpose | Grants data access permission? |
|---|---|---|
| Tenant registry | Manages tenants, status, domains, and config | Does not automatically grant user access |
| Tenant membership | Identifies which tenant and role a user/service belongs to | Input to authorization |
| CORS origin allowlist | Identifies which browser origins may read responses | No |
| Custom domain mapping | Maps verified hostnames to a tenant or frontend | Does not prove caller permission by itself |
| OAuth client registration | Identifies registered apps/clients and redirects/origins | Does not automatically grant access across tenants |

For example, `https://portal.customer-a.com` may be the frontend origin allowed to read API responses for tenant A. That does not mean anyone opening that web page is allowed to read tenant A's data. Users must still log in and have membership verified. If a user belongs to tenant B but calls tenant A's route, the server must deny access even if the browser origin is allowed by CORS.

Do not reuse an `allowed_origins` table as an authorization table. CORS configuration may reference tenant domain metadata, but membership and permission decisions must come from a separate policy.

## 5. Safe process for determining the tenant

The tenant context must be determined by an explicit, verifiable rule. Common approaches:

- Tenant in the path, for example `/tenants/{tenantId}/orders`.
- Tenant in a verified subdomain/hostname, for example `tenant-a.api.example.com`.
- Tenant selected in a request body/header as a selector, provided the server checks the user has valid membership.
- Tenant embedded in a token/claim issued by the authorization server and verified by the resource server.
- Tenant derived from a looked-up resource within the user's authorized scope, rather than trusting a client-sent ID.

No approach is automatically safe just because the tenant is placed in the path, host, or claim. The key is that the server verifies both the source and permissions for that tenant.

### Recommended processing flow

```mermaid
flowchart TD
    A[Receive request] --> B[Validate host and route per server config]
    B --> C[Authenticate token or session]
    C --> D[Read tenant selector from verified route/host/claim]
    D --> E[Verify tenant exists and is active]
    E --> F[Verify principal has matching membership/role]
    F --> G[Check object and action permissions]
    G --> H[Execute business logic within tenant context]
    H --> I[Return response; CORS only decides if browser may read it]
```

Exact ordering can vary by architecture, but CORS must not replace authentication or authorization. For `OPTIONS` preflight, the server may handle CORS before requiring a user token; the actual business request must still pass authentication and authorization.

## 6. Tenant in the path: a selector is not permission

Example:

```http
GET /api/v1/tenants/tenant-a/orders
Authorization: Bearer <access-token>
Origin: https://portal.customer-a.com
```

`tenant-a` in the path is a tenant selector. The server must verify the token, then check whether the user has membership and permission to read tenant A's orders. Knowing or guessing a tenant ID must never be treated as proof of access permission.

Pseudocode example:

```java
public Page<OrderResponse> listOrders(
        UUID tenantId,
        AuthenticatedPrincipal principal,
        Pageable pageable) {

    tenantAccessPolicy.requireActiveTenant(tenantId);
    tenantAccessPolicy.requireMembership(principal.userId(), tenantId);
    tenantAccessPolicy.requireAuthority(principal, tenantId, "orders:read");

    return orderRepository.findByTenantId(tenantId, pageable)
        .map(orderMapper::toResponse);
}
```

Repositories must always filter by the verified tenant context. Do not load an order by global ID and check the tenant only in the UI. For single-object operations, queries can combine both `orderId` and `tenantId` to reduce the risk of IDOR/cross-tenant access.

## 7. Tenant in a subdomain or custom domain

Some products use `tenant-a.api.example.com` or customer custom domains for tenant routing. The server can map the hostname to a tenant, but it must verify that the hostname is a domain registered by the tenant with proven ownership under a domain management process.

A suitable process may include:

1. Normalize the hostname per DNS/URI rules; handle case, port, and trailing dot consistently.
2. Verify the host is in the system-managed domain list or a verified mapping.
3. For custom domains, require the tenant to prove ownership before activating the mapping.
4. Accept only hosts configured for the current environment and tenant status.
5. Authenticate the user/client normally.
6. Check the principal's membership and permissions within the mapped tenant.

Do not accept arbitrary `Host` or `X-Forwarded-Host` values as tenant context. When behind a reverse proxy, forwarded hosts may only be trusted from verified proxies and must be checked against the domain registry. Defend against Host Header Injection and ensure the backend cannot be called directly to spoof forwarded hosts.

Custom domain mapping assists with routing and selecting the right CORS policy; it does not turn a domain into a user credential.

## 8. Tenant claims in access tokens

Some systems issue tokens containing a tenant claim. Example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1795008000
}
```

Resource servers may use claims only after verifying signature, issuer, audience, expiry, and token profile conditions. Tenant claims must be issued by the authorization server based on verified membership; never accept a self-signed JWT from a client or decode payloads without verifying signatures.

If a user can work across multiple tenants, the token may represent the tenant active at issuance time. When a request is only allowed to access the tenant in the claim, the server must compare the tenant selector against the claim per policy. If the token has no tenant claim, the server can check membership server-side. Never let clients override a claim via an `X-Tenant-Id` header and trust that value.

Token claims can become stale if membership or roles are revoked. For sensitive permissions, consider token lifetimes, introspection, authorization lookups, or mechanisms for rapid permission updates.

## 9. The `X-Tenant-ID` header is only a selector

Some APIs use a header:

```http
X-Tenant-ID: tenant-a
```

This header can be convenient when a client selects the active tenant, yet the value is still supplied by the caller. The server must authenticate the principal and verify membership before creating a tenant context.

Do not do this:

```java
// Insecure: header is treated as proof of permission.
UUID tenantId = UUID.fromString(request.getHeader("X-Tenant-ID"));
return orderRepository.findByTenantId(tenantId);
```

Treat it as a selector:

```java
UUID requestedTenant = tenantHeaderParser.requireValid(request);
AuthenticatedPrincipal principal = authentication.requirePrincipal();

TenantContext tenant = tenantResolver.resolveActiveTenant(requestedTenant);
membershipPolicy.requireMember(principal.subject(), tenant.id());
authorizationPolicy.require(principal, tenant, "orders:read");

return orderService.listOrders(tenant, principal);
```

`TenantContext` must only be created after verification. An immutable request-scoped context can pass the verified tenant to downstream services, without letting controllers or code arbitrarily set the context from headers.

## 10. Per-tenant CORS policies remain browser-only policies

In systems with custom frontend domains, the server can look up allowed origins per tenant to build CORS responses. For example:

```text
Tenant A:
  https://portal.customer-a.com
  https://admin.customer-a.com

Tenant B:
  https://app.customer-b.net
```

When a request has `Origin`, the CORS layer checks whether the exact origin is in the appropriate list. If allowed, the server returns `Access-Control-Allow-Origin` set to that specific origin and adds `Vary: Origin` when responses vary by Origin.

However, the CORS result must never be propagated as tenant permission. Requests from `https://portal.customer-a.com` still require a valid token and membership in tenant A if targeting tenant A. If the user belongs to tenant B, CORS does not make that user a member of tenant A.

If an origin is mapped to a tenant, the mapping should only determine the CORS response or validate frontend context consistency. Authorization must still independently verify principal, tenant, and object.

## 11. Credentialed CORS and cookie sessions

If the frontend uses cross-origin cookies/sessions, the response typically needs:

```http
Access-Control-Allow-Origin: https://portal.customer-a.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

When allowing credentials, do not use `Access-Control-Allow-Origin: *`. The server must return a specific verified origin. Browsers also enforce cookie rules such as `SameSite`, `Secure`, and domain/path; CORS does not automatically cause cookies to be sent or make them safe.

Credentialed CORS increases the importance of CSRF protection because browsers can attach cookies automatically per their rules. CORS is not a complete CSRF defense. Use appropriate `SameSite`, CSRF tokens or custom request headers per application model, Origin/Referer checks as an additional layer, and never perform state-changing operations via GET.

In particular, a simple request or form submission can still be sent even if JavaScript cannot read the response. Therefore, never rely on CORS blocking response reads to prevent unauthorized actions.

## 12. Preflight is not a permission check

The browser sends an `OPTIONS` preflight when a cross-origin request needs method/header validation under CORS. Example:

```http
OPTIONS /api/v1/tenants/tenant-a/orders HTTP/1.1
Origin: https://portal.customer-a.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type, x-tenant-id
```

The server returns appropriate CORS headers:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.customer-a.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type, X-Tenant-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Preflight only confirms the browser may send the request under CORS rules. It does not verify tokens, confirm user membership, or prove the caller has `orders:create`. Some preflight requests do not carry cookies or bearer credentials from the actual request; preflight should not pass through the same business authorization logic as a POST request.

The `POST` request following preflight must perform its own authentication and authorization. Non-browser clients can skip preflight altogether.

## 13. Do not reflect Origin arbitrarily

A dangerous configuration is:

```java
response.setHeader("Access-Control-Allow-Origin", request.getHeader("Origin"));
response.setHeader("Access-Control-Allow-Credentials", "true");
```

This code reflects every origin sent by the caller. If the browser sends cookies, a malicious website can be permitted to read responses containing a logged-in user's data.

Compare the exact origin against a managed allowlist. Do not use naive string checks like `endsWith("example.com")` because they can accept `evil-example.com` or deceptive hostnames. Parse origins into scheme/host/port, normalize, and match strictly per policy.

Do not allow broad wildcards, `null` origins, or all subdomains merely to reduce operational effort. If subdomain wildcards are necessary, establish strict domain boundary rules, control subdomain provisioning, and assess subdomain takeover risks. Allow only required schemes/ports.

## 14. CORS and CSRF in multi-tenant applications

CORS and CSRF both involve browsers but address different risks:

| Mechanism | Purpose | Does not protect against |
|---|---|---|
| CORS | Limits browser JavaScript from reading cross-origin responses | Server-side clients spoofing headers; all CSRF operations |
| CSRF token | Proves a state-changing request carries an anti-forgery token bound to the session | Users hit by XSS or stolen credentials |
| SameSite cookie | Restricts certain cases of cookies being sent cross-site | All cross-site or same-site requests |
| Authentication | Identifies the principal | Principal lacking permission on tenant/object |
| Tenant authorization | Confines principal to granted tenant and resources | XSS on a trusted origin if attacker acts via user session |

If using cookie authentication, evaluate CSRF on every state-changing endpoint. An `Origin` check can be an additional signal, but should not be the sole mechanism if requests can arrive from non-browser clients or headers are omitted in legitimate flows.

With bearer tokens stored in JavaScript and sent via `Authorization`, traditional CSRF may be less applicable because browsers do not automatically attach that header to ordinary cross-site requests; however, XSS and token theft remain risks. Never use CORS as a substitute for token or XSS protection.

## 15. Example Spring Security CORS configuration

Example configuring an exact-origin allowlist:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of(
        "https://portal.customer-a.com",
        "https://app.customer-b.net"
    ));
    config.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "X-Tenant-ID", "X-CSRF-TOKEN"
    ));
    config.setExposedHeaders(List.of("ETag", "X-Request-Id"));
    config.setAllowCredentials(true);
    config.setMaxAge(Duration.ofMinutes(10));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.OPTIONS, "/api/**").permitAll()
            .anyRequest().authenticated())
        .build();
}
```

This is a basic example and requires appropriate Spring Security dependencies and imports. CORS must be processed before authentication steps that could block preflight. `OPTIONS permitAll` does not mean all API operations are permitted; it only avoids requiring user authentication for preflight. Actual business requests still require authorization in the service layer.

In multi-tenant production, the origin list can be loaded from verified configuration or a domain registry. If using a dynamic `CorsConfigurationSource`, cache with TTL/invalidation, limit the number of origins, and never reflect unverified origins. Do not query an arbitrary mapping from `Origin` and treat that result as tenant authorization.

## 16. Example tenant authorization independent of CORS

A service can separate these steps:

```java
@GetMapping("/api/v1/tenants/{tenantId}/orders")
public Page<OrderResponse> getOrders(
        @PathVariable UUID tenantId,
        @AuthenticationPrincipal Jwt jwt,
        Pageable pageable) {

    UUID userId = UUID.fromString(jwt.getSubject());
    Tenant tenant = tenantService.requireActive(tenantId);

    membershipService.requireMember(userId, tenant.getId());
    permissionService.require(userId, tenant.getId(), "orders:read");

    return orderService.findByTenant(tenant.getId(), pageable);
}
```

In this example:

- The CORS layer decides whether a browser origin can read the response.
- Spring Security verifies the JWT and establishes the principal.
- Tenant service verifies the tenant exists and is active.
- Membership/permission service verifies the user has permissions within the tenant.
- Repository queries only data within the verified tenant.

In production code, method security, a policy engine, or an immutable tenant context can be used. Whichever approach is chosen, never derive `tenantId` from `Origin` and never skip membership checks merely because the request came from an allowlisted frontend domain.

## 17. Handling multiple frontend origins for a tenant

One tenant may have multiple frontends:

- Main portal and administrative site.
- Staging/preview applications.
- Legacy domains during migration.
- Integrated partner applications.

Do not allow all of `*.customer-a.com` if the tenant can create arbitrary subdomains or a subdomain could be taken over. Store exact origins including scheme, host, and port; verify domain ownership; track active/revoked status and expiration dates for temporary domains.

Staging origins must not automatically be permitted to call production APIs. Separate allowlists by environment. When a domain is removed, delete its CORS mapping and related caches; also inspect custom host mappings and certificates to prevent stale domains from continuing to be served.

An origin allowed for tenant A must not automatically be usable for tenant B solely because they belong to the same organization. Even an origin bound to tenant A grants no membership to users within tenant A.

## 18. Caching CORS responses properly

If `Access-Control-Allow-Origin` varies by request `Origin`, the response needs `Vary: Origin` so intermediate caches do not serve one origin's response to another origin.

For preflight, responses may depend on:

- `Origin`
- `Access-Control-Request-Method`
- `Access-Control-Request-Headers`

Therefore, include the corresponding `Vary` headers if the response is cached. `Access-Control-Max-Age` lets browsers cache preflight results for a set duration; when policy changes, long cache durations may cause browsers to continue using stale decisions until expiry.

For responses containing tenant/user data, cache policies must be designed independently of CORS. `Vary: Origin` does not partition data by user or tenant. Proper cache keys or `Cache-Control: private/no-store` are needed depending on sensitivity. Never let a CDN cache responses with credentials or private data shared across principals.

## 19. Common implementation mistakes

| Configuration/mistake | Risk | Fix |
|---|---|---|
| Using `Origin` to select tenant | Caller spoofs tenant via header | Use a tenant selector with server-side membership verification |
| Treating Origin allowlist as authorization | Any user from a valid origin may get overly broad access | Independent authentication and tenant/object authorization |
| Reflecting every Origin | Malicious website can read credentialed responses | Exact allowlist and no arbitrary reflection |
| `Access-Control-Allow-Origin: *` with credentials | Invalid configuration per browser and indicates overly broad policy | Return a specific verified origin |
| Checking only preflight | Non-browser clients skip preflight | Validate actual requests on the server |
| Dropping CSRF because CORS is configured | Cookies are sent automatically in certain cross-site requests | CSRF token, SameSite, and state-changing request controls |
| Trusting `X-Tenant-ID` without verification | Cross-tenant data access | Authenticate principal and verify membership/permissions |
| Trusting `X-Forwarded-Host` from any peer | Host spoofing and incorrect tenant mapping | Trust only verified proxies, validate against domain registry |
| Using broad subdomain wildcards | Subdomain takeover or unintended origins | Exact origin, ownership verification, and lifecycle |
| Caching without `Vary: Origin` | CORS responses served to the wrong origin | Add Vary and verify cache keys |

## 20. Testing CORS and tenant authorization

Tests must distinguish browser behavior from API server behavior. CORS is enforced by browsers; calling an API with curl does not simulate the browser's decision on whether JavaScript can read the response.

| Test group | Scenario | Expected outcome |
|---|---|---|
| Allowed origin | Browser from allowlisted origin calls API | Correct CORS headers; request still passes authz |
| Disallowed origin | Browser from non-allowlisted origin | Browser cannot read response; server still processes auth/authz per policy |
| Forged Origin | curl sends tenant A's `Origin` with a token not belonging to tenant A | No access to tenant A |
| Missing Origin | Server-side client omits Origin | Authorization still works normally |
| Tenant path tampering | Tenant A user changes path to tenant B | Denied if lacking membership/permission |
| Tenant header tampering | Change `X-Tenant-ID` to another tenant | Denied; no cross-tenant data read |
| Host tampering | Send unregistered Host/X-Forwarded-Host | Host rejected or no tenant context created |
| Token claim | Token with wrong issuer/audience/expiry or mismatched tenant claim | Authentication/authorization denies |
| Preflight | OPTIONS with allowed or disallowed method/header | Accurate CORS response; grants no business permissions |
| Credentialed CORS | Cookie session and exact allowed origin | Credentials handled by browser per policy; CSRF still enforced |
| CSRF | Cross-site state-changing request using cookies | Blocked by appropriate CSRF controls |
| Cache | Two origins/tenants receiving different responses | Cached CORS/data responses never mixed up |
| Object scope | Same-tenant user lacking permission on specific order | Denied by object authorization |

Example server-side test with MockMvc sending a spoofed `Origin` to prove it does not alter tenant authorization:

```java
mockMvc.perform(get("/api/v1/tenants/{tenantId}/orders", tenantB)
        .header("Origin", "https://portal.tenant-a.example")
        .with(jwt().jwt(jwt -> jwt.subject(userA.toString()))))
    .andExpect(status().isForbidden());
```

This test verifies the server does not use Origin as proof of membership. Browser integration tests are also required to confirm CORS headers are actually enforced by browsers. A standalone MockMvc test does not simulate the Same-Origin Policy.

## 21. Multi-tenant design checklist without relying on CORS

- [ ] CORS is used solely to control browser cross-origin response reading.
- [ ] `Origin` is never used as a credential, user identity, or proof of tenant membership.
- [ ] CORS allowlists are managed separately from tenant membership and authorization policies.
- [ ] Tenant selectors from path, host, header, or token are verified server-side.
- [ ] Hosts/custom domains have verified ownership and forwarded hosts are trusted only from trusted proxies.
- [ ] Access tokens have signature, issuer, audience, expiry, and claims verified per profile.
- [ ] User/service principals have valid membership and permissions in the tenant.
- [ ] Queries and object access are always tenant-bound with object-level checks.
- [ ] Preflight is not treated as authentication or authorization.
- [ ] Actual requests always check auth and permissions even when CORS permits the origin.
- [ ] Credentialed CORS uses exact origins; never wildcards with credentials.
- [ ] Cookie authentication has appropriate CSRF protection, SameSite, and Secure attributes.
- [ ] No arbitrary Origin reflection or uncontrolled subdomain wildcards.
- [ ] Dynamic CORS mappings have cache invalidation, environment separation, and auditing.
- [ ] Cached responses include `Vary: Origin` when needed; tenant data is cached per principal/tenant or not cached.
- [ ] Tests cover forged Origin, missing Origin, tenant tampering, custom hosts, and browser CORS behavior.

## Conclusion

CORS is a browser policy governing which origin's JavaScript may read responses. It does not prove who is calling the API and grants no access to a tenant. Treat the tenant in the path, host, header, or token as a selector/context requiring verification; authenticate the principal, check membership and permissions, and bind every query to the tenant and object scope. CORS allowlists may reference tenant domains to emit suitable browser responses, but must remain separate from authorization. Combining proper CORS with authentication, tenant authorization, object-level checks, and CSRF protection prevents multi-tenant APIs from relying on a header any caller can fabricate.
