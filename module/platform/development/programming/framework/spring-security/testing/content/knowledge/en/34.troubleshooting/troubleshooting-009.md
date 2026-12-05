# Standalone MockMvc Lacks the Required Security Infrastructure

## 1. Why Can a MockMvc Test Return 200 While Security Is Still Broken?

A Spring MVC API exposes `GET /api/private/ping`. By design, only authenticated users with the `READER` role may view the content. You write a test:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new PingController())
    .build();

mvc.perform(get("/api/private/ping")
        .with(user("alice").roles("READER")))
    .andExpect(status().isOk());
```

The test **PASSES**, yet this does not prove Spring Security protects the endpoint. `standaloneSetup(...)` builds **minimal Spring MVC infrastructure** around the supplied controller; it does not boot the full Spring Boot application context, does not discover `SecurityFilterChain` beans, and **does not register `springSecurityFilterChain` by default**.

If the controller does not check permissions itself, an **anonymous** request sent through that same standalone client can still return 200. Conversely, a test using `@WithMockUser` or `with(user(...))` can create the illusion that authentication works, even though the HTTP path through the real security filter chain **was never verified**.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module. The module covers verifying authentication, authorization, and HTTP protection on Servlet/Reactive stacks using `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC. The focus here is **distinguishing controller unit tests from security integration tests**, identifying what infrastructure is missing when using `MockMvcBuilders.standaloneSetup(...)`, and designing checks that catch broken security configurations.

After this lesson, you will be able to:

1. Explain what `standaloneSetup` builds and what it **does not** build.
2. Identify why `with(user(...))`, `@WithMockUser`, `jwt()`, or `csrf()` do not turn a standalone test into a security integration test on their own.
3. Build `MockMvc` from a `WebApplicationContext` with `springSecurity()`, or use `@SpringBootTest` + `@AutoConfigureMockMvc`.
4. Write the **anonymous 401 / insufficient-role 403 / authorized 200** matrix on the same endpoint.
5. Distinguish CSRF 403 from authorization 403, and mapping 404 from access denial.
6. Diagnose `@WebMvcTest` slices, `addFilters = false`, misconfigured security chains, and missing method security.
7. Recognize the limits of mock authentication compared to real login/JWT/OAuth2/OIDC flows.
8. Add negative controls and test-discovery checks to CI to avoid false-positive results.

## 2. Two Kinds of MockMvc and Testing Boundaries

`MockMvc` simulates Servlet requests through Spring MVC **without starting a TCP server**. Yet how you construct the client determines which components participate in the test.

| Construction method | Components present | Do not assume automatically |
|---|---|---|
| `MockMvcBuilders.standaloneSetup(controller)` | Controller, MVC dispatcher, and resolvers/adapters needed for controller tests, with standalone config | Real application security filter chain, other beans/security configs, all Boot MVC customizations |
| `MockMvcBuilders.webAppContextSetup(wac)` | MVC infrastructure and beans in the test `WebApplicationContext` | That filters are attached unless the builder configures them properly |
| `webAppContextSetup(wac).apply(springSecurity())` | Spring web context **and** configured Spring Security test integration/filters | Real network/TLS/proxies; real JWT signature checks if using mocks |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Application context and Boot-auto-configured MockMvc, typically registering default filters | E2E over TCP HTTP; real tokens if only using `with(user(...))` |
| `@WebMvcTest` + `@AutoConfigureMockMvc` | MVC test slice, potentially with security auto-config depending on classpath/config | All custom application security, databases, services, and production-exact chains |
| `MockMvcBuilders.standaloneSetup(...).addFilters(...)` | Only the filters the test **explicitly registers** | Automatic equivalence to full application context or all production behavior |

Do not lump everything under the label "MockMvc test." Standalone tests are great for testing a controller's mappings, binding, validation, serialization, or exception handlers. However, if the goal is proving `SecurityFilterChain` blocks anonymous callers, the client must **execute the real filter chain**.

### 2.1. Request Flow With and Without Spring Security

```mermaid
flowchart LR
    A["Mock HTTP request"] --> B{"How is MockMvc configured?"}
    B -->|standalone controller-only| C["Test DispatcherServlet"]
    C --> D["Controller"]
    B -->|webAppContext + Security Filter| E["springSecurityFilterChain"]
    E --> F{"Authentication + Authorization?"}
    F -->|Invalid| G["401 / 403 / login redirect"]
    F -->|Allowed| H["DispatcherServlet"]
    H --> D
    D --> I["Response body/status"]
```

If the controller unconditionally returns `"private-pong"`, the top path in the diagram returns that payload to everyone unless you added a separate check. **Having no filter** does not mean "filters automatically treat everyone as authenticated"; rather, **the request never passed through a checkpoint**.

### 2.2. Adding Spring Security Dependencies Alone Is Not Enough

`spring-security-test` supplies request post-processors and integration helpers. Those helpers do not rebuild the entire security filter chain when the test explicitly constructs a controller-only standalone client. Likewise, having `spring-boot-starter-security` on the classpath does not make `standaloneSetup(new Controller())` use Spring Boot's `SecurityFilterChain`.

**Make boundaries explicit in test names:**

- `PingControllerMappingTest`: uses standalone, tests JSON/mapping.
- `PingAuthorizationMvcTest`: uses real context and filters, tests 401/403/200.
- `PingBearerTokenIntegrationTest`: sends real bearer tokens through the decoder in a separate integration test.

## 3. Common Symptoms When Standalone Lacks Security

| Symptom | Suspected cause | What to check |
|---|---|---|
| Anonymous private GET returns 200 | Security filters not running, or rule is `permitAll` | Client builder, filter chain, negative test on same path |
| `@WithMockUser` passes while anonymous also returns 200 | Mock identity does not prove request filters ran | Add anonymous control and compare |
| `with(user(...))` does not appear in `SecurityContextHolder` inside controller | Missing Spring Security test/filter support | Configure `springSecurity()` and web context |
| `@AuthenticationPrincipal` is `null` | Missing resolver/principal type or security context not wired | Principal type, argument resolver, filter chain |
| `with(jwt())` fails to supply `Jwt` in standalone handler | Mock helper needs proper integration | Use context + Spring Security; do not assume decoder ran |
| CSRF test without token still returns 200 | `CsrfFilter` not active or CSRF disabled | Run test with real filters and authorized user |
| `@PreAuthorize` has no effect | Service manually `new`-ed, self-invocation, or missing method-security proxy | Call Spring-managed bean and enable method security |
| 404 in standalone, 200 in app | Different routes, controller advice, custom MVC config | Compare mappings/context path, do not blame permissions |
| Unexpected 401/302 | HTTP Basic/bearer vs form/OAuth2 entry point | Check actual security config, do not guess from endpoint name |
| CI green while `permitAll` slipped in | Only tested authorized users | Add unauthenticated and under-privileged cases |

Note that `@WithMockUser` is not "broken" in standalone: it can still populate the **test thread's** mock security context via Spring Security Test's listener. However, some code seeing that context **does not prove the request-protecting filter chain ran**. Separate **mocked identity** from **HTTP filter authorization**.

## 4. A Sample Application with an Explicit Security Policy

Examples use Java 17+, Spring Boot 3, and Spring Security 6. Specific APIs can differ across versions; in real projects, use compatible dependencies managed by Spring Boot.

### 4.1. Dependencies

```kotlin
// build.gradle.kts - illustrative configuration
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

To test real Bearer JWT/OAuth2 Resource Servers in later sections, add the OAuth2 Resource Server starter and matching decoder/test signing keys; they are unnecessary for the main HTTP Basic example.

### 4.2. Controller That Does Not Check Authentication Itself

```java
record PingResponse(String message) {}

@RestController
class PingController {

    @GetMapping("/api/private/ping")
    PingResponse privatePing() {
        return new PingResponse("private-pong");
    }

    @GetMapping("/public/ping")
    PingResponse publicPing() {
        return new PingResponse("public-pong");
    }

    @PostMapping("/api/private/notes")
    ResponseEntity<PingResponse> createNote() {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new PingResponse("note-created"));
    }
}
```

The controller intentionally has no `if (isAuthenticated)`, does not access `SecurityContextHolder`, and has no `@PreAuthorize`. `SecurityFilterChain` itself must guard private paths. This design clearly reproduces a **false positive** if filters are omitted.

### 4.3. Servlet SecurityFilterChain

```java
@Configuration
@EnableWebSecurity
class PingSecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/public/ping")
                    .permitAll()
                .requestMatchers(
                    HttpMethod.GET, "/api/private/ping")
                    .hasRole("READER")
                .requestMatchers(
                    HttpMethod.POST, "/api/private/notes")
                    .hasRole("EDITOR")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            // Keep CSRF enabled so POST can be tested.
            .build();
    }
}
```

Key imports: `@Configuration`, `@EnableWebSecurity`, `@Bean`, `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`, `Customizer`, and `AbstractHttpConfigurer`.

The config intentionally uses an **HTTP Basic entry point** so anonymous access to private paths receives **401** instead of redirecting to form login. If a real app uses form/OAuth2 login, anonymous requests may receive **302**; assert according to the real entry point.

Note: `hasRole("READER")` checks authority `ROLE_READER`; `hasRole("EDITOR")` checks `ROLE_EDITOR`. CSRF remains enabled for POST; thus an Editor with the right role lacking a CSRF token gets 403.

## 5. Reproducing the Bug: standaloneSetup Makes "Authorized" Tests Pass Falsely

Create a **controller-only MVC** test class:

```java
class PingControllerStandaloneTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new PingController())
        .build();

    @Test
    void positiveTestPassesEvenWithoutSecurity()
            throws Exception {
        mvc.perform(get("/api/private/ping")
                .with(user("alice").roles("READER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.message")
                .value("private-pong"));
    }

    @Test
    void anonymousAlsoGetsPrivateDataWithoutFilters()
            throws Exception {
        mvc.perform(get("/api/private/ping"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.message")
                .value("private-pong"));
    }
}
```

These two tests **intentionally demonstrate the flaw**: both the authorized request and the anonymous request reach the controller. Getting 200 for anonymous is expected when **no Spring Security filters** exist in the standalone builder and the controller does not protect the path itself.

This is **not a valid authorization test**. It is a **negative demonstration** illustrating why a green test does not prove security. Never keep a test expecting anonymous 200 as a requirement for a private production endpoint.

### 5.1. Why Can't .with(user(...)) Rescue a Standalone Setup?

`SecurityMockMvcRequestPostProcessors.user(...)` is tasked with **attaching a mock authentication to the request under Spring Security Test**, not constructing `FilterChainProxy` along with `SecurityContextHolderFilter`, `AuthorizationFilter`, and required filters.

Without security filters, `anonymous` requests are never blocked. Therefore, a controller that does not inspect the principal returns normal output whether or not you call `with(user(...))`.

If the controller reads `@AuthenticationPrincipal` or `SecurityContextHolder`, exact effects depend on installed argument resolvers/listeners and infrastructure. A missing principal might produce `null` or 500; **never treat throwing an exception as a substitute for policy-accurate 401/403**.

### 5.2. A Test Can See a User Yet Still Have No Authorization

Suppose you write a test with `@WithMockUser(username = "alice")`. Spring Security Test's listener can populate `SecurityContext` for the test method. A service called directly on the test thread may see Alice. Yet at the same time, `standaloneSetup` has no authorization filter guarding `GET /api/private/ping`.

The accurate conclusion is:

- **Mock principal data exists** in test scope.
- **It is NOT proven** that anonymous callers are blocked over HTTP.
- **It is NOT proven** that production filter chains, CSRF, or session policies apply.

A security test must observe behavior with **at least one unauthorized request** against the same endpoint.

## 6. Preferred Fix: @SpringBootTest + @AutoConfigureMockMvc

In Spring Boot, the concise way to test a Servlet security chain at integration level is:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class PingAuthorizationMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadPrivatePing() throws Exception {
        mvc.perform(get("/api/private/ping"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void userWithoutReaderRoleIsForbidden() throws Exception {
        mvc.perform(get("/api/private/ping")
                .with(user("bob").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void readerCanReadPrivatePing() throws Exception {
        mvc.perform(get("/api/private/ping")
                .with(user("alice").roles("READER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.message")
                .value("private-pong"));
    }

    @Test
    void publicPingRemainsPublic() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.message")
                .value("public-pong"));
    }
}
```

To run this example, the test context must load `PingController` and `PingSecurityConfig`. `@AutoConfigureMockMvc` registers filters from the application context by default (`addFilters = true`). If actual configuration changed that, inspect it.

| Request on same endpoint | Authentication | Permission | Expected |
|---|---|---|---|
| Anonymous GET `/api/private/ping` | None | None | **401** |
| Bob GET `/api/private/ping` | `ROLE_USER` | Lacks `ROLE_READER` | **403** |
| Alice GET `/api/private/ping` | `ROLE_READER` | Sufficient | **200** + right body |
| Anonymous GET `/public/ping` | None | `permitAll` rule | **200** |

**Having all three cases on the same URI/method** is a vital safeguard against false positives: if the rule becomes `permitAll` or filters are turned off, anonymous and under-privileged cases turn red.

### 6.1. @WithMockUser Is Fine Too, Provided You Keep Negative Controls

```java
@Test
@WithMockUser(username = "alice", roles = "READER")
void annotatedUserCanRead() throws Exception {
    mvc.perform(get("/api/private/ping"))
        .andExpect(status().isOk());
}
```

`@WithMockUser` is convenient when a test uses a single persona. With multiple personas in the same class, per-request `with(user(...))` is often clearer. **Annotations do not replace the filter chain**; you still need anonymous and insufficient-role tests.

### 6.2. Testing CSRF Separately on POST

Assuming Editor has `ROLE_EDITOR`, the checks are:

```java
@Test
void editorWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/private/notes")
            .with(user("alice").roles("EDITOR")))
        .andExpect(status().isForbidden());
}

@Test
void editorWithCsrfCanCreateNote() throws Exception {
    mvc.perform(post("/api/private/notes")
            .with(user("alice").roles("EDITOR"))
            .with(csrf()))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.message")
            .value("note-created"));
}

@Test
void ordinaryUserWithCsrfIsStillForbidden()
        throws Exception {
    mvc.perform(post("/api/private/notes")
            .with(user("bob").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

If you only run tests with `with(csrf())` expecting `201`, tests still stay green if `CsrfFilter` is turned off. The authorized case **without CSRF** catches a missing filter. Conversely, the under-privileged case **with CSRF** proves 403 came from authorization, not CSRF.

These tests fit our **Servlet with CSRF enabled** example. Stateless Bearer APIs without cookies/sessions may configure CSRF differently per threat model; do not copy expectations verbatim if a project has a different policy.

## 7. Building MockMvc Manually with WebApplicationContext and springSecurity()

If not using `@AutoConfigureMockMvc`, build from the real Spring `WebApplicationContext`:

```java
@SpringBootTest
class ManualWebAppContextSecurityTest {

    @Autowired
    WebApplicationContext context;

    private MockMvc mvc;

    @BeforeEach
    void setUp() {
        mvc = MockMvcBuilders
            .webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void unauthenticatedRequestIsBlocked() throws Exception {
        mvc.perform(get("/api/private/ping"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readerCanAccess() throws Exception {
        mvc.perform(get("/api/private/ping")
                .with(user("alice").roles("READER")))
            .andExpect(status().isOk());
    }
}
```

`springSecurity()` is a static method from `org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers`. It wires Spring Security filters and request post-processor support into MockMvc.

**Key point:** `webAppContextSetup(context)` builds MockMvc around the application context; `apply(springSecurity())` connects the context's Spring Security infrastructure to request handling. This is far clearer than `standaloneSetup` when testing real HTTP protection.

### 7.1. When Can You Explicitly Attach a Filter to Standalone?

If you have a special need to keep a standalone controller yet test a separately built filter, the builder can accept specified filters or a `springSecurity(Filter)` configurer matching your version:

```java
// Illustrative example when the test actually holds a FilterChainProxy
// obtained from a configured Spring test context.
MockMvc standaloneWithSecurity = MockMvcBuilders
    .standaloneSetup(new PingController())
    .apply(springSecurity(filterChainProxy))
    .build();
```

Here `filterChainProxy` must be a **real `FilterChainProxy` containing applicable `SecurityFilterChain`s**, not a dummy pass-through filter. The `springSecurity(Filter)` overload attaches the supplied filter to MockMvc; it does not auto-create MVC configurations or missing application beans.

Remaining limitations:

- Standalone still lacks full beans, MVC customizations, and proxy/method-security config unless you supply them explicitly.
- Custom argument resolvers, controller advice, bean validation, view resolvers, or handler mappings may differ from production.
- An existing filter chain may reference beans, matchers, and servlet paths that depend on the application context.
- A standalone test with well-configured filters can be a **useful filter integration test**, yet is not automatically a **full application security regression test**.

For this lesson's goals, **prefer `webAppContextSetup(...).apply(springSecurity())` or Boot autoconfiguration**. Never promote a controller-only test to a "security test" merely by adding `@WithMockUser`.

## 8. @WebMvcTest: May Include Security, but Is It Your App's Real Security?

`@WebMvcTest` loads only part of the application context (an MVC slice). Depending on version, classpath, auto-configuration, and imported beans, Spring Security may **be integrated into the slice**, yet **your project's custom `SecurityFilterChain` is not guaranteed to load automatically**.

Common scenarios:

1. The slice gets a default security chain, so anonymous gets 401/302 yet roles/matchers **differ from production**.
2. The slice omits the custom `SecurityFilterChain` while the test assumes it verified `hasRole("READER")`.
3. The slice mocks controller dependencies, removing Spring bean proxies needed for service-level `@PreAuthorize`.
4. Tests disable filters to work around setup errors, rendering all negative controls useless.

Example when wanting the slice to enforce the real policy:

```java
@WebMvcTest(PingController.class)
@Import(PingSecurityConfig.class)
class PingControllerSecuritySliceTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousIsUnauthorized() throws Exception {
        mvc.perform(get("/api/private/ping"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readerCanRead() throws Exception {
        mvc.perform(get("/api/private/ping")
                .with(user("alice").roles("READER")))
            .andExpect(status().isOk());
    }
}
```

This slice test requires the imported config to build the filter chain and its dependencies; our simple HTTP Basic example has few dependencies. If the real chain depends on `JwtDecoder`, repositories, or custom authentication providers, supply appropriate test beans/overrides rather than "patching" with `permitAll`.

**Rule:** `@WebMvcTest` fits when you want a controlled slice. When you need to verify multiple chains, method security, data isolation, filters, and production-like configuration, `@SpringBootTest + @AutoConfigureMockMvc` usually delivers more complete proof.

## 9. Differences Between with(user), @WithMockUser, and httpBasic

| Tool | How it works in tests | What it does NOT prove |
|---|---|---|
| `with(user("alice").roles("READER"))` | Attaches mock authentication to Servlet request via Spring Security Test | Correct password, `AuthenticationManager` verifying credentials |
| `@WithMockUser(...)` | Spring Security Test listener sets mock `SecurityContext` for the test | Request went through filter chain, real HTTP login |
| `with(authentication(auth))` | Attaches a test-constructed `Authentication` object | `AuthenticationProvider` validated input |
| `with(jwt())` | Builds mock `JwtAuthenticationToken` for the request | Signature/issuer/audience/expiry/JWKS verified by decoder |
| `httpBasic("user","password")` | Sends Basic Authorization header on mock request | Success, unless the test's provider/`UserDetailsService` actually handles it |
| `with(csrf())` | Attaches test CSRF token matching Spring Security mechanics | Browser completed full real token/cookie flow |
| `with(oauth2Login())` / `with(oidcLogin())` | Constructs post-login OAuth2/OIDC principal | Authorization Code callback, state, nonce, ID Token validation |

An `@WithMockUser` test can verify authorization rules quickly and accurately **when the filter chain is running**. When verifying login or a resource server decoder, write separate tests with **real credentials on the request**. Do not treat scope differences as helper bugs.

### 9.1. Tests Sending Real HTTP Basic Must Configure a Test User

In our controller and security config above, `.httpBasic(...)` enables Basic authentication. Yet for a request like the following to return 200, the app needs an **`AuthenticationProvider`/`UserDetailsService` and password encoder** accepting the test user:

```java
mvc.perform(get("/api/private/ping")
        .with(httpBasic("alice", "test-password")))
    .andExpect(status().isOk());
```

Without a configured `alice` user and matching password in the test config, the result is typically 401; that is not evidence that `hasRole` is broken. Separate **real login credential** tests from **authorization with mock authentication** tests.

### 9.2. JWT, OAuth2, and OIDC Share the Same Misdiagnosis Risk

A controller accepting `@AuthenticationPrincipal Jwt` can receive `null` when a test uses `@WithMockUser`, because a `UserDetails` principal is not a `Jwt`. Conversely, using `with(jwt())` on a properly security-wired MockMvc lets controller tests read JWT claims without real signatures.

Similarly, `oauth2Login()` and `oidcLogin()` construct a post-login user without triggering an Authorization Server redirect or checking `state`/`nonce`. If a test uses standalone without filters, swapping mock login helpers **does not** fix a missing security chain.

## 10. FilterChainProxy Being Present Does Not Guarantee Requests Are Protected

Even when using a web context, a filter chain may **be running with the wrong policy**.

Example accidentally opening an endpoint:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/private/**")
        .hasRole("READER")
    .anyRequest().denyAll()
)
```

`GET /api/private/ping` is permitted immediately by the preceding `/api/**` matcher. An authorized Alice test still stays green; an anonymous test is needed to catch the bug.

Or the app has multiple `SecurityFilterChain`s, and an `@Order(1)` chain with `permitAll` matches `/api/**` ahead of an `@Order(2)` chain holding the protective rule. Spring Security selects the **first matching chain** for a request; it does not run all chains and merge authorization decisions.

### 10.1. Diagnosing FilterChainProxy in the Test Context

You can inspect the bean:

```java
@Autowired
@Qualifier("springSecurityFilterChain")
FilterChainProxy filterChainProxy;

@Test
void filterChainExists() {
    assertThat(filterChainProxy.getFilterChains())
        .isNotEmpty();
}
```

This is a **diagnostic aid**, not proof that policies work: the chain might hold `AuthorizationFilter` with a `permitAll` rule, or requests might match no chain.

Illustrative chain-selection check:

```java
MockHttpServletRequest request =
    new MockHttpServletRequest(
        "GET", "/api/private/ping");
request.setServletPath("/api/private/ping");

SecurityFilterChain selected =
    filterChainProxy.getFilterChains().stream()
        .filter(chain -> chain.matches(request))
        .findFirst()
        .orElseThrow();

assertThat(selected.getFilters()).isNotEmpty();
```

Match `contextPath`, `servletPath`, `pathInfo`, and MVC matchers accurately for your app. With `MvcRequestMatcher` or complex path patterns, a manually constructed `MockHttpServletRequest` may not reflect everything `DispatcherServlet` receives. **Negative controls via MockMvc on real URIs remain the decisive test.**

### 10.2. Test Logging to Observe the Security Chain

In a test profile, you can temporarily enable logging:

```properties
logging.level.org.springframework.security=DEBUG
```

Look for evidence of Spring Security handling the request, selecting a chain, or rejecting authentication/authorization. Cross-check logs against the URI/method and actual exceptions. Not seeing a log line is **not sufficient** to conclude filters are absent, as loggers/handlers vary; combine checks of builders, bean/filter registration, and responses.

Never turn on uncontrolled security debug logging in production and write raw access tokens, Basic headers, cookies, client secrets, or personal data into logs. When using security debug mode, weigh sensitive-data exposure and keep it confined to test environments.

## 11. MockMvc Without Security Due to @AutoConfigureMockMvc(addFilters = false)

Spring Boot allows:

```java
@AutoConfigureMockMvc(addFilters = false)
```

This option intentionally **omits registering filter beans** from the application context into MockMvc. It can fit pure controller tests yet is **unsuitable** when tests intend to prove Spring Security checks requests.

If a security test suite already exists and someone switches to `addFilters = false` to work around setup errors, the consequences are clear:

- Anonymous private GET returns 200 instead of 401.
- Under-privileged user returns 200 instead of 403.
- POST without CSRF returns 201 instead of 403.
- Positive tests with authorized users still PASS.

That is why both positive and negative tests are needed on the same endpoint rather than just inspecting annotations.

**Fix:** find why the full-context test failed (missing bean, encoder, mocked dependency, custom config) and fix the test context properly rather than disabling filters to "turn green."

## 12. False Positives in CSRF and Method Security

### 12.1. A POST Returning 403 Is Not Necessarily Missing a Role

In Spring MVC, `CsrfFilter` can reject a POST missing a CSRF token **before** authorization matchers check roles. Thus, a test written solely as:

```java
mvc.perform(post("/api/private/notes")
        .with(user("bob").roles("USER")))
    .andExpect(status().isForbidden());
```

does not prove Bob was denied for lacking `ROLE_EDITOR`. Even if the role restriction is deleted, the request can still return 403 due to CSRF.

To test authorization:

```java
mvc.perform(post("/api/private/notes")
        .with(user("bob").roles("USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

To test CSRF:

```java
mvc.perform(post("/api/private/notes")
        .with(user("alice").roles("EDITOR")))
    .andExpect(status().isForbidden());
```

Both tests expect 403, yet **different preconditions** let them verify two distinct layers.

### 12.2. @PreAuthorize Can Lose Effect Even When HTTP Filters Exist

Suppose a service is:

```java
@Service
class ProtectedReportService {

    @PreAuthorize("hasRole('READER')")
    public String report() {
        return "private-service-data";
    }
}
```

For the annotation to execute in Servlet, the app must enable `@EnableMethodSecurity` and call the method through a **Spring-managed proxy**. A standalone test instantiating `new ProtectedReportService()` has no AOP proxy; calling `report()` returning data to everyone is completely possible.

A properly scoped service test:

```java
@SpringBootTest
class MethodSecurityTest {

    @Autowired
    ProtectedReportService service;

    @Test
    @WithMockUser(roles = "READER")
    void readerAllowed() {
        assertThat(service.report())
            .isEqualTo("private-service-data");
    }

    @Test
    @WithMockUser(roles = "USER")
    void readerRequired() {
        assertThatThrownBy(service::report)
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

Condition: `@EnableMethodSecurity` must be present in the test context and the service bean must actually be proxied. If Bob still receives `"private-service-data"`, do not immediately blame HTTP filters; inspect **method-security configuration** and proxy calls.

### 12.3. Controller-Only Tests Must Not "Borrow" a 403 from Another Handler

A controller-only test with `@ControllerAdvice` converting every `IllegalStateException` into 403 may get 403 when the principal is null even though authorization never ran. Do not treat any arbitrary 403 as proof of role checks; know **which filter/interceptor** generated the response and pair with a positive control using an authorized user.

## 13. Analyzing 401, 403, 302, and 404 in a MockMvc Test

| Result | Valid possibility | How to rule out false positives |
|---|---|---|
| 401 for anonymous | HTTP Basic/Bearer entry point rejects | Reader must access the same URI; confirm real rule/chain |
| 403 for under-privileged user | `AuthorizationFilter`/method security rejects | Authentication present and, for POST, valid CSRF supplied |
| 403 for POST missing CSRF | `CsrfFilter` active | User authorized; same POST with CSRF must succeed |
| 302 for anonymous | Form/OAuth2 login entry point | Assert `Location` points to expected login flow, not just 3xx |
| 404 for anonymous | Route missing or object-hiding logic | Positive control confirms route/resource exists |
| 200 for reader | Controller works and valid user permitted | Anonymous and under-privileged users must be blocked |
| 200 for anonymous | Public endpoint or missing authorization | Verify private/public contract, rules/chains, filters |
| 500/null principal | Wrong principal type, missing resolver, controller bug | Do not interpret as "unauthorized blocked" |

**Principle:** Without both an allowed case **and** a denied case on the same path/method, a test risks checking the wrong route, wrong cause, or wrong infrastructure.

### 13.1. Positive Controls Prevent 404 from Misleading You

An anonymous test getting 404 might pass if someone asserts "status is not 200." Yet if the test URI misspelled `/api/private/pingg`, the outcome says nothing about `/api/private/ping`. Always verify an authorized user receives the expected body at the exact protected URI.

### 13.2. When Browsers Use Form/OAuth2 Login

If the security config uses `formLogin()` or `oauth2Login()` instead of HTTP Basic, anonymous callers may be redirected. In that case:

```java
mvc.perform(get("/api/private/ping"))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string(
        HttpHeaders.LOCATION,
        containsString("/login")));
```

This is valid when the app's **real contract** redirects to `/login`. With OAuth2 Login, the redirect location may be `/oauth2/authorization/{registrationId}` or another route. Never change a 401 test to 302 just to pass without checking the login config.

## 14. Step-by-Step Diagnosis When a Security Test Unexpectedly Returns 200

Suppose `anonymousCannotReadPrivatePing()` expects 401 yet gets 200. Follow this order:

1. **Verify endpoint:** Confirm the controller maps `GET /api/private/ping`; positive control reader returns `private-pong`.
2. **Check builder:** Does the test use `standaloneSetup`, `webAppContextSetup`, Boot auto-config, or a controller-only slice?
3. **Check filter registration:** Is `@AutoConfigureMockMvc(addFilters = false)`, filterless `MockMvcBuilders.standaloneSetup(...)`, or a custom builder missing `springSecurity()` used?
4. **Check application context:** Do `SecurityFilterChain`/`FilterChainProxy` have the right beans and configuration?
5. **Check chain selection:** With multiple chains, which chain did `securityMatcher` and `@Order` pick?
6. **Check authorization rules:** Does `permitAll` or a broad pattern match ahead of `hasRole("READER")`?
7. **Check test identity:** Is there a class-level `@WithMockUser`, a global default request with `user("admin")`, or an uncleaned `SecurityContext` from an earlier test?
8. **Check method security:** If policy lives in `@PreAuthorize`, is the bean proxied with `@EnableMethodSecurity` active?
9. **Check exception handling:** Do 401/403/302/404 come from security or from another controller/advice?
10. **Cross-check with live HTTP when needed:** If an issue happens only with proxies/Servlet mappings or JWT decoders, test real HTTP on `RANDOM_PORT`.

Avoid workarounds like adding `permitAll`, disabling CSRF, or dropping filters to "solve" a test; those changes worsen vulnerabilities.

## 15. Building a Mandatory Regression Matrix for Private Endpoints

A safe test suite has more than one happy path. Use this matrix:

| Case | URI/method | Identity | CSRF | Expected |
|---|---|---|---|---|
| A1 | GET `/api/private/ping` | Anonymous | Not needed for GET | 401 |
| A2 | GET `/api/private/ping` | Bob `ROLE_USER` | Not needed | 403 |
| A3 | GET `/api/private/ping` | Alice `ROLE_READER` | Not needed | 200 + `private-pong` |
| A4 | GET `/public/ping` | Anonymous | Not needed | 200 |
| B1 | POST `/api/private/notes` | Editor `ROLE_EDITOR` | Missing | 403 (CSRF) |
| B2 | POST `/api/private/notes` | Editor `ROLE_EDITOR` | Present | 201 |
| B3 | POST `/api/private/notes` | User `ROLE_USER` | Present | 403 (authorization) |
| C1 | Private GET same URI | Anonymous, filters temporarily off | Not needed | **Must turn test A1 red** |
| C2 | Private GET same URI | Under-privileged user, rule temporarily `permitAll` | Not needed | **Must turn test A2 red** |

Cases C1/C2 are **intentional mutation checks**, not policies to keep in the codebase. They verify the **detection power** of your suite.

### 15.1. Mutation Check: Temporarily Remove Filters, Tests Must Turn Red

On a separate test branch, change the annotation:

```java
@AutoConfigureMockMvc(addFilters = false)
```

Expectation: A1 and A2 **FAIL**, while A3 may still PASS because the controller does not check permissions itself. After confirming, restore the filter-enabled config.

### 15.2. Mutation Check: Temporarily Open Endpoint, Tests Must Turn Red

Temporarily change the rule:

```java
.requestMatchers(
    HttpMethod.GET, "/api/private/ping")
.permitAll()
```

Expectation: A1/A2 **FAIL** even though filters still exist; A3 may PASS. This proves **checking that filter beans exist** cannot substitute for negative controls.

### 15.3. When Tests Stay Green Despite Intentionally Dropping Permissions

If both A1 and A2 remain green after mutation, investigate:

- Did the test actually hit the exact URI/method you changed?
- Is another chain protecting the route so the mutation didn't touch the selected chain?
- Did the test expect 403 yet get blocked by CSRF or another handler?
- Is a class-level `@WithMockUser` or test fixture granting default permissions?
- Did CI actually execute those cases?
- Did the test assert `status().isOk()` on a different request instead of the target request's response?

A mutation that never reached the target route does not prove the suite is weak; it may have edited the wrong layer. Confirm the mutation actually opened access to interpret results accurately.

## 16. Relation to Reactive WebFlux: Similar Mistake, Different Tools

`MockMvc` is for **Servlet Spring MVC**. In WebFlux, `WebTestClient` offers different binding modes:

- `bindToController(controller)`: focuses on the controller; does not automatically guarantee production `SecurityWebFilterChain` is present.
- `bindToApplicationContext(context).apply(springSecurity())`: attaches Reactive security infrastructure from the test context.
- Spring Boot `@AutoConfigureWebTestClient` in a Reactive test context: can run through the app's security filters when context and auto-config align.
- `bindToServer()`: sends real HTTP; in-JVM test mock authentication does not automatically cross TCP.

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` here must be imported from **`SecurityMockServerConfigurers`**, not `SecurityMockMvcConfigurers`.

Reactive example:

```java
@Test
void anonymousMustNotReadReactivePrivateEndpoint() {
    client.get()
        .uri("/api/private/ping")
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void readerCanReadReactivePrivateEndpoint() {
    client.mutateWith(mockUser("alice").roles("READER"))
        .get()
        .uri("/api/private/ping")
        .exchange()
        .expectStatus().isOk();
}
```

Both Reactive tests assume the app defines a corresponding `SecurityWebFilterChain` using an HTTP Basic/bearer entry point for private URLs and a compatible Reactive controller. Do not reuse the Servlet `PingSecurityConfig` from earlier assuming WebFlux understands `HttpSecurity`.

Without a reactive security chain, the reader 200 test can likewise be a false positive. Thus, **anonymous/insufficient-role** cases are just as essential in WebFlux as in Servlet.

## 17. JWT/OAuth2/OIDC Tests Do Not Fix a Missing Security Chain

Some projects replace `with(user(...))` with `with(jwt())`, `oauth2Login()`, or `oidcLogin()` when adopting Resource Server or OAuth2 Client. Those helpers serve the right target, yet **do not alter the rule**:

| Test type | Helper | What is mocked | What must be added |
|---|---|---|---|
| Servlet role | `@WithMockUser` / `with(user(...))` | Username, roles, authentication | MockMvc with filter chain + negative tests |
| Servlet JWT | `with(jwt())` | `JwtAuthenticationToken`, claims/authorities | Run chain, test signed bearer through decoder if needed |
| Servlet OAuth2 Login | `with(oauth2Login())` | Authenticated `OAuth2User` | Test redirect/callback/state separately |
| Servlet OIDC Login | `with(oidcLogin())` | Mocked `OidcUser`/ID Token/UserInfo | Test ID Token validation/nonce/issuer separately |
| Reactive JWT | `mutateWith(mockJwt())` | Authentication in mock WebFlux exchange | Test `SecurityWebFilterChain` and real decoder separately |
| Reactive OAuth2/OIDC | `mockOAuth2Login()` / `mockOidcLogin()` | Logged-in principal | Do not conclude the protocol executed |

If a controller requires `@AuthenticationPrincipal Jwt`, `@WithMockUser` supplies the **wrong principal type**. Still, switching to `jwt()` on a filterless standalone setup **does not prove bearer-token authentication**. Separate two questions:

1. Does the mocked authentication have the right type and claims for the controller?
2. Does the filter chain actually block unauthorized requests?

For real JWTs, add tests sending `Authorization: Bearer <signed-test-token>` with a `JwtDecoder` trusting the test key. For real OAuth2/OIDC, test redirects, callbacks, `state`/`nonce`, code exchange, and validation; those sit outside simple `standaloneSetup`.

## 18. CI: Do Not Let Builds Pass Because Only Controller Tests Ran

CI may run `./gradlew test` and report SUCCESS while security regression tests sit in another source set, are excluded by tags, or are disabled. A green suite of controller-only `standaloneSetup` tests is **not enough** to declare HTTP protection policies working.

### 18.1. Grouping Tests by Goal

| Group | How it runs | What it can claim |
|---|---|---|
| `controller-unit` | Standalone MockMvc | MVC binding/serialization/controller advice loaded |
| `security-http` | Full/Slice context + Security filter | 401/403/200 per tested matchers/chains |
| `security-method` | Spring-managed bean + method interceptor | `@PreAuthorize`/`@PostAuthorize` enforced |
| `security-csrf` | CSRF enabled, positive + negative token cases | POST missing/invalid token rejected per policy |
| `security-token` | Real signed JWT/HTTP Basic/login in test environment | Corresponding `AuthenticationManager`/`JwtDecoder`/flow |
| `security-live-http` | `RANDOM_PORT`, credentials over HTTP | Requests cross TCP server, filters, and HTTP behavior |
| `security-object` | Database fixtures with proper tenant/owner | Object-level permissions and no data leakage |

These labels are grouping suggestions, not automatic Gradle tasks. If a project uses a separate `integrationTest` task, the pipeline must invoke it explicitly.

### 18.2. Three Things CI Must Verify

1. **Endpoint protection test cases** actually execute: anonymous, insufficient authority, sufficient authority, and CSRF where applicable.
2. **Real assertion outcomes** occur—not skipped via `@Disabled`, tag exclusions, `continue-on-error`, or scripts ignoring exit codes.
3. JUnit/Gradle reports exist to investigate whenever a denied case suddenly becomes 200.

When environment errors occur (e.g., test DB, mock IdP, or container unavailable), distinguish **BLOCKED/INCONCLUSIVE** from **application FAIL**; never record PASS if tests did not run.

### 18.3. Check Test Names to Know Scope

A name like `controllerReturnsPrivatePing()` should not be read as "security protects the endpoint." Names like `anonymousCannotReadPrivatePing()`, `userWithoutReaderRoleIsForbidden()`, and `readerCanReadPrivatePing()` accurately express the protected behavior.

A review policy should require every new endpoint carrying private data to include **at least one unauthorized case**. Whenever filters, roles, or matchers change, re-run security regression tests before merging.

## 19. Lab Exercise: From Broken Standalone Test to Trustworthy Security Test

Using the `PingController` and `PingSecurityConfig` introduced earlier, execute step by step:

1. Construct `MockMvcBuilders.standaloneSetup(new PingController())`.
2. Send GET `/api/private/ping` with Alice `ROLE_READER`; observe 200.
3. Send the same URI anonymously; observe 200 as well, and explain why the first test is a security false positive.
4. Switch to `@SpringBootTest + @AutoConfigureMockMvc` or `webAppContextSetup(...).apply(springSecurity())`.
5. Test the same endpoint: anonymous 401, Bob `ROLE_USER` 403, Alice `ROLE_READER` 200 with right body.
6. Use `@WithMockUser` for one reader case; point out the annotation's scope limits.
7. Test POST `/api/private/notes`: Editor without CSRF → 403; Editor with CSRF → 201; Bob with CSRF lacking role → 403.
8. Use `@WebMvcTest(PingController.class)` importing the exact security config to compare against full context.
9. Temporarily try `@AutoConfigureMockMvc(addFilters = false)` on a scratch branch; confirm denial cases turn red.
10. Temporarily set `permitAll` on the private GET rule on a scratch branch; confirm anonymous and insufficient-role tests turn red.
11. If policy moves into `@PreAuthorize`, test the service through its Spring proxy and check what happens without `@EnableMethodSecurity`.
12. Write a Reactive control example with `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`.
13. Place `standaloneSetup` MockMvc in the controller-tests group and full-context tests in the CI security regression group.
14. If the app accepts JWT/OAuth2/OIDC, add separate real credential/token/flow tests instead of concluding from mocks alone.

### 19.1. Quick Troubleshooting Checklist

- [ ] Know whether MockMvc uses `standaloneSetup`, `webAppContextSetup`, or Boot autoconfig.
- [ ] Security tests actually load the real `SecurityFilterChain` or `FilterChainProxy`.
- [ ] `@AutoConfigureMockMvc(addFilters = false)` is absent from suites verifying filters.
- [ ] `springSecurity()` is applied properly when building MockMvc manually from a web context.
- [ ] Anonymous requests are blocked on the exact private URI/method.
- [ ] Authenticated users lacking permissions are also blocked.
- [ ] Authorized users reach the right resource rather than hitting 404 from a typoed route.
- [ ] CSRF is tested independently from roles when cookie/session-backed POST/PUT/PATCH/DELETE exist.
- [ ] `@WithMockUser`, `with(user(...))`, or `jwt()` matches the principal type the controller expects.
- [ ] Mocked OAuth2/OIDC tests are not mistaken for real login/validation checks.
- [ ] Method security executes through a bean proxy, not an object created via `new`.
- [ ] Tests turn red if filters are temporarily disabled or private rules switched to `permitAll`.
- [ ] CI runs negative tests properly and preserves verifiable results.

**Completion criteria:** You can distinguish a `MockMvcBuilders.standaloneSetup(...)` test that proves only **controller behavior** from a test running the **real Spring Security filter chain**. A private endpoint is considered verified only when **authorized users are allowed**, **anonymous callers are denied**, and **authenticated under-privileged users are denied** on the exact URI/method. Add CSRF and method-security checks as needed, and avoid using `@WithMockUser`/JWT/OAuth2/OIDC mocks to mask missing filters. The regression suite must catch both bad changes: **removing filters** and **making private endpoints `permitAll`**.
