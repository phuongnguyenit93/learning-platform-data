# Detecting `permitAll` or Missing Filters Causing False-Positive Passes

## 1. When a test is green yet the endpoint is actually unprotected

Consider a reporting API with the rule: only an authenticated user with authority `SCOPE_reports:read` may read documents. A test that only runs:

```java
mvc.perform(get("/api/reports/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports:read"))))
    .andExpect(status().isOk());
```

This test can **PASS in two very different situations**:

1. Spring Security genuinely checked the simulated JWT authentication and `SCOPE_reports:read` authority and allowed access.
2. The endpoint was accidentally configured with `permitAll()`, or `MockMvc` is not running security filters; the controller returns 200 to everyone.

A **200 result for an authorized caller does not prove that unauthorized callers are blocked**. If the team only runs positive tests in CI, accidentally altering a matcher, disabling filters, or dropping an authorization annotation may fail to turn the suite red. This is a form of **security false positive**: the test is green, yet the claim "the endpoint is protected" has no evidence.

This lesson belongs to the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module. The module's goal is to verify authentication, authorization, and real HTTP protection using `spring-security-test` on both Servlet and Reactive stacks, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, simulated JWT/OAuth2/OIDC, and allowed/denied cases. This topic focuses on building a **regression suite that cannot be fooled by `permitAll` or missing security filters**.

After studying this lesson, you will be able to:

- Distinguish **confirmed allow** from **confirmed deny** on the same endpoint.
- Configure `MockMvc` with the real filter chain and recognize `addFilters = false`, `standaloneSetup`, or misconfigured test slices.
- Recognize how `permitAll` matcher ordering, `securityMatcher`, and multiple `SecurityFilterChain` beans behave.
- Configure `WebTestClient` with WebFlux Security and recognize controller-only binding.
- Build an `anonymous / insufficient authority / sufficient authority` matrix, adding CSRF or method security where appropriate.
- Perform intentional negative checks (negative controls) to catch security regressions.
- Integrate critical tests into CI, verify tests actually executed, and interpret results within their exact scope.
- Distinguish tests using mock authentication from real JWT, OAuth2, and OIDC verification over the network.

## 2. Three ways a test returns 200 without proper authorization

### 2.1. `permitAll`: filters still run, yet the decision allows everyone

Example of a wrong configuration:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/reports/**").permitAll()
    .anyRequest().authenticated()
)
```

`permitAll()` is a valid rule for public pages; it is **wrong** on a private reporting endpoint. With the rule above, anonymous callers can reach the controller without authentication. If the positive test only sends a valid `jwt()` and expects 200, the test still passes.

**Key characteristic:** `permitAll` does not mean the Spring Security filter chain is disabled. The filter chain may run in full; the **authorization decision** itself is overly broad. Therefore, merely checking "filters exist in the chain" is still insufficient to prove the endpoint denies properly.

### 2.2. Not attaching security filters to the test client

A mis-scoped setup:

```java
@AutoConfigureMockMvc(addFilters = false)
```

`addFilters = false` prevents registering filter beans from the Spring application context onto the auto-configured `MockMvc`. Controllers still execute; many HTTP tests verifying DTOs still return 200. However, the test no longer verifies the production request-processing chain.

Another pattern:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new ReportController())
    .build();
```

`standaloneSetup` is useful for controller unit tests, yet **does not automatically attach** the Spring Security filter chain. Unless you explicitly add security filters/test configuration, requests reach the controller with no HTTP-layer protection.

### 2.3. A filter chain exists, yet requests do not enter the right protective chain

Suppose an application has two `SecurityFilterChain` beans:

- High-priority Chain A for `/api/**` configured with `permitAll`.
- Chain B using `hasAuthority("SCOPE_reports:read")` for `/api/reports/**`.

If Chain A is **the first chain matching the request**, Chain B will never be used for that request. A positive test can still return 200.

The lesson: verify **the selected chain, the right matcher, the right rule, and the right denial outcomes**, not merely the presence of a `SecurityFilterChain` bean in the context.

## 3. Designing PASS criteria with a two-dimensional matrix

Suppose endpoint `GET /api/reports/42` requires `SCOPE_reports:read` in the bearer token.

| Request | Authenticated? | Authority | Expectation |
|---|---|---|---|
| Anonymous | No | None | **401** (Bearer entry point) |
| Bob's JWT principal | Yes | `SCOPE_profile` | **403** |
| Alice's JWT principal | Yes | `SCOPE_reports:read` | **200** |
| JWT principal with multiple authorities | Yes | Includes `SCOPE_reports:read` | **200** |
| Carol's JWT principal | Yes | `ROLE_ADMIN` without scope | **403**, if policy checks scope only |

The first three cases are the minimum verification bar.

- **200** proves an authorized request can still be processed.
- **401** proves unauthenticated requests are blocked.
- **403** proves authenticated requests lacking permission are also blocked.

If the configuration is changed to `permitAll` or security filters stop running, the 401 and 403 cases **must turn red**; omitting those two cases leaves a gap in the test suite.

### 3.1. 401 is not the expectation for every application

The matrix above targets a **Bearer Resource Server API**, not form/OAuth2 browser login. In a form-login app, anonymous callers may receive **302** to the login page; with a customized security entry point, the status may also differ. What matters is that tests prove anonymous callers **never receive private content**, rather than hardcoding 401 across every architecture.

### 3.2. Check both response body and side effects

A denial test should confirm the response contains no resource data. For write endpoints, asserting 403 alone is insufficient if the application already updated the database before denying. Test the repository, events, queues, or downstream calls to confirm **the unauthorized action never took place**.

## 4. Sample Servlet application: correct policy as a control

Uses Spring Boot 3, Spring Security 6, Java 17+, and JUnit 5. In real applications, use a Spring Security version compatible with your Spring Boot version.

### 4.1. Relevant dependencies

```kotlin
// build.gradle.kts - illustrative dependencies for Servlet tests
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 4.2. A simple controller that is easily exposed when security is absent

```java
record ReportDto(long id, String title) {}

@RestController
class ReportController {

    @GetMapping("/api/reports/{id}")
    ReportDto report(@PathVariable long id) {
        return new ReportDto(id, "report-" + id);
    }
}
```

The controller above **performs no authentication checks itself**. This is intentional: endpoint protection belongs to `SecurityFilterChain`. If a test disables filters or uses `permitAll`, everyone receives the body. Therefore negative tests can directly detect missing protection.

### 4.3. SecurityFilterChain suited for a Bearer API

```java
@Configuration
@EnableWebSecurity
class ReportApiSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/reports/**")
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

Relevant imports: `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`, `SessionCreationPolicy`, `AbstractHttpConfigurer`, `Customizer`, `@Configuration`, `@Bean`, and `@EnableWebSecurity`.

This configuration provides two layers of defense:

1. **Authentication:** JWT bearer resource server verifies tokens when requests send real tokens over the protocol.
2. **Authorization:** `GET /api/reports/**` requests require the `SCOPE_reports:read` authority.

`csrf(...disable)` only fits a **stateless API using bearer headers**. If an application uses cookies/sessions, CSRF must be evaluated separately with matching negative tests. Never disable CSRF just to make POST tests pass easily.

### 4.4. Providing a test-only JwtDecoder

Because the chain configures a JWT Resource Server, Spring Security may require a `JwtDecoder` bean when starting the context. Tests using the `jwt()` post-processor **do not invoke the decoder**, yet we still provide an explicit test-only bean:

```java
@TestConfiguration
class TestOnlyJwtDecoder {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            throw new BadJwtException(
                "Real token verification is tested separately");
        };
    }
}
```

If the application already has another decoder in the test context, handle bean overriding according to your real setup instead of creating two competing beans accidentally. The bean above **must not go to production**. It does not make simulated JWTs "cryptographically valid"; authorization tests here use pre-populated authentication from test helpers.

## 5. Correct MockMvc suite: positive and negative tests checking the same rule

`@AutoConfigureMockMvc` attaches registered filters by default (`addFilters = true`). Never switch this to `false` in a security regression test.

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestOnlyJwtDecoder.class)
class ReportAuthorizationMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadPrivateReport() throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedWithoutScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token -> token.subject("bob"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void readerScopeCanAccessReport() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reports:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.title")
                .value("report-42"));
    }

    @Test
    void unrelatedAdminRoleDoesNotReplaceReadScope()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(jwt()
                    .jwt(token -> token.subject("carol"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "ROLE_ADMIN"))))
            .andExpect(status().isForbidden());
    }
}
```

Static imports: `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath`, `SecurityMockMvcRequestPostProcessors.jwt`. Other imports: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Import`, `@Autowired`, `@Test`, `MockMvc`, `SimpleGrantedAuthority`.

This test should run with the actual `ReportApiSecurity` and `ReportController` loaded in the application context. With a proper security filter chain, all four cases from the section 3 table PASS.

### 5.1. Try changing to `permitAll` to see which tests must turn red

If a developer accidentally changes:

```java
.requestMatchers(
    HttpMethod.GET, "/api/reports/**")
.permitAll()
```

then `readerScopeCanAccessReport` can still PASS. However:

- `anonymousCannotReadPrivateReport` must FAIL because anonymous receives 200.
- `authenticatedWithoutScopeIsForbidden` must FAIL because Bob receives 200.
- `unrelatedAdminRoleDoesNotReplaceReadScope` must FAIL because Carol also receives 200.

It is **the deny cases** that prove the system does not unintentionally widen access.

### 5.2. Try removing filters to catch "false green"

If you change the test annotation to:

```java
@AutoConfigureMockMvc(addFilters = false)
```

the controller still returns normal JSON, so `readerScopeCanAccessReport` may keep PASSING. Yet the anonymous and missing-scope cases are no longer blocked by the security filter and **must FAIL** if the tests were written properly.

This is a strength check for the suite styled as an **intentional mutation check**. Perform it only in a temporary branch/session and restore the proper configuration immediately afterward; never commit `permitAll` or `addFilters = false` to a release branch.

### 5.3. Why @WithMockUser falls short when a controller needs a Jwt

`@WithMockUser(username = "alice", roles = "USER")` provides a simulated username/password-style authentication. If a controller injects `@AuthenticationPrincipal Jwt`, that principal type does not match. The test may fail inside the controller even though the security filter's authorization decision succeeded.

The example above chooses `jwt()` because the real Resource Server uses JWT authentication. Still, **mock JWTs do not prove** `JwtDecoder`, signatures, issuer, audience, `exp`, or the real scope converter. Those responsibilities require additional tests.

## 6. Anti-patterns: @WebMvcTest, standaloneSetup, and test slices

`@WebMvcTest` is helpful when loading only MVC controllers, yet depending on how the slice imports security/configuration, the test may:

- Have security auto-configuration while missing the application's custom `SecurityFilterChain`.
- Have a filter chain whose rules differ from production.
- Be altered by test-specific beans/configurations.
- Configure MockMvc via `standaloneSetup` and skip filters.

Never claim "`@WebMvcTest` always skips Spring Security" or "`@WebMvcTest` always includes full production policy". Neither claim is reliable without inspecting the test context.

### 6.1. A controller-only test with a valid scope

```java
@Test
void controllerReturnsAReportRepresentation() throws Exception {
    MockMvc controllerOnly = MockMvcBuilders
        .standaloneSetup(new ReportController())
        .build();

    controllerOnly.perform(get("/api/reports/42"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(42));
}
```

This test is valuable for checking mapping/serialization, yet proves only the **controller**, not authorization. Name it `ReportControllerTest` and do not count it as "security protected" evidence.

### 6.2. When testing security inside @WebMvcTest

You must import the exact security/decoder beans required and apply Spring Security to `MockMvc`; if using `MockMvcBuilders.webAppContextSetup(context)` manually:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` here is `SecurityMockMvcConfigurers.springSecurity`, **distinct from** the Reactive helper `SecurityMockServerConfigurers.springSecurity`.

The decisive factor remains having all three tests — anonymous/insufficient scope/sufficient scope — **run against the real application security chain that needs protection**. A test setup with filters enabled yet wrong matchers can still partially pass; therefore never replace negative tests with mere bean-existence checks.

## 7. `permitAll` from matcher ordering and multiple SecurityFilterChains

### 7.1. Rule order within the same chain

An error-prone configuration:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/reports/**")
        .hasAuthority("SCOPE_reports:read")
    .anyRequest().denyAll()
)
```

In this rule evaluation model, the first matcher fitting the request decides the policy. `/api/reports/42` already matches `/api/**`, so the more specific rule afterward never takes effect.

A sound configuration:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers(
        HttpMethod.GET, "/api/reports/**")
        .hasAuthority("SCOPE_reports:read")
    .anyRequest().denyAll()
)
```

Even after reordering the rules properly, tests must still cover both public and private routes to protect the policy against future edits.

### 7.2. Multiple chains evaluated by priority

Example with two Servlet chains:

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/reports/**")
                .hasAuthority("SCOPE_reports:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browser(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

`FilterChainProxy` selects **the first matching chain in order** rather than running every chain sequentially for the same request. If a higher-priority chain has `securityMatcher("/**")` or `/api/**` with an overly broad `permitAll`, it can "swallow" requests meant to be protected by another chain.

If no chain matches, the request may go unprotected by Spring Security's filter chain. Tests must verify that the **real path** `/api/reports/42` is filtered and denied when lacking authority, not just some other assumed route.

### 7.3. Matchers can fail due to method, path, or proxy configuration

Other configuration pitfalls:

- Protecting only `GET /api/reports/**` while leaving `POST /api/reports/export` open.
- Tests using `/api/reports/42` while production has a different context path or servlet path.
- Trailing slashes, version prefixes (`/v2/api/...`), dispatcher types, or path variables causing matchers to behave differently than expected.
- Controller URI changed while tests still call the old URI (a 404 can be mistaken for "properly denied").
- A `permitAll` rule intended for health checks accidentally covering admin/API paths.

Use a **positive control** on the real endpoint paired with negative controls on the exact same path/method. If an anonymous test expects 404, verify that the endpoint genuinely exists and an authorized caller can access it; 404 alone might just mean the test called the wrong URL.

## 8. Checking filter chain presence: supplementary evidence only

Spring Security diagnostics can inspect selected chains and filters. On Servlet, the `springSecurityFilterChain` bean is normally a `FilterChainProxy` holding multiple `SecurityFilterChain` instances.

```java
@Autowired
@Qualifier("springSecurityFilterChain")
FilterChainProxy springSecurityFilterChain;

@Test
void applicationHasConfiguredSecurityChains() {
    assertThat(springSecurityFilterChain.getFilterChains())
        .isNotEmpty();
}
```

This test can catch a context unexpectedly **missing beans/chains**, yet is **insufficient** to prove `/api/reports/42` is protected. You must inspect matchers and the chain selected for real requests, especially when multiple chains exist.

A diagnostic check can build a mock request matching the URL and inspect the first matching chain:

```java
MockHttpServletRequest request =
    new MockHttpServletRequest("GET", "/api/reports/42");
request.setServletPath("/api/reports/42");

SecurityFilterChain firstMatchingChain =
    springSecurityFilterChain.getFilterChains()
        .stream()
        .filter(chain -> chain.matches(request))
        .findFirst()
        .orElseThrow();

assertThat(firstMatchingChain.getFilters())
    .anyMatch(filter -> filter instanceof AuthorizationFilter);
```

Imports: `FilterChainProxy`, `SecurityFilterChain`, `AuthorizationFilter`, `MockHttpServletRequest`, and AssertJ. Diagnostic request construction must accurately mirror the application's servlet path/context path; matchers relying on MVC infrastructure may need an appropriate `WebApplicationContext`. This test only aims to **detect missing chains/filters**, never replacing HTTP 401/403 tests. `AuthorizationFilter` may be present while a `permitAll()` rule still allows anonymous traffic.

### 8.1. When debugging, inspect both application and test setup

If a negative test unexpectedly receives 200, check in order:

1. Was `MockMvc` created with `@AutoConfigureMockMvc(addFilters = true)` or another setup?
2. Is the `springSecurityFilterChain` bean in the context and attached to MockMvc?
3. Which matcher selects the chain for the actual URL/method?
4. Is there a `permitAll` or `anyRequest().permitAll()` before the protective rule?
5. Does the test inadvertently carry a class-level `@WithMockUser` or default authentication?
6. Does the controller return a response before service-level policy is enforced?
7. Did the test mistakenly call a public endpoint or non-existent path?

Only after identifying these factors should you edit security rules. Never add `permitAll` just to make a failing test PASS.

## 9. Unintended `permitAll` in method security

The HTTP layer is not the only place with access control. A service may use:

```java
@Service
class SecureReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports:read')")
    public String readReport() {
        return "private-report";
    }
}
```

If the application forgets `@EnableMethodSecurity` (Servlet) or `@EnableReactiveMethodSecurity` (Reactive), the annotation may **never be enforced**. If tests only use an authorized user, results stay 200; you must test that an unauthorized caller is denied **through the proxied Spring bean**.

Example Servlet method security unit/integration test:

```java
@SpringBootTest
class ReportMethodSecurityTest {

    @Autowired
    SecureReportService service;

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "SCOPE_reports:read")
    void allowsReader() {
        assertThat(service.readReport())
            .isEqualTo("private-report");
    }

    @Test
    @WithMockUser(
        username = "bob",
        authorities = "SCOPE_profile")
    void rejectsOtherAuthority() {
        assertThatThrownBy(service::readReport)
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

For this test to be meaningful, the application's security configuration must enable `@EnableMethodSecurity` and calls must go through the **Spring-managed bean**. Do not call `new SecureReportService()` or rely on self-invocation and expect annotations to apply.

If the HTTP chain already enforces the same `hasAuthority` rule, an HTTP-layer 403 **does not prove** method security works. Test the service directly or create a dedicated test path to confirm the interceptor executes rather than inferring from HTTP status.

## 10. CSRF: another frequently forgotten negative control

In browser apps using cookies/sessions, CSRF can protect state-changing HTTP methods. A test that only sends POST **with a CSRF token** and asserts 200 will not detect that the CSRF filter was turned off:

```java
mvc.perform(post("/browser/notes")
        .with(user("alice").roles("EDITOR"))
        .with(csrf()))
    .andExpect(status().isOk());
```

To prove CSRF is actually enforced, there must be matching cases **sending no token** (or an invalid token) that expect denial, such as `403`:

```java
mvc.perform(post("/browser/notes")
        .with(user("alice").roles("EDITOR")))
    .andExpect(status().isForbidden());

mvc.perform(post("/browser/notes")
        .with(user("alice").roles("EDITOR"))
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());
```

These examples assume the application actually configures `POST /browser/notes`, `ROLE_EDITOR` has sufficient permission, security filters are attached, and CSRF **is enabled**. They do not apply to the stateless Bearer API in section 4 because that sample intentionally disabled CSRF.

**Distinguishing 403 from CSRF vs. 403 from missing authority:** to test CSRF, the authenticated user must have permission to create notes; without the role, 403 does not tell you whether CSRF ran. When testing authorization, supply a valid CSRF token so the CSRF filter does not block first.

## 11. WebFlux: missing `SecurityWebFilterChain` also produces false greens

In Reactive WebFlux, a `WebTestClient` can be bound in several ways:

- `bindToApplicationContext(applicationContext)` with `apply(springSecurity())`: uses the application context and Spring Security test support.
- Auto-configured `WebTestClient` in Spring Boot WebFlux tests: depending on test setup, binds to the context with the WebFlux security chain.
- `bindToController(new ReportController())`: mainly tests the controller and does not ensure the application's `SecurityWebFilterChain` is loaded.
- `bindToServer()`: sends HTTP to a real server; in-JVM mock authentication configurers cannot cross TCP.

### 11.1. Equivalent Reactive Resource Server configuration

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveReportApiSecurity {

    @Bean
    SecurityWebFilterChain api(ServerHttpSecurity http) {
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

The sample WebFlux app needs `spring-boot-starter-webflux`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-security-test`, and `spring-boot-starter-test`. Do not mix Servlet and Reactive config classes in the same application type and assume both work. WebFlux tests must genuinely load a **Reactive WebApplicationContext**.

### 11.2. Using `WebTestClient` with allowed and denied cases

To keep the Reactive examples self-contained, use an equivalent WebFlux controller (replacing the Servlet controller in a separate test app):

```java
@RestController
class ReactiveReportController {

    @GetMapping("/api/reports/{id}")
    Mono<ReportDto> report(@PathVariable long id) {
        return Mono.just(new ReportDto(id, "report-" + id));
    }
}
```

Place `ReactiveReportController` together with `ReactiveReportApiSecurity` in **one WebFlux application context**, without simultaneously loading the Servlet controller mapped to the same path in that context.

```java
@TestConfiguration
class TestOnlyReactiveJwtDecoder {

    @Bean
    ReactiveJwtDecoder reactiveJwtDecoder() {
        return token -> Mono.error(
            new BadJwtException(
                "Bearer decoding belongs to a different test"));
    }
}
```

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
@Import(TestOnlyReactiveJwtDecoder.class)
class ReactiveReportSecurityTest {

    @Autowired
    WebTestClient client;

    @Test
    void anonymousIsUnauthorized() {
        client.get()
            .uri("/api/reports/42")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void missingScopeIsForbidden() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("bob"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_profile")))
            .get()
            .uri("/api/reports/42")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void readerScopeIsAllowed() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports:read")))
            .get()
            .uri("/api/reports/42")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.id")
            .isEqualTo(42);
    }
}
```

To run the test, use the **Reactive** version of the controller from section 4 (or an equivalent WebFlux controller), load `ReactiveReportApiSecurity` and the test decoder, and ensure the application type is reactive. Static import `SecurityMockServerConfigurers.mockJwt`; the controller returns `ReportDto`, serialized to JSON by WebFlux as normal.

If both Spring MVC and WebFlux are on the classpath, Spring Boot may choose a different application type than expected; `@AutoConfigureWebTestClient` alone does not guarantee the test runs on the Reactive stack. Inspect the context and security chain.

### 11.3. Manually building `WebTestClient` with security infrastructure

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` here comes from `SecurityMockServerConfigurers` in `spring-security-test`, not `SecurityMockMvcConfigurers`. It enables reactive helpers such as `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` to work with the mock WebFlux exchange.

Anti-pattern:

```java
WebTestClient controllerOnly = WebTestClient
    .bindToController(new ReactiveReportController())
    .build();

// Merely asserting GET 200 on controllerOnly does not prove
// the app enabled SecurityWebFilterChain.
```

When using a controller-only setup, never label that test a "Reactive Security integration test" if no real filter chain is present. A negative test on **the very client under verification** must catch that anonymous access is not denied.

### 11.4. Running `WebTestClient` over `RANDOM_PORT`

`@SpringBootTest(webEnvironment = RANDOM_PORT)` sends requests over a real HTTP server; `mockJwt()`/`mockUser()` are helpers for **mock exchanges**, not generators of bearer credentials on remote HTTP connections. For live HTTP, send a signed test JWT matched by a test decoder:

```java
liveClient.get()
    .uri("/api/reports/42")
    .headers(headers ->
        headers.setBearerAuth(signedTestToken))
    .exchange()
    .expectStatus().isOk();
```

`signedTestToken` must be a real token trusted by the test server, not a placeholder string. Live HTTP negative controls are also needed: **no token → 401**, valid token lacking scope → 403, valid token with scope → 200. If the `DenyAll` test decoder above is still active, every signed bearer token will be rejected; separate the **mock-authorization suite** from the **token-verification suite**.

## 12. Do not let 404 or 302 hide missing filters

An anonymous test that only asserts "did not get 200" can PASS for many reasons:

- `404`: controller is not mapped to the test path.
- `302`: redirect issued by a controller or web server rather than the login entry point.
- `500`: application error reading a null principal.
- `403`: CSRF filter blocked POST, while GET endpoints remain open.
- Zero tests ran because a tag filter/Gradle task excluded all cases.

Hence you need a **positive control**: the same URI/method with a sufficiently privileged principal must return the expected body. Then test anonymous and insufficient authority on **the same URI/method**. If the app uses 302 to initiate login, verify `Location` actually points to the designed flow rather than only asserting `status().is3xxRedirection()`.

Example of a private browser page with form login:

```java
MvcResult response = mvc.perform(get("/private"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

String redirect = response.getResponse()
    .getHeader(HttpHeaders.LOCATION);

assertThat(redirect).isNotBlank();
assertThat(redirect).contains("/login");
```

Use a stricter assertion if the application has an exact redirect rule. Do not copy this 302 expectation to a resource server API.

### 12.1. Simulated Login/OAuth2/OIDC can skip the exact step under test

`with(oauth2Login())`/`with(oidcLogin())` and reactive `mockOAuth2Login()`/`mockOidcLogin()` normally construct an authenticated user without running the real OAuth2/OIDC flow. Thus 200 in those tests does not prove authorization redirects, `state`, callbacks, Token Endpoint calls, ID Token signatures, issuer, or nonce correctness.

To protect a post-login endpoint, you still need unauthenticated and insufficient-authority cases, plus a dedicated suite verifying the authorization-code flow/token validation when required.

## 13. Separating HTTP permissions from object-level permissions

An endpoint may have the right HTTP rule while the service still returns another tenant's record. Negative tests for bearer scopes only prove the **functional** layer, not data-level policy.

For example, `GET /api/documents/{id}` requires:

- Valid authentication.
- `SCOPE_docs:read`.
- Request's `tenant_id` matches the document's tenant.
- `sub` owns the document, if an owner-only policy applies.

Additional matrix:

| Identity | Scope | Record owner / tenant | Expectation |
|---|---|---|---|
| Alice alpha | Sufficient | Alice alpha | 200 |
| Alice alpha | Sufficient | Bob alpha | 404 or 403 per policy |
| Alice alpha | Sufficient | Alice beta | 404 or 403 per policy |
| Alice alpha | Insufficient | Alice alpha | 403 |
| Anonymous | — | Alice alpha | 401 |

If tests only include one Alice alpha record, code that forgets the tenant predicate can stay green. You need fixtures for **Alice in both alpha and beta** or equivalent cross-owner data. After denied PUT/PATCH/DELETE, check that real database state is unchanged. If a test gets 404 because data was never seeded, that is not evidence of access control: include a positive control proving the owner can access the same record.

## 14. Building a security regression suite in CI

CI must not just run one test command, but ensure **discriminating tests** are actually executed. A structure can be divided into:

| Group | Checks | CI priority |
|---|---|---|
| `security-http` | Anonymous, insufficient authority, sufficient authority on each protected endpoint | Mandatory on pull requests |
| `security-method` | `@PreAuthorize` and proxy method security | Mandatory when method policies exist |
| `security-csrf` | POST missing/wrong token, POST valid token | Mandatory for cookie/session apps |
| `security-object` | Cross-owner/tenant, unauthorized reads/writes, zero side effects | Mandatory for private data |
| `security-authentication` | JWT signature/iss/aud/exp, opaque introspection, real login flows | By risk/integration capability |
| `security-live-http` | RANDOM_PORT, real tokens, cookies, headers, reverse proxy behavior | Mandatory pre-release if relying on HTTP contracts |
| `security-mutation` | Intentional permitAll/filter removal to verify negative tests fail | Controlled runs on suite-verification branches |

Group names are **illustrative conventions**; they do not create Gradle tasks or CI jobs until configured.

### 14.1. JUnit 5 tags and Gradle test

You can tag a critical regression suite:

```java
@Tag("security-regression")
@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationMvcTest {
    // Tests: anonymous 401, missing scope 403, sufficient scope 200...
}
```

Minimal Gradle Kotlin DSL:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

This configuration runs tests discovered by Gradle/JUnit unless filtered elsewhere. With multiple test source sets, tasks `test`, `integrationTest`, or custom test suites only run their configured sets.

**Major risk:** CI invokes `./gradlew test` while security tests live in `integrationTest` and are never wired into the pipeline; or CI uses a wrong tag filter resulting in **0 security tests** running. Never treat exit code 0 on a job as proof without verifying the count of executed tests.

### 14.2. Illustrative CI workflow

```yaml
name: Security regression

on:
  pull_request:
  push:
    branches: [main]

jobs:
  security-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run JUnit and security regression tests
        run: ./gradlew --no-daemon test
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-results
          path: |
            **/build/test-results/test/*.xml
            **/build/reports/tests/test/**
```

This is a **GitHub Actions illustration**; action versions must follow your project's CI standards, and `test` only covers the default suite unless other tasks are configured. If `integrationTest` exists, the pipeline must invoke it explicitly and upload its corresponding report directories.

Key safeguards:

1. The job fails when any security regression test FAILS.
2. Never mask exit codes with `|| true` or `continue-on-error: true` on mandatory security jobs.
3. Never use `@Disabled`, `@Ignore`, or tag exclusions to "temporarily pass" without documenting the risk.
4. JUnit XML reports prove that the 401/403/200 cases genuinely ran.
5. When using Testcontainers/IdP stubs, verify readiness and isolate fixtures; infra BLOCKED must never be recorded as feature PASS.
6. Enforce branch protection/review policies so mandatory security results are reviewed before merge.

### 14.3. Tests passing only because 0 tests ran

A Gradle job can succeed with zero security test results due to:

- Test classes not discovered due to package/source set/naming.
- Tests written with JUnit Jupiter while `useJUnitPlatform()` is misconfigured.
- Wrong Gradle `--tests` pattern or JUnit tag filter excluding everything.
- CI step running a different task than the one containing security tests.
- Tests marked `@Disabled` or gated by an environment condition.

Inspect reports and executed case counts. A practical criterion: **CI must prove that the core regression suite covering anonymous, insufficient scope, and sufficient scope on target endpoints executed and passed**; if no matching test results exist, treat it as missing evidence.

## 15. Mutation check: do the tests actually catch misconfigurations?

To evaluate regression suite quality, you can temporarily change one configuration item on a **local working branch** and observe the expected failures:

| Intentional mutation | Expected if suite is strong |
|---|---|
| Change `hasAuthority("SCOPE_reports:read")` to `permitAll()` | Anonymous 401 and missing-scope 403 cases FAIL |
| Change `@AutoConfigureMockMvc` to `addFilters = false` | Anonymous/missing-scope cases FAIL |
| Replace secured WebFlux client with controller-only binding | Anonymous/missing-scope cases FAIL |
| Place `/api/** permitAll` before the report rule | Anonymous/missing-scope cases FAIL |
| Remove `@EnableMethodSecurity` when policy is method-only | Insufficient-authority service case FAILS |
| Remove CSRF in cookie browser flow | Tokenless POST case FAILS |
| Remove `tenant_id` predicate in document query | Cross-tenant access case FAILS |
| Remove `ownerSubject` predicate in query | Accessing Bob's data case FAILS |

**Never keep mutations in the codebase.** This is a self-check on fault-detection power, not a product change. Make sure to restore the right code before committing.

If after intentionally opening an endpoint with `permitAll` **every test still passes**, the suite is insufficient to guarantee authorization policy. Add negative cases at the exact request path, method, principal, and security layer.

### 15.1. Mutation checks can also mislead if fixtures are weak

For example, a cross-tenant test expects 404, yet the database lacks the target record, so the test still PASSES even after removing the tenant filter. For a mutation check to be valid, you need a positive control:

- The record must exist.
- The authorized owner must receive 200.
- Another user targeting the same ID must be denied.

Similarly, a CSRF test expecting 403 where the user lacks the required role will still return 403 when CSRF is disabled; you must use a user **with sufficient permission** to isolate the cause.

## 16. Real token and login tests cannot be replaced by mock identities

Tests using `jwt()`, `mockJwt()`, `@WithMockUser`, `oauth2Login()`, or `oidcLogin()` validate application logic **once authentication has already been created**. They do not verify the full protocol.

| Goal | Appropriate mock | Additional real test |
|---|---|---|
| `SCOPE_reports:read` rule | `jwt()` / `mockJwt()` | Signed test Bearer JWT through decoder if token verification is needed |
| Admin role | `@WithMockUser` / `mockUser()` | Real HTTP Basic/form login if login verification is needed |
| OAuth2 login principal | `oauth2Login()` / `mockOAuth2Login()` | Authorization redirect, `state`, callback, and token endpoint |
| OIDC ID Token claims | `oidcLogin()` / `mockOidcLogin()` | ID Token signature, issuer/audience/nonce, UserInfo flow |
| Opaque bearer principal | `opaqueToken()` / `mockOpaqueToken()` | Introspection endpoint, `active=false`, outage, and scope mapping |
| SecurityContext in async tasks | `@WithMockUser` and executor wrapper | Context propagation/calls from real requests if needed |

A high-quality security suite combines **multiple test layers**: fast mocks for policy rules, filter/decoder tests for real authentication, and E2E where HTTP networking/IdP/DB dependencies matter. Do not pick one layer and claim it proves everything.

## 17. When are 401, 403, or 200 insufficient evidence?

| Observation | May be true | Still needs verification |
|---|---|---|
| Anonymous GET returns 401 | Bearer API blocked unauthenticated access | Does the endpoint exist and can authorized callers enter? |
| Bob GET returns 403 | Insufficient authority was blocked | Was 403 caused by CSRF/another method, or the intended rule? |
| Alice GET returns 200 | Endpoint admits valid readers | Are anonymous and Bob blocked? Is data tenant-scoped? |
| POST without CSRF returns 403 | CSRF is enabled | Did the user have the role? Do filters run? |
| Private GET returns 302 | Browser login entry point triggered | Does `Location` point to the right login flow? |
| 404 test for Bob's document | Document may be hidden per policy | Does Bob's record exist and can Bob read it? |
| `@PreAuthorize` test passes for Alice | Method runs for authorized user | Is Bob lacking permission blocked through the proxy? |
| Green CI build | Invoked tasks succeeded | Were the security tests discovered and executed? |

If a test cannot distinguish a "properly secured" system from an "openly exposed" system, that test is **too weak to prove the security requirement**.

## 18. Diagnostic checklist when negative tests fail to trigger

1. **Verify URI and HTTP method:** is the test calling the exact protected endpoint? Is there a positive control on that endpoint?
2. **Check client setup:** is `MockMvc`/`WebTestClient` bound to the `ApplicationContext` with the security chain, or controller-only?
3. **Check filters:** is `addFilters = false` set, `springSecurity()` missing, or auto-configuration excluded?
4. **Check chains:** do `securityMatcher`, `@Order`, or the first matching rule have `permitAll`?
5. **Check identity:** is there a class-level `@WithMockUser` turning an anonymous case into authenticated? Is a pre-mutated client reused?
6. **Check authorities:** `hasRole("ADMIN")` needs `ROLE_ADMIN`; `hasAuthority("SCOPE_reports:read")` needs that exact string.
7. **Check method security:** are `@EnableMethodSecurity`/`@EnableReactiveMethodSecurity` and bean proxies actually active?
8. **Check CSRF:** did POST return 403 due to CSRF or authorization? Tests must separate them.
9. **Check data:** for object-level authorization, does the unauthorized fixture exist; are there side effects after the request?
10. **Check CI:** did the tests run, produce reports, avoid skip/tag filters, and preserve exit codes?

### 18.1. Preserving state under parallel test execution

When CI increases parallel workers, do not share a mutated static `SecurityContextHolder`, a global pre-mutated client, user fixtures, or a database schema that other tests can alter. Create identities per case; if tests use a database, pick appropriate transactions/cleanup and namespaces.

Do not drop negative tests to shave CI time; they normally run faster than E2E and carry high regression-detection value.

### 18.2. Failure messages should pinpoint the broken contract

A test name like `testSecurity()` hampers diagnostics. Prefer descriptive names:

- `anonymousCannotReadPrivateReport()`
- `authenticatedWithoutScopeIsForbidden()`
- `readerScopeCanAccessReport()`
- `postWithoutCsrfIsForbidden()`
- `crossTenantDocumentIsNotVisible()`

If CI turns red from a `permitAll` change, the test name immediately shows reviewers **which security commitment was violated**, rather than just `expected=401 actual=200`.

## 19. Practice exercises and evaluation criteria

Given an application with `GET /api/reports/{id}` requiring `SCOPE_reports:read` and `POST /browser/notes` with CSRF:

1. Write three MockMvc tests for reports: anonymous 401, Bob missing scope 403, Alice with scope 200 and valid body.
2. Write a test where Carol has only `ROLE_ADMIN` without the scope and confirm 403 per the illustrative policy.
3. Create a `standaloneSetup` test checking only the report DTO; explain why its 200 has no value as authorization evidence.
4. Temporarily set `@AutoConfigureMockMvc(addFilters = false)` on a scratch branch; observe at least two negative tests turn red.
5. Temporarily change the report rule to `permitAll()`; confirm positive 200 stays green while the deny cases turn red.
6. Temporarily add `requestMatchers("/api/**").permitAll()` before the report matcher; confirm the suite catches it.
7. If using multiple filter chains, create a test for a path selected by the highest-priority chain.
8. For the cookie browser flow, test POST with valid CSRF succeeds and POST missing/invalid token returns 403 **when the user has sufficient role**.
9. For method security, test `@PreAuthorize` on a Spring-managed bean with Alice and Bob; temporarily disable method security on a scratch branch and verify Bob is no longer denied.
10. Write the equivalent Reactive `WebTestClient` tests: anonymous 401, missing scope 403, sufficient scope 200; must traverse the real `SecurityWebFilterChain`.
11. Add an object-level security test: Alice alpha reads her own record yet cannot read Bob alpha's or Alice beta's record.
12. Configure CI to run all the above tests, archive JUnit reports, and confirm no security tests are skipped.
13. Add a real HTTP Bearer token suite with a test decoder to distinguish mock authentication from signature verification.
14. Document which tests run on mock exchanges, which run against a real server, and which still depend on a test IdP or DB.

### Final evaluation table

| Configuration | Positive 200 | Anonymous blocked | Missing scope blocked | Can conclude security PASS? |
|---|---|---|---|---|
| Correct `hasAuthority`, active filters | Yes | Yes | Yes | **Yes**, within the scope of tested HTTP rules |
| `permitAll` on private endpoint | Yes | No | No | **No** |
| MockMvc `addFilters = false` | Yes | No | No | **No** |
| Controller-only standalone test | Yes | No evidence | No evidence | **No**, only controller PASSED |
| Rule correct but anonymous test calls wrong URL | Possibly | 404 proves nothing | Unclear | **Insufficient evidence** |
| Mock JWT tests PASS while live JWT verifier fails | Yes in mock | Possibly right in mock | Possibly right in mock | Only mock authorization PASSED; needs separate decoder test |
| CI runs only positive tests | Yes | Untested | Untested | **Insufficient evidence** |

**Completion criteria:** The test suite and CI must detect at least two misconfigurations: **switching a private endpoint to `permitAll`** and **omitting security filters from the test client**. This requires having **allow (200)**, **unauthenticated deny**, and **authenticated insufficient-authority deny** cases on the **same URI/method**; adding CSRF, method security, and resource-level checks when required by the contract. Tests passing only with `@WithMockUser`, `jwt()`, `mockJwt()`, or `oauth2Login()` do not guarantee real authentication works. CI counts as evidence only when **the right tests executed and their results were inspected**, not when jobs are green simply because negative cases are absent.
