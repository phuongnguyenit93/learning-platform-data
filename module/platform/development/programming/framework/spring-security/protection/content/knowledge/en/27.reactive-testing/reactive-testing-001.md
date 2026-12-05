# Integrating spring-security-test with WebTestClient

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Writing integration tests for **Spring Security WebFlux** with `spring-security-test` and `WebTestClient`, protecting APIs and browsers across authentication, authorization, CSRF, CORS, security headers, CSP/HSTS, HTTP firewall, sessions, and multiple `SecurityWebFilterChain` beans.  
> **Version guidance:** The APIs shown target Spring Security **6.5/7.x**, Spring Framework Test, and Spring Boot 3.5/4.x. Package names of some **Spring Boot test annotations** changed between Boot 3 and Boot 4; verify your actual dependency/BOM rather than mixing imports across lines.

## 1. Why Is `spring-security-test` Needed When Testing WebFlux?

A Reactive controller can return the expected `Mono<ResponseEntity<?>>` and service unit tests can all pass, yet the application may still have HTTP security vulnerabilities:

- `GET /admin/reports` is processed even though the user lacks `ROLE_ADMIN`.
- `POST /orders` using a session cookie is accepted without a CSRF token.
- OPTIONS CORS preflight fails with 401 before the browser sends the actual POST.
- A JWT API maps the `orders:write` scope to the wrong authority.
- HTML responses lack CSP/HSTS, or the frontend is blocked due to conflicting CSP/CORS rules.
- Unusual URLs like `/admin;v=1/reports` are interpreted differently by the router and security matchers.
- The API `SecurityWebFilterChain` accidentally matches browser requests, causing session and CSRF policies to be misapplied.

To catch these issues, tests must not merely invoke handlers directly—they must execute the **actual security WebFilter chain** against `ServerWebExchange`. `spring-security-test` provides utilities to mock users, JWTs, OAuth2 principals, and CSRF tokens inside a mock server test, letting you focus on **security policy** without needing a real identity provider for every test.

### What Will You Achieve?

1. Add the `spring-security-test` dependency with the proper test scope and manage versions using the Spring Boot BOM.
2. Understand the differences between `WebTestClient.bindToApplicationContext`, `@WebFluxTest`, `@SpringBootTest`, and `bindToServer`.
3. Attach `springSecurity()` so that `SecurityWebFilterChain` actually runs in mock integration tests.
4. Use `mockUser()`, `@WithMockUser`, `mockJwt()`, `mockOpaqueToken()`, `mockOAuth2Login()`, and `csrf()` within their proper scope.
5. Distinguish tests for 401/403 responses, session login, CSRF tokens, CORS preflight, CSP/HSTS, and the HTTP firewall.
6. Write a regression suite covering Servlet-vs-Reactive differences and multi-chain selection.
7. Recognize what **mocks do not prove**: real JWT signatures, browser cross-origin cookies, TLS/proxy behavior, actual login flows, and WebSession lifecycle.

## 2. Three-Part Architecture: WebTestClient, Mock Server, and Security Filters

```text
JUnit 5 test method
       |
       v
WebTestClient
  - GET/POST/OPTIONS, headers, cookies, body
  - springSecurity() test configurer
  - mutateWith(mockUser/mockJwt/csrf...)
       |
       v
Mock WebFlux application context
       |
       v
WebFilterChainProxy
       |
       +-- ServerWebExchangeFirewall (from Security 6.4+)
       |
       +-- Selects SecurityWebFilterChain by matcher/@Order
       |
       +-- CORS -> CSRF -> Authentication -> Authorization
       |           -> Exception handling -> Security headers
       v
Controller/RouterFunction
       |
       v
WebTestClient assertions:
  expectStatus, expectHeader, expectBody, JSONPath...
```

**Two independent questions** to ask when reading test results:

1. Does `WebTestClient` actually route the request through an application context containing the security WebFilters?
2. Did the request select the **right chain** and pass through the intended authorization, CSRF, CORS, and header filters?

If question 1 is false, a test might return 200 because **Security did not run at all**. If question 1 is true but chain selection is wrong, the test can also bypass the expected policy. Therefore, testing unauthorized users, POST requests without CSRF, and security headers is mandatory—never test only allowed requests.

### 2.1. API Packages Not to Confuse with Servlet

| Purpose | WebFlux/Reactive | Servlet/Spring MVC |
| --- | --- | --- |
| HTTP security builder | `ServerHttpSecurity` | `HttpSecurity` |
| Chain bean | `SecurityWebFilterChain` | `SecurityFilterChain` |
| Chain proxy | `WebFilterChainProxy` | `FilterChainProxy` |
| Authorization DSL | `authorizeExchange(...pathMatchers)` | `authorizeHttpRequests(...requestMatchers)` |
| Principal/context | Reactor Context and `ServerSecurityContextRepository` | `SecurityContextHolder`/Servlet request/context repository |
| CSRF | `CsrfWebFilter` / `ServerCsrfTokenRepository` | `CsrfFilter` / `CsrfTokenRepository` |
| CORS source | `org.springframework.web.cors.reactive.CorsConfigurationSource` | `org.springframework.web.cors.CorsConfigurationSource` |
| HTTP firewall | `StrictServerWebExchangeFirewall` (6.4+) | `StrictHttpFirewall` |
| Test HTTP | `WebTestClient` | `MockMvc` |
| Security test helpers | `SecurityMockServerConfigurers` | `SecurityMockMvcRequestPostProcessors` |

Do not copy `SecurityMockMvcRequestPostProcessors.user()` or `csrf()` into `WebTestClient`. Method names may look similar, but the **request types and pipelines are completely different**. Even if the application uses Reactor types in the service layer, if the HTTP layer is Spring MVC, it is still a Servlet testing problem.

## 3. Dependency and Version Setup

`WebTestClient` is part of Spring Test; helpers like `springSecurity()`, `mockUser()`, `csrf()`, and `mockJwt()` live in `org.springframework.security:spring-security-test`. Avoid pinning a version different from the BOM if your project uses Spring Boot dependency management.

### 3.1. Gradle (Groovy DSL)

```groovy
dependencies {
    // A real application already includes the appropriate Spring WebFlux + Security starters.
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // If writing StepVerifier tests and starter-test does not already provide it:
    testImplementation 'io.projectreactor:reactor-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

When upgrading to Boot 4, you can use the modular test starters (such as `spring-boot-starter-webflux-test`) according to the documentation and dependency graph of that release line. Do not mix multiple test starters or versions to "fix missing classes" before verifying which versions of `spring-test`, `spring-security-test`, Reactor Test, and JUnit are resolved.

### 3.2. Maven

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

The prerequisite is that the project has compatible **`spring-webflux`, `spring-test`, and Spring Security WebFlux runtime** dependencies, while OAuth2 Resource Server tests require JWT/opaque token support from your project dependencies. For Spring Boot applications, the test starters manage most of these dependencies.

### 3.3. Checking Resolved Versions

```bash
# Run in your repository when diagnosing version conflicts.
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath

# Or with Maven:
./mvnw dependency:tree -Dincludes=org.springframework.security
```

On Windows, use `gradlew.bat`/`mvnw.cmd`. These commands are **guidance only**, not outputs already executed in this lesson. If `SecurityMockServerConfigurers` cannot be imported, check the resolved test and runtime artifacts before modifying code.

### 3.4. Imports Used Throughout

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

These imports come from `spring-security-test` for **Reactive WebTestClient**, not `org.springframework.security.test.web.servlet...`. Several examples below are snippets intended for **inside a test class** with corresponding `client` and endpoint fixtures, not all meant to compile together in a single Java file.

## 4. Setting Up `WebTestClient` Properly

### 4.1. Standard Approach: `bindToApplicationContext` + `springSecurity()`

The Spring Security Reference Guide uses the following setup:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveSecurityIntegrationTest {

    @Autowired ApplicationContext applicationContext;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        this.client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void publicEndpointResponds() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }
}
```

This example assumes the application has a `GET /public/ping` controller and is configured as a **Reactive** Spring Boot application. By default, `@SpringBootTest` does not open a real HTTP server port; `WebTestClient` binds to the application context to execute WebFlux filters and handler mappings in-memory.

**The key is `.apply(springSecurity())`** when building a `WebTestClient` against an application context. It wires Spring Security test support into the mock server so mutators and Spring Security WebFilters work together. If a test only uses `bindToController(...)` without security filters, it cannot verify roles, CSRF, or CORS enforced by Security.

### 4.2. Spring Boot Auto-Configured Client

Spring Boot also supports:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveBootManagedClientTest {
    @Autowired WebTestClient client;
    // GET/POST tests and assertions...
}
```

**Version-dependent packages:**

| Spring Boot Line | `@AutoConfigureWebTestClient` | `@WebFluxTest` |
| --- | --- | --- |
| 3.5 | `org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient` | `org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest` |
| 4.x | `org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient` | `org.springframework.boot.webflux.test.autoconfigure.WebFluxTest` |

If you want to use `mockUser()` or `csrf()` with a Boot-managed client, confirm that the client applies Spring Security mock-server test support in your active test setup, or **build the client explicitly with `bindToApplicationContext(...).apply(springSecurity())`** to avoid guesswork. `@AutoConfigureWebTestClient` configures the client automatically, but it does not replace including the right custom security chain in the test context.

### 4.3. When to Choose Each Test Type

| Setup Type | Network Server? | Security Test Support | Best Used For |
| --- | --- | --- | --- |
| `bindToController` | No | No full-app security chain by default | Simple controller behavior |
| `bindToRouterFunction` | No | No full-app security chain by default | Functional route unit tests |
| `bindToApplicationContext` + `springSecurity()` | No | WebFlux Security filters in context plus mutators | **Primary security integration tests** |
| `@WebFluxTest` + `@Import(SecurityConfig.class)` | No | Yes when config is imported and test support applied | Focused web-layer slice tests |
| `@SpringBootTest` + `@AutoConfigureWebTestClient` | No if MOCK | Security beans from app context; verify mock support | Full-context tests without TCP |
| `@SpringBootTest(RANDOM_PORT)` / `bindToServer` | **Yes** | Only real auth sent over HTTP | Cookies, headers, login, JWT, server/proxy behavior |

Each setup has its own boundaries. Do not treat slice tests, mock contexts, and live TCP tests as interchangeable. To verify reverse proxies, CDNs, and TLS termination, you also need staging/E2E tests over the public entry point.

## 5. Building a WebFlux Fixture with Real Security Policies to Test

Do not start with an empty `@WebFluxTest` and assume your application's custom security chains will automatically appear. Below is a **self-contained test fixture** demonstrating how real protection layers execute while the principal is mocked in a controlled way.

### 5.1. Sample Reactive Controller

```java
package com.example.protection;

import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SampleController {

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/admin/report")
    public Mono<String> report() {
        return Mono.just("private-report");
    }

    @PostMapping("/orders")
    public Mono<String> placeOrder() {
        return Mono.just("created");
    }
}
```

This simple controller intentionally contains no business logic. It lets tests focus on authorization, CSRF, CORS, headers, and filter chain traversal. In a production application, controllers delegate to services and enforce domain or method-level access control where appropriate.

### 5.2. WebFlux Security Configuration

```java
package com.example.protection;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class ReactiveProtectionConfig {

    @Bean
    SecurityWebFilterChain browser(
            ServerHttpSecurity http,
            CorsConfigurationSource allowedCors) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(allowedCors))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

This is a **WebFlux** example, so `SecurityWebFilterChain` and `ServerHttpSecurity` match the reactive stack. `httpBasic` in the fixture helps distinguish an anonymous 401 from an insufficient-role 403 and can also be used when demonstrating HTTP integration with test credentials. Because browsers automatically send Basic credentials or session cookies, **keep CSRF enabled for unsafe methods**; do not assume Basic auth means "stateless API so disable CSRF."

### 5.3. Sample Reactive CORS Source

```java
package com.example.protection;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsConfig {

    @Bean
    CorsConfigurationSource allowedCors() {
        CorsConfiguration c = new CorsConfiguration();
        c.setAllowedOrigins(List.of("https://app.example.com"));
        c.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        c.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        c.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", c);
        return source;
    }
}
```

`CorsConfigurationSource` comes from `org.springframework.web.cors.reactive`, **not** the Servlet package. The host `example.com` is illustrative only; in real applications, load origins from validated environment configuration and never return allow-origin `*` for credentialed requests.

### 5.4. Test Users: Use Only in Test Profiles

When testing HTTP Basic against a real server, you need a valid `ReactiveUserDetailsService`. Only in test profiles should you define an in-memory test user store:

```java
package com.example.protection;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;

@TestConfiguration
public class TestUserStore {

    @Bean
    MapReactiveUserDetailsService testUsers() {
        UserDetails viewer = User.withUsername("viewer")
            .password("{noop}test-only-password")
            .roles("USER")
            .build();

        UserDetails admin = User.withUsername("admin")
            .password("{noop}test-only-admin-password")
            .roles("ADMIN")
            .build();

        return new MapReactiveUserDetailsService(viewer, admin);
    }
}
```

**Only use `{noop}` and dummy passwords in test environments.** Production must configure a real user/identity provider, a strong password encoder, and secure secrets. If the production application already defines a `ReactiveUserDetailsService` bean, avoid accidental bean conflicts; use `@Import(TestUserStore.class)` on the specific test class or isolate it to a test profile.

## 6. Testing Authentication and Authorization with `mockUser()`

### 6.1. Per-Request Mock Authentication

Assuming `client` is built with `bindToApplicationContext(...).apply(springSecurity())` and uses the controller from Section 5:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void anonymousCannotReadAdmin() {
    client.get().uri("/admin/report")
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void ordinaryUserCannotReadAdmin() {
    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void adminCanReadAdmin() {
    client.mutateWith(mockUser("admin").roles("ADMIN"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("private-report");
}
```

`mockUser("admin").roles("ADMIN")` creates a principal with `ROLE_ADMIN`, matching `hasRole("ADMIN")`. If the application checks `hasAuthority("SCOPE_admin")`, do not pass a role and conclude authorization is broken; **ROLE and SCOPE are distinct authorities**.

### 6.2. Distinguishing `roles` and `authorities`

```java
// hasRole("ADMIN") expects ROLE_ADMIN
client.mutateWith(mockUser("alice").roles("ADMIN"))
    .get().uri("/admin/report")
    .exchange()
    .expectStatus().isOk();

// hasAuthority("SCOPE_orders:read") expects the exact authority string.
client.mutateWith(mockUser("bob")
        .authorities(new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get().uri("/orders/view")
    .exchange();
```

The second snippet illustrates the mutator pattern; the resulting status depends on whether `/orders/view` exists and what rule is configured, so do not assert `isOk()` blindly without a fixture. Mixing up `ROLE_` and `SCOPE_` prefixes is a common mistake after changing JWT converters or method security rules.

### 6.3. `@WithMockUser` vs `mutateWith(mockUser())`

Spring Security also supports the annotation style:

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "admin", roles = "ADMIN")
void adminAnnotationCanAccessAdmin() {
    client.get().uri("/admin/report")
        .exchange()
        .expectStatus().isOk();
}
```

**How to choose:**

| `@WithMockUser` | `mutateWith(mockUser())` |
| --- | --- |
| Convenient for an entire test method | Convenient per request within the same method |
| Suits method security + in-memory HTTP tests | Keeps principal/roles explicit next to the request |
| Relies on Spring Test context listeners supporting Reactive | Requires `springSecurity()` mock-server support |
| Does not transmit auth over HTTP to a live server | Also does not transmit auth over TCP to a live server |

Reactive method security relies on Reactor Context. If you test a `@PreAuthorize` service method directly with `@WithMockUser`, ensure the Reactive Spring Test Security listeners are properly registered; for testing a `WebFilterChain`, the request mutator is often clearer.

### 6.4. `mockAuthentication` for Custom Principals

When a controller or service depends on a specific `Authentication` implementation, you can mock that exact object:

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

var authentication = new UsernamePasswordAuthenticationToken(
    "alice",
    "not-used",
    List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
);

client.mutateWith(mockAuthentication(authentication))
    .get().uri("/admin/report")
    .exchange()
    .expectStatus().isOk();
```

This is a test mutator—it **does not invoke any authentication provider** or verify passwords. Never use `mockAuthentication` to claim that a real login flow or password hashing works.

## 7. Testing CSRF in WebFlux with `csrf()`

With the default `CsrfWebFilter`, unsafe HTTP requests like POST, PUT, PATCH, and DELETE require a CSRF token when CSRF protection is enabled. Authorization `permitAll()` does not disable CSRF. The most important test is verifying that **an authenticated user without a token** is still rejected.

### 7.1. Basic Negative and Positive Test Pair

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void postWithoutCsrfIsRejected() {
    client.mutateWith(mockUser("viewer").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void postWithCsrfIsAccepted() {
    client.mutateWith(mockUser("viewer").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("created");
}
```

In the Section 5 fixture, `POST /orders` requires no special role but does require an authenticated user; the example is valid. `SecurityMockServerConfigurers.csrf()` injects a valid token into the mock exchange, letting you test **CSRF rejection and acceptance at the filter layer**. It does not prove that a browser actually received an `XSRF-TOKEN` cookie or sent the matching header back.

### 7.2. Why You Should Not Infer CSRF solely from a 403 Status

A `403` response can result from:

- Missing or invalid CSRF token.
- An authenticated user lacking the required authority.
- CORS policy rejecting the origin.
- A custom `ServerAccessDeniedHandler`.

Therefore, you must include a **positive control**: test the same user and URL with `csrf()`. If providing the token still yields 403, inspect authorization roles, the selected chain, or other handlers—never "fix" it by disabling CSRF.

### 7.3. Testing Invalid Tokens and Real SPA/Session Flows

In WebFlux, `SecurityMockServerConfigurers.csrf()` is a helper for supplying a **valid token**. Do not assume it provides a `useInvalidToken()` API like Servlet `MockMvc`. To reliably test invalid or stale tokens, use a **cookie-aware client** or a `GET /csrf` endpoint matching your application's repository/handler:

```text
1. GET /csrf -> receive token T, preserve WebSession cookie.
2. POST /orders with same session, NO token -> 403.
3. POST /orders with same session, CSRF header = "wrong" -> 403.
4. POST /orders with same session, CSRF header = T -> passes CSRF.
5. Login/logout invalidates old token -> fetch fresh token before next POST.
```

When using the default `WebSessionServerCsrfTokenRepository` and a handler with XOR/BREACH masking, **send back the exact token exposed by the request handler**, rather than reading a raw cookie token as in the Servlet 7 `csrf.spa()` pattern. In Spring Security 7, `ServerHttpSecurity.CsrfSpec` does not offer the exact same `spa()` method as Servlet `HttpSecurity`; token endpoint and request handler configuration for WebFlux must be chosen explicitly.

### 7.4. Form Login and CSRF

`POST /login` in form/session login is also a state-changing request; in applications with CSRF enabled, a valid token must be submitted. When mocking a user with `mockUser()`, you **bypass** the authentication flow; to test real form login and session fixation protection, send a POST login request with real credentials and a CSRF token over an HTTP test client with a cookie jar.

## 8. Reactive Resource Server: Testing JWT, Opaque Token, and OAuth2

When a Reactive API uses Bearer tokens, `@WithMockUser` is often insufficient if controllers or method security inspect the `sub` claim, scopes, audience, or expect a `JwtAuthenticationToken` principal. `spring-security-test` provides dedicated mutators for these cases.

### 8.1. Hypothetical API Chain Fixture

Consider protecting `/api/**` with OAuth2 Resource Server JWT. This is a **standalone configuration** separate from the form/basic fixture in Section 5; to combine both in one application, design a multi-chain setup as shown in Section 12.

```java
@Bean
@Order(1)
SecurityWebFilterChain api(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/public/**").permitAll()
            .pathMatchers("/api/orders/**").hasAuthority("SCOPE_orders:read")
            .anyExchange().authenticated()
        )
        // Disable CSRF ONLY for pure Bearer APIs that never accept session cookies
        // or credentials automatically attached by browsers.
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}
```

To run a real Resource Server, the application needs a configured decoder, issuer, or JWK set and the corresponding dependencies. With `mockJwt()` tests, you focus on **authorization and claim mapping** without minting signed tokens. Do not reuse `csrf.disable()` for APIs that rely on cookie sessions.

### 8.2. `mockJwt()`: Granting the Exact Authority

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void jwtWithoutScopeCannotReadOrders() {
    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_profile:read")))
        .get().uri("/api/orders/42")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void jwtWithScopeCanReadOrders() {
    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read")))
        .get().uri("/api/orders/42")
        .exchange()
        .expectStatus().isOk();
}
```

This assumes a `GET /api/orders/42` handler exists and returns 200 when authorized. `hasAuthority("SCOPE_orders:read")` requires that exact authority string, so `ROLE_ADMIN` will not satisfy it.

### 8.3. Building a Mock JWT with Specific Claims

```java
import org.springframework.security.oauth2.jwt.Jwt;

Jwt jwt = Jwt.withTokenValue("test-token")
    .header("alg", "none")      // Meaningful ONLY in mock tests!
    .subject("user-42")
    .claim("tenant", "tenant-a")
    .claim("scope", "orders:read")
    .build();

client.mutateWith(mockJwt()
        .jwt(jwt)
        .authorities(new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get().uri("/api/orders/42")
    .exchange()
    .expectStatus().isOk();
```

In this example, `.authorities(...)` **directly overrides** the granted authorities; it does not prove that your production `JwtGrantedAuthoritiesConverter` converts the `scope` claim into the expected authorities. To test real claim-to-authority conversion, unit test the converter directly and/or configure a `ReactiveJwtDecoder` with a token signed by a test key and send it over a real HTTP request.

**Never accept `alg=none` in a production decoder.** It appears here solely in the mock object constructed by `spring-security-test` to skip real signature verification during authorization tests. Never send the literal string `test-token` to an identity provider or expect a production API to accept it.

### 8.4. Opaque Token, OAuth2 Login, and OIDC

Commonly used mutators:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;

// Resource Server introspection/opaque token: mocks principal and authorities.
client.mutateWith(mockOpaqueToken()
        .authorities(new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get().uri("/api/orders/42")
    .exchange();

// Application with OAuth2 login:
client.mutateWith(mockOAuth2Login())
    .get().uri("/account")
    .exchange();

// Controller expecting OidcUser:
client.mutateWith(mockOidcLogin())
    .get().uri("/profile")
    .exchange();
```

The status codes for these snippets depend on the application's configuration and handlers, so assertions are omitted here. These helpers **mock an authenticated principal**; they do not verify OAuth authorization-code redirects, OIDC discovery, token introspection, revocation, or JWKS network calls.

When testing a controller using `@AuthenticationPrincipal OidcUser`, `mockOidcLogin()` verifies claim and identity handling without spinning up a real provider. For integration tests that must validate the actual login session or consent flow, use a test identity provider environment and a real HTTP client or browser.

### 8.5. When Do You Need a Mock Decoder Instead of `mockJwt()`?

| Test Goal | What to Use |
| --- | --- |
| Can a user with `SCOPE_orders:read` call the URL? | `mockJwt().authorities(...)` |
| Does the controller read the `tenant` claim and return the right data? | `mockJwt().jwt(customJwt)` |
| Does a token missing the scope yield 403? | `mockJwt()` with insufficient authorities |
| Does a real token with a bad signature/issuer/audience return 401? | HTTP integration with `ReactiveJwtDecoder`/test key or mock provider |
| Introspection endpoint timeout or failure? | Mock `ReactiveOpaqueTokenIntrospector` or controlled integration server |
| Login redirect/cookie after OAuth2 callback? | Full integration or browser E2E |

Test mutators shine when **isolating authorization**. Never use them to make claims about cryptography, remote identity services, or session-cookie behavior.

## 9. Testing CORS Preflight with WebTestClient

CORS is enforced by the browser, but the server must return the right response headers. When a cross-origin SPA sends JSON or a custom CSRF header, the browser may send an OPTIONS request before POST; preflight requests normally **do not carry session cookies**.

### 9.1. Testing an Allowlisted Origin

With the CORS fixture from Section 5, `https://app.example.com` is an allowed origin:

```java
@Test
void allowedPreflightHasExpectedCorsHeaders() {
    client.options().uri("/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers", "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin", "https://app.example.com")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true");
}
```

Spring's CORS filter typically returns 200 for a valid preflight; a gateway may return 204 or add extra headers. When testing a real API contract, assert the status expected from the component handling preflight and always check the key CORS headers.

### 9.2. Testing an Untrusted Origin

```java
@Test
void untrustedOriginIsNeverGrantedCorsPermission() {
    client.options().uri("/orders")
        .header("Origin", "https://evil.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

A negative test does not necessarily have to require an exact 403 status if proxies or custom handlers differ. The critical contract is that **an untrusted origin is never granted CORS permission**, preventing the browser from reading credentialed responses from that origin. CORS **does not replace CSRF or authorization**: an HTTP-valid state-changing request still requires an authenticated user, proper authority, and a CSRF token if cookies are used.

### 9.3. Verifying Preflight Does Not Hit Authentication

If OPTIONS returns 401 when no cookie is present, verify that the CORS filter runs **before authentication** and that the chain's matcher covers OPTIONS requests. A chain matching only POST can accidentally send OPTIONS preflight requests to a different chain.

```text
OPTIONS /orders
  Origin: https://app.example.com
  Access-Control-Request-Method: POST
      |
      +--> Correct CORS filter/source: preflight succeeds without login
      |
      +--> Missing/wrong CORS: preflight may fail with 401/403
                                  -> browser never sends POST
```

If you have multiple `CorsConfigurationSource` beans or configure CORS at both the gateway and the application handler, bind the right source to the **security chain** and inspect live responses to avoid duplicate `Access-Control-Allow-Origin` headers. Responses that vary by `Origin` must also configure `Vary` headers properly for caching.

### 9.4. Only Browser/E2E Tests Verify Real Cookies

`WebTestClient` lets you observe response headers, but it **does not enforce browser policies** such as SameSite, third-party cookie blocking, Fetch credentials mode, or CSP. A passing preflight test does not prove `fetch(..., { credentials: "include" })` will attach cookies to the backend. Run browser E2E tests against a real staging origin as well.

## 10. Testing CSP, HSTS, and Security Headers

Security headers are configured on `SecurityWebFilterChain`. They should still appear on public responses allowed via `permitAll()`; `permitAll()` does not mean WebFilters are skipped.

### 10.1. CSP and `X-Content-Type-Options`

```java
@Test
void publicEndpointStillGetsSecurityHeaders() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
```

`Content-Security-Policy` **is not added by default by Spring Security**. This test only passes because the configuration in Section 5 explicitly declared `contentSecurityPolicy`. `X-Content-Type-Options` usually defaults to `nosniff` in Spring Security, but should still be covered by regression tests after changing chains or header settings.

### 10.2. Frontend HTML CSP May Not Belong to the Backend API

Suppose frontend HTML at `https://app.example.com` is served by a CDN, while the API at `https://api.example.com` is served by Spring WebFlux. The frontend's CSP `connect-src` must allow the API origin, and the CSP Spring adds to **JSON API responses** does not replace the HTML CSP returned by the CDN.

Therefore, you need two test layers:

- `WebTestClient` verifies headers written by **Spring WebFlux** on your application's responses.
- Browser or public HTTP tests verify that the **real frontend HTML** has the proper CSP for scripts, styles, fonts, and connections without violations.

Never "fix CORS" to solve a CSP `connect-src` blocking a fetch call; they are two completely separate policies.

### 10.3. HSTS Requires Real HTTPS Requests

HSTS only takes effect when a browser receives `Strict-Transport-Security` over public HTTPS. Mock clients bound to an application context typically do not simulate full TLS termination or forwarded headers.

```bash
curl -i "https://api.staging.example.com/public/ping"
```

In real staging environments, verify `Strict-Transport-Security: max-age=...`, `includeSubDomains`, and TLS/ingress behavior—do not assume HSTS is missing just because the mock HTTP URI is `http://localhost`. When multiple chains share a hostname, HSTS has **host-wide impact**, so keep the policy consistent.

### 10.4. Public URLs, 401/403 Responses, and Headers

Test security headers on **at least** one public URL and one authenticated URL (via real login or a mock principal). Some headers are written before or after the filter chain and can differ on error responses. If a URL bypasses Spring Security completely or is served by a gateway/CDN, Spring tests alone cannot guarantee that response carries the expected headers.

## 11. Testing the Reactive HTTP Firewall (Spring Security 6.4+)

Starting in Spring Security 6.4, WebFlux includes `ServerWebExchangeFirewall` and its default implementation `StrictServerWebExchangeFirewall`. The firewall protects the **request URI, method, and header interpretation layer** before authorization decides whether an endpoint is allowed.

### 11.1. Why Test the Firewall Separately?

```text
GET /admin/report       -> canonical URL; USER without role -> 403
GET /admin;v=1/report   -> suspicious semicolon URL -> normally rejected by firewall
GET /admin//report      -> unnormalized URL -> rejected by server/proxy/firewall
TRACE /public/ping      -> disallowed HTTP method -> rejected
POST /orders no CSRF    -> canonical URL, but CSRF filter -> 403
```

Two requests returning 400 or 403 can be rejected by **completely different layers**. `StrictServerWebExchangeFirewall` does not grant `ROLE_ADMIN`, issue CSRF tokens, or set CORS allow-origin headers.

### 11.2. Direct Unit Tests with StepVerifier

With `spring-security-web` 6.4+, `spring-test`, and `reactor-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void strictFirewallRejectsSemicolonPath() {
    var firewall = new StrictServerWebExchangeFirewall();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/admin;v=1/report")
    );

    StepVerifier.create(
        Mono.defer(() -> firewall.getFirewalledExchange(exchange))
    )
        .expectError(ServerExchangeRejectedException.class)
        .verify();
}

@Test
void strictFirewallAllowsCanonicalPath() {
    var firewall = new StrictServerWebExchangeFirewall();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/public/ping")
    );

    StepVerifier.create(
        Mono.defer(() -> firewall.getFirewalledExchange(exchange))
    )
        .expectNextCount(1)
        .verifyComplete();
}
```

`Mono.defer` ensures both synchronous validation errors and reactive emissions are captured within the `StepVerifier` assertion. This test proves that the **Strict firewall instance** handles the input as expected; it does **not** yet prove that a real server's `WebFilterChainProxy` is actually wired with that instance.

### 11.3. Integration Testing with WebTestClient

```java
@Test
void semicolonPathIsRejectedByDefaultFirewall() {
    client.get().uri("/admin;v=1/report")
        .exchange()
        .expectStatus().isBadRequest();
}
```

The HTTP 400 expectation applies to a WebFlux Security fixture using the default `HttpStatusExchangeRejectedHandler` when the mock request preserves the semicolon up to the firewall. On a real server or behind a proxy, the URI may be rejected or normalized earlier, or a custom rejection handler may return a different status. Never tweak the test with `setAllowSemicolon(true)` to make the request pass; instead, investigate **why the malformed URI is being produced**.

### 11.4. Do Not Relax Security Defaults to "Fix a Test"

Flags like `setAllowSemicolon(true)`, `setAllowUrlEncodedSlash(true)`, or `setUnsafeAllowAnyHttpMethod(true)` must be treated as **security policy changes**, not test utilities. When special URLs are needed, prefer changing the identifier or route format so ingress, WebFlux matchers, and controllers interpret paths consistently.

**Version milestone note:** A WebFlux project on Spring Security 6.3 cannot import `StrictServerWebExchangeFirewall`. Do not write this test class on an older app and blame missing test dependencies; this API was introduced in 6.4.

## 12. Multiple Security Chains: Testing Chain Selection

When both a Bearer API and a browser form/session UI coexist in the same WebFlux application:

```text
@Order(1): /api/**, Bearer JWT, CORS for the SPA API,
           CSRF disabled only if browser auto-sent credentials are never accepted

@Order(2): fallback, form/session, CSRF enabled,
           CSP/HSTS per browser policy
```

A test checking only that `/api/orders` returns 200 **does not prove** `/admin/report` or `/login` is protected. Coverage must include URLs outside the API matcher and verify that no higher-priority chain matches too broadly.

### 12.1. Multi-Chain Reactive Skeleton Example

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
        .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .pathMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
            .anyExchange().authenticated()
        )
        // Only for Bearer-only APIs with an approved threat model.
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browser(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**", "/login", "/error").permitAll()
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated()
        )
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This is a **skeleton replacing the single security chain fixture in Section 5**; do not declare it alongside that fixture without resolving matchers and ordering. For real operation, also configure CORS/headers on each chain and set up a JWT decoder.

### 12.2. Testing API vs Browser Isolation

```java
@Test
void apiAndBrowserChainsEnforceDifferentContracts() {
    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_read")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_admin")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isOk();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

This test assumes handlers for `/api/admin/report`, `/admin/report`, and `/orders` exist. If the API endpoint returns 204, adjust expectations to match the contract. The goal is to prove:

- `securityMatcher` selects the chain first.
- `pathMatchers` only selects authorization rules inside the chosen chain.
- `csrf.disable()` in the API chain **does not disable** CSRF in the browser fallback chain.
- Browser `ROLE_ADMIN` is not equivalent to JWT `SCOPE_admin`.

Also test `GET /api`, `/api/`, `/api-v2/**`, `/admin/**`, and `/unknown` to detect URLs slipping past all chains, especially when ingress performs prefix rewrites.

### 12.3. Do Not Take Boot's Default Fallback for Granted

When an application defines its own `SecurityWebFilterChain` bean, Spring Boot's default Security auto-configuration backs off conditionally. If you only define a narrow `/api/**` chain without a fallback chain, other browser URLs may bypass Spring Security altogether. Testing **a URL outside all narrow matchers** must be mandatory during any migration.

## 13. `@WebFluxTest`: Slice Tests Must Import the App's Security Config

Spring Boot's `@WebFluxTest` sets up the WebFlux slice and `WebTestClient`, but it **does not automatically scan all custom `SecurityWebFilterChain` beans**. If a slice test lacks your security config, endpoints may fall back to default security or skip application rules entirely, producing misleading results.

### 13.1. Slice Test Example with Boot 3.5

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@WebFluxTest(SampleController.class)
@Import({ReactiveProtectionConfig.class, ReactiveCorsConfig.class})
class SampleControllerSecuritySliceTest {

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
    void publicRouteIsAvailable() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }
}
```

If your security config depends on services, repositories, or authentication beans excluded from the slice, supply them deliberately via `@Import`, `@MockitoBean`, or test configurations. **Never disable Security** just to silence missing-bean errors. A slice test that imports security still needs negative tests: regular users blocked from `/admin/**`, POST without a token rejected.

### 13.2. Spring Boot 4 Package Changes

On Boot 4:

```java
// Boot 4: use the new packages instead of Boot 3.5 packages:
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

Modern Spring Framework uses `@MockitoBean` from `org.springframework.test.context.bean.override.mockito.MockitoBean`. Older Boot 3 codebases may use `@MockBean`; consult the migration guide for your target version rather than copying both at once. When testing APIs whose security chain depends on CORS, custom filters, or authentication managers, import **the exact required beans** rather than relying accidentally on slice component scanning.

### 13.3. Functional Routes Require Explicit Configuration

`@WebFluxTest` does not automatically detect every `RouterFunction` bean if the functional routing configuration sits outside the slice scan. For functional routes, explicitly `@Import` the router config or use `@SpringBootTest` for the full application context.

### 13.4. Slice Tests and Full Context Tests Are Not Substitutes

A slice test helps debug a single controller quickly, but it does not necessarily include Gateway filters, every `SecurityWebFilterChain`, method-security services, or production session stores. Keep a set of `@SpringBootTest` tests to verify full integration, plus HTTPS/public smoke tests in your release pipeline.

## 14. Testing a Real Server: Why `mutateWith(mockUser())` Is No Longer Enough

`@SpringBootTest(webEnvironment = RANDOM_PORT)` starts the web server on a random TCP port. In this mode, `WebTestClient` acts as a real HTTP client, and requests are processed **inside the server process**. Spring Security mock-server context mutators **do not travel over the network**.

### 14.1. Real HTTP Basic Example

```java
// Imports for Spring Boot 3.5; on Boot 4 check the package table in Section 4.
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
@Import(TestUserStore.class)
class ReactiveRealHttpSecurityTest {

    @Autowired WebTestClient client;

    @Test
    void requestWithoutCredentialsIsUnauthorized() {
        client.get().uri("/admin/report")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void httpBasicWithValidCredentialsIsAllowed() {
        client.get().uri("/admin/report")
            .headers(h -> h.setBasicAuth(
                "admin", "test-only-admin-password"))
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void httpBasicUserWithoutAdminRoleIsForbidden() {
        client.get().uri("/admin/report")
            .headers(h -> h.setBasicAuth(
                "viewer", "test-only-password"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

This example assumes `SampleController` and `ReactiveProtectionConfig` are in the application context; `TestUserStore` must not conflict with an existing user store. Test credentials are dummy data for test environments only; never use `{noop}` passwords in production.

**Fundamental difference:**

```text
Mock context:
  client.mutateWith(mockUser("admin")) -> mock ServerWebExchange
  -> Security filters see a fake principal

RANDOM_PORT server:
  client.get().headers(setBasicAuth("admin", "..."))
  -> Real HTTP request over TCP
  -> Server invokes authentication provider/user store
  -> SecurityContext is created only if credentials are valid
```

`@WithMockUser` on the test thread also does not authenticate requests against a live server process: requests run on separate server threads and contexts. To test real Bearer tokens, send `Authorization: Bearer ...` using an appropriate test key/issuer instead of `mockJwt()`.

### 14.2. When to Use `bindToServer`

```java
WebTestClient live = WebTestClient
    .bindToServer()
    .baseUrl("http://localhost:8080")
    .build();

live.get().uri("/public/ping")
    .exchange()
    .expectStatus().isOk();
```

This pattern targets an already-running standalone server; for Boot integration tests with `RANDOM_PORT`, prefer injecting the Boot-configured `WebTestClient` bound to the random port instead of hard-coding 8080. `bindToServer` does not transmit mock security context mutators over TCP.

### 14.3. Cookies and Sessions Must Be Preserved Across Requests

Do not assume `WebTestClient` maintains a full browser cookie jar like Chrome. When testing login, logout, and `WebSession`:

1. GET the endpoint that issues the session cookie and/or CSRF token.
2. Extract `Set-Cookie` / `ResponseCookie` values from the response.
3. Pass the relevant cookies into subsequent requests using `.cookie(name, value)` or a dedicated cookie-aware client wrapper.
4. POST login with a valid CSRF token, capturing the new session cookie if the server rotates sessions.
5. GET a private URL with the new cookie; verify authentication succeeds.
6. POST logout with a valid CSRF token; verify the old session and token no longer work.

Do not send only a CSRF cookie while dropping the WebSession cookie; the default repository may store the CSRF token in the WebSession. In multi-replica deployments, test that requests hitting a different pod still resolve the security context from the shared session store.

### 14.4. Things Tested Over Network That Still Bypass CDN/Proxy

`RANDOM_PORT` exercises the real HTTP server and application authentication, but it **does not necessarily** replicate:

- TLS termination at ingress, `Forwarded` / `X-Forwarded-Proto`.
- CDN serving HTML/static assets and frontend CSP.
- Browser cookie `SameSite` or third-party cookie restrictions.
- Gateway route rewrites, WAF rules, and external firewall normalization.
- Rolling deploys with shared Redis sessions across multiple versions.

Therefore, run a smoke test suite against **public staging HTTPS** before promotion.

## 15. Diagnosing Unexpected WebFlux Security Test Failures

### Issue A — `mockUser()` Is Present, Yet the Endpoint Still Returns 401

**Check:** Does the mock-context client apply `.apply(springSecurity())`? Are `SecurityWebFilterChain` and `WebFilterChainProxy` in the context? Is the test targeting `bindToServer`/`RANDOM_PORT` instead of in-memory execution?

**Fix:** For mock contexts, bind to the application context with `springSecurity()` and the test mutator; for live HTTP, send real Basic/Bearer credentials. Do not put `@WithMockUser` on a TCP test expecting the server to recognize the user.

### Issue B — `@WebFluxTest` Returns 200 for an ADMIN URL Blocked in Production

**Likely cause:** The slice did not import the custom security config; the controller is tested in isolation or the test client bypasses the Security WebFilter.

**Fix:** `@Import` the chain config and minimal dependencies, apply `springSecurity()`, and add negative tests for USER and anonymous requests. Use `@SpringBootTest` when you need full security stack coverage.

### Issue C — WebFlux Test Sends `csrf()` Yet Still Receives 403

**Likely cause:** The request matched the wrong chain, the user lacks authority, a custom CSRF repository/handler is in play, the request lacks the expected session, or the token is invalid.

**Fix:** Add positive and negative controls, inspect `CsrfWebFilter`, `ServerCsrfTokenRepository`, and safe exception logs. Never disable `csrf` to force the test green.

### Issue D — POST Without a Token Returns 200

**This is an immediate red flag.** Possible causes:

- Security filters are not attached to the test client.
- The selected chain has `csrf.disable()`.
- CSRF request matchers or ignore rules exempt the endpoint.
- The HTTP method is actually a safe method rather than POST.
- A test helper or filter is injecting a token unintentionally.

Inspect the exact URL, method, matched chain, and active WebFilters; never treat a 200 here as healthy functionality.

### Issue E — Mock JWT Has the Scope, Yet Still Returns 403

**Likely cause:** Wrong authority string (`ROLE_ADMIN` vs `SCOPE_admin`), a different `hasAuthority` rule, a custom converter/config, or the request fell into the browser chain.

**Fix:** Test `mockJwt().authorities(...)` with the exact expected authority, and inspect `/api/**` matchers and authorization callbacks. Putting a `scope` claim inside a mock JWT does not prove your converter ran if you manually specify authorities.

### Issue F — `mockJwt()` Test Passes, Real JWT Server Returns 401

**Cause:** The mutator skips signature parsing and verification, whereas the real server requires a valid decoder, issuer, audience, and JWKS.

**Fix:** Add an integration test using a real `ReactiveJwtDecoder` and tokens signed by a test issuer/key; test 401 invalid/expired signatures separately from 403 missing scopes.

### Issue G — OPTIONS Preflight Returns 401 or 403

**Check:** Reactive CORS source package, allowed origins/methods/headers, whether the chain matches OPTIONS, ingress blocking OPTIONS, and credentials policy.

**Fix:** Configure CORS before authentication in the security pipeline. `permitAll()` on OPTIONS is insufficient without `Access-Control-Allow-Origin`. Browsers will still require a CSRF token for cookie-backed POSTs.

### Issue H — CSP/HSTS Missing in Tests

**Check:** Was CSP explicitly configured (it is not enabled by default)? Did the response pass through the chain that writes headers? Are you testing HSTS over in-memory HTTP instead of public HTTPS? Is HTML served by a CDN rather than the backend?

**Fix:** Apply CSP on the proper HTML response/chain, verify public HTTPS/HSTS and trusted forwarded headers. Never disable all security headers because a single directive broke UI rendering.

### Issue I — Firewall Test Returns 400 Locally, Yet Ingress Returns 404 or 200

**Cause:** The URL was normalized by a proxy or parser before reaching `StrictServerWebExchangeFirewall`, or a custom rejection handler altered the status code.

**Fix:** Combine direct firewall unit tests, `WebTestClient` context tests, and authorized `curl --path-as-is` checks through ingress. Verify canonical paths; do not casually allow encoded slashes or semicolons.

### Issue J — `No qualifying bean of type SecurityWebFilterChain`

**Likely cause:** The slice test failed to import the `@Configuration` declaring the security chain, mixed Servlet and Reactive stacks, or lacked a required authentication/CORS source bean.

**Fix:** Verify `WebApplicationType`, import the chain config and its dependencies, and inspect Boot's auto-configuration conditions. Never solve this by disabling Security globally.

### Issue K — `mockUser()` from One Test Bleeds into the Next Test

**Investigate:** Are you using a static/shared test client with permanent mutators or `defaultHeaders`? Is `@WithMockUser` placed at the class level, or is a custom Reactor context not isolated?

**Fix:** Create a fresh test client in `@BeforeEach`, apply mutators per request, and avoid unintended shared sessions/cookies. Avoid overusing `@DirtiesContext` to mask state leakage when fixing the fixture solves the root cause.

### Issue L — `@WebFluxTest` Fails to Detect Functional Routes

**Cause:** Slice tests typically scan controllers and a subset of web components; `RouterFunction` beans are not auto-imported like in a full context.

**Fix:** `@Import` the router configuration along with the security configuration, or switch to `@SpringBootTest`. Do not mistake a 404 from an unloaded functional route for an authorization failure.

## 16. Pre-Upgrade and Config-Change Regression Matrix

| Target | Request / Test | Expected Contract |
| --- | --- | --- |
| Public | GET `/public/ping` | 200, security headers present |
| Anonymous private | GET `/admin/report` without auth | 401 or login redirect per entry point |
| User role | `mockUser().roles("USER")` GET admin | 403 |
| Admin role | `mockUser().roles("ADMIN")` GET admin | 200, security headers present |
| CSRF negative | User + POST `/orders` without token | 403 |
| CSRF positive | User + `csrf()` POST `/orders` | Passes CSRF, expected handler response |
| CSRF stale | Old cookie/WebSession token after logout | Rejected; refresh required before POST |
| API JWT missing scope | `mockJwt(SCOPE_read)` GET admin API | 403 |
| API JWT valid scope | `mockJwt(SCOPE_admin)` GET admin API | Passes authorization |
| Real invalid JWT | Bad signature or expired Bearer token over TCP | 401 |
| CORS positive | OPTIONS from allowlisted origin | Proper allow-origin, preflight unauthenticated |
| CORS negative | OPTIONS from untrusted origin | No CORS permission granted |
| CSP | GET HTML/backend response | Expected CSP per chain and actual page |
| HSTS | Public HTTPS GET | Expected HSTS for hostname |
| Firewall | Semicolon/duplicate slash, TRACE | Does not bypass security or routing |
| Session | Login, cookie rotation, logout | Old session invalidated |
| Multi-chain | `/api/**` and `/admin/**` | Correct chain selected, fallback protects remaining URLs |
| Proxy path | Public URL after rewrite | Matcher and handler see the same canonical path |
| Management endpoints | Actuator on configured port | Exposure and auth match policy |

Test both **negative and positive** cases. A 403 can originate from CSRF, authorization, CORS, or a custom filter; avoid relying on a single assertion to conclude which layer enforced it.

## 17. Workflow for Building a Maintainable WebFlux Security Test Suite

1. **Record resolved versions**: Boot, Framework, Security, `spring-security-test`, Reactor/Netty, and JUnit.
2. **Map the web stack**: Confirm the app truly uses Reactive `ServerHttpSecurity`, not merely a WebFlux dependency sitting alongside Spring MVC.
3. **Document the chain manifest**: `@Order`, `securityMatcher`, authorization rules, CSRF, CORS, CSP/HSTS, sessions, and authentication.
4. **Build the mock context client**: `bindToApplicationContext` + `apply(springSecurity())`.
5. **Create a minimal fixture**: one public GET, one admin GET, one state-changing POST, and one JWT API endpoint if applicable.
6. **Write negative tests first**: anonymous private access, USER on admin, POST without CSRF, untrusted origin, malformed URLs.
7. **Add positive tests**: ADMIN, valid CSRF, allowlisted CORS, CSP/nosniff, valid JWT scope.
8. **Choose the right mutator**: `mockUser` for role-based, `mockJwt` for Resource Server, `mockOAuth2Login` for OAuth2, `csrf()` for valid tokens.
9. **Add slice or full-context tests**: `@WebFluxTest` must import custom security; `@SpringBootTest` covers real beans.
10. **Add live HTTP tests**: real credentials, JWT decoder, WebSession cookies, and login/logout over `RANDOM_PORT`.
11. **Verify staging HTTPS**: browser cookies/CORS/CSP, TLS/HSTS, proxy rewrites, and firewall semantics.
12. **Track regressions**: when upgrading Spring Security, preserve test contracts rather than changing expected statuses just to make the suite pass.

## 18. Practice Exercises

### Exercise 1 — Attaching Proper Security Test Support

Create a WebFlux application with `/public/ping` and `/admin/report`. Configure `WebTestClient.bindToApplicationContext(applicationContext).apply(springSecurity())`. Prove that:

- Unauthenticated GET to public returns 200.
- Unauthenticated GET to admin is blocked.
- `mockUser("viewer").roles("USER")` receives 403.
- `mockUser("admin").roles("ADMIN")` receives 200.

### Exercise 2 — CSRF and Authentication Together

Add `POST /orders` to the browser chain. Write a test showing an authenticated user without a token gets 403, and a test with `mutateWith(csrf())` succeeds. Explain why `permitAll()` does not replace CSRF and why a 403 requires a positive control.

### Exercise 3 — JWT Scopes Instead of Roles

Create a Bearer API chain `/api/**` where `/api/admin/**` requires `SCOPE_admin`. Write tests for `mockJwt()` without the scope and with the scope. Then add an HTTP integration test using a real signed token with the wrong scope; compare a 401 authentication failure against a 403 authorization denial.

### Exercise 4 — CORS Preflight

A frontend at `https://app.example.com` calls `POST /orders` with `X-CSRF-TOKEN` and cookies. Write two OPTIONS tests for valid and invalid origins; observe `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials`. Explain why a 200 preflight does not prove the browser will send cookies.

### Exercise 5 — CSP, HSTS, and Frontend HTML

Configure a baseline CSP on the Reactive chain and test `Content-Security-Policy` and `X-Content-Type-Options` via `WebTestClient`. If HTML is served by a CDN, design a separate smoke test against the public HTML URL covering CSP `connect-src` and HSTS over HTTPS.

### Exercise 6 — Firewall and Unusual URLs

Use `StrictServerWebExchangeFirewall` (6.4+) and `StepVerifier` to verify semicolon paths are rejected. Use a `WebTestClient` context test to assert HTTP 400, then check through ingress whether a proxy rewrites the path. Never enable `setAllowSemicolon(true)` just to make the test pass.

### Exercise 7 — Slice Test Missing Security Config

Create `@WebFluxTest(SampleController.class)`. Observe what happens when the custom `SecurityWebFilterChain` is not imported, then add `@Import(ReactiveProtectionConfig.class)` and the CORS config. Add negative tests proving you are testing the **actual security policy**, not just the controller.

### Exercise 8 — Session Login/Logout Over RANDOM_PORT

With `@SpringBootTest(RANDOM_PORT)`, use an isolated test user store and `WebTestClient` to send Basic auth or a real form login flow. Preserve cookies across requests, and test session behavior plus CSRF tokens after login and logout. Explain why in-memory `mockUser()` cannot replace real HTTP authentication verification.

## 19. Technical Checklist Before Finishing Tests or Merging a PR

- [ ] `spring-security-test` is in **test scope**, aligned with `spring-security-web`/`spring-security-config` managed by the Boot BOM.
- [ ] Tests actually run WebFlux rather than accidentally selecting Spring MVC when both starters are present.
- [ ] In-memory `WebTestClient` uses `bindToApplicationContext` and `apply(springSecurity())`, or a verified equivalent configuration.
- [ ] `@WebFluxTest` explicitly imports custom `SecurityWebFilterChain`, CORS, authentication/test configuration, and functional routes if used.
- [ ] Boot 3.5 and Boot 4 test annotation packages are not mixed.
- [ ] Negative tests exist for anonymous private access, insufficient USER roles, and authorized ADMIN access—not just 200s.
- [ ] `mockUser()` and `@WithMockUser` are used only in mock contexts, not expected to carry principals over TCP.
- [ ] `mockJwt()`/`mockOpaqueToken()` specify accurate authorities/claims; separate tests verify real JWT decoders, issuers, signatures, and audiences when needed.
- [ ] Browser POST without a CSRF token **is rejected**; POST with a valid token proceeds; invalid/stale token tests match the app's repository behavior.
- [ ] The `csrf()` helper is not used to claim a real browser reads and submits cookies/tokens; cookie-aware or browser E2E tests exist.
- [ ] CORS OPTIONS requests use the Reactive source, allowlisted origins succeed, and untrusted origins receive no allow-origin header.
- [ ] CSP/nosniff headers are verified on Spring responses; frontend/CDN HTML CSP is verified on its actual host.
- [ ] HSTS is verified over public HTTPS (including reverse proxies), not inferred from in-memory HTTP.
- [ ] HTTP firewall behavior is tested on Spring Security 6.4+ so semicolon, encoded, or traversal URLs cannot bypass authentication.
- [ ] Multi-chain configurations define `@Order`, specific matchers, and a fallback chain; Bearer API chains do not disable CSRF for browser routes.
- [ ] Login, logout, WebSession cookies, and session rotation are tested over `RANDOM_PORT` or an equivalent environment.
- [ ] HTTP tests use scoped test credentials/tokens; no real passwords, session cookies, or Bearer tokens are leaked into logs or artifacts.
- [ ] Regression suite remains stable across Spring Security/Boot upgrades without relaxing expected statuses to mask policy bugs.

## 20. Official References

1. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `bindToApplicationContext`, `apply(springSecurity())`, and Reactive test client setup.
2. [Spring Security — Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html) — `@WithMockUser` and `mockUser()` for `WebTestClient`.
3. [Spring Security — Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `SecurityMockServerConfigurers.csrf()`.
4. [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html) — `mockJwt()`, `mockOpaqueToken()`, `mockOAuth2Login()`, `mockOidcLogin()`, `mockOAuth2Client()`.
5. [Spring Security Javadoc — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html) — signatures, mutators, `springSecurity`, and `csrf`.
6. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@SpringBootTest`, `RANDOM_PORT`, `@WebFluxTest`, and `@AutoConfigureWebTestClient`; match your Boot version.
7. [Spring Boot 3.5 — Testing](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html) and [Spring Boot 4.x — Testing](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — comparing annotation package differences and test starter layout.
8. [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity` and `SecurityWebFilterChain`.
9. [Spring Security — Reactive HTTP Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) — `pathMatchers`, `hasRole`, `hasAuthority`, and `anyExchange`.
10. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — `CsrfWebFilter`, token repositories, BREACH/deferred tokens, and token lifecycle.
11. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — CORS sources, preflight handling, and origin allowlists.
12. [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — CSP, HSTS, nosniff, and other security headers.
13. [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — Strict firewall, path normalization, allowed methods, and rejection handling.
14. [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html) — overview of test support, method security, and WebFlux test setup.

**Self-assessment questions:** Why is `bindToController` insufficient for verifying CSRF and authorization? What does `springSecurity()` add to a mock `WebTestClient`? When should you use `mockUser()`, `mockJwt()`, and `csrf()`? Why does `@WithMockUser` not authenticate HTTP requests on `RANDOM_PORT`? Why do you need both a POST without a token and a POST with a token? Does a valid CORS preflight prove the browser will send session cookies? And which tests demonstrate that the firewall, CSP/HSTS, and fallback chain still work after an upgrade?
