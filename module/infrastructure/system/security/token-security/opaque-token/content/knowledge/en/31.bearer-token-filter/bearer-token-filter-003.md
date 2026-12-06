# Default Resolver

**Chapter:** Bearer token filter  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When an OAuth 2.0 Client calls a protected API, it usually sends the access token via the HTTP header **`Authorization: Bearer <access_token>`**. Before the Resource Server (RS) can check whether the token is still `active`, has the right audience, scope, expiration, or revocation status, the application must **extract the exact token string from the request**. In **Spring Security Servlet Resource Server**, this job is performed by the **`BearerTokenResolver`** interface, with **`DefaultBearerTokenResolver`** as the default implementation.

The name **"Default Resolver"** in the *Bearer token filter* chapter refers to **`org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver`**: the object that parses a request to find **a single Bearer token** in an allowed HTTP location. It is **not** a JWT signature-checking library, does not call introspection, and does not decide scopes. After the resolver returns the token string, **`BearerTokenAuthenticationFilter`** passes the credential into the authentication pipeline; for opaque tokens, **`OpaqueTokenAuthenticationProvider`** and **`OpaqueTokenIntrospector`** check the state through the AS per **RFC 7662**.

**Key takeaway to remember right away:** `DefaultBearerTokenResolver` **only searches the `Authorization` header by default**; it does not read `access_token` from the query string or form body unless enabled by configuration. Accepting additional token sources does not just change parsing, it also changes the **credential exposure surface, parameter conflict risk, and security testing**.

> **Technical scope:** Spring Security **Servlet 6.5+ / 7.x** (using `jakarta.servlet.http.HttpServletRequest`). The interface/resolver has existed since Spring Security **5.1**; older 5.x releases used `javax.servlet`. Some filter-level APIs changed in 7.x, but the Resource Server DSL and `DefaultBearerTokenResolver` remain familiar configuration points. **WebFlux** uses `ServerBearerTokenAuthenticationConverter` for `ServerWebExchange`, not this Servlet resolver.

## 1. Where does the resolver sit in the request path?

Suppose the Client receives the opaque token `opa_EXAMPLE_RANDOM_TOKEN`, and then calls:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE_RANDOM_TOKEN
Accept: application/json
```

Overview path:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant R as DefaultBearerTokenResolver
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization / API
    C->>F: Authorization: Bearer A
    F->>R: resolve(HttpServletRequest)
    R-->>F: "A" (raw access token)
    F->>M: authenticate(BearerTokenAuthenticationToken(A))
    M->>P: authenticate(...)
    P->>I: introspect(A)
    I->>AS: POST /introspect, token=A
    AS-->>I: active, scope, aud, exp...
    I-->>P: Principal nếu hợp lệ
    P-->>M: BearerTokenAuthentication
    M-->>F: Authentication thành công
    F->>A: Authentication đặt vào SecurityContext
    A->>A: Kiểm scope, audience và quyền đối tượng
    A-->>C: Response nếu được phép
```

Each layer has its own responsibility:

| Layer | Question it answers | Does not resolve |
|---|---|---|
| **`DefaultBearerTokenResolver`** | "Does this request contain a Bearer token in an **allowed source**?" | Is the token real, active, expired, or revoked? |
| **`BearerTokenAuthenticationFilter`** | "Is there a token to ask `AuthenticationManager` to authenticate?" | Scope, audience, business logic of each endpoint. |
| **`AuthenticationManager`** | "Which provider handles this authentication request?" | Original HTTP request format, once the token is extracted. |
| **`OpaqueTokenAuthenticationProvider`** | "Does the introspector accept the opaque token and create a valid principal?" | Detailed authorization for orders/payments. |
| **`OpaqueTokenIntrospector`** | "Does the AS recognize the token as active and what metadata does it return?" | Is the presenter of the bearer token the original legitimate Client? |
| **Authorization layer** | "Does the principal/token have sufficient permissions for the specific route and object?" | Extracting the token from the header on its own if the filter did not run. |

**Do not use the resolver to mark a request as "authenticated" on your own.** It can return any string matching Bearer syntax; a conclusion of validity only comes after the authentication provider/introspector and other checks.

## 2. `BearerTokenResolver` and the `resolve` contract

In Spring Security Servlet, the interface is simple:

```java
package org.springframework.security.oauth2.server.resource.web;

// Chữ ký rút gọn để giải thích API.
public interface BearerTokenResolver {
    String resolve(jakarta.servlet.http.HttpServletRequest request);
}
```

In versions with nullability annotations, the method is annotated to indicate it **can return `null`**.

| `resolve(request)` result | Meaning | Subsequent behavior |
|---|---|---|
| **Non-empty `String`** | The resolver found a syntactically valid token in an allowed source. | The filter creates `BearerTokenAuthenticationToken` and authenticates via manager/provider. |
| **`null`** | No Bearer token found in the configured sources. | The filter lets the request proceed; authorization rules may require authentication or allow `permitAll`. |
| **`OAuth2AuthenticationException`** | The request carries a token in an **invalid or conflicting** way. | The filter handles the error/challenge; does not automatically turn into an authenticated guest principal. |

**`null` differs from an invalid token.** For example, `Authorization: Basic ...` is not a Bearer token: the default resolver usually returns `null` and lets other mechanisms/authorization handle it. Meanwhile, `Authorization: Bearer invalid??` can **throw a syntax error** right from the resolver, before introspection occurs.

### Exact imports

```java
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
```

`DefaultBearerTokenResolver` is a `final` class. To change token extraction logic, **configure setters or implement a custom, tested `BearerTokenResolver`**, rather than subclassing the class to override it.

## 3. Default configuration: reading only the `Authorization` header

`DefaultBearerTokenResolver` has three settings worth remembering:

| Setting | Default value | Effect |
|---|---|---|
| **`bearerTokenHeaderName`** | `Authorization` | The header the resolver reads. |
| **`allowFormEncodedBodyParameter`** | **`false`** | Does not treat the `access_token` form parameter as a token source. |
| **`allowUriQueryParameter`** | **`false`** | Does not treat `?access_token=...` as a token source. |

This is a security-first choice aligned with **RFC 6750 `2.1** (Authorization Request Header Field). RFC 6750 describes other token transmission methods, but sending tokens in a URI query carries high risk and **is not recommended**. Spring Security intentionally requires opt-in to support it.

### Instantiating via constructor

```java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

// Mặc định:
// - Đọc Authorization: Bearer <token>
// - Không lấy access_token từ form-urlencoded body
// - Không lấy access_token từ URI query parameter
```

### Three illustrative requests

**Valid in the default source:**

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE
```

**By default does not read tokens in query:**

```http
GET /orders?access_token=opa_EXAMPLE HTTP/1.1
Host: orders.example.test
```

**By default does not read tokens in form body:**

```http
POST /orders HTTP/1.1
Host: orders.example.test
Content-Type: application/x-www-form-urlencoded

access_token=opa_EXAMPLE&action=create
```

In the latter two examples, if **there is no Bearer header**, the default resolver returns **`null`**; protected endpoints will be rejected when rules require authentication. **Controllers should not read tokens from query/body themselves to "fix" 401 errors**, because doing so bypasses the filter's credential source policy.

## 4. Bearer header per RFC 6750: syntax and limitations

Per RFC 6750, the typical pattern:

```http
Authorization: Bearer opa_RANDOM_ACCESS_TOKEN
```

The token is a credential string, not necessarily JSON or JWT. `DefaultBearerTokenResolver` checks the **Bearer scheme** case-insensitively and checks the token part per the implemented syntax:

```text
Ví dụ hợp lý:
Authorization: Bearer abcDEF0123._~-+/
Authorization: bearer opa_random-123
Authorization: BEARER eyJhbGciOi...  (JWT nếu API dùng JWT)

Không phải Bearer:
Authorization: Basic dXNlcjpwYXNz

Cú pháp Bearer không hợp lệ:
Authorization: Bearer
Authorization: Bearer abc def
Authorization: Bearer abc?def
```

Current documentation and source show the resolver's conceptual pattern:

```regex
^Bearer (?<token>[A-Za-z0-9\-._~+/]+=*)$
```

**Compatibility note:** RFC 6750 allows **one or more spaces** (`1*SP`) after Bearer, but some current Spring Security versions use a regex with **exactly one space**. When a Client sends `Authorization: Bearer  token` (two spaces), the parser may reject it with `invalid_token` even though the RFC allows broader syntax. This is an **implementation difference to test by version**, not a reason to create a relaxed parser before evaluating HTTP security and upgrade paths.

### Do not decode the token in the resolver

Both `abcDEF0123` and a JWT-like string can be extracted by the resolver as a `String`. Choosing a **JWT decoder** or an **opaque introspector** is configured in the authentication pipeline, **not inferred from the resolver's regex to identify token type**.

## 5. Token resolution algorithm in `DefaultBearerTokenResolver`

Described **according to current Spring Security implementation behavior**, not a copy of the source:

```text
function resolve(request):
    headerToken = parseBearerFromConfiguredHeader(request)

    queryToken = null
    if allowUriQueryParameter AND request.method == GET:
        queryToken = read_access_token_query_parameter(request)

    bodyToken = null
    if allowFormEncodedBodyParameter
       AND contentType_is_application_x_www_form_urlencoded
       AND request.method != GET
       AND no_ambiguous_access_token_reference_in_query:
        bodyToken = read_access_token_body_parameter(request)

    token = choose_at_most_one(headerToken, queryToken, bodyToken)
    if multiple_sources_with_tokens:
        throw OAuth2AuthenticationException(invalid_request)
    if token_empty:
        throw OAuth2AuthenticationException(invalid_request)
    return token_or_null
```

Key point: when form/query sources are enabled, **the resolver must not silently "prefer the header if present and ignore the rest."** When enabled sources detect **multiple Bearer tokens**, the implementation reports an **`invalid_request`** error.

In particular, **query/body sources are off by default**, so a request with `Authorization: Bearer A` plus `?access_token=B` can still extract A normally; **that does not make the query a safe place to carry tokens** because the URL containing B may already be logged. To forbid any occurrence of `access_token` in the URL even when the resolver does not use it, add **request validation at the gateway/WAF/application**.

### Why not implement "find any token anywhere"?

- Tokens in URLs can leak into **access logs, browser history, bookmarks, `Referer`, or analytics**.
- Tokens in bodies can be captured by **request logging**, form-parsing middleware, or body recording.
- Multiple token sources cause **ambiguity**, which is easy to exploit when proxies, gateways, and backends parse differently.
- A "support everything" configuration enlarges the security surface without adding value for most modern APIs.

## 6. `null`, malformed Bearer, and unsupported token sources

A table distinguishing common cases:

| Request | Default resolver | Explanation |
|---|---|---|
| Missing `Authorization` | `null` | No Bearer token found. |
| `Authorization: Basic abc` | `null` | Not Bearer scheme; not intended to be parsed as bearer. |
| `Authorization: Bearer goodTOKEN` | `"goodTOKEN"` | Syntactically acceptable token present; **not yet verified active**. |
| `Authorization: bearer goodTOKEN` | `"goodTOKEN"` | Scheme is case-insensitive. |
| `Authorization: Bearer` | Token syntax error | Bearer scheme present but no token matching grammar. |
| `Authorization: Bearer bad?token` | Token syntax error | `?` character is invalid in this position. |
| `?access_token=goodTOKEN` only | `null` | Query disabled by default. |
| POST form `access_token=goodTOKEN` only | `null` | Form disabled by default. |
| Header Bearer A + query B, query disabled | `A` | Query source not considered; **URL containing B still carries leakage risk**. |
| Header Bearer A + query B, query enabled | `invalid_request` error | Two credential sources recognized. |
| Header Bearer A + form B, form enabled | `invalid_request` error | Two token sources recognized if request meets form conditions. |

**The "error" rows above may turn into different HTTP statuses depending on the filter/entry point and application policy.** Do not assume a missing/malformed string always leads to the same HTTP status across all configurations. Tests should assert the **error type from the resolver** and the **HTTP behavior from the filter chain** separately.

### When there is no token, what does the filter do?

If the resolver returns `null`, `BearerTokenAuthenticationFilter` typically **lets the request continue down the filter chain without creating Bearer authentication**. Then:

- `permitAll()` may allow health checks/public endpoints.
- `authenticated()` may require another authentication mechanism or return 401.
- A request that already has **session/cookie authentication** may be handled per other configuration; do not claim every request without a Bearer token always gets 401 by default.

**The resolver decides "is there a Bearer credential to try authenticating", not the final decision "is the endpoint allowed."**

## 7. Configuring `SecurityFilterChain` without modifying the default resolver

For a Spring Boot Servlet Resource Server accepting **opaque access tokens**, basic configuration:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml` for introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

And the security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

**No need to write a custom resolver bean for a standard configuration.** Default mode uses `Authorization: Bearer` and does not open query/form sources. AS introspection URI, `client-id`, and `client-secret` are **RS→AS** configurations, unrelated to where the Client places the Bearer token in the request.

### Do not skip CSRF arbitrarily

This is a stateless API using a Bearer header in the example. If the application also uses auto-attached cookies/sessions for authentication, **CSRF** must be evaluated for those mechanisms; do not assume every OAuth API can disable CSRF without a threat model.

### Scope alone is not enough for authorization

`hasAuthority("SCOPE_orders:read")` only checks scope; `GET /orders/42` still needs **ownership/tenant/ACL** to know whether the user is allowed on order 42. The resolver is not directly involved in this check.

## 8. Customizing the header with `setBearerTokenHeaderName`

In some legacy or gateway systems, the token is carried in another HTTP header, such as `Proxy-Authorization`. Spring allows configuring the header name:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName(HttpHeaders.PROXY_AUTHORIZATION);
    return resolver;
}
```

**This is a bean fragment**, assuming `@Bean` imports `org.springframework.context.annotation.Bean`. `Proxy-Authorization` contains the **Bearer scheme** per the syntax expected by `DefaultBearerTokenResolver`, for example:

```http
GET /orders HTTP/1.1
Host: orders.internal.example.test
Proxy-Authorization: Bearer opa_EXAMPLE
```

After changing the header, **`Authorization` is no longer the source checked by this resolver** (unless there is separate logic). Therefore, the change must be accompanied by a **contract between Client/proxy/backend** and migration tests.

### Trust boundary

If a public API directly accepts `Proxy-Authorization` or a user-supplied custom header, that header is **not inherently more trustworthy than `Authorization`**. The Proxy/Gateway must:

1. Protect ingress with TLS; strip external credentials/headers that callers are not permitted to control.
2. Only inject the internal header when the source has been authenticated and a route policy applies.
3. Block direct backend calls or require the backend to authenticate them via an appropriate mechanism.
4. Not write raw headers to logs/traces, even if the header is named "internal".

**Do not change the header just to hide `Authorization` from a logging system**, if request logging still records all custom headers. The right approach is controlled redaction/secret handling.

## 9. Configuring the resolver explicitly via the OAuth2 Resource Server DSL

With the Spring Security Servlet DSL, you can pass a `BearerTokenResolver` directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpHeaders;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain resourceServerChain(HttpSecurity http) throws Exception {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setBearerTokenHeaderName(HttpHeaders.AUTHORIZATION);

    http.authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(Customizer.withDefaults()));

    return http.build();
}
```

The example intentionally configures the **same default value** to point out the extension point. In production, if no change is needed, **omit creating the resolver** to reduce redundant configuration. The `SecurityFilterChain` examples in this lesson are **independent alternatives**, not instructions to create multiple chains matching `anyRequest` in the same application.

### Configuring as a bean or passing in the DSL?

| Approach | Advantage | Checks needed |
|---|---|---|
| Use default, no resolver declared | Minimal configuration, suitable for most APIs. | Test Bearer header and that query/body are rejected per policy. |
| Declare a `BearerTokenResolver` bean | Reusable and injectable for testing. | Confirm the Spring Security chain is using the right bean. |
| Pass resolver via `.bearerTokenResolver(...)` | Shows explicit resolver for the chain. | Do not use multiple chains with overlapping matchers, do not forget opaque/JWT configuration. |
| Custom `BearerTokenResolver` implementation | Handles special credential source protocols. | Must test duplicate tokens, HTTP header ambiguity, and syntax errors. |

**With multiple security chains**, you must specify exact request matchers/order; a safe resolver on chain A does not protect requests handled by chain B or bypassed routes.

## 10. Enabling reading `access_token` in form bodies: when and why to restrict it?

Spring Security provides the setter:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowFormEncodedBodyParameter(true);
```

When enabled, the resolver can extract `access_token` from an **`application/x-www-form-urlencoded` request body** on non-GET methods, subject to implementation conditions. Example:

```http
POST /orders HTTP/1.1
Host: orders.example.test
Content-Type: application/x-www-form-urlencoded

access_token=opa_EXAMPLE&product_id=42
```

**This is a legacy/opt-in transport path, not a recommended choice for new APIs.** RFC 6750 places specific conditions on form-encoded bodies, including appropriate methods, content types, and usage restrictions; in practice you must ensure gateways/proxies/applications do not parse `access_token` from another source or log the body unintentionally.

### Conditions to test

| Case | Behavior to observe |
|---|---|
| POST with `Content-Type: application/x-www-form-urlencoded`, no header, one `access_token`. | When form is enabled and the request meets conditions, the resolver can return the form token. |
| GET with query `access_token`, only form body enabled. | Query must **not** be treated as form body. |
| JSON POST `{"access_token":"A"}`. | Default resolver does **not** automatically parse JSON into a bearer token. |
| Form POST + header Bearer with different token. | When both are recognized, resolver reports `invalid_request` due to multiple sources. |
| Form containing multiple `access_token`s. | Must not silently pick one of multiple potentially conflicting tokens. |
| Query containing `access_token` alongside form body. | Must test per implementation/version; do not use query as a way to override body. |

**Security:** even though a token in a form body does not appear directly in the URL, **request body logs/APM, reverse proxies, or server middleware** can still capture it. Only enable if a Client strictly requires that format and proper controls are in place; prefer migrating Clients to the `Authorization` header.

## 11. Enabling reading tokens in URI queries: why is it discouraged?

Setter API:

```java
DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
resolver.setAllowUriQueryParameter(true);
```

When enabled, the resolver can extract `access_token` from the **URI query parameter** of an HTTP GET per current implementation behavior. Example:

```http
GET /orders?access_token=opa_EXAMPLE HTTP/1.1
Host: orders.example.test
```

**Do not use this configuration as a safe default for production.** The raw token sits in the URL and can appear in:

- Browser history, bookmarks, clipboards, screenshots, and shared links.
- Reverse proxy, CDN, WAF, and server access logs.
- HTTP `Referer` under certain policy conditions.
- Web analytics, error reporting, APM, session replay, or link previews.
- Cache layers using URLs as keys or telemetry.

**HTTPS does not stop the TLS terminator from writing URLs to logs.** `Cache-Control: no-store` does not automatically erase browser history. `Referrer-Policy: no-referrer` reduces one leakage channel but does not protect URLs already copied/logged.

### Reading query is not equivalent to the `Authorization` header

| Characteristic | Authorization header | Query parameter |
|---|---|---|
| Appears in browser URL/shares? | No due to URL semantics. | **Yes**. |
| Can be logged by proxies? | Yes if header logging lacks redaction. | Yes, commonly via request-target. |
| Supported by default by Spring resolver? | **Yes**. | **No**. |
| Can leak across origins via links? | Depends on HTTP Client/header forwarding. | Easily shared accidentally with the URL. |
| Recommended for modern APIs? | **Preferred**. | **Avoid**, unless an approved risk exception exists. |

If a Client is using URLs containing tokens, the long-term solution is to **change the Client flow to headers**, not merely turn on `setAllowUriQueryParameter(true)`.

## 12. Multiple tokens in one request: ambiguity and `invalid_request`

RFC 6750 requires Clients **not to use multiple Bearer token transmission methods in the same request**. When additional sources are enabled, this is a critical error class to actively test.

### Header and query coexisting

```http
GET /orders?access_token=TOKEN_B HTTP/1.1
Host: orders.example.test
Authorization: Bearer TOKEN_A
```

**Default:** query is unused; the resolver can return `TOKEN_A`.  
**When query enabled:** both `TOKEN_A` and `TOKEN_B` are recognized → `invalid_request` error due to multiple sources.

### Header and form coexisting

```http
POST /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer TOKEN_A
Content-Type: application/x-www-form-urlencoded

access_token=TOKEN_B
```

When form is enabled and satisfies resolver conditions, the presence of both sources causes the request to be rejected. Even when `TOKEN_A == TOKEN_B`, **presenting duplicate credentials via multiple methods** remains an ambiguity issue; do not merge and pass them through.

### Duplicate headers and request smuggling

A proxy may allow multiple `Authorization` lines or merge headers differently from the backend. Depending on the Servlet container, `request.getHeader("Authorization")` may return **one** of the received values. **Do not claim the default resolver always detects every duplicate Authorization header across all proxies/containers.**

To reduce **HTTP parser disagreement / credential ambiguity** risk:

1. Normalize HTTP at the edge, limiting to **one Authorization header** or rejecting ambiguous requests.
2. Align parsing and redirect/rewrite policies across CDN, API Gateway, and backend.
3. Do not trust self-declared identity/credential headers from the Internet if the gateway creates internal headers.
4. Test duplicate headers, comma-joined values, whitespace, and duplicate `access_token` **on the real HTTP path**, not just Servlet mock unit tests.

**Do not invent "prefer the first token" logic** in a custom resolver when multiple sources are valid without a clear policy; that is an easy place for bypasses when downstream and upstream disagree.

## 13. When a custom header contains a bare token

`DefaultBearerTokenResolver#setBearerTokenHeaderName` changes the **header name**, yet still expects values formatted as **`Bearer <token>`**. If an internal system uses a header whose **value is a raw token without a scheme**, consider **`HeaderBearerTokenResolver`** per supported APIs or build a tested custom `BearerTokenResolver`.

Example using a dedicated header:

```http
GET /orders HTTP/1.1
Host: orders.internal.example.test
X-Internal-Access-Token: opa_EXAMPLE
```

**Do not apply this configuration to public requests without a real need.** A header is not proof of identity. An Internet caller could send `X-Internal-Access-Token` or `X-Verified-User` if the gateway fails to strip it. If it is a private header emitted by a reverse proxy, the backend must have **service identity/mTLS, header sanitation, and direct-ingress blocking**.

### Illustrative custom resolver: verify trusted source first

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;

// Ví dụ khái niệm. Chỉ dùng ở backend KHÔNG nhận request Internet trực tiếp,
// và header được ghi lại bởi gateway đã được xác thực. Đừng copy vào public API.
public final class TrustedGatewayTokenResolver implements BearerTokenResolver {
    private final BearerTokenResolver fallback;

    public TrustedGatewayTokenResolver(BearerTokenResolver fallback) {
        this.fallback = fallback;
    }

    @Override
    public String resolve(HttpServletRequest request) {
        // Đừng tin chỉ một header "X-Gateway-Verified: true" từ caller.
        // Gateway trust phải được xác minh bằng kênh nội bộ/mTLS
        // và security boundary trước khi vào đây.
        return fallback.resolve(request);
    }
}
```

This example **intentionally does not implement** a mechanism to accept raw custom tokens, because merely checking a self-declared `X-Trusted-*` header creates a vulnerability. Building a real custom resolver requires authenticating the source at the connection layer first, normalizing headers, and testing multi-source cases; in most APIs this is unnecessary.

## 14. Spring Security 7.x: adding the `BearerTokenAuthenticationConverter` layer

In modern Spring Security Servlet, `BearerTokenAuthenticationFilter` needs to turn a request into a `BearerTokenAuthenticationToken` before calling `AuthenticationManager`.

Two easily confused classes:

| Class | Responsibility |
|---|---|
| **`DefaultBearerTokenResolver`** | Extracts the **token string** from an `HttpServletRequest`. |
| **`BearerTokenAuthenticationConverter`** (Servlet web authentication) | Uses a resolver to convert an HTTP request into an **`Authentication` request** before sending to the manager. |
| **`OpaqueTokenAuthenticationConverter`** (introspection) | After the opaque token is verified, converts token + principal into the **resulting Authentication**. |

In **Spring Security 7.x**, **calling** `BearerTokenAuthenticationFilter#setBearerTokenResolver` or `setAuthenticationDetailsSource` directly is marked **deprecated** in favor of configuring `BearerTokenAuthenticationConverter`. **The Resource Server DSL handles most cases**; there is no need to wire the filter manually.

### When the filter must be wired manually

Following the 7.x migration direction, you can use:

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;

public final class FilterWiringExample {
    // AuthenticationManager do Spring Security/app cung cấp và quản lý.
    static BearerTokenAuthenticationFilter createFilter(
            AuthenticationManager manager) {
        DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
        BearerTokenAuthenticationConverter converter =
                new BearerTokenAuthenticationConverter();
        converter.setBearerTokenResolver(resolver);

        return new BearerTokenAuthenticationFilter(manager, converter);
    }
}
```

This is an **example of manually wiring the filter for Spring Security 7.x**; `AuthenticationManager` must still be provided from a trusted application configuration. Do not manually wire the filter for an ordinary Spring Boot app. If using the DSL, configure `oauth2ResourceServer(...bearerTokenResolver(...))` so the framework manages version migrations.

### Servlet and WebFlux do not share the same resolver

`DefaultBearerTokenResolver` takes `jakarta.servlet.http.HttpServletRequest`. Reactive WebFlux uses `ServerBearerTokenAuthenticationConverter`, which takes `ServerWebExchange`. Do not pass a Servlet resolver into a reactive security chain expecting it to read tokens from a `Mono<Authentication>` without API compatibility.

## 15. The resolver is neither an introspector nor a decoder

An application can run **opaque tokens**:

```text
HTTP Authorization header
  -> DefaultBearerTokenResolver
  -> BearerTokenAuthenticationToken
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector / AS
  -> BearerTokenAuthentication
```

Or **JWT access tokens**:

```text
HTTP Authorization header
  -> DefaultBearerTokenResolver
  -> BearerTokenAuthenticationToken
  -> JwtAuthenticationProvider
  -> JwtDecoder / key material + claim validation
  -> JwtAuthenticationToken
```

**Same resolver**, but **different authentication provider**. The resolver does not look for dots `.` in the token to choose JWT vs. opaque on its own, nor does it know whether a JWT has valid signatures/claims.

### What must the opaque flow check after the resolver?

AS introspection may return:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "sub": "user-demo-123",
  "exp": 2000000600
}
```

The RS still needs:

1. Trusted AS/issuer/tenant; requests to the HTTPS introspection endpoint using the RS's own credentials.
2. `active` strictly Boolean `true`; do not treat HTTP 200 as active.
3. `aud` **exact-match** to the target RS's audience.
4. `scope` satisfies the route/action; `SCOPE_orders:read` is not equivalent to permission on every order.
5. Token is not expired and not revoked, per AS state and cache policy.
6. Subject/tenant has permission on the specific object.
7. DPoP/mTLS sender binding if the token is key-bound.

**Preserving the token's source** does not automatically make these verification steps correct. Both header configuration and authorization require integration tests.

## 16. HTTP errors from resolver, filter, and AS: distinguish clearly

| Detection point | Issue | Handling approach |
|---|---|---|
| Resolver | Malformed Bearer header. | Throw OAuth2AuthenticationException, challenge/error per filter. |
| Resolver | Two token transmission methods coexist when enabled. | `invalid_request`, typically HTTP 400 per RFC 6750 semantics and entry point. |
| Filter/authorization | No token, endpoint requires authentication. | Typically 401 with Bearer challenge. |
| Provider/introspector | Token unknown/expired/revoked, `active:false`. | 401 `invalid_token` per configuration. |
| Authorization | Valid token but missing scope. | Typically 403 `insufficient_scope`. |
| Domain authorization | Missing ownership/tenant permission. | 403 or 404 per anti-information-disclosure policy. |
| AS introspection dependency | Timeout, TLS error, AS returns 5xx. | **Fail closed**; 503 can be used if properly configured, do not pass through. |

Example challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example multiple-token-sources error:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer error="invalid_request"
```

Both responses only **illustrate** results per RFC/entry point; `realm`/`error_description`, HTTP status, and exception wrapping must be verified against the **actual Spring Security version and security chain**.

### Do not log raw tokens in exceptions

When a Bearer header is malformed or a token is rejected, avoid exception messages like:

```text
Invalid token "opa_REAL_TOKEN_SECRET" for user linh.nguyen
```

Replace with a categorized outcome such as `bearer_header_malformed`, `multiple_token_sources`, `invalid_token`, and a dedicated request ID. **Do not include raw bearer tokens or username/email in logs/error bodies.**

## 17. Unit testing `DefaultBearerTokenResolver` with Spring Mock Servlet

With `spring-security-test`/Spring Test of a compatible version, `MockHttpServletRequest` can be used to verify resolver behavior without running an AS.

### Testing header-only default

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class DefaultBearerTokenResolverTest {
    private final DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    @Test
    void readsAuthorizationBearerHeader() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Bearer opa_DEMO_TOKEN");

        assertEquals("opa_DEMO_TOKEN", resolver.resolve(request));
    }

    @Test
    void ignoresUnconfiguredQueryParameter() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");
        request.setQueryString("access_token=opa_DEMO_QUERY");
        request.setParameter("access_token", "opa_DEMO_QUERY");

        assertNull(resolver.resolve(request));
    }

    @Test
    void ignoresBasicCredentials() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Basic ZGVtbzpwYXNz");

        assertNull(resolver.resolve(request));
    }
}
```

Note: `MockHttpServletRequest` is a **mock** and does not fully simulate all behaviors of a real HTTP parser. These tests only verify whether the resolver returns a token or `null` in a mock context.

### Testing malformed headers

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class MalformedBearerHeaderTest {
    @Test
    void rejectsMalformedHeader() {
        var resolver = new DefaultBearerTokenResolver();
        var request = new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Bearer invalid?token");

        assertThrows(OAuth2AuthenticationException.class,
                () -> resolver.resolve(request));
    }
}
```

**Specific test classes or `BearerTokenError` may change details by version.** Test API behavior against the contract and verify the HTTP `WWW-Authenticate` portion in integration tests; do not rely entirely on the name of a private helper.

## 18. Unit testing form/query opt-in and token conflicts

### Query enabled

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class QueryTokenResolverTest {
    @Test
    void readsQueryOnlyWhenEnabled() {
        var resolver = new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(true);

        var request = new MockHttpServletRequest("GET", "/orders");
        request.setQueryString("access_token=opa_TEST_QUERY");
        request.setParameter("access_token", "opa_TEST_QUERY");

        assertEquals("opa_TEST_QUERY", resolver.resolve(request));
    }
}
```

**Only write this test when a legacy system needs to prove opt-in behavior.** It is **not a recommendation to enable query tokens** for production.

### Form body enabled

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class FormTokenResolverTest {
    @Test
    void readsFormTokenWhenExplicitlyAllowed() {
        var resolver = new DefaultBearerTokenResolver();
        resolver.setAllowFormEncodedBodyParameter(true);

        var request = new MockHttpServletRequest("POST", "/orders");
        request.setContentType("application/x-www-form-urlencoded");
        request.setParameter("access_token", "opa_TEST_FORM");

        assertEquals("opa_TEST_FORM", resolver.resolve(request));
    }
}
```

### Two token sources must be rejected

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

class ConflictingBearerTokenTest {
    @Test
    void rejectsHeaderAndQuery() {
        var resolver = new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(true);

        var request = new MockHttpServletRequest("GET", "/orders");
        request.addHeader("Authorization", "Bearer TOKEN_A");
        request.setQueryString("access_token=TOKEN_B");
        request.setParameter("access_token", "TOKEN_B");

        OAuth2AuthenticationException ex = assertThrows(
                OAuth2AuthenticationException.class,
                () -> resolver.resolve(request));
        assertEquals("invalid_request", ex.getError().getErrorCode());
    }
}
```

**The source-conflict test only makes sense when the second source is enabled.** By default query/form are disabled, so there must be a **separate policy at the edge** to reject any URL containing `access_token` even when the resolver only uses the Bearer header.

## 19. Integration tests: filter and AuthenticationManager

**Resolver unit tests are not enough** to conclude the API is genuinely secure. An integration test with `MockMvc` and the security filter chain should verify:

- When there is no token, protected routes return **401** per configuration.
- When a syntactically valid Bearer token is present, the filter creates `BearerTokenAuthenticationToken` and the authentication provider is invoked.
- For opaque tokens, `OpaqueTokenIntrospector` is actually used and the AS/test introspector classifies `active:true/false`.
- Exact scopes produce `SCOPE_...` authorities and `403` when a scope is missing.
- Tokens with the right scope but wrong audience/tenant/object are still rejected by their respective policies.
- Malformed headers, multiple enabled sources, duplicate headers, and query/body parameter pollution have controlled responses.
- AS timeouts/revocations/stale caches do not create fake authenticated principals.

### Example checking the filter with a fake introspector

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersFilterIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void noBearerTokenOnProtectedRouteIsUnauthorized() throws Exception {
        mvc.perform(get("/orders/42"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void queryOnlyDoesNotAuthenticateByDefault() throws Exception {
        mvc.perform(get("/orders/42")
                .queryParam("access_token", "opa_TEST_QUERY"))
                .andExpect(status().isUnauthorized());
    }
}
```

**This is an integration example requiring a Spring Boot test application with a security chain protecting `/orders/**`.** If the test context has session authentication, custom chains, a different path matcher, or `permitAll`, the outcome may differ. Tests must verify and lock down the contextual configuration, not assume it holds across every application.

### Do not log real canary tokens

Use token fixtures without real permissions and **do not log** the `Authorization` header, request body, or URI containing tokens. For tests that simulate token leaks in URLs, use a **dummy canary** in a controlled environment and assert logging redaction.

## 20. Full acceptance test matrix

| ID | Request / configuration form | Expectation |
|---|---|---|
| **R01** | Header `Authorization: Bearer A`, default. | Resolver returns A, authentication pipeline continues. |
| **R02** | Header `Authorization: bearer A`. | Scheme is case-insensitive. |
| **R03** | No Bearer header. | Resolver returns `null`. |
| **R04** | Header `Authorization: Basic X`. | Resolver does not treat it as a Bearer token. |
| **R05** | Header `Authorization: Bearer` without token. | Malformed Bearer error, authentication does not succeed. |
| **R06** | Bearer header containing `?` character incompatible with grammar. | Resolver rejects. |
| **R07** | Multiple whitespaces after Bearer. | Test per version/grammar; do not assume every implementation matches RFC. |
| **R08** | Query `?access_token=A` only, default. | Does not extract token from query. |
| **R09** | Form `access_token=A` only, default. | Does not extract token from body. |
| **R10** | GET query `access_token=A`, query enabled. | Extracts A if valid; legacy config with justification/controls. |
| **R11** | POST form-urlencoded token A, form enabled. | Extracts A if conditions met. |
| **R12** | POST JSON body containing `access_token`. | Does not automatically parse JSON as Bearer source. |
| **R13** | Header A + query B when query enabled. | `invalid_request` due to multiple sources. |
| **R14** | Header A + form B when form enabled. | `invalid_request` due to multiple sources. |
| **R15** | Two `access_token` query parameters when query enabled. | Do not randomly pick one token; request is rejected. |
| **R16** | Duplicate Authorization headers at edge. | Clear gateway/container policy, no credential ambiguity. |
| **R17** | Using custom `Proxy-Authorization` with Bearer scheme. | Resolver reads only the configured header. |
| **R18** | Custom header from Internet spoofing gateway source. | Not trusted without an authenticated trust boundary. |
| **R19** | Token A extracted, introspection `active:false`. | Protected API rejects; resolver does not pass it through. |
| **R20** | Token A active but wrong `aud`. | RS rejects per policy. |
| **R21** | Token A active but missing scope. | Authorization denies, no side effects executed. |
| **R22** | Token A with right scope but order belongs to another user. | Object authorization denies. |
| **R23** | AS timeout, no valid cache. | Fail closed, do not return data. |
| **R24** | Token A revoked while cache still active. | Rejection latency stays within approved SLA. |
| **R25** | DPoP-bound token missing proof. | Route requiring sender binding does not pass it as Bearer. |
| **R26** | Logs/APM contain raw `Authorization`. | Leak detected and redacted; keep tokens out of routine telemetry. |

### Testing against the actual running version

When upgrading Spring Security 6.5 → 7.x, check:

1. Did `DefaultBearerTokenResolver`'s source change its parsing pattern/HTTP grammar?
2. Which converter/resolver does `BearerTokenAuthenticationFilter` use and which setters are deprecated?
3. Did `WWW-Authenticate` and HTTP 400/401/403 change for malformed/multiple/invalid tokens?
4. Which chains receive requests and which resolvers are wired into them?
5. Are there changes in the Servlet container, header normalization, or API Gateway causing parser disagreement?

Do not use a mock unit test to claim full coverage of **HTTP request smuggling, double headers, and real proxy behavior**; those scenarios require integration tests at the real ingress.

## 21. Credential security while the resolver operates

Although the resolver only performs extraction, it touches the **raw access token**, which is highly sensitive data.

### Common leakage paths

| Source | Risk | Measure |
| --- | --- | --- |
| HTTP request logging/debug filter | Prints raw `Authorization`. | Redact header before logging, separate request ID. |
| Gateway/proxy access log | Token in `?access_token`/path. | Do not pass tokens in URLs; block/redact sensitive URLs. |
| Error handler | Logs raw token in exceptions. | Do not include tokens in messages/client responses. |
| APM/distributed tracing | Captures headers/body/URI. | Allowlists and secret scrubbing. |
| Custom resolver | Logs debug token or copies into request attributes. | Do not arbitrarily log/forward tokens; keep raw credentials in minimal scope. |
| Browser redirect | Attaches token to `Location`/link. | Use Authorization header; do not put tokens in URLs. |
| Token propagation to downstream services | Forwards Bearer token to unsuitable audience. | Check audience, use token exchange or service credentials per policy. |

### Do not confuse `Cache-Control` with history

`Cache-Control: no-store` controls HTTP response caching per semantics; it **does not clear browser history**, submitted URLs, or logs. `Referrer-Policy` reduces one URL leakage channel, but **does not compensate for enabling query tokens**.

### A leaked token can still be valid

A leaked **opaque bearer token** can be introspected by the RS and seen as `active:true`. The resolver does not know whether the presenter is the original Client. Reduce risk with **reasonable lifetimes, narrow scopes/audiences, revocation, secret protection, and sender-constrained access tokens** if the threat model requires them.

## 22. DPoP, mTLS, and the limits of a "Bearer resolver"

`DefaultBearerTokenResolver` is designed to accept the **Bearer scheme**. It is not a DPoP proof verifier or an mTLS certificate verifier.

### DPoP-bound access tokens

With **RFC 9449**, a token can be bound to `cnf.jkt` and the Client sends:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DPOP_BOUND_TOKEN
DPoP: SIGNED_HEADER.SIGNED_PAYLOAD.SIGNED_SIGNATURE
```

**Do not assume `DefaultBearerTokenResolver` automatically reads the `DPoP` scheme or checks the DPoP JWT proof.** A DPoP-aware pipeline must verify the signature, `htm`/`htu`/`iat`/`ath`/`jti`, and sender-key binding per profile, along with anti-replay.

### mTLS-bound access tokens

With **RFC 8705**, the RS must verify the Client TLS certificate and match the thumbprint against binding metadata, such as `cnf["x5t#S256"]`. A Bearer resolver can extract the token string, **but checking mTLS binding is a separate step**; do not trust a self-declared `X-Client-Cert` header from the Internet.

**If a route requires sender-constrained tokens, do not fall back to plain Bearer** when proof/certificate is missing. Enabling a different resolver does not mean the RS has completed token-binding validation.

## 23. Anti-patterns to avoid

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Writing `request.getParameter("access_token")` in a Controller to "support tokens." | Bypasses filter's credential source policy, easily leaks URLs. | Use Bearer header and resolver via the security chain. |
| Enabling query tokens by default for all APIs. | Browser history, logs, `Referer`, and shared links expose credentials. | Keep `setAllowUriQueryParameter(false)`. |
| Enabling form tokens by default even when Clients already use headers. | Increases logging surface and credential ambiguity. | Keep form disabled except for necessary exceptions. |
| Combining tokens from header and query and choosing "prefer header." | Parser discrepancy, possible bypass if upstream picks differently. | Reject multiple recognized sources. |
| Assuming duplicate Authorization headers are always blocked by the resolver. | Proxy/container may pick one value. | Normalize/reject ambiguous headers at ingress. |
| Using `setBearerTokenHeaderName` as proof of a trusted internal header. | Callers forge the header to bypass the gateway. | mTLS/service identity and strip/overwrite headers. |
| Treating a String returned by the resolver as an active token. | Lets arbitrary tokens into the API. | Validate via provider/introspector/decoder. |
| Distinguishing JWT/opaque via resolver regex. | Confuses syntax with validity. | Choose the right provider + AS/JWK validation. |
| Using a `Basic` header expecting the resolver to accept it as Bearer. | Token is not extracted by default. | Use proper `Authorization: Bearer`. |
| Catching `OAuth2AuthenticationException` and returning a success principal. | Fail open. | Do not grant access on parse/authentication errors. |
| Checking only `active:true`, ignoring `aud`/scope/tenant. | Tokens from another API are misused here. | Authorization by RS/route/object. |
| Logging `request.getHeader("Authorization")` in debug logs. | Raw tokens stored long-term. | Redaction/allowlist log fields. |
| Using Servlet `DefaultBearerTokenResolver` in WebFlux. | Wrong API/reactive pipeline. | `ServerBearerTokenAuthenticationConverter`. |
| Adding multiple `SecurityFilterChain`s with overlapping matchers and unclear order. | Some routes go through an unintended chain. | Test matchers/order and protect every route. |
| Assuming status 400/401 regardless of config. | Brittle tests, Clients mis-handle errors. | Verify HTTP entry point and `WWW-Authenticate` end-to-end. |
| Testing only MockServlet while skipping proxy/gateway. | Misses header normalization, smuggling, ambiguity. | HTTP integration tests at real ingress. |

## 24. Checklist for taking the Default Resolver to production

1. **Identify the right class:** Servlet `DefaultBearerTokenResolver` implements `BearerTokenResolver`; since Spring Security 5.1, present in the Resource Server filter pipeline.
2. **Keep the default source:** `Authorization: Bearer`; form-urlencoded and query `access_token` are **disabled** unless there is an assessed need.
3. **Distinguish `String`, `null`, and exception** from `resolve`; the resolver does not verify whether a token is active.
4. **Configure the Resource Server DSL properly**, do not read the token manually and set `SecurityContext` in a Controller.
5. **Test malformed grammar/headers**, scheme case-insensitivity, whitespace, and version-specific behavior.
6. **If opting into form/query**, test HTTP method/content type restrictions, duplicate tokens, and multi-source conflict logic.
7. **If using a custom header**, prove the source is trusted, strip/overwrite external headers, and protect gateway→backend.
8. **Protect HTTP parsing at ingress**, preventing proxy/backend disagreements over `Authorization` and parameter pollution.
9. **For opaque tokens**, provider/introspector must check AS `active`, audience, scope, expiry, revocation; cache TTL and fail-closed per SLO.
10. **Check object-level authorization and tenant** alongside token scope; do not treat `SCOPE_orders:read` as a license to read every order.
11. **Do not log raw tokens** in URLs, headers, bodies, error messages, or telemetry; use a request ID instead of credentials as correlation ID.
12. **Verify sender binding separately** if tokens are DPoP/mTLS-bound; a Bearer resolver is not a PoP validator.
13. **Verify 401/400/403/503** against real behavior when tokens are missing, malformed, multi-source, inactive, or on AS outage.
14. **Run unit and HTTP integration tests** on the real Spring Security/Servlet container/gateway versions, not just RFC assumptions.

### Self-check questions

**1. Where does `DefaultBearerTokenResolver` extract tokens from by default?**  
From the `Authorization` header using the `Bearer` scheme; it does not read `access_token` from query or form body unless opted in.

**2. Does `resolve` returning `"opa_123"` mean the token is active?**  
No. That is only a syntactically recognized credential string; the Resource Server must verify it using the provider/opaque introspector and check authorization.

**3. What happens if there is no `Authorization` header and the endpoint is `permitAll`?**  
The resolver can return `null`, the filter lets the request continue, and the `permitAll` rule permits the public endpoint. Missing a token is not automatically an error on every route.

**4. If query tokens are enabled and a request has both Bearer header A and `?access_token=B`?**  
Current resolvers detect multiple sources and report `invalid_request`, rather than picking A/B by default.

**5. Why are query parameters unsafe even when using HTTPS?**  
URLs can enter browser history, CDN/proxy logs, bookmarks, analytics, referrers, or clipboards. HTTPS protects the transport, not credentials already present in the URL.

**6. Does `setBearerTokenHeaderName("X-Token")` automatically protect the backend from header spoofing?**  
No. It only changes the header name read; a trust boundary at the gateway, internal authentication/mTLS, and header sanitation are needed.

**7. Can the resolver verify DPoP proofs or certificate-bound tokens?**  
No. It extracts the Bearer token; DPoP/mTLS require separate profile-specific sender-binding verification logic.

**8. What changed in Spring Security 7.x for filter-level customization?**  
Some direct setters on `BearerTokenAuthenticationFilter` were deprecated in favor of `BearerTokenAuthenticationConverter`. In typical applications, the Resource Server DSL should still be used instead of wiring the filter manually.

**Core takeaway:** **The default resolver is the Bearer credential extraction layer, not the token verification layer.** `DefaultBearerTokenResolver` only reads **`Authorization: Bearer` by default**, returning a raw `String` or `null`/exception depending on the request; the Spring Security filter, authentication provider, and opaque introspector handle token state. Safe design requires **not arbitrarily opening query/form paths, preventing multi-source/header ambiguity, keeping raw tokens out of logs**, and then properly checking **active, audience, scope, expiration, revocation, and business permissions** at the next layer.

### Official standards and API documentation

- [Spring Security — OAuth2 Resource Server Bearer Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security API — DefaultBearerTokenResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html)
- [Spring Security API — BearerTokenResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenResolver.html)
- [Spring Security API — BearerTokenAuthenticationFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html)
- [Spring Security API — BearerTokenAuthenticationConverter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationConverter.html)
- [Spring Security — Servlet OAuth2 Migration](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html)
- [Spring Security — OAuth2 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
