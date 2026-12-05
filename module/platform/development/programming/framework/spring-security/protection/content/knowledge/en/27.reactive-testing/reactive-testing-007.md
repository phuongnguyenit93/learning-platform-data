# Testing CORS Preflight via `CorsWebFilter`

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Focus:** Designing and testing **CORS preflight** handling in Spring WebFlux via `org.springframework.web.cors.reactive.CorsWebFilter`, especially when the application also uses Spring Security `SecurityWebFilterChain`, CSRF, session cookies, and cross-origin frontends.  
> **Version scope:** Spring Framework 6.2/7.x, Spring Security 6.5/7.x, and Spring Boot 3.5/4.x; code examples use Java 17+, JUnit Jupiter, and `WebTestClient`. Keep BOM versions aligned and verify Boot test annotation packages when upgrading.

## 1. Context: The Browser Sends OPTIONS, Yet the Backend Returns 401

Suppose an SPA is served at `https://app.example.com` while the Spring WebFlux API runs at `https://api.example.com`. A user clicks "Create Order," and the SPA intends to send:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: token-from-server
Cookie: SESSION=opaque-session-id

{"sku":"BOOK-01","quantity":1}
```

Because this is a **cross-origin** request with `Content-Type: application/json` and a custom `X-CSRF-TOKEN` header, the browser typically sends a **CORS preflight** before the actual POST:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

A preflight is the browser asking: "If I send a POST from this origin with these headers, will the server allow it?" It **does not create an order**, normally carries no login session cookie, and must never be treated as proof that the user is authenticated.

If `SecurityWebFilterChain` demands authentication on OPTIONS **before CORS has a chance to respond**, the server returns 401 and the browser never sends the actual POST. Developers seeing a "CORS error" who rush to add `permitAll("/api/**")` or `csrf.disable()` risk loosening security in completely the wrong place.

### 1.1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **Origin**, CORS, preflight, simple/actual requests, cookie policies, and CSRF.
2. Identify preflight requests accurately via `CorsUtils.isPreFlightRequest` and explain why an OPTIONS request lacking required headers is not a preflight.
3. Configure `CorsWebFilter` using `org.springframework.web.cors.reactive.CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` on the WebFlux stack.
4. Order `CorsWebFilter` **ahead of Spring Security** without accidentally registering duplicate CORS filters.
5. Use `WebTestClient` to verify allowed/denied origins, methods, requested headers, credentials, max-age, and `Vary`.
6. Prove an allowed preflight never invokes the controller, creates orders, or requires a session cookie or CSRF token.
7. Write negative tests for unconfigured URLs, malformed Origins, disallowed headers, non-preflight OPTIONS, and actual POSTs.
8. Compare standalone `CorsWebFilter` with `ServerHttpSecurity.cors(...)` and `@CrossOrigin`/`WebFluxConfigurer`.
9. Diagnose failures across proxies, CDNs, multiple security chains, and JWT/cookie/CSRF flows, verifying with live HTTP servers and browsers.

## 2. CORS Is a Browser Policy, Not Authentication

An **Origin** is defined by the tuple **scheme + host + port**. Two URLs can be *same-site* while still being *cross-origin*:

| Frontend Page | Backend API | Same Origin? | Explanation |
| --- | --- | --- | --- |
| `https://app.example.com` | `https://app.example.com/api` | Yes | Differs only by path; no CORS needed |
| `https://app.example.com` | `https://api.example.com` | No | Different host |
| `https://app.example.com` | `http://app.example.com` | No | Different scheme |
| `http://localhost:3000` | `http://localhost:8080` | No | Different port |
| `https://app.example.com` | `https://app.example.com:8443` | No | Non-default HTTPS port |

The `Origin` header carries only scheme/host/port, **never a path**. When configuring `allowedOrigins`, write `https://app.example.com`, not `https://app.example.com/some/page`.

CORS primarily governs whether JavaScript **can read cross-origin responses** and whether the browser **may proceed with an actual request after preflight**. It does not replace:

- **Authentication:** who is calling the API (cookies, HTTP Basic, OAuth2/JWT).
- **Authorization:** whether the user is permitted to create orders.
- **CSRF:** whether state-changing requests using browser auto-attached credentials include a valid CSRF token.
- **Cookie policies:** `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path`.
- **CSP, HSTS, firewall:** other HTTP/browser layers in this module.

Tools like `curl` or server-side clients can forge any `Origin` header and ignore browser response protections. **Never use a CORS allowlist as caller-identity verification in place of authentication.**

### 2.1. Three Request Types Frequently Confused

| Type | Characteristics | What the CORS Filter Does |
| --- | --- | --- |
| Same-origin request | No `Origin` or `Origin` matches the request's own origin | Requires no cross-origin CORS authorization |
| Actual/simple CORS request | Cross-origin `Origin`, **not** an OPTIONS preflight | Checks CORS, adds allow-origin/credentials headers on valid responses; request continues to security/handler |
| Preflight request | **OPTIONS + Origin + Access-Control-Request-Method** | Evaluates policy, returns CORS headers or denies; **does not invoke business handlers** |

A "simple request" does not mean safe from side effects. For example, a form POST with `application/x-www-form-urlencoded` may skip preflight while still mutating state. Hence **CORS never replaces CSRF**.

### 2.2. Technical Criteria for a Preflight Request

Per `org.springframework.web.cors.reactive.CorsUtils.isPreFlightRequest(ServerHttpRequest)`, three criteria are required:

```text
HTTP method = OPTIONS
Origin: <cross-origin value>
Access-Control-Request-Method: <actual method>

Access-Control-Request-Headers: ...
  -> sent when the actual request includes headers requiring pre-approval
  -> NOT required for CorsUtils to recognize a preflight
```

Accordingly, an `OPTIONS /api/orders` **without** `Origin` or **without** `Access-Control-Request-Method` is not a valid preflight by that definition. It can pass into the security chain and receive 401/403/404/405 depending on the endpoint, which is not a preflight-handling bug.

### 2.3. Request Flow Through WebFlux Filters

```text
Browser SPA               WebFlux App                       Endpoint
   |                         |                                |
   |-- OPTIONS + Origin ---->|                                |
   | Access-Control-Request-Method: POST                      |
   | Access-Control-Request-Headers: content-type,x-csrf-token|
   |                         v                                |
   |                    CorsWebFilter                          |
   |                      +-- allowed?                         |
   |                      |    yes -> reply headers           |
   |                      |    no  -> deny                    |
   |<--- preflight result --+                                |
   |                         X (never hits controller)        |
   |                                                          |
   |-- POST + cookie + CSRF header --------------------------->|
   |                         |                                |
   |                    CorsWebFilter                          |
   |                         |                                |
   |                SecurityWebFilterChain                     |
   |                   CSRF + auth + authz                     |
   |                         |                                |
   |                         +------------------------------->|
   |<-------------------- CORS + HTTP response ---------------|
```

Only after an allowed preflight does the browser proceed with the actual request under Fetch/CORS rules. **A 200 preflight does not prove the actual POST returns 200.**

## 3. Which API Does `CorsWebFilter` Belong To?

WebFlux requires the exact classes:

```java
org.springframework.web.cors.reactive.CorsWebFilter
org.springframework.web.cors.reactive.CorsConfigurationSource
org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
org.springframework.web.cors.reactive.CorsUtils
org.springframework.web.cors.CorsConfiguration
```

`CorsWebFilter` is a `WebFilter` provided by Spring Framework since 5.0. It looks up the CORS policy for `ServerWebExchange`, delegates to `CorsProcessor` (defaulting to `DefaultCorsProcessor`), handles preflight requests directly, and attaches CORS response headers to actual CORS requests.

### 3.1. Reactive vs Servlet

| Servlet Stack | Reactive WebFlux |
| --- | --- |
| `org.springframework.web.filter.CorsFilter` | `org.springframework.web.cors.reactive.CorsWebFilter` |
| `org.springframework.web.cors.UrlBasedCorsConfigurationSource` | `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` |
| `HttpServletRequest`, Servlet `FilterChain` | `ServerWebExchange`, `WebFilterChain` |
| `HttpSecurity` / Servlet `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| `MockMvc` | `WebTestClient` |

`CorsConfiguration` itself lives in the shared `org.springframework.web.cors` package, whereas `CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` for WebFlux must come from the **`.reactive`** package.

### 3.2. `CorsWebFilter`, `@CrossOrigin`, and `ServerHttpSecurity.cors`

Spring WebFlux supports several ways to configure CORS:

| Mechanism | Where CORS Runs | Best Fit |
| --- | --- | --- |
| `CorsWebFilter` bean | Global `WebFilter`, ahead of handlers | Early handling, functional routes, or alongside Security |
| `ServerHttpSecurity.cors(...)` | Integrated inside Security pipeline | CORS policy tied directly to a Security chain |
| `WebFluxConfigurer.addCorsMappings(...)` | `HandlerMapping` | Annotation controllers when CORS sits at web routing |
| `@CrossOrigin` | Controller or handler method | Per-handler overrides |

**Never mix approaches without a clear reason.** Two layers emitting `Access-Control-Allow-Origin` or enforcing conflicting rules can produce duplicate headers rejected by browsers and confuse which rule actually governs.

In this lesson, our **primary** approach is a global `CorsWebFilter` ordered **ahead of Spring Security**; the Security DSL alternative is shown separately as a **replacement**, without registering an extra external filter.

### 3.3. What Does "Preflight Short-Circuited at the Filter" Mean?

With `CorsWebFilter`, preflight requests are handled by `CorsProcessor`. The filter **does not call `chain.filter(exchange)`** for preflights, whether allowed or rejected. Consequently:

- No `@RequestMapping(method=OPTIONS)` controller method is needed for a valid preflight to receive CORS headers.
- Security authentication never needs a session cookie on preflights; the filter runs ahead of Security.
- A non-preflight `OPTIONS` request still continues downstream to authentication and handlers.
- Negative tests must assert both status/CORS headers **and** that the controller never ran; asserting only 200 can miss a config that emitted zero CORS headers.

## 4. CORS Response Headers to Verify

### 4.1. A Valid Preflight Response

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,OPTIONS
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 3600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
```

This is an **illustrative shape**, not a byte-for-byte invariant. In Spring, method/header lists may be comma-joined or split into multiple header values depending on version and HTTP adapter. `Vary` may appear on one comma-separated line or multiple lines; tests should check **semantics**, not header line count or ordering.

| Header | Meaning | What to Assert |
| --- | --- | --- |
| `Access-Control-Allow-Origin` | Approved origin; exact origin when credentials are allowed | Exact allowed origin; absent for untrusted origins |
| `Access-Control-Allow-Methods` | Permitted actual methods | Includes the method requested by the browser |
| `Access-Control-Allow-Headers` | Permitted request headers on actual requests | Includes `content-type`, `x-csrf-token` per policy |
| `Access-Control-Allow-Credentials` | Whether browser may expose credentialed responses | `true` when SPA uses cookies and policy permits |
| `Access-Control-Max-Age` | Preflight cache duration in **seconds** | Server-configured value (browsers enforce caps) |
| `Vary` | Instructs caches to vary by Origin and requested method/headers | Prevents caches from serving cross-origin responses to wrong origins |
| `Access-Control-Expose-Headers` | Response headers JS may read on actual responses | **Never** substitutes for `Allow-Headers` in preflight |

### 4.2. Allow-Origin Alone Does Not Send Credentials

For a cookie-based SPA, the server must allowlist the origin and set `allowCredentials(true)` per threat model, while frontend `fetch` must pass `credentials: "include"` cross-origin. Cookies must still satisfy `SameSite`/`Secure`/`Domain`/`Path` and third-party cookie rules. `Access-Control-Allow-Credentials: true` **cannot force browsers to send blocked cookies**.

### 4.3. Never Use `allowedOrigins("*")` with Credentials

Spring Framework's `CorsConfiguration.validateAllowCredentials()` forbids combining wildcard `*` in `allowedOrigins` with `allowCredentials(true)`. When patterns are required, use `allowedOriginPatterns` scoped to reviewed hostnames/ports; Spring reflects **the matching specific origin**, never `*`.

Avoid overly broad patterns like `https://*.example.com` if untrusted tenants or customers control subdomains. A CORS allowlist is **a decision to share sensitive response data with JavaScript running on that origin**.

## 5. Dependencies and Test Environment Isolation

### 5.1. Gradle with Spring Boot BOM

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

### 5.2. Maven Test Dependencies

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

On Boot 4, verify **stack-specific test starter modules** (e.g., WebFlux test starter) and the package of `@WebFluxTest`/`AutoConfigureWebTestClient`. Never manually pin a Spring Security version outside the BOM just for a missing method. Check resolved versions in your project via:

```bash
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./mvnw dependency:tree -Dincludes=org.springframework.security
```

Examples assume Spring Test and JUnit are available; **they are not pre-run build outputs**. On Windows, use `gradlew.bat` or `mvnw.cmd`.

### 5.3. Choosing the Right Test Tier

| Test Tier | Tests `CorsWebFilter`? | Limitations |
| --- | --- | --- |
| Unit `CorsUtils` / `CorsConfiguration` | Rule matching and validation only | Does not test filter ordering |
| Mock `WebTestClient.bindToApplicationContext` | Yes if context includes the filter bean | Does not simulate browser cookie rules |
| Standalone `CorsWebFilter` + `MockServerWebExchange` | Yes, isolates processor | Does not prove Spring Security wiring |
| `@WebFluxTest` slice | Yes **if CORS and Security configs are imported** | May omit custom beans or global filters |
| `@SpringBootTest` full mock context | Typically full bean wiring | Skips TCP and gateway |
| `@SpringBootTest(RANDOM_PORT)` | Real HTTP to app | Not a browser engine or HTTPS edge |
| Browser E2E over HTTPS staging | Real browser preflight, credentials, cookies | Requires production-aligned staging policy |

To answer "Is CORS preflight blocked by authentication?", pick a **mock application context containing both `CorsWebFilter` and `SecurityWebFilterChain`**, not a standalone controller test.

## 6. Configuring an Explicit `CorsWebFilter`

We use an exact allowlist for frontend `https://app.example.com`, API path `/api/**`, methods GET/POST/OPTIONS, and headers `Content-Type` and `X-CSRF-TOKEN` (plus `Authorization` for Bearer API tests). Everything is stated explicitly without wildcards.

### 6.1. Reactive CORS Source

```java
package com.example.protection.cors;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsPolicyConfig {

    @Bean
    CorsConfigurationSource browserCorsSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.com"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "OPTIONS"
        ));
        policy.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "Authorization"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(3600L);
        policy.setExposedHeaders(List.of("X-Request-Id"));

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

**URL scope note:** this source attaches a CORS policy only to `/api/**`. `GET /public/ping` has no CORS policy under this source, so cross-origin browsers are not allowed to read its response. That is intentional for testing `no matching config` later, not a broken endpoint.

### 6.2. Registering the Filter Ordered Ahead of Security

```java
package com.example.protection.cors;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.CorsWebFilter;

@Configuration
public class ReactiveCorsWebFilterConfig {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    CorsWebFilter corsWebFilter(CorsConfigurationSource browserCorsSource) {
        return new CorsWebFilter(browserCorsSource);
    }
}
```

Spring WebFlux discovers `WebFilter` beans in the application context and orders them by `@Order` or `Ordered`. `Ordered.HIGHEST_PRECEDENCE` places the CORS filter ahead of Spring Security's `WebFilterChainProxy` so **cookieless/unauthenticated preflights** are handled first.

**Never use `SecurityWebFiltersOrder` to order a global standalone `CorsWebFilter`:** `SecurityWebFiltersOrder` applies strictly inside a `SecurityWebFilterChain`. `@Order` on a `CorsWebFilter` bean orders it in the **global WebFlux `WebFilter` chain**; they are two separate ordering mechanisms.

### 6.3. Avoiding Duplicate CORS Handling with the Security DSL

Having chosen a global `CorsWebFilter` in Section 6.2, we deliberately **do not add a second CORS filter inside the Security chain**. In the fixture below:

```java
.cors(cors -> cors.disable())
```

disables **only Spring Security's built-in CORS integration**, **not the global `CorsWebFilter`** ordered before Security. Use this only when the global filter is verified present and tested end-to-end. Without a global filter, disabling CORS inside Security breaks cross-origin frontends.

The safe alternative is **registering no standalone `CorsWebFilter`** and instead passing `CorsConfigurationSource` to `ServerHttpSecurity.cors(cors -> cors.configurationSource(...))`, shown in Section 13. **Pick one consistent strategy** rather than assuming multiple CORS filters provide extra safety.

### 6.4. Why Not Use `config.applyPermitDefaultValues()` Unconditionally?

`applyPermitDefaultValues()` sets wildcard origins, wildcard headers, simple methods, and a default max-age if unset. In an application using credentialed browser sessions, accidentally permitting every origin or method is a major policy change.

Section 6.1 uses an explicit allowlist so **origin + method + header** constraints stay visible. Even if you use convenience defaults in local prototypes, review and replace them before staging or production.

## 7. WebFlux + Security Fixture Proving Filter Ordering

### 7.1. Handler with a Side-Effect Counter

```java
package com.example.protection.cors;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

final class OrderCounter {
    private final AtomicInteger accepted = new AtomicInteger();
    int count() { return accepted.get(); }
    void reset() { accepted.set(0); }
    void increment() { accepted.incrementAndGet(); }
}

@RestController
public class OrdersController {
    private final OrderCounter counter;

    public OrdersController(OrderCounter counter) {
        this.counter = counter;
    }

    @GetMapping("/api/orders")
    public Mono<String> listOrders() {
        return Mono.just("orders-list");
    }

    @PostMapping("/api/orders")
    public Mono<ResponseEntity<String>> createOrder() {
        return Mono.fromSupplier(() -> {
            counter.increment();
            return ResponseEntity.ok()
                .header("X-Request-Id", "demo-correlation-id")
                .body("created");
        });
    }

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

The counter proves preflights never reach the order-creation handler. No `@RequestMapping(method = OPTIONS)` method is needed; `CorsWebFilter` handles it ahead of routing. In real apps, side-effect checks target services or repositories (verifying no records or events are emitted on preflight).

### 7.2. Spring Security Chain Requiring Authentication and Keeping CSRF

```java
package com.example.protection.cors;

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
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            // Global CorsWebFilter handles CORS ahead of this chain.
            .cors(cors -> cors.disable())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService testUserStore() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}for-tests-only")
                .roles("USER")
                .build()
        );
    }
}
```

In this fixture, `GET /api/orders` requires a user, and `POST /api/orders` requires **both a user and a CSRF token**. `OPTIONS` preflight carries no credentials yet—**if allowed**—is handled by `CorsWebFilter` before authentication.

`{noop}` is for test fixtures only—never for production. `csrf(Customizer.withDefaults())` keeps CSRF active for browser sessions; CORS never replaces CSRF.

### 7.3. Plain Spring Test WebFlux Infrastructure

```java
package com.example.protection.cors;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class ReactiveWebConfig {

    @Bean OrderCounter orderCounter() {
        return new OrderCounter();
    }

    @Bean
    OrdersController ordersController(OrderCounter counter) {
        return new OrdersController(counter);
    }
}
```

`@EnableWebFlux` fits standalone Spring Test contexts; **do not add it blindly** to a Spring Boot app with WebFlux auto-configuration unless you intend to override Boot's codecs and configurers.

### 7.4. Building a WebTestClient with All Filters Wired

```java
package com.example.protection.cors;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    ReactiveWebConfig.class,
    ReactiveCorsPolicyConfig.class,
    ReactiveCorsWebFilterConfig.class,
    ReactiveSecurityConfig.class
})
class CorsPreflightIntegrationTest {

    @Autowired ApplicationContext context;
    @Autowired OrderCounter counter;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        counter.reset();
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // The @Test methods in the sections below belong inside this class.
}
```

`bindToApplicationContext` loads the **global `CorsWebFilter` bean and Security WebFilters from the real context**. `apply(springSecurity())` wires Security test support; `mutateWith(csrf())` is used only when testing actual POSTs in a mock context—**never use it to make an OPTIONS preflight "succeed."**

If you instead write:

```java
WebTestClient notIntegration =
    WebTestClient.bindToController(
        new OrdersController(new OrderCounter())
    ).build();
```

the client lacks both `CorsWebFilter` and `SecurityWebFilterChain`. Any 200 or 401 from that client fails to answer questions about production filter ordering.

## 8. Positive Test: Valid Preflight Without Authentication

Send the three headers defining a preflight and requested headers permitted by the allowlist:

```java
@Test
void approvedPreflightReturnsCorsHeadersWithoutCookie() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://app.example.com")
        .expectHeader().valueMatches(
            "Access-Control-Allow-Methods", "(?i).*POST.*")
        .expectHeader().valueMatches(
            "Access-Control-Allow-Headers", "(?i).*x-csrf-token.*")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true")
        .expectHeader().valueEquals(
            "Access-Control-Max-Age", "3600")
        .expectBody().isEmpty();

    assertEquals(0, counter.count());
}
```

**What this test proves:**

- Preflight succeeds even **without a `SESSION` cookie, Basic credentials, or a CSRF token**.
- The CORS response reflects the exact origin and permits POST and the requested headers.
- `CorsWebFilter` short-circuits before the controller, creating zero orders.
- Assertions check the CORS headers, not merely status 200.

**What it does not prove:** that the user is logged in, that a real CSRF token matches, that POST is authorized, or that the browser sends cookies per `SameSite` policy. Those require separate tests.

### 8.1. Asserting `Vary` Headers

`DefaultCorsProcessor` sets `Vary` for Origin, requested method, and requested headers so intermediaries do not reuse CORS responses across mismatched requests. Because servers may join or split header values, assert semantics:

```java
import java.util.Locale;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void preflightHasVaryDimensionsForCaches() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers", "x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().values("Vary", values -> {
            String combined = String.join(",", values)
                .toLowerCase(Locale.ROOT);
            assertTrue(combined.contains("origin"));
            assertTrue(combined.contains("access-control-request-method"));
            assertTrue(combined.contains("access-control-request-headers"));
        });
}
```

Do not assert `Vary` equals **one** exact string with fixed ordering, since HTTP allows multiple header lines or comma-separated folding. Behind a CDN or ingress, intermediaries may also append values to `Vary`.

### 8.2. Preflights Omit Cookies — Never Attach a Mock Principal

Do not add:

```java
// Unnecessary for OPTIONS CORS preflight:
client.mutateWith(mockUser("alice"))
    .mutateWith(csrf())
    .options().uri("/api/orders");
```

Preflights must succeed **without user or session credentials**. If a preflight passes only after adding `mockUser()`, `CorsWebFilter` is likely not running before authentication.

### 8.3. `Access-Control-Request-Headers` Is Not Mandatory

A preflight can request only a method with no custom headers listed:

```java
@Test
void approvedPreflightWithoutRequestedHeadersStillPasses() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin", "https://app.example.com");
}
```

This is still a valid preflight because it has **OPTIONS + Origin + Access-Control-Request-Method**. Never write a custom matcher requiring `Access-Control-Request-Headers`; that would reject valid preflights.

## 9. Negative Tests: Rejected Origin, Method, and Header

Vary **one parameter at a time**, keeping URI, HTTP method, and filter configuration constant. Spring WebFlux's `DefaultCorsProcessor` typically returns 403 when origin, actual method, or requested header violates the policy.

### 9.1. Origin Outside the Allowlist

```java
@Test
void preflightFromUntrustedOriginIsRejected() {
    client.options().uri("/api/orders")
        .header("Origin", "https://attacker.example")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers", "content-type")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");

    assertEquals(0, counter.count());
}
```

An attacker can forge any `Origin` in `curl`; CORS rejection operates within the browser threat model. **Never** treat this test as a substitute for authentication, JWT validation, or CSRF checks.

### 9.2. Origin with a Different Scheme or Port

```java
@Test
void httpOriginIsNotEquivalentToHttpsOrigin() {
    client.options().uri("/api/orders")
        .header("Origin", "http://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void nonDefaultPortIsASeparateOrigin() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com:8443")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectStatus().isForbidden();
}
```

Never omit the scheme in config thinking "any scheme is fine." In local development, `http://localhost:3000` and `http://localhost:5173` are distinct origins; list only needed dev origins and keep them out of production.

### 9.3. Disallowed Requested Method

```java
@Test
void preflightForDeleteIsRejectedByAllowedMethods() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "DELETE")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");

    assertEquals(0, counter.count());
}
```

`Access-Control-Request-Method` declares the **upcoming actual method**, not the preflight's method (which is always OPTIONS). The fixture's allowed methods include POST/GET/OPTIONS, so DELETE is rejected.

### 9.4. Disallowed Header

```java
@Test
void preflightWithUnknownRequestedHeaderIsRejected() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-internal-admin")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");

    assertEquals(0, counter.count());
}
```

HTTP header names are **case-insensitive**; policies should work regardless of whether clients send `X-CSRF-TOKEN` or `x-csrf-token`. Do not assert exact case reflection on header names—assert only the allowed header set.

### 9.5. `Origin: null` from Opaque Origins

Sandboxed pages, `file:` URLs, or certain privacy contexts can emit the literal origin `"null"`. Never add `"null"` to a credentialed allowlist just because a local HTML file failed CORS.

```java
@Test
void opaqueNullOriginIsNotAllowedByDefault() {
    client.options().uri("/api/orders")
        .header("Origin", "null")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectStatus().isForbidden();
}
```

If an app genuinely requires supporting opaque origins, treat it as a tightly scoped threat-model decision rather than relaxing default `allowedOrigins`.

### 9.6. Why a 403 Status Alone Is Not Enough

A forbidden-origin test returning 403 might pass for the wrong reason if:

- Authentication or authorization rejected the request before the CORS filter ran.
- The HTTP firewall rejected a malformed URL.
- A custom CORS error handler returned 403 unrelated to the rule you intended to test.

Always pair negative tests with **unauthenticated positive preflights returning valid CORS headers**, and verify filter order. For the fixture in Sections 6–7, Section 8's positive preflight serves as that control.

## 10. OPTIONS Missing Preflight Headers Is Not a Preflight

### 10.1. Missing `Origin`

```java
@Test
void bareOptionsIsNotCorsPreflight() {
    client.options().uri("/api/orders")
        .exchange()
        // Security requires authentication; this is NOT a preflight.
        .expectStatus().isUnauthorized()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

In our HTTP Basic fixture, a bare OPTIONS outside `/public/**` without credentials returns 401 from Security. Behavior differs if an app sets `permitAll` on OPTIONS, defines an OPTIONS handler, or uses a custom entry point; tests must reflect the active security config.

### 10.2. `Origin` Present Without `Access-Control-Request-Method`

```java
@Test
void optionsWithOriginButNoRequestedMethodIsNotPreflight() {
    client.options().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

This request is treated as an **actual OPTIONS CORS request**, not a preflight. `CorsWebFilter` may add `Access-Control-Allow-Origin` if OPTIONS is an allowed method and then **forward the request to Security**. Do not assert allow-origin is absent here; assert only that it **did not** short-circuit as a preflight.

### 10.3. Distinguishing a Real OPTIONS Route

If an app exposes a permitted `OPTIONS /health` endpoint handled by routing, an OPTIONS request without preflight headers may return 200 or 204 from that handler. That is **not** proof that CORS preflight works. Always send proper preflight headers and assert `Access-Control-Allow-*` as in Section 8.

### 10.4. Never Fix a 401 Preflight with `permitAll("/api/**")`

If a **true preflight** OPTIONS returns 401, check:

1. Is the `CorsWebFilter` bean registered?
2. Does it have `@Order(Ordered.HIGHEST_PRECEDENCE)` or equivalent ordering?
3. Does `CorsConfigurationSource` match the path, origin, method, and headers?
4. Is another custom filter running before CORS requiring tokens or auth?
5. Is a gateway blocking OPTIONS before it reaches WebFlux?

Disabling auth on actual POSTs or disabling CSRF on the browser chain is never the right fix. Preflights are evaluated solely against CORS policy, not user sessions.

## 11. Unconfigured URLs: 200 Does Not Guarantee Allowed

One of the riskiest misinterpretations is treating an OPTIONS 200 as proof that the browser will allow a cross-origin call. In Spring WebFlux, when `CorsConfigurationSource` returns `null` for a request, `DefaultCorsProcessor` **adds no CORS headers**, while `CorsWebFilter` may still short-circuit the preflight.

With `registerCorsConfiguration("/api/**", policy)`, `/public/ping` has **no** CORS policy:

```java
@Test
void unmatchedCorsPathHasNoAllowOriginEvenIfOptionsIsSuccessful() {
    client.options().uri("/public/ping")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "GET")
        .exchange()
        // Filter may return 200 yet grant NO CORS permission:
        .expectStatus().isOk()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

**Correct rule:** a preflight **is allowed by the browser only when** the response contains CORS headers matching the requested `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. A 2xx status alone means nothing.

### 11.1. Distinguishing "Null Config" from "Matched Config That Rejects"

| Source Lookup Outcome | What `DefaultCorsProcessor` Usually Does | Browser Outcome |
| --- | --- | --- |
| Policy matches, valid Origin | Adds allow-origin/method/header/credentials | Allowed |
| Policy matches, untrusted Origin | Returns 403 | Rejected |
| Policy matches, disallowed method | Returns 403 | Rejected |
| Policy matches, disallowed header | Returns 403 | Rejected |
| **No matching policy** (`null`) | Adds no allow-origin; preflight may return 200 | **Rejected** |

Hence, negative tests for unmapped URLs should assert **absence of allow-origin** rather than insisting on 403 across all sources and processors.

### 11.2. Checking Prefixes and Path Casing

`/api/**` is not `/apis/**`, `/API/**`, or a public URL whose prefix was stripped by a gateway. Test realistic routes to avoid:

```text
Public:    https://api.example.com/gateway/api/orders
Ingress:   /gateway/api/orders -> /api/orders
Spring:    CorsConfigurationSource matches /api/**
```

If tests hit only internal `/api/orders` while the public gateway fails to rewrite as expected, browsers may receive a preflight 200 **with no CORS headers** or a 404/401 at the edge. Test public URLs in HTTP staging.

## 12. Testing Actual CORS Requests: Preflight Is Only Half the Flow

Once preflight passes, the browser sends the actual request. Here Spring Security **still** enforces authentication, authorization, CSRF, the firewall, and business rules.

### 12.1. Unauthenticated Actual GET from an Allowed Origin

```java
@Test
void allowedOriginDoesNotBypassAuthenticationOnActualGet() {
    client.get().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://app.example.com");
}
```

This clearly illustrates **CORS permission ≠ auth permission**: the global `CorsWebFilter` adds valid CORS headers, and Security HTTP Basic still returns 401 due to missing credentials. The allow-origin header does not turn a 401 into authorized data.

### 12.2. GET with a Valid Principal

```java
@Test
void authenticatedCorsGetIsAccepted() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://app.example.com")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true")
        .expectBody(String.class).isEqualTo("orders-list");
}
```

`mockUser` supplies a principal only in **mock `WebTestClient`**; it does not perform real login or persist authentication into a session. Live HTTP tests need real Basic/JWT/session credentials.

### 12.3. Disallowed Origin on an Actual Request

```java
@Test
void untrustedOriginActualGetIsRejectedByCorsBeforeSecurity() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/api/orders")
        .header("Origin", "https://attacker.example")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

With the global filter fixture, a CORS rejection happens **before** authentication and authorization. Never assume "403 = missing user role" when the request carries an untrusted `Origin`.

### 12.4. CORS-Allowed POST Still Failing CSRF

```java
@Test
void corsPermissionDoesNotReplaceCsrfForPost() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
        .bodyValue("{}")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.count());
}
```

In our fixture, CSRF remains enabled in `SecurityWebFilterChain`. An authenticated POST lacking a token receives 403. In real browsers, the `SESSION` cookie may travel automatically; the client still needs the app-issued CSRF token, not just CORS.

### 12.5. Mock POST Satisfying CSRF

```java
@Test
void authenticatedPostWithCsrfTestSupportReachesHandler() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
        .bodyValue("{}")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://app.example.com")
        .expectHeader().valueEquals(
            "Access-Control-Expose-Headers", "X-Request-Id")
        .expectHeader().valueEquals(
            "X-Request-Id", "demo-correlation-id")
        .expectBody(String.class).isEqualTo("created");

    assertEquals(1, counter.count());
}
```

`csrf()` assists **mock** tests when CSRF is assumed valid; it does not test real sessions or tokens. To verify your CSRF repository, perform a token bootstrap GET, carry the session cookie, and POST the actual token **without calling `csrf()`**, as covered elsewhere in this chapter.

### 12.6. `Access-Control-Expose-Headers` vs `Allow-Headers`

In the configuration:

```java
policy.setAllowedHeaders(List.of(
    "Content-Type", "X-CSRF-TOKEN", "Authorization"));
policy.setExposedHeaders(List.of("X-Request-Id"));
```

- `Access-Control-Allow-Headers`: which request headers the browser **may send** after preflight.
- `Access-Control-Expose-Headers`: which response headers JavaScript **may read** from the actual response (beyond CORS-safelisted response headers).

Never add `Authorization` to `exposedHeaders` expecting it to let browsers send Bearer tokens—that is the wrong direction. And never expose session IDs, raw CSRF tokens, or internal infrastructure headers to JS without an explicit need.

### 12.7. WebTestClient Sends Actual POSTs Directly Even When Browsers Would Preflight

Mock `WebTestClient` **does not automatically emit OPTIONS** ahead of a JSON/custom-header POST like a browser does. Thus:

```text
WebTestClient POST -> tests whether the HTTP server handles POST.
Browser fetch POST -> may send OPTIONS first, check CORS,
                      and only then send POST if preflight passes.
```

Never claim "preflight is tested" just because a POST with `Origin` returned 200. Test OPTIONS **explicitly** and run browser E2E tests against public environments.

## 13. Alternative Approach: CORS Integrated Inside Spring Security

If you prefer not to register a global `CorsWebFilter` bean, Spring Security WebFlux provides built-in CORS integration. Use the same **Reactive** `CorsConfigurationSource` inside `ServerHttpSecurity`.

### 13.1. Alternative Config — No Global `CorsWebFilter` Bean

```java
package com.example.protection.cors;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class SecurityManagedCorsConfig {

    @Bean
    SecurityWebFilterChain securityChain(
            ServerHttpSecurity http,
            CorsConfigurationSource browserCorsSource) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated()
            )
            .cors(cors -> cors
                .configurationSource(browserCorsSource))
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

This **replaces** `ReactiveSecurityConfig` and `ReactiveCorsWebFilterConfig` from Sections 6–7. In the test context for this variant:

- **Keep** `ReactiveCorsPolicyConfig` and `ReactiveWebConfig`.
- **Do not register** `ReactiveCorsWebFilterConfig` (avoids two CORS processors).
- **Do not register** the competing `ReactiveSecurityConfig`.
- **Register** `SecurityManagedCorsConfig`.

Preflight must still be handled by CORS **before authentication** inside Security's integration, and `WebTestClient` tests response headers identically to Sections 8–10.

### 13.2. Comparing Both Strategies

| Criterion | Standalone `CorsWebFilter` | `ServerHttpSecurity.cors(...)` |
| --- | --- | --- |
| Position | Global `WebFilter` ahead of Security proxy | CORS integration inside Security pipeline |
| CORS scope | Per `CorsConfigurationSource`, spans multiple chains automatically | Bound to Security integration and source |
| Ordering | `@Order` on `WebFilter` bean | Framework places it inside the Security chain |
| Functional endpoints | Very natural fit | Also works if routes sit behind security chains |
| Common pitfalls | Missing filter, wrong `@Order`, duplicating Security CORS | Omitting source/config, or chain matcher mismatch |
| Required tests | Unauthenticated preflight + CORS headers + no side effects | Same, plus chain-isolation checks |

Pick one architecture, document where the policy lives, and back it with tests. Never copy `.cors(cors -> cors.disable())` from the standalone fixture into a Security-managed setup without a global filter—CORS would silently stop working.

### 13.3. `@CrossOrigin` and `WebFluxConfigurer` Do Not Always Handle Preflights Before Security

`HandlerMapping` processes CORS at the routing/handler layer. When Security enforces authentication **before** reaching `HandlerMapping`, cookieless preflights can be blocked. With WebFlux Security, Spring docs recommend processing CORS **before Security** via `CorsWebFilter` or Security's integration.

Likewise, `@CrossOrigin` on a POST controller does not help if Security returns 401 on preflight before controller mapping runs. Test responses on real URLs rather than relying on annotations by inspection.

## 14. Unit Testing `CorsUtils`: How Does the Preflight Matcher Work?

Before debugging Security, you can verify whether HTTP inputs actually qualify as CORS preflights. `CorsUtils.isPreFlightRequest` is a small helper distinguishing ordinary OPTIONS from preflights.

### 14.1. Unit Testing the Three Key Conditions

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.web.cors.reactive.CorsUtils;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CorsUtilsPreflightTest {

    @Test
    void optionsWithOriginAndRequestedMethodIsPreflight() {
        var request = MockServerHttpRequest.options("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .build();

        assertTrue(CorsUtils.isPreFlightRequest(request));
    }

    @Test
    void optionsWithoutOriginIsNotPreflight() {
        var request = MockServerHttpRequest.options("/api/orders")
            .header("Access-Control-Request-Method", "POST")
            .build();

        assertFalse(CorsUtils.isPreFlightRequest(request));
    }

    @Test
    void optionsWithoutRequestedMethodIsNotPreflight() {
        var request = MockServerHttpRequest.options("/api/orders")
            .header("Origin", "https://app.example.com")
            .build();

        assertFalse(CorsUtils.isPreFlightRequest(request));
    }

    @Test
    void postWithPreflightHeadersStillIsNotPreflight() {
        var request = MockServerHttpRequest.post("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .build();

        assertFalse(CorsUtils.isPreFlightRequest(request));
    }
}
```

These tests verify **request shape**, not whether the origin, method, or header is **permitted by policy**. A structurally valid preflight can still be rejected by `CorsWebFilter` due to allowlists.

### 14.2. Do Not Write Overly Strict Custom CORS Matchers

A common mistake is writing custom code requiring `Origin`, `Access-Control-Request-Method`, **and** `Access-Control-Request-Headers`. Browsers can send preflights for a method with no custom headers; such a matcher would drop valid preflights.

Prefer framework-maintained `CorsUtils` and `CorsWebFilter`. Whenever a custom `CorsProcessor` is truly required, test valid requests, missing headers, and malformed origins against your version.

## 15. Isolated `CorsWebFilter` Testing with `MockServerWebExchange`

Sometimes you want to test **the filter itself** without Spring Security or routing. Use `MockServerWebExchange` and a test `WebFilterChain` counting invocations.

### 15.1. Filter Handles Preflight Without Invoking the Remaining Chain

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void corsFilterShortCircuitsApprovedPreflight() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("POST"));
    config.setAllowedHeaders(List.of("X-CSRF-TOKEN"));

    var source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    var filter = new CorsWebFilter(source);

    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.options("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "x-csrf-token")
    );

    AtomicInteger forwarded = new AtomicInteger();
    WebFilterChain next = ignored -> Mono.fromRunnable(
        forwarded::incrementAndGet);

    StepVerifier.create(filter.filter(exchange, next))
        .verifyComplete();

    assertEquals(0, forwarded.get());
    assertEquals(
        "https://app.example.com",
        exchange.getResponse().getHeaders()
            .getFirst("Access-Control-Allow-Origin"));
}
```

This test confirms the filter accepts a valid preflight and **never invokes the next `WebFilterChain`**. It does not prove the bean is registered ahead of Security in the application; `bindToApplicationContext` integration tests prove that.

### 15.2. Actual Requests Are Forwarded Down the Chain

```java
@Test
void corsFilterAllowsValidActualGetToReachNextFilter() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET"));

    var source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    var filter = new CorsWebFilter(source);

    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/api/orders")
            .header("Origin", "https://app.example.com")
    );

    AtomicInteger forwarded = new AtomicInteger();
    WebFilterChain next = ignored -> Mono.fromRunnable(
        forwarded::incrementAndGet);

    StepVerifier.create(filter.filter(exchange, next))
        .verifyComplete();

    assertEquals(1, forwarded.get());
    assertEquals(
        "https://app.example.com",
        exchange.getResponse().getHeaders()
            .getFirst("Access-Control-Allow-Origin"));
}
```

Using the same source/processor setup with GET instead of preflight OPTIONS, a valid actual CORS request gets CORS headers and continues to Security/controllers—**different** from preflight behavior.

### 15.3. Rejected Origins Never Invoke Handlers

```java
@Test
void corsFilterRejectsUnknownOriginWithoutCallingNext() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("POST"));

    var source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    var filter = new CorsWebFilter(source);

    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.options("/api/orders")
            .header("Origin", "https://attacker.example")
            .header("Access-Control-Request-Method", "POST")
    );

    AtomicInteger forwarded = new AtomicInteger();
    WebFilterChain next = ignored -> Mono.fromRunnable(
        forwarded::incrementAndGet);

    StepVerifier.create(filter.filter(exchange, next))
        .verifyComplete();

    assertEquals(0, forwarded.get());
    assertEquals(
        org.springframework.http.HttpStatus.FORBIDDEN,
        exchange.getResponse().getStatusCode());
}
```

Remember this unit-tests `CorsWebFilter` + `DefaultCorsProcessor`. Custom processors may alter status/body semantics; test your processor's contract explicitly.

## 16. Credentialed CORS and Cookies: Preflight ≠ Session Validation

### 16.1. Different Origins Can Still Be Same-Site

`https://app.example.com` and `https://api.example.com` are **cross-origin**, yet typically **same-site** under schemeful same-site rules when sharing scheme and registrable domain. A host-only cookie on `api.example.com` may be sent to the API when policy allows, yet JavaScript on `app.example.com` **cannot read** that host-only cookie via `document.cookie`.

In a cross-origin frontend:

```javascript
const response = await fetch(
  "https://api.example.com/api/orders",
  {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrfTokenFromApi
    },
    body: JSON.stringify({sku: "BOOK-01", quantity: 1})
  }
);
```

`csrfTokenFromApi` must be obtained dynamically from a trusted endpoint/view per the API's CSRF repository and handler—**never hard-coded**. The browser may send OPTIONS before POST, then attach cookies if `credentials`, `SameSite`, `Secure`, and origin policies align.

### 16.2. Cross-Origin Differs from Cross-Site

If the SPA runs at `https://shop-another-site.example` and the API sits on a different registrable domain, the browser treats requests as **cross-site**, blocking `SameSite=Lax/Strict` cookies on `fetch`. `SameSite=None; Secure` may be needed for certain flows, though third-party cookie restrictions can still block them.

Never loosen `allowCredentials` or `allowedOrigins` indiscriminately to work around browser cookie blocking. Inspect request cookies in the browser Network panel alongside server policy.

### 16.3. `Access-Control-Allow-Credentials` Does Not Replace CSRF

An approved preflight with `Access-Control-Allow-Credentials: true` **does not mean**:

- The browser sent session cookies on the preflight.
- The browser holds an authenticated session for the actual POST.
- The client has a valid CSRF token.
- The API authorized order creation.
- JavaScript is allowed to read cookies.

Test each responsibility separately. For WebFlux CSRF, default `WebSessionServerCsrfTokenRepository` stores expected tokens in `WebSession`; SPAs typically fetch the exposed token via `GET /csrf` and submit that header alongside the `SESSION` cookie.

### 16.4. Bearer-Only APIs and CORS

When an API uses client-attached Bearer tokens, browsers often preflight due to the `Authorization` header:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

For caller-attached Bearer tokens (with zero browser auto-sent cookies), exempting **a narrow chain** from CSRF requires a threat-model review; **CORS still needs configuration**. Never let the API's `SecurityWebFilterChain` reject preflights for lacking a Bearer token.

If the app serves **both** Bearer APIs and browser session routes, never disable CSRF globally because of one API path. A broad `/api/**` matcher requires different review from a browser fallback chain.

## 17. Multiple `SecurityWebFilterChain` Beans: Which Chain Owns Preflight?

Spring Security WebFlux selects one `SecurityWebFilterChain` among several using `@Order` and `securityMatcher`. A global `CorsWebFilter` running ahead of Security handles preflights **independently of which chain would match afterward**, provided the CORS source covers that URI.

### 17.1. API Chain and Browser Fallback Example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
@Order(1)
SecurityWebFilterChain apiBearer(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .cors(cors -> cors.disable()) // Global CorsWebFilter runs first.
        // ONLY if the API is strictly Bearer-only, never using cookies:
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browserFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**").permitAll()
            .anyExchange().authenticated())
        .cors(cors -> cors.disable())
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This **replaces** the single-chain `ReactiveSecurityConfig` fixture—do not run both simultaneously. Resource Server requires matching dependencies and a `ReactiveJwtDecoder`; this snippet is not a complete issuer-configured app. `csrf.disable()` is valid solely for APIs without browser auto-attached credentials after threat-model review.

### 17.2. Two-Layer Filter Ordering

```text
Global WebFlux WebFilters:
  @Order(HIGHEST_PRECEDENCE) CorsWebFilter
              |
              v
  Spring Security WebFilterChainProxy
              |
              +-- @Order(1): /api/** -> Bearer/JWT chain
              |
              +-- @Order(2): fallback -> browser session/CSRF chain
              |
              v
     HandlerMappings / controllers
```

`@Order` on a **global `WebFilter` bean** differs from `@Order` on a **`SecurityWebFilterChain` bean**. Putting `@Order(1)` on the API chain does not put CORS before Security; that is controlled by global filter order or Security's built-in CORS integration.

### 17.3. Regression Tests by Route Type

| Request | CORS Policy | Security Policy After Preflight |
| --- | --- | --- |
| OPTIONS `/api/orders` from allowed SPA | Preflight 200 + headers, no JWT | Actual API requires Bearer |
| GET `/api/orders` no Bearer | CORS headers if Origin allowed | 401 |
| GET `/api/orders` invalid Bearer | CORS still runs | 401 per decoder |
| POST `/api/orders` Bearer missing scope | CORS does not check scopes | 403 authorization |
| OPTIONS `/public/ping` from SPA | `/api/**` source misses: may 200 without ACAO | Browser blocks JS cross-origin reads |
| POST `/orders` with browser session | `/api/**` source misses | Fallback CSRF must protect |

If an API chain accidentally uses `/**` as its matcher, it can capture browser routes and weaken CSRF. CORS preflights may still pass via the global filter while actual POSTs hit the **wrong chain**. Always test both phases and fallback routes, not just OPTIONS.

### 17.4. Can Preflight Succeed for a Path with No Handler?

The CORS filter runs **before routing**. If `UrlBasedCorsConfigurationSource` maps `/api/**`, `OPTIONS /api/not-yet-implemented` can return allowed CORS headers even when **no controller** handles the actual POST. The browser then sends the actual request and gets 404. Therefore:

- A 200 preflight proves **the CORS policy for that path, method, and headers**.
- It does not prove the endpoint exists.
- Add actual GET/POST tests hitting the real handler alongside authorization and CSRF assertions.

## 18. `@WebFluxTest` Slices and Full-Context `@SpringBootTest`

### 18.1. Slice Tests Must Import `CorsWebFilter` and Security Config

Spring Boot's `@WebFluxTest` covers only a web slice; it does not guarantee **every custom global `WebFilter`, `SecurityWebFilterChain`, or `CorsConfigurationSource`** is loaded like in full runtime.

**Spring Boot 3.5 imports** example:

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

@WebFluxTest(OrdersController.class)
@Import({
    ReactiveCorsPolicyConfig.class,
    ReactiveCorsWebFilterConfig.class,
    ReactiveSecurityConfig.class,
    CorsSliceTest.CounterBeans.class
})
class CorsSliceTest {

    @TestConfiguration
    static class CounterBeans {
        @Bean OrderCounter counter() {
            return new OrderCounter();
        }
    }

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void preflightStillBypassesAuthenticationInSlice() {
        client.options().uri("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://app.example.com");
    }
}
```

In slices, explicitly import your app's Security and CORS configs. If a filter or bean comes from Boot auto-configuration omitted in the slice, slice tests can diverge from production. When wiring is hard to replicate in a slice, add full-context integration tests.

### 18.2. Boot 4 Updates Test Annotation Packages

```java
// Boot 4.x:
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;

// Boot 3.5:
// org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest
// org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient
```

Never paste both import groups into one class. Consult the Spring Boot migration reference and test starters for your target version.

### 18.3. Full Context Without Necessarily Starting a TCP Server

```java
@SpringBootTest
class CorsFullContextTest {
    @Autowired ApplicationContext context;

    @Test
    void preflightIsHandledBeforeAuthentication() {
        WebTestClient client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();

        client.options().uri("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://app.example.com");
    }
}
```

Default `@SpringBootTest` does not open an HTTP port. `bindToApplicationContext` still uses the mock server adapter; it verifies full bean wiring well, yet skips Reactor Netty, TLS termination, and gateways.

## 19. Live HTTP Servers: Testing OPTIONS with WebTestClient or curl

### 19.1. `RANDOM_PORT` for WebFlux

With a Spring Boot WebFlux app/test profile declaring the beans from Sections 6–7:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class CorsLiveHttpTest {

    @Autowired WebTestClient http;

    @Test
    void preflightOverRealHttpDoesNotNeedCredentials() {
        http.options().uri("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header(
                "Access-Control-Request-Headers",
                "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://app.example.com")
            .expectHeader().valueEquals(
                "Access-Control-Allow-Credentials", "true");
    }
}
```

Boot 4 uses `org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient`. `RANDOM_PORT` tests traverse the real HTTP adapter, yet still bypass public gateways, CDNs, and browser engines. `@WithMockUser`/`mockUser()` do not cross TCP; they are **unnecessary for preflight**, and actual requests require real HTTP credentials/sessions.

### 19.2. Inspecting Responses with `curl` (Does Not Replace Browser Tests)

```bash
curl -i -X OPTIONS 'https://api.example.com/api/orders' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
```

Expected: 2xx status, exact `Access-Control-Allow-Origin`, allow-methods containing POST, allow-headers permitting `content-type` and `x-csrf-token`, allow-credentials if required by policy, plus `Vary` and `Max-Age` per config.

Test with an untrusted origin:

```bash
curl -i -X OPTIONS 'https://api.example.com/api/orders' \
  -H 'Origin: https://attacker.example' \
  -H 'Access-Control-Request-Method: POST'
```

Expected: rejected **or missing allow-origin** per policy/processor/edge—never grant credential-sharing headers to that origin.

**Limitation:** `curl` does not enforce SOP, trigger Fetch preflights automatically, or apply browser `SameSite`/CSP/HSTS rules. A 200 from `curl` lacking allow-origin will still be blocked by browsers.

### 19.3. Testing the Actual Request After Preflight

For the HTTP Basic test fixture, an actual GET requires real credentials:

```bash
curl -i 'https://api.example.com/api/orders' \
  -H 'Origin: https://app.example.com' \
  -u 'alice:for-tests-only'
```

Use **test-only credentials in test environments**—never real passwords in shell commands or CI logs. In production, use safely scoped test tokens or real browser sessions. Actual POSTs require a valid CSRF token from the target repository/`WebSession`; adding `Origin` satisfies CORS, not CSRF.

### 19.4. Browser E2E Is Required to Confirm Real Fetch/CORS Behavior

On HTTPS staging with the SPA and API at real origins, use browser automation or DevTools Network:

1. Open the SPA from its target origin.
2. Send a JSON fetch POST with a custom CSRF header (and credentials when needed).
3. Verify the Network tab shows a real OPTIONS preflight.
4. Inspect the preflight response headers accepted by the browser.
5. Verify the actual POST is sent and cookies/headers reach the backend.
6. Test an unallowed origin in a controlled test environment.
7. Verify HTML CSP and HSTS on the HTTPS hostname independently.

Never leave raw CSRF tokens, JWTs, session cookies, or passwords in DevTools screenshots or logs uploaded to docs or CI artifacts.

## 20. Caching, `Vary`, Max-Age, and Reverse Proxies

### 20.1. Browsers Can Cache Preflight Results

`CorsConfiguration.setMaxAge(3600L)` emits:

```http
Access-Control-Max-Age: 3600
```

Measured in **seconds**, it lets browsers cache preflight responses up to browser-enforced caps. It **does not** cache authentication tokens, session cookies, actual POST responses, or CSRF tokens, nor does it mean a policy is permanently trusted.

After changing a CORS allowlist, browsers with cached preflights can behave differently across tabs or profiles; clear caches, use fresh profiles, or test controlled URLs when debugging rather than loosening policies for a single stale client.

### 20.2. `Vary` Protects Shared Caches from Serving Mismatched Responses

Responses can vary by:

- `Origin`.
- `Access-Control-Request-Method`.
- `Access-Control-Request-Headers`.

`DefaultCorsProcessor` emits corresponding `Vary` headers across Spring Framework lines. Proxies and CDNs may merge or filter headers; dropping `Vary` lets an edge cache serve origin A's preflight response to origin B, causing browser rejections or inconsistent behavior.

Test CORS headers for **both origins** (allowlisted and denied) through your gateway and verify `Vary` on the public path, not only in mock contexts.

### 20.3. Gateway and App Both Emitting CORS Headers

```text
Browser OPTIONS
    |
    v
CDN/WAF/Ingress
  may handle OPTIONS itself or add ACAO
    |
    v
Spring CorsWebFilter
  also adds ACAO/Vary if request reaches app
    |
    v
SecurityWebFilterChain
```

Two layers both emitting duplicate or conflicting `Access-Control-Allow-Origin` headers cause browsers to reject responses as invalid. In staging, designate **one CORS policy owner**; if the gateway owns all preflights, app-level CORS tests remain valuable internally yet **do not cover** public edge behavior.

**Never rely on `curl` hitting a pod directly to validate public edge config.** Test the public URL with `Origin` and requested headers and inspect the full response.

### 20.4. Forwarded Headers and Origin Comparison

After TLS termination, the Spring app may see:

```text
Public URL:  https://api.example.com/api/orders
Backend:    http://service:8080/api/orders
Origin:     https://app.example.com
```

For cross-host origins, the CORS policy matches `https://app.example.com`; if the app builds redirects, performs same-origin checks, or constructs URLs from requests, **trusted forwarded headers** govern the scheme/host/port Spring observes. Configure `server.forward-headers-strategy` per Boot version and trust headers only from controlled proxies—never raw `X-Forwarded-*` from the Internet.

If the security chain uses `securityMatcher("/api/**")` while a proxy strips the prefix to `/orders`, the CORS source might also fail to match `/api/**`. Test both public and internal URLs in order.

### 20.5. `Access-Control-Request-Private-Network` Is an Extension Case

Some browsers and newer specs require preflight when public sites access private network resources. Certain Spring Framework versions support `allowPrivateNetwork`/`Access-Control-Allow-Private-Network`, though behavior depends on Framework, browser, and policy.

Never enable it with wildcards just because a local preflight failed. If browsers genuinely need private network access, verify versions and threat models, pin exact origins, and add dedicated PNA tests. It never replaces standard CORS, CSRF, or authentication.

## 21. Diagnosing 400/401/403/404/405 Around OPTIONS and CORS

A single HTTP status **does not tell you** whether `CorsWebFilter`, Security, firewall, handler, or gateway blocked the request. Diagnose by holding URL/headers fixed and varying one factor at a time.

### Issue A — Valid Preflight Receives 401

**Common causes:** `CorsWebFilter` not registered, ordered after `WebFilterChainProxy`, Security CORS integration disabled without a global filter, or gateway demanding auth before forwarding.

**Diagnosis:** send OPTIONS with `Origin` and `Access-Control-Request-Method` and no cookies. If 401, inspect global `WebFilter` beans/order and public ingress. Never "fix" with `csrf.disable()` or `permitAll("/api/**")` on actual POSTs.

### Issue B — Preflight Returns 200, Yet Browser Still Reports CORS Error

**Likely causes:** missing `Access-Control-Allow-Origin`, allow-methods missing the actual method, allow-headers missing a custom header, or mismatched credentials policy. When `CorsConfigurationSource` returns `null`, the filter can emit 200 **with zero CORS headers**.

**Fix:** assert full response headers rather than status alone, and check source path patterns and exact `Origin`.

### Issue C — Preflight Returns 403 When Origins Look "Similar"

**Likely causes:** scheme mismatch (`http`/`https`), port difference, host/subdomain mismatch, `null` origin, typo, or unmatching path policy. `Origin` headers contain no URL path; never include paths in `allowedOrigins`.

**Fix:** compare the exact `Origin` in browser Network logs against the allowlist, checking case, port, and public URL. Never open wildcard origins for credentialed sessions.

### Issue D — GET Succeeds, Yet POST Fails with CORS 403

**Likely causes:** CORS source allows GET but not POST, or actual POST sends `X-CSRF-TOKEN`/`Content-Type` omitted from `allowedHeaders`. Distinguish whether 403 occurred on **OPTIONS preflight** or **actual POST**.

**Fix:** inspect each request in Network, check allowed methods/requested headers, and inspect POST CSRF/authorization. A POST 403 after a 200 preflight often comes from CSRF, not CORS.

### Issue E — Adding `permitAll()` for OPTIONS Still Yields No ACAO

**Explanation:** `permitAll()` controls only whether Spring Security blocks the request. It **never** emits `Access-Control-Allow-Origin`, allow-headers, or allow-credentials for browsers.

**Fix:** configure `CorsWebFilter` or Security's CORS integration properly and assert response headers.

### Issue F — OPTIONS Without `Access-Control-Request-Method` Returns 401

**Explanation:** that request **is not recognized as a preflight by `CorsUtils`**. On protected paths, Security treats bare OPTIONS like a normal request and returns 401.

**Fix:** ensure test harnesses and `curl` commands send full preflight headers; do not blame filter ordering for every OPTIONS 401.

### Issue G — Browser Sends `authorization`, Yet Preflight Header Is Rejected

**Cause:** `allowedHeaders` lacks `Authorization`. Browsers preflight cross-origin requests carrying Bearer headers.

**Fix:** add `Authorization` to `allowedHeaders` on the target API path while keeping JWT issuer/audience/signature/scope validation in Security. Allowing the header **does not grant authorization** for arbitrary Bearer tokens.

### Issue H — `Access-Control-Allow-Credentials` Present, Yet Cookies Never Reach the API

**Causes:** frontend omitted `credentials: "include"`, cookie `SameSite/Domain/Path/Secure` mismatches, third-party cookie blocking, expired session, or HTTP/HTTPS scheme mismatch.

**Fix:** inspect browser Request Cookies and `Set-Cookie` on the public origin. Never work around it with wildcard origins or disabling CSRF.

### Issue I — Response Contains Duplicate `Access-Control-Allow-Origin` Headers

**Causes:** both gateway/CDN and Spring emit headers, or standalone `CorsWebFilter` runs alongside Security CORS / `@CrossOrigin` uncontrolled.

**Fix:** assign a single CORS owner, eliminate duplicate registration, and verify public responses emit exactly one valid allow-origin value. Duplicate CORS layers do not improve safety.

### Issue J — Controller Has `@CrossOrigin`, Yet Preflight Still Returns 401

**Cause:** Security intercepts requests **ahead of `HandlerMapping`**, where annotations run. With functional routes or global security, handler-level annotations cannot fix filter ordering.

**Fix:** move CORS processing ahead of Spring Security via `CorsWebFilter` or `ServerHttpSecurity.cors(...)`, then verify unauthenticated preflights.

### Issue K — Same-Origin GET Works, Cross-Origin Lacks ACAO

**Explanation:** same-origin requests do not require CORS response headers; cross-origin requests require a matching policy. Missing ACAO on same-host GETs is not automatically a bug.

**Fix:** test with a real cross-origin `Origin` header comparing allowed and denied origins; avoid emitting ACAO unconditionally on every request.

### Issue L — OPTIONS Returns 404 or 405

**Possible causes:** request never reached `CorsWebFilter` or was intercepted by gateway/router, CORS source inactive, or request lacked preflight headers. A valid preflight hitting an active `CorsWebFilter` is short-circuited **without needing an OPTIONS controller**.

**Fix:** check `Origin`/ACRM headers, global filter registration, and ingress OPTIONS handling.

### Issue M — OPTIONS with Unexpected Header Returns 403

`Access-Control-Request-Headers` lists headers the browser plans to send; if any header is absent from `allowedHeaders`, `DefaultCorsProcessor` rejects the preflight.

**Fix:** confirm whether the frontend truly needs that header; allowlist only the minimal required headers instead of `"*"`.

### Issue N — OPTIONS for Unconfigured Path Returns 200 Without ACAO

**Explanation:** a source returning `null` yields no policy. The filter still short-circuits preflight while the processor adds no allow-origin header.

**Fix:** check `registerCorsConfiguration` path patterns; **do not expect every denial to return 403**.

### Issue O — Preflight Passes, Yet Actual POST Never Appears

**Likely causes:** browser rejects an invalid CORS header, credentials mismatch, preflight redirect, mixed-content blocking, aborted fetch, CSP `connect-src` blocking the API origin, or network blocks.

**Fix:** inspect browser Console + Network, HTML CSP, redirects/HTTPS, and headers. A 200 `curl` preflight never proves the browser will issue POST.

### Issue P — Preflight Passes, Yet Actual POST Returns 403

**Likely causes:** missing/invalid CSRF token, omitted session cookie, insufficient user role, missing JWT scope, HTTP firewall, or custom access-denied handler.

**Fix:** run authentication and CSRF positive/negative controls once CORS passes. Never conflate "CORS 403" with "CSRF 403."

### Issue Q — HSTS/CSP Missing After CORS Changes

**Explanation:** the CORS filter never writes CSP or HSTS. HSTS requires public HTTPS; CSP belongs primarily on the HTML document owner. When preflight stops before Security, do not assume every default Security header appears on preflight responses.

**Fix:** test CSP/HSTS/nosniff on their intended responses separately rather than demanding actual-response Security headers on OPTIONS preflights.

### Issue R — Works in Staging, Fails on Production Origin

**Likely causes:** wrong environment allowlist, public domain/port changes, TLS termination, untrusted forwarded headers, path prefix rewrites, or CDN caching.

**Fix:** load fail-closed validated allowlists per environment; smoke-test public URLs and exact origins before canary rollout.

### Issue S — `@WebFluxTest` Is Green While `RANDOM_PORT` Fails

**Likely causes:** the slice omitted custom global filters or loaded a different source, full Boot runtime has different filter ordering, gateway wasn't exercised, or test profiles diverge from production.

**Fix:** verify context/bean selection, run full-context and live HTTP tests for the same policy; never add mock principals to preflights to mask ordering bugs.

### Issue T — `Vary` / Max-Age Inconsistent Behind a CDN

**Likely causes:** CDN caches preflight responses ignoring `Vary` or overrides `Access-Control-Max-Age`, serving origin A's ACAO to origin B.

**Fix:** send two origins/requested methods to the same edge URL, verify `Vary` and cache keys, and never log raw credentials.

## 22. CORS Preflight Regression Test Matrix

| ID | Request / Condition | Expected Verification |
| --- | --- | --- |
| C01 | OPTIONS `/api/orders`, allowlisted Origin, ACRM POST | 2xx, exact ACAO |
| C02 | C01 + ACRH `content-type,x-csrf-token` | ACA-Headers allows both |
| C03 | C01 without cookie, auth, or CSRF | Still succeeds |
| C04 | C01 + configured `Access-Control-Max-Age` | Expected max-age header |
| C05 | C01 checking `Vary` | Origin, requested method, requested headers |
| C06 | Origin `https://attacker.example` | 403 or no ACAO per policy |
| C07 | Origin `http://app.example.com` | Rejected |
| C08 | Origin `https://app.example.com:8443` | Rejected |
| C09 | Literal `"null"` Origin | Rejected per allowlist |
| C10 | Disallowed ACRM DELETE | 403 |
| C11 | Disallowed ACRH `x-internal-admin` | 403 |
| C12 | OPTIONS with Origin, no ACRM | **Not preflight**; handled by Security/routing |
| C13 | OPTIONS with ACRM, no Origin | **Not preflight** |
| C14 | POST with Origin and ACRM headers | Not preflight (not OPTIONS) |
| C15 | Preflight `/public/ping` unmatched by CORS source | No ACAO even if 200 |
| C16 | Allowed OPTIONS, controller side-effect counter | Controller never invoked |
| C17 | Actual GET, allowed Origin, anonymous | Auth 401; ACAO may be present |
| C18 | Actual GET, allowed Origin + valid mock user | 200 + ACAO |
| C19 | Actual GET, untrusted Origin | CORS reject, no ACAO |
| C20 | Actual POST, allowed Origin + user without CSRF | 403, zero side effects |
| C21 | Actual POST, allowed Origin + valid user/CSRF | Handler executes, expected headers |
| C22 | CORS processor unit: allowed preflight | Next chain not called |
| C23 | CORS processor unit: allowed actual GET | Next chain called |
| C24 | CORS processor unit: untrusted Origin | 403, next chain not called |
| C25 | Bearer API header `Authorization` | Preflight allows requested header; actual auth separate |
| C26 | Cross-origin browser session frontend | `credentials: "include"` and cookie policy verified |
| C27 | Two security chains: API and fallback | CORS runs first; right chain selected for actuals |
| C28 | `@WebFluxTest` importing CORS filter | Matches full-app policy |
| C29 | `RANDOM_PORT` / `curl` over real HTTP | Proper CORS response headers |
| C30 | HTTPS browser via CDN/ingress | Preflight/actual requests, redirects, and `Vary` valid |

### 22.1. Minimum CI Test Suite

A baseline suite to catch regressions when changing Spring Security, CORS policy, or routes:

1. **Positive cookieless preflight:** OPTIONS + allowed Origin/ACRM/ACRH returns 2xx with expected headers.
2. **Negative origin:** untrusted origin **receives no ACAO**.
3. **Negative method/header:** disallowed actual method or requested header is rejected.
4. **Missing mapping:** URLs outside the CORS source are not accidentally permitted.
5. **Actual authentication:** allowed Origin does not bypass 401.
6. **Actual CSRF:** allowed Origin does not bypass POST CSRF.
7. **Zero side effects:** preflights and rejected POSTs create no orders.
8. **Staging browser:** verifies cookies, CSP/HTTPS, gateway, and `Vary` per deployment.

### 22.2. When to Block Release

If an untrusted origin is granted `Access-Control-Allow-Origin` **alongside `Access-Control-Allow-Credentials: true`** on sensitive resources, block release and investigate. Likewise, if a protected business endpoint becomes publicly accessible because someone "fixed preflight" by relaxing authentication or CSRF instead of fixing CORS ordering, treat it as a release-blocking security regression.

## 23. Practice Exercises

### Exercise 1 — Writing `CorsWebFilter` with the Right Package

Create a Spring WebFlux app with a `CorsWebFilter` bean, reactive `UrlBasedCorsConfigurationSource`, and `SecurityWebFilterChain`. Allow only origin `https://app.example.com`, GET/POST/OPTIONS, and `Content-Type`/`X-CSRF-TOKEN`. Apply `@Order(Ordered.HIGHEST_PRECEDENCE)` to the filter. Verify cookieless OPTIONS preflight receives exact ACAO while an anonymous actual GET still gets 401.

**Question:** Why does `@Order` on `SecurityWebFilterChain` not replace `@Order` on the global CORS `WebFilter`?

### Exercise 2 — Defining and Testing Preflights

Write four `CorsUtils.isPreFlightRequest` tests: OPTIONS with Origin+ACRM, OPTIONS missing Origin, OPTIONS missing ACRM, and POST with both headers. Do not require `Access-Control-Request-Headers`. Explain why `OPTIONS /api/orders` with only `Origin` continues to Security.

### Exercise 3 — Allowing POST While Denying DELETE

With a CORS source allowing only GET/POST/OPTIONS, test OPTIONS ACRM POST and OPTIONS ACRM DELETE. Assert ACAO/methods are granted for POST and denied for DELETE. Then add an actual DELETE endpoint in a separate fixture and explain why CORS is not an authorization mechanism stopping non-browser clients from calling DELETE.

### Exercise 4 — Requested Headers

From an SPA, send JSON POSTs with `X-CSRF-TOKEN`. Test preflight first when `allowedHeaders` includes both `Content-Type` and `X-CSRF-TOKEN`, then remove one from the allowlist. Observe status/ACA-Headers and how browsers withhold the actual request when preflight fails.

### Exercise 5 — 200 Without ACAO

Register a policy only for `/api/**`. Send OPTIONS `/public/ping` with Origin and ACRM. Verify the response can return 200 yet lack `Access-Control-Allow-Origin`. Write assertions verifying actual CORS permission rather than status alone.

### Exercise 6 — Filter Short-Circuiting

Use `MockServerWebExchange`, `CorsWebFilter`, and a `WebFilterChain` with an `AtomicInteger`. Pass an allowed preflight and assert counter is 0; pass a valid-origin actual GET and assert counter is 1. Repeat with a forbidden origin and verify the next chain is never invoked.

### Exercise 7 — CORS Does Not Replace Authentication

Keep `/api/orders` protected by HTTP Basic authentication. Test cookieless preflight passes, unauthenticated actual GET returns 401, and actual GET with `mockUser` returns 200 in the mock client. Against a live server, replace `mockUser` with real HTTP Basic credentials. Why must a 200 preflight never be mistaken for an authenticated user?

### Exercise 8 — CORS Does Not Replace CSRF

Keep browser-session `POST /api/orders` with CSRF enabled. Verify an authenticated actual POST without a CSRF token returns 403 and leaves the counter unchanged. Then use `mutateWith(csrf())` as a mock positive control, and write a separate real-token test using the `WebSession` repo. Contrast CORS, authentication, and CSRF.

### Exercise 9 — Comparing Two CORS Strategies

Run fixture A with a standalone global `CorsWebFilter` ahead of Security, and fixture B with `ServerHttpSecurity.cors(cors -> cors.configurationSource(...))` and **no global filter bean**. Keep identical policies and run tests C01–C10. In which setup is filter ordering or bean wiring easier to misconfigure?

### Exercise 10 — Multiple Security Chains

Build an `/api/**` Bearer-only chain and a browser fallback. Keep a global `CorsWebFilter` handling OPTIONS before Security; verify tokenless API preflight succeeds, unauthenticated API GET returns 401, and browser POST still requires CSRF. Assess the impact if the API chain matcher were changed to `/**`.

### Exercise 11 — Credentialed Cross-Origin SPA

SPA runs at `https://app.example.com`, API at `https://api.example.com`. Write a `fetch` call with `credentials: "include"` and a CSRF token. Observe in Network: OPTIONS typically lacks cookies, while actual POST carries cookies per browser policy. Compare host-only cookies, `SameSite=Lax`, `Secure`, and cross-site origins.

### Exercise 12 — `Vary`, Max-Age, and Caching

Set `setMaxAge(3600L)`. Write tests for `Access-Control-Max-Age` and `Vary` semantics. Through staging CDN, send two preflights with different origins/requested headers to the same path; verify origin A's CORS headers never leak to origin B. Why should a single fixed `Vary` string never be the sole assertion?

### Exercise 13 — Gateway Path Rewrites

Public URL is `/gateway/api/orders`, while the app sees `/api/orders`. Test preflights against both internal app and public ingress. Configure a broken rewrite and diagnose why `/api/**` stops matching and browsers see OPTIONS 200 without ACAO or gateway 404.

### Exercise 14 — Browser CSP vs CORS

In staging, deliberately set CSP `connect-src 'self'` on the SPA and call a cross-origin API. Even with a valid API CORS allowlist, the browser blocks `fetch` due to CSP. Fix CSP for the required origin (keeping other directives strict) and explain why `CorsWebFilter` tests cannot catch frontend HTML CSP mistakes.

## 24. Pre-Merge Review Checklist for WebFlux CORS Configurations

- [ ] Confirmed **Reactive WebFlux** stack; never imported Servlet `CorsFilter` or `CorsConfigurationSource`.
- [ ] `CorsWebFilter`, `CorsUtils`, and `UrlBasedCorsConfigurationSource` imported from `org.springframework.web.cors.reactive`.
- [ ] `CorsConfiguration` and allowlists declared explicitly, with framework/Security versions aligned to the BOM.
- [ ] `registerCorsConfiguration` patterns match both public and internal routes after proxy rewrites.
- [ ] Allowed origins are exact **scheme + host + port** values without paths.
- [ ] `allowCredentials(true)` enabled only for trusted origins that genuinely need credentials.
- [ ] `allowedOrigins("*")` never combined with credentials; `allowedOriginPatterns` and trusted subdomains carefully reviewed.
- [ ] Allowed methods cover only needed API verbs without needlessly opening DELETE/PATCH.
- [ ] Allowed request headers include exact `Content-Type`, CSRF headers, and `Authorization` where needed, avoiding casual `"*"`.
- [ ] `Access-Control-Expose-Headers` is never confused with `Access-Control-Allow-Headers`.
- [ ] `Access-Control-Max-Age` and `Vary` account for browser and proxy caching.
- [ ] Preflights are identified by OPTIONS + `Origin` + `Access-Control-Request-Method` without requiring ACRH.
- [ ] Valid OPTIONS preflights succeed without cookies, Basic auth, JWT, `mockUser`, or `csrf()`.
- [ ] Standalone `CorsWebFilter` is ordered ahead of Spring Security if using the standalone strategy.
- [ ] Global `WebFilter` `@Order` is distinguished from `SecurityWebFilterChain` `@Order`.
- [ ] **One** clear CORS owner chosen: global filter **or** Security DSL / handler-level strategy.
- [ ] If `ServerHttpSecurity.cors(...).disable()` is used, verified the global CORS filter is active.
- [ ] Positive preflight tests verify **CORS response headers**, not just 200.
- [ ] Negative tests cover untrusted origins, different schemes/ports, disallowed methods, and disallowed requested headers.
- [ ] Tests verify unmapped URLs grant no ACAO even when OPTIONS returns 200.
- [ ] Bare OPTIONS and Origin-only OPTIONS tests confirm non-preflights are not misclassified.
- [ ] `Vary` assertions accept both multi-line and comma-joined representations.
- [ ] Tests confirm allowed preflights never invoke controllers, persist data, or emit events.
- [ ] Actual GETs from allowed origins still enforce authentication and authorization.
- [ ] Actual POSTs from allowed origins still enforce CSRF when using cookies/browser sessions.
- [ ] Mock tests use `bindToApplicationContext(...).apply(springSecurity())` when exercising the Security pipeline.
- [ ] `@WebFluxTest` slices import CORS source/filter, Security config, and controller dependencies.
- [ ] Full-context or `RANDOM_PORT` tests cover Boot auto-configuration differences.
- [ ] Browser E2E verifies real browser preflights and conditional actual requests.
- [ ] Cookie `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` and `fetch(credentials)` tested independently.
- [ ] HTML CSP `connect-src`, HTTPS HSTS, and HTTP firewall have separate tests.
- [ ] CDN/Ingress neither duplicates ACAO, strips `Vary`, nor mis-rewrites paths.
- [ ] CORS is never used in place of authentication, CSRF, role/scope checks, or endpoint allowlists.
- [ ] Logs and test artifacts never leak session cookies, CSRF tokens, JWTs, passwords, or sensitive data.

## 25. Official References

1. [Spring Framework — WebFlux CORS](https://docs.spring.io/spring-framework/reference/web/webflux-cors.html) — HandlerMapping CORS, `CorsWebFilter`, credentials, origins, configuration, and `@CrossOrigin`.
2. [Spring Framework 6.2 — WebFlux CORS (pinned)](https://docs.spring.io/spring-framework/reference/6.2/web/webflux-cors.html) — comparing changes across Framework release lines.
3. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — running CORS ahead of Security, `CorsConfigurationSource`, and Security CORS integration.
4. [Spring Security 7.0 — Reactive CORS (pinned)](https://docs.spring.io/spring-security/reference/7.0/reactive/integrations/cors.html) — configuration examples matching Spring Security 7.
5. [Spring Framework API — CorsWebFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/reactive/CorsWebFilter.html) — reactive `WebFilter` handling preflight and actual CORS requests.
6. [Spring Framework API — CorsUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/reactive/CorsUtils.html) — `isCorsRequest` and `isPreFlightRequest`.
7. [Spring Framework API — CorsConfiguration](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/CorsConfiguration.html) — allowed origins/patterns, methods, headers, credentials, max-age, and validations.
8. [Spring Framework API — Reactive UrlBasedCorsConfigurationSource](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/reactive/UrlBasedCorsConfigurationSource.html) — URL pattern-based CORS policy lookup.
9. [Spring Framework API — Reactive DefaultCorsProcessor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/reactive/DefaultCorsProcessor.html) — allow/deny response headers, `null` configs, and `Vary`.
10. [Spring Framework — WebFlux WebFilter ordering](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html) — filter beans, `@Order`, and the request pipeline.
11. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — mock controller/context binding, live server binding, and header assertions.
12. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`/`ServerHttpSecurity`, multi-chain `securityMatcher`, and `@Order`.
13. [Spring Security — Reactive Testing Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) and [Reactive Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `apply(springSecurity())`, mock principals, and CSRF test mutators.
14. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — CSRF tokens with browser cookies/sessions.
15. [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) and [Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — defense layers separate from CORS.
16. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`, `@SpringBootTest`/`RANDOM_PORT`, and versioned test tooling.
17. [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — browser CORS/preflight behavior, credentials, caching, and limits.
18. [Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/) — normative spec for CORS protocol, preflight, caching, and credentials mode.
19. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site-Request-Forgery_Prevention_Cheat_Sheet.html) — why CORS does not replace CSRF, tokens, `SameSite`, and defense in depth.

**Self-assessment:** Why do browser OPTIONS preflights normally omit cookies and why must they not be blocked by authentication? What are the three mandatory criteria for `CorsUtils.isPreFlightRequest` to return true? How does `CorsWebFilter` handle preflights differently from actual CORS requests? Why can a preflight returning 200 still be rejected by a browser? When must an Origin differing by scheme or port be treated as a separate origin? How does `Access-Control-Allow-Headers` differ from `Access-Control-Expose-Headers`? If CORS succeeds yet actual POST returns 403, how do you distinguish CSRF, authorization, and CORS? Why does `@Order` on a global CORS filter differ from `@Order` on a `SecurityWebFilterChain`? When a gateway or cache serves the wrong ACAO, what `Vary`, path rewrite, and policy settings do you inspect? And beyond mock `WebTestClient`, what HTTP and browser checks verify CORS alongside cookies, CSP/HSTS, TLS, and sessions?
