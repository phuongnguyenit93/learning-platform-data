# Testing CSRF Repositories Using WebSession or Cookies

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Goal:** Verify where Spring Security WebFlux stores and loads the *expected CSRF token*: `WebSessionServerCsrfTokenRepository` (default) or `CookieServerCsrfTokenRepository` (when choosing cookies for an SPA). This lesson uses `WebTestClient` to verify that tokens are issued, persisted, reloaded, matched, rejected when missing/invalid, and handled properly across the authentication lifecycle.  
> **Scope:** Spring Security 6.5 and 7.x, Spring WebFlux, JUnit 5, Spring Test, and Spring Boot 3.5/4.x. Choose APIs matching your resolved version; examples use Java 17+ and Lambda DSL.

## 1. The Problem: A 200 POST Test Does Not Prove the Repository Works

An order-management SPA submits `POST /orders`. In a simple test, a developer writes:

```java
client.mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post().uri("/orders")
    .exchange()
    .expectStatus().isOk();
```

This test is useful: the test request is treated as satisfying CSRF and proceeds to authorization and the handler. **However, it does not prove** the server generated a token, stored it in `WebSession` or a cookie, or reloaded it on the next request. `SecurityMockServerConfigurers.csrf()` is a **test mutator** for mock `WebTestClient`; it is not a browser performing a real token round-trip.

Two production failures occur easily even while that test passes:

- The app expects tokens in **`WebSession`**, yet the client omits the `SESSION` cookie from the token-issuing request. The server loads a different session with a different expected token, and POST returns 403.
- The app switches to a **cookie repository**, and the frontend reads `XSRF-TOKEN` and sends the raw token in `X-XSRF-TOKEN`, while the request handler expects an **XOR-masked token**. Cookie and header look identical, yet the server still returns 403.

Thus, this topic goes beyond picking a repository bean. Its purpose is **proving the save–load–match contract for CSRF tokens** across real requests and understanding each storage model's limits.

### 1.1. What Will You Learn?

1. Distinguish `ServerCsrfTokenRepository`, `CsrfWebFilter`, `ServerCsrfTokenRequestHandler`, and browser session cookies.
2. Choose between `WebSessionServerCsrfTokenRepository` and `CookieServerCsrfTokenRepository` for a given architecture.
3. Build a Spring Security Reactive fixture and a `GET /csrf` endpoint that **consumes** the framework-provided token.
4. Write `WebSession` tests: missing session, same-session valid token, invalid token, cross-session token, and post-logout token.
5. Write cookie tests: `Set-Cookie: XSRF-TOKEN`, `HttpOnly`/`Secure`/`SameSite`/`Path`, missing/bad cookies, and missing/bad/valid headers.
6. Distinguish **raw** tokens from **XOR-masked** tokens while preserving BREACH protection in SPA designs.
7. Test repositories in isolation with `MockServerWebExchange` and integrated via `WebTestClient`.
8. Separate CORS, authentication, authorization, sessions, headers/CSP/HSTS, and the HTTP firewall when debugging 400/401/403.
9. Build a regression matrix and release criteria for browser sessions, cookie SPAs, and multi-chain setups.

## 2. What Role Does the Repository Play in CSRF Protection?

`ServerCsrfTokenRepository` defines three Reactive operations:

```java
Mono<CsrfToken> generateToken(ServerWebExchange exchange);
Mono<Void> saveToken(ServerWebExchange exchange, CsrfToken token);
Mono<CsrfToken> loadToken(ServerWebExchange exchange);
```

`saveToken(exchange, null)` carries the semantic meaning of **deleting the token** from the repository. Each implementation decides how to associate the expected token with `ServerWebExchange`: either `WebSession` or request/response cookies.

```text
                GET /csrf (safe request)
                         |
                         v
                   CsrfWebFilter
                         |
               ServerCsrfTokenRepository
                /                     \
               /                       \
     WebSession repository      Cookie repository
        (default)                (opt-in)
               |                       |
     WebSession attributes        Set-Cookie: XSRF-TOKEN=R
      Cookie: SESSION=S           Request Cookie: XSRF-TOKEN=R
               |                       |
               +----------+------------+
                          |
                ServerCsrfTokenRequestHandler
                 exposes Mono<CsrfToken> and
                 resolves submitted token
                          |
               POST /orders + CSRF header
                          |
                 CsrfWebFilter compares
                      /       \
                 match      missing/mismatch
                   |               |
            authorization       usually 403
               /handler
```

**Distinguish three values:**

- **Expected token**: the value saved/loaded by the repository, e.g., raw token `R`.
- **Exposed token**: the value handed out by the request handler to views/`GET /csrf`, possibly XOR-masked as `M` to mitigate BREACH.
- **Actual token**: the value sent by the client in a header or form; the handler decodes it (if needed) before comparing with the expected token.

A cookie alone is not automatically the actual token. In SPA *double-submit* flows, JavaScript must **explicitly copy** the token into an HTTP header or form; the browser auto-sending a cookie does not prove intentional submission. CSRF does not replace XSS defenses, origin validation, session protection, or access control.

### 2.1. Both Repositories Implement the Same Interface but Have Different Properties

| Criterion | `WebSessionServerCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| --- | --- | --- |
| Role | Default WebFlux repository | Optional repository suited to certain SPAs |
| Where expected token lives | Server-side **`WebSession` attribute** | Client-held **`XSRF-TOKEN` cookie** |
| Related cookie | `SESSION` (usually), holds session ID, not raw CSRF token | `XSRF-TOKEN` carries the raw CSRF token |
| Token sent back on POST | Typically `X-CSRF-TOKEN` or `_csrf` | Typically `X-XSRF-TOKEN` or `_csrf` |
| Must JavaScript read cookies? | No; can use HTML/form/meta/`GET /csrf` | Only when choosing an SPA that reads cookies directly |
| Default / recommended `HttpOnly` | Auth session cookie should stay `HttpOnly` | CSRF cookie may be `HttpOnly=false` when JS must read it |
| Relationship to session | Expected token is bound to the active `WebSession` | Cookie carries expected token itself; not inherently bound to `WebSession` |
| Key negative tests | Token S1 invalid with S2 | Missing/bad cookie or missing/bad header |
| Operational risks | Session loss, wrong cookie, clustering/session store | Cross-subdomain cookie injection, raw-vs-XOR, cookie flags |
| Best fit | Form login/SSR/BFF/browser sessions | SPAs reading CSRF cookies, after a threat-model review |

Spring Security's `CsrfWebFilter` Javadoc prefers storing tokens in `WebSession` over cookies because cookies can be modified by client applications. That **does not mean** the cookie repository is forbidden; it places extra responsibility on origin policies, subdomain trust, request handler choice, and regression tests.

### 2.2. Same Token Name Does Not Mean the Same Java Class

| Servlet | Reactive WebFlux |
| --- | --- |
| `org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository` | `org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository` |
| `org.springframework.security.web.csrf.CookieCsrfTokenRepository` | `org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository` |
| `CsrfTokenRepository` / `HttpServletRequest` | `ServerCsrfTokenRepository` / `ServerWebExchange` |
| `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| `MockMvc` / `SecurityMockMvcRequestPostProcessors.csrf()` | `WebTestClient` / `SecurityMockServerConfigurers.csrf()` |

Never import Servlet `CookieCsrfTokenRepository` into `ServerHttpSecurity.csrf(...)`. Both share the same concept, yet belong to different stacks, request abstractions, and test infrastructures.

## 3. Deferred Tokens and XOR/BREACH: Which Layer Actually Does What?

In Spring Security 6.0+, `CsrfWebFilter` defaults to `XorServerCsrfTokenRequestAttributeHandler` to mitigate BREACH attacks when tokens appear in compressed responses. In 5.8, the default was `ServerCsrfTokenRequestAttributeHandler` (unmasked). Recognizing version differences is crucial when upgrading Spring Security or testing raw SPA tokens.

### 3.1. Request Handlers Differ from Repositories

```text
Repository:
    generateToken() -> expected raw token R
    saveToken()     -> saves R into WebSession or Cookie
    loadToken()     -> loads R per request

Request handler (6.x/7.x default):
    handle()        -> exposes Mono<CsrfToken> as an exchange attribute;
                       token.getToken() in views may be masked M
    resolveCsrfTokenValue() -> reads actual token from header/form,
                               decodes masked M if needed, returns raw R

CsrfWebFilter:
    compares raw expected R against actual R
```

**Do not confuse** `CookieServerCsrfTokenRepository` "issuing a token" with the request handler accepting a raw header. The repository can emit the cookie properly while the actual token still fails with 403 if the browser sends an incompatible format.

### 3.2. The "Deferred" Behavior in Reactive

`CsrfWebFilter` places a `Mono<CsrfToken>` into exchange attributes. If no controller or view subscribes to and consumes that publisher, the token may **not be generated or saved** due to lazy/deferred loading. Hence, asserting "GET `/public/ping` must always emit `XSRF-TOKEN`" is wrong if nothing on that route consumes the token.

When bootstrapping is required:

```text
GET /csrf
   -> consumes Mono<CsrfToken>
   -> repository generates/saves if no expected token exists yet
   -> response carries session cookie or XSRF-TOKEN cookie
   -> response body/meta/form carries exposed token for POST
```

Accurate tests must hit an endpoint or view that actually reads the token rather than expecting cookies on an endpoint that never touches it.

### 3.3. A Token Changing Across GETs Does Not Mean the Repository Rotated It

```text
Expected raw R in WebSession or cookie
   |
   +-- GET /csrf #1 -> exposed masked M1
   +-- GET /csrf #2 -> exposed masked M2

M1 can differ from M2 even while raw R remains identical.
```

Do not assert that two JSON tokens are equal to "prove token persistence," because XOR masking introduces randomness. Instead, send both M1 and M2 with the matching session/cookie and verify the handler decodes both, or unit-test the raw repository directly.

## 4. Preparing Dependencies and Test Context

### 4.1. Gradle (Spring Boot BOM Managed)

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

Spring Boot 4 may use web-stack-specific test starters (such as `spring-boot-starter-webflux-test`) per its BOM; do not mix starters or test annotations from Boot 3 and Boot 4. The goal is keeping `spring-webflux`, `spring-test`, `spring-security-test`, and the Security runtime on a compatible release line.

### 4.2. Maven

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

With a Spring Boot BOM or parent POM, do not manually override the `spring-security-test` version. Examples in this lesson are **instructional, not pre-executed outputs**. You can verify resolved dependencies in your repository with:

```bash
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./mvnw dependency:tree -Dincludes=org.springframework.security
```

### 4.3. Rules for Setting Up `WebTestClient`

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`bindToApplicationContext` builds a mock WebFlux handler pipeline from the context; `springSecurity()` wires Spring Security test support. **Most importantly:** the context must contain the exact `SecurityWebFilterChain`, controller, and repository of the variant under test.

Never use `bindToController(new MyController())` and conclude CSRF is off: a bare mock handler **does not load** the application's Security WebFilters. Never use `csrf()` in tests meant to prove the repository persisted and reloaded an **actual token**; that helper satisfies CSRF via mock test support without exercising real HTTP token round-trips.

## 5. Building a Shared Fixture for Both Repositories

We use two independent test contexts—each containing **exactly one** `SecurityWebFilterChain`—sharing the same controller and counter. Goal: test the real configured repository rather than a mock bean returning a fixed token.

### 5.1. Public, Protected, and Order-Recording Handlers

```java
package com.example.reactivecsrf;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class OrderRecorder {
    private final AtomicInteger count = new AtomicInteger();

    void reset() { this.count.set(0); }
    void record() { this.count.incrementAndGet(); }
    int count() { return this.count.get(); }
}

@RestController
public class TestOrdersController {

    public record CsrfEnvelope(
        String headerName, String parameterName, String token
    ) {}

    private final OrderRecorder recorder;

    public TestOrdersController(OrderRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/admin/report")
    public Mono<String> report() {
        return Mono.just("admin-report");
    }

    @PostMapping("/orders")
    public Mono<String> createOrder() {
        return Mono.fromSupplier(() -> {
            recorder.record();
            return "created";
        });
    }

    @GetMapping("/csrf")
    public Mono<ResponseEntity<CsrfEnvelope>> csrf(
            ServerWebExchange exchange) {
        Mono<CsrfToken> csrfToken =
            exchange.getAttribute(CsrfToken.class.getName());

        if (csrfToken == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter did not expose a token"));
        }

        return csrfToken.map(token ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfEnvelope(
                    token.getHeaderName(),
                    token.getParameterName(),
                    token.getToken()
                ))
        );
    }
}
```

`/csrf` is the shared bootstrap endpoint for both repositories. It **subscribes to and consumes `Mono<CsrfToken>`** via the returned publisher, forcing deferred tokens to be generated, loaded, or saved. `Cache-Control: no-store` reduces proxy caching risk, though proper CORS and origin policies are still needed. Never log tokens or place them in query strings.

`OrderRecorder` is strictly a test-only counter proving CSRF-rejected requests **never trigger side effects**. In production suites, use a mocked service or isolated test database. Split classes into appropriate Java files and never double-register the controller via both component scan and `@Bean`.

### 5.2. Spring WebFlux Infrastructure and Test Users

```java
package com.example.reactivecsrf;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class TestReactiveWebConfig {

    @Bean
    OrderRecorder orderRecorder() {
        return new OrderRecorder();
    }

    @Bean
    TestOrdersController testOrdersController(OrderRecorder recorder) {
        return new TestOrdersController(recorder);
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}only-for-tests")
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password("{noop}only-for-tests-admin")
                .roles("ADMIN")
                .build()
        );
    }
}
```

`@EnableWebFlux` works well in a **plain Spring Test context**; in a Spring Boot application with auto-configuration, do not add it arbitrarily because it alters web auto-configuration. The user store and `{noop}` passwords are **for tests only**—never for production.

### 5.3. Baseline URL Policy

Each test security configuration applies these rules:

```java
.authorizeExchange(auth -> auth
    .pathMatchers("/public/**", "/csrf").permitAll()
    .pathMatchers("/admin/**").hasRole("ADMIN")
    .anyExchange().authenticated()
)
.csrf(Customizer.withDefaults())
.httpBasic(Customizer.withDefaults())
```

`POST /orders` requires **an authenticated user and a valid CSRF token**; `GET /csrf` allows anonymous access for bootstrapping, and `GET /admin/report` tests authorization independently. HTTP Basic enables real HTTP credentials in live tests, while `mockUser()` isolates CSRF in mock contexts.

## 6. Configuration A — WebSession Repository (Default)

### 6.1. Standalone Security Bean

```java
package com.example.reactivecsrf;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
public class WebSessionSecurityConfig {

    @Bean
    SecurityWebFilterChain webSessionChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/csrf").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new WebSessionServerCsrfTokenRepository()
                )
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The repository is declared explicitly here so the implementation under test is obvious. Without overriding `csrfTokenRepository`, WebFlux defaults to `WebSessionServerCsrfTokenRepository` anyway. Be careful not to confuse `WebSessionServerCsrfTokenRepository` with Servlet `HttpSessionCsrfTokenRepository`.

### 6.2. Test Client for the WebSession Configuration

```java
package com.example.reactivecsrf;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    TestReactiveWebConfig.class,
    WebSessionSecurityConfig.class
})
class WebSessionRepositoryIntegrationTest {

    @Autowired ApplicationContext context;
    @Autowired OrderRecorder recorder;

    WebTestClient client;

    @BeforeEach
    void setup() {
        recorder.reset();
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // The @Test methods and helpers in Section 7 go inside this class.
}
```

If your test suite runs **in parallel**, a shared `OrderRecorder` in the Spring context needs per-test or per-request isolation. These examples assume sequential execution. `@SpringJUnitConfig` avoids opening a TCP port; real HTTP tests appear later.

## 7. Testing the WebSession Repository Across Multiple Requests

### 7.1. Helper to Fetch Token and Session Cookie

In `WebSessionRepositoryIntegrationTest`, add this record and method:

```java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

record SessionCsrf(
    String cookieName,
    String sessionId,
    String headerName,
    String exposedToken
) {}

SessionCsrf bootstrapSessionToken() {
    EntityExchangeResult<TestOrdersController.CsrfEnvelope> result =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(TestOrdersController.CsrfEnvelope.class)
            .returnResult();

    var csrf = result.getResponseBody();
    assertNotNull(csrf);
    assertNotNull(csrf.token());

    // SESSION is the common default; if a custom WebSessionManager
    // or Spring Session renames it, use the configured cookie name.
    ResponseCookie sessionCookie =
        result.getResponseCookies().getFirst("SESSION");
    assertNotNull(sessionCookie, "Bootstrap must start a WebSession");

    return new SessionCsrf(
        sessionCookie.getName(),
        sessionCookie.getValue(),
        csrf.headerName(),
        csrf.token()
    );
}
```

`SESSION` is the WebFlux session ID cookie, **not the CSRF token**. The repository keeps the expected token inside server-side `WebSession` attributes; the cookie merely identifies the right `WebSession`. Sending `X-CSRF-TOKEN` without the S1 cookie is not valid against S1's expected token.

### 7.2. Negative/Positive Triad for WebSession

```java
@Test
void missingCsrfHeaderIsRejectedWithSession() {
    SessionCsrf token = bootstrapSessionToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}

@Test
void invalidCsrfHeaderIsRejectedWithSession() {
    SessionCsrf token = bootstrapSessionToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .header(token.headerName(), "wrong-token")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}

@Test
void exposedTokenIsAcceptedWithSameSession() {
    SessionCsrf token = bootstrapSessionToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");

    assertEquals(1, recorder.count());
}
```

None of these POSTs call `mutateWith(csrf())`. Thus, they test the real active WebFlux repository and handler rather than a mock mutator. Holding user and URL fixed isolates CSRF; the counter ensures rejected requests have no side effects.

### 7.3. Token from Another WebSession Is Invalid

```java
@Test
void tokenFromAnotherWebSessionIsRejected() {
    SessionCsrf first = bootstrapSessionToken();
    SessionCsrf second = bootstrapSessionToken();

    assertNotEquals(first.sessionId(), second.sessionId());

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(second.cookieName(), second.sessionId())
        .header(second.headerName(), first.exposedToken())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

The two bootstrap requests must genuinely create **two distinct sessions**; `WebTestClient` is not configured to retain previous cookies here. If you use an automatic cookie jar, deliberately separate clients or sessions. This is a defining trait of the `WebSession` repository: S1's token cannot authorize S2.

### 7.4. Valid Token Without Its Session Cookie

```java
@Test
void validTokenWithoutItsSessionIsRejected() {
    SessionCsrf token = bootstrapSessionToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        // Intentionally OMIT Cookie: SESSION
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isForbidden();
}
```

This proves that a valid token from **another or omitted session** is insufficient. Do not treat this as a "real session timeout" test; testing timeouts requires checking expiration on the session manager or store.

### 7.5. Positive Mock Mutator Test Does Not Replace Round-Trips

```java
@Test
void mockCsrfMutatorIsOnlyAPositiveControl() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

This confirms the controller runs **when the CSRF test condition is satisfied**. It does not test `WebSession` attributes, cookie names, or XOR formatting; Sections 7.2–7.4 cover those.

## 8. Configuration B — Cookie Repository for SPAs

In an SPA, the frontend often reads the `XSRF-TOKEN` cookie and sends it in the `X-XSRF-TOKEN` header. `CookieServerCsrfTokenRepository` supports this convention, yet **the cookie repository alone does not determine** whether the request handler expects a raw or XOR-masked actual token.

### 8.1. Separate Security Config Without Mixing Repositories

```java
package com.example.reactivecsrf;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
public class CookieSecurityConfig {

    @Bean
    SecurityWebFilterChain cookieChain(ServerHttpSecurity http) {
        // CSRF cookie readable by JavaScript; NOT the session auth cookie.
        CookieServerCsrfTokenRepository repo =
            CookieServerCsrfTokenRepository.withHttpOnlyFalse();

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/csrf").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(csrf -> csrf.csrfTokenRepository(repo))
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Keep Spring Security 6/7's default `XorServerCsrfTokenRequestAttributeHandler`. The cookie repository test context loads only `TestReactiveWebConfig.class` and `CookieSecurityConfig.class`; **never load `WebSessionSecurityConfig.class` alongside it**, as competing fallback chains obscure the policy.

`withHttpOnlyFalse()` lets JavaScript read **only the CSRF cookie**; that is never a reason to drop `HttpOnly` on the `SESSION` authentication cookie. If your frontend receives tokens solely via JSON or meta tags and never reads cookies, using `new CookieServerCsrfTokenRepository()` to keep the CSRF cookie `HttpOnly` is also an option.

### 8.2. Cookie Flags in Newer Versions

Since Spring Security 6.1, `CookieServerCsrfTokenRepository.setCookieCustomizer(...)` allows customizing `ResponseCookieBuilder`. Illustrative **HTTPS staging/production configuration**:

```java
CookieServerCsrfTokenRepository repo =
    CookieServerCsrfTokenRepository.withHttpOnlyFalse();

repo.setCookieCustomizer(cookie -> cookie
    .secure(true)
    .sameSite("Lax")
    .path("/")
);
```

These values are **environment-specific**, not universal defaults: `Secure=true` requires HTTPS; `SameSite=None` requires `Secure` and may be blocked as a third-party cookie; `Path="/"` may be broader than necessary if the app lives under a sub-path. Never set `Domain=.example.com` casually, as less-trusted sibling subdomains could influence cookie scope.

In Spring Security prior to 6.1, `setCookieCustomizer` does not exist; check your exact version's Javadoc rather than pulling in mismatched dependencies just for the new method.

### 8.3. Cookie Repositories and Double-Submit Require Threat-Model Review

The `XSRF-TOKEN` cookie holds an **expected token that the client possesses and can potentially alter**; it lacks the server-side session binding of `WebSessionServerCsrfTokenRepository`. Evaluate origin policies, cookie `Domain`/`Path`, sibling-subdomain trust, signed/bound token strategies, and XSS defenses.

For form login or BFF architectures, prefer the `WebSession` repository when feasible. When an SPA cookie is required, examine cookie injection and cross-subdomain assumptions; **do not** flag JavaScript reading the CSRF cookie itself as an independent bug since that is the purpose of `withHttpOnlyFalse()`, while still keeping the authentication session cookie `HttpOnly`.

## 9. Testing the Cookie Repository with the **Default XOR Handler**

### 9.1. Dedicated Test Fixture

```java
package com.example.reactivecsrf;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.http.ResponseCookie;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringJUnitConfig(classes = {
    TestReactiveWebConfig.class,
    CookieSecurityConfig.class
})
class CookieRepositoryIntegrationTest {

    @Autowired ApplicationContext context;
    @Autowired OrderRecorder recorder;

    WebTestClient client;

    @BeforeEach
    void setup() {
        recorder.reset();
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // Add the helper and tests from the following subsections here.
}
```

Never load both `CookieSecurityConfig` and `WebSessionSecurityConfig` in the same `@SpringJUnitConfig`. Repository tests must know unambiguously which filter chain and repository are active.

### 9.2. Capturing Both the Raw Cookie Token and Exposed Masked Token

```java
record CookieCsrf(
    String cookieName,
    String rawCookieToken,
    String headerName,
    String exposedToken,
    ResponseCookie cookieMetadata
) {}

CookieCsrf bootstrapCookieToken() {
    EntityExchangeResult<TestOrdersController.CsrfEnvelope> result =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(TestOrdersController.CsrfEnvelope.class)
            .returnResult();

    TestOrdersController.CsrfEnvelope body = result.getResponseBody();
    assertNotNull(body);
    assertNotNull(body.token());

    ResponseCookie tokenCookie =
        result.getResponseCookies().getFirst("XSRF-TOKEN");
    assertNotNull(tokenCookie, "Cookie repository must issue a token cookie");
    assertFalse(tokenCookie.getValue().isBlank());

    return new CookieCsrf(
        tokenCookie.getName(),
        tokenCookie.getValue(),
        body.headerName(),
        body.token(),
        tokenCookie
    );
}
```

These two values serve **different roles**: `rawCookieToken()` is the raw expected token emitted by the repository; `exposedToken()` is what the request handler exposes to views/endpoints, which in default 6/7 is XOR-masked. Do not assert `rawCookieToken().equals(exposedToken())`. Across different versions or handlers, that relationship can change.

### 9.3. Verifying the Issued Cookie and Its Attributes

```java
@Test
void cookieRepositoryIssuesReadableCsrfCookie() {
    CookieCsrf cookie = bootstrapCookieToken();

    assertEquals("XSRF-TOKEN", cookie.cookieName());
    assertFalse(cookie.cookieMetadata().isHttpOnly(),
        "Only CSRF cookie is intentionally readable by JavaScript");

    // If production config uses setCookieCustomizer(secure/sameSite/path),
    // add corresponding isSecure(), getSameSite(), and getPath() assertions.
}
```

Do not assert `SESSION` exists for a cookie repository unless the app also maintains a real **authentication session**. `CookieServerCsrfTokenRepository` works without a server-side CSRF session; `mockUser()` on a mock exchange does not necessarily create a `SESSION` cookie.

### 9.4. Cookie Present Without Header Must Still Be Rejected

```java
@Test
void cookieAloneDoesNotSatisfyCsrfValidation() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

This is the **single most important negative test** for a cookie repository: having the browser auto-send `XSRF-TOKEN` is never enough; JavaScript must explicitly send the token in the header or form expected by the handler.

### 9.5. Header Present Without CSRF Cookie

```java
@Test
void headerWithoutExpectedCookieIsRejected() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        // Omit the bootstrapped XSRF-TOKEN cookie.
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isForbidden();
}
```

Without the CSRF cookie, the repository cannot load the expected raw token from the prior request. A valid masked token from an earlier bootstrap **will not** succeed if the expected cookie is absent.

### 9.6. Valid Raw Token Cookie + Valid Exposed Token Header

```java
@Test
void cookieAndExposedMaskedTokenPassRoundTrip() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");

    assertEquals(1, recorder.count());
}
```

Notice we **send the exposed token rather than assuming the raw cookie value works**. With the default XOR handler, the masked exposed token is decoded before comparison against the raw expected token loaded from the cookie repository.

### 9.7. Invalid Cookie or Invalid Header

```java
@Test
void incorrectCookieValueIsRejected() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), "incorrect-expected-value")
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}

@Test
void incorrectHeaderValueIsRejected() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .header(token.headerName(), "incorrect-actual-value")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

Each test varies only one part. When a valid header with a bad cookie gets 403, the repository still enforces the expected token; when a valid cookie with a bad header gets 403, the handler/CSRF check rejects the actual token.

### 9.8. Submitting the Raw Cookie as a Header to the XOR Handler

```java
@Test
void rawCookieValueIsNotAssumedValidForXorHandler() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .header(token.headerName(), token.rawCookieToken())
        .exchange()
        .expectStatus().isForbidden();
}
```

With Security 6/7's **default XOR handler**, the raw token produced by the cookie repository does not have the masked format the handler expects to decode, so this test rejects it under that configuration. If your app swaps in `ServerCsrfTokenRequestAttributeHandler` or a custom raw-header handler, **the expected status changes**; do not treat this 403 assertion as universal across all versions and handlers.

## 10. When an SPA Wants to Send Raw `X-XSRF-TOKEN`: Design the Request Handler Deliberately

When SPA JavaScript reads the `XSRF-TOKEN` cookie, it typically echoes the **raw token** in `X-XSRF-TOKEN`. That differs from reading `GET /csrf` and sending a **masked token**. On Spring Security 6/7 with the default XOR handler left intact, raw headers fail decoding.

**A repository never fixes a request handler mismatch.** Swapping `WebSessionServerCsrfTokenRepository` for `CookieServerCsrfTokenRepository` without considering `ServerCsrfTokenRequestHandler` is a classic cause of 403 errors right after an upgrade.

### 10.1. Simple Option with a Trade-Off: Unmasked Handler

Spring Security allows:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

http.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieServerCsrfTokenRepository.withHttpOnlyFalse()
    )
    .csrfTokenRequestHandler(
        new ServerCsrfTokenRequestAttributeHandler()
    )
);
```

`ServerCsrfTokenRequestAttributeHandler` resolves raw header and form values, letting matching raw cookies and headers pass CSRF. **However, this disables XOR/BREACH masking** when tokens are exposed. If your app embeds tokens into HTML or compressed responses, assess the risk rather than turning off BREACH protection just to make a test pass.

### 10.2. Advanced Option: Keep XOR Exposure, Accept Raw SPA Headers

A stronger design **uses the XOR handler when exposing tokens** to HTML/forms, while using the plain resolver when an explicit JavaScript CSRF header is present. Write and review custom handlers against your exact version's API; WebFlux 6.5/7.x example:

```java
package com.example.reactivecsrf;

import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestHandler;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class SpaRawHeaderCsrfRequestHandler
        implements ServerCsrfTokenRequestHandler {

    private final ServerCsrfTokenRequestHandler xor =
        new XorServerCsrfTokenRequestAttributeHandler();

    private final ServerCsrfTokenRequestHandler plain =
        new ServerCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(ServerWebExchange exchange, Mono<CsrfToken> csrfToken) {
        // Keep masking for tokens exposed to views or /csrf.
        xor.handle(exchange, csrfToken);
    }

    @Override
    public Mono<String> resolveCsrfTokenValue(
            ServerWebExchange exchange, CsrfToken expected) {

        // JavaScript SPA sends raw token in the CSRF header.
        String actualHeader = exchange.getRequest().getHeaders()
            .getFirst(expected.getHeaderName());

        if (actualHeader != null) {
            // Resolve raw header; CsrfWebFilter still matches against expected token.
            return plain.resolveCsrfTokenValue(exchange, expected);
        }

        // HTML forms still send masked tokens, preserving BREACH protection.
        return xor.resolveCsrfTokenValue(exchange, expected);
    }
}
```

This is a **custom pattern requiring security review**, not a built-in bean or Reactive `csrf.spa()` API. When the header is present with an invalid value, the filter must still reject it—never fall back to a form/cookie token to bypass validation. Custom headers trigger CORS preflight across origins; allowlist only trusted origins and never use `Access-Control-Allow-Origin: *` for credentialed SPAs.

### 10.3. Config for the Raw-Header SPA Variant

```java
@Configuration
@EnableWebFluxSecurity
public class RawCookieSpaSecurityConfig {

    @Bean
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/csrf", "/public/**").permitAll()
                .anyExchange().authenticated()
            )
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    CookieServerCsrfTokenRepository.withHttpOnlyFalse()
                )
                .csrfTokenRequestHandler(
                    new SpaRawHeaderCsrfRequestHandler()
                )
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

This is an **alternative variant replacing** `CookieSecurityConfig` from Section 8. Load only one matching config per test; import `@Configuration`/`@Bean`, `@EnableWebFluxSecurity`, and the same imports as Section 8.1.

### 10.4. Mandatory Regression Tests for Custom Handlers

Place these tests in a context with `TestReactiveWebConfig` and `RawCookieSpaSecurityConfig`, using `CookieCsrf bootstrapCookieToken()` from Section 9:

```java
@Test
void spaRawHeaderMatchesRawCookieWhenCustomHandlerIsEnabled() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .header(token.headerName(), token.rawCookieToken())
        .exchange()
        .expectStatus().isOk();
}

@Test
void spaStillRejectsMissingOrIncorrectRawHeader() {
    CookieCsrf token = bootstrapCookieToken();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.rawCookieToken())
        .header(token.headerName(), "wrong")
        .exchange()
        .expectStatus().isForbidden();
}
```

The goal is comparing **both explicitly declared variants**:

| Repository + Handler | Actual Header | Expected |
| --- | --- | --- |
| Cookie + default XOR | Masked token from `GET /csrf` | 200 with matching raw cookie |
| Cookie + default XOR | Raw value from `XSRF-TOKEN` cookie | 403 per fixture |
| Cookie + raw-only `ServerCsrfTokenRequestAttributeHandler` | Raw value from cookie | 200, but loses XOR masking |
| Cookie + custom hybrid above | Raw value in `X-XSRF-TOKEN` | 200 |
| Cookie + custom hybrid above | Valid masked form parameter | 200, with matching form handler |
| Any handler | Valid cookie with missing or wrong header/parameter | 403 |

If your project decides to **use only JSON `GET /csrf`** for the SPA, a JS-readable cookie is unnecessary: you can stick with `WebSession` and default XOR masking, reducing cookie-injection and cross-domain exposure.

## 11. Unit-Testing the Repository Directly Without SecurityWebFilterChain

`WebTestClient` integration tests are vital, yet sometimes you need to isolate a lower-level question: do `generateToken`, `saveToken`, and `loadToken` work properly against the backing store? Use `MockServerWebExchange` + `StepVerifier` to test the **repository instance** independently of request handlers and auth.

### 11.1. WebSession Repo: Save and Load Within the Same Exchange

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void webSessionRepositoryPersistsRawToken() {
    var repo = new WebSessionServerCsrfTokenRepository();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/csrf")
    );

    var generated = repo.generateToken(exchange).block();
    assertNotNull(generated);

    StepVerifier.create(
        repo.saveToken(exchange, generated)
            .then(repo.loadToken(exchange))
    )
        .assertNext(loaded ->
            org.junit.jupiter.api.Assertions.assertEquals(
                generated.getToken(), loaded.getToken()
            )
        )
        .verifyComplete();
}
```

`block()` is used **in JUnit test setup only**, never inside a WebFlux request handler. This test verifies only save/load on **a single `MockServerWebExchange`**. It does not test `WebSession` cookies across two HTTP requests, clustered session stores, raw-vs-masked tokens, or login/logout; Section 7 covers those.

### 11.2. Cookie Repo: Save Emits `Set-Cookie`, Load Reads `Cookie`

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void cookieRepositoryStoresAndReloadsRawToken() {
    var repo = CookieServerCsrfTokenRepository.withHttpOnlyFalse();
    var first = MockServerWebExchange.from(
        MockServerHttpRequest.get("/csrf")
    );

    var generated = repo.generateToken(first).block();
    assertNotNull(generated);
    StepVerifier.create(repo.saveToken(first, generated))
        .verifyComplete();

    var responseCookie = first.getResponse()
        .getCookies().getFirst("XSRF-TOKEN");
    assertNotNull(responseCookie);

    var next = MockServerWebExchange.from(
        MockServerHttpRequest.post("/orders")
            .cookie(new HttpCookie(
                "XSRF-TOKEN", responseCookie.getValue()))
    );

    StepVerifier.create(repo.loadToken(next))
        .assertNext(loaded ->
            org.junit.jupiter.api.Assertions.assertEquals(
                generated.getToken(), loaded.getToken()
            )
        )
        .verifyComplete();
}
```

This test **does not** assert the CSRF filter allows POST through: it checks raw repository persistence. If the XOR handler expects a masked actual token, a raw `X-XSRF-TOKEN` header can still be rejected; integration tests in Sections 9 and 10 cover that.

### 11.3. Token Deletion Is a Separate Contract

`saveToken(exchange, null)` is specified by the interface to **remove the expected token**. In the `WebSession` repo, this deletes the attribute; the cookie repo emits an expired/deletion cookie. When unit-testing deletion, verify:

- After `saveToken(..., null)`, `loadToken` on the same session no longer returns the old token.
- The cookie repo emits a deletion response cookie with matching `Path`/`Domain` scope.
- Requests after logout/re-bootstrap cannot blindly reuse the prior token.

Never rely on **a single 403 POST status** to claim the token was deleted; 403 can also result from authorization denial or expired authentication.

## 12. Cookie Attributes: Verifying What the Browser Actually Receives

When switching from `WebSession` to a cookie repository, tests must check not only that `XSRF-TOKEN` exists, but also that its **scope** and attributes align with your origin, HTTPS setup, and frontend design. Wrong `Path` or `Domain` values stop the browser from sending the cookie, while `HttpOnly=true` prevents JavaScript from reading it even when issued.

### 12.1. Attribute Table and Implications

| Attribute | CSRF Cookie `XSRF-TOKEN` | Session Auth Cookie `SESSION` |
| --- | --- | --- |
| `HttpOnly` | False **only when** the SPA must read it via JS; otherwise True | Should be True to prevent JS credential theft |
| `Secure` | Should be True on HTTPS deployments; mandatory with `SameSite=None` | Should be True on HTTPS |
| `SameSite` | Choose Lax/Strict/None per real browser flows | Align with login, redirects, and cross-site needs |
| `Domain` | Prefer **host-only** whenever possible | Prefer host-only to limit scope |
| `Path` | Must cover paths where clients submit CSRF tokens | Must match app context and login paths |
| `Max-Age` | Tied to token lifetime; avoid unbounded tokens | Tied to session timeout/remember-me policy |

**Never apply `withHttpOnlyFalse()` to the session authentication cookie.** It is meant solely for the **CSRF** cookie when an SPA must read it. In WebFlux, the session cookie is often named `SESSION`, though Spring Session or a custom `WebSessionManager` can rename it.

### 12.2. Testing Cookie Customizers in HTTPS Profiles

Example updating the repository in `CookieSecurityConfig`:

```java
CookieServerCsrfTokenRepository repo =
    CookieServerCsrfTokenRepository.withHttpOnlyFalse();

repo.setCookieCustomizer(cookie -> cookie
    .secure(true)
    .sameSite("Lax")
    .path("/")
);
```

And asserting on the response cookie:

```java
@Test
void csrfCookieAttributesMatchApprovedPolicy() {
    CookieCsrf token = bootstrapCookieToken();
    ResponseCookie cookie = token.cookieMetadata();

    assertFalse(cookie.isHttpOnly());          // SPA JS will read token
    org.junit.jupiter.api.Assertions.assertTrue(cookie.isSecure());
    assertEquals("Lax", cookie.getSameSite());
    assertEquals("/", cookie.getPath());
}
```

This test is **valid only** when `setCookieCustomizer` is configured as above. If the fixture in Section 8.1 does not customize `Secure`/`SameSite`, do not hard-code assertions expecting them. Mock `WebTestClient` also **does not simulate browsers rejecting `Secure` cookies over plain HTTP**; run browser/HTTPS staging tests.

### 12.3. Host-Only Cookies and Frontends on Another Origin

Suppose:

```text
HTML SPA: https://app.example.com
Reactive API: https://api.example.com

Set-Cookie from api.example.com:
  XSRF-TOKEN=R; Path=/; Secure; SameSite=Lax

The browser may store/send the cookie to api.example.com per policy,
yet JavaScript running on app.example.com
CANNOT read api.example.com's host-only cookie via document.cookie.
```

Proper CORS `Access-Control-Allow-Origin` allows JS to **read API responses** when credential policy permits, **not** to read another origin's host-only cookie via `document.cookie`. Options to evaluate:

- Use a **same-origin BFF/reverse proxy**: the SPA calls `/api/**` on the same host.
- Return the exposed CSRF token via **JSON `GET /csrf`** with an explicit CORS allowlist so the SPA fetches the token without reading API cookies.
- Design a shared `Domain` cookie **only after reviewing subdomain trust and cookie-injection risks**—never broaden it by default.
- Use `WebSession` + a JSON token endpoint if JS does not need to read a raw CSRF cookie.

Never disable `HttpOnly` on the authentication cookie to solve a CSRF failure. CORS, CSRF, `SameSite`, and CSP address **different** threats.

### 12.4. Verifying Cookie Scope Over Real HTTP

Mock `WebTestClient` can inspect `ResponseCookie.getPath()`, `getSameSite()`, `isSecure()`, and `isHttpOnly()`, yet does not enforce Chrome's cookie-matching rules. On HTTPS staging, use browser DevTools or automation:

1. Open HTML on the real origin.
2. Call `GET /csrf` or the token-issuing endpoint.
3. Inspect `Set-Cookie` and the cookie jar on the target host.
4. Submit POST on the actual path and inspect Request Cookies + `X-XSRF-TOKEN`.
5. Repeat after login, logout, and any path/hostname changes.
6. Test from an untrusted origin and confirm CORS denies data access.

Never print raw tokens, session IDs, or cookie values to build logs.

## 13. CORS, Credentialed SPAs, and Preflights When Using Cookie Repositories

Submitting a CSRF token via a custom HTTP header typically triggers an `OPTIONS` preflight when frontend and API are **cross-origin**. Preflights normally **omit authentication cookies**, so CORS must run before Spring Security demands authentication.

### 13.1. Reactive CORS Source

```java
package com.example.reactivecsrf;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class TestCorsConfig {

    @Bean
    CorsConfigurationSource csrfCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-XSRF-TOKEN", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
```

Importing `org.springframework.web.cors.reactive.CorsConfigurationSource` is **mandatory** in WebFlux; Servlet has an interface with the same simple name in a different package. Never register duplicate, inconsistent CORS configs across gateway, Security, and `HandlerMapping`.

To enable it in `CookieSecurityConfig` or `WebSessionSecurityConfig`, inject `CorsConfigurationSource csrfCorsSource` and add:

```java
.cors(cors -> cors.configurationSource(csrfCorsSource))
```

This modifies the **existing chain** rather than adding another chain. Load `TestCorsConfig.class` in the test context for this variant.

### 13.2. Preflight Tests Without `csrf()`

```java
@Test
void allowedPreflightSucceedsBeforeLogin() {
    client.options().uri("/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-xsrf-token"
        )
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin", "https://app.example.com")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true");
}

@Test
void untrustedOriginCannotReadCredentialedResponse() {
    client.options().uri("/orders")
        .header("Origin", "https://untrusted.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectHeader().doesNotExist(
            "Access-Control-Allow-Origin");
}
```

These tests assume CORS is wired onto the target chain. OPTIONS is a safe method in the default CSRF matcher; never add `csrf()` to preflight to fix 401. Untrusted origins may return 403 or another status, yet must **never be granted `Access-Control-Allow-Origin`**.

### 13.3. CORS Does Not Replace CSRF

```text
OPTIONS /orders
  -> CORS verifies Origin, method, and headers
  -> allowed: preflight response
  -> does NOT authenticate the user or check CSRF tokens

POST /orders
  -> browser may auto-send session cookie
  -> CsrfWebFilter still requires a valid header/form token
  -> authorization checks roles/scopes before business logic
```

A passing OPTIONS request does not prove the frontend sends the right raw/masked token. When POST returns 403 after OPTIONS 200, inspect repository, handler, cookie, session, body/headers, and authorization—**never open `Access-Control-Allow-Origin: *`** to mask the error.

## 14. Login, Logout, Session Timeout, and Token Rotation

### 14.1. WebSession Repo: Tokens Bound to Sessions

`WebSessionServerCsrfTokenRepository` binds the expected token to `WebSession`. When a session expires or is invalidated, the old token cannot validate new requests. If session state is lost across replicas due to misconfiguration, the frontend may see a wave of 403s after deployment.

```text
GET /csrf -> session S1, token T1
POST /login (S1,T1,credentials)
  -> authentication/session strategies may rotate session/token
GET /csrf -> fetch cookie/session/token for the new state
POST /orders -> valid user + valid fresh CSRF
POST /logout -> CSRF + auth session cleared per strategy
POST with pre-logout cookie/token -> must not be processed
```

**Do not assume every login always rotates tokens in one fixed way across all versions.** The real contract to test is that stale sessions/tokens cannot trigger unauthorized side effects, and clients bootstrap a valid token after authentication.

### 14.2. Cookie Repo: Do Not Assume Tokens Are Bound to Login Sessions

With `CookieServerCsrfTokenRepository`, the expected CSRF token comes from the `XSRF-TOKEN` cookie. It does not share the **server-side `WebSession` attribute** semantics. Thus, do not write a test claiming "browser A's CSRF token will always fail if browser B copies both the raw cookie and sends a matching header" and treat that as an invariant of the cookie repository.

Instead:

- Verify the cookie and actual header **match strictly** per the handler.
- Verify missing or mismatched cookies/headers are rejected.
- Verify login/logout clears or re-issues the CSRF cookie according to your app's strategy.
- If your threat model requires tokens **cryptographically bound to users/sessions**, build a signed/session-bound token repository and test that property explicitly; default `CookieServerCsrfTokenRepository` does not guarantee it on its own.

### 14.3. Why `mockUser()` Cannot Replace Real Login/Logout

`mockUser()` injects authentication into a **mock exchange**. It does not run form-login success handlers, session fixation strategies, logout handlers, or token clearing like real authentication flows. Consequently, a passing `mockUser()` + `csrf()` test **does not** prove token rotation after login/logout.

To test the lifecycle, run real form login or OAuth2 login against a test identity provider while preserving session cookies across HTTP requests. For Bearer-only APIs, no session login flow exists; do not apply browser login/logout scripts to a resource server.

### 14.4. Token Expiry While Cookies Persist

Cookie-repo tokens expire according to browser cookie lifetimes. If `XSRF-TOKEN` remains valid after the auth session expires, requests with a valid CSRF header still fail with 401/redirect due to authentication. Conversely, a `WebSession` repo may return 403 because the expected token disappeared on timeout. Test both **CSRF** and **authentication**; never blame the repository for a 403 if the user actually lost authorization.

### 14.5. Multi-Replica Deployments and Rolling Upgrades

| Scenario | WebSession Repository | Cookie Repository |
| --- | --- | --- |
| Request hits pod A then pod B | Needs shared/persisted `WebSession` (e.g., Spring Session) or sticky sessions | Expected CSRF token arrives in cookie, yet **auth session** may still need a shared store |
| Logout on pod A, request to pod B | Requires synchronized session/logout state | Requires cookie clearing and auth invalidation across all pods |
| Serialization/`SessionContext` version upgrade | Verify `WebSession` payload compatibility | CSRF cookie is simpler, though auth sessions can still break |
| Proxy alters scheme/host/path | Dropped/unsent session cookie causes 403 | Dropped/unsent CSRF cookie causes 403 |

Staging tests must mirror replica counts and session store topology; a single-JVM `MockWebTestClient` cannot catch all multi-node issues.

## 15. Multiple `SecurityWebFilterChain` Beans: Which Repo Takes Effect?

Spring Security Reactive can define multiple `SecurityWebFilterChain` beans selected by `securityMatcher` and `@Order`. The CSRF repository is configured **per chain**; each request uses only the CSRF policy of the selected chain. Therefore, testing a `WebSession` repository for browser routes does not prove an SPA API chain's cookie repository works if they use separate chains.

### 15.1. Example of Two Browser Chains with Different Requirements

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

@Bean
@Order(1)
SecurityWebFilterChain spa(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/spa/**"))
        .authorizeExchange(auth -> auth
            .pathMatchers("/spa/csrf").permitAll()
            .anyExchange().authenticated()
        )
        .csrf(csrf -> csrf
            .csrfTokenRepository(
                CookieServerCsrfTokenRepository.withHttpOnlyFalse()
            )
            .csrfTokenRequestHandler(
                new SpaRawHeaderCsrfRequestHandler()
            )
        )
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browserFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**", "/csrf").permitAll()
            .anyExchange().authenticated()
        )
        .csrf(csrf -> csrf
            .csrfTokenRepository(
                new WebSessionServerCsrfTokenRepository()
            )
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This is an **alternative example replacing** the single-chain fixtures above. `SpaRawHeaderCsrfRequestHandler` is the custom class from Section 10; the app must also expose a handler for `/spa/csrf`. When two token repositories coexist in one app, never bootstrap from `GET /csrf` (fallback) and expect it to work on `POST /spa/orders` (SPA chain).

### 15.2. Verify Chain Selection Before Testing Tokens

```text
GET /csrf       -> fallback (WebSession repo)
POST /orders    -> fallback (WebSession repo)

GET /spa/csrf   -> SPA chain (Cookie repo)
POST /spa/order -> SPA chain (Cookie repo)

GET /spa-v2/... -> fallback unless SPA matcher includes it
```

`/spa/**` does not necessarily match `/spa` without a trailing slash or paths altered by proxy rewrites. Test URLs at the public entry point with exact matchers; a 403 from hitting the wrong chain can easily be misdiagnosed as an invalid token.

### 15.3. When an API Is Bearer-Only with CSRF Disabled

For an API that **truly** accepts only client-attached Bearer tokens and never cookies or browser auto-sent credentials, you may evaluate exempting **that API chain** from CSRF. This does not disable `WebSessionServerCsrfTokenRepository` or `CookieServerCsrfTokenRepository` on other browser chains.

An essential regression test:

```java
@Test
void browserPostStillNeedsCsrfAfterApiChainWasAdded() {
    // Fixture includes a browser fallback chain and POST /orders.
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();
}
```

If this POST unexpectedly succeeds, check whether the API chain matcher accidentally used `/**`, whether the fallback chain exists, or whether browser CSRF was disabled. Never assume `anyExchange()` on a narrow chain protects URLs outside its `securityMatcher`.

## 16. `@WebFluxTest`, `@SpringBootTest`, and Real HTTP Servers

### 16.1. Slice Tests Must Import the Right Repo and Handler

Spring Boot's `@WebFluxTest` loads only a slice of WebFlux beans; **custom `SecurityWebFilterChain` beans and custom repos/handlers are not automatically included**. When writing CSRF slice tests, `@Import` the proper configs and dependencies, or use `@SpringBootTest` for the full context.

**Spring Boot 3.5 package** example:

```java
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;

@WebFluxTest(TestOrdersController.class)
@Import({WebSessionSecurityConfig.class, TestSliceBeans.class})
class WebSessionCsrfSliceTest {
    // @Autowired ApplicationContext and WebTestClient
    // bound with bindToApplicationContext(context).apply(springSecurity())
    // Write corresponding negative/positive/round-trip tests.
}
```

`TestSliceBeans` is a **project-defined** configuration (not a built-in Spring class) supplying `OrderRecorder` and the test user store. To run a complete fixture without Boot, use `@SpringJUnitConfig` from Sections 6 and 9.

In Spring Boot **4.x**, test annotation imports move with modularization:

```java
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

Check the migration guide and starter dependencies for your version line. Never paste both Boot 3 and Boot 4 imports into one class.

### 16.2. Full-Context `@SpringBootTest` Can Still Be Mocked

```java
@SpringBootTest
class FullContextRepositoryTest {

    @Autowired ApplicationContext context;

    @Test
    void webSessionPolicyIsActive() {
        WebTestClient client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();

        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

`@SpringBootTest` with the default web environment **does not open a TCP server**. Here `WebTestClient` still runs in-memory. Full contexts reflect production wiring better than slices, yet still do not emulate HTTPS ingress or browser cookie engines.

### 16.3. `RANDOM_PORT` and `bindToServer`: Sending Real Tokens Over HTTP

`@SpringBootTest(webEnvironment=RANDOM_PORT)` launches a live HTTP server on a real port. In that mode:

- Use the Boot auto-configured `WebTestClient` for that port or `WebTestClient.bindToServer()`.
- **Do not** use `SecurityMockServerConfigurers.csrf()` to "send a token" over TCP; the helper requires a mock `WebHttpHandlerBuilder`.
- Bootstrap `GET /csrf`, preserve the relevant `Set-Cookie`, and POST the header or form token.
- Authentication must use **real HTTP credentials** (Basic/JWT/form login), not `mockUser()` on the test thread.

Fragment for the `WebSession` repo:

```java
http.post().uri("/orders")
    .headers(headers -> headers.setBasicAuth(
        "alice", "only-for-tests"))
    .cookie("SESSION", sessionIdFromGetCsrf)
    .header(csrfHeaderName, exposedTokenFromGetCsrf)
    .exchange()
    .expectStatus().isOk();
```

For the cookie repo:

```java
http.post().uri("/orders")
    .headers(headers -> headers.setBasicAuth(
        "alice", "only-for-tests"))
    .cookie("XSRF-TOKEN", rawCookieValueFromGetCsrf)
    .header("X-XSRF-TOKEN", tokenValueAcceptedByHandler)
    .exchange()
    .expectStatus().isOk();
```

These variables come from **the bootstrap GET in the same test**; these are request fragments, not standalone test classes. If login uses a session cookie, preserve **both the auth session cookie and the CSRF cookie**. Live `WebTestClient` does not enforce all Chrome cookie policies; browser E2E tests are needed for `SameSite`, `Secure`, and cross-origin checks.

### 16.4. Deploying Behind a Reverse Proxy

`RANDOM_PORT` tests do not automatically catch:

- TLS termination, HSTS, `Forwarded`/`X-Forwarded-Proto`, and scheme redirects.
- APIs mounted at `/backend/**` internally while public URLs use `/api/**` after prefix rewrites.
- CDNs caching `GET /csrf` responses despite `no-store` headers.
- CORS handled at the gateway instead of Spring, or duplicate headers.
- Cookie `Domain`/`Path` rewritten by ingress.
- Distributed session stores and rolling deploys.

Therefore, after testing repositories in mock contexts and local HTTP, run smoke tests against a **public HTTPS origin** in a real browser.

## 17. One 403 Can Come from Several Different Defense Layers

### 17.1. Root-Cause Differentiation Table

| Request / Behavior | Possible Source | Typical Status |
| --- | --- | --- |
| POST valid user, no CSRF token | `CsrfWebFilter` | 403 |
| POST raw cookie with wrong masked header | Repository + request handler | 403 |
| GET `/admin/report` with USER role | Authorization | 403 |
| GET private API missing Bearer | Authentication entry point | 401 |
| POST no user, no CSRF | CSRF **or** authentication (per chain/order) | 403/401 |
| OPTIONS untrusted origin | CORS source / proxy | Often 403 / no CORS headers |
| GET unusual semicolon/encoded slash | HTTP firewall / server parser | Usually 400 |
| GET URL with no handler | Routing | 404 |
| POST method unsupported by handler | Routing, after matching filters | 405 |

Because CSRF often inspects unsafe methods before authorization, a tokenless POST can return 403 even before login. To test the **repository**, hold principal/authentication constant and include a positive control on the same URL. To test **authentication**, use a protected GET unaffected by the CSRF matcher.

### 17.2. Security Headers and HTTP Firewall Still Need Regression Tests

Passing `csrf()` or token round-trip tests does not prove:

- Frontend HTML `Content-Security-Policy` is right, especially when a CDN serves HTML outside Spring.
- `Strict-Transport-Security` reaches browsers over public HTTPS.
- `X-Content-Type-Options: nosniff` remains present on security-chain responses.
- `StrictServerWebExchangeFirewall` (WebFlux 6.4+) blocks dangerous URLs/methods.
- Session cookies carry proper `HttpOnly`/`Secure`/`SameSite` attributes.

A simple header test in an app with explicit CSP configured:

```java
@Test
void publicResponseStillGetsSecurityHeaders() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");

    // Assert Content-Security-Policy only if the app configures it explicitly;
    // Spring Security does not invent a universal CSP for every website.
}
```

Never use a 400 firewall rejection as proof that CSRF works; those are separate layers. Use canonical URLs for CSRF tests and malformed URLs in a dedicated firewall suite.

## 18. Diagnostic Runbook for WebSession and Cookie CSRF Repositories

### Issue A — `GET /csrf` Returns No Token or Fails with 500

**Check:** Is `CsrfWebFilter` active in the selected chain? Did `/csrf` route to the right chain? Does the controller read the `CsrfToken.class.getName()` attribute and **subscribe/consume the `Mono`**? Was the route skipped by `web.ignoring()` (Servlet) or outside all WebFlux security chains?

**Fix:** Bind to a context containing `SecurityWebFilterChain` and `springSecurity()`, use a bootstrap GET endpoint that consumes the token, and keep safe CORS/cache policies. Never return a hard-coded token constant to hide missing security wiring.

### Issue B — WebSession Repository Emits No `SESSION` Cookie

**Check:** Was `WebSession` created and saved? Was the token `Mono` consumed? Does a custom `WebSessionManager` or Spring Session rename the cookie? Did a gateway strip `Set-Cookie`?

**Fix:** Unit-test `saveToken`/`loadToken` with `MockServerWebExchange` and inspect session cookies over real HTTP. Never treat a missing `XSRF-TOKEN` cookie as a bug in the **`WebSession` repo**, since it does not use that cookie by default.

### Issue C — `XSRF-TOKEN` Cookie Present Without CSRF Header

**Expected outcome:** State-changing POST must be rejected. Browser auto-submission of the CSRF cookie is insufficient. If it succeeds, check if CSRF was disabled, the wrong chain matched, or the test client retained `mutateWith(csrf())`.

### Issue D — Cookie and Raw Header Match Visually, Yet Return 403

**Common cause:** `CookieServerCsrfTokenRepository` issued a raw cookie, while the default `XorServerCsrfTokenRequestAttributeHandler` expects a masked token. Test `GET /csrf` with the exposed token to confirm masked flow works, then adopt a security-reviewed raw/hybrid handler if the SPA must send raw headers.

### Issue E — Cookie Token Missing on `/api/**` Routes

**Check:** Does the cookie `Path` cover the route? Is `Domain` host-only vs parent domain? Did a proxy rewrite prefixes or switch host/scheme? Did browser `SameSite`/`Secure` rules block the cookie?

**Fix:** Compare public `Set-Cookie` against Request Cookies in browser DevTools and test over HTTPS staging. Never set `Domain=.example.com` across all subdomains casually.

### Issue F — JS Cannot Read the CSRF Cookie

**Likely causes:** `HttpOnly=true` on the CSRF cookie; frontend and API are on different origins; cookie is host-only on `api.example.com`; or browser blocks third-party access.

**Fix:** When JS genuinely needs same-origin cookie access, use `withHttpOnlyFalse()` **strictly on the CSRF cookie**. Across origins, consider a `GET /csrf` JSON endpoint with a CORS allowlist, a same-origin BFF/proxy, or an architectural adjustment. Never drop `HttpOnly` on the session authentication cookie.

### Issue G — Token S1 Sent with Session S2 Still Accepted

First **identify the repository type** before drawing conclusions:

- **WebSession repo:** Investigate immediately—are the two sessions genuinely distinct? Did a test helper `csrf()` skip verification? Is the repo storing a shared token unintentionally? Does the chain enable CSRF?
- **Cookie repo:** Expected tokens come from the cookie itself, **without `WebSession`'s server-side session binding**. If a client copies both the CSRF cookie and matching header, the CSRF layer may accept the match; authentication and authorization must still protect the resource separately.

If your threat model requires CSRF tokens cryptographically bound to sessions, implement an appropriate signed/session-bound repository rather than assuming the default cookie repository provides that guarantee.

### Issue H — `mutateWith(csrf())` Passes While Raw Cookie/Header Tests Fail

The helper supplies a mock-valid condition; it does not verify browsers send real cookies or headers. Run tests 9.4–9.8, compare raw repository output vs masked handler expectations, and inspect `Set-Cookie`/Request Cookies over public HTTP. Never disable `csrf` just because the helper passes.

### Issue I — Token Changes Between Two GETs, Looking Like a Repository Bug

Because the XOR handler adds randomness, the **exposed masked token** can change on every GET. To verify the repository keeps the expected raw token, write a direct repository unit test or submit both exposed tokens with the same cookie/session. Never assert equality across JSON tokens as a required invariant.

### Issue J — POST Returns 403 After Login/Logout

The token or session may have been cleared or rotated, the new cookie may not have reached the client, or the SPA may still be sending a stale token. Retest authentication and token re-bootstrapping after login/logout using a cookie-jar HTTP client. `mockUser()` does not simulate full authentication success/logout lifecycles.

### Issue K — `@WebFluxTest` Is Green While `@SpringBootTest` Fails

The slice test may be missing custom chains, `ServerCsrfTokenRepository`, `ServerCsrfTokenRequestHandler`, CORS, or authentication beans. Import the right configs or test with full context; never disable CSRF app-wide as a fix.

### Issue L — `WebTestClient.bindToServer()` Rejects `csrf()`

`SecurityMockServerConfigurers.csrf()` configures a **mock handler builder** and cannot transmit tokens over TCP. Against a real HTTP server, bootstrap via GET and send real cookies/headers/forms like a browser. `@WithMockUser` on the test thread will not authenticate network requests either.

### Issue M — Is 401/403 Caused by JWT, Authorization, or CSRF?

Diagnose systematically:

1. Private GET without Bearer/session to verify authentication entry points (typically 401/redirect).
2. Private GET with USER lacking the role to verify authorization (typically 403).
3. Private POST with an authorized principal and no CSRF token to verify `CsrfWebFilter` (typically 403).
4. POST with the same principal and a real valid token as a positive control.

Never infer the root cause solely from an HTTP 403 status.

### Issue N — CORS OPTIONS Returns 401 While Same-Origin GET Succeeds

**Check:** Is the Reactive CORS source processed before authentication, with matching origin/method/headers and a chain matcher covering OPTIONS? Never add `csrf()` to OPTIONS or rely on `permitAll()` alone without `Access-Control-Allow-*` headers.

### Issue O — CSRF Cookie Exists, Yet Browser Omits It Over Public HTTPS

Inspect `Secure`, `SameSite`, `Domain`, `Path`, host, scheme, redirects, proxy trust, and third-party cookie restrictions. Mock `WebTestClient` does not enforce full browser cookie rules; verify with Chrome/Firefox E2E on the public origin.

### Issue P — Production Issues Tokens Yet Fails to Delete Them on Logout

Inspect `saveToken(exchange, null)`, logout handlers, and cookie deletion scope. A deletion cookie whose `Path`/`Domain` differs from the original cookie will fail to clear the browser's cookie. Test with a real cookie jar; never assume logout succeeded solely from a 302 response.

## 19. Regression Matrix Comparing Both Repositories

| ID | Scenario | WebSession Repository | Cookie Repository |
| --- | --- | --- | --- |
| T01 | GET `/csrf` bootstrap | `SESSION` + exposed token | `XSRF-TOKEN` + exposed token |
| T02 | GET not consuming token | Does not require persisting a new token | Does not require emitting XSRF cookie |
| T03 | Authenticated POST, no actual token | 403 | 403 |
| T04 | POST valid token, valid cookie/session | Allowed through | Allowed through |
| T05 | POST wrong actual header | 403 | 403 |
| T06 | POST wrong header name | 403 | 403 |
| T07 | Expected state omitted | No `SESSION` -> cannot load S1 | No `XSRF-TOKEN` -> cannot load raw expected |
| T08 | Token T1 used with `WebSession` S2 | **Must reject** across independent sessions | Does not share `WebSession`-binding semantics |
| T09 | Raw cookie sent to default XOR handler | Not the default repo flow | Typically 403 under XOR fixture |
| T10 | Masked exposed token from GET | Accepted with matching `WebSession` | Accepted with matching raw cookie |
| T11 | Raw cookie header with SPA raw handler | Unneeded if using JSON bootstrap | Accepted when handler is configured |
| T12 | CSRF cookie `HttpOnly` | N/A (token lives server-side) | False if JS must read, True otherwise |
| T13 | Cookie `Secure/SameSite/Path` | Session cookie manager / HTTP layer | Cookie repo / customizer / HTTP layer |
| T14 | Login/logout token lifecycle | Depends on session + strategies | Depends on cookie + strategies; not inherently session-bound |
| T15 | CORS preflight OPTIONS | Per CORS source | Per CORS source |
| T16 | Invalid raw JWT | Authentication, not repo | Authentication, not repo |
| T17 | Public HTTPS CSP/HSTS | Tested separately | Tested separately |
| T18 | Firewall rejects malformed URL | Tested separately | Tested separately |
| T19 | Multi-chain `/spa/**` and fallback | Correct chain selected | Correct chain selected |
| T20 | Requests across replicas/pods | Shared `WebSession`/token store needed | CSRF cookie travels with client, yet auth session still needs consistent store |

### 19.1. Mandatory Minimum Test Suite

For **every repository used by your project**, include at least:

1. Bootstrap test issuing tokens per contract.
2. POST without token returns 403 and handler does not run.
3. POST with invalid token returns 403.
4. POST with valid token and matching cookie/session succeeds.
5. Omitting expected cookie/session state causes old actual token to fail.
6. Post-login/logout lifecycle tests whenever browser authentication is used.

For **cookie SPAs**, add raw-vs-XOR tests, cookie flags, same-origin/cross-origin browser checks, and CORS headers. For **`WebSession`**, add S1/T1 vs S2/T2 and session-store/replica tests.

### 19.2. Tests You Should Not Mix Together

Never combine:

- Invalid token POST + malformed semicolon URL (firewall may reject before CSRF).
- Invalid token POST + unauthorized user (authorization also returns 403).
- OPTIONS preflight + `csrf()` (OPTIONS does not require CSRF under default matchers).
- `mockJwt()` + invalid JWT signature assertions (mocks bypass real decoders).
- In-memory cookie flags + claims Chrome sends the cookie (browser policies are not simulated).
- Cookie-repo token T1/S2 + expecting `WebSession`-binding guarantees absent from its contract.

The easiest tests to diagnose vary **one factor** at a time with a matching positive control.

## 20. Practice Exercises

### Exercise 1 — Identifying the Active Repository

Create a WebFlux app with a CSRF-enabled `SecurityWebFilterChain` and a `GET /csrf` endpoint. In the first config, omit `csrfTokenRepository`; run bootstrap and determine where the expected token is stored. Build a comparison table contrasting `SESSION` with `XSRF-TOKEN`. Explain why an arbitrary GET that does not consume the token may emit no cookie.

### Exercise 2 — WebSession Repository: Session-Bound Tokens

With `WebSessionServerCsrfTokenRepository`, bootstrap two sessions S1/T1 and S2/T2. Write POST tests: S1/T1 allowed, S1/T2 rejected, S2/T1 rejected, S2/T2 allowed—without calling `mutateWith(csrf())`. Assert the controller creates no orders on rejected requests.

### Exercise 3 — Cookie Repository: Cookie Alone Is Not Enough

Enable `CookieServerCsrfTokenRepository.withHttpOnlyFalse()`. Call `GET /csrf` and extract `XSRF-TOKEN`. Send a POST with only the cookie and no header expecting 403. Then send a POST with the same raw cookie plus the valid exposed masked header expecting success. Explain why auto-sent cookies do not prevent CSRF on their own.

### Exercise 4 — Raw vs XOR-Masked

Keep the default XOR handler and send a POST with `X-XSRF-TOKEN` set to the raw cookie value. Observe 403 in the fixture. Add `SpaRawHeaderCsrfRequestHandler` from Section 10, re-run, and add a negative test for an invalid raw header. Why should you avoid disabling BREACH masking across all responses just so an SPA can send raw tokens?

### Exercise 5 — Testing `generateToken/saveToken/loadToken` Directly

Write two JUnit tests with `MockServerWebExchange` and `StepVerifier`: one saving/loading in the `WebSession` repo within an exchange, and one emitting `Set-Cookie` in the cookie repo and loading it from a cookie in a second exchange. Document the limitation: these tests verify only **raw repository persistence**, not `CsrfWebFilter` or request handlers.

### Exercise 6 — Cookie Flags and HTML Origins

Configure the CSRF cookie with `HttpOnly=false`, `Secure=true`, `SameSite=Lax`, and `Path=/`. Write in-memory metadata assertions, then use HTTPS staging in a browser to check whether the cookie is sent on public paths. Contrast this with the session authentication cookie (which must stay `HttpOnly=true`).

### Exercise 7 — CORS and Cross-Origin Cookies

An SPA runs at `https://app.example.com` and the API at `https://api.example.com`. Use the cookie repository issuing a host-only cookie for the API. Explain why the SPA's JS cannot read that cookie via `document.cookie` even with valid CORS. Propose either a JSON token bootstrap with a CORS allowlist or a same-origin BFF, then test OPTIONS preflight and real POSTs.

### Exercise 8 — Login/Logout and Both Repositories

With real form/session login, script token bootstrap, login, re-bootstrap, logout, and old-token replay. Compare:

- `WebSession` repo: expected token bound to session store.
- Cookie repo: expected token read from CSRF cookie; do not assume session binding.

Define post-logout success criteria: stale requests produce no side effects and session authentication is invalidated.

### Exercise 9 — Multiple Security Chains

Create a `/spa/**` chain using cookie repo + raw-header handler and a fallback chain using `WebSession` repo. Fetch a token from `GET /csrf` (fallback) and try using it on `POST /spa/orders`; expect failure due to different repositories/chains. Then bootstrap from `GET /spa/csrf` and verify POST succeeds.

### Exercise 10 — Rolling Deploys and Session Stores

Two pods share Redis/Spring Session. Log in and fetch a token from pod A, send a protected request to pod B, then reverse. Perform a canary upgrade of Spring Boot/Security, testing session serialization compatibility, logout, and rollback. Does a cookie repo solve all shared-session concerns? Explain why authentication sessions still need shared storage and synchronization.

### Exercise 11 — Distinguishing Errors with the Same Status

Build three separate 403 tests:

- USER calling `GET /admin/report` missing `ROLE_ADMIN`.
- USER calling `POST /orders` missing CSRF.
- CORS preflight from an untrusted origin.

Explain how to rule out each cause using positive controls, HTTP methods, origin headers, and selected chains. Never treat every 403 as a token repository failure.

### Exercise 12 — E2E Through HTTPS/Reverse Proxy

Run authorized staging tests. Record public URLs, cookies (without sensitive values), `Set-Cookie` flags, `Origin`/`Access-Control-Allow-*`, CSP, and HSTS, then test POSTs with missing, invalid, and valid tokens. Compare against mock `WebTestClient` results to catch proxy rewrites, cookie `Path` issues, or TLS termination discrepancies.

## 21. Review Checklist When Choosing or Changing a CSRF Repository

- [ ] Identified the use case (browser session, SSR/form login, SPA cookie, or Bearer-only API) based on a threat model.
- [ ] Using **Reactive `ServerCsrfTokenRepository`**, never Servlet `CsrfTokenRepository`.
- [ ] Confirmed resolved versions of Spring Security, Spring Framework, Boot, and `spring-security-test` without mixing BOMs.
- [ ] The right `SecurityWebFilterChain` is selected for both the bootstrap endpoint and unsafe POSTs.
- [ ] CSRF remains enabled on browser chains; if a separate API chain exempts CSRF, it has a narrow matcher and clear fallback.
- [ ] Only **one** deliberate repo/handler configuration applies per chain without conflicting beans or matchers.
- [ ] `GET /csrf` or the view actually consumes `Mono<CsrfToken>`, sets `Cache-Control: no-store`, and never logs tokens.
- [ ] Positive `csrf()` tests are never treated as proof that the repository persists and matches actual tokens.
- [ ] `WebSession` repo: `SESSION` cookie preserved across bootstrap/POST; T1/S1 succeeds and T1/S2 fails.
- [ ] Cookie repo: `Set-Cookie: XSRF-TOKEN` verified, and POST missing cookie or header is rejected.
- [ ] Cookie repo: raw cookie + masked exposed header tested with the default XOR handler.
- [ ] If the SPA sends raw `X-XSRF-TOKEN`, a reviewed compatible request handler and negative/positive tests exist.
- [ ] XOR/BREACH masking is not disabled solely to fix a 403 raw-header test; trade-offs are understood.
- [ ] Repo unit tests cover generate/save/load and deletion alongside integration tests with real `CsrfWebFilter`.
- [ ] `HttpOnly=false` is applied strictly to the CSRF cookie when JS must read it; authentication cookies stay protected.
- [ ] Cookie `Secure`/`SameSite`/`Path`/`Domain` match the public origin and are verified over real browser/HTTPS.
- [ ] Host-only cookies on an API origin are not assumed readable by JS on a different SPA origin.
- [ ] CORS OPTIONS preflight is tested independently without using `csrf()` to bypass it and without granting allow-origin to untrusted origins.
- [ ] HTML `Content-Security-Policy`, HTTPS HSTS, nosniff, and firewall have independent regression tests.
- [ ] Login/logout and token/session lifecycles are tested with real authentication, not just `mockUser()`.
- [ ] Cookie repositories are not mistakenly assumed to provide `WebSession`'s cryptographic session binding.
- [ ] Missing/invalid token POST tests assert **no side effects** occur in services or repositories.
- [ ] `@WebFluxTest` imports custom security configs and test repos/handlers; full-context tests exist where appropriate.
- [ ] Live HTTP server tests use real HTTP tokens, cookies, and credentials rather than mock `csrf()` or `@WithMockUser` over TCP.
- [ ] Multi-node/rolling deployments are verified for shared session stores, cookie scope, and serialization compatibility.
- [ ] Real CSRF tokens, session IDs, JWTs, and passwords are never printed to CI logs, traces, or documentation.

## 22. Official References and Javadoc

1. [Spring Security — Cross-Site Request Forgery for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — default `WebSession` repo, cookie repo, request handlers, BREACH, and header/form tokens.
2. [Spring Security 7.0 — Reactive CSRF (pinned)](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/csrf.html) — comparing 6/7 lines, `withHttpOnlyFalse()` cookie examples, and XOR handlers.
3. [Spring Security API — ServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html) — `generateToken`, `saveToken`, `loadToken`, and `saveToken(null)` contracts.
4. [Spring Security API — WebSessionServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html) — `WebSession` attribute, header/parameter customization.
5. [Spring Security API — CookieServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html) — `XSRF-TOKEN`, `X-XSRF-TOKEN`, `withHttpOnlyFalse()`, `setCookieCustomizer` (6.1+).
6. [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html) — synchronizer token, default matcher, and exchange attribute.
7. [Spring Security API — ServerCsrfTokenRequestHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html) — `handle` and `resolveCsrfTokenValue`.
8. [Spring Security API — XorServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html) — masking and raw token resolution.
9. [Spring Security API — ServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html) — unmasked handler and form/header parsing.
10. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) and [Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `springSecurity()`, `csrf()` mutator, and mock test limits.
11. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — preflight, origins, and credentials.
12. [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html), [Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — other HTTP protection layers.
13. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`/`ServerHttpSecurity`, multi-chain matchers.
14. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — application context mock client, server binding, and assertions.
15. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`, `@SpringBootTest`, and version-specific test setups.
16. [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site-Request-Forgery_Prevention_Cheat_Sheet.html) — synchronizer tokens, double-submit cookies, signed/session-bound tokens, SameSite, and defense in depth.

**Self-assessment questions:** How does a repository storing expected tokens differ from a request handler resolving actual tokens? Why is a positive `csrf()` test insufficient to evaluate a repository? How does the `WebSession` repository bind tokens to sessions, and does the cookie repository share that property? In a cookie SPA, why might raw `XSRF-TOKEN` be rejected by the default XOR handler? How do you test that a cookie is issued yet a missing header still gets 403? When is `HttpOnly=false` an intentional choice, and how does it differ from exposing the authentication cookie? If mock-context tests pass while a cross-origin SPA still gets 403, in what order do you verify cookie scope, CORS, SameSite, and HTTPS? Finally, when should a repository change block release for a threat-model review?
