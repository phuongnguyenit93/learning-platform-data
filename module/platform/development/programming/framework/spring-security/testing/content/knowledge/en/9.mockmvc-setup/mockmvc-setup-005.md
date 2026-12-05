# Role of the TestSecurityContextHolder Processor in Requests

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **Servlet/Spring MVC with MockMvc**, explaining how `TestSecurityContextHolder` and Spring Security Test's security context processor bring test-declared identities into each request.

After this lesson, you will be able to:

1. Distinguish the application's `SecurityContextHolder` from `TestSecurityContextHolder` used for testing.
2. Describe the lifecycle from `@WithMockUser` to a MockMvc request, through security filters and controllers.
3. Understand the role of `TestSecurityContextHolderPostProcessor` when applying `SecurityMockMvcConfigurers.springSecurity()`.
4. Choose among `@WithMockUser`, `with(user(...))`, `with(authentication(...))`, and manual context setup.
5. Avoid stale context leaking between tests, confusion with real login sessions, and test cases yielding misleading results.

## 1. Two SecurityContextHolders with Two Purposes

In Spring Security, `SecurityContextHolder` is where application code accesses the current identity via `SecurityContextHolder.getContext().getAuthentication()`. In Servlet applications, it typically uses a thread-local storage strategy; security filters establish the context before processing a request and clear it after the request completes.

In tests, Spring Security Test provides `TestSecurityContextHolder`. It holds test-prepared authentication state so that state can be transferred into a MockMvc request even when the application's `SecurityContextHolder` is cleared by filters after an execution.

| Component | Purpose | Who uses it? |
| --- | --- | --- |
| `SecurityContextHolder` | Access the `SecurityContext` of the current processing flow | Filters, controllers, services, application code |
| `SecurityContext` | Holds `Authentication` and related information | Spring Security and the application |
| `TestSecurityContextHolder` | Holds test-scoped context, supporting transfer into mock requests | Spring Security Test and test code |
| `TestSecurityContextHolderPostProcessor` | Attaches the context stored in the test holder onto the MockMvc request | Spring Security Test's MockMvc integration mechanism |
| `WithSecurityContextTestExecutionListener` | Prepares and clears context when tests use `@WithMockUser` or `@WithSecurityContext` | Spring Test / Spring Security Test |

Crucially, **the two holders do not replace each other**. Controllers and services still read `SecurityContextHolder` just as when the application runs in production. `TestSecurityContextHolder` is where the test holds authentication state so the integration can populate it on each request.

## 2. Why Is TestSecurityContextHolderPostProcessor Needed?

A test may declare:

~~~java
@Test
@WithMockUser(username = "linh", roles = "EDITOR")
void editorCanReadProfile() {
    // Call MockMvc here
}
~~~

`@WithMockUser` is handled by Spring Security Test via `WithSecurityContextTestExecutionListener`. The listener prepares a `SecurityContext` containing a mocked `Authentication` for the test. However, an HTTP request traversing the filter chain has its own lifecycle: security filters may load context from a request/session repository, replace the context currently on the thread, and clear the context once the request finishes.

If you merely set the context on the test thread and call MockMvc without proper integration, the state may not reach the request as expected. Spring Security Test solves this with the `TestSecurityContextHolderPostProcessor` processor.

When you use:

~~~java
MockMvc mockMvc = webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

`SecurityMockMvcConfigurers.springSecurity()` configures the application context's security filter onto MockMvc and registers support for processing the test security context. The processor reads the context stored in `TestSecurityContextHolder` and attaches it to the mock request so security filters can use it when loading context for that execution.

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant L as WithSecurityContextTestExecutionListener
    participant H as TestSecurityContextHolder
    participant P as TestSecurityContextHolderPostProcessor
    participant F as Spring Security Filters
    participant C as Controller
    T->>L: Start test with @WithMockUser
    L->>H: Set mocked SecurityContext
    T->>P: mockMvc.perform(request)
    P->>H: Read test context
    P->>F: Attach context to request
    F->>F: Load SecurityContext and check permissions
    F->>C: Forward request if allowed
    C-->>T: Response for andExpect(...)
    Note over F: Filters clear SecurityContextHolder after request
    T->>L: End test
    L->>H: Clear test context
~~~

The class name `TestSecurityContextHolderPostProcessor` describes its duty at the **test context → mock request** boundary. You normally do not need to instantiate this class yourself; use `springSecurity()` to configure the integration according to Spring Security Test's standard mechanism.

## 3. Lifecycle of a Request with a Mocked Identity

The process can be divided into four stages:

**Before the test method:** Spring Test invokes Spring Security Test's listener. With `@WithMockUser`, the listener creates a mocked authentication and places the context into the test security context infrastructure. The default setup timing is before running the test method; the annotation allows changing this timing via the `setupBefore` attribute.

**When creating the request:** `TestSecurityContextHolderPostProcessor` (integrated when configuring MockMvc with `springSecurity()`) transfers the test context onto the request. Request post-processors such as `with(user(...))` can also prepare authentication specifically for that request.

**Inside the security filter chain:** Security filters load `SecurityContext` for the request and execute authentication/authorization/CSRF steps per the application configuration. If the request is allowed, it continues to `DispatcherServlet` and the controller. Application code still reads the identity via `SecurityContextHolder`.

**After the request and after the test:** Filters clear `SecurityContextHolder` according to the request lifecycle. The test holder retains test state until the listener cleans up according to the test lifecycle. Consequently, the next test should not inherit the previous test's identity.

### Short Lifecycle Diagram

~~~text
@WithMockUser
    ↓
WithSecurityContextTestExecutionListener
    ↓
TestSecurityContextHolder (test identity)
    ↓ TestSecurityContextHolderPostProcessor
MockHttpServletRequest
    ↓
SecurityContextRepository / security filters
    ↓
SecurityContextHolder (request processing)
    ↓
Controller / Service
    ↓
Filter cleanup → test listener cleanup
~~~

In the model above, `SecurityContextRepository` may load context from the session or request attributes depending on configuration. Spring Security Test's processor exists to feed the mocked context into mock requests; it does not automatically turn that identity into a persistent user login session in the system.

## 4. Complete Example with @WithMockUser

### 4.1. Application Configuration

The example uses Spring Boot Servlet, HTTP Basic, and an endpoint returning the current username.

File `src/main/java/example/DemoApplication.java`:

~~~java
package example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }
}
~~~

File `src/main/java/example/ProfileController.java`:

~~~java
package example;

import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {
    @GetMapping("/api/profile")
    String profile(Principal principal) {
        return principal.getName();
    }
}
~~~

File `src/main/java/example/SecurityConfiguration.java`:

~~~java
package example;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/profile").authenticated()
                .anyRequest().permitAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

### 4.2. Creating MockMvc with springSecurity()

File `src/test/java/example/TestSecurityContextHolderTest.java`:

~~~java
package example;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class TestSecurityContextHolderTest {
    @Autowired
    WebApplicationContext context;

    MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void anonymousRequestIsRejected() throws Exception {
        mockMvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void annotationContextIsAvailableToRequest() throws Exception {
        mockMvc.perform(get("/api/profile"))
            .andExpect(status().isOk())
            .andExpect(content().string("linh"));
    }

    @Test
    void requestCanUseItsOwnUser() throws Exception {
        mockMvc.perform(get("/api/profile")
                .with(user("mai").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("mai"));
    }
}
~~~

The `annotationContextIsAvailableToRequest` test clearly demonstrates the processor's role: the test declares the identity with an annotation, without needing to attach `with(user(...))` to the request itself, yet the controller receives the `linh` principal because the test context was transferred to the request via the Spring Security integration.

The `requestCanUseItsOwnUser` test shows another option: the identity is placed directly on the request. This approach is helpful when one test needs to make multiple requests with different users.

### 4.3. Expected Results

| Test | Identity source | Result |
| --- | --- | --- |
| `anonymousRequestIsRejected` | No identity | 401 |
| `annotationContextIsAvailableToRequest` | `@WithMockUser("linh")` → test holder → request | 200, body `linh` |
| `requestCanUseItsOwnUser` | `with(user("mai"))` on request | 200, body `mai` |

These statuses match HTTP Basic in the example. If the application uses form login, an anonymous request may receive a 302 redirect instead of 401.

## 5. Distinguishing @WithMockUser and with(user(...))

Both are often used interchangeably in tests, yet their scope of effect differs:

| Criterion | `@WithMockUser` | `with(user(...))` |
| --- | --- | --- |
| Scope | Test method or class | A specific request |
| How it is prepared | Test execution listener and `TestSecurityContextHolder` | Request post-processor |
| Requires `springSecurity()` to test the full security pipeline? | Yes | Yes |
| Multiple identities in one test | Requires changing context another way or using a request post-processor | Easy to attach a different user per request |
| Typical goal | Multiple assertions in one test using the same identity | An individual request needing its own principal/authorities |
| Checks real password? | No | No |

Example with two users in one test:

~~~java
@Test
void twoUsersCanBeTestedInOneMethod() throws Exception {
    mockMvc.perform(get("/api/profile")
            .with(user("alice").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));

    mockMvc.perform(get("/api/profile")
            .with(user("bob").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(content().string("bob"));
}
~~~

`with(user(...))` avoids changing the default identity for the entire test method. It helps prevent coupling to shared context state when simulating multiple independent requests.

### When to Use with(authentication(...))?

When you need a custom principal or authorities, you can build an `Authentication` and attach it to the request:

~~~java
Authentication authentication =
    new UsernamePasswordAuthenticationToken(
        "service-user",
        "N/A",
        List.of(new SimpleGrantedAuthority("REPORT_READ"))
    );

mockMvc.perform(get("/api/reports")
        .with(authentication(authentication)))
    .andExpect(status().isOk());
~~~

The snippet assumes route `/api/reports` is configured to require authority `REPORT_READ` and imports `org.springframework.security.core.Authentication`, `UsernamePasswordAuthenticationToken`, `SimpleGrantedAuthority`, and `java.util.List`. This is still **mocked authentication**: it tests an authorization rule receiving a principal with the corresponding authority, without running credential verification.

## 6. Manually Setting TestSecurityContextHolder When Truly Necessary

Normally, prefer `@WithMockUser` or a request post-processor. If a test needs to set up context dynamically outside annotations, `TestSecurityContextHolder` has APIs to set and read context:

~~~java
SecurityContext testContext = SecurityContextHolder.createEmptyContext();
testContext.setAuthentication(
    UsernamePasswordAuthenticationToken.authenticated(
        "operator",
        "N/A",
        List.of(new SimpleGrantedAuthority("ROLE_OPERATOR"))
    )
);

TestSecurityContextHolder.setContext(testContext);
try {
    mockMvc.perform(get("/api/profile"))
        .andExpect(status().isOk());
} finally {
    TestSecurityContextHolder.clearContext();
}
~~~

Required imports include `org.springframework.security.core.context.SecurityContext`, `SecurityContextHolder`, `TestSecurityContextHolder`, `UsernamePasswordAuthenticationToken`, `SimpleGrantedAuthority`, and `java.util.List`. The controller in section 4's example returns the principal name, so the request receives `operator`.

**Always clear the context in `finally`** when setting it manually. Otherwise, state can leak into other requests or tests on the same thread. `TestSecurityContextHolder.clearContext()` is designed to clean the test holder state; do not rely on filters automatically clearing the test holder.

Avoid using `SecurityContextHolder.setContext(...)` as the default way to mock a user before calling MockMvc. The filter chain may load context from a repository for the request and overwrite or clear the current thread's context. Set context via supported test mechanisms so it is transferred properly into the request.

## 7. Timing of SecurityContext Preparation and Cleanup

`@WithMockUser` and `@WithSecurityContext` let you control when the context is prepared using the `setupBefore` attribute:

~~~java
@Test
@WithMockUser(
    username = "linh",
    roles = "USER",
    setupBefore = TestExecutionEvent.TEST_EXECUTION
)
void contextIsPreparedBeforeTestExecution() throws Exception {
    mockMvc.perform(get("/api/profile"))
        .andExpect(status().isOk());
}
~~~

The default value is `TestExecutionEvent.TEST_METHOD`, meaning context is prepared before executing the test method according to the listener lifecycle. `TEST_EXECUTION` allows preparing later, right before the test execution phase. This distinction matters when tests use JUnit callbacks or other listeners that inspect security state at a specific point. Do not change the timing without a clear lifecycle requirement.

Points to remember about cleanup:

- `WithSecurityContextTestExecutionListener` sets up context for the test and clears it after the test per its lifecycle.
- The application's `SecurityContextHolder` is cleared by Spring Security filters after the request finishes.
- `TestSecurityContextHolder` serves test state; if set manually, the test must actively clean it up.
- Using `@DirtiesContext` or running in parallel is not a substitute for proper context lifecycle management.

An isolated test may pass on its own yet fail when the entire suite runs together if a manually set context is not cleared or if shared mutable state exists.

## 8. TestSecurityContextHolder Is Not a Real Login Session

A common misconception is that `@WithMockUser` creates a login session for the user. In reality, the annotation creates a mocked `Authentication` for the test; it does not:

- Submit username/password to the login endpoint.
- Check the password encoder or user store.
- Run form login, HTTP Basic, or external authentication flows the way a real client does.
- Automatically persist a durable login session in the HTTP session for a subsequent request from another client to reuse.
- Verify the signature, issuer, audience, or expiration of a real JWT.

To test that a session is saved and restored, write a test simulating the appropriate login flow: send a request to the login endpoint, receive the session/cookie, then send a follow-up request with the same session and verify the identity is restored via `SecurityContextRepository`. `TestSecurityContextHolder` does not replace this test.

Similarly, `with(jwt())` can create a mocked `JwtAuthenticationToken` to test scopes/authorities; to verify the decoder and validator, send a real bearer token through the configured filter chain.

## 9. Common Mistakes

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| `@WithMockUser` present yet controller sees no principal | Missing `springSecurity()` integration or MockMvc in use is not the configured instance | Build with `webAppContextSetup(context).apply(springSecurity())` or use Boot auto-config |
| `TestSecurityContextHolder` populated yet request still gets 401 | Test holder is not attached to the request automatically without the integration mechanism | Check `springSecurity()` and the post-processor |
| Request without `@WithMockUser` returns 200 | Security filters are not running or matcher permits access | Add a denied test case and verify chains/matchers |
| Subsequent test receives stale identity | Test set context manually without clearing | Use `try/finally` and `TestSecurityContextHolder.clearContext()` |
| `with(user(...))` has no effect | Request uses a MockMvc without security filters or processor is not applied to the invoked request | Check the instance and placement of `.with(...)` |
| POST returns 403 despite correct role | Missing CSRF token | Try `with(csrf())` and test CSRF separately |
| Mock user succeeds yet real login fails | Mock user skips authentication provider/password decoder | Write tests sending credentials or bearer tokens through real filters |
| Different results between single test and suite | Manual context/shared state not cleared or test ordering leaks | Clean state, remove order dependencies, re-run full suite |

### Quick Debugging Checklist

1. Was MockMvc built with `springSecurity()` or did Boot register filters?
2. Does the test use the exact MockMvc instance that was configured?
3. Was `@WithMockUser` processed by the test execution listener?
4. Did the request receive context from `TestSecurityContextHolderPostProcessor` or a per-request post-processor?
5. Was a filter chain selected for that URL, and does it require CSRF?
6. Was any manually set context cleared after the test?

When extra evidence is needed, enable `org.springframework.security.web.FilterChainProxy` logging at `DEBUG` or `TRACE` in tests to observe which filter chain is selected. Logs assist diagnosis, while status and body assertions remain the primary behavioral evidence.

## 10. Servlet vs. Reactive Scope

`TestSecurityContextHolderPostProcessor` belongs to **Servlet MockMvc** integration. Reactive/WebFlux applications have their own testing mechanism based on `WebTestClient` and reactive security test configurers.

| Servlet | Reactive |
| --- | --- |
| `MockMvc` | `WebTestClient` |
| `SecurityContextHolder` per servlet request/thread | Reactive security context bound to Reactor Context |
| `TestSecurityContextHolder` / `@WithMockUser` in MockMvc | Reactive test support such as `mockUser()` |
| `SecurityMockMvcConfigurers.springSecurity()` | `SecurityMockServerConfigurers.springSecurity()` |
| `with(user(...))` / `with(jwt())` | `mutateWith(mockUser())` / `mutateWith(mockJwt())` |

Do not apply Servlet post-processors to a Reactive pipeline. When testing WebFlux, bind `WebTestClient` to the reactive application context and use the corresponding security test utilities. Both models aim to establish an identity for tests, yet differ in how context is stored and propagated.

## 11. Practice Exercises

**Exercise 1 — Trace the lifecycle.** Add logs or breakpoints in the test method, the controller, and after `mockMvc.perform(...)` finishes. Observe `TestSecurityContextHolder` and `SecurityContextHolder` at each point. Explain why the application context is cleared after the request while the test holder remains for the test.

**Exercise 2 — Compare annotation and request processor.** Write one test using `@WithMockUser("linh")` and one using `with(user("linh"))`. Call the same `GET /api/profile` and compare how the identity reaches the request.

**Exercise 3 — Multiple requests, multiple users.** Within a single test method, send two requests with `alice` and `bob` using `with(user(...))`. Confirm responses reflect each identity accurately with no cross-contamination.

**Exercise 4 — Manual context cleanup.** Set context via `TestSecurityContextHolder.setContext(...)`, run a request inside `try/finally`, and call `clearContext()`. Add a subsequent test to confirm the old principal is gone.

**Exercise 5 — Distinguish mock from login.** Use `@WithMockUser` to check authorization. Then write an integration test for real login and a follow-up request using the session/cookie. Explain why the two tests prove different behaviors.

## 12. Key Takeaways

**`TestSecurityContextHolder` holds the test identity; `TestSecurityContextHolderPostProcessor` transfers that context into the MockMvc request; security filters load the context for processing, and application code continues reading `SecurityContextHolder`.** `springSecurity()` is the integration point that makes these components work together properly when building MockMvc manually.

Choose `@WithMockUser` for test-method-scoped identities, `with(user(...))` for per-request identities, and manual context only when dynamic control is necessary. Always include both allowed and denied access cases, clean up any manually set context, and write separate tests when verifying real login, sessions, or tokens.
