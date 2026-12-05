# Verifying Test Slice Packages and Configuration by Spring Boot Version

When upgrading Spring Boot, a Spring Security test can break right on an `import` line, fail to start the `ApplicationContext`, or—even riskier—**stay green without running the real security configuration**. For example, an older `@WebMvcTest` test might lose a custom `SecurityFilterChain` bean so `401/403` comes from default security instead of production policy. Or a `@WebFluxTest` test might create a principal with `mockJwt()` and be misread as having verified token signatures.

This lesson belongs to the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module. We focus on how to **verify test slice packages and configurations by Spring Boot version**, from Boot 2.x through 3.x to the modular architecture of Boot 4.x. The material connects directly to `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and JWT/OAuth2/OIDC helpers across Servlet and Reactive apps.

The goal is not blindly replacing imports via search-and-replace, but preserving **three contracts**:

1. **Compilation contract:** Java, Jakarta, Spring Boot test annotations, Mockito integration, and starters belong to the project's actual version.
2. **ApplicationContext contract:** the slice loads only controllers/web infrastructure and **explicitly included** security beans; missing dependencies are imported or mocked at the right layer.
3. **Behavioral contract:** after upgrading, both **allow** and **deny** paths follow policy—not merely "context loads."

## 1. Changes to classify before editing tests

An upgrade error can sit at several layers:

| Change layer | Example symptom | Proper verification |
| --- | --- | --- |
| JDK and framework baseline | Tests fail to compile, unsupported class file version | Align JDK/toolchain, Spring Boot, and Spring Framework generations |
| Jakarta namespace | `javax.servlet.http.HttpServletRequest` no longer compiles on Boot 3+ | Migrate Jakarta EE APIs to `jakarta.servlet.*` |
| Spring Security DSL | `WebSecurityConfigurerAdapter`, `antMatchers` absent in Spring Security 6 | Use `SecurityFilterChain` beans and `requestMatchers` |
| Mock bean annotations | `@MockBean` deprecated then removed in Boot 4 | Use Spring Framework `@MockitoBean`/`@MockitoSpyBean` where supported |
| Test slice annotation packages | `@WebMvcTest` or `@WebFluxTest` imported from Boot 3 package absent in Boot 4 | Check packages against major version |
| Test starters/modules | Old test dependencies no longer bring Spring Security Test or required slice modules | Add technology-specific test starters in Boot 4 |
| Slice filtering | Missing `@Service`, `SecurityWebFilterChain`, or `JwtDecoder` | `@Import` real beans, `@MockitoBean` appropriate dependencies |
| Security behavior | Tests stop returning `401/403`, or return unintended `200` | Positive + negative HTTP tests on the real chain |
| Authentication boundary | `@WithMockUser`/`mockJwt()` let tests pass | Distinguish synthetic helpers from real Basic/Bearer/IdP flows |

**Do not guess versions merely from project package names or a tutorial you are reading.** Before editing code, inspect **the resolved Boot version in your build** along with actual Spring Framework/Security versions managed by the BOM/plugin. Avoid forcing an isolated Spring Security version without checking the compatibility matrix.

## 2. Comparing Spring Boot 2.x, 3.x, and 4.x

The table below highlights changes directly impacting security testing:

| Topic | Boot 2.7 / Security 5.7–5.8 | Boot 3.0–3.3 / Security 6 | Boot 3.4–3.5 | Boot 4.x |
| --- | --- | --- | --- | --- |
| Java baseline | Java 8/11 or newer depending on version; Boot 2.7 supports Java 8+ | Java 17+ | Java 17+ | Java 17+; check exact release requirements |
| Servlet API | `javax.servlet.*` | `jakarta.servlet.*` | `jakarta.servlet.*` | `jakarta.servlet.*` |
| Web security configuration | Legacy patterns may exist; prefer `SecurityFilterChain` | `WebSecurityConfigurerAdapter` removed | `SecurityFilterChain` | `SecurityFilterChain` |
| `@WebMvcTest` | `org.springframework.boot.test.autoconfigure.web.servlet` | Same as Boot 2 | Same as Boot 3 | `org.springframework.boot.webmvc.test.autoconfigure` |
| `@WebFluxTest` | `org.springframework.boot.test.autoconfigure.web.reactive` | Same as Boot 2 | Same as Boot 3 | `org.springframework.boot.webflux.test.autoconfigure` |
| Mock dependency beans | Boot's `@MockBean` | Boot's `@MockBean` | Spring Framework 6.2+ `@MockitoBean` preferred; `@MockBean` deprecated | `@MockBean`/`@SpyBean` removed; use `@MockitoBean`/`@MockitoSpyBean` |
| Test dependencies | `spring-boot-starter-test` and `spring-security-test` | Same | Same | Modularized: `spring-boot-starter-webmvc-test`, `spring-boot-starter-webflux-test`, `spring-boot-starter-security-test` |
| HTTP client integration tests | `TestRestTemplate` in legacy Boot package | Boot test web client package | Boot test web client package | `TestRestTemplate` moved to `org.springframework.boot.resttestclient` module/package |
| Test server | `@SpringBootTest(RANDOM_PORT)` | Same | Same | Same, but check new test starters and annotations |

This table is only **a starting point for migration**. Across patch releases, consult Javadoc for the exact active version; do not use Boot 4 docs to edit imports in a Boot 3.3 project or vice versa.

### 2.1. Why is Boot 4 easier to misconfigure than renaming one annotation?

Spring Boot 4 splits much of its support into technology-specific modules. Thus a project may **compile Java business code** yet miss test-slice classes until the new test starters are declared. Update simultaneously:

- Runtime/starter dependencies for Servlet or Reactive.
- Test starter dependencies matching MVC/WebFlux.
- Test starter dependency for Spring Security.
- Import packages for Spring Boot-provided annotations.
- Overrides/mocks and configurations present only in the test context.

A `cannot find symbol WebMvcTest` error can stem from either **a wrong import** or **a missing MVC test module**; changing only the import without updating dependencies will still fail.

## 3. Verifying exact packages: what changes and what stays

### 3.1. Test slice imports by major version

For **Boot 2.7 and Boot 3.x**:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;

import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
```

For **Boot 4.x**:

```java
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;

import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webflux.test.autoconfigure.AutoConfigureWebTestClient;
```

Each code block represents **one generation**—never import both sets into the same file. Annotation names remain conceptually similar, yet their **fully qualified names changed** in Boot 4.

Outside test slices, `@SpringBootTest` remains in `org.springframework.boot.test.context.SpringBootTest`; `@Import` remains in `org.springframework.context.annotation.Import`; `@WithMockUser` remains in `org.springframework.security.test.context.support.WithMockUser`. Therefore **never replace all `org.springframework.boot.test.*` packages with a single package**.

### 3.2. @MockBean vs @MockitoBean

In Boot 3.3 and earlier, common usage was:

```java
import org.springframework.boot.test.mock.mockito.MockBean;

@WebMvcTest(controllers = ReportsController.class)
class ReportsSliceTest {
    @MockBean ReportsService service;
}
```

With Boot 3.4+ (Spring Framework 6.2+) and Boot 4, prefer:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(controllers = ReportsController.class)
class ReportsSliceTest {
    @MockitoBean ReportsService service;
}
```

Boot's `@MockBean`/`@SpyBean` were deprecated in the 3.4 generation and removed in Boot 4. `@MockitoBean`/`@MockitoSpyBean` are **Spring Framework's bean override mechanism**, not an import rename inside Spring Boot.

Key differences to note:

- `@MockitoBean` is typically placed on **test fields** or at the type level appropriately—do not place it arbitrarily inside `@Configuration` expecting Spring to treat it as a regular bean definition as in some old `@MockBean` patterns.
- When multiple beans share a type, use `@Qualifier` or a bean name to override **the exact bean**; avoid accidentally replacing the wrong `JwtDecoder` or service.
- Overrides that create a mock when no bean exists can mask a production configuration bug. If your goal is ensuring a bean **must exist**, check strict options such as `enforceOverride` and behavior for your Spring Framework version.
- `@MockitoSpyBean` requires a real bean to spy and has different constraints from `@MockitoBean`; do not mechanically replace all spies with mocks.

After migration, always run a **negative security test**. Seeing Mockito work does not prove Spring AOP, filter chains, or JWT converters are properly loaded.

### 3.3. javax.servlet to jakarta.servlet in Boot 3+

Example of a legacy Servlet filter:

```java
// Boot 2.x / Spring Framework 5:
import javax.servlet.FilterChain;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
```

With Boot 3+:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
```

Update both **production code and test helpers** if they use Servlet APIs. Other Jakarta EE namespaces such as `javax.validation.*` and `javax.persistence.*` (where used) also migrate to Jakarta APIs. However, not **every** namespace starting with `javax` moves to `jakarta`: Java SE APIs like `javax.crypto` or `javax.sql` keep their names and must not be changed blindly.

If tests fail on `MockHttpServletRequest` or filters receive the wrong request type, check specifically whether an old module pulls in `javax.servlet-api` conflicting with the Jakarta container.

### 3.4. Security API changes across generations

An older configuration may have used:

```java
// Legacy pattern for recognition during migration review:
http.authorizeRequests()
    .antMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated();
```

Writing a `SecurityFilterChain` bean with the modern API:

```java
@Configuration
class HttpSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

`WebSecurityConfigurerAdapter` was removed in Spring Security 6. When migrating from Boot 2, convert to bean configuration; at the same time re-verify **matcher ordering**, `securityMatcher`, multiple filter chains, and fallback deny/default rules. Compiling cleanly does not guarantee routes are protected as before.

For method security, modern configuration uses `@EnableMethodSecurity` instead of `@EnableGlobalMethodSecurity`. If a test mocks a service carrying `@PreAuthorize`, that service's method security **is not tested**. Keep the real service whenever method policy is the target.

## 4. Starters and test classpaths: Boot 3 vs Boot 4

A **Boot 3.x Servlet** project typically uses:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

For **Boot 3.x Reactive**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

For **Boot 4.x Servlet**, starters are specialized:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-webmvc-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-security-test'
}
```

For **Boot 4.x Reactive**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-webflux-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-security-test'
}
```

These snippets show **foundational dependency groups**, not every business, JSON, or OAuth2 dependency. Boot 4 also provides test starters for other technologies; technology test starters typically pull in the common test starter transitively. When a project uses MVC, WebClient, JWT, persistence, or other features, add the corresponding starters per the dependency graph and official migration guide.

Especially when moving to Boot 4, `@WithMockUser` and `@WithUserDetails` support must be provided **properly via `spring-boot-starter-security-test`**, rather than copying a Boot 3 `build.gradle` verbatim and assuming all test integrations stay active.

### 4.1. Do not pull in both MVC and WebFlux without knowing the app type

If a Boot application has both web stacks on the classpath, Servlet vs Reactive selection and auto-configuration can shift depending on dependencies, properties, or test slices. A `@WebFluxTest` for WebFlux controllers must not be used to test Servlet `HttpSecurity`; likewise `@WebMvcTest` does not replace testing `SecurityWebFilterChain`.

| Servlet stack | Reactive stack |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `JwtDecoder` | `ReactiveJwtDecoder` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `@WebMvcTest` | `@WebFluxTest` |

This is a **stack distinction**, not simply a package shift between Boot 3 and Boot 4.

## 5. Which beans does a test slice actually load?

`@WebMvcTest` focuses only on MVC components; `@WebFluxTest` focuses on WebFlux components. Neither starts the full application like `@SpringBootTest`. Some web security auto-configuration may load based on the classpath, but your custom `@Configuration` classes **are not automatically imported in full**.

```mermaid
flowchart TD
    A["@WebMvcTest / @WebFluxTest"] --> B["Scoped test ApplicationContext"]
    B --> C["Controller + web infrastructure"]
    B --> D["Security auto-configuration (per stack/classpath)"]
    B --> E["Declared @Import / test beans"]
    E --> F["Real SecurityFilterChain / SecurityWebFilterChain"]
    E --> G["@MockitoBean service, decoder, policy dependency"]
    F --> H{"Security rules match production?"}
    H -->|"Yes"| I["Positive 200 + negative 401/403"]
    H -->|"No"| J["Green tests fail to prove policy"]
```

**Never infer from a single HTTP status that the production chain is running.** If `@WebMvcTest` returns `401` for anonymous only because default security blocks everything, it does not prove your custom `hasAuthority("SCOPE_reports.read")` rule was loaded.

### 5.1. Three checks for every dependency

1. Does the bean belong to the **web slice** (controller, Jackson, converters, supported filters) or the **business layer** (`@Service`, repositories)?
2. Does the bean belong to the **policy under test** (security configuration, authorization managers, converters) or merely an external dependency like a database/HTTP client?
3. If importing the real policy config, which extra beans does it require: `JwtDecoder`, `ReactiveJwtDecoder`, `AuthenticationProvider`, `ReactiveUserDetailsService`, or custom beans?

For business-layer beans, `@MockitoBean` is typical. For policy, `@Import` the **real implementation**. For external dependencies, mock/fake at the proper boundary. A test missing a bean must never be "fixed" by stripping the security chain out of the context.

## 6. Servlet example: @WebMvcTest with real security configuration

This example runs on Boot 3.4+ or Boot 4 once you import the version-appropriate annotations and include matching test dependencies. The Spring Security classes are shared; pick `@WebMvcTest` and `@AutoConfigureMockMvc` packages per section 3.

### 6.1. Controller and service

```java
record ReportDto(String id, String owner) {}

interface ReportService {
    ReportDto find(String id);
}

@RestController
class ReportsController {

    private final ReportService service;

    ReportsController(ReportService service) {
        this.service = service;
    }

    @GetMapping("/api/reports/{id}")
    ReportDto get(@PathVariable String id) {
        return service.find(id);
    }
}
```

The service is merely an interface so the slice can mock the dependency. The focus here is **security rules at the HTTP boundary**, not method-level policy on a service implementation.

### 6.2. Importing the real SecurityFilterChain into the slice

```java
@Configuration(proxyBeanMethods = false)
class ReportsHttpSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

With HTTP Basic, anonymous requests to a protected route typically receive `401`; authenticated users lacking the scope receive `403`. If production uses form login, OAuth2 login, or a custom entry point, responses may be redirects or different error bodies; align assertions with the **real policy**.

### 6.3. MVC slice test: one allow case and two deny cases

```java
@WebMvcTest(controllers = ReportsController.class)
@Import(ReportsHttpSecurity.class)
class ReportsMvcSliceTest {

    @Autowired MockMvc mvc;

    @MockitoBean ReportService service;

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "SCOPE_reports.read"
    )
    void readerCanReadReports() throws Exception {
        when(service.find("r-1"))
            .thenReturn(new ReportDto("r-1", "alice"));

        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));

        verify(service).find("r-1");
    }

    @Test
    @WithMockUser(
        username = "bob",
        authorities = "SCOPE_other.read"
    )
    void authenticatedWithoutScopeGets403() throws Exception {
        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }

    @Test
    void anonymousGets401() throws Exception {
        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(service);
    }
}
```

Import `@MockitoBean` from Spring Framework as shown in section 3.2; JUnit, Mockito, AssertJ, and Spring MVC Test imports are omitted for brevity. On Boot 3.3 and earlier, switch that field back to `@MockBean`.

**Value of the allow/deny pair:** if someone removes `@Import(ReportsHttpSecurity.class)`, tests either fall back to default policy or fail context startup. Testing both a valid scope and a wrong scope provides concrete evidence that your detailed policy is active, rather than just an anonymous check.

### 6.4. @WithMockUser(roles) vs authorities errors during migration

`@WithMockUser(roles = "ADMIN")` normally grants authority `ROLE_ADMIN`; it does **not** grant `SCOPE_reports.read`. If the rule uses `hasAuthority("SCOPE_reports.read")`, use:

```java
@WithMockUser(authorities = "SCOPE_reports.read")
```

If the rule uses `hasRole("ADMIN")`, tests can use:

```java
@WithMockUser(roles = "ADMIN")
```

A post-upgrade `403` can simply mean the test fixture supplies the **wrong authority**; never relax production rules to `permitAll()` just to turn tests green.

## 7. WebFlux slice: @WebFluxTest and SecurityWebFilterChain

The WebFlux example must live in its own **Reactive app/test context**. Never import Servlet `HttpSecurity` into a Reactive slice.

```java
record ReactiveReportDto(String id, String owner) {}

interface ReactiveReportService {
    Mono<ReactiveReportDto> find(String id);
}

@RestController
class ReactiveReportsController {

    private final ReactiveReportService service;

    ReactiveReportsController(ReactiveReportService service) {
        this.service = service;
    }

    @GetMapping("/reactive/reports/{id}")
    Mono<ReactiveReportDto> get(@PathVariable String id) {
        return service.find(id);
    }
}
```

Security configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveReportsSecurity {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/reactive/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Test:

```java
@WebFluxTest(controllers = ReactiveReportsController.class)
@Import(ReactiveReportsSecurity.class)
class ReportsWebFluxSliceTest {

    @Autowired WebTestClient client;

    @MockitoBean ReactiveReportService service;

    @Test
    void authorizedUserMayRead() {
        when(service.find("r-1"))
            .thenReturn(Mono.just(
                new ReactiveReportDto("r-1", "alice")
            ));

        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            ))
            .get().uri("/reactive/reports/r-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.owner").isEqualTo("alice");

        verify(service).find("r-1");
    }

    @Test
    void insufficientAuthorityGets403() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("SCOPE_other.read")
            ))
            .get().uri("/reactive/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(service);
    }

    @Test
    void anonymousGets401() {
        client.get()
            .uri("/reactive/reports/r-1")
            .exchange()
            .expectStatus().isUnauthorized();

        verifyNoInteractions(service);
    }
}
```

`mockUser()` comes from `spring-security-test`'s `SecurityMockServerConfigurers`. With `@WebFluxTest` and an auto-configured `WebTestClient`, the test client is normally wired to the application context. If constructing the client **manually**, use:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

Never use `bindToController(controller)` and claim the full production `SecurityWebFilterChain` is running. Likewise, do not use `bindToServer()` against an external server expecting `mockUser()` to translate into network HTTP credentials.

## 8. Resource Server test slices: should the decoder be mocked?

When an app configures a JWT Resource Server, the security chain may require a `JwtDecoder` (Servlet) or `ReactiveJwtDecoder` (Reactive) at startup. Inside a test slice, relevant auto-configuration may be scoped out, causing a missing-decoder failure.

Servlet test example with a JWT policy:

```java
@Configuration(proxyBeanMethods = false)
class ReportsJwtSecurity {

    @Bean
    SecurityFilterChain jwtSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

In a **dedicated JWT test class**, use:

```java
@WebMvcTest(controllers = ReportsController.class)
@Import(ReportsJwtSecurity.class)
class JwtReportsSliceTest {

    @Autowired MockMvc mvc;

    @MockitoBean ReportService service;
    @MockitoBean JwtDecoder jwtDecoder;

    @Test
    void mockJwtChecksPolicyButNotSignature() throws Exception {
        when(service.find("r-1"))
            .thenReturn(new ReportDto("r-1", "alice"));

        mvc.perform(get("/api/reports/r-1")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")
                )))
            .andExpect(status().isOk());

        verifyNoInteractions(jwtDecoder);
    }
}
```

`SecurityMockMvcRequestPostProcessors.jwt()` creates a synthetic authentication, so it **never invokes the real decoder**. `@MockitoBean JwtDecoder` may only be needed so the chain starts. When testing the Bearer header/decoder interface, send `Authorization: Bearer fixture` and stub `JwtDecoder.decode("fixture")`. When testing signatures/expiration, use a real decoder and compact JWSs signed with test keys.

In the WebFlux equivalent, use `ReactiveJwtDecoder` and `mockJwt()`; never mix Servlet/reactive types. To verify real OAuth2/OIDC logins or opaque introspection, slice tests using mutators **are insufficient**: add integration tests exercising cookies/sessions/callbacks/HTTP token endpoints as appropriate.

### 8.1. Boot 4 also changes OAuth2 starter names

In Boot 4, several starters explicitly include Spring Security in their names:

```groovy
// Example of a Boot 4 OAuth2 Resource Server app:
implementation 'org.springframework.boot:spring-boot-starter-security-oauth2-resource-server'
testImplementation 'org.springframework.boot:spring-boot-starter-security-test'
testImplementation 'org.springframework.boot:spring-boot-starter-webmvc-test'
```

In Boot 3, the Resource Server starter was typically `spring-boot-starter-oauth2-resource-server`. In Boot 4, old names may remain compatible via deprecated starter artifacts during upgrades, but migrate to the new names per the migration guide and inspect the dependency graph.

## 9. Method security and test slices: the danger of mocking the service

Suppose a service implementation has:

```java
@Service
class ReportApprovalService {

    @PreAuthorize("hasAuthority('SCOPE_reports.approve')")
    public void approve(String reportId) {
        // Sensitive report operation.
    }
}
```

If `@WebMvcTest` loads only the controller and you declare:

```java
@MockitoBean ReportApprovalService approvalService;
```

then `@PreAuthorize` on the real implementation never executes. A test may return `200` for a user lacking the scope if HTTP security only checks `authenticated()`. This is **not a mock-annotation bug**; it is a boundary consequence of test slices and what you replaced.

When testing **method security**:

- Load the real service through a Spring AOP proxy with `@EnableMethodSecurity` enabled, mocking repositories/dependencies beneath it.
- Use `@SpringBootTest` if the relevant configuration is too broad for a slice.
- Write negative tests proving users missing the scope are rejected **before side effects occur**.
- For Reactive, use `@EnableReactiveMethodSecurity` and methods returning `Mono`/`Flux` in supported form.

After migration, a bare `contextLoads()` check will not catch a dropped `@EnableMethodSecurity`, missing proxy, or accidentally mocked service.

## 10. Things you must NOT do to "fix" a test slice

### 10.1. Disabling filters or excluding security auto-configuration

```java
@AutoConfigureMockMvc(addFilters = false)
```

helps some controller tests run yet **disables HTTP security checks**. When testing `401/403` or CSRF, never use this setting. You may keep a separate non-security controller test class, provided another test class exercises the real filter chain.

Likewise, excluding `SecurityAutoConfiguration` or adding `permitAll()` just to boot the context destroys the policy under test. Fix missing beans and test wiring rather than lowering security.

### 10.2. Testing only anonymous and seeing 401

If production policy requires `SCOPE_reports.read` while default security only requires login, both return `401` for anonymous. Testing anonymous alone cannot tell them apart. Add authenticated cases **with** the scope (`200`) and **without** the scope (`403`).

### 10.3. Mixing @WebMvcTest and @SpringBootTest

`@WebMvcTest` is a test slice with its own bootstrapper; `@SpringBootTest` is a full-context bootstrapper. Never put both on the same class "to load extra beans." If a slice needs specific dependencies, use `@Import` or `@MockitoBean`; if you truly need the full context, use `@SpringBootTest` with `@AutoConfigureMockMvc`.

### 10.4. Switching to @MockitoBean in the wrong place

Spring Framework's `@MockitoBean` obeys different rules from legacy `@MockBean`. Do not expect a field inside `@TestConfiguration` to behave like a normal bean declaration. Place it on the test class or use type-level declarations per contract; if a mock requires complex setup, prefer a `@Bean` fake/test implementation inside `@TestConfiguration` over misusing override annotations.

### 10.5. Fixing imports without fixing dependencies

In Boot 4, `@WebMvcTest` lives in a dedicated MVC test module. Changing only the import while omitting `spring-boot-starter-webmvc-test` still yields `package does not exist`. Check dependency management, especially split test modules and the Spring Security Test starter.

### 10.6. Fixing Mockito packages by adding conflicting dependencies

Never add a different major version of Mockito, JUnit, Spring Framework, or Spring Security just to make `@MockBean`/`@MockitoBean` compile. Doing so creates hard-to-reproduce classpath errors. Stick to Boot's BOM/plugin for your version; any override requires justification and verified compatibility.

## 11. Diagnosing upgrade errors by symptom

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `package org.springframework.boot.test.autoconfigure.web.servlet does not exist` in Boot 4 | `@WebMvcTest` package moved | Import `org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest` and add MVC test starter |
| `cannot find symbol MockBean` in Boot 4 | Boot annotation removed | Use `org.springframework.test.context.bean.override.mockito.MockitoBean` |
| `MockitoBean cannot be resolved` in Boot 3.2/3.3 | Spring Framework 6.2 not yet present | Use compatible `@MockBean` or upgrade Spring Boot along roadmap |
| `javax.servlet.*` absent on Boot 3+ | Jakarta migration | Use `jakarta.servlet.*`, check conflicting dependencies |
| `WebSecurityConfigurerAdapter` absent | Spring Security 6+ | `SecurityFilterChain` bean + modern DSL |
| `Unable to find a @SpringBootConfiguration` | Test package outside application config scan | Check test package location or specify context explicitly |
| `NoSuchBeanDefinitionException: ReportService` | Service excluded from MVC/WebFlux slice | Mock service with version-appropriate annotation |
| `NoSuchBeanDefinitionException: JwtDecoder` | JWT security chain imported without decoder | Mock decoder for policy tests, real decoder for crypto tests |
| `NoSuchBeanDefinitionException: ReactiveJwtDecoder` | JWT in WebFlux missing reactive bean | Provide reactive decoder/test config |
| `No qualifying bean of type SecurityFilterChain` or different default policy | Custom security config excluded from slice | `@Import` right configuration or use full context |
| `403` on POST despite right authority | Missing CSRF token or different policy | Separate CSRF from authorization; pass `csrf()` if required by policy |
| `@WithMockUser` has no effect | Missing security test infrastructure/listener/starter | Check Boot 4 `spring-boot-starter-security-test` and test client binding |
| `WebTestClient` exists yet `mockUser()` has no effect | Manually bound client lacks security context or targets live server | Use `bindToApplicationContext(...).apply(springSecurity())` in-process |
| `@PreAuthorize` fails to deny | Mocked service or method security disabled | Test real service via proxy, enable `@EnableMethodSecurity` |
| `@SpringBootTest` fails to inject MockMvc in Boot 4 | MockMvc not auto-configured | Add `@AutoConfigureMockMvc` and appropriate test starter |
| `TestRestTemplate` not found in Boot 4 | Split module and changed package | Add `spring-boot-resttestclient`/appropriate test starter and import right package |
| Only part of test suite executes | Different JUnit tags/source sets/test tasks | Inspect Gradle/Maven tasks and executed test counts |

The goal of this table is pinpointing the **root cause**, not treating a `401/403` status as sole proof of proper configuration.

## 12. Boot 4: easily overlooked test infrastructure changes

Alongside test slice packages, the Boot 4 migration guide highlights:

1. **Technology-specific test modules:** test classes live in dedicated MVC/WebFlux/Security modules. A single "general" test starter is no longer sufficient across all test stacks.
2. **Removal of Boot `@MockBean` and `@SpyBean`:** switch to Spring Framework annotations.
3. **`@WithMockUser` support:** include the appropriate security test starter when upgrading test dependencies.
4. **`@SpringBootTest` + MockMvc:** add `@AutoConfigureMockMvc` explicitly to configure MVC testing; do not assume a `MockMvc` bean appears automatically.
5. **`TestRestTemplate`:** package and module changed; you may need test-scoped `org.springframework.boot:spring-boot-resttestclient` and runtime `spring-boot-restclient` depending on setup. Check Javadoc for your version.
6. **`@PropertyMapping` and HTMLUnit options:** some test-configuration properties moved packages/structures; when annotation attribute compilation fails, consult the Boot 4 guide rather than hacking with casts or reflection.
7. **Test listeners/Mockito integration:** when using standalone Mockito `@Mock`/`@Captor`, check `MockitoExtension` instead of relying on removed legacy Spring Boot listeners.

This is why **migration requires verifying both compilation and runtime behavior**. A classpath change that compiles cleanly can still leave security test integration detached.

## 13. Post-migration verification suite: not just context loads

A matrix to rerun after changing versions:

| Mandatory case | Servlet MockMvc | WebFlux WebTestClient | HTTP integration |
| --- | --- | --- | --- |
| Public endpoint remains open per policy | `200` | `200` | `200` |
| Protected endpoint, anonymous | `401` or redirect | `401` or redirect | Request without credentials |
| Authenticated, wrong authority | `403` | `403` | Valid credentials missing scope |
| Authenticated, right authority | `200`, right principal | `200`, right principal | Valid HTTP credentials |
| POST without CSRF (when CSRF enabled) | `403` | `403` | Missing token/cookie |
| POST with CSRF (when required) | `200/201` | `200/201` | Real token/cookie |
| JWT helper allow/deny | `jwt()` policy | `mockJwt()` policy | Does not replace real JWT |
| Invalid-signature/expired JWT | Separate real decoder test | Separate real decoder test | `401` from Bearer JWS |
| Method security | Real service via proxy | Real reactive service | Full context if needed |
| Different tenant/owner | `403/404` per policy | `403/404` per policy | IDOR/cross-tenant tests |
| Custom filter/entry point | Real filter | Real Reactive WebFilter | Credential header over wire |

Pay special attention:

- `@WithMockUser`, `jwt()`, `mockJwt()`, and `mockOidcLogin()` pre-populate authentication; they **do not** verify passwords, JWT signatures, opaque introspection, or OAuth2 redirects/state/code exchange.
- `@WebMvcTest` may mock services; that does not test `@PreAuthorize` on the real service.
- `@WebFluxTest` needs the real `SecurityWebFilterChain` and Reactor Context; never use Servlet `SecurityContextHolder` to simulate reactive identity.
- `@SpringBootTest(RANDOM_PORT)` runs a real HTTP server; thread-local mock auth annotations do not cross the network.

**Post-upgrade criteria:** *allow* and *deny* tests still yield exact outcomes, policy beans are loaded properly, and authentication steps simulated by test slices are covered separately at the required integration tier.

## 14. Controlled upgrade roadmap

### Step 1 — Capture the real baseline

Record:

- Spring Boot plugin/BOM and Java version.
- Actual resolved Spring Framework/Security versions.
- Runtime stack (Servlet, Reactive, or both for separate concerns).
- List of `@WebMvcTest`, `@WebFluxTest`, `@DataJpaTest` slices if present, and active mock annotations.
- `@Import`ed security configurations, custom filters, method security, and external dependencies like JWT decoders.
- The `200/401/403` matrix and critical policies currently verified.

Run the baseline suite on the old version before making edits, saving test outcomes and known limits.

### Step 2 — Upgrade build/JDK per compatibility matrix

Use a unified Java toolchain and dependency management; do not jump Spring Security ahead by a major version while pinning old Boot without an explicit compatibility strategy. Check Jakarta imports across production and test code when moving Boot 2 → 3. For Boot 4, update test starters and new packages.

When crossing multiple major versions at once, consider stepping through an intermediate release to isolate build, Jakarta, DSL, Mockito, and modularization issues.

### Step 3 — Fix security configuration before editing assertions

Migrate `WebSecurityConfigurerAdapter`/`antMatchers` to modern DSL and redefine `SecurityFilterChain`/`SecurityWebFilterChain`. Preserve rule semantics, matcher order, entry points, and fallbacks. Never edit expected `401/403` values to legitimize an unintended policy shift.

### Step 4 — Update test dependencies, imports, and mock annotations

Follow the **exact version column**:

```text
Boot 3.3 or older:
  @WebMvcTest / @WebFluxTest from org.springframework.boot.test.autoconfigure...
  @MockBean from org.springframework.boot.test.mock.mockito

Boot 3.4–3.5:
  Test slices remain in org.springframework.boot.test.autoconfigure...
  Prefer @MockitoBean from Spring Framework 6.2+

Boot 4.x:
  @WebMvcTest -> org.springframework.boot.webmvc.test.autoconfigure
  @WebFluxTest -> org.springframework.boot.webflux.test.autoconfigure
  @MockitoBean / @MockitoSpyBean -> Spring Framework
  Include the corresponding MVC/WebFlux/Security test starters
```

If tests use `@MockBean` inside `@Configuration`, **redesign where overrides are placed** rather than merely swapping imports.

### Step 5 — Reconfirm slice boundaries

Every test class must answer:

- Which controller class is under test?
- Which security configuration is loaded via `@Import`?
- Which dependencies are mocked, and do any mocks shadow policies under test?
- Do requests pass through real filters?
- Where do users/authorities/tenants originate?
- When using JWT/OAuth2/OIDC mutators, is real validation tested elsewhere?

### Step 6 — Run tests and inspect real outputs

Following project process, compile and run unit/slice tests, integration tests, and contract tests. Do not look only at a green build: verify **test counts**, skipped tests, JUnit reports, per-case security statuses, and stack traces of any context failures.

Never set `addFilters=false` or `permitAll()` just to force a suite green when the goal is security regression testing.

### Step 7 — Update CI and migration documentation

Migration notes should specify which imports changed, which test starters were added, which policies were verified, and which steps still lack integration coverage. You can add linters/static checks to flag `@MockBean` on Boot 4 branches or `javax.servlet` on Boot 3+ branches, with sensible exclusions matching project structure.

## 15. Hands-on exercises

1. Prepare a `@WebMvcTest` test using `@MockBean` and Boot 3.3 imports. Record source imports and behavior when users with/without `SCOPE_reports.read` hit the endpoint.
2. On Boot 3.4+, switch `@MockBean` to `@MockitoBean` (Spring Framework 6.2+) in the test class without changing security rules. Verify the `200/401/403` triad.
3. When moving to Boot 4, update `@WebMvcTest`/`@AutoConfigureMockMvc` packages and add `spring-boot-starter-webmvc-test` and `spring-boot-starter-security-test`. Rerun tests; explain why omitting a test starter breaks imports even when business code is unchanged.
4. Build a `@WebFluxTest` variant for `ReactiveReportsController`, using a real `SecurityWebFilterChain` and mocking the reactive service. Run valid/wrong-scope and anonymous tests, then temporarily remove `@Import(ReactiveReportsSecurity.class)` on a scratch branch to observe which test detects the altered policy.
5. Migrate a Servlet filter test from `javax.servlet.*` to `jakarta.servlet.*` and verify no legacy Servlet 2.x library enters the Boot 3+ classpath.
6. Add JWT Resource Server in a dedicated test class using `@MockitoBean JwtDecoder` and `jwt()` to test authorization. Add an HTTP integration test sending real signed Bearer JWTs and bad-signature tokens to verify the decoder.
7. Try mocking a service carrying `@PreAuthorize`; explain why the controller test no longer enforces method policy. Restore the real service in an integration test.
8. Build a version-by-version table of build/import/bean changes alongside the `200/401/403` list, executed test counts, and which validation layers remain simulated.

**Completion criteria:** after migration, test slice annotations come from **the exact packages and modules** of the active Spring Boot version; security beans and collaborators load at the proper scope; Mockito overrides behave per generation; and tests prove both **allow and deny paths** rather than merely compiling or loading contexts.

## References

- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): new test modules/starters, package organization, `@MockBean` replacement, and testing changes.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@WebMvcTest`, `@WebFluxTest`, and slice boundaries.
- [Spring Boot 4 — WebMvcTest Javadoc](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/webmvc/test/autoconfigure/WebMvcTest.html): package and auto-configured components.
- [Spring Boot 4 — WebFluxTest Javadoc](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/webflux/test/autoconfigure/WebFluxTest.html): package, bean scanning, and `WebTestClient`.
- [Spring Framework — Bean Override in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html): `@MockitoBean`, `@MockitoSpyBean`, and override semantics.
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): integrating security filters into `MockMvc`.
- [Spring Security — WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): reactive `springSecurity()` and `WebTestClient`.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests` and request matchers.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): proxies and `@PreAuthorize`.
