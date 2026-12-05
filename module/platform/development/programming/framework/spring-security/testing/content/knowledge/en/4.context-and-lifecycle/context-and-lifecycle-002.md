# TestSecurityContextHolder and Its Role in Mock Web Testing

In Servlet applications, every HTTP request passes through the Spring Security filter chain. A filter may load a `SecurityContext` from a `SecurityContextRepository` into `SecurityContextHolder`, and then clear the context from the thread when the request finishes. This raises a problem when writing tests: if a test places a user into `SecurityContextHolder`, how does it preserve the intended identity for subsequent `MockMvc.perform(...)` calls?

`TestSecurityContextHolder` from the `spring-security-test` library solves that exact problem. It stores **the test's intended context**, separate from the context holder manipulated by HTTP security filters during the request lifecycle. This lesson belongs to the **Context and Lifecycle** chapter of the `SPRING_SECURITY_TESTING` module, supporting the goal of verifying authentication, authorization, and HTTP protection with `MockMvc` on Servlet, while distinguishing this mechanism from `WebTestClient` on Reactive.

## 1. Why Is TestSecurityContextHolder Needed?

Two similarly named concepts must be distinguished:

- `SecurityContextHolder` is the Spring Security API used by the application during business processing: retrieving `Authentication` from the current thread's context.
- `TestSecurityContextHolder` is the API in package **`org.springframework.security.test.context`**, which provides an intentional context for tests, especially when HTTP filters may modify or clear `SecurityContextHolder` while executing a simulated request.

Consider a test that sends two consecutive requests:

```text
JUnit execution thread:
  TestSecurityContextHolder  ───── Authentication of "lan" ─────────┐
          │                                                         │
          │  .with(testSecurityContext())                            │
          ▼                                                         │
  MockMvc.perform(GET /api/me)                                       │
          │                                                         │
          ▼                                                         │
  Spring Security filter chain                                      │
    ├─ loads request context into SecurityContextHolder             │
    ├─ runs controller and checks authorization                      │
    └─ clears SecurityContextHolder when the request finishes       │
          │                                                         │
          └─ returns HTTP result to JUnit                           │
                                                                    │
  MockMvc.perform(GET /api/me) ◄─────────────────────────────────────┘
          │       continues retrieving the test's expected context
          └─ second request is processed under the supplied context
```

The diagram illustrates Servlet testing when `MockMvc` has Spring Security integration enabled. The exact filters and repositories depend on the Spring Security version and configuration; the core principle remains that **the context used during a request and the context the test wants to reuse have different lifecycles**.

If you only call:

```java
SecurityContextHolder.setContext(context);
mockMvc.perform(get("/api/me"));
```

there is no guarantee that the request will use the `context` just set. Filters may load a different context from the repository, and typically clear `SecurityContextHolder` once processing completes. That is why `TestSecurityContextHolder` and the `testSecurityContext()` request post-processor exist.

> **Limitation:** `TestSecurityContextHolder` only builds a mock identity inside the test. It does not log in to the server, does not prove a session was persisted, does not sign a JWT, and does not cause real HTTP requests sent over a network port to carry that identity.

## 2. Four APIs to Remember

The `TestSecurityContextHolder` class provides the following static methods:

| API | Effect | When to use |
| --- | --- | --- |
| `setAuthentication(Authentication)` | Creates a new `SecurityContext` containing the authentication; sets this context on **both** `TestSecurityContextHolder` and `SecurityContextHolder` | When you want to quickly set an existing identity |
| `setContext(SecurityContext)` | Sets a created context on **both** holders | When you need a custom context or special principal |
| `getContext()` | Reads the context stored in `TestSecurityContextHolder` | Inspecting the test's expected context |
| `clearContext()` | Clears **both** `TestSecurityContextHolder` and `SecurityContextHolder` on the current thread | Cleaning up mock state after use |

`setAuthentication(...)` is helpful when you already have an `Authentication` and do not want to repeat the context-creation boilerplate.

```java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.test.context.TestSecurityContextHolder;

Authentication reader = new UsernamePasswordAuthenticationToken(
        "lan",
        "N/A",
        AuthorityUtils.createAuthorityList("ROLE_READER")
);

try {
    TestSecurityContextHolder.setAuthentication(reader);

    Authentication fromTestHolder =
            TestSecurityContextHolder.getContext().getAuthentication();
    // fromTestHolder.getName().equals("lan")
} finally {
    TestSecurityContextHolder.clearContext();
}
```

Unlike calling only `SecurityContextHolder.setContext(...)`, calling `TestSecurityContextHolder.setAuthentication(reader)` updates both holders at once. Consequently, services executed directly on the test thread can read from `SecurityContextHolder`, while the HTTP testing layer can pull the context from `TestSecurityContextHolder`.

When you need a custom context, use `setContext(...)`:

```java
SecurityContext testContext = SecurityContextHolder.createEmptyContext();
testContext.setAuthentication(reader);
TestSecurityContextHolder.setContext(testContext);
```

Do not call `TestSecurityContextHolder.getContext().setAuthentication(...)` without first explicitly establishing a context: whether a context is already present from a listener depends on test configuration and lifecycle. Calling `setAuthentication(...)` or creating a fresh context makes examples clearer and more reproducible.

## 3. Interaction with @WithMockUser and TestExecutionListener

In Spring TestContext Framework integration tests, `WithSecurityContextTestExecutionListener` looks for annotations such as `@WithMockUser`, `@WithUserDetails`, or custom annotations meta-annotated with `@WithSecurityContext`. The listener creates a mock context and sets it so the test can use it.

Common lifecycle with JUnit Jupiter:

```text
WithSecurityContextTestExecutionListener.beforeTestMethod
    └─ creates and sets context from @WithMockUser into test/security holders

@BeforeEach
@Test
    ├─ test code can read Authentication
    └─ MockMvc picks up the mock context if integrated
@AfterEach

WithSecurityContextTestExecutionListener.afterTestMethod
    └─ TestSecurityContextHolder.clearContext()
       (clears both the test holder and SecurityContextHolder)
```

By default, the context is set before `@BeforeEach`. You can switch to `setupBefore = TestExecutionEvent.TEST_EXECUTION` to set the context after `@BeforeEach` but before the test method; this is useful when building the context depends on data initialized beforehand.

With `@WithMockUser(username = "lan", roles = "READER")`, the listener creates a mock `Authentication` named `lan` with authority `ROLE_READER`. `@WithMockUser` does **not** check passwords and does not require the `lan` account to exist in a database.

Example:

```java
@Test
@WithMockUser(username = "lan", roles = "READER")
void listenerDatDanhTinhChoBaiTest() {
    Authentication auth =
            TestSecurityContextHolder.getContext().getAuthentication();

    assertThat(auth.getName()).isEqualTo("lan");
    assertThat(auth.getAuthorities())
            .extracting("authority")
            .contains("ROLE_READER");
}
```

The relevant imports are `org.springframework.security.test.context.TestSecurityContextHolder`, `org.springframework.security.test.context.support.WithMockUser`, and `org.springframework.security.core.Authentication`. The snippet above must run inside Spring TestContext with the Spring Security listener; a plain JUnit test will not activate `@WithMockUser` merely by adding the annotation.

**There is no need to call `setAuthentication(...)` manually when `@WithMockUser` already describes the desired user.** Manually overwriting it mid-test can replace the identity created by the listener and make results harder to trace. Use the manual API when the test's purpose is to build a specialized `Authentication` or `SecurityContext`.

## 4. Bridging from Test Context to MockMvc

For Servlet requests to receive the mock security context, `MockMvc` must have Spring Security integration configured. With a `WebApplicationContext`, the standard setup is:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

@BeforeEach
void setUp() {
    mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
            .apply(springSecurity())
            .build();
}
```

`springSecurity()` adds the Spring Security filter chain and the `TestSecurityContextHolderPostProcessor` needed to pull the test context when running with annotations. When using `@SpringBootTest` or `@WebMvcTest` together with `@AutoConfigureMockMvc` and default security filters enabled, this integration is typically configured automatically by Spring Boot.

The request post-processor named `SecurityMockMvcRequestPostProcessors.testSecurityContext()` lets you explicitly state that this request should use the context from `TestSecurityContextHolder`:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.testSecurityContext;

mockMvc.perform(get("/api/me").with(testSecurityContext()))
       .andExpect(status().isOk());
```

Once `apply(springSecurity())` has been applied, transferring an annotation-based context into the request is usually configured automatically. Adding `.with(testSecurityContext())` is a way to **make the bridging mechanism explicit** in lessons, and is helpful when inspecting behavior or setting up the context programmatically.

If you build `MockMvc` with `standaloneSetup(...)` without adding the appropriate security filters, a successful request may only prove that the controller can handle input. It **does not prove** that authentication/authorization rules at the HTTP layer were enforced. Furthermore, a request post-processor can attach a context to the request, but only when the proper filter/security context repository mechanism participates will the controller and security checks receive that context.

## 5. Complete Example: Two HTTP Requests Sharing the Same Mock Identity

The following example uses Spring Test, Spring MVC, and `spring-security-test` without depending on Spring Boot. It defines a `GET /api/me` endpoint that returns the username, declares a rule requiring authentication, and executes multiple requests to demonstrate the role of `TestSecurityContextHolder`.

Required project dependencies: `spring-test`, `spring-webmvc`, `spring-security-config`, `spring-security-web`, `spring-security-test`, JUnit Jupiter, and AssertJ.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.test.context.TestSecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;
import org.springframework.test.context.web.WebAppConfiguration;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.testSecurityContext;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(SpringExtension.class)
@WebAppConfiguration
@ContextConfiguration(classes = TestSecurityContextWebTest.WebConfig.class)
class TestSecurityContextWebTest {

    @Autowired
    WebApplicationContext webApplicationContext;

    MockMvc mockMvc;

    @BeforeEach
    void setup() {
        mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
                .apply(springSecurity())
                .build();
    }

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void withMockUserTuongTacVoiMockMvc() throws Exception {
        assertThat(TestSecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");

        mockMvc.perform(get("/api/me").with(testSecurityContext()))
                .andExpect(status().isOk())
                .andExpect(content().string("lan"));
    }

    @Test
    void setAuthenticationChoNhieuRequest() throws Exception {
        Authentication mai = new UsernamePasswordAuthenticationToken(
                "mai", "N/A",
                AuthorityUtils.createAuthorityList("ROLE_READER"));

        try {
            TestSecurityContextHolder.setAuthentication(mai);

            mockMvc.perform(get("/api/me").with(testSecurityContext()))
                    .andExpect(status().isOk())
                    .andExpect(content().string("mai"));

            // The first request has ended, but the test's context
            // can still be reused for the next request.
            assertThat(TestSecurityContextHolder.getContext()
                    .getAuthentication().getName()).isEqualTo("mai");

            mockMvc.perform(get("/api/me").with(testSecurityContext()))
                    .andExpect(status().isOk())
                    .andExpect(content().string("mai"));
        } finally {
            TestSecurityContextHolder.clearContext();
        }
    }

    @Test
    void postProcessorDatDanhTinhRiengChoRequest() throws Exception {
        mockMvc.perform(get("/api/me").with(user("binh").roles("READER")))
                .andExpect(status().isOk())
                .andExpect(content().string("binh"));
    }

    @Test
    void khongCoDanhTinhThiNhan401() throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isUnauthorized());
    }

    @RestController
    static class MeController {
        @GetMapping("/api/me")
        String currentUser(Authentication authentication) {
            return authentication.getName();
        }
    }

    @Configuration
    @EnableWebMvc
    @EnableWebSecurity
    @Import(MeController.class)
    static class WebConfig {
        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http)
                throws Exception {
            return http
                    .authorizeHttpRequests(authorize -> authorize
                            .requestMatchers("/api/me").authenticated()
                            .anyRequest().denyAll())
                    .httpBasic(Customizer.withDefaults())
                    .build();
        }
    }
}
```

In this example, `401` on the anonymous request comes from the HTTP Basic entry point. If the application uses form login, a similar scenario can lead to a `302` redirect; response codes must be evaluated against the project's actual security configuration.

What to observe in `setAuthenticationChoNhieuRequest()`:

1. `setAuthentication(mai)` places the expected context into the test holder.
2. `.with(testSecurityContext())` supplies that context to the first request.
3. The filter processes the request and then returns thread control to the test.
4. `TestSecurityContextHolder.getContext()` remains the source of the test's expected context.
5. The second request is supplied with the `mai` identity again without performing a new login.

**Do not infer from both requests seeing `mai` that the application persisted a login session.** The test actively injected the context into each request. To verify session/cookie persistence, send a sequence of requests carrying the actual session/cookie without re-injecting a mock identity.

## 6. Choosing How to Supply a User: Three Different Scopes

| Approach | Intended scope | Strengths | Limitations |
| --- | --- | --- | --- |
| `@WithMockUser` / `@WithUserDetails` | Default identity for a test or test class via listener | Concise, expressive, easy to read | Depends on Spring TestContext; does not validate real tokens or passwords |
| `TestSecurityContextHolder.setAuthentication(...)` / `setContext(...)` | Context set by test code, reusable across multiple mock requests | Supports custom principals and authentications | Must manage cleanup manually; requires bridging into requests |
| `.with(user(...))` / `.with(authentication(...))` / `.with(securityContext(...))` | Identity for **one specific MockMvc request** | Great for testing multiple roles within the same test | Only works when filter/security context integration is properly wired |
| `.with(jwt())` / `.with(oauth2Login())` / `.with(oidcLogin())` | Simulated request styled for JWT, OAuth2, or OIDC | Tests authorization by claims, scopes, and principal | Does not prove real JWT signature validation or provider login flow |

On the same endpoint, you can write both allow and deny cases right at the request level:

```java
mockMvc.perform(get("/api/admin").with(user("lan").roles("READER")))
       .andExpect(status().isForbidden());

mockMvc.perform(get("/api/admin").with(user("mai").roles("ADMIN")))
       .andExpect(status().isOk());
```

These two assertions assume `/api/admin` exists, requires `ROLE_ADMIN`, and returns `200` on success. They test HTTP-layer rules far better than merely asserting that an `Authentication` object exists in the test holder.

In a test that has `@WithMockUser` at the class level or has called `setAuthentication(...)`, make it explicit which requests keep the default identity and which requests override it. When using the `user(...)`, `authentication(...)`, or `securityContext(...)` post-processors, specify the choice directly inside `perform(...)` to avoid misreading which user is active.

## 7. Lifecycle and Isolation Pitfalls

### 7.1. Clearing Only SecurityContextHolder

```java
TestSecurityContextHolder.setAuthentication(reader);

// ... run test assertions ...

SecurityContextHolder.clearContext(); // Does not clear the test holder!
```

The final call only clears `SecurityContextHolder`, whereas `TestSecurityContextHolder` has its own context storage. If a subsequent request uses `testSecurityContext()`, it may still receive the stale context. For self-managed tests, always use:

```java
try {
    TestSecurityContextHolder.setAuthentication(reader);
    // assertions
} finally {
    TestSecurityContextHolder.clearContext();
}
```

If you are using `WithSecurityContextTestExecutionListener`, the listener clears both holders after the test method finishes. `finally` remains appropriate for manual context setups that need an independent scope or run without the listener.

### 7.2. Treating the Test Holder as Application-Wide Shared State

Both the default Servlet holder and `TestSecurityContextHolder`'s storage are tied to the test execution context on the thread. Do not use `TestSecurityContextHolder` as a global identity singleton shared across other threads, a server running on a random port, or tests running in parallel. HTTP requests sent over the network do not automatically carry `Authentication` from the JUnit thread; you must send an Authorization header, session/cookie, or real login credentials.

If you genuinely want to test logic inside an `ExecutorService` or `@Async`, use a mechanism that propagates `SecurityContext` to the worker thread (such as `DelegatingSecurityContextExecutorService`) and verify the task result. `TestSecurityContextHolder` does not replace thread-propagation mechanisms.

### 7.3. Confusing Mock Context with Authentication Verification

`@WithMockUser` and `.with(user(...))` create an already-accepted identity for testing. If you want to test a user entering the wrong password, send a request to the login endpoint or HTTP Basic mechanism with the corresponding credentials. If you want to verify that a resource server rejects a JWT with an invalid signature, run tests exercising real token decoding/verification; using `.with(jwt())` alone bypasses real token validation.

For OAuth2/OIDC, `oauth2Login()` and `oidcLogin()` are useful for simulating principals, claims, and authorities during authorization checks, but they do not test the full redirect/callback flow of the identity provider.

### 7.4. Relying on SecurityContextHolder After a Request

When the HTTP security filter finishes processing, `SecurityContextHolder` may already have been cleared. Therefore, an assertion reading `SecurityContextHolder.getContext()` **after** `mockMvc.perform(...)` is not a reliable way to verify the user **inside** the controller. Instead, use:

- `content()`, `jsonPath()`, `status()`, or the business outcome of the endpoint;
- an appropriate request post-processor to establish the identity;
- `TestSecurityContextHolder.getContext()` when the specific goal is to inspect the test's own context.

### 7.5. Omitting Filter Configuration Yet Concluding Authorization Works

If `MockMvcBuilders.standaloneSetup(controller)` runs without the necessary security filters, the test may invoke the controller directly. Observing `200` in this setup does not prove that `@PreAuthorize`, `authorizeHttpRequests` rules, or CSRF protection were enforced.

For Servlet HTTP tests, prefer `webAppContextSetup(...).apply(springSecurity())` or Spring Boot's auto-configured `MockMvc` with filters enabled. When testing state-changing requests via `POST`/`PUT`/`DELETE`, also account for CSRF: a request can fail with `403` due to a missing CSRF token, completely unrelated to the user's roles.

## 8. Comparison with Reactive Testing

In WebFlux, `ReactiveSecurityContextHolder` propagates context through **Reactor Context**. `TestSecurityContextHolder` and `MockMvc` request post-processors are designed primarily for **Servlet** HTTP testing, not as a mechanism for passing identity across every thread in a reactive pipeline.

With `WebTestClient`, Spring Security provides dedicated mechanisms, such as:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isOk();
```

This snippet assumes a WebFlux application with an `/api/me` endpoint permitting `READER` users and a `WebTestClient` integrated with Spring Security. When building a custom setup, apply `SecurityMockServerConfigurers.springSecurity()` appropriately. If you want to mock OAuth2/JWT on Reactive, use the corresponding APIs in `SecurityMockServerConfigurers`; do not call `TestSecurityContextHolder.getContext()` and assume it will flow through the Reactor pipeline.

## 9. Quick Troubleshooting Checklist

| Symptom | What to check | Resolution |
| --- | --- | --- |
| Test holder has `lan` but endpoint sees anonymous | Whether `MockMvc` has security filters and the post-processor | Use `apply(springSecurity())`, properly configured `@AutoConfigureMockMvc`, or `.with(testSecurityContext())` |
| First request succeeds, second request loses the user | Whether the request context is re-attached from the test holder | Use `testSecurityContext()` for requests that need mocking; do not infer session persistence |
| Next test carries over the identity from the previous test | Whether `clearContext()` was called on the **test holder** | Use `try/finally` or the Spring Security listener; avoid static variables |
| `@WithMockUser` is present but `getContext()` is empty | Whether the test has the Spring TestContext listener; when `setupBefore` runs | Enable Spring TestContext integration and check setup timing |
| Request with `.with(user(...))` returns `200` despite missing permissions | Whether the real HTTP filter chain is applied | Configure `MockMvc` with security integration and assert denied cases |
| `POST` unexpectedly returns `403` | Whether CSRF is enabled; whether the request includes a token | Use `.with(csrf())` for valid CSRF tests, and add a missing-token test case |
| Mock JWT test passes but real JWT fails | Whether real decoding/signature/issuer/audience checks are tested | Separate mock authorization tests from real token verification tests |
| `WebTestClient` does not see the identity | Whether Spring Security WebFlux / Reactor Context is wired | Use the corresponding Reactive testing support |

## 10. Self-Check Practice

Build a `GET /api/reports` endpoint with rule `hasRole("ADMIN")` and write the following cases:

1. Use `@WithMockUser(username = "mai", roles = "ADMIN")`, read the username from `TestSecurityContextHolder.getContext()`, and then invoke the request with `MockMvc`.
2. Remove the annotation, create an `Authentication` for `mai` manually via `setAuthentication(...)`; perform two consecutive requests with `testSecurityContext()`. Verify both are permitted.
3. Switch the identity using `.with(user("lan").roles("READER"))` for one request and expect `403`; then send a request as `ADMIN` and expect `200`.
4. Add a `POST` case with CSRF enabled to distinguish between CSRF failures and authorization failures.
5. Write another test using `try/finally` to clean up the context manually; explain why calling `SecurityContextHolder.clearContext()` alone is insufficient.

After completing these steps, answer three questions: **Who owns the test's context? Who handles the context during each HTTP request? What evidence proves authorization actually ran?** Distinguishing these three boundaries will help you choose the right way to supply identities and avoid most context-leakage bugs in mock web tests.

### References

- [Spring Security API — TestSecurityContextHolder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/TestSecurityContextHolder.html)
- [Spring Security — Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security API — SecurityMockMvcRequestPostProcessors](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html)
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Testing Reactive Applications](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
