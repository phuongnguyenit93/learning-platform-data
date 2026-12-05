# Keeping Configuration, Data, and Identity Separate Across Test Cases

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Purpose:** Ensure HTTP protection tests in **Spring Security WebFlux** remain independent across configuration, data, principal, cookies, sessions, and Reactor Context. This prevents tests for CSRF/CORS/headers/CSP/HSTS, HTTP firewall, login/logout, and authorization from producing flaky results caused by state left behind by previous test cases.  
> **Reference baseline:** Java 17+, Spring Security 6.5/7.x, Spring Framework 6.2/7.x, Spring Boot 3.5/4.x, JUnit Jupiter, Reactor Test, and `WebTestClient`. Always verify package and version examples against your application's actual BOM.

## 1. When tests pass in isolation but fail in the full suite

Imagine three test cases:

```text
Test A: Alice logs in, sends POST /private/orders, creates order BOOK-01.
Test B: Bob calls GET /private/orders, expecting not to see Alice's order.
Test C: Anonymous calls GET /private/whoami, expecting 401.

Run individually:
  A PASS; B PASS; C PASS.

Run A -> B -> C:
  B sees BOOK-01 because a shared singleton repository was not reset.
  C receives "alice" because WebTestClient was mutated into an authenticated client.
```

Such a test suite can miss bugs in **tenant isolation**, **authorization**, or **session fixation**. Even worse, a POST without CSRF can pass the test because a shared client already had the `csrf()` mutator attached, or a test for an unknown CORS origin still receives headers because an earlier configuration test modified a singleton.

**Isolation (test case isolation)** does not necessarily mean restarting the entire Spring context before every `@Test`. It means:

- Each case has **controlled inputs, principal, and test data**.
- Effects from an earlier test do not alter the outcome of a subsequent test.
- There is no execution-order dependency, except for workflow scenarios modeled **within the same test**.
- Tests verify both valid conditions and **non-leakage of identity/data** across request, session, and tenant boundaries.
- When running in parallel, test cases do not read or write shared state that can corrupt results.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the scopes of `ApplicationContext`, singleton beans, database/cache data, `WebSession`, Reactor `Context`, and `WebTestClient`.
2. Choose `@ActiveProfiles`, `@TestPropertySource`, `@DynamicPropertySource`, `@DirtiesContext`, and bean overrides for the right purpose.
3. Write WebFlux security tests using `mockUser()`, `mockJwt()`, `@WithMockUser`, or real HTTP credentials without leaking principals to other requests or tests.
4. Build a fresh `WebTestClient` fixture per test with reset test data while still safely reusing the Spring TestContext cache.
5. Partition data by user/tenant/test namespace and keep session cookies and CSRF tokens independent.
6. Test `ReactiveSecurityContextHolder` at the publisher level with Reactor `contextWrite`/`StepVerifier`, rather than relying on Servlet `SecurityContextHolder` ThreadLocal.
7. Recognize the limits of `@Transactional` rollback with R2DBC, real-port servers, and external systems.
8. Organize Testcontainers, Redis/Spring Session, time/clock, and external side effects so tests remain deterministic under parallel CI execution.
9. Design a positive/negative matrix to catch faulty behavior across authentication, authorization, CSRF, CORS, headers, and sessions.

## 2. Five boundaries that must remain independent

| Boundary | State that can leak | Isolation approach | Symptom of a broken test |
| --- | --- | --- | --- |
| **Configuration** | Active profiles, SecurityWebFilterChain, CORS origins, HTTP headers, bean overrides | Clear test class/context config, `@TestPropertySource`/`@ActiveProfiles`, sensible test context caching | One test alters the security policy of a later test |
| **Business data** | Singleton map, database rows, R2DBC repo, Redis keys, Kafka events | Deterministic reset or unique test namespace/tenant, scoped cleanup | Bob sees Alice's data from another test case |
| **Identity** | `Authentication`, roles, JWT claims, mock principal | Request-scoped `mutateWith`, clearly scoped `@WithMockUser`, Reactor Context | Anonymous request is treated as Alice |
| **HTTP/browser state** | `SESSION`/`XSRF-TOKEN` cookies, CSRF header, default Authorization header, request cache | Separate client/cookie jar, fresh bootstrap, do not mutate shared base client | POST without token still passes |
| **Time/external systems** | Redis TTL, message queue, scheduled task, cache, mock invocation, virtual clock | Fake clock, isolated container/topic/key prefix, deterministic awaiting | Suite occasionally fails due to delayed events |

Simply "resetting one bean" does not mean everything is isolated. For instance, resetting the database while still using a client with a default `Authorization: Bearer alice` header can make anonymous tests wrong. Conversely, rebuilding `WebTestClient` in every test while all tests still query the same Redis database with prefix `orders:` is still not data-isolated.

### 2.1. Lifecycle diagram of a Reactive test

```text
JUnit @Test instance
       |
       +-- Spring TestContext cache
       |    +-- ApplicationContext (may be reused across tests)
       |    +-- singleton beans / WebFilters / SecurityWebFilterChain
       |
       +-- @BeforeEach
       |    +-- reset test-only data or allocate unique namespace
       |    +-- create baseline WebTestClient
       |
       +-- request #1
       |    +-- WebTestClient + request-specific mockUser("alice")
       |    +-- ServerWebExchange + Reactor Context + WebSession S1
       |
       +-- request #2
       |    +-- anonymous/bob WebTestClient (carries no state from #1)
       |    +-- separate ServerWebExchange + Reactor Context/session
       |
       +-- Assertions: status + principal + body + side effects
       |
       +-- Cleanup/AfterEach (wait for async work to finish)
```

**Key invariant:** separating the *test instance* does not automatically separate *singleton beans* or the *database*. JUnit Jupiter typically creates a new test instance per method, yet Spring may cache and reuse the same `ApplicationContext`/singleton beans.

### 2.2. How this lesson differs from earlier CSRF/CORS/WebFlux lessons

A test verifying that `POST /orders` without CSRF returns 403 tests **request-level security behavior**. This lesson asks an additional question: if an earlier test sent a POST with `mockUser("alice")` and `csrf()`, is the next test guaranteed to start with a **clean client and clean data**? If two WebSessions S1/S2 share Redis, are they truly free from accidentally sending the wrong `SESSION` cookie? If CORS config changes between two test classes, are they mistakenly reusing a cached `ApplicationContext` under an old key?

The goal is not to repeat every detail of CSRF/CORS, but to establish **fixture and assertion discipline** so HTTP protection tests are trustworthy.

## 3. Three testing tiers and their isolation limits

| Tier | Loaded configuration | Test identity | Data and state |
| --- | --- | --- | --- |
| Unit Reactor/Service | Possibly no Spring context | `ReactiveSecurityContextHolder.withAuthentication(...)` | Local objects / test-instance data |
| Mock WebFlux integration | `bindToApplicationContext(context).apply(springSecurity())` | `mockUser`/`mockJwt`, mock session | Spring singleton/context often shared, request exchange is separate |
| Full HTTP `RANDOM_PORT` | Real server and full Spring context | Basic/form/JWT/session **over real HTTP** | DB/Redis/containers may be shared across tests |

Do not use `WebTestClient.bindToController` to infer that the full Spring Security WebFilters ran. Conversely, `@SpringBootTest` does not automatically open a TCP port; only `webEnvironment=RANDOM_PORT`/`DEFINED_PORT` starts an HTTP server in the appropriate configuration.

A sound test isolation strategy:

1. Unit tests for pure mappers, token parsers, and Reactor Context.
2. Mock WebFlux integration tests for authorization rules, CSRF, CORS, and header writers — fast, with request-scoped principal isolation.
3. Live HTTP tests for session cookies, auth/login/logout, issuer/JWT decoder behavior, and persistence.
4. Browser HTTPS smoke tests for `SameSite`, CSP, HSTS, cross-origin requests, and reverse proxy behavior.

## 4. Fixture versions and dependencies

Examples use **Java 17+** and a Spring Boot BOM compatible with the chosen Spring Security/Framework line:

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

If the project uses Maven:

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

Boot 4 organizes test starters by stack and changes packages for some test annotations. Pure Spring `@SpringJUnitConfig` examples do not depend on Boot; when using `@WebFluxTest` or `@AutoConfigureWebTestClient`, choose imports matching your Boot line and test starter:

```java
// Spring Boot 3.x:
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;

// Spring Boot 4.x:
// import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
```

Do not copy both imports into the same class. `spring-security-test` must match the same version line as `spring-security-web`/`spring-security-config` so test helpers do not diverge from production APIs.

To inspect your project's dependencies:

```bash
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./mvnw dependency:tree -Dincludes=org.springframework.security
```

On Windows, use the `gradlew.bat` or `mvnw.cmd` wrapper. These commands are for hands-on practice, not build output already executed at STEP 4.

## 5. Building a WebFlux fixture with principal-scoped data

To demonstrate how a request can have valid authentication yet still read the wrong data, we build a controller that reads the **current request's** principal, stores orders by username, and verifies no side effects occur when a request is rejected.

### 5.1. Shared in-memory store deliberately exposing the risk

```java
package com.example.reactiveisolation;

import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;

public final class InMemoryOrders {
    private final ConcurrentHashMap<String, CopyOnWriteArrayList<String>>
        byOwner = new ConcurrentHashMap<>();

    public void add(String owner, String sku) {
        byOwner.computeIfAbsent(
            owner, ignored -> new CopyOnWriteArrayList<>()
        ).add(sku);
    }

    public List<String> list(String owner) {
        List<String> rows = byOwner.get(owner);
        return rows == null ? List.of() : List.copyOf(rows);
    }

    public int totalCount() {
        return byOwner.values().stream()
            .mapToInt(List::size).sum();
    }

    public void clearForTests() {
        byOwner.clear();
    }
}
```

This store **is a singleton bean** when registered in a Spring context, meaning it persists across multiple `@Test` methods whenever the context is cached. `ConcurrentHashMap` only makes operations structurally thread-safe; it does **not** automatically reset data or enforce multi-tenant business logic. Never use this store for production persistence.

### 5.2. Controller that actually reads the principal from the request

```java
package com.example.reactiveisolation;

import java.security.Principal;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
public class IsolationController {

    public record CreateOrder(String sku) {}

    private final InMemoryOrders orders;

    public IsolationController(InMemoryOrders orders) {
        this.orders = orders;
    }

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/private/whoami")
    public Mono<String> whoami(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }

    @GetMapping("/private/orders")
    public Mono<List<String>> myOrders(Mono<Principal> principal) {
        return principal.map(p -> orders.list(p.getName()));
    }

    @PostMapping("/private/orders")
    public Mono<ResponseEntity<Void>> createOrder(
            Mono<Principal> principal,
            @RequestBody Mono<CreateOrder> request) {

        return Mono.zip(principal, request)
            .doOnNext(tuple ->
                orders.add(
                    tuple.getT1().getName(),
                    tuple.getT2().sku()
                )
            )
            .thenReturn(
                ResponseEntity.status(HttpStatus.CREATED)
                    .<Void>build()
            );
    }

    @GetMapping("/admin/count")
    public Mono<Integer> totalCount() {
        return Mono.fromSupplier(orders::totalCount);
    }
}
```

Here the principal is the `Mono<Principal>` of the **request being processed**. Do not store `Principal` or `Authentication` in static fields, singleton fields, or reused `ThreadLocal` variables; doing so can cause Alice to read Bob's data when a Reactive chain switches threads.

`Mono.zip(principal, request)` adds an order only if both the principal and the request body emit, then returns 201. The tests send valid JSON payloads (for example `{"sku":"BOOK-01"}`). Real production endpoints must validate payloads; this lesson focuses on isolation.

### 5.3. WebFlux infrastructure and Spring Security chain

```java
package com.example.reactiveisolation;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class IsolationWebConfig {

    @Bean
    InMemoryOrders orders() {
        return new InMemoryOrders();
    }

    @Bean
    IsolationController controller(InMemoryOrders orders) {
        return new IsolationController(orders);
    }
}
```

```java
package com.example.reactiveisolation;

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
public class IsolationSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .pathMatchers("/private/**").authenticated()
                .anyExchange().denyAll()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}fixture-only")
                .roles("USER").build(),
            User.withUsername("bob")
                .password("{noop}fixture-only")
                .roles("USER").build(),
            User.withUsername("admin")
                .password("{noop}fixture-only")
                .roles("ADMIN").build()
        );
    }
}
```

Protection rule chain:

- `/public/**` can be called anonymously.
- `/private/**` requires authentication; POST requests require **CSRF** by default.
- `/admin/**` requires `ROLE_ADMIN`, not merely authenticated status.
- All other paths are denied via `denyAll()`.

`{noop}` passwords are for fixtures only, **never** for production. `@EnableWebFlux` fits a plain Spring Test context; in a Spring Boot app that already auto-configures WebFlux, do not add it arbitrarily because doing so can alter defaults.

## 6. A fresh baseline `WebTestClient` for each test

### 6.1. Test class that never mutates the base client after creation

```java
package com.example.reactiveisolation;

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
    IsolationWebConfig.class,
    IsolationSecurityConfig.class
})
class IsolatedRequestsTest {

    @Autowired ApplicationContext applicationContext;
    @Autowired InMemoryOrders orders;

    private WebTestClient base;

    @BeforeEach
    void setUp() {
        // Safe when test class runs sequentially and only this fixture uses the store.
        orders.clearForTests();

        // A baseline client with no auth, no default cookies/headers.
        base = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // Place the @Test methods from sections 7-9 below inside this class.
}
```

`@BeforeEach` runs before every method, yet **`ApplicationContext` may still be reused** from cache. `orders.clearForTests()` is **only appropriate** because the singleton fixture is owned by this test class and the suite runs sequentially. If two tests run in parallel or another class also uses the store, clearing mid-flight can wipe data belonging to an in-flight request.

### 6.2. Do not overwrite the `base` variable with a principal-bound client

Wrong pattern:

```java
@Test
void leakingAuthClientBetweenRequestsIsAnAntiPattern() {
    // Not recommended:
    base = base.mutateWith(mockUser("alice").roles("USER"));
    // From here on, base is no longer the anonymous baseline.
}
```

The pattern above does not necessarily leak into **another test method** if `@BeforeEach` always rebuilds `base`; however, it leaks into **subsequent requests within the same test** and can leak across tests if `base` is static/shared or setup is skipped. Prefer:

```java
WebTestClient alice = base.mutateWith(
    mockUser("alice").roles("USER")
);
WebTestClient bob = base.mutateWith(
    mockUser("bob").roles("USER")
);

// base stays anonymous; alice/bob are used locally.
```

Do not put `alice`/`bob` into a singleton holder or static field. These clients are only for **mock HTTP testing**; `mockUser` does not create a real login session.

### 6.3. When is cleanup in `@AfterEach` needed?

`@BeforeEach` resets state so tests start from baseline; `@AfterEach` is useful to ensure no in-flight tasks/events remain and to delete test-owned data before another class runs. If cleanup fails, the suite should fail loudly rather than swallowing exceptions. For external services:

- Delete only keys/rows carrying that case's **test namespace** or tenant prefix.
- Never run `FLUSHALL` on a shared dev/staging Redis instance.
- Never truncate tables outside a dedicated test container.
- Never clean up with fire-and-forget background `subscribe()` and immediately exit the test.

## 7. Every HTTP request must have an explicit principal

### 7.1. Anonymous requests must not inherit privileges from an earlier test

```java
@Test
void anonymousRequestIsNotAliceEvenAfterAliceRequest() {
    base.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/private/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    // Same test, using the unmutated baseline client.
    base.get().uri("/private/whoami")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

This is a crucial **negative control**. Asserting only that Alice gets 200 does not prove identity isolation; running an anonymous request right after Alice detects reused clients, default headers, or shared sessions.

### 7.2. Alice and Bob must not see each other's principals

```java
@Test
void aliceAndBobSeeDifferentNamesWithoutClientLeakage() {
    WebTestClient alice = base.mutateWith(
        mockUser("alice").roles("USER"));
    WebTestClient bob = base.mutateWith(
        mockUser("bob").roles("USER"));

    alice.get().uri("/private/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    bob.get().uri("/private/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("bob");
}
```

In another application using a custom principal type or OAuth2 `sub` claim, do not substitute a simple username and assume the entire tenant policy is tested. Still, the **request-scoped identity** mechanism remains the same.

### 7.3. ADMIN privileges must not leak to USER or anonymous

```java
@Test
void roleForOneRequestDoesNotElevateAnother() {
    base.mutateWith(mockUser("admin").roles("ADMIN"))
        .get().uri("/admin/count")
        .exchange()
        .expectStatus().isOk();

    base.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/admin/count")
        .exchange()
        .expectStatus().isForbidden();

    base.get().uri("/admin/count")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

With the HTTP Basic-only fixture in section 5, an anonymous protected request returns 401 by default; with form login it may return 302. **Assert status codes according to the configured authentication entry point**, rather than assuming 401 for every application.

### 7.4. Do not use a class-level `@WithMockUser` default if anonymous tests are needed

A test class annotated with:

```java
@WithMockUser(username = "alice")
class AllAuthenticatedTests { /* ... */ }
```

injects default authentication into **every test** when test listeners apply. This can cause an "anonymous" test in that class to silently run as Alice. For security suites requiring multiple identities, prefer **method-level** annotations or request-specific `mutateWith`.

If a class-level default is genuinely needed, `@WithAnonymousUser` on a method can override it per Spring Security Test. For Reactive method-security publishers, listeners must include `ReactorContextTestExecutionListener` per Spring Test support; do not assume the annotation propagates over a live HTTP network call.

## 8. Per-user data: test both the data store and access control

### 8.1. Alice creates data, Bob does not see Alice's data

```java
import org.springframework.http.MediaType;

@Test
void ordersAreScopedToAuthenticatedOwner() {
    WebTestClient alice = base.mutateWith(
        mockUser("alice").roles("USER"));
    WebTestClient bob = base.mutateWith(
        mockUser("bob").roles("USER"));

    alice.mutateWith(csrf())
        .post().uri("/private/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new IsolationController.CreateOrder("BOOK-01"))
        .exchange()
        .expectStatus().isCreated();

    alice.get().uri("/private/orders")
        .exchange()
        .expectStatus().isOk()
        .expectBodyList(String.class)
        .contains("BOOK-01");

    bob.get().uri("/private/orders")
        .exchange()
        .expectStatus().isOk()
        .expectBodyList(String.class)
        .hasSize(0);

    assertEquals(1, orders.totalCount());
}
```

Note: Bob not seeing `BOOK-01` proves the controller filters data by principal, **not** that all IDOR vulnerabilities are blocked. In production, you must also test endpoints like `GET /orders/{id}` and `DELETE /orders/{id}` to ensure Bob cannot act on Alice's resource ID.

### 8.2. A POST missing CSRF must not create data

```java
@Test
void forbiddenPostDoesNotPolluteNextTestData() {
    base.mutateWith(mockUser("alice"))
        .post().uri("/private/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new IsolationController.CreateOrder("BAD"))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, orders.totalCount());
}
```

Testing only valid POSTs is insufficient. Always verify **zero side effects** when CSRF or authorization rejects a request; if rows or queue messages still appear, filter ordering or business transaction boundaries are broken.

### 8.3. Leftover data from earlier tests causes false positives and false negatives

If `orders.clearForTests()` were omitted, an earlier test creating `BOOK-01` could make:

```java
assertEquals(1, orders.totalCount());
```

pass even when the current test's handler **never created an order**. Conversely, a test expecting an empty store could fail because of an unrelated earlier test. Therefore, the prerequisite is a **clean explicit baseline**, not merely "an end count that looks plausible."

### 8.4. Better than global reset: per-case namespaced data

When tests must run in parallel, avoid having every test share the `alice` key in a shared singleton store. An improved approach:

```text
test-run=run-21, test-case=case-A, tenant=tenant-A
key: test:run-21:case-A:orders:tenant-A:alice

test-run=run-21, test-case=case-B, tenant=tenant-B
key: test:run-21:case-B:orders:tenant-B:alice
```

Generate the namespace from `UUID.randomUUID()` or a unique deterministic name per test method/run. **Do not merely change the mock username** if application authorization derives the tenant from a JWT claim or another header; the namespace must flow through the real query and persistence boundary.

## 9. `WebTestClient` is not an automatically safe cookie jar or session

### 9.1. Do not mutate the baseline with `defaultHeader` or `defaultCookie`

A subtle mistake:

```java
@Test
void unsafeClientMutationExample() {
    WebTestClient alice = base.mutate()
        .defaultHeader("Authorization", "Bearer alice-test-token")
        .defaultCookie("SESSION", "alice-session")
        .build();

    // alice is strictly for this intended test.
    // DO NOT assign "base = alice" or store the client in a static field.
}
```

In Java, `mutate()` creates a builder for a new client, yet **if you overwrite `base` or reuse a client configured with default headers**, subsequent requests automatically send unintended Authorization or Cookie headers.

Good pattern:

```java
WebTestClient authenticated = base.mutate()
    .defaultHeader("Authorization", "Bearer scoped-fixture-token")
    .build();

// anonymous still uses base:
base.get().uri("/private/whoami") /* ... */;
```

This snippet illustrates **how to scope client configuration**, not that a fake Bearer token will authenticate. The fixture in section 5 uses HTTP Basic, so a manually set Bearer header does not authenticate a user; use `mockUser()` for mock requests or real credentials over HTTP when appropriate.

### 9.2. Things that can sit in "defaults" unnoticed by a test

| Configuration site | Dangerous value if reused | Safe alternative |
| --- | --- | --- |
| `WebTestClient.defaultHeader(...)` | `Authorization`, `Origin`, `X-CSRF-TOKEN` | Build a local client scoped to one scenario |
| `WebTestClient.defaultCookie(...)` | `SESSION`, `XSRF-TOKEN` | Separate session fixture/cookie jar |
| Client filters | Automatically attach Basic/Bearer credentials | Never attach to the anonymous baseline |
| `mutateWith(mockUser())` | Test principal or roles | Call on `base` and keep returned client local |
| `mutateWith(csrf())` | Request mocked as having valid CSRF | Apply only to matching positive controls |
| `mutateWith(mockJwt())` | Mocked JWT claims/scopes | Do not use to test JWT signature/expiry |
| Shared cookie store/custom client | Previous session auto-sent | Reset/swap client, create separate browser contexts |

Do not assume creating a new `WebTestClient` **automatically clears server-side state**. It only reduces client-side default config/cookie leakage; data in Redis, databases, or `WebSession` stores remains until properly cleaned up or invalidated.

### 9.3. A mock auth principal does not become a real WebSession authentication

`SecurityMockServerConfigurers.mockUser(...)` attaches authentication to the **mock ServerWebExchange**. It does not run:

- HTTP Basic password verification through an authentication provider,
- Form login success handlers or session fixation protection,
- JWT signature/issuer/audience decoder checks,
- OAuth2 authorization-code grants,
- Browser cookie acceptance rules.

Thus `mockUser` identity isolation is great for **authorization behavior**, whereas login/logout session lifecycle tests require real HTTP requests and session cookies.

## 10. CSRF tokens and session cookies must never mix across test cases

### 10.1. Each bootstrap yields a bound session/token pair

In WebFlux, `WebSessionServerCsrfTokenRepository` is the common default. A GET endpoint that reads `Mono<CsrfToken>` from `ServerWebExchange` and actually subscribes to the publisher issues the expected token into the `WebSession`:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public record CsrfEnvelope(String headerName, String token) {}

@GetMapping("/public/csrf")
public Mono<ResponseEntity<CsrfEnvelope>> csrf(
        ServerWebExchange exchange) {
    Mono<CsrfToken> source =
        exchange.getAttribute(CsrfToken.class.getName());
    if (source == null) {
        return Mono.error(new IllegalStateException(
            "CSRF filter not active for this request"));
    }
    return source.map(t -> ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(new CsrfEnvelope(t.getHeaderName(), t.getToken())));
}
```

**This snippet belongs inside a suitable `@RestController`**, not as a top-level Java method. To test round-trips, add the endpoint to the fixture in a test variant. With the default WebSession repository context, the session cookie is usually named `SESSION`, though Spring Session or custom resolvers can change it.

### 10.2. Request #1: bootstrap S1/token1, request #2: bootstrap S2/token2

```java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

record BrowserSession(
    String cookieName, String cookieValue,
    String headerName, String csrfToken
) {}

BrowserSession freshSession(WebTestClient anonymousClient) {
    EntityExchangeResult<CsrfEnvelope> result =
        anonymousClient.get().uri("/public/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(CsrfEnvelope.class)
            .returnResult();

    CsrfEnvelope t = result.getResponseBody();
    org.junit.jupiter.api.Assertions.assertNotNull(t);

    ResponseCookie cookie =
        result.getResponseCookies().getFirst("SESSION");
    org.junit.jupiter.api.Assertions.assertNotNull(cookie);

    return new BrowserSession(
        cookie.getName(), cookie.getValue(),
        t.headerName(), t.token());
}
```

With a **baseline mock `WebTestClient` having no default cookies**, each `freshSession(base)` call sends no prior cookie and therefore creates an independent session once the token is generated and saved. If using an HTTP client with an automatic cookie jar, create a separate jar/context or clear the cookie store before the second bootstrap.

### 10.3. S1/T1 must not authorize a CSRF request for S2

```java
@Test
void csrfTokensMustNotCrossWebSessions() {
    BrowserSession a = freshSession(base);
    BrowserSession b = freshSession(base);

    org.junit.jupiter.api.Assertions.assertNotEquals(
        a.cookieValue(), b.cookieValue());

    WebTestClient alice = base.mutateWith(
        mockUser("alice").roles("USER"));

    // Do not use the csrf() helper: test the real repo/handler.
    alice.post().uri("/private/orders")
        .cookie(b.cookieName(), b.cookieValue())
        .header(a.headerName(), a.csrfToken())
        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
        .bodyValue(new IsolationController.CreateOrder("CROSS"))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, orders.totalCount());
}
```

This tests the **WebSession repository**. If the app uses `CookieServerCsrfTokenRepository`, the expected token is read from the CSRF cookie and is **not bound by default to a server-side WebSession** the way WebSession repo is; do not apply the wrong invariant to a different repository.

### 10.4. Positive control within the same session

```java
@Test
void matchingCookieAndCsrfTokenAreAccepted() {
    BrowserSession browser = freshSession(base);

    base.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/private/orders")
        .cookie(browser.cookieName(), browser.cookieValue())
        .header(browser.headerName(), browser.csrfToken())
        .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
        .bodyValue(new IsolationController.CreateOrder("OK"))
        .exchange()
        .expectStatus().isCreated();

    assertEquals(1, orders.totalCount());
}
```

Preserve **the real application's hostname/scheme/path policy**; mock requests can attach cookies that real browsers would withhold due to `Secure/SameSite/Domain/Path`. HTTPS browser tests are therefore still essential.

### 10.5. Tokens across two GETs may differ because of XOR/BREACH masking

Spring Security 6.x/7.x WebFlux defaults to `XorServerCsrfTokenRequestAttributeHandler`, adding randomness to the exposed token even when the underlying raw expected token in the same WebSession has not changed. **Do not** assert that two exposed token values "must be equal" to prove session isolation.

Proper checks:

- S1 and S2 have distinct session IDs in the fixture.
- S1's token paired with S2's cookie is rejected.
- S2's token paired with S2's cookie succeeds.
- Zero orders are written in the negative case.

When using cookie-based SPA tokens, verify the raw cookie and the masked/header handler separately. Never disable CSRF just to make tests pass.

## 11. Cached `ApplicationContext` — a silent source of configuration leaks

The Spring TestContext Framework **caches `ApplicationContext` instances across tests and classes sharing equivalent context configuration keys**. This static cache within the JVM/test suite reduces startup overhead for WebFlux/Security beans, while preserving **unreset singleton state**.

### 11.1. Components of the context cache key

Per the Spring Framework TestContext reference, the cache key can depend on:

- `@ContextConfiguration` classes/locations, initializers, and loader.
- `@ActiveProfiles`.
- `@TestPropertySource` properties/locations.
- `@DynamicPropertySource` and context customizers.
- Bean overrides such as `@MockitoBean`/`@MockitoSpyBean`.
- Context hierarchy, parent, and resource base path.

Consequently, **two classes with identical config** may share one context/singletons; **two classes with differing profiles/test properties** typically get separate contexts based on cache key. Do not assume "every class gets a fresh context," nor assume "`@DirtiesContext` on class A always affects only class A."

### 11.2. Context cache != HTTP request cache

`WebTestClient.bindToApplicationContext(context)` builds fresh mock request/response objects per exchange; those exchanges are isolated, yet the context holds:

```text
SecurityWebFilterChain / HandlerMapping
singleton InMemoryOrders
singleton CacheManager
ReactiveUserDetailsService fixture
ObjectMapper / validation / config beans
ConnectionFactory / WebSession manager
```

If `InMemoryOrders` still holds test A's data, test B sees that data even with a brand-new exchange and client. That is a **data leak via a singleton bean**, not a principal leak.

### 11.3. When should `@DirtiesContext` be used?

`@DirtiesContext` marks the context as dirty; Spring closes and evicts it from cache so subsequent tests with the same config load a fresh context:

```java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringJUnitConfig(classes = {
    IsolationWebConfig.class,
    IsolationSecurityConfig.class
})
class ContextMutatingTests {
    // Use only for cases that genuinely mutate global bean state/config.
}
```

However, this is usually a **last resort**, because reloading contexts slows down the suite and complicates parallel test runs. Rather than using `@DirtiesContext` to wipe a few order rows, prefer scoped cleanup or per-test stores/namespaces.

### 11.4. Do not overuse `@DirtiesContext`

| What you want to isolate | Preferred approach | Need `@DirtiesContext`? |
| --- | --- | --- |
| A list of data in a singleton fixture | `clearForTests()` in sequential suite or per-test namespace | Rarely |
| Data rows in a test DB | Scoped cleanup, dedicated schema/DB | No |
| An HTTP session cookie | Fresh browser/client, invalidate test-owned session | No |
| Mock invocation history | Reset/clear mocks per supported lifecycle | No |
| Changing bean definitions or critical singleton policy between tests | Separate test context or context reload | Possibly |
| Each test truly needing different booted configuration | Class-level `@TestPropertySource`/`@ActiveProfiles` | Usually not |

Never use `@DirtiesContext` to "fix" a flaky test caused by delayed queue messages or uncleaned database state: a fresh context **does not wipe** state in external Kafka, Redis, or Postgres.

### 11.5. Diagnosing context cache hits and misses

You can enable Spring TestContext cache logging:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
```

Or configure the equivalent logger in tests. Goal: observe context hits/misses/reloads without logging sensitive credentials or properties. The cache has a default size limit and uses LRU eviction when exceeded; closing an in-use context during parallel execution can trigger "context no longer active" errors.

If your suite restarts the context hundreds of times, check whether per-class/per-method `@TestPropertySource`/`@MockitoBean` differences or excessive `@DirtiesContext` usage are defeating caching.

## 12. Isolating configuration via profiles and property sources

### 12.1. Do not mutate JVM system properties per `@Test`

Dangerous pattern:

```java
@Test
void changingGlobalPropertyIsUnsafe() {
    System.setProperty(
        "app.cors.allowed-origin",
        "https://temporary.example"
    );
    // The context may already exist; other tests in the same JVM see this property.
}
```

`System.setProperty` mutates **process-wide** state. An already initialized context might not rebuild config-bound beans, while code dynamically querying `Environment.getProperty()` sees the new value, creating inconsistent sources of truth. Parallel tests face immediate race conditions.

**Alternative:** configure properties per **test class/context** using `@TestPropertySource` or `@SpringBootTest(properties=...)`, never mutating JVM-global properties between methods.

### 12.2. Two test classes with distinct policies

Example of two independent test classes:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = {
    IsolationWebConfig.class,
    IsolationSecurityConfig.class
})
@TestPropertySource(properties = {
    "app.security.mode=strict",
    "app.cors.allowed-origin=https://app.example.test"
})
class StrictPolicyPropertiesTest {
    @Autowired Environment env;

    @Test
    void strictPolicyIsBoundInThisContext() {
        org.junit.jupiter.api.Assertions.assertEquals(
            "strict", env.getProperty("app.security.mode"));
    }
}
```

```java
@SpringJUnitConfig(classes = {
    IsolationWebConfig.class,
    IsolationSecurityConfig.class
})
@TestPropertySource(properties = {
    "app.security.mode=compatibility",
    "app.cors.allowed-origin=https://legacy.example.test"
})
class CompatibilityPolicyPropertiesTest {
    @Autowired Environment env;

    @Test
    void compatibilityPolicyHasOwnPropertySource() {
        org.junit.jupiter.api.Assertions.assertEquals(
            "compatibility", env.getProperty("app.security.mode"));
    }
}
```

Differing properties participate in the **cache key**, giving each class its own context. However, **the `IsolationSecurityConfig` fixture does not yet read `app.security.mode` to change Security behavior**: the tests above verify property source isolation, not that CORS/CSRF rules adapt to the property.

To test policy behavior, a bean such as `CorsConfigurationSource` or `SecurityWebFilterChain` must actually read the property (e.g., via `@Value` or `@ConfigurationProperties`) and be exercised with positive and negative requests. Never conclude the app enforces a policy just because `Environment.getProperty()` returns a string.

### 12.3. `@ActiveProfiles` isolates environment wiring, not the database

```java
import org.springframework.test.context.ActiveProfiles;

@ActiveProfiles("security-test")
@SpringJUnitConfig(classes = {
    IsolationWebConfig.class,
    IsolationSecurityConfig.class
})
class SecurityTestProfileTests {
    // Uses the test profile declared specifically for this context.
}
```

`@ActiveProfiles("security-test")` affects the environment, bean selection, and context cache key. It does **not** automatically provision a fresh database, invalidate old Redis entries, or clear static mocks. If the test profile still points at production or shared staging Redis/databases, isolation is severely broken.

### 12.4. Verify the default Security chain is not replaced by another profile bean

When multiple `SecurityWebFilterChain` beans exist under `@Profile` or `@ConditionalOnProperty`, test each explicitly:

```text
Profile security-test:
  GET /private/whoami anonymous -> 401 (Basic fixture)
  GET /admin/count Alice USER    -> 403
  POST /private/orders no CSRF   -> 403

Profile browser:
  GET protected anonymous       -> 302 /login if form login
  POST state-changing no CSRF    -> 403

Profile api:
  GET /api/** without Bearer      -> 401 (no login redirect)
```

Checking profile/environment strings alone is insufficient: request-level assertions are required to catch a test chain accidentally enabling `permitAll()` or `csrf.disable()`.

### 12.5. Do not put real secrets in `@TestPropertySource`

Avoid placing real database passwords, OAuth2 client secrets, JWT private keys, or production credentials directly in test code. Prefer ephemeral Testcontainers credentials, test-only issuers, narrowly scoped CI secret injection, and log redaction. **Test isolation is never an excuse to relax secret hygiene.**

## 13. `@DynamicPropertySource`, container ports, and the context cache

### 13.1. When to use dynamic properties

For PostgreSQL, Redis, and Testcontainers, hostnames and mapped ports are only known once containers start. Spring Framework provides a static `@DynamicPropertySource` method to register property suppliers for the context:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void configureDynamicProperties(
        DynamicPropertyRegistry registry) {
    registry.add("app.external.url", server::getBaseUrl);
}
```

Here `server` is a **lifecycle-managed test fixture object**, not a built-in Spring class. A `@DynamicPropertySource` method must be static and accept a single `DynamicPropertyRegistry`. Do not change the running external server's values across test classes while the cache reuses the same context.

### 13.2. Example: `PostgreSQLContainer` + R2DBC

When your project includes Testcontainers, the R2DBC PostgreSQL driver, and Spring Data R2DBC:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class IsolatedR2dbcIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test")
            .withUsername("test_user")
            .withPassword("test_password_only");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://"
                + POSTGRES.getHost() + ":"
                + POSTGRES.getMappedPort(5432) + "/"
                + POSTGRES.getDatabaseName()
        );
        registry.add("spring.r2dbc.username",
            POSTGRES::getUsername);
        registry.add("spring.r2dbc.password",
            POSTGRES::getPassword);
    }

    @Test
    void runAgainstDedicatedTestDatabase() {
        // Add R2DBC repository integration tests + cleanup.
    }
}
```

This is a **template** requiring R2DBC schema migrations, datasource config, and Testcontainers dependencies in the app, not a self-contained standalone test for arbitrary projects. The container DB is for tests only and never connects to real data. Testcontainers can start/stop a static container at class scope; sharing a reusable container across multiple classes requires careful lifecycle and context-cache coordination.

### 13.3. Pitfall: cached context pointing at an obsolete container port

`@DynamicPropertySource` participates in test context configuration, yet if two subclasses inherit the same method and the **dynamic supplier value changes** between them, the context cache can reuse beans holding stale values. The Spring reference notes that `@DirtiesContext` may be necessary in this **specific scenario** to rebuild the context with the updated dynamic properties.

Preferred solution: keep the container lifecycle **equal to or longer than** the lifecycle of any context using it; never stop a container while a cached context still points to its defunct mapped port.

### 13.4. Dynamic property precedence

Dynamic properties take precedence over `@TestPropertySource` in Spring TestContext. If `@TestPropertySource` specifies URL A while `@DynamicPropertySource` specifies URL B, beans can receive B. When debugging "test hits the wrong DB," check:

1. Dynamic registry suppliers.
2. Active profiles.
3. Test property sources.
4. Context reuse and container lifecycle.
5. Spring Boot `@ServiceConnection`/connection details if used.

Never print passwords or full credential-bearing connection strings in test reports or CI logs.

## 14. Bean overrides and mock invocation state

### 14.1. A mock bean is still a bean in the context

Spring Framework 6.2+ provides `@MockitoBean` and `@MockitoSpyBean` under `org.springframework.test.context.bean.override.mockito`. Spring Boot 3.x had `@MockBean` and `@SpyBean` (legacy line; deprecated in newer releases). Boot 4 prefers the corresponding Spring Framework APIs.

Example:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringJUnitConfig(classes = SomeServiceConfig.class)
class ServiceUsingMockTest {

    @MockitoBean
    ExternalAuditGateway auditGateway;

    @Test
    void auditCanBeStubbedPerTest() {
        // Stub/verify with Mockito, avoiding shared static mocks.
    }
}
```

`ExternalAuditGateway` and `SomeServiceConfig` here are **project-defined interfaces/configuration**, not Spring APIs; the snippet simply demonstrates annotation scope. Depending on the TestContext/Spring version, Mockito mocks follow default or configured reset lifecycles; verify the reset mode and never depend on mock invocations left over from an earlier method.

### 14.2. Stubbing and invocation history are two separate states

If test A runs:

```java
when(gateway.check("alice")).thenReturn(true);
verify(gateway).check("alice");
```

test B can break if a shared mock retains A's stubbing or invocation records. For mocks with framework-managed reset, rely on the version's default lifecycle/`MockReset`; for test-local plain Mockito mocks, recreate them per test. Do not call `reset(...)` indiscriminately in production code or while an asynchronous call is still in flight.

### 14.3. Do not turn every dependency into a mock

An integration test for CSRF/CORS/headers needs the **real Security WebFilters**; mocking `ServerSecurityContextRepository`, `ServerCsrfTokenRepository`, or `SecurityWebFilterChain` too deeply lets tests pass by bypassing the very layer under test. Mocking outbound HTTP/notification gateways can be appropriate, whereas authentication/authorization/storage boundaries must remain clearly defined as the subject under verification.

### 14.4. The context cache key changes when bean overrides differ

A class with `@MockitoBean ExternalAuditGateway` and a class without overrides normally produce distinct context configurations, preventing accidental context sharing. Still, **identical override configurations** across two classes can share a context and managed mock lifecycle. Never assume "a new test class" guarantees a fresh mock instance without checking.

## 15. R2DBC, transactions, and properly scoped data cleanup

### 15.1. Do not assume `@Transactional` rolls back every WebFlux request

Traditional Spring TestContext test-managed `@Transactional` relies on `PlatformTransactionManager` and thread-bound test transactions. In Reactive stacks, R2DBC normally uses `ReactiveTransactionManager`/`TransactionalOperator` backed by **Reactor Context**, and HTTP requests over `RANDOM_PORT` execute on server threads and separate transaction boundaries.

Therefore:

```java
@Transactional
@Test
void naiveAssumption() {
    // Call live HTTP server POST /orders
    // Never assume R2DBC writes inside the server request
    // will automatically roll back when this JUnit method ends.
}
```

Test-managed JDBC rollback is **not** a cleanup mechanism for server-side HTTP work. If the application writes to R2DBC, Kafka, Redis, or background tasks, test-thread rollbacks leave those side effects intact.

### 15.2. Common cleanup strategies

| Strategy | Pros | Risks | When to use |
| --- | --- | --- | --- |
| Dedicated test DB/schema + per-test reset | Easy SQL baseline assertions | Unsafe in parallel if full schema is wiped | Sequential suites, ephemeral environments |
| Unique test namespace/tenant/owner + scoped cleanup | Parallel-friendly, minimal cross-test impact | Requires disciplined query scoping and cleanup | Integration/parallel/CI runs |
| Dedicated container per test class | Stronger infrastructure isolation | Higher resource/startup cost | Tests requiring distinct DB topologies/configs |
| `TransactionalOperator` for a reactive publisher | Tests business transaction logic | Does not cover HTTP server, Redis, or queues | Unit/service reactive tests |

**Important:** never truncate production or staging tables; run all cleanup strictly against dedicated test databases and verify the database identity/URL before deleting anything.

### 15.3. Example: data namespace + R2DBC cleanup

Inside a test class **with table `orders(test_run, owner, sku)` and an injected `DatabaseClient`**:

```java
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.r2dbc.core.DatabaseClient;

class ScopedOrdersIntegrationTest {
    @Autowired DatabaseClient db;
    String testRun;

    @BeforeEach
    void allocateNamespace() {
        testRun = "it-" + UUID.randomUUID();
    }

    @AfterEach
    void removeOwnedRows() {
        // block() in JUnit cleanup is fine, NEVER on a WebFlux event loop.
        db.sql("DELETE FROM orders WHERE test_run = :run")
            .bind("run", testRun)
            .fetch()
            .rowsUpdated()
            .then()
            .block();
    }
}
```

This is an integration test **fragment**, not a complete standalone class with `@SpringBootTest`/schema setup. All created test data must carry the matching `test_run` column and queries must filter by it. If the server endpoint does not accept the namespace and the test merely keeps the UUID in a JUnit field, cleanup will not match the persisted rows; pass the metadata via a **test-authorized** API/payload/tenant context and ensure it cannot act as a bypass in production.

Never let production users pick an arbitrary tenant ID simply because tests need namespacing: tenants must be bound on the server to authenticated principals/claims.

### 15.4. Testing mid-transaction failures

A reactive service test can use `TransactionalOperator`:

```java
Mono<Void> operation = transactionalOperator
    .transactional(
        repository.save(order)
            .then(Mono.error(
                new IllegalStateException("simulated-failure")))
    )
    .then();

StepVerifier.create(operation)
    .expectError(IllegalStateException.class)
    .verify();
```

Here `transactionalOperator` and `repository` are beans/fixtures **declared** in the test application. With a supporting R2DBC driver and transaction manager within the same reactive transaction, you can verify the order is not committed after the error. However, events sent to Kafka before the failure or Redis keys written outside the transaction are **not automatically rolled back**; test outbox/idempotency/compensation mechanisms separately.

### 15.5. Tests must not hide bugs behind cleanup

If a buggy handler accidentally writes data owned by Bob, `DELETE WHERE test_run=:run` could erase the evidence after the test. Always **assert before cleanup**:

- Alice sees Alice's data.
- Bob cannot read or modify Alice's data.
- Total row count and owner IDs match expectations.
- Requests rejected with 403/401 write zero rows.
- No data outside the test namespace is modified.

Cleanup protects the test environment; it **never** replaces security assertions.

## 16. Redis, WebSession, and CSRF tokens are server-side state

### 16.1. A Redis store differs from a local cookie jar

A browser test may produce:

```text
Browser A:
  SESSION=sess-a
  XSRF-TOKEN=raw-token-a  (if cookie repository)

Browser B:
  SESSION=sess-b
  XSRF-TOKEN=raw-token-b

Redis:
  spring:session:sessions:<sess-a>
  spring:session:sessions:<sess-b>
```

Creating two `WebTestClient` instances isolates only **client-side cookies**; it does not delete Redis session records or guarantee A and B were issued independently. Conversely, sharing a cookie jar lets A and B accidentally reuse the same `SESSION` even when each `WebTestClient` variable looks distinct.

### 16.2. WebSession repository vs. Cookie CSRF repository semantics

| CSRF repository | Where does the expected token live? | What does the isolation test need? |
| --- | --- | --- |
| `WebSessionServerCsrfTokenRepository` | Server-side WebSession | Separate sessions S1/T1 and S2/T2; POST with T1/S2 must be rejected |
| `CookieServerCsrfTokenRepository` | CSRF cookie on the request | Cookie and header must match; do not assume cryptographic binding to WebSession |

In a session-authenticated SPA, the **authentication cookie** must retain appropriate `HttpOnly/Secure/SameSite` flags. Only set `HttpOnly=false` on the `XSRF-TOKEN` cookie when JavaScript genuinely needs to read it; never disable `HttpOnly` on the auth session cookie just to simplify tests.

### 16.3. Session expiration is not identical to logout

`WebSession.invalidate()` invalidates the session explicitly, whereas idle timeout depends on `WebSessionStore`/Redis TTL. A logout handler may clear `SecurityContext`, CSRF tokens, and/or invalidate the `WebSession` per configuration. Separate tests should verify:

- S1/T1 works while the session is active.
- Stale S1/T1 is rejected after explicit invalidation.
- Stale S1/T1 is rejected after **actual expiration**.
- Neither session nor authentication can be reused after logout per policy.

Never treat a POST that omits the session cookie as proof that TTL expired. Use controllable time/stores or verified short test timeouts.

### 16.4. Never run Redis `FLUSHDB`/`FLUSHALL` on shared stores

If each test uses key prefix `it:<runId>:<caseId>:`, it can delete **only its allocated prefix keys** and await publisher completion. However, Spring Session Redis entries often include index, set, and expiration keys managed by the framework; raw prefix deletion is not equivalent to proper API invalidation.

Prefer a **dedicated Redis container/database** for the integration suite, or use `WebSession.invalidate()` / Spring Session repository APIs to clean up test-owned sessions. Never wipe an entire Redis instance shared by other test families or users.

### 16.5. Never let scheduled cleanup run after the test finishes

In WebFlux:

```java
// Anti-pattern: fire-and-forget cleanup
redis.delete(key).subscribe();
// @AfterEach returns immediately; the next test may still see the key.
```

Instead:

```java
// Test teardown is allowed to block outside the event loop:
redis.delete(key).then().block();
```

`redis` here represents a test-owned `ReactiveStringRedisTemplate` or appropriate reactive Redis API (fragment). If cleanup involves multi-key transactions or retries, await the full completion. Never call `block()` inside a production WebFlux request handler; that rule applies strictly to JUnit setup/teardown threads.

## 17. Reactor Context: identity belongs to the **subscription**, not the thread

### 17.1. Why Servlet `SecurityContextHolder` ThreadLocal breaks in Reactive code

In Servlets, a request usually remains on one thread for most of its lifecycle. In Reactor, publishers can hop schedulers and threads between operators; reactive method security uses `ReactiveSecurityContextHolder` and **Reactor Context**.

```text
subscribe request Alice
    |
    +-- Context{Authentication=Alice}
    +-- publishOn(boundedElastic) -> different thread
    +-- Service reads Reactor Context -> Alice

subscribe request Bob
    |
    +-- Context{Authentication=Bob}
    +-- filter/flatMap -> thread may be reused
    +-- Service reads Reactor Context -> Bob
```

Never store the request principal in `static Authentication currentUser`, nor read `SecurityContextHolder.getContext()` inside Reactor operators assuming it holds the current user.

### 17.2. Testing two subscriptions on the same publisher with different contexts

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void identityDoesNotLeakBetweenReactorSubscriptions() {
    Mono<String> whoami = ReactiveSecurityContextHolder
        .getContext()
        .map(ctx -> ctx.getAuthentication().getName())
        .defaultIfEmpty("anonymous");

    var alice = new TestingAuthenticationToken(
        "alice", "ignored", "ROLE_USER");
    var bob = new TestingAuthenticationToken(
        "bob", "ignored", "ROLE_USER");

    StepVerifier.create(whoami.contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(alice)))
        .expectNext("alice")
        .verifyComplete();

    StepVerifier.create(whoami.contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(bob)))
        .expectNext("bob")
        .verifyComplete();

    StepVerifier.create(whoami)
        .expectNext("anonymous")
        .verifyComplete();
}
```

`ReactiveSecurityContextHolder.withAuthentication(...)` attaches a **Reactor Context** to that subscription without altering any JVM-global user. This test is ideal for catching services that cache `Authentication` in a static or instance field.

### 17.3. Context propagation across scheduler hops

```java
@Test
void authenticationSurvivesReactorSchedulerHop() {
    var auth = new TestingAuthenticationToken(
        "alice", "ignored", "ROLE_USER");

    Mono<String> work = ReactiveSecurityContextHolder
        .getContext()
        .map(ctx -> ctx.getAuthentication().getName())
        .publishOn(reactor.core.scheduler.Schedulers.parallel())
        .map(name -> name + "-processed")
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(auth));

    StepVerifier.create(work)
        .expectNext("alice-processed")
        .verifyComplete();
}
```

When using standard Reactor operators, context flows with the subscription. However, manually spawning a `CompletableFuture`/`new Thread`, nested subscribing, or calling blocking libraries outside the pipeline can lose context unless propagation is explicitly engineered.

### 17.4. Never call manual `subscribe()` to "keep identity"

```java
// Anti-pattern inside controller/service:
audit.logForCurrentUser().subscribe();
return Mono.just("ok");
```

Fire-and-forget creates an independent subscription that can lose context, lifecycle tracking, and error handling, and keep running after the test finishes. Compose instead:

```java
return audit.logForCurrentUser()
    .thenReturn("ok");
```

These fragments assume `audit` is an injected reactive service returning `Mono<Void>`. If background dispatch is needed, enqueue into an outbox or queue with an explicit contract and test side effects and identity directly rather than relying on incidental thread context.

## 18. `@WithMockUser` with Reactive Method Security

### 18.1. Difference between testing HTTP WebFilters and service methods

`mockUser()` on `WebTestClient` fits HTTP request tests. For a `@PreAuthorize` service method returning `Mono`/`Flux`, Spring Security Test supports `@WithMockUser` when TestContext and listeners are configured properly for Reactive execution.

The official `reactive/test/method` documentation illustrates:

```java
package com.example.reactiveisolation;

import org.springframework.security.access.prepost.PreAuthorize;
import reactor.core.publisher.Mono;

public class AdminReportService {

    @PreAuthorize("hasRole('ADMIN')")
    public Mono<String> report() {
        return Mono.just("admin-only-report");
    }
}
```

```java
package com.example.reactiveisolation;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
public class ReactiveMethodIsolationConfig {

    @Bean
    AdminReportService adminReportService() {
        return new AdminReportService();
    }
}
```

`@PreAuthorize` lives on a Spring-managed bean wrapped by a method-security proxy, not on an object instantiated via `new` inside the test. The method returns `Mono<String>` so the framework uses Reactor Context.

### 18.2. Three identities in three independent test methods

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import reactor.test.StepVerifier;

@SpringJUnitConfig(classes = ReactiveMethodIsolationConfig.class)
class AdminReportServiceTests {

    @Autowired AdminReportService reports;

    @Test
    void anonymousCannotReadAdminReport() {
        StepVerifier.create(reports.report())
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void normalUserCannotReadAdminReport() {
        StepVerifier.create(reports.report())
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void adminCanReadReport() {
        StepVerifier.create(reports.report())
            .expectNext("admin-only-report")
            .verifyComplete();
    }
}
```

Spring Security TestContext support uses test listeners to populate authentication for the test method and Reactor Context for reactive method security. Each test is identity-isolated; **never write directly to static `SecurityContextHolder` and let it linger across methods**.

### 18.3. `@WithMockUser` is not a real identity lookup

The annotation does not verify passwords, check JWT signatures/issuer/audience, or execute OAuth2 grants. If a service reads a custom principal type, test with `@WithUserDetails`, a custom `@WithSecurityContext` factory, or the exact mock authentication expected by the service. Testing `@PreAuthorize("hasRole('ADMIN')")` alone does not verify the full authentication pipeline.

### 18.4. Split tests when switching roles

Avoid:

```java
// Not recommended:
SecurityContextHolder.getContext()
    .setAuthentication(adminAuth);
// Then testing user/anonymous on the same thread without cleanup.
```

In Reactive code, this also mismatches the Context model. Use `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` in direct publisher tests, `mutateWith(mockUser(...))` in HTTP tests, and TestContext listeners in annotation-based tests so lifecycle cleanup happens automatically.

## 19. JWT/OAuth2: mock principals separately, yet still test real tokens

### 19.1. `mockJwt()` creates synthetic tokens for authorization tests

Spring Security Test supports `mockJwt()` in WebFlux:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void aliceJwtScopeDoesNotGrantAdminAuthority() {
    client.mutateWith(mockJwt()
            .jwt(jwt -> jwt
                .subject("alice")
                .claim("tenant_id", "tenant-A"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isForbidden();
}
```

**This fragment targets an API Resource Server chain** with matching JWT/security rules and does not run in the HTTP Basic fixture from section 5. Route `/api/admin/report` must exist and require an admin authority, and JWT Resource Server dependencies/chain must be configured in the test context. `mockJwt()` builds a `JwtAuthenticationToken` directly without needing a validly signed real token.

### 19.2. Separate identities, claims, and authorities

Test JWTs may share the same `sub` while differing in `tenant_id` or authorities. For example:

```text
JWT A: sub=alice, tenant_id=T1, authorities=[SCOPE_orders:read]
JWT B: sub=alice, tenant_id=T2, authorities=[SCOPE_orders:read]
JWT C: sub=bob,   tenant_id=T1, authorities=[SCOPE_orders:write]
```

If a service always queries orders by username while ignoring the tenant claim, tests A and B can leak data across tenants even though the principal name is unchanged. Write **cross-tenant negative tests** matching your domain model; never treat `mockJwt().authorities(...)` alone as proof of tenant isolation.

### 19.3. `mockJwt()` bypasses signature and expiry validation

| Goal | What to use |
| --- | --- |
| `hasAuthority("SCOPE_orders:read")` rule | `mockJwt()` with the matching authority |
| Service mapping `sub`/`tenant_id` to owner | `mockJwt()` plus negative cross-tenant tests |
| Invalid JWT signature, bad `iss`/`aud`, expired `exp` | Real HTTP request with a signed test token and configured `ReactiveJwtDecoder` |
| OAuth2/OIDC principal/claims in controller/method | `mockOAuth2Login()`/`mockOidcLogin()` |
| Redirect/login/logout session lifecycle | Real authentication over HTTP with separate cookie jars/IdP test fixture |

`mockJwt()` accepts claims such as an "expired" `exp` and still populates the `SecurityContext` because the test helper **does not invoke decoder validation**. That is not a Spring bug—it is an intentional boundary of the mock API.

### 19.4. `mockOAuth2Login()` and `mockOidcLogin()` are not real login flows

These mutators place `OAuth2AuthenticationToken`/principal attributes into the mock exchange. Use them to test controllers inspecting `@AuthenticationPrincipal` or authority-based rules. Never use them to conclude:

- Authorization code + PKCE checks work properly.
- Callback `state`/`nonce` validation executes.
- Refresh token rotation occurs.
- Session fixation protection and logout execute.

Those assertions require integration/E2E tests against a test authorization server using separate stateful HTTP clients. Never share an OAuth2 authorized-client repository or token cache across test identities when verifying accounts do not cross-contaminate.

## 20. Running tests in parallel is not always safe

### 20.1. When **not** to enable parallel execution

Spring TestContext parallel execution documentation warns against running tests in parallel when they:

- Use `@DirtiesContext`.
- Use `@MockitoBean`/`@MockitoSpyBean` or Boot `@MockBean`/`@SpyBean` with shared lifecycles.
- Use `@TestMethodOrder` implying sequential dependence.
- Mutate shared state: databases, message brokers, filesystems, Redis/caches.
- Trigger context cache eviction or side effects that close another test's active context.

Never treat `ConcurrentHashMap` or `CopyOnWriteArrayList` as sufficient justification to parallelize everything: one `clearForTests()` call can wipe another running test's data mid-flight.

### 20.2. Restrict a test class to the same thread

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.SAME_THREAD)
@SpringJUnitConfig(classes = {
    IsolationWebConfig.class,
    IsolationSecurityConfig.class
})
class SequentialIsolationTests {
    // Methods in this class will not execute concurrently.
}
```

`SAME_THREAD` does not stop **other test classes** or **other JVM forks** from touching the same Redis/DB/store. It reduces local race risk, not CI-wide resource isolation.

### 20.3. JUnit `@ResourceLock` within the same JVM

When a group of tests needs exclusive access to a resource:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "shared-test-redis",
    mode = ResourceAccessMode.READ_WRITE)
class RedisStatefulTests {
    // Competing tests must share this exact resource lock key.
}
```

Resource locks coordinate JUnit Jupiter concurrency within a single execution engine; they do **not** lock a Redis instance across separate Gradle/Maven worker processes, CI containers, or external processes. When suites fork multiple JVMs, use separate namespaces/DBs or a lock/lease scoped to that cross-process boundary.

### 20.4. Test order must never carry state

```text
Wrong:
  test1_loginAlice
  test2_createOrderAlice
  test3_logoutAlice
  test4_expectAnonymous

Right:
  @Test oneCompleteLoginCreateLogoutScenario()
    - create isolated client/session
    - login + bootstrap token
    - POST create order
    - logout
    - assert old session rejected
```

Modeling a multi-request **workflow integration** inside **one test** makes sense; splitting coupled steps across ordered test methods is brittle. Any JUnit test reordering, retry, or CI sharding breaks those hidden assumptions.

### 20.5. CI test retries must never mask flaky security tests

If an S1/T1 vs. S2/T2 test occasionally passes and occasionally fails, do not paper over it with retries. Investigate:

1. Is a cookie jar reusing `SESSION`?
2. Are Redis session keys shared across tests?
3. Does `@BeforeEach` data clearing overlap another running request?
4. Do Reactor async side effects finish before assertions run?
5. Is a mock `csrf()` or default principal being shared?
6. Is another test's `@DirtiesContext` closing the active context?

An authorization test that "randomly passes" warrants immediate investigation, not dismissal as minor CI noise.

## 21. Clocks, schedulers, cache TTLs, and asynchronous work

### 21.1. Wall-clock time is also shared state

Tests for session expiration, HSTS max-age, JWT expiry, cache timeouts, CSRF token lifecycles, or scheduled logout can fail because **real wall-clock time** shifts. Relying on `Thread.sleep(1000)` to expire a token ties test correctness to CPU load, CI host speed, and scheduler timing.

Separate three categories of time:

- **Application time:** inject `java.time.Clock` for controllable business/token expiry logic.
- **Reactor timers:** `Mono.delay`/`Flux.interval` can use `StepVerifier.withVirtualTime`.
- **External system time:** Redis TTL, DB TTL, OAuth2 provider expiry, and browser HSTS run on their own clocks/lifecycles and are unaffected by Reactor virtual time.

### 21.2. Inject `Clock` instead of calling `Instant.now()` across services

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class FixedClockTestConfig {
    @Bean
    Clock clock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

Services should accept `Clock` via constructor injection and call `Instant.now(clock)`. Never mutate a **suite-wide static mutable clock** to control time across different cases; provide a per-test/context clock or test pure Java logic with a local clock object.

### 21.3. Reactor virtual time applies to publisher timers

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void reactorDelayDoesNotNeedRealSleep() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofHours(1))
                .map(ignored -> "expired"))
        .expectSubscription()
        .thenAwait(Duration.ofHours(1))
        .expectNext("expired")
        .verifyComplete();
}
```

You must **construct the publisher inside the `withVirtualTime` Supplier** so it binds the virtual scheduler; if a publisher or timer already captured an external scheduler earlier, the test may still wait in real time.

This test does **not** exercise Redis TTL, Spring Session store expiration, or browser HSTS caches. Those external systems require dedicated fake-clock/test-store setups or time-controlled staging environments rather than assuming Reactor virtual schedulers govern external services.

### 21.4. Await all side effects before teardown

A reactive service returning:

```java
return repository.save(order)
    .then(auditGateway.publishEvent(event))
    .thenReturn(order.id());
```

allows tests to subscribe and await both steps deterministically. By contrast:

```java
repository.save(order).subscribe();
return Mono.just(order.id());
```

spawns a fire-and-forget publisher; the test can finish, clean up rows, and then have the background publisher write stale data back. This is a classic source of test contamination. Never mask races with `Thread.sleep`; fix publisher composition and ownership.

## 22. Live HTTP: mock identities do not traverse TCP

### 22.1. `@SpringBootTest(RANDOM_PORT)` requires real credentials

`@WithMockUser` on the JUnit thread or `WebTestClient.mutateWith(mockUser())` on a mock exchange **does not send authentication over TCP**. To test HTTP Basic properly against a live server, requests must include a Basic auth header.

Example with a Spring Boot test application containing `IsolationController`, `IsolationSecurityConfig`, and `IsolationWebConfig` (or equivalent beans):

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class LiveHttpIdentityIsolationTest {

    @Autowired WebTestClient http;

    @Test
    void credentialsBelongToThisRequestOnly() {
        http.get().uri("/private/whoami")
            .headers(h -> h.setBasicAuth(
                "alice", "fixture-only"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");

        http.get().uri("/private/whoami")
            .headers(h -> h.setBasicAuth(
                "bob", "fixture-only"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("bob");

        http.get().uri("/private/whoami")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

The `@AutoConfigureWebTestClient` import above applies to **Boot 3.5**; Boot 4 uses `org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient`. Never use fixture passwords in production or print real credentials into CI logs.

### 22.2. HTTP clients with cookie jars must isolate per "browser"

For form login and sessions, the right model is:

```text
Browser A client/context/cookie jar:
  GET /login -> POST login Alice -> SESSION=S1

Browser B client/context/cookie jar:
  GET /login -> POST login Bob   -> SESSION=S2

Anonymous C:
  No Authorization header, no SESSION cookie
```

With a `WebTestClient` carrying `defaultCookie("SESSION", S1)`, Bob's or anonymous requests could send **Alice's session** even when trying to attach another mock principal. Live HTTP tests should therefore use isolated client/browser contexts and verify:

1. The two clients obtain distinct `SESSION` cookies when login/session policies require it.
2. A cannot read B's resource even when knowing the resource ID.
3. B cannot unintentionally log out A's session.
4. Replaying an old cookie after logout fails authentication per policy.
5. CSRF tokens/cookies belong to the matching session.

### 22.3. Signed JWTs must be verified separately

A live Resource Server test uses a real Bearer token from a test issuer or signed with a test private key:

```java
http.get().uri("/api/orders")
    .headers(h -> h.setBearerAuth(signedTokenForAlice))
    .exchange()
    .expectStatus().isOk();
```

`signedTokenForAlice` is a **test-generated JWT** carrying `iss`/`aud`/`exp` and a signature accepted by the test app's decoder, not an arbitrary string. Negative cases include Alice's token used against the wrong tenant, tampered signatures, untrusted issuers, expired tokens, and insufficient scopes.

`mockJwt()` tests do not exercise these negative decoder failures; live tests route through the server's real validation pipeline.

### 22.4. Cookie tests in browsers require real HTTPS environments

`WebTestClient` lets you attach a `Secure` cookie manually in a mock HTTP test, whereas a real browser withholds it over plain HTTP. Browser E2E tests verify:

- `HttpOnly` session cookies cannot be read from JavaScript.
- `Secure` requires HTTPS.
- `SameSite` fits same-site/cross-site navigation and API fetches.
- Cookie `Path`/`Domain` match the public URL after reverse-proxy rewrites.
- CSP `connect-src` and CORS allow SPA fetches rather than blocking before reaching the backend.
- HSTS/CSP are set by the proper HTML/public HTTPS owner.

Never equate passing `mockUser()` tests with verified browser cookie rules; they validate different layers.

## 23. Multiple `SecurityWebFilterChain` beans must not leak policy

### 23.1. A context can host multiple path-scoped chains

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
        // Disable CSRF only if the API is strictly Bearer-only.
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

This is an **alternative variant** replacing the single-chain `IsolationSecurityConfig`, not meant to be loaded alongside it unintentionally in the same fixture. The Resource Server chain requires the appropriate dependencies and a real or test-compatible `ReactiveJwtDecoder`.

### 23.2. Rule isolation must test URLs right along matcher boundaries

| Request | Expected chain | Isolation assertion |
| --- | --- | --- |
| `GET /api/orders` anonymous | API Bearer | 401, no HTML login redirect |
| `GET /api/orders` signed JWT Alice | API Bearer | Only Alice/tenant data |
| `GET /api/orders` JWT Bob | API Bearer | Does not see Alice's data |
| `GET /private/whoami` anonymous | Browser | Redirects to login when form login enabled |
| `POST /private/orders` session auth, missing CSRF | Browser | 403, zero side effects |
| `GET /api-v2/orders` | Does not match `/api/**` | Fallback must be reviewed, never allow bypass |
| `OPTIONS /api/orders` with preflight | Global/chain CORS | Does not require auth cookie for preflight |

If the API matcher is accidentally broadened to `/**`, browser routes fall into the Bearer-only chain with CSRF disabled; a browser POST test without a CSRF token catches that regression. If `/api-v2/**` falls through to the browser chain, the API returns 302 `/login` instead of 401, breaking frontends with unexpected CORS/HTML redirects.

### 23.3. Profile configs must stay bound to the right test classes

Do not share one static `SecurityWebFilterChain` and toggle flags between tests. For form login, Bearer-only, or CORS variants, define **separate test classes/configuration keys** or one application context with properly matched chains and vary only request inputs. Never rebuild `http.build()` inside every `@Test` on a shared `ServerHttpSecurity` bean to alter policy at runtime.

### 23.4. CORS and security headers are shared configuration too

A mutable singleton `CorsConfigurationSource` or `HttpHeaderWriter` altered during one test can cause a subsequent test to accept an untrusted origin or loosen CSP:

```text
Test A: mutate allowedOrigins -> ["https://attacker.test"]
Test B: test default CORS -> attacker Origin is unexpectedly accepted
```

Create immutable policies via separate configs, distinct test contexts, and request-level positive/negative controls. Never mutate live CORS configuration lists inside a test expecting `@AfterEach` to restore them safely under parallel execution.

## 24. Runbook: 22 common isolation failures in Reactive tests

### Issue A — A test passes alone, fails after an order-creating test

**Suspects:** shared `InMemoryOrders`/repository singleton, uncleaned DB rows, or an earlier Reactor publisher writing late.

**Check:** assert clean baseline before the test; use per-test namespaces; await all publishers; inspect context cache reuse. Do not fix by forcing execution order with `@TestMethodOrder`.

### Issue B — Anonymous request is unexpectedly recognized as Alice

**Suspects:** `WebTestClient` mutated to Alice and reused, leftover `defaultHeader Authorization` or `defaultCookie SESSION`, class-level `@WithMockUser` applying everywhere, or a shared server-side cookie jar.

**Check:** run Alice -> anonymous in sequence on a **fresh base client**; inspect default headers/cookies; use `@WithAnonymousUser` when class-level defaults are intentional; test unauthenticated live HTTP requests for 401/302 per chain.

### Issue C — USER retains ADMIN privileges after a previous test

**Suspects:** static `Authentication`, mutable shared authentication object, default mock principal, or tests checking only the ADMIN positive path.

**Check:** verify ADMIN 200, USER 403, and anonymous 401/redirect in the same test. Read authentication from Reactor Context/request rather than static/ThreadLocal state.

### Issue D — `@WithMockUser` has no effect against a real server

**Explanation:** the annotation/mutator sets mock context in the test client and sends no credentials over TCP to server threads. With `RANDOM_PORT`, send real HTTP Basic, Bearer tokens, or form session cookies.

### Issue E — `mockJwt()` accepts an expired token in tests

**Explanation:** `mockJwt()` constructs a synthetic `JwtAuthenticationToken` for authorization tests without running `ReactiveJwtDecoder` signature, expiry, or issuer validation.

**Check:** separate mock authorization tests from live HTTP decoder tests using real signed, expired, and tampered JWTs against a test issuer.

### Issue F — Bob sees Alice's orders despite having the right mock principal

**Suspects:** repository query fails to filter by `owner`/`tenant_id`, controller reads a static `currentUser`, cache keys omit the tenant, or data survived from a prior test.

**Check:** create Alice's order; confirm Bob's list is empty; have Bob request Alice's ID directly and assert 403/404 per policy; test cross-tenant access with the same `sub` and different tenant claims.

### Issue G — POST without CSRF still succeeds

**Suspects:** shared test client already has `csrf()` applied, CSRF is disabled on the browser chain, or `securityMatcher` routed the path incorrectly.

**Check:** send a POST with a principal and **without** `csrf()` and expect 403 with zero side effects; follow with a positive POST using `csrf()` or a valid real token/cookie. Never rely on the mock helper to test repository lifecycles.

### Issue H — S1/T1 still passes with S2 in a WebSession repo test

**Suspects:** the two bootstrap requests shared the same cookie jar/S1, the `csrf()` test helper bypassed validation, the wrong chain matched, or the configured repository is not actually WebSession-backed.

**Check:** verify S1 and S2 have different session IDs; assert POST S2/T1 is rejected and POST S2/T2 passes; inspect raw-vs-XOR handlers and repository wiring.

### Issue I — Resetting the store in `@BeforeEach` still flakes under parallel runs

**Cause:** test A is mid-flight inside Reactor while test B calls `clearForTests()`. A thread-safe map does not guarantee logical data isolation.

**Fix:** run shared-state suites sequentially or migrate to per-test namespaces/containers. Do not merely swap `HashMap` for `ConcurrentHashMap` and assume races are gone.

### Issue J — Test DB still has leftover rows after rollback

**Cause:** test-managed JDBC `@Transactional` does not wrap R2DBC queries executed on separate server threads/transactions, or events were emitted outside the transaction.

**Fix:** use a dedicated test DB, scoped namespaces and cleanup, test `TransactionalOperator` at the service boundary, and verify commits, rollbacks, and external side effects independently.

### Issue K — Changing `System.setProperty` does not change Security behavior

**Cause:** `SecurityWebFilterChain`/`CorsConfiguration` were already instantiated when the context started. Mutable environment properties do not automatically rebuild beans.

**Fix:** use class/context-scoped `@TestPropertySource`/`@ActiveProfiles` and test real request behavior; never mutate JVM-global properties between methods.

### Issue L — Container switched ports while context connects to the old port

**Cause:** a cached Spring context retained R2DBC/Redis settings from an earlier `@DynamicPropertySource`, the container stopped/restarted, or subclasses varied dynamic suppliers.

**Fix:** align container lifetimes with context lifetimes, avoid changing suppliers across subclasses, and consider `@DirtiesContext` when distinct dynamic values are required per Spring reference.

### Issue M — `@DirtiesContext` does not clear Redis or Kafka data

**Explanation:** the annotation only closes and evicts the Spring `ApplicationContext`. External services retain their state.

**Fix:** clean up strictly test-owned resources via dedicated namespaces/topics/schemas or dedicated containers; never run `FLUSHALL` against a shared Redis.

### Issue N — Test service loses its principal after `publishOn`

**Cause:** the service uses `SecurityContextHolder` ThreadLocal or breaks context propagation via manual `subscribe()` or `CompletableFuture`.

**Fix:** read `ReactiveSecurityContextHolder.getContext()` in the reactive pipeline; use `contextWrite(withAuthentication(...))` in unit tests and test across scheduler hops.

### Issue O — Service audit logging executes after test cleanup already ran

**Cause:** fire-and-forget `subscribe()`, arbitrary sleeps in tests, or tearing down mocks/Redis before the publisher completes.

**Fix:** compose `Mono`/`Flux` chains and await completion with `StepVerifier` or terminal operators in JUnit; for external queues, await acknowledgments and clean up by namespace.

### Issue P — Mock tests sharing a `@MockitoBean` observe unexpected invocation history

**Cause:** the mock lifecycle/reset mode does not match test expectations, or concurrent tests invoke the same mock simultaneously.

**Fix:** check your Spring Framework/Boot version and mock reset strategy; prefer local mocks or isolated contexts when needed, and avoid parallelizing tests over shared mocks.

### Issue Q — Timeout/session-expiration test passes while production fails to expire

**Cause:** `StepVerifier.withVirtualTime` controls eligible Reactor schedulers only, not Redis TTL, DB expiry, or browser HSTS clocks.

**Fix:** test time logic with an injected `Clock`, Redis/session expiration against real test stores/TTLs, and browser policies in HTTPS staging.

### Issue R — TestContext throws "context no longer active" in parallel runs

**Cause:** `@DirtiesContext` or LRU eviction closed a cached context from another thread, or too many cache key variants triggered unexpected context shutdowns.

**Fix:** inspect `org.springframework.test.context.cache=DEBUG`; reduce `@DirtiesContext` and context permutations; disable parallel execution for incompatible classes per Spring guidelines.

### Issue S — `@WebFluxTest` passes while the full app enforces a different chain

**Cause:** the slice did not import the custom `SecurityWebFilterChain`/`CorsWebFilter`/CSRF repository, or a bean override altered test wiring.

**Fix:** assert chain behavior against a full mock context and `@SpringBootTest`; add live HTTP tests for auth/cookie flows; avoid mocking away core security filters.

### Issue T — Anonymous API calls return 302 instead of 401

**Cause:** the API path did not match the Bearer chain and fell back to browser form login, or test profile config was miswired.

**Fix:** test `/api/**` and `/api-v2/**` anonymously to confirm chain selection; Bearer-only APIs return 401/`WWW-Authenticate`, while browser routes return 302 when form login is active.

### Issue U — CORS preflight intermittently returns 401 after another test edits the allowlist

**Cause:** a mutable singleton `CorsConfiguration` was edited by another test, filter ordering/profiles differed, or an API gateway owns CORS in one environment but not another.

**Fix:** keep CORS policies immutable per context; add positive/negative `OPTIONS` + `Origin` + `Access-Control-Request-Method` controls; never share mutable CORS configs. Preflights normally carry no auth cookies.

### Issue V — Browser E2E sees Alice's cookies inside Bob's context

**Cause:** Playwright/Selenium tests reuse a browser context, storage state, or cookie jar profile, or frontend code caches Authorization headers in shared local storage.

**Fix:** assign each identity a clean browser context/incognito profile/storage state, clear service workers and local/session storage per test owner, and explicitly log out/invalidate sessions. Both UI and API tests must verify data access, not merely the displayed username.

## 25. Regression matrix for isolation boundaries

| ID | Test case | Expected result |
| --- | --- | --- |
| I01 | Alice `GET /private/whoami` | 200, body Alice |
| I02 | After Alice, anonymous on same baseline | 401/redirect per chain, never Alice |
| I03 | Bob `GET /private/whoami` | 200, body Bob |
| I04 | ADMIN `GET /admin/count` | 200 |
| I05 | USER `GET /admin/count` | 403 |
| I06 | Anonymous `GET /admin/count` | 401/redirect |
| I07 | Alice valid POST + mock CSRF | 201, owner Alice |
| I08 | Bob lists orders after I07 in same test | Alice's data hidden |
| I09 | Bob accesses Alice's resource ID | 403/404 per domain policy |
| I10 | Alice POST without CSRF | 403, zero side effects |
| I11 | Client with default Alice Authorization | Only requests via that client are authenticated |
| I12 | Baseline client after mutated client | No default auth/cookies |
| I13 | WebSession S1/T1 positive | Accepted |
| I14 | WebSession S2/T1 negative | 403 |
| I15 | WebSession S2/T2 positive | Accepted |
| I16 | Stale session/token after invalidation/logout | Rejected per policy |
| I17 | Cookie CSRF repo raw/header | Matches configured request handler |
| I18 | Reactive Context Alice subscription | Alice |
| I19 | Same publisher with Bob subscription | Bob, not Alice |
| I20 | Missing Reactor auth context | Anonymous/default |
| I21 | `publishOn` with Reactor context | Principal preserved |
| I22 | `@WithMockUser(USER)` method security | 403/AccessDenied |
| I23 | `@WithMockUser(ADMIN)` method security | Passes |
| I24 | Mock JWT with wrong scope | 403 |
| I25 | Mock JWT with wrong tenant | Cannot read cross-tenant data |
| I26 | Live JWT invalid signature/issuer/expiry | 401 per decoder |
| I27 | Strict vs. compatibility profile | Config/response matches each context |
| I28 | Distinct `@TestPropertySource` | Environment keys properly isolated |
| I29 | `@DynamicPropertySource` container port | URL targets live container |
| I30 | Cached context singleton data | Reset or namespaced before each test |
| I31 | Mock override stubbing/history | Does not affect subsequent cases |
| I32 | R2DBC cleanup scoped by `testRun` | Leaves other tests' data untouched |
| I33 | Per-test Redis keys/sessions | No mixed keys or cookie jars |
| I34 | Reactor virtual time | Timer tests do not sleep in real time |
| I35 | Real Redis TTL expiry | Not inferred from virtual time |
| I36 | Parallel tests with shared store | Not run concurrently or fully namespaced |
| I37 | Context cache eviction/DirtiesContext | Never closes an active context |
| I38 | Alice/Bob browser contexts | Cookies and storage separated |
| I39 | Multi-chain API `/api/**` | Bearer policy, no form-login fallback |
| I40 | Multi-chain browser `/private/**` | Session/CSRF policy stays enforced |
| I41 | CORS preflight without cookies | Policy decides before authentication |
| I42 | CSP/HSTS on public HTML/HTTPS owner | Headers valid, no test policy leakage |

### 25.1. Minimum assertion set per security-sensitive endpoint

Do not test only "authorized user succeeds." Every endpoint should cover:

1. **Positive identity**: valid owner/user is granted access.
2. **Negative identity**: another user cannot read or write the data.
3. **Negative authority**: user lacking required role/scope is denied.
4. **Anonymous**: unauthenticated call returns 401/redirect per chain.
5. **CSRF**: for cookie-backed browser state-changing requests, missing token gets 403; valid token proceeds.
6. **Data side effects**: rejected requests create or modify zero data.
7. **Configuration**: expected policy/chain is active, never relaxed by another test profile.
8. **Repeatability**: passing in isolation, full suite, reversed order/sharding, and parallel runs when parallel-safe.

### 25.2. Why not run every row in every test class?

A Reactor Context unit test does not need Redis running; an authorization `@WebFluxTest` should not be forced to check public TLS HSTS; a browser E2E test should not test every JWT signature edge case with mock tokens. **Match the test tier to the threat model**, while covering enough across boundaries so gaps never slip through between suites that each assume another suite checked them.

## 26. Hands-on exercises

### Exercise 1 — Reproduce test contamination from a singleton bean

Set up the `IsolationWebConfig`/`IsolationSecurityConfig`/`IsolationController` fixture. Write one test that POSTs Alice's order and another test expecting an empty store. Remove `orders.clearForTests()`, run methods individually and as a suite, and observe order-dependent results. Restore the reset or add per-test namespaces, and explain why a new test instance does not yield a fresh singleton bean when the context is cached.

### Exercise 2 — Separate principals on a single baseline `WebTestClient`

Write one `@Test` calling GET `/private/whoami` in order Alice -> anonymous -> Bob -> anonymous, applying `base.mutateWith(mockUser(...))` only per authenticated request. Verify each response principal. Then deliberately assign `base = base.mutateWith(mockUser("alice"))` and observe how the anonymous call is affected.

### Exercise 3 — Role isolation

Call `GET /admin/count` as ADMIN, USER, and anonymous. Assert 200, 403, and 401 respectively (with the HTTP Basic fixture), then switch the chain to form login to observe why anonymous returns 302. Never tweak expected status codes just to turn tests green while ignoring the configured authentication entry point.

### Exercise 4 — Isolating Alice and Bob's data

Alice POSTs order `BOOK-01` with valid CSRF; Bob's GET list must be empty. Add `GET /private/orders/{id}` restricted to the owner, then have Bob call Alice's ID directly and assert 403/404 per policy. Why is filtering list endpoints by principal insufficient against IDOR?

### Exercise 5 — Prevent an earlier `csrf()` from hiding missing-token bugs

In one test, create a local `aliceWithCsrf` client and a baseline `aliceNoCsrf` client. POST the same payload with both: one returns 201 and the other 403; verify `totalCount` increments only once. Never mutate field `base` into a client with `csrf()` baked in.

### Exercise 6 — Two WebSessions and real token round-trip

Add `GET /public/csrf` to a controller variant using the WebSession repository. Bootstrap S1/T1 and S2/T2 via two independent cookie jars, verify S2/T1 is blocked, and verify S2/T2 succeeds. After logging out or invalidating S1, verify replaying the old token is rejected. Never use `mutateWith(csrf())` in the real-token suite.

### Exercise 7 — Raw cookie vs. XOR boundary

Swap the WebSession repo for `CookieServerCsrfTokenRepository` in a dedicated test context. Distinguish the raw `XSRF-TOKEN` cookie from the exposed masked token and `ServerCsrfTokenRequestHandler`. Test missing header, invalid header, and valid header without projecting WebSession server-side binding invariants onto the cookie repo.

### Exercise 8 — Context caching with two `@TestPropertySource` configs

Write two classes specifying `app.security.mode=strict` and `compatibility`, asserting `Environment` in each; add custom Security config that actually reads the mode and verify differing HTTP behavior. Enable cache `DEBUG` logging to observe hits and misses. Never call `System.setProperty` between methods.

### Exercise 9 — Dynamic container properties and R2DBC

Start a dedicated PostgreSQL Testcontainer and register `spring.r2dbc.url`/credentials via `@DynamicPropertySource`. Run tests under two distinct `testRun` UUIDs, cleaning up only each run's own rows. Deliberately stop the container before the cached context finishes and explain why the connection pool still targets the old port.

### Exercise 10 — Reactive authentication across two subscriptions

Use a single `Mono<String> whoami` reading `ReactiveSecurityContextHolder.getContext()`. Subscribe once as Alice, once as Bob, and once anonymously, asserting each output. Add `publishOn(Schedulers.parallel())`. Why is a static `Authentication` field broken even under sequential execution?

### Exercise 11 — Method security with `@WithMockUser`

Implement `AdminReportService` with `@PreAuthorize("hasRole('ADMIN')")` and `@EnableReactiveMethodSecurity`. Verify anonymous and USER are denied while ADMIN passes via `StepVerifier`. Add tests using a custom principal or `@WithUserDetails` if your service inspects a custom principal type. Never use `@WithMockUser` as evidence of JWT signature validation.

### Exercise 12 — JWT scope, issuer, and tenant

Use `mockJwt()` to verify reader vs. writer scopes and `tenant_id` claims. Then run with `RANDOM_PORT` and a real test issuer/decoder sending valid signed JWTs, tampered signatures, wrong issuers, and expired tokens. Explain why a mock JWT carrying an old `exp` claim can still pass a mock test.

### Exercise 13 — Parallel test race

Run two tests sharing the `InMemoryOrders` singleton with `@BeforeEach` calling `clearForTests()`. Enable JUnit parallel execution on a **dedicated test branch** to reproduce the race. Fix it with namespaced/case-owned keys or `@Execution(SAME_THREAD)` when the suite requires exclusive resources. Explain why `SAME_THREAD` does not lock Redis across other JVMs.

### Exercise 14 — Virtual time does not expire Redis TTL

Write a `StepVerifier.withVirtualTime` test for `Mono.delay(Duration.ofHours(1))`. Next, test a real Redis session TTL inside a dedicated Redis test container and compare: does Reactor virtual time expire the Redis key immediately? Design an appropriate session timeout test rather than relying on arbitrary `Thread.sleep` calls.

### Exercise 15 — Independent browser contexts

Against HTTPS staging, create two browser contexts A and B with separate storage. Log in Alice and Bob with test credentials, POST with valid CSRF tokens, attempt GET on the other user's resource by direct ID, log out A, and confirm B remains unaffected. Inspect `Secure/SameSite/HttpOnly` cookies, CORS/CSP, and redacted test artifacts.

### Exercise 16 — API chain and browser fallback

Configure a Bearer-only `/api/**` chain and a browser form-login fallback. Verify anonymous API returns 401, browser returns 302, browser POST without CSRF returns 403, and `/api-v2/**` does not route into the wrong chain. Assess the risk if the API matcher were changed to `/**`.

### Exercise 17 — CI sharding and shared state

Run the same suite across two Gradle workers or JVM forks targeting a single Redis/container. Design a `runId` + `testId` key prefix and cleanup scope, or allocate one Redis instance per worker. Measure context cache hits and leftover resources after the run to verify zero stale sessions, rows, or queued events remain.

## 27. Checklist before adding the Reactive Security test suite to CI

- [ ] Every test starts from a **clear baseline**, independent of prior methods' outcomes or data.
- [ ] Team accounts for `ApplicationContext` caching and shared singleton beans across test classes.
- [ ] Singleton fixture data has an isolation plan: **sequential** reset or per-test namespaces.
- [ ] Principals, CSRF tokens, session cookies, and default auth clients are never stored in static fields.
- [ ] The baseline `WebTestClient` carries no Authorization headers, cookies, or CSRF test mutators.
- [ ] `mockUser()`/`mockJwt()` attach only to specific requests or local clients needing them.
- [ ] Anonymous negative controls run immediately after authenticated calls and are still rejected.
- [ ] Coverage includes ADMIN, USER, anonymous, and distinct roles/scopes.
- [ ] Tenant/owner filtering is tested across both list endpoints and direct resource ID access.
- [ ] Side effect counts, DB rows, and events remain zero when CSRF or authorization denies a request.
- [ ] Tests distinguish mock `csrf()` success from real WebSession/cookie/CSRF token round-trips.
- [ ] S1/T1 and S2/T2 use genuinely distinct session IDs/cookie jars when testing the WebSession repo.
- [ ] Server-side session-binding invariants are not mistakenly asserted on default Cookie CSRF repositories.
- [ ] `Authentication` is never read from static fields or ThreadLocals inside Reactive pipelines.
- [ ] Direct reactive publisher tests use `ReactiveSecurityContextHolder`/`contextWrite`/`StepVerifier`.
- [ ] Method security tests configure `@EnableReactiveMethodSecurity` and compatible listeners/annotations.
- [ ] Class-level `@WithMockUser` never leaks silently into anonymous tests.
- [ ] `mockJwt()`/`mockOAuth2Login()` are not used to validate signatures, expiry, or real OAuth2 grant flows.
- [ ] Live HTTP server tests pass real credentials, cookies, and tokens over actual requests rather than mock contexts.
- [ ] `@TestPropertySource`/`@ActiveProfiles` are scoped per test class/context; System properties are never mutated per method.
- [ ] Across config variants, Security/CORS/Header beans **actually read** those properties and undergo behavioral tests.
- [ ] `@DynamicPropertySource` suppliers align with container lifetimes and active test settings.
- [ ] `@DirtiesContext` is used only when a context is genuinely dirty, never as a substitute for external cleanup.
- [ ] Bean overrides (`@MockitoBean`/`@MockBean`) follow version-appropriate reset/lifecycle rules.
- [ ] Parallel execution is disabled for tests sharing state, using `@DirtiesContext`, or sharing mocks without protection.
- [ ] JUnit resource locks are recognized as **JVM/execution-engine scoped**, not protective across separate CI forks.
- [ ] External R2DBC HTTP writes are not assumed to roll back via JUnit `@Transactional`.
- [ ] Cleanup removes only test-owned DB rows and Redis keys, never touching shared production/dev databases.
- [ ] Redis `FLUSHALL` and full-DB truncation are never executed outside suite-dedicated instances.
- [ ] All asynchronous publishers and cleanup steps are awaited before test exit.
- [ ] Handlers never call fire-and-forget `subscribe()` just to make a test pass.
- [ ] `Clock` and Reactor virtual time are applied within their valid scope, never mistaken for Redis/browser/system clocks.
- [ ] Alice, Bob, and anonymous browser contexts/cookie jars/storages stay separated.
- [ ] CORS origin/method/header policies are never mutated by other tests.
- [ ] CSP/HSTS and Security headers are verified on the right HTML/public HTTPS owner.
- [ ] Multi-chain path matchers have boundary tests separating API vs. browser so browser CSRF is never weakened when API rules change.
- [ ] The suite passes when run individually, as a whole, repeatedly, in reversed/sharded order, and in parallel **when designed for parallelism**.
- [ ] Logs and CI artifacts never print raw session IDs, CSRF tokens, JWTs, passwords, or secrets.

## 28. Official reference documentation

1. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `bindToApplicationContext`, `apply(springSecurity())`, security mock configurers.
2. [Spring Security — Reactive Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html) — `@WithMockUser`, `mockUser()`, authentication test scope.
3. [Spring Security — Reactive Testing OAuth2/JWT](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html) — `mockJwt`, OAuth2/OIDC test support, and authorization testing without JWT signature verification.
4. [Spring Security — Reactive Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `csrf()` mock helper and usage boundaries.
5. [Spring Security — Reactive Method Security Tests](https://docs.spring.io/spring-security/reference/reactive/test/method.html) — `@WithMockUser`/`StepVerifier` for `@PreAuthorize` reactive services.
6. [Spring Security — Enable Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html) — Reactor `Context` and `ReactiveSecurityContextHolder`.
7. [Spring Security API — ReactiveSecurityContextHolder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/context/ReactiveSecurityContextHolder.html) — `getContext`, `withAuthentication`, `clearContext`.
8. [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html) — `mockUser`, `mockJwt`, `mockOAuth2Login`, `csrf`.
9. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — WebSession vs. cookie repository, token handlers, and session lifecycle.
10. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`, chain matchers, multi-chain setups.
11. [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html) — context cache keys, LRU eviction, `@DirtiesContext`, and hit/miss logging.
12. [Spring Framework — @DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html) — when to evict and rebuild the context.
13. [Spring Framework — Test Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/property-sources.html) — `@TestPropertySource` and property precedence.
14. [Spring Framework — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html) — `@DynamicPropertySource`, container properties, and subclass caching.
15. [Spring Framework — Parallel Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/parallel-test-execution.html) — shared state, `@DirtiesContext`, mock beans, and concurrency cautions.
16. [Spring Framework — Transaction Management for Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html) — test-managed transactions and rollback boundaries.
17. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — mock/live clients, response assertions, and test scope.
18. [Spring Framework — Mockito Bean Overrides](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html) — Spring 6.2+ bean overriding and lifecycle.
19. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`, `@SpringBootTest`, profiles/test infrastructure, version-specific annotations.
20. [Testcontainers — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/) — test container lifecycle, `@Container`, and resource isolation.
21. [Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html) — `StepVerifier`, virtual time, and deterministic reactive tests.
22. [JUnit Jupiter — Parallel Execution](https://docs.junit.org/current/user-guide/#writing-tests-parallel-execution) — `@Execution`, `@ResourceLock`, and lifecycle.
23. [OWASP — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF token and session requirements.
24. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, object-level/tenant authorization, negative path testing.

**Self-assessment questions:** Why does a singleton Spring bean still hold data from an earlier test even though JUnit creates a new test object? When should you use `@DirtiesContext` instead of resetting a store? Does a `WebTestClient` with `mockUser("alice")` affect the baseline client if you reassign the shared variable? Why should an anonymous test run right after an authenticated request? How does `@WithMockUser` differ from real login or JWT signature validation? Why doesn't `mockJwt()` prove issuer or expiry validation? What must a `Mono` reading `ReactiveSecurityContextHolder` guarantee when it receives Alice on the first subscription and Bob on the next? Why doesn't `@Transactional` on a JUnit test automatically roll back R2DBC writes performed by a separate HTTP server? When can `@DynamicPropertySource` and the context cache keep pointing at an old container port? Why doesn't Reactor virtual time expire a Redis TTL? And if a security test fails only under parallel execution, in what order would you check for config, data, identity, cookie, or async side-effect leakage?
