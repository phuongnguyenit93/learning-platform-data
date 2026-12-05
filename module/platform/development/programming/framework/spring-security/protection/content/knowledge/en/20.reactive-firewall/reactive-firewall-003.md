# Path and HTTP Method Validation

## 1. Why Must Both Path and HTTP Method Be Validated?

A Spring WebFlux application using Spring Security typically defines rules such as:

- `GET /public/ping`: publicly accessible;
- `GET /api/reports/**`: only users with report-read permission;
- `POST /api/reports/**`: only users with report-create permission;
- `/admin/**`: administrators only;
- remaining URLs: denied by default.

At first glance, matching by path and HTTP method appears sufficient. However, an HTTP request can pass through a CDN, reverse proxy, gateway, HTTP parser, and WebFlux router, and each layer may handle inputs differently, such as:

```text
/api/reports/../admin/export
/api//reports/123
/api/reports;view=public/123
/api%2Freports/123
/api%252Freports/123
/api/reports/%2e%2e/admin
TRACE /api/reports/123 HTTP/1.1
```

If the security layer considers a request to belong to `/public/**` while the router dispatches it to an `/admin/**` handler, or if an HTTP method is altered before authorization, there is a risk of **bypassing URL/method-based access controls**.

Since **Spring Security 6.4**, the Reactive stack supports `ServerWebExchangeFirewall`; the default implementation `StrictServerWebExchangeFirewall` inspects requests before `WebFilterChainProxy` selects a `SecurityWebFilterChain`. The firewall **prioritizes rejecting suspicious HTTP representations** rather than attempting to repair inconsistent requests.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module teaches HTTP and browser protection in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session, for both **Servlet** and **Reactive**. The direct topic here is **path and HTTP method validation**: understanding the rules, configuring them properly, testing the request pipeline, and distinguishing firewall errors from authentication/authorization errors.

### Learning Outcomes

Upon completing this lesson, learners will be able to:

1. Distinguish the request-target on the wire, path parser, security matcher, and handler mapping.
2. Recognize types of unnormalized paths, encoded separators, matrix parameters, and double decoding that can affect route matching.
3. List the default HTTP methods allowed by the strict firewall; understand the impact of restricting `OPTIONS`, `HEAD`, `PUT`, `PATCH`, or `DELETE`.
4. Configure `StrictServerWebExchangeFirewall` in Spring WebFlux 6.4+, preserving a `deny-by-default` policy.
5. Write direct firewall tests, `WebTestClient` tests, tests through an HTTP server/gateway, and evaluate `400/401/403/404/405` statuses.
6. Diagnose conflicts among the firewall, CORS, CSRF, authorization, gateway rewrites, and endpoints with multiple security chains.
7. Explain why the firewall does not replace owner/tenant access checks, input validation, and the remaining HTTP protection layers.

## 2. Threat Model: Four Views of the Same URL

A request can pass through the following layers:

```mermaid
flowchart TD
    A["HTTP client: raw request-target + method"] --> B["CDN / proxy / gateway"]
    B --> C["HTTP server and WebFlux request parser"]
    C --> D["WebFilterChainProxy"]
    D --> E{"StrictServerWebExchangeFirewall"}
    E -- "Reject" --> F["ServerExchangeRejectedHandler: default 400"]
    E -- "Accept" --> G["Select SecurityWebFilterChain"]
    G --> H["Authentication, authorization, CSRF/CORS..."]
    H --> I["WebFlux handler/router"]
    I --> J["Service checking owner/tenant"]
```

Imagine a client sends `GET /api/../admin/users`. There are at least four views to distinguish:

| View | Component | Risk If Divergent |
| --- | --- | --- |
| Raw request-target | Client or proxy receiving HTTP | `..`, `%2F`, or `;` segments altered before Spring receives them |
| Parsed URI/path | HTTP server, WebFlux `ServerHttpRequest` | Normalized or decoded before the firewall sees it |
| Security matching | `WebFilterChainProxy` and `SecurityWebFilterChain.matches(...)`; `authorizeExchange(...)` | Wrongly selects a public chain/rule |
| Handler routing | WebFlux `HandlerMapping`/functional routing | Dispatches request to a controller or function with a different expected security rule |

A test that only calls a controller with an already normalized `MockServerWebExchange` may **fail to prove** that dangerous raw URLs are properly detected/rejected on the real path. Therefore, you must combine **unit tests → application integration → proxy end-to-end**.

### 2.1. Two Design Invariants

**Path invariant:** No URL representation may be treated as a "public path" by security yet reach a handler containing private or administrative data.

**Method invariant:** An HTTP method forbidden by the firewall must not reach the handler; a method permitted by the firewall must still be subject to the corresponding **authorization and business rules**.

Do not equate "firewall accepts the request" with "the user is authorized to perform the operation."

## 3. Inspection Point in Spring Security Reactive

`WebFilterChainProxy` invokes `ServerWebExchangeFirewall` before finding a security chain. API:

```java
Mono<ServerWebExchange> getFirewalledExchange(
    ServerWebExchange exchange);
```

For a valid request, the firewall emits an inspected exchange; for a suspicious request, it emits `ServerExchangeRejectedException`. The default handler `HttpStatusExchangeRejectedHandler` returns `400 Bad Request` when Spring handles the rejection.

```mermaid
sequenceDiagram
    participant R as Request
    participant P as WebFilterChainProxy
    participant F as StrictServerWebExchangeFirewall
    participant M as SecurityWebFilterChain matcher
    participant H as Handler
    R->>P: HTTP method + path
    P->>F: getFirewalledExchange(exchange)
    alt Suspicious request
        F-->>P: ServerExchangeRejectedException
        P-->>R: 400 (default)
    else Accepted request
        F-->>P: firewalledExchange
        P->>M: matches(firewalledExchange)
        M-->>P: First matching security chain
        P->>H: Run filters then handler if authorized
    end
```

**Version milestone:** `ServerWebExchangeFirewall` and `StrictServerWebExchangeFirewall` carry Javadoc **`Since 6.4`**. `WebFilterChainProxy` has existed since 5.0, but `setFirewall(ServerWebExchangeFirewall)` appeared in 6.4. Do not copy Reactive firewall code into Spring Security 5.x or 6.0–6.3 without verifying the actual dependencies/version.

### 3.1. The Firewall Checks Before Chain Selection, but Is Not Default-Deny

When the firewall lets a request pass yet **no `SecurityWebFilterChain` matches**, `WebFilterChainProxy` can forward to the original chain **without running any security filters from the configured chains**. If a sensitive handler exists outside the matched scope, it risks going unprotected as intended.

Therefore:

- Ensure every sensitive URL falls within the scope of an appropriate security chain.
- With multiple chains, order from specific to general and add a **catch-all chain** with a default-deny rule.
- In a single chain covering the entire application, use `anyExchange().denyAll()` at the end if that is the intended policy.
- Do not expect the strict firewall to reject a **valid** URL merely because that URL lies outside `/api/**`.

## 4. Path Validation: Categories to Understand

`StrictServerWebExchangeFirewall` enforces strict rules: rejecting unnormalized URLs, non-printable characters, and suspicious patterns in URLs/paths. Some categories have setters allowing specific rules to be relaxed; however, normalization and non-printable character checks are designed with **no switch to disable completely**.

### 4.1. Table of Path Patterns and Consequences

| Pattern | Illustrative Example | Why Suspicious? | Recommended Handling |
| --- | --- | --- | --- |
| `..` segment | `/api/../admin` | Layer A normalizes, Layer B does not → matcher mismatch | Reject unnormalized representations |
| Double slash | `/api//admin` | Parsers/routers may collapse slashes differently | Verify normalization and proxy behavior |
| Semicolon | `/api;v=1/private` | Path params/matrix variables create matching discrepancies | Reject by default; relax only when truly needed |
| Encoded slash | `/api%2Fprivate/me` | `%2F` may be decoded into `/` by a downstream layer | Disallow by default |
| Encoded double slash | `/api%2F%2Fprivate` | May produce two slashes after decoding | Do not relax arbitrarily |
| Encoded dot | `/api/%2E%2E/admin` | May become traversal after decoding | Avoid encoded periods |
| Encoded percent | `/api%252Fprivate` | `%25` may enable double-decoding | Disallow by default |
| Backslash | `/api\private` or `%5C` | Some systems treat `\` as a separator | Reject per strict policy |
| Null/control | `%00`, `%0D`, `%0A` | Inconsistent parser/log/route handling | Do not accept |
| Encoded Unicode separator | `%E2%80%A8`, `%E2%80%A9` | Can affect string processing and parsers | Rely on strict rules, test per version |
| Malformed encoding in path | Lone `%` or invalid percent-encoding sequence | Cannot be parsed/evaluated consistently | May be blocked by HTTP server before Spring |

The table describes **inputs to test in authorized environments**, not a claim that all requests reach the firewall: an HTTP client, gateway, or Netty may normalize or reject them beforehand.

### 4.2. Path Traversal Does Not Equate to Object-Level Access Rights

The URL `/api/documents/123` has no suspicious characters and can be accepted by the firewall, yet Bob still must not read document 123 if the document belongs to Alice. **Object-level authorization** must reside in the service/method/repository. The firewall cannot infer the owner or tenant of a record solely from whether the path is syntactically valid.

### 4.3. Semicolons and Matrix Variables

Examples:

```text
GET /orders;year=2026/123
GET /secure;role=user/report
```

Some WebFlux routes or gateways can extract path parameters. `StrictServerWebExchangeFirewall` **disallows semicolons by default** (Javadoc: `setAllowSemicolon(false)`). The reference page notes that path parameters may be stripped from the path for matching, but you should not conclude that the strict default automatically accepts every URL containing `;`.

If a real application uses matrix variables, you can configure:

```java
firewall.setAllowSemicolon(true);
```

Do this only after testing security matchers, handler mappings, proxy rewrites, same-named routes, and URLs with semicolons across multiple segments. When matrix variables are not strictly required, move the data to a **validated query parameter** or well-defined body.

**Do not put session IDs in the URL** like `;jsessionid=...` as a substitute for cookies: URLs can be logged, stored in browser history, copied, or leaked in the `Referer` header.

### 4.4. Encoded Slash and Opaque Identifiers

A business ID that naturally contains a slash might tempt clients to send:

```text
GET /files/team%2Ffinance
```

However, `%2F` slashes are normally rejected by the strict firewall to prevent routing bypasses. Better designs:

```text
GET /files/6ae03b2e-3f2d-4ab6-a48d-bb0a2b74df41
GET /files?key=team%2Ffinance   (only when validated and authorized)
```

Use opaque IDs/UUIDs in the path and look up storage keys server-side; there is no need to relax encoded slashes. For requests with queries carrying internal paths or keys, you must still validate, prevent traversal, and check permissions; `setAllowUrlEncodedSlash(false)` on the URL path does not replace protecting storage.

### 4.5. Interaction Between Raw Path, Decoded Path, and Context Path

WebFlux provides APIs such as `exchange.getRequest().getURI().getRawPath()` and `exchange.getRequest().getPath().pathWithinApplication()`. These two views should not be assumed always character-for-character identical; they can differ in percent-encoding, segment splitting, or context path.

When diagnosing a request, compare **the sent path** with **the path after the proxy/parser**, rather than manually URL-decoding twice and passing it to an authorization matcher. Do not write a custom URL normalization filter to "fix" strict firewall errors; differing normalization across layers is itself part of the threat model.

## 5. HTTP Method Validation: Global Allowlist vs. Per-Route Permissions

### 5.1. Default Methods Allowed by the Strict Firewall

Per the Spring Security Reactive reference, the default list is:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

This set is designed to block unusual methods and reduce HTTP Verb Tampering/Cross-Site Tracing (XST). `TRACE` is excluded from the list. HTTP methods are **case-sensitive** by protocol; do not rely on a client/proxy rewriting `get` to `GET` to legitimize a request.

| Method | Common Use Case | What to Verify |
| --- | --- | --- |
| `GET` | Read resource | No side effects violating contract; authentication/authorization still run |
| `HEAD` | Retrieve metadata of GET | Must be protected just like GET if resource is sensitive |
| `OPTIONS` | CORS preflight and capability info | Do not accidentally drop from global allowlist if frontend uses CORS |
| `POST` | Create/mutate state | Has CSRF protection if using cookies/sessions appropriately |
| `PUT` | Full update | Resource-level authorization, method-level policy |
| `PATCH` | Partial update | Per-record authorization and input validation |
| `DELETE` | Delete resource | Only authorized users may execute |
| `TRACE` | HTTP diagnostic method | Rejected by default strict firewall; should not be opened lightly |
| Extension method `PROPFIND` | Certain extension protocols/WebDAV | Not in default allowlist; consider only if genuinely required by application |

**A method permitted by the firewall does not mean the controller will handle it.** `POST /public/ping` may return `405 Method Not Allowed` because the handler only supports GET, even though POST passed the firewall. If POST is CSRF-protected, the request may return 403 before reaching the handler.

### 5.2. Two Policy Layers Not to Confuse

- `StrictServerWebExchangeFirewall.setAllowedHttpMethods(...)`: **globally** restricts which methods can pass through the firewall for inspected exchanges.
- `authorizeExchange().pathMatchers(HttpMethod.GET, "...")`: defines **who is authorized** to invoke a path with a specific method.
- `@GetMapping`/`@PostMapping`: defines whether the **handler** supports that method.
- Method security/service conditions: whether the caller is allowed to perform the operation on the specific record.

A `DELETE /api/reports/123` request may **pass the default firewall allowlist**, yet still must be rejected by authorization or handler mapping if the application does not support deletion.

### 5.3. Why Not Mechanically Allow Only GET/POST?

Over-restricting methods can break:

- CORS preflight `OPTIONS`;
- `HEAD` for files, images, or metadata;
- `PUT`, `PATCH`, `DELETE` for REST APIs;
- health check/proxy mechanisms using valid methods;
- integrations requiring specialized methods that are properly designed and protected.

Before restricting methods, map **actual method usage** by route and client, then test both positive and negative paths. Do not enable `setUnsafeAllowAnyHttpMethod(true)` just to avoid errors; that turns off HTTP method validation.

### 5.4. Method Override and Proxy Rewrites

Some systems support method tunneling, such as a form submitting POST while middleware reads a field or header to convert it into PUT/DELETE. If used, determine **when the method is transformed relative to the firewall, CSRF, security matchers, and handlers**. Never let a request be checked as a public POST yet executed later as a sensitive DELETE.

In new applications, prefer clients sending the actual method per the API contract with matching CORS/CSRF configuration. If method override must be kept for legacy reasons, write cross-layer tests rather than simply adding a permissive rule.

## 6. Default Spring WebFlux Configuration

Configure a security chain with explicit rules, using `denyAll` for URLs outside the permitted list:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers(HttpMethod.GET, "/public/ping").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(HttpMethod.POST, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.write")
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().denyAll())
            .build();
    }
}
```

This is an **example of authorization rules**, not a standalone production application. You must add an authentication mechanism (OAuth2 resource server/bearer, session/form login, etc.) and CORS/CSRF per architecture. `SCOPE_reports.read/write` are illustrative authorities; real security configuration must align with how claims/roles map to authorities.

**Protection scope:** The security chain above must apply to all intended routes. If using multiple `SecurityWebFilterChain` beans with `securityMatcher(...)`, an API chain not matching `/admin/**` does not automatically protect admin routes. A final catch-all chain or equivalent coverage strategy is required.

### 6.1. Validating Methods per Route Without Forgetting Service Security

Reactive handler example:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/api/reports/{id}")
    Mono<ReportView> read(@PathVariable String id) {
        return reports.loadAuthorizedReport(id);
    }
}
```

`ReportService` and `ReportView` are application-defined types. The service must use the authenticated principal/tenant to check authorization for record `id`; otherwise, Alice and Bob—both holding `SCOPE_reports.read`—could access each other's data.

## 7. Customizing HTTP Methods with StrictServerWebExchangeFirewall

By default, the strict firewall already permits the seven standard methods. Define a custom Bean only when clearly required and after analyzing routes and clients.

Example when an application only uses GET, HEAD, POST, and OPTIONS:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveFirewallConfig {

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

In the `StrictServerWebExchangeFirewall` Javadoc for Spring Security 6.5.x/7.x, the signature is:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods)
```

Therefore, the example uses `HttpMethod.GET`, `HttpMethod.POST`, etc. instead of passing `List<String>`. Some reference snippets show a list of strings, but code must match the **actual signature in your dependency**.

Consequences of this configuration:

- `GET`, `HEAD`, `POST`, `OPTIONS` are passed by the firewall if paths/headers are valid;
- `PUT`, `PATCH`, `DELETE` are rejected at the firewall, **even if a controller has mappings for them**;
- `TRACE` continues to be rejected;
- APIs genuinely using `PUT`/`PATCH`/`DELETE` will break if an unsuitable configuration is deployed.

### 7.1. Do Not Disable All Method Validation

```java
// Example NOT to use to "fix" method errors.
firewall.setUnsafeAllowAnyHttpMethod(true);
```

This API disables HTTP method validation, expanding the HTTP Verb Tampering/XST attack surface. When a new legitimate method must be supported, add **that specific method** to the allowlist and add route authorization/tests.

### 7.2. When CORS Preflight Is Used

A browser may send:

```http
OPTIONS /api/reports HTTP/1.1
Origin: https://frontend.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

If a custom firewall excludes `OPTIONS`, preflight requests can be rejected **before the application's CORS layer gets a chance to handle them**. However, **allowing OPTIONS in the firewall does not configure CORS by itself**: you must still control allowed origins, methods, headers, and credentials in `CorsWebFilter`/Spring Security CORS integration and check gateway policies.

If cookies are used for state-changing operations, CORS does not replace CSRF protection. A `POST` method accepted by the firewall can still receive `403` due to a missing CSRF token.

## 8. Bounded Path Customization: Prefer Fixing the URL Design

The strict firewall provides several setters such as:

```java
setAllowSemicolon(boolean)
setAllowUrlEncodedSlash(boolean)
setAllowUrlEncodedDoubleSlash(boolean)
setAllowUrlEncodedPeriod(boolean)
setAllowUrlEncodedPercent(boolean)
setAllowBackSlash(boolean)
setAllowNull(boolean)
setAllowUrlEncodedCarriageReturn(boolean)
setAllowUrlEncodedLineFeed(boolean)
```

**Do not call these in bulk with `true`** merely to make old URLs load. Enabling encoded slashes, percents, and semicolons simultaneously can create additional divergent URL interpretations across gateway, matchers, and handlers. Identify the exact valid URL being blocked, whether the cause is client/proxy/framework or firewall, and evaluate a safe alternative.

### 8.1. One Exception to Consider: Matrix Variables

```java
@Bean
StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
    var firewall = new StrictServerWebExchangeFirewall();

    // Only after evaluating and testing matrix variables.
    firewall.setAllowSemicolon(true);

    return firewall;
}
```

This is an **alternative** to the Bean configuration in section 7; do not create two competing `StrictServerWebExchangeFirewall` Beans. If you want to configure both semicolons and the method allowlist, modify **the same instance**.

When enabling semicolons, verify:

- Does `/public;foo=1/ping` accidentally match a route without parameters?
- Does `/admin;foo=1/users` still require admin privileges?
- Do URLs with semicolons in **multiple path segments** behave consistently?
- Does the reverse proxy strip path parameters before reaching Spring?
- How is an encoded semicolon (`%3B`) handled?
- If the app uses both functional routes and annotated controllers, do both follow a consistent policy?

If it is only used to pass a display parameter, a validated **query parameter** is usually simpler and easier to secure.

### 8.2. Encoded Slash: Avoid Relaxing When Unnecessary

A path like `/objects/team%2Ffinance` can trigger multiple decoding passes. Consider representing it as `/objects/{uuid}` and looking up the storage key in the service. If the application must support encoded slashes, tests must cover uppercase `%2F`, lowercase `%2f`, double-encoding `%252F`, wildcard matchers, and traversal through every proxy.

### 8.3. Avoid Custom Normalization Before Authorization

A custom filter like:

```java
// PSEUDOCODE TO AVOID
String normalized = decodeTwice(path).replace("//", "/");
authorizeByPattern(normalized);
```

may differ from how the WebFlux handler resolves routes and open up a bypass. Instead, let the framework/firewall normalize via its designed mechanism, **reject ambiguous representations**, minimize the number of ways to represent an identifier, and use simple, verifiable matchers.

## 9. Comparison with Servlet: Similar Goal, Different Stack

| Aspect | Reactive / WebFlux | Servlet / Spring MVC |
| --- | --- | --- |
| Firewall interface | `ServerWebExchangeFirewall` | `HttpFirewall` |
| Strict implementation | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Input | `ServerWebExchange` | `HttpServletRequest` |
| Security proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Filter chain | `SecurityWebFilterChain` | `SecurityFilterChain` |
| DSL | `ServerHttpSecurity` | `HttpSecurity` |
| Exception | `ServerExchangeRejectedException` | `RequestRejectedException` |
| Error handler | `ServerExchangeRejectedHandler` | `RequestRejectedHandler` |
| Reactive API milestone | `Since 6.4` | Servlet firewall has its own history; do not apply this milestone |

Do not create a `StrictHttpFirewall` Bean expecting WebFlux to use it. The Reactive package is `org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall`; the Servlet package is `org.springframework.security.web.firewall.StrictHttpFirewall`.

**Note on Javadoc:** Some parts describing the strict Reactive firewall mention servlet containers or `DefaultHttpFirewall` due to shared design background. That does not turn Servlet's `DefaultHttpFirewall` into a `ServerWebExchangeFirewall` implementation. Choose the exact API matching your stack.

## 10. Direct Firewall Testing with StepVerifier

This unit test isolates `StrictServerWebExchangeFirewall` itself. Requires Spring Security with the Reactive firewall API, `spring-test`, JUnit 5, and `reactor-test`.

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

class ReactivePathAndMethodFirewallTest {

    private final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void getWithNormalPathPasses() {
        var request = MockServerHttpRequest.get("/public/ping").build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .assertNext(valid -> assertEquals(
                HttpMethod.GET, valid.getRequest().getMethod()))
            .verifyComplete();
    }

    @Test
    void traceIsRejected() {
        var request = MockServerHttpRequest
            .method(HttpMethod.TRACE, "/public/ping")
            .build();

        StepVerifier.create(firewall.getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void semicolonIsRejectedByDefault() {
        var request = MockServerHttpRequest
            .get("/public;variant=1/ping")
            .build();

        StepVerifier.create(firewall.getFirewalledExchange(
                MockServerWebExchange.from(request)))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void customPolicyRejectsPutButAllowsOptions() {
        var custom = new StrictServerWebExchangeFirewall();
        custom.setAllowedHttpMethods(List.of(
            HttpMethod.GET, HttpMethod.HEAD,
            HttpMethod.POST, HttpMethod.OPTIONS));

        var put = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.PUT, "/public/ping").build());
        var options = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.OPTIONS, "/public/ping").build());

        StepVerifier.create(custom.getFirewalledExchange(put))
            .expectError(ServerExchangeRejectedException.class)
            .verify();

        StepVerifier.create(custom.getFirewalledExchange(options))
            .expectNextCount(1)
            .verifyComplete();
    }
}
```

These tests verify **the firewall instance's behavior**, without proving yet that the Bean is wired into the application's `WebFilterChainProxy`, or that an HTTP client/proxy preserves raw URIs as expected.

### 10.1. Why Not Test Every Bad Path with MockServerHttpRequest?

`MockServerHttpRequest`, the `URI` builder, or Spring `RequestPath` may **reject or pre-normalize a URI** before calling the firewall. For example, `/a/../b` may not be preserved verbatim as a raw request-target. If the fixture is transformed, the test is no longer testing raw traversal handling.

A sound strategy:

1. In unit tests, use cases the mock preserves verbatim and verify actual rejections.
2. For raw encoded paths/traversal, use integration tests through an HTTP server and proxy with a tool that preserves the request-target.
3. Record the actual rejecting layer (HTTP parser, firewall, or gateway).
4. Never infer that because a test passing a pre-normalized URI passed, the system is immune to ambiguous request-targets.

## 11. WebTestClient: Confirming the Configuration Actually Applies

Test endpoint example:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PublicProbeController {
    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

Spring Boot WebFlux test, with the **custom firewall Bean from section 7** (allowing GET, HEAD, POST, OPTIONS, but not PUT):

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
    void validGetReachesHandler() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void putIsRejectedByCustomFirewall() {
        client.put().uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

Assumptions: `WebTestClient` passes through WebFlux Security WebFilters, the infrastructure picked up the `StrictServerWebExchangeFirewall` Bean, and the default rejected handler returns 400. A test client connecting through another proxy/HTTP server may reject **before** Spring; in that case, logs/traces or direct firewall unit tests are needed to confirm the rejection source.

If **no** custom method allowlist is configured, `PUT` is **allowed by default** by the strict firewall, and a handler supporting only GET typically returns `405`. Thus, do not copy the `400` assertion above into tests using all defaults.

### 11.1. Testing for 400 Does Not Replace Testing Authorization

Write additional integration tests:

- `GET /api/reports/123` without credentials must be denied per the application's authentication entry point.
- A user with `SCOPE_reports.read` can view authorized reports.
- An unauthorized user or user from another tenant cannot read the report.
- `POST /api/reports` without a CSRF token in a cookie/session app may return `403` even though the method is permitted by the firewall.
- URLs matching no explicit rule must hit `denyAll` rather than slipping into a public handler.

With bearer-token APIs, the unauthenticated status is typically `401`; with form login, it may redirect or behave differently. **Assert per contract**, rather than assuming a single status across all architectures.

## 12. Running Tests Through HTTP Server, Proxy, and Gateway

Integration testing only truly covers raw URLs when requests traverse the exact parse/rewrite layers used in production.

### 12.1. Using curl in an Authorized Environment

```bash
# Local test app; do not test on unauthorized systems.
curl -i --path-as-is \
  'http://localhost:8080/api/reports/../admin/users'

curl -i --path-as-is \
  'http://localhost:8080/api//reports/123'

curl -i --path-as-is \
  'http://localhost:8080/api;mode=read/reports/123'

curl -i --path-as-is \
  'http://localhost:8080/api%2Freports/123'

curl -i --path-as-is \
  'http://localhost:8080/api%252Freports/123'

curl -i -X TRACE \
  'http://localhost:8080/public/ping'
```

`--path-as-is` prevents curl from stripping `..` segments automatically; **it does not guarantee** a reverse proxy, Netty, or WebFlux preserves the raw path. When testing over TLS, keep proper certificate verification; do not use `-k` as a "shortcut" for security testing.

### 12.2. Comparing the Same Request Across Observation Points

| Observation Point | What to Record |
| --- | --- |
| Client | Method, raw request-target sent, test ID |
| Reverse proxy/gateway | Path/method received and forwarded; whether rewrite/decode occurred |
| WebFlux HTTP server | Whether the request reached the app; if not, which component returned the status |
| Firewall | Whether `ServerExchangeRejectedException` occurred; rule category or status |
| `SecurityWebFilterChain` | Which chain matched, how authn/authz were processed |
| Handler/service | Whether handler ran; whether record/tenant authorization was enforced |

Do not log raw URLs/headers containing credentials, control characters, or personal data in routine logs. Use test IDs and escape abnormal strings to prevent log injection.

### 12.3. Proxy Normalization: A Common Source of False Conclusions

For example, curl sends `/a/../admin` but the gateway collapses it to `/admin` before forwarding. The Spring firewall may accept `/admin` because it **never saw** the `..` segment. What matters next is verifying that `/admin` remains protected by the ADMIN role and is not routed to a public chain by mistake.

Conversely, if origin receives a suspicious raw path yet matchers and routers interpret it differently, the strict firewall must block it or the architecture must be fixed. Do not equate "status 400" with "Spring firewall blocked it"; upstream components can also return 400/404.

## 13. Interpreting Status Codes Properly

| Status | Possible Causes | Does It Prove Path/Method Checks Are Safe? |
| --- | --- | --- |
| `400 Bad Request` | Strict firewall, Netty/HTTP parser, proxy rejection | **Insufficient** without knowing the layer |
| `401 Unauthorized` | Unauthenticated | Does not indicate firewall rejection |
| `403 Forbidden` | Missing permissions or CSRF violation | May have validly passed the firewall |
| `404 Not Found` | No handler or custom rejected handler | Must distinguish router from firewall |
| `405 Method Not Allowed` | Handler does not support method | Method may have been allowed by firewall |
| `200 OK` | Route/handler returned response | Safe only when correct handler and authorization apply |
| `302 Found` | Redirect to login or another route | Check redirect chain and ensure no data leakage |
| `502/503` | Gateway/upstream error | Do not infer Spring firewall behavior |

By default, `HttpStatusExchangeRejectedHandler` returns 400 when the **Spring firewall** rejects; if the app configures a custom `ServerExchangeRejectedHandler` Bean, the status can change. A `TRACE` request blocked at the edge before reaching Spring may also return a different status.

## 14. Common Conflict Scenarios

### 14.1. CORS Preflight Blocked by Method Allowlist

**Symptom:** A cross-origin frontend calls `POST /api/reports` and gets a CORS error; DevTools shows `OPTIONS` failing.

**Check:** Did a custom firewall omit `OPTIONS`? If `OPTIONS` passes, does the CORS policy permit the required origin, method, headers, and credentials? Is the proxy blocking preflight?

**Resolution:** Add `OPTIONS` if preflight is legitimate, configure CORS properly, and test the full flow. Do not enable `setUnsafeAllowAnyHttpMethod(true)`.

### 14.2. REST Client Gets 400 on PUT/PATCH/DELETE

**Symptom:** A `@PatchMapping` controller exists, yet the request returns 400 and the controller never runs.

**Check:** Is there a Bean with `setAllowedHttpMethods(List.of(GET, POST))`? If the method is blocked by the firewall, the request never reaches the handler.

**Resolution:** Update the allowlist to match the real contract; also enforce authorization for PATCH/DELETE at the authorization layer. Do not confuse 400 with 405 caused by a handler not supporting the method.

### 14.3. Routes Using Semicolons/Matrix Variables

**Symptom:** `/orders;year=2026/123` worked in an older environment but gets rejected when the strict firewall is enabled.

**Resolution:** Prefer a redesigned URL; if `setAllowSemicolon(true)` must be enabled, test variants across multiple path segments, through the gateway, and against public/private matchers to avoid bypasses.

### 14.4. Encoded Slash in Document IDs

**Symptom:** `/files/a%2Fb` is rejected.

**Resolution:** Use opaque IDs or UUIDs in the URL and look up storage keys in the service. Do not open encoded slashes simply because an arbitrary filename/ID contains `/`; normalization and proxy-traversal risks are significant.

### 14.5. A Valid URL Goes Unprotected

**Symptom:** `GET /admin/health` reaches the handler without prompting for authentication.

**Possible cause:** Multiple security chains have `securityMatcher` scopes missing `/admin/**`, or an overly broad public chain precedes it.

**Resolution:** Add a catch-all chain or an accurate admin chain, with `anyExchange().denyAll()` per policy. The firewall does not decide whether a user holds the ADMIN role.

### 14.6. A 404 Looks Like a Missing Route Instead of Firewall Rejection

**Symptom:** `/api;flag=1/me` returns 404; the team assumes "no route exists."

**Possible cause:** A custom `ServerExchangeRejectedHandler` returns 404 instead of 400.

**Resolution:** Classify via Spring exceptions/metrics/traces. Avoid diagnosing solely from status codes.

## 15. Recommended Test Matrix

| ID | Input | Security Expectation |
| --- | --- | --- |
| P01 | `GET /public/ping` | Processed normally |
| P02 | `GET /api/reports/123` with valid permissions | Correct handler, correct owner/tenant |
| P03 | `GET /api/reports/123` unauthenticated | Rejected by authentication |
| P04 | `GET /admin/users` lacking role | Rejected by authorization |
| P05 | `GET /api/reports/../admin` | Does not bypass admin rule |
| P06 | `GET /api//reports/123` | Does not select public chain due to abnormal slashes |
| P07 | `GET /api;v=1/reports` | Rejected by default; if relaxed, test matcher/router |
| P08 | `GET /api%2Freports/123` | No bypass via encoded slash |
| P09 | `GET /api%252Freports/123` | No bypass via double decoding |
| P10 | `GET /api/%2e%2e/admin` | Does not shortcut admin permissions |
| P11 | Path containing `%00` or encoded control | Handled safely by parser/firewall |
| M01 | `TRACE /public/ping` | Rejected; handler not invoked |
| M02 | Valid `OPTIONS` CORS preflight | Not mistakenly rejected by method allowlist |
| M03 | `HEAD` to private resource | Access controlled like GET |
| M04 | `PUT /public/ping` with allowlist excluding PUT | Rejected by firewall if request reaches Spring |
| M05 | `POST /public/ping` when only GET mapping exists | Does not silently become GET; may return 405 or security/CSRF status |
| M06 | `PATCH /api/reports/123` | Works only with matching method + authz |
| M07 | `DELETE /api/reports/123` | Not authorized merely because firewall allows it |
| X01 | URL path via origin and proxy | Consistent protection regardless of proxy rewrite |
| X02 | Valid path for another tenant | Owner/tenant check still executes |
| X03 | Multiple security chains | No sensitive URL falls outside a protected chain |
| X04 | Unusual header/path at gateway | No raw control chars/credentials leaked in logs |
| X05 | Spring Security upgrade or proxy change | Regression preserves security outcomes |

With HTTP method tests, **do not ignore server-layer heterogeneity**. A `TRACE` request might be blocked by the gateway before Spring; that is useful for defense-in-depth, yet does not prove direct firewall code ran.

## 16. Safe Change Rollout Process

1. **Inventory:** List URLs, methods, security chains, official clients, CORS preflights, matrix variables, and gateway rewrites.
2. **Version check:** Verify resolved Spring Security version; Reactive firewall API is since 6.4, distinct from Servlet.
3. **Baseline:** Keep strict defaults, especially normalization, encoded slashes, and method validation.
4. **Exception review:** Add only narrow exceptions with an owner, threat model, and positive/negative tests.
5. **Application authorization:** Ensure catch-all deny and owner/tenant checks in services.
6. **Direct tests:** `StepVerifier` for GET, TRACE, semicolon, and custom method allowlist.
7. **Integration:** `WebTestClient` with the real Bean/firewall, distinguishing firewall `400` from CSRF `403` or handler `405`.
8. **End-to-end:** Test with a path-preserving HTTP client through the proxy/gateway, observing normalization/rewrites and chain selection.
9. **Observability:** Controlled logging, rejection metrics by rule/layer, never logging raw credentials/payloads.
10. **Infrastructure regression:** Re-run when changing Spring Security, Reactor Netty, CDN, gateway, or HTTP routing rules.

Do not "fix" strict firewall errors by disabling `WebFilterChainProxy` entirely or switching to a no-op configuration. If a client sends URLs incompatible with security policy, changing the URI design is usually far more sustainable than relaxing multiple dangerous rules.

## 17. Comprehensive Practice Exercise

A Spring WebFlux application running Spring Security 6.5+ has:

- public `GET /public/ping`;
- `GET /api/reports/{id}` requiring `SCOPE_reports.read` and report ownership;
- `POST /api/reports` requiring `SCOPE_reports.write`;
- `/admin/**` for ADMIN only;
- a cross-origin frontend sending OPTIONS preflight requests;
- a legacy client sending paths with `;v=1` or using IDs containing `/`;
- a reverse proxy configured with rules collapsing multiple slashes and resolving `..` segments.

The operations team restricted the method allowlist to only GET/POST to "increase security." Afterward, the frontend reported CORS failures, HEAD checks on files broke, and `/admin/users` was occasionally invoked without authentication due to a misconfigured chain matcher.

**Student Tasks:**

1. Distinguish the three independent root causes: method firewall, CORS/CSRF, and missing security chain coverage.
2. Choose an appropriate method allowlist for the system, stating whether HEAD/OPTIONS/PATCH/DELETE are needed.
3. Write a `StrictServerWebExchangeFirewall` Bean matching the `Collection<HttpMethod>` signature without using `setUnsafeAllowAnyHttpMethod(true)`.
4. Design a `SecurityWebFilterChain` with public `GET /public/ping`, method-specific API authorities, admin role, and default-deny.
5. Explain why `/api/reports/../admin` is dangerous if proxy, security matcher, and router disagree.
6. Propose alternatives to semicolon/encoded-slash URLs so the strict firewall need not be relaxed.
7. Write `StepVerifier` tests where GET passes, TRACE fails, semicolon fails, and custom policy PUT fails.
8. Write `WebTestClient` tests proving the method allowlist Bean is wired, avoiding confusion between 400 and 405.
9. Build a test matrix across origin and reverse proxy using `curl --path-as-is`; identify the rejecting layer via traces.
10. Create an Alice/Bob test where both hold `SCOPE_reports.read` yet only Alice owns report 123, demonstrating that neither the firewall nor scopes replace object-level authorization.

### Answer Guide

- The method allowlist must reflect the real contract; `OPTIONS` is usually needed for CORS preflight, `HEAD` may be needed for metadata; PUT/PATCH/DELETE are added only if used.
- The strict firewall validates **request shape**, whereas `authorizeExchange` checks per-method/path permissions and services check owner/tenant.
- URLs with `..`, `//`, `%2F`, or `;` must be handled safely so proxies and routers do not interpret them differently from matchers. Prefer opaque IDs and reject ambiguous URLs.
- `400` may come from the Spring firewall or an earlier layer; `403` may come from CSRF/authorization; `405` usually means the handler does not support the method.
- Having no matching security chain does not mean denied; the application needs full coverage/catch-all deny.
- A passing test suite must include **unit firewall tests**, **application integration tests**, **network path tests**, plus data-level authorization tests.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): principles for rejecting abnormal URLs, default HTTP methods, and configuration.
- [Spring Security 6.5 — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): rule list, `Collection<HttpMethod>` type, URL and method setters.
- [Spring Security — ServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `getFirewalledExchange` interface and 6.4 milestone.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): firewall position and security chain proxying.
- [Spring Security — Reactive HTTP Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange`, method/path matchers, and default-deny.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): service/method permission checks.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight, CORS policy, and execution order.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF for state-changing operations.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): testing WebFlux.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP method semantics and status codes.
- [RFC 3986 — Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986.html): URI components, percent-encoding, and dot segments.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): risks of inconsistent method handling.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): normalization and traversal risks.
