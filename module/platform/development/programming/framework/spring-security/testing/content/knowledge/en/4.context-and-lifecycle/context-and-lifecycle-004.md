# TEST_METHOD vs TEST_EXECUTION Timing

A test using `@WithUserDetails("lan")` may fail because user `lan` cannot be found yet, even though the `@BeforeEach` method already includes code to create that user. The cause usually lies in **when Spring Security Test builds the `SecurityContext`**: by default, setup happens *before* `@BeforeEach`. Switching to `TestExecutionEvent.TEST_EXECUTION` loads the user *after* the data preparation step.

In the **Context and Lifecycle** chapter of the **SPRING_SECURITY_TESTING** module, the two values `TEST_METHOD` and `TEST_EXECUTION` let you precisely control the timing boundary of the mock identity. Understanding them accurately is essential when verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet (`MockMvc`) or Reactive (`WebTestClient`): a test can pass or fail simply because `Authentication` does not yet exist at the moment test code reads it.

This lesson explains the mechanism, insertion points in the JUnit Jupiter/Spring TestContext lifecycle, how to use `@WithMockUser` and `@WithUserDetails`, when to switch modes, effects on `@BeforeEach` and `@AfterEach`, HTTP testing examples, and limitations across threads or the Reactive model.

## 1. What Are TEST_METHOD and TEST_EXECUTION?

Both are values of the `TestExecutionEvent` enum in `spring-security-test`:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
```

They are passed to the `setupBefore` attribute on security annotations such as `@WithMockUser` or `@WithUserDetails`:

```java
@WithMockUser(
    username = "lan",
    roles = "READER",
    setupBefore = TestExecutionEvent.TEST_METHOD
)
```

```java
@WithMockUser(
    username = "lan",
    roles = "READER",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
```

Both options create a `SecurityContext` containing a mock `Authentication` for the test. **The difference lies in when the context is created and set**, not in the identity, authorities, authorization policy, or post-test cleanup.

| Property | `TEST_METHOD` | `TEST_EXECUTION` |
| --- | --- | --- |
| Is it the default value? | **Yes** | No, must be explicitly specified |
| Spring TestContext callback | `beforeTestMethod` | `beforeTestExecution` |
| Timing relative to JUnit `@BeforeEach` | **Before** `@BeforeEach` | **After** `@BeforeEach` |
| When `@Test` method body begins | Context is already set | Context is already set |
| While `@AfterEach` is running | Context is normally still present | Context is normally still present |
| Cleanup when the test ends | Listener clears in `afterTestMethod` | Listener clears in `afterTestMethod` |
| Typical use case | `@BeforeEach` needs to read the mocked user | `@BeforeEach` needs to prepare data *before* `Authentication` is created |

**Naming note:** `TEST_METHOD` does not mean the context is created only when the `@Test` method body starts. In Spring TestContext, the `beforeTestMethod` callback runs earlier than JUnit Jupiter's `@BeforeEach`. Likewise, `TEST_EXECUTION` does not mean the listener waits until after `@Test` runs; `beforeTestExecution` still runs **before** the first statement of `@Test`.

## 2. JUnit Jupiter and Spring TestContext Timeline

Consider a test using `@SpringJUnitConfig` or `@SpringBootTest` with `SpringExtension`. The sequence of key milestones can be represented as follows:

```text
Time
   │
   ▼
Spring TestContext: beforeTestMethod
   ├─ With TEST_METHOD: creates SecurityContext and sets Authentication
   └─ With TEST_EXECUTION: has not yet created Authentication from annotation
   │
JUnit Jupiter: @BeforeEach
   ├─ TEST_METHOD: can read the annotation's Authentication
   └─ TEST_EXECUTION: cannot yet read the annotation's Authentication
   │
Spring TestContext: beforeTestExecution
   └─ With TEST_EXECUTION: now creates and sets the context
   │
JUnit Jupiter: @Test
   └─ Both modes have Authentication available
   │
Spring TestContext: afterTestExecution
   │
JUnit Jupiter: @AfterEach
   └─ The annotation's context is typically still present if test code hasn't changed it
   │
Spring TestContext: afterTestMethod
   └─ WithSecurityContextTestExecutionListener clears the context
   │
   ▼
End of test
```

At the start of the test, `WithSecurityContextTestExecutionListener` looks for supported annotations (such as `@WithMockUser` or a custom annotation meta-annotated with `@WithSecurityContext`). It invokes the corresponding factory to create the context at the chosen event. When the test finishes, the listener triggers context cleanup via `TestSecurityContextHolder.clearContext()`.

Two boundaries must be distinguished:

1. **`beforeTestMethod` vs `beforeTestExecution`** determines whether context creation occurs before or after `@BeforeEach`.
2. **`afterTestExecution` vs `afterTestMethod`** are two distinct callbacks; `WithSecurityContextTestExecutionListener` clears the context when the test method ends, in `afterTestMethod`. Choosing `TEST_EXECUTION` does not move cleanup to "immediately after `@Test`, before `@AfterEach`".

If another extension, listener, or logic actively modifies `SecurityContextHolder`, you cannot assume the context remains intact at every point. The sequence above describes the default mechanism when no other code overrides it.

## 3. TEST_METHOD: @BeforeEach Can Use the Mocked User

With `TEST_METHOD`, Spring Security Test prepares the authentication before JUnit executes `@BeforeEach`. This is convenient when setup code needs to know the principal, such as preparing data owned by the current user or configuring a mock based on the user's permissions.

The JUnit Jupiter example below requires no database. `@SpringJUnitConfig` initializes the Spring TestContext, and an empty `@Configuration` is enough to demonstrate the listener's role:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(TestMethodTimingTest.Config.class)
class TestMethodTimingTest {

    @BeforeEach
    void prepare() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        // beforeTestMethod has already run, so @BeforeEach sees "lan".
        assertThat(authentication).isNotNull();
        assertThat(authentication.getName()).isEqualTo("lan");
    }

    @Test
    @WithMockUser(
            username = "lan",
            authorities = "report:read",
            setupBefore = TestExecutionEvent.TEST_METHOD
    )
    void userCoSanTruocBeforeEach() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication.getAuthorities())
                .extracting("authority")
                .contains("report:read");
    }

    @Configuration
    static class Config {
    }
}
```

You can omit `setupBefore = TEST_METHOD` because it is the default on `@WithMockUser`:

```java
@Test
@WithMockUser(username = "lan", authorities = "report:read")
void vanLaTestMethod() {
    // Authentication is already prepared before @BeforeEach.
}
```

An important detail of this example: `@BeforeEach` only asserts user `lan` because this class has **one** test method with that annotation. If a class has multiple tests using different identities, `@BeforeEach` should not hard-code `lan` for all of them. You can read whichever name is currently present for shared setup, or place identity-specific logic inside each test method.

### When Is TEST_METHOD Appropriate?

- The data required to build `Authentication` already exists before the test method begins.
- `@BeforeEach` needs to read the username/authorities from `SecurityContextHolder` to prepare business data.
- You want concise, readable default behavior with minimal boilerplate.
- You use `@WithMockUser` with a ready-made mock principal and authorities without waiting for a repository to insert data.

## 4. TEST_EXECUTION: @BeforeEach Runs Before Building the Context

`TEST_EXECUTION` reverses only the relative order between context creation and `@BeforeEach`. This is useful when setup logic creates prerequisites that `WithSecurityContextFactory` must use, such as saving an account, assigning permissions, creating a tenant, or configuring `UserDetailsService`.

An example focused on the timeline:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(TestExecutionTimingTest.Config.class)
class TestExecutionTimingTest {

    @BeforeEach
    void beforeEach() {
        // In this standalone example, no other code sets a context.
        // The TEST_EXECUTION listener has not yet created user "lan".
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication()).isNull();
    }

    @Test
    @WithMockUser(
            username = "lan",
            roles = "READER",
            setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void authenticationXuatHienNgayTruocTest() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication).isNotNull();
        assertThat(authentication.getName()).isEqualTo("lan");
        assertThat(authentication.getAuthorities())
                .extracting("authority")
                .contains("ROLE_READER");
    }

    @AfterEach
    void afterEach() {
        // Listener cleans up in afterTestMethod, after the @AfterEach callback.
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");
    }

    @Configuration
    static class Config {
    }
}
```

Expecting `null` inside `@BeforeEach` illustrates an isolated context not set by any other component. It is **not a universal rule**: another extension, test infrastructure, or setup code might have set an authentication earlier. What matters is that **the authentication from `@WithMockUser(..., setupBefore = TEST_EXECUTION)` has not yet been created by the listener during `@BeforeEach`**.

`@AfterEach` in this example still reads `lan` because the listener cleans up in `afterTestMethod`, which runs later than JUnit's `@AfterEach`. You should not place `assertThat(...).isEqualTo("lan")` inside a shared `@AfterEach` for a class with multiple test methods using different identities or no annotation.

## 5. Crucial Use Case: Creating UserDetails in @BeforeEach

A very common mistake is using `@WithUserDetails("lan")` when the `lan` account is only created inside `@BeforeEach`.

### 5.1. Why Can the Default Mode Fail?

Consider the sequence:

```text
@WithUserDetails(value = "lan")    // default setupBefore: TEST_METHOD
        │
        ▼
beforeTestMethod
  └─ WithUserDetailsSecurityContextFactory
      └─ UserDetailsService.loadUserByUsername("lan")
          └─ Not found because data does not exist yet
        │
        X  TEST fails before @BeforeEach runs
        │
@BeforeEach: createUser("lan")   // did not get a chance to execute
```

`@WithUserDetails` is not a form login or HTTP Basic login. It calls `UserDetailsService` to retrieve `UserDetails` and build `Authentication` for the test. Thus, if the data is not ready at the right moment, the factory cannot construct the context.

### 5.2. Solution: TEST_EXECUTION

The complete example below uses `InMemoryUserDetailsManager`. It contains only one test method to avoid duplicate-username collisions in a Spring-cached context. In a real project using a repository/DB, you can replace `createUser(...)` with the appropriate persistence call.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.userdetails.InMemoryUserDetailsManager;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithUserDetails;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(DynamicUserDetailsTest.Config.class)
class DynamicUserDetailsTest {

    @Autowired
    InMemoryUserDetailsManager testUsers;

    @BeforeEach
    void createUserBeforeAuthentication() {
        UserDetails lan = User.withUsername("lan")
                .password("{noop}test-password")
                .authorities("report:read")
                .build();
        testUsers.createUser(lan);
    }

    @Test
    @WithUserDetails(
            value = "lan",
            userDetailsServiceBeanName = "testUsers",
            setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void loadsUserCreatedInBeforeEach() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(auth.getName()).isEqualTo("lan");
        assertThat(auth.getPrincipal()).isInstanceOf(UserDetails.class);
        assertThat(auth.getAuthorities())
                .extracting("authority")
                .contains("report:read");
    }

    @Configuration
    static class Config {
        @Bean
        InMemoryUserDetailsManager testUsers() {
            return new InMemoryUserDetailsManager();
        }
    }
}
```

Tracing the outcome step by step:

1. Spring TestContext calls `beforeTestMethod`. The listener detects that the annotation specifies `TEST_EXECUTION` and defers context creation.
2. JUnit runs `@BeforeEach`. The `testUsers` bean receives the `UserDetails` for `lan`.
3. Spring TestContext calls `beforeTestExecution`. The `@WithUserDetails` factory fetches `lan` from `testUsers`, then sets the authentication on the context.
4. The `@Test` method reads the expected principal and authority.
5. When the test ends, the listener clears the context; deleting the user data (if needed) belongs to fixture design, not the listener's responsibility.

`{noop}` in the password string is purely for the example's test data; this test **does not verify passwords**. Selecting `TEST_EXECUTION` ensures the right context-creation order, and does not turn `@WithUserDetails` into a real password-authentication test.

**If multiple test methods create the same username on a reused `InMemoryUserDetailsManager`**, you must delete/recreate the fixture or use distinct usernames to avoid duplicate-data errors. With a database, you can use transactional test rollbacks, per-test isolated data, or an explicit cleanup strategy. The listener only clears the security context, not repositories.

### When Should You Consider Another Approach?

If the account already exists from a class-level fixture, SQL script, or bean configuration before the test method begins, the default `TEST_METHOD` may be sufficient. Do not switch to `TEST_EXECUTION` out of habit. Change timing only when there is a **genuine dependency** between code in `@BeforeEach` and the factory creating the context.

## 6. Customizing Timing with @WithSecurityContext

Spring Security Test lets you write custom annotations for complex principals via `@WithSecurityContext`:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithSecurityContext(
        factory = WithTenantUserFactory.class,
        setupBefore = TestExecutionEvent.TEST_EXECUTION
)
public @interface WithTenantUser {
    String username();
    String tenant();
}
```

This illustrative example assumes an application-defined `WithTenantUserFactory` implementing `WithSecurityContextFactory<WithTenantUser>`. When the annotation specifies `TEST_EXECUTION`, the factory is invoked after `@BeforeEach`, so it can use tenant data initialized there. The requirement remains that the factory must return an appropriate `SecurityContext`, typically via `SecurityContextHolder.createEmptyContext()` followed by setting `Authentication`.

Do not confuse three distinct concerns:

- **Timing:** the `setupBefore` value on the annotation (or `@WithSecurityContext` meta-annotation).
- **Content creation:** `WithSecurityContextFactory` determines the principal, credentials, and authorities.
- **Cleanup:** `WithSecurityContextTestExecutionListener` manages the context after the test finishes.

If you want callers to override timing on each usage of a custom annotation, design the attribute and `@AliasFor`/meta-annotation mapping carefully. There is no guarantee that an arbitrary field named `setupBefore` on a custom annotation will automatically control `@WithSecurityContext` without proper mapping.

## 7. How Do TEST_METHOD and TEST_EXECUTION Affect MockMvc?

On Servlet, `@WithMockUser` configures the user for the **test**, while `MockMvc.perform(...)` dispatches a request through the security filters (when Spring Security is integrated). These two scopes have different lifecycles.

```text
Spring TestContext
├─ before @BeforeEach  ───────── TEST_METHOD sets Authentication
├─ @BeforeEach         ───────── initializes MockMvc, fixtures, mock dependencies
├─ after @BeforeEach   ───────── TEST_EXECUTION sets Authentication
├─ @Test               ───────── MockMvc.perform(request)
│                                ├─ Spring Security filter chain
│                                ├─ checks authentication/authorization
│                                └─ clears request context
└─ afterTestMethod     ───────── clears TestSecurityContextHolder
```

**Both options work for testing requests sent inside the `@Test` body.** Request handling code will see the mocked identity if `MockMvc` is properly configured with Spring Security. The difference shows up when `@BeforeEach` actively reads the context or sends a request that needs the annotation's identity.

Servlet example using `MockMvc` in an application that already has a `GET /api/reports` controller, where the endpoint requires `ROLE_READER` and HTTP Basic is configured:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportHttpTimingTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void prepareFixture() {
        // With TEST_EXECUTION, user "lan" has not yet been attached by the listener.
        // You can initialize data, mock services, and fixtures here.
    }

    @Test
    @WithMockUser(
            username = "lan",
            roles = "READER",
            setupBefore = TestExecutionEvent.TEST_EXECUTION
    )
    void userDuocDatTruocKhiGuiRequest() throws Exception {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");

        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isOk());
    }
}
```

This example requires a **real Spring Boot application** with the assumed endpoint and `SecurityFilterChain`. `@SpringBootTest` and `@AutoConfigureMockMvc` only set up the test harness; they do not create the endpoint themselves. If the test builds `MockMvc` manually, you can use `MockMvcBuilders.webAppContextSetup(webApplicationContext).apply(springSecurity()).build()` to integrate security filters.

In a complete HTTP test suite, all of the following cases should be covered:

| Identity/request | Assuming policy on `/api/reports` requires `ROLE_READER` | Expected with HTTP Basic |
| --- | --- | --- |
| No user | Unauthenticated | `401 Unauthorized` |
| `@WithMockUser(roles = "GUEST")` | Authenticated but missing authority | `403 Forbidden` |
| `@WithMockUser(roles = "READER")` | Authorized | `200 OK` |

These status codes depend on the actual `SecurityFilterChain` and entry point; if the application enables form login, unauthenticated requests may receive `302`. Both `TEST_METHOD` and `TEST_EXECUTION` can verify these cases when requests are sent **inside `@Test`**. If `@BeforeEach` calls a protected endpoint, choose `TEST_METHOD` or explicitly attach an identity to the request; `TEST_EXECUTION` has not yet created the annotation's user when `@BeforeEach` runs.

### Do Not Treat Context Creation Timing as Proof of HTTP Protection

A test showing `SecurityContextHolder.getContext().getAuthentication()` is non-null proves that the identity was attached on the **test thread**. It does not prove that `MockMvc` executed `SecurityFilterChain`. Always integrate Spring Security into `MockMvc` and assert responses/behavior both when permitted and when denied.

When executing multiple requests and wanting to reuse the test's identity, you can use `SecurityMockMvcRequestPostProcessors.testSecurityContext()` to make the context source explicit for a request:

```java
mockMvc.perform(get("/api/reports").with(testSecurityContext()))
        .andExpect(status().isOk());
```

With `springSecurity()` or appropriate auto-configuration, supplying the annotation context is usually already wired. Calling `testSecurityContext()` is useful when highlighting the boundary between the test holder and the request.

## 8. Reactive, Background Threads, and Important Limitations

`setupBefore` controls **when** the listener sets `SecurityContext`, not a mechanism for propagating security across threads.

### Servlet and Asynchronous Tasks

`SecurityContextHolder` uses `ThreadLocal` by default on Servlet. `@WithMockUser(setupBefore = TEST_EXECUTION)` can attach the right user just before `@Test`, yet tasks executed on an `ExecutorService` still will not automatically see that user. Whenever switching threads, use supporting wrappers such as `DelegatingSecurityContextExecutorService` or a corresponding executor/decorator, and ensure the worker context is cleared after the task. Changing `setupBefore` does not solve thread propagation.

### WebFlux and WebTestClient

Reactive applications use **Reactor Context** for the security context along the pipeline, rather than relying on a fixed `ThreadLocal` throughout. Spring Security Test has dedicated Reactive support, including `ReactorContextTestExecutionListener` for appropriate Reactive tests and `SecurityMockServerConfigurers` for `WebTestClient`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
```

This example assumes `WebTestClient` is integrated with Spring Security and the endpoint permits `ROLE_READER`. This way of supplying a user to a Reactive request is independent of `setupBefore` on `@WithMockUser`; if test code also uses annotations, understand how the Spring TestContext listener and Reactor Context/WebFlux HTTP work together.

### Mocked JWT, OAuth2, and OIDC

When `MockMvc` or `WebTestClient` uses `jwt()`, `oauth2Login()`, `oidcLogin()`, and the corresponding mock security configurers, the mocked identity/token is usually supplied directly on the **request**. Do not infer that setting `setupBefore = TEST_EXECUTION` causes a token to be signed, signature-checked, routed through an OAuth2 Authorization Server, or verified via real OIDC login.

If the goal is testing authorization by claims/scopes/roles, mocks are appropriate. If the goal is verifying invalid JWT signatures, expired tokens, issuer/audience validation, or real login flows, design tests that exercise the corresponding real authentication components.

## 9. Common Mistakes When Choosing Timing

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `@BeforeEach` sees user `lan` when trying to check unauthenticated state | Using default `TEST_METHOD` | Consider `TEST_EXECUTION`; during data setup, do not assume no context exists if other listeners are active |
| `@BeforeEach` calls `getAuthentication().getName()` and hits `NullPointerException` | Test chose `TEST_EXECUTION` | Move code needing the user into `@Test`/after setup time, or use `TEST_METHOD` |
| `@WithUserDetails("lan")` throws `UsernameNotFoundException` | User is created in `@BeforeEach` while factory runs in `beforeTestMethod` | Use `setupBefore = TEST_EXECUTION` or create the user earlier |
| `@Test` has no user despite `@WithMockUser` | Missing Spring TestContext, missing listener, or overridden listener list | Check `SpringExtension`/`@SpringBootTest` and `@TestExecutionListeners` |
| `@AfterEach` still sees the user, looks like a leak | Listener has not run `afterTestMethod` yet | That is normal lifecycle order; the listener clears the context afterward |
| Second test receives the first test's identity | Context set manually without cleanup, static variable used, or global holder strategy changed | Call `TestSecurityContextHolder.clearContext()`, use `try/finally`, keep tests isolated |
| `@Test` has a user but the request returns `401` | `MockMvc` lacks security filter/test-context integration, or request goes over real network | Integrate `springSecurity()`; for real servers, send credentials/token in the request |
| Request returns `403` despite the right role | Rule checks a different authority, or CSRF blocks state-changing requests | Check `roles`/`authorities` and `csrf()` in the request |
| Reactive test loses user after thread switch | Relying on `SecurityContextHolder` ThreadLocal to infer Reactor context | Use Reactor/WebFlux APIs and mock configurers |

### Quick Selection Rule

If `@BeforeEach` **needs to read** the user provided by the annotation, prefer `TEST_METHOD`. If `@BeforeEach` **needs to create data so the factory can build** that user, choose `TEST_EXECUTION`. If only `@Test` uses the mock user, both usually produce the same outcome; keep the default to keep code concise.

Do not use `@DirtiesContext` or switch `SecurityContextHolder` to `MODE_GLOBAL` to work around timing mismatches. Those are broad changes that do not address whether the listener runs before or after `@BeforeEach`.

## 10. Practice Exercise

Prepare a Spring Security Test project with JUnit Jupiter and a test `UserDetailsService`. Complete the following steps:

1. Write a test using the default `@WithMockUser`. Inside `@BeforeEach`, read `SecurityContextHolder.getContext().getAuthentication().getName()` and verify the user already exists.
2. Switch the annotation to `setupBefore = TEST_EXECUTION`. Put assertions in `@Test`, and verify that the annotation's user has not yet been created in `@BeforeEach` within an isolated context.
3. Create `UserDetails` inside `@BeforeEach` and use the default `@WithUserDetails` to observe why the factory can fail. Switch to `TEST_EXECUTION` and verify the user loads successfully.
4. Create an HTTP endpoint requiring `ROLE_READER`, integrate Spring Security into `MockMvc`, and send three requests as anonymous, `GUEST`, and `READER`. Explain why choosing `TEST_METHOD` or `TEST_EXECUTION` does not alter authorization rules when the requests run in `@Test`.
5. Add `@AfterEach` to observe authentication right after the test finishes. Explain which Spring TestContext callback is responsible for clearing the context.
6. Create a similar WebFlux test with `WebTestClient.mutateWith(mockUser(...))` and compare test-context setup timing with how identity flows through Reactor Context.

Once done, you should be able to answer three questions: **when is the context created; which thread/request uses the context; and where is the context cleared?** Choosing the right `setupBefore` solves the first question; the other two require understanding Spring Security's context storage and propagation mechanisms.

### References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security API — TestExecutionEvent](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/TestExecutionEvent.html)
- [Spring Security API — WithMockUser](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithMockUser.html)
- [Spring Security API — WithUserDetails](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithUserDetails.html)
- [Spring Security API — WithSecurityContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html)
- [Spring Security — Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
