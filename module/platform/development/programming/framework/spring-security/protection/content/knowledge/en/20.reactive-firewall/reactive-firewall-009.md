# Comparing Reactive Options with Servlet Options

## 1. Problem: Migrating Firewall Configuration from Spring MVC to WebFlux

A development team is migrating a Spring MVC/Servlet application to Spring WebFlux. The application protects `/api/**`, `/admin/**`, and public resources `/public/**`. In the Servlet version, the team customized `StrictHttpFirewall` to restrict HTTP methods, disallow matrix variables, and handle rejected requests with HTTP 400. When migrating to Reactive, a team member simply renamed the class while keeping all imports, types, and exception handling unchanged.

The likely outcomes:

- Code fails to compile because `setAllowedHttpMethods(...)` takes **a different element type**;
- A `StrictHttpFirewall` Bean still gets created yet **has no effect** on `WebFilterChainProxy`;
- A handler catching `RequestRejectedException` never receives `ServerExchangeRejectedException`;
- Servlet unit tests still pass, yet the Reactive HTTP server/gateway normalizes or rejects URLs differently;
- A valid URL matching no `SecurityWebFilterChain` proceeds to the handler without the intended security filters;
- CORS preflight `OPTIONS` or `HEAD` operations get blocked because the copied method allowlist was incomplete.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module's scope covers building HTTP/browser defenses in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection; learners work with both **Servlet** and **Reactive**, testing web attack scenarios and diagnosing deployment conflicts.

The specific topic **"Comparing Reactive Options with Servlet Options"** does not merely list two similarly named classes. The goal is to understand similarities in **security policy**, differences in **API contracts and runtime flows**, and how to migrate configurations without accidentally relaxing protections.

### Learning Outcomes

After this lesson, you will be able to:

1. Build an accurate mapping table between `StrictHttpFirewall`/`HttpFirewall` (Servlet) and `StrictServerWebExchangeFirewall`/`ServerWebExchangeFirewall` (Reactive).
2. Explain differences between `FilterChainProxy` + servlet `Filter` and `WebFilterChainProxy` + `WebFilter`.
3. Migrate method allowlists from `Collection<String>` to `Collection<HttpMethod>` accurately.
4. Identify corresponding option groups: semicolons, encoded slashes, backslashes, encoded percents, hostnames, and header/parameter predicates.
5. Compare `RequestRejectedHandler` with `ServerExchangeRejectedHandler` and their respective status handlers.
6. Understand the differences between `FirewalledRequest`/`HttpServletResponse` and `Mono<ServerWebExchange>`.
7. Write both configurations and tests for the right stack using `MockMvc`/Servlet request mocks or `StepVerifier`/`WebTestClient`.
8. Analyze security invariants that stay unchanged when switching stacks: CORS, CSRF, authorization, service/tenant checks, proxy normalization, `no-store`, and security headers.
9. Build a migration checklist and regression tests based on realistic request scenarios.

## 2. Core API Mapping Table

| Role | Servlet / Spring MVC | Reactive / Spring WebFlux |
| --- | --- | --- |
| Firewall contract | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Package | `org.springframework.security.web.firewall` | `org.springframework.security.web.server.firewall` |
| Security proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Configuration DSL | `HttpSecurity` | `ServerHttpSecurity` |
| Filter | Servlet `Filter`, `OncePerRequestFilter` | Reactive `WebFilter` |
| HTTP request | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| HTTP response | `HttpServletResponse` | `ServerHttpResponse` |
| On firewall accept | `FirewalledRequest`/response wrapper | `Mono<ServerWebExchange>` |
| On firewall reject | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Rejection handler | `RequestRejectedHandler` | `ServerExchangeRejectedHandler` |
| Simple status handler | `HttpStatusRequestRejectedHandler` | `HttpStatusExchangeRejectedHandler` |
| Suitable test tools | `MockHttpServletRequest`, `MockMvc` | `MockServerWebExchange`, `StepVerifier`, `WebTestClient` |
| Common HTTP runtime | Tomcat, Jetty, or Servlet container | Reactor Netty or Reactive HTTP server |
| Default configuration | Strict implementation typically used | Strict implementation typically used |

**Important:** The two mechanisms serve the same purpose yet **do not implement each other's interfaces**. A Servlet Bean does not become a Reactive Bean simply because both are named "firewall."

### 2.1. Exact Import Types

```java
// Servlet:
import org.springframework.security.web.firewall.HttpFirewall;
import org.springframework.security.web.firewall.StrictHttpFirewall;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.RequestRejectedHandler;

// Reactive:
import org.springframework.security.web.server.firewall.ServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;
```

An IDE may auto-import a similarly named class; always check the **package** before assuming Spring Security uses the Bean.

### 2.2. Versions Are Not Completely Symmetric

Spring Security 6.5.x branch Javadoc notes `StrictServerWebExchangeFirewall` has milestone **Since 6.4** on the primary class. Servlet's `StrictHttpFirewall` has a longer history (`Since 4.2.4` in 6.4 branch Javadoc). Some APIs/maintenance branches contain backports; therefore, check **the exact resolved dependency version**, rather than inferring from the Spring Boot version or class name similarity.

| Case | Action to Take |
| --- | --- |
| Servlet project on 5.x/6.0–6.3 | Check `StrictHttpFirewall` for that exact version; do not copy Reactive 6.5 guides |
| Reactive 6.4+ project | Check `ServerWebExchangeFirewall` and setter signatures in the jar |
| Project upgrading to 7.x | Check `HttpMethod`, API deprecations, `SecurityFilterChain` DSL, and integration tests |
| Boot has both Web MVC and WebFlux starters | Verify **actual application type**; do not guess from dependencies |
| Import fails yet code "looks alike" | Check `spring-security-web`, `spring-security-config`, and correct stack |

## 3. Two Execution Flows: Same Goal, Different Contracts

### 3.1. Servlet Flow

```mermaid
flowchart TD
  A["HTTP request via Servlet container"] --> B["DelegatingFilterProxy / FilterChainProxy"]
  B --> C["HttpFirewall.getFirewalledRequest(request)"]
  C --> D{"Request valid?"}
  D -- "No: RequestRejectedException" --> E["RequestRejectedHandler"]
  E --> F["Response, typically 400"]
  D -- "Yes" --> G["FirewalledRequest + FirewalledResponse"]
  G --> H["Select SecurityFilterChain"]
  H --> I["Security servlet Filters"]
  I --> J["DispatcherServlet / Controller"]
  J --> K["Complete, reset wrapper path when applicable"]
```

`HttpFirewall` has two main methods:

```java
FirewalledRequest getFirewalledRequest(
    HttpServletRequest request)
    throws RequestRejectedException;

HttpServletResponse getFirewalledResponse(
    HttpServletResponse response);
```

`FilterChainProxy` uses the inspected/wrapped request to select a security chain. With the default implementation, values related to `servletPath`/`pathInfo` can be temporarily adjusted for consistent matching and restored via `FirewalledRequest.reset()` after the filter chain completes. This is a **Servlet characteristic** that should not be copied verbatim into Reactive APIs.

### 3.2. Reactive Flow

```mermaid
flowchart TD
  A["HTTP request via Reactive HTTP server"] --> B["WebFilterChainProxy"]
  B --> C["ServerWebExchangeFirewall.getFirewalledExchange(exchange)"]
  C --> D{"Mono emits exchange or error?"}
  D -- "ServerExchangeRejectedException" --> E["ServerExchangeRejectedHandler"]
  E --> F["Mono<Void> response, typically 400"]
  D -- "Valid ServerWebExchange" --> G["Select SecurityWebFilterChain"]
  G --> H["Reactive WebFilters"]
  H --> I["DispatcherHandler / Functional Handler"]
  I --> J["Service, method security, tenant-scoped data"]
```

`ServerWebExchangeFirewall` has the method:

```java
Mono<ServerWebExchange> getFirewalledExchange(
    ServerWebExchange exchange);
```

For a rejected request, the publisher emits `ServerExchangeRejectedException`. `WebFilterChainProxy` handles this error type with `ServerExchangeRejectedHandler`. There is no Servlet-style `getFirewalledRequest()/getFirewalledResponse()` pair returning request/response directly.

### 3.3. Differences Affecting Extension Authoring

| Question | Servlet | Reactive |
| --- | --- | --- |
| What request is being checked? | `HttpServletRequest` | `ServerWebExchange` |
| How is a valid value returned? | Synchronous `FirewalledRequest` | `Mono<ServerWebExchange>` |
| How is rejection signaled? | `throw RequestRejectedException` | `Mono.error(ServerExchangeRejectedException)` |
| Rejection handler | `void handle(request, response, exception)` | `Mono<Void> handle(exchange, exception)` |
| Is response wrapped at firewall? | Interface has `getFirewalledResponse` | Exchange contains both request and response |
| Path reset after security matching? | `FirewalledRequest.reset()` in proxy flow | No directly equivalent reset API |
| Async management | Servlet container/async requests if used | Reactor publishers and event loop |

**Do not treat "Reactive = wrapping a Servlet filter in Mono" as a valid migration.** Implement against `ServerWebExchange`, never block the event loop, and never call `subscribe()` manually.

## 4. HTTP Method Options: Parameter Type Differences Are the Top Pitfall

Both strict implementations allow by default:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

Both also offer `setUnsafeAllowAnyHttpMethod(true)`, which is a dangerous option: it disables HTTP method validation and can expose HTTP Verb Tampering and Cross-Site Tracing risks. Never use it simply to accommodate a legacy client.

### 4.1. Servlet: `Collection<String>`

`StrictHttpFirewall` Javadoc declares:

```java
void setAllowedHttpMethods(Collection<String> allowedHttpMethods);
```

Example Servlet Bean restricting to GET, HEAD, POST, and OPTIONS:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.HttpFirewall;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ServletFirewallConfiguration {

    @Bean
    HttpFirewall httpFirewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHttpMethods(
            List.of("GET", "HEAD", "POST", "OPTIONS"));
        return firewall;
    }
}
```

Method names are **case-sensitive strings** per the contract. Do not pass `"get"` assuming it equates to `"GET"`.

### 4.2. Reactive: `Collection<HttpMethod>`

`StrictServerWebExchangeFirewall` Javadoc on the 6.5.x/7.x branch declares:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods);
```

Equivalent example in WebFlux:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveFirewallConfiguration {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS
        ));
        return firewall;
    }
}
```

The difference is not the setter name, but the **Collection element type**: Servlet uses `String`, while Reactive uses `org.springframework.http.HttpMethod` in the versions noted above.

### 4.3. Method Conversion Table

| Requirement | Servlet | Reactive |
| --- | --- | --- |
| GET and POST only | `List.of("GET", "POST")` | `List.of(HttpMethod.GET, HttpMethod.POST)` |
| With CORS preflight | Add `"OPTIONS"` | Add `HttpMethod.OPTIONS` |
| With HEAD for metadata | Add `"HEAD"` | Add `HttpMethod.HEAD` |
| Extension `PROPFIND` | Add `"PROPFIND"` | Add `HttpMethod.valueOf("PROPFIND")` |
| Block TRACE | Omit `"TRACE"` from allowlist | Omit `HttpMethod.TRACE` from allowlist |
| Allow all methods | `setUnsafeAllowAnyHttpMethod(true)`, **avoid** | `setUnsafeAllowAnyHttpMethod(true)`, **avoid** |

**Note:** Some examples in the Reactive reference still display `List<String>`. Check **your jar's Javadoc** at compile time; never pass strings where the current API expects `Collection<HttpMethod>`.

### 4.4. Blocking Methods Is Not Authorization

If the firewall permits `DELETE`, that does not mean the user may delete. After the firewall, you still need `authorizeHttpRequests`/`authorizeExchange` or method security, plus service-level owner/tenant checks.

If the firewall **disallows** `PUT`, a valid `@PutMapping` controller will still never be called. Conversely, if a method is allowed through yet the controller does not support it, WebFlux/Spring MVC may return **405**, not a firewall rejection.

## 5. URL Options: Similar Setters Do Not Mean Identical Runtime Behavior

Both strict classes provide controls for URL normalization, separators, encoded symbols, and control characters. The setter names below are **commonly corresponding pairs** in 6.5.x/7.x Javadoc:

| URL Rule | Servlet `StrictHttpFirewall` | Reactive `StrictServerWebExchangeFirewall` | Recommendation |
| --- | --- | --- | --- |
| Semicolon/matrix variables | `setAllowSemicolon(boolean)` | `setAllowSemicolon(boolean)` | Default false; relax only after matcher/router tests |
| Encoded slash `%2F` | `setAllowUrlEncodedSlash(boolean)` | `setAllowUrlEncodedSlash(boolean)` | Keep false; prefer opaque IDs |
| Encoded double slash `%2F%2F` | `setAllowUrlEncodedDoubleSlash(boolean)` | `setAllowUrlEncodedDoubleSlash(boolean)` | Keep false |
| Encoded period `%2E` | `setAllowUrlEncodedPeriod(boolean)` | `setAllowUrlEncodedPeriod(boolean)` | Keep false; traversal risk |
| Encoded percent `%25` | `setAllowUrlEncodedPercent(boolean)` | `setAllowUrlEncodedPercent(boolean)` | Keep false; double decoding |
| Backslash or `%5C` | `setAllowBackSlash(boolean)` | `setAllowBackSlash(boolean)` | Keep false |
| Null/`%00` | `setAllowNull(boolean)` | `setAllowNull(boolean)` | Keep false |
| Encoded CR `%0D` | `setAllowUrlEncodedCarriageReturn(boolean)` | `setAllowUrlEncodedCarriageReturn(boolean)` | Keep false |
| Encoded LF `%0A` | `setAllowUrlEncodedLineFeed(boolean)` | `setAllowUrlEncodedLineFeed(boolean)` | Keep false |
| Encoded line separator | `setAllowUrlEncodedLineSeparator(boolean)` | `setAllowUrlEncodedLineSeparator(boolean)` | Keep false |
| Encoded paragraph separator | `setAllowUrlEncodedParagraphSeparator(boolean)` | `setAllowUrlEncodedParagraphSeparator(boolean)` | Keep false |
| URL normalization | Strict validation | Strict validation | No safe switch to disable completely |
| Non-printable URL chars | Strict validation | Strict validation | Do not relax by removing firewall |

This table shows **comparison guidance**; if a setter has a different name or is absent in your actual version, verify the matching Javadoc rather than inventing methods.

### 5.1. The Biggest Difference Lies in the Path Before the Firewall

Servlet:

```text
Client → CDN/proxy → Tomcat/Jetty Servlet parsing
       → HttpServletRequest (servletPath, pathInfo, requestURI)
       → StrictHttpFirewall → FilterChainProxy → DispatcherServlet
```

Reactive:

```text
Client → CDN/proxy → Reactor Netty HTTP parsing
       → ServerHttpRequest / RequestPath / ServerWebExchange
       → StrictServerWebExchangeFirewall → WebFilterChainProxy
       → DispatcherHandler / Functional Handler
```

Both can be **pre-normalized or rejected earlier by an HTTP server or proxy**, yet their path abstractions differ. Do not expect a Servlet test mocking `getServletPath()` to cover how WebFlux `RequestPath.pathWithinApplication()` splits segments.

### 5.2. The Semicolon Case

URLs:

```text
/secure;mode=public/profile
/admin;role=user/users
/catalog;color=red/products
```

Semicolons may be interpreted by parsers/matchers/handlers as path parameters. Both strict firewalls reject them by default. When relaxing:

```java
// Servlet:
StrictHttpFirewall servlet = new StrictHttpFirewall();
servlet.setAllowSemicolon(true);

// Reactive:
StrictServerWebExchangeFirewall reactive =
    new StrictServerWebExchangeFirewall();
reactive.setAllowSemicolon(true);
```

**Similar configuration does not prove equivalent matching outcomes.** `servletPath`/`pathInfo`, WebFlux `RequestPath`, reverse proxies, and framework routers may handle them differently. Run negative tests for **public/private/admin boundaries**, not just a single valid matrix URL returning 200.

### 5.3. The Encoded Slash Case

An object key containing slashes leads clients to send:

```text
GET /files/team%2Ffinance%2Freport
```

If `setAllowUrlEncodedSlash(true)` was opened in one stack, do not automatically open it in the other stack solely to keep an old API. Prove that decoder, matcher, handler, and service remain consistent. A usually more durable solution is:

```text
GET /files/9be67517-32d3-4801-ab5d-8298d620c742
```

Then the service maps the opaque ID to a storage key and checks ownership. Never concatenate client-supplied raw paths directly onto filesystem paths.

### 5.4. Encoded Percent and Double Decoding

`%25` can yield `%` after one decode pass; a second pass can turn `%252F` into `%2F` and then a slash. Some proxies decode more than once. Both Servlet and WebFlux must avoid situations where **the security matcher sees URL A while the handler accesses resource B**.

Do not "fix" this by decoding URLs twice yourself inside a filter and using that result for authorization; that handling may differ from the real router.

## 6. Header/Parameter and Host Predicates: Identical Signatures, Different Input Sources

APIs provided by both strict classes:

```java
setAllowedHeaderNames(Predicate<String>)
setAllowedHeaderValues(Predicate<String>)
setAllowedParameterNames(Predicate<String>)
setAllowedParameterValues(Predicate<String>)
setAllowedHostnames(Predicate<String>)
```

However:

- Servlet receives values supplied by the Servlet container via `HttpServletRequest`.
- Reactive receives values supplied by the Reactive HTTP adapter/WebFlux via `ServerWebExchange`.
- Different HTTP servers may normalize/merge/filter headers before the firewall evaluates them.
- A predicate receiving only a **String** does not inherently know which header or route it belongs to.
- `setAllowedHeaderValues(Predicate<String>)` **does not automatically prevent all duplicate header names**.
- Parameter values may **all be allowed by default** by their predicate, yet handlers/services must still validate them.

### 6.1. Default Table to Remember

| Data | Servlet Strict | Reactive Strict | Additional Responsibility |
| --- | --- | --- | --- |
| Header names | Rejects ISO controls/undefined code points | Same | HTTP parser/field syntax |
| Header values | Rejects ISO controls/undefined code points | Same | Credential ambiguity, field-specific validation |
| Parameter names | Rejects ISO controls/undefined code points | Same | Query/form parser |
| Parameter values | Default predicate allows all values | Default predicate allows all values | Typed validation, max length, business constraints |
| Hostnames | Default predicate allows all hosts | Default predicate allows all hosts | Trusted proxy policy, host routing, tenant validation |

**Never assume parameter values are domain-validated by the firewall.** Query `?limit=abc` may be accepted by the firewall yet must be rejected by validation if the API requires an integer.

### 6.2. Retaining the Baseline When Tightening

Servlet:

```java
import org.springframework.security.web.firewall.StrictHttpFirewall;

var firewall = new StrictHttpFirewall();
var baseline = StrictHttpFirewall.ALLOWED_HEADER_VALUES;
firewall.setAllowedHeaderValues(value ->
    value != null
    && baseline.test(value)
    && value.length() <= 8192);
```

Reactive:

```java
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

var firewall = new StrictServerWebExchangeFirewall();
var baseline = StrictServerWebExchangeFirewall.ALLOWED_HEADER_VALUES;
firewall.setAllowedHeaderValues(value ->
    value != null
    && baseline.test(value)
    && value.length() <= 8192);
```

These are **illustrative snippets, not two Beans declared together in one app**. They add a length limit, yet `length()` counts UTF-16 code units, not HTTP header bytes. Account for legitimately long JWTs/cookies/trace headers and HTTP parser/gateway limits. Legacy encoding cases require targeted handling; never use `value -> true` to disable validation wholesale.

### 6.3. Duplicate Authorization and Query Values

Example:

```http
GET /api/reports?tenant=red&tenant=blue HTTP/1.1
Authorization: Bearer token-A
authorization: Bearer token-B
```

HTTP header names are **case-insensitive**, while field value counts and proxy merging depend on field semantics. A bearer-only app should normally **reject ambiguous credentials**, not arbitrarily pick first/last. Query `tenant`, if scalar, must require **exactly one value**; `tag` may support multiple values per API contract.

These requirements belong to context-aware **request validation/authentication/tenant authorization**, not guaranteed solely by `setAllowedHeaderNames` or `setAllowedParameterValues`.

### 6.4. HTTP Framing Is an Earlier Responsibility Than Either Firewall

`Content-Length` and `Transfer-Encoding` govern HTTP/1.1 message framing. If the proxy and backend parse them differently, request smuggling can occur. Both Servlet filters and WebFlux WebFilters typically receive requests **already parsed by the HTTP parser**; a predicate over header strings does not replace proxy/Netty/Tomcat configuration per RFC 9112.

## 7. Encoded/Decoded URL Blocklists and Extension APIs

Both strict implementations expose APIs related to encoded/decoded URL blocklists. Example method names in the respective documentation branches:

```java
getEncodedUrlBlocklist()
getDecodedUrlBlocklist()
```

Do not manually delete entries from blocklists to accept legacy URLs without understanding the full parsing path. Even a dedicated setter like `setAllowSemicolon(true)` requires a threat model; mutating blocklists directly creates fragile dependencies on internal representations.

### 7.1. Differences Not to Overlook

- Servlet `HttpFirewall` has `getFirewalledRequest(...)` and `getFirewalledResponse(...)`; `FirewalledRequest` is a request wrapper with `reset()` tied to path matching.
- Reactive `ServerWebExchangeFirewall` centers on `getFirewalledExchange(...)` as a Reactor publisher; there is no Servlet-like request/response pair.
- Default blocklists can be adjusted across versions; **do not compare entry counts** and conclude absolute equivalence.
- A test path blocked by Tomcat yet reaching Netty does not prove the Reactive firewall is less secure; check **which rule/layer rejects** and whether route authorization holds.

### 7.2. When a URL Exception Is Genuinely Needed

Prioritize in order:

1. Fix the API/URI design (opaque identifiers, validated query parameters).
2. Fix client/proxy normalization for consistency.
3. Only when genuinely needed, relax **one setter** with documented risk and tests.
4. Maintain route/service authorization; never trust a URL simply because "the firewall let it through."
5. Run regressions through **origin and reverse proxy**, not just mock tests.
6. Set a review date and rollback plan if the exception is temporary.

## 8. Handling Rejected Requests: Two Completely Different Handler Types

### 8.1. Servlet

`RequestRejectedHandler`:

```java
void handle(
    HttpServletRequest request,
    HttpServletResponse response,
    RequestRejectedException exception
) throws IOException, ServletException;
```

A status-returning implementation:

```java
new HttpStatusRequestRejectedHandler();    // HTTP 400
new HttpStatusRequestRejectedHandler(404); // HTTP 404
```

`FilterChainProxy` has `setRequestRejectedHandler(RequestRejectedHandler)`. The default handler typically returns **HTTP 400** in modern integrations; if using custom versions/configs, verify.

### 8.2. Reactive

`ServerExchangeRejectedHandler`:

```java
Mono<Void> handle(
    ServerWebExchange exchange,
    ServerExchangeRejectedException exception
);
```

Status implementation:

```java
new HttpStatusExchangeRejectedHandler(); // HTTP 400
new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND); // HTTP 404
```

`WebFilterChainProxy` has `setExchangeRejectedHandler(ServerExchangeRejectedHandler)`. Handlers must not call `subscribe()` manually; Spring/WebFlux manages the publisher.

### 8.3. Quick Conversion Table

| Task | Servlet | Reactive |
| --- | --- | --- |
| Rejection exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Handler interface | `RequestRejectedHandler` | `ServerExchangeRejectedHandler` |
| Return status 404 | `new HttpStatusRequestRejectedHandler(404)` | `new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND)` |
| Handler return type | `void` | `Mono<Void>` |
| Request argument | `HttpServletRequest` | `ServerWebExchange` |
| Response argument | `HttpServletResponse` | Retrieved from `exchange.getResponse()` |
| Proxy setter | `setRequestRejectedHandler(...)` | `setExchangeRejectedHandler(...)` |
| Can parser/proxy reject earlier? | Yes | Yes |

**Do not bring MVC `@ControllerAdvice` or `@ExceptionHandler` as a replacement for the firewall rejection handler:** the firewall typically rejects before any controller is selected. Similarly in Reactive, global WebFlux exception handling does not automatically receive exceptions already handled by `WebFilterChainProxy`.

## 9. Servlet Configuration Bean: Complete Isolated Example

Firewall and route authorization configuration:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.firewall.HttpFirewall;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
@EnableWebSecurity
class ServletApiSecurityConfiguration {

    @Bean
    HttpFirewall httpFirewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHttpMethods(
            List.of("GET", "HEAD", "POST", "OPTIONS"));
        return firewall;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/ping")
                    .permitAll()
                .requestMatchers("/api/**")
                    .authenticated()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyRequest().denyAll())
            .build();
    }
}
```

This is an **illustrative configuration** for modern Spring Security Servlet, not a full production policy. Add authentication mechanisms (session, bearer token, etc.), CORS, CSRF, security headers, method security, and business authorization per application.

### 9.1. Meaning When Requests Arrive

- `GET /public/ping` can reach the public handler.
- `PUT /api/documents/42` is blocked by the firewall because `PUT` is absent from the custom allowlist.
- `POST /api/documents` passes the firewall method check, yet must still go through CSRF/authn/authz.
- `OPTIONS` is allowed by method; browsers still need proper CORS policy.
- `/admin/**` requires role ADMIN; that is authorization, **not a firewall setter**.

An `HttpFirewall` Bean is used by Spring Security Servlet when properly picked up by auto-configuration. If you manually construct `FilterChainProxy`, wire the exact instance; avoid adding a duplicate proxy.

## 10. Reactive Configuration Bean: Equivalent Version

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurityConfiguration {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS
        ));
        return firewall;
    }

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/public/ping")
                    .permitAll()
                .pathMatchers("/api/**")
                    .authenticated()
                .pathMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyExchange().denyAll())
            .build();
    }
}
```

The lesson here is not mechanically replacing every `requestMatchers` with `pathMatchers`, but understanding the framework:

- Servlet: `HttpSecurity`, `SecurityFilterChain`, `FilterChainProxy`, Servlet filters.
- Reactive: `ServerHttpSecurity`, `SecurityWebFilterChain`, `WebFilterChainProxy`, reactive WebFilters.
- Firewall Bean: **different class and different method element type**.
- Authentication/tokens/sessions: must be reconfigured for the stack.
- `anyRequest().denyAll()` and `anyExchange().denyAll()` preserve the **default-deny concept** via different DSLs.

### 10.1. Do Not Place Both Configurations in the Same Context as a "Fallback"

If the application genuinely runs WebFlux Security, a `StrictHttpFirewall` Bean does not replace a `StrictServerWebExchangeFirewall` Bean. If the application runs Servlet, the Reactive Bean may never participate in the filter chain. Determine the runtime explicitly rather than declaring both merely because a module carries dependencies for both MVC and WebFlux.

Spring Boot with both `spring-boot-starter-web` and `spring-boot-starter-webflux` may auto-detect **Servlet** as the primary web application. Always check the application type, beans/proxy, and run real tests.

## 11. Rejected Handler Beans: Two Behaviorally Equivalent Configurations

### 11.1. Servlet — Returning 404 for Firewall-Rejected Requests

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedHandler;

@Configuration
class ServletRejectionConfiguration {

    @Bean
    RequestRejectedHandler requestRejectedHandler() {
        return new HttpStatusRequestRejectedHandler(404);
    }
}
```

### 11.2. Reactive — Returning 404 for Firewall-Rejected Requests

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class ReactiveRejectionConfiguration {

    @Bean
    ServerExchangeRejectedHandler serverExchangeRejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);
    }
}
```

The two Beans in these examples serve **two different applications/stacks**. Do not copy one side's class to the other. If there is no reason to change the status, leave the default **400** handler; no custom Bean is needed.

### 11.3. When the API Requires Error JSON

In both stacks, error bodies should be **fixed and never reflect raw URIs, headers, or exception messages**. If using JSON/Problem Details, set the exact `Content-Type`, add `Cache-Control: no-store` where appropriate, and consider `X-Content-Type-Options: nosniff` on responses produced before the security chain.

Implementation differences:

- Servlet can call `response.setStatus(...)`/`response.getWriter()` per the Servlet lifecycle; handle encoding and committed responses.
- Reactive needs `exchange.getResponse().writeWith(Publisher<DataBuffer>)` or `setComplete()` returning `Mono<Void>`, without blocking I/O or `subscribe()`.
- `HEAD` sends no response body; test if the custom handler writes a body.
- A response rejected early by the firewall may **bypass the selected security chain**, so response security headers added by the chain cannot be assumed present. Verify the final response through the proxy/TLS terminator.

## 12. Multiple Security Chains: A Similarity Very Easy to Overlook

Both Servlet `FilterChainProxy` and Reactive `WebFilterChainProxy` select **the first matching security chain**. The firewall typically checks the request before chain selection. When **no chain matches**, the request may delegate to the original chain **without passing through the security filters of any selected chain**.

Example architecture with:

```text
Chain #1: /api/**       (JWT/bearer)
Chain #2: /admin/**     (role ADMIN)
Chain #3: remainder     (public allowlist + denyAll)
```

If Chain #3 is missing, an HTTP-valid URL outside the first two regions may go unprotected. **The firewall does not automatically turn unmatched URLs into 403.**

### 12.1. How Each DSL Configures It

Servlet:

```java
// Inside the selected SecurityFilterChain:
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll());
```

Reactive:

```java
// Inside the selected SecurityWebFilterChain:
http.authorizeExchange(auth -> auth
    .pathMatchers("/public/**").permitAll()
    .pathMatchers("/api/**").authenticated()
    .anyExchange().denyAll());
```

These are **configuration snippets**, not standalone Beans to paste unmodified. Specifically, `anyRequest().denyAll()` inside a chain applies only when that chain's **`securityMatcher`** matches; if no chain matches, the rule never runs. The same principle applies to `anyExchange()`.

### 12.2. Object-Level Protection Remains Mandatory

The same standard path `GET /api/documents/42` passes the firewall in both stacks, yet Alice and Bob must still be separated by owner/tenant authorization. Place checks in services/methods/repositories using the real principal, never trusting client-chosen user IDs or tenants in queries/headers.

## 13. CORS, CSRF, Session, and Security Response Headers: Same Policies, Different Integrations

| Requirement | Servlet | Reactive | What Stays the Same |
| --- | --- | --- | --- |
| CORS | Servlet CORS integration, `HttpSecurity.cors(...)` | Reactive CORS integration, `ServerHttpSecurity.cors(...)` | OPTIONS must pass method firewall if using preflight |
| CSRF | `CsrfFilter` and Servlet CSRF support | `CsrfWebFilter` and Reactive CSRF support | State-changing requests using cookies/sessions need CSRF evaluation |
| Session | `HttpSession`, Servlet security context | `WebSession`/Reactive `SecurityContext` | Cookie flags, logout, fixation/concurrency per stack capabilities |
| HSTS | HTTP response header chain or edge | HTTP response header chain or edge | Enable only when HTTPS/topology fit |
| CSP/nosniff | Servlet headers config | Reactive headers config | Accurate Content-Type, avoid reflection |
| Cache-Control | Servlet response headers | Reactive response headers | `no-store` for private data and logout-sensitive responses |
| CORS error responses | Can be rejected before filters | Can be rejected before selected chain | If browsers must read errors, outer/edge policy is required |
| Method-specific authorization | URL rules and method security | Exchange rules and Reactive method security | Never treat the firewall method allowlist as granting permissions |

Do not migrate a feature to WebFlux and automatically disable CSRF claiming "the API is now Reactive." That decision depends on **credential transport**, browser threat model, and state mutation, not the stack.

## 14. Testing Servlet at the Firewall Level

This test checks the real `StrictHttpFirewall` class independently of a servlet container/`MockMvc`:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

class ServletFirewallTest {

    private StrictHttpFirewall restrictedFirewall() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHttpMethods(
            List.of("GET", "HEAD", "POST", "OPTIONS"));
        return firewall;
    }

    @Test
    void getIsAccepted() {
        var request = new MockHttpServletRequest(
            "GET", "/public/ping");

        assertDoesNotThrow(() ->
            restrictedFirewall().getFirewalledRequest(request));
    }

    @Test
    void putIsRejectedByCustomMethodPolicy() {
        var request = new MockHttpServletRequest(
            "PUT", "/public/ping");

        assertThrows(RequestRejectedException.class, () ->
            restrictedFirewall().getFirewalledRequest(request));
    }

    @Test
    void traceIsRejected() {
        var request = new MockHttpServletRequest(
            "TRACE", "/public/ping");

        assertThrows(RequestRejectedException.class, () ->
            restrictedFirewall().getFirewalledRequest(request));
    }
}
```

When testing semicolon paths/encoded URIs, ensure `MockHttpServletRequest` preserves exact values such as `requestURI` and `servletPath`/`pathInfo` per the test fixture; a mock HTTP servlet request may not fully reproduce container parsing.

## 15. Testing Reactive at the Firewall Level with StepVerifier

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class ReactiveFirewallTest {

    private StrictServerWebExchangeFirewall restrictedFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET, HttpMethod.HEAD,
            HttpMethod.POST, HttpMethod.OPTIONS));
        return firewall;
    }

    @Test
    void getIsAccepted() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        StepVerifier.create(
            restrictedFirewall().getFirewalledExchange(exchange))
            .assertNext(accepted ->
                assertEquals(HttpMethod.GET,
                    accepted.getRequest().getMethod()))
            .verifyComplete();
    }

    @Test
    void putIsRejectedByCustomMethodPolicy() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.PUT, "/public/ping")
                .build());

        StepVerifier.create(
            restrictedFirewall().getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void traceIsRejected() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        StepVerifier.create(
            restrictedFirewall().getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

**Test differences go beyond class names:**

- Servlet uses `assertThrows` when `getFirewalledRequest(...)` throws synchronously.
- Reactive uses `StepVerifier` to verify the **`onError` terminal signal** of the `Mono`.
- Never call `getFirewalledExchange(...)` inside a synchronous `try/catch` thinking all errors were caught: errors may emit only upon subscription.

### 15.1. Which Mocks Can Strip Raw Paths?

A URI builder, mock Servlet request, `MockServerHttpRequest`, or HTTP client may normalize `..`/`//` or percent-encoding before the firewall sees it. For raw path ambiguity, **testing through the real HTTP server/proxy** matters more than forcing mocks to construct invalid inputs. Never draw universal conclusions from a mock test if the raw representation was altered.

## 16. MockMvc and WebTestClient: Two Different Integration Tools

### 16.1. Servlet — MockMvc Test

Assuming the application defines an `HttpFirewall` Bean restricting to GET/HEAD/POST/OPTIONS per section 9:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletFirewallIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void publicGetWorks() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk());
    }

    @Test
    void putIsRejectedByCustomFirewall() throws Exception {
        mvc.perform(put("/public/ping"))
            .andExpect(status().isBadRequest());
    }
}
```

**Conditions:** `/public/ping` has a controller returning 200, Spring Security filters are applied to `MockMvc`, the firewall Bean is actually selected, and the rejected handler returns 400. If a test uses `standaloneSetup` omitting `FilterChainProxy`, it does not verify the firewall. If a custom 404 rejection handler is used, update assertions accordingly.

### 16.2. Reactive — WebTestClient Test

Assuming a `StrictServerWebExchangeFirewall` Bean restricting methods per section 10:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveFirewallIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    void publicGetWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void putIsRejectedByCustomFirewall() {
        client.put().uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

**Conditions:** `WebTestClient` runs through the application context's Reactive Security WebFilters; the custom Bean is picked up; default handler returns 400. If using standalone `bindToController` or `bindToRouterFunction` without applying security, the test can bypass the firewall. If the test client connects through a real proxy, 400 could also come from the parser/edge.

### 16.3. Creating a Shared Endpoint for Both Tests

Both MVC and WebFlux support a controller like:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PublicPingController {

    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }
}
```

This is a simple demo endpoint; `@RestController` is supported by both Spring MVC and Spring WebFlux, though filter chains and HTTP runtimes still differ. For complex Reactive controllers, the return type can be `Mono<String>`; the tests above only need to confirm HTTP 200.

## 17. Testing Rejection Responses at the Proxy Handler Level

A test asserting only that the firewall throws an exception is insufficient to know **the final HTTP status**.

### 17.1. Servlet: RequestRejectedHandler

`HttpStatusRequestRejectedHandler` can be unit-tested with mock request/response:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.RequestRejectedException;

class ServletRejectHandlerTest {

    @Test
    void handlerUsesConfigured404() throws Exception {
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        new HttpStatusRequestRejectedHandler(404).handle(
            request, response,
            new RequestRejectedException("synthetic-test-rejection"));

        assertEquals(404, response.getStatus());
    }
}
```

### 17.2. Reactive: ServerExchangeRejectedHandler

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.test.StepVerifier;

class ReactiveRejectHandlerTest {

    @Test
    void handlerUsesConfigured404() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        var handler =
            new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);

        StepVerifier.create(handler.handle(
            exchange,
            new ServerExchangeRejectedException(
                "synthetic-test-rejection")))
            .verifyComplete();

        assertEquals(HttpStatus.NOT_FOUND,
            exchange.getResponse().getStatusCode());
    }
}
```

Both tests above verify only **the handler directly**. To verify auto-wiring, test `FilterChainProxy`/`WebFilterChainProxy` or run an ApplicationContext integration test with a request actually rejected by the firewall.

### 17.3. Do Not Confuse Error Types with HTTP Statuses

| HTTP Result | Possible Origin | Do Not Conclude |
| --- | --- | --- |
| `400` | Servlet/Reactive firewall, parser, validation, or gateway | "Definitely blocked by firewall" |
| `401` | Authentication entry point | "Firewall did not run" |
| `403` | Authorization or CSRF | "Method disallowed by firewall" |
| `404` | No router match or custom rejected handler | "Definitely no controller exists" |
| `405` | Handler does not support method | "Firewall rejected the method" |
| `415` | `Content-Type`/HTTP message reader | "Firewall rejected JSON/XML" |
| `502`/`503` | Gateway/upstream | "Spring firewall returned error" |

Any conclusion about the rejecting layer must be cross-checked against exceptions, handler invocations, gateway/HTTP server logs, and integration tests.

## 18. Testing Raw URLs Through Each Stack's Proxy and HTTP Server

In an authorized environment, run the same requests against the two corresponding staging services:

```bash
curl -i --path-as-is \
  'http://localhost:8080/api/../admin/users'

curl -i --path-as-is \
  'http://localhost:8080/api//private/me'

curl -i --path-as-is \
  'http://localhost:8080/api;foo=1/private/me'

curl -i --path-as-is \
  'http://localhost:8080/api%2Fprivate/me'

curl -i --path-as-is \
  'http://localhost:8080/api%252Fprivate/me'

curl -i -X TRACE \
  'http://localhost:8080/public/ping'
```

`--path-as-is` prevents curl from removing `..`, yet **does not force** Tomcat/Netty/proxy to keep the request-target intact. When using TLS, keep certificate verification enabled. Never send raw HTTP request-smuggling payloads to unauthorized shared systems.

### 18.1. Meaningful Comparison Matrix

| Observation Point | Servlet | Reactive |
| --- | --- | --- |
| Raw path sent by client | Identical if using same tool | Identical |
| Proxy/gateway rewrite | Possible | Possible |
| Origin HTTP parser | Servlet container | Reactor Netty / Reactive adapter |
| Path seen by app | `requestURI`, `servletPath`/`pathInfo` | `URI.rawPath`, `RequestPath` |
| Firewall class executed? | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Rejection type | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Security chain match | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Router | `DispatcherServlet` | `DispatcherHandler` |
| Final outcome | Per policy/handler/proxy | Per policy/handler/proxy |

**Do not demand "identical status codes" for every malformed request** if the two HTTP servers reject at different layers. The vital invariant is preventing URL-based authz or resource-level authorization bypasses while keeping legitimate clients working.

### 18.2. Proxies Can Alter URLs Before Either Firewall

If a gateway receives `/api/../admin` and forwards `/admin`, the firewall sees only the transformed path; it cannot know the client originally sent `..`. The crucial next check is ensuring `/admin` still requires role ADMIN and never matches a public chain.

If one stack returns 400 and the other returns 403 for the same request, inspect **where rejection occurred** rather than immediately relaxing defaults on the stack returning 400.

## 19. Common Migration Pitfalls

### 19.1. Bringing a Servlet Bean to WebFlux

**Wrong:**

```java
@Bean
StrictHttpFirewall firewall() {
    return new StrictHttpFirewall();
}
```

If the app is Reactive, this is not a `ServerWebExchangeFirewall`; Reactive infrastructure will not use that Bean automatically. Fix with a proper `StrictServerWebExchangeFirewall` Bean and test integration.

### 19.2. Using `List<String>` for a Reactive Method Allowlist

**Wrong in the 6.5.x/7.x Reactive API:**

```java
reactiveFirewall.setAllowedHttpMethods(
    List.of("GET", "POST"));
```

**Right:**

```java
reactiveFirewall.setAllowedHttpMethods(
    List.of(HttpMethod.GET, HttpMethod.POST));
```

Conversely, Servlet's `StrictHttpFirewall` still takes `Collection<String>` per its corresponding Javadoc.

### 19.3. Copying Status Handlers with Different Parameter Types

Servlet:

```java
new HttpStatusRequestRejectedHandler(404);
```

Reactive:

```java
new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);
```

Do not swap `RequestRejectedException` for `ServerExchangeRejectedException` inside the same `RequestRejectedHandler`; the handler interfaces differ.

### 19.4. Dropping `OPTIONS` from the Allowlist

Both stacks may require `OPTIONS` for browser CORS preflights. Restricting methods to GET/POST can cause the firewall to block preflight early. However, **allowing `OPTIONS` through the firewall does not generate CORS responses by itself**; allowed origins/methods/headers and credential policies are still needed.

### 19.5. Failing to Cover All Security Chains

An app has a `/api/**` chain, leaving `/admin/**` outside every chain. The firewall may accept normal URLs and the proxy delegates onward to the handler. Catch-all/default-deny coverage is mandatory; never assume the strict firewall acts as global authorization.

### 19.6. Switching HTTP Parsers Without Updating Tests

A Servlet container may reject encoded slashes early, whereas a Reactive adapter passes them to the firewall (or vice versa). If integration tests use only mocks, production differences can go unnoticed. Add E2E tests through **real servers and reverse proxies**.

### 19.7. Mishandling Data Caching/Sessions After Migrating Stacks

In user-authenticated apps, logout requires proper invalidation/session protection and `Cache-Control: no-store` on sensitive responses. The firewall blocking abnormal request paths does not mean browsers/edge caches lack stale copies. Security headers, HSTS, CSP, `nosniff`, and cache policies need dedicated regression checks.

## 20. Configuration-by-Configuration Migration Checklist

| Check Item | Old Servlet | New Reactive | How to Prove |
| --- | --- | --- | --- |
| Actual runtime | MVC/Servlet | WebFlux | ApplicationContext + HTTP server |
| Strict firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` | Correct Bean type, used by proxy |
| HTTP methods | `Collection<String>` | `Collection<HttpMethod>` | Compiles + negative tests |
| Semicolons | `setAllowSemicolon` | `setAllowSemicolon` | Matrix/public/private tests |
| Encoded slash/percent | Corresponding setters | Corresponding setters | Raw URLs through gateway |
| Header/parameter predicates | `Predicate<String>` | `Predicate<String>` | Unit & integration |
| Hostnames | Predicate on Servlet Host | Predicate on Reactive request Host | Proxy Forwarded headers test |
| URL blocklists | Encoded/decoded blocklists | Encoded/decoded blocklists | No relaxation without threat model |
| Rejection exception | `RequestRejectedException` | `ServerExchangeRejectedException` | Unit class test |
| Rejection handler | `RequestRejectedHandler` | `ServerExchangeRejectedHandler` | Status tests and proxy wiring |
| Default status | Typically 400 | Typically 400 | Direct status test |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` | Anonymous/role/tenant tests |
| Chain coverage | `SecurityFilterChain` | `SecurityWebFilterChain` | Catch-all/unknown-route tests |
| CSRF/CORS | Servlet configuration | Reactive configuration | Preflight and state-changing tests |
| Browser headers | Security header writers | WebFlux header writers | HTTPS/edge response tests |
| Cache/logout | Servlet session/cache | Reactive session/cache | Browser/CDN/logout tests |
| Testing | `MockMvc` | `WebTestClient` | Includes security integration |
| Network regression | Tomcat/Jetty + proxy | Netty + proxy | E2E comparison |

This is a **migration checklist**, not proof that defaults across the two stacks are **byte-for-byte identical**. Every critical item must be verified against the actual version and infrastructure.

## 21. Pre-Production Regression Matrix

| ID | Request | Security Expectation Across Both Stacks |
| --- | --- | --- |
| M01 | `GET /public/ping` | Public handler succeeds |
| M02 | `PUT /public/ping` with custom allowlist excluding PUT | Firewall rejects if request reaches firewall |
| M03 | `TRACE /public/ping` | Rejected or blocked by parser/edge; never reaches handler |
| M04 | Valid CORS `OPTIONS` | Not mistakenly blocked by firewall method allowlist |
| M05 | `GET /api/me` without token | Denied by authentication |
| M06 | `GET /admin/users` lacking role | Denied by authorization |
| M07 | `GET /api/document/42` wrong tenant | Service returns no data |
| U01 | `/api/../admin` | Does not bypass admin authorization |
| U02 | `/api//private` | Does not select public chain by mistake |
| U03 | `/api;role=user/private` | Rejected by default or safely tested semicolon relaxation |
| U04 | `/api%2Fprivate` | Does not bypass encoded slash |
| U05 | `/api%252Fprivate` | Does not bypass double decoding |
| U06 | Encoded CR/LF/null | Safely rejected by parser/firewall |
| H01 | Header name/value with control chars | Rejected by parser/firewall; no raw payload logged |
| H02 | Two `Authorization` headers | Credential ambiguity protected per policy |
| H03 | Two valid `Accept` headers | List-valued fields not blocked indiscriminately |
| P01 | Query `?limit=abc` | Handler validation errors; not misattributed to firewall |
| P02 | Query `?tenant=a&tenant=b` | Scalar validation per API |
| S01 | Valid request matching no specific chain | Protected by catch-all policy |
| S02 | Cookie POST missing CSRF | Protected by CSRF per architecture |
| S03 | Reading private data after logout | No remaining privilege/session and no cache leak |
| E01 | Request via CDN/proxy | No rewrite bypass; rejecting layer clear |
| E02 | Firewall-rejected response | Proper headers/cache policy; leaks no raw input |
| E03 | Server/framework upgrade | Invariants above remain intact |

Each test must record **the status-producing layer**: edge, HTTP parser, Spring firewall, authentication, authorization, handler, or service. Asserting `status != 200` alone is insufficient to confirm protection.

## 22. Safe Migration Process

1. **Inventory:** Snapshot current `StrictHttpFirewall` config: methods, URL setters, header/parameter predicates, host allowlist, rejection handler.
2. **Verify runtime:** Confirm the target app genuinely runs WebFlux/Reactive Security; check for conflicting starters.
3. **Pin versions:** Record resolved Spring Security, Framework, Boot, and HTTP server versions.
4. **Map types:** Convert `Collection<String>` to `Collection<HttpMethod>`; switch firewall/interface/rejected handler to the right package.
5. **Keep strict defaults:** Do not blindly carry over old exceptions if the new API/proxy no longer needs them.
6. **Migrate URL rules:** If semicolons/encoded slashes exist, compare parser/matcher/router behavior and consider fixing URI design.
7. **Migrate security chains:** Configure `ServerHttpSecurity`, authentication, authorization, CORS, CSRF, sessions/headers, and catch-all deny.
8. **Migrate tests:** Write `StepVerifier` and `WebTestClient` tests equivalent to `MockMvc`; do not just swap imports.
9. **Check service authz:** Preserve owner/tenant/record checks, ensuring reactive pipelines never drop `ReactiveSecurityContextHolder`.
10. **Compare E2E:** Run identical requests through Servlet origin, WebFlux origin, and a production-like gateway.
11. **Observe:** Emit rejection metrics by stack/layer/status without raw URIs/tokens as labels.
12. **Deploy:** Canary and roll back if policies become too permissive or break valid clients.

### 22.1. Things Never to Use as "Shortcuts"

```java
// On both stacks: never use to "solve all 400 errors."
firewall.setUnsafeAllowAnyHttpMethod(true);

// On Reactive:
ServerWebExchangeFirewall.INSECURE_NOOP

// On Servlet: never replace StrictHttpFirewall with a looser
// firewall just to let all ambiguous URLs through.
```

Never disable CSRF/CORS or authn/authz to mask firewall errors. If a genuine protocol exception is needed, document rationale, scope, negative tests, and a review deadline.

## 23. Comprehensive Practice Exercise: Migrating a Document API from MVC to WebFlux

A Spring MVC/Servlet system running Spring Security 6.4 has:

- public `GET /public/ping`;
- `GET /api/documents/{id}` requiring token and ownership;
- `POST /api/documents` mutating state;
- `/admin/**` for ADMIN only;
- custom `StrictHttpFirewall` allowing `GET, HEAD, POST, OPTIONS`;
- a `RequestRejectedHandler` Bean returning 404;
- a legacy client needing `/catalog;v=1/items`, currently still rejected;
- a CDN capable of normalizing dot segments and encoded slashes;
- certain responses containing account data being improperly cached.

**Student Tasks:**

1. Diagram Servlet `FilterChainProxy → HttpFirewall → SecurityFilterChain` and Reactive `WebFilterChainProxy → ServerWebExchangeFirewall → SecurityWebFilterChain`.
2. Write the exact imports for `StrictHttpFirewall` and `StrictServerWebExchangeFirewall`, plus both exception types.
3. Convert the method allowlist to `Collection<HttpMethod>`, retaining `OPTIONS` for CORS and `HEAD` for metadata.
4. Write a `StrictServerWebExchangeFirewall` Bean and a WebFlux `SecurityWebFilterChain` with default-deny.
5. Replace `RequestRejectedHandler` with `ServerExchangeRejectedHandler`, keeping 404 if required by the API contract and testing the exact status.
6. Explain why 404 may come from the firewall or a missing route; design tracing distinguishing both sources.
7. Test `PUT` rejected by the custom firewall in Servlet via `MockHttpServletRequest` and in Reactive via `StepVerifier`.
8. Test via `MockMvc` and `WebTestClient` wired with Spring Security rather than testing standalone controllers.
9. Evaluate whether to set `setAllowSemicolon(true)`; prioritize fixing legacy URLs or adding public/private/admin negative tests.
10. Explain why encoded slashes and percents should not be enabled just to keep storage paths inside URLs.
11. Run `curl --path-as-is` through origin and CDN to observe real normalization.
12. Add a test with Alice and Bob holding the same scope yet different document ownership.
13. Verify CSRF, CORS, HSTS, CSP, `nosniff`, session/logout, and `Cache-Control: no-store` after migration.
14. Create a canary, observability, and rollback plan grounded in security invariants rather than expecting every HTTP status to match identically.

### Answer Guide

- Both stacks share strict-rejection principles yet differ markedly in request/response APIs and types.
- Servlet uses `setAllowedHttpMethods(Collection<String>)`; Reactive uses `setAllowedHttpMethods(Collection<HttpMethod>)` per their respective Javadocs.
- Servlet firewall typically throws `RequestRejectedException` directly; Reactive emits `Mono.error(ServerExchangeRejectedException)`.
- Servlet status handler accepts `int`; Reactive accepts `HttpStatus` per the illustrative constructors.
- Path parsing must be tested on Tomcat/Jetty and Reactor Netty with proxies, never inferred from mocks.
- `anyRequest().denyAll()` and `anyExchange().denyAll()` protect only within the selected chain's scope; a catch-all chain is critical.
- CSRF, CORS, service authorization, HTTP headers, and session/cache policies must each be reviewed separately.
- Never swap the strict firewall for a no-op to speed up migration.

## 24. Acceptance Checklist

- [ ] Accurately verified runtime type: Servlet or Reactive.
- [ ] Confirmed Spring Security/Framework/Boot dependency versions.
- [ ] Firewall Bean matches the stack's interface/package, not merely its name.
- [ ] Method allowlist uses `String` for Servlet and `HttpMethod` for Reactive.
- [ ] Retains `OPTIONS`, `HEAD`, `GET`/`POST`, and genuinely needed methods.
- [ ] `setUnsafeAllowAnyHttpMethod(true)` is not enabled.
- [ ] `INSECURE_NOOP` is not used in production configuration.
- [ ] Semicolons, encoded slashes/percents, backslashes, or nulls are not relaxed without a threat model.
- [ ] Header/parameter predicates do not arbitrarily disable baseline character validation.
- [ ] `Host`/`Forwarded` headers verified through trusted proxies.
- [ ] Rejected handler matches type and contract status/body.
- [ ] Never reflects raw request-targets, tokens, cookies, or exception messages.
- [ ] Security chains have clear ordering and catch-all/default-deny coverage.
- [ ] User/owner/tenant authorization exists in services.
- [ ] CORS OPTIONS/CSRF/session/login/logout verified after migration.
- [ ] Response security headers/caching tested even on 4xx and through CDN/HTTPS.
- [ ] Servlet and Reactive firewall unit tests exist with exact exception-type assertions.
- [ ] `MockMvc` and `WebTestClient` integration tests genuinely apply security filters.
- [ ] E2E tests compare raw paths across both HTTP servers/proxies.
- [ ] Observability/rollback and post-upgrade regression suites exist.

## References

- [Spring Security — Servlet HttpFirewall Reference](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): Servlet firewall, strict defaults, and customization.
- [Spring Security — Reactive ServerWebExchangeFirewall Reference](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): Reactive firewall, strict defaults, Beans, and handlers.
- [Spring Security — StrictHttpFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html): `Collection<String>` method, URL setters, and predicates.
- [Spring Security 6.5 — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): `Collection<HttpMethod>` method, URL setters, and predicates.
- [Spring Security — HttpFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html): `getFirewalledRequest` and `getFirewalledResponse`.
- [Spring Security — ServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `getFirewalledExchange`.
- [Spring Security — FilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/FilterChainProxy.html): request/response wrappers and security chain selection.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): Reactive chain selection, firewall, and rejected handler.
- [Spring Security — RequestRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedHandler.html): Servlet rejection interface.
- [Spring Security — ServerExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedHandler.html): Reactive rejection interface.
- [Spring Security — HttpStatusRequestRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpStatusRequestRejectedHandler.html): Servlet 400/404 status.
- [Spring Security — HttpStatusExchangeRejectedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/HttpStatusExchangeRejectedHandler.html): Reactive 400/404 status.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests` and default deny.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` and method/path matching.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): Reactive application tests.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): Servlet MVC tests.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html): testing `Mono`/`Flux` terminal signals.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, statuses, and header semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): parser/framing and security.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): method handling risks.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): normalization and traversal risks.
