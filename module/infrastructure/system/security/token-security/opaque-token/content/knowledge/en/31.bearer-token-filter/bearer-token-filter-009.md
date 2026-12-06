# Anonymous Requests

When implementing an **OAuth 2.0 Resource Server (RS)** with Spring Boot and Spring Security, most examples start from a request carrying an `Authorization: Bearer <access-token>` header. Yet in reality, APIs also receive many requests **without an access token**: public information pages, health checks, product documentation, a catalog endpoint, or requests from unauthenticated clients. **How does `BearerTokenAuthenticationFilter` handle these requests, and why are some treated as anonymous while others return HTTP 401?**

This is the **"Anonymous Requests"** lesson in the **"Bearer token filter"** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module examines **opaque access tokens in OAuth 2.0**, distinguishing them from JWTs, how Resource Servers call **RFC 7662 introspection**, and how scopes, audience, expiration, revocation, caching, and fault tolerance are enforced. Within this lesson, the focus is the **boundary between sending no token, sending an invalid token, and authenticating with Bearer**, how Spring Security places `AnonymousAuthenticationToken` into `SecurityContext`, the meaning of `permitAll()`, `anonymous()`, and `authenticated()`, and tests preventing public endpoints from becoming vulnerabilities.

> **Core message:** **"Missing a Bearer credential" is completely different from "invalid Bearer credential".** Missing a token can be handled under anonymous policy; invalid/expired/revoked tokens must not be treated as anonymous to bypass authentication. `permitAll()` allows a path without requiring authorization, yet **does not mean skipping all authentication filters** in the chain.

**Version scope:** Java examples use **Spring Boot 3.x / Spring Security 6.x** on Servlet/Spring MVC; differences with **Spring Security 7.x** are noted at the end of the lesson. WebFlux has its own filter chain/reactive context; do not copy Servlet APIs verbatim. Example URIs and tokens are dummy data.

## 1. What is an anonymous request?

In the context of an API protected by OAuth2 Bearer tokens, an **anonymous request** is usually a request carrying no credential recognized as valid authentication by active authentication mechanisms.

Example:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Accept: application/json
```

There is no `Authorization` header, so the Bearer token filter **has no access token to introspect**. If Spring Security uses default anonymous authentication, another filter — **`AnonymousAuthenticationFilter`** — can place an **`AnonymousAuthenticationToken`** object into `SecurityContext` when no `Authentication` is present yet.

**Anonymous does not mean the AS verified an "anonymous access token".** It is merely a technical identity used by Spring Security to apply policies for unauthenticated callers. No OAuth protocol requires issuing anonymous tokens to access public content.

### 1.1. Comparing four states

| Request | Bearer filter handling | Authentication in context | Appropriate policy |
|---|---|---|---|
| No Bearer token | Does not perform Bearer authentication | May be anonymous after `AnonymousAuthenticationFilter` | Public route can `permitAll()`; private route returns challenge |
| Valid Bearer token | Passes token through AuthenticationManager/AS | Authenticated Bearer principal | Check scope, audience, object/tenant |
| Invalid Bearer token | Authentication fails | **Does not** automatically fall back to anonymous to grant access | Returns authentication error, usually 401 |
| Valid Bearer token lacking scope | Authentication may succeed | Authenticated principal missing authority | Authorization rejects, usually 403 |

**A request carrying no credentials is not automatically denied:** that depends on route authorization. **A request carrying wrong credentials is not automatically a valid anonymous request either.**

## 2. Which filters participate?

In a Servlet Resource Server using Bearer opaque tokens, the relevant components are:

| Component | Role |
|---|---|
| **`BearerTokenAuthenticationFilter`** | Extracts Bearer credential from the HTTP request and attempts authentication **if present** |
| **`BearerTokenResolver`** | Decides where the token comes from (`Authorization` header by default) |
| **`BearerTokenAuthenticationToken`** | **Unverified** authentication request |
| **`AuthenticationManager`/`OpaqueTokenAuthenticationProvider`** | Authenticates the credential through the configured introspector |
| **`OpaqueTokenIntrospector`** | Verifies the opaque token with the AS/introspection; returns `OAuth2AuthenticatedPrincipal` when accepted |
| **`AnonymousAuthenticationFilter`** | Sets anonymous authentication **if the context has no Authentication yet** |
| **`AnonymousAuthenticationToken`** | Anonymous-style Authentication with a technical principal/authority |
| **`AuthorizationFilter`** | Enforces `permitAll()`, `authenticated()`, `hasAuthority()`, etc. |
| **`ExceptionTranslationFilter`** | Handles access denied/authentication exceptions and triggers the appropriate entry point/handler |
| **`AuthenticationTrustResolver`** | Distinguishes anonymous, remember-me, and authenticated states in policy |

**Do not think of `BearerTokenAuthenticationFilter` and `AnonymousAuthenticationFilter` as two peer OAuth authentication methods.** The first handles Bearer credentials; the second assigns a **non-authenticated-user** identity to support access rules.

## 3. Flow of a request without a Bearer token

```mermaid
sequenceDiagram
    autonumber
    participant C as Client chưa đăng nhập
    participant B as BearerTokenAuthenticationFilter
    participant N as AnonymousAuthenticationFilter
    participant Z as AuthorizationFilter
    participant R as Controller
    C->>B: GET /public/catalog, không có Authorization
    B->>B: Resolver không tìm thấy Bearer token
    Note over B: Không gọi opaque introspection
    B->>N: Tiếp tục filter chain
    N->>N: SecurityContext chưa có Authentication
    N->>N: Đặt AnonymousAuthenticationToken
    N->>Z: Anonymous context
    Z->>Z: Route được cấu hình permitAll()
    Z->>R: Cho phép request đi tiếp
    R-->>C: HTTP 200 public response
```

Conditions for the flow above to return **200**: the public route exists, is properly matched, no other filter rejects it (rate limits, contextual CORS/CSRF, controller errors, gateway policy...), and the controller handles it successfully. **The Bearer filter skipping Bearer authentication does not mean every other filter skips the request.**

### 3.1. When is AS introspection called?

With typical opaque token configuration, a **request without a Bearer token will not call `OpaqueTokenIntrospector.introspect(...)`**. There is no credential to send to RFC 7662.

```text
GET /public/catalog  (không Authorization)
  -> BearerTokenResolver.resolve(request) = null
  -> Không tạo BearerTokenAuthenticationToken
  -> Không gọi AS /introspect
  -> AnonymousAuthenticationFilter có thể gán anonymous identity
  -> Authorization dựa trên route
```

This is an important property to avoid overloading the AS when unauthenticated guests browse public resources. If logs show **every anonymous request triggers an HTTP call to introspection**, check custom filters, resolvers, global middleware, or gateways: the AS may be called unnecessarily.

## 4. Flow without a token hitting a private endpoint

Same request without `Authorization`, yet the client calls:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
```

With policy `hasAuthority("SCOPE_orders:read")` or `authenticated()`:

```mermaid
flowchart TD
    A[GET /api/orders/123] --> B{Bearer credential có mặt?}
    B -->|Không| C[Bearer filter đi tiếp]
    C --> D[AnonymousAuthenticationFilter]
    D --> E[AnonymousAuthenticationToken]
    E --> F{Route requires authenticated/scope?}
    F -->|Có| G[Access denied]
    G --> H[ExceptionTranslationFilter]
    H --> I[TrustResolver nhận biết anonymous]
    I --> J[AuthenticationEntryPoint / Bearer challenge]
    J --> K[HTTP 401 cho protected API]
    F -->|Không, public route| L[Tiếp tục handler]
```

**Subtle point:** `AnonymousAuthenticationToken` may have `isAuthenticated() == true` as a technical value, yet **Spring Security does not treat anonymous as a truly authenticated user for the `authenticated()` rule**. The framework uses `AuthenticationTrustResolver` to recognize anonymous and trigger `401`/challenge instead of granting access to private routes.

### 4.1. Why not return 403?

When an anonymous principal lacks permission to access a private endpoint, `ExceptionTranslationFilter` recognizes the caller is **not yet authenticated** via the trust resolver and invokes `AuthenticationEntryPoint`. In a Bearer Resource Server, the result is usually **401 Unauthorized** with an appropriate `WWW-Authenticate` header so the client knows it must supply credentials.

When a **valid Bearer token** has authenticated the caller yet lacks scope, the result is usually **403 Forbidden** (with `insufficient_scope` when the profile fits). **401 and 403 reflect two distinct situations**, not simply "whether data exists" in a controller.

## 5. Flow with invalid Bearer credentials: no anonymous fallback

Suppose a client sends a revoked AT:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Authorization: Bearer FAKE_REVOKED_ACCESS_TOKEN
```

Even when `/public/catalog` has `permitAll()`, **`BearerTokenAuthenticationFilter` usually runs before the authorization rule**. If the filter finds a Bearer token and the introspector determines the token is invalid, authentication **fails and the filter triggers failure handling**, instead of ignoring the error to let the request become anonymous and reach `permitAll()`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    participant Z as AuthorizationFilter
    C->>F: GET /public/catalog + Bearer AT_REVOKED
    F->>P: authenticate(BearerTokenAuthenticationToken)
    P->>A: POST /introspect token=AT_REVOKED
    A-->>P: HTTP 200 active=false
    P-->>F: Authentication failure
    F-->>C: HTTP 401 / WWW-Authenticate
    Note over Z: AuthorizationFilter permitAll không tới lượt chạy
```

**Common operational consequence:** An SPA/API client automatically attaches the Authorization header to **every request**, including health/public endpoints. When the AT expires, it may see `401` even on content that does not require login. This **does not prove `permitAll()` is broken**; it reflects the client **actively presenting an invalid credential**.

### 5.1. Should invalid Bearers be ignored on public routes?

**Not by default.** Choose handling according to business requirements:

1. For purely public resources, **clients can simply omit the Authorization header**.
2. If a public route must be independent of any client-sent credentials, consider a **dedicated security chain matching only public paths**, with its own filter policy and threat model evaluation.
3. If a route serves "public content plus personalized data when a token is present", design **intentional optional authentication**; never silently swallow all token errors and return data as an anonymous user.

Do not remove `BearerTokenAuthenticationFilter` from all endpoints to "fix 401s", as that can strip authentication from private APIs.

### 5.2. AS timeout is not anonymous

An AT being present while the RS cannot reach the AS **is not a tokenless request**. Without an unexpired cached result per policy, the RS must **fail closed**; depending on error handling config, it may return **503 Service Unavailable**, never granting `AnonymousAuthenticationToken` to pass private rules. Do not treat network timeouts as `active:false` confirmed by the AS.

## 6. What is inside `AnonymousAuthenticationToken`?

When default anonymous support is enabled, `AnonymousAuthenticationFilter` may assign:

```text
Authentication type = AnonymousAuthenticationToken
principal           = anonymousUser
authorities         = ROLE_ANONYMOUS
authenticated flag  = true (theo cấu trúc token)
```

**The values above are common Spring Security defaults**, and are customizable. `anonymousUser` is not a registered user in an identity store. `ROLE_ANONYMOUS` is not an Authorization Server-issued `scope`. Never assign a business user ID/tenant/scope to anonymous callers just to have a non-null principal.

### 6.1. `isAuthenticated()` can fool manual checks

Antipattern:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    // SAI nếu coi anonymous == authenticated user.
    performSensitiveAction();
}
```

If `authentication` is `AnonymousAuthenticationToken`, the condition above **can evaluate to true**. Instead:

- For routes, prefer **Spring Security `authenticated()` or `hasAuthority(...)`**.
- In Java services genuinely needing state checks: use **`AuthenticationTrustResolver`** or framework-supported identity rules.
- Never gate sensitive operations solely on `isAuthenticated()`.

### 6.2. `AuthenticationTrustResolver`

`AuthenticationTrustResolver` provides a way to distinguish anonymous, remember-me, and authenticated principals:

```java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

AuthenticationTrustResolver trustResolver =
    new AuthenticationTrustResolverImpl();

Authentication current =
    SecurityContextHolder.getContext().getAuthentication();

boolean actualAuthentication =
    trustResolver.isAuthenticated(current);

boolean anonymous =
    trustResolver.isAnonymous(current);
```

**This is a snippet for use inside a method, not a standalone source file.** For scope-protected APIs, merely knowing "not anonymous" is **still not enough**: authority, audience, and object/tenant permissions must be verified.

### 6.3. Do not rely on the literal string `anonymousUser`

Comparisons like:

```java
if ("anonymousUser".equals(authentication.getName())) {
    // Không đáng tin như một authentication policy chung.
}
```

should not be a general security classification method: principal names can be reconfigured, and an authenticated user might share the same nickname. Use the **trust resolver or Authentication type** with appropriate policies.

## 7. Distinguishing `permitAll()`, `anonymous()`, and `authenticated()`

This is where learners get confused most often:

| Spring Security rule | Who gets through? | Use case |
|---|---|---|
| **`permitAll()`** | Requires no authorization at that rule; both anonymous and authenticated can pass if earlier filters do not reject | Public catalog, help pages, public docs |
| **`anonymous()`** | Only callers identified by the framework as **anonymous** | Login/registration pages strictly for unauthenticated guests |
| **`authenticated()`** | Callers authenticated per trust resolver (anonymous fails) | APIs requiring login |
| **`fullyAuthenticated()`** | Authentication is neither anonymous nor remember-me in the framework model | Actions requiring a full session if app uses remember-me |
| **`hasAuthority("SCOPE_orders:read")`** | Authenticated principal holding the corresponding authority | APIs requiring read scope |
| **`denyAll()`** | Nobody permitted at that rule | Fail closed for undeclared routes |

### 7.1. `permitAll()` differs from `anonymous()`

```text
GET /public/catalog:
  no token              -> permitAll => cho qua
  valid Bearer token    -> permitAll => cũng cho qua (sau authentication thành công)

GET /only-guests:
  no token              -> anonymous => cho qua
  valid Bearer token    -> anonymous => từ chối (caller không phải anonymous)
```

A public landing page should normally **use `permitAll()`**, not `anonymous()`, if already-logged-in users are still allowed to view it.

### 7.2. `authenticated()` is not just non-null

Spring Security uses `AuthenticationTrustResolver` and appropriate authorization managers so anonymous fails `authenticated()`. Never replace `authenticated()` with an expression/custom filter checking only `SecurityContextHolder.getContext().getAuthentication() != null`.

### 7.3. `hasAuthority("ROLE_ANONYMOUS")` is not the optimal way to express public

A rule like `hasAuthority("ROLE_ANONYMOUS")` may permit only anonymous users, blocking authenticated ones. For routes meant to be public to everyone, `permitAll()` is clearer. Never grant `SCOPE_orders:read` to `ROLE_ANONYMOUS` so "everyone can read", because that empties OAuth scopes of meaning and hampers auditing.

## 8. Basic Spring Boot configuration: public and private routes

Spring Boot 3.x / Spring Security 6.x example for a REST API **authenticating strictly via Bearer headers**, without using browser cookies/sessions as credentials:

### 8.1. Dependencies

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

### 8.2. Introspection configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}
```

RS credentials in `client-id/client-secret` are **credentials for calling introspection**, not the user's access token/refresh token. Never put real secrets in Git/console; use a secret manager or runtime injection.

### 8.3. Explicit `SecurityFilterChain`

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // CHỈ áp dụng nếu toàn API thuần Bearer, không cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/catalog")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/public/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Security notes:**

- `/public/catalog` is public with `permitAll()`, yet **invalid Bearer tokens can still be rejected by the filter** if the client sends them.
- `/api/orders/**` requires scopes after introspection verifies the token; anonymous is never granted `SCOPE_...`.
- `anyRequest().denyAll()` forces new routes to be reviewed/approved.
- `csrf.disable()` **must not be applied blindly** to BFFs/cookie sessions or web apps with browser-auto-sent credentials. CSRF and CORS are layers separate from Bearer authentication.
- `STATELESS` does not mean there is no `SecurityContext` for the request currently being processed.
- Even when a token has the scope, the RS still needs audience and tenant/object checks at the appropriate layer.

### 8.4. Adding an anonymous-only endpoint

If you genuinely need a route exclusively for unauthenticated guests:

```java
.requestMatchers(HttpMethod.GET, "/public/only-guests")
    .anonymous()
```

Place the rule before `.anyRequest().denyAll()`. When a user already holds a valid Bearer token and accesses `/public/only-guests`, `anonymous()` **denies access**; that is the intentional difference from `permitAll()`.

## 9. Behavior matrix with the example configuration

| Request | Bearer token | Route policy | Primary outcome |
|---|---|---|---|
| `GET /public/catalog` | Absent | `permitAll` | Public controller can run, usually 200 |
| `GET /public/catalog` | Active token from right AS | `permitAll` | Authentication runs first, controller can run |
| `GET /public/catalog` | Inactive/revoked token | `permitAll` | May return **401 before authorization** |
| `GET /public/catalog` | Malformed Bearer header | `permitAll` | May return Bearer parser error before controller |
| `GET /api/orders/123` | Absent | `SCOPE_orders:read` | **401** / Bearer challenge |
| `GET /api/orders/123` | Active AT right scope/audience | `SCOPE_orders:read` | Passes scope; object/tenant policy remains |
| `GET /api/orders/123` | Active AT missing scope | `SCOPE_orders:read` | Usually **403** |
| `POST /api/orders` | Absent | `SCOPE_orders:write` | Usually **401** |
| `POST /api/orders` | Read-only AT | `SCOPE_orders:write` | Usually **403** |
| `GET /public/only-guests` | Absent | `anonymous` | Can execute |
| `GET /public/only-guests` | Active AT | `anonymous` | Rejected, usually 403 |
| `GET /not-configured` | Absent | `denyAll` | Not permitted |
| `GET /not-configured` | Active AT | `denyAll` | Not permitted |

**HTTP statuses are typical outcomes**, while final responses can be affected by entry points/custom error handlers, matchers, security chains, controllers, and gateways. Test against the actual running Spring version; do not assume all `denyAll` cases always return the same status.

## 10. Missing header, Basic header, and invalid Bearer header differ

`DefaultBearerTokenResolver` by default searches for **Bearer tokens in the `Authorization` header**. Yet "Bearer token not found" can have multiple causes:

| Header on request | Default Bearer resolver handling | What to remember |
|---|---|---|
| No `Authorization` | No Bearer credential found | Bearer filter passes through |
| `Authorization: Bearer AT1` | Extracts AT1 | Attempts authentication via AS |
| `Authorization: Bearer <malformed>` | May report Bearer format error | Does not automatically become anonymous |
| `Authorization: Basic abc...` | Not Bearer | Bearer filter usually does not authenticate; **another Basic filter may handle it** |
| `Authorization: DPoP AT1` | Not Bearer per default resolver | DPoP requires dedicated profile/filter |
| `Authorization: Bearer` | Bearer prefix present yet missing token | May be treated as malformed Bearer |
| `access_token=AT1` in query | Ignored under default config | Should not enable query transport |
| `access_token=AT1` in form body | Ignored under default config | Should not use as an arbitrary credential channel |

**Do not interpret the table as a guarantee that Basic or DPoP requests are always anonymous**: an application might enable `httpBasic()`, form login, DPoP integration, or gateway authentication, in which case other filters may authenticate/reject the request before the anonymous filter.

### 10.1. The duplicate Authorization header issue

HTTP requests with multiple `Authorization` headers or proxies merging them can create parsing discrepancies across layers. To prevent credential confusion:

- Configure gateway/backend to **reject ambiguous headers** instead of guessing the first credential.
- Accept only one Bearer transmission location per contract.
- Do not implement ad-hoc parsers with `startsWith("Bearer ")` and unvalidated string splitting.
- Test duplicate headers, case variations, whitespace, overlong values, and invalid characters.

**Do not claim `DefaultBearerTokenResolver` automatically rejects all forms of duplicate HTTP Authorization headers across all containers**; inspect how your servlet container and proxy expose headers to the resolver.

## 11. Why does a token in the query string not authenticate the caller?

Spring Security `DefaultBearerTokenResolver` supports configuration:

```java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

resolver.setAllowUriQueryParameter(false);     // Default.
resolver.setAllowFormEncodedBodyParameter(false); // Default.
```

With those defaults:

```http
GET /api/orders/123?access_token=AT1 HTTP/1.1
Host: api.example.test
```

The Bearer filter **does not use the query token to authenticate**, so on a route needing `SCOPE_orders:read`, the request usually still receives a **401** challenge. On a public route, it may proceed under an anonymous identity. **However, the raw token has already leaked into the URL**, where it can be recorded by proxies, browser history, referrers, and telemetry — this remains a **design flaw**, not a safe path.

### 11.1. Why not enable form/query tokens just to fix client bugs?

RFC 6750 describes several token transmission methods, yet recommends against URI queries due to leakage risks. With Spring Resource Server:

- **Prefer `Authorization: Bearer ...` over TLS**.
- Do not enable `setAllowUriQueryParameter(true)` without a very specific contract/controls.
- Do not read `access_token` from `request.getParameter` in a controller to build Authentication.
- Never put access tokens in URLs during redirects or service forwarding.

**A request treated as anonymous does not mean the request carries no secrets.** A URL containing a token, even when ignored by the filter, must still be protected and scrubbed from logs.

## 12. Observing anonymous Authentication in controllers

A subtle detail: **Spring MVC argument resolution** for `Principal`/`Authentication` usually uses `HttpServletRequest#getPrincipal()`. For anonymous authentication, the Servlet API may return **`null`** even when `SecurityContextHolder` holds an `AnonymousAuthenticationToken`.

### 12.1. Proper observation: `@CurrentSecurityContext`

```java
package com.example.orders.api;

import java.util.Map;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.CurrentSecurityContext;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {

    @GetMapping("/public/catalog")
    public Map<String, String> catalog(
            @CurrentSecurityContext SecurityContext context) {

        Authentication authentication =
            context == null ? null : context.getAuthentication();

        boolean anonymous =
            authentication == null
                || authentication instanceof AnonymousAuthenticationToken;

        return Map.of(
            "catalog", "public",
            "viewerType", anonymous ? "guest" : "authenticated");
    }
}
```

This example **does not return claims or raw tokens** to the client, only a public-level label. If the system has multiple Authentication types (remember-me, DPoP, session, service identity), use `AuthenticationTrustResolver` rather than assuming every subtype besides `AnonymousAuthenticationToken` is a fully privileged logged-in user.

**Note:** `@CurrentSecurityContext` reads SecurityContext directly. This is a more reliable way to **observe anonymous tokens** in Spring MVC than an `Authentication authentication` method parameter resolved by MVC via Servlet principal.

### 12.2. Misleading pattern

```java
@GetMapping("/public/debug")
public String debug(Authentication authentication) {
    // Trong Spring MVC, anonymous request có thể nhận null ở đây,
    // mặc dù SecurityContextHolder đang giữ AnonymousAuthenticationToken.
    return authentication == null ? "no principal" : authentication.getName();
}
```

Do not conclude **`null` in the controller means `AnonymousAuthenticationFilter` did not run**. It may simply be the difference between the MVC argument resolver and Spring Security's context.

### 12.3. `@AuthenticationPrincipal` on public routes

`@AuthenticationPrincipal` may return the anonymous token's `String` principal object, whereas with a valid Bearer token the principal may be `OAuth2AuthenticatedPrincipal`. Therefore, a method taking only:

```java
@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
```

will not necessarily receive an OAuth-typed principal on anonymous requests; it may be `null` or behave according to type-resolution rules. **Never call `principal.getAttribute("sub")` without checking null/type first.** Public controllers should explicitly design an anonymous branch, or separate public and authenticated routes.

## 13. Anonymous Authentication can be disabled

Spring Security supports disabling the anonymous filter:

```java
http.anonymous(anonymous -> anonymous.disable());
```

When disabled:

- `SecurityContext` may **have no Authentication** on requests without credentials.
- `permitAll()` remains an authorization rule permitting public access.
- Controllers/loggers **must not assume Authentication is always non-null**.
- `anonymous()` no longer carries the same expected meaning/behavior due to the lack of automatic anonymous identity.
- Entry point/error status behavior on protected routes must be tested against the specific config.

**No need to disable the anonymous filter to protect a private API.** Using `authenticated()`/`hasAuthority(...)` already rejects anonymous. Disabling it should only be an explicit architectural decision with a clear reason, as it can break helpers/callbacks/audits that rely on an anonymous identity.

### 13.1. Customizing the anonymous identity

`AnonymousConfigurer` supports customizing principal, authorities, and key. Example for a legacy web app:

```java
http.anonymous(anonymous -> anonymous
    .principal("guest")
    .authorities("ROLE_GUEST")
);
```

**Do not use this customization to grant `SCOPE_orders:read` to anonymous**: doing so breaks the meaning of OAuth scopes and can cause protected routes to accept tokenless requests.

If an API should genuinely be public, **`permitAll()` is a simpler policy**. If dedicated permissions for guests are needed, keep guest authorities in a **permission domain separate from OAuth scopes**, explicitly define allowed actions, and test that tenant/object policies are never bypassed.

### 13.2. What does `AnonymousAuthenticationProvider` do?

Spring Security has `AnonymousAuthenticationProvider` to handle `AnonymousAuthenticationToken` in the authentication manager when needed. **This is not an OAuth2 AS and does not call introspection.** The internal key of the anonymous provider/filter is not a user security credential; never use it to build login mechanisms or service authentication.

## 14. Opening public endpoints with a dedicated chain

Some applications require `/public/**` to always serve the same content **even when a client accidentally sends an expired Bearer token**. With a shared security chain containing OAuth2 Resource Server, the Bearer filter may reject before `permitAll()`. One intentional approach is **splitting `SecurityFilterChain` by path**.

### 14.1. Example of three non-overlapping filter chains

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain publicChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/public/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll());

        // Có chủ đích KHÔNG bật oauth2ResourceServer ở publicChain.
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**This is a route-matching strategy example**; use it instead of the **single-chain** in section 8, do not declare both security configurations in the same application context. Chains still need **CSRF/session/CORS/header policies** tuned per method and threat model; specifically, the public chain has no OAuth2 Bearer filter and therefore **does not support personalized responses from Bearer tokens**.

### 14.2. Why is a fallback chain needed?

When using `securityMatcher("/public/**")` and `securityMatcher("/api/**")`, requests outside those two groups may **match no chain**, creating the risk that out-of-scope endpoints go unprotected by Spring Security. A fallback `anyRequest().denyAll()` enforces **fail closed** for unapproved routes.

### 14.3. Do not use `web.ignoring()` for every public endpoint

`permitAll()` **keeps the request inside the Spring Security filter chain**, allowing mechanisms like security headers, context integration, or other filters to remain active per configuration. `web.ignoring()` can cause paths to **bypass the entire security chain**: skipping not only the Bearer filter, but also many other controls. For public APIs, **prefer `permitAll()` or a bounded dedicated chain**, rather than broadly ignoring security filters.

### 14.4. Do not use the public chain to access personal data

If `GET /public/catalog` is designed to add personalized prices/discounts when a user has a token, **omitting the Bearer filter from the public chain** will leave that token unverified. Never read `Authorization` manually in the controller and parse a principal to serve personalized data. Design two clear endpoints/chains or a tested optional-auth mechanism that never fails open.

## 15. Handling WWW-Authenticate and 401/403 per RFC 6750

RFC 6750 specifies how a Resource Server conveys Bearer authentication challenges. Several illustrative responses:

### 15.1. Request missing token hitting a private resource

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Do not add `error="invalid_token"` just because the **client sent no token**. "Missing credential" is not the same as "credential rejected by AS". Spring may set realm per config; the example does not mandate every application use this exact realm.

### 15.2. Invalid Bearer token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The client sent an unacceptable token. **Do not include the raw token in `error_description` or JSON responses**, even when malformed. When the AS determines a token is inactive, never reveal user/tenant or revocation reasons to unauthorized callers.

### 15.3. Authenticated token yet insufficient permission

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

This is an example when the route requires `orders:write` and the token only has `orders:read`. `scope` in the challenge must be a **policy-accurate value and not expose unnecessary sensitive metadata**. Actual HTTP status/challenge depends on Spring's entry point/access denied handler and custom policies.

### 15.4. AS introspection errors

```text
RS -> AS introspection:
  HTTP 200 {"active": false}   -> Credential không được công nhận
  HTTP 401                     -> RS caller auth với AS có thể bị lỗi
  HTTP 429 / 5xx / timeout     -> AS không cung cấp trạng thái token mới
```

**Do not return `invalid_token` for all AS errors.** If the RS's own credentials are wrong or the AS is unavailable, that is an integration/infrastructure issue; without an unexpired verified cache, the RS must **fail closed** and should have an error contract like `503` if appropriate, requiring custom security-layer exception handling/testing — **do not assume Spring always picks 503 by default**.

## 16. Role of `ExceptionTranslationFilter`

**`ExceptionTranslationFilter`** is the bridge between exceptions in the security flow and HTTP responses:

| Situation | Classification | Handling path |
|---|---|---|
| Anonymous accesses `authenticated()` | No authenticated user | `AuthenticationEntryPoint`, usually 401 |
| Authenticated Bearer lacks scope | `AccessDeniedException` | `AccessDeniedHandler`, usually 403 |
| Invalid Bearer credential right at bearer filter | Authentication failure at auth mechanism | Bearer filter/failure handler calls entry point, usually 401 |
| AS HTTP error | Dependency failure | Deny pass-through; status per handler/contract |
| Controller throws business exception | Not necessarily an authentication issue | Separate public error mapping, never log raw tokens |

Spring uses `AuthenticationTrustResolver` to decide when an access denied on anonymous should route to the **entry point (challenge)** instead of being handled as an authenticated caller lacking permissions. This is why the anonymous token's `isAuthenticated()` does not cause `ExceptionTranslationFilter` to mistake anonymous for an authenticated principal under framework semantics.

### 16.1. `@ControllerAdvice` may not handle authentication failures

The Bearer filter sits **before the controller**. When a token is malformed/inactive, the error may already be handled in the Spring Security filter chain, so a `@RestControllerAdvice` does not necessarily receive it. If the API wants a consistent JSON error envelope:

- Configure `AuthenticationEntryPoint` and `AccessDeniedHandler` suitable for the Resource Server.
- Preserve `WWW-Authenticate` and RFC 6750 semantics when required by profile.
- Test response bodies/statuses/headers along the filter path, not just in controllers.
- Never echo raw `Authorization`, HTTP client `config` exceptions, or introspection bodies.

### 16.2. Do not convert all errors to 200

Some client integrations try to "keep the UI running" by catching every `401` and retrying the endpoint without a token. If the endpoint is private, that will not resolve missing permissions and can create a retry storm. If the endpoint is public, it is cleaner **not to send the token in the first place** or to design explicit chains. Do not turn auth errors into HTTP 200 with `{"success":false}` if that misleads caches/proxies/clients about security state.

## 17. Testing anonymous requests with MockMvc

To verify the filter chain works, have two distinct test groups:

1. **Authentication/authorization tests:** public/private routes, anonymous/valid Bearer/invalid Bearer, 401/403.
2. **Introspection integration tests:** AS is actually called when a token is present, and not called when a token is absent.

`spring-security-test` has two useful helpers:

- `anonymous()`: inserts a test `AnonymousAuthenticationToken` into `SecurityContext`.
- `opaqueToken()`: simulates a principal authenticated via an opaque token.

**Both helpers synthesize test authentication at the Spring Security level and do not by themselves prove an HTTP introspection call occurred.** To test **whether the Bearer filter decides to call the introspector**, send an actual MockMvc HTTP request **without helpers/tokens** and observe a custom introspector/stub.

### 17.1. Test dependencies

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

### 17.2. Testing `permitAll()` and `authenticated()`

Suppose the app has the security config from section 8, a `GET /public/catalog` controller returning 200, and `GET /api/orders/123` requiring `SCOPE_orders:read`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PublicAndPrivateRoutesTest {

    @Autowired MockMvc mvc;

    @Test
    void publicCatalogAllowsAnonymous() throws Exception {
        mvc.perform(get("/public/catalog").with(anonymous()))
            .andExpect(status().isOk());
    }

    @Test
    void privateOrdersRejectAnonymous() throws Exception {
        mvc.perform(get("/api/orders/123").with(anonymous()))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readScopeCanAccessReadRoute() throws Exception {
        mvc.perform(get("/api/orders/123").with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
```

**Limitations:** This is a sample test for an application with controllers/fixtures, business permissions, and necessary properties. `anonymous()`/`opaqueToken()` do not replace actual HTTP Bearer processing; `opaqueToken()` gives the request a mocked Authentication without calling the AS. Properly integrate the real application's test dependencies and filter chains.

### 17.3. Clearer approach: test "no header" without helpers

```java
@Test
void noAuthorizationHeaderStillAllowsPublic() throws Exception {
    mvc.perform(get("/public/catalog"))
        .andExpect(status().isOk());
}

@Test
void noAuthorizationHeaderChallengesPrivate() throws Exception {
    mvc.perform(get("/api/orders/123"))
        .andExpect(status().isUnauthorized());
}
```

This is a **more realistic** way to test requests lacking Bearer credentials. However, checking status alone still does not prove introspection was skipped; add a spy/stub counter or HTTP mock server as shown next.

## 18. Testing that missing Bearer tokens do not invoke the introspector

A more direct test is configuring a **counting `OpaqueTokenIntrospector` test bean** and sending requests through real `MockMvc`. This example uses **dummy tokens**, never production credentials.

### 18.1. Testing with a counting introspector stub

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AnonymousIntrospectionCountTest {

    @Autowired MockMvc mvc;
    @Autowired AtomicInteger introspections;

    @BeforeEach
    void reset() {
        introspections.set(0);
    }

    @Test
    void anonymousPublicRequestDoesNotIntrospect() throws Exception {
        mvc.perform(get("/public/catalog"))
            .andExpect(status().isOk());
        assertEquals(0, introspections.get());
    }

    @Test
    void anonymousProtectedRequestDoesNotIntrospect() throws Exception {
        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized());
        assertEquals(0, introspections.get());
    }

    @Test
    void invalidBearerOnPublicStillAttemptsAuthentication() throws Exception {
        mvc.perform(get("/public/catalog")
                .header("Authorization", "Bearer FAKE_INVALID_AT"))
            .andExpect(status().isUnauthorized());
        assertEquals(1, introspections.get());
    }

    @TestConfiguration
    static class StubIntrospection {

        @Bean
        AtomicInteger introspections() {
            return new AtomicInteger();
        }

        @Bean
        OpaqueTokenIntrospector testIntrospector(AtomicInteger calls) {
            return token -> {
                calls.incrementAndGet();
                if ("FAKE_VALID_AT".equals(token)) {
                    return new DefaultOAuth2AuthenticatedPrincipal(
                        "employee-123",
                        Map.of(
                            "sub", "employee-123",
                            "scope", List.of("orders:read"),
                            "aud", "orders-api"),
                        List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
                }
                throw new BadOpaqueTokenException("invalid_token");
            };
        }
    }
}
```

**Necessary assumptions:**

- Test app already has `GET /public/catalog`, `GET /api/orders/123` controllers, and the security chain from section 8.
- No second `OpaqueTokenIntrospector` bean is declared causing ambiguity.
- Tests do not run in parallel sharing the same `AtomicInteger`; if testing in parallel, isolate contexts/stubs or use per-request counters.
- The test bean **intentionally skips calling the AS** and **may exist solely in test context**; never copy this `return new DefaultOAuth2AuthenticatedPrincipal(...)` into production.

Meaningful results:

```text
No Authorization + public route  -> 200, introspections=0
No Authorization + private route -> 401, introspections=0
Invalid Bearer + public route    -> 401, introspections=1
```

This experiment proves the **Bearer branching logic of the security filter when running via MockMvc and a test bean**. It does not yet verify the AS URI, Basic credentials, TLS, or network RFC 7662 responses.

### 18.2. Testing public route with valid Bearer

```java
@Test
void validBearerOnPublicIsStillProcessedByBearerFilter() throws Exception {
    introspections.set(0);
    mvc.perform(get("/public/catalog")
            .header("Authorization", "Bearer FAKE_VALID_AT"))
        .andExpect(status().isOk());
    assertEquals(1, introspections.get());
}
```

This method belongs in the `AnonymousIntrospectionCountTest` class. The goal is confirming `permitAll()` **does not stop attempting Bearer authentication when the client presents a token**, not recommending that public endpoints require tokens.

## 19. Real testing with an Authorization Server stub

To verify RFC 7662 as well, keep the real Spring Security filter/provider/introspector and replace the **AS endpoint with an HTTP mock server** in the test environment:

```mermaid
sequenceDiagram
    participant T as Test Client
    participant F as Bearer filter
    participant I as Real Opaque Introspector
    participant A as HTTP AS Stub
    T->>F: GET /public/catalog (no Authorization)
    Note over F: Resolver returns null
    F-->>T: Public route 200
    Note over A: No HTTP introspection request
    T->>F: GET /api/orders/123 + Bearer FAKE_VALID_AT
    F->>I: introspect(FAKE_VALID_AT)
    I->>A: POST /introspect with RS test credentials
    A-->>I: active=true, scope, aud, exp
    I-->>F: Verified principal
    F-->>T: Authorized API response if policies pass
```

### 19.1. HTTP stub responses to prepare

**Active token:**

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

**Inactive token:**

```json
{"active": false}
```

**AS caller authentication error:** HTTP 401 from introspection endpoint; **do not** infer the user's Bearer token is inactive.

**AS unavailable:** HTTP 5xx, timeout, TLS verification failure, or malformed JSON. Do not synthesize fake principals and never let private controllers execute.

### 19.2. What must be asserted

- Requests **without headers** do not call the AS stub.
- Requests with **valid Bearer** call `POST /introspect` once in an uncached setup.
- RS uses its own introspection credentials on outbound calls; never let the client AT replace RS credentials.
- `active:false` is rejected even on public routes if the Bearer filter is in the chain and a token was sent.
- `active:true` **does not bypass** scope/audience/tenant policies.
- No raw Bearer token/RT/client secret in logs, traces, APM, or test reports.
- Dedicated public filter chains (if any) must be tested separately: public requests with Bearer headers do not call the AS if the chain has no Resource Server enabled.

**Do not mock the entire `OpaqueTokenIntrospector` in a test claimed to be HTTP introspection integration**, because doing so fails to test endpoint URI, transport, HTTP status parsing, or RS client credentials.

## 20. Common operational scenarios

### 20.1. Public catalog page returns 401 after user logs out

An SPA has an interceptor:

```typescript
// Antipattern: luôn gắn token đã hết hạn vào mọi API call.
async function callApi(path: string, token: string | null) {
  return fetch(path, {
    headers: token ? { Authorization: "Bearer " + token } : {}
  });
}

await callApi("/public/catalog", staleAccessToken);
```

After logout/expiration, the interceptor retains the old AT and attaches it to `/public/catalog`. The RS Bearer filter attempts verification; AS returns `active:false`, and the request gets `401` **even though the route is public**.

Fix: update the client/token manager to **omit the Bearer header when calling purely public resources**; upon logout, clear AT references remaining in memory. For APIs needing optional personalization, design a dedicated contract and chain; never swallow all token errors silently.

### 20.2. Guest-only endpoint gives 403 to logged-in user

Route `/public/only-guests` has `anonymous()`; the user holds a valid AT. Spring creates a Bearer Authentication so the caller is **not anonymous** and the rule denies access. If the true intent is "logged-in users can view too", change the rule to `permitAll()`. If only unauthenticated users should enter the registration page, keep `anonymous()` and provide an appropriate UI flow.

### 20.3. Service mistakenly sends `Basic` to Bearer-only RS

An internal client mistakenly thinks credentials meant for `/introspect` must be attached to every API call:

```http
GET /api/orders/123 HTTP/1.1
Authorization: Basic <client-credentials>
```

In a Bearer-only authentication chain, this request **is not a valid Bearer AT** and typically ends like an unauthenticated caller on a protected route, with `401`. If `httpBasic()` is enabled in another chain, behavior will differ. **Never use RS introspection credentials as an access token for Orders API.**

### 20.4. Anonymous user mistaken for authenticated

A business service uses:

```java
if (SecurityContextHolder.getContext().getAuthentication()
        .isAuthenticated()) {
    exportCustomerData();
}
```

Since `AnonymousAuthenticationToken.isAuthenticated()` is true, the service can grant unintended access. Fix via **route/method authority checks** and object authorization; if manual checks are mandatory, use `AuthenticationTrustResolver` to distinguish anonymous, not just the boolean.

### 20.5. Public health check impacted by AS outage

A kube readiness probe calls `GET /public/health` **without a header**. With a shared chain and no custom middleware calling the AS, the Bearer filter skips introspection; an AS outage does not fail the probe **due to Bearer authentication**. Yet if an ingress/service mesh auto-attaches a bad Bearer token or a custom authentication filter fails to check whether a token exists, the probe may receive 401/503.

**Do not treat `health=200` as proof introspection is healthy.** Dedicated metrics/synthetic checks using least-privilege test credentials are needed for API security.

## 21. Optional authentication: public content with personalization

Some systems want `GET /catalog` to serve public content to guests and add fields such as wishlists or price tiers for users with valid ATs. This design **differs** from purely public routes, because it has three states:

1. **No credential** → return public content, no AS call needed.
2. **Valid Bearer token** → verify via AS and enforce scope/audience/tenant before returning personalized portions.
3. **Invalid Bearer token** → report authentication error; **do not implicitly treat as anonymous** unless a dedicated contract, policy, and risk review explicitly allow and handle it clearly.

### 21.1. Why can falling back on invalid tokens be dangerous?

If an application writes on its own:

```text
try:
    principal = introspect(bearer)
catch any_error:
    principal = anonymous
return catalog(principal)
```

it collapses **expired/revoked**, **AS timeout**, **AS 401 client auth error**, **TLS compromise**, and malformed cases all into "guest". A fraudulent request can appear to succeed, hiding from the client that its credential was revoked, or causing leaks through business logic branches.

**Do not use `catch(Exception) -> anonymous()` as a resilience hack.** Proper design classifies errors, protects personal data, and specifies the HTTP contract for clients.

### 21.2. Easier-to-control API design

An explicit choice:

| Endpoint | Credential | Policy |
|---|---|---|
| `GET /public/catalog` | Not needed, no personalization | `permitAll`, can belong to public chain |
| `GET /api/my-catalog` | Valid Bearer | `authenticated` and scope/audience/object policy |

Clients choose the right endpoint, rather than forcing tokens onto public routes and expecting the filter to tolerate every state.

If business truly requires **one URL serving both contexts**, document the contract: client with/without Bearer; if Bearer is sent, how faulty tokens are handled; what content is cacheable; and which claims are exposed. Test every branch with real HTTP, not just controller conditionals.

### 21.3. Response caching for public vs. personalized

Never let the same CDN cache key mix:

- Public responses meant for anonymous callers.
- Responses containing personal data meant for an authenticated subject.

**Personalized responses need appropriate caching policies**, usually non-public; `Vary: Authorization` may be part of the config yet does not replace authorization and cache-control on its own. Do not let proxies store raw Bearer credentials as cache keys/logs unnecessarily.

## 22. Anonymous requests and opaque introspection cache

An introspection cache (if implemented) only makes sense when a **verified credential is present**. For anonymous requests:

```text
BearerTokenResolver.resolve(request) == null
    -> không có token fingerprint để cache lookup
    -> không gọi OpaqueTokenIntrospector
    -> AnonymousAuthenticationFilter tạo guest context nếu bật
```

**Do not cache an entry named "anonymous token"** and return it for every invalid bearer request; that mixes token validity with absence-of-token.

### 22.1. Positive cache of Bearer tokens

If the RS caches introspection, enforce:

```text
positive_cache_ttl =
    min(configured_ttl, max(0, exp - now))
```

This is a practical cap when reliable `exp` exists. Positive caches must have finite TTLs and never extend tokens past expiration. When the AS revokes, positive caches may briefly stay stale up to TTL or until invalidation processes; hence a **revocation-to-denial SLO** is part of Resource Server security.

### 22.2. Do not use expired cache entries to "downgrade user to anonymous"

If a user's token in the positive cache has exceeded TTL and the AS is currently unavailable:

- **Do not use the expired cache entry to stay authenticated.**
- **Do not downgrade the client to anonymous to enter a private API.**
- Return an error appropriate for a dependency outage when no trustworthy verification result exists.
- If the request wants purely public content, the client can actively make **a new request without credentials** per the API contract.

### 22.3. Negative caching requires caution

The AS may have just issued a token while another replica has not synced yet. If the RS caches `active:false` too long, newly issued valid tokens can be rejected longer than necessary. Negative caching needs its own policy, low TTL, abuse protection, and must not expose raw tokens in keys/values. Do not interpret `active:false` as proof a token ever existed.

## 23. Anonymous does not mean dropping other security controls

`permitAll()` is only an **authorization decision at one rule**. It does not disable every safeguard:

| Control | Still critical for public endpoints? | Why |
|---|---|---|
| **TLS** | Yes | Protects requests/responses and prevents tampering in transit |
| **Rate limiting** | Yes | Anonymous endpoints are easily abused for load |
| **Input validation** | Yes | Prevents injection, malformed payloads, parser DoS |
| **CORS** | Yes if cross-origin browser | Controls which JavaScript origins can read responses |
| **CSRF** | Depends on cookies/ambient credentials | Never disable merely because the endpoint is public |
| **Security headers** | Yes | Reduces clickjacking/mime sniffing etc. per application |
| **Cache policy** | Yes | Avoids mixing private responses with public |
| **Data minimization** | Yes | Never return subjects/token metadata on public APIs |
| **Abuse detection** | Yes | Spam/scraping, credential stuffing when public forms exist |
| **Safe logging** | Yes | Never log Authorization headers if clients send them accidentally |

**A public endpoint may still require captcha, quotas, throttling, or business rules.** `permitAll()` does not mean unlimited requests or that any payload is valid.

### 23.1. `csrf.disable()` and browser cookies

If an app only uses **Bearer headers intentionally attached by client code** for REST APIs and does not use cookies/sessions for authentication, a different CSRF policy from server-side web apps may apply. Yet if the same host still allows cookie sessions, **browsers can auto-send credentials**, creating a different CSRF threat model.

Do not toggle CSRF by checking whether a route has `permitAll()`. Examine **cookies, HTTP methods, sessions, API side effects, and browser features**.

### 23.2. CORS does not verify Bearer tokens

An `OPTIONS` preflight may carry no Bearer token and still need handling by CORS integration per policy; do not force preflight to introspect opaque ATs. Yet **CORS does not replace `Authorization`/scope checks on actual requests**. Never widen CORS to `*` with credentials just to "fix anonymous 401s".

### 23.3. Public write endpoints need extra protection

`POST /public/feedback` may be `permitAll()` per business decision, yet still needs input validation, rate limits, anti-spam, request body limits, and possibly CSRF protection if cookies exist. Never use `permitAll()` as an excuse to skip anti-abuse layers.

## 24. Anonymous with DPoP/mTLS or multiple authentication mechanisms

**OAuth token presentation is not limited to Bearer headers.** With DPoP (RFC 9449), clients can send:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <access-token>
DPoP: <signed-proof>
```

The default Bearer resolver **is not a DPoP verifier**. If the system wants to accept DPoP-bound tokens, it needs the right implementation/filter/profile checking signature, `cnf.jkt`, `htm`, `htu`, `iat`, `jti`, and `ath`/nonce per policy. Without DPoP integration, a DPoP request must not be used to mimic Bearer and self-authenticate.

With **mTLS certificate-bound ATs**, HTTP Authorization may still use Bearer, yet the RS must check client certificate/`cnf` binding, not solely introspection `active:true`. **Never downgrade sender constraints to plain bearer** when proof/cert is missing.

### 24.1. Multiple auth mechanisms alter the definition of "anonymous"

A web app may use `oauth2Login`, HTTP Basic, session cookies, and Resource Server simultaneously. In that case:

- No Bearer token **does not mean no other authentication exists**.
- A valid session cookie may already have created `Authentication` before `AnonymousAuthenticationFilter`.
- `AnonymousAuthenticationFilter` only sets a token if the context has no Authentication yet.
- `anonymous()` routes are for callers the framework classifies as anonymous, not simply "missing Authorization header".

**Right way to evaluate:** inspect **all filters and chain matching** for the request, not just `BearerTokenAuthenticationFilter`.

## 25. Safe observability and logging for anonymous requests

To distinguish errors without exposing credentials, log structured technical events:

```json
{
  "request_id": "req-123",
  "route_template": "/public/catalog",
  "auth_scheme_present": "none",
  "authn_result": "anonymous",
  "authorization_result": "allow",
  "http_status": 200
}
```

When the token is inactive:

```json
{
  "request_id": "req-124",
  "route_template": "/api/orders/:id",
  "auth_scheme_present": "Bearer",
  "authn_result": "denied",
  "reason_code": "INVALID_ACCESS_TOKEN",
  "http_status": 401
}
```

**Never log raw `Authorization`, opaque ATs, RTs, client secrets, or intact introspection requests/responses.** Raw tokens can appear in error objects/`cause`, HTTP client configs, APMs, and exception logs. Use **field allowlists**, request IDs, and metrics instead of serializing full requests/`SecurityContext`.

### 25.1. Metrics to monitor

| Metric | Purpose |
|---|---|
| `requests_without_bearer_total` | Traffic without Bearer sent |
| `anonymous_authorization_allowed_total` | Public requests permitted |
| `anonymous_authorization_denied_total` | Anonymous attempts on protected routes |
| `bearer_authentication_success_total` | Verified Bearer tokens |
| `bearer_authentication_failure_total` | Wrong/inactive Bearer credentials |
| `bearer_present_on_public_route_total` | Clients sending unnecessary tokens |
| `introspection_requests_total` | Monitor AS load |
| `introspection_failure_by_reason` | Distinguish inactive vs. timeout vs. wrong caller credentials |
| `protected_401_total` | Track uncredentialed challenges |
| `scope_403_total` | Active tokens lacking permissions |
| `as_dependency_error_total` | AS outage/latency/TLS issues |
| `revocation_to_denial_seconds` | Revocation delay when caching is active |

### 25.2. Metrics must be accurately classified

If a request has no Bearer token and passes a public route, **do not count it as bearer authentication success**. If a Bearer token is invalid, **do not increment anonymous-success** just because the pipeline had a fallback branch at the end. If the AS times out, **do not increment invalid-token as a confirmed cause** without evidence from the AS.

### 25.3. Do not use IP/User-Agent to turn anonymous into a user

Anonymous requests can arrive from browsers, bots, mobile devices, NAT/VPNs, and other clients. IP/User-Agent are not proof of authenticated identity; they may help with rate limiting/abuse detection yet never replace OAuth tokens. Apply retention/privacy policies to telemetry and avoid using IP as `sub`.

## 26. Spring Security 7 and WebFlux: differences to know

### 26.1. Spring Security 7 and Bearer authentication converter

`BearerTokenAuthenticationFilter` APIs evolve across releases: newer versions support constructors with `AuthenticationConverter` and deprecate `setBearerTokenResolver(...)` in favor of using converters. Therefore:

- On **Spring Security 6.x**, many examples use `DefaultBearerTokenResolver` and the `bearerTokenResolver(...)` DSL.
- On **Spring Security 7.x**, check the **exact version's API** when customizing token sources/converters.
- **Do not copy filter/converter replacement code** from 6.5 docs assuming it stays identical in 7.x.
- Do not write a custom parser just to allow anonymous; by default the filter already skips requests without Bearer.

**Invariant principles:** absent credentials cannot create Bearer Authentication; valid credentials are verified; invalid credentials never silently fall back to anonymous.

### 26.2. WebFlux uses reactive context

In Spring WebFlux:

| Servlet/MVC | WebFlux |
|---|---|
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `BearerTokenAuthenticationFilter` | Authentication WebFilter/reactive bearer conversion |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `SecurityContextHolder` per thread context | `ReactiveSecurityContextHolder` / Reactor context |
| `authorizeHttpRequests` | `authorizeExchange` |

Reactive chain example:

```java
@Bean
SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

**This is a partial config, not a complete class** (needs imports, `@Configuration`, reactive starter, and AS properties). In WebFlux, do not read Servlet's `SecurityContextHolder` as the primary way to get the user; use the Reactor security context. Anonymous/authenticated semantics still must be tested on the actual **reactive filter chain**.

## 27. Runbook for handling anonymous-request issues

### 27.1. Public endpoint unexpectedly returns 401

1. Verify the **exact route/method** and matched `SecurityFilterChain`.
2. Check **whether an Authorization header is actually present** using safe signals (presence/scheme, never log tokens).
3. If Bearer is present, verify active/expired/revoked status at the AS via controlled testing.
4. If no Bearer is present, inspect `permitAll` matchers, other filters, gateways, and the public controller.
5. If intended to be purely public, fix the client to omit the Bearer header or design a reviewed dedicated public chain.
6. Never fix with `anyRequest().permitAll()` or by swallowing all authentication exceptions.

### 27.2. Private endpoint unexpectedly lets anonymous through

1. Check `permitAll` routes/**matcher order** or a missing fallback chain.
2. Check for `web.ignoring`/`securityMatcher` letting requests bypass the protecting chain.
3. Check whether custom authorization uses `authentication != null` or `isAuthenticated()` on `AnonymousAuthenticationToken`.
4. Check whether anyone added `SCOPE_...` to anonymous authorities.
5. Run negative tests **without Authorization** against every protected route and object.
6. Check gateway/forwarded paths to prevent route canonicalization bypasses.

### 27.3. API causing heavy load on the Authorization Server

1. Separate **tokenless** traffic from **Bearer-bearing** traffic.
2. Measure `OpaqueTokenIntrospector` invocations on each branch.
3. Check whether clients are attaching Bearer tokens unnecessarily on public/health endpoints.
4. Check whether custom filters call the AS even when `resolve()==null`.
5. Apply rate limits, timeouts, and bounded concurrency for introspection; never fail open.
6. If adding caching, cap TTL below `exp` and enforce a revocation-to-denial policy.

### 27.4. 401/403 type changed after a Spring upgrade

1. Check Boot/Spring Security dependencies/BOM in use.
2. Check `AuthenticationEntryPoint`, `AccessDeniedHandler`, and Bearer resolver/converter.
3. Check that controller advice is not expected to handle filter-layer errors.
4. Check that the trust resolver recognizes `AnonymousAuthenticationToken` properly.
5. Run regression tests for missing Bearer, invalid Bearer, active missing scope, and AS outage.

## 28. Security test matrix for anonymous and Bearer filters

Testing goals go beyond "public 200"; they must prove **no Bearer means no introspection**, **invalid Bearer is never downgraded to guest**, **anonymous cannot touch private routes**, and **valid Bearer still requires scope/audience/tenant authorization**.

| Test case | Input | Expectation |
|---|---|---|
| Public without header | `GET /public/catalog` | 200 when controller succeeds; **0 introspection calls** |
| Private without header | `GET /api/orders/123` | 401/challenge; **0 introspection calls** |
| Public with valid Bearer | `GET /public/catalog` + active AT | Authentication attempted before `permitAll`; if shared chain and uncached, introspects |
| Public with revoked Bearer | `GET /public/catalog` + revoked AT | 401 if shared chain has Bearer filter; no anonymous fallback |
| Public with malformed Bearer | `Authorization: Bearer` or bad format | Rejected properly; never swallow exception as guest |
| Public with `Basic` | Basic authentication unconfigured | Bearer filter ignores; other policy/filter decides |
| Public with `DPoP` | No DPoP integration yet | Never automatically treated as Bearer authenticated |
| Private inactive Bearer | AS `active:false` | 401; controller never runs |
| Private active Bearer with scope | `active:true` + `orders:read` | Proceeds to object/tenant check |
| Private active Bearer missing scope | `active:true` + `orders:write` calling read-only route | 403 due to missing `orders:read` |
| Scope substring | `orders:read-all` instead of `orders:read` | No match |
| Wrong audience | `aud=payments-api` hitting Orders | Rejected per audience policy |
| Right client ID yet wrong audience | `client_id=orders-portal`, `aud=payments-api` | Rejected, never infer aud from client ID |
| Anonymous `isAuthenticated()` | `AnonymousAuthenticationToken` | Test shows true may occur; `authenticated()` must still reject |
| Anonymous trust resolver | `isAnonymous(auth)` | `true` for anonymous |
| `anonymous()` endpoint without header | `GET /public/only-guests` | Permitted |
| `anonymous()` endpoint with active AT | Authenticated caller | Rejected per anonymous-only policy |
| `permitAll()` endpoint with active AT | Authenticated caller | Permitted if no other filter/policy rejects |
| `ROLE_ANONYMOUS` | Default anonymous authorities | Must not contain `SCOPE_orders:read` |
| Custom anonymous identity | `principal="guest"` | Recognition rules use trust resolver, not literal name |
| Disable anonymous filter | No credential | `SecurityContext` may be empty; public policy still permits |
| Controller `Authentication` param | Anonymous request | May receive null via MVC servlet principal |
| Controller `@CurrentSecurityContext` | Anonymous request | Observes anonymous token if filter enabled |
| Controller `@AuthenticationPrincipal` OAuth type | Anonymous request | Must not dereference without checking type/null |
| Duplicate Authorization header | 2 values/ambiguous presentation | Gateway/backend handles safely per contract |
| Query access token | `GET /api?access_token=...` | Default resolver ignores; must prevent URL token leakage |
| Form access token | `application/x-www-form-urlencoded` token | Default resolver ignores |
| Dedicated public chain | `/public/**` without Resource Server | Does not introspect even if Bearer header sent |
| Private chain | `/api/**` with Resource Server | Token must be verified |
| Fallback chain | Route outside public/api | Denied per policy, no filter chain bypass |
| Broad `web.ignoring` | `/api/**` excluded from security chain | Security review must flag bypass risk |
| AS introspection HTTP 401 | Wrong RS credentials | Do not claim user's Bearer AT is inactive |
| AS timeout/5xx | No unexpired verified cache | Fail closed; service error status per contract |
| AS `active:false` | Token status rejected | Never create authenticated Authentication |
| AS `active:true`, wrong `scope` | Insufficient authority | 403 after auth |
| Invalid token + public method | `POST /public/feedback` + malformed Bearer | Never swallow filter error |
| Browser CORS preflight | `OPTIONS` without credentials | CORS policy handles cleanly; never require opaque introspection |
| CSRF with session cookie | Cookie-based request instead of Bearer-only | CSRF policy enforced, never accidentally disabled |
| Public rate limiting | High volume of anonymous requests | Quotas/anti-abuse active, AS not overloaded |
| Public + faulty token logging | Client accidentally sends AT | Never log raw AT/Authorization |
| Anonymous logging | No token | Never attach fake user subjects or sensitive data to telemetry |
| Positive cache near `exp` | AT has 3s left, TTL configured 20s | Never allow cache past token lifetime |
| Revoked within cache TTL | AS flips active to false | Measure revocation-to-denial per SLO |
| DPoP token missing proof | Sender-bound token | Never fall back to plain Bearer |
| mTLS token wrong cert | Introspection active | Never skip cert binding |
| Async context | Controller spawns job after public request | Never retain guest/secret context beyond needed lifecycle |
| Spring Security upgrade | 6.x → 7.x | Resolver/converter/filter behavior and tests reviewed |

### 28.1. Verifiable success criteria

```text
Anonymous public request:
  filterChainMatched = correct
  bearerTokenPresent = false
  introspectionCalls = 0
  authorizationDecision = permit
  publicResponseContainsPersonalData = false

Anonymous protected request:
  bearerTokenPresent = false
  introspectionCalls = 0
  authorizationDecision = challenge
  protectedControllerCalled = false

Invalid Bearer request:
  bearerTokenPresent = true
  authenticationDecision = deny
  anonymousFallback = false
  protectedControllerCalled = false

Valid Bearer request:
  bearerTokenPresent = true
  authenticationDecision = allow after verified introspection
  authorizationDecision = based on scope/aud/object policy
```

This is an **illustrative test contract**, not an RFC log format. Every value can be logged via event codes and test assertions **containing no raw Bearer tokens**.

## 29. Misconceptions to avoid

**"An anonymous request is an OAuth token with no user."** False. Anonymous in Spring Security is usually a request not verified by an authentication mechanism, not an access token type issued by the AS.

**"Without a Bearer token, the Bearer filter always returns 401."** False. The filter usually skips authentication, letting authorization decide public/private routes.

**"Without a Bearer token, the AS must still introspect an empty value."** False. There is no credential to query; never call the AS.

**"`permitAll()` skips every filter."** False. It removes the authorization requirement on that rule; the Bearer authentication filter can still run beforehand.

**"`permitAll()` means invalid tokens are still allowed into public routes."** Not automatically. If a client sends an invalid Bearer in a chain with a Resource Server filter, authentication may fail before `permitAll`.

**"A revoked token can be treated as a guest."** Never. That is a credential rejected by the AS, not absence-of-token.

**"AS timeout means the user is anonymous."** False. That is an inability to verify a presented token; never fail-open.

**"`AnonymousAuthenticationToken.isAuthenticated()` is false."** Not necessarily. This flag is usually true; the trust resolver is what distinguishes anonymous.

**"`SecurityContextHolder.getContext().getAuthentication()!=null` proves the user is logged in."** False. It could be `AnonymousAuthenticationToken`.

**"`anonymous()` and `permitAll()` are identical."** False. `anonymous()` typically excludes authenticated callers, while `permitAll()` requires no authorization.

**"`ROLE_ANONYMOUS` is equivalent to `SCOPE_public`."** False. Spring's technical role differs from AS-issued OAuth permissions.

**"`authenticated()` lets anonymous through because `isAuthenticated=true`."** False. Spring authorization uses `AuthenticationTrustResolver` to recognize anonymous.

**"Taking `Authentication authentication` in an MVC controller always sees the anonymous token."** Incorrect. MVC may use the servlet principal, returning null for anonymous; use `@CurrentSecurityContext` to observe it.

**"Disabling the anonymous filter makes every API safer."** Not necessarily. Private routes are already guarded by authority/authenticated; disabling the filter can break audit/helper logic.

**"With `Authorization: Basic`, the Bearer filter will introspect the Basic credential."** Not in default Bearer mode. Basic, if supported, is handled by a separate filter.

**"An AT in the URL query that Spring rejects poses no risk."** False. URLs can be spread by logs/caches/referrers.

**"To remove 401s on public endpoints, call `anyRequest().permitAll()`."** Dangerous. Doing so can expose private APIs.

**"`web.ignoring("/public/**")` is equivalent to `permitAll`."** No. `web.ignoring` can skip the entire security filter chain, losing shared controls.

**"A dedicated public chain does not need fallback security."** False. Routes outside all matchers risk going unprotected without a catch-all chain.

**"`401` and `403` can be used interchangeably."** False. 401 is normally an authentication challenge; 403 is for authenticated callers lacking permission (with contract-specific exceptions).

**"A `@ControllerAdvice` can always handle Bearer token errors."** Not guaranteed. Errors can terminate right at the filter layer before the controller.

**"CORS is OAuth authentication."** False. CORS is a browser cross-origin policy, not token verification.

**"No Bearer token means no Authentication at all."** False when the application enables sessions, HTTP Basic, or other auth mechanisms.

**"MockMvc `opaqueToken()` proves the AS returned `active:true`."** False. The helper creates a test Authentication, never calling a real AS.

**"One public 200 test is enough to confirm the anonymous filter didn't call introspection."** Insufficient; use a spy/counter or mock AS observing network calls.

**"DPoP Authorization is verified by the default Bearer resolver."** False. Sender-constrained tokens require proper integration/proof validation.

**"Resource Server only needs `active:true`, no audience/scope/object checks."** False. An active token is not necessarily permitted on this resource/method/tenant.

## 30. Checklist when designing anonymous requests

1. **Define public/private policies per route and HTTP method**, never opening the whole API just to support guests.
2. **Understand the Bearer filter properly:** no token → no Bearer authentication; token present → must verify.
3. **Keep missing credentials and invalid credentials separate** in API contracts/telemetry.
4. **Use `permitAll()` for public routes meant for both guests and authenticated callers**.
5. **Only use `anonymous()` when truly restricting to anonymous-only**.
6. **Use `authenticated()`/scope authorization for protected routes**, never merely checking Authentication non-null.
7. **Do not use `isAuthenticated()` as the sole manual check**, because anonymous tokens may return true.
8. **Use `AuthenticationTrustResolver` when distinguishing states in Java services**.
9. **Never grant `SCOPE_...` to anonymous authorities** to bypass token validation.
10. **Never introspect empty tokens** or call the AS on every uncredentialed public request.
11. **Never silently fall back invalid Bearer → guest** without an extraordinarily explicit contract/risk review, and never expose protected data.
12. **Ensure `OpaqueTokenIntrospector` returns a principal only after trustworthy verification**, never forging principals on timeouts.
13. **Properly configure AS introspection URI, RS credentials, and TLS**, keeping secrets out of logs.
14. **Audience/scope/expiration/grant state are checked per contract**, not solely `active:true`.
15. **Object/tenant authorization is independent of authentication status**.
16. **Do not use query/form token transports unnecessarily**; prevent token leakage via URLs.
17. **Control duplicate/malformed Authorization headers** across gateways and containers.
18. **With multiple SecurityFilterChains, use explicit `securityMatcher`/`@Order` and a deny-all fallback**.
19. **Do not use broad `web.ignoring()`** to fix public Bearer issues; prefer chains/`permitAll` keeping necessary filters.
20. **If a public endpoint needs no token, fix the client to omit Authorization** instead of changing the RS to permit invalid tokens.
21. **If an endpoint is both public and personalized, separate contracts/routing and cache policies**, avoiding mixing user data.
22. **Keep CORS/CSRF/security headers aligned with the threat model**, never inferring from `permitAll`.
23. **Apply rate limiting and anti-abuse to anonymous traffic**, even without introspection.
24. **Never log `Authorization` or introspection request bodies**, auditing APM/error handlers too.
25. **Test missing headers on public/private** and measure introspection calls with a spy/stub.
26. **Test inactive Bearer on public routes** to confirm zero fallback to anonymous.
27. **Test active Bearer missing scope, wrong audience, and lacking object permission**, avoiding "authentication = full access".
28. **Test HTTP AS stubs** to prove whether RFC 7662 introspection is actually called.
29. **Check status/`WWW-Authenticate`** at the filter layer: 401 vs. 403 and outage error handling.
30. **Test WebFlux/Spring Security 7 separately** if the project uses the reactive stack or new resolver/converter APIs.

## 31. Conclusion

**Anonymous requests in Spring Security Resource Server** are a processing branch **without a verified Bearer credential**, not a special opaque token. `BearerTokenAuthenticationFilter` only attempts authentication when a Bearer token is found; when no token exists, the filter proceeds and `AnonymousAuthenticationFilter` may assign `AnonymousAuthenticationToken` so `AuthorizationFilter` can evaluate the route. **`permitAll()`** can allow anonymous callers public access; **`authenticated()`/`hasAuthority(...)`** stops anonymous callers from touching private APIs via `AuthenticationTrustResolver` semantics.

Distinguishing **no token**, **rejected token**, and **active token lacking permissions** is the backbone of the design: no token sent → can be anonymous; wrong token sent → authentication error, never silently downgraded to guest; valid token → still requires **scope, audience, tenant, and object rights**. With opaque ATs, only requests carrying a Bearer token needing verification should trigger **RFC 7662 introspection**; when the AS errors, never accept the token or fail-open into private data. Use clear security chains, safe logging, and MockMvc + AS stub tests to guarantee every branch is enforced properly before going to production.

**Official references:**

- [Spring Security 6.5 — Anonymous Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/anonymous.html).
- [Spring Security 7.0 — Anonymous Authentication](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/anonymous.html).
- [Spring Security 6.5 — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html).
- [Spring Security 6.5 — OAuth 2.0 Resource Server Bearer Tokens](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/bearer-tokens.html).
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security 6.5 — DefaultBearerTokenResolver API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html).
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/architecture.html).
- [Spring Security — MockMvc Security Test API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html).
- **RFC 6750** (The OAuth 2.0 Authorization Framework: Bearer Token Usage); **RFC 7662** (OAuth 2.0 Token Introspection); **RFC 6749** (OAuth 2.0 Authorization Framework); **RFC 7009** (Token Revocation); **RFC 9449** (DPoP); **RFC 9700** (OAuth 2.0 Security Best Current Practice).
