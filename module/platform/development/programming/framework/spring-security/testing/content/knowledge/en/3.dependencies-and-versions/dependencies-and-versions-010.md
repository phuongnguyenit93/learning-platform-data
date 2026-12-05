# Identifying Legacy Configuration or Annotations Before Copying Examples

A Spring Security code snippet may have been valid at the time it was written, yet no longer compile or no longer represent the recommended configuration style in a current project. When reading a tutorial, the first question should not be "Does this code look familiar?" but rather **which Spring Boot, Spring Framework, and Spring Security version was it written for, which JUnit generation does it use, and does it run on Servlet or Reactive?**

This lesson helps you recognize common legacy indicators in authentication and authorization test examples: `WebSecurityConfigurerAdapter`, `antMatchers()`, `authorizeRequests()`, `@EnableGlobalMethodSecurity`, JUnit 4 `@RunWith`, Spring Boot mock annotations, legacy Security DSL styles, and incorrect assumptions about HTTP statuses. After recognizing them, you will know how to migrate examples to current configurations and verify that tests still pass through the real security chain.

This content belongs to the **Dependencies and Versions** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive** applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and permitted or denied test cases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize signs that a Spring Security example was written for an older API generation.
2. Distinguish removed APIs, deprecated APIs, and APIs that remain valid yet are no longer the preferred choice.
3. Choose replacement configurations matching the Spring Security version and Servlet/Reactive application type.
4. Migrate JUnit 4 examples to JUnit Jupiter when the project uses JUnit 5.
5. Update tests when migrating from `@MockBean`/`@SpyBean` to the new Spring Framework APIs.
6. Spot false assumptions about `401`, `403`, `302`, CSRF, role/authority, and mock JWTs.
7. Evaluate a legacy snippet before copying it into a project.

## 2. Three Statuses to Distinguish When Encountering Older APIs

Not every older API carries the same risk. Before making changes, determine which status it falls under:

| Status | Meaning | How to Handle |
|---|---|---|
| **Removed** | The API has been removed from the active version; code will not compile with current dependencies | Replace with an API supported in the active version line |
| **Deprecated** | The API still compiles, but the vendor recommends migrating; it may be removed in the next major release | Plan migration and check the migration guide |
| **Discouraged / legacy style** | The API remains valid, though a clearer, safer, or more extensible style exists | Consider updating to current conventions; do not change mechanically without understanding semantics |

Examples:

- `WebSecurityConfigurerAdapter` was removed in Spring Security 6.0.
- `@EnableGlobalMethodSecurity` is a legacy API; use `@EnableMethodSecurity` for new configurations.
- `@MockBean` still exists in Boot 3.4/3.5 but is deprecated; Boot 4 removed it.
- `@WithMockUser` remains a valid Spring Security Test API, not an obsolete annotation simply because it appears in an older article.
- Lambda DSL configuration is the recommended style; not every legacy method-chaining overload was removed at the same time.

**Do not conclude an API is obsolete based solely on an article's publication year.** Check packages, artifacts, Javadoc, and the actual versions on the classpath.

## 3. Identifying the Spring Generation Before Evaluating a Snippet

| Platform | Typical Bundled Spring Framework | Typical Bundled Spring Security | What to Watch Out For |
|---|---|---|---|
| Spring Boot 2.x | Framework 5.x | Security 5.x | Many examples use legacy adapters and matchers; JUnit 4 may still be common |
| Spring Boot 3.x | Framework 6.x | Security 6.x | Java 17+, bean-based configuration, Jakarta namespace, JUnit Jupiter commonly used |
| Spring Boot 4.x | Framework 7.x | Security 7.x | Test starters split by module, Boot test packages may change; Security 7 APIs require checking matching docs |

This table identifies **major lines**, not a substitute for the dependency tree. A project may override versions or use Spring Framework/Security without Boot. Before porting code, check:

**Maven**

```bash
./mvnw dependency:tree -Dscope=test
./mvnw help:effective-pom
```

**Gradle**

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-core --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
```

Focus on `spring-security-core`, `spring-security-web`, `spring-security-config`, `spring-security-test`, `spring-test`, and OAuth2 modules if the application uses JWT/OIDC. Select documentation from the matching version line before replacing APIs.

## 4. Recognizing Legacy Servlet Configuration: `WebSecurityConfigurerAdapter`

A very clear sign in older articles is extending a base class:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig extends WebSecurityConfigurerAdapter {

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http
            .authorizeRequests()
                .antMatchers("/public/**").permitAll()
                .antMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            .and()
            .formLogin();
    }
}
```

This style was once widespread, but `WebSecurityConfigurerAdapter` was deprecated in Spring Security 5.7 and removed in Spring Security 6.0. When a project uses Security 6.x/7.x, you cannot simply copy the class above and expect the compiler to accept it.

### 4.1. Current Bean-Based Style

Define a `SecurityFilterChain` bean taking `HttpSecurity`:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

Import `Customizer`, `Bean`, `Configuration`, `HttpSecurity`, and `SecurityFilterChain` accordingly. In real applications, multiple `SecurityFilterChain` beans can be separated using `@Order` and `securityMatcher(...)`; when multiple chains exist, each chain's order and matcher directly affect test results.

**Why does this matter for tests?** `MockMvc` needs to use the filter chain registered by Spring. If a test slice does not load the `SecurityFilterChain` bean, a request reaching the controller may not reflect production configuration policies.

### 4.2. Adapting Tests to the New Configuration

HTTP tests do not depend on the old adapter class. They need a Spring context containing the security chain bean and an integrated `MockMvc`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class AdminAccessTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(roles = "USER")
    void userCannotAccessAdmin() throws Exception {
        mvc.perform(get("/admin/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanAccessAdmin() throws Exception {
        mvc.perform(get("/admin/reports"))
           .andExpect(status().isOk());
    }
}
```

This is an illustrative Boot 3.x example. For Boot 4.x, use the test starters and annotation imports matching the Boot 4 line; `@WithMockUser` and `MockMvc` remain the APIs to consult in Spring Security Test and Spring Framework respectively.

## 5. Recognizing Legacy Matchers: `antMatchers` and `mvcMatchers`

An older example often contains:

```java
http.authorizeRequests()
    .antMatchers("/api/public/**").permitAll()
    .mvcMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated();
```

The matcher builders `antMatchers()` and `mvcMatchers()` were removed in Spring Security 6.0 alongside the DSL transition. New configurations use `authorizeHttpRequests()` and `requestMatchers()`:

```java
http.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/api/public/**").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
);
```

### 5.1. Do Not Only Rename Methods

When migrating matchers, check carefully:

- **Rule order:** specific rules must precede general rules such as `anyRequest()`.
- **Request matcher type:** `requestMatchers(String...)` chooses a matcher suited to the classpath and environment; if special semantics are needed, declare an explicit `RequestMatcher`.
- **HTTP method:** if only GET is allowed, pass the HTTP method or use an explicit matcher to avoid unintentionally permitting POST/DELETE.
- **Servlet path and context path:** endpoints may be deployed under a different servlet path; check the actual request constructed by the test.
- **Multiple filter chains:** `securityMatcher(...)` selects the chain before authorization matchers inside that chain are evaluated.

Example permitting only GET in a public area:

```java
.requestMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
.requestMatchers("/api/catalog/**").authenticated()
```

In tests, include at least one request with the allowed method and one with another method to verify the policy is not accidentally loosened.

### 5.2. Writing Tests to Verify Matchers

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

@Test
void publicGetIsAllowed() throws Exception {
    mvc.perform(get("/api/catalog/items"))
       .andExpect(status().isOk());
}

@Test
void catalogWriteStillRequiresAuthentication() throws Exception {
    mvc.perform(post("/api/catalog/items").with(csrf()))
       .andExpect(status().isUnauthorized());
}
```

Status `401` in the second example assumes the API uses an authentication entry point returning Unauthorized. The request sends `csrf()` so it is not rejected by the CSRF filter before authorization matchers are evaluated. If the application uses form login, anonymous requests may be redirected `302`; tests must match actual configuration. Write separate missing/invalid-token POST cases to test CSRF.

## 6. Recognizing `authorizeRequests` and Migrating to `authorizeHttpRequests`

`authorizeRequests()` is the legacy Servlet authorization DSL. In newer configurations, use:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/health").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

`authorizeHttpRequests` uses Spring Security's newer authorization mechanism and clarifies request authorization handling. When reading older articles, do not mistakenly assume `authorizeRequests` and `authorizeHttpRequests` are merely identical aliases with zero differences; read the migration/authorization docs of your version if the app uses custom voters, expression handlers, or complex matchers.

**Reactive has its own DSL.** In WebFlux, configuration goes through `ServerHttpSecurity` and `SecurityWebFilterChain`; authorization normally uses `authorizeExchange(...)`:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchange -> exchange
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated()
        )
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

Do not copy Servlet's `HttpSecurity`/`SecurityFilterChain` into WebFlux, and do not blindly search-and-replace `authorizeExchange` with `authorizeHttpRequests`. The two stacks have distinct abstractions and APIs.

## 7. Recognizing Legacy Method Security Configuration

Legacy example:

```java
@Configuration
@EnableGlobalMethodSecurity(prePostEnabled = true)
class MethodSecurityConfig {
}
```

`@EnableGlobalMethodSecurity` is the legacy configuration; in newer applications, use:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

By default, `@EnableMethodSecurity` enables pre/post annotations such as `@PreAuthorize` and `@PostAuthorize`. If the application uses `@Secured` or JSR-250 `@RolesAllowed`, explicitly enable the corresponding options, such as `securedEnabled = true` or `jsr250Enabled = true`, rather than assuming every kind of method annotation is enabled automatically.

### 7.1. Method Security Tests Must Not Call Manually Instantiated Objects

This test is unreliable if the goal is to verify `@PreAuthorize`:

```java
ReportService service = new ReportService(repository);
service.readSensitiveReport();
```

An object created with `new` does not go through the Spring AOP proxy. Tests must inject a Spring-managed bean:

```java
@SpringJUnitConfig(MethodSecurityTest.Config.class)
class MethodSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCanRead() {
        reportService.readSensitiveReport();
    }

    @Test
    @WithMockUser(authorities = "SCOPE_other")
    void wrongScopeIsDenied() {
        assertThrows(AccessDeniedException.class,
                () -> reportService.readSensitiveReport());
    }
}
```

The test configuration must enable `@EnableMethodSecurity`, register `ReportService` as a Spring bean, and supply needed collaborators. You can mock the repository with `@MockitoBean` if supported by your version, while keeping the protected service as a real bean.

## 8. Recognizing JUnit 4 in Older Test Examples

An older example often uses:

```java
@RunWith(SpringRunner.class)
public class SecurityTests {

    @Before
    public void setUp() { }

    @Test
    public void testAccess() { }
}
```

This is JUnit 4: `@RunWith`, `@Before`, `org.junit.Test`. If the project uses JUnit Jupiter, migrate to:

```java
@ExtendWith(SpringExtension.class)
class SecurityTests {

    @BeforeEach
    void setUp() { }

    @Test
    void accessIsChecked() { }
}
```

Import from `org.junit.jupiter.api.*` and `org.junit.jupiter.api.extension.ExtendWith`. In Spring Boot tests using `@SpringBootTest`, `@WebMvcTest`, or `@WebFluxTest`, `SpringExtension` is already integrated; you do not need to add `@ExtendWith(SpringExtension.class)` just to make autowiring work.

Do not mechanically convert every JUnit 4 test: if the project intentionally uses the Vintage Engine to run legacy tests, `@RunWith(SpringRunner.class)` may still be valid. Standardize the test framework within a module and avoid accidentally importing `@Test` from both generations.

## 9. Recognizing Legacy Mock Annotations

In older Boot examples, you may encounter:

```java
@MockBean
ReportService reportService;
```

Transition milestones:

| Platform | Appropriate API |
|---|---|
| Boot 3.0–3.3 / Framework 6.0–6.1 | Boot's `@MockBean`, `@SpyBean` or manual Mockito |
| Boot 3.4–3.5 / Framework 6.2 | Prefer `@MockitoBean`, `@MockitoSpyBean`; legacy Boot API deprecated |
| Boot 4.x / Framework 7.x | Use the new Framework annotations; legacy Boot annotations removed |

The new annotations live in `org.springframework.test.context.bean.override.mockito`. They belong to `spring-test`, not `spring-security-test`. If using `@MockitoBean` to mock a `@PreAuthorize`-annotated service, the test may bypass both method implementation and proxy; mock repositories/clients instead of mocking the service under verification.

## 10. Recognizing Legacy Security DSL vs. Lambda DSL

Some tutorials write old method-chaining styles:

```java
http
    .csrf().disable()
    .authorizeHttpRequests()
        .anyRequest().authenticated()
    .and()
    .httpBasic();
```

In newer Security lines, lambda DSL is clearer and avoids relying on `.and()` chaining:

```java
http
    .csrf(csrf -> csrf.disable())
    .authorizeHttpRequests(authorize -> authorize
        .anyRequest().authenticated()
    )
    .httpBasic(Customizer.withDefaults());
```

No-argument configuration methods such as `csrf()`, `headers()`, and `httpBasic()` were deprecated during the transition to lambda DSL in Security 6.1; lambda overloads are the preferred choice for new code. When upgrading to Security 7, check the migration guide because the legacy overloads may have been removed.

Do not disable CSRF solely to make POST tests pass. Disable it only when the application's security model permits and for a clear reason. For applications using cookies/sessions, CSRF is usually a critical protection layer; tests should verify both valid tokens and missing/invalid tokens.

## 11. Recognizing HTTP Test Examples with False Assumptions

A test snippet may use valid APIs yet hold expectations that do not match your application. Before copying, verify these assumptions:

| Claim in Older Article | What to Verify |
|---|---|
| "Anonymous always returns `401`" | Form login may redirect `302`; the API's entry point determines the response |
| "Logged in with wrong role is always `403`" | Usually true for authorization, though CSRF/another filter may reject earlier |
| "Having the role means POST succeeds" | CSRF may be enabled; the request needs a token |
| "`@WithMockUser` tests login" | The annotation only sets a mocked authentication; it does not call login endpoints/password providers |
| "`jwt()` proves the token is valid" | The helper mocks authentication; it does not verify signatures/JWK/issuer/audience |
| "`MockMvc` automatically has every filter" | Only when setup/context integrates the proper filter chain |
| "`WebTestClient` always runs WebFlux" | Can be used with MVC or HTTP servers; verify the application stack |
| "Test slices load all Security config" | `@WebMvcTest`/`@WebFluxTest` restrict the context; `@Import` may be needed |
| "Mocking the service is enough to test `@PreAuthorize`" | Mocks replace real logic; the real service bean/proxy must be tested separately |

### 11.1. Distinguishing `401`, `403`, and `302`

- **401 Unauthorized:** the request lacks valid authentication per the application's entry point.
- **403 Forbidden:** authentication is established but permissions are insufficient, or another filter (such as CSRF) rejected the request.
- **302 Found:** the application may redirect anonymous users to a login page in a form-login flow.

When writing tests, document the authentication entry point configuration clearly. If an API should return 401, configure it with Basic/Bearer or an appropriate entry point; do not change assertions from 302 to 401 without changing the configuration.

### 11.2. Roles and Authorities Are Not Identical Strings

`@WithMockUser(roles = "ADMIN")` creates the `ROLE_ADMIN` authority. It matches `hasRole("ADMIN")`. If the rule uses `hasAuthority("ADMIN")`, you need:

```java
@WithMockUser(authorities = "ADMIN")
```

With OAuth2 scopes, authorities usually take the form `SCOPE_reports.read`. Tests must supply the exact authority used by the converter and authorization rule.

## 12. Recognizing Servlet vs. Reactive Mix-Ups

| Component | Servlet / MVC | Reactive / WebFlux |
|---|---|---|
| Chain configuration | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| HTTP test client | `MockMvc` | `WebTestClient` |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Request matcher | `requestMatchers` | `pathMatchers` |
| Security context | Usually tied to `SecurityContextHolder` | Propagated via Reactor Context |
| Mock user per request | `.with(user("lan"))` | `.mutateWith(mockUser("lan"))` |
| Mock JWT | `.with(jwt())` | `.mutateWith(mockJwt())` |

Do not rename APIs with find-and-replace. If an old article uses Servlet while your project uses WebFlux, convert the **security chain**, **builder**, **matcher**, **test client**, and **security context model** together.

Current Reactive example:

```java
@Bean
SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchange -> exchange
            .pathMatchers("/public/**").permitAll()
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated()
        )
        .build();
}
```

Reactive test:

```java
client.mutateWith(mockUser("lan").roles("USER"))
      .get().uri("/admin/reports")
      .exchange()
      .expectStatus().isForbidden();
```

Ensure `WebTestClient` is bound to Reactive Security, such as via `apply(springSecurity())` when constructing the client from context.

## 13. Recognizing Changed Packages and Namespaces

When migrating Spring Boot 2.x to 3.x, Spring Framework 6 and Jakarta EE 9 moved namespaces from `javax.*` to `jakarta.*` for the Servlet API and many related Jakarta APIs.

Legacy example:

```java
import javax.servlet.Filter;
import javax.servlet.http.HttpServletRequest;
```

In a Servlet application on the current Jakarta generation:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletRequest;
```

Do not replace every `javax.*` package automatically: some Java SE packages such as `javax.crypto` and `javax.net` still belong to the JDK. Migrate only APIs that moved to the Jakarta namespace, and check Servlet container and dependency versions.

Similarly, packages for Boot test annotations can change when Boot 4 splits test starters by module. For example, Boot 3 uses `org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest`; Boot 4 uses the module-scoped package `org.springframework.boot.webflux.test.autoconfigure.WebFluxTest`. Check version-matched Javadoc before changing imports.

## 14. Process for Evaluating a Legacy Snippet Before Copying

Use this checklist to evaluate code found in blogs, Stack Overflow, old repositories, or internal docs:

1. **Note source and version:** which Boot/Security/Framework/JUnit version does the snippet target? Is a version stated?
2. **Identify web stack:** Servlet/MVC or WebFlux/Reactive? Look for `SecurityFilterChain` vs. `SecurityWebFilterChain`.
3. **Scan for removed APIs:** are there `WebSecurityConfigurerAdapter`, `antMatchers`, `mvcMatchers`, or `javax.servlet` packages in a Jakarta project?
4. **Scan for deprecated APIs:** are there `@EnableGlobalMethodSecurity`, `@MockBean`, `@SpyBean`, or no-arg DSL methods?
5. **Check JUnit:** `org.junit.Test`/JUnit 4 or `org.junit.jupiter.api.Test`/Jupiter? Which engine is enabled in the build?
6. **Check dependencies:** are `spring-security-test`, `spring-test`, JUnit, and test starters on compatible lines?
7. **Check the security chain:** does `MockMvc`/`WebTestClient` actually traverse the filter chain under test?
8. **Check policy:** do rule matchers have the right path/method/order? Do roles/authorities have the right prefixes?
9. **Check HTTP expectations:** should anonymous return 401 or 302? Could CSRF cause POST to return 403 before authorization?
10. **Check mock boundaries:** what state do `@WithMockUser`, `jwt()`, and `mockJwt()` simulate, and which verification steps do they skip?

If the article's version cannot be determined, treat it as **inspiration**, then rebuild the example using the official Reference/Javadoc for your current dependencies.

## 15. Quick Conversion Table

| Legacy Example | Current Approach | Notes |
|---|---|---|
| `extends WebSecurityConfigurerAdapter` | `SecurityFilterChain` bean | Servlet; multiple chains require ordering |
| `authorizeRequests()` | `authorizeHttpRequests(...)` | Servlet authorization |
| `antMatchers()` / `mvcMatchers()` | `requestMatchers()` or explicit matcher | Check HTTP method, path, servlet path |
| `@EnableGlobalMethodSecurity` | `@EnableMethodSecurity` | Enable secured/JSR-250 explicitly when needed |
| `@RunWith(SpringRunner.class)` | `@ExtendWith(SpringExtension.class)` or Boot annotations | Only when using JUnit Jupiter |
| `@MockBean` / `@SpyBean` | `@MockitoBean` / `@MockitoSpyBean` | Framework 6.2+; Boot 3.4 deprecated old API, Boot 4 removed it |
| `.csrf().disable()` | `.csrf(csrf -> csrf.disable())` | Disable only if application policy requires it |
| `.and()` in DSL | Lambda DSL | Write each configurer explicitly |
| `javax.servlet.*` | `jakarta.servlet.*` | When moving to Jakarta platform |
| `SecurityFilterChain` in WebFlux | `SecurityWebFilterChain` | Do not use Servlet config for Reactive |
| `MockMvc` for Reactive | `WebTestClient` | Use the test client matching the stack |

This table is a migration guide, not an automated script. Read the migration guide whenever a snippet uses custom matchers, authentication providers, session management, or multiple filter chains.

## 16. Practice Exercise

An older project has this configuration:

- `WebSecurityConfigurerAdapter`.
- `authorizeRequests()` and `antMatchers()`.
- `@EnableGlobalMethodSecurity(prePostEnabled = true)`.
- JUnit 4 `@RunWith(SpringRunner.class)`.
- `@MockBean` on a service carrying `@PreAuthorize`.
- Anonymous test expecting `401` by default, and a POST test sending no CSRF.

Perform the following:

1. Identify the actual Boot/Framework/Security/JUnit versions in the dependency tree.
2. Convert the Servlet config to `SecurityFilterChain`, `authorizeHttpRequests`, and `requestMatchers`.
3. Convert method security to `@EnableMethodSecurity`, enabling the right option for the annotations the service uses.
4. Migrate tests to Jupiter if the project uses JUnit 5; remove legacy `@RunWith` and `@Before`.
5. Change the service mock into a repository/client mock if the goal is to test `@PreAuthorize` on the real service.
6. Configure an appropriate entry point or adjust the `401`/`302` expectation to match the real flow.
7. Add a CSRF token for the succeeding POST case and a missing-token case to verify protection.
8. Write one denied test and one allowed test through `MockMvc`; if the project is WebFlux, convert everything to the Reactive chain and `WebTestClient`.

**Completion criteria:** the updated code compiles on the exact version, tests traverse the security chain, both allowed and denied cases exist, and no false assumptions remain regarding login, roles, CSRF, or JWTs.

## 17. Official References

- [Spring Security — Configuration Migrations](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): Java and bean-based Security configuration.
- [Spring Security — Lambda DSL](https://docs.spring.io/spring-security/reference/migration-7/configuration.html): writing lambda DSL and changes in Security 7.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests` and request matchers.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `@Secured`.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) and [Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): stack-specific test APIs.
- [Spring Boot 3.4 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.4-Release-Notes): deprecation of `@MockBean`/`@SpyBean`.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): package and test starter changes.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html): TestContext, JUnit Jupiter, MockMvc, and WebTestClient.

> **Guiding rule:** never copy a snippet simply because it used to work. Determine the version, web stack, API status, and testing goal; then update the configuration and verify that requests genuinely traverse the protection layer under test.
