# Availability of the Reactive HTTP Firewall Across Supported Versions

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Focus:** Determining **from which Spring Security version** an HTTP firewall can be used for Spring WebFlux, properly configuring `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall`, testing dangerous requests, and ensuring CSRF, CORS, security headers/CSP/HSTS, authorization, and sessions are not conflated with the firewall.  
> **Reference date:** 2026-11-26. Spring Security Javadoc states `Since: 6.4` for `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, and `WebFilterChainProxy.setFirewall(...)`. Differences introduced in the 7.x line should be verified against your **exact runtime version**.

## 1. What problem does the Reactive HTTP firewall solve?

Suppose a WebFlux application exposes `GET /admin/reports` requiring the `ADMIN` role. Regular users cannot access this path. However, a client can attempt URL variants:

```text
/admin/reports
/admin//reports
/admin/../public
/admin%2Freports
/admin;mode=x/reports
/admin%5Creports
```

If the reverse proxy, HTTP server, Spring Security matchers, and WebFlux router **do not interpret paths identically**, a request might pass security under one interpretation yet get routed to a different handler. An HTTP firewall reduces that mismatch risk: **rejecting structurally dangerous or disallowed requests before they traverse security filters and URL authorization rules**.

The same issue arises with HTTP methods (`TRACE`, exotic methods), header names/values, and query-parameter names/values containing unusual characters. The firewall **does not authenticate users** and **does not make ADMIN/USER authorization decisions**. It guards the *HTTP request interpretation boundary*, forming a foundation for subsequent defense layers.

### Learning outcomes

After this lesson, you can:

1. Pinpoint the **Spring Security 6.4** milestone and distinguish pre-6.4 WebFlux from versions with the official firewall API.
2. Explain the relationship between `ServerWebExchangeFirewall`, `WebFilterChainProxy`, `SecurityWebFilterChain`, and `ServerHttpSecurity`.
3. Know which categories of requests the default `StrictServerWebExchangeFirewall` blocks and how it emits error responses.
4. Create a firewall bean with an `HttpMethod`-typed allowlist while avoiding switches that disable protection.
5. Distinguish HTTP 400 from the firewall, HTTP 401 from authentication, HTTP 403 from CSRF/authorization, and HTTP 404/405 from routing.
6. Test the firewall both standalone and through `WebTestClient`/real HTTP proxies rather than relying on status codes alone.
7. Maintain CSRF, CORS, CSP/HSTS, sessions, and method security across Reactive/Servlet according to the right web stack.

## 2. Support matrix: from 6.4 onward

| Spring Security line | Reactive HTTP firewall status | What to do during deployment |
| --- | --- | --- |
| **5.x** | WebFlux Security has `WebFilterChainProxy` and auth/authz filters, but **lacks the new 6.4 `ServerWebExchangeFirewall` API** | Do not copy new imports/classes; defend via normalization at server/ingress, canonical routes, and authorization; plan a compatible upgrade |
| **6.0–6.3** | No `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall` per Javadoc `Since 6.4` | Do not add beans unsupported by the version; inspect resolved JARs |
| **6.4** | **Includes** `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, `ServerExchangeRejectedException`/handler, and `WebFilterChainProxy.setFirewall(...)` | Can configure the Reactive firewall; APIs carry `Since 6.4` |
| **6.5** | Retains Reactive firewall; reference guide documents Strict defaults and custom beans | Test malformed requests; add `ServerExchangeRejectedHandler` only with a clear requirement |
| **7.0–7.1** | Continues Reactive firewall support with matching APIs | Verify WebFlux/security chain configs and Spring Framework/Boot compatibility |
| **7.2** | Continues firewall; *What's New* notes a change in handling **non-canonical casing** of HTTP methods | Do not keep tests assuming lowercase `get` is always rejected by the Strict firewall; verify framework canonicalization |

**Source verifying the 6.4 milestone:** Official Javadocs for [`ServerWebExchangeFirewall`](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html), [`StrictServerWebExchangeFirewall`](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html), and [`WebFilterChainProxy` 6.4](https://docs.spring.io/spring-security/site/docs/6.4.5/api/org/springframework/security/web/server/WebFilterChainProxy.html). All document `Since: 6.4` on the relevant APIs.

**Distinguish two statements:** "Spring Security WebFlux has existed since 5.x" is true, yet that does **not** mean the public `StrictServerWebExchangeFirewall` API existed in 5.x. This lesson focuses on the availability of the **official Reactive firewall since 6.4**, without denying earlier HTTP protection mechanisms.

### 2.1. Do not guess versions from a BOM snippet or blog post

To verify whether a project has the new API, inspect the **resolved dependencies**:

```text
spring-security-web
spring-security-config
spring-webflux / spring-web
spring-boot dependencies/BOM
JDK and runtime container actually used
```

If your IDE cannot resolve `org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall`, the project may still resolve `spring-security-web` older than 6.4. Never swap in a lone Security 7 JAR inside an older Spring Boot/Spring Framework build just to import the class. Use a Boot-managed or verified compatible stack and upgrade along an orderly roadmap.

If documentation URLs show "6.2.x" due to unusual mirrors/redirects, do not infer release milestones from the URL path; **Javadoc `Since`, resolved API artifacts, and release notes** are the authoritative source.

## 3. Where does the firewall sit in the WebFlux pipeline?

```text
HTTP client
     |
     v
CDN / reverse proxy / ingress
   (may rewrite or normalize URI)
     |
     v
Reactor Netty / HTTP server / WebFlux
     |
     v
Spring Security WebFilterChainProxy
     |
     +--> ServerWebExchangeFirewall
     |      default: StrictServerWebExchangeFirewall
     |         |
     |         +--> suspicious request -> REJECT
     |         |                           |
     |         |              ServerExchangeRejectedHandler
     |         |              default HTTP 400
     |         |
     |         +--> valid request -> inspected ServerWebExchange
     |
     v
Select first matching SecurityWebFilterChain:
   @Order(1) /api/**   or   @Order(2) fallback
     |
     v
CSRF / CORS / authentication / authorization / headers ...
     |
     v
Handler / RouterFunction / controller
```

Key API names and roles:

| Name | Package | Role |
| --- | --- | --- |
| `ServerWebExchangeFirewall` | `org.springframework.security.web.server.firewall` | Interface to validate/wrap `ServerWebExchange` |
| `StrictServerWebExchangeFirewall` | Same package | Default implementation rejecting many suspicious requests |
| `ServerExchangeRejectedException` | Same package | Exception thrown when a request violates the firewall |
| `ServerExchangeRejectedHandler` | Same package | Converts a rejected exchange into an HTTP response |
| `HttpStatusExchangeRejectedHandler` | Same package | Handler returning an HTTP status, defaulting to 400 |
| `WebFilterChainProxy` | `org.springframework.security.web.server` | Integrates the firewall and dispatches `SecurityWebFilterChain` instances |
| `SecurityWebFilterChain` | `org.springframework.security.web.server` | Set of WebFilters and matcher for one chain |
| `ServerHttpSecurity` | `org.springframework.security.config.web.server` | DSL building `SecurityWebFilterChain` |

Since Spring Security 6.4, `WebFilterChainProxy.setFirewall(ServerWebExchangeFirewall)` is the integration hook, and modern docs support **exposing a bean** of type `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall` for Spring Security to pick up.

### 3.1. The firewall is not `pathMatchers`

`authorizeExchange(a -> a.pathMatchers("/admin/**").hasRole("ADMIN"))` enforces roles; it evaluates permissions **only once a request enters the chain and passes the firewall**. The firewall has no notion of `ROLE_ADMIN`, contains no per-handler authorization logic, and does not guarantee every endpoint has proper authorization rules.

Similarly, if `securityMatcher("/api/**")` matches only a narrow chain without a fallback, a URL outside all chains may receive no Spring Security protection. For reliable coverage, define a fallback chain and test paths through your reverse proxy.

### 3.2. One firewall, multiple security chains

`WebFilterChainProxy` typically manages the list of `SecurityWebFilterChain` beans and runs the firewall at the proxy level, **before chain selection**. Defining two chains does not automatically run two different firewalls per route. Do not try to create a "lenient" firewall for `/public/**` and a "strict" one for `/admin/**` by registering two beans of the same type expecting Spring to pick by URL.

If a URL-specific exception is genuinely unavoidable, design controlled request normalization/policy at the gateway/server and a carefully reviewed custom firewall, rather than skipping dangerous-path checks on public endpoints: public URLs can still touch shared routers, static handlers, or common middleware.

## 4. What does the default Strict firewall block?

Spring Security catalogs the risk categories in its Javadoc and reference guide. Final behavior can depend on whether the proxy and HTTP server **already rejected or decoded the request before it reached the firewall**.

| Input category | Example | Risk |
| --- | --- | --- |
| Unnormalized paths | `/admin/../public`, `/admin//report` | Router and matcher interpret paths differently |
| Semicolons / matrix segments | `/admin;role=x/report` | Path parameters alter perceived segments |
| Encoded slashes | `/admin%2Freport` | One layer sees 1 segment, another sees 2 segments |
| Backslashes | `/admin%5Creport` | Some components treat `\` as a path separator |
| Encoded percent signs | `/admin%25report` | Double decoding / inconsistent URL encoding |
| Null or control characters | `%00`, encoded CR/LF | Parser/header injection and normalization ambiguity |
| Disallowed HTTP methods | `TRACE` or off-allowlist methods | Cross-Site Tracing, verb tampering |
| Invalid header names/values | Control chars or invalid Unicode code points | Parser inconsistency, spoofing |
| Unusual parameter names/values | Names/values containing policy-banned characters | Ambiguous parsing and unexpected input handling |
| Disallowed hostnames (if configured) | Host failing custom allowlist | Mismatch with routing/redirect logic |

`StrictServerWebExchangeFirewall` disallows semicolons by default; `setAllowSemicolon(true)` exists, yet it **relaxes a defense** rather than being a routine fix for 404/403 errors. Enable it only after proving the app truly needs matrix variables and verifying proxy, server, and matchers parse them uniformly.

### 4.1. Default HTTP methods

Default allowlist in the reference guide:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

Because `OPTIONS` is permitted by default, **do not accidentally drop it** when narrowing the allowlist if an SPA needs CORS preflights. Allowing only GET/POST may suit certain apps, yet will block PUT/PATCH/DELETE and can break preflights if `OPTIONS` is forgotten.

For **Spring Security 7.2**, *What's New* notes a change: Spring Framework's `HttpMethod.valueOf` normalizes case, so a request with non-canonical lowercase `get` may be treated as `GET` and **no longer rejected by the Strict firewall solely for casing**. Test authors and custom `ServerExchangeRejectedHandler` implementations should not assume every version returns the same status for such requests. Nor should that normalization change be mistaken for permitting dangerous methods.

### 4.2. Do not confuse "normalize" with "reject"

A strict firewall **rejects** unnormalized URLs to prevent components from interpreting paths differently. Do not switch to an "accept every URI and try to clean it up" strategy without an end-to-end contract across ingress, router, and authorization.

When an HTTP server rejects an encoded slash before Spring Security runs, the result may be a server 400; if a proxy already rewrote or decoded the URL, the firewall only sees the transformed version. Hence **a bare 400 status does not prove which layer blocked the request**; inspect responses, logs, and the exact request seen by the application.

## 5. Configuring Reactive in WebFlux apps from Security 6.4+

A Spring WebFlux app normally declares a `SecurityWebFilterChain` bean via `ServerHttpSecurity`. When default firewall policy suffices, **you do not need to declare a `StrictServerWebExchangeFirewall` bean manually**: supported versions already use the strict firewall by default.

### 5.1. Keep the default firewall, configure normal HTTP protection layers

```java
package com.example.protection.reactive;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain defaultChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(a -> a
                .pathMatchers(HttpMethod.GET, "/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

This example uses form login and cookie sessions to show **CSRF stays enabled**; if your app is a Bearer-only API, design the chain and authentication per threat model instead of copying `formLogin`. Test `CSP` against real frontend assets; Spring Security does not add a default CSP. HSTS is emitted per header config and HTTPS detection; verify through public TLS when behind a proxy.

Things you must **not** infer from this snippet:

- Absence of `.httpFirewall(...)` on `ServerHttpSecurity` does not mean the firewall is off.
- `anyExchange().authenticated()` does not replace the firewall and does not ensure admin endpoints require `ADMIN`.
- `permitAll()` on public GETs still runs HTTP security filters; POSTs to public paths can still require a CSRF token.
- `@EnableWebFluxSecurity` and `SecurityWebFilterChain` differ from Servlet's `@EnableWebSecurity`/`SecurityFilterChain`.

### 5.2. Customizing with a firewall bean from the right package

If application policy genuinely allows only GET/HEAD/POST and CORS preflight OPTIONS, you can **narrow the HTTP method allowlist**:

```java
package com.example.protection.reactive;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
public class ReactiveFirewallConfiguration {

    @Bean
    StrictServerWebExchangeFirewall reactiveHttpFirewall() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS
        ));

        // Keep strict defaults for path encoding and semicolons.
        return firewall;
    }
}
```

Key points:

1. Requires **Spring Security 6.4+**, as `StrictServerWebExchangeFirewall` was introduced there.
2. In Javadoc, `setAllowedHttpMethods` accepts `Collection<HttpMethod>`, so pass `HttpMethod.GET`, not arbitrary strings.
3. This example **restricts methods**: PUT/PATCH/DELETE are rejected by the firewall even if a controller maps them. If your REST API needs those methods, **do not use this exact config**; keep the default allowlist or list all needed methods.
4. Keep `OPTIONS` if browsers send CORS preflights. Do not drop `HEAD` if clients, proxies, or monitoring rely on it.
5. The bean must be registered in the **Reactive application context** managed by Spring Security. If the class sits outside component scan or the app runs in Servlet mode, the bean will not take effect as expected.
6. Register **one** unambiguous bean; avoid multiple `ServerWebExchangeFirewall` beans causing injection conflicts.

From supported versions onward, Spring Security docs state you can customize the firewall by **exposing a bean**, which Spring wires into `WebFilterChainProxy`. In projects manually constructing `WebFilterChainProxy` or customizing security infrastructure, verify the bean is actually wired. Never create a second parallel proxy just to turn on the firewall.

### 5.3. When you do not need to restrict HTTP methods, keeping defaults is best

If your only goal is "keeping the strict firewall on" with no custom changes, defining a bean just to return `new StrictServerWebExchangeFirewall()` is unnecessary in standard WebFlux configs on supported versions. You may keep a bean for testing or architectural clarity, yet avoid boilerplate that another module might accidentally override later.

If you are on Security 6.4+ and malformed requests still get through, first check:

- Is the app truly running Spring WebFlux + Security with `WebFilterChainProxy` in the pipeline?
- Did ingress/server normalize the request or route it to another service?
- Does custom code replace `WebFilterChainProxy`, `WebFilter`, or bypass Spring Security?
- Is your `StrictServerWebExchangeFirewall` bean actually active, or overridden by another bean?
- Do tests invoke controllers directly instead of running security WebFilters?

## 6. Customizing rejection: firewall errors differ from permission errors

By default, when the firewall rejects a `ServerWebExchange`, Spring Security uses `ServerExchangeRejectedHandler` to write a response, normally **HTTP 400 Bad Request**.

### 6.1. Error-handling flow

```text
GET /admin//reports
       |
       v
StrictServerWebExchangeFirewall
       |
       +-- Violates normalization/policy
       |
       v
ServerExchangeRejectedException
       |
       v
ServerExchangeRejectedHandler
       |
       +-- Default: HttpStatusExchangeRejectedHandler -> 400
       +-- Approved customization: may return 404 or tailored response format
```

Do not confuse `ServerExchangeRejectedException` with `AccessDeniedException` or `MissingCsrfTokenException`. They originate in different layers; changing `ServerExchangeRejectedHandler` does not fix ADMIN roles or CSRF tokens.

### 6.2. Customizing the status when the organization has a clear reason

The reference guide allows exposing a handler bean:

```java
package com.example.protection.reactive;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

@Configuration
class ReactiveRejectedResponseConfiguration {

    @Bean
    ServerExchangeRejectedHandler rejectedExchangeHandler() {
        // Use only if API contract mandates 404 for firewall-rejected requests.
        return new HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND);
    }
}
```

Without a specific reason, keep the **HTTP 400 default** so invalid requests remain easy to distinguish from router 404s. If the organization intentionally returns 404, document that decision in tests and monitoring; 404 responses can now come from both the firewall and handler routing.

**Operational warning:** Changing the status can affect WAF alerts, API gateways, rate limiters, caches, and client retries. It **does not make suspicious requests valid**, does not change allowlists, and must never be used to mask a URL authorization bug.

### 6.3. HTTP status triage table

| Common status | Layers that may emit it | How to tell them apart |
| --- | --- | --- |
| 400 | Firewall, HTTP server parser, validation | Check `ServerExchangeRejectedException` and server/proxy logs |
| 401 | Authentication entry point | Missing/invalid credentials on the chain |
| 403 | Authorization or CSRF/CORS | Inspect roles/authorities, CSRF token, Origin, and exception |
| 404 | Handler routing, custom rejected handler, or proxy | Trace the response source; never assume "no firewall" |
| 405 | Handler does not support method | Method passed firewall, yet no controller handles it |
| 5xx | Application bug, custom filter, or infrastructure | Investigate separately; never alter firewall to "hide errors" |

Even when status codes match, requests may fail for different reasons. To investigate safely, log exception types, request IDs, and **appropriately sanitized paths**, never logging `Authorization` headers, sessions, cookies, or sensitive raw payloads.

## 7. Dangerous customization APIs to recognize

### 7.1. `setAllowSemicolon(true)`: exception for matrix variables

The Javadoc exposes:

```java
StrictServerWebExchangeFirewall firewall =
    new StrictServerWebExchangeFirewall();

// REQUIRES RISK ASSESSMENT BEFORE USE:
firewall.setAllowSemicolon(true);
```

When allowing semicolons, `/secure;mode=x/reports` must be interpreted identically across every component: ingress, Reactor Netty, WebFlux path parser, matchers, and handlers. Matrix variables should only be used when truly necessary; a cleaner alternative is usually moving parameters into `?mode=x` query strings **while continuing to validate parameters**.

**Never assume allowing semicolons is safe merely because a handler currently returns 404**: requests could route elsewhere after rewrites or normalization.

### 7.2. `setAllowUrlEncodedSlash(true)` and double decoding

`%2F` is a URL-encoded slash. If one layer treats it as an ordinary character within a segment while another decodes it into a `/` delimiter, matchers and path variables can diverge.

```java
// DO NOT USE as a quick trick to fix URL errors:
firewall.setAllowUrlEncodedSlash(true);
```

Instead, find out why clients send encoded slashes: does a path ID contain `/`, or did a proxy double-encode it? Prefer URL-safe IDs, UUIDs, or placing slash-containing data in validated request bodies/parameters. If support is mandatory, write end-to-end tests spanning **every** URL-processing layer.

### 7.3. `setUnsafeAllowAnyHttpMethod(true)` widens the attack surface

```java
// NOT RECOMMENDED:
firewall.setUnsafeAllowAnyHttpMethod(true);
```

This disables HTTP method allowlisting, potentially exposing HTTP Verb Tampering and Cross-Site Tracing risks. Never turn it on simply because a client sent an unsupported method. Fix the client/contract, or allow **only the exact required method** if a controlled need exists.

### 7.4. `ServerWebExchangeFirewall.INSECURE_NOOP`

The API provides the `INSECURE_NOOP` constant representing a firewall that performs **no checks**. Its Javadoc explicitly calls it an **insecure** implementation. Never use it to "fix" failing tests, never deploy it to production, and never use it as a replacement for Strict defaults in legacy projects.

### 7.5. Loosening header/parameter predicates

`StrictServerWebExchangeFirewall` allows customizing:

```java
firewall.setAllowedHeaderNames(...);
firewall.setAllowedHeaderValues(...);
firewall.setAllowedParameterNames(...);
firewall.setAllowedParameterValues(...);
firewall.setAllowedHostnames(...);
```

These form **transport-level input policies**. Never replace every predicate with `value -> true` because of one mis-encoded header or User-Agent. Identify the exact valid input, restrict sources, and craft narrow exceptions backed by unit tests. In particular, do not confuse `setAllowedHostnames` with CORS allow-origins: the request `Host` and browser `Origin` are distinct concepts.

## 8. Unit testing: verifying the firewall independently of controllers

When your goal is proving **the firewall actually rejects abnormal input**, the most direct check is calling `ServerWebExchangeFirewall.getFirewalledExchange(exchange)`. Because it returns `Mono<ServerWebExchange>`, verify it with Reactor Test's `StepVerifier`. This test needs no login, authorization rules, CSRF tokens, or routers.

### 8.1. Unit tests with `MockServerWebExchange`

Example using JUnit 5, `spring-test`, and `reactor-test`:

```java
package com.example.protection.reactive;

import java.net.URI;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveFirewallUnitTest {

    private final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void allowsNormalGetRequest() {
        MockServerWebExchange exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping")
        );

        StepVerifier.create(
            Mono.defer(() -> firewall.getFirewalledExchange(exchange))
        )
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void rejectsTraceMethod() {
        MockServerWebExchange exchange = MockServerWebExchange.from(
            MockServerHttpRequest.method(
                HttpMethod.TRACE, URI.create("http://localhost/public/ping")
            )
        );

        StepVerifier.create(
            Mono.defer(() -> firewall.getFirewalledExchange(exchange))
        )
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void rejectsSemicolonInPathByDefault() {
        MockServerWebExchange exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/admin;mode=1/report")
        );

        StepVerifier.create(
            Mono.defer(() -> firewall.getFirewalledExchange(exchange))
        )
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

Wrapping in `Mono.defer` catches both synchronous exceptions thrown when invoking the method and error signals emitted on subscription. **These tests use no real network** and do not show how Reactor Netty or proxies normalize URIs—hence integration tests are still required.

### 8.2. Testing a custom method allowlist

Assuming the policy permits only GET, HEAD, POST, and OPTIONS as in section 5.2:

```java
@Test
void customizedFirewallRejectsPutButAllowsOptions() {
    StrictServerWebExchangeFirewall strict =
        new StrictServerWebExchangeFirewall();
    strict.setAllowedHttpMethods(
        java.util.List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS
        )
    );

    var put = MockServerWebExchange.from(
        MockServerHttpRequest.put("/orders")
    );
    var options = MockServerWebExchange.from(
        MockServerHttpRequest.options("/orders")
    );

    StepVerifier.create(
        Mono.defer(() -> strict.getFirewalledExchange(put))
    )
        .expectError(ServerExchangeRejectedException.class)
        .verify();

    StepVerifier.create(
        Mono.defer(() -> strict.getFirewalledExchange(options))
    )
        .expectNextCount(1)
        .verifyComplete();
}
```

This tests the **firewall method allowlist**, not CSRF: PUT is stopped by the firewall before CSRF evaluates tokens; OPTIONS passes the firewall, yet CORS/authentication can still reject it under their own rules.

### 8.3. Unit tests are not complete proof

| What firewall unit tests prove | What they do NOT prove |
| --- | --- |
| Strict bean allows normal GET | HTTP server/proxy preserves client URLs unmodified |
| Strict bean rejects TRACE | Router/`WebFilterChainProxy` uses that exact bean |
| Strict bean rejects semicolons | Semicolon URIs ever reach the firewall in production |
| Strict bean enforces custom method list | API controllers and CORS for OPTIONS work |
| Exception is `ServerExchangeRejectedException` | Final status emitted after rejection handler/proxy |

A unit test can construct `new StrictServerWebExchangeFirewall()` cleanly while runtime uses a different instance or fails to load the configuration bean. Always test application context wiring too.

## 9. Integration testing via WebTestClient and security WebFilters

WebFlux can test security using `WebTestClient` bound to `ApplicationContext` with `springSecurity()` applied. When using a Boot-auto-configured client, confirm Security filters are active.

### 9.1. Building a security-integrated client

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

This requires `ApplicationContext applicationContext` and a test context containing `SecurityWebFilterChain`/security infrastructure. Binding straight to a controller or router without `springSecurity()` skips both the firewall and authorization; a 200 status there proves nothing about security.

### 9.2. Distinguishing firewall vs. authorization in tests

Assuming controllers `GET /public/ping` and `GET /admin/report` exist and return 200 for authorized requests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void authorizationStillProtectsAdminPath() {
    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("admin").roles("ADMIN"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isOk();
}

@Test
void suspiciousPathIsRejectedOrStoppedBeforeHandler() {
    client.get().uri("/admin;mode=1/report")
        .exchange()
        .expectStatus().isBadRequest();
}
```

**Expecting `isBadRequest()` here relies on the default `HttpStatusExchangeRejectedHandler` and assumes the test client passes the semicolon URL intact to the security pipeline**. If a mock HTTP server normalizes/parses differently, or the project configures a custom rejected handler, the status may differ. Keep section 8's unit test as the firewall oracle, then align integration assertions with real responses and approved policy. Never "fix the test" by turning off the firewall.

### 9.3. Testing HTTP methods and preflights

When custom allowed methods permit only GET/HEAD/POST/OPTIONS:

- `GET /public/ping`: valid request passes the firewall; handler decides status.
- `OPTIONS /public/ping`: passes the firewall; CORS filter/router decides response.
- `PUT /public/ping`: rejected by firewall (default 400) **before** the router can return 405.
- `TRACE /public/ping`: rejected by firewall per default/configured allowlist.

Typical CORS preflight:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

**Passing the firewall on OPTIONS does not mean preflight succeeds.** You still need a WebFlux CORS source, origin/method/header allowlists, and ordering before authentication. `permitAll()` on OPTIONS does not emit `Access-Control-Allow-Origin`.

### 9.4. 7.2: testing non-canonical HTTP method casing

If a codebase previously had a test asserting "lowercase `get` must be rejected by `StrictServerWebExchangeFirewall`," note *What's New in Spring Security 7.2*: Spring Framework canonicalizes `HttpMethod.valueOf`, so the firewall may receive canonical `GET`. On this branch, test **contract-accepted behavior** rather than assuming the rejection handler runs for lowercase requests.

This is **not** a reason to permit `TRACE` or loosen method allowlists. Behind reverse proxies, also verify how the request line is parsed before reaching Java, since HTTP servers may return 400/405 ahead of Spring.

## 10. How does HTTP firewall differ from CSRF, CORS, CSP/HSTS, and sessions?

A central takeaway of `SPRING_SECURITY_HTTP_PROTECTION` is that these defense layers **complement** one another and cannot substitute for each other.

| Mechanism | Question it answers | Typical example |
| --- | --- | --- |
| **Reactive HTTP firewall** | Does the HTTP request have dangerous URL/method/header structure? | `/admin//report`, `TRACE` |
| **Authorization** | Does the user/token have permission to call the handler? | USER accessing `/admin/report` |
| **CSRF** | Does a cookie-backed state-changing request carry a valid token? | Browser POST `/orders` missing token |
| **CORS** | May browser script from this origin send/read cross-origin requests under policy? | Preflight OPTIONS from disallowed origin |
| **CSP** | Where may the browser load scripts/styles/frames/connections from? | Mitigating XSS injection or off-allowlist calls |
| **HSTS** | Must the browser keep using HTTPS for this hostname? | Subsequent requests after receiving HSTS over HTTPS |
| **Session** | Which session lifecycle binds the authenticated user and CSRF token? | Expiration, logout, session fixation |
| **Method security** | May this service method execute? | `@PreAuthorize` blocking business operation |

### 10.1. Do not treat the firewall as CSRF protection

`POST /orders` has a completely valid path, so it **passes the Strict firewall**. If a browser uses cookies/sessions, that request must still carry a valid CSRF token. An `HTTP 403` for a missing token happens **after** the firewall for a completely different reason.

Likewise, `GET /admin/report` has a valid path and method, yet returns 403 if the user lacks `ADMIN`. The firewall does not evaluate roles or authorities.

### 10.2. CORS and the firewall both touch OPTIONS, with different goals

The firewall blocks `TRACE`/unusual methods while allowing `OPTIONS`. CORS (`CorsWebFilter` or `ServerHttpSecurity.cors(...)`) then checks `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. Removing `OPTIONS` from the firewall allowlist to "harden security" can break every valid preflight with 400.

You do not need `*` origins to "get past the firewall." Debug in pipeline order: **method/URL firewall → CORS preflight → authentication → authorization → handler**.

### 10.3. CSP and HSTS do not protect URL parsers

`Content-Security-Policy` limits untrusted resource execution in browsers, yet cannot catch `/admin%2Freports`. HSTS forces browsers to upgrade HTTP to HTTPS per cached policy, yet does not validate path normalization. Nor does the firewall emit these headers automatically.

If API responses lack CSP/HSTS, inspect chain header config and where responses originate (application, reverse proxy, or CDN). Verify HSTS over public HTTPS, not only backend HTTP behind TLS termination.

### 10.4. Session cookies and reverse proxies

The default Reactive firewall does not configure `SameSite`, `HttpOnly`, or `Secure`, manage session stores, or govern `WebSession` lifetimes. Those belong to session, authentication, and HTTP transport configuration.

Conversely, proper session management will not help if ingress decodes paths differently from routers and security matchers. Protection must be verified across **both HTTP transport and application logic**.

## 11. Servlet firewall vs. Reactive firewall: do not mix APIs

In multi-service codebases, developers often see `StrictHttpFirewall` (Servlet) and try to copy that bean into WebFlux. The two classes are **not interchangeable** despite sharing a goal.

| Aspect | Servlet / Spring MVC | Reactive / Spring WebFlux |
| --- | --- | --- |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Package | `org.springframework.security.web.firewall` | `org.springframework.security.web.server.firewall` |
| Filter-chain proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Request object | `HttpServletRequest` | `ServerWebExchange` |
| Firewall exception | `RequestRejectedException` | `ServerExchangeRejectedException` |
| Rejected handler | `RequestRejectedHandler` | `ServerExchangeRejectedHandler` |
| Reactive API milestone | N/A; Servlet firewall existed earlier | **6.4+** |
| HTTP test stack | `MockMvc` | `WebTestClient` |
| Chain config | `HttpSecurity`/`SecurityFilterChain` | `ServerHttpSecurity`/`SecurityWebFilterChain` |

### 11.1. Servlet example for comparison—NOT for WebFlux

```java
// Servlet application ONLY
import org.springframework.context.annotation.Bean;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Bean
StrictHttpFirewall servletFirewall() {
    return new StrictHttpFirewall();
}
```

This snippet is **Servlet-typed**. Dropping it into WebFlux will not make `WebFilterChainProxy` use `HttpFirewall`, because the interfaces differ. When an app includes both MVC and WebFlux starters, Spring Boot chooses the web application type conditionally; seeing WebFlux on the classpath alone does **not** prove WebFlux security is active.

### 11.2. Do not copy Servlet CORS/CSRF snippets into Reactive

To integrate with Reactive:

- CORS source belongs to `org.springframework.web.cors.reactive.CorsConfigurationSource`, not Servlet's `org.springframework.web.cors.CorsConfigurationSource`.
- CSRF repository uses `ServerCsrfTokenRepository`/`WebSessionServerCsrfTokenRepository`, not `HttpSessionCsrfTokenRepository`.
- Chain uses `authorizeExchange`/`pathMatchers`, not `authorizeHttpRequests`/`requestMatchers`.
- Reactive sessions use `WebSession` and `ServerSecurityContextRepository`.

Keep a **shared policy** (origin allowlists, `ADMIN` roles, HTTPS requirements, valid URLs) while writing **separate adapters** for Servlet and Reactive. A firewall cannot be shared as a common Java bean type across both stacks.

## 12. Proxies, gateways, and URL normalization

An HTTP firewall only inspects data **that actually reaches it**. If ingress rewrites or decodes URLs before Spring, the request evaluated by the firewall differs from what the browser sent.

```text
Client request:
  GET https://public.example.com/portal/api/admin%2Freports
            |
            v
CDN / reverse proxy
  - allow/reject encoded slash?
  - normalize //, ..?
  - rewrite /portal/api -> /api?
  - set Forwarded/X-Forwarded-*?
            |
            v
WebFlux HTTP server (Reactor Netty)
  - parse request line, host, headers
            |
            v
StrictServerWebExchangeFirewall (Spring Security 6.4+)
  - sees backend URI after processing above
            |
            v
SecurityWebFilterChain matcher /api/** ?
            |
            v
Spring WebFlux handler mapping
```

### 12.1. Diagnosing across three URLs

| Layer | Example path | Risk to check |
| --- | --- | --- |
| Public URL | `/portal/api/admin%2Freports` | Does the reverse proxy allow encoded slashes? |
| Backend URI after rewrite | `/api/admin%2Freports` or `/api/admin/reports` | Did the proxy decode/normalize before the firewall? |
| URL in authorization rules | `/api/admin/**` | Does the security matcher interpret paths like the router? |

Especially when `X-Forwarded-Prefix` or a context path is used, verify the actual path seen by Spring WebFlux. Do not write patterns with the public prefix if the proxy strips it, and never open `/**` with `permitAll()` just to bypass authorization errors.

### 12.2. Trusted forwarding and `Host` headers

Spring Boot/Spring Framework can process `Forwarded`/`X-Forwarded-*`. These headers **must only be trusted from controlled proxies**; proxies must strip or overwrite headers sent by external clients. While the firewall provides `setAllowedHostnames`, that **does not replace** trusted-proxy lists, TLS termination, DNS validation, or redirect-host validation.

If the app sees `http://service:8080` while browsers see `https://api.example.com`, inspect forwarded headers so that:

- HSTS is emitted only under accurate HTTPS detection.
- Login/logout redirects and absolute URLs never downgrade to internal HTTP.
- Cookie `Secure`/`SameSite`/`Domain`/`Path` remain accurate.
- Authorization matchers inspect real backend paths rather than assumed paths.

Never configure `setAllowedHostnames(host -> true)` as a "workaround" for `Host` header failures when the app genuinely needs a hostname allowlist.

### 12.3. Spring Cloud Gateway and WebFlux

A WebFlux-based gateway has its own HTTP pipeline. Do not assume a firewall bean in a **downstream service** automatically protects requests already processed by the gateway or another backend. Evaluate every boundary separately:

1. Does the gateway run Spring Security/`WebFilterChainProxy` with an active firewall?
2. Does the gateway rewrite paths, decode URIs, or strip prefixes?
3. Does the downstream service run the right stack/version of security chains and firewall?
4. Can sensitive URLs be called directly on the backend, bypassing the gateway?

Never run conflicting policies side by side—one layer allowing encoded slashes while another rejects them—and declare the system safe merely because "valid requests succeed." Define an explicit contract for canonical URLs and supported paths.

## 13. Real HTTP testing over HTTPS/ingress

### 13.1. Minimum test cases

| Request | Expected under strict policy | What to inspect |
| --- | --- | --- |
| GET `/public/ping` | Reaches handler if rule permits | Security headers, status, handler |
| GET `/admin/report` as USER | 403 from authorization | Not a firewall error |
| GET `/admin/report` as ADMIN | Passes authorization | Handler exists, valid response |
| GET `/admin//report` | Rejected or safely normalized | Did server/proxy or firewall block it? |
| GET `/admin;v=1/report` | Strict rejects semicolons by default | `ServerExchangeRejectedException` or earlier block |
| GET `/admin%2Freport` | Strict rejects encoded slashes if received | Did proxy decode/pass it beforehand? |
| TRACE `/public/ping` | Blocked by method allowlist | 400/405 per blocking layer |
| OPTIONS `/api/orders` preflight | Accepted by firewall; CORS decides | CORS allow-origin, methods, headers |
| POST `/orders` cookie/session missing CSRF | 403 from CSRF if CSRF enabled | Token repository/matcher |
| GET `/unknown` unauthenticated | Does not bypass security | Fallback chain/entry point |

"Blocked" does not mean **always HTTP 400 from Spring Security**: proxies/containers can reject earlier, and custom handlers can alter statuses. Maintain both **unit tests for the firewall** and **end-to-end tests over public HTTP**.

### 13.2. Verification commands with curl

The URLs below are illustrative. Send requests only to systems you **own and are authorized to test**; never run unusual requests against out-of-scope services.

```bash
# Test a normal route and security headers over public HTTPS.
curl -i "https://api.example.com/public/ping"

# OPTIONS preflight: must be evaluated by CORS policy, not accidentally
# blocked by the firewall method allowlist.
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"

# Not recommended against production outside authorized test scope:
# keep double slash intact to check whether upstream normalizes it.
curl --path-as-is -i "https://api.example.com/admin//report"

# Keep ../ intact instead of letting curl normalize it:
curl --path-as-is -i "https://api.example.com/admin/../report"

# Send URL with a semicolon in the path:
curl --path-as-is -i "https://api.example.com/admin;v=1/report"
```

With encoded slashes, some clients/proxies decode or reject automatically; inspect the actual request line and final path. `--path-as-is` prevents some client-side normalization in `curl`, yet **does not force proxies or servers to preserve the raw request**.

Never print/store Bearer tokens, session cookies, or full sensitive URLs in public logs; log correlation IDs and sanitized rejection categories instead.

### 13.3. Comparing local/mock vs. real deployment

| Test environment | What it proves | Limitations |
| --- | --- | --- |
| Unit `StrictServerWebExchangeFirewall` | API accepts/rejects predefined exchanges | Skips server, proxy, filter-chain bean wiring |
| `WebTestClient.bindToApplicationContext` | Spring Security WebFilters, authz/CSRF/CORS | Does not reproduce all Reactor Netty/TLS/ingress behavior |
| `WebTestClient.bindToServer` or HTTP client over TCP | Server URI parsing, real filters/handlers | May still bypass production proxies |
| Staging via ingress + HTTPS | Full public path matching production | May differ in CDN/cache/headers/traffic |
| Controlled canary/production smoke test | Live active policies | Must avoid side effects or abnormal load |

Ensure negative tests never mutate production data. For admin endpoints, use least-privilege test accounts and verify status codes/correlation IDs rather than capturing sensitive payloads.

## 14. Roadmap for upgrading legacy WebFlux to a firewall-supported line

**Migration goal:** not just getting Java to compile against `StrictServerWebExchangeFirewall`, but ensuring the backend has **a consistent HTTP URL interpretation** aligned across Security matchers, WebFlux routes, proxies, and client policies.

### 14.1. Before Spring Security 6.4

If a service is on 5.x or 6.0–6.3:

1. Do not try to import `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall` as if they existed.
2. Audit other defense layers: WebFlux security chains, authorization, CSRF, CORS, and security headers.
3. Enforce dangerous-URL rejection/normalization at ingress/server, canonical routes, and method security; this is an infrastructure/architectural mitigation, **not fully equivalent** to the 6.4 firewall.
4. Upgrade Spring Boot/Framework/Security in a compatible set before enabling the new API.
5. Capture baseline responses for paths with semicolons, encoded slashes, double slashes, and `TRACE` requests.

### 14.2. Starting at 6.4

Once upgraded to 6.4+:

1. Confirm the classes exist in `spring-security-web` and `WebFilterChainProxy.setFirewall` is available.
2. Keep the default `StrictServerWebExchangeFirewall` unless an approved customization is required.
3. If using a custom bean, verify the application context wires the exact intended instance and settings.
4. Check chain selection and fallback rules; the firewall does not replace authorization.
5. Re-run unit tests, `WebTestClient` integration tests, and staging proxy tests.
6. If legacy requests start getting rejected, identify which client or proxy generates abnormal URLs before relaxing the firewall.
7. Test CORS preflights if you edited the HTTP method allowlist.
8. Monitor `ServerExchangeRejectedException` without logging sensitive credentials or payloads.

### 14.3. Spring Security 6.5 and 7.x

On 6.5 and 7.x lines, continue preferring strict firewalls and the stack-matched Java DSL. On 7.2, adjust lowercase HTTP method tests for Spring Framework's `HttpMethod.valueOf` canonicalization. If your system has a custom rejection handler logging/alerting on lowercase `get`, that signal may no longer fire when canonicalized; observe raw request lines at the HTTP server/ingress if exact casing matters.

You do **not** have to "upgrade to 7 just to use the Reactive firewall"; **the official API milestone is 6.4**. Conversely, upgrading to 7 does not automatically prove your fallback chain, CORS/CSRF, or header policies are sound.

### 14.4. Before/after behavior comparison

| Scenario | Before upgrade | After upgrade to Strict-firewall line | Meaning |
| --- | --- | --- | --- |
| Normal GET | Controller receives request | Controller still receives request | Valid traffic unaffected |
| Admin GET as USER | Authorization denies | Authorization continues to deny | Role rules preserved |
| Duplicate slash | Depends on server/router | Strict rejection layer catches abnormal paths reaching firewall | Prevents mismatch |
| Semicolon path | May be handled inconsistently | Strict blocks semicolons by default | Fix clients/routes if previously relying on matrix vars |
| Encoded slash | Depends on HTTP server/proxy | Strict rejects if it sees encoded slashes | Do not auto-relax on 400 |
| TRACE | Depends on server/Security | Strict allowlist blocks TRACE | Limits HTTP Verb Tampering |
| CORS OPTIONS | Depends on CORS config | Still requires OPTIONS in firewall allowed methods | Preflights not accidentally blocked |
| Cookie-backed browser POST | CSRF per old config | CSRF must still be tested | Firewall does not replace CSRF |
| CSP/HSTS | Per header config | Still per header config | Firewall does not emit headers |
| Login/logout/session | Per Security/`WebSession` | Still requires full testing | Distinct from firewall |

## 15. Common issues and how to diagnose them

### Issue A — `StrictServerWebExchangeFirewall` class does not exist

**Common causes:** project runs Spring Security older than 6.4, wrong `spring-security-web` version, or mixed version lines on classpath.

**Fix:** inspect dependency graph/managed versions. Never substitute Servlet's `StrictHttpFirewall`; upgrade to a compatible version and run tests.

### Issue B — Firewall bean exists, yet weird requests still reach handlers

**Likely causes:** bean is not wired into Spring Security at runtime, app is not running the WebFlux Security pipeline, ingress already normalized the request, or a custom `WebFilterChainProxy` skips configuration.

**Fix:** unit-test the bean directly, verify `WebFilterChainProxy` wiring, and inspect paths at every layer. If requests were rewritten into valid URLs ahead of the firewall, a 200 response does not prove the firewall is off.

### Issue C — Client POST/PUT/DELETE returns 400 after restricting allowed methods

**Likely cause:** the custom `StrictServerWebExchangeFirewall` bean narrowed the method list omitting methods the client uses.

**Fix:** update the allowlist **to match the API contract** or keep defaults; never use `setUnsafeAllowAnyHttpMethod(true)`. Also verify CSRF once methods pass the firewall.

### Issue D — CORS preflight flips from 200/204 to 400

**Likely causes:** custom firewall omitted `OPTIONS` from the allowlist, or a proxy blocks `OPTIONS`.

**Fix:** keep `OPTIONS` when browsers send preflights, configure a Reactive CORS source, and test origin/method/header rules. Never try to fix it with `csrf.disable()`.

### Issue E — Request path with semicolon is rejected

**Cause:** Strict firewall disallows semicolons by default to prevent URL ambiguity.

**Fix:** prefer replacing matrix variables with query or body parameters. If semicolons are mandatory, audit route, matcher, parser, and proxy alignment, review risk, and write negative tests before considering `setAllowSemicolon(true)`.

### Issue F — Encoded slash is blocked when API passes a filename containing `/`

**Cause:** `%2F` in paths can cause layers to split segments differently; Strict firewall rejects it by default.

**Fix:** use URL-safe IDs or pass data in request bodies instead of slashes inside one path segment. Never enable `setAllowUrlEncodedSlash(true)` without a security review.

### Issue G — 403 is mistaken for a firewall block

**Cause:** test user lacks `ADMIN` or POST lacks a CSRF token.

**Fix:** test a normal GET with USER/ADMIN and a POST with a valid CSRF token. Check exception types: firewall rejections go through `ServerExchangeRejectedHandler`, whereas 403s typically come from auth/authz/CSRF.

### Issue H — WebFlux app defines a `StrictHttpFirewall` bean with no effect

**Cause:** wrong **Servlet** firewall type; the Reactive pipeline requires `ServerWebExchangeFirewall`.

**Fix:** confirm the actual `WebApplicationType`, switch to the Reactive package if on a supported version, and run `WebTestClient` tests. Never mix two web stacks in one chain.

### Issue I — Lowercase `get` test behaves differently between 7.1 and 7.2

**Cause:** Spring Framework normalizes `HttpMethod.valueOf` in that line, so the Strict firewall no longer sees non-canonical casing.

**Fix:** update tests for the version, inspect method handling after the parser, and check custom rejected handlers. If raw lowercase method telemetry is mandatory, capture it at the HTTP server/proxy rather than assuming Java `HttpMethod` preserves raw casing.

### Issue J — HTTP 400 appears only after deploying a new ingress

**Cause:** the reverse proxy changed URL rewrites, encoded-slash policy, WAF rules, or `Host`/forwarded headers.

**Fix:** compare raw public requests against backend paths, correlation IDs, and the layer emitting 400. Never disable the firewall just because local mock tests pass.

### Issue K — 404 after adding a custom rejected handler

**Cause:** `HttpStatusExchangeRejectedHandler(HttpStatus.NOT_FOUND)` replaced the 400 default with 404. Seeing 404 alone no longer tells you whether the request reached a controller.

**Fix:** document the status mapping, keep direct firewall unit tests alongside HTTP integration tests, and monitor sanitized rejection metrics/logs.

## 16. Practice exercises

### Exercise 1 — Identify the version milestone

Given three services on Spring Security 6.3.x, 6.4.x, and 7.x, determine which can import `ServerWebExchangeFirewall` and `StrictServerWebExchangeFirewall` and expose a firewall bean. Cite Javadoc `Since` as evidence. Explain why `WebFilterChainProxy` existing since 5.0 does **not** mean the Reactive firewall API existed in 5.0.

### Exercise 2 — From unit test to integration test

Use default `StrictServerWebExchangeFirewall` and `MockServerWebExchange` to test: normal GET succeeds, TRACE is rejected, and a semicolon path is rejected. Then write `WebTestClient` tests against the real security pipeline. Compare the error origins and statuses.

### Exercise 3 — HTTP method policy for CORS

A team configured only `setAllowedHttpMethods(List.of(HttpMethod.GET, HttpMethod.POST))` and reported that the SPA can no longer send JSON POSTs. Analyze OPTIONS preflight, adjust allowed methods, and test CORS origin/header/credential allowlists. Distinguish firewall HTTP 400 from CORS 403.

### Exercise 4 — URL containing encoded slashes

A WebFlux app has `GET /files/{id}`; clients pass IDs containing slashes encoded as `%2F`. Propose two alternative URL designs that avoid relaxing the firewall, and test `/files/a%2Fb` across mocks, HTTP server, and real ingress.

### Exercise 5 — WebFlux and Servlet side by side

Build two **independent** apps enforcing the same policy: `/admin/**` requires ADMIN and `/public/**` permits GET. Use `StrictHttpFirewall` for Servlet and `StrictServerWebExchangeFirewall` for WebFlux 6.4+. Test with `MockMvc` and `WebTestClient`, comparing exceptions, statuses, and rejection handlers per stack.

### Exercise 6 — Distinguishing four defense layers

For a browser form-session app:

- GET `/admin/report` as a regular user.
- POST `/orders` with a session but missing CSRF token.
- OPTIONS `/api/orders` from a disallowed origin.
- GET `/admin//report`.

Identify the **mechanism expected to block** each request: authorization, CSRF, CORS, or firewall. Also check CSP/HSTS on valid responses and explain why these defense layers are not interchangeable.

### Exercise 7 — Migration 6.3 → 6.5 → 7.2

Create a compatibility checklist for upgrading a WebFlux service: dependency alignment, firewall bean, method allowlist, path normalization, URL rewrites, header/parameter tests, CORS/CSRF, and security chain coverage. Add regression tests reflecting the 7.2 HTTP method casing change without widening allowlists dangerously.

### Exercise 8 — Proxy and custom error handler

A gateway rewrites public `/portal/admin//report` to backend `/admin/report`. The backend Strict firewall does not reject it because it only sees the normalized path. Identify which layer has the gap, propose a canonical-URL policy at ingress, and add negative tests proving abnormal requests are blocked early. If a handler returns 404 instead of 400, prove rejections are still observable via unit tests/metrics.

## 17. Pre-production checklist for the Reactive firewall

- [ ] Confirmed **Spring Security 6.4+**, compatible Spring Boot/Framework, and the exact resolved `spring-security-web`.
- [ ] App genuinely runs **WebFlux** with `WebFilterChainProxy`, not the Servlet stack by mistake.
- [ ] Default `StrictServerWebExchangeFirewall` kept, or custom bean has a clear justification and tests.
- [ ] Not using `ServerWebExchangeFirewall.INSECURE_NOOP`, `setUnsafeAllowAnyHttpMethod(true)`, or allow-all predicates.
- [ ] Encoded slashes/semicolons/backslashes/nulls/percents are not relaxed merely to bypass staging errors.
- [ ] Custom `setAllowedHttpMethods` uses `HttpMethod` types, including required methods and `OPTIONS` for browser CORS preflights.
- [ ] Firewall exceptions/rejected handlers are clearly distinguished from authentication, authorization, CSRF, CORS, and routing errors.
- [ ] `getFirewalledExchange` unit tests and `WebTestClient` integration tests run with the real security context.
- [ ] Raw URLs tested through the HTTP server, reverse proxy/ingress, public HTTPS, and URL rewrites.
- [ ] Every sensitive endpoint has authorization rules and a fallback `SecurityWebFilterChain` rather than relying on the firewall for access control.
- [ ] Cookie-backed browser POSTs still enforce CSRF; CORS origins/headers/credentials are tested independently.
- [ ] CSP is emitted on appropriate HTML responses, HSTS on public HTTPS, and sessions/cookies follow proper policies.
- [ ] Accounted for Security 7.2 method-casing handling when writing regression tests or custom rejection metrics.
- [ ] Logs/metrics omit session cookies, JWTs, passwords, and sensitive data while preserving correlation IDs.
- [ ] Version/config rollback plan and post-release false-positive monitoring are ready.

## Official references

1. [Spring Security 6.5 — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/firewall.html) — Strict defaults, URL normalization, HTTP method allowlist, bean customization, and rejected handlers.
2. [Spring Security 6.5 API — ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html) — interface `Since: 6.4`.
3. [Spring Security 6.5 API — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html) — class `Since: 6.4`, methods, and default policies.
4. [Spring Security 6.4 API — WebFilterChainProxy](https://docs.spring.io/spring-security/site/docs/6.4.5/api/org/springframework/security/web/server/WebFilterChainProxy.html) — `setFirewall` `Since: 6.4` and `setExchangeRejectedHandler`.
5. [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`, `SecurityWebFilterChain`, and selecting among multiple chains.
6. [Spring Security — Reactive Request Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) — `pathMatchers`, `anyExchange`, and roles/authorities.
7. [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html) — comparing `StrictHttpFirewall`/`RequestRejectedException` against WebFlux.
8. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html), [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html), and [Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — HTTP protection layers independent of the firewall.
9. [Spring Security — WebTestClient Test Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — integrating Spring Security into the test client.
10. [Spring Security 7.2 — What's New](https://docs.spring.io/spring-security/reference/7.2/whats-new.html) — change in lowercase method handling in `StrictServerWebExchangeFirewall` due to `HttpMethod.valueOf` normalization.

**Self-assessment:** Which Spring Security line does Javadoc say introduced Reactive `ServerWebExchangeFirewall`? Why could WebFlux 5.x have `WebFilterChainProxy` yet fail to import the new firewall classes? What distinguishes `ServerExchangeRejectedException`, CSRF 403, and authorization 403? Why can allowing GET/POST while omitting OPTIONS break CORS preflights? Why does an HTTP 400 from a proxy not prove Spring's firewall inspected the URL? And why must you still enforce sessions, CSP/HSTS, CSRF, and role authorization even with the Strict firewall enabled?
