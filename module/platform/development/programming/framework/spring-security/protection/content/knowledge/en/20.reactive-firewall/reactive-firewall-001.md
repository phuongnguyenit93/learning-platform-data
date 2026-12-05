# ServerWebExchangeFirewall and Version Support Scope

## 1. Why Does a Reactive Application Need an HTTP Firewall?

A Spring WebFlux API may define rules such as:

- `/public/**` allows everyone to access;
- `/api/private/**` requires authentication;
- all other paths are denied.

However, a URL is not always handled the same way by every component. Reverse proxies, HTTP servers, the Spring WebFlux router, and the `SecurityWebFilterChain` selector may interpret `/a/../b`, `//`, semicolons, URL-encoded slashes, control characters, or unusual HTTP methods differently. If the security checker and the router resolve two different paths, an attacker can attempt to **bypass protected paths**.

Since **Spring Security 6.4**, the Reactive API provides `ServerWebExchangeFirewall` to inspect and, when necessary, wrap `ServerWebExchange` before selecting a security chain. The default implementation `StrictServerWebExchangeFirewall` favors **rejecting suspicious requests** rather than silently normalizing them and letting downstream layers continue interpreting them differently.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module focuses on HTTP and browser defenses in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session, for both Servlet and Reactive. Here, the focus is on **version support scope** and how to configure, test, and diagnose the Reactive HTTP firewall when running behind a reverse proxy/gateway.

After completing this lesson, you will be able to:

1. State the exact differences between `ServerWebExchangeFirewall` (Reactive) and `HttpFirewall` (Servlet).
2. Identify **which version introduced** the API, and explain why current examples should not be applied indiscriminately to every Spring Security 5.x/6.0–6.3 application.
3. Describe how `WebFilterChainProxy` applies the firewall before the `SecurityWebFilterChain` selection step.
4. Configure `StrictServerWebExchangeFirewall`, restrict HTTP methods, control semicolons, headers/parameters, and handle rejected requests.
5. Test using `StepVerifier`, `WebTestClient`, and an HTTP client going through a real proxy; distinguish firewall, authorization, and HTTP server layer errors.
6. Avoid overly relaxing protections when handling matrix variables, URL encoding, gateway rewrites, or applications with multiple security chains.

## 2. Compatibility Table: Always Check the Exact Spring Security Version

**Important milestone:** The official Javadoc for `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, and `WebFilterChainProxy.setFirewall(...)` all specify **`Since: 6.4`**. `WebFilterChainProxy` itself has existed since Spring Security 5.0, but that **does not mean** the Reactive firewall API presented in this lesson existed since 5.0.

| Version Range | Status for `ServerWebExchangeFirewall` | How to Read Examples in This Lesson |
| --- | --- | --- |
| Spring Security **5.x** | Do not assume this Reactive firewall interface/API exists | Do not copy imports or Beans of `StrictServerWebExchangeFirewall`; rely on controls at the corresponding stack/infrastructure and consider upgrading |
| **6.0–6.3** | The API has an introduction milestone of **6.4**; do not treat these versions as supporting the same API | Check the dependency/Javadoc for the exact actual artifact; do not use 6.5/7.x examples as proof that it exists in older versions |
| **6.4** | Begins supporting the above API per Javadoc milestone; includes `WebFilterChainProxy.setFirewall(...)` | Appropriate Beans can be configured and tested; verify the exact patch version |
| **6.5** | `ServerWebExchangeFirewall` is documented in the Reactive reference | Illustrative configurations apply after checking the API signature of the running version |
| **7.x** | Current Reference/Javadoc continues describing `StrictServerWebExchangeFirewall` and the rejection handler | Principles apply, but check the exact parameter types/behavior and tests for 7.x |

**Do not infer the Spring Security version from the Spring Boot version name.** Boot manages a dependency set via its BOM, which can be overridden. If an actual project resolves a different dependency than expected, a valid import according to 7.x Javadoc may still **not exist** in the running jar.

To verify the version yourself, check:

- The actual resolved dependency for `spring-security-web` and `spring-security-config`, along with the project BOM.
- Versioned Javadoc for that specific version, not just `current` or snapshot.
- Method signatures, packages, and tests from the corresponding build.

This lesson uses **Spring Security 6.4+**, Spring WebFlux, and modern Java (e.g., `List.of`). Do not claim that a Servlet class can replace a Reactive class simply because their names look similar.

### 2.1. A Small but Important Difference in Documentation Samples

The Reactive firewall reference has an example restricting methods as a list of strings `"GET"`, `"POST"`; in the Javadoc of `StrictServerWebExchangeFirewall` checked on the 7.x branch, the signature is:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods)
```

With this signature, Java code should pass `org.springframework.http.HttpMethod` values, for example:

```java
firewall.setAllowedHttpMethods(
    List.of(HttpMethod.GET, HttpMethod.POST));
```

Do not blindly copy `Arrays.asList("GET", "POST")` from a tutorial page into a version whose signature requires `Collection<HttpMethod>`; that code will not match the parameter type. **Always prioritize the signature in the Javadoc/IDE of the actual version.**

## 3. Position of the Firewall in the WebFlux Processing Chain

In a Reactive application with Spring Security, `WebFilterChainProxy` coordinates multiple `SecurityWebFilterChain` instances and applies the firewall at the beginning of the flow. Conceptually:

```mermaid
flowchart TD
    A["HTTP request to WebFlux"] --> B["Parsed by HTTP server / reverse proxy"]
    B --> C["WebFilterChainProxy"]
    C --> D{"ServerWebExchangeFirewall"}
    D -- "Invalid" --> E["ServerExchangeRejectedHandler → typically HTTP 400"]
    D -- "Valid" --> F["Inspected/wrapped ServerWebExchange"]
    F --> G["Select matching SecurityWebFilterChain"]
    G --> H["Authentication / Authorization / CSRF ..."]
    H --> I["Router / Handler / Service"]
```

`ServerWebExchangeFirewall` has the API:

```java
Mono<ServerWebExchange> getFirewalledExchange(ServerWebExchange exchange)
```

It receives a `ServerWebExchange` and can either **reject** it with `ServerExchangeRejectedException` or return an exchange with the rules applied. `WebFilterChainProxy` uses the valid exchange to continue selecting the security filter chain and processing the request.

**Consequence:** When a request is rejected by the firewall, the controller may not be invoked yet and the `authorizeExchange(...)` rules have not yet been used to make an access decision. `HTTP 400` from the firewall differs from `HTTP 401` due to missing authentication or `HTTP 403` due to lack of authorization.

### 3.1. Do Not Bypass `WebFilterChainProxy`

Spring Security Reactive normally registers and uses `WebFilterChainProxy` when WebFlux security is enabled following the framework guide. Do not wire a few standalone security WebFilters while bypassing the proxy, because you may lose both the firewall checks and the default chain selection behavior.

Some factors sit **outside** or **before** the firewall:

- A CDN/reverse proxy may normalize or rewrite the URL before the request reaches the application.
- The HTTP server may reject syntactically invalid requests before WebFlux.
- A WebFilter operating outside `WebFilterChainProxy` may see the request at a different stage.
- Static routes or WebSocket handshakes have their own handling mechanisms after the HTTP layer; their specific path must be verified.
- If the application does not configure Spring Security properly, do not assume a firewall Bean will automatically protect every request.

**The firewall does not replace selecting the right SecurityWebFilterChain**, and it certainly does not replace service/method-level authorization when a URL can be represented in multiple ways.

## 4. Defaults of `StrictServerWebExchangeFirewall`

`StrictServerWebExchangeFirewall` is the default implementation in versions that include this Reactive firewall API. Its intent is to **reject** many suspicious requests; it should not be viewed as a URL sanitizer that will always fix any input and let the request continue.

### 4.1. Notable Request Categories

| Category | Illustrative Example | Defensive Purpose |
| --- | --- | --- |
| Unnormalized path | `/secure/../admin`, unusual `//` cases | Prevents security matchers and handlers from seeing different paths |
| Semicolon/matrix path params | `/secure;role=guest/data` | Limits sources of discrepancy in path parsing |
| URL-encoded slash | `%2F` | Prevents inconsistent path decoding between route/security selectors |
| URL-encoded period | `%2E` | Related to path traversal and inconsistent decoding |
| URL-encoded percent | `%25` | Reduces double-decoding attack surface |
| Backslash | `\` or `%5C` | Some layers may interpret it differently as a path separator |
| Null/control characters | `%00`, encoded CR/LF | Avoids requests with dangerous or inconsistent characters |
| URL containing non-printable/invalid characters | Depends on specific input | Reduces ambiguity before route matching |
| Unusual HTTP method | `TRACE` or method not in allowlist | Reduces HTTP verb tampering and Cross-Site Tracing |
| Header/parameter names and values | Control characters/undefined codepoints | Reduces request parsing ambiguity |
| Hostname | Host not in accepted list, if predicate is set | Limits certain host-related ambiguities per policy |

These are **behavior categories and examples to test**, not a promise that every illustrative input reaches the firewall intact. Netty, a servlet container (if running a different stack), a gateway, or a URI builder may reject or normalize them earlier.

### 4.2. Default HTTP Methods

According to the Spring Security Reactive firewall documentation, the default set of valid HTTP methods is:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

Tests should verify that `TRACE` is blocked, while distinguishing between:

- Firewall blocking the method: typically produces a rejection error corresponding to `400` at `WebFilterChainProxy`.
- Endpoint not supporting the method even though the firewall allows it: the handler may return `405 Method Not Allowed`.
- Spring Security authorization denying the method/path: may return `401`/`403`.
- Proxy/server forbidding the method before Spring: the status may differ and the controller never sees the request.

**Caution with `OPTIONS`:** If using CORS preflight, removing `OPTIONS` from the global allowlist can break valid requests before the CORS mechanism is processed. Do not restrict to only GET/POST when the application actually uses PUT/PATCH/DELETE/OPTIONS.

### 4.3. Semicolons and Matrix Variables

By default, `setAllowSemicolon(false)`. Some applications need matrix variables, yet semicolons are also a source of URL parsing discrepancies and can help bypass route matchers. Before allowing them:

1. Confirm that the feature **truly** needs matrix variables.
2. Verify that the router and `authorizeExchange(...)` share the same view of path/matrix params.
3. Test encoded variants, multiple segments, and requests through a proxy.
4. Consider replacing matrix params with validated query parameters.
5. Change only the **one** necessary constraint; do not disable the entire firewall.

One description in the reference mentions that path parameters are stripped for matching purposes. However, **do not rely on an example showing semicolons removed to conclude they are allowed by default**: the strict firewall *rejects* semicolons by default. If you enable `setAllowSemicolon(true)`, you must verify what path each matcher and handler in your exact version actually sees.

## 5. Basic Spring WebFlux Configuration with the Default Firewall

For Spring Security 6.4+, unless an exception is required, **keeping the default** is the preferred choice. Configure a clear `SecurityWebFilterChain`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/private/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
```

`anyExchange().denyAll()` establishes a default-deny policy for any unspecified URL. In a real application, you must add login routes, health checks, CORS preflight, or static resources permitted by policy; **do not** accidentally lock out necessary endpoints.

You do not need to manually instantiate a `WebFilterChainProxy` just to get the default firewall. Before configuring it yourself, check the version and how Spring Security already constructs the proxy in the application context.

### 5.1. Customizing the Method Allowlist via a Bean

Example with WebFlux and Spring Security **6.4+**, restricting methods at the firewall when the application only needs GET, HEAD, POST, and OPTIONS:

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
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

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

The Spring Security reference allows customizing the firewall by **exposing a Bean** of `StrictServerWebExchangeFirewall`. This Bean is used by the Reactive security infrastructure to protect exchanges when wired appropriately for the selected version.

Notes:

- This is a **global allowlist for all requests** passing through the firewall; it is not a per-URL `authorizeExchange` rule.
- If the API requires PUT/PATCH/DELETE, you must include the legitimately designed methods; otherwise, requests may be blocked even though the controller exists.
- `TRACE` must not be opened merely to "support HTTP testing".
- The example uses `HttpMethod` (the parameter type per the corresponding Javadoc); do not pass a `List<String>` if the API version you use requires `Collection<HttpMethod>`.
- If no restrictions beyond the defaults are needed, **do not define a Bean just to repeat all default values**.

## 6. Other Customizations and Security Limits

### 6.1. Controlled Semicolon Allowance

Apply only after evaluating matrix variables, routing, and security tests:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class MatrixVariableFirewallConfig {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowSemicolon(true);
        return firewall;
    }
}
```

**This is an alternative** to the Bean in section 5.1; do not declare two firewall Beans simultaneously expecting them to merge automatically. If you want to customize both methods and allow semicolons, apply both configurations **on the same instance**.

### 6.2. Hostname Control

`StrictServerWebExchangeFirewall` has `setAllowedHostnames(Predicate<String>)`. Example of restricting the hostname seen by the firewall:

```java
import java.util.Set;

var allowed = Set.of("api.example.com", "internal-api.example.com");

firewall.setAllowedHostnames(allowed::contains);
```

This is a **snippet inside a Bean configuration method**, not a standalone runnable configuration. In practice, check the `Host` value that the application receives after reverse proxies, HTTPS termination, and forwarding rules. If a gateway rewrites `Host`, the predicate must match the architecture, while **never blindly trusting `X-Forwarded-Host` from Internet clients**. Allowing a hostname does not replace identity authentication or tenant isolation.

### 6.3. Header and Parameter Predicates

The API provides the methods:

```java
setAllowedHeaderNames(Predicate<String>)
setAllowedHeaderValues(Predicate<String>)
setAllowedParameterNames(Predicate<String>)
setAllowedParameterValues(Predicate<String>)
```

By default, the strict firewall checks for defined characters and control characters in these components. When an integration sends a User-Agent header with unusual Unicode or a legacy query value containing an inappropriate character, do not immediately fix it by doing:

```java
// NOT recommended: disables nearly all validation for these groups.
firewall.setAllowedHeaderNames(value -> true);
firewall.setAllowedHeaderValues(value -> true);
firewall.setAllowedParameterNames(value -> true);
firewall.setAllowedParameterValues(value -> true);
```

Instead, identify the exact character/source causing the error, evaluate an agreed-upon encoding approach, build a predicate that allows only genuinely valid values, and add negative tests for control characters. Some headers may pass through a proxy with different encoding/charsets; inspect the actual transformation point before relaxing rules in Spring.

### 6.4. URL-Encoded Slash, Backslash, Percent, and Other Characters

The strict firewall provides self-explanatory setters such as:

```java
setAllowUrlEncodedSlash(boolean)
setAllowUrlEncodedPeriod(boolean)
setAllowUrlEncodedPercent(boolean)
setAllowBackSlash(boolean)
setAllowUrlEncodedDoubleSlash(boolean)
setAllowNull(boolean)
```

Some versions also explicitly expose setters for CR/LF and encoded separator characters in the Javadoc. **Do not enable all of them** just to accept legacy URLs. If data needs to contain a slash as part of an ID, consider using an **opaque ID**, encoding it in another format, or moving it to an appropriate query/body parameter rather than forcing `%2F` in the path and making matchers ambiguous.

Additionally, some normalization/non-printable character checks are designed with **no bypass switch** on the strict firewall. Do not assume that "relaxing a few setters" turns off all rules.

### 6.5. Options to Avoid

- `setUnsafeAllowAnyHttpMethod(true)`: disables method checking, potentially widening the attack surface for HTTP verb tampering and XST.
- `ServerWebExchangeFirewall.INSECURE_NOOP`: a **no-op** implementation that performs no checks, marked unsafe in Javadoc; do not use it to fix URL rejection errors.
- Custom firewall that always returns the exchange without checking: essentially disables the protection layer as well.
- Enabling `%2F`, `%25`, backslash, and semicolon all at once just to make one legacy endpoint work: requires route-specific evaluation and cross-layer testing before reducing protections.

A better solution is to fix the URL design or configure the proxy/parser so that valid requests have one consistent interpretation.

## 7. Handling Firewall-Rejected Requests

When a rule is violated, the firewall throws `ServerExchangeRejectedException`. `WebFilterChainProxy` uses `ServerExchangeRejectedHandler` to turn that condition into an HTTP response.

By default, according to the Spring Security Reactive firewall documentation, `HttpStatusExchangeRejectedHandler` returns **HTTP 400 Bad Request**. If the application needs to change the status per API policy, you can expose a `ServerExchangeRejectedHandler` Bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class FirewallRejectionConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);
    }
}
```

This example returns `404` instead of `400` **solely to illustrate configurability**, not as a recommendation to turn all errors into 404. Choose a status consistent with observability, API contract, and proxy behavior; do not expose internal parsing details in the response.

**Distinguishing errors:**

| Status / Situation | Possible Source | How to Distinguish |
| --- | --- | --- |
| `400` | Default firewall rejected exchange, or server failed to parse request | Check exception type in logs and whether the request reached the application |
| `401` | Missing/invalid authentication | Check Spring Security authentication entry point |
| `403` | Valid authentication but authorization/CSRF denied | Check access denied/CSRF handling |
| `404` | No matching handler, or custom rejected handler returned 404 | Cross-check firewall logs and routing |
| `405` | Handler has the route but method is unsupported | Differs from method rejected early by the firewall |
| `502`/`503` from edge | Gateway/proxy rejected upstream or infrastructure error | Follow trace before Spring |

Log **enough to diagnose without storing raw URLs/headers containing credentials**. For requests with control characters/encoded payloads, escape logged data and include request ID, rule type, status, timestamp, and processing path. Rate-limit logs for repeated requests to avoid log flooding.

## 8. How Does Reactive Differ from Servlet?

| Characteristic | Reactive / WebFlux | Servlet / Spring MVC |
| --- | --- | --- |
| Firewall interface | `ServerWebExchangeFirewall` | `HttpFirewall` |
| Strict implementation | `StrictServerWebExchangeFirewall` | `StrictHttpFirewall` |
| Request/exchange type | `ServerWebExchange` | `HttpServletRequest` / `FirewalledRequest` |
| Security proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Filter chain | `SecurityWebFilterChain` | `SecurityFilterChain` |
| Security DSL | `ServerHttpSecurity` | `HttpSecurity` |
| Rejection exception | `ServerExchangeRejectedException` | `RequestRejectedException` |
| Handler | `ServerExchangeRejectedHandler` | `RequestRejectedHandler` |
| Sync/async semantics | `Mono<ServerWebExchange>` | Servlet request/response |
| API milestone studied here | **Since 6.4** | Servlet HttpFirewall has its own history; do not apply the Reactive milestone to Servlet |

**Do not mix imports** by putting `org.springframework.security.web.firewall.StrictHttpFirewall` into a `@Bean` and expecting WebFlux to use it automatically. Reactive requires `org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall`.

Documentation may mention `DefaultHttpFirewall` or `servletPath/pathInfo` in general examples about URL normalization. Those are **Servlet** concepts; do not treat `DefaultHttpFirewall` as a direct configuration option replacing `StrictServerWebExchangeFirewall` on WebFlux. Before using any snippet from the Servlet reference, verify that the Reactive API actually exists in the project's version.

## 9. Testing the Firewall API Directly with JUnit and StepVerifier

Testing at the firewall level isolates **whether a rule rejects or allows** without depending on an HTTP server/gateway. Requires `spring-test`, `reactor-test`, and Spring Security 6.4+.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

import reactor.test.StepVerifier;

class ReactiveFirewallUnitTest {

    private final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void validGetPasses() {
        var request = MockServerHttpRequest.get("/public/ping").build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .assertNext(firewalled ->
                assertEquals(HttpMethod.GET,
                    firewalled.getRequest().getMethod()))
            .verifyComplete();
    }

    @Test
    void traceIsRejectedByDefault() {
        var request = MockServerHttpRequest
            .method(HttpMethod.TRACE, "/public/ping")
            .build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void semicolonIsRejectedByDefault() {
        var request = MockServerHttpRequest
            .get("/public;role=guest/ping")
            .build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

The test snippet above illustrates calling **the exact interface being studied**. If test code cannot construct a malformed URI because `MockServerHttpRequest`/URI builder rejects or normalizes it too early, change the testing strategy for that case; never conclude the firewall is safe merely because a mock client could not build the request.

To test a custom Bean, instantiate it with the production policy and test both directions:

- `GET` is still accepted; `TRACE` is still rejected;
- `OPTIONS`, `HEAD`, `PUT` are allowed only according to the product allowlist;
- Semicolons are rejected by default; if enabled, verify that matchers/handlers still process them accurately;
- Control characters in headers/parameters are blocked according to the design rules.

## 10. Integration Testing WebFlux via WebTestClient

`WebTestClient` bound to the application context or a test HTTP port verifies **SecurityWebFilterChain and the rejected handler**. A test that only calls the firewall directly as in section 9 does not yet confirm that the Bean is wired by Spring into `WebFilterChainProxy`.

Example application with a public test endpoint:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ProbeController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

Testing through a client wired with the WebFlux security context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class FirewallWebFluxTest {

    @Autowired WebTestClient client;

    @Test
    void normalGetIsAllowed() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void traceIsRejected() {
        client.method(HttpMethod.TRACE).uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

The `TRACE` test assumes the request reaches `WebFilterChainProxy` and the default rejected handler returns 400. With a `WebTestClient` bound to a different app context/HTTP server, the request might be rejected by a lower layer before Spring; in that case, asserting exact `400` may not apply. **Cross-check direct firewall tests, logs, and the request path** to know which layer rejected it.

If a custom handler is configured as in section 7 to return `404`, the assertion must be updated to match the chosen behavior. Tests must run with the proper version of `spring-security-web`/`spring-security-config` and with `Spring Security WebFlux` actually enabled.

### 10.1. Do Not Treat `401` or `403` as a Firewall PASS

If sending a suspicious request yields only `401`, it could mean the firewall did not recognize/see the path as expected, or the request proceeded to authentication/authorization. Inspect the exception type and ensure the test includes logic proving **the request was blocked before the handler**, not merely that the status was non-200.

## 11. Testing the Path Through Netty, Proxy, and Gateway

For path ambiguity, an HTTP client or proxy may **pre-normalize the request**. Traversal/encoded slash cases cannot be proven using a mock URI that accidentally transformed into another path.

In authorized staging environments, `curl --path-as-is` can be used to prevent `curl` from collapsing `..`:

```bash
# Use only in authorized testing environments.
curl -i --path-as-is \
  'http://localhost:8080/secure/../admin'

curl -i --path-as-is \
  'http://localhost:8080/secure//admin'

curl -i --path-as-is \
  'http://localhost:8080/secure;flag=1/admin'

curl -i --path-as-is \
  'http://localhost:8080/secure%2Fadmin'

curl -i --path-as-is \
  'http://localhost:8080/secure%252Fadmin'
```

`--path-as-is` does not guarantee that a reverse proxy, HTTP server, or framework preserves the path. The safe expectation is that the request cannot be used to access unauthorized resources; **the actual status may be 400, 404, or a gateway response** depending on where rejection occurs.

Check simultaneously:

1. The raw request target sent by the client.
2. The URL forwarded by the CDN/load balancer/proxy.
3. Logs received by Spring WebFlux; whether it was already normalized/rejected earlier.
4. Whether security matchers and controllers were executed.
5. Path rewrite/strip prefix/route matching configuration, especially if using Spring Cloud Gateway.
6. Any differences in decoding/re-encoding `%2F`, `%25`, `%2E` across layers.

**Do not test payloads on unauthorized systems**, do not send high-load requests, and do not put real credentials in URLs when testing.

## 12. Why Doesn't the Firewall Replace Authentication and Authorization?

An HTTP firewall handles **request shape and structural validity**. A completely valid path such as `/api/private/orders/123` can still leak data if the service does not verify the owner/tenant.

Example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
```

With method security and a real service, `@PreAuthorize(...)` can enforce appropriate authorization policies. For ID-based data, the service/repository must also query by principal/tenant or verify ownership before returning data. **Do not rely solely on URL matchers** because URLs can evolve as the API grows.

| Mechanism | Question It Answers | What It Does Not Solve Instead Of |
| --- | --- | --- |
| `ServerWebExchangeFirewall` | Does the request have a suspicious HTTP/path representation to block? | Whether the user is authorized to read a record |
| `SecurityWebFilterChain` | Which routes require authentication/roles at the web layer? | Per-document owner authorization |
| Reactive method security | Is the principal allowed to invoke this method? | JSON/body validation and cache policy |
| CORS/CSRF | How may browsers from other origins/with automatic cookies interact? | URL normalization and method allowlist |
| Content Security Policy/HSTS | What may the browser execute/load, and how is HTTPS enforced? | Request firewall and service authorization |
| API gateway/WAF | Does a request need edge blocking/rate limiting before origin? | In-application access control |
| HTTP Cache-Control | May a response be cached/reused? | Firewall, URL format, authorization |

An API may need all of the layers above, but each layer addresses **a distinct category of risk**.

## 13. Protection Scope and Commonly Misunderstood Limitations

### 13.1. The Firewall Is Not a Full WAF

`StrictServerWebExchangeFirewall` does not replace:

- Request body size limits, overload protection, and rate limiting;
- SQL injection/XSS validation in business logic;
- HTTP request smuggling controls at proxy/server or HTTP/1.1–HTTP/2 discrepancies;
- CORS/CSRF, cookie/session, authentication, and authorization;
- Tenant/file/record authorization;
- Secret management, TLS/HSTS, and upload content inspection.

Do not call this a "firewall protecting against all web attacks." It is **a layer for validating request shape and HTTP/path consistency** in Spring Security Reactive.

### 13.2. Only Inspects Requests the Firewall Actually Sees

If a URL is normalized or rewritten by a CDN before reaching Spring, the firewall cannot reconstruct the original raw path from modified data. If an HTTP server rejects a malformed method or header before WebFlux, there is no `ServerExchangeRejectedException` from Spring to observe. Diagnosis requires cross-layer tracing.

### 13.3. Multiple Security Chains and Default Deny

An application may have multiple `SecurityWebFilterChain` instances keyed by `securityMatcher(...)`. The firewall must be applied **before chain selection**, yet matchers must still maintain consistent policies and an explicit **catch-all**. Do not define a single chain matching only `/api/**` and leave all URLs outside the chain permitted if the product intends default-deny.

### 13.4. Version Mismatches and Outdated Examples

When an import does not exist or a method signature differs from documentation:

- Check the resolved `spring-security-web`, `spring-security-config`, and Javadoc of that exact version.
- Verify whether you are genuinely using WebFlux or accidentally pulled in `spring-boot-starter-web` creating a Servlet stack.
- Do not use `StrictHttpFirewall` as a "temporary substitute" for `StrictServerWebExchangeFirewall`.
- Do not blindly copy Servlet examples about `DefaultHttpFirewall` or `servletPath` into Reactive.
- For Spring Security prior to 6.4, do not apply the `ServerWebExchangeFirewall` code from this lesson; plan an upgrade and re-verify behavior afterward.

## 14. Implementation and Diagnostics Checklist

| Symptom | Primary Possibility | Resolution |
| --- | --- | --- |
| `ClassNotFoundException: ServerWebExchangeFirewall` | Spring Security version too old or classpath mismatch | Check dependencies; the API has a 6.4 milestone |
| `setAllowedHttpMethods(List<String>)` fails to compile | Running version's Javadoc requires `Collection<HttpMethod>` | Use `HttpMethod.GET`/`POST` and verify the signature |
| `/path;id=1` returns `400` | Strict firewall disallows semicolons by default | Fix URL design; enable only if matrix variables are truly needed |
| `PUT`/`PATCH` unexpectedly rejected | Custom method allowlist too narrow | Add needed methods, keep TRACE blocked |
| CORS preflight `OPTIONS` fails | Firewall allowlist missing OPTIONS or different CORS config | Distinguish firewall 400 from CORS 403; check both |
| URL containing `%2F` is rejected | Strict firewall blocks encoded slashes | Switch to opaque identifiers or a different URI design |
| `400` at CDN with no Spring logs | Edge/HTTP server blocked before origin | Inspect proxy/server logs and raw path |
| `400` in Spring, never enters controller | Firewall rejected or WebFlux parsing error | Check `ServerExchangeRejectedException` and trace |
| `401` instead of `400` for abnormal path | Authentication ran first or path was normalized | Check filter order and raw path received by origin |
| Created firewall Bean but behavior unchanged | Wrong Servlet/Reactive stack, Bean not applied to proxy, or different version | Verify `WebFilterChainProxy`, app context, and direct tests |
| Allowed semicolons and `securityMatcher` selects wrong chain | Path parsing/matrix variables discrepancy | Test matcher + handler on the same path; avoid overly broad relaxation |
| Disabled all method validation to support TRACE | Used `setUnsafeAllowAnyHttpMethod(true)` | Narrow allowlist to actual needs; do not open all methods |
| Unusual header name blocked | Control/undefined codepoint or proxy encoding | Investigate source, standardize encoding, minimal exception predicate |
| Fixed code but error persists only in production | Gateway/CDN parses/normalizes URL differently from staging | Compare path rewrite pipelines and run E2E tests with proxy |
| Unauthenticated user gets 403 instead of 401 | Entry point/authorization config | Distinguish from firewall rejection via logs |
| No controller logs but status 404 | Router did not match or custom rejected handler returned 404 | Enable telemetry at appropriate filter/proxy |

## 15. Recommended Test Matrix

| ID | Request / Scenario | Security Expectation |
| --- | --- | --- |
| F01 | GET `/public/ping` | Processed normally |
| F02 | TRACE `/public/ping` | Blocked by firewall or lower layer; handler does not execute |
| F03 | Valid OPTIONS preflight | Not mistakenly rejected by custom method allowlist |
| F04 | GET `/secure/../admin` | Cannot access unauthorized admin; identify rejecting layer |
| F05 | GET `/secure//admin` | Does not bypass matcher; observe normalization |
| F06 | URL containing `;` | Rejected by default; if custom allowed, authorization still holds |
| F07 | URL containing `%2F` or `%252F` | Does not shortcut security path rules |
| F08 | URL containing `%2E`/`%00` | Cannot access unauthorized data |
| F09 | Header/parameter with control character | Rejected by parser/firewall per rule |
| F10 | Disallowed Host header | Rejected by host policy if allowlist is configured |
| F11 | GET `/api/private/me` unauthenticated | Rejected by authentication/authorization, **not** by firewall |
| F12 | GET `/api/private/me` properly authenticated | Permitted according to privileges |
| F13 | Sending another user's data ID on a valid URL | Rejected by service/method authorization |
| F14 | Same path directly to origin and through gateway | No parsing/matcher mismatch |
| F15 | Multiple `SecurityWebFilterChain` instances | Each request selects the proper chain with default-deny |
| F16 | Malformed URL request handled with custom rejection status | Returns configured status, leaks no internal data |

Run both **direct firewall unit tests** and **WebTestClient integration tests**, then run an **HTTP client through a reverse proxy** to confirm the exact decode/rewrite sequence. Perform URL error tests only in authorized environments with safe logging.

## 16. Comprehensive Practice Exercise

A Spring WebFlux application has:

- `/public/**` requiring no login;
- `/api/private/**` requiring authentication;
- `/admin/**` for administrators only;
- some mobile clients sending URLs with semicolons;
- a reverse proxy sometimes rewriting `//` and `%2F`;
- an operations team that recently upgraded Spring Security from a version prior to 6.4 to the 6.5/7.x branch.

**Requirements:**

1. Identify the support milestone for `ServerWebExchangeFirewall` and explain why one must not assume this API exists in 6.0–6.3.
2. Diagram the position of `WebFilterChainProxy`, firewall, security matchers, and handlers in WebFlux.
3. Configure `StrictServerWebExchangeFirewall` to allow only the valid HTTP methods genuinely needed, keeping `OPTIONS` when CORS preflight requires it.
4. Propose how to handle clients using semicolons: prioritize changing the URL or enabling `setAllowSemicolon(true)`? What additional tests are needed?
5. Use `StepVerifier` to confirm `TRACE` is rejected while a valid `GET` is accepted.
6. Use `WebTestClient` to prove the firewall Bean and rejected handler are wired in the application.
7. Use `curl --path-as-is` to compare unnormalized URLs through origin and proxy, and explain why one cannot draw conclusions from a single 400 status.
8. Distinguish `StrictServerWebExchangeFirewall` from `StrictHttpFirewall` and `DefaultHttpFirewall` in Servlet.
9. When a completely valid URL is called by an unauthorized user, explain why the firewall cannot replace `@PreAuthorize`/resource owner checks.
10. List acceptance criteria to approve deploying firewall changes to production.

**Answer Key:** The Reactive firewall API studied here has a **6.4** milestone. Strict policy should be used by default; relax a rule only when genuinely needed, verifying authorization and path parsing across all layers. HTTP methods use the `HttpMethod` type per the running version's Javadoc. A 400 from the firewall differs from 401/403 from security; 400/404 may also come from a proxy before origin. Combining direct `getFirewalledExchange` unit tests, integration tests via `WebFilterChainProxy`, and E2E tests via the gateway is required to prove the full processing path. Even when a request is valid, admin/tenant data still requires service-level authorization checks.

## References

- [Spring Security — ServerWebExchangeFirewall, Reactive Reference](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): purpose, defaults, Bean customization, and rejected handler.
- [Spring Security 6.5 — Reactive Firewall](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/firewall.html): reference comparison on the 6.5 branch.
- [Spring Security — Javadoc ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `Since 6.4` and `getFirewalledExchange` signature.
- [Spring Security — Javadoc StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): setters and strict rules.
- [Spring Security — Javadoc WebFilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): `setFirewall` and `setExchangeRejectedHandler`.
- [Spring Security — Javadoc HttpStatusExchangeRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/HttpStatusExchangeRejectedHandler.html): default 400 and status constructor option.
- [Spring Security — WebFlux Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `SecurityWebFilterChain`, route matchers, and default-deny.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity` and `@PreAuthorize`.
- [Spring Framework — Testing WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): testing Reactive endpoints.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): risks when handling HTTP methods inconsistently.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): fundamentals on normalization and paths.
