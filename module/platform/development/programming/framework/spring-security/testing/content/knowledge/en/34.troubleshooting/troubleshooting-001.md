# @WithMockUser Has No Effect Because the Test Listener or Context Was Not Loaded

## 1. Symptom: @WithMockUser Is Declared, Yet Requests Are Still Rejected

You want to test a `GET /api/me` endpoint that is only accessible to logged-in users. The test looks reasonable:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void meReturnsAlice() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));
}
```

However, one of the following symptoms appears:

- The request still returns **401 Unauthorized** as if anonymous.
- The request returns **403 Forbidden**, or redirects with **302** to the login page instead of 200.
- The controller reading `Authentication` or `@AuthenticationPrincipal` receives `null`.
- A test calling a service with `@PreAuthorize` does not receive the right Authentication, or the annotation never blocks the call.
- A WebFlux test returns `Mono.empty()` when reading `ReactiveSecurityContextHolder.getContext()`.
- A test passes locally but fails in CI or when run in isolation.

The cause may be that **Spring TestContext / `WithSecurityContextTestExecutionListener` did not run**, **the HTTP test infrastructure does not integrate Spring Security**, or **the test is calling code outside the Spring container/proxy**. These symptoms can also stem from other authentication configurations or actual policies; do not conclude a missing listener solely from the status code.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and HTTP protection using `spring-security-test` in Servlet/MockMvc and Reactive/WebTestClient; in addition to `@WithMockUser`, it covers SecurityContext, mocked JWT/OAuth2/OIDC, and allowed or denied cases. This lesson dives into **how to make test annotations actually participate in the execution context**, and then verify the right security behavior rather than merely making a test "green."

After this lesson, learners will be able to:

1. Describe the roles of `@WithMockUser`, `SpringExtension`, Spring TestContext, and security test listeners.
2. Verify whether the annotation has created an `Authentication` in the test.
3. Attach the proper SecurityFilterChain to MockMvc; avoid confusing `standaloneSetup` with `webAppContextSetup`.
4. Distinguish `@SpringBootTest`, `@WebMvcTest`, and missing `@AutoConfigureMockMvc`/security configuration.
5. Diagnose `@PreAuthorize` not working due to missing `@EnableMethodSecurity` or proxy.
6. Configure the corresponding setup for Reactive with `ReactorContextTestExecutionListener` and `WebTestClient`.
7. Build a 200/401/403 matrix, safe logging, and a repeatable troubleshooting workflow in CI.

## 2. What Does @WithMockUser Actually Do?

`@WithMockUser` is an annotation from `spring-security-test`. It instructs Spring Security Test to **create a mock Authentication** with the specified username and set of authorities/roles. It does not call a login endpoint, verify a password, or issue a real JWT.

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "alice", roles = {"USER", "REPORT_READER"})
void example() {
    // Requires Spring TestContext infrastructure and security listeners.
}
```

By default, with `roles = "USER"`, the Authentication has the authority `ROLE_USER`. If a security rule uses `hasAuthority("SCOPE_reports.read")`, `@WithMockUser(roles = "USER")` does **not** satisfy that rule; use `authorities = "SCOPE_reports.read"` for scenarios requiring the corresponding authority.

### 2.1. What the Annotation Does Not Do on Its Own

| Expected behavior | Does `@WithMockUser` do it itself? | What component is needed? |
| --- | --- | --- |
| Provide username/roles for Spring Security Test | **Yes**, if the listener runs | Spring TestContext and `WithSecurityContextTestExecutionListener` |
| Start the Spring ApplicationContext | **No** | `@SpringBootTest`, `@WebMvcTest`, `@SpringJUnitConfig`… |
| Integrate SecurityFilterChain into a custom MockMvc | **No** | `springSecurity()` or properly auto-configured MockMvc |
| Verify password with `UserDetailsService` | **No** | HTTP Basic/form login through a real authentication filter |
| Verify JWT signature/issuer/audience | **No** | Resource server decoder and a raw bearer token |
| Create a principal of type `Jwt`/`OidcUser` | **No** | `jwt()`/`mockJwt()` or `oidcLogin()`/`mockOidcLogin()` |
| Enable method security proxy | **No** | `@EnableMethodSecurity`/`@EnableReactiveMethodSecurity` and a Spring bean |
| Ensure requests go through Reactive WebFilters | **No** | `WebTestClient` and `springSecurity()` for the right stack |

Therefore, do not treat `@WithMockUser` as a "log the user in" call independent of the Spring test infrastructure.

## 3. Path from Annotation to HTTP Request

### 3.1. On Servlet/MockMvc

```mermaid
flowchart TD
    A["JUnit Jupiter executes @Test"] --> B["SpringExtension / Spring TestContext"]
    B --> C["WithSecurityContextTestExecutionListener"]
    C --> D["Reads @WithMockUser and creates SecurityContext"]
    D --> E["TestSecurityContextHolder / SecurityContextHolder"]
    E --> F["MockMvc integrated with springSecurity()"]
    F --> G["FilterChainProxy / SecurityFilterChain"]
    G --> H["Controller or method-security proxy"]
    H --> I["Assertion 200 / 401 / 403"]
    X["Plain JUnit + annotation, missing TestContext"] -. "Does not reach step C" .-> C
    Y["MockMvc standalone, missing security integration"] -. "Breaks at step F/G" .-> F
```

This is the logical model. `WithSecurityContextTestExecutionListener` sets up the SecurityContext at the appropriate stage of the test lifecycle; `spring-security-test` also provides request post-processors to integrate with MockMvc. If one link is missing, the annotation may take effect **in the test body** without propagating into the **request** sent through MockMvc.

### 3.2. On Reactive/WebFlux

```mermaid
flowchart TD
    A["JUnit + Spring TestContext"] --> B["WithSecurityContextTestExecutionListener"]
    B --> C["Authentication from @WithMockUser"]
    C --> D["ReactorContextTestExecutionListener"]
    D --> E["Publisher's Reactor Context"]
    E --> F["Reactive method security / WebFlux security"]
    F --> G["StepVerifier or WebTestClient"]
    P["Missing Reactor listener / missing springSecurity()"] -. "Context not propagated properly" .-> E
```

Servlet typically accesses Authentication via `SecurityContextHolder` on the processing thread, whereas Reactive security uses `ReactiveSecurityContextHolder` and **Reactor Context**. The annotation is the same, but the test infrastructure and observation points differ.

## 4. First Step: Is Spring TestContext Present, or Only JUnit?

The following test **is not integrated with Spring TestContext**, even if `spring-security-test` is on the classpath:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

class PlainJunitTest {

    @Test
    @WithMockUser(username = "alice")
    void thisAnnotationAloneDoesNotStartSpringTestContext() {
        // No SpringExtension/@SpringJUnitConfig/@SpringBootTest.
    }
}
```

JUnit Jupiter only sees a Java annotation; it does not know on its own to create a SecurityContext using Spring Security's factory. For the listener to run, the test must be executed by the **Spring TestContext Framework**.

Common setups:

```java
// Spring Boot integration test:
@SpringBootTest
class FullContextTest { }

// Spring MVC slice:
@WebMvcTest(controllers = IdentityController.class)
class MvcSliceTest { }

// Spring Test without Boot:
@SpringJUnitConfig(classes = MethodSecurityConfig.class)
class MethodSecurityTest { }

// Explicit declaration form:
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = MethodSecurityConfig.class)
class AnotherMethodSecurityTest { }
```

These annotations are **not completely interchangeable**: `@WebMvcTest` only loads a test slice, `@SpringBootTest` loads a broader application context, and `@SpringJUnitConfig` can use a minimal context for a service. With Boot, `@SpringBootTest` and `@WebMvcTest` include `SpringExtension` as a meta-annotation.

### 4.1. Put the Right Dependencies on the Test Classpath

With Spring Boot 3.x:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

`spring-boot-starter-test` provides Spring Test/JUnit; `spring-security-test` provides `@WithMockUser`, listeners, and security test configurers. Spring Boot 4.x versions have different test starter/auto-configuration package structures; use dependencies and imports compatible with the right BOM instead of mixing Boot 3/4 examples.

**Do not assume "importing `@WithMockUser` compiles" means the listener ran.** An annotation can exist on the classpath without any extension processing it.

## 5. Check Whether WithSecurityContextTestExecutionListener Participates

`WithSecurityContextTestExecutionListener` is the component in `spring-security-test` that reads annotations such as `@WithMockUser`/`@WithUserDetails` or annotations using `@WithSecurityContext` and creates the SecurityContext for the test.

In a typical Spring TestContext setup, this listener may be registered automatically from the classpath. However, if a project overrides the listener list, accidentally drops default listeners, or uses the wrong test runner/extension, the annotation may no longer be processed.

### 5.1. Situations That Easily Drop the Listener

```java
@SpringJUnitConfig(classes = MethodSecurityConfig.class)
@TestExecutionListeners(
    listeners = {MyCustomTestExecutionListener.class},
    mergeMode = TestExecutionListeners.MergeMode.REPLACE_DEFAULTS)
class BrokenListenerSetup {
    // Easily removes other listeners, including the required security listener.
}
```

When `REPLACE_DEFAULTS` is used, the explicit list replaces the default listeners; if `WithSecurityContextTestExecutionListener` is not in the final list, `@WithMockUser` does not create the context as expected.

**Preferred fix:** merge your project's custom listener with defaults:

```java
@SpringJUnitConfig(classes = MethodSecurityConfig.class)
@TestExecutionListeners(
    listeners = {MyCustomTestExecutionListener.class},
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class FixedListenerSetup {
}
```

If the application has special infrastructure and needs to explicitly declare the security listener:

```java
import org.springframework.security.test.context.support
    .WithSecurityContextTestExecutionListener;

@SpringJUnitConfig(classes = MethodSecurityConfig.class)
@TestExecutionListeners(
    listeners = WithSecurityContextTestExecutionListener.class,
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class ExplicitSecurityListenerTest {
}
```

You do not need to copy this declaration into every class. Determine the **effective listener list** first; duplicate registration does not make the test suite safer.

### 5.2. A Simple Probe to Separate Listener Issues from HTTP Issues

In a Spring-managed Servlet test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Test
@WithMockUser(username = "alice", roles = "USER")
void securityContextIsPreparedForTestMethod() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

    assertThat(auth).isNotNull();
    assertThat(auth.getName()).isEqualTo("alice");
    assertThat(auth.getAuthorities())
        .extracting("authority")
        .contains("ROLE_USER");
}
```

This is a **diagnostic probe in the test thread**; it does not yet prove the HTTP request has the user. If it fails, check SpringExtension/TestContext/listener and context setup timing; if it PASSES yet `mvc.perform(...)` is still anonymous, move on to inspecting the **MockMvc setup** in section 7.

## 6. Context Setup Timing: setupBefore and @BeforeEach

`@WithMockUser` supports the `setupBefore` attribute. By default, Spring Security Test typically prepares the context at the `beforeTestMethod` event, before JUnit Jupiter's `@BeforeEach` callback.

```java
@Test
@WithMockUser(username = "alice")
void standardTiming() {
    // Context is typically set up before @BeforeEach.
}
```

If changed to:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;

@Test
@WithMockUser(
    username = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void laterTiming() {
    // Context is set up right before the test body,
    // after @BeforeEach has already run.
}
```

then a `@BeforeEach` reading `SecurityContextHolder` will **not yet see** the Authentication that this annotation will create for the test body. Do not conclude the listener failed to run solely from setup method logs.

**How to handle:** if `@BeforeEach` genuinely needs the created Authentication, use the default timing or move the check into the test body. Avoid arbitrarily setting a user in `@BeforeEach` and overwriting the identity that the annotation provides.

### 6.1. Stale State Can Also Mislead

If a test manually calls `SecurityContextHolder.setContext(...)`, keeps a `MockHttpSession` in a static field, or reuses a WebTestClient mutated with another user, results can become order-dependent.

Isolate fixtures per test, let Spring Security Test listeners clean up the context, and proactively clean up any sessions/cookies/caches created manually by tests. Do not use `@TestMethodOrder` to hide the fact that test B depends on state from test A.

## 7. Common Case: @WithMockUser Works in the Test Body but Does Not Reach MockMvc

A different failure mode from a missing listener: TestContext created the user, yet MockMvc was built with infrastructure **not wired with Spring Security**.

### 7.1. MockMvc standaloneSetup Does Not Load the Application Filter Chain

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new IdentityController())
    .build();
```

`standaloneSetup` is meant for testing a controller in isolation; it does not build a full `WebApplicationContext` or `FilterChainProxy`. Even if the test has `@WithMockUser`, this is **not yet** a meaningful HTTP security test. An endpoint may return 200 when anonymous because there is no filter; or the controller may fail to see the right principal because the setup does not support the related components.

**Pick the right tool:** for pure controller tests, supply the principal/mocks the controller needs, without claiming the filter chain ran. To verify Spring Security, use WebApplicationContext and the security configurer as shown below.

### 7.2. Proper Manual Configuration with webAppContextSetup

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

class MvcSecurityTest {
    @Autowired WebApplicationContext webContext;
    MockMvc mvc;

    @BeforeEach
    void prepareMvc() {
        mvc = MockMvcBuilders
            .webAppContextSetup(webContext)
            .apply(SecurityMockMvcConfigurers.springSecurity())
            .build();
    }
}
```

The snippet above is the **setup portion of a Spring MVC test class**, which must reside inside `@SpringBootTest`/`@SpringJUnitWebConfig` or a TestContext configuration with a real `WebApplicationContext`. `springSecurity()` integrates Spring Security testing into MockMvc, including the filter chain and passing the test-prepared SecurityContext into mock requests.

Do not apply the same security filter chain twice, such as calling both `.apply(springSecurity())` and `.addFilters(springSecurityFilterChain)` with the same instance. That can cause unintended duplicate behavior.

### 7.3. @AutoConfigureMockMvc and the addFilters Option

With Spring Boot, the common approach is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class MyHttpSecurityTest {
    @Autowired MockMvc mvc;
}
```

The MockMvc bean is configured by Boot against the application context. If the test declares:

```java
@AutoConfigureMockMvc(addFilters = false)
```

then filters have been excluded from MockMvc; this is **not** a suitable setup to prove HTTP security. A test might return 200 even without Authentication because the request bypasses security filters. Remove `addFilters = false` when testing security and verify that anonymous requests are blocked.

Testing a controller directly does not mean the application's custom `SecurityFilterChain` was loaded; check layer by layer rather than tweaking annotations until the desired status happens to appear.

## 8. Self-Contained Servlet Example with Spring Boot Test

To ground the tests clearly, the example below defines an HTTP API and security policy. With Spring Boot 3.x, Web, Security, and the test dependencies from section 4 are required.

### 8.1. Controller

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {

    @GetMapping("/api/me")
    Map<String, String> currentUser(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/api/admin")
    String adminArea() {
        return "admin-only";
    }
}
```

### 8.2. Security Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class DebugSecurityConfig {
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .build();
    }
}
```

In this example, an anonymous GET to a protected endpoint receives 401 via the HTTP Basic entry point; a user with `ROLE_USER` can call `/api/me` but is denied `/api/admin`; a user with `ROLE_ADMIN` is allowed.

### 8.3. Minimal Test Application

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({DebugSecurityConfig.class, IdentityController.class})
class DebugTestApplication {
}
```

### 8.4. Diagnostic Control Test Suite

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest(classes = DebugTestApplication.class)
@AutoConfigureMockMvc
class WithMockUserDiagnosticsTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousGets401() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void mockAliceIsVisibleInController() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"));
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void insufficientRoleGets403() throws Exception {
        mvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "root", roles = "ADMIN")
    void adminGets200() throws Exception {
        mvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-only"));
    }
}
```

Because these tests use GET, CSRF errors do not interfere. The suite covers **anonymous 401**, **authorized 200**, **insufficient role 403**, and **correct identity in the controller**; if the filter chain is not loaded or `@WithMockUser` does not reach the HTTP request, at least one control case will catch it.

**Note:** `@WithMockUser` does not call `UserDetailsService`, so Alice does not need a password configured. To test real passwords, create a test user store/password encoder and send HTTP Basic/form credentials; do not replace `@WithMockUser` with a real token just to work around a listener bug.

## 9. @WebMvcTest Loads Only a Slice, Not the Entire Application

`@WebMvcTest` is suitable for testing MVC controllers with Web MVC infrastructure; it can auto-configure MockMvc and security when appropriate dependencies are present. However, it **does not automatically load all `@Configuration`/services of the application** the way `@SpringBootTest` does.

Example:

```java
@WebMvcTest(controllers = IdentityController.class)
@Import(DebugSecurityConfig.class)
class IdentityControllerSliceTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(username = "alice")
    void userCanReadMe() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk());
    }
}
```

`@Import(DebugSecurityConfig.class)` instructs the slice to load the exact custom security policy in the example. If the controller has other dependencies, use mock beans or add appropriate test config. Across different Spring Boot versions, the import paths for `@WebMvcTest`, `@AutoConfigureMockMvc`, or the mock bean mechanism may change packages; use the corresponding package.

**A common pitfall:** in `@WebMvcTest`, the application security config is excluded from the slice, so the framework falls back to a different chain or creates default security. Developers see 401/403 and interpret it according to a policy that was never loaded. Confirm **which `SecurityFilterChain` bean is actually in the context**.

Do not import the entire production configuration pulling in databases, Kafka, and a real OAuth2 IdP just to test one controller; choose a broader integration test for cases that need to verify the full chain.

## 10. @WithMockUser Does Not Substitute for the Right Principal Type

This annotation typically creates a principal of type `org.springframework.security.core.userdetails.User` and a username/password Authentication. If the controller expects `Jwt`, `OidcUser`, or `OAuth2User`, `@WithMockUser` does not create the right type.

Example:

```java
@GetMapping("/api/jwt-subject")
String jwtSubject(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getSubject();
}
```

With `@WithMockUser`, the `Jwt` parameter may be `null`, leading to a 500 error; **that does not prove the listener failed to run**. Spring Security test did provide a user, but with the **wrong principal type**.

For MockMvc, use `jwt()`:

```java
mvc.perform(get("/api/jwt-subject")
        .with(jwt().jwt(token -> token.subject("alice"))))
    .andExpect(status().isOk())
    .andExpect(content().string("alice"));
```

For applications requiring `OidcUser`, use `oidcLogin()`; for WebTestClient, use `mockJwt()` or `mockOidcLogin()`. These helpers **are still mock Authentications** and do not verify JWT signatures, OIDC nonces, or token exchanges.

If a custom method security expression reads `authentication.details` or a custom domain principal, you must supply a fixture matching that structure using a custom `@WithSecurityContext` factory or appropriate request post-processor; do not expect `@WithMockUser` to build your project's custom principal.

## 11. The Listener Works, Yet Method Security Still Does Not Block

A very misleading case: the test has a user and the controller receives the right username, yet `@PreAuthorize` does nothing. The cause may **not be the listener**, but rather that method-security interception is not enabled or calls are not going through a Spring proxy.

### 11.1. Method Security Must Be Enabled

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation
    .method.configuration.EnableMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class MethodSecurityConfig {
    @Bean
    ReportsService reportsService() {
        return new ReportsService();
    }
}
```

Service:

```java
import org.springframework.security.access.prepost.PreAuthorize;

class ReportsService {
    @PreAuthorize("hasRole('ADMIN')")
    public String adminSummary() {
        return "classified";
    }
}
```

The test must inject the **proxied bean**:

```java
@SpringJUnitConfig(classes = MethodSecurityConfig.class)
class ReportsServiceSecurityTest {
    @Autowired ReportsService service;

    @Test
    @WithMockUser(roles = "USER")
    void userCannotCallAdminMethod() {
        assertThatThrownBy(service::adminSummary)
            .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanCallMethod() {
        assertThat(service.adminSummary())
            .isEqualTo("classified");
    }
}
```

If the test calls `new ReportsService().adminSummary()`, it bypasses the Spring proxy and the annotation may not be enforced. Similarly, one method inside the same class calling another protected method (**self-invocation**) can bypass the proxy. Check that invocation passes through the bean/interceptor before claiming `@WithMockUser` has no effect.

### 11.2. Do Not Confuse Authorities with the Listener

```java
@WithMockUser(roles = "ADMIN")              // ROLE_ADMIN
@WithMockUser(authorities = "SCOPE_read")    // SCOPE_read
```

These are **two alternative annotation examples**, not stacked on the same method. With the default role prefix, `hasRole("ADMIN")` looks for `ROLE_ADMIN`; `hasAuthority("ADMIN")` looks for the exact string `ADMIN`. When seeing 403, inspect the actual authorities on the Authentication and the active expression.

## 12. Ensure the HTTP SecurityFilterChain Is Actually Applied

Having a mock user in the test is not enough. A request must pass through a properly configured chain. Common mistakes:

1. Not loading the `SecurityFilterChain` bean in a slice test.
2. Calling `MockMvcBuilders.standaloneSetup(...)` while assuming the full security chain runs.
3. Setting `@AutoConfigureMockMvc(addFilters = false)`.
4. Having multiple `SecurityFilterChain` beans where the matcher/`@Order` selects a different chain than expected.
5. Placing `requestMatchers("/api/**").permitAll()` before a more specific protection rule.
6. Calling a nonexistent URI in the test and mistaking 404 for a security error.
7. A custom filter/`AuthenticationProvider` clearing or replacing the Authentication supplied by `@WithMockUser`.
8. A request post-processor such as `with(anonymous())` or `with(authentication(...))` overriding the annotation's identity for that specific request.

**Systematic check:** verify the `SecurityFilterChain` beans and matchers, then send an anonymous request to an **existing endpoint**. If anonymous still receives 200 on an endpoint that should be protected, that indicates the chain/rule is ineffective; do not start by modifying the test listener.

### 12.1. Do Not Treat the Filter Bean's Existence as Sole Proof

An `@Autowired FilterChainProxy` succeeding proves the bean exists; it **does not prove** MockMvc or requests went through that bean. You need HTTP negative/positive cases matching the policy, or MockMvc explicitly configured with `springSecurity()`.

For form login, anonymous requests may receive a **302 redirect** instead of 401; that is valid behavior if the entry point is configured that way. For POST, missing CSRF typically yields **403** even when the user has the right role. Use GET during initial diagnostics to isolate CSRF factors.

## 13. Reactive: ReactorContextTestExecutionListener Is a Separate Link

WebFlux does not use `ThreadLocal`-based Servlet SecurityContext as its primary source for Reactive flows. If a test calls a service returning `Mono`/`Flux` annotated with `@PreAuthorize`, the Authentication must exist in the subscription's **Reactor Context**.

Spring Security Test provides:

```java
org.springframework.security.test.context.support
    .ReactorContextTestExecutionListener
```

This listener works alongside `WithSecurityContextTestExecutionListener` so the Authentication created by the test fixture is available inside Reactive publishers. If custom test listeners drop it, `ReactiveSecurityContextHolder.getContext()` may be empty and method security will fail due to missing Authentication.

### 13.1. Configuring Both Listeners When Explicit Declaration Is Needed

```java
import org.springframework.security.test.context.support
    .WithSecurityContextTestExecutionListener;
import org.springframework.security.test.context.support
    .ReactorContextTestExecutionListener;
import org.springframework.test.context.TestExecutionListeners;

@TestExecutionListeners(
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    },
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class ReactiveListenerExample {
    // Use together with the appropriate @SpringJUnitConfig/@SpringBootTest.
}
```

Do not add the Reactive listener to every Servlet test just to make 401s disappear. Only use it when the test actually has a Reactive pipeline needing that context; avoid duplicate listeners if Spring Test already registers them.

### 13.2. Testing Reactive Method Security with StepVerifier

Service:

```java
import reactor.core.publisher.Mono;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context
    .ReactiveSecurityContextHolder;

class ReactiveReportService {

    @PreAuthorize("hasRole('READER')")
    public Mono<String> read() {
        return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName());
    }
}
```

Config:

```java
@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodTestConfig {
    @Bean
    ReactiveReportService reactiveReportService() {
        return new ReactiveReportService();
    }
}
```

Test:

```java
@SpringJUnitConfig(classes = ReactiveMethodTestConfig.class)
@TestExecutionListeners(
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    },
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class ReactiveReportServiceTest {
    @Autowired ReactiveReportService service;

    @Test
    @WithMockUser(username = "alice", roles = "READER")
    void readerGetsNameFromReactorContext() {
        StepVerifier.create(service.read())
            .expectNext("alice")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "bob", roles = "GUEST")
    void guestIsDenied() {
        StepVerifier.create(service.read())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

These snippets require the corresponding Spring Test, JUnit, security classes, and Reactor Test imports; this is a **method-security pattern** using a Spring-created bean, not a web integration test. Only `StepVerifier` triggers the subscription; merely calling `service.read()` and asserting the `Mono` is non-null does not prove `@PreAuthorize` ran.

### 13.3. Manually Attaching Context to Isolate Listener Issues

A separate Reactor test can set Authentication directly:

```java
Authentication alice =
    new UsernamePasswordAuthenticationToken(
        "alice", "unused",
        AuthorityUtils.createAuthorityList("ROLE_READER"));

Mono<String> name = service.read()
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice));

StepVerifier.create(name)
    .expectNext("alice")
    .verifyComplete();
```

If this succeeds while `@WithMockUser` fails on the same Spring-managed service, that signals **you need to inspect the bridge via the Reactor listener/TestContext**. It is not final proof on its own: still verify the lifecycle and exact Authentication type. Avoid leaving tests that always write context manually and claiming the annotation works.

## 14. WebTestClient Must Also Pass Through Security WebFilters

When testing Reactive HTTP, the client can be created from an isolated controller or from the application context.

**Setup with SecurityWebFilterChain:**

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

With a test configured with Spring TestContext and the appropriate Reactive security listeners:

```java
@Test
@WithMockUser(username = "alice", roles = "READER")
void reactiveEndpointCanReadUser() {
    client.get().uri("/api/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");
}
```

This example assumes a WebFlux controller route `/api/whoami` returning the Authentication name from Reactor Context, and a `SecurityWebFilterChain` protecting that endpoint. If `bindToController(new Controller())` is used without integrating security filters, the test mainly exercises the controller and does not prove HTTP authorization.

When you only want to set an identity for **a single request**, you can use a mutator directly:

```java
client.mutateWith(SecurityMockServerConfigurers
        .mockUser("alice").roles("READER"))
    .get().uri("/api/whoami")
    .exchange()
    .expectStatus().isOk();
```

**Distinction:** `mockUser()` sets a user on WebTestClient's simulated request; `@WithMockUser` depends on the test method's TestContext/listener. If the mutator works while the annotation does not, look for a listener or context-bridging issue; if both fail, inspect the client setup and security chain.

With `WebTestClient.bindToServer()` connecting to a real HTTP server, **you cannot send a mock Authentication over a socket**. Send real Basic credentials, a Bearer token, a session cookie, or an OAuth2 login flow depending on your architecture.

## 15. Diagnosing HTTP Status Codes by Root Cause

| Symptom | Hypothesis to check | Differentiating check |
| --- | --- | --- |
| `@WithMockUser` yet GET still **401** | Listener did not run; MockMvc not integrated; filter cleared Authentication | Probe SecurityContext in test body; try `with(user(...))`; inspect chain |
| GET receives **302** to login | Form-login entry point active, user did not reach request | Check `Location`, listener, and MockMvc setup |
| GET returns **403** despite user having role | Wrong role prefix, custom rule, or different chain | Safely log authorities and test users with/without role on GET |
| POST returns **403** despite sufficient role | Likely missing CSRF token | Compare POST with/without `with(csrf())` using same Authentication |
| Anonymous GET returns **200** | Chain not loaded, `permitAll`, or test bypasses filters | Cross-check matchers; enable filters; anonymous negative case |
| Service with `@PreAuthorize` not blocked | Method security not enabled, not proxied, or self-invocation | Inject Spring bean, test insufficient authority |
| Reactive `Mono` completes empty | Reactor Context missing Authentication, not subscribed properly | StepVerifier + `ReactiveSecurityContextHolder` probe |
| HTTP returns **500** with null `Jwt` principal | User was created, but wrong **principal type** | Replace `@WithMockUser` with `jwt()`/`mockJwt()` |
| Passes alone, FAILS in suite | Shared session, context, thread-local, leaked state/cookie | Run in randomized order; create fixtures per test |
| FAILS only in CI | Different profile/test classpath/context/versions | Check dependencies, test profile, setup/runner, and logs |

Do not infer a single root cause solely from status codes. **401, 403, and redirects** depend on entry points, CSRF, Authentication type, and the actual policy.

## 16. Repeatable 8-Step Diagnostic Workflow

### Step 1 — Confirm the Annotation Is Where the Test Framework Reads It

Place `@WithMockUser` on the `@Test` method or on the class per contract. Verify the test runs with JUnit Jupiter + `SpringExtension`/Spring TestContext, not just plain `org.junit.jupiter.api.Test`.

### Step 2 — Confirm Dependencies and Listeners

Check that `spring-security-test` is on the test classpath; check whether `@TestExecutionListeners(REPLACE_DEFAULTS)` or a custom listener accidentally drops `WithSecurityContextTestExecutionListener`. For Reactive, also verify `ReactorContextTestExecutionListener`.

### Step 3 — Probe Authentication in the Test Body

For Servlet, read `SecurityContextHolder.getContext().getAuthentication()` inside the test body. If null, fix TestContext/listeners before adjusting HTTP assertions. Remember to check `setupBefore = TEST_EXECUTION` if logging inside `@BeforeEach`.

### Step 4 — Verify How Context Reaches the Request

MockMvc must be Boot auto-configured with filters or built with `webAppContextSetup(context).apply(springSecurity())`. WebTestClient needs `bindToApplicationContext(context).apply(springSecurity())` when testing mock WebFlux security.

### Step 5 — Identify Which Chain/Rules Are Loaded

Check the `SecurityFilterChain`/`SecurityWebFilterChain` beans in the test application context, URL/method matchers, `@Order`, and whether a test slice imports the real config. Do not rely solely on config filenames.

### Step 6 — Check Principal Type and Authorities

Compare `ROLE_USER`, `SCOPE_...`, or the domain principal expected by the controller/expression. If `Jwt`/`OidcUser` is required, use the appropriate helper rather than substituting `@WithMockUser`.

### Step 7 — Verify Both Allow and Deny Behavior

For a real endpoint, create three requests: anonymous, authorized user, and under-privileged user. Use GET first to avoid CSRF noise. Only then test POST/CSRF and login mechanisms.

### Step 8 — Check Isolation Across the Full Suite/CI

Do not share `MockHttpSession`, cookies, `SecurityContextHolder`, JWT fixtures, or mutated WebTestClient instances across tests. Watch Spring TestContext caching when beans hold state; keep logs safe without exposing tokens/secrets.

```mermaid
flowchart TD
    A["@WithMockUser has no effect?"] --> B{"Probe Authentication in test body"}
    B -- "null" --> C["Check SpringExtension / listener / lifecycle"]
    B -- "Has user" --> D{"Does HTTP request have the right user?"}
    D -- "No" --> E["MockMvc/WebTestClient security integration"]
    D -- "Yes" --> F{"Is authorization right?"}
    F -- "No" --> G["Role/authority, matcher, method proxy, CSRF"]
    F -- "Yes" --> H["Add negative cases + check isolation/CI"]
    C --> I["Fix one cause then re-run probe"]
    E --> I
    G --> I
```

## 17. Enable Observability Logs Without Leaking Credentials

In the **test profile**, you can adjust log levels:

```yaml
logging:
  level:
    org.springframework.security: DEBUG
    org.springframework.test.context: DEBUG
```

These logs help identify which security chain is built, where requests are rejected, and whether TestContext is initialized. When deeper tracing is needed, enable it selectively for a specific logger and disable it after troubleshooting.

**Avoid:** dumping full HTTP headers, raw JWTs, session cookies, passwords, refresh tokens, or client secrets into CI logs. With OAuth2/OIDC, `state`, `nonce`, and `Authorization` values can also be sensitive. Logging class names, sanitized paths, authorities, and correlation IDs is safer and more useful.

### 17.1. Compare Signals Layer by Layer Instead of Guessing from Stack Traces

| Layer to verify | Signal |
| --- | --- |
| Spring TestContext | Beans are injected, `@SpringBootTest`/`@SpringJUnitConfig` runs |
| WithSecurityContext listener | Test body sees `Authentication.getName() == "alice"` |
| MockMvc integration | Controller request sees right principal, anonymous is blocked |
| Security chain | Rules apply to the right path and HTTP method |
| Method security | Bean is proxied, `@PreAuthorize` denies under-privileged user |
| Reactor context | `StepVerifier` sees right user or expected authorization error |
| Real protocol | Basic/JWT/OIDC credentials verified by filter/provider/decoder |

Separating these signals prevents fixing the wrong layer: there is no need to swap the JWT decoder when TestContext is missing; nor should you add listeners to mask a security matcher configured with `permitAll`.

## 18. Advanced Pitfalls That Commonly Mislead

**A. `@WithMockUser` is present, yet a custom filter replaces Authentication.** A custom login filter may create a different Authentication, clear the context, or execute in a different order. Inspect the code path and filter order; do not force a user override on every request just to bypass production logic.

**B. Test annotation on the class, but a subclass/method overrides it with another annotation.** Spring Security Test resolves annotations according to meta-annotation rules and current configuration. Inspect annotations on classes/methods and custom `@WithSecurityContext`; avoid conflicting fixtures in the same test.

**C. A `@MockBean`/`@MockitoBean` accidentally replaces `SecurityFilterChain`, `AuthenticationProvider`, or a security service.** The context may load a mock that diverges from the production path. Inspect bean definitions and test scope; do not mock the very component you intend to verify.

**D. `@Async`/custom executors spawn new threads.** With a ThreadLocal-based SecurityContext, identity does not automatically propagate to another thread. When security context propagation is needed, configure `DelegatingSecurityContextExecutor` or an appropriate mechanism; test listeners do not guarantee every thread receives the same Authentication.

**E. Reactive code creates an out-of-band subscription.** Calling `subscribe()` manually or building an unlinked callback chain can drop the expected Reactor Context. Use reactive composition and `StepVerifier` rather than relying on ThreadLocal.

**F. Requests across different sessions.** MockMvc `with(user(...))` is a request-scoped fixture; it does not prove form login created a session. Subsequent requests without the fixture or an appropriate session/cookie may be anonymous.

**G. A single 200 case is not enough.** If MockMvc lacks filters, the endpoint might permit everyone. Always include anonymous and insufficient-role negative cases.

**H. Maven/Gradle behaves differently from the IDE.** Ensure identical JUnit Platform, dependency versions, and test profiles. Do not assume a test is valid merely because the IDE passed with a previously cached context.

**I. Changing `@WithMockUser` to `with(user())` makes the test PASS.** This is a diagnostic signal: the request post-processor attaches Authentication directly, whereas the annotation's listener or propagation has a problem. It is **not** a workaround to hide the root cause if the goal is to test the annotation and lifecycle.

## 19. Diagnostic Exercise Matrix

| Exercise | Intentional condition | Expected observation | Fix |
| --- | --- | --- | --- |
| Plain JUnit | Only `@Test + @WithMockUser` | No Spring Test security context created | Add appropriate Spring TestContext |
| Replaced listener | `REPLACE_DEFAULTS` without security listener | Annotation creates no Authentication | Merge defaults or register right listener |
| Timing | `setupBefore=TEST_EXECUTION` and read in `@BeforeEach` | Setup sees no user; test body does | Use appropriate timing |
| MockMvc standalone | Spring Security not loaded | HTTP test does not prove chain | Use context setup and `springSecurity()` |
| MockMvc addFilters=false | Filters disabled in HTTP test | Anonymous can reach controller | Enable filters |
| MVC slice missing config | `@WebMvcTest` without importing custom chain | Policy differs from expectation | Import config/broaden context |
| Wrong principal type | `@WithMockUser` for endpoint needing `Jwt` | Null/wrong principal type | Use `jwt()` or real token |
| Wrong role | `roles="USER"` for `SCOPE_read` rule | Valid 403 | Use right authorities |
| Unproxied method | `new Service()` + `@PreAuthorize` | Not blocked | Inject Spring bean + enable method security |
| Reactive missing bridge | Testing Mono with only Servlet-style context | Publisher sees no auth | Proper Reactor listener/contextWrite |
| Reactive client missing chain | Plain `bindToController` | Does not verify HTTP security | `bindToApplicationContext(...).apply(springSecurity())` |
| CI state leak | Reused session/cookie/context | Order-dependent PASS/FAIL | Per-test fixtures + cleanup |

### 19.1. Exercise 1 — Reproduce and Fix Listener Loss

Create a JUnit test with `@WithMockUser` but without `SpringExtension`, then add `@SpringJUnitConfig` with a minimal test configuration. Write a probe reading `SecurityContextHolder`. Use `@TestExecutionListeners(REPLACE_DEFAULTS)` to observe the failure and restore it using `MERGE_WITH_DEFAULTS`.

### 19.2. Exercise 2 — HTTP MockMvc

Set up `IdentityController` and `DebugSecurityConfig` per section 8. Write a standalone MockMvc test and then switch to `@SpringBootTest + @AutoConfigureMockMvc`. Verify anonymous 401, regular user 200 on `/api/me` and 403 on `/api/admin`, and admin 200.

### 19.3. Exercise 3 — Test Slice and Config

Run `@WebMvcTest` on a controller with custom security. Test before and after importing `DebugSecurityConfig`. Record the exact bean/rules loaded; do not settle solely for 401/403 status codes.

### 19.4. Exercise 4 — Method Security Proxy

Write a service with `@PreAuthorize("hasRole('ADMIN')")`; create a test that calls both a raw instance and a bean from the Spring context. Only the proxied bean reflects full method security; use a negative case to prove it.

### 19.5. Exercise 5 — Reactive Context

Create a Reactive service `Mono<String>` with `@PreAuthorize` and `ReactiveSecurityContextHolder.getContext()`. Test `@WithMockUser` with both listeners, `StepVerifier` for allowed/denied, and compare with `contextWrite(withAuthentication(...))`.

### 19.6. Exercise 6 — Wrong Principal Type

Write a controller receiving `@AuthenticationPrincipal Jwt`. Try `@WithMockUser` and then `jwt()`. Distinguish "listener did not work" from "listener created an Authentication, but the principal is not a Jwt."

### 19.7. Exercise 7 — CI and Test Isolation

Run a test alone, run the full class, then run in varied order. Remove shared `MockHttpSession`, static SecurityContext, mutated WebTestClient, and leftover mock data from previous tests. Document which steps require Spring TestContext and which require the security filter chain.

## 20. Closing Checklist and Key Takeaways

Before declaring a `@WithMockUser` issue fixed, verify all applicable criteria:

- The test has Spring TestContext (`SpringExtension`/equivalent annotation) and `spring-security-test`.
- `WithSecurityContextTestExecutionListener` actually participates; custom listeners do not accidentally replace defaults.
- `setupBefore` timing is compatible with where the context is read.
- Servlet tests see Authentication in the test body, **and** MockMvc requests see that user.
- MockMvc has the proper `SecurityFilterChain`/`springSecurity()`; `addFilters=false` is not used when testing security.
- Test slices load the real custom policy, not merely the default filter chain.
- Paths/methods are genuinely protected; there are cases where anonymous is denied, authorized is allowed, and under-privileged is blocked.
- If using `@PreAuthorize`, the service is a bean/proxy with method security enabled.
- If using WebFlux, Reactor Context and `ReactorContextTestExecutionListener`/`WebTestClient` are configured properly.
- If `Jwt`/`OidcUser` is required, use the matching principal fixture; do not confuse it with username/password user mocks.
- Do not use mock results to claim passwords, JWT signatures, or OAuth2/OIDC protocols were verified.
- Fixtures, sessions, and contexts are not leaked between tests/CI jobs.

**Conclusion:** `@WithMockUser` is only a fixture descriptor. For it to take effect, Spring TestContext must read the annotation through the security listener, and the test infrastructure must pass the Authentication into the right **Servlet request**, **Spring method-security proxy**, or **Reactive publisher**. Fixing the missing link and keeping negative control cases is far more reliable than loosening status assertions or granting broad permissions to make tests pass.

## 21. References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `WithSecurityContextTestExecutionListener`, `setupBefore`, and custom fixtures.
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): `MockMvcBuilders.webAppContextSetup` and `springSecurity()`.
- [Spring Security — MockMvc RequestPostProcessors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `with(user())` and simulating Authentication.
- [Spring Security — Reactive Method Security Testing](https://docs.spring.io/spring-security/reference/reactive/test/method.html): `@WithMockUser`, `ReactorContextTestExecutionListener`, and `StepVerifier`.
- [Spring Security — WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): integrating `SecurityWebFilterChain` into WebTestClient.
- [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` on WebTestClient.
- [Spring Security — Testing OAuth2 (MockMvc)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, `oauth2Login()`, and `oidcLogin()`.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOidcLogin()`.
- [Spring Security — Enable Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity` and proxy interception.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity` and Reactor Context.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): TestContext, `SpringExtension`, and listener lifecycle.
- [Spring Framework — TestExecutionListeners](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tel-config.html): merging defaults and registering custom listeners.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `@WebMvcTest`, `@AutoConfigureMockMvc`, and test slices.
