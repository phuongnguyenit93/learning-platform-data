# Testing Headers Alongside Redirects in WebFlux Applications

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Topic:** Testing **HTTP response headers** and **redirects** together in Spring Security WebFlux applications: default headers, CSP, HSTS, cookies/sessions, unauthenticated redirects, post-login/logout redirects, controller redirects, and HTTPS enforcement.  
> **Scope:** Spring Security 6.5/7.x, Spring Framework WebFlux, Spring Boot 3.5/4.x, JUnit Jupiter, and `WebTestClient`; Java 17+ examples. Pay close attention to differences between mock `WebTestClient`, live HTTP servers, and browsers behind TLS/reverse proxies.

## 1. Why Test Headers **Together** with Redirects?

A WebFlux application might respond:

```http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
```

A test asserting only `expectStatus().is3xxRedirection()` is insufficient. The response might redirect to the **wrong destination**, introduce an open redirect, leak an internal host, downgrade HTTPS to HTTP, or omit essential headers. Conversely, a test asserting `nosniff`/CSP only on HTTP 200 responses misses **302/401/403 responses** received by clients and browsers during authentication flows.

Typical production scenarios:

1. An unauthenticated user requests `GET /account/home`.
2. Spring Security redirects to `/login` (whereas a Bearer API returns 401 without redirecting).
3. After successful login, the server routes the user back via a request-cache or success strategy.
4. A user submits a POST to create an order, and the handler returns 303 so the client fetches the confirmation page with GET.
5. The app sits behind HTTPS ingress, yet Spring sees plain internal HTTP and produces `Location: http://...` or an infinite redirect loop.
6. HTML pages served by a separate CDN/frontend carry different CSP/HSTS from JSON responses emitted by WebFlux.

To verify the full policy, you must test **status + `Location` + response headers + cookies/sessions + selected security chain + real browser behavior**. This lesson structures those tests by increasing confidence.

### 1.1. Learning Outcomes

You will learn to:

1. Distinguish controller redirects from redirects emitted by `ServerAuthenticationEntryPoint`, authentication success/failure, logout, and `redirectToHttps`.
2. Understand Spring Security's default security headers versus headers you must configure explicitly—especially CSP, HSTS, and `Referrer-Policy`.
3. Use `WebTestClient` to assert `Location`, 301/302/303/307/308, `Cache-Control`, `X-Content-Type-Options`, `X-Frame-Options`, and CSP.
4. Verify **HSTS appears only on HTTPS responses**, without confusing it with an HTTP → HTTPS redirect.
5. Write tests for unauthenticated redirects, POSTs with/without CSRF, login/logout, and APIs returning 401 instead of redirecting.
6. Prevent open redirects, protocol downgrades, internal host/port leaks, redirect loops, and bad cache/headers on 3xx responses.
7. Compare mock contexts, live `RANDOM_PORT`, ingress/CDN, and HTTPS browsers while isolating CORS/cookie/CSP issues.
8. Build a regression matrix and diagnostic runbook suitable for CI.

## 2. How Do Response Headers and Redirects Relate?

A redirect is an **HTTP response** carrying a 3xx status and normally a `Location` pointing the client elsewhere; security headers are fields on that same response. Yet their scopes differ:

| Component | Role | What to Test |
| --- | --- | --- |
| `Location` | Target the client may navigate to | Scheme, host, port, path, query, allowlist, and encoding |
| `Cache-Control` | Governs response caching | Sensitive pages and login redirects must not be cached arbitrarily |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing | Present on responses traversing the Security chain |
| `X-Frame-Options` / CSP `frame-ancestors` | Prevents framing/clickjacking | Present on protected **HTML documents** |
| `Content-Security-Policy` | Restricts scripts, frames, connections, resource loads | **Explicitly configured** for HTML; never assume a default |
| `Strict-Transport-Security` | **Hostname-wide** HTTPS policy remembered by browsers | Assert only on HTTPS and via public hosts |
| `Referrer-Policy` | Controls outgoing Referer data | Assert per your policy and actual resolved version |
| `Set-Cookie` | Session/security cookies | `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, rotation/logout |
| `Access-Control-Allow-*` | Cross-origin browser response access | Origin, method, headers; never replaces auth/CSRF |

### 2.1. Types of Redirects to Distinguish

| Redirect Source | Example | Common Testing Pitfall |
| --- | --- | --- |
| Controller `ResponseEntity` | `GET /public/go` → `/public/landing` | Checking status without verifying `Location` |
| Spring Security form-login entry point | Anonymous `/account/home` → `/login` | APIs also returning 302 instead of 401 |
| Login success/failure handler | Valid login → saved request/home; bad password → error page | Wrong request cache/session, or redirecting to external URLs |
| Logout success handler | POST `/logout` → logout success | Old cookies/sessions remain usable |
| `redirectToHttps` | `http://...` → `https://...` | Redirect loops behind TLS termination |
| Reverse proxy / CDN | HTTP → HTTPS or canonical host | `Location` rewrites host or drops path/query |

### 2.2. Redirect Status Codes Are Not Equivalent

| HTTP Status | Meaning | Method on Follow-Up Request |
| --- | --- | --- |
| 301 Moved Permanently | Long-term new destination | Historical user agents may change POST to GET |
| 302 Found | Temporary redirect | Historical user agents may change POST to GET |
| 303 See Other | After POST, client **should** fetch `Location` with GET | Standard for Post/Redirect/Get |
| 307 Temporary Redirect | Temporary redirect **preserving method and body** | Dangerous when redirecting POST with credentials/body |
| 308 Permanent Redirect | Permanent redirect **preserving method and body** | Avoid casually on login flows |

Do not hard-code "every redirect must be 302." Match each endpoint's semantics: after a successful POST, prefer **303**; HTTPS redirects depend on your framework/proxy policy. A 3xx status with `Location` alone does not prove the browser actually reached the destination.

### 2.3. Do Not Auto-Follow Redirects in Your First Test

Browsers follow redirects automatically, whereas testing **intermediate responses** requires seeing each hop:

```text
GET /account/home
  |
  +-- 302 Location: /login
          |
          +-- GET /login -> 200 HTML login
```

Two HTTP responses can originate from **two different chains or servers** with different headers. First assert the 302 + `Location` + security headers directly; fetch the destination in a separate step. If a client auto-follows redirects, you may see only the final 200 and miss a broken redirect hop.

## 3. Default Security Headers and What You Must Not Assume

Spring Security emits default security headers when requests pass through a chain with header writers. Per official HTTP Response Headers documentation, common defaults include:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 0
Strict-Transport-Security: max-age=31536000 ; includeSubDomains
```

**HSTS is added only to HTTPS responses**—never treat it as a default on plain HTTP. `X-XSS-Protection` is a legacy header set to `0` to disable broken old XSS auditors; it **does not** replace CSP or output encoding.

### 3.1. Default Behavior to Verify by Version

| Header | Common Default | When to Write Tests |
| --- | --- | --- |
| `Cache-Control`/`Pragma`/`Expires` | Prevents caching sensitive responses | Login HTML, account APIs, auth redirects |
| `X-Content-Type-Options` | `nosniff` | HTML, JSON, JS, and chain 3xx responses |
| `X-Frame-Options` | `DENY` | HTML and iframe policies |
| `Strict-Transport-Security` | HTTPS-only, configurable max-age | Real HTTPS URLs, proxies, and redirects |
| `X-XSS-Protection` | Typically `0` on supported lines | Never treat as primary XSS defense |
| `Content-Security-Policy` | **Does not auto-add a complete app CSP** | Must configure and test on HTML |
| `Referrer-Policy` | Reactive docs on some lines default to `no-referrer`; check resolved version | Assert your project's policy rather than inferring from Servlet docs |
| `Permissions-Policy` | Do not assume present | Assert only when explicitly configured |
| `Clear-Site-Data` | Not emitted by default on all responses | Test logout flows if configured |

**Version note:** current Reactive documentation describes `Referrer-Policy: no-referrer` as default, whereas Servlet docs differ. Verify against **WebFlux and your running version** rather than copying Servlet/MockMvc assertions blindly into Reactive tests. The test examples below use explicitly configured headers or clearly stated defaults.

### 3.2. Header Writers May Defer to Application Cache Policies

Spring Security's default cache writer normally does not overwrite a `Cache-Control` header already set by the application. Thus, for public immutable assets (JS/CSS/hashed files), you can explicitly return:

```http
Cache-Control: public, max-age=3600
```

while preserving `nosniff` and other headers. Tests should distinguish **private account pages** from **immutable static assets**—never assert every response is `no-store`, or you break legitimate caching.

### 3.3. Effective Headers Depend on the Response Owner

`SecurityWebFilterChain` writes headers only for responses traversing its pipeline. If:

- A CDN serves HTML directly,
- Nginx/Ingress returns 301/302 before reaching the app,
- A gateway handles OPTIONS preflight itself, or
- A request is rejected by the server/parser ahead of WebFlux,

never assume those responses automatically carry Spring Security headers. Identify the **owner** of each response and test at that layer—especially CSP on HTML and HSTS on the public HTTPS host.

## 4. WebFlux vs Servlet: Wrong Imports Break Tests Subtlety

| Servlet Security / Test | Reactive WebFlux Security / Test |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpServletResponse`, `OncePerRequestFilter` | `ServerHttpResponse`, `WebFilter` |
| `MockMvc` | `WebTestClient` |
| `SecurityMockMvcRequestPostProcessors.csrf()` | `SecurityMockServerConfigurers.csrf()` |
| Servlet `HeaderWriterFilter` | Reactive `HttpHeaderWriterWebFilter` |
| Servlet `RedirectStrategy` | `ServerRedirectStrategy` / Reactive auth entry point |

Do not copy Servlet `HttpSecurity.headers(...).cacheControl(...)` into WebFlux: the Reactive DSL uses `.headers(headers -> headers.cache(cache -> ...))` and corresponding specs. Never use `MockMvc` to claim a WebFlux `SecurityWebFilterChain` writes headers.

## 5. Structuring Tests by Increasing Confidence

| Tier | How Executed | What It Proves | What It Misses |
| --- | --- | --- | --- |
| Controller unit test | Direct method call or bare controller bind | Controller builds `ResponseEntity.status/location` | Security headers and auth redirects |
| Mock app context | `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` | Headers/redirects across Security WebFilters, status, `Location` | Real TLS, gateways, browser HSTS |
| Full context | `@SpringBootTest` + bind to context | Wiring and Security chains close to runtime | Does not open TCP |
| Live HTTP | `@SpringBootTest(RANDOM_PORT)` / `bindToServer()` | Server adapter, real auth/cookies, redirect status | Public HTTPS/edge if running local HTTP |
| Browser HTTPS staging | Playwright/Selenium/browser DevTools | Redirect chains, cookie rules, CSP/HSTS, CORS, gateway | Multi-region production edge differences |

Mock tests provide a fast regression baseline, while HSTS and `Secure`/`SameSite` cookies must be verified over **browser HTTPS** before release.

## 6. Dependencies for the WebFlux Test Fixture

### 6.1. Gradle with Spring Boot BOM Management

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

### 6.2. Maven Test Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Spring Boot 4 may split test starters by web stack (e.g., WebFlux test starter). Use dependencies and test annotations **matching your active release line**; never pin a Spring Security version diverging from the BOM. To check resolved versions:

```bash
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./mvnw dependency:tree -Dincludes=org.springframework.security
```

On Windows, use `gradlew.bat`/`mvnw.cmd`. Snippets here are instructional templates, not pre-executed build artifacts.

## 7. Controller Fixture: HTML, Assets, Business Redirects, and POST/303

The controller below separates **controller** responses from Spring Security redirects. It uses fixed targets rather than echoing arbitrary query parameters into `Location`.

### 7.1. Side-Effect Counter

```java
package com.example.protection.redirects;

import java.util.concurrent.atomic.AtomicInteger;

final class OrderCounter {
    private final AtomicInteger created = new AtomicInteger();

    int value() {
        return created.get();
    }

    void reset() {
        created.set(0);
    }

    void record() {
        created.incrementAndGet();
    }
}
```

This is a **test-only** counter proving rejected requests execute no business logic; in real systems, verify services, repositories, or isolated test databases.

### 7.2. Controller Returning Responses and `Location`

```java
package com.example.protection.redirects;

import java.net.URI;
import java.time.Duration;
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class HeaderRedirectController {

    public record CsrfEnvelope(String headerName, String token) {}

    private static final Map<String, String> REDIRECTS = Map.of(
        "landing", "/public/landing",
        "account", "/account/home"
    );

    private final OrderCounter counter;

    public HeaderRedirectController(OrderCounter counter) {
        this.counter = counter;
    }

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping(value = "/public/document",
                produces = MediaType.TEXT_HTML_VALUE)
    public Mono<String> htmlDocument() {
        return Mono.just(
            "<!doctype html><html><head><title>Demo</title></head>"
            + "<body><h1>Safe demo</h1></body></html>"
        );
    }

    @GetMapping("/public/landing")
    public Mono<String> landing() {
        return Mono.just("landing");
    }

    @GetMapping("/account/home")
    public Mono<String> accountHome() {
        return Mono.just("account-home");
    }

    @GetMapping("/public/cacheable")
    public Mono<ResponseEntity<String>> cacheableAsset() {
        return Mono.just(ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofHours(1)).cachePublic()
            )
            .body("public-static-content"));
    }

    @GetMapping("/public/go")
    public Mono<ResponseEntity<Void>> redirectToLanding() {
        return Mono.just(ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/public/landing"))
            .build());
    }

    @GetMapping("/public/keep-method")
    public Mono<ResponseEntity<Void>> temporaryRedirect() {
        return Mono.just(ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/public/landing"))
            .build());
    }

    @GetMapping("/public/choose")
    public Mono<ResponseEntity<Void>> allowedRedirect(
            @RequestParam(defaultValue = "landing") String next) {
        String target = REDIRECTS.getOrDefault(
            next, "/public/landing");
        return Mono.just(ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create(target))
            .build());
    }

    @PostMapping("/account/orders")
    public Mono<ResponseEntity<Void>> createOrder() {
        return Mono.fromSupplier(() -> {
            counter.record();
            return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(URI.create("/account/home"))
                .build();
        });
    }

    @GetMapping("/public/csrf")
    public Mono<ResponseEntity<CsrfEnvelope>> csrf(
            ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter is not active"));
        }
        return source.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfEnvelope(
                token.getHeaderName(), token.getToken())));
    }
}
```

**Intent behind each route:**

- `/public/go` returns **302** with a fixed internal `Location`.
- `/public/keep-method` returns **307** to illustrate method-preserving redirects; the route is a read-only GET so no accidental POST replay occurs.
- `/public/choose?next=...` accepts only **keys** in `REDIRECTS`, never user-supplied URLs. Unknown input falls back to the internal landing page.
- `POST /account/orders` runs only when **authenticated with valid CSRF**, returning **303** so clients follow with GET. The side effect executes once before the 303 response.
- `GET /public/csrf` consumes WebFlux's `Mono<CsrfToken>` to bootstrap a real token and session. This endpoint is for the fixture; production token endpoints need explicit CORS, caching, and exposure policies.
- `/public/document` is HTML produced by WebFlux itself. When real SPA HTML lives on a CDN, test headers on the **CDN response** rather than assuming the API Security chain owns CSP.

## 8. Security Fixture: Form Login, CSRF, and Explicit CSP

### 8.1. WebFlux Config and Test-Only User Store

```java
package com.example.protection.redirects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class RedirectWebConfig {
    @Bean
    OrderCounter orderCounter() {
        return new OrderCounter();
    }

    @Bean
    HeaderRedirectController headerRedirectController(
            OrderCounter counter) {
        return new HeaderRedirectController(counter);
    }
}
```

`@EnableWebFlux` suits **plain Spring Test contexts**; in Spring Boot apps with WebFlux auto-configuration, do not add it casually because it alters Boot auto-config.

### 8.2. Security Chain Focused on Login Redirects and Headers

```java
package com.example.protection.redirects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class HeaderRedirectSecurityConfig {

    @Bean
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/login").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .httpBasic(basic -> basic.disable())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(policy -> policy
                    .policyDirectives(
                        "default-src 'self'; "
                        + "object-src 'none'; "
                        + "base-uri 'self'; "
                        + "frame-ancestors 'none'"
                    )
                )
            )
            .build();
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}test-only-password")
                .roles("USER")
                .build()
        );
    }
}
```

We enable **form login** and explicitly disable HTTP Basic on this browser chain so an anonymous `GET /account/home` redirects to the login page without interference from a 401 Basic entry point. For a Bearer-only JSON API, test **401 instead of 302** on a separate chain (shown later).

**CSP is configured explicitly**, because Spring Security cannot auto-generate a CSP fitting every site. The policy above applies to responses passing through this chain, though browser enforcement matters chiefly for **HTML documents**; treat this as a baseline starting point. If your pages load scripts, styles, fonts, APIs, WebSockets, or third-party assets, review `script-src`/`style-src`/`connect-src`/`frame-src` and trusted origins.

`frame-ancestors 'none'` blocks framing via CSP; `X-Frame-Options: DENY` from default header writers provides defense in depth. Never relax both to allow-all for an unreviewed iframe integration.

**`{noop}` passwords are for tests only**—never ship them to production.

### 8.3. Test Context and WebTestClient

```java
package com.example.protection.redirects;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    RedirectWebConfig.class,
    HeaderRedirectSecurityConfig.class
})
class HeaderAndRedirectWebFluxTest {

    @Autowired ApplicationContext context;
    @Autowired OrderCounter counter;

    WebTestClient client;

    @BeforeEach
    void setup() {
        counter.reset();
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .baseUrl("http://local.test")
            .build();
    }

    // The @Test methods in Sections 9–17 belong inside this class.
}
```

`bindToApplicationContext` wires the **WebFlux handler chain with Spring Security**, opening no TCP port. `apply(springSecurity())` enables security test support for `mockUser` and `csrf`. The test class uses HTTP by default for most assertions; to simulate HTTPS, build a mutated client with `client.mutate().baseUrl("https://local.test").build()`. Simulating the scheme **does not replace real TLS tests**.

The counter resets in `@BeforeEach`; because the Spring test context shares beans, these tests assume sequential execution. If parallel JUnit execution is enabled, isolate counter and session state per test instance.

### 8.4. Never Use `bindToController` to Claim Header Writers Are Active

```java
WebTestClient controllerOnly =
    WebTestClient.bindToController(
        new HeaderRedirectController(new OrderCounter()))
    .build();
```

That client loads only the controller and minimal WebFlux infrastructure; it **does not load `HeaderRedirectSecurityConfig` or the Security WebFilters**. Missing `nosniff` or HSTS in a controller-only test says nothing about production Security config. For Security-generated headers and redirects, bind the application context or a real HTTP server.

## 9. Testing Security Headers on HTTP 200

### 9.1. `nosniff`, `X-Frame-Options`, and Cache-Control

Add to `HeaderAndRedirectWebFluxTest`:

```java
@Test
void publicHtmlGetsSecurityHeaders() {
    client.get().uri("/public/document")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(
            org.springframework.http.MediaType.TEXT_HTML)
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff")
        .expectHeader().valueEquals(
            "X-Frame-Options", "DENY")
        .expectHeader().valueMatches(
            "Cache-Control", "(?i).*no-store.*");
}
```

These assertions rely on the **active chain**: default Security headers enabled and HTML passing through the chain. Never assume HTTP 200 responses from a *CDN or proxy* automatically carry these headers.

### 9.2. Explicitly Configured CSP: Assert Both Header Name and Directives

```java
@Test
void htmlGetsExplicitCspPolicy() {
    client.get().uri("/public/document")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().value("Content-Security-Policy", value -> {
            assertTrue(value.contains("default-src 'self'"));
            assertTrue(value.contains("object-src 'none'"));
            assertTrue(value.contains("base-uri 'self'"));
            assertTrue(value.contains("frame-ancestors 'none'"));
        });
}
```

`Content-Security-Policy` **is not populated with a complete policy by default**; this test passes because `HeaderRedirectSecurityConfig` explicitly called `headers.contentSecurityPolicy(...).policyDirectives(...)`. If CSP is set at a CDN and HTML bypasses WebFlux, test through the CDN's public entry point.

### 9.3. Do Not Depend on CSP Directive Ordering

Browsers parse CSP by directive structure rather than requiring a hard-coded string order:

```text
default-src 'self'; object-src 'none'; base-uri 'self'
```

and

```text
base-uri 'self'; object-src 'none'; default-src 'self'
```

are equivalent for many policies. Assert the required directives and test CSP in a real browser rather than demanding exact full-string equality if frameworks or CDNs reorder directives. Still, never check only header *presence*: a policy like `default-src *; script-src * 'unsafe-inline'` remains dangerous.

### 9.4. HTML Must Come from the Real Response Owner

CSP `frame-ancestors` and `X-Frame-Options` matter on the **document the browser renders or frames**. If production serves React SPA HTML from Nginx while Spring Security serves only JSON, CSP on JSON responses does not protect Nginx's HTML document. Identify the owner of `index.html` and login pages, and test at the hostname/port real users hit.

## 10. Cache Headers on Static Assets vs Sensitive Pages

In our fixture, `GET /public/cacheable` sets explicit `Cache-Control: public, max-age=3600`.

```java
@Test
void explicitPublicCachePolicyIsNotSilentlyOverwritten() {
    client.get().uri("/public/cacheable")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().value("Cache-Control", value -> {
            assertTrue(value.contains("public"));
            assertTrue(value.contains("max-age=3600"));
        })
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
```

Never apply `Cache-Control: public` to personalized content, CSRF bootstrap tokens, or login pages just for performance. For hashed JS/CSS assets, public caching is appropriate when URLs/versions are immutable and invalidation is handled cleanly.

### 10.1. Cache Policy Matrix

| Response | Cache Policy to Test | Rationale |
| --- | --- | --- |
| `GET /account/home` | Typically `no-store` for sensitive data | Prevents viewing cached content after logout |
| `GET /login` | Do not cache personalized forms/tokens | Prevents stale forms or tokens |
| `GET /public/csrf` | `no-store` set by endpoint | Token bound to session/request handler |
| `GET /public/cacheable` | `public, max-age=3600` in fixture | Non-personal public content |
| `GET /public/go` 302 | Per redirect policy; avoid unintended caching | Prevents stale redirects |
| `POST /account/orders` 303 | Never cache private mutations | Redirect must not leak data |

**Note:** Security's cache writer generally leaves controller-set headers intact. To verify a *safe policy*, assert both content sensitivity and cache headers rather than expecting every response to carry the exact same header.

## 11. Testing Controller Redirects: Status and `Location` Together

### 11.1. Valid 302 Redirect

```java
@Test
void controllerRedirectHasExpectedLocationAndHeaders() {
    client.get().uri("/public/go")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.FOUND)
        .expectHeader().valueEquals(
            "Location", "/public/landing")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff")
        .expectHeader().valueEquals(
            "X-Frame-Options", "DENY");
}
```

Status 302 is an **intentional controller response**. It is neither an authentication redirect (route is public) nor an HTTPS redirect (`redirectToHttps` is off in this fixture). Keeping them distinct clarifies root causes.

### 11.2. 307 Redirect Preserving Method on the Next Request

```java
@Test
void temporaryRedirectUses307Not302() {
    client.get().uri("/public/keep-method")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.TEMPORARY_REDIRECT)
        .expectHeader().valueEquals(
            "Location", "/public/landing");
}
```

Never use 307/308 on login or payment POSTs unless you explicitly intend to replay the method and body: user agents may resend credentials or payload to the redirect target. For Post/Redirect/Get, deliberately use 303.

### 11.3. Test Hop by Hop So 302s Are Not Hidden

```java
@Test
void redirectedTargetRespondsSuccessfullyWhenFetchedSeparately() {
    client.get().uri("/public/go")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.FOUND)
        .expectHeader().valueEquals(
            "Location", "/public/landing");

    client.get().uri("/public/landing")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("landing");
}
```

These are **two independent requests**. They prove the destination exists, but do not test browser auto-follow, cross-host cookie transfer, or proxy-inserted hops. Cover those in E2E tests.

### 11.4. Redirects Must Never Send Users to Input-Controlled Hosts

`/public/choose` maps **allowed keys** rather than using `next` directly as `Location`:

```java
@Test
void untrustedNextParameterCannotCreateOpenRedirect() {
    client.get()
        .uri(uri -> uri.path("/public/choose")
            .queryParam("next", "https://attacker.example/phish")
            .build())
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.SEE_OTHER)
        .expectHeader().valueEquals(
            "Location", "/public/landing");
}

@Test
void knownRedirectKeyCanTargetAccountPage() {
    client.get().uri("/public/choose?next=account")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.SEE_OTHER)
        .expectHeader().valueEquals(
            "Location", "/account/home");
}
```

The second test **does not authenticate** the user: redirecting to `/account/home` is a public 303 response; when the browser subsequently requests `GET /account/home`, Security still redirects to `/login`. That is right—a redirect target never replaces authorization.

### 11.5. Open Redirect Payloads to Cover with Negative Tests

Whenever an app accepts `returnTo` or `next` parameters, guard against input variants:

| Input | Risk | Fixture Expectation |
| --- | --- | --- |
| `https://attacker.example` | External phishing | Internal fallback path |
| `//attacker.example/path` | Scheme-relative external host | Internal fallback path |
| `http://localhost:8080/admin` | Internal/local address leak | Internal fallback path |
| `%2f%2fattacker.example` | Encoded scheme-relative | Fallback after decode/validation |
| `\\attacker.example` | Divergent browser normalization | Fallback |
| `javascript:...` | Unsafe scheme | Fallback |
| `landing` | Valid key | `/public/landing` |
| `account` | Valid key | `/account/home` |

Never concatenate raw, unnormalized user input into `Location`. The most auditable pattern maps keys → **fixed paths**; when external URLs are truly required, enforce a strict server-side allowlist of **scheme, host, port, and path**.

## 12. POST/Redirect/GET: Testing 303 and Side Effects

`POST /account/orders` is protected by auth and CSRF. On success, the controller records the order and returns 303 to `/account/home`.

### 12.1. POST Missing CSRF Must Be Rejected

```java
@Test
void unsafePostWithoutCsrfIsRejectedBeforeRedirectHandler() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/account/orders")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.value());
}
```

Seeing no `Location` on 403 is normal: CSRF must block the request **before** the handler creates an order and emits 303. If a tokenless POST in a browser chain returns 303, check whether CSRF was disabled/ignored or a shared client accidentally attached `csrf()`.

### 12.2. Authenticated POST + Valid Mock CSRF Positive Control Returns 303

```java
@Test
void successfulPostReturns303SeeOtherWithSafeLocation() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/account/orders")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.SEE_OTHER)
        .expectHeader().valueEquals(
            "Location", "/account/home")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");

    assertEquals(1, counter.value());
}
```

`csrf()` here is a **mock test helper satisfying CSRF**; it does not prove real token repositories or session cookies work. Write a `GET /public/csrf` → POST round-trip with real session cookies and headers or a live HTTP server test to verify real tokens.

### 12.3. Follow-Up GET Does Not Repeat Order Creation

```java
@Test
void getAfter303DoesNotRepeatPostSideEffect() {
    client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/account/orders")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.SEE_OTHER);

    assertEquals(1, counter.value());

    client.mutateWith(mockUser("alice"))
        .get().uri("/account/home")
        .exchange()
        .expectStatus().isOk();

    assertEquals(1, counter.value());
}
```

This checks **demo-level PRG business idempotency**. 303 alone does not prevent double-submission if a browser sends **two separate POSTs**; protecting payments or orders against duplicates requires domain/API idempotency keys and deduplication.

## 13. Testing Unauthenticated Redirects: `/account/home` → `/login`

Reactive Spring Security form login typically uses `RedirectServerAuthenticationEntryPoint` to send browsers to the login page—**unlike** an API Resource Server returning 401 JSON/`WWW-Authenticate`.

### 13.1. Anonymous Requests Must Have a Valid `Location`

```java
@Test
void anonymousBrowserRequestRedirectsToLogin() {
    client.get().uri("/account/home")
        .accept(org.springframework.http.MediaType.TEXT_HTML)
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().valueMatches(
            "Location", ".*/login(?:[?].*)?$")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
```

The `[?]` in Java regex matches a literal query-string question mark; `Location` may be relative (`/login`) or an absolute URL built by a redirect strategy depending on configuration. If your app explicitly guarantees `Location: /login`, you can use `valueEquals("Location", "/login")`. Never hard-code local hostnames when running behind proxies.

### 13.2. Logged-In Mock Principal Is Not Redirected

```java
@Test
void authenticatedBrowserCanReadAccountWithoutRedirect() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/account/home")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("account-home");
}
```

This pair of tests confirms the 302 came from the **authentication entry point** rather than the `/account/home` controller, which only returns `"account-home"`.

### 13.3. Default Generated Login Page Is Reachable

```java
@Test
void generatedLoginPageIsReachableAndHasHeaders() {
    client.get().uri("/login")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff")
        .expectHeader().valueMatches(
            "Cache-Control", "(?i).*no-store.*");
}
```

With `formLogin(Customizer.withDefaults())`, Spring Security generates a default login page. If your app switches to `formLogin(form -> form.loginPage("/signin"))`, the app must actually render `/signin`, handle error pages, and permit access—**never assume Spring still generates a default page at `/login`**.

### 13.4. Saved Requests and Cookies Affect Post-Login Destination

`RedirectServerAuthenticationEntryPoint` can coordinate with `ServerRequestCache` to remember the target resource; the authentication success handler redirects to the saved request or default target depending on configuration/version. When testing:

```text
1. GET /account/home (anonymous)
   -> 302 Location: /login
   -> may create session / request-cache cookie

2. GET /login with latest cookie
   -> login form + CSRF token

3. POST /login with username/password and CSRF from form
   -> 3xx Location: saved target or default target

4. GET Location with authenticated session cookie
   -> 200 when authorized
```

**Do not assert "login success always redirects to `/`" if the request cache saved `/account/home`.** Match your test to the project's actual strategy and preserve the latest session cookie across hops.

## 14. Testing Login Failure and Logout Redirects

### 14.1. Invalid Password Redirects to Error Page

In our fixture, test-only user `alice` has password `test-only-password`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

@Test
void invalidFormCredentialsRedirectToErrorPage() {
    client.mutateWith(csrf())
        .post().uri("/login")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(
            "username", "alice")
            .with("password", "incorrect-password"))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().valueMatches(
            "Location", ".*/login[?]error(?:$|&.*)");
}
```

`csrf()` here is a mock helper isolating the authentication failure. Without a CSRF token, `POST /login` is rejected **before the password is even checked**, so the test stops measuring the failure redirect. Live HTTP form-login tests must extract the token from `/login` or `/public/csrf` and submit the matching `WebSession` cookie and form parameter.

### 14.2. Logout Is Also an Unsafe Request Requiring CSRF

```java
@Test
void logoutPostWithoutCsrfIsRejected() {
    client.mutateWith(mockUser("alice"))
        .post().uri("/logout")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void logoutPostWithMockCsrfRedirectsToLogin() {
    client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/logout")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().valueMatches(
            "Location", ".*/login[?]logout(?:$|&.*)");
}
```

Reactive Spring Security provides logout support via `LogoutWebFilter`. By default, a valid POST logout redirects to `/login?logout`. **Never convert logout to a state-changing GET** just to "fix" a POST 403.

### 14.3. Logout Redirect Success ≠ WebSession Destroyed

Reactive logout docs note clearing `SecurityContext`/CSRF and redirecting to login; apps **may need to add `WebSessionServerLogoutHandler`** to invalidate the entire `WebSession`. One concrete setup:

```java
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

var logoutHandler = new DelegatingServerLogoutHandler(
    new SecurityContextServerLogoutHandler(),
    new WebSessionServerLogoutHandler()
);

http.logout(logout -> logout.logoutHandler(logoutHandler));
```

This is a **Security chain customization snippet**, not code to drop into the JUnit class above. Verify after logout that **requests with the old cookie can no longer access protected resources**, old CSRF tokens cannot be replayed against policy, and session IDs/cookies clear properly. A lone 302 redirect never proves all post-logout invariants hold.

### 14.4. Never Use `mockUser` to Claim Real Session Logout Works

`mockUser` creates a principal in the mock exchange; it **does not** perform real login or persist `SecurityContext` into `WebSession` like form login. To test saved requests, session rotation, login success, and logout invalidation, run a live HTTP round-trip with **real cookies + CSRF + form credentials** in a test profile.

### 14.5. Headers on 302/303 Must Be Checked on the Exact Response

```java
@Test
void loginRedirectIsStillPartOfSecurityHeaderPolicy() {
    client.get().uri("/account/home")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
```

This tests headers written onto a **redirect response from the Security pipeline**. If missing, check header writers and response commit order; however, if an **edge proxy ahead of Spring** generated the redirect, configure and test headers at the edge—never expect Spring to add headers to responses it does not own.

## 15. Testing HSTS Only on HTTPS

Spring Security enables HSTS support by default for HTTPS. The HSTS header is a **hostname-level commitment** telling browsers to use HTTPS on future visits; it does not upgrade the current plain HTTP request, and browsers ignore HSTS sent over plaintext HTTP.

### 15.1. Comparing Mock HTTP and HTTPS Requests

In `HeaderAndRedirectWebFluxTest`, an HTTP request:

```java
@Test
void hstsIsNotWrittenOnPlainHttpResponse() {
    client.get().uri("/public/document")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .doesNotExist("Strict-Transport-Security");
}
```

And a mock request with an HTTPS scheme:

```java
@Test
void hstsIsWrittenForMockSecureRequest() {
    WebTestClient httpsClient = client.mutate()
        .baseUrl("https://local.test")
        .build();

    httpsClient.get().uri("/public/document")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().value(
            "Strict-Transport-Security",
            value -> assertTrue(value.contains("max-age=")));
}
```

The goal is proving **the header writer reacts to request scheme** in a mock context. If a mock request lacks the right scheme due to a custom builder, inspect `ServerHttpRequest.getURI()` or `baseUrl`. This test **does not** perform a TLS handshake, validate browser certificate trust, or verify ingress/CDN header emission.

### 15.2. HSTS Does Not Equal HTTP → HTTPS Redirect

| Feature | Triggered By | Response / Behavior |
| --- | --- | --- |
| `Strict-Transport-Security` | Header writer on HTTPS | Browser remembers HTTPS policy for the hostname |
| `redirectToHttps` | Configured Security rule | HTTP request gets 3xx `Location` to HTTPS |
| Ingress `http→https` | Proxy / load balancer | Edge returns 301/302/307/308; app may never receive HTTP |
| Browser HSTS preloaded | Preload list / cached state | Browser upgrades requests before sending HTTP |

A site can have valid HTTPS HSTS while plain HTTP is dropped at the network edge by design. Conversely, HTTP → HTTPS 301 can work while HTTPS responses lack HSTS. Test both policies separately when operationally required.

### 15.3. Customizing HSTS Requires Hostname-Wide Review

Spring Security Reactive supports:

```java
import java.time.Duration;

http.headers(headers -> headers.hsts(hsts -> hsts
    .includeSubdomains(true)
    .maxAge(Duration.ofDays(365))
    .preload(true)
));
```

This is a **deliberate configuration change**—do not copy it onto staging domains that have HTTP-only subdomains. The `preload` directive **does not automatically register your hostname in browser preload lists**; it signals intent, while submission has strict prerequisites and processes. Verify all subdomains, HTTPS redirects, and valid TLS certificates first.

## 16. `redirectToHttps`: Testing Scheme-Based 3xx `Location`

When the app itself must redirect HTTP to HTTPS (rather than delegating fully to ingress), `ServerHttpSecurity.redirectToHttps` provides a WebFlux-specific filter. Spring Security docs show:

```java
http.redirectToHttps(Customizer.withDefaults());
```

To test **HTTPS redirects independently**, do not drop this filter into the earlier fixture and turn every HTTP test into a 3xx. Create a **separate replacement** config and test context.

### 16.1. Dedicated Security Config for HTTPS Redirects

```java
package com.example.protection.redirects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class HttpsRedirectSecurityConfig {
    @Bean
    SecurityWebFilterChain https(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth.anyExchange().permitAll())
            .redirectToHttps(Customizer.withDefaults())
            .build();
    }
}
```

**Never load `HeaderRedirectSecurityConfig` alongside this** unless intentionally configuring multiple ordered chains. This is an isolated fixture for testing HTTPS redirects.

### 16.2. HTTP Request Redirected to HTTPS

```java
@SpringJUnitConfig(classes = {
    RedirectWebConfig.class,
    HttpsRedirectSecurityConfig.class
})
class HttpsRedirectTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .baseUrl("http://public.example.test")
            .build();
    }

    @Test
    void httpRequestGetsHttpsLocation() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectHeader().value("Location", location -> {
                java.net.URI target = java.net.URI.create(location);
                assertEquals("https", target.getScheme());
                assertEquals("public.example.test", target.getHost());
                assertEquals("/public/ping", target.getPath());
            });
    }

    @Test
    void alreadyHttpsRequestIsNotRedirected() {
        WebTestClient httpsClient = client.mutate()
            .baseUrl("https://public.example.test")
            .build();

        httpsClient.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff")
            .expectHeader().exists("Strict-Transport-Security");
    }
}
```

This test uses the same JUnit/`@SpringJUnitConfig`, `@Autowired ApplicationContext`, `WebTestClient`, and `springSecurity()` imports as Section 8.3. It exercises filter logic via the **mock request URI scheme**, not real TLS certificates or network ports. The redirect status code can vary by HTTP redirect strategy; asserting 3xx and **`Location` scheme/host/path** is the core check.

### 16.3. Preventing Redirect Loops Behind TLS Termination

```text
Browser --> HTTPS public.example.com
            |
            v
       Ingress terminates TLS
            |
            +--> HTTP internal service
                      |
                      v
              Spring WebFlux sees http?
                      |
                      +--> redirects to https://public.example.com
                               |
                               +--> Browser hits HTTPS again -> LOOP
```

If the application sees only `http` without processing trusted forwarded metadata properly, `redirectToHttps` loops even though the user is already on HTTPS. Standard remedies:

- Ingress owns HTTPS redirects and Spring omits duplicate redirects, **or**
- Spring trusts `Forwarded`/`X-Forwarded-Proto` **strictly from trusted reverse proxies**, or
- An explicit `httpsRedirectWhen` matcher matches your topology.

Spring Boot provides `server.forward-headers-strategy` per version; configure it strictly around network trust boundaries. **Never blindly trust client-supplied `X-Forwarded-*` headers from the public Internet**, as attackers can spoof scheme or host.

### 16.4. Avoiding Internal Hostname/Port Leaks in `Location`

HTTPS redirect targets must use a valid public hostname and port. A redirect like:

```http
Location: https://service.default.svc.cluster.local:8080/account/home
```

breaks browser navigation and exposes internal topology. Never assert only that `Location` starts with `https://`; parse it and assert `target.getHost()`, `getPort()`, path, and query match your public contract. For multi-tenant domains, allowlist verified hosts rather than reading arbitrary untrusted `Host` headers.

## 17. Custom Headers: CSP, Referrer-Policy, and Frame Controls

### 17.1. `Referrer-Policy` Must Be Tested Against Project Policy

Per current Reactive docs, `Referrer-Policy` may default to `no-referrer`. If your product needs a different policy like `same-origin` or `strict-origin-when-cross-origin`, configure it explicitly and test it:

```java
import org.springframework.security.web.server.header.ReferrerPolicyServerHttpHeadersWriter.ReferrerPolicy;

http.headers(headers -> headers
    .referrerPolicy(referrer -> referrer
        .policy(ReferrerPolicy.SAME_ORIGIN)
    )
);
```

Test for the **explicitly configured variant**:

```java
@Test
void configuredReferrerPolicyIsExposedOnDocument() {
    client.get().uri("/public/document")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Referrer-Policy", "same-origin");
}
```

This test **does not belong** in Section 8's base fixture unless you added the `referrerPolicy` config; otherwise assert your resolved version's default or omit it.

### 17.2. Frame Policy Must Align with CSP

```java
import org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter.Mode;

http.headers(headers -> headers
    .frameOptions(frame -> frame.mode(Mode.SAMEORIGIN))
);
```

If the product must allow **same-origin** iframe embedding, test `X-Frame-Options: SAMEORIGIN` and update CSP `frame-ancestors 'self'` accordingly. If CSP remains `frame-ancestors 'none'`, CSP-aware browsers **still block the iframe** even after `X-Frame-Options` becomes `SAMEORIGIN`. Never update one header while forgetting the other.

### 17.3. CSP Report-Only vs Enforcement

Spring Security Reactive supports:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(policy -> policy
        .policyDirectives(
            "default-src 'self'; object-src 'none'")
        .reportOnly()
    )
);
```

When testing this variant, assert `Content-Security-Policy-Report-Only` **rather than** expecting enforcing `Content-Security-Policy`. Report-only collects violation telemetry for tuning and never replaces enforcement. For CSP reporting endpoints, review sampling, rate limits, privacy, retention, and ensure reports do not leak sensitive data.

### 17.4. `Permissions-Policy` and Modern Headers

If your application restricts camera, microphone, or geolocation access, configure and test `Permissions-Policy` per browser compatibility. This is separate from CSP; never assume `nosniff` and `frame-ancestors` restrict hardware permissions. Cross-Origin-Opener/Embedder/Resource Policies (COOP/COEP/CORP) also need alignment with frontend and third-party integrations—never enable them en masse without browser testing.

### 17.5. Never Disable All Header Writers to Fix One Rule

Dangerous example:

```java
// NOT recommended when you only want to adjust CSP or frame policy:
http.headers(headers -> headers.disable());
```

Disabling all headers strips `nosniff`, cache-control, frame protection, HSTS, and other defaults from the Security chain. Adjust **only the specific spec** you need and keep regression tests for all remaining defaults.

## 18. Multi-Chain: Headers and Redirects Belong to the Selected Chain

Applications often combine a browser session chain and a Bearer-only API chain. Those two client classes require **different authentication entry points**.

### 18.1. Two-Chain Illustrative Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
@Order(1)
SecurityWebFilterChain api(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        // Exempt CSRF ONLY if the API is truly Bearer-only, never accepting
        // browser auto-attached credentials: requires threat-model review.
        .csrf(csrf -> csrf.disable())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browser(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**", "/login").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

This **replaces** `HeaderRedirectSecurityConfig` in a separate context/app rather than running alongside another unordered fallback chain. The API chain requires OAuth2 Resource Server dependencies and a real `ReactiveJwtDecoder`/issuer config; it is not a standalone runnable JWT demo on its own.

### 18.2. Tests Distinguishing Browser 302 from API 401

```java
@Test
void anonymousBrowserGetsLoginRedirect() {
    // Targets a two-chain context with an /account/home handler:
    client.get().uri("/account/home")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");
}

@Test
void anonymousBearerApiGetsUnauthorizedNotLoginRedirect() {
    // Targets a two-chain context with a protected /api/profile handler:
    client.get().uri("/api/profile")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().doesNotExist("Location");
}
```

This is a **test template for a two-chain setup**; it does not run verbatim on our base fixture because the base fixture lacks `ReactiveJwtDecoder` and `/api/profile`. The resource-server entry point may include `WWW-Authenticate: Bearer` on 401; real HTTP tests should exercise the JWT decoder/issuer rather than `mockJwt()` when verifying invalid/expired tokens.

### 18.3. Header Policies Differ Per Chain, Yet HSTS Applies Per Host

`headers(...)` is configured independently on each `SecurityWebFilterChain`. If the browser chain sets CSP while the API chain does not, JSON API responses lack HTML CSP—often intentionally. However, HSTS has **browser-wide scope by hostname**, regardless of which chain emitted it. Therefore:

- Test headers on each path/chain group.
- Ensure frontend HTML receives CSP from its actual response owner.
- Verify HSTS on the public HTTPS hostname, not only one API path.
- Do not strip all headers from the API chain assuming the browser chain "protects everything."

### 18.4. Matchers and Response Owners Affect Redirects

`/api/**` does not cover `/api-v2/**`. If a new API falls into the browser fallback chain, anonymous JSON clients receive **302 `/login`** instead of **401**. This is a common regression when splitting chains: test sample routes for each API group, management endpoints if exposed, and paths rewritten by ingress.

## 19. `@WebFluxTest` Slices, Full Contexts, and Test Dependency Wiring

### 19.1. Slice Tests Must Import Custom Security Configurations

Spring Boot's `@WebFluxTest` loads only the web slice; **custom `SecurityWebFilterChain` beans, header writers, and controller dependencies are not guaranteed to match the full app**. Without importing `HeaderRedirectSecurityConfig`, you may silently run Spring Security defaults that differ from production.

**Spring Boot 3.5 package** example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@WebFluxTest(HeaderRedirectController.class)
@Import({
    HeaderRedirectSecurityConfig.class,
    HeaderRedirectSliceTest.TestBeans.class
})
class HeaderRedirectSliceTest {

    @TestConfiguration
    static class TestBeans {
        @Bean
        OrderCounter counter() {
            return new OrderCounter();
        }
    }

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void htmlHasConfiguredCspInSlice() {
        client.get().uri("/public/document")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().exists("Content-Security-Policy");
    }
}
```

This is a **slice test skeleton**: depending on Boot version and component scanning, verify how many `SecurityWebFilterChain` beans are loaded, along with test user stores, codecs, `@ControllerAdvice`, and filter ordering. If slice wiring diverges too far from production, use full-context `@SpringBootTest` instead of mocking away Security.

### 19.2. Boot 4 Moves WebFlux Test Annotation Packages

```java
// Boot 4:
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;

// Boot 3.5:
// org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest
// org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient
```

Never mix both import sets. Pick the test starter and version aligned with your BOM, especially when moving to Spring Framework 7 or Security 7. Mock `WebTestClient` follows the same principles, while Boot annotation packages changed between lines.

### 19.3. Full Context Can Still Use Mock HTTP

```java
@SpringBootTest
class FullHeaderRedirectTest {
    @Autowired ApplicationContext context;

    @Test
    void configuredPolicyAppliesInFullContext() {
        WebTestClient client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();

        client.get().uri("/public/document")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().exists("Content-Security-Policy")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }
}
```

`@SpringBootTest` with the default web environment does not start a TCP server. Requests still run over mock exchanges against the full Spring context—great for bean wiring, not a test of public HTTPS.

## 20. Live HTTP and Browser E2E: What Mocks Cannot Prove

### 20.1. `RANDOM_PORT`: Testing Headers and Redirects Over Network

In a Spring Boot WebFlux test app with the fixture Security and controller beans:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class LiveHeaderRedirectTest {

    @Autowired WebTestClient http;

    @Test
    void publicHtmlHasHeadersOverRealHttp() {
        http.get().uri("/public/document")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().exists("Content-Security-Policy")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void anonymousProtectedPageRedirectsOverRealHttp() {
        http.get().uri("/account/home")
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectHeader().exists("Location");
    }
}
```

The `@AutoConfigureWebTestClient` import above is for Boot 3.5; Boot 4 uses `org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient`. `RANDOM_PORT` tests usually speak plain local HTTP, so do not assert HSTS unless the test server actually enables TLS.

### 20.2. Live Login POSTs Must Carry **Real** CSRF Tokens

`SecurityMockServerConfigurers.csrf()` and `mockUser()` work only with the mock WebFlux handler builder; they cannot inject principals or CSRF tokens over TCP. To test real form login:

1. GET `/public/csrf` to capture `CsrfEnvelope` and the session cookie.
2. POST `/login` with form credentials, the matching token field/header, and the session cookie.
3. Assert 3xx status, expected `Location` per strategy (default/home/saved request), and capture any **new** session cookie if auth rotated it.
4. GET `/account/home` with the latest authenticated session cookie, asserting 200 and security headers.
5. POST `/logout` with a valid CSRF token for the logged-in state; assert redirect and state removal per logout config.
6. Retry `GET /account/home` with the old cookie and confirm it is rejected/redirected without leaking data.

Fragment showing a real login POST:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

http.post().uri("/login")
    .cookie("SESSION", sessionIdFromBootstrap)
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters
        .fromFormData("username", "alice")
        .with("password", "test-only-password")
        .with("_csrf", tokenFromBootstrap))
    .exchange()
    .expectStatus().is3xxRedirection()
    .expectHeader().exists("Location");
```

`sessionIdFromBootstrap` and `tokenFromBootstrap` must come from a live GET in the same HTTP client—never hard-coded. For custom CSRF parameter names or XOR handlers, extract the exact `parameterName` and exposed token while keeping the cookie. Use **test-only credentials** and never record credentials or tokens in shell history, CI logs, or screenshots.

### 20.3. Testing TLS and Public Hosts with `curl`

On HTTPS staging:

```bash
curl -sSI 'https://app.example.com/public/document'
```

Inspect `Strict-Transport-Security`, `Content-Security-Policy` (if this HTML owner sets it), `X-Frame-Options`, `X-Content-Type-Options`, and cache headers.

Check HTTPS redirects **without auto-following**:

```bash
curl -sSI 'http://app.example.com/account/home'
```

Verify 3xx status plus `Location` scheme, host, and path. Note `-I` sends HEAD, which can differ from GET/POST; when policy depends on method, use:

```bash
curl -sS -D - -o /dev/null 'http://app.example.com/account/home'
```

Only in a separate step should you run `curl -L` to inspect the full chain. Using `-L` immediately shows only the final hop and hides headers on intermediate 301/302 responses.

### 20.4. Using a Browser to Verify CSP and HSTS Enforcement

`WebTestClient` does not enforce browser Content Security Policy, iframe sandboxing, HSTS preloading, mixed-content upgrades, or cross-site cookie rules. Verify via browser automation or DevTools on the **public HTTPS origin**:

- Does CSP block disallowed inline or external scripts?
- Do `frame-ancestors` and `X-Frame-Options` prevent unwanted framing?
- Does the browser accept HSTS on the hostname with a trusted certificate?
- Are `Secure`/`SameSite`/`HttpOnly` cookies accepted and scoped to the right domain?
- Does the redirect chain preserve scheme/host/path without loops or downgrades?
- Is SPA `fetch` blocked by `connect-src` or CORS even when the API returns 200?

Sanitize any artifacts from browser E2E runs; never publish session cookies, auth tokens, raw CSRF tokens, or real account details.

### 20.5. Never Infer Edge Behavior from App Responses

```text
Browser
  |
  +-- HTTP :80 --> CDN/Ingress 301 Location: https://...
  |                  (Response owned by edge)
  |
  +-- HTTPS :443 --> CDN (serves index.html + CSP/HSTS?)
                       |
                       +--> WebFlux API (JSON, auth, CSP?)
```

When an HTTP redirect is emitted entirely by the edge, Spring Security **never runs** for that HTTP request. When HTML is served by a CDN, WebFlux JSON API headers do not protect the HTML. Separate tests clearly by **CSP owner**, **HSTS owner**, **redirect owner**, and **cookie owner** rather than asserting every header on one arbitrary URI.

## 21. Diagnostic Runbook for WebFlux Header and Redirect Failures

### Issue A — Anonymous `GET /account/home` Returns 401 Instead of 302

**Possible causes:** The chain uses HTTP Basic or Bearer entry points, content negotiation/`Accept` selected a different entry point, the route hit the API chain, or `formLogin` is not configured. A JSON API **may rightly** return 401, whereas a browser form-login chain **normally expects** 302.

**Diagnosis:** Inspect `securityMatcher`/`@Order`, `formLogin(...)`/`httpBasic(...)`/`oauth2ResourceServer(...)`, and `WWW-Authenticate`. Test with `Accept: text/html` to isolate browser flows without adding redirects to API clients blindly.

### Issue B — Login Redirect Returns 302 with the Wrong `Location`

**Possible causes:** Custom `loginPage` moved `/login` to `/signin`, context path/prefix rewrites differ, a saved request overrides the target, or a redirect strategy emits an absolute URL instead of relative. Assert `Location` against your **actual chosen policy** rather than assuming where browsers end up.

### Issue C — Login Redirect Succeeds, Yet Protected Resources Still Return 401/302

**Possible causes:** `SESSION` cookie was not preserved, `SecurityContext` was not saved/loaded, session ID rotated on login, cookie `Path`/`SameSite`/`Secure` failed, or a proxy rewrote paths. A 3xx login success **does not prove** subsequent requests are authenticated.

**Check:** Track `Set-Cookie` across hops, submit the latest cookie on a protected GET, and assert 200. Test `WebSession` storage and logout/invalidation separately.

### Issue D — `POST /login` Returns 403 Instead of Redirecting to `/login?error`

**Possible causes:** Missing/invalid CSRF token or the client omitted the session cookie used to generate the token, causing `CsrfWebFilter` to reject the request **before the authentication failure handler runs**.

**Fix:** In mock tests isolating credential errors, add `mutateWith(csrf())`; in live HTTP tests, fetch a token from the form or `GET /public/csrf` and send the matching cookie and field. Never disable CSRF on login to make a test pass.

### Issue E — Logout Redirects 302, Yet the Old Session Still Works

**Possible causes:** Logout cleared only `SecurityContext`/CSRF per default config without invalidating the full `WebSession`, the client kept a cookie or remember-me token, or the test used `mockUser` so there was no real session auth to delete.

**Check:** Perform real authentication, POST logout with CSRF, then retry a protected GET with the old cookie and assert denial; if full invalidation is required, configure `WebSessionServerLogoutHandler` and verify the store/cookie.

### Issue F — `X-Content-Type-Options` Missing on 302

**Possible causes:** A gateway emitted the redirect before reaching WebFlux, header writers were disabled on the selected chain, or a custom filter committed early. Identify the redirect **owner** and compare against 200 responses on the same chain.

**Check:** Test both controller redirects and Security redirects, then test the public edge. Never expect Spring to add headers to CDN-owned responses.

### Issue G — `Strict-Transport-Security` Missing on Local HTTP

**Explanation:** HSTS is never sent over plain HTTP by specification. Absence on mock or local `http://localhost:...` is **normal**.

**Check:** Use a mock HTTPS request scheme to test writer logic and a public HTTPS URL with a valid cert to verify deployment. Never emit HSTS over plain HTTP just to turn a test green.

### Issue H — Infinite Redirect Loop on Public HTTPS

**Possible causes:** Ingress terminates TLS while the backend still sees plain HTTP, both ingress and Spring issue redirects, or trusted forwarded schemes are misconfigured.

**Check:** Inspect each `Location` and status hop without auto-following, verify `Forwarded`/`X-Forwarded-Proto` from **trusted proxies**, and clarify which layer owns redirects. Never trust arbitrary `X-Forwarded-*` headers from the Internet.

### Issue I — `Location` Leaks `service:8080` or Internal Hostnames

**Possible causes:** App built an absolute URL from internal request host/scheme, reverse proxy failed to restore the public host, or a redirect strategy trusted an unsafe `Host` header.

**Check:** Parse `Location` into a `URI` and assert HTTPS scheme, public host, and valid port/path/query—never assert 3xx alone.

### Issue J — `Content-Security-Policy` Missing on SPA Pages

**Possible causes:** CSP was configured only in the Spring WebFlux API while `index.html` is served by a CDN/Nginx, or another Security chain lacked CSP.

**Fix:** Identify the **HTML document** owner, configure CSP there, and test the public URL. CSP on a JSON API never protects HTML served from another host.

### Issue K — CSP Present, Yet Browser Blocks Scripts or Fetch Calls

**Possible causes:** `script-src` lacks valid script sources/nonces/hashes, `connect-src` omits the API/WebSocket origin, inline scripts are blocked, or external hosts are referenced.

**Check:** Read browser DevTools Console and CSP reports, adjust the specific directive minimally, and never resort to `default-src *; script-src * 'unsafe-inline'` to silence errors.

### Issue L — `X-Frame-Options: SAMEORIGIN`, Yet Iframe Still Blocked

**Possible causes:** CSP `frame-ancestors 'none'` is still active or the iframe uses a different origin. Modern browsers prioritize CSP `frame-ancestors` over `X-Frame-Options`. Inspect **both policies** on the HTML document and iframe origin.

### Issue M — Security Cache-Control Replaced by `public`

**Possible causes:** Controller or CDN explicitly set `Cache-Control: public` (default Security header writer leaves existing headers intact), or a CDN rewrote headers downstream.

**Check:** Verify whether the URL contains personal data or CSRF tokens. On private content, `public` is a regression; on hashed public assets, it may be intentional.

### Issue N — CSP Test Passes on 200, Yet Login 302 Lacks Headers

**Possible causes:** Tests only hit the HTML controller without hitting Security's authentication entry point, filter order/chain differed, or a proxy emitted the 302. Add a direct test for **anonymous protected GET** and assert the 302, `Location`, and headers.

### Issue O — Post/Redirect/Get Creates Orders Twice

**Possible causes:** Client sent two POSTs, retried on timeout, user double-clicked, or the app used 307/308 which preserved POST across the redirect. **303 does not enforce idempotency on its own.**

**Check:** Test counters, DB unique constraints, and idempotency keys under simulated retries. Use 303 for true PRG rather than changing status codes to hide double-submits.

### Issue P — POST with `csrf()` Passes, Yet Live HTTP Returns 403

**Explanation:** The mock helper satisfies CSRF in the test builder without bootstrapping real `WebSession`/repository/cookie state over TCP.

**Fix:** Call `GET /public/csrf`, preserve the `SESSION` cookie and exposed token, and POST the real header/form in live tests. Never treat mock redirect tests as full-system CSRF proof.

### Issue Q — Security Headers Missing on Bare OPTIONS

**Possible causes:** `CorsWebFilter` handled preflight ahead of Spring Security, ingress handled OPTIONS, or the request lacked `Origin`/`Access-Control-Request-Method`.

**Check:** Verify CORS response semantics separately; preflight responses **do not have to** carry the same header writers as HTML/JSON responses from the Security chain.

### Issue R — Browser Hits CORS Error When API Redirects to Login

**Possible causes:** Cross-origin SPA fetch to `/api/**` anonymously receives a 302 to a login page; the browser follows it and hits CORS or HTML instead of JSON. APIs should return **401/`WWW-Authenticate`** so clients know to authenticate instead of triggering cross-origin browser redirects.

**Fix:** Separate the browser form-login chain from the Bearer/JSON API chain; assert anonymous `/api/**` returns 401 and anonymous `/account/**` returns 302 rather than using one catch-all `formLogin` across APIs.

### Issue S — Adding CORS or CSRF Config Breaks HSTS

**Possible causes:** Editing the chain introduced `headers(headers -> headers.disable())`, routed requests to another chain, or dropped header writers. Re-run the regression matrix per chain and HTTPS endpoint.

### Issue T — `@WebFluxTest` Is Green While Public HTTPS Staging Fails

**Possible causes:** Slice omitted the custom Security chain, host/proxy policies differ, a CDN serves HTML/redirects, headers are overwritten, or cookie schemes mismatch. Run full-context `RANDOM_PORT` and public endpoint tests to pinpoint the failing layer.

### Issue U — Browser Keeps Using an Old Redirect After Server Changes

**Possible causes:** Cached 301/308 or CDN cache, browser-pinned HSTS, a service worker intercepting navigation, or cached redirect responses. Test in a clean profile and inspect cache headers before repeatedly changing Security rules.

### Issue V — Open Redirect via `next`/`returnUrl`

**Possible causes:** Server echoed raw input into `Location`, accepted `//` scheme-relative URLs, failed on mixed-encoded slashes/backslashes, or trusted untrusted `Host`/`X-Forwarded-Host` headers.

**Fix:** Map keys → fixed internal paths or enforce a server-side URI allowlist after normalization; test malicious payloads and assert `Location` never leaves your origin/trust boundary.

## 22. Header + Redirect Regression Matrix

| ID | Request / Scenario | Key Expectation |
| --- | --- | --- |
| H01 | GET `/public/document` | 200, `nosniff` |
| H02 | HTML through Security chain | `X-Frame-Options: DENY` |
| H03 | HTML through configured chain | CSP includes `default-src` / `frame-ancestors` |
| H04 | HTML over HTTP | No HSTS |
| H05 | HTML over mock HTTPS | HSTS with `max-age` |
| H06 | GET `/public/cacheable` | Public cache 3600s, `nosniff` preserved |
| H07 | GET `/public/csrf` | `no-store`, token envelope/session per repo |
| H08 | GET `/public/go` | 302, `Location: /public/landing` |
| H09 | GET `/public/keep-method` | 307, expected `Location` |
| H10 | GET `/public/choose?next=landing` | 303, internal `Location` |
| H11 | `next=https://attacker.example` | No open redirect |
| H12 | `next=//attacker.example` | No open redirect |
| H13 | GET `/account/home` anonymous | 3xx to `/login` |
| H14 | GET `/account/home` mock authenticated | 200, no redirect |
| H15 | GET `/login` | Login page with proper cache/header policy |
| H16 | POST `/login` bad password + CSRF | Error redirect, not CSRF 403 |
| H17 | POST `/login` missing CSRF | Rejected per CSRF policy |
| H18 | POST `/logout` missing CSRF | 403 |
| H19 | POST `/logout` with CSRF | Logout success redirect |
| H20 | Old cookie/session after real logout | Denied private content |
| H21 | POST `/account/orders` missing CSRF | 403, counter 0 |
| H22 | POST `/account/orders` auth + CSRF | 303, `Location: /account/home`, counter 1 |
| H23 | Follow-up GET after 303 | 200, no duplicate order created |
| H24 | Security-emitted 302 | `nosniff` header per chain policy |
| H25 | HTTP request with `redirectToHttps` | 3xx, public HTTPS `Location` |
| H26 | HTTPS request with `redirectToHttps` | No loop; route handled normally |
| H27 | Form-login browser chain anonymous | 302 |
| H28 | Bearer-only API chain anonymous | 401, no login `Location` |
| H29 | Browser / CSP `frame-ancestors` | Framing blocked per policy |
| H30 | SPA CSP `connect-src` | Allows/blocks API per policy |
| H31 | Public HTTPS HSTS through ingress | HSTS on trusted hostname and cert |
| H32 | HTTP → HTTPS at proxy | Proper status, `Location`, and canonical host |
| H33 | CDN HTML and WebFlux JSON | CSP/HSTS verified on respective owners |
| H34 | `@WebFluxTest` slice | Security config confirmed loaded |
| H35 | `@SpringBootTest(RANDOM_PORT)` | Live HTTP headers and redirects |
| H36 | Saved-request login flow | No open redirect; cookies/session valid |
| H37 | Browser cookie `Secure/SameSite/HttpOnly` | Aligned with HTTPS and login/logout |
| H38 | Untrusted origin / CORS | No unauthorized permissions granted |
| H39 | HTTP firewall / edge responses | Status and headers verified on actual owner |
| H40 | Staging canary / rolling deploy | No redirect loops; stable headers |

### 22.1. Never Omit Negative Controls

A suite checking only that a 200 HTML response has CSP and a 302 has `Location` is incomplete. At minimum include:

1. **Anonymous browser redirect** to `/login`, with authenticated browser requests not redirected.
2. **API 401** when Bearer is missing on its dedicated chain, without redirecting to HTML login.
3. **Tokenless POST** rejected and **valid-CSRF POST** returning 303.
4. **`Location` allowlist** blocking external and scheme-relative URLs.
5. **HTTPS-only HSTS** and HTTPS redirects at the designated deployment layer.
6. **CSP on the HTML document** and `no-store` on sensitive content.
7. **Logout/old-cookie replay** rejected under real authentication.
8. **Public HTTPS redirect chain** preserving host/scheme/cookie headers through proxies.

### 22.2. Release-Blocking Conditions

Flag a critical security regression if untrusted parameters redirect users to attacker-controlled domains, HTTPS `Location` headers leak internal hosts, tokenless browser POSTs still execute business logic, logout leaves old sessions usable contrary to contract, or required CSP/HSTS disappears on **HTML or public HTTPS response owners**. Never "fix a test" by disabling header writers or loosening app-wide authorization.

## 23. Practice Exercises

### Exercise 1 — Asserting Headers on Public HTML

Create `GET /public/document` returning HTML and configure a `SecurityWebFilterChain` with explicit CSP. Test `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, anti-cache `Cache-Control`, and CSP `default-src`/`frame-ancestors` via `WebTestClient`. Then disable header writers in a **separate test variant** to watch tests fail, and explain why `headers.disable()` is unacceptable in production.

### Exercise 2 — Static Assets and Cache-Control

Implement `GET /public/cacheable` returning `Cache-Control: public, max-age=3600`. Confirm Security's default writer **does not overwrite** your cache header while still emitting `nosniff`. Contrast with private account `no-store` responses. Why does forcing `no-store` everywhere hurt static asset performance?

### Exercise 3 — Controller 302 and Following Redirects

Implement `GET /public/go` → 302 `Location: /public/landing`. Assert status, exact `Location`, and headers on the 302 response. Then fetch the destination separately and assert 200. Why can an auto-following test asserting only the final 200 hide a bad `Location` on the first hop?

### Exercise 4 — POST/Redirect/GET 303 and CSRF

Implement `POST /account/orders` with a side-effect counter. Reject anonymous or tokenless authenticated calls; return 303 to `/account/home` with counter = 1 for authenticated + valid mock CSRF. Fetch the destination via GET and assert the counter stays 1. Explain 303 vs 307, and why 303 **does not** replace idempotency keys across two separate POSTs.

### Exercise 5 — Anonymous Browser Redirect vs API 401

Configure two `SecurityWebFilterChain` beans: a browser form-login fallback and a narrow `/api/**` Bearer-only chain. Verify anonymous `GET /account/home` returns 302 `/login`, while anonymous `GET /api/profile` returns 401 with no login `Location`. Add a `/api-v2/profile` test to catch uncovered new routes.

### Exercise 6 — Form Login Failure Redirect

Send `POST /login` with a valid username, wrong password, and valid mock CSRF condition, verifying `Location` `/login?error`. Repeat without CSRF and explain why 403 does not prove the auth failure handler is broken. Then replace with live HTTP token/cookie retrieval and a real form POST.

### Exercise 7 — Logout and `WebSession` Invalidation

Log in via a real HTTP form in a test profile and capture the session cookie. POST logout with valid CSRF, assert 3xx, then retry a private GET with the old cookie and assert denial. Add `WebSessionServerLogoutHandler` if policy requires full session invalidation and confirm attributes/auth are cleared. Why is `mockUser()` insufficient for this check?

### Exercise 8 — HTTP vs HTTPS HSTS

In a mock context, verify `http://local.test/public/document` omits HSTS while `https://local.test/public/document` includes it. Then hit public staging HTTPS via `curl`/browser to inspect real HSTS and certificates. If mock HTTPS passes yet browsers see no HSTS, which layers could be responsible?

### Exercise 9 — `redirectToHttps` and Redirect Loops

Use the `HttpsRedirectSecurityConfig` fixture. Test HTTP 3xx with `Location` scheme=https, public host, and preserved path; test HTTPS 200 without redirect. Deploy behind TLS-terminating ingress and intentionally misconfigure forwarded headers on staging to diagnose a redirect loop—without trusting `X-Forwarded-*` from arbitrary clients.

### Exercise 10 — Open Redirects and Normalization

Using `/public/choose?next=...` and a key → fixed-path map, test `https://attacker.example`, `//attacker.example`, encoded slashes, backslashes, `javascript:`, internal hostnames, and valid keys. Assert `Location` never leaves the allowlist or uses dangerous schemes. Explain why a naive `startsWith("/")` check still lets `//attacker.example` slip through.

### Exercise 11 — CSP and Iframes

Configure `frame-ancestors 'none'` and `X-Frame-Options: DENY`, and try framing the HTML from another origin in staging. Switch both to a reviewed `SAMEORIGIN`/`frame-ancestors 'self'` policy and test same-origin vs cross-origin iframes. Why might changing only `X-Frame-Options` fail to produce the expected behavior?

### Exercise 12 — CSP `connect-src` and API Login Redirects

An SPA on origin A calls a WebFlux API on origin B. When an anonymous API call returns 302 `/login`, browser `fetch` reports CORS errors or receives HTML instead of JSON. Split the API to return 401, update CSP `connect-src` and CORS allowlists as needed, and retest in a browser without opening CORS `*` for credentialed sessions.

### Exercise 13 — Header Ownership Behind CDN/Ingress

Diagram the request path: CDN serves `/index.html`, ingress redirects HTTP → HTTPS, and WebFlux serves `/api/**`. For each 200/301/302/401 response, document the owner and expected `CSP/HSTS/nosniff/Location`. Test public HTTP, HTTPS HTML, and API with `curl` **without auto-following redirects**, followed by browser E2E.

### Exercise 14 — Saved Requests Across Login

Send an anonymous `GET /account/home`, capture any cookie from the redirect response, fetch the login page for CSRF, POST credentials + token, verify `Location` matches your saved-request strategy, and GET the target with the authenticated cookie. Why can you not hard-code an assertion that login always redirects to `/` across every version and configuration?

### Exercise 15 — Spring Security/Boot Rollout Audit

After upgrading dependencies via BOM, run tests H01–H40 across mock contexts, live HTTP, and HTTPS staging. Check for changes in default headers (`Referrer-Policy`, cache headers), `Location` formats, login/logout redirects, HSTS, CSP, and cookies. Explain why you must never alter expected test values without analyzing why behavior changed.

## 24. Review Checklist When Testing WebFlux Headers and Redirects

- [ ] Application is confirmed **WebFlux Reactive**; code uses `ServerHttpSecurity`/`SecurityWebFilterChain` and `WebTestClient`, never Servlet `HttpSecurity`/`MockMvc`.
- [ ] Framework/Security/Boot/test dependencies align on the same BOM line, with version-specific APIs verified.
- [ ] Mock tests use `bindToApplicationContext(...).apply(springSecurity())` with the real chain and header policy.
- [ ] If using `@WebFluxTest` slices, custom Security config and controller dependencies are imported explicitly alongside full-context coverage.
- [ ] HTTP 200 HTML tests verify `X-Content-Type-Options: nosniff` and `X-Frame-Options` per policy.
- [ ] `Cache-Control`/`Pragma`/`Expires` tested on private content; personal/CSRF responses are never publicly cached.
- [ ] Explicit public cache policies for hashed static assets are tested separately without stripping `nosniff`.
- [ ] CSP is **configured explicitly**, and key directives are tested on the **HTML response owner**, not only JSON APIs.
- [ ] `Content-Security-Policy-Report-Only` is never mistaken for enforcing CSP.
- [ ] CSP `frame-ancestors` and `X-Frame-Options` align consistently with iframe requirements.
- [ ] `Referrer-Policy`/`Permissions-Policy` are asserted per version and config rather than assumed from Servlet defaults.
- [ ] `headers.disable()` is never used to work around a single directive.
- [ ] Controller 302/303/307 responses assert **status + `Location` + security headers**.
- [ ] 303 is used properly for Post/Redirect/Get without assuming it guarantees idempotency.
- [ ] Intermediate redirect hops are checked rather than asserting only the final auto-followed status.
- [ ] `Location` targets are validated/normalized against external, scheme-relative, and encoded open redirects.
- [ ] `Location` never leaks internal service hostnames/ports or downgrades HTTPS to HTTP unexpectedly.
- [ ] Anonymous browser chain redirects properly to `/login`; authenticated requests are not redirected.
- [ ] Anonymous Bearer/JSON APIs return 401 per policy rather than redirecting to HTML login.
- [ ] Form login with wrong password + valid CSRF verifies the authentication failure redirect.
- [ ] Login/logout POSTs missing CSRF are rejected; CSRF is never disabled to force flows green.
- [ ] Login success/saved-request behavior, latest session cookie, and post-login protected GETs are tested with real auth.
- [ ] Logout redirects are tested alongside clearing `SecurityContext`, CSRF tokens, and invalidating `WebSession` where required.
- [ ] HSTS is asserted **only** on HTTPS responses; mock schemes are not mistaken for real TLS.
- [ ] `redirectToHttps` or ingress redirects have a single clear owner without redirect loops.
- [ ] When `includeSubDomains`/`preload` are enabled, all host/subdomain/TLS prerequisites are verified.
- [ ] Trusted forwarded headers match network topology; untrusted `Host`/`X-Forwarded-*` headers are ignored.
- [ ] CSP/HSTS verified on public HTML hostnames without confusing CDN/Ingress and API owners.
- [ ] Cached 301/308 redirects, browser HSTS pinning, and service workers are considered during debugging.
- [ ] Browser E2E verifies CSP violations, iframes, `SameSite`/`Secure`/`HttpOnly` cookies, CORS, and full redirect chains.
- [ ] Preflight, HTTP firewall, and edge responses are tested at their actual owner rather than expecting Spring headers everywhere.
- [ ] Multi-chain suites include route regressions: browser 302, API 401, fallback, and URL rewrites.
- [ ] Live HTTP tests send real credentials, CSRF tokens, and cookies rather than mock `csrf()`/`mockUser()` over TCP.
- [ ] Rejected CSRF/authorization requests produce zero side effects; domain idempotency is tested where required.
- [ ] Session IDs, passwords, JWTs, and raw CSRF tokens are never written to tests, logs, screenshots, or redirect queries.

## 25. Official Sources and Further Reading

1. [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — default headers, cache-control, nosniff, X-Frame-Options, HSTS, CSP, Referrer-Policy, and customizations.
2. [Spring Security 6.5 — Reactive HTTP Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html) and [Spring Security 7.0 — Reactive Headers](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/headers.html) — verify against your running version rather than Servlet examples.
3. [Spring Security — Reactive HTTPS Redirect / HTTP](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html) — `redirectToHttps`, `httpsRedirectWhen`, HSTS, and proxy considerations.
4. [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html) — purpose and default HTTP security headers.
5. [Spring Security — Getting Started with WebFlux](https://docs.spring.io/spring-security/reference/reactive/getting-started.html) — generated login page, anonymous browser redirect, and Spring Boot security flow.
6. [Spring Security — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html) — `LogoutWebFilter`, CSRF/security-context clearing, and `WebSessionServerLogoutHandler`.
7. [Spring Security API — ServerHttpSecurity.FormLoginSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.FormLoginSpec.html) — `loginPage`, authentication entry point, and success/failure handlers.
8. [Spring Security API — RedirectServerAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/RedirectServerAuthenticationEntryPoint.html) — `Location`, redirect strategy, and request cache.
9. [Spring Security API — RedirectServerLogoutSuccessHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/logout/RedirectServerLogoutSuccessHandler.html) — logout redirect URL and custom success handlers.
10. [Spring Security API — HttpHeaderWriterWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/HttpHeaderWriterWebFilter.html) — Reactive response security header writers.
11. [Spring Security API — StrictTransportSecurityServerHttpHeadersWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html) — secure scheme, max-age/includeSubDomains.
12. [Spring Security API — ContentSecurityPolicyServerHttpHeadersWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/ContentSecurityPolicyServerHttpHeadersWriter.html) — CSP directives and report-only.
13. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`, chain selection, and ordering.
14. [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) and [Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — mock security support and `csrf()` mutator limits.
15. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — `expectStatus`, `expectHeader`, mock context vs live HTTP.
16. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`, `@SpringBootTest`, and `RANDOM_PORT` by version.
17. [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections) — 3xx codes, `Location`, and method semantics.
18. [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security) — HTTPS-only HSTS, subdomains, and preloading.
19. [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy) — browser CSP enforcement, directives, and report-only.
20. [OWASP — HTTP Security Response Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html) and [Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html) — selecting headers per threat model and preventing open redirects.

**Self-assessment:** Why is asserting only the status code on a 302 insufficient? Which headers does Spring Security WebFlux add by default, and which must you configure explicitly? Why is HSTS absent on plain HTTP mock responses? What is the difference between an HTTP → HTTPS redirect and an HSTS browser policy? When should an anonymous `/account/home` return 302 while `/api/profile` returns 401? Why might a failing login POST be rejected by CSRF before the authentication handler runs? Why does a 302 logout redirect not prove `WebSession` was destroyed? When is 303 preferable to 307? What risk does `Location: //attacker.example` pose? If HTML lives on a CDN and JSON on WebFlux, where do you configure and test CSP/HSTS? Finally, what tests beyond mock `WebTestClient` are required to verify TLS, cookies, redirect loops, and real browser enforcement?
