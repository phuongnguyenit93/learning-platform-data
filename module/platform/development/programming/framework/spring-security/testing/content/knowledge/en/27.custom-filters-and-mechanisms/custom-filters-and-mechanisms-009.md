# WebFilter and custom authentication mechanisms in Reactive

## 1. The problem: adding a custom authentication mechanism that stays testable end to end

A Spring WebFlux application exposes a partner API: `GET /api/secure/report`. Partners must send a test key via the `X-API-Key` header, after which Spring Security establishes identity `partner-service` with authority `REPORT_READ`. Another endpoint, `GET /api/secure/admin`, requires role `ADMIN`, so the partner key must not be allowed to access it.

When writing tests, there are two very different paths:

- Using `mockUser()` or `@WithMockUser` to pre-populate an `Authentication` in the context. This tests **authorization**, yet can bypass the logic that reads and verifies the API key.
- Sending the `X-API-Key` header via `WebTestClient` **without attaching mock authentication**. The request must then traverse `ServerAuthenticationConverter`, `ReactiveAuthenticationManager`, `AuthenticationWebFilter`, and finally authorization rules.

In the `SPRING_SECURITY_TESTING` module, you verify authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive, including MockMvc, WebTestClient, SecurityContext, and mocked JWT/OAuth2/OIDC. This lesson focuses on the **Custom Filters and Mechanisms** chapter in WebFlux: how to build a testable Reactive authentication mechanism without confusing an ordinary `WebFilter` with Spring Security's authentication pipeline.

After this lesson, you can:

1. Explain the roles of `WebFilter`, `SecurityWebFilterChain`, and `AuthenticationWebFilter`.
2. Separate **credential extraction** (converter) from **credential verification** (manager).
3. Position filters appropriately using `SecurityWebFiltersOrder` and use `ReactiveSecurityContextHolder` properly.
4. Test `200`, `401`, `403`, missing headers, wrong API keys, and insufficient permissions using `WebTestClient`.
5. Distinguish tests using mocked principals from tests genuinely exercising custom authentication.
6. Identify risks around manual `subscribe()`, disabling CSRF carelessly, registering a filter twice, or hand-rolling JWT/OIDC verification instead of standard components.

## 2. How does `WebFilter` differ from `AuthenticationWebFilter`?

### 2.1. `WebFilter` is WebFlux's general interception hook

In Spring WebFlux, a `WebFilter` can observe or modify requests/responses before or after downstream components. Its primary method is:

~~~java
Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain);
~~~

Example filter adding a diagnostic header:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
class DiagnosticHeaderWebFilter implements WebFilter {
    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        exchange.getResponse()
                .getHeaders()
                .add("X-Diagnostic-Filter", "applied");

        return chain.filter(exchange);
    }
}
~~~

This snippet only illustrates an ordinary `WebFilter`. Such a header **is not proof of verified identity**. Filters should also never read or log credentials merely for diagnostics.

### 2.2. Authentication is a structured pipeline

Spring Security WebFlux provides `AuthenticationWebFilter` to coordinate multiple components:

| Component | Responsibility |
| --- | --- |
| `ServerWebExchangeMatcher` | Decides which requests should attempt this authentication mechanism |
| `ServerAuthenticationConverter` | Reads the HTTP request and turns credentials into an **unauthenticated** `Authentication` |
| `ReactiveAuthenticationManager` | Verifies credentials and returns an authenticated `Authentication`, or emits an authentication error |
| `ServerSecurityContextRepository` | Determines how the security context is read/saved when persistence is needed |
| `ServerAuthenticationSuccessHandler` | Handles post-authentication success; by default can continue the filter chain |
| `ServerAuthenticationFailureHandler` | Handles authentication failures; writes an appropriate response rather than letting the request continue |
| `SecurityWebFilterChain` | Positions filters and enforces CSRF, authentication, authorization, and exception handling |

Overall flow:

~~~mermaid
flowchart TD
    A["GET /api/secure/report"] --> B["SecurityWebFilterChain"]
    B --> C{"AuthenticationWebFilter matcher matches?"}
    C -- "No" --> G["Downstream filters"]
    C -- "Yes" --> D["ServerAuthenticationConverter reads X-API-Key"]
    D --> E{"Credentials present?"}
    E -- "No" --> G
    E -- "Yes" --> F["ReactiveAuthenticationManager"]
    F -- "Invalid" --> H["Authentication failure handler: 401"]
    F -- "Valid" --> I["Authentication written to Reactor SecurityContext"]
    I --> G
    G --> J{"Authorization rule"}
    J -- "Unauthenticated" --> K["Authentication entry point: 401"]
    J -- "Insufficient permissions" --> L["Access denied: 403"]
    J -- "Authorized" --> M["Controller: 200"]
~~~

**Design rule:** the converter step must not treat credentials as trusted; the manager step decides whether to authenticate. Never read `X-API-Key` and attach an `authenticated=true` principal directly inside an arbitrary `WebFilter`.

## 3. How is Reactive SecurityContext propagated?

Spring Security in WebFlux uses `ReactiveSecurityContextHolder` to store and retrieve `SecurityContext` via **Reactor Context**, rather than relying on a fixed `ThreadLocal` across the entire request lifecycle.

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentClientName() {
    return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication())
            .map(Authentication::getName);
}
~~~

A properly configured `AuthenticationWebFilter` puts the verified authentication into the appropriate context so authorization and downstream controllers/services see the principal.

Do not call `SecurityContextHolder.getContext().setAuthentication(...)` from a WebFlux filter expecting publishers on other threads to see that identity. Nor should you call `subscribe()` inside a filter to spin off an independent stream: **return** `Mono<Void>` from `chain.filter(exchange)` or the composed pipeline so Spring drives subscription, error handling, and context propagation.

When using `NoOpServerSecurityContextRepository`, authentication applies to the current request without **being saved as session authentication** for the next request. "Not saving security context" does not automatically mean every other component blocks all forms of sessions or cookies.

## 4. Designing the demo API key and HTTP contract

We use two protected endpoints and one public endpoint:

| Request | Rule | Result |
| --- | --- | --- |
| `GET /api/public` | `permitAll()` | `200` without sending a key |
| `GET /api/secure/report` | `hasAuthority('REPORT_READ')` | `200` with valid API key |
| `GET /api/secure/admin` | `hasRole('ADMIN')` | `403` with partner key having only `REPORT_READ` |
| `GET /api/secure/report` missing `X-API-Key` | Requires authenticated | `401` |
| `GET /api/secure/report` with wrong key | Manager rejects credentials | `401` |

An API key is a **bearer secret**: anyone holding the valid value proves they are the partner under the current policy. Never use an `X-User` header or client-asserted partner name to decide authentication. In production, keys must have sufficient entropy, be stored securely (preferring hashes with an appropriate policy), support rotation/revocation, and travel strictly over HTTPS. The example uses a hardcoded key **strictly for tests**—never use it in production.

Example WebFlux controller:

~~~java
import java.security.Principal;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class PartnerApiController {

    @GetMapping("/api/public")
    Mono<String> publicInfo() {
        return Mono.just("public");
    }

    @GetMapping("/api/secure/report")
    Mono<Map<String, String>> report(Mono<Principal> principal) {
        return principal.map(p -> Map.of(
                "client", p.getName(),
                "report", "summary"));
    }

    @GetMapping("/api/secure/admin")
    Mono<String> admin() {
        return Mono.just("administration");
    }
}
~~~

Typical Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

The example uses Spring Boot WebFlux and Spring Security supporting `AuthenticationWebFilter`, `ServerAuthenticationConverter`, and `SecurityWebFiltersOrder`. A project having both Servlet and WebFlux starters must verify which application type booted; if Spring MVC is active, you cannot assume the Reactive filter chain runs.

## 5. Step 1: `ServerAuthenticationConverter` reads the header

The converter receives `ServerWebExchange` and returns an unauthenticated `Mono<Authentication>`, or `Mono.empty()` when the request supplies no credentials.

~~~java
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.authentication
        .ServerAuthenticationConverter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class ApiKeyHeaderConverter
        implements ServerAuthenticationConverter {

    static final String HEADER = "X-API-Key";

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        String rawKey = exchange.getRequest()
                .getHeaders()
                .getFirst(HEADER);

        if (rawKey == null) {
            // No credentials to attempt authentication.
            return Mono.empty();
        }

        // Do NOT mark the caller authenticated at this step.
        return Mono.just(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "api-key-candidate", rawKey));
    }
}
~~~

Here `UsernamePasswordAuthenticationToken` is borrowed solely as a credential carrier for the demo. In larger systems, define a dedicated `Authentication` type such as `ApiKeyAuthenticationToken` to avoid confusing API keys with passwords and reduce the risk of another manager mishandling it.

**Distinguishing three outcomes:**

- **Missing header** → `Mono.empty()`: the filter skips authentication, the request proceeds, and the authorization layer decides whether an identity is required.
- **Header present with blank/wrong value** → creates an **unauthenticated** authentication; the manager must reject it.
- **Header present with valid value** → the converter still creates only an unauthenticated authentication; the manager must verify it before returning an authenticated one.

Production should reject duplicate headers, malformed values, oversized values, and ambiguous inputs. The example uses `getFirst()` to keep instructional logic brief; it is **not** a complete parser for API keys in open environments.

## 6. Step 2: `ReactiveAuthenticationManager` validates credentials

The manager is responsible for verifying the key and returning an authenticated principal only when valid. The example below uses a fixed secret fixture inside test code:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.ReactiveAuthenticationManager;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
class ApiKeyAuthenticationConfiguration {

    static final String DEMO_KEY = "test-only-partner-key-123456";

    @Bean
    ReactiveAuthenticationManager apiKeyAuthenticationManager() {
        return candidate -> {
            if (!(candidate instanceof UsernamePasswordAuthenticationToken)) {
                return Mono.empty();
            }

            Object credentials = candidate.getCredentials();
            if (!(credentials instanceof String suppliedKey)
                    || !MessageDigest.isEqual(
                        suppliedKey.getBytes(StandardCharsets.UTF_8),
                        DEMO_KEY.getBytes(StandardCharsets.UTF_8))) {
                return Mono.error(
                    new BadCredentialsException("Invalid API key"));
            }

            return Mono.just(new UsernamePasswordAuthenticationToken(
                    "partner-service",
                    null,
                    List.of(new SimpleGrantedAuthority("REPORT_READ"))));
        };
    }
}
~~~

Explanation:

1. `candidate` arrives from the converter; initially it is unauthenticated.
2. The manager checks credential contents. `MessageDigest.isEqual(...)` avoids short-circuiting string comparisons on the first mismatched character; production still needs secure secret storage, length checks, key generation policies, and rotation.
3. For an invalid key, the manager emits `BadCredentialsException`. The filter routes this error through the authentication failure handler.
4. For a valid key, the `UsernamePasswordAuthenticationToken(principal, credentials, authorities)` constructor builds an authenticated token. Credentials are set to `null` to avoid retaining a copy of the key on the principal circulating during the request.
5. The partner's authority is strictly `REPORT_READ`; it does **not** automatically get `ROLE_ADMIN`.

Never write a manager like `return Mono.just(new UsernamePasswordAuthenticationToken(rawKey, rawKey, allRoles))` before validating the key: that grants permissions directly to unverified client input.

### 6.1. Authentication error vs. missing permissions

- Wrong key: **authentication failure** → `401 Unauthorized` response via failure handler.
- Valid key lacking `ROLE_ADMIN`: authentication succeeds, **authorization failure** → `403 Forbidden`.
- Missing key on a `permitAll()` endpoint: authentication not required → `200 OK`.

In a real system, error codes and bodies must align with the security contract. Never echo back the received key, a hash of the key, or details that help guess keys in responses.

## 7. Step 3: wiring `AuthenticationWebFilter` into `SecurityWebFilterChain`

Instead of managing `SecurityContext` manually inside a plain `WebFilter`, configure Spring Security's `AuthenticationWebFilter` and place it at `SecurityWebFiltersOrder.AUTHENTICATION`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.authentication.ReactiveAuthenticationManager;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication
        .AuthenticationWebFilter;
import org.springframework.security.web.server.authentication
        .HttpStatusServerEntryPoint;
import org.springframework.security.web.server.authentication
        .ServerAuthenticationEntryPointFailureHandler;
import org.springframework.security.web.server.authorization
        .HttpStatusServerAccessDeniedHandler;
import org.springframework.security.web.server.context
        .NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher
        .PathPatternParserServerWebExchangeMatcher;

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class PartnerApiSecurityConfiguration {

    @Bean
    SecurityWebFilterChain partnerApiSecurity(
            ServerHttpSecurity http,
            ReactiveAuthenticationManager apiKeyAuthenticationManager) {

        AuthenticationWebFilter apiKeyFilter =
                new AuthenticationWebFilter(apiKeyAuthenticationManager);

        apiKeyFilter.setServerAuthenticationConverter(
                new ApiKeyHeaderConverter());
        apiKeyFilter.setRequiresAuthenticationMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                        "/api/secure/**"));
        apiKeyFilter.setSecurityContextRepository(
                NoOpServerSecurityContextRepository.getInstance());
        apiKeyFilter.setAuthenticationFailureHandler(
                new ServerAuthenticationEntryPointFailureHandler(
                        new HttpStatusServerEntryPoint(
                                HttpStatus.UNAUTHORIZED)));

        return http
                .securityContextRepository(
                        NoOpServerSecurityContextRepository.getInstance())
                .addFilterAt(
                        apiKeyFilter, SecurityWebFiltersOrder.AUTHENTICATION)
                .authorizeExchange(exchanges -> exchanges
                    .pathMatchers("/api/public").permitAll()
                    .pathMatchers(HttpMethod.GET, "/api/secure/report")
                        .hasAuthority("REPORT_READ")
                    .pathMatchers(HttpMethod.GET, "/api/secure/admin")
                        .hasRole("ADMIN")
                    .anyExchange().denyAll())
                .exceptionHandling(errors -> errors
                    .authenticationEntryPoint(
                        new HttpStatusServerEntryPoint(
                                HttpStatus.UNAUTHORIZED))
                    .accessDeniedHandler(
                        new HttpStatusServerAccessDeniedHandler(
                                HttpStatus.FORBIDDEN)))
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .build();
    }
}
~~~

**Explanation of configuration decisions:**

- `setRequiresAuthenticationMatcher("/api/secure/**")`: asks the API key filter to attempt authentication only on the selected endpoints. For `/api/public`, the converter does not need to run.
- `addFilterAt(..., SecurityWebFiltersOrder.AUTHENTICATION)`: places the filter **inside** the Spring Security filter chain at the authentication slot, rather than registering an arbitrary WebFilter with ambiguous ordering.
- `NoOpServerSecurityContextRepository`: the app does not persist API-key authentication for subsequent requests; each protected request must present its own credentials.
- `authenticationEntryPoint(401)` and `accessDeniedHandler(403)`: establish a clear response contract for HTTP clients.
- `anyExchange().denyAll()`: unlisted HTTP routes cannot be accessed inadvertently.
- `httpBasic` and `formLogin` are disabled in this **standalone API-key demo** to avoid mixing extra authentication mechanisms outside the example's scope.
- `csrf` is disabled **strictly under the demo assumption of a stateless API not relying on browser cookies/sessions**. If an application supports forms, sessions, or browser credentials, evaluate CSRF and generally retain appropriate protection; never treat this example as a blanket rule to disable CSRF everywhere.

### 7.1. Why not declare `AuthenticationWebFilter` as a global WebFilter bean?

In WebFlux, `WebFilter` beans can be applied as **global web filters**. If you both register `AuthenticationWebFilter` as a global `WebFilter` bean and insert the same instance into `SecurityWebFilterChain`, it risks running **twice** or in the wrong position.

The example above **instantiates the filter inside the `SecurityWebFilterChain` factory method** without exposing it as a standalone `WebFilter` bean. Only `ReactiveAuthenticationManager` is managed as a bean. This keeps the filter inside the right security chain with intentional ordering.

### 7.2. When multiple security chains exist

An application might need:

- One chain for `/api/**` using API keys / Bearer tokens.
- Another chain for browsers using form/OIDC login with CSRF and sessions.
- A fallback chain denying unpublished paths.

Use `securityMatcher(...)` and `@Order` to select the right chain, ensuring **every request** falls into an intended chain. Never create a chain matching only `/api/**` and assume remaining paths are protected automatically; without a fallback chain, unmatched paths may bypass that security chain.

## 8. Testing with `WebTestClient` without mocking authentication

To verify the API key mechanism itself, requests must send **real headers** to the filter inside the application context. Do not use `mockUser()` for the cases below, because a mocked principal bypasses the converter/manager under test.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ApiKeyWebFluxSecurityTests {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void publicEndpointNeedsNoKey() {
        client.get()
              .uri("/api/public")
              .exchange()
              .expectStatus().isOk()
              .expectBody(String.class).isEqualTo("public");
    }

    @Test
    void missingKeyIsUnauthorized() {
        client.get()
              .uri("/api/secure/report")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void invalidKeyIsUnauthorized() {
        client.get()
              .uri("/api/secure/report")
              .header("X-API-Key", "incorrect-key")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void blankKeyIsUnauthorized() {
        client.get()
              .uri("/api/secure/report")
              .header("X-API-Key", "")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void validKeyCreatesPrincipalAndAllowsReport() {
        client.get()
              .uri("/api/secure/report")
              .header(
                  "X-API-Key",
                  ApiKeyAuthenticationConfiguration.DEMO_KEY)
              .exchange()
              .expectStatus().isOk()
              .expectBody()
              .jsonPath("$.client").isEqualTo("partner-service")
              .jsonPath("$.report").isEqualTo("summary");
    }

    @Test
    void validKeyWithoutAdminAuthorityIsForbidden() {
        client.get()
              .uri("/api/secure/admin")
              .header(
                  "X-API-Key",
                  ApiKeyAuthenticationConfiguration.DEMO_KEY)
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void userControlledIdentityHeaderCannotBypassAuthentication() {
        client.get()
              .uri("/api/secure/report")
              .header("X-User", "admin")
              .exchange()
              .expectStatus().isUnauthorized();
    }
}
~~~

The test context assumes `PartnerApiController`, `ApiKeyAuthenticationConfiguration`, and `PartnerApiSecurityConfiguration` from Sections 4–7 are loaded. Binding this way exercises all WebFlux handlers/filters inside the Spring application context, **without opening a TCP port**. If a project has other controllers/services or multiple security chains, control the test context so requests pass through the right chain.

### 8.1. Meaning of each case

| Test | Converter | Manager | Authorization | Expected |
| --- | --- | --- | --- | --- |
| Public without key | Unmatched / not needed | Does not run | `permitAll` | `200` |
| Report without key | `Mono.empty()` | Does not run | Requires authentication | `401` |
| Report with wrong key | Creates candidate | `BadCredentialsException` | No principal granted | `401` |
| Report with blank key | Creates blank candidate | Rejects | No principal granted | `401` |
| Report with valid key | Creates candidate | Returns principal `partner-service` | Has `REPORT_READ` | `200` |
| Admin with valid key | Creates candidate | Returns principal `partner-service` | Lacks `ROLE_ADMIN` | `403` |
| Spoofed `X-User` | No API key | Does not run | Unauthenticated | `401` |

Specifically, both **wrong key `401`** and **valid key `200`** must exist together. If all requests return `401` due to a misconfigured filter, negative tests alone fail to prove the authentication mechanism actually works.

### 8.2. A subtle bug: mocked principals mask filter bugs

A test like the following can still pass even when the API key manager is broken:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

client.mutateWith(mockUser("pretend-admin").roles("ADMIN"))
      .get()
      .uri("/api/secure/admin")
      .exchange()
      .expectStatus().isOk();
~~~

Because the mocked principal already carries `ROLE_ADMIN`, the API key filter needs no credentials for the endpoint to see the required role. That result only proves **authorization accepts a fake principal with the ADMIN role**; it **does not prove** keys are read, compared, or rejected when invalid.

When testing **custom authentication**, always include real requests with valid and invalid credentials **without attaching a mocked principal**. When testing pure authorization policy, `mockUser()` remains useful and avoids fixture overhead.

## 9. Unit tests for converter and manager

HTTP integration tests are the strongest proof of filter wiring, yet small components should still have unit tests to pinpoint failures quickly.

### 9.1. Converter without header must return `Mono.empty()`

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive
        .MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import reactor.test.StepVerifier;

@Test
void converterIgnoresRequestWithoutApiKey() {
    var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/api/secure/report"));

    StepVerifier.create(
            new ApiKeyHeaderConverter().convert(exchange))
        .verifyComplete();
}
~~~

This test targets only the converter: missing keys produce no authentication, without concluding HTTP returns `401` since the authorization layer is not involved.

### 9.2. Converter must keep authentication unauthenticated

~~~java
@Test
void converterProducesUnauthenticatedCandidate() {
    var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/api/secure/report")
                .header("X-API-Key", "any-value"));

    StepVerifier.create(
            new ApiKeyHeaderConverter().convert(exchange))
        .assertNext(auth -> {
            assertFalse(auth.isAuthenticated());
            assertEquals("any-value", auth.getCredentials());
        })
        .verifyComplete();
}
~~~

This test requires `org.junit.jupiter.api.Assertions.assertFalse` and `assertEquals`. It proves the converter **does not auto-verify credentials**, catching bugs if someone accidentally uses the 3-argument authenticated constructor inside the converter.

### 9.3. Unit testing the manager

~~~java
@Test
void managerRejectsWrongKey() {
    ReactiveAuthenticationManager manager =
            new ApiKeyAuthenticationConfiguration()
                    .apiKeyAuthenticationManager();

    var candidate =
            UsernamePasswordAuthenticationToken.unauthenticated(
                    "api-key-candidate", "wrong");

    StepVerifier.create(manager.authenticate(candidate))
            .expectError(BadCredentialsException.class)
            .verify();
}

@Test
void managerGrantsOnlyReportRead() {
    ReactiveAuthenticationManager manager =
            new ApiKeyAuthenticationConfiguration()
                    .apiKeyAuthenticationManager();

    var candidate =
            UsernamePasswordAuthenticationToken.unauthenticated(
                    "api-key-candidate",
                    ApiKeyAuthenticationConfiguration.DEMO_KEY);

    StepVerifier.create(manager.authenticate(candidate))
            .assertNext(auth -> {
                assertTrue(auth.isAuthenticated());
                assertEquals("partner-service", auth.getName());
                assertTrue(auth.getAuthorities().stream()
                    .anyMatch(a -> a.getAuthority().equals("REPORT_READ")));
                assertFalse(auth.getAuthorities().stream()
                    .anyMatch(a -> a.getAuthority().equals("ROLE_ADMIN")));
            })
            .verifyComplete();
}
~~~

Add imports for `ReactiveAuthenticationManager`, `UsernamePasswordAuthenticationToken`, `BadCredentialsException`, `StepVerifier`, and JUnit assertions. Unit tests verify the converter/manager individually; keep the `WebTestClient` tests from Section 8 to ensure they are **wired properly into the security chain**.

## 10. Testing through a real HTTP server

`WebTestClient.bindToApplicationContext(...)` verifies real web filters and authentication managers inside an **in-process mock server**. When you need to confirm HTTP headers/cookies cross a socket, use a real server on a random port:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApiKeyRealHttpTests {

    @LocalServerPort
    int port;

    @Test
    void apiKeyIsAuthenticatedAcrossRealHttp() {
        WebTestClient http = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();

        http.get()
            .uri("/api/secure/report")
            .header(
                "X-API-Key",
                ApiKeyAuthenticationConfiguration.DEMO_KEY)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.client").isEqualTo("partner-service");

        http.get()
            .uri("/api/secure/report")
            .header("X-API-Key", "wrong")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

This style of test does not use `@WithMockUser` and does not pass a fake `SecurityContext` from JUnit across a socket; the real request carries the key. It additionally proves HTTP binding and request flow into a running WebFlux server.

It does **not** yet verify reverse proxies, TLS, load balancers, or production API-key stores. Those components require environment-appropriate integration/end-to-end tests with dedicated test secrets and policies against logging credentials.

## 11. Common pitfalls in Reactive filters

### 11.1. Calling `subscribe()` or `block()` inside a filter

Wrong:

~~~java
@Override
public Mono<Void> filter(
        ServerWebExchange exchange, WebFilterChain chain) {
    chain.filter(exchange).subscribe(); // Wrong: detaches from pipeline
    return Mono.empty();
}
~~~

Manual `subscribe()` breaks error coordination, context propagation, and request lifecycle, and can even cause overlapping processing. Likewise, never call `block()` on an event-loop thread to look up authentication data. Correctly **return the pipeline**:

~~~java
@Override
public Mono<Void> filter(
        ServerWebExchange exchange, WebFilterChain chain) {
    return chain.filter(exchange);
}
~~~

For database or cache key lookups, use a Reactive repository or client (returning `Mono`) inside `ReactiveAuthenticationManager`, ensuring errors and cancellation follow the active chain.

### 11.2. Setting authentication arbitrarily on `SecurityContextHolder`

A custom `WebFilter` calling:

~~~java
SecurityContextHolder.getContext()
        .setAuthentication(authentication);
~~~

does not guarantee downstream WebFlux operators on other threads will see that identity. Use `AuthenticationWebFilter` and Spring Security's Reactor Context mechanism. Only build custom propagation when there is an explicit reason, and test both subscriber context and HTTP authorization.

### 11.3. Wrong placement or duplicate filter registration

- A plain `@Component WebFilter` is registered on the global chain; `@Order` for global filters is **not** aligned with `SecurityWebFiltersOrder` inside Spring Security.
- `AuthenticationWebFilter` must be inserted via `addFilterAt`/`addFilterBefore`/`addFilterAfter` intentionally, not randomly.
- Avoid exposing the same authentication filter both as a global `WebFilter` bean and inside `SecurityWebFilterChain`.

### 11.4. Converter returning `Mono.empty()` for invalid keys

If the converter treats an invalid key as "no credentials" and lets the filter pass the request along, responses can fall back to anonymous authorization rules. Distinguish **absent credentials** from **supplied but invalid credentials**: the latter must be handled as an authentication failure rather than silently falling back to another identity mechanism.

### 11.5. Inconsistent error handling

Never return `200` with an `"invalid key"` body in an authentication failure handler. Use proper status codes (`401` for bad key/unauthenticated, `403` for authenticated lacking permission), response bodies that hide secrets, and exception handling that never leaks stack traces.

### 11.6. Accidentally granting permissions to all API keys

The demo example has one partner and one authority. In a real system, the manager should load principal details and authorities from trusted data tied to the verified key. **Never** map all valid keys to `ROLE_ADMIN` or trust self-asserted request claims/headers to grant permissions.

## 12. When to use OAuth2, OIDC, or JWT instead of a hand-rolled API key

API keys clearly illustrate connecting a converter and manager; they are not a recommendation to replace established protocols.

| Need | Preferred mechanism | Appropriate testing |
| --- | --- | --- |
| HTTP Basic with username/password | `httpBasic()` and appropriate authentication manager/provider | Send valid/invalid Basic credentials via `WebTestClient` |
| Bearer JWT access token | `oauth2ResourceServer().jwt()` and `ReactiveJwtDecoder` | Real JWS validly/invalidly signed, `exp`/`iss`/`aud`, and scopes |
| OAuth2 Login | `oauth2Login()` with client registrations | Mock login for controllers, integration tests for callback/token exchange |
| OpenID Connect Login | `oauth2Login()` with OIDC provider | `mockOidcLogin()` for mapping; integration tests for ID token validation |
| Standalone internal API key | Custom converter + `ReactiveAuthenticationManager` | Test missing/invalid/valid headers, 401/403/200, and rotation/revocation |
| Multiple mechanisms across HTTP paths | Multiple security chains with clear matchers/ordering | Test each chain and fallback, including mixed-mechanism cases |

Using `mockJwt()` or `mockOidcLogin()` in `WebTestClient` injects a **mocked** principal into the test. It does not prove a JWT's signature was verified by a decoder, an OIDC ID token was validated, or an authorization code was exchanged at a token endpoint. Similarly, `mockUser()` does not prove an API key converter read a header.

For JWT/OIDC, never write a `WebFilter` that merely Base64-decodes the payload and grants roles from `scope` or `role`: unverified payloads can be forged by any client. Use standard authentication mechanisms and add validators or authorization converters as needed.

## 13. Safety and observability checklist

Before concluding custom reactive authentication is ready, check:

1. **Filter scope:** Matcher covers the right paths/methods; no newly added endpoints missed and no unintended impact on public endpoints.
2. **Inputs:** Missing, blank, duplicate, oversized, or malformed credential headers follow an explicit policy.
3. **Authentication:** Only the manager, after checking the key against a trusted source, returns an `Authentication` with `isAuthenticated=true`.
4. **Authorization:** Principal receives only required authorities; test both sufficient permissions and each missing permission.
5. **Context:** Identity stays inside Reactor Context, never leaks across requests, and never relies on Servlet ThreadLocals.
6. **Ordering:** Filter sits at the right `SecurityWebFiltersOrder` and does not execute twice via global registration.
7. **Transport security:** HTTPS when carrying real secrets; never log access tokens or API keys in logs, metric tags, or traces.
8. **Credential storage:** Keys are generated with sufficient strength, stored securely, and support rotation, expiry, and revocation.
9. **Errors:** Bad credentials → `401`; valid key lacking permission → `403`; valid key with permission → `200`.
10. **CSRF/session:** Disable CSRF only when the architecture truly permits it; do not equate a no-op security context repository with all forms of session disappearing.
11. **Negative tests:** Include not only `200` tests, but also missing key, wrong key, missing permissions, and unpublished paths.
12. **Out-of-process integration:** When verifying real HTTP servers, proxies, TLS, or secret stores, add environment-appropriate integration tests.

## 14. Practice exercises

### Exercise 1: Distinguish authentication failure from insufficient permissions

Keep the configuration from Section 7. Write three `WebTestClient` tests for `GET /api/secure/report`: missing key, wrong key, and valid key. Assert `401`, `401`, and `200`. Then call `GET /api/secure/admin` with the valid key and prove `403` occurs **after** the key is accepted.

### Exercise 2: Catch a converter that trusts credentials too early

Replace `UsernamePasswordAuthenticationToken.unauthenticated(...)` with an already-authenticated token directly inside the converter on a separate practice branch. Write a unit test asserting the converter must return `isAuthenticated=false`. Explain the risk if a converter assigns authorities from a client-controlled header.

### Exercise 3: Authenticating from a Reactive repository

Replace the `DEMO_KEY` constant with `ReactiveApiKeyRepository.findByKeyId(...)` and a trusted secret/hash verifier. Write tests for non-existent, revoked, expired, and valid keys with `REPORT_READ`; ensure no `block()` or manual `subscribe()` is used.

### Exercise 4: Multiple authentication mechanisms

An application has `/api/partner/**` using API keys and `/web/**` using form login. Design `SecurityWebFilterChain` beans with explicit matchers, ordering, and fallback. Explain which chain enables CSRF, which is stateless, and how to prevent API keys from accessing admin pages.

### Exercise 5: Contrasting with mocked principals

Write a `mockUser("admin").roles("ADMIN")` test for `/api/secure/admin`. The test may pass `200` even without sending an API key. Explain why this is only suitable for **authorization tests**, and use real header tests to verify custom authentication.

### Exercise 6: Comparing mock WebFlux with a real HTTP server

Run the same valid/invalid key cases using `bindToApplicationContext(...).apply(springSecurity())` and `bindToServer()` with `RANDOM_PORT`. Identify what each approach verifies, and what neither proves about key databases or production infrastructure.

## 15. Summary

**`WebFilter` is a general Reactive interception point; `AuthenticationWebFilter` is Spring Security's dedicated authentication pipeline component.** A custom mechanism should cleanly separate credential extraction (`ServerAuthenticationConverter`), credential verification (`ReactiveAuthenticationManager`), security context management, error handling, and authorization.

In testing, `mockUser()`, `mockJwt()`, and mocked OAuth2/OIDC principals are great for evaluating policies yet **do not replace** requests carrying real credentials. To prove an API key mechanism works, test missing keys, invalid keys, valid keys, and valid keys lacking permissions through the real filter chain using `WebTestClient`. Combining these catches both identity-construction bugs and authorization bugs.

## 16. References

- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `ServerHttpSecurity` and `SecurityWebFilterChain` configuration.
- [Spring Security — AuthenticationWebFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/AuthenticationWebFilter.html): matchers, converters, managers, and handlers.
- [Spring Security — ServerAuthenticationConverter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/ServerAuthenticationConverter.html): turning `ServerWebExchange` into an authentication candidate.
- [Spring Security — ReactiveAuthenticationManager API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/ReactiveAuthenticationManager.html): verifying authentication in Reactive.
- [Spring Security — Reactive Authentication Architecture](https://docs.spring.io/spring-security/reference/reactive/authentication/architecture.html): Reactor Context and Reactive security.
- [Spring Security — Reactive Test Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
- [Spring Security — Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and limits of mocked principals.
- [Spring Framework — Web Filters](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html): `WebFilter`, `WebFilterChain`, and Reactive responses.
