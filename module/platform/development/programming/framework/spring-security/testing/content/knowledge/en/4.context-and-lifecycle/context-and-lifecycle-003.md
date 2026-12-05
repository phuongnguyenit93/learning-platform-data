# WithSecurityContextTestExecutionListener Setting Up and Clearing the Context

When writing Spring Security tests, `@WithMockUser(username = "lan")` looks like a very concise way to log in. But what reads this annotation, when does the `Authentication` object appear, and what guarantees that the `lan` identity does not linger after the test?

In the **SPRING_SECURITY_TESTING** module, the answer lies in `WithSecurityContextTestExecutionListener` from **`spring-security-test`**. This component bridges identity-mocking annotations with the Spring test lifecycle, which is especially important when verifying **authentication, authorization, and HTTP protection** with `MockMvc` on Servlet. This lesson belongs to the **Context and Lifecycle** chapter; it also points out the boundaries of this mechanism when moving to `WebTestClient`, mocked JWT/OAuth2/OIDC, and Reactive applications.

After this lesson, you will be able to:

- Explain why `@WithMockUser` works without the test manually calling `SecurityContextHolder.setContext(...)`.
- Distinguish the default context setup timing from `setupBefore = TEST_EXECUTION`.
- Understand how the listener clears `TestSecurityContextHolder` and `SecurityContextHolder` to keep tests isolated.
- Use `@WithUserDetails` or a custom annotation based on `@WithSecurityContext` when the default mock identity is not sufficient.
- Recognize when an identity must be supplied separately for an HTTP request or a reactor pipeline.

## 1. Where Does This Listener Fit in the Testing Mechanism?

`WithSecurityContextTestExecutionListener` resides in package:

```java
org.springframework.security.test.context.support.WithSecurityContextTestExecutionListener
```

It implements the **`TestExecutionListener` mechanism of the Spring TestContext Framework**. It is neither a JUnit `TestExecutionListener` nor a servlet `Filter`. When Spring TestContext is initialized properly, the listener inspects security metadata on the test class or method and builds the appropriate context.

Three parts work together:

| Component | Responsibility |
| --- | --- |
| `@WithMockUser`, `@WithAnonymousUser`, `@WithUserDetails`, or a custom annotation based on `@WithSecurityContext` | **Describes** the identity/security requirements needed in the test |
| `WithSecurityContextTestExecutionListener` | **Reads the annotation, invokes the factory, sets, and clears** the context according to Spring Test callbacks |
| `TestSecurityContextHolder` and `SecurityContextHolder` | **Stores** the created context for the test to read and, when properly integrated, supplies it to simulated requests |

You can visualize the flow as follows:

```mermaid
flowchart TD
    A["Spring TestContext starts a test method"] --> B["WithSecurityContextTestExecutionListener"]
    B --> C{"Security annotation present?"}
    C -->|Yes| D["Locate matching WithSecurityContextFactory"]
    D --> E["Create SecurityContext with Authentication"]
    E --> F["TestSecurityContextHolder.setContext(context)"]
    F --> G["Run JUnit lifecycle and assertions"]
    C -->|No| G
    G --> H["afterTestMethod: clear test/security holders"]
```

When `TestSecurityContextHolder.setContext(context)` is called, Spring Security Test writes the context into both `TestSecurityContextHolder` and `SecurityContextHolder` on the current thread. Keeping a copy in the separate test holder is useful for `MockMvc` requests: security filters may modify or clear `SecurityContextHolder` at the end of each request, while the test still needs to know the expected identity to supply to subsequent requests.

**The listener does not perform real login.** With `@WithMockUser`, it creates a valid `Authentication` to simulate an already authenticated user. It does not call a login endpoint, check passwords, decode a JWT, contact an OAuth2 Authorization Server, or verify an OIDC ID token.

## 2. Requirements for WithSecurityContextTestExecutionListener to Work

Simply adding the `spring-security-test` dependency and the annotation to a JUnit test **is not enough**. The test must run with the **Spring TestContext Framework**, for example via:

- JUnit Jupiter: `@ExtendWith(SpringExtension.class)` or the composite annotation `@SpringJUnitConfig(...)`.
- Spring Boot: `@SpringBootTest`, `@WebMvcTest`, `@WebFluxTest`, and other test slices that integrate Spring Test.
- Legacy JUnit 4: the corresponding Spring Test runner or integration.

When Spring Security Test is on the classpath, the security listener is typically registered among Spring TestContext's default listeners. You do not need to instantiate the listener class directly in each test method.

Minimal configuration example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(SimpleListenerTest.Config.class)
class SimpleListenerTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void nhinThayNguoiDungTrongTest() {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName())
                .isEqualTo("lan");
    }

    @Configuration
    static class Config {
    }
}
```

`@SpringJUnitConfig` is a concise way to enable `SpringExtension` and configure the TestContext. In projects with real contexts and beans, specify `classes = ...` or use the appropriate Spring Boot test annotation so the components under test are created.

One reason `@WithMockUser` may appear to have no effect is a custom `@TestExecutionListeners(...)` configuration that **replaces** the default listener list. When you need to add a custom listener while keeping the default Spring-provided ones, use:

```java
@TestExecutionListeners(
        listeners = MyAuditTestExecutionListener.class,
        mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS
)
```

This is an example of **merging** a new listener with the defaults; `MyAuditTestExecutionListener` is just an illustrative name for a project-defined listener. Check the `spring-security-test` dependency, Spring TestContext integration, and listener configuration before concluding that the annotation does not work.

## 3. Default Lifecycle: Created Before @BeforeEach, Cleared After @AfterEach

By default, `WithSecurityContextTestExecutionListener` prepares the context in the `beforeTestMethod` callback of Spring TestContext. With JUnit Jupiter using `SpringExtension`, the typical order is:

```text
Spring TestContext: beforeTestMethod
  └─ WithSecurityContextTestExecutionListener
       └─ creates and sets context from @WithMockUser
JUnit: @BeforeEach
JUnit: @Test
JUnit: @AfterEach
Spring TestContext: afterTestMethod
  └─ WithSecurityContextTestExecutionListener
       └─ TestSecurityContextHolder.clearContext()
            ├─ clears TestSecurityContextHolder
            └─ clears SecurityContextHolder
```

This explains why `@BeforeEach` can read the identity created by `@WithMockUser`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(DefaultSetupTimeTest.Config.class)
class DefaultSetupTimeTest {

    @BeforeEach
    void beforeEach() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication).isNotNull();
        assertThat(authentication.getName()).isEqualTo("lan");
    }

    @Test
    @WithMockUser(username = "lan")
    void daCoAuthenticationKhiTestChay() {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().isAuthenticated())
                .isTrue();
    }

    @Configuration
    static class Config {
    }
}
```

In this example there is only one test method and its user is `lan`. If a class contains other tests with different identities or no annotation, you must not assume every `@BeforeEach` run sees `lan`.

**Cleanup happens even if an assertion fails.** `afterTestMethod` is part of the Spring TestContext lifecycle; when the test finishes, the listener clears the holders so another test does not accidentally read a stale context. In the normal execution flow, `@AfterEach` runs before `afterTestMethod`, so code inside `@AfterEach` can still see the test identity if nothing else changed it. You should not rely on `@AfterAll` to read the last test's identity.

## 4. Switching Timing to TEST_EXECUTION When Needed

Security annotations support the `setupBefore` attribute taking a `TestExecutionEvent`. Two modes to distinguish:

| `setupBefore` | Callback that sets context | Consequence for `@BeforeEach` |
| --- | --- | --- |
| `TestExecutionEvent.TEST_METHOD` (default) | `beforeTestMethod` | `@BeforeEach` can see the annotation's authentication |
| `TestExecutionEvent.TEST_EXECUTION` | `beforeTestExecution` | `@BeforeEach` runs **before** the listener creates authentication from the annotation |

For example, when you want to create a test account in `@BeforeEach` and then use `@WithUserDetails` to load that account from `UserDetailsService`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithUserDetails;

class ReportServiceTest {

    // Assume userRepository, service, and UserDetailsService
    // are already wired into the Spring TestContext.

    @BeforeEach
    void createUser() {
        // Create user "lan" with authority "report:read"
        // in the test data store read by UserDetailsService.
    }

    @Test
    @WithUserDetails(
            value = "lan",
            setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void userDaDuocTaoTruocKhiNapContext() {
        // When @Test runs, Spring Security Test has already loaded UserDetails "lan"
        // and set the corresponding Authentication.
    }
}
```

This is a **flow illustration** showing execution timing, not a standalone runnable test: a real project's context, repository, `UserDetailsService`, and data are required. Leaving the default `TEST_METHOD` mode in this scenario causes the listener to look up the user **before `@BeforeEach` creates the data**, making the test fail.

You can also set `setupBefore` on `@WithMockUser`:

```java
@Test
@WithMockUser(
        username = "lan",
        setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void datContextNgayTruocTest() {
    // Authentication is already created when this method begins.
}
```

Key point: changing `setupBefore` affects **when the context is set**; it does not cause authentication to automatically propagate to background threads or requests sent over the network. The listener still clears the context as the test method finishes.

## 5. From Annotation to Authentication: Common Options

### 5.1. @WithMockUser

`@WithMockUser` uses a built-in factory to create a mock `UsernamePasswordAuthenticationToken`.

```java
@Test
@WithMockUser(username = "lan", roles = "READER")
void roleDuocChuyenThanhGrantedAuthority() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getName()).isEqualTo("lan");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("ROLE_READER");
}
```

The imports for this snippet are `org.springframework.security.core.Authentication`, `org.springframework.security.core.GrantedAuthority`, `org.springframework.security.core.context.SecurityContextHolder`, `org.springframework.security.test.context.support.WithMockUser`, and AssertJ assertions.

`roles = "READER"` produces the authority `ROLE_READER`. If your application's policy checks `hasAuthority("report:read")`, use `authorities = "report:read"`; it does not automatically prepend `ROLE_` in that case.

With no additional configuration, `@WithMockUser` defaults to username `user`, password `password`, and role `USER`. These values are test data and are not sent through real password authentication.

### 5.2. @WithAnonymousUser

`@WithAnonymousUser` simulates an anonymous state, even when the class has a default `@WithMockUser`:

```java
@WithMockUser(username = "lan", roles = "READER")
class ReportsTest {

    @Test
    void readerCoDanhTinh() {
        // Test runs with "lan".
    }

    @Test
    @WithAnonymousUser
    void requestVoDanh() {
        // Test runs with simulated anonymous authentication.
    }
}
```

Do not conclude "anonymous means `getAuthentication() == null`": Spring Security may represent anonymous users with an `AnonymousAuthenticationToken`. When verifying protection policies, prefer checking the allow/deny outcome enforced by rules rather than just checking for `null`.

### 5.3. @WithUserDetails

`@WithUserDetails` loads `UserDetails` through a `UserDetailsService` in the Spring context. It is useful when you want to test a custom principal, user attributes, or authorities as configured in production:

```java
@Test
@WithUserDetails(value = "lan", userDetailsServiceBeanName = "appUsers")
void principalDenTuUserDetailsService() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
    // principal is the UserDetails returned by "appUsers".
}
```

This setup requires a `UserDetailsService` bean named `appUsers` and the user `lan` to exist at the moment the listener sets up the context. `@WithUserDetails` uses the object returned by the service, but **does not invoke the login flow to verify the password**.

### 5.4. Class-Level and Method-Level Annotations

If multiple tests share the same identity, you can place the annotation at the class level:

```java
@WithMockUser(username = "lan", roles = "READER")
@SpringJUnitConfig
class ReportReadTests {

    @Test
    void readAllowed() { /* defaults to "lan" */ }

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void adminAllowed() { /* this method specifically uses "mai" */ }
}
```

A method-level annotation takes precedence when a class-level declaration is also present. This approach keeps tests concise, though it can obscure which user applies to each authorization case if roles vary widely; in that case, declare the identity explicitly on each method for maintainability.

## 6. Complete Example: Listener and Method Security Testing

The JUnit Jupiter example below uses Spring Test, Spring Security Method Security, `spring-security-test`, and AssertJ. The `@PreAuthorize` rule permits only the `report:read` authority. In both tests, the listener sets up `Authentication` before the service is invoked.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringJUnitConfig(SecurityListenerExample.TestConfig.class)
class SecurityListenerExample {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(username = "lan", authorities = "report:read")
    void duocPhepKhiCoDungAuthority() {
        assertThat(reportService.readReport()).isEqualTo("lan");
    }

    @Test
    @WithMockUser(username = "mai", authorities = "report:write")
    void biTuChoiKhiThieuAuthority() {
        assertThatThrownBy(reportService::readReport)
                .isInstanceOf(AccessDeniedException.class);
    }

    @Configuration
    @EnableMethodSecurity
    @Import(ReportService.class)
    static class TestConfig {
    }

    static class ReportService {

        @PreAuthorize("hasAuthority('report:read')")
        public String readReport() {
            return SecurityContextHolder.getContext()
                    .getAuthentication().getName();
        }
    }
}
```

In the allowed case, the listener creates an authentication for `lan` with authority `report:read`; method security reads the authentication on the service call thread and permits execution. In the case of `mai`, who only has `report:write`, the method is denied before its body runs.

These two cases verify **method security**, and do not replace HTTP tests going through `SecurityFilterChain`. To test endpoint `401`/`403` status codes, use `MockMvc` or `WebTestClient` with the corresponding web security configuration.

## 7. Customizing SecurityContext with @WithSecurityContext

`@WithMockUser` may fall short when an application uses a custom principal, domain-specific authorities, or a custom `Authentication`. Spring Security Test allows you to define a custom annotation using `@WithSecurityContext` and a `WithSecurityContextFactory`.

Example creating `@WithMockPermission` with a username and list of authorities:

**File `WithMockPermission.java`**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@WithSecurityContext(factory = WithMockPermissionFactory.class)
public @interface WithMockPermission {
    String username() default "lan";
    String[] authorities() default {"report:read"};
}
```

**File `WithMockPermissionFactory.java`**

```java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public class WithMockPermissionFactory
        implements WithSecurityContextFactory<WithMockPermission> {

    @Override
    public SecurityContext createSecurityContext(
            WithMockPermission annotation) {

        Authentication authentication =
                new UsernamePasswordAuthenticationToken(
                        annotation.username(),
                        "N/A",
                        AuthorityUtils.createAuthorityList(
                                annotation.authorities()));

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

**Using it in a test with Spring TestContext**

```java
@Test
@WithMockPermission(
        username = "mai",
        authorities = {"report:read", "report:export"}
)
void canExportReport() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getName()).isEqualTo("mai");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("report:export");
}
```

The execution flow is:

1. The listener detects `@WithMockPermission` because it carries the `@WithSecurityContext` meta-annotation.
2. The listener instantiates the matching factory and calls `createSecurityContext(annotation)`.
3. The factory returns a `SecurityContext` containing the requested `Authentication`.
4. The listener sets the context for the test method and clears it once the method completes.

Inside the factory, **use `SecurityContextHolder.createEmptyContext()` and then set the authentication on the new context**. This ensures each mock user creation gets its own isolated context, avoiding accidental mutation of a shared object. When Spring bean dependencies are needed, the factory can be autowired by Spring when the TestContext is properly configured.

You can declare `setupBefore` on the custom annotation or use the attribute on the `@WithSecurityContext` meta-annotation to control setup timing. No matter how complex the principal is, the factory must avoid storing user state in `static` fields or singletons that could be reused by other tests.

## 8. Clearing the Context: Who Does It and What Gets Cleared?

`WithSecurityContextTestExecutionListener` calls `TestSecurityContextHolder.clearContext()` when finishing a test method. This call clears state in both `TestSecurityContextHolder` and `SecurityContextHolder` on the current thread.

Key differences to distinguish:

| Operation | `SecurityContextHolder` | `TestSecurityContextHolder` |
| --- | --- | --- |
| Listener creates user from annotation | Set | Set |
| `TestSecurityContextHolder.setContext(context)` | Set | Set |
| Manual `SecurityContextHolder.setContext(context)` | Set | **Not automatically updated** |
| `SecurityContextHolder.clearContext()` | Cleared | **Not automatically cleared** |
| `TestSecurityContextHolder.clearContext()` | Cleared | Cleared |
| Listener finishes a normal test | Cleared | Cleared |

For that reason, the following snippet can easily leave stale state behind:

```java
TestSecurityContextHolder.setAuthentication(authentication);

// ... run test checks ...

SecurityContextHolder.clearContext(); // Test holder is not cleared yet
```

If you manually set a context in a plain test or in code not managed by the listener, use `try/finally`:

```java
try {
    TestSecurityContextHolder.setAuthentication(authentication);
    // Call code under test and assert results
} finally {
    TestSecurityContextHolder.clearContext();
}
```

For tests already using `@WithMockUser` in Spring TestContext, the listener handles cleanup automatically after each method. There is no need to add `@AfterEach` just to repeat that work. If a test explicitly sets a different authentication mid-test or uses the test holder outside the listener lifecycle, properly scoped cleanup remains the test code's responsibility.

**Do not use `@DirtiesContext` as a substitute** for clearing the security context: that annotation affects the Spring `ApplicationContext` and usually slows down test execution, rather than being the proper tool for clearing a ThreadLocal.

## 9. Listener Lifecycle Does Not Equal HTTP Request Lifecycle

When testing Servlets with `MockMvc`, distinguish three scopes:

```text
Spring TestContext / JUnit
└─ WithSecurityContextTestExecutionListener
   └─ TestSecurityContextHolder: desired identity for the test
      └─ MockMvc.perform(...)
         └─ SecurityFilterChain for a single request
            ├─ sets SecurityContextHolder for the request
            ├─ applies authentication, authorization, CSRF...
            └─ ends the request and clears the thread's context
```

For `@WithMockUser` or a context from `TestSecurityContextHolder` to take effect on simulated requests, `MockMvc` must be properly integrated with Spring Security. A common setup is:

```java
mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` registers `MockMvc`'s security integration components, including the processor that pulls the test context. When you want to explicitly pass the expected context into a request:

```java
mockMvc.perform(get("/api/me").with(testSecurityContext()))
        .andExpect(status().isOk());
```

These calls require static imports `SecurityMockMvcConfigurers.springSecurity`, `SecurityMockMvcRequestPostProcessors.testSecurityContext`, `MockMvcRequestBuilders.get`, and `MockMvcResultMatchers.status`, along with an `/api/me` controller present in the application.

If the application uses Spring Boot and `@AutoConfigureMockMvc`, security filters are typically integrated automatically according to test configuration. If you build `standaloneSetup(...)` manually without filters, `@WithMockUser` may allow a service call to read the identity, yet **does not prove** that HTTP `authorizeHttpRequests` rules executed.

You must also distinguish **authorization results** from **authentication results**:

- `@WithMockUser` or `.with(user("lan"))` creates a mock user to test allow/deny cases.
- `.with(jwt())`, `.with(oauth2Login())`, or `.with(oidcLogin())` simulates a principal and associated claims to test authorization.
- Testing JWT signatures, expired tokens, issuer/audience checks, or real OAuth2/OIDC flows must exercise the real authentication path under test; the mocks above do not prove token validation.

When sending **real** HTTP requests to a server running on its own port (such as `@SpringBootTest(webEnvironment = RANDOM_PORT)`), `@WithMockUser` on the JUnit thread does not automatically transmit authentication over the socket. Send the appropriate headers, cookies/session, or credentials in the request.

## 10. Reactive and WebTestClient: Do Not Blindly Apply ThreadLocal

On Servlet, `SecurityContextHolder` uses `ThreadLocal` by default. In WebFlux applications, Spring Security Reactive uses **Reactor Context** to propagate the security context along the processing chain, which may cross multiple threads.

For Reactive HTTP testing, Spring Security Test provides dedicated configurers and mocks for `WebTestClient`:

```java
webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
```

The example above assumes the application has an endpoint permitting `ROLE_READER`, `WebTestClient` has Spring Security Reactive integrated, and `SecurityMockServerConfigurers.mockUser` is imported. With a manually built `WebTestClient`, configure `SecurityMockServerConfigurers.springSecurity()` properly.

For **reactive method security**, Spring Security Test provides support via `ReactorContextTestExecutionListener` to populate the test identity into the Reactor Context; testing reactive code requires appropriate integration. Do not read `SecurityContextHolder.getContext()` on an arbitrary thread and assume it represents the identity of the entire Reactor pipeline.

`WithSecurityContextTestExecutionListener` is essential for Spring Security test methods, but it is not a single tool for every protocol and execution model. Choose the mechanism suited to **Servlet + MockMvc**, **Reactive + WebTestClient**, or **an HTTP client connecting to a live server**.

## 11. Common Pitfalls That Break Tests

| Symptom | Root cause to check | Resolution |
| --- | --- | --- |
| `@WithMockUser` does not set authentication | Test uses plain JUnit without Spring TestContext; listener was overridden | Enable `SpringExtension`/Spring Boot test and keep default listeners |
| `@BeforeEach` sees `null` authentication | Annotation uses `setupBefore = TEST_EXECUTION` | Read authentication inside `@Test`, or use default mode |
| `@WithUserDetails` reports user not found | Listener loads user before `@BeforeEach` creates data | Use `setupBefore = TEST_EXECUTION` and ensure data exists |
| Test with `ROLE_READER` is denied despite expecting `report:read` | Confusing `roles` and `authorities` | Verify the exact authority string used by the rule |
| Next test unexpectedly uses principal from previous test | Context set manually without clearing test holder; static state stored | Call `TestSecurityContextHolder.clearContext()` in `finally`; keep tests isolated |
| Test thread has user but executor worker does not | `SecurityContextHolder` defaults to ThreadLocal | Propagate context through an appropriate executor wrapper/decorator |
| `MockMvc` returns `200` even though endpoint should be protected | Test does not run the security filter chain | Integrate `springSecurity()` or the appropriate Boot test setup |
| Anonymous request gets `302` instead of `401` | Form login or different entry point configured instead of HTTP Basic | Write assertions matching the actual security filter chain |
| `POST` returns `403` even with a mocked authorized user | Missing CSRF token in a CSRF-enabled test | Use `.with(csrf())` for valid requests; keep a missing-token test case |
| Mock JWT succeeds while real JWT fails | Mock bypasses decoder signature/claims verification | Add resource server tests with a proper decoder and token |
| `WebTestClient` does not see user in pipeline | Assuming ThreadLocal behavior for reactive code | Use `mockUser()`/Reactor Context and Spring Security Reactive integration |

Two points deserve special attention regarding isolation:

1. **Multithreading:** the listener clears the context on the test thread; if a test copies the context to an executor, the task must set and clear the context on its own thread. Do not switch `SecurityContextHolder` to `MODE_GLOBAL` to "fix" a test; that affects state across the entire JVM.
2. **Parallel tests:** keep data and contexts scoped per method; do not share mutable `Authentication` objects or store contexts in static variables. For tests using `@WithMockUser`, let the listener manage lifecycle normally and avoid altering the global holder strategy.

## 12. Practice Exercise

Create a `ReportService` with a `readReport()` method annotated with `@PreAuthorize("hasAuthority('report:read')")`. Enable `@EnableMethodSecurity` in the test context, then implement:

1. **Permit:** `@WithMockUser(username = "lan", authorities = "report:read")`, call `readReport()`, and verify the method succeeds.
2. **Deny:** `@WithMockUser(username = "mai", authorities = "report:write")`, verify the call is blocked by method security.
3. **Timing:** add an assertion reading authentication in `@BeforeEach` while using `TEST_METHOD`; then switch to `TEST_EXECUTION` and explain why that assertion no longer holds.
4. **Dynamic data:** create a user in `@BeforeEach` and use `@WithUserDetails(setupBefore = TEST_EXECUTION)` to verify loading the user after setup.
5. **Custom context:** write a custom `@WithMockPermission` and factory; verify the factory constructs the expected `Authentication`.
6. **HTTP:** add an endpoint invoking the service, use `MockMvc` with security filters to verify an allowed role, a denied role, and an anonymous user.
7. **Isolation:** manually set `TestSecurityContextHolder` in another test, clean up with `try/finally`, and explain why calling `SecurityContextHolder.clearContext()` alone is incomplete.

Finally, make sure you can answer: **which callback does the listener prepare the context in, who clears the context, and by what mechanism does an HTTP request receive the context?** Those three answers form the foundation for writing reliable tests for authentication, authorization, and HTTP protection.

### References

- [Spring Security Reference — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security API — WithSecurityContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html)
- [Spring Security API — WithSecurityContext](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContext.html)
- [Spring Security API — TestSecurityContextHolder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/TestSecurityContextHolder.html)
- [Spring Security Reference — Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security Reference — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
