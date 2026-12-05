# StrictServerWebExchangeFirewall in WebFilterChainProxy

## 1. Opening Scenario: Why the Firewall Must Run Before Security Chain Selection

A Spring WebFlux system has a public endpoint `GET /public/ping`, an authenticated API `/api/**`, and an administration page `/admin/**`. At the HTTP layer, the same resource can be represented using suspicious URLs such as:

- `/api/../admin/users`: path containing a parent directory segment;
- `/api//private/me`: two consecutive slashes;
- `/api;tag=1/private/me`: path parameter/semicolon;
- `/api%2Fprivate/me`: URL-encoded slash;
- `TRACE /api/private/me`: method not in the default allowlist.

If the proxy, framework router, and security chain selector interpret these representations differently, a request could be matched into an **unexpected security chain** or reach a different handler. Therefore, in modern Spring Security Reactive, `WebFilterChainProxy` applies `ServerWebExchangeFirewall` before finding a matching `SecurityWebFilterChain`. The default implementation is `StrictServerWebExchangeFirewall`, which prioritizes **rejecting unsafe requests** rather than silently normalizing them.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defense layers in Spring Security — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, session protection — for both **Servlet and Reactive**. This lesson specifically focuses on the **`StrictServerWebExchangeFirewall` mechanism inside `WebFilterChainProxy`**, including configuration placement, execution order, rejection handler, protection scope, and end-to-end WebFlux testing.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe the position of `StrictServerWebExchangeFirewall` inside `WebFilterChainProxy` and why requests must be inspected **before** security chain selection.
2. Read the Reactive flow from `getFirewalledExchange(...)`, chain selection via `matches(...)`, through `ServerExchangeRejectedHandler`.
3. Distinguish between a **firewall-rejected request**, **no matching security chain**, **authentication failure**, and **access denied**.
4. Configure the default strict firewall or a narrowly scoped exception according to the supported Spring Security version.
5. Write direct firewall tests, proxy tests, and WebFlux integration tests; verify against a real proxy/gateway.
6. Explain why the firewall does not replace authentication, authorization, CORS/CSRF, method security, session protection, or infrastructure-level request controls.

## 2. Versions and API: The Starting Point to Verify

The official Javadoc for `ServerWebExchangeFirewall` and `StrictServerWebExchangeFirewall` states **Since 6.4**. The method `WebFilterChainProxy.setFirewall(ServerWebExchangeFirewall)` also carries the **Since 6.4** milestone. However, **`WebFilterChainProxy` itself has existed since 5.0**; you must not infer that every version with the proxy has the current firewall API.

| Spring Security Version | How to Read This Lesson |
| --- | --- |
| 5.x | Do not copy this Reactive firewall API; refer to mechanisms available in the actual version |
| 6.0–6.3 | `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall` cannot be assumed to exist; the API was introduced in 6.4 |
| 6.4 | The Reactive firewall API can be used according to version; verify patch version |
| 6.5.x | Reference documentation covers `ServerWebExchangeFirewall`, strict implementation, and Bean customization |
| 7.x | Related API is present; check Javadoc for the exact minor version because signatures or behavior may change |

All Java examples below assume **Spring Security 6.4+**, Spring WebFlux, and matching dependencies. Using Spring Boot does not guarantee the exact Spring Security version if dependencies are overridden. Check the resolved dependencies in the real application before running examples.

**Note on parameter types:** The 6.5.x/7.x Javadoc for `StrictServerWebExchangeFirewall` declares:

```java
void setAllowedHttpMethods(Collection<HttpMethod> allowedHttpMethods)
```

Therefore, Java examples in this lesson use `HttpMethod.GET`, `HttpMethod.POST`, etc. Do not mechanically copy an older reference snippet passing `List<String>` if the signature in your jar requires `Collection<HttpMethod>`.

## 3. Participating Components

| Component | Role | Package / API |
| --- | --- | --- |
| `WebFilterChainProxy` | WebFilter coordinating `SecurityWebFilterChain` instances, invoking the firewall then selecting a chain | `org.springframework.security.web.server.WebFilterChainProxy` |
| `ServerWebExchangeFirewall` | Contract for inspecting and optionally wrapping the exchange | `org.springframework.security.web.server.firewall.ServerWebExchangeFirewall` |
| `StrictServerWebExchangeFirewall` | Default implementation, rejecting suspicious paths/methods/headers | `org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall` |
| `ServerExchangeRejectedException` | Signals that a request was rejected by the firewall | `org.springframework.security.web.server.firewall.ServerExchangeRejectedException` |
| `ServerExchangeRejectedHandler` | Converts rejection into an HTTP response | `org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler` |
| `HttpStatusExchangeRejectedHandler` | Implementation returning an HTTP status, defaulting to 400 | `org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler` |
| `SecurityWebFilterChain` | A set of security WebFilters and a `matches(exchange)` predicate | `org.springframework.security.web.server.SecurityWebFilterChain` |
| `ServerHttpSecurity` | DSL for building each security chain | `org.springframework.security.config.web.server.ServerHttpSecurity` |
| `ServerWebExchange` | WebFlux request, response, and context passed through WebFilters | `org.springframework.web.server.ServerWebExchange` |

Do not confuse **`WebFilterChainProxy` (Reactive)** with **`FilterChainProxy` (Servlet)**, or **`StrictServerWebExchangeFirewall` (Reactive)** with **`StrictHttpFirewall` (Servlet)**. The two stacks have different HTTP input models and filter chains.

## 4. Execution Flow Inside WebFilterChainProxy

Current Spring Security source code expresses the flow conceptually as follows:

```mermaid
flowchart TD
    A["ServerWebExchange from WebFlux"] --> B["WebFilterChainProxy.filter(exchange, chain)"]
    B --> C["firewall.getFirewalledExchange(exchange)"]
    C --> D{"Does Mono emit a valid exchange?"}
    D -- "No: ServerExchangeRejectedException" --> E["ServerExchangeRejectedHandler"]
    E --> F["Return status, default HTTP 400"]
    D -- "Yes" --> G["Iterate through SecurityWebFilterChain list"]
    G --> H["matches(firewalledExchange)"]
    H --> I{"First matching chain found?"}
    I -- "Yes" --> J["Obtain chain's WebFilters"]
    J --> K["Decorate chain and run security filters"]
    K --> L["Application handler"]
    I -- "No" --> M["Delegate to original chain without adding security filters from these chains"]
    M --> L
```

A short pseudo-code snippet, **not a verbatim copy of the source code**:

```java
// Pseudo-code to illustrate ordering, not a standalone implementation API.
firewall.getFirewalledExchange(originalExchange)
    .flatMap(checked -> {
        SecurityWebFilterChain selected =
            firstMatchingSecurityChain(checked);
        return executeSelectedFiltersOrOriginalChain(
            checked, selected);
    })
    .onErrorResume(ServerExchangeRejectedException.class,
        rejected -> rejectedHandler.handle(originalExchange, rejected));
```

Three important details:

1. **The firewall runs before chain selection.** Matchers receive the exchange that has already passed through the firewall, rather than comparing arbitrarily against an uninspected raw path.
2. **The first matching chain is used.** The list of chains is ordered; if multiple chains can match, the first selected chain determines which security WebFilters run.
3. **If no security chain matches, the proxy may still delegate to the original WebFilterChain**, **without running the security filters of any selected chain**. The firewall does not automatically turn "no matching chain" into `denyAll()`.

The third point is especially easy to overlook: a request with a normal path can be **accepted by the strict firewall** yet match no `SecurityWebFilterChain`, and then proceed to a handler without passing through the expected security filters. You must ensure a **catch-all chain** or clear route-partitioning design, and never leave sensitive areas outside Spring Security coverage.

### 4.1. The Reactive Pipeline Can Terminate Before the Handler

`getFirewalledExchange(...)` has the return type:

```java
Mono<ServerWebExchange> getFirewalledExchange(
    ServerWebExchange exchange)
```

For a valid request, the `Mono` emits an accepted exchange; for an invalid request, it emits a `ServerExchangeRejectedException` error. The proxy handles this error path via `ServerExchangeRejectedHandler`; the default status is 400. Do not treat every 400 response as a Spring firewall rejection, because the HTTP server or proxy may also reject requests earlier.

### 4.2. Original Exchange and Firewalled Exchange

The firewall can **inspect and wrap** the exchange. The reference documentation notes that certain path parameters may be stripped for matching purposes, yet the strict firewall **rejects semicolons** by default, so you must not assume a request containing `;` is always normalized and accepted.

Points to verify in the running version:

- Which exchange/path the security matcher sees.
- Which path the handler/router sees.
- Whether the proxy transforms or decodes the URL before reaching Spring.
- Whether a `setAllowSemicolon(true)` exception rule is configured.

If you decide to allow semicolons for matrix variables, you must test both **matcher and handler**, rather than seeing HTTP 200 on one URL and concluding it is safe.

## 5. What Does StrictServerWebExchangeFirewall Check?

`StrictServerWebExchangeFirewall` intentionally rejects requests that could create discrepancies between URL handling and security checks. According to the Javadoc, the key check categories include:

| Check Category | Example | Consequence to Prevent |
| --- | --- | --- |
| Disallowed HTTP method | `TRACE /api/private/me` | XST, HTTP verb tampering, or routes accepting unexpected methods |
| Unnormalized path | `/api/../admin`, `/api//private` | Matchers and routers seeing different paths |
| Non-printable path characters | Control characters / abnormal path data | Parsing ambiguity or rule bypass |
| Semicolon | `/api;v=1/private` | Matrix/path parameters altering matching |
| Encoded slash | `%2F` | Inconsistent decoding by router/gateway |
| Encoded percent | `%25` | Double decoding |
| Backslash | `\` or `%5C` | Separator discrepancies between systems |
| Encoded null, CR, LF | `%00`, `%0D`, `%0A` | Control characters / log injection or parsing ambiguity |
| Host outside allowlist | Host failing configured predicate | Limits host-based ambiguity |
| Invalid header name/value | Control/undefined characters | Request splitting or parser discrepancies |
| Invalid parameter name/value | Invalid characters in parameters | Parsing and validation discrepancies |

The indicators above represent the **check scope to understand and test**, not a guarantee that every raw request reaches Spring. Some characters are rejected or normalized earlier by Netty, the HTTP parser, or a CDN.

### 5.1. Default HTTP Methods

The default allowlist stated in the Spring Security documentation is:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

Distinguishing outcomes:

- `TRACE` is rejected by the default firewall if the request reaches the firewall.
- `POST` unsupported by a controller, yet present in the default allowlist, can reach WebFlux and return `405`, **not a firewall rejection**.
- `POST` to a CSRF-protected API without a token can return `403` due to CSRF, even though the method is valid.
- Valid `OPTIONS` may be required for CORS preflight; removing it from the allowlist will break frontend flows.
- If a gateway blocks a method before Spring, the status/trace differs from a rejection in `WebFilterChainProxy`.

### 5.2. Rules That Should Not Be Relaxed

Javadoc notes that the strict firewall **has no toggle to disable** URL normalization and non-printable URL character checks due to high risk. Certain encoded components have dedicated setters such as `setAllowUrlEncodedSlash`, `setAllowUrlEncodedPercent`, and `setAllowBackSlash`, but opening these gates can cause matchers and handlers to interpret requests differently.

Do not use:

```java
firewall.setUnsafeAllowAnyHttpMethod(true);
```

simply because one integration sends an invalid method. Likewise, do not use `ServerWebExchangeFirewall.INSECURE_NOOP` to "fix" blocked URLs. No-op bypasses the inspection layer and is unsuitable for production configuration.

## 6. Default Configuration in Spring WebFlux

When an application uses Spring Security Reactive 6.4+ with standard configuration, `WebFilterChainProxy` uses `StrictServerWebExchangeFirewall` by default. There is no need to create a custom Bean merely to obtain default behavior.

Example security chain for a demonstration application:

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
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
```

In this example, **one chain applies to exchanges within its scope** and `anyExchange().denyAll()` denies unpermitted URLs. In a multi-chain application, a final fallback chain or clear protection strategy is still required.

### 6.1. Why Avoid Manually Creating WebFilterChainProxy Unnecessarily?

Spring Security integration normally registers `WebFilterChainProxy` from the application's `SecurityWebFilterChain` beans. Manually replacing the entire proxy or registering another `WebFilterChainProxy` can:

- Omit some security chains or alter their ordering;
- Override firewall/rejected handler configuration;
- Add duplicate filter layers;
- Break the built-in Reactive security enablement mechanism.

Normally, to customize the **firewall**, expose a `StrictServerWebExchangeFirewall` Bean as documented; to customize **security rules**, declare `SecurityWebFilterChain` beans. Only build the proxy manually if you truly control framework-level integration and understand the full impact.

## 7. Customizing StrictServerWebExchangeFirewall via a Bean

The Spring Security Reactive reference guides exposing `StrictServerWebExchangeFirewall` as a Bean for use by the security infrastructure.

### 7.1. Restricting HTTP Methods While Accounting for OPTIONS

Example when an application only needs GET, HEAD, POST, and OPTIONS:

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

In versions with the `Collection<HttpMethod>` signature, you must pass `HttpMethod` enum/class values, **not strings `"GET"`/`"POST"`** from examples targeting another version.

This example intentionally blocks PUT/PATCH/DELETE globally. If a real API needs those methods, keep the default allowlist or include them. An HTTP firewall allowlist **differs from** method-specific authorization inside a `SecurityWebFilterChain`: a method eliminated early by the firewall never reaches the route authorization check layer.

### 7.2. Matrix Variables and Semicolons

When matrix variables are genuinely required, you can configure:

```java
@Bean
StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
    var firewall = new StrictServerWebExchangeFirewall();
    firewall.setAllowSemicolon(true);
    return firewall;
}
```

This is an **alternative to the Bean in section 7.1**; do not declare two Beans expecting the framework to merge setters automatically. If both changes are needed, configure them **on the same instance**.

Risks:

- On paths containing path parameters, routers and matchers may not process them identically.
- A proxy may strip or alter `;name=value` segments before reaching Spring.
- A public `/assets/**` rule and a private `/admin/**` rule may be misselected if the request path is interpreted differently.
- Behavior may change across versions when path matching algorithms are upgraded.

Therefore, whenever possible, prefer query parameters/opaque IDs over allowing semicolons. If relaxed, real URL tests through the proxy and security chains are mandatory.

### 7.3. Host and Header/Parameter Controls

Key setters:

```java
firewall.setAllowedHostnames(host -> host.equals("api.example.com"));
firewall.setAllowedHeaderNames(name -> /* Evaluated predicate */ true);
firewall.setAllowedHeaderValues(value -> /* Evaluated predicate */ true);
firewall.setAllowedParameterNames(name -> /* Evaluated predicate */ true);
firewall.setAllowedParameterValues(value -> /* Evaluated predicate */ true);
```

The snippet above **only illustrates method signatures**. `return true` lambdas for headers/parameters **must not be used as-is in production** because they relax or disable many default checks. In practice, use appropriate allowlist/validation predicates and keep control-character checks; only grant narrow exceptions when compatibility with a trusted client is required.

`setAllowedHostnames(...)` must align with the load balancer and gateway architecture, avoiding blind trust in client-supplied `X-Forwarded-Host` if the proxy has not sanitized forwarded headers. Host checks do not replace tenant-based authorization.

## 8. Handling Firewall-Rejected Requests

In the `WebFilterChainProxy` flow, rejection is represented by `ServerExchangeRejectedException` and handled through `ServerExchangeRejectedHandler`. The default handler is `HttpStatusExchangeRejectedHandler`, returning **HTTP 400 Bad Request**.

Status/behavior can be changed via a Bean if a specific API contract requires it:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class ReactiveFirewallRejectionConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler() {
        return new HttpStatusExchangeRejectedHandler(HttpStatus.BAD_REQUEST);
    }
}
```

This example returns the default status to demonstrate the Bean mechanism; applications do not need to declare this Bean unless customization is required.

An example changing `400` to `404` may be applied for policies wanting to limit disclosure of rejection reasons, though observability and API contracts must be evaluated rather than automatically converting every error to 404.

### 8.1. Do Not Confuse Status Codes

| Status | Possible Source | Testing Meaning |
| --- | --- | --- |
| `400` | Firewall reject, Netty/parser reject, gateway reject | Tracing is needed to pinpoint the exact layer |
| `401` | Authentication entry point denied | Does not prove the firewall ran or rejected |
| `403` | Access denied or CSRF | Request may have validly passed the firewall |
| `404` | No matching handler or custom rejected handler | Check exception logs/route matching |
| `405` | Handler does not support method | Differs from method blocked early by the firewall |
| `502`/`503` | Proxy/upstream error | Do not assume this is the Spring firewall |

For requests with malicious paths/headers, logs must escape abnormal values and avoid recording raw credentials, CR/LF, or unbounded payloads. Logging request ID, rule category, status, and handling layer is sufficient for most diagnostics.

## 9. Multiple SecurityWebFilterChain Configurations

Multiple chains are commonly needed when stateless APIs and session-based web logins coexist in the same application:

- An API chain matching only `/api/**` and configured with bearer authentication.
- A website chain using sessions/cookies and form login.
- A final catch-all chain with a clear default policy.

**The firewall does not decide API/web partitioning.** It inspects the exchange first, then `WebFilterChainProxy` picks **the first chain whose `matches(...)` returns true**. The order and match scope of the chains determine which filters run.

### 9.1. A Flawed Design Example

Pseudocode:

```text
SecurityWebFilterChain #1 only matches /api/**
No chain for /admin/**
No catch-all chain

GET /admin/users with a valid path
  -> Strict firewall accepts
  -> No security chain matches
  -> WebFilterChainProxy delegates onward
  -> If an /admin/users handler exists with no other protection,
     it can be invoked without running the intended security filters
```

This is a **security chain configuration vulnerability**, not a strict firewall bug. Use `anyExchange().denyAll()` in a **final catch-all chain** or ensure every protected request matches a chain with explicit rules.

### 9.2. Why Does Chain Ordering Matter?

If an overly broad public chain is placed before an admin chain, a request may match the public chain and skip the admin filters. Fix this by ordering from most specific to most general, preventing public matchers from covering private routes, and adding integration tests proving:

1. Public requests use the permitted chain.
2. Private API requests without a token are denied.
3. Admin requests lacking the required role are denied.
4. Unexpected routes are denied.
5. Unusual URLs do not cause requests to fall through to a less restrictive chain.

## 10. Testing StrictServerWebExchangeFirewall Directly

Use `StepVerifier` to test firewall behavior in isolation without an HTTP server or gateway:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class StrictReactiveFirewallTest {

    final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void validGetPasses() {
        var request = MockServerHttpRequest.get("/public/ping").build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .assertNext(checked ->
                assertEquals(HttpMethod.GET,
                    checked.getRequest().getMethod()))
            .verifyComplete();
    }

    @Test
    void traceIsRejected() {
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
            .get("/public;tag=1/ping")
            .build();
        var exchange = MockServerWebExchange.from(request);

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

This test proves what **the firewall object** blocks, but does not yet prove Spring Boot/WebFlux is injecting that exact instance into `WebFilterChainProxy`. Nor does it prove Netty or a gateway preserves the raw request target as the mock test does.

If the mock request builder rejects/normalizes an unusual URI before reaching the firewall, record that tool limitation; do not conclude Spring rejected the original raw path.

## 11. Testing WebFilterChainProxy Directly

You can verify **firewall rejection before the downstream chain runs** using a minimal proxy and a simulated security chain. This is a unit test for `WebFilterChainProxy`, **not** a production Spring Boot configuration:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.WebFilterChainProxy;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.server.WebFilterChain;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebFilterChainProxyFirewallTest {

    @Test
    void rejectedMethodNeverReachesDownstream() {
        SecurityWebFilterChain emptySecurityChain = new SecurityWebFilterChain() {
            @Override
            public Mono<Boolean> matches(
                    org.springframework.web.server.ServerWebExchange exchange) {
                return Mono.just(true);
            }

            @Override
            public Flux<org.springframework.web.server.WebFilter> getWebFilters() {
                return Flux.empty();
            }
        };

        WebFilterChainProxy proxy =
            new WebFilterChainProxy(emptySecurityChain);

        AtomicBoolean downstreamCalled = new AtomicBoolean(false);
        WebFilterChain downstream = exchange -> {
            downstreamCalled.set(true);
            return Mono.empty();
        };

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        StepVerifier.create(proxy.filter(exchange, downstream))
            .verifyComplete();

        assertEquals(HttpStatus.BAD_REQUEST,
            exchange.getResponse().getStatusCode());
        assertFalse(downstreamCalled.get());
    }
}
```

If the test passes, the proxy handled the rejection and did not invoke downstream in this case. However, it does not prove all production Beans/chains are wired properly. Run an ApplicationContext test as shown in the next section.

### 11.1. Also Test the Case Where No Chain Matches

An additional test should have `SecurityWebFilterChain.matches(exchange)` return `Mono.just(false)`, send a **valid** request, and confirm downstream is called. This demonstrates that:

- The firewall allowed the request through;
- No chain matched;
- The proxy may delegate onward;
- **There is no default authorization guarantee** unless the application configures a catch-all security chain or another protection layer.

This is critical when writing multiple `SecurityWebFilterChain` beans with `securityMatcher(...)`.

## 12. Integration Testing WebFlux with WebTestClient

Sample application with a public endpoint:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PingController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

If using the custom configuration from section 7.1 (allowing GET/HEAD/POST/OPTIONS but **not** PUT), the following test verifies whether the firewall Bean is applied in the application context:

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
    void publicGetStillWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void putRejectedByCustomFirewall() {
        client.put().uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

Because `PUT` is in the **default allowlist**, testing `400` here helps detect the custom policy at the firewall level. However, an HTTP server, reverse proxy, or test client sometimes blocks requests before Spring; to confirm the exact rejection point, combine logs/traces or directly test `getFirewalledExchange(...)` with the same Bean.

If no custom allowlist is configured, replace the `PUT` test with a method rejected by default such as `TRACE`, provided the test stack can send it to the firewall. With Spring Security form login/session, certain methods may return `403` from CSRF if **not blocked by the firewall**; do not confuse the two statuses.

### 12.1. When Testing a Custom Rejected Handler Result

If exposing a `ServerExchangeRejectedHandler` Bean that returns `404`, adjust assertions accordingly. Also confirm the handler logs safely and the response contains no raw request target or internal exception messages. Never assert merely "not 200", because the request could have been denied at a completely different layer.

## 13. Traversing Reverse Proxies, Gateways, and Netty

WebFlux typically runs on Reactor Netty or another runtime. In front of it may sit a CDN, load balancer, Nginx, or Spring Cloud Gateway. These layers can decode, normalize, rewrite, or reject requests before they reach `WebFilterChainProxy`.

Test examples on an authorized staging environment:

```bash
curl -i --path-as-is \
  'http://localhost:8080/api/../admin/users'

curl -i --path-as-is \
  'http://localhost:8080/api//private/me'

curl -i --path-as-is \
  'http://localhost:8080/api;mode=1/private/me'

curl -i --path-as-is \
  'http://localhost:8080/api%2Fprivate/me'

curl -i --path-as-is \
  'http://localhost:8080/api%252Fprivate/me'
```

`--path-as-is` prevents the client from stripping `..` before sending; **it does not guarantee** Netty, a proxy, or a gateway preserves the request-target. You must compare:

1. The URL sent by the HTTP client over the network.
2. The URL/protocol forwarded by the CDN, reverse proxy, or gateway to the application.
3. The path/headers Spring actually sees.
4. Whether the firewall rejected with `ServerExchangeRejectedException`.
5. Which security chain matched and which handler was invoked if the request was valid.
6. Whether any URL appears differently between the security layer and the router.

### 13.1. Do Not Rely Solely on Status 400

A request returning `400` at the edge may never have reached the application. To test `StrictServerWebExchangeFirewall`, compare direct API tests, `WebTestClient` tests, and proxy tests. To verify there is no auth bypass, verify that **sensitive resources cannot be accessed without authorization**, whether the final status is 400, 404, 401, or 403 depending on the layer.

### 13.2. Host Header and Forwarded Headers

If `setAllowedHostnames(...)` is enabled, the `Host` received by the application may have been altered by the proxy. Establish a consistent trust policy for forwarded headers and avoid accepting `X-Forwarded-Host` from untrusted clients. A host allowlist does not automatically prevent tenant data leaks if the service skips authorization or uses `Host` as an unverified tenant ID.

### 13.3. Do Not Let WebSockets or Special Features Bypass Protection

If the application has WebSockets, SockJS, or dedicated gateway routes, verify that HTTP handshakes and related URLs **actually traverse the intended security infrastructure**. Do not assume every protocol upgrade, static file handler, or internal route automatically runs through the same proxy if the architecture configures custom WebFilters.

## 14. How the Reactive Firewall Differs from Other Protection Layers

| Mechanism | What Does It Control? | What It Cannot Replace |
| --- | --- | --- |
| `StrictServerWebExchangeFirewall` | Suspicious paths, methods, headers, parameters | Authentication/authorization and request body validation |
| `WebFilterChainProxy` | Organizes security chains, applies firewall, and selects chain | Record/tenant permissions if the service lacks checks |
| `SecurityWebFilterChain` | Configured authentication, authorization, CSRF, CORS, headers | Edge controls at CDN/gateway outside Spring |
| Reactive method security | Permissions at service/method level | HTTP parser/gateway normalization |
| Edge/WAF HTTP firewall | Blocking and rate-limiting traffic before origin | Application-level authorization |
| CSP and `X-Content-Type-Options` | Reduces risks of browser misinterpreting/executing content | Path normalization and HTTP verb validation |
| HSTS/HTTPS | Protects transport channel and prevents downgrades | Does not determine valid route/tenant |
| `Cache-Control: no-store` | Prevents HTTP caches from storing sensitive responses | Does not stop path traversal or origin leaks |
| Session/CSRF/CORS | Session management and browser permissions to mutate/read responses | Does not block encoded slashes before route matchers |

A **syntactically valid** request like `GET /api/documents/123` must still check whether the principal has permission to view document 123. This is why Spring Security encourages method security and default-deny in route security rather than relying solely on URL patterns.

## 15. Troubleshooting Real-World Incidents

| Symptom | Suspected Cause | Resolution |
| --- | --- | --- |
| `StrictServerWebExchangeFirewall` missing in IDE | Spring Security prior to 6.4, dependency mismatch, or wrong stack | Check resolved version and artifacts |
| Custom Bean declared but `PUT` is still processed | Bean not wired, running Servlet stack, or manually constructed proxy | Inspect `WebFilterChainProxy`, direct and integration tests |
| Valid `POST` returns `403` | Blocked by CSRF/security rule rather than necessarily the firewall | Check exception and request pipeline |
| `TRACE` returns `400` with no Spring logs | Netty/gateway may have rejected it earlier | Compare origin and edge traces |
| Semicolon path is rejected | Strict default disallows semicolons | Redesign URL; if relaxed, test matcher/router |
| `%2F` path fails | Encoded slash blocked or normalized by proxy/server | Use opaque IDs or fix URL design |
| Valid path request reaches handler without auth | No chain matched or public rule is too broad | Add catch-all chain/default deny; check chain order |
| Admin API uses public chain | Chains registered in wrong order or matcher too broad | Order from specific to general, test chain selection |
| `401` mistaken for firewall rejection | Authentication failure differs from rejection | Classify via logs/status/exception |
| Custom rejected handler returns `404` like missing route | Custom status obscures error source | Attach trace ID, metrics, and exception type |
| Matrix variables work in dev but fail behind proxy | Gateway modifies path/semicolons | Compare request-target before/after proxy and matcher |
| CORS preflight fails after adding method allowlist | Missing `OPTIONS` | Update allowlist + test CORS in proper order |
| Header from legacy client is blocked | Character predicate rejects a value | Evaluate source/encoding and relax minimally |
| Errors appear after upgrade | Behavior/API/matcher or proxy config changed | Pin version, run abnormal URL test suite before deploy |
| Private file accessed via normal URL | Missing object-level authorization | Check service methods and tenant scope, not just firewall |

Recommended debugging workflow: **(1)** verify version; **(2)** reproduce directly against the firewall; **(3)** test with `WebTestClient`; **(4)** test the exact path through Netty/proxy; **(5)** classify 400/401/403/404/405; **(6)** compare security matchers and handlers; **(7)** apply the smallest fix and re-run the full test suite.

## 16. Pre-Deployment Regression Matrix

| ID | Request | Expectation |
| --- | --- | --- |
| R01 | GET `/public/ping` | 200 per contract |
| R02 | TRACE `/public/ping` | Rejected by firewall or lower layer; handler not called |
| R03 | PUT `/public/ping` with custom allowlist excluding PUT | If it reaches Spring firewall, 400 |
| R04 | Valid OPTIONS CORS preflight | Not mistakenly blocked by custom method allowlist |
| R05 | Path with `../` | Does not bypass security matcher |
| R06 | Path with `//` | Does not select a less-protected chain |
| R07 | Path with `;` | Rejected by default; if allowed, matching must be consistent |
| R08 | Path with `%2F` / `%25` | Does not bypass private URL controls |
| R09 | Abnormal header/control value | Properly checked by parser/firewall |
| R10 | Host outside allowlist if enabled | Rejected per policy |
| R11 | GET `/api/private/me` anonymous | Cannot read data, appropriate auth entry point |
| R12 | GET admin lacking role | Denied by authorization |
| R13 | Valid path matching no specific chain | Catch-all chain applies default deny |
| R14 | Multiple competing chains matching | Selects proper chain by order |
| R15 | Request from CDN/gateway with encoded URL | No bypass due to decode/rewrite discrepancies |
| R16 | Custom rejected handler | Returns proper status and logs safely |

Do not turn an abnormal request into high load or fuzz the entire system to verify these invariants. Run tests within authorized scope using dummy data, and retain only safe results/traces.

## 17. Comprehensive Practice Exercise

A Spring WebFlux application running Spring Security 6.5+ has:

- public `GET /public/ping`;
- authenticated `GET /api/private/me`;
- `/admin/**` requiring an admin role;
- two `SecurityWebFilterChain` beans registered for API and public routes, **without a catch-all chain**;
- a reverse proxy forwarding URLs containing multiple slashes and `;` path segments;
- an operations team wanting to allow only GET and POST while forgetting CORS preflight OPTIONS.

**Tasks:**

1. Diagram the sequence `WebFilterChainProxy → StrictServerWebExchangeFirewall → matches → selected filters → handler`.
2. Explain why a valid URL matching no chain can still reach a handler and why the firewall is not default-deny authorization.
3. Propose a catch-all security chain or equivalent coverage strategy, ensuring `/admin/**` is not skipped.
4. Write a `StrictServerWebExchangeFirewall` Bean with a method allowlist matching the real API and CORS needs; use `HttpMethod` matching the Javadoc type.
5. Write a `StepVerifier` test where GET passes and TRACE fails, plus a `WebTestClient` test proving the Bean configuration is applied.
6. Test `/api/../admin` and `/api;flag=1/private` directly at origin and behind the reverse proxy; explain why a single `400` does not identify the rejecting layer.
7. If matrix variables are required, evaluate when to enable `setAllowSemicolon(true)` and which regression tests are necessary.
8. Propose a rejected handler and telemetry setup that avoids leaking tokens, payloads, or raw malicious URLs.
9. Distinguish service authorization errors, chain selection errors, and firewall errors when Alice's document is accessed by Bob.
10. List regression cases to re-run after upgrading Spring Security or changing proxy rewrite rules.

**Answer Guide:** The firewall checks requests before chain selection, but does not authorize valid URLs. Having no matching chain can lead to delegation without running security filters, so explicit coverage/default-deny is required. Customizing the method allowlist must account for `OPTIONS`, and must not enable `setUnsafeAllowAnyHttpMethod(true)`. For path ambiguity, prefer rejection and fix URLs/proxy to unify parsing. Firewall unit tests, proxy tests, and E2E tests through the proxy are all needed; ultimately, the service must still enforce per-record/tenant permissions.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall Reference](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): firewall role, strict defaults, Bean customization, and rejected handler.
- [Spring Security — Javadoc WebFilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): `setFirewall`, `setExchangeRejectedHandler`, and filter chain delegation.
- [Spring Security — Javadoc ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): `getFirewalledExchange` and interface introduced since 6.4.
- [Spring Security — Javadoc StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): available rules and setters.
- [Spring Security — Javadoc ServerExchangeRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerExchangeRejectedHandler.html): rejection handling.
- [Spring Security — Source WebFilterChainProxy](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/server/WebFilterChainProxy.java): `filter` flow and `SecurityWebFilterChain` selection.
- [Spring Security — WebFlux Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): matchers, `denyAll`, and security routes.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): service-level access control.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebTestClient and authentication testing.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): testing WebFlux applications.
- [OWASP — HTTP Verb Tampering](https://owasp.org/www-community/attacks/HTTP_Verb_Tampering): method handling risks.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): path normalization and parsing ambiguity.
