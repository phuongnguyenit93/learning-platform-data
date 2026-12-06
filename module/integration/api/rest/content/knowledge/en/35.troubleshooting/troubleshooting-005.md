# 401 and 403 Due to Token, Scope, Object Permissions, or CSRF

An application calls `GET /v1/orders/ord-42` and receives `403 Forbidden`. The developer assumes "the JWT expired", refreshes the token, and is still rejected. On another screen, `POST` returns 403 even though `GET` in the same session works fine. If you fix it by deleting `@PreAuthorize`, adding `permitAll()`, or disabling CSRF app-wide, the error may disappear while a security vulnerability opens up.

In the **Troubleshooting** chapter of module `INTEGRATION_API_REST`, this lesson guides you through pinpointing the **exact layer that rejected a request** in a Java/Spring REST API and verifying the cause via HTTP, logs, token claims, authorization policies, and integration tests. It ties together resource/URI design, authentication, authorization, Problem Details, observability, and API testing.

**Objectives:** distinguish 401/403/404; understand Bearer tokens and `WWW-Authenticate`; inspect JWT issuer, audience, expiry, and signature; separate scopes from permission to read/modify the *right object*; recognize CSRF when using cookies/sessions; distinguish CORS preflight; and write tests proving required access is granted while unauthorized access remains blocked.

## 1. Do Not Guess the Root Cause from HTTP Status Alone

Requests can be blocked by a gateway, proxy, WAF, CORS, CSRF, authentication filters, route policy, method security, or service/domain authorization:

~~~mermaid
flowchart TD
    C[Browser/mobile/API client] --> G[Gateway / WAF / ingress]
    G --> F[Spring Security filter chains]
    F --> A[Authentication / token validation]
    F --> X[CSRF / CORS policy if applicable]
    A --> P[Route and method authorization]
    X --> P
    P --> O[Object-level authorization]
    O --> S[Business service + repository]
    G -. "May block before app" .-> E[HTTP 401 / 403 / 404]
    F -. "May reject" .-> E
    P -. "Missing scope/role" .-> E
    O -. "Wrong tenant/owner" .-> E
~~~

The diagram highlights **control boundaries**, not the exact execution order of every filter. In Spring Security, CSRF can reject a POST before the controller runs; a request blocked at the gateway may not even generate an application log entry.

| Symptom | Suspected cause | How to distinguish |
| --- | --- | --- |
| `401` when Authorization is omitted | Missing credentials | `WWW-Authenticate`, actual HTTP request |
| `401` with `invalid_token` | Token rejected | JWT/opaque decoder, `iss`, `aud`, `exp`, signature |
| `403` with `insufficient_scope` | Valid token, missing required permission | Scope claim → GrantedAuthority → route rule |
| `403` despite valid scope | Wrong object/tenant/owner or CSRF | Service policy, CsrfFilter, logs |
| `403` only on cookie-based POST/PUT/PATCH | Missing/invalid CSRF token | Authentication type and CSRF repository |
| `404` accessing another user's order | Existence-hiding policy | Permission-filtered queries, cross-tenant tests |
| Browser reports CORS, curl succeeds | Preflight or CORS headers blocked | OPTIONS, Origin, Access-Control-* |
| Returns 302/HTML login instead of JSON | Form-login chain/SSO/proxy | Chain matcher and entrypoint |
| Fails only in one region/release | IdP/JWKS/proxy/clock/config mismatch | Compare deployment metadata and traces |

At the very start, record **method, route template, timestamp, environment, actual HTTP status, `Content-Type`, `WWW-Authenticate`, and request ID/trace ID**. Never paste real tokens or cookies into issues, shared logs, or untrusted decoding tools.

## 2. 401, 403, and 404: Different Semantics

The name `401 Unauthorized` is misleading. In HTTP, 401 primarily means the request **lacks valid authentication credentials** for the target resource. `403 Forbidden` means the server understands the request but **refuses to authorize it**. A valid token can receive 403 due to missing scopes or lacking permission on a specific resource.

| HTTP | When typically returned | Client behavior |
| --- | --- | --- |
| **401 Unauthorized** | Missing, expired, or invalid access token | Obtain valid credentials via auth flow; bounded retry |
| **403 Forbidden** | Authenticated but lacks permission, or blocked by CSRF filter | Do not refresh infinitely; check policy or CSRF |
| **404 Not Found** | Resource missing; or intentionally hiding out-of-scope resource | Do not infer whether the resource exists |
| **400 Bad Request** | Malformed Authorization header or unparseable request | Fix request rather than just swapping tokens |

For HTTP `401`, the response must include one or more appropriate `WWW-Authenticate` challenges. For Bearer tokens per RFC 6750, the examples below are **illustrative contracts**—not every framework produces this exact JSON body by default.

**Missing bearer:**

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/auth-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
~~~

**Rejected token:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-token",
  "title": "Invalid authentication credentials",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN"
}
~~~

**Valid bearer lacking required scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders.write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/insufficient-scope",
  "title": "Insufficient permissions for operation",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
~~~

In `WWW-Authenticate`, `realm`, `error`, and `scope` carry Bearer challenge semantics. Expose required scopes only if policy permits, and never list hidden permissions or sensitive object details. `code` in the body is an RFC 9457 Problem Details **extension**, not a mandatory member.

**Important exception:** not every 403 proves the caller is authenticated. For example, `CsrfFilter` rejects requests before authentication; a WAF can return 403; a resource server might have a misconfigured custom entry point. Always trace the **response origin**.

## 3. Inspecting Bearer Access Tokens in the Right Order

A REST Resource Server typically receives:

~~~http
GET /v1/orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

**Never use an OpenID Connect ID token in place of an access token** just because both can be JWTs. An ID token is primarily for the client to verify login; an access token is for the resource server with the proper audience and scopes.

### 3.1. JWT: Decoding Is Not Verifying

A compact JWT/JWS has three parts:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Decoding the payload **does not prove** the signature is valid. Example claims of a verified access token:

~~~json
{
  "iss": "https://idp.example.com/realms/commerce",
  "sub": "user-381",
  "aud": ["orders-api"],
  "exp": 1795000000,
  "nbf": 1794996400,
  "iat": 1794996400,
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-a"
}
~~~

`exp`, `nbf`, and `iat` are **NumericDate values in seconds since the Unix epoch**, not milliseconds. The example numbers only illustrate the data type, not a usable token.

| Condition | Signal when wrong | What to verify |
| --- | --- | --- |
| `Authorization` header | `401` | Sent to right host, proxy preserves header, valid Bearer scheme |
| Signature and algorithm | `401 invalid_token` | Trusted JWKS/keys, `kid`, algorithm allowlist, key rotation |
| `iss` | `401` | Issuer matches realm/environment accepted by backend |
| `aud` | `401` when audience checked | Token is issued for `orders-api`, not another client/API |
| `exp` | `401` | Expired, clock skew, time sync |
| `nbf` | `401` | Token not yet valid or server clock skewed |
| Token type | `401` | JWT vs. opaque; access token vs. ID token |
| `scope`/`scp` | Usually `403` after token verified | How converter maps claim into authorities |
| `tenant_id`/`sub` | `403` or `404` per object policy | Whether principal is allowed to view that specific resource |

**Inspection steps:**

1. Verify the actual request carries `Authorization`, especially after redirects or hostname rewrites at ingress.
2. Validate the token with a trusted validator: signature, allowed algorithms, trusted issuer, audience, expiry, and not-before.
3. For JWTs, look up `kid` against the app's trusted JWKS; **never** fetch keys from arbitrary caller-controlled headers. Never accept `alg=none`.
4. For opaque tokens, verify introspection flow and active status; do not try to parse them as JWTs.
5. Only **after authentication succeeds** check scopes/roles and object permissions.

### 3.2. Environment Bugs That Look Like "Bad Token"

- **Wrong environment:** staging access token sent to production; `iss` or `aud` mismatches.
- **JWKS rotation:** token carries a new `kid` that collector/proxy/backend has not yet fetched, causing 401s for a subset of tokens.
- **Clock skew:** unsynchronized clocks trip `exp`/`nbf`; never disable expiry checks as a quick fix.
- **Wrong audience:** token issued for Inventory API sent to Orders API; even if scope names look familiar, it is invalid for this resource.
- **Gateway header stripping:** client sends Bearer, yet the app never receives it; compare gateway and app access logs without logging raw tokens.
- **Revocation:** self-contained JWTs remain acceptable until `exp` unless revocation mechanisms are used; opaque tokens can be reported inactive by introspection. Do not infer validity from token shape alone.

### 3.3. If 401s Spike After a Deploy

Compare `issuer-uri`, audience, trust stores, DNS/egress to JWKS, NTP/clock sync, key caching, and decoder logic by **region and deployment version**. A JWT key rollout failure is completely different from a single user's expired token. Never log raw tokens to debug; log approved categorized reason codes and correlation IDs.

## 4. Scopes and Roles: Valid Tokens Can Still Get 403

**Authentication** establishes a trusted principal and claims; **authorization** decides whether the principal may perform the requested action. Scopes describe coarse-grained action permissions, **not** access to every order.

| Endpoint | Example route permission | Additional business permission required |
| --- | --- | --- |
| `GET /v1/orders` | `orders.read` | List only orders within allowed scope |
| `GET /v1/orders/{id}` | `orders.read` | Tenant/owner or authorized role |
| `POST /v1/orders` | `orders.write` | Permission to use shipping address and tenant |
| `PATCH /v1/orders/{id}` | `orders.write` | Owner/role, order state, field-level policy |
| `GET /v1/admin/orders` | Special admin privilege | Explicit tenant and administrative scope |

A typical JWT authority mapping in Spring Security:

~~~text
JWT:
  "scope": "orders.read orders.write"

GrantedAuthority:
  SCOPE_orders.read
  SCOPE_orders.write
~~~

With `.hasAuthority("SCOPE_orders.write")`, a token holding only `orders.read` receives 403 on POST even though signature, issuer, and audience are valid. If a custom converter emits `ROLE_orders.write` or `SCOPE_read`, the policy will also deny access even when a developer "sees the scope" in the JWT. Compare **claim → converter → GrantedAuthority → matcher**.

`hasRole("ADMIN")` checks `ROLE_ADMIN` with the default prefix, whereas `hasAuthority("SCOPE_orders.read")` matches the exact authority string. OIDC `openid`/`profile` scopes do not grant order read/create permissions by default. Never trust `role` from a request body or header as an authority source.

### 4.1. Spring Boot 3 / Spring Security 6: Sample Resource Server Config

The following API uses **header-based Bearer access tokens only**, never accepting session cookies to authenticate `/v1/**` routes. Requires `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/v1/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Appropriate only if this API does not authenticate via auto-sent cookies.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/v1/orders", "/v1/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/v1/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.PATCH, "/v1/orders/*")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.com/realms/commerce
~~~

`issuer-uri` supports discovery and configures a decoder to verify signatures and issuer per Spring's defaults; **never assume declaring issuer alone validates the `orders-api` audience**. Add an audience validator per your Spring version or configure the `JwtDecoder` explicitly, then add integration tests proving tokens with `aud=["other-api"]` are rejected. Never disable signature, issuer, or expiry checks to reduce 401s.

**Limitations of this sample config:** It only matches `/v1/**`; URLs outside that matcher must be protected by another chain or a deny-all fallback. If the app also serves form login/sessions, the web chain must keep CSRF enabled. `csrf.disable()` here is not a "403 fix"; it relies on the fact that browsers **do not automatically attach** JavaScript-set Bearer headers like session cookies. If Bearer tokens are stored in cookies and read by the server for auth, CSRF risk remains.

### 4.2. IdPs Emitting `scp` or `permissions` Claims

Some IdPs emit `scp` as an array instead of a `scope` string. When a custom converter is needed:

~~~java
import java.util.List;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

Converter<Jwt, AbstractAuthenticationToken> converter = jwt -> {
    List<String> scopes = jwt.getClaimAsStringList("scp");
    if (scopes == null) scopes = List.of();

    var authorities = scopes.stream()
        .filter(s -> s.matches("[a-zA-Z0-9._:-]{1,80}"))
        .map(s -> new SimpleGrantedAuthority("SCOPE_" + s))
        .toList();
    return new JwtAuthenticationToken(jwt, authorities);
};

// Wire into resource server config if needed:
// .oauth2ResourceServer(oauth2 -> oauth2
//     .jwt(jwt -> jwt.jwtAuthenticationConverter(converter)))
~~~

This snippet **replaces** the default converter—do not add it if your IdP already uses standard `scope`. In practice, test claim types, nulls, duplicates, ordering, and ensure policy does not grant unintended permissions. Read claims only after JWT verification, never accepting permissions from client-sent metadata.

## 5. Object-Level Authorization: Right Scope Can Still Mean 403/404

**BOLA (Broken Object Level Authorization)** or IDOR occurs when users swap an ID in the URL to read/modify resources they do not own. `SCOPE_orders.read` permits the read action under policy; it **does not mean reading every order**.

~~~text
GET /v1/orders/ord-42
JWT: sub=user-b, tenant_id=tenant-b, scope=orders.read

Resource ord-42:
  owner_id=user-a, tenant_id=tenant-a
~~~

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Security filter
    participant S as Orders service
    participant D as Database
    C->>A: GET /v1/orders/ord-42 + Bearer
    A->>A: Verify token and require orders.read
    A->>S: Trusted principal
    S->>D: SELECT WHERE id, tenant_id, owner_id
    alt Permitted resource
        D-->>S: Order
        S-->>C: 200 Order DTO
    else Unauthorized or non-existent
        D-->>S: Empty
        S-->>C: 404 (existence-hiding policy)
    end
~~~

In this example, choosing **404** for both non-existent and unauthorized objects avoids leaking whether the resource exists. Internal APIs may prefer **403** to signal insufficient access. Whether choosing 403 or 404, publish the policy and ensure differences in counts, error details, links, or timing do not leak sensitive data.

### 5.1. Filtering Directly at the Repository

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrderRepository extends JpaRepository<OrderEntity, String> {
    @Query("""
        select o from OrderEntity o
        where o.id = :id
          and o.tenantId = :tenantId
          and o.ownerId = :ownerId
        """)
    Optional<OrderEntity> findVisible(
        @Param("id") String id,
        @Param("tenantId") String tenantId,
        @Param("ownerId") String ownerId
    );
}
~~~

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderView read(String orderId, JwtAuthenticationToken auth) {
        String tenantId = auth.getToken().getClaimAsString("tenant_id");
        String ownerId = auth.getToken().getSubject();

        if (tenantId == null || tenantId.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new org.springframework.security.access.AccessDeniedException(
                "Missing required identity claims");
        }

        OrderEntity order = orders.findVisible(
            orderId, tenantId, ownerId
        ).orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND, "Order not found"));

        return new OrderView(order.getId(), order.getStatus().name());
    }
}

record OrderView(String id, String status) {}
~~~

`OrderEntity` illustrates `id`, `tenantId`, `ownerId`, and `status`. `JwtAuthenticationToken` fits JWT Resource Servers; for opaque tokens/sessions, extract the trusted principal via the corresponding adapter. Treating `sub` directly as `ownerId` is valid **only if the domain models `ownerId` with the same identifier as `sub`**; many systems map via an account/customer table. Admin or delegated accounts require explicit policies—never grant access by dropping tenant filters.

**Easy-to-miss surfaces:** List endpoints must filter permissions **before** pagination/counts; nested resources like `/v1/orders/{orderId}/lines/{lineId}` must verify the line belongs to the order; shipping addresses in POST must belong to the caller; PATCH must enforce both object *and field* permissions; updates should use conditional writes/transactions to prevent races between permission checks and commits.

Mocking a repository to return `Optional.empty()` does not prove BOLA resistance. Write integration tests against a real database with two tenants, two owners, and multiple orders, asserting counts, links, and projections as well.

## 6. CSRF: Why Does GET Succeed While POST/PUT/PATCH Returns 403?

**Cross-Site Request Forgery (CSRF)** happens when a malicious page tricks a user's browser into sending a state-changing request to an application to which the browser automatically attaches the **victim's credentials** (typically a session cookie). If the server only checks the login cookie, it cannot tell whether the user intended the action.

### 6.1. Using JWTs Does Not Decide Whether CSRF Is Needed

| Auth mechanism | Browser auto-attaches credentials? | CSRF policy |
| --- | --- | --- |
| Session cookie / Form login | Yes, per cookie policy | **Requires** CSRF protection for state-changing actions |
| Bearer in `Authorization` header added by client | Not attached automatically on cross-site requests | Usually safe to disable CSRF **only for bearer-only APIs**; XSS protection still required |
| JWT stored in cookie, read from cookie for auth | Yes | **Still vulnerable to CSRF**; never skip just because it is a JWT |
| API accepting both Bearer header and session cookie | Has an auto-authenticated cookie path | Needs proper CSRF policy for cookie paths, or separate chains |

Cookie `SameSite=Lax`/`Strict` mitigates some vectors but does not guarantee all state-changing requests are safe. Depending on architecture, use CSRF tokens, `Secure`/`HttpOnly` cookies, trusted `Origin`/`Referer` checks, XSS defenses, and re-verification on sensitive actions.

### 6.2. Cookie Request Missing CSRF Token

~~~http
POST /web/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=<session-cookie>
Content-Type: application/x-www-form-urlencoded

displayName=Lan
~~~

A session-based Spring Security app with CSRF enabled rejects that POST with **403** if the token is missing or wrong, even though GET on the profile page succeeds with the same cookie. `GET` is a safe method under HTTP semantics and normally skips CSRF; `POST`/`PUT`/`PATCH`/`DELETE` are protected.

Example of a template engine rendering a server-issued token in a form:

~~~html
<form method="post" action="/web/profile">
  <input type="hidden" name="_csrf" value="SERVER_RENDERED_TOKEN">
  <input type="text" name="displayName">
  <button type="submit">Save</button>
</form>
~~~

`SERVER_RENDERED_TOKEN` is a placeholder—**never** hardcode tokens in real forms. Templates must pull the token from Spring Security's `CsrfTokenRepository` and escape properly. For SPAs sending JSON via JavaScript, configure token retrieval, the matching request header, and deferred token/XOR masking per Spring Security 6. Creating an `XSRF-TOKEN` cookie alone does not mean the server validates it properly if the request handler isn't configured.

**Proper diagnosis:** check whether `CsrfFilter` applies, whether a token was issued and bound to the session, whether it rotates on login/logout, and whether the frontend sends the right header/form field. **Never disable CSRF globally to fix a 403 POST.**

### 6.3. Separating Bearer API and Web Session Chains

An application may need two `SecurityFilterChain` beans:

- `/v1/**` for stateless APIs using Bearer header tokens only (Section 4).
- `/web/**` for browser sessions using cookies, form login, and CSRF.

Web chain example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(2)
SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/web/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults());
    return http.build();
}
~~~

This is an **excerpt** inside a `@Configuration` class, not a complete login/logout setup. Define the API chain order (`@Order(1)`) and an appropriate fallback for remaining URLs. Default form login uses `/login`, which falls outside `/web/**`; for a working login flow, configure the login page/processing URL and matchers so those paths are protected/permitted properly. Do not treat this snippet as a full app configuration.

### 6.4. 403 from CSRF vs. 403 from Scope

When a POST gets 403:

1. Verify whether the request uses **cookies** or a **Bearer header** and which chain matched.
2. Check safe server logs for `MissingCsrfTokenException` / `InvalidCsrfTokenException`.
3. Check whether authentication succeeded and which authorities are present.
4. Once CSRF passes, the request can still return 403 due to missing role/scope or object permissions. **A request can violate multiple checks**, and only the first failure evaluated appears in the response.

On a bearer-only API, if POST still returns 403, do not blame CSRF right away: check for missing `SCOPE_orders.write` or object-policy denial.

## 7. CORS Preflight: Browser "CORS Error" Does Not Mean Business 401/403

When JavaScript on `https://app.example.com` calls `https://api.example.com` with `Authorization` and JSON, the browser normally sends an **OPTIONS preflight**:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Preflight **does not carry the POST request's access token**. If `AuthorizationFilter` demands Bearer on every OPTIONS and CORS isn't processed first, preflight is blocked before the real POST is ever sent. The browser typically logs "blocked by CORS policy"; the server records 401/403 on the preflight, not on POST.

Distinguish clearly:

- **CORS** is a browser policy controlling which origins may read responses or send certain cross-origin requests. It does not replace authentication or authorization.
- **CSRF** protects state-changing actions using browser-attached credentials, especially session cookies.
- **Scope/object-level authorization** must still be enforced on business requests even when CORS allows the origin.
- `curl`/Postman do not enforce browser CORS policies; succeeding in `curl` does not prove browser CORS is configured properly.

### Origin-Restricted CORS Config in Spring

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(
        List.of("GET", "POST", "PATCH", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(
        List.of("Authorization", "Content-Type", "If-Match"));
    config.setAllowCredentials(false); // Bearer-only API, no cookies.
    config.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/v1/**", config);
    return source;
}

// Enable in API SecurityFilterChain:
// http.cors(Customizer.withDefaults());
~~~

If the UI uses cross-origin cookies, coordinate `allowCredentials`, explicit origin lists, cookie flags, CORS responses, and CSRF; **never combine wildcard `Access-Control-Allow-Origin: *` with credentials**. Never fix CORS by setting `permitAll()` on order-creation POSTs. Even from an allowed origin, callers must still present a valid Bearer token, required scopes, and resource permissions.

## 8. Repeatable Diagnostic Workflow

~~~mermaid
flowchart TD
    A["401/403 observed or browser blocked"] --> B{"Did request reach app?"}
    B -- No --> G["Check gateway/WAF/ingress/CORS"]
    B -- Yes --> C{"Properly authenticated?"}
    C -- No --> D["401: token/header/issuer/audience/expiry/key"]
    C -- Yes --> E{"Blocked by CSRF or CORS?"}
    E -- Yes --> F["Session/CSRF token/preflight/chain"]
    E -- No --> H{"Sufficient scope/role for route?"}
    H -- No --> I["403: converter, matcher, method rule"]
    H -- Yes --> J{"Object/tenant permission?"}
    J -- No --> K["403 or 404 per policy"]
    J -- Yes --> L["Investigate business rules and custom errors"]
~~~

### Step 1 — Minimal Request Reproduction

Capture URL/method, status, response headers, UTC timestamp, release/environment, and correlation ID. Check the Network tab to separate `OPTIONS` from `POST`. With `curl`, pass a safely issued test token via environment variable or secret manager—never embed tokens in URLs, shared stdout, or docs:

~~~bash
# ACCESS_TOKEN is a TEST token from a secure environment.
curl -i -sS "https://api.example.com/v1/orders" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json"
~~~

Also test a request **without the header** to inspect `WWW-Authenticate`; never use real customer tokens in support channels.

### Step 2 — Identify Response Origin

| Wire/log signal | Layer to inspect |
| --- | --- |
| Request ID absent from application logs | Gateway, ingress, WAF, CORS preflight |
| Bearer challenge with `invalid_token` | JWT decoder / opaque introspector |
| Bearer `insufficient_scope` | Authority mapping or scope policy |
| Log `Missing CSRF token` / `Invalid CSRF token` | `CsrfFilter` + session/browser client |
| Security logs show authenticated, controller never runs | Request matcher / method security / CSRF |
| Controller/service ran and threw 403/404 | Object-level auth, tenant/owner, business policy |
| Returns 302 and HTML login form | Browser/form chain or reverse proxy login redirect |

Errors may be handled across `AuthenticationEntryPoint`, `AccessDeniedHandler`, and `@RestControllerAdvice`. A controller advice **will not necessarily see** exceptions thrown by earlier security filters. To standardize on `application/problem+json`, configure handlers at the right layers and verify actual responses; 401 Bearer responses still need `WWW-Authenticate`.

### Step 3 — Inspect Chains and Policies

In Spring Security 6, check:

1. Which chain `securityMatcher` selects, `@Order`, and whether paths were rewritten?
2. Is authentication via `BearerTokenAuthenticationFilter`/JWT decoder or session/form login?
3. `hasAuthority`, `hasRole`, `@PreAuthorize`, and actual mapped `GrantedAuthority` instances?
4. Is `CsrfFilter` blocking unsafe methods? Does `CorsFilter` handle preflight before auth?
5. Do service/repository layers check tenant, owner, nested resources, and field permissions before reading/writing?

You can temporarily enable diagnostic logging in a test environment:

~~~yaml
logging:
  level:
    org.springframework.security: DEBUG
~~~

Bound the duration and scope; **never leave broad DEBUG/TRACE enabled indefinitely in production**. Never log raw JWTs, session cookies, CSRF tokens, emails, or full claims. Use approved reason codes, trace IDs, route templates, and minimal metadata.

### Step 4 — Fix the Right Variable, Then Re-Test Denials

- Wrong issuer/audience → fix auth flow or backend trust config, **never disable JWT validators**.
- Missing scope → fix approved permission policy or client login/consent flow, never switch to `permitAll()`.
- Wrong Spring authorities → fix converter/claim mapping verified by tests.
- Cookie POST missing CSRF → issue/send valid CSRF token, keep CSRF on session chains.
- User A reading resource B → **keep 403/404** and prove zero data leakage.
- Preflight failing CORS → fix origin/header/method allowlists without opening business endpoints unauthenticated.

After every fix, run both **positive** (authorized succeeds) and **negative** (unauthorized rejected) tests. If only positive tests pass, you may have accidentally removed a guard.

## 9. Testing 401/403/CSRF/BOLA in Spring

### 9.1. Recommended Test Matrix

| Case | Where to test | Expected outcome |
| --- | --- | --- |
| Missing Authorization | HTTP + security filter | 401 + Bearer challenge |
| Bad signature, expired, wrong issuer JWT | Resource Server integration | 401 `invalid_token` |
| Valid signature, wrong `aud` (not `orders-api`) | Decoder validator integration | 401 if policy requires audience |
| JWT with `orders.read` on GET list | MockMvc route + service | 200, scoped data only |
| JWT with `orders.read` only on POST create | MockMvc route | 403, service not invoked |
| JWT with `orders.read` reading another tenant's order | DB integration | 404/403 per policy, zero data leaked |
| Cookie session POST without CSRF | Browser chain integration | 403 |
| Cookie session POST with CSRF | Browser chain integration | Passes security, valid business response |
| Preflight OPTIONS from allowed origin | CORS/security integration | Valid preflight without requiring Bearer |
| Preflight from disallowed origin | CORS integration | No CORS permission granted |
| JWKS rotation, token with new `kid` | Decoder/JWKS integration | Reloads keys per policy without disabling verify |
| Gateway drops Authorization | End-to-end/staging | Catches 401 source before release |

### 9.2. Testing Route Scopes with MockMvc

Spring Security Test's `jwt()` simulates a `JwtAuthenticationToken` and **does not verify signatures**. It is suitable for testing route/role rules and post-authentication behavior.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void readScopeDoesNotAllowCreate() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))
                .jwt(j -> j.claim("tenant_id", "tenant-a")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"items\":[{\"sku\":\"BOOK-42\",\"quantity\":1}]}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orderCommandService);
}

@Test
void readScopeAllowsList() throws Exception {
    mockMvc.perform(get("/v1/orders")
            .with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))
                .jwt(j -> j.claim("tenant_id", "tenant-a"))))
        .andExpect(status().isOk());
}
~~~

This is a **test excerpt**. It requires `MockMvc` configured with Spring Security filters, mocked controllers/services, and matching fixtures. The POST test alone proves 403 without distinguishing scope from CSRF; inspect the active chain and verify bearer-only API test configuration as in Section 4. Mock services may need resetting between tests so `verifyNoInteractions` reflects only the current request.

### 9.3. Testing Missing Bearer and Real JWT Validation

~~~java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@Test
void missingBearerReturns401Challenge() throws Exception {
    mockMvc.perform(get("/v1/orders"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "WWW-Authenticate",
            org.hamcrest.Matchers.containsString("Bearer")));
}
~~~

To prove **JWT signature/issuer/audience/exp** are genuinely checked, do not use `.with(jwt())`. Send real signed tokens in integration tests backed by a test JWKS/IdP or configured `JwtDecoder` and validators, and assert:

~~~text
No token                         → 401
Invalid signature                → 401
Expired token                    → 401
Wrong issuer                     → 401
Wrong audience                   → 401
Valid token but missing scope    → 403
Valid scope but wrong object     → 403/404 per policy
~~~

With a mocked decoder in tests, you can verify controller flows, **not** signature validation of a real decoder. Keep those two test levels clearly distinct.

### 9.4. Testing CSRF on Web Sessions

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void sessionPostWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/web/profile").with(user("lan")))
        .andExpect(status().isForbidden());
}

@Test
void sessionPostWithCsrfPassesSecurity() throws Exception {
    mockMvc.perform(post("/web/profile")
            .with(user("lan"))
            .with(csrf())
            .param("displayName", "Lan"))
        .andExpect(status().is3xxRedirection());
}
~~~

The second test assumes the controller updates the profile and performs a **3xx redirect**; if your controller returns 200/204, assert against your real contract. `csrf()` generates a matching token in the test framework, yet does not verify real browser cookie/header issuance, token rotation, or CORS. Add client-flow integration tests for those behaviors.

### 9.5. Real BOLA Testing Across Two Tenants

~~~text
Fixture:
  tenant-a, user-a, order-A
  tenant-b, user-b, order-B
  Both tokens hold orders.read.

user-a GET /v1/orders/order-A           -> 200, right data
user-a GET /v1/orders/order-B           -> 404 per existence-hiding policy
user-b GET /v1/orders/order-A           -> 404
user-a GET /v1/orders?size=20           -> contains only order-A
user-a GET /v1/orders/order-B/lines/1   -> 404
user-a PATCH /v1/orders/order-B         -> 404 or 403 per policy
~~~

**Test against real database queries** rather than only mocking the repository. Counts, `hasNext`, links, nested resources, and error messages must never leak `order-B`. For writes, confirm `order-B` **remains unchanged**, even under concurrent requests. Do not rely on tests using different scopes to prove object authorization; both users must hold `orders.read` to isolate the object check.

## 10. Problem Details and Incident Observability

To help clients/SDKs handle denials cleanly, publish stable status and error codes:

| Reason | Example HTTP status | `code` in Problem Details |
| --- | --- | --- |
| Missing bearer | 401 | `AUTH_REQUIRED` |
| Invalid/expired token | 401 | `INVALID_ACCESS_TOKEN` |
| Missing scope | 403 | `INSUFFICIENT_SCOPE` |
| Insufficient object rights (when safe to reveal) | 403 | `OBJECT_ACCESS_DENIED` |
| Resource missing or hidden | 404 | `RESOURCE_NOT_FOUND` |
| Missing/invalid CSRF in session app | 403 | `CSRF_VALIDATION_FAILED` |

Here `code` is an extension, not a required field of **RFC 9457**. On 401, a Problem Details body **does not replace** `WWW-Authenticate`; on object-level 403/404, avoid exposing owner, tenant, or hidden scopes in `detail`. `SecurityFilterChain`, gateways, and MVC controller advice can produce different error representations; test end-to-end rather than assuming one `@RestControllerAdvice` covers all 401/403 responses.

### Essential Metrics and Logs

- HTTP request counts and latency by route template, method, status, and deploy version.
- Authentication failures grouped by **missing**, **invalid signature**, **expired**, **issuer/audience mismatch**, **decoder/IdP unavailable** (matching what the system actually detects).
- Authorization denials grouped by **insufficient scope**, **object access denied**, **CSRF invalid**.
- CORS preflight rejections, JWKS refresh errors, IdP latency, key rotation timelines, clock skew, and regional 401s.
- Trace/request IDs linking gateway → Spring Security → service, without putting tokens or user IDs into high-cardinality metric labels.

Never log raw Bearer JWTs, session cookies, CSRF tokens, PII, or full claims. When a user reports 403, ask for **request ID, UTC timestamp, masked route without sensitive IDs, and HTTP status**—never ask them to paste access tokens into support channels.

### Runbook for Sudden 401/403 Spikes

~~~text
1. Scope: route, method, release, region, timestamp, 401 vs. 403.
2. Correlate gateway/WAF and application logs by request/trace ID.
3. If 401: check header, token type, issuer, audience, exp, JWKS/clock.
4. If 403: check chain, CSRF/CORS preflight, scope/GrantedAuthority.
5. Scopes valid? Check object/tenant/owner queries and 403/404 policy.
6. Reproduce with fixtures and validly issued test tokens.
7. Fix the exact layer—NEVER remove security guards.
8. Run both positive/negative tests and monitor request/error rates post-deploy.
~~~

### "Fixes" to Avoid

| Anti-pattern | Why it is dangerous |
| --- | --- |
| `.anyRequest().permitAll()` | Strips protection from all routes |
| `csrf.disable()` for cookie-session apps | Opens CSRF vulnerabilities on state-changing actions |
| Disabling signature, issuer, audience, or expiry checks | Accepts expired tokens or tokens meant for other APIs |
| Allowing `alg=none` / decoding JWT without verification | Loses assurance that token came from a trusted issuer |
| Trusting client-supplied `tenantId` for authorization | Enables cross-tenant access |
| Checking scope only, then `repository.findById(anyId)` | BOLA/IDOR |
| Wildcard CORS with credentials | Breaks cross-origin isolation in cookie models |
| Returning HTTP 200 with `{"error":"forbidden"}` | Gateways/clients/metrics mistake failure for success |
| Refreshing token in a loop on 403 | Does not grant missing permissions and can trigger retry storms |
| Logging raw JWTs for "easy debugging" | Leaks credentials and user data |

## 11. Practice Exercises

**Exercise 1 — HTTP Status and Cause.** Given four requests: (a) missing Authorization, (b) expired JWT, (c) valid access token with `orders.read` calling POST, (d) access token with `orders.read` accessing another tenant's order. Select the proper status and `WWW-Authenticate`, identify the rejecting layer, and explain when (d) returns 404.

**Exercise 2 — JWT Issuer/Audience.** Staging Orders API trusts issuer `https://idp.staging.example.com` and audience `orders-api`. Mobile sends an **ID token** issued for `mobile-client` whose payload includes `orders.read`. Explain why it cannot be used. Design decoder integration tests for signature, `iss`, `aud`, `exp`, plus a route test using `MockMvc jwt()`, contrasting what each proves.

**Exercise 3 — Fix 403 POST While Keeping CSRF.** In a session-cookie app, GET `/web/profile` succeeds while POST returns 403. Inspect `CsrfFilter`, design form/SPA token delivery, handle token rotation across login/logout, and write tests where missing tokens fail and valid tokens pass. Why is `SameSite` not an absolute guarantee and why is `csrf.disable()` wrong?

**Exercise 4 — Preventing BOLA.** Create two tenants, each with two users and three orders. Write queries scoped by `id/tenant/owner`, test list/detail/nested lines/PATCH, and assert user A's rights do not expose or modify user B's orders. Verify `totalCount`/`hasNext` and Problem Details leak nothing.

**Exercise 5 — CORS vs. Authorization.** A frontend sends Bearer + JSON from another origin; OPTIONS preflight returns 401 before POST. Design a `CorsConfigurationSource` allowlist, test valid preflight vs. rejected origin, and prove POST still requires a valid token, scope, and object permission afterwards.

**Exercise 6 — Regional Key Rotation Incident.** After an IdP key rotation, one region sees a spike in 401s for tokens with the new `kid`. Write a runbook checking JWKS URL/cache/egress, issuer, audience, system clocks, and gateway status. Propose a fix preserving signature validation plus regression tests.

**Self-check hints:** (1) Missing/invalid token → typically 401; missing scope → 403; unauthorized object → 403/404 per policy. (2) ID tokens cannot substitute for access tokens at resource servers; real JWT decoder tests prove signature/claim checks. (3) Session cookies need CSRF protection on unsafe methods; never disable CSRF to fix errors. (4) Scopes only gate actions; row/field access must bind to the authenticated principal. (5) CORS only governs browser origin/preflight rules—it does not replace auth or grant business permissions. (6) Key rotation requires verifying trusted JWKS and cache/retry policies without disabling signature verification.
