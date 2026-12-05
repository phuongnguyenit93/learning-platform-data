# ReactiveOpaqueTokenIntrospector with Controllable Results or Errors

## 1. Problem Statement: Verifying Opaque Access Tokens Without Depending on the Authorization Server

In a **Spring WebFlux OAuth2 Resource Server** application, a client sends an access token to the API:

```http
GET /api/reports/42 HTTP/1.1
Authorization: Bearer opa-2f5d...random...
```

An **opaque** token is just a string representing access rights; the API itself cannot decode a payload like a JWT to learn the subject, scopes, or expiration. The resource server typically must send the token to the Authorization Server's **introspection endpoint** (following mechanisms such as RFC 7662) and receive information on whether the token is active, who it belongs to, and what permissions it holds.

A test suite needs to verify at least three behaviors:

1. Active token with scope `reports:read` → the API allows reading the report.
2. Active token with only scope `profile` → the caller is authenticated, yet lacks permission to read reports.
3. Inactive, non-existent, or rejected token during introspection → no valid authentication is created.

There is another critical branch: **the introspection service is unresponsive**. That is an infrastructure failure, semantically distinct from a token confirmed invalid. Neither case must grant access; how the error code is returned to the client must be explicitly designed and tested.

This lesson belongs to the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module, where learners verify authentication, authorization, and real HTTP protection via `spring-security-test`. The focus is `ReactiveOpaqueTokenIntrospector`, `Mono`, `WebTestClient`, 401/403/200 statuses, and creating **controllable** results or errors in tests, while contrasting with `MockMvc`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC helpers.

After this lesson, you will be able to:

- Explain the flow of an opaque bearer token in a Reactive Resource Server.
- Create a test `ReactiveOpaqueTokenIntrospector` returning `Mono.just(...)` and `Mono.error(...)` per token without making network calls.
- Distinguish `OAuth2AuthenticatedPrincipal`, `GrantedAuthority`, scope, and access permissions.
- Demonstrate the **anonymous 401**, **inactive 401**, **active missing scope 403**, and **active with scope 200** branches via `WebTestClient`.
- Test introspection endpoint unavailability separately with `StepVerifier`, without misclassifying infrastructure errors as successes.
- Distinguish tests using `mockOpaqueToken()` from tests that actually pass through `ReactiveOpaqueTokenIntrospector`.

## 2. Where Does ReactiveOpaqueTokenIntrospector Sit in the Security Chain?

Spring Security supports `ReactiveOpaqueTokenIntrospector` in WebFlux OAuth2 Resource Server. The core contract is:

```java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
```

- **Input:** access token string extracted from the `Authorization: Bearer ...` header.
- **Success result:** a `Mono` emitting an `OAuth2AuthenticatedPrincipal` with attributes (token details) and authorities (granted permissions).
- **Error result:** `Mono.error(...)` signaling the token cannot be accepted or introspection failed.
- **No authentication:** requests without bearer credentials do not need to invoke the introspector; the entry point handles unauthenticated requests.

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer opaque-token"] --> B{"Bearer token present?"}
    B -->|No| U["401 via authentication entry point"]
    B -->|Yes| C["Reactive bearer authentication"]
    C --> D["ReactiveOpaqueTokenIntrospector.introspect(token)"]
    D -->|Token inactive / invalid| E["Mono.error: invalid token"]
    D -->|Introspection service error| F["Mono.error: infrastructure error"]
    D -->|Token active| G["Mono<OAuth2AuthenticatedPrincipal>"]
    E --> U
    F --> X["Authentication fails; HTTP mapping per config"]
    G --> H["Create Authentication with authorities"]
    H --> I{"Has SCOPE_reports:read?"}
    I -->|No| V["403 Forbidden"]
    I -->|Yes| J["Controller: 200 if processing succeeds"]
```

The introspector only reports the token's status. **Authorization** is still decided by Spring Security rules, such as `hasAuthority("SCOPE_reports:read")`. A token with successful introspection does not mean every endpoint grants access.

### 2.1. Distinguishing the Terms

| Term | Role |
|---|---|
| Opaque token | A bearer string whose contents are not decoded by the resource server like a JWT |
| Token introspection | Communicating with the Authorization Server or authoritative service to check a token |
| `ReactiveOpaqueTokenIntrospector` | Reactive interface returning a `Mono` of a principal or an error |
| `OAuth2AuthenticatedPrincipal` | Principal holding `name`, attributes, and authorities of an accepted token |
| `GrantedAuthority` | Permission string evaluated by authorization rules |
| `BearerTokenAuthentication` | Authentication type representing an accepted opaque bearer token |
| `WebTestClient` | Tool for testing HTTP exchanges in WebFlux |
| `mockOpaqueToken()` | Test helper that pre-builds authentication, **bypassing introspector invocation** |

Opaque bearer tokens differ from `OAuth2 Login` in client applications. OAuth2 Login establishes a user session through the authorization-code flow; an opaque Resource Server authenticates **each request carrying a bearer token**. A successfully logged-in OIDC user does not automatically prove the resource server accepts opaque bearer tokens.

### 2.2. Where Do Servlet and Reactive Differ?

| Responsibility | Servlet | Reactive |
|---|---|---|
| HTTP protection | `SecurityFilterChain` / `HttpSecurity` | `SecurityWebFilterChain` / `ServerHttpSecurity` |
| Introspection | Synchronous `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` returning `Mono` |
| HTTP testing | `MockMvc` | `WebTestClient` |
| Authentication context | Servlet `SecurityContextHolder` per filter/thread | Reactive SecurityContext bound to Reactor context |
| Opaque token helper | `opaqueToken()` in MockMvc tests | `mockOpaqueToken()` with WebTestClient mock context |

Do not use the synchronous `OpaqueTokenIntrospector` directly in Reactive tests just because the two interfaces have similar names. If an introspection library requires blocking, integrate it properly with the reactive runtime; never call `block()` inside an event-loop request handler.

## 3. Two Error Types You Must Distinguish

### 3.1. Invalid or Inactive Token

Per the standard introspection response, the Authorization Server can return `active: false` for non-existent, expired, or revoked tokens. A proper introspector must turn unacceptable results into an **authentication failure**, never returning an authenticated principal.

With a stub, this can be expressed directly:

```java
return Mono.error(
    new BadOpaqueTokenException("inactive or unknown token")
);
```

`BadOpaqueTokenException` belongs to Spring Security's introspection error hierarchy. In a standard bearer Resource Server configuration, a rejected token results in **401 Unauthorized**; it should not be turned into 403 because the caller is not authenticated.

### 3.2. Introspection Infrastructure Error

When the introspection service times out, hits a network error, returns malformed responses, or returns server errors, the client has no proof the token is valid. A stub can represent this as:

```java
return Mono.error(
    new OAuth2IntrospectionException(
        "Introspection service is unavailable")
);
```

This is a **controllable error in tests**, which does not mean every application defaults to returning 503. The HTTP response for an infrastructure error depends on the Spring Security version, exception translation, and configured handlers. Some configurations present this as a bearer authentication error; others route it to a server error branch. **Do not hardcode expectations for 503, 500, or 401 without first defining and enforcing the application's error contract.**

What you must verify for sure: **never grant access** just because the token-checking service failed. Strictly avoid fallbacks like "introspection service unreachable, so treat the token as valid."

### 3.3. An Error That Is Not "Inactive Token": Missing Authority

When the introspector returns a valid principal that lacks `SCOPE_reports:read`, authentication succeeds. Only afterward does the authorization rule return **403 Forbidden**. If a test with an active token missing the scope receives 401 instead, check whether the introspector accidentally errored or the token failed to map into authentication.

## 4. Dependencies and SecurityWebFilterChain Configuration

The sample application uses Java 17+, Spring Boot 3, and Spring Security 6. For other versions, choose compatible dependencies and configuration APIs.

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

Example security chain for two endpoints `GET /api/me` and `GET /api/reports/42`:

```java
@Configuration
@EnableWebFluxSecurity
class OpaqueSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(
            ServerHttpSecurity http,
            ReactiveOpaqueTokenIntrospector introspector) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .pathMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque
                    .introspector(introspector)))
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

Key types belong to packages: `org.springframework.security.config.web.server.ServerHttpSecurity`, `org.springframework.security.web.server.SecurityWebFilterChain`, `org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector`, and `org.springframework.http.HttpMethod`.

- `oauth2ResourceServer().opaqueToken(...)` enables opaque bearer token authentication.
- `introspector(introspector)` ensures the filter chain uses the **explicitly passed bean**, which is convenient when tests swap the real service for a stub.
- `hasAuthority("SCOPE_reports:read")` checks authorities attached to the authentication.
- Disabling form login and HTTP Basic in this API example lets anonymous requests use the bearer entry point.
- `csrf(...disable)` is appropriate only in stateless API examples authenticated via bearer headers, not advice to disable CSRF in cookie- or browser-session applications.

No network connection to an Authorization Server is needed to test HTTP responses in this example, because the test introspector bean decides results in-process.

## 5. Building a Test Introspector with Precisely Selectable Results and Errors

Suppose four test token strings carry clear meanings:

| Token Sent over HTTP | Meaning in Fixture | Test Outcome |
|---|---|---|
| `active-reader` | Alice's active token with report-reading scope | Introspector returns principal with `SCOPE_reports:read` |
| `active-profile` | Bob's active token with only profile scope | Introspector returns principal with `SCOPE_profile` |
| `inactive` | Token no longer accepted | Introspector emits `BadOpaqueTokenException` |
| `service-down` | Simulated unavailable introspection service | Introspector emits `OAuth2IntrospectionException` |

These are **predictable test values**; production tokens should never embed plain permission names instead of random opaque strings.

### 5.1. Factory Building a Principal with Attributes and Authorities

```java
static OAuth2AuthenticatedPrincipal principal(
        String subject, String scope) {

    Collection<GrantedAuthority> authorities = List.of(
        new SimpleGrantedAuthority("SCOPE_" + scope)
    );

    Map<String, Object> attributes = Map.of(
        "sub", subject,
        "active", true,
        "scope", scope,
        "client_id", "test-client"
    );

    return new DefaultOAuth2AuthenticatedPrincipal(
        subject,
        attributes,
        authorities
    );
}
```

Key imports:

```java
import java.util.Collection;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
```

`DefaultOAuth2AuthenticatedPrincipal` lets you choose `name`, attributes, and authorities transparently. With `principal("alice", "reports:read")`, the token is simulated with attribute `scope=reports:read` and authority `SCOPE_reports:read`. With `principal("bob", "profile")`, authentication holds only `SCOPE_profile`.

**Distinguish claims from permissions:** simply returning a `scope` attribute does not prove the application's converter builds the right authorities. In this fixture we **construct authorities manually** to focus on testing authorization rules. To test scope mapping of the real introspector, write dedicated tests for the converter or the network introspection path matching real configuration.

### 5.2. Introspector Bean Dispatching on the Token String

```java
@TestConfiguration
class ControlledIntrospectionConfig {

    @Bean
    @Primary
    ReactiveOpaqueTokenIntrospector introspector() {
        return token -> switch (token) {
            case "active-reader" ->
                Mono.just(principal("alice", "reports:read"));

            case "active-profile" ->
                Mono.just(principal("bob", "profile"));

            case "inactive" ->
                Mono.error(new BadOpaqueTokenException(
                    "Token is inactive"));

            case "service-down" ->
                Mono.error(new OAuth2IntrospectionException(
                    "Introspection service unavailable"));

            default ->
                Mono.error(new BadOpaqueTokenException(
                    "Unknown token"));
        };
    }

    // Place the principal(...) method from section 5.1
    // inside this class or a shared fixture class.
}
```

Relevant imports:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;
```

This is a **test bean** and must not be automatically included in production profiles. `@Primary` selects it when multiple candidates exist, though if a real filter chain constructs an introspector internally inside a builder, verify which bean the test actually uses. In the configuration from section 4, the introspector is passed directly into `opaque.introspector(...)`, making the wiring explicit.

Note on the `Mono` API: return `Mono.just(principal)` when accepting a token; return `Mono.error(exception)` when rejecting. **Never call `subscribe()` or `block()` inside `introspect`** to extract a value before returning; doing so can break the non-blocking model and error propagation through the pipeline.

### 5.3. What This Stub Intentionally Does Not Test

This fixture makes no network requests. It does not by itself prove:

- That the introspection endpoint URL, HTTP Basic client credentials, or real client authentication are configured correctly.
- That the provider's `active` introspection response is parsed/converted accurately.
- That server-revoked tokens, `exp` expiration, or introspection caching work properly.
- That timeouts, retries, circuit breakers, and response mapping of the real HTTP client work properly.
- That the provider rejects tokens outside the permitted audience/resource.

Those aspects require an integration test with a mock HTTP server or a dedicated test environment for the Authorization Server.

## 6. HTTP Testing with WebTestClient: 401, 403, and 200

When `WebTestClient` is connected to the WebFlux application via a mock application context, requests with a Bearer header pass through the **real opaque authentication filter**, then invoke the test introspector bean. This is crucial: **the tests do not use `mutateWith(mockOpaqueToken())` here**.

A minimal controller:

```java
@RestController
class DemoResourceController {

    @GetMapping("/api/me")
    Mono<String> me(
            @AuthenticationPrincipal
            OAuth2AuthenticatedPrincipal principal) {
        return Mono.just(principal.getName());
    }

    @GetMapping("/api/reports/42")
    Mono<String> report() {
        return Mono.just("report-42");
    }
}
```

With the security chain and `ControlledIntrospectionConfig` loaded into the Spring test context, write:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
@Import(ControlledIntrospectionConfig.class)
class OpaqueTokenHttpTest {

    @Autowired
    WebTestClient client;

    @Test
    void noBearerTokenIsUnauthorized() {
        client.get()
            .uri("/api/reports/42")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void inactiveTokenIsUnauthorized() {
        client.get()
            .uri("/api/reports/42")
            .headers(h -> h.setBearerAuth("inactive"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void unknownTokenIsUnauthorized() {
        client.get()
            .uri("/api/reports/42")
            .headers(h -> h.setBearerAuth("not-in-fixture"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void validTokenWithWrongScopeIsForbidden() {
        client.get()
            .uri("/api/reports/42")
            .headers(h -> h.setBearerAuth("active-profile"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void validTokenWithRequiredScopeIsAllowed() {
        client.get()
            .uri("/api/reports/42")
            .headers(h -> h.setBearerAuth("active-reader"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("report-42");
    }

    @Test
    void introspectedPrincipalNameIsAvailable() {
        client.get()
            .uri("/api/me")
            .headers(h -> h.setBearerAuth("active-reader"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("alice");
    }
}
```

Key imports: `@SpringBootTest`, `@AutoConfigureWebTestClient`, `@Import`, `@Autowired`, `@Test`, and `WebTestClient`. A WebFlux test application must actually load `OpaqueSecurityConfig` and `DemoResourceController`; you can define them in test configuration or import them explicitly. If the project also includes Spring MVC, confirm the test context runs in **Reactive application type**.

### 6.1. What Each Assertion Actually Proves

| Scenario | Introspector Called? | Authentication | Authorization | Outcome |
|---|---|---|---|---|
| No Bearer token sent | No | None | Not evaluated as authenticated user | 401 |
| `inactive` token | Yes | Fails with BadOpaqueTokenException | Not reached | 401 |
| `active-profile` token | Yes | Succeeds as Bob | Missing `SCOPE_reports:read` | 403 |
| `active-reader` token | Yes | Succeeds as Alice | Has required authority | 200 |
| `active-reader` token on `/api/me` | Yes | Succeeds as Alice | Only requires authenticated | 200, returns Alice |

These expectations apply to the **default Bearer Resource Server configuration with no custom handlers** and the sample endpoints. If there is a custom authentication entry point or error handler, compare against the application's HTTP contract.

When permissions are lacking after successful introspection, expect **403**, not 401. If a missing-scope test returns 200, check whether the rule uses `authenticated()` instead of `hasAuthority(...)` or the stub accidentally returns extra authorities.

### 6.2. Checking WWW-Authenticate When Needed

A bearer-protocol Resource Server typically returns a `WWW-Authenticate` header when rejecting a token. We can add:

```java
client.get()
    .uri("/api/reports/42")
    .headers(h -> h.setBearerAuth("inactive"))
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader()
    .valueMatches("WWW-Authenticate", "Bearer.*");
```

Avoid asserting exact `error_description` wording unless the application defines an explicit contract: text may change across Spring Security versions, and exposing introspection details in responses is unnecessary. For servers with customized headers, choose assertions matching project policy.

## 7. Testing Infrastructure Errors with StepVerifier to Pinpoint Root Causes

A rejected token and an unavailable introspection server are two distinct scenarios in the fixture. Instead of guessing an HTTP status for `service-down`, test the `ReactiveOpaqueTokenIntrospector` contract directly:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@Import(ControlledIntrospectionConfig.class)
class IntrospectorSignalTest {

    @Autowired
    ReactiveOpaqueTokenIntrospector introspector;

    @Test
    void activeTokenEmitsPrincipalThenCompletes() {
        StepVerifier.create(introspector.introspect("active-reader"))
            .assertNext(principal -> {
                assertThat(principal.getName()).isEqualTo("alice");
                assertThat(principal.getAuthorities())
                    .extracting(GrantedAuthority::getAuthority)
                    .contains("SCOPE_reports:read");
            })
            .verifyComplete();
    }

    @Test
    void inactiveTokenEmitsInvalidTokenError() {
        StepVerifier.create(introspector.introspect("inactive"))
            .expectError(BadOpaqueTokenException.class)
            .verify();
    }

    @Test
    void providerOutageEmitsInfrastructureError() {
        StepVerifier.create(introspector.introspect("service-down"))
            .expectError(OAuth2IntrospectionException.class)
            .verify();
    }
}
```

Imports: `reactor.test.StepVerifier`, `org.assertj.core.api.Assertions.assertThat`, and the corresponding `GrantedAuthority`/exception types. If multiple `ApplicationContext` instances exist, ensure the test loads the right introspector bean.

**Limitation of the test above:** it checks the `onNext/onComplete/onError` signals from the stub, not the HTTP mechanism translating an **infrastructure error** into a specific status. If the product requires "introspection service down → 503 Service Unavailable," design an explicit observable error-handling path (such as deliberate authentication error mapping/handler), then write a `WebTestClient` test confirming **503 and no controller invocation**. Never assume Spring Security automatically returns 503 for every `OAuth2IntrospectionException`.

### 7.1. Why Not Use onErrorResume to Let Requests Through?

A dangerous implementation:

```java
// Do not use: introspection failure grants access to the request.
return remoteIntrospector.introspect(token)
    .onErrorResume(error ->
        Mono.just(principal("anonymous", "reports:read"))
    );
```

This snippet illustrates the **fail-open anti-pattern**: losing the ability to verify tokens yet still creating a privileged principal. Safe behavior is **fail closed**: if verification fails, never create a valid authentication. You can apply timeouts, controlled retry policies, circuit breakers, and observability; none of those measures may turn errors into access permissions.

### 7.2. Timeouts and Network Failures Must Be Tested Separately

When using a real HTTP introspector, separate the cases:

| Situation | What to Verify |
|---|---|
| Response 200, `active: true`, valid scope | Principal created, authorities mapped properly |
| Response 200, `active: false` | Token rejected; no authentication |
| HTTP 401/403 from introspection endpoint | Diagnose client credentials/config error; do not treat token as verified |
| HTTP 5xx or connection drop | Deny access; retry/timeout per policy |
| Response missing required field or wrong type | Do not grant access from invalid data |
| Introspection endpoint very slow | Request is time-bounded, never hangs indefinitely |
| Valid token but insufficient scope | Authentication succeeds; authorization denies |

Do not blame every HTTP 401 from the introspection endpoint on "wrong user access token": the client credentials used to call the introspection endpoint may themselves be invalid. Infrastructure tests and logs/metrics must distinguish the cause, while resource access outcomes remain safe.

## 8. Stubbing with Mockito: Exact Parameter and Return-Branch Verification

Another option is mocking the interface with Mockito. When you only need to test a class consuming the introspector, you can stub the method without defining a fixed bean:

```java
@Test
void stubIntrospectionResultsAndErrors() {
    ReactiveOpaqueTokenIntrospector introspector =
        Mockito.mock(ReactiveOpaqueTokenIntrospector.class);

    OAuth2AuthenticatedPrincipal alice =
        principal("alice", "reports:read");

    Mockito.when(introspector.introspect("active-reader"))
        .thenReturn(Mono.just(alice));

    Mockito.when(introspector.introspect("inactive"))
        .thenReturn(Mono.error(
            new BadOpaqueTokenException("inactive")));

    Mockito.when(introspector.introspect("service-down"))
        .thenReturn(Mono.error(
            new OAuth2IntrospectionException("unavailable")));

    StepVerifier.create(introspector.introspect("active-reader"))
        .expectNext(alice)
        .verifyComplete();

    StepVerifier.create(introspector.introspect("inactive"))
        .expectError(BadOpaqueTokenException.class)
        .verify();

    StepVerifier.create(introspector.introspect("service-down"))
        .expectError(OAuth2IntrospectionException.class)
        .verify();

    Mockito.verify(introspector)
        .introspect("active-reader");
}
```

This snippet assumes the `principal(...)` method from section 5.1 lives in the test class or a fixture helper. `Mockito` comes from `org.mockito.Mockito`, typically included in `spring-boot-starter-test`.

If an HTTP test needs Mockito, **the mock must be the introspector bean actually referenced by `SecurityWebFilterChain`**. You can replace the bean using your Spring Test/Spring Boot version's bean-override mechanism (such as `@MockitoBean` on newer stacks) and stub it in `@BeforeEach`. Bean-override APIs vary across versions; in this lesson, `@TestConfiguration` with a pre-defined bean is easier to read and less tied to annotation versions.

**Do not conclude "HTTP introspection is tested" just because Mockito returns the right Mono.** HTTP interaction tests must also send a Bearer header through `WebTestClient` and observe the filter chain.

## 9. mockOpaqueToken() Is Useful, Yet Skips the Introspector

`spring-security-test` also provides `SecurityMockServerConfigurers.mockOpaqueToken()` when testing WebFlux bound to a mock application context. This helper builds an opaque-token authentication directly in the test exchange:

```java
client
    .mutateWith(mockOpaqueToken()
        .attributes(attributes -> {
            attributes.put("sub", "alice");
            attributes.put("scope", "reports:read");
        })
        .authorities(
            new SimpleGrantedAuthority("SCOPE_reports:read")))
    .get()
    .uri("/api/reports/42")
    .exchange()
    .expectStatus().isOk();
```

This snippet is convenient for testing **authorization when a principal already exists**, fast and free of network introspection configuration. However, **`ReactiveOpaqueTokenIntrospector.introspect(...)` is not what is being tested here**: the test does not extract a bearer token from the header to send to the introspector.

Comparison:

| Approach | Runs Bearer Filter/Introspector? | When to Use? |
|---|---|---|
| `mutateWith(mockOpaqueToken())` | Does not test introspector | Testing controller/authorization with pre-built opaque authentication |
| `headers.setBearerAuth("active-reader")` + stub bean | **Yes**, calls stub introspector | Testing HTTP path and allow/deny based on controllable introspector results |
| `headers.setBearerAuth(token)` + real HTTP introspector | Yes, plus network introspection | Testing URL, credentials, response parser, timeout, cache, real mapping |
| `mutateWith(mockJwt())` | Does not test opaque introspection | Testing rules once JWT authentication exists |
| `mutateWith(mockUser())` / `@WithMockUser` | No opaque token | Testing role-based authorization with a mock user |
| `mutateWith(mockOAuth2Login()/mockOidcLogin())` | No opaque token | Testing logic after OAuth2/OIDC login |

To verify whether a test ran the introspector, add a spy/counter in the test bean, or test a special `inactive` token returning HTTP 401 as shown earlier. What matters is that assertions go through the **Bearer header and security filter chain**, rather than pre-populating authentication.

## 10. What Changes When Running WebTestClient Against a Real HTTP Port?

Distinguish two client setups:

- **Mock WebFlux exchange:** `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).build()` or the equivalent `WebTestClient` in a Spring Boot test context. `mockOpaqueToken()`/`mockJwt()` helpers can inject security context into the simulated server exchange.
- **Live HTTP server:** `WebTestClient.bindToServer()` or `@SpringBootTest(webEnvironment = RANDOM_PORT)`. The client sends HTTP over the network to the server; mock authentications inside the test JVM **do not travel with the request**.

For a live HTTP server, the proper way to test opaque tokens is sending `Authorization: Bearer ...`. When the test introspector bean is loaded into the server test context, the server can use it to return controllable authentication results. In a live environment with real introspection, configure a mock Authorization Server or a controlled test endpoint.

```java
// Works for both mock-context clients and live HTTP clients,
// provided the server uses an introspector supporting fixture tokens.
client.get()
    .uri("/api/reports/42")
    .headers(headers -> headers.setBearerAuth("active-reader"))
    .exchange()
    .expectStatus().isOk();
```

Do not use `mutateWith(mockOpaqueToken())` to claim you tested the network path at `RANDOM_PORT`. Client-side mock mutations are not bearer credentials sent automatically over TCP.

## 11. Common Issues and Diagnostics

| Symptom | Possible Cause | How to Verify/Fix |
|---|---|---|
| Active token still returns 401 | Stub not wired, wrong token extraction, principal creation error | Check bean referenced by filter chain and Bearer header |
| Token has scope yet HTTP returns 403 | Principal lacks `SCOPE_reports:read` in authorities | Check authority mapping, not just attributes |
| Inactive token returns 200 | Test uses `mockOpaqueToken()` or stub accidentally returns principal | Send Bearer header; return `BadOpaqueTokenException` for inactive |
| Introspection service fails yet request returns 200 | Fallback granting permissions on error | Remove fail-open, propagate error in reactive chain |
| Anonymous returns 302 instead of 401 | Form/OAuth2 login entry point is enabled | Test per real chain or use bearer-only chain for API |
| HTTP 503 expected but returns 401/500 | Infrastructure error mapping policy not configured | Define dedicated error mapping/handler and re-test |
| Request hangs in test | Introspector returns `Mono.never()` or lacks timeout | Bound execution time and test timeouts |
| `@WithMockUser` test passes yet real token fails | Mock bypasses introspector | Add bearer header tests and fixture introspector |
| Reactor context lost in custom code | Blocking/thread-local usage or improper async handling | Preserve reactive pipeline and Spring Security context |
| Multiple tests depend on run order | Shared Mockito stub not reset, mutable state in test bean | Use stateless fixtures or reset mocks per case |
| 401 confused with 403 | Authentication vs. authorization not distinguished | Inspect introspection signal, authorities, and rules |

In particular, never log raw opaque access tokens, `Authorization` headers, client secrets, or sensitive principal details in production. When monitoring is needed, log standardized error codes, latency, and safe metadata; correlation IDs containing no bearer credentials can be used.

## 12. Hands-On Matrix: Simulating Introspection Outcomes

Build an API with `GET /api/reports/42` requiring `SCOPE_reports:read` and `GET /api/me` requiring authentication only. Use the `ReactiveOpaqueTokenIntrospector` bean from section 5, then complete:

1. **Anonymous:** GET `/api/reports/42` without a bearer token → 401.
2. **Inactive token:** Bearer header `inactive` → `BadOpaqueTokenException` → 401.
3. **Token unknown to fixture:** Bearer header `random` → invalid token error → 401.
4. **Sufficient permission:** Bearer header `active-reader` → 200, body `report-42`.
5. **Insufficient permission:** Bearer header `active-profile` → 403.
6. **Correct principal:** Bearer header `active-reader` to `/api/me` → 200, body `alice`.
7. **Introspection service failure:** call `introspect("service-down")` directly → `StepVerifier` observes `OAuth2IntrospectionException`; no principal emitted.
8. **Multiple clients/tokens:** test concurrent requests with different tokens, keeping the fixture stateless so identities never mix.
9. **Mock control case:** use `mockOpaqueToken()` with read scope → 200; explain why this test does not check the introspector.
10. **Real HTTP introspection:** spin up a fake Authorization Server returning `active=true/false`, HTTP errors, and timeouts; verify each response is mapped accurately while checking scope-based permissions.

**Completion Criteria:** The test suite must verify **success Mono with specific principal and authorities**, **invalid-token error Mono**, **infrastructure error Mono**, and the HTTP **401/403/200** responses of the WebFlux filter chain using bearer headers. You should be able to show that `ReactiveOpaqueTokenIntrospector` governs **authentication**, `SecurityWebFilterChain` governs **authorization**, and `mockOpaqueToken()` serves only post-authentication logic tests. An unavailable introspection service must always result in **denying access**, regardless of the application's chosen HTTP error policy.
