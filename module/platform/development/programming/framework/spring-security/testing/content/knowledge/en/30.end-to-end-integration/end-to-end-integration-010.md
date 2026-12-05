# Distinguishing Application Bugs from Out-of-Scope Infrastructure Failures

## 1. The Problem: A Test Failed, Which Component Is Actually Broken?

In a Spring Security system, a request to `GET /api/reports/42` may traverse many components: security filters, controllers, services, a database, another HTTP service, and sometimes an identity provider. When a test yields `401`, `403`, `500`, or a timeout, we cannot immediately conclude the application source code has a bug.

Several situations are easily confused:

- The caller is logged in but lacks `SCOPE_reports:read`, so the application returns **403** per policy.
- The caller has authority, yet controller code dereferences a `null` object, causing an **application bug**.
- The API has permission to proceed, yet an external reporting service is unavailable; that is a **dependency failure**, and whether the application handles the failure per contract is a separate question.
- A `MockMvc` test with `jwt()` returns 200, while real HTTP access gets 401 due to `JwtDecoder` or JWKS endpoint configuration; that is a **test-scope gap**, not proof that MockMvc is "wrong."
- The test runner fails to start a database container or resolve test-environment DNS; you cannot mark the business feature FAIL because of that, nor can you record PASS.

This topic belongs to the **End-to-End Integration** chapter of the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet/Reactive stacks, from `MockMvc` and `WebTestClient` to `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and permitted/rejected cases.

The goal here is **diagnosing the right failure layer**, **defining the boundary each test suite genuinely covers**, and **never using external incidents to hide application bugs**.

After this lesson, you will be able to:

1. Classify business rejections, authorization rejections, implementation bugs, integration bugs, and environment/infrastructure failures.
2. Explain why HTTP status alone is **insufficient** to determine root cause.
3. Build `MockMvc`/`WebTestClient` tests with dependency stubs to inject controlled faults.
4. Write response contracts for when an upstream times out, is unavailable, or returns malformed data.
5. Distinguish HTTP tests over mock exchanges from `RANDOM_PORT` tests and tests calling live infrastructure.
6. Present the evidence required before labeling a run **PASS**, **FAIL**, or **BLOCKED/INCONCLUSIVE**.
7. Uphold **fail-closed** principles when authorization or token-verification services encounter errors.
8. Build a fault-injection matrix, verify side effects, and follow a repeatable triage workflow.

## 2. Identify System Boundaries Before Reading the Stack Trace

Suppose the reporting API uses Bearer JWTs and calls an internal report service:

```mermaid
flowchart LR
    A["HTTP client"] --> B["SecurityFilterChain / SecurityWebFilterChain"]
    B --> C["Controller"]
    C --> D["Application service"]
    D --> E["ReportGateway HTTP client"]
    E --> F["External report service"]
    B -. "may need JWKS / introspection" .-> G["Authorization Server"]
    D -. "may read/write" .-> H["Database / queue"]
    T["MockMvc / WebTestClient test"] --> B
    S["Stub/Mock gateway"] -. "substituted per test" .-> E
```

The **System under test (SUT)** is the portion we actively intend to verify. The SUT definition must appear in the test objective:

- If the SUT is **controller + security chain**, the report service can be replaced with a stub.
- If the SUT is the **HTTP client gateway**, test real requests against a fake HTTP server and inspect response/error mapping.
- If the SUT is the **entire HTTP application**, start the server, send protocol-compliant credentials, and verify dependencies configured for the test environment.
- If the goal is **cross-service E2E with real services**, declare the identity provider, database, report service, DNS/TLS, and any uncontrolled factors.

Do not use the single phrase "integration test" to blur these distinctions. `MockMvc` running the Servlet filter chain inside a test context is a useful integration test, yet it **does not prove** HTTP ports, reverse proxies, DNS, TLS, or the production Authorization Server work.

### 2.1. Classifying failure sources

| Category | Examples | Signals and accountability |
|---|---|---|
| Valid business rejection | 404 because record does not belong to tenant; 409 on data conflict | Clear contract, input data violates preconditions |
| Valid security rejection | 401 anonymous; 403 authenticated lacking authority | Security chain/policies behave as expected |
| Application logic bug | NullPointerException, query missing tenant filter, wrong mapping, returning 200 without authority | Bug inside SUT; fix code or test |
| Adapter/integration bug | Mis-parsing upstream response; wrong endpoint path; missing timeout | Typically still the integrating application's responsibility |
| Dependency incident | Connection refused, timeout, upstream 503, database unavailable | Infrastructure outside SUT failed; app must still handle safely |
| Test environment failure | Container engine down, internal DNS broken, port collision, missing test secret | Blocks testing; never assume it is a business bug |
| Test suite/fixture bug | Mock not injected, mock JWT missing claim, DB seed wiped by another test | Fix setup or test; do not blame the feature |
| Cross-system contract bug | Upstream changed JSON schema, JWKS rotated outside policy, non-standard response | Determine which side broke the contract, not just which host threw |

An incident can belong to **multiple categories at once**. For example, report-service downtime is a dependency incident, yet the application omitting timeouts and hanging requests indefinitely is **a bug in how the application handles incidents**. There is no rule saying "infrastructure failed, so the application is automatically blameless."

### 2.2. Three conclusions to keep distinct

- **PASS:** aligned with target, valid preconditions, assertions prove behavior, and the test actually executed.
- **FAIL:** valid preconditions and the test proves the system under test violated its contract.
- **BLOCKED / INCONCLUSIVE:** insufficient preconditions or evidence to verify the contract; e.g., fake service failed to start, or out-of-scope network unreachable.

Never turn a `FAIL` test into `PASS` via `catch(Exception ignored)`, `@Disabled`, or deleting assertions. Likewise, if a test is blocked by infrastructure, never conclude an authorization bug was fixed.

## 3. HTTP Status Is a Symptom, Not a Root-Cause Diagnosis

| Status/symptom | In a security API, may indicate | What **cannot** be inferred from status alone |
|---|---|---|
| `200` | Request processed successfully | Data matches owner/tenant; zero leaks; token cryptographically verified |
| `302` | Form/OAuth2 login redirect or app redirect | User logged in successfully |
| `400` | Invalid request/validation | Definitely no server-side bug |
| `401` | Unauthenticated, bearer token rejected | User does not exist; JWKS/IdP is completely healthy |
| `403` | Authenticated but missing authority; possible CSRF error | Every 403 is caused by roles/scopes |
| `404` | Not found or concealed object | Record does not physically exist |
| `409` | Data/state conflict | Database is down |
| `500` | Unmapped processing error | Definitely a Java bug unrelated to dependencies |
| `502` | Gateway received invalid upstream response per contract | Default status for every WebClient exception |
| `503` | Service temporarily unavailable per policy | Sole proof that the network is down |
| `504` | Gateway timed out waiting for upstream | Every timeout in the app automatically returns 504 |
| Client-side timeout | Did not receive response in time | Whether request had side effects or deadlocked |

`502`, `503`, and `504` are helpful statuses **when the application or gateway explicitly defines error mappings**. Spring Security and Spring MVC/WebFlux do not guarantee that every infrastructure exception automatically becomes a specific status code. Without an error handler, `MockMvc` may even rethrow exceptions directly to the test instead of producing a `500` response.

### 3.1. Do not equate authentication failure with Identity Provider outage

Example in an OAuth2 Resource Server:

- JWT with invalid signature, expired timestamp, or wrong issuer → token must be rejected; typically **401**.
- Verified JWT lacking `SCOPE_reports:read` → typically **403**.
- JWKS endpoint temporarily failing and decoder lacks the needed key → cannot treat the token as valid. Exact HTTP result depends on decoder, cache, handler, and configuration.
- With opaque tokens, introspection returning `active: false` differs from an introspection service timeout.
- With browser OAuth2 Login, callback/token-exchange failures may route through `AuthenticationFailureHandler` and redirect to an error page, **not necessarily returning 401**.

An Authorization Server outage must never trigger fallbacks like "skip signature verification" or "grant access from unverified tokens." Nor does IdP unavailability mean every JWT request verifiable with cached keys must fail.

## 4. Organizing Test Layers to Avoid Over-Claiming Scope

| Layer | Tooling | What it can prove | What it does not prove |
|---|---|---|---|
| Service unit | JUnit, Mockito | Business rules, error mapping, avoiding bad dependency calls | Servlet/Reactive security filters, real HTTP |
| MockMvc + security chain | `@SpringBootTest`/`@WebMvcTest`, `MockMvc` | Servlet security and controller outcomes in mock requests | TCP/TLS/proxy, token decoder when using `jwt()` mock, upstream when stubbed |
| WebTestClient mock-context | `bindToApplicationContext(...).apply(springSecurity())` | Reactive filters, controllers, `Mono` errors, method security | Live HTTP server, DNS/TLS, JWT decoder when using `mockJwt()` |
| Live HTTP with fake dependencies | `RANDOM_PORT` + HTTP fakes/test DB | Server binding, serialization, HTTP exchanges, gateway/client mapping | Real quality of production dependencies |
| Contract test with real stubs | WireMock/MockWebServer/test DB | HTTP request/response contract, statuses, timeouts, parsers | Compatibility with production versions if contract drifted |
| Cross-service E2E | Deployment test environment and defined dependencies | Multi-component behavior when environment conditions hold | Stability outside test run; all possible failure modes |

### 4.1. Which steps does "Spring Security test" intentionally skip?

`with(jwt())` (Servlet) and `mutateWith(mockJwt())` (Reactive) pre-construct a `JwtAuthenticationToken`. They **do not invoke a decoder and do not prove** signatures, `iss`, `aud`, `exp`, JWKS discovery, or HTTP bearer parsing.

`with(oauth2Login())`, `with(oidcLogin())`, `mockOAuth2Login()`, and `mockOidcLogin()` likewise create a logged-in authentication; they bypass authorization redirects, `state`, token endpoints, and real ID Token validation.

`@WithMockUser` tests behavior with a mocked user/authorities; it does not prove the application verified passwords or that real principals carry required JWT claims.

Hence, a `200` test at the mock layer **is valuable within its scope**, yet is no guarantee that E2E against live infrastructure will always return `200`.

## 5. Designing an Error Contract for a Sample API

Consider `GET /api/reports/{id}`. Application policy:

1. Must have Bearer JWT authentication and `SCOPE_reports:read` authority.
2. Principal must carry a valid `tenant_id`; never accept an arbitrary tenant from query/headers.
3. Application calls `ReportGateway` with tenant and report ID so the dependency cannot query out-of-scope data.
4. If the report exists and is readable → **200**.
5. If the report does not exist in scope → **404**.
6. If the report service is temporarily unavailable → return **503** per *the application's own contract*, without leaking hostnames, tokens, or stack traces.
7. If an unhandled programming bug occurs → treat as **FAIL** when the contract test expects otherwise; never label it "infrastructure" without evidence.

```mermaid
flowchart TD
    A["GET /api/reports/{id}"] --> B{"Authenticated?"}
    B -->|No| C["401"]
    B -->|Yes| D{"SCOPE_reports:read?"}
    D -->|No| E["403"]
    D -->|Yes| F{"Trusted/valid tenant_id?"}
    F -->|No| E
    F -->|Yes| G["ReportGateway.fetch(tenant,id)"]
    G -->|Report found| H["200 + response"]
    G -->|Report missing| I["404"]
    G -->|Dependency unavailable| J["Policy-defined 503"]
    G -->|Unexpected bug| K["Application bug: never mask"]
```

In this example, `503` is a **testable design decision**, not a claim that every Spring HTTP client returns 503 by default.

## 6. Servlet: Minimal Implementation for Controlled Fault Injection

The examples use Java 17+, Spring Boot 3 (with Spring Security 6 security APIs), and JUnit 5. To use `@MockitoBean` in test examples, a Spring Framework version supporting this annotation (such as Spring Framework 6.2 / matching Spring Boot) is required. On older versions, use a compatible bean-override mechanism rather than swapping APIs mechanically.

### 6.1. Core dependencies

```kotlin
// build.gradle.kts (illustrative)
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    // Only needed if the Servlet adapter below chooses WebClient.
    implementation("org.springframework:spring-webflux")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    // Used when running StepVerifier in the Reactive example.
    testImplementation("io.projectreactor:reactor-test")
}
```

### 6.2. Gateway interface and data types

```java
record ReportView(long id, String title) {}

interface ReportGateway {
    Optional<ReportView> fetch(String tenantId, long reportId);
}

final class UpstreamUnavailableException extends RuntimeException {
    UpstreamUnavailableException(String message) {
        super(message);
    }

    UpstreamUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

`ReportGateway` is the boundary to the external dependency. In controller tests we can replace the gateway with a mock bean; in HTTP client tests we run the **real gateway implementation** against a fake upstream HTTP server.

Never serialize raw exceptions directly into client JSON. Internal messages may include endpoints or stack traces for diagnostics, while public responses must use safe messaging.

### 6.3. Controller and application error mapping

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportGateway gateway;

    ReportController(ReportGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/{id}")
    ResponseEntity<ReportView> get(
            @PathVariable long id,
            @AuthenticationPrincipal Jwt jwt) {

        Object tenantClaim = jwt.getClaim("tenant_id");
        if (!(tenantClaim instanceof String tenant)
                || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Required tenant claim is missing");
        }

        return gateway.fetch(tenant, id)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

```java
@RestControllerAdvice
class ReportErrorHandler {

    @ExceptionHandler(UpstreamUnavailableException.class)
    ResponseEntity<ProblemDetail> serviceUnavailable(
            UpstreamUnavailableException exception) {

        ProblemDetail body = ProblemDetail.forStatus(
            HttpStatus.SERVICE_UNAVAILABLE);
        body.setTitle("Dependency unavailable");
        body.setDetail(
            "Report data is temporarily unavailable");

        return ResponseEntity.status(
            HttpStatus.SERVICE_UNAVAILABLE).body(body);
    }
}
```

This handling preserves **deliberate distinctions**:

- `Optional.empty()` means no report exists in scope → 404.
- `UpstreamUnavailableException` means external report service failure → 503.
- `AccessDeniedException` for invalid tenant claims → 403 via security exception handling.
- Other programming exceptions **are not turned into 503 by a catch-all**.

In production, add logging/observability at the appropriate layer; logs carry correlation IDs and technical root causes, while never returning tokens, client secrets, or internal endpoints in public responses.

### 6.4. SecurityFilterChain for the Bearer API

```java
@Configuration
@EnableWebSecurity
class ReportSecurity {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

Because this API only accepts bearer headers, the example sets stateless sessions and disables CSRF; never apply this configuration verbatim to browser apps using sessions/cookies. If the test context requires a `JwtDecoder` bean to initialize the Resource Server, supply a test-only bean; `with(jwt())` requests still bypass the decoder.

## 7. MockMvc: Isolating Root Causes and Enforcing Authority Before Calling the Gateway

### 7.1. Mock-environment-only JWT decoder test bean

```java
@TestConfiguration
class TestJwtDecoderConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            throw new BadJwtException(
                "Real JWT validation has a separate test");
        };
    }
}
```

This bean is **never** shipped to production. Its purpose is wiring the Resource Server in the test context without letting arbitrary signed tokens accidentally pass a real path. With the `jwt()` request post-processor, tests supply pre-authenticated contexts directly.

### 7.2. Testing security and gateway failures independently

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestJwtDecoderConfig.class)
class ReportMvcContractTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportGateway gateway;

    private static RequestPostProcessor reader(String tenant) {
        return jwt()
            .jwt(token -> token
                .subject("alice")
                .claim("tenant_id", tenant))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports:read"));
    }

    @Test
    void validUserAndHealthyGatewayReturn200()
            throws Exception {
        given(gateway.fetch("alpha", 42L))
            .willReturn(Optional.of(
                new ReportView(42L, "monthly-report")));

        mvc.perform(get("/api/reports/42")
                .with(reader("alpha")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title")
                .value("monthly-report"));

        then(gateway).should().fetch("alpha", 42L);
    }

    @Test
    void reportNotFoundReturns404()
            throws Exception {
        given(gateway.fetch("alpha", 42L))
            .willReturn(Optional.empty());

        mvc.perform(get("/api/reports/42")
                .with(reader("alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void upstreamFailureUsesExplicit503Contract()
            throws Exception {
        given(gateway.fetch("alpha", 42L))
            .willThrow(new UpstreamUnavailableException(
                "Connection refused: internal-report-host"));

        mvc.perform(get("/api/reports/42")
                .with(reader("alpha")))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.title")
                .value("Dependency unavailable"))
            .andExpect(jsonPath("$.detail")
                .value("Report data is temporarily unavailable"));
    }

    @Test
    void missingScopeReturns403WithoutGatewayCall()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token -> token
                        .subject("bob")
                        .claim("tenant_id", "alpha"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_profile"))))
            .andExpect(status().isForbidden());

        then(gateway).shouldHaveNoInteractions();
    }

    @Test
    void anonymousReturns401WithoutGatewayCall()
            throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());

        then(gateway).shouldHaveNoInteractions();
    }

    @Test
    void missingTenantClaimReturns403()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reports:read"))))
            .andExpect(status().isForbidden());

        then(gateway).shouldHaveNoInteractions();
    }
}
```

Key imports: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Import`, `@MockitoBean`, `@Autowired`, `@Test`, `MockMvc`, `RequestPostProcessor`, `SimpleGrantedAuthority`, `Optional`, plus static imports `SecurityMockMvcRequestPostProcessors.jwt`, `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath`, and `BDDMockito.given/then`. `@MockitoBean` resides in `org.springframework.test.context.bean.override.mockito.MockitoBean` in supported Spring Framework releases.

**What do these assertions prove?**

- `401`/`403` and `shouldHaveNoInteractions()` prove unauthorized requests **never invoke the dependency**.
- `200` with data and exact `tenantId` proves the controller forwards the mocked identity context properly.
- `404` proves the application distinguishes "no report in scope" from "upstream failure."
- `503` proves **how the application reacts when the gateway throws a known exception**, **not** that the network actually went down.

Because `@MockitoBean` methods returning `Optional` may return `Optional.empty()` by default, a 404 test might PASS even if you forgot to stub. Always use explicit `given(...)` and verify gateway invocations to avoid false positives.

### 7.3. Never arbitrarily label application bugs as unavailable

A valuable control test forces the gateway to throw `IllegalStateException` and verifies it **is not converted into `503` by the dedicated handler**. With `MockMvc`, exceptions unhandled by Spring MVC are rethrown to the test rather than necessarily producing a `500` response to assert. If the contract requires all unhandled errors to return JSON 500, implement an appropriate global handler and test over real HTTP; never add a catch-all returning 503 for every exception.

A bad rule:

```java
// Do not use: masks application bugs as "infrastructure failures".
try {
    return gateway.fetch(tenant, id);
} catch (Exception anyException) {
    throw new UpstreamUnavailableException("network failed");
}
```

Here, `IllegalArgumentException`, mapping bugs, and other defects all get labeled as network failures. When mapping exceptions, catch **specific client/dependency exceptions** or use error/domain types clearly defined by the adapter.

## 8. Testing the Real HTTP Adapter Against a Simulated Upstream

`ReportMvcContractTest` mocks the entire `ReportGateway`. To prove adapter wiring and mapping, add a separate test class running the **real HTTP client implementation** while substituting the Authorization Server/report service with a controlled fake endpoint.

### 8.1. Illustrative WebClient adapter

```java
final class HttpReportGateway implements ReportGateway {

    private final WebClient client;

    HttpReportGateway(WebClient client) {
        this.client = client;
    }

    @Override
    public Optional<ReportView> fetch(
            String tenantId, long reportId) {

        return client.get()
            .uri(uriBuilder -> uriBuilder
                .path("/reports/{id}")
                .queryParam("tenant", tenantId)
                .build(reportId))
            .retrieve()
            .onStatus(
                status -> status.value() == 404,
                response -> Mono.just(
                    new ReportMissingFromUpstreamException()))
            .onStatus(
                HttpStatusCode::is5xxServerError,
                response -> Mono.just(
                    new UpstreamUnavailableException(
                        "Upstream returned 5xx")))
            .bodyToMono(ReportView.class)
            .map(Optional::of)
            .onErrorResume(
                ReportMissingFromUpstreamException.class,
                error -> Mono.just(Optional.empty()))
            .onErrorMap(
                WebClientRequestException.class,
                error -> new UpstreamUnavailableException(
                    "Upstream transport unavailable", error))
            // This synchronous adapter is an isolated example only.
            .blockOptional()
            .orElse(Optional.empty());
    }
}
```

This snippet **intentionally uses WebClient in blocking mode inside a synchronous Servlet adapter**; never call `blockOptional()` on the WebFlux event loop. In production, choose a synchronous HTTP client for Servlet adapters or isolate blocking onto a dedicated executor with explicit timeouts; if using WebClient, configure timeouts and retries per project policy.

`ReportMissingFromUpstreamException` is an illustrative internal exception defined simply as a `RuntimeException`; the adapter maps upstream 404 to `Optional.empty()` **only if the dependency's contract guarantees 404 means the report does not exist in scope**. Never turn upstream 403 into 404 or vice versa without an agreed contract.

**What to fix for production:** `blockOptional()` has no built-in timeout. The adapter must configure explicit connection/response timeouts or use `blockOptional(Duration)` with a sensible limit at the blocking boundary. Otherwise, a hanging dependency ties up threads indefinitely even while stubbed controller tests always PASS.

### 8.2. Using a fake HTTP endpoint without depending on the real report service

You can use **MockWebServer**, **WireMock**, or an equivalent fake HTTP server. Example with MockWebServer:

```java
MockWebServer fake = new MockWebServer();
fake.start();

try {
    fake.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"error\":\"temporarily_unavailable\"}"));

    String fakeBaseUrl = fake.url("/").toString();

    // Testing the gateway's real HTTP implementation:
    ReportGateway gateway = new HttpReportGateway(
        WebClient.builder().baseUrl(fakeBaseUrl).build());

    assertThatThrownBy(() -> gateway.fetch("alpha", 42L))
        .isInstanceOf(UpstreamUnavailableException.class);

    RecordedRequest recorded = fake.takeRequest(
        2, TimeUnit.SECONDS);

    assertThat(recorded).isNotNull();
    assertThat(recorded.getMethod()).isEqualTo("GET");
    assertThat(recorded.getPath())
        .startsWith("/reports/42?");
} finally {
    fake.shutdown();
}
```

This example requires the `mockwebserver` test-scope dependency compatible with your project, along with `MockWebServer`, `MockResponse`, `RecordedRequest`, `WebClient`, `TimeUnit`, and AssertJ `assertThatThrownBy`. Place it in an appropriate JUnit test. It tests that the **HTTP client adapter** sends the request and maps a 503 response to the exception; to verify the application's API also returns 503, run an HTTP test with this exact adapter injected into the controller. Never call `takeRequest()` before a request is dispatched, as it will time out with zero evidence about the adapter.

In a full-application-context test, inject the base URL via a test property (e.g., `reports.upstream.base-url`) and `@DynamicPropertySource` before Spring constructs the client; never hard-code fake server ports. Ensure tests manage fake server startup and cleanup lifecycles cleanly.

### 8.3. Injecting faults at every boundary

| Fault injection | In the fake HTTP server | Appropriate assertion |
|---|---|---|
| Healthy upstream | 200 + valid JSON | API 200, right body |
| Missing resource | 404 per upstream contract | API 404 per policy |
| Upstream overloaded | 503 + valid body/headers | Adapter throws `UpstreamUnavailableException`; API 503 per handler |
| Connection refused | Fake port closed or shut down at the right moment | Adapter catches transport exception, never returns 200 |
| Hanging response | Response delay exceeding timeout | Bounded completion; never hangs request indefinitely |
| Malformed JSON schema | 200 with missing/mistyped payload | Raises contract/serialization error; never returns fake valid data |
| TLS/certificate error | Fake HTTPS with test trust store | Never disable certificate validation in production to make tests pass |
| Upstream auth failure | Fake 401/403 | Distinguish the app's outbound credentials from the end-user's token |

A test with a fake upstream **is an integration test of the adapter**, not proof that the real upstream service honors every contract. If production upstream changes API versions or authentication protocols, update contract tests and release processes on both sides.

## 9. Reactive: WebTestClient with Mono.just, Mono.empty, and Mono.error

In WebFlux, the gateway should return `Mono<ReportView>` rather than blocking the event loop with `block()`.

### 9.1. Reactive gateway, controller, and errors

```java
interface ReactiveReportGateway {
    Mono<ReportView> fetch(String tenantId, long reportId);
}

@RestController
@RequestMapping("/api/reports")
class ReactiveReportController {

    private final ReactiveReportGateway gateway;

    ReactiveReportController(ReactiveReportGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<ReportView>> get(
            @PathVariable long id,
            @AuthenticationPrincipal Jwt jwt) {

        Object tenantClaim = jwt.getClaim("tenant_id");
        if (!(tenantClaim instanceof String tenant)
                || tenant.isBlank()) {
            return Mono.error(new AccessDeniedException(
                "Required tenant claim is missing"));
        }

        return gateway.fetch(tenant, id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(
                ResponseEntity.notFound().build());
    }
}
```

`@RestControllerAdvice` can handle the same `UpstreamUnavailableException` for WebFlux controllers when loaded into the context. A `Mono.error(new UpstreamUnavailableException(...))` properly wired into the reactive chain translates to a `503` response via the handler in section 6.3.

Corresponding Reactive security chain:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveReportSecurity {

    @Bean
    SecurityWebFilterChain filterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(
                    HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .httpBasic(
                ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(
                ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

With `mockJwt()` tests, the app still needs a `ReactiveJwtDecoder` bean or decoder/JWK configuration to build the resource-server chain; place a fake decoder in the test context when JWT authentications are always mocked. Never ship a fake decoder to production.

### 9.2. Injecting distinct signals in tests

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
class ReactiveReportContractTest {

    @Autowired
    WebTestClient client;

    @MockitoBean
    ReactiveReportGateway gateway;

    private WebTestClient asReader(String tenant) {
        return client.mutateWith(mockJwt()
            .jwt(jwt -> jwt
                .subject("alice")
                .claim("tenant_id", tenant))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports:read")));
    }

    @Test
    void healthyDependencyReturns200() {
        given(gateway.fetch("alpha", 42L))
            .willReturn(Mono.just(
                new ReportView(42L, "monthly-report")));

        asReader("alpha")
            .get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.title")
            .isEqualTo("monthly-report");
    }

    @Test
    void missingReportReturns404() {
        given(gateway.fetch("alpha", 42L))
            .willReturn(Mono.empty());

        asReader("alpha")
            .get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isNotFound();
    }

    @Test
    void dependencyErrorUsesAppContract503() {
        given(gateway.fetch("alpha", 42L))
            .willReturn(Mono.error(
                new UpstreamUnavailableException(
                    "controlled failure")));

        asReader("alpha")
            .get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isEqualTo(503)
            .expectBody()
            .jsonPath("$.title")
            .isEqualTo("Dependency unavailable");
    }

    @Test
    void missingScopeReturns403BeforeGateway() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("bob")
                    .claim("tenant_id", "alpha"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_profile")))
            .get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isForbidden();

        then(gateway).shouldHaveNoInteractions();
    }
}
```

To run the Reactive example as a **standalone application**, replace `spring-boot-starter-web` with `spring-boot-starter-webflux`, load `ReactiveReportSecurity`, `ReactiveReportController`, `ReportErrorHandler`, and a test-only `ReactiveJwtDecoder`; ensure the application type is WebFlux if MVC is also on the classpath. The test uses `@MockitoBean` per supported version and `SecurityMockServerConfigurers.mockJwt` (static import).

`Mono.just`, `Mono.empty`, and `Mono.error` simulate **three distinct branches** without network calls. However, they **do not test real timeouts or circuit breakers** because the gateway is mocked.

### 9.3. Do not "swallow" reactive errors

Dangerous example:

```java
// Do not use: upstream failed yet returns default data,
// misleading the caller into thinking the report exists and was verified.
return gateway.fetch(tenant, id)
    .onErrorResume(error ->
        Mono.just(new ReportView(id, "unverified-report")));
```

When a gateway fails, never silently synthesize a report treated as verified. Any fallback must be explicitly designed with policy-safe data and tests proving it; especially never fall back on authentication/authorization decisions.

With `Mono.error(...)`, exceptions must propagate through the reactive chain. Never manually call `subscribe()` inside a controller to execute the gateway off-pipeline and immediately return `200`.

## 10. Timeouts: Testing Causes Separately from HTTP Status Codes

In a Reactive pipeline, you can enforce explicit bounds:

```java
Mono<ReportView> withTimeout =
    gateway.fetch("alpha", 42L)
        .timeout(Duration.ofSeconds(2));
```

If upstream fails to signal in time, Reactor emits `TimeoutException`. **This error does not turn into HTTP 504 by default.** To return 504 or 503, the application must map the exception according to the defined contract.

Example unit test verifying timeout as a **reactive signal**:

```java
@Test
void timeoutIsObservableWithoutRealWaiting() {
    Mono<ReportView> neverCompletes = Mono.never();

    StepVerifier.withVirtualTime(
            () -> neverCompletes.timeout(
                Duration.ofSeconds(2)))
        .thenAwait(Duration.ofSeconds(2))
        .expectError(TimeoutException.class)
        .verify();
}
```

`StepVerifier` requires the `reactor-test` test-scope dependency. To verify **HTTP 503/504**, write a separate WebTestClient test exercising the application's real error mapping.

### 10.1. Retries must be bounded and restricted to the right error types

Do not retry arbitrarily on every exception:

- A `404` report-not-found outcome is not an infrastructure failure; retries are typically unnecessary.
- Authentication/authorization failures **must never** be retried to bypass policy.
- Write requests (`POST`/`PATCH`/`DELETE`) may have already caused side effects before a response timed out; retrying without idempotency risks duplicate records or payments.
- Network retries may suit certain idempotent reads, provided attempt counts, backoff, total timeout, and upstream capacity are bounded.
- Circuit breakers and caches improve resilience, yet never alter the duty not to grant permissions from unverified tokens.

When unexpected infrastructure errors appear in E2E runs, do not simply raise timeouts endlessly to "stabilize tests"; prove the system honors its failure contract with finite wait bounds.

## 11. JWT, OAuth2, OIDC: When Do Failures Stem from Identity Infrastructure?

Login flows and token verification may depend on external endpoints:

| Scenario | Layer to inspect | Can mock tests alone conclude? |
|---|---|---|
| `@WithMockUser` reaches endpoint | Authorization policy with mock principal | Does not prove username/password login |
| `with(jwt())` or `mockJwt()` succeeds | Authority and principal rules inside app | Does not prove issuer, signature, JWKS |
| Real Bearer JWT lacking authority → 403 | Decoder + converter + rule, assuming valid token | Needs real HTTP bearer test |
| JWKS fails to load | Decoder/network/cache, key config | Cannot be inferred from `mockJwt` |
| Opaque introspection returns `active: false` | Token rejected | Distinguish from service unavailability |
| Introspection timeout | Network/AS availability, timeout/retry | Must never grant authentication |
| OAuth2 login redirects with wrong `redirect_uri` | OAuth2 Client configuration | Inspect `Location` of real authorization request |
| OAuth2 code exchange fails | Token endpoint, client credentials, handler | Mock login skips this step |
| OIDC ID Token has invalid `iss`/`aud`/`nonce` | OIDC login validation | `MockOidcLogin` does not test the protocol |

Example: production reports 401 while `mockJwt()` tests return 200. The sensible diagnosis asks **whether the real request carried a valid Bearer token**, whether the decoder could fetch JWKS, and whether issuer/audience/authority converters match. Do not immediately alter `hasAuthority(...)` rules when mocks already proved the rule works with pre-built authentication.

### 11.1. Evidence to preserve when an IdP fails

- Timestamp and correlation/request ID.
- Configured registration ID / issuer **without secrets**.
- Error category: invalid token, JWT decoder error, HTTP client/timeout error, TLS trust, metadata/JWKS unavailable.
- Whether a usable cached signing key existed.
- Whether tests used `jwt()` mocks or real header-borne Bearer tokens.
- Normalized external error codes, never logging raw access tokens, authorization codes, client secrets, or cookies.

An IdP outage is an external dependency incident; however, if the application **accepts unverified tokens** or lets tenant A read tenant B's data while the IdP is down, that remains a critical application bug.

## 12. Databases, Queues, DNS, TLS, and Containers: Out-of-Scope Layers

OAuth2 is not the only dependency on infrastructure. An integration test can fail because:

- Database unavailable, missing migrations, or exhausted connection pool.
- Kafka/RabbitMQ broker failed to start, missing topic/queue, or wrong ACLs.
- Redis cache unreachable.
- DNS misresolving the report service hostname.
- Proxies/network policies blocking requests, expired HTTPS certificates, or test trust store missing CAs.
- Container runtime down, image not pulled, or test port occupied.
- Clock skew expiring tokens prematurely; time services or fixed test clocks out of sync.

These failures may sit outside the **unit-tested business logic**, yet still impact the integrated system. Classification must rely on **evidence and SUT scope**, not wishful thinking that "that isn't my code."

### 12.1. Database unavailable: what is tested, what is not?

If service tests mock the repository, we can inject `DataAccessResourceFailureException` and verify the application rolls back, fails closed, and returns a safe response. That test does not prove the production DB works.

If real tests use Testcontainers PostgreSQL, the container failing to start is a **test infrastructure readiness** issue. Report `BLOCKED` or infra failure with reasons—never record "authorization PASS." Conversely, when the container runs fine yet a query missing `tenant_id` leaks another user's data, that is a **security functional FAIL**, regardless of DB health.

### 12.2. @Transactional in live HTTP tests does not guarantee cleanup

With `MockMvc` inside a test context, certain transactional tests may share a transaction depending on configuration. With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, however, requests execute on server threads/transactions separate from the test. `@Transactional` on a test method **does not automatically roll back** changes committed on the server.

Therefore, data-writing E2E tests need isolated databases/schemas/tenants or explicit cleanup so side effects from one test never corrupt the next.

## 13. Live HTTP: Why Doesn't RANDOM_PORT Honor Mock Authentication?

`WebTestClient` can send requests through a **mock WebFlux exchange** or a real HTTP server. `MockMvc` executes Servlet requests in a mock environment without opening a TCP listener.

For live HTTP:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class LiveBearerHttpTest {

    @LocalServerPort
    int port;

    @Test
    void anonymousIsRejectedOverHttp() {
        WebTestClient live = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .build();

        live.get()
            .uri("/api/reports/42")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Even when the server is a Spring MVC Servlet app, `WebTestClient.bindToServer()` remains a valid HTTP client; ensure the WebTestClient library is on the test classpath. `RANDOM_PORT` confirms **an HTTP server opened**, though it still does not test production reverse proxies or TLS.

To test an authenticated user over live HTTP, **send protocol-compliant credentials**:

```java
live.get()
    .uri("/api/reports/42")
    .headers(h -> h.setBearerAuth(signedTestJwt))
    .exchange()
    .expectStatus().isOk();
```

`signedTestJwt` here must be a real test token trusted by the decoder in the server's test context and carrying matching authorities/tenant claims. Do not invent an arbitrary string expecting the server to accept it. `mutateWith(mockJwt())` only attaches authentication to a **mock exchange**; it does not transmit `SecurityContext` over TCP to the server.

### 13.1. Different expectations across layers make sense

A test suite can legitimately observe:

- `MockMvc.with(jwt())` → 200: authorization logic passes for the mocked principal.
- Live HTTP with invalid-signature Bearer JWT → 401: decoder rejects properly.
- Live HTTP with valid JWT lacking authority → 403: rule rejects properly.
- Live HTTP with valid JWT and authority, upstream returning 503 → API returns 503 per error handler: auth passed, dependency unavailable.
- Live HTTP with valid JWT, authority, and healthy upstream, yet API returns another tenant's data → **application security bug**, never blame infrastructure.

These results do not contradict each other: each test exercises a distinct chain of responsibility.

## 14. Controlled E2E Test Matrix

Predefine **faults**, **assertions**, and **boundaries**:

| Case | Authentication / dependency | Expected behavior | Test type |
|---|---|---|---|
| 1 | Anonymous, healthy gateway | 401; gateway not called | Security chain |
| 2 | JWT with wrong scope | 403; gateway not called | Authorization |
| 3 | JWT with right scope, missing tenant | 403; gateway not called | Identity validation |
| 4 | JWT with right scope/tenant, gateway 200 | API 200, right tenant's data | Controller/service contract |
| 5 | JWT with right scope, gateway returns valid 404 | API 404 per policy | Missing resource |
| 6 | JWT with right scope, gateway throws unavailable | API 503, safe message | Controlled failure mapping |
| 7 | Gateway returns 200 with malformed JSON schema | Never treat unverified payload as valid report | Adapter contract |
| 8 | Gateway timeout | Bounded termination; right 503/504 policy | Resilience |
| 9 | Network connection refused | Never returns fake 200; safe telemetry | Transport failure |
| 10 | JWKS offline and key not cached | Unverifiable tokens rejected/unauthorized | Authentication integration |
| 11 | JWT invalid signature | 401 through real decoder | Token validation |
| 12 | Valid JWT for another tenant | 404/403 per object policy; zero data leak | Tenant isolation |
| 13 | Database down during query | No uncontrolled mutations; clear error policy | Data dependency failure |
| 14 | Testcontainers fails to start | BLOCKED/infra failure; no feature verdict | Test environment readiness |
| 15 | Controller throws unexpected bug | Never disguised as `503 upstream` | Error classification |
| 16 | Write task runs, then response times out | Verify DB/events post-error and idempotency on retry | Side-effect correctness |

Not every suite must run all 16 cases. What matters is knowing **which cases are uncovered**, recording evidence, and never claiming E2E passed when only one mocked layer was tested.

## 15. Triaging: Inspect from Outer Boundaries Toward Application Core

When a test fails, follow this sequence:

1. **Identify test scope:** `MockMvc`, mock `WebTestClient`, live `RANDOM_PORT`, fake upstream, or production-like E2E?
2. **Read the failed assertion:** status, headers, body, timeout, or runner exception; was a request actually sent?
3. **Check preconditions:** are services/containers running, DB seeded, fake ports/properties wired, secrets/clocks stable?
4. **Check identity:** anonymous, `@WithMockUser`, `jwt()`/`mockJwt()`, or real bearer? Does the principal carry the expected subject/tenant/scopes?
5. **Confirm traversed layers:** filter chain, controller, method security, gateway, fake server, DB.
6. **Find technical cause:** authentication exception, access denied, `ConnectException`, timeout, DNS, TLS, payload decoding error, application bug.
7. **Check against contract:** which 401/403/404/503/500 is defined; did side effects occur before failure?
8. **Reproduce under control:** stub/fake dependencies to isolate failure branches; when live infrastructure testing is required, explicitly note environmental factors.
9. **Record evidence-backed verdict:** PASS, FAIL, or BLOCKED/INCONCLUSIVE; state what was proven and what remains unproven.

### 15.1. Short decision diagram

```mermaid
flowchart TD
    A["Test fails"] --> B{"Sent request and received result from SUT?"}
    B -->|No| C["Check test harness / env / network setup"]
    B -->|Yes| D{"Inputs and fixtures valid?"}
    D -->|No| E["Fix fixtures or expected contract"]
    D -->|Yes| F{"Error occurred inside SUT?"}
    F -->|Yes| G["Check logic and error policy -> FAIL if violated"]
    F -->|Unclear| H["Collect logs / traces / fake dependency evidence"]
    H --> I{"Dependency outside SUT unavailable?"}
    I -->|Yes| J["BLOCKED if no controlled test exists; verify fail-closed"]
    I -->|No| G
```

### 15.2. One valid conclusion and one inadequate conclusion

**Valid conclusion:**

> In the `MockMvc` test, user Alice has `SCOPE_reports:read` and tenant alpha, and the gateway stub throws `UpstreamUnavailableException`. The API returns 503 with a body that leaks no hostnames. **PASS** for the gateway error-mapping contract. DNS, TLS, and the production report service were not tested.

**Inadequate conclusion:**

> Test returned 503 so all errors are caused by the report service; the feature works.

To claim a dependency actually failed, you need logs/traces or fake-server evidence. A 503 status can also be emitted mistakenly by the application itself.

## 16. Observability: Evidence Without Leaking Secrets

In both tests and runtime environments, attach a correlation ID per request and keep only safe fields:

| Safe to log | Never log |
|---|---|
| Request/correlation ID | Raw `Authorization` header |
| Endpoint template, not sensitive path values | Access tokens, refresh tokens, ID Tokens |
| Processing stage: security, controller, gateway, DB | Client secrets, passwords, session cookies |
| Exception type and normalized error code | Full PII claims or OAuth2 authorization codes |
| Upstream service identifier, latency band, attempt count | Outbound upstream credential contents |
| App and upstream HTTP statuses when present | Full URLs containing query tokens/secrets |
| Test scope, safe fixture IDs, test environment | Confidential user/tenant records in public logs |

Tracing spans across requests, gateways, and DB calls help pinpoint which hop failed; however, tracing does not replace assertions on `401`/`403` or tenant isolation. Logs showing a downstream exception **do not automatically prove** application code handled the error properly.

### 16.1. Evidence for timeout failures

If logs merely say "request timeout," distinguish:

- Did the outbound HTTP client time out during connect or while awaiting the response?
- Did the server already receive the request and possibly execute side effects?
- Was the timeout configured on the report gateway, reverse proxy, or test runner?
- Were retries attempted, and is the request idempotent?
- Does a correlation ID link caller and upstream?

Especially for **POST/PATCH/DELETE**, never retry without knowing whether the first transaction committed, unless the API supports idempotency keys or properly designed deduplication.

## 17. Common Mistakes When Evaluating Test Results

| Symptom | Misinterpretation | Right way to check |
|---|---|---|
| `jwt()` test passes, live Bearer fails | "Security Test is unreliable" | Mocks skip the decoder; test signature/issuer/audience separately |
| MockMvc throws unhandled exception | "HTTP 500 was definitely returned" | Check MVC exception resolvers; test live HTTP if needed |
| Fake upstream returns 503, app returns 503 | "Production network was tested" | Only verified adapter/error policy with a fake |
| `@MockitoBean` not injected | "Real gateway is broken" | Check which real bean the filter/controller actually invokes |
| Endpoint returns 200 on upstream failure | "Resilience works" | Check for fail-open behavior or unauthorized fake data |
| Flaky timeouts on CI | "Just increase sleep" | Separate startup/readiness, fixed clocks, and timeout contracts |
| 401 from introspection endpoint | "User's access token is invalid" | Might be wrong client credentials calling introspection |
| 404 for another tenant | "Definitely secure" | Positive control for existing record, test side effects and other endpoints |
| Testcontainers fails to start | "Business feature FAIL" | Mark infra BLOCKED, check environment, and re-run cleanly |
| JWT verifier fails to fetch JWKS | "Disable signature validation to avoid errors" | Keep fail-closed; fix key endpoint/trust/cache/test setup |
| Any exception mapped to 503 | "User-friendly error messages" | Catch exact types; never mask programming bugs |
| Test report deleted yet API returns 503 | "DB definitely rolled back" | Inspect DB post-request, transaction boundaries, and event side effects |

## 18. Comprehensive Hands-on Practice

Use the reporting API with `SCOPE_reports:read` and `tenant_id` policies from the previous sections. Each test case must explicitly note **test layer**, **preconditions**, **fault injection**, **expected HTTP/error signal**, and **what remains unproven**.

1. **Authentication:** anonymous GET `/api/reports/42` → 401, verify gateway is never called.
2. **Authorization:** mock JWT with `SCOPE_profile` → 403, verify gateway is never called.
3. **Identity:** mock JWT with valid scope but missing tenant → 403, zero dependency queries.
4. **Healthy:** mock gateway returns report for tenant alpha → 200 with right title, verify tenant parameter.
5. **Not found:** mock gateway returns `Optional.empty()`/`Mono.empty()` → 404.
6. **Dependency unavailable:** fake gateway throws `UpstreamUnavailableException` → 503 response with safe message leaking no hostnames, tokens, or stack traces.
7. **Unexpected app bug:** throw `IllegalStateException`; confirm it is not falsely mapped to `UpstreamUnavailableException`; record actual handler behavior.
8. **HTTP adapter:** replace Mockito with the real HTTP gateway connecting to MockWebServer/WireMock; fake returns 200, 404, 503, malformed JSON, and delayed responses; verify contract mapping.
9. **Timeout:** enforce finite timeouts and test with `StepVerifier` virtual time or a fake HTTP server; prove requests never hang indefinitely.
10. **Live HTTP:** run `RANDOM_PORT`, send test Bearer JWTs signed with a key trusted by the decoder; verify 401 on bad tokens, 403 on missing scope, and 200 when scope and dependency are healthy.
11. **JWKS/IdP:** simulate an unavailable key endpoint; preserve the rule rejecting unverified tokens; distinguish from valid tokens using cached keys.
12. **DB and side effects:** force a repository failure after a write request; confirm records/events were not mutated illegally or that compensating transaction contracts were designed.
13. **Infra BLOCKED:** simulate a DB container failing to start; write a report refraining from marking the feature PASS or FAIL, including blast radius and evidence.
14. **Servlet vs. Reactive:** implement the same `200/401/403/404/503` matrix using `MockMvc` and `WebTestClient` in two separate sample apps, noting differences in filters/contexts and test helper APIs.
15. **Result security:** confirm error bodies leak zero access tokens, client secrets, internal URLs, or cross-tenant data.

### Checklist before declaring "E2E PASS"

- [ ] Clearly stated the System Under Test and which dependencies were mocked/faked.
- [ ] Requests genuinely traversed the HTTP server if the test claims to be live HTTP.
- [ ] Never used `jwt()`/`mockJwt()` to claim JWT signatures were verified.
- [ ] `401`/`403` rules are tested independently of gateway outages.
- [ ] Upstream 404, unavailable, and timeout cases map distinctly per contract.
- [ ] Unexpected application bugs are never mislabeled as infrastructure by a catch-all.
- [ ] Evidence proves requests targeted the right gateway/tenant with zero out-of-scope data.
- [ ] Verified database state/side effects for write operations.
- [ ] Infrastructure-blocked runs are marked BLOCKED/INCONCLUSIVE, never converted to PASS.
- [ ] Never weakened authentication, TLS, or authorization to get failing tests to pass.
- [ ] Logs/traces carry correlation IDs and contain zero sensitive credentials.
- [ ] Uncovered limitations are reported clearly, avoiding claims beyond test scope.

**Completion criteria:** An integration test suite is evaluated accurately when it **clearly proves the behavior of the application slice in test scope**, distinguishes **401/403 from authentication/authorization**, **business/logic bugs**, **adapter bugs**, and **dependency failures**, and never grants permissions when token/authority-verification infrastructure is unavailable. `MockMvc` or `WebTestClient` tests using mock authentication and fake gateways can PASS even when production DNS, JWKS, or databases are broken; conclusions must state that exact boundary. Conversely, out-of-scope infrastructure failures are never an excuse to bypass error-handling contracts, hide application bugs, or report PASS without verification.
