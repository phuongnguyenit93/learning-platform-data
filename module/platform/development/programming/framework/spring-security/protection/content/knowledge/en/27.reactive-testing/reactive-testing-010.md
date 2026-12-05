# Comparing Mock Filters Against a Live HTTP Server

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Goal:** Compare request execution through **WebFlux WebFilters / Spring Security** in mock `WebTestClient` against a **real HTTP server**. Verify CSRF, CORS preflight, HTTP firewall, security headers, session cookies, authentication, redirects, and reverse proxy boundaries without mistaking "green mock tests" for "public browser protection."  
> **Version context:** Spring Framework 6.2/7.x, Spring Security 6.5/7.x, Spring Boot 3.5/4.x, Java 17+, JUnit Jupiter. Examples use **Spring Boot 3.5 imports** for test annotations; Boot 4 provides updated packages. Align dependencies via the BOM.

## 1. Scenario: Mock Returns 200 Yet Real Browsers Get 401/403

A team writes the following test:

```java
client.mutateWith(mockUser("alice"))
    .mutateWith(csrf())
    .post().uri("/secure/orders")
    .exchange()
    .expectStatus().isCreated();
```

The test passes and the controller creates an order. Yet in production, the SPA's `POST /secure/orders` gets 403, or real login returns 401. Those outcomes **do not necessarily contradict each other**:

- `mockUser("alice")` injects a **simulated** authentication onto the mock exchange without sending a Basic password, form cookie, or JWT signature over the network.
- `csrf()` from `spring-security-test` marks the mock request as satisfying CSRF—it **does not** prove the browser bootstrapped a token, stored the `SESSION` cookie, and sent a real token.
- `WebTestClient.bindToApplicationContext` wires the WebFlux handler chain over mock request/response objects without **opening a TCP socket**. It skips HTTP parsers, TLS termination, ingress rewrites, browser cookie restrictions, and network timeouts.
- Under `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the client calls a live HTTP server with **real** credentials, cookies, and headers. Failures there expose the exact integration boundary missing test coverage.

**Key takeaway:** mock tests answer "How do Security WebFilters and handlers react to a pre-built `ServerWebExchange`?", while live tests answer "Does a real HTTP request traveling through sockets and server adapters into filters yield the right outcome?". HTTPS browsers behind CDNs/proxies form the third verification tier.

### 1.1. Learning Outcomes

After completing this lesson, you will be able to:

1. Explain `WebTestClient.bindToController`, `bindToApplicationContext`, `bindToServer`, `@WebFluxTest`, and `@SpringBootTest(MOCK/RANDOM_PORT)` and when to choose each.
2. Build one shared fixture containing a global `WebFilter`, `SecurityWebFilterChain`, controller, and side-effect counter, then run **mock** and **live HTTP** suites against the same policy.
3. Write positive/negative tests for authentication, authorization, CSRF, CORS preflights, and response headers, understanding why mock mutators never replace real credentials.
4. Bootstrap `Mono<CsrfToken>`/`WebSession` and send real cookies and tokens over HTTP without `csrf()` bypasses.
5. Distinguish HTTP firewall rejections, URL normalization, HTTP method/parser rejections, and proxy blocks from business controller outcomes.
6. Test HTTP 3xx `Location`/headers and HTTPS/HSTS without confusing mock HTTPS schemes with real TLS handshakes.
7. Separate invariants that should match across tiers from transport-specific details you **must not** assert equal (ports, session IDs, `Date`, timing).
8. Organize test isolation, a layered CI matrix, and a diagnostic runbook for mock vs live discrepancies.

## 2. How Far Apart Are the Two Request Paths?

### 2.1. Mock `bindToApplicationContext`

```text
JUnit
  |
  v
WebTestClient.bindToApplicationContext(context)
  |
  v
MockServerHttpRequest / MockServerHttpResponse
  |
  v
WebHttpHandlerBuilder / HttpWebHandlerAdapter
  |
  +--> Global WebFilter(s)
  |      +--> Spring Security WebFilterChainProxy
  |              +--> ServerWebExchangeFirewall
  |              +--> SecurityWebFilterChain
  |                       +--> CSRF / authentication / authorization
  |                       +--> security response headers
  +--> DispatcherHandler / annotated controller
  |
  v
WebTestClient response assertions

No HTTP listener / TCP connection / TLS handshake / edge proxy.
```

`bindToApplicationContext` pulls Spring WebFlux config, `WebFilter` beans, and controllers from the **same `ApplicationContext`**. Applying `springSecurity()` per Spring Security Test docs activates mock security configurers like `mockUser()` and `csrf()`.

Even so, **a test context does not automatically match production** if:

- A `@WebFluxTest` slice omits custom `SecurityWebFilterChain`, CORS, or global filters.
- A test profile loads different rules from production.
- You manually used `bindToController(new Controller(...))` without Security WebFilters.
- A `@MockitoBean` replaced the real user store, CSRF repository, or JWT decoder with a mock.

### 2.2. Live HTTP Server with `RANDOM_PORT`

```text
WebTestClient.bindToServer / @AutoConfigureWebTestClient
  |
  v
HTTP client connector (TCP, HTTP headers, body, connection)
  |
  v
localhost:<random-port> (Reactor Netty by default in Boot WebFlux)
  |
  v
HTTP parser / server adapter -> ServerHttpRequest
  |
  v
HttpWebHandlerAdapter -> Global WebFilters
  |
  +--> CorsWebFilter (if ordered ahead of Security)
  +--> WebFilterChainProxy / reactive firewall / SecurityWebFilterChain
  +--> DispatcherHandler / controller
  |
  v
HTTP response bytes over socket -> client assertions
```

`RANDOM_PORT` runs a **real HTTP server**, typically plaintext HTTP locally unless TLS is configured. It still bypasses **production CDNs, WAFs, and ingress**, and does not prove browsers enforce `SameSite`, CSP, or HSTS.

### 2.3. Third Tier: Browser HTTPS Over a Public Entry Point

```text
Browser (Fetch/SOP/CORS/SameSite/CSP/HSTS)
   |
   +--> HTTPS/TLS to CDN/WAF
              |
              +--> optional HTTP -> HTTPS redirect
              +--> optional CORS preflight handling
              +--> path/host/header rewriting
              |
              v
          Gateway/Ingress
              |
              v
          WebFlux app HTTP or HTTPS
```

When saying "real HTTP server," specify **how real**: local `RANDOM_PORT`, direct staging app, or public hostname behind the edge. Each tier answers different questions about HTML CSP, HSTS, and cookie flags.

## 3. Comparison of Test Setups

| Test Type | Full Spring WebFilters? | Server Socket? | Mock Principal/CSRF Mutators? | Purpose |
| --- | --- | --- | --- | --- |
| `bindToController` | No global app filters by default | No | Only with matching Security setup | Controller and route/body mapping units |
| `bindToRouterFunction` | No full app context by default | No | Depends on setup | Isolated functional endpoints |
| `bindToApplicationContext` + `springSecurity()` | **Yes**, for WebFlux/Security beans in context | No | **Yes** | Fast filter and Security integration |
| `@WebFluxTest` | **Slice**, depends on imported beans | No by default | Yes when wired properly | Web-layer isolation |
| `@SpringBootTest(MOCK)` + WebTestClient | Full test context (per profile) | No | Yes with mock binding/setup | Full wiring with mock requests |
| `@SpringBootTest(RANDOM_PORT)` | Full test context (per profile) | **Yes** | **Do not use** mock mutators over TCP | Real HTTP adapter, auth, cookies, filters |
| `WebTestClient.bindToServer()` | Client loads no context; hits running server | **Yes** | No | Testing any live server endpoint |
| Browser E2E HTTPS | Matches public topology | Yes + TLS + browser engine | No | End-user CORS/CSP/cookies/HSTS |

> **Understand "full WebFilters" accurately:** `bindToApplicationContext` executes **whatever filter beans exist in the loaded context**—it does not guarantee the context contains every production custom bean. `bindToController` does not represent the production security filter chain unless explicitly wired.

## 4. What Should Match vs Differ Between Mock and Live

| Property | Should Match Under Same Security Config | Can Legitimately Differ |
| --- | --- | --- |
| Protected path requires auth | Yes | Entry point/status differs if profile/chain differs — **investigate** |
| Tokenless POST rejected | Yes | Response body/timing/headers from server adapter |
| CORS origin/method/header allowlist | Yes | Edge/proxy may add, alter, or intercept preflights |
| `X-Content-Type-Options`, configured CSP | Yes on responses from same chain | Parser/edge responses bypass Spring writers |
| HSTS on HTTPS | Yes when request is marked secure | Local HTTP **must not** emit HSTS |
| Side-effect counter on rejected call | Zero | Fire-and-forget timing races indicate a real bug |
| Session cookie & CSRF token **values** | Semantics only | Random IDs/tokens; never compare byte-for-byte |
| `Date`, `Server`, `Connection`, `Transfer-Encoding` | No need to match | Owned/altered by server adapter or gateway |
| Redirect `Location` | Target/method contract | Absolute vs relative, port/proxy per config |
| Raw encoded URLs, malformed headers | Not guaranteed identical | HTTP client/server parsers and proxies may reject earlier |
| Latency, backpressure, connection pools | No | Only live HTTP reveals network/transport behavior |

**Never force raw HTTP responses across tiers to be byte-identical.** Compare **policy invariants** while documenting transport and response-owner differences.

## 5. Dependencies and Confirming WebFlux Rather Than MVC

### 5.1. Gradle with Spring Boot BOM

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

With Maven, include `spring-boot-starter-webflux` and `spring-boot-starter-security` at runtime, plus `spring-boot-starter-test` and `spring-security-test` in test scope. Never pin Spring Security 7 onto an incompatible Boot/Framework release line.

### 5.2. Stack-Specific Class Names

| Servlet MVC | Reactive WebFlux |
| --- | --- |
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `OncePerRequestFilter` | `WebFilter` |
| `HttpServletRequest` / `HttpServletResponse` | `ServerWebExchange`, `ServerHttpRequest` |
| `MockMvc` | `WebTestClient` |
| `SecurityMockMvcRequestPostProcessors.csrf()` | `SecurityMockServerConfigurers.csrf()` |
| `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` (Security 6.4+) |
| `org.springframework.web.filter.CorsFilter` | `org.springframework.web.cors.reactive.CorsWebFilter` |

If a project accidentally includes both `spring-boot-starter-web` and `spring-boot-starter-webflux`, Spring Boot typically chooses MVC unless `spring.main.web-application-type=reactive` is set. Verify the active application type and server; **never** assume a WebFlux `WebFilter` runs in an MVC app.

### 5.3. Spring Boot Test Annotation Versions

```java
// Spring Boot 3.5:
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;

// Spring Boot 4:
// import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

The examples below use **Boot 3.5 packages**. Boot 4 splits test starter modules by stack with the updated import above; never mix both imports in one class. `@SpringBootTest` stays in `org.springframework.boot.test.context.SpringBootTest` in both lines.

### 5.4. No Build Execution at Authoring Time

This is an instructional Knowledge article. Learners can run:

```bash
./gradlew test --tests '*MockTransportSecurityTest'
./gradlew test --tests '*LiveTransportSecurityTest'
./mvnw test
```

Code snippets here are provided as patterns for study and have not been executed against a live repository during authoring.

## 6. Shared Fixture: One Application for Both Mock and HTTP Server

We build a compact application containing:

```text
SideBySideDemoApplication (Spring Boot WebFlux)
 |
 +-- CorsWebFilter (global, earliest order)
 |     +-- allowed Origin: https://spa.example.test
 |     +-- /secure/**, /csrf
 |
 +-- DiagnosticWebFilter (security-test profile only)
 |     +-- X-Demo-Filter: visited
 |
 +-- SecurityWebFilterChain
 |     +-- /public/**, /csrf permitAll
 |     +-- /secure/** authenticated
 |     +-- CSRF enabled (WebSession repository)
 |     +-- HTTP Basic for real credential tests
 |     +-- Explicit CSP + default security headers
 |
 +-- DemoController
       +-- GET /public/ping
       +-- GET /public/redirect
       +-- GET /csrf (consumes Mono<CsrfToken>)
       +-- GET /secure/whoami
       +-- POST /secure/orders (side-effect counter)
```

**Crucial rule:** never use one Security config for mock tests and another for live tests. Both must load the **same application classes, profile, and policies**, or comparisons become meaningless.

### 6.1. Spring Boot Entry Point

```java
package com.example.transport;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SideBySideDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(SideBySideDemoApplication.class, args);
    }
}
```

Place configs, filters, and controllers under `com.example.transport` (or subpackages) for component scanning.

### 6.2. Ledger Counting Side Effects to Detect Blocked Requests Mutating State

```java
package com.example.transport;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class OrderLedger {
    private final AtomicInteger created = new AtomicInteger();

    public int count() {
        return created.get();
    }

    public void record() {
        created.incrementAndGet();
    }

    public void resetForTests() {
        created.set(0);
    }
}
```

`OrderLedger` is a **test-fixture singleton**. Tests reset it in `@BeforeEach` and **must not run in parallel** while sharing the instance. In production suites, inspect isolated repository/database rows or outbox events; `AtomicInteger` is not persistent storage.

### 6.3. Global `WebFilter` with a Clear Diagnostic Marker

```java
package com.example.transport;

import org.springframework.context.annotation.Profile;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
@Profile("security-test")
@Order(Ordered.HIGHEST_PRECEDENCE + 10)
public class DiagnosticWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(ServerWebExchange exchange,
                             WebFilterChain chain) {
        exchange.getResponse().getHeaders()
            .set("X-Demo-Filter", "visited");
        return chain.filter(exchange);
    }
}
```

**This is a test-only diagnostic filter**, not a production security header. The `X-Demo-Filter` marker shows **the request traversed this global filter**, not that all Security WebFilters or authorization ran. Because it runs before Spring Security, even Security-generated 401/403 responses carry the marker.

If a parser or gateway rejects a request **before** WebFlux, the marker is absent. Still, **absence of the marker does not prove parser failure**: an earlier CORS preflight filter may have short-circuited the request.

### 6.4. Global CORS Filter Ordered Ahead of Marker and Security

```java
package com.example.transport;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class BrowserCorsConfig {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    CorsWebFilter corsWebFilter() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(
            List.of("https://spa.example.test"));
        policy.setAllowedMethods(
            List.of("GET", "POST", "OPTIONS"));
        policy.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "Authorization"));
        policy.setAllowCredentials(true);
        policy.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/secure/**", policy);
        source.registerCorsConfiguration("/csrf", policy);
        return new CorsWebFilter(source);
    }
}
```

Use the WebFlux package `org.springframework.web.cors.reactive.CorsWebFilter`, **not** Servlet `org.springframework.web.filter.CorsFilter`. Explicitly allowlist origins, methods, and headers, and never combine `allowCredentials(true)` with `allowedOrigins("*")`.

`Authorization` is allowlisted so an SPA **can ask permission to send** HTTP Basic or Bearer headers when a real flow needs them; permitting a header name in CORS **does not** validate or authorize credentials. The preflight tests below request only `content-type,x-csrf-token` to focus on CSRF, while an additional test covers `Access-Control-Request-Headers: authorization,content-type,x-csrf-token`.

With this setup:

- OPTIONS preflights to `/secure/orders` from `https://spa.example.test` are handled by **`CorsWebFilter`** ahead of Security without Basic auth or cookies.
- Actual GET/POST requests with a valid Origin pass CORS, then hit `DiagnosticWebFilter` and Spring Security.
- Short-circuited CORS preflights **never hit the marker filter**; that is by design, not a broken Security setup.
- `/public/ping` has no CORS mapping: same-origin GETs work normally, while cross-origin JS cannot read its response.

### 6.5. Spring Security Chain: Keeping CSRF with Test-Only HTTP Basic

```java
package com.example.transport;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class DemoSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/csrf").permitAll()
                .pathMatchers("/secure/**").authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .csrf(Customizer.withDefaults())
            // Global CorsWebFilter already owns CORS.
            .cors(cors -> cors.disable())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; "
                    + "object-src 'none'; "
                    + "frame-ancestors 'none'"
                ))
            )
            .build();
    }

    @Bean
    @Profile("security-test")
    MapReactiveUserDetailsService testUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}test-password")
                .roles("USER").build(),
            User.withUsername("bob")
                .password("{noop}test-password")
                .roles("USER").build()
        );
    }
}
```

`{noop}` is strictly for the test profile. Never ship plaintext or noop password encoders to production; configure real authentication (hashed passwords, OIDC, JWT). Disabling `formLogin` ensures anonymous requests to protected routes in this example return 401 HTTP Basic rather than redirecting to a login page.

**Why is `.cors(cors -> cors.disable())` appropriate here?** Because we registered a global `CorsWebFilter` running **ahead** of Spring Security and want to avoid two CORS processors emitting duplicate `Access-Control-Allow-Origin` headers. In an app **without a global filter**, disabling Security CORS breaks cross-origin SPAs. Alternatively, **omit the global filter** and configure `ServerHttpSecurity.cors(...)` with a Reactive `CorsConfigurationSource`—always keep **one** consistent tested strategy.

### 6.6. Controller for Comparing Every Outcome

```java
package com.example.transport;

import java.net.URI;
import java.security.Principal;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class DemoController {

    public record CreateOrder(String sku) {}
    public record OrderReceipt(String owner, String sku) {}
    public record CsrfPayload(String headerName, String token) {}

    private final OrderLedger ledger;

    public DemoController(OrderLedger ledger) {
        this.ledger = ledger;
    }

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/public/redirect")
    public Mono<ResponseEntity<Void>> redirect() {
        return Mono.just(ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/public/ping"))
            .build());
    }

    @GetMapping("/secure/whoami")
    public Mono<String> whoami(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }

    @PostMapping("/secure/orders")
    public Mono<ResponseEntity<OrderReceipt>> createOrder(
            Mono<Principal> principal,
            @RequestBody Mono<CreateOrder> body) {
        return Mono.zip(principal, body).map(tuple -> {
            ledger.record();
            return ResponseEntity.status(HttpStatus.CREATED)
                .body(new OrderReceipt(
                    tuple.getT1().getName(),
                    tuple.getT2().sku()));
        });
    }

    @GetMapping("/csrf")
    public Mono<ResponseEntity<CsrfPayload>> csrf(
            ServerWebExchange exchange) {
        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());
        if (token == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter was not applied"));
        }
        return token.map(t -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                t.getHeaderName(), t.getToken())));
    }
}
```

`GET /csrf` **consumes `Mono<CsrfToken>`** when producing the response, triggering the `WebSession` repository to generate/save the expected token and emit a session cookie. Grabbing the attribute `Mono` without subscribing is a different test and does not bootstrap CSRF.

In Spring Security WebFlux 6.x/7.x, the exposed token may use XOR masking against BREACH, so **never replace it with a raw token**. Clients submit the exact `CsrfPayload.token()` alongside the session cookie; the mock `csrf()` helper serves separate mock tests.

### 6.7. Fixture Deployment Rules

- Place all classes under the same root package so `@SpringBootApplication` scans them.
- Activate the `security-test` profile **for both mock and live test classes** so the same test user store and marker filter load.
- Do not run tests calling `OrderLedger.resetForTests()` in parallel on the same cached context.
- Never log passwords, session IDs, CSRF tokens, or `Authorization` headers in controllers.
- `GET /csrf` must set `no-store` so CDNs never cache personalized tokens.
- Never include the `X-Demo-Filter` marker or test user store in production profiles.

## 7. Tier A: Mock HTTP via `bindToApplicationContext`

The mock tier **verifies WebFilter, Security, and controller behavior** without testing passwords or session cookies over TCP.

### 7.1. Wiring the Full Application Context, Not Just the Controller

```java
package com.example.transport;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringBootTest(
    classes = SideBySideDemoApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@ActiveProfiles("security-test")
class MockTransportSecurityTest {

    @Autowired ApplicationContext context;
    @Autowired OrderLedger ledger;

    WebTestClient mock;

    @BeforeEach
    void setup() {
        // Assumes tests sharing the ledger singleton run sequentially.
        ledger.resetForTests();
        mock = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .baseUrl("http://localhost")
            .build();
    }

    // The @Test methods in Sections 7–9 belong inside this class.
}
```

`@SpringBootTest(MOCK)` **opens no socket**. `bindToApplicationContext` attaches to the Spring WebFlux `ApplicationContext`, and `apply(springSecurity())` enables `mockUser()` and `csrf()`. Because this class uses the exact same application class and profile as Section 10's live class, comparisons stay valid.

If `@SpringBootTest` misidentifies the web type because MVC is also on the classpath, fix dependencies or set `spring.main.web-application-type=reactive` matching your app. Never force that property and pretend production uses Reactive if the live app actually runs MVC.

### 7.2. Testing the Global WebFilter Marker on a Public GET

```java
@Test
void mockPublicGetPassesDiagnosticWebFilter() {
    mock.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff")
        .expectBody(String.class).isEqualTo("pong");
}
```

This proves **both the marker filter and Security header writer ran** in the mock application context. It does **not** prove a server socket is listening—the live tier handles that.

### 7.3. Anonymous Requests Must Not Reach Protected Handlers

```java
@Test
void mockAnonymousGetIsDeniedBySecurity() {
    mock.get().uri("/secure/whoami")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited");
}
```

Because the fixture enables HTTP Basic and disables form login, anonymous protected calls return 401. In a form-login app, anonymous callers may get a 302 to `/login`; match assertions to your **selected chain's entry point** rather than hard-coding 401 for every app.

### 7.4. `mockUser()` Tests Authorization Without Invoking Password Providers

```java
@Test
void mockUserCanReachHandlerWithoutHttpCredentials() {
    mock.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/secure/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    // Anonymous baseline is NOT mutated by Alice's request.
    mock.get().uri("/secure/whoami")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

Pairing both assertions catches accidentally storing a `mockUser`-mutated client in the `mock` field and leaking Alice's principal to subsequent anonymous tests.

### 7.5. Mock POST Without CSRF Must Be Blocked with Zero Side Effects

```java
@Test
void mockPostWithUserButWithoutCsrfIsForbidden() {
    mock.mutateWith(mockUser("alice"))
        .post().uri("/secure/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("BOOK-01"))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, ledger.count());
}
```

If this returns 201, check whether `SecurityWebFilterChain` enabled CSRF, whether the request hit the right chain, and whether `WebTestClient` had `csrf()` configured globally on the baseline client.

### 7.6. Mock POST with `csrf()` Is Only a Positive Control

```java
@Test
void mockPostCanPassWhenCsrfConditionIsSimulated() {
    mock.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/secure/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("BOOK-02"))
        .exchange()
        .expectStatus().isCreated()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited")
        .expectBody(DemoController.OrderReceipt.class)
        .value(body -> {
            assertEquals("alice", body.owner());
            assertEquals("BOOK-02", body.sku());
        });

    assertEquals(1, ledger.count());
}
```

This proves Security and the handler work **when the test harness simulates valid CSRF**. It **does not** test `GET /csrf`, `WebSession` repositories, HSTS/cookie flags, Basic passwords, or browser `fetch`.

### 7.7. Checking Headers and Redirects on Mock Responses

```java
@Test
void mockRedirectHasSafeLocationAndSecurityHeaders() {
    mock.get().uri("/public/redirect")
        .exchange()
        .expectStatus().isEqualTo(
            org.springframework.http.HttpStatus.SEE_OTHER)
        .expectHeader().valueEquals(
            "Location", "/public/ping")
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}

@Test
void mockCspMatchesConfiguredPolicy() {
    mock.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().value(
            "Content-Security-Policy",
            value -> assertTrue(
                value.contains("frame-ancestors 'none'")));
}
```

`Content-Security-Policy` here is **explicitly configured**, not a complete policy added automatically by Spring Security. In production, if HTML is served by a CDN, CSP on JSON APIs **does not** protect CDN HTML—test the real response owner.

## 8. Mock CORS Preflight: Does the Pre-Security Filter Truly Short-Circuit?

### 8.1. Well-Formed Preflight Without Credentials

Per Spring WebFlux `CorsUtils.isPreFlightRequest`, a preflight has method OPTIONS, `Origin`, and `Access-Control-Request-Method`. `Access-Control-Request-Headers` is sent only when the actual request includes headers needing approval and is **not required to recognize a preflight**.

```java
@Test
void mockAllowedPreflightSkipsSecurityAndDiagnosticFilter() {
    mock.options().uri("/secure/orders")
        .header("Origin", "https://spa.example.test")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://spa.example.test")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true")
        .expectHeader()
            .doesNotExist("X-Demo-Filter");

    assertEquals(0, ledger.count());
}
```

**Because `CorsWebFilter` sits ahead of `DiagnosticWebFilter`**, preflights terminate at the CORS filter with no marker header. That indicates **correct ordering**, not a "bypassed Security test." Browsers also omit cookies, sessions, and CSRF tokens on preflights.

### 8.2. Untrusted Origin Rejected Before Handler

```java
@Test
void mockUntrustedOriginPreflightIsRejected() {
    mock.options().uri("/secure/orders")
        .header("Origin", "https://attacker.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader()
            .doesNotExist("Access-Control-Allow-Origin");
    assertEquals(0, ledger.count());
}
```

When a policy matches the path yet denies the origin, `DefaultCorsProcessor` typically returns 403. **Never** assume every CORS denial returns 403: if no policy matches the URL, the filter may return 200 **with no ACAO**, and browsers still block cross-origin access.

### 8.3. OPTIONS Missing Preflight Headers Proceeds to Security

```java
@Test
void bareOptionsIsNotPreflight() {
    mock.options().uri("/secure/orders")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited");
}
```

Here, OPTIONS lacking `Origin` and `Access-Control-Request-Method` forwards to Security, where anonymous callers get 401. Never send a bare OPTIONS request and mistakenly claim **CORS preflight** was blocked by authentication.

### 8.4. Actual Requests Differ from Preflights

```java
@Test
void mockActualCorsGetStillNeedsAuthentication() {
    mock.get().uri("/secure/whoami")
        .header("Origin", "https://spa.example.test")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://spa.example.test")
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited");
}
```

This assertion pair is crucial:

- CORS confirms the origin is permitted to **read the response** under browser CORS rules.
- Security still demands **authentication** for protected resources.

CORS allow-origin does not equal `permitAll()`. A passing preflight never exempts actual POSTs from CSRF or authorization.

## 9. Mocks Should Not "Simulate" Every Transport Failure

### 9.1. Why Mock Filters Do Not Test the HTTP Parser

`MockServerHttpRequest` builds request objects directly in memory. Real HTTP clients and servers can:

- Normalize URIs before transmission,
- Reject headers containing CR/LF,
- Alter `Transfer-Encoding` or `Content-Length`,
- Encode bodies by charset,
- Reuse connections, time out, or buffer/compress responses,
- Negotiate HTTP/2 vs HTTP/1.1.

Never construct a malformed mock `ServerWebExchange` and assume those bytes would survive Reactor Netty's parser or ingress. Conversely, when the HTTP parser rejects raw bytes early, Spring filters and handlers **never run**.

### 9.2. Keep HTTP Firewall Tests Properly Scoped

Spring Security **6.4+** provides Reactive `ServerWebExchangeFirewall`; by default `StrictServerWebExchangeFirewall` in `WebFilterChainProxy` rejects double slashes, semicolons, and suspicious percent-encodings per policy. However:

```text
Raw HTTP request
   -> Client URL normalizer?
   -> Ingress HTTP parser/rewriter?
   -> Reactor Netty parser?
   -> Spring WebFlux HttpHandler adapter?
   -> StrictServerWebExchangeFirewall?
   -> SecurityWebFilterChain matcher?
   -> Controller?
```

Because each tier may normalize or reject differently, the same **malformed input** can yield 400, 403, or 404. Never insist that unusual URLs return identical status codes in mock and live; assert the security invariant: **handlers/side effects must never run and authorization must never be bypassed**.

### 9.3. Tests Can Differ and Still Both Be Valid

| Malformed Request | Where Mock vs Live Can Differ | Invariant to Preserve |
| --- | --- | --- |
| `/secure//orders` | URL normalization / client / HTTP firewall | Must not bypass protected routes |
| `/secure/../public/ping` | Client path normalization, proxy rewrites | Must not sidestep matchers/authorization |
| `/secure;v=1/orders` | Matrix variables, semicolon rules | Must not accidentally `permitAll` |
| `%2F`, `%5C`, `%25` in path | Percent decoding / encoded separators | Must not leak data or bypass firewall |
| Lowercase/unknown HTTP method | Parser, firewall method allowlist | Must not execute unsafe operations |
| Header with control chars | HTTP client/server parser may reject | Must prevent header injection / response splitting |
| Duplicate `Host`/`Content-Length` | HTTP parser / proxy checks | Must prevent request smuggling / desync |

Never fire attack payloads at environments you do not own. On your own staging servers, test controlled malformed cases without disabling the firewall just to force identical status codes.

## 10. Tier B: Spring Boot `RANDOM_PORT` Using Real HTTP

### 10.1. Same App and Profile, Now with a Live Server Socket

```java
package com.example.transport;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

@SpringBootTest(
    classes = SideBySideDemoApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
@ActiveProfiles("security-test")
class LiveTransportSecurityTest {

    @Autowired WebTestClient live;
    @Autowired OrderLedger ledger;

    @BeforeEach
    void setup() {
        ledger.resetForTests();
    }

    // Tests in Sections 10–12 belong inside this class.
}
```

Here Spring Boot **starts an HTTP server on a random port**. `@AutoConfigureWebTestClient` injects a client pre-bound to the live server so you never hard-code `localhost:8080`. For Boot 4, replace the import with:

```java
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

**Never call `.apply(springSecurity())` or `.mutateWith(mockUser())` on a live network client to substitute for Basic credentials.** Those mutators require mock builders/exchanges; over TCP, the server sees only real HTTP bytes.

### 10.2. Real HTTP Still Emits the Same Marker and Security Headers

```java
@Test
void livePublicGetHasSameFilterAndHeaderContract() {
    live.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff")
        .expectBody(String.class).isEqualTo("pong");
}
```

Compared with Section 7.2, the **invariants** match: the controller returns `pong`, the global marker appears, and Security adds `nosniff`. Live tests also verify the network adapter accepts and serializes requests, though not SSL/TLS when running plaintext HTTP.

### 10.3. Live Anonymous HTTP Returns 401 Just Like Mock

```java
@Test
void liveAnonymousGetIsUnauthorized() {
    live.get().uri("/secure/whoami")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited");
}
```

No `mockUser` is used here. The real HTTP request omits `Authorization` and cookies, so the HTTP Basic entry point returns 401. If an external client retains default Basic/SESSION headers, anonymous tests turn authenticated and lose their negative control.

### 10.4. Real HTTP Basic Headers for Alice and Bob

```java
@Test
void liveBasicAuthenticationIsBoundToRequestHeaders() {
    live.get().uri("/secure/whoami")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    live.get().uri("/secure/whoami")
        .headers(h -> h.setBasicAuth(
            "bob", "test-password"))
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("bob");

    live.get().uri("/secure/whoami")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

Unlike `mockUser()`, live requests traverse HTTP Basic decoding, `ReactiveAuthenticationManager`/user stores, and build `SecurityContext` from **request credentials**.

**Never use production credentials in tests like this.** Accounts `alice`/`bob` and `test-password` exist solely in the `security-test` profile on the local test server. Never print Basic headers or credentials to logs or CI artifacts.

### 10.5. Wrong Passwords Must Be Rejected

```java
@Test
void liveInvalidBasicPasswordIsRejected() {
    live.get().uri("/secure/whoami")
        .headers(h -> h.setBasicAuth(
            "alice", "wrong-password"))
        .exchange()
        .expectStatus().isUnauthorized();
}
```

`mockUser("alice")` **cannot detect** a misconfigured password encoder, disabled user, or wrong authentication provider. Keep at least one negative credential test at the live layer, especially when upgrading Spring Security or changing identity providers.

### 10.6. Live POST Without CSRF Still Blocks Side Effects

```java
@Test
void liveAuthenticatedPostWithoutCsrfIsForbidden() {
    live.post().uri("/secure/orders")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("BAD-ORDER"))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, ledger.count());
}
```

This directly mirrors Section 7.5's mock test, yet uses **real authentication**. A 403 can stem from CSRF or authorization; to prove which, pair it with a **positive control using the same credentials/session plus a real CSRF token** in Section 11.

## 11. Real CSRF: Bootstrapping Tokens and `WebSession` Cookies Over TCP

### 11.1. Flow to Verify

```text
HTTP client
  |
  +-- GET /csrf
  |     (no Basic needed thanks to permitAll)
  |     -> 200 JSON {headerName, token}
  |     -> Set-Cookie: SESSION=S1
  |
  +-- POST /secure/orders
        Authorization: Basic <fixture credentials>
        Cookie: SESSION=S1
        X-CSRF-TOKEN: <exposed token from same session>
        Content-Type: application/json
        -> Security validates expected token in WebSession S1
        -> 201 Created only when authenticated and CSRF valid
```

With WebFlux's default `WebSessionServerCsrfTokenRepository`, **the expected CSRF token lives in `WebSession`**. Spring Security 6.x/7.x may emit an **XOR-masked token** against BREACH, so use the exact `token()` from `GET /csrf`—never invent a raw `UUID` or assert exposed tokens from two GETs are identical.

### 11.2. Bootstrap Returning Real Cookie and Token

```java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

record BrowserCsrf(
    String sessionCookieName,
    String sessionCookieValue,
    String headerName,
    String token
) {}

BrowserCsrf bootstrapCsrf(WebTestClient client) {
    EntityExchangeResult<DemoController.CsrfPayload> result =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Cache-Control", "(?i).*no-store.*")
            .expectBody(DemoController.CsrfPayload.class)
            .returnResult();

    DemoController.CsrfPayload body = result.getResponseBody();
    assertNotNull(body);

    ResponseCookie cookie =
        result.getResponseCookies().getFirst("SESSION");
    assertNotNull(cookie);
    assertNotNull(body.token());

    return new BrowserCsrf(
        cookie.getName(), cookie.getValue(),
        body.headerName(), body.token()
    );
}
```

`BrowserCsrf` and `bootstrapCsrf` are **helpers inside `LiveTransportSecurityTest`**. The common WebFlux default session cookie name is `SESSION`; if Spring Session or a custom `WebSessionIdResolver` renames it, update the helper to match runtime config. If the cookie is missing, verify the `WebSession` repository is active, `Mono<CsrfToken>` was consumed, and the session committed.

### 11.3. Positive POST: Real Credentials + Cookie + CSRF

```java
@Test
void liveRealSessionAndCsrfTokenAllowPost() {
    BrowserCsrf csrf = bootstrapCsrf(live);

    live.post().uri("/secure/orders")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .cookie(
            csrf.sessionCookieName(),
            csrf.sessionCookieValue())
        .header(csrf.headerName(), csrf.token())
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("BOOK-REAL"))
        .exchange()
        .expectStatus().isCreated()
        .expectHeader().valueEquals(
            "X-Demo-Filter", "visited")
        .expectBody(DemoController.OrderReceipt.class)
        .value(receipt -> {
            assertEquals("alice", receipt.owner());
            assertEquals("BOOK-REAL", receipt.sku());
        });

    assertEquals(1, ledger.count());
}
```

This exercises **real HTTP Basic**, `CsrfWebFilter`, `WebSessionServerCsrfTokenRepository`, cookie parsing, and server JSON codecs. It is far stronger evidence for cookie-backed browser flows than `.mutateWith(csrf())`, though still does not enforce Chrome/Safari `SameSite` or third-party cookie restrictions.

### 11.4. Negative Control: Same Session Without CSRF Token

```java
@Test
void liveCookieAndAuthAloneDoNotBypassCsrf() {
    BrowserCsrf csrf = bootstrapCsrf(live);

    live.post().uri("/secure/orders")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .cookie(
            csrf.sessionCookieName(),
            csrf.sessionCookieValue())
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("NO-TOKEN"))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, ledger.count());
}
```

This proves a `SESSION` cookie and Basic credentials **are not enough** to POST when CSRF protection is active for unsafe methods.

### 11.5. Negative Control: Session A's Token with Session B's Cookie

```java
@Test
void csrfFromAnotherWebSessionIsRejected() {
    BrowserCsrf a = bootstrapCsrf(live);
    BrowserCsrf b = bootstrapCsrf(live);
    assertNotEquals(a.sessionCookieValue(), b.sessionCookieValue());

    live.post().uri("/secure/orders")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .cookie(b.sessionCookieName(), b.sessionCookieValue())
        .header(a.headerName(), a.token())
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("CROSS-SESSION"))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, ledger.count());
}
```

This assumes `WebSessionServerCsrfTokenRepository` and two bootstrap calls **without sharing cookies**. If you configured an automatic cookie jar, use two separate clients/jars. If your app uses `CookieServerCsrfTokenRepository`, expected-token semantics differ—**never assume `WebSession`-binding invariants** on a cookie repository without checking its implementation.

### 11.6. When HTTP Basic and `WebSession` Coexist

HTTP Basic here verifies passwords/providers directly, while the `SESSION` cookie primarily carries the CSRF expected token. **Never assume** Basic authentication was persisted into the session and remains active if you drop `Authorization` on the next POST: behavior depends on `ServerSecurityContextRepository` and the authentication chain. For form login, test login success, session fixation, and saved requests with a dedicated suite and real session authentication cookies.

## 12. Live CORS Preflight Over HTTP and Its Relationship to Security

### 12.1. Cookieless/Unauthenticated OPTIONS Must Hit Global CORS Before Security

```java
@Test
void liveAllowedPreflightNeedsNoCredentials() {
    live.options().uri("/secure/orders")
        .header("Origin", "https://spa.example.test")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://spa.example.test")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true")
        .expectHeader()
            .doesNotExist("X-Demo-Filter");

    assertEquals(0, ledger.count());
}
```

Compare with Section 8.1: both mock and live prove **the CORS filter short-circuits** ahead of the marker and Security under the same config. This also verifies real server filter ordering rather than just the mock handler builder.

When a frontend explicitly attaches `Authorization: Basic ...` or `Authorization: Bearer ...`, browsers add `authorization` to `Access-Control-Request-Headers`. Since our fixture allowlists it, add:

```java
@Test
void livePreflightAllowsAuthorizationHeaderForBrowserClient() {
    live.options().uri("/secure/orders")
        .header("Origin", "https://spa.example.test")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "authorization,content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueMatches(
            "Access-Control-Allow-Headers",
            "(?i).*authorization.*");
}
```

`Access-Control-Allow-Headers` only lets the browser **send that header name**; actual requests still undergo Basic/Bearer authentication and CSRF if in a cookie-backed chain. OPTIONS preflights must never require credentials.

### 12.2. Disallowed Origins Receive No ACAO

```java
@Test
void liveUntrustedOriginIsDeniedByCors() {
    live.options().uri("/secure/orders")
        .header("Origin", "https://attacker.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader()
            .doesNotExist("Access-Control-Allow-Origin");
}
```

If **mock returns 403 yet live returns 200/ACAO for an attacker**, inspect version/profile, CORS bean ordering, reverse proxy CORS headers, and duplicate CORS owners. If live OPTIONS returns 401 while mock passes, verify the live request includes `Origin`/`Access-Control-Request-Method` and check whether a proxy demands auth on OPTIONS.

### 12.3. Passing Preflight Does Not Prove Actual POST Succeeds

```text
OPTIONS /secure/orders -> 200 + ACAO
POST /secure/orders    -> 403 if CSRF missing
POST /secure/orders    -> 401 if Basic credentials invalid
POST /secure/orders    -> 201 when credentials + session + token valid
```

`WebTestClient` does not automatically emit OPTIONS before `.post()` like browser Fetch. Test OPTIONS and actual POST **separately**. Browser E2E proves browsers emit preflights before JSON/custom-header requests and enforce CORS/cookie policies.

## 13. Comparing Headers, `Location` Redirects, and HSTS

### 13.1. Using the Same Fixed-Redirect Endpoint

`GET /public/redirect` in our fixture returns `303 See Other` with `Location: /public/ping`. Both mock and live should confirm:

```java
// In MockTransportSecurityTest:
mock.get().uri("/public/redirect")
    .exchange()
    .expectStatus().isEqualTo(
        org.springframework.http.HttpStatus.SEE_OTHER)
    .expectHeader().valueEquals("Location", "/public/ping")
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff");

// In LiveTransportSecurityTest:
live.get().uri("/public/redirect")
    .exchange()
    .expectStatus().isEqualTo(
        org.springframework.http.HttpStatus.SEE_OTHER)
    .expectHeader().valueEquals("Location", "/public/ping")
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff");
```

Merely receiving a `303` in `WebTestClient` does not prove a browser **followed the redirect**. Verify the target separately:

```java
live.get().uri("/public/ping")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("pong");
```

Test **each hop** before relying on auto-follow clients/browsers; asserting only the final 200 can mask a `Location` pointing to an untrusted host or unsafe URL.

### 13.2. Header Writer Output Must Be Checked on 401/403/303 Too

In our fixture, `DiagnosticWebFilter` runs before Spring Security and `SecurityWebFilterChain` attaches header writers. Thus, Security-handled errors also carry:

```http
HTTP/1.1 401 Unauthorized
X-Demo-Filter: visited
X-Content-Type-Options: nosniff
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'
```

HTTP adapters may order or fold headers differently; assert **semantics** with `expectHeader().value(...)` rather than snapshotting raw response bytes. Preflights short-circuited by `CorsWebFilter` **before Security** do not have to carry Security's header writers—another layer owns that response.

### 13.3. HSTS Depends on HTTPS, Not the Test Class Name

`Strict-Transport-Security` (HSTS) is enforced by browsers only once received over **HTTPS**. On default plaintext HTTP `RANDOM_PORT`, omitting HSTS is **correct**:

```java
@Test
void liveHttpDoesNotEmitHstsOnPlaintext() {
    live.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
            .doesNotExist("Strict-Transport-Security");
}
```

In a mock application context, a mock `https://localhost` URI can exercise the **header writer's scheme logic**:

```java
@Test
void mockSecureUriCanExerciseHstsWriterLogic() {
    WebTestClient fakeHttps = mock.mutate()
        .baseUrl("https://localhost")
        .build();

    fakeHttps.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
            .exists("Strict-Transport-Security");
}
```

**Never call `fakeHttps` a TLS test.** The mock only sets the URI scheme on the request object. Verifying TLS handshakes, certificates, and public-host HSTS requires an SSL-enabled server or HTTPS staging through the gateway.

### 13.4. HSTS and HTTPS Redirects Are Separate Mechanisms

| Aspect | What to Test | What Not to Infer |
| --- | --- | --- |
| HSTS on HTTPS | `GET https://public.example.test/...` has STS | Plain HTTP must also emit STS |
| HTTP → HTTPS | `GET http://...` returns 3xx `Location: https://...` | Redirect means browsers pinned HSTS |
| TLS termination | CDN/ingress returns HTTPS responses | Backend HTTP knows HTTPS scheme without trusted forwarded headers |
| CSP on HTML | HTML origin/owner has enforcing CSP | JSON API CSP protects CDN HTML |
| `X-Frame-Options` / `frame-ancestors` | Verified on HTML document | OPTIONS preflight must carry all these headers |

**Both mock and local HTTP tests can pass while public HTTPS fails** if ingress drops HSTS or emits internal hosts in redirect `Location` headers.

### 13.5. Auth Redirects Differ from Controller Redirects

Our fixture uses HTTP Basic, so anonymous `/secure/whoami` returns **401** rather than `302 /login`. If an app enables `formLogin`, protected browser routes redirect to a login page, whereas a `Bearer`-only API returns 401 with `WWW-Authenticate` instead of an HTML login redirect. During upgrades or migrations:

```text
Anonymous browser:
  GET /account/home -> 302 Location: /login  (if form login)

Anonymous API:
  GET /api/profile  -> 401                    (if Bearer-only)

Controller PRG:
  POST /orders      -> 303 Location: /orders/{id}

HTTP gateway:
  GET http://...     -> 301/308 Location: https://...
```

Each has a **different response owner and contract**. Tests in both mock and live must target the right Security chain rather than expecting 302 everywhere.

## 14. URL Encoding and `StrictServerWebExchangeFirewall`

### 14.1. Three Places a URL Can Change

A request path like `/secure/../public/ping` can be transformed by:

1. The HTTP client normalizing before transmission.
2. Proxies/ingress rewriting, decoding, canonicalizing, or rejecting.
3. Reactor Netty's parser or WebFlux request adaptation.
4. `StrictServerWebExchangeFirewall` rejecting/wrapping ahead of chain matching.
5. `DispatcherHandler` routing if allowed through.

To test the firewall accurately, know **the exact URL shape reaching the firewall**. A `WebTestClient` URI builder may encode/normalize differently from raw `curl --path-as-is`. Never disable the firewall merely because status codes differ.

### 14.2. Reactive Firewall Availability

Spring Security 6.4+ provides:

```java
org.springframework.security.web.server.firewall.ServerWebExchangeFirewall
org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall
org.springframework.security.web.server.firewall.ServerExchangeRejectedException
```

`WebFilterChainProxy` applies a default firewall to requests entering Security. Per the reference docs, the strict firewall inspects HTTP methods, path patterns, and header/parameter characters to prevent path-normalization/encoding bypasses. It is **not** Servlet `StrictHttpFirewall`, and apps on Security 6.0–6.3 lack this Reactive firewall API.

**Interpret test evidence accurately:** if the parser drops the request early, Spring will not emit `ServerExchangeRejectedException`; if the firewall rejects it, business handlers still never run. Reason from the **full evidence chain**, not status codes alone.

### 14.3. Test Canonical Paths First, Then Unusual Ones

```java
@Test
void canonicalPathHasExpectedAuthorization() {
    live.get().uri("/secure/whoami")
        .exchange()
        .expectStatus().isUnauthorized();

    live.get().uri("/secure/whoami")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .exchange()
        .expectStatus().isOk();
}
```

Then test malformed URLs in a controlled manner. Avoid demanding **every variant return 400**: proxies may return 404, clients may canonicalize paths, or gateways may return 400 ahead of the app. The invariant is: no request may "slip" from a protected namespace to a public or side-effecting route, and no unauthorized caller may create an order.

### 14.4. Using `curl --path-as-is` When Preserving Raw Paths

```bash
# Against a local server running on a known port:
curl -i --path-as-is \
  'http://localhost:8080/secure/../public/ping'

curl -i --path-as-is \
  'http://localhost:8080/secure//whoami'
```

Port 8080 applies **only when the app is actually running on 8080**; with `RANDOM_PORT`, read the port from `@LocalServerPort` or test output. `curl --path-as-is` prevents curl-side normalization, though proxies or servers may still normalize. Run only against servers you own with benign payloads.

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` when passing curl flags.

### 14.5. Internal vs Public URL Tests Must Account for Prefix Rewrites

```text
Public:  https://api.example.test/gateway/secure/whoami
Ingress: strip /gateway
Backend: http://service:8080/secure/whoami
Security matcher: /secure/**
```

If ingress fails to strip `/gateway`, the app receives `/gateway/secure/whoami` and hits a fallback chain or `HandlerMapping`. Mock tests at `/secure/whoami` cannot see edge mapping bugs. Add **public staging URL** smoke tests verifying 401/200/headers on the canonical path Spring receives.

### 14.6. Do Not Skip Method-Security Defense in Depth

Path-based WebFlux authorization alone cannot stop all IDOR or tenant leaks. Whenever sensitive data belongs to an owner or tenant, enforce service-level `@PreAuthorize`/domain policies and test "Bob requesting Alice's resource ID must be denied." The firewall normalizes/rejects malformed paths; it **never** enforces object-level permissions.

## 15. HTTP Parsers, Codecs, and Connections: Why Mocks Are Insufficient

### 15.1. `MockServerHttpRequest` Is Not a TCP Packet

In mock mode, `WebTestClient` feeds request specs into a mock HTTP exchange. That is **Framework's in-memory request/response model**, not actual bytes crossing a socket. Transport behaviors requiring live tests include:

| Concern | What Mock Can Check | What Live HTTP Must Check |
| --- | --- | --- |
| JSON request/response | Jackson codec in test context | `Content-Type`/`Length`, framing, HTTP charset via adapter |
| Body size | Some codec `maxInMemorySize` limits | Netty limits, gateway/WAF 413 vs codec 500 |
| Timeouts | Reactor operator timeouts, mock configs | Client connect/read timeouts, slow servers, resets |
| Response streaming | `Flux<DataBuffer>` / `Flux<T>` APIs | Flushing, chunking, backpressure, connection lifecycle |
| Duplicate/malformed headers | Can inject arbitrary mock header map | Real HTTP parsers may reject early |
| Redirects | `status + Location` in Spring handlers | Host/scheme/port/URI encoding and proxy rewrites |
| HTTPS | Simulated request scheme | TLS handshake, certificates, SNI, hostname HSTS |
| HTTP/2 | Does not verify framing | Client/server negotiation, multiplexing, downgrades |

Not every `WebFilter` is affected; most business responses match. Yet mock tests alone provide zero evidence on request smuggling boundaries, header splitting, TLS, or reverse proxies.

### 15.2. Content Negotiation and Body Serialization

A mock GET returning 200 with a Java object **does not prove** the API emits JSON with the right `Content-Type` and encoding to real clients if tests configure different decoders. With live `WebTestClient`:

```java
@Test
void realHttpResponseUsesExpectedJsonContract() {
    BrowserCsrf csrf = bootstrapCsrf(live);

    live.post().uri("/secure/orders")
        .headers(h -> h.setBasicAuth(
            "alice", "test-password"))
        .cookie(
            csrf.sessionCookieName(),
            csrf.sessionCookieValue())
        .header(csrf.headerName(), csrf.token())
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(new DemoController.CreateOrder("JSON-01"))
        .exchange()
        .expectStatus().isCreated()
        .expectHeader()
            .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
        .expectBody(DemoController.OrderReceipt.class)
        .value(body -> assertEquals("JSON-01", body.sku()));
}
```

Still, live tests hitting `localhost` directly bypass gateway body-size limits and CDN response transformations.

### 15.3. Streaming / Chunked Transfers Need Dedicated Routes

WebFlux can stream `Flux<T>` or Server-Sent Events. In mocks, `DataBuffer`/publishers run without a network; over live HTTP you also encounter:

- Chunk flushing, client buffering, and gateway `proxy_buffering`.
- Client disconnects, cancellation, and `doFinally` cleanup.
- Setting response headers before the body begins committing.
- Reactor Netty connection pooling and idle timeouts.
- Backpressure under slow consumers.

Build a **streaming-specific test fixture** and live tests checking chunk arrival and cleanup. Never assume "StepVerifier observed 3 Flux items" means browsers receive 3 timely chunks.

### 15.4. 400, 413, and 500 Errors Do Not Share One Source

`413 Payload Too Large` can come from ingress ahead of WebFlux or a custom app handler; `400 Bad Request` can come from JSON parsing, the HTTP parser, or the firewall; `500` can come from reactive pipeline errors after filters ran.

**Diagnosis:** identify the response owner, check for the `DiagnosticWebFilter` marker, inspect error type (status, exception class), and compare mock vs live. Never force every malformed-request test to assert one arbitrary status regardless of which layer handled it.

## 16. Using `bindToServer()` Explicitly for Direct HTTP Client Control

`@AutoConfigureWebTestClient` with `RANDOM_PORT` is convenient, or you can manually point a client at the running port:

```java
import java.time.Duration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@LocalServerPort
int port;

WebTestClient rawHttpClient() {
    return WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + port)
        .responseTimeout(Duration.ofSeconds(5))
        .build();
}
```

This is a **fragment for a `@SpringBootTest(RANDOM_PORT)` class**—never place it in a portless mock test. The `@LocalServerPort` package above fits Boot 3.x; on Boot 4, verify the package per your BOM.

### 16.1. Why Avoid Hard-Coding Port `8080`?

- Another CI worker may already bind that port.
- Parallel build jobs collide on fixed ports.
- Containers, proxies, or developer workstations vary.
- Tests may accidentally talk to a **stale server** already listening on 8080 and report false passes.

`RANDOM_PORT` eliminates port collisions, though it **does not isolate** shared databases or Redis—concurrent test servers can still collide on backing stores.

### 16.2. Client Customizations Do Not Alter Server Security

`WebTestClient.bindToServer().filter(ExchangeFilterFunction)` or `defaultHeader` modifies **outgoing client requests**, not server-side Spring `WebFilter`s. For example:

```java
WebTestClient aliceOnly = rawHttpClient().mutate()
    .defaultHeaders(h -> h.setBasicAuth(
        "alice", "test-password"))
    .build();
```

This client attaches Basic credentials to every request. Never assign it back to the shared `live` field used by anonymous tests, or negative controls will silently become authenticated. **Keep the baseline client credential-free** and derive per-scenario local clients.

### 16.3. Never Use Mock `mockUser()`/`csrf()` Over TCP

Invalid test semantics:

```java
// Does NOT test real authentication or CSRF over HTTP:
// rawHttpClient().mutateWith(mockUser("alice")).mutateWith(csrf())
```

Correct in live tests:

```text
Real Authorization: Basic/Bearer
Cookie: SESSION=<real ID from GET response>
X-CSRF-TOKEN: <real exposed value>
```

If a **test-only integration fixture** intentionally bypasses authentication, state clearly which logic that fixture tests rather than claiming real password or JWT decoding was verified.

### 16.4. Give Test Timeouts Clear Bounds

`responseTimeout(Duration.ofSeconds(5))` bounds how long the test client waits—it does not configure a 5-second server request timeout. When timeouts occur:

- Add negative tests showing whether client or server aborted.
- Avoid overly tight timeouts on busy CI runners when testing business logic.
- Avoid long `Thread.sleep` calls to stabilize async races.
- Use `StepVerifier.withVirtualTime` for unit-testing Reactor timers, and real wall-clock timings for live sockets.

## 17. Shared "Contract" Helpers Across Mock and Live

To genuinely **compare** tiers rather than duplicating assertions that drift apart, extract shared invariants into a helper:

```java
package com.example.transport;

import org.springframework.test.web.reactive.server.WebTestClient;

public final class SharedHttpContracts {
    private SharedHttpContracts() {}

    public static void assertPublicPing(
            WebTestClient client) {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Demo-Filter", "visited")
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff")
            .expectBody(String.class).isEqualTo("pong");
    }

    public static void assertAnonymousDenied(
            WebTestClient client) {
        client.get().uri("/secure/whoami")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Usage:

```java
// In MockTransportSecurityTest:
@Test void sharedContractViaMock() {
    SharedHttpContracts.assertPublicPing(mock);
    SharedHttpContracts.assertAnonymousDenied(mock);
}

// In LiveTransportSecurityTest:
@Test void sharedContractViaHttp() {
    SharedHttpContracts.assertPublicPing(live);
    SharedHttpContracts.assertAnonymousDenied(live);
}
```

**Benefit:** if someone changes `/public/ping` from 200 to a redirect, both test tiers enforce the same contract. Transport-specific differences stay in separate helpers (`mockUser` vs Basic, mock `csrf()` vs real tokens, mock HTTPS vs real HTTPS).

### 17.1. Never Compare Raw Token/Cookie Values Across Runs

Values you must not snapshot or assert byte-equal:

- `SESSION` IDs and CSRF tokens (random; XOR-masked values even change across GETs).
- `Date`, `Server`, `Connection`, `Transfer-Encoding`.
- Ephemeral ports and generated correlation IDs/traces.
- Default Netty vs mock vs edge error bodies (unless part of your app contract).

Assert **presence, scope, flags, semantics**, and valid round-trip acceptance rather than byte-for-byte string equality.

### 17.2. Never Equate "Same Status" with "Same Security"

A mock `403` from CSRF vs a live `403` from gateway CORS, authorization, or server CSRF look identical by status alone. Security-sensitive tests should verify:

- Requests sent with vs without expected credentials,
- Cookies and token headers actually present per design,
- Whether target filters and services executed,
- Response `CORS` / `WWW-Authenticate` / `Location` headers,
- **Zero side effects** upon rejection,
- Positive control succeeding for the same route.

Never log raw tokens or passwords for evidence; rely on non-sensitive correlation IDs or counters.

## 18. Filter Layers and Pinpointing "Where Was the Request Blocked?"

### 18.1. Global WebFilters Differ from Internal Security WebFilters

WebFlux has at least two ordering layers:

1. **Global `WebFilter` beans** ordered by `Ordered`/`@Order` in the `HttpHandler`/`WebHandler` pipeline.
2. **Internal Security filters inside `SecurityWebFilterChain`** positioned by `ServerHttpSecurity` via `SecurityWebFiltersOrder`, represented globally by `WebFilterChainProxy`.

```text
WebFlux global WebFilter order
  |
  +-- CorsWebFilter [HIGHEST_PRECEDENCE]
  |      +-- preflight -> short-circuits
  |
  +-- DiagnosticWebFilter [HIGHEST_PRECEDENCE + 10]
  |      +-- X-Demo-Filter = visited
  |
  +-- Spring Security WebFilterChainProxy
         +-- ServerWebExchangeFirewall
         +-- securityMatcher -> selected SecurityWebFilterChain
                +-- CSRF
                +-- Authentication
                +-- Authorization
                +-- Security headers
  |
  +-- DispatcherHandler -> route/controller
```

**`@Order` on `SecurityWebFilterChain` does not order a global `CorsWebFilter`.** Conversely, `SecurityWebFiltersOrder` applies only inside the Security pipeline, not to the global `DiagnosticWebFilter` bean.

### 18.2. When Multiple `SecurityWebFilterChain` Beans Exist

```java
@Bean
@org.springframework.core.annotation.Order(1)
SecurityWebFilterChain api(ServerHttpSecurity http) {
    return http.securityMatcher(
            org.springframework.security.web.server.util.matcher
                .ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(org.springframework.security.config
                .Customizer.withDefaults()))
        .csrf(csrf -> csrf.disable()) // Strictly for Bearer-only APIs.
        .build();
}
```

**This snippet is an alternative configuration fragment**—do not register alongside `DemoSecurityConfig` uncontrolled. A JWT API needs Resource Server dependencies and a `ReactiveJwtDecoder`. Never disable CSRF on browser cookie chains just because a Bearer-only API chain exists.

When mock and live differ, trace:

- Did the request pass global CORS and diagnostic filters?
- Which chain did the Security proxy pick after decoding/rewriting the path?
- What are that chain's CSRF and authorization rules?
- Was the request rejected before or after reaching the controller?
- Did the app or the gateway generate the response?

An `/api/**` test returning 401 and an `/account/**` test returning 302 can both be right when governed by different chains. The rule is that **identical URL, method, and auth inputs** on the same config preserve the same policy.

### 18.3. Marker Present Plus 403 Does Not Pinpoint the Exact Layer

Seeing `X-Demo-Filter: visited` proves the diagnostic filter ran, yet 403 could still originate from:

- Another CORS filter ordered after the marker (in a different config),
- Missing or invalid CSRF,
- Missing role/scope in authorization,
- A custom `ServerAccessDeniedHandler`,
- The controller explicitly returning 403, or
- Upstream rewriting keeping the marker.

To pinpoint the cause, use **single-variable positive/negative controls** or sanitized per-layer diagnostics with correlation IDs and counters—never log full `Authentication`, passwords, JWTs, session cookies, or CSRF tokens.

### 18.4. Missing Marker Does Not Prove Controllers/Filters Never Ran

Cases where the marker is absent:

- Preflight short-circuited earlier by `CorsWebFilter` (intended design).
- HTTP parser or gateway rejected the request before the app saw it.
- Profile `security-test` was inactive so `DiagnosticWebFilter` wasn't registered.
- Traffic routed to a different server.
- Error handler or CDN stripped headers.

Include **non-sensitive request IDs**, canonical URLs, status/`Location`/allow-origin, and instance IDs in diagnostics. A marker is a helpful clue, never the sole source of truth.

## 19. Real Deployments: Proxies, Cookies, HTTPS, and Session Stores

### 19.1. Tier Three Requires Public Staging HTTPS Tests

Local `RANDOM_PORT` servers normally speak HTTP; production often looks like:

```text
Browser https://app.example.com
  |
  | Fetch https://api.example.com/orders
  v
CDN/WAF TLS termination
  |
  +-- OPTIONS preflight may be answered here
  +-- CSP/HSTS/Cache-Control may be altered here
  +-- X-Forwarded-Proto / Host / prefix rewrite
  v
Ingress / load balancer
  |
  v
Reactive app pods + Redis session store
```

For meaningful mock-to-live comparison, run **public URL smoke tests** over the real path:

- OPTIONS with proper `Origin` and `Access-Control-Request-Method`.
- Actual POST with cookies, session, and token, never bypassing CSRF.
- HTML owner serving proper CSP and HTTPS HSTS on the public hostname.
- Redirects without loops or internal host/port leaks.
- HTTP parsers/WAFs not rewriting paths past security matchers.
- `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` cookies accepted by browsers.

### 19.2. Forwarded Headers Require a Strict Trust Boundary

When TLS terminates at a reverse proxy, the app may see only internal HTTP:

```text
Public: https://api.example.com/secure/whoami
Backend: http://service:8080/secure/whoami
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

Spring Boot provides `server.forward-headers-strategy` per version, configured strictly per topology and proxy trust. **Never trust client-supplied `Forwarded`/`X-Forwarded-*` headers from the open Internet**; attackers could forge absolute redirects, secure-cookie flags, or generated URLs.

Verify on public HTTPS:

```http
HTTP/1.1 302 Found
Location: https://api.example.com/login
```

The destination must never become `http://service:8080/login` or loop because the backend still thinks the scheme is HTTP.

### 19.3. Real Browser Cookies Differ from Manual `WebTestClient` Cookies

`WebTestClient` lets you attach:

```java
.cookie("SESSION", sessionId)
```

even when a real browser **refuses to send that cookie** due to `Secure`/`SameSite`/`Domain`/`Path` or third-party cookie blocking. Live HTTP tests can pass with manual cookies while the SPA fails.

Browser E2E tests should isolate **at least two browser contexts** with separate cookie jars to test Alice vs Bob and cross-site limits. `Access-Control-Allow-Credentials: true` never forces browsers to send cookies if frontend JS omits `credentials: "include"` or browser policies forbid it.

### 19.4. Multi-Replica `WebSession` Stores Cannot Be Assumed Shared

`GET /csrf` can hit pod A while `POST /secure/orders` hits pod B. If `WebSessionServerCsrfTokenRepository` and authentication use **pod-local in-memory `WebSession` stores**, pod B cannot find A's session/token and returns 403.

```text
GET /csrf -> Pod A -> SESSION=S1, expected token T1 in A's memory
POST /orders -> Pod B -> SESSION=S1 not found
                        -> CSRF validation fails
```

Solutions include shared Spring Session/Redis stores or topology-appropriate sticky sessions (though sticky sessions alone do not cover failover). Run staging checks across replicas, rolling deployments, and serialization upgrades rather than relying only on single-instance `RANDOM_PORT`.

### 19.5. Different Owners for CSP, HSTS, and CORS

| Response | Typical Owner | Where to Test |
| --- | --- | --- |
| SPA `GET /index.html` | CDN / Nginx | Public HTTPS HTML origin, CSP, `Cache-Control` |
| `OPTIONS /api/**` | CDN/ingress or `CorsWebFilter` | Public URL / browser preflight |
| `GET /secure/whoami` | WebFlux app | Mock + live app + public route |
| HTTP → HTTPS redirect | CDN/ingress or Spring Security | Disable auto-follow first; inspect every `Location` |
| `GET /csrf` | WebFlux app | Cookie/token/`no-store` + session round-trip |
| Firewall rejection | WAF / parser / Security firewall | Identify layer; verify no bypass |

Never expect JSON API CSP/HSTS to protect CDN-served `index.html`. Never expect Spring Security to add headers to responses generated by ingress before reaching the app.

## 20. Runbook for Diagnosing Mock vs Live Discrepancies

### Issue A — Mock Anonymous GET Returns 401, Live GET Returns 200

Check whether the live client carries `defaultHeaders(Authorization)` or a leftover cookie jar, whether profiles differ on `permitAll`, whether the test hit the right port/instance, and whether a proxy rewrote the path past a Security matcher. Run a credential-free live GET alongside a valid Basic GET for clean controls.

### Issue B — Mock `mockUser("alice")` Returns 200, Live Basic Alice Returns 401

`mockUser` skips password providers. Inspect the user store, password encoder, Basic header/credentials, matched Security chain, account state, and entry point. Never add `permitAll()` as a fix.

### Issue C — Mock `csrf()` POST Returns 201, Live POST Returns 403

The live client may lack the `SESSION` cookie or exposed token, the CSRF handler may expect masked vs raw, the token may be stale after login/logout, requests may hit different pods without shared sessions, or another chain matched. Call `GET /csrf`, preserve cookie/header and Basic auth, and compare missing/invalid/valid tokens.

### Issue D — Live POST with Session Cookie and Token Still Returns 403

Verify `CsrfPayload.headerName`, `SESSION` cookie presence, XOR handler compatibility, body/method, and authentication/authorization. Add a positive protected GET using the same credentials to separate auth from CSRF.

### Issue E — Mock CORS OPTIONS Returns 200, Live OPTIONS Returns 401

Check whether the live request includes `Origin` and `Access-Control-Request-Method`, whether global `CorsWebFilter` runs ahead of Security, whether a proxy demands auth on OPTIONS, or whether traffic hit a different app. Never disable authentication on actual POSTs as a workaround.

### Issue F — Live OPTIONS Returns 200, Yet Browser Still Reports CORS Errors

The response may lack ACAO, omit allowed methods/headers, misset `Access-Control-Allow-Credentials`, or emit duplicate ACAO headers from a CDN. Assert **header semantics**, not just status codes. Also inspect browser CSP `connect-src`, third-party cookies, and redirects.

### Issue G — Live CORS Accepts Attacker Origin While Mock Rejects It

Check for duplicate edge/app CORS processing, overly broad origin patterns, ingress response rewrites, per-environment allowlists, and `Vary` caching. CORS is not authentication, yet granting credentialed ACAO to an untrusted origin is a security regression.

### Issue H — Live Redirect Contains Internal Host/Port

Check trusted forwarded headers and proxy URL reconstruction, absolute redirect strategies, `Host` validation, and test `baseUrl`. Assert `Location` scheme, host, port, and path against your public contract rather than checking 3xx alone.

### Issue I — Mock HTTPS Emits HSTS, Live Localhost HTTP Does Not

This is **expected behavior**: HSTS is emitted only over HTTPS. Test real HSTS against a public HTTPS hostname with a valid certificate rather than forcing STS on plaintext HTTP.

### Issue J — Browser HTTPS Redirects Infinitely

Ingress TLS termination makes the backend see HTTP while both ingress and Spring issue redirects, or forwarded-header strategy is wrong. Trace each hop without auto-following, clarify redirect ownership, and configure trusted proxy schemes safely.

### Issue K — Mock `/secure//whoami` Returns 400, Live Returns 404

HTTP clients, servers, parsers, and gateways normalize or reject differently. Check wire-level raw URIs (`curl --path-as-is` on test-owned apps), route matching, and sanitized firewall logs. Keep the invariant intact: no authorization bypass and no side effects.

### Issue L — Live 400 Lacks `X-Demo-Filter`

The HTTP parser or gateway may have rejected the request before WebFlux, an earlier CORS preflight filter may have short-circuited, or `security-test` profile was inactive. Check method, `Origin`/ACRM, target server, and marker behavior on canonical GETs rather than assuming every 400 comes from the firewall.

### Issue M — JSON Bodies Differ Despite Both Returning 200/201

Check codecs, `Content-Type`/`Accept`, Jackson config, mock vs full/slice context, API media types, body-modifying filters, timestamp formatting, and gateway transforms. Assert JSON contract fields rather than Java object identity.

### Issue N — POST Creates Two Orders on Network Retries

Mock tests typically subscribe once, whereas HTTP clients/proxies retry or users double-click POST. CSRF validates request origin intent—it **does not guarantee idempotency**. Enforce idempotency keys or unique constraints for critical mutations and test retries.

### Issue O — `@WebFluxTest` Is Green While `RANDOM_PORT` Hits Another Security Chain

The slice may have omitted custom `SecurityWebFilterChain`, `CorsWebFilter`, or CSRF repository beans. Use `@SpringBootTest(MOCK)` or full-wired contexts when comparing against live rather than binding controllers alone.

### Issue P — `@SpringBootTest(MOCK)` Is Green While Netty Body Uploads Fail

Check HTTP framing, max body sizes, content types, decoders, chunking, gateway 413 limits, and client timeouts. Add live streaming/upload tests; mock transports never exercise socket limits.

### Issue Q — Live Test Fails Only When Running the Full Suite

Shared `OrderLedger` singletons, shared Redis/`WebSession`/DBs, client default headers/cookies, TestContext caching, or parallel tests leak state. Reset cleanly in `@BeforeEach`, isolate namespaces, avoid sharing mutable clients/cookie jars, and await reactive completion before teardown.

### Issue R — Mock JWT Passes While Signed JWT Returns 401

`mockJwt()` injects a fake `SecurityContext`/`JwtAuthenticationToken` without testing signatures, issuers, audiences, expiry, or JWKS networking. Live API tests must submit tokens signed by a test issuer against the real decoder.

### Issue S — CSRF Tests Pass on Localhost Yet Fail Behind CDN

CDNs may cache `GET /csrf` ignoring `no-store`, strip `Set-Cookie` or CSRF headers, rewrite cookie `Path`/`Domain`/`SameSite`, or route requests across pods lacking shared sessions. Test public HTTPS and multi-replica topologies.

### Issue T — Security Headers Missing on Gateway-Generated Responses

Spring header writers cannot modify responses created by the edge before reaching the app (such as HTTP → HTTPS redirects or WAF blocks). Identify the response owner and set HSTS/CSP/nosniff/cache policies at the edge or HTML server.

### Issue U — Request Authentication Missing Inside Async Services

Reactive `SecurityContext` flows via **Reactor Context/subscriptions**, not Servlet `ThreadLocal`. Fire-and-forget `subscribe()`, switching to custom threads, or static principals can drop or leak context. Write `StepVerifier`/`ReactiveSecurityContextHolder` tests and await composed publishers.

### Issue V — "Live HTTP" Actually Tested the Wrong Server

Tests hard-coding port 8080 can hit a leftover process or another staging cluster via DNS. Use `RANDOM_PORT`/`@LocalServerPort` or check non-sensitive health/version markers—never pass a Security suite against an unverified server.

## 21. Regression Matrix: Mock, Local HTTP, HTTPS/Browser

The table below does not mandate running every test three times; it specifies the **minimum tier** needed to prove each claim. **M** = mock context, **H** = real local/test HTTP server, **B** = browser / public HTTPS staging.

| ID | Scenario | M | H | B | Invariant |
| --- | --- | --- | --- | --- | --- |
| P01 | GET `/public/ping` | ✓ | ✓ | Optional | 200, expected body |
| P02 | Global diagnostic filter marker | ✓ | ✓ | Optional | Marker header on actual requests |
| P03 | Security `nosniff` on public GET | ✓ | ✓ | ✓ if HTML owner | Proper header policy |
| P04 | Explicit CSP | ✓ | ✓ | ✓ | On HTML document owner |
| P05 | Anonymous `/secure/whoami` | ✓ | ✓ | Optional | 401 on Basic chain |
| P06 | Mock Alice `mockUser()` | ✓ | — | — | Authorization logic |
| P07 | HTTP Basic Alice valid password | — | ✓ | Optional | 200, user Alice |
| P08 | HTTP Basic wrong password | — | ✓ | Optional | 401, no user |
| P09 | HTTP Basic Bob | — | ✓ | Optional | Principal Bob, not Alice |
| P10 | Mock POST without `csrf()` | ✓ | — | — | 403, zero side effects |
| P11 | Mock POST with `csrf()` | ✓ | — | — | 201, 1 side effect |
| P12 | Live POST with Basic, no CSRF | — | ✓ | ✓ if browser session | 403, zero side effects |
| P13 | GET `/csrf` creates token + session | ✓ if tested | ✓ | ✓ | Exposed token + cookie/`no-store` |
| P14 | Live POST valid cookie + token | — | ✓ | ✓ | 201, right owner |
| P15 | Live POST cookie without token | — | ✓ | ✓ | 403 |
| P16 | Live POST session B / token A | — | ✓ | Optional | 403 under `WebSession` repo |
| P17 | OPTIONS preflight allowlisted | ✓ | ✓ | ✓ | 2xx + ACAO/methods/headers |
| P18 | OPTIONS without cookie/auth | ✓ | ✓ | ✓ | Requires no authenticated user |
| P19 | OPTIONS untrusted origin | ✓ | ✓ | ✓ | Denied or no ACAO per policy |
| P20 | Bare OPTIONS lacking Origin/ACRM | ✓ | ✓ | Optional | Not mistaken for preflight |
| P21 | Actual CORS GET without Basic | ✓ | ✓ | ✓ | CORS does not bypass 401 |
| P22 | `Vary` Origin/ACRM/ACRH | ✓ | ✓ | ✓ via CDN | Cache never mixes origins |
| P23 | Controller 303 redirect | ✓ | ✓ | ✓ | Safe `Location` |
| P24 | Redirect target GET | ✓ | ✓ | ✓ | No wrong host or loop |
| P25 | Live HTTP lacks HSTS | — | ✓ | — | HSTS HTTPS-only |
| P26 | Mock secure URI HSTS writer | ✓ | — | — | Header writer logic |
| P27 | Public HTTPS HSTS/certificate | — | — | ✓ | Browser trusts and pins policy |
| P28 | Public HTTP → HTTPS redirect | — | If app-handled | ✓ | Canonical `Location`/host |
| P29 | App proxy prefix rewrite | — | If applicable | ✓ | Right chain/route matched |
| P30 | URL double slash/semicolon | ✓ if allowed | ✓ | ✓ via ingress | No auth bypass |
| P31 | Encoded slash/backslash | ✓ if allowed | ✓ | ✓ via ingress | No path-matcher bypass |
| P32 | Invalid header control chars | Insufficient | ✓ | ✓ via proxy | Parser/firewall not bypassed |
| P33 | JSON body media types | ✓ | ✓ | Optional | Proper JSON contract |
| P34 | Large body / max size | ✓ codec | ✓ | ✓ via ingress | Oversized payloads rejected |
| P35 | Streaming flush/disconnect | Partial | ✓ | ✓ if browser | Proper cancellation/cleanup |
| P36 | Mock JWT principal/scopes | ✓ | — | — | Accurate authorization |
| P37 | Signed JWT expiry/signature | — | ✓ | Optional | Real decoder rejects bad tokens |
| P38 | Session cookie `SameSite`/`Secure` | Partial | Partial | ✓ | Valid browser cookie policy |
| P39 | Cross-pod session/CSRF | — | ✓ multi-pod | ✓ | Session tokens never lost |
| P40 | 401/403/zero side effects on retry | ✓ | ✓ | ✓ if needed | No unauthorized orders created |
| P41 | Static shared test data isolation | ✓ | ✓ | Optional | Test order never changes outcomes |
| P42 | API vs browser multi-chain | ✓ | ✓ | ✓ if SPA | 401 API, 302 browser per config |
| P43 | CDN/WAF responds before app | — | — | ✓ | Correct header owner |
| P44 | Real OAuth2 login/session/logout | Limited mock UI | ✓ via test IdP | ✓ | Cookies, state/nonce/CSRF valid |

### 21.1. Release-Blocking Regression "Red Flags"

- Tokenless browser POST executes business logic on a cookie-authenticated route.
- Real anonymous requests access protected resources despite mock returning 401.
- Bearer-only APIs fall into form-login fallback or vice versa unintentionally.
- Credentialed CORS grants ACAO to an untrusted origin.
- Redirect `Location` accepts unvalidated input, leaks attacker/internal hosts, or downgrades HTTPS.
- Encoded/unnormalized URLs bypass Security matchers or object-level authorization.
- Public HTML loses required CSP/HSTS, or browsers receive cookies lacking security flags.
- Live tests pass against the wrong server/port, or mock helpers are cited as proof of real JWT/CSRF signature verification.

### 21.2. Choose Test Tiers by Question, Not by "Maximum Weight"

Not every test needs a full browser: unit and mocked tests are fast and pinpoint logic bugs clearly, paired with **targeted live HTTP tests** verifying mock assumptions. TLS, CDN, and browser rules outside localhost require dedicated staging checks. A clean CI pipeline structure:

```text
Stage 1: unit + WebTestClient mock (fast)
Stage 2: @SpringBootTest(RANDOM_PORT) (HTTP/security/CSRF)
Stage 3: Testcontainers Redis/R2DBC/JWT issuer integration
Stage 4: HTTPS staging/browser/ingress smoke checks
```

When Stage 2 disagrees with Stage 1, never blindly tweak expectations—inspect request inputs, active profiles, filter ordering, and response owners. When Stage 4 disagrees with Stage 2, inspect topology, cookies, CORS, CSP, redirects, and TLS first.

## 22. Practice Exercises Comparing Mock and Live HTTP

### Exercise 1 — Confirming WebFlux Is Active

Create an app with only `spring-boot-starter-webflux` and `spring-boot-starter-security`. Safely log the application type (no secrets) and use `ServerHttpSecurity`/`SecurityWebFilterChain`. In an **experimental branch**, add `spring-boot-starter-web` to observe how Boot switches the web application type to Servlet. Explain why `MockMvc` tests never prove WebFlux `WebFilter`s ran.

### Exercise 2 — One Marker Filter in Two Test Modes

Using `DiagnosticWebFilter` from Section 6.3, write one `bindToApplicationContext` test and one `RANDOM_PORT` test calling `GET /public/ping`, asserting 200, `pong`, `X-Demo-Filter: visited`, and `nosniff`. Why is asserting the marker only in mock insufficient to prove the filter runs in the real HTTP server?

### Exercise 3 — Mock Authentication vs Real HTTP Basic

Mock: `mutateWith(mockUser("alice"))` on `GET /secure/whoami` returns Alice; anonymous baseline returns 401. Live: valid HTTP Basic Alice returns Alice, wrong password returns 401, valid Basic Bob returns Bob. Note which tests check authorization and which test authentication providers/credentials.

### Exercise 4 — Tokenless POST Must Have Zero Side Effects

Mock: Alice `mockUser` POST without `csrf()` gets 403 and ledger 0; with `csrf()` gets 201. Live: valid Basic POST without CSRF still gets 403 and ledger 0. Explain why mock positive tests do not verify the token repository.

### Exercise 5 — Real `WebSession` Token Round-Trip

Call `GET /csrf` over `RANDOM_PORT`, capture the `SESSION` cookie and `CsrfPayload`, and POST `/secure/orders` with Basic + cookie + actual header. Test omitting the cookie, omitting the header, and using another session's token, asserting rejected requests leave the ledger at 0. Do not use `csrf()` in this suite.

### Exercise 6 — XOR/BREACH and Exposed Tokens

Call `GET /csrf` twice with the same `SESSION` cookie and compare exposed tokens on your version. Do not assert the two masked strings are equal; instead submit each returned token in a same-session POST and observe behavior. Explain the difference between raw expected tokens in the repo and exposed tokens from the handler.

### Exercise 7 — Preflight Running Ahead of Marker and Security

Send OPTIONS `/secure/orders` with an allowlisted Origin and `Access-Control-Request-Method: POST` in both mock and live. Assert 200 + ACAO, no Basic/session needed, no `X-Demo-Filter`, and ledger 0. Send a bare OPTIONS missing Origin/ACRM and explain why it proceeds to Security like a normal request.

### Exercise 8 — Disallowed CORS Origins

Send preflights from `https://attacker.example`. Verify neither mock nor live grants ACAO (typically 403 in the fixture). Then test through a staging ingress you own to verify the CDN/WAF does not emit duplicate ACAO or open wildcard credentials. Never treat CORS as authentication.

### Exercise 9 — Actual POST After Preflight

Verify preflight 200 followed by an actual POST missing CSRF returning 403. Add Basic + `SESSION` + valid token to get 201. Write a short note separating **origin permission**, authentication, and CSRF, and why all three need independent tests.

### Exercise 10 — Controller Redirects and HTTPS

Verify `GET /public/redirect` returns 303 `Location: /public/ping` in mock and live, then GET the target separately. On HTTPS staging, verify HTTP → HTTPS redirects from edge or Security (if enabled), HSTS on HTTPS, and absence of internal hostnames—without auto-following on the initial 3xx assertion.

### Exercise 11 — Testing URL Normalization Without Bypassing Security

Use benign unusual paths like double slashes and semicolons against a test-owned server. Compare `WebTestClient`'s URI builder with `curl --path-as-is`, recording status, marker, and response owner. Never weaken Spring's firewall just to force a uniform status code; preserve the invariant that anonymous callers never reach protected resources or trigger side effects.

### Exercise 12 — Missing Handler vs Parser/Firewall Rejection

Compare a canonical URL with no controller, a malformed HTTP request rejected by the parser, a request rejected by the CORS filter, and a request rejected by CSRF. Build a table of status, `X-Demo-Filter`, `Content-Type`, ACAO, and side effects. Explain why a standalone "404" does not imply Security was bypassed.

### Exercise 13 — Streaming and Buffering

Create a `Flux<String>` endpoint emitting Server-Sent Events. Test with `StepVerifier`, mock `WebTestClient`, and live HTTP over Reactor Netty. Test client cancellation and slow consumers in a test environment, verifying cleanup and confirming no principal leaks across independent subscriptions. Distinguish wire chunks from publisher emissions.

### Exercise 14 — Test Client State Isolation

In the live suite, build a `WebTestClient` with a default Basic header for Alice alongside an anonymous baseline client. Call the same URL expecting Alice 200 and anonymous 401. Test a cookie jar holding an old `SESSION` and confirm negative CSRF tests do not accidentally reuse prior sessions. Never share credentialed clients across test classes.

### Exercise 15 — Staging Reverse Proxy Rewrites

Ingress exposes `/gateway/secure/whoami` while the app receives `/secure/whoami`. Compare mock internal paths, `RANDOM_PORT` internal paths, and public HTTPS paths, verifying security matchers, cookie `Path`, `Location`, and HSTS. Reproduce a broken strip-prefix config in an isolated test environment to see why routes and statuses diverge from mock.

### Exercise 16 — Multi-Pod Session Sharing

Run two WebFlux instances sharing a Redis/Spring Session test container; force `GET /csrf` to pod A and POST with S1/token to pod B. Compare against two pods with isolated in-memory stores. Add logout/session invalidation and rolling-deploy smoke tests without printing raw sessions or tokens into artifacts.

### Exercise 17 — Shared Contract Helpers

Apply `SharedHttpContracts.assertPublicPing`/`assertAnonymousDenied` to both mock and live suites. Add shared contracts for allowlisted CORS preflights and redirects. Keep separate tests for mock auth vs real HTTP Basic, explaining why `mockUser()`/`csrf()` cannot be shared onto TCP clients.

### Exercise 18 — Layered CI Pipeline

Design a pipeline running the mock suite on every push, the `RANDOM_PORT` suite with Redis/R2DBC Testcontainers on merge requests, and HTTPS staging browser smoke checks post-deploy. Measure false-positive rates, runtime, fault localization, and cross-test leakage. Verify test-order independence and parallel workers once namespace isolation is in place.

## 23. Checklist for Building a WebFlux HTTP Protection Test Suite

- [ ] Runtime confirmed as **Reactive WebFlux**; never misusing Servlet `HttpSecurity`/`CorsFilter`/`MockMvc`.
- [ ] Spring Framework, Security, Boot, and test dependencies aligned via the BOM.
- [ ] Mock and live suites share the same application classes, active profiles, and Security policies when comparing behavior.
- [ ] Mock tests use `bindToApplicationContext(context).apply(springSecurity())` to load real context WebFilters.
- [ ] `bindToController` and `@WebFluxTest` slices are not assumed to include all custom filters/security chains automatically.
- [ ] Live tests use `@SpringBootTest(RANDOM_PORT)` or `bindToServer`, avoiding stale fixed-port collisions.
- [ ] Correct Boot 3.5 vs Boot 4 package chosen for `@AutoConfigureWebTestClient`.
- [ ] Global `WebFilter` ordering is kept distinct from internal `SecurityWebFiltersOrder` / `SecurityWebFilterChain` ordering.
- [ ] Diagnostic markers and instrumentation exist strictly in test profiles and never leak into production.
- [ ] One clear CORS owner chosen: global ahead of Security **or** Security-managed, without unintended duplication.
- [ ] CORS OPTIONS preflights include `Origin`/`Access-Control-Request-Method` without cookies or auth.
- [ ] Positive preflights assert **ACAO, methods, and headers**, not just status 200.
- [ ] Negative origin, method, and header preflights grant no permissions outside the allowlist.
- [ ] Bare OPTIONS lacking ACRM is not mistaken for a CORS preflight.
- [ ] Actual CORS GET/POST requests still pass through authentication, authorization, and CSRF.
- [ ] Anonymous protected routes have 401/302 negative controls matching the active chain.
- [ ] Mock `mockUser()` tests authorization only, never password authentication.
- [ ] Live Basic/form/Bearer tests transmit real credentials and include invalid-credential negative cases.
- [ ] `mockJwt()` is never used in place of real JWT signature, expiry, and issuer verification.
- [ ] Mock `csrf()` has both negative and positive controls and is never set globally on the baseline client.
- [ ] Live POSTs use actual CSRF tokens and `WebSession` cookies from a GET bootstrap without mock mutators.
- [ ] Cross-session CSRF cookies/tokens are rejected under the `WebSession` repository.
- [ ] Cookie CSRF repos are tested against their actual semantics without falsely assuming `WebSession` binding.
- [ ] Side-effect counters, DB rows, and domain events stay at zero when auth or CSRF rejects a request.
- [ ] `nosniff`, explicit CSP, and cache-control headers are verified on the actual response owner.
- [ ] HSTS is tested over **HTTPS**, never demanded on plaintext HTTP.
- [ ] Redirect `Location` assertions verify scheme, host, path, and port per public contract, not just 3xx.
- [ ] Public CDN/ingress redirects, CSP, and HSTS are verified at the edge rather than inferred from localhost.
- [ ] Trusted forwarded headers match proxy boundaries; untrusted `Host`/`X-Forwarded-*` headers are ignored.
- [ ] Canonical, encoded, double-slash, and matrix-variable URLs have dedicated firewall/authorization tests.
- [ ] Unusual URLs do not demand a single hard-coded 400 if parsers or proxies legally differ.
- [ ] HTTP parser, header/body limits, streaming, timeouts, and connections have live tests where required by threat models.
- [ ] Ephemeral values (`SESSION`, CSRF tokens, `Date`, ephemeral ports, header order) are never snapshot-asserted.
- [ ] Multi-replica `WebSession` persistence is tested if production runs multiple pods or shared stores.
- [ ] Browser E2E verifies CORS, CSP, HSTS, `SameSite`, `Secure`, and Fetch credential modes.
- [ ] Client default credentials and cookies never bleed into anonymous tests.
- [ ] Singleton test ledgers reset safely and avoid parallel execution while sharing state.
- [ ] External Redis/DB cleanup targets test-owned namespaces only, never production data.
- [ ] Reactive side effects and cleanups are composed/awaited rather than fire-and-forget `subscribe()`.
- [ ] Logs and CI artifacts never expose raw CSRF tokens, JWTs, session cookies, or Basic passwords.
- [ ] Every security-sensitive route has a positive control, negative control, and side-effect assertion.
- [ ] CI runs fast mocks first, live HTTP servers second, and public staging/browser checks per topology.
- [ ] Whenever tiers disagree, request inputs, selected chains, response owners, and transport boundaries are diagnosed before changing Security config.

## 24. Official References and Further Reading

1. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — `bindToController`, `bindToApplicationContext`, `bindToServer`, mock/live setups, and assertions.
2. [Spring Framework — Reactive Core / WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html) — `HttpHandler`, `WebHandler`, Netty server adapters, filters, and reactive contracts.
3. [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html) — `MOCK`/`RANDOM_PORT`, `@AutoConfigureWebTestClient`, and server/client boundaries.
4. [Spring Boot current — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — updated Boot 4 package for `@AutoConfigureWebTestClient`, WebFlux slice/full tests.
5. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `apply(springSecurity())` and WebFlux test integration.
6. [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html) — `mockUser`, `@WithMockUser`, and principal/authority test scope.
7. [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `csrf()` test mutator and positive-control scope.
8. [Spring Security — Reactive OAuth2/JWT Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html) — `mockJwt`/`mockOidcLogin` and why they skip decoders/issuers/signatures.
9. [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — `Mono<CsrfToken>`, `WebSession` repository, and XOR/BREACH request handlers.
10. [Spring Security — WebFlux CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — cookieless preflight and running CORS ahead of authentication.
11. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`, matchers/ordering, and Reactive Security DSL.
12. [Spring Security — Reactive HTTP Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — nosniff, caching, CSP, and HTTPS HSTS.
13. [Spring Security — Reactive Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall`, and Security 6.4+ behavior.
14. [Spring Security API — WebFilterChainProxy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html) — selecting `SecurityWebFilterChain` and applying the request firewall.
15. [Spring Framework API — WebHttpHandlerBuilder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/adapter/WebHttpHandlerBuilder.html) — building WebFlux pipelines from `ApplicationContext`.
16. [Spring Framework API — WebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html) — session start/save/invalidation and lifecycle.
17. [Spring Session — Common Configurations](https://docs.spring.io/spring-session/reference/configuration/common.html) — Reactive `WebSession` ID/cookie resolvers and shared session stores.
18. [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — browser preflights, credentials, and allow-origin/headers.
19. [MDN — HSTS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security) — HTTPS-only, hostname-scoped browser policies.
20. [OWASP — CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — cookie-bound credentials, token patterns, and defense in depth.
21. [OWASP — HTTP Security Response Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html) — scope of security headers at public HTTP entry points.
22. [OWASP — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — default-deny and object/tenant-level authorization beyond URL firewalls.

## 25. Summary and Self-Assessment

**Three non-interchangeable tiers:**

1. **Mock WebFlux / `WebTestClient`**: verifies filter chains, authorization, CSRF/CORS conditions, handlers, and headers inside a loaded context; fast and diagnostic, yet lacks TCP/TLS/proxies.
2. **Real HTTP server via `RANDOM_PORT` / `bindToServer`**: verifies HTTP adapters, real authentication credentials, `WebSession` cookies/tokens, serialization/headers/redirects, parsers, and network behavior; still often local plaintext HTTP.
3. **Browser HTTPS / public staging**: verifies the full CDN/ingress/TLS path, CORS/CSP/HSTS/`SameSite`, and browser redirect/cookie rules—where local test assumptions most commonly break.

**Self-assessment questions:** Why is `bindToApplicationContext` an integration test of WebFilters yet still mock HTTP? How does `bindToController` differ? Why does `mockUser()` not test Basic passwords, and why does `csrf()` not test token/session round-trips? When can a 200 OPTIONS still be rejected by a browser? If a preflight lacks `X-Demo-Filter` while an actual GET has it, is a filter necessarily missing? Why must a tokenless POST assert both 403 and zero side effects? How do you use a `CsrfPayload` from a real server with its matching session cookie? Why is HSTS absent on local HTTP yet present on mock HTTPS schemes or public HTTPS? If a double-slash URL returns 404 from live Netty while the mock firewall returns 400, what invariant should you assert instead of forcing identical statuses? What risks do `@LocalServerPort` and `RANDOM_PORT` eliminate? When a reverse proxy strips prefixes poorly or forwarded headers are untrusted, how can authorization, `Location`, and cookies drift? And which tests across mock, live HTTP, multi-node Redis, and real browsers prove your Spring Security WebFlux app is protected across the entire request path?
