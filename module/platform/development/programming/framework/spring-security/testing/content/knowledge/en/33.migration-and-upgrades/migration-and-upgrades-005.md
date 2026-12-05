# Comparing Matchers and Path Handling After Upgrades

## 1. Why can a Spring Security upgrade alter HTTP access rules?

Before an upgrade, an application might protect its API with this configuration:

```java
// Legacy API example, used for recognition during migration.
http.authorizeRequests()
    .antMatchers("/api/admin/**").hasRole("ADMIN")
    .antMatchers("/public/**").permitAll()
    .anyRequest().authenticated();
```

After switching to the modern Spring Security 6 configuration API, a developer might replace it with:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .requestMatchers("/public/**").permitAll()
    .anyRequest().authenticated()
);
```

On the surface, the two configurations look equivalent. However, **you must not conclude every request will produce the same outcome merely because the pattern strings look identical**. The choice of `RequestMatcher` implementation, Spring MVC rules, Servlet mappings, context paths, rule ordering, and security filter chain ordering can change how a URL matches policy. Subtle differences around trailing slashes, encoded paths, or HTTP methods can even leave an endpoint misprotected or unintentionally public.

This topic belongs to the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module. In this module, learners use `spring-security-test` to verify authentication, authorization, and HTTP protection across **Servlet** and **Reactive** stacks, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC helpers. This lesson establishes how to **compare paths and matchers before and after an upgrade via HTTP behavior**, rather than merely fixing compile errors.

After this lesson, you will be able to:

- Distinguish `securityMatcher(...)` (scope of a filter chain) from `requestMatchers(...)` (authorization rules inside a chain).
- Understand the differences between Ant-style matching, MVC-aware matching, and path pattern matching; know when to choose an explicit matcher.
- Determine the impact of `contextPath`, `servletPath`, proxy prefixes, and `DispatcherServlet` mappings.
- Build test matrices covering anonymous, insufficient-permission, and authorized users on the **same URI/method** before and after migration.
- Check trailing slashes, HTTP methods, version prefixes, encoded paths, dispatcher types, and multiple filter chains without making unfounded assumptions.
- Prevent false-green tests where an "authorized 200" test passes even though filters were dropped or a route became `permitAll`.
- Organize a regression suite and criteria for promoting an upgrade to CI/release.

## 2. Changes to identify during migration

### 2.1. A new configuration API does not mean every pattern retains old semantics

In modern Spring Security lines, `authorizeHttpRequests(...)` is the standard way to configure authorization instead of the legacy `authorizeRequests(...)` API. Legacy helpers such as `antMatchers(...)` and `mvcMatchers(...)` are no longer invoked with the same syntax on `authorizeHttpRequests`; they are typically replaced with `requestMatchers(...)` or an explicit `RequestMatcher`.

Key items to review:

| Before upgrade | After upgrade | What must be verified |
|---|---|---|
| `authorizeRequests()` | `authorizeHttpRequests(...)` | Authorization manager, rule order, and allow/deny outcomes |
| `antMatchers("/api/**")` | `requestMatchers("/api/**")` or explicit matcher | Actual matcher type and path semantics |
| `mvcMatchers("/api/**")` | Appropriate MVC-aware `RequestMatcher` | Is `HandlerMappingIntrospector` present and Servlet mapping accurate? |
| `antMatcher(...)` scoping all of `HttpSecurity` | `securityMatcher(...)` | Which chain applies to actual URIs |
| `WebSecurityConfigurerAdapter` | `SecurityFilterChain` bean | Number of chains, `@Order`, and fallback |
| `permitAll()` for public endpoints | Still `permitAll()` | Does the public pattern inadvertently cover sensitive APIs? |
| Trailing slash matching from legacy habits | Depends on current parser/matcher and MVC config | Do `/resource` and `/resource/` behave consistently? |
| Testing only `@WithMockUser` on valid URLs | MockMvc/WebTestClient testing both allow and deny | Are security filters actually running? |

**Version boundary note:** Which matcher Spring Security selects from the `String`-accepting overload can depend on the **Spring Security version**, MVC environment, and active configuration. Do not adopt a blanket rule like "`requestMatchers(String)` is always an Ant matcher" or "always an MVC matcher" for all current and future versions. During migration, verify actual dependencies and select an explicit matcher whenever the distinction affects security.

### 2.2. SecurityFilterChain bean replacing adapter configuration

A modern Servlet bean configuration:

```java
@Configuration
@EnableWebSecurity
class ApiSecurity {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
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

This illustrative configuration targets a stateless API using Bearer JWTs; do not disable CSRF out of habit if your application uses browser cookies/sessions.

Relevant imports: `@Configuration`, `@Bean`, `@EnableWebSecurity`, `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`, `Customizer`, `SessionCreationPolicy`, and `AbstractHttpConfigurer`.

## 3. Three path layers that must be understood separately

When handling a Servlet request, there can be:

- **Browser URL:** e.g., `https://app.example.test/portal/app/api/reports/42`.
- **`contextPath`:** e.g., `/portal` when the application is deployed under a context root.
- **`servletPath` and `pathInfo`:** depends on whether `DispatcherServlet` is mapped at `/`, `/app/*`, or another path.
- **Path seen by the controller:** e.g., `/api/reports/42` per Servlet/MVC configuration.
- **Path used by the matcher:** depends on the matcher and MVC integration level—do not infer it from the raw URL.

```text
External URL:
  https://app.example.test/portal/app/api/reports/42
                                |---- path -----|

Example with a /app/* Servlet mapping:
  contextPath  = /portal
  servletPath  = /app
  pathInfo     = /api/reports/42

MVC mapping:
  @GetMapping("/api/reports/{id}")
```

The parts above represent just **one specific mapping example**. If `DispatcherServlet` is mapped at `/`, `servletPath`/`pathInfo` will differ. A reverse proxy can also prepend or strip prefixes before requests reach the application. A test setting the wrong `servletPath` may return 404 even when the URL sent by production clients is valid.

### 3.1. Why do similar-looking paths yield different matcher results?

Suppose you want to protect all `GET /api/reports/**`. Evaluate each of the following requests individually:

| URL/path | Mandatory question |
|---|---|
| `/api/reports/42` | Is the standard route protected? |
| `/api/reports/42/` | Do the parser/controller accept a trailing slash? |
| `/api/reports/export` | Is this a sensitive endpoint sharing the same policy? |
| `/api/reports` | Does the collection root need an explicit rule? |
| `/api/reports//42` | Do the firewall/server normalize or reject it? |
| `/api/reports/%2e%2e/admin` | Do decoding/normalization/firewall reject or transform it? |
| `/api/reports/42;format=json` | Are semicolon/matrix parameters accepted? |
| `/v2/api/reports/42` | Is the new version prefix protected? |
| `/portal/api/reports/42` | Is this prefix a context path or a business path? |
| `POST /api/reports/42` | Does a GET-only matcher fail to protect POST? |

**Do not hard-predict statuses for anomalous paths.** Depending on the Servlet container, reverse proxy, `StrictHttpFirewall`, MVC parser, and settings, they may be rejected early, normalized, or reach a controller under a different path. What must be verified is that **no path variant can bypass authorization** and that outcomes follow the defined contract.

### 3.2. Example bug: confusing contextPath with a business path

Suppose production runs under `/portal` and the controller maps `/api/reports/42`. A rule written as:

```java
.requestMatchers("/portal/api/reports/**")
    .hasAuthority("SCOPE_reports:read")
```

can be wrong if the matcher operates on the path **within the application context**. In that case, `/api/reports/**` is the pattern that applies.

However, if `/portal` is a prefix defined by the application's own router rather than the Servlet context path, do not strip it. **Capture the actual incoming request** and server/test configuration instead of guessing from the URL string visible in a browser.

## 4. Comparing Servlet RequestMatcher types

Spring Security provides several `RequestMatcher` implementations. Key names during migration include:

| Matcher | Characteristics | When useful |
|---|---|---|
| `AntPathRequestMatcher` | Ant-style matching; used in many legacy configs | Comparing legacy behavior; watch version-specific deprecation |
| `MvcRequestMatcher` | Uses Spring MVC's matching awareness via `HandlerMappingIntrospector` | Servlet MVC apps needing route and security alignment |
| `PathPatternRequestMatcher` | Based on `PathPattern`, where supported by API/version | Intentional standardization on modern path matching |
| `RegexRequestMatcher` | Uses custom regular expressions | Special patterns; review anchoring and escaping carefully |
| `DispatcherTypeRequestMatcher` | Matches by dispatcher type | Controlling FORWARD/ERROR/ASYNC when policy requires it |
| Custom `RequestMatcher` | Inspects method/path/headers/custom conditions | Complex rules backed by comprehensive tests |

Replacing all matchers with regex just to "preserve old behavior" is discouraged. Hand-written regexes easily grant unintended access when unanchored or when handling encoded paths differently from controllers.

### 4.1. MvcRequestMatcher and servletPath

For a Spring MVC application mapping `DispatcherServlet` at `/app/*`, you may need to specify the Servlet path explicitly when using an MVC-aware matcher:

```java
@Bean
SecurityFilterChain mvcSecurity(
        HttpSecurity http,
        HandlerMappingIntrospector introspector)
        throws Exception {

    MvcRequestMatcher.Builder mvc =
        new MvcRequestMatcher.Builder(introspector)
            .servletPath("/app");

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                mvc.pattern(HttpMethod.GET, "/api/reports/**"))
                .hasAuthority("SCOPE_reports:read")
            .anyRequest().denyAll()
        )
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This example targets a **Spring Security version line that provides `MvcRequestMatcher.Builder`**. On newer versions moving toward `PathPatternRequestMatcher`, use the API corresponding to the running version; do not copy a snippet from another release line and assume matcher equivalence.

`servletPath("/app")` belongs to **Servlet mapping**, not `contextPath`. For accurate tests, mock requests must carry servlet path metadata consistent with the real `DispatcherServlet`.

### 4.2. Do not confuse securityMatcher with requestMatchers

`HttpSecurity.securityMatcher(...)` restricts **which requests the entire SecurityFilterChain handles**:

```java
http.securityMatcher("/api/**");
```

`authorizeHttpRequests().requestMatchers(...)` defines rules **inside an already-selected chain**:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/reports/**")
        .hasAuthority("SCOPE_reports:read")
    .anyRequest().denyAll()
);
```

If `securityMatcher` does not match, the entire authorization configuration of that chain **is never applied**. If another chain matches earlier, the intended chain will not run either.

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Chain @Order(1) securityMatcher matches?"}
    B -->|Yes| C["Select Chain 1"]
    B -->|No| D{"Chain @Order(2) matches?"}
    D -->|Yes| E["Select Chain 2"]
    D -->|No| F["No Spring Security chain matches"]
    C --> G["Chain 1 authorizeHttpRequests rules"]
    E --> H["Chain 2 authorizeHttpRequests rules"]
    G --> I{"Authority/method/path valid?"}
    I -->|Yes| J["Allow to controller"]
    I -->|No| K["Deny via entry point/handler"]
```

This is a common reason a migration appears to have added a `hasRole`/`hasAuthority` rule, yet requests are still `permitAll` via a higher-priority chain.

## 5. Rule ordering can cause a protective pattern to be "swallowed"

A configuration to avoid:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/reports/**")
        .hasAuthority("SCOPE_reports:read")
    .anyRequest().authenticated()
)
```

For `/api/reports/42`, the broader matcher is evaluated first and permits access, so the specific rule below **never gets a chance to apply**. A positive test with an authorized principal still returns 200, yet **anonymous users can read it too**.

Fix according to business intent:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers(HttpMethod.GET, "/api/reports/**")
        .hasAuthority("SCOPE_reports:read")
    .anyRequest().denyAll()
)
```

Rules must proceed from specific to general when patterns overlap. Never rely on ordering looking plausible while skipping negative tests.

### 5.1. Multiple SecurityFilterChains need an explicit fallback

Example with an API chain and a fallback chain:

```java
@Configuration
@EnableWebSecurity
class MultiChainSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().denyAll()
            )
            .build();
    }
}
```

With this configuration, the API chain handles `/api/**` and the fallback covers everything else. `@Order(1)` takes precedence over `@Order(2)`. In a real system, test routes in both domains, routes outside both specific prefixes, and requests using other HTTP methods.

If you change the API chain to `securityMatcher("/legacy-api/**")` while the controller moved to `/api/reports/42`, requests may fall into the fallback—or go unprotected if there is no fallback. **Verify outcomes via HTTP**, not merely by asserting a bean exists.

## 6. Define the test contract before changing matchers

Before upgrading, write a **behavioral contract** for endpoints:

| Request | Principal/authority | Example expectation |
|---|---|---|
| `GET /api/reports/42` | Anonymous | 401 |
| `GET /api/reports/42` | `SCOPE_profile` | 403 |
| `GET /api/reports/42` | `SCOPE_reports:read` | 200 |
| `GET /api/reports/export` | Anonymous | 401 |
| `GET /api/reports/export` | `SCOPE_profile` | 403 |
| `GET /api/reports/export` | `SCOPE_reports:read` | 200 or valid business outcome |
| `POST /api/reports/42` | User with read scope but no write scope | Rejected per policy |
| `GET /public/ping` | Anonymous | 200 |
| `GET /api/unknown` | Anonymous | Does not expose private content; follows fallback policy |
| `GET /api/reports/42/` | Anonymous | Does not access data; status per path policy |

The `GET /api/reports/export` row only expects 200 if the application actually has an export endpoint; confirm the route exists before treating 404 as a regression. For sensitive resources, include tests for **every supported HTTP method**.

**Goal of migration:** a test suite must distinguish a secure configuration from a `permitAll` configuration. If you only have a 200 test for an authorized user, both configurations pass.

## 7. MockMvc: testing post-upgrade policy through real test-context HTTP

The example below uses Spring Boot 3, Spring Security 6, and JUnit Jupiter; check the corresponding APIs on other versions. The purpose of `MockMvc` is exercising the **real Servlet security filter chain loaded in the application context**, without opening a network port.

### 7.1. Dependencies and sample controller

```kotlin
// build.gradle.kts - example dependencies, no manual version pinning needed
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```java
record ReportView(long id, String title) {}

@RestController
class ReportsController {

    @GetMapping("/api/reports/{id}")
    ReportView get(@PathVariable long id) {
        return new ReportView(id, "report-" + id);
    }

    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }
}
```

The controller does not check permissions itself. `SecurityFilterChain` must block invalid requests before the handler returns data. If a test disables filters or a rule becomes `permitAll`, the controller readily returns 200, allowing **negative tests** to catch the flaw.

### 7.2. Test-only JwtDecoder for simulated authorization cases

Because the chain enables `oauth2ResourceServer().jwt()`, the test context may require a `JwtDecoder`. Provide a test-only bean:

```java
@TestConfiguration
class TestOnlyJwtDecoder {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            throw new BadJwtException(
                "Signed JWT is verified in separate tests");
        };
    }
}
```

This bean is not for production. `SecurityMockMvcRequestPostProcessors.jwt()` creates a simulated `JwtAuthenticationToken`, so the tests below **do not verify JWT signatures, issuer, audience, or JWKS**. To test real tokens, configure a decoder trusting test keys and send `Authorization: Bearer ...` over HTTP.

### 7.3. Regression test suite for a primary path

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestOnlyJwtDecoder.class)
class ReportMatcherRegressionMvcTest {

    @Autowired
    MockMvc mvc;

    private static RequestPostProcessor reader(
            String subject, String authority) {
        return jwt()
            .jwt(token -> token.subject(subject))
            .authorities(
                new SimpleGrantedAuthority(authority));
    }

    @Test
    void anonymousCannotReadReport() throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedWithoutScopeIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(reader("bob", "SCOPE_profile")))
            .andExpect(status().isForbidden());
    }

    @Test
    void readerCanReadReport() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(reader(
                    "alice", "SCOPE_reports:read")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.title")
                .value("report-42"));
    }

    @Test
    void unrelatedRoleCannotReplaceScope()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(reader("carol", "ROLE_ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicPingRemainsPublic() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"));
    }
}
```

Key imports: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Import`, `@Autowired`, `@Test`, `MockMvc`, `RequestPostProcessor`, `SimpleGrantedAuthority`. Static imports: `SecurityMockMvcRequestPostProcessors.jwt`, `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath/content`.

**Preconditions for the example to work:** the application context must load `ReportsController`, a policy-compliant security chain for `/api/reports/**`, and the test-only decoder. `@AutoConfigureMockMvc` must not set `addFilters = false`; if building MockMvc manually, configure Spring Security accordingly.

### 7.4. Mutation check to prove the suite is not "false green"

Once you have a secure baseline, temporarily test a mutation on a local experimental branch:

```java
// Only for verifying test detection strength,
// DO NOT merge this configuration.
.requestMatchers("/api/reports/**").permitAll()
```

Expectations:

- The reader 200 case may **still PASS**.
- The anonymous 401 case must **FAIL** because unauthenticated users reach the controller.
- The missing-scope 403 case must **FAIL** because `permitAll` drops the scope requirement.

Similarly, if `@AutoConfigureMockMvc(addFilters = false)` is set by mistake, the authorized read case can still return 200 while all deny cases turn red. This proves the tests depend on **security filters actually running**, not just the controller returning data.

Never commit mutations to production code.

## 8. Testing context path and servlet path: avoiding path comparison bugs

When an application runs under context path `/portal`, the external URI may be `/portal/api/reports/42`. A MockMvc request variant expressing context explicitly:

```java
mvc.perform(
        get("/portal/api/reports/42")
            .contextPath("/portal")
            .with(reader(
                "alice", "SCOPE_reports:read"))
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(42));
```

This example assumes the test `DispatcherServlet` has a compatible mapping and the request reaches the same `/api/reports/{id}` controller. `contextPath("/portal")` is mock Servlet request metadata; it does not automatically change the controller mapping to `/portal/api/reports/{id}`.

### 8.1. When the application uses a custom DispatcherServlet mapping

Suppose `DispatcherServlet` is mapped under `/app/*`, while the controller uses `@GetMapping("/api/reports/{id}")`. You may need to align:

- The Servlet path property, e.g., `spring.mvc.servlet.path=/app` when the application uses that path.
- An MVC-aware matcher with `servletPath("/app")` if required by the API/version.
- Mock requests with consistent `requestURI`, `contextPath`, `servletPath`, and `pathInfo`.
- Forwarded prefix/host headers from a reverse proxy if intentionally trusted by the application.

A test using `get("/app/api/reports/42")` without simulating the right Servlet mapping can return 404 and be mistaken for a security denial. Never treat 404 as sole evidence; keep a **positive control** where an authorized principal retrieves the exact resource.

### 8.2. Dispatcher types: FORWARD, ERROR, and ASYNC

After an upgrade, authorization rules may apply differently during `ERROR`, `FORWARD`, or `ASYNC` dispatches. In Servlet apps, you can configure explicit rules per dispatcher type when the contract demands it:

```java
.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(
        DispatcherType.ERROR,
        DispatcherType.FORWARD)
        .permitAll()
    .requestMatchers(HttpMethod.GET, "/api/reports/**")
        .hasAuthority("SCOPE_reports:read")
    .anyRequest().denyAll()
)
```

This is **not** a recommendation to unconditionally permit all FORWARD/ERROR dispatches in every app. An internal forward to a sensitive resource may still need its own policy. Tests must verify that relaxing dispatcher type matchers does not create a bypass to private content.

For async controllers, MockMvc tests often require `request().asyncStarted()` and `asyncDispatch(...)` before asserting the final response. If a case returns 403 on the second dispatch after an upgrade, inspect the dispatcher type, context propagation, and application policy rather than broadly adding `permitAll`.

## 9. Trailing slashes and path normalization: do not guess from memory

Some Spring MVC/Spring Security versions changed trailing slash handling or migrated to newer parsers/path matchers. Therefore `/api/reports/42` and `/api/reports/42/` **are not automatically equivalent**.

Possible outcomes:

1. The controller maps only the non-slash path while the security pattern matches both → the slashed URL returns 404 after passing filters.
2. The controller has an alias route accepting a trailing slash, yet the security rule fails to match the alias → risk if fallback is `permitAll` or another chain applies.
3. A proxy normalizes slashes before requests hit the app → network behavior differs from MockMvc.
4. The firewall rejects paths containing `//`, encoded slashes, semicolons, or disallowed characters → requests never reach the MVC handler.

### 9.1. Testing the "never allow unauthorized reads" contract

A useful control test for a trailing-slash path:

```java
@Test
void trailingSlashMustNotBypassAuthorization()
        throws Exception {
    MvcResult response = mvc.perform(
            get("/api/reports/42/"))
        .andReturn();

    // Minimum contract: must never return private data.
    assertThat(response.getResponse().getStatus())
        .isNotEqualTo(200);

    assertThat(response.getResponse().getContentAsString())
        .doesNotContain("report-42");
}
```

**Important precondition:** The test above is only meaningful once the canonical URL `/api/reports/42` is confirmed to exist and be readable by a reader. If the application intentionally supports `/api/reports/42/` as an alias, add both a 200 reader test and an anonymous denial test on that alias with explicit expected statuses.

`StrictHttpFirewall` may reject certain anomalous URLs with an exception before producing a normal response in MockMvc; for cases such as encoded slashes, test at the appropriate layer and assert "safely rejected" rather than insisting every variant returns 401.

### 9.2. URL encoding and encoded traversal

Do not assume a raw string like `%2F` or `%2e%2e` reaches controllers unmodified. Browsers, proxies, containers, firewalls, and MVC may process it differently.

A thorough test suite should record:

- **Raw path:** the URL on the HTTP client before sending.
- **Request URI received by the Servlet:** after proxy/container processing.
- **Selected matcher:** chain, rule, and matcher implementation.
- **Controller mapping:** whether any route was actually invoked.
- **Final outcome:** whether any data was returned or unauthorized action occurred.

Never disable the firewall or allow `..`/encoded slashes just to make migration tests green. If a real system requires a special URL form, assess the security risk and test both **allowed paths** and **disallowed paths**.

## 10. Differentiating requestMatchers by HTTP method

A path-only matcher may not distinguish GET, POST, PUT, and DELETE; overloads accepting `HttpMethod` constrain the method.

```java
.requestMatchers(HttpMethod.GET, "/api/reports/**")
    .hasAuthority("SCOPE_reports:read")
.requestMatchers(HttpMethod.POST, "/api/reports/**")
    .hasAuthority("SCOPE_reports:write")
.anyRequest().denyAll()
```

Do not assume POST is protected by a GET rule if a fallback permits requests. A migration should review every HTTP method handler:

| Endpoint | Function | Example permission | Negative control |
|---|---|---|---|
| GET `/api/reports/42` | Read | `SCOPE_reports:read` | Anonymous and user missing scope |
| POST `/api/reports` | Create | `SCOPE_reports:write` | Reader cannot create |
| PUT `/api/reports/42` | Update | `SCOPE_reports:write` + owner/tenant | Reader/other tenant cannot update |
| DELETE `/api/reports/42` | Delete | `SCOPE_reports:delete` + owner/tenant | Insufficiently privileged user cannot delete |
| GET `/public/ping` | Health/public | `permitAll` | Anonymous still gets 200 |

For browser apps using cookies/sessions, write methods also require **CSRF**. A missing-scope test returning 403 might be blocked by CSRF before authorization runs; therefore separate "sufficient permission without CSRF" from "insufficient permission with valid CSRF."

### 10.1. Matchers do not treat query parameters as part of the path

`GET /api/reports/42?format=csv` and `GET /api/reports/42?format=json` share the same path. Path matchers do not authorize based on `format`. If `format=csv` triggers a sensitive export, the service/controller must enforce proper authorization for that action or expose a separate endpoint/path with explicit rules.

Likewise, `tenantId`, `userId`, or `returnUrl` supplied by the client in query parameters must never be treated as proof of access rights. The security chain enforces coarse authority; object-level authorization must still verify tenant/owner against a trusted identity.

## 11. Reactive WebFlux: pathMatchers are not Servlet requestMatchers

Spring WebFlux uses `SecurityWebFilterChain` and `ServerHttpSecurity`. Rules typically use `pathMatchers(...)`, not `HttpSecurity.authorizeHttpRequests(...)`.

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurity {

    @Bean
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public/**").permitAll()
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

Reactive path matching relies on WebFlux concepts and configuration—**there is no Servlet `DispatcherServlet`/`servletPath`**. Do not port `MvcRequestMatcher` assumptions directly onto `ServerWebExchangeMatcher`. If a WebFlux app uses a base path, proxy prefix, or router function, test the exact URL `WebTestClient` sends and the endpoint receives.

### 11.1. Reactive test with the same 401/403/200 matrix

```java
@RestController
class ReactiveReportsController {

    @GetMapping("/api/reports/{id}")
    Mono<ReportView> get(@PathVariable long id) {
        return Mono.just(
            new ReportView(id, "report-" + id));
    }

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
```

When testing with `mockJwt()`, the Reactive app needs a `ReactiveJwtDecoder` or equivalent Resource Server configuration to build the security chain. You can supply a test-only decoder that always rejects real tokens:

```java
@TestConfiguration
class TestOnlyReactiveJwtDecoder {

    @Bean
    ReactiveJwtDecoder reactiveJwtDecoder() {
        return token -> Mono.error(new BadJwtException(
            "Signed tokens are verified separately"));
    }
}
```

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
@Import(TestOnlyReactiveJwtDecoder.class)
class ReactiveMatcherRegressionTest {

    @Autowired
    WebTestClient client;

    @Test
    void anonymousIsUnauthorized() {
        client.get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void wrongScopeIsForbidden() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("bob"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_profile")))
            .get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void readerCanRead() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports:read")))
            .get().uri("/api/reports/42")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.title")
            .isEqualTo("report-42");
    }

    @Test
    void publicPingStillWorks() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk();
    }
}
```

The example requires a **WebFlux** app with `ReactiveApiSecurity`, `ReactiveReportsController`, and the test decoder. Do not load another Servlet/MVC application into the same context and assume every bean behaves as WebFlux.

### 11.2. Wiring WebTestClient to real security infrastructure

When building `WebTestClient` manually:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`springSecurity()` here is `SecurityMockServerConfigurers.springSecurity`, not the MockMvc helper. Binding only an isolated controller with `bindToController(...)` **does not automatically engage** the application's `SecurityWebFilterChain`. Hence a 200 in a controller-only test is not evidence that security matchers work.

When using `RANDOM_PORT`, real HTTP requests need genuinely signed tokens and a proper test decoder; `mutateWith(mockJwt())` does not send simulated authentication over TCP.

## 12. Debugging via chain selection without stopping at bean existence

In Servlet, `FilterChainProxy` manages the list of `SecurityFilterChain`s. When suspecting matcher drift, inspect which chain matches a request.

```java
@Autowired
@Qualifier("springSecurityFilterChain")
FilterChainProxy springSecurityFilterChain;

@Test
void hasAChainForApiRequest() {
    MockHttpServletRequest request =
        new MockHttpServletRequest(
            "GET", "/api/reports/42");
    request.setServletPath("/api/reports/42");

    SecurityFilterChain selected =
        springSecurityFilterChain.getFilterChains()
            .stream()
            .filter(chain -> chain.matches(request))
            .findFirst()
            .orElseThrow();

    assertThat(selected.getFilters()).isNotEmpty();
}
```

This is a **diagnostic test**, insufficient to prove authorization is right: a chain full of filters can still `permitAll`. Diagnostic requests need accurate context path/servlet path metadata; if MVC matchers rely on mapping infrastructure, use HTTP/MockMvc tests for final verification.

### 12.1. If anonymous suddenly gets 200

Check in order:

1. Does the controller map the right route? Is there a 200 positive control for an authorized user?
2. Does `MockMvc` attach `springSecurityFilterChain`, or is `addFilters=false`/`standaloneSetup` in use?
3. Does `securityMatcher(...)` select the right chain for the request URI and method?
4. Does an `@Order` allow a `permitAll` chain to match first?
5. Inside the selected chain, does a broad rule precede the protective rule?
6. Do old and new matchers share the same interpretation of `contextPath`, `servletPath`, and trailing slashes?
7. Does the test class carry a class-level `@WithMockUser` or a client pre-mutated with a default admin?
8. If the rule lives on a method, is `@EnableMethodSecurity`/`@EnableReactiveMethodSecurity` enabled and invoked via the proxy?
9. Was the path altered by a proxy, firewall, or container before reaching the chain?
10. Are there dedicated tests for encoded paths, other methods, or alternate routes to the same resource?

Never "fix" the issue by deleting rules or adding `permitAll` to a sensitive endpoint.

## 13. From 401, 403, 404 to 302: reading post-upgrade outcomes

| Observation | Likely valid | Cannot yet conclude |
|---|---|---|
| Anonymous Bearer API returns 401 | Chain required authentication | All alternate routes are protected |
| Authenticated missing scope returns 403 | Authorization denied access | Data matches the right tenant or owner |
| Reader receives 200 | Endpoint exists and rule permits | Anonymous access is blocked? |
| Trailing slash URL returns 404 | Controller does not map alias | Another alias is not left open via fallback? |
| Percent-encoded URL rejected early | Firewall/container reacted | All URI variants are safe |
| Anonymous browser returns 302 | Form/OAuth2 login entry point | JWT Resource Server APIs should also 302 |
| Path suddenly returns 404 post-migration | Path/controller or Servlet mapping changed | Security is fine just because resource wasn't found |
| 200 test passes with filters off | Controller works | Authorization was verified |
| `mockJwt` test passes, real Bearer returns 401 | Rule works for simulated principal | Real decoder/JWKS/token is valid |

**Key takeaway:** a 404 or 302 does not by itself prove matchers protect the endpoint. Requests may hit a wrong route, trigger an unrelated redirect, or bypass the chain. At minimum, an authorized user must **successfully access the exact route/method**, and an unauthorized user must **be rejected**.

## 14. When must you test real tokens and OAuth2/OIDC?

`spring-security-test` provides these helpers:

| Tool | Test level | Does NOT verify |
|---|---|---|
| Servlet `@WithMockUser` / `with(user(...))` | Authorization with synthetic user/roles | Password login and real user mapping |
| Servlet `with(jwt())` | Authorization with synthetic JWT principal | JWT signature, `iss`, `aud`, `exp`, and decoder |
| Servlet `with(oauth2Login())` | Controller with logged-in OAuth2User | Authorization redirect, state, code exchange |
| Servlet `with(oidcLogin())` | Controller with OIDC principal | ID Token signature, nonce, and UserInfo network call |
| Reactive `mockUser()` / `mockJwt()` | Reactive authorization/mock exchange | Real Bearer token over HTTP server |
| Reactive `mockOAuth2Login()` / `mockOidcLogin()` | Principal after simulated login | OAuth2/OIDC callback and token endpoint |

Matcher tests often need **mock principals** for exact control over permissions and 401/403/200 states. During major upgrades, however, also maintain an integration test layer sending **signed test bearer JWTs** in the `Authorization` header through the real `JwtDecoder`/`ReactiveJwtDecoder`, confirming invalid tokens return 401, valid tokens lacking permission return 403, and valid authorized tokens return 200.

If the app uses OAuth2 Login, add tests for redirect URLs (`client_id`, `redirect_uri`, `scope`, `state`) and callbacks in the test environment. **Upgrading matchers does not prove OAuth2 flows still work**, just as mock OAuth2 logins do not prove path matching is safe.

## 15. Organizing the regression suite in CI and rollout

A migration can be structured in three layers:

1. **Pre-upgrade baseline:** record versions, servlet mapping, context path, number of security chains, and outcomes of key routes.
2. **Post-upgrade behavioral regression:** rerun the exact URI/method/user matrix on the new version, compare 200/401/403/404/302 against the contract, and document approved deltas.
3. **Final live HTTP verification:** run `RANDOM_PORT` server tests / staging environment with real test credentials; inspect proxy prefixes, encoded paths, reverse proxy/TLS, and key integrations.

### 15.1. Migration checklist table

| Area | Minimum test |
|---|---|
| SecurityFilterChain selection | Every private route hits the expected chain |
| Request authorization | Anonymous/insufficient/authorized on same URI/method |
| Public endpoints | Anonymous can still reach intended public routes |
| Context path | Context-prefixed paths and controller mappings remain consistent |
| Custom Servlet path | MVC matchers and DispatcherServlet mapping align |
| Trailing slash | No alternate path allows unauthorized access |
| Encoded/malformed paths | Firewall/server safely rejects; no sensitive data leaked |
| HTTP methods | GET/POST/PUT/DELETE do not accidentally share permissions |
| Multiple chains | `@Order`, `securityMatcher`, and fallback leave no route open |
| Dispatcher types | ERROR/FORWARD/ASYNC policies verified per contract |
| Method security | `@PreAuthorize`/`@PostAuthorize` or Reactive equivalents remain active |
| JWT/OAuth2/OIDC | Mocks test rules; real tests verify decoders/flows |
| Data isolation | No cross-owner/cross-tenant leaks from new routes |
| CI | All negative tests are discovered and actually executed |

### 15.2. CI only PASSES when security tests actually run

A passing build job that skips all security tests due to tags, filters, or source sets **proves nothing** about migration safety. Check JUnit reports or test counts to confirm at least these run:

- Anonymous requests are denied.
- Authenticated principals lacking authority are denied.
- Authorized principals read canonical routes.
- Risky alternate URLs/methods obey the contract.

In Gradle, `./gradlew test` runs only the test source set bound to that task; tests in `integrationTest` need a dedicated pipeline task if configured separately. Never use `ignoreFailures` or `|| true` to hide authorization regressions.

### 15.3. Mutation testing your rules

Once the regression suite is green with the right config, try **on a local branch**:

1. Change `hasAuthority("SCOPE_reports:read")` to `permitAll()`.
2. Place a public `/api/**` matcher before a specific rule.
3. Strip security filters from `MockMvc`.
4. Change `securityMatcher("/api/**")` to a non-matching prefix.
5. Swap `@Order` on overlapping private and public chains.
6. Disable method security if policy resides on services.

A strong test suite must **turn red on changes that drop protection**, especially anonymous and insufficient-authority tests. After verifying detection power, restore the proper configuration before committing; mutations are never for deployment.

## 16. Common migration bugs

| Symptom | Possible cause | What to check |
|---|---|---|
| `requestMatchers` compiles, yet rule doesn't run | Different matcher type/Servlet mapping than expected | Use HTTP negative controls and explicit matchers |
| Anonymous GET on private route returns 200 | Overbroad `permitAll`, wrong chain, or detached filters | Check `securityMatcher`, `@Order`, `addFilters` |
| Authorized user gets 404 | Controller route, contextPath, or servletPath mismatch | Use positive control, inspect request metadata |
| Trailing `/` URL behaves differently than before | Trailing slash/parser/mapping changed | Test aliases and confirm explicit contract |
| Export route left exposed | Matcher only covered an old path/method | Check all new endpoints and methods |
| API returns 302 instead of 401 | Browser chain selected, login entry point active | Check chain selection and bearer config |
| `@WithMockUser` passes, live JWT fails | Mock bypasses decoder/JWKS | Test real signed bearer tokens |
| `SecurityFilterChain` bean exists yet private route is open | Chain did not match or rule is `permitAll` | Verify selected chain + 401/403 |
| Error dispatches unexpectedly blocked | Dispatcher type policy changed | Test ERROR/FORWARD/ASYNC per contract |
| Encoded URL throws RequestRejectedException | Firewall rejects anomalous path | Do not blindly disable firewall; test HTTP behavior |
| Multipart/upload fails after upgrade | Different CSRF/matcher/servlet mapping | Separate permission, CSRF, and parser |
| WebFlux test returns 200 without security | Client bound controller-only | Bind application context + `springSecurity()` |
| CI green yet missing security regressions | Test filter/tag/source set excluded security tests | Check JUnit XML and test counts |

## 17. Comprehensive hands-on exercise

Use the sample `ReportsController` app and policy-compliant security chain. On an experimental migration branch:

1. Write tests for `GET /api/reports/42`: anonymous → 401, principal missing `SCOPE_reports:read` → 403, reader → 200 + expected body.
2. Write a test for `GET /public/ping` with anonymous → 200.
3. Compare `GET /api/reports/42/` with `GET /api/reports/42`, define the trailing-slash policy, and ensure no unauthorized access.
4. Simulate an app with `contextPath=/portal`, verifying external URIs differ from MVC routes while permissions hold.
5. If running `DispatcherServlet` under `/app/*`, use an MVC-aware matcher with the matching `servletPath` and test both request URI and controller mapping.
6. Configure two chains with explicit `@Order`, add a deny fallback, and check which chain handles API vs public routes.
7. Temporarily change `requestMatchers("/api/reports/**")` to `permitAll()`, confirming negative tests fail.
8. Temporarily add `requestMatchers("/api/**").permitAll()` ahead of specific rules, confirming the regression suite catches it.
9. Temporarily disable filters in MockMvc, confirming 200 cases may pass while 401/403 cases fail.
10. Add POST/PUT/DELETE with distinct permissions and test missing scope or missing CSRF when cookies/sessions are used.
11. Check `FORWARD`/`ERROR` if the app uses special dispatches; avoid adding global `permitAll` without justification.
12. Repeat the matrix in WebFlux using `WebTestClient` and a real `SecurityWebFilterChain`.
13. If using real bearer JWTs, add an HTTP test sending tokens signed with test keys to verify the decoder and authority converter.
14. Document differences between pre- and post-upgrade behavior: **intentionally approved**, **contract violation**, or **needs further investigation**.

### Checklist before marking matcher migration safe

- [ ] Inventoried private/public endpoints and critical HTTP methods.
- [ ] Understood the actual matcher implementation, not just pattern strings.
- [ ] Distinguished `securityMatcher` from `requestMatchers`.
- [ ] Reconciled contextPath/servletPath/DispatcherServlet mappings.
- [ ] Tested canonical routes and risky variants.
- [ ] Included positive controls: authorized users access the right resources.
- [ ] Included negative controls: anonymous and insufficient-permission requests are denied.
- [ ] Verified the filter chain is present and active in tests.
- [ ] Verified chain precedence and fallback behavior.
- [ ] Checked Servlet vs WebFlux differences where applicable.
- [ ] Confirmed mock tests are not mistaken for real token/OAuth2/OIDC validation.
- [ ] Confirmed CI actually executes security regression tests.

**Completion criteria:** Post-upgrade matcher migration is deemed safe only when **the same business paths remain properly protected before and after migration**: authorized users still perform allowed actions; anonymous or unauthorized users remain denied; and variations in context path, servlet path, trailing slashes, HTTP methods, and filter-chain selection create no bypasses. Never declare a migration PASS merely because code compiles, a `SecurityFilterChain` bean exists, or `@WithMockUser`/`jwt()` tests return 200. Use a **positive + negative HTTP matrix**, verify real chains and matchers, and clearly state the scope of mocks versus real token or OAuth2/OIDC verification.
