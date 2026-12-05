# Clearing Context After Tests to Prevent Identity Leakage

A test runs as user `lan` and passes. However, the very next test—intended to verify an anonymous request—sees `lan` inside `SecurityContextHolder`. This is a clear sign that security state has escaped the scope owned by the first test.

Spring Security uses a context to bind `Authentication` to the current execution thread. On Servlet, the default strategy typically stores the context via `ThreadLocal`; JUnit and executors can reuse the same thread across multiple tasks. If a test sets a context without clearing it, the stale identity can affect subsequent assertions, services, or requests. Therefore, **context cleanup is an essential part of test isolation**.

This lesson belongs to the **Context and Lifecycle** chapter of the **SPRING_SECURITY_TESTING** module, focusing on automatic cleanup by `WithSecurityContextTestExecutionListener`, how to use `TestSecurityContextHolder.clearContext()` and `SecurityContextHolder.clearContext()`, `@AfterEach`/`try-finally` conventions, and boundaries for Servlet requests, thread pools, and Reactive pipelines. The goal is to verify authentication, authorization, and HTTP protection with `spring-security-test` without one test's identity leaking into another.

## 1. What Is Identity Leakage?

Identity leakage occurs when a test or task places an `Authentication` into the context but fails to clear or restore state on time. A subsequent test unintentionally reads the stale context and executes with a user, role, or authority that does not belong to it.

Faulty example:

~~~java
@Test
void testAsLan() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    "lan",
                    "N/A",
                    AuthorityUtils.createAuthorityList("ROLE_READER"));

    SecurityContextHolder.getContext().setAuthentication(authentication);

    // Assertions for user lan.
    // No cleanup step.
}
~~~

If the test runner thread is reused, `SecurityContextHolder` may still hold the context that was set. The next test may no longer start from the expected clean state.

Another scenario involves the test holder:

~~~java
TestSecurityContextHolder.setAuthentication(authentication);
~~~

This call places the authentication into both `TestSecurityContextHolder` and `SecurityContextHolder`. Clearing only one holder can leave test state behind in the other.

Leakage can cause symptoms such as:

- An anonymous test unexpectedly reads the username from a previous test.
- An unauthorized test case passes because a leftover role remains active.
- Assertions on `Authentication` depend on test execution order.
- A test passes when run in isolation but fails when running the full suite.
- A task running on a thread pool picks up a context that does not belong to the current request or task.

## 2. Who Clears the Context in the Test Lifecycle?

When Spring TestContext is used with `spring-security-test` and the default security listener is registered, `WithSecurityContextTestExecutionListener` is responsible for clearing the context after each test method. This listener handles annotations such as `@WithMockUser`, `@WithAnonymousUser`, `@WithUserDetails`, and custom annotations meta-annotated with `@WithSecurityContext`.

Typical sequence with JUnit Jupiter:

~~~text
Spring TestContext: beforeTestMethod
  └─ WithSecurityContextTestExecutionListener
       └─ sets up context if the test has a security annotation
JUnit Jupiter: @BeforeEach
JUnit Jupiter: @Test
JUnit Jupiter: @AfterEach
Spring TestContext: afterTestMethod
  └─ WithSecurityContextTestExecutionListener
       └─ TestSecurityContextHolder.clearContext()
            ├─ clears TestSecurityContextHolder
            └─ clears SecurityContextHolder
~~~

Key detail: `@AfterEach` runs before Spring TestContext's `afterTestMethod` callback. Consequently, when using `@WithMockUser` under the default listener mechanism, the annotation-created authentication can still be read inside `@AfterEach` (unless test code modified or cleared it). The listener cleans up afterward.

For annotation-based tests, you normally **do not need to clear the context manually** just because you used `@WithMockUser`. Let the listener manage the lifecycle. However, if a test mutates the holder directly, sets a context outside the annotation mechanism, or runs without the default listener, you must manage cleanup explicitly.

The listener only clears security state. It does not delete fixture data, roll back transactions outside the test transaction mechanism, shut down executors created by the test, or reset application static variables.

## 3. Distinguishing the Two clearContext() Methods

Spring Security provides two APIs commonly used during cleanup. Their names are similar, but their scopes differ:

| API | Cleanup scope | When to use |
| --- | --- | --- |
| `SecurityContextHolder.clearContext()` | Clears the context in `SecurityContextHolder` on the current strategy/thread | Tests or application code that wrote directly to the security holder |
| `TestSecurityContextHolder.clearContext()` | Clears the context in both `TestSecurityContextHolder` **and** `SecurityContextHolder` | Tests that used the test holder or need to clear all test security state |

Example:

~~~java
// When setting directly on SecurityContextHolder:
SecurityContextHolder.setContext(context);
try {
    // Execute the test code that requires the context.
} finally {
    SecurityContextHolder.clearContext();
}

// When setting via TestSecurityContextHolder:
TestSecurityContextHolder.setContext(context);
try {
    // Execute the test code that requires the context.
} finally {
    TestSecurityContextHolder.clearContext();
}
~~~

If you call `SecurityContextHolder.clearContext()` after calling `TestSecurityContextHolder.setContext(...)`, the test holder may still retain the context. A subsequent request fed from the test holder could restore the old identity. Always match the cleanup API to the setup API.

Do not assert that `SecurityContextHolder.getContext()` returns `null` after calling `clearContext()`. Under the default strategy, the next call to `getContext()` creates a new empty context. If you want to verify state, read `getAuthentication()` and verify it has no value.

## 4. Using @AfterEach for Manually Configured Contexts

If a test creates a context manually in `@BeforeEach` or in the test body, `@AfterEach` can be used to clear it:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class ManualContextCleanupTest {

    @BeforeEach
    void setUpUser() {
        var authentication =
                new UsernamePasswordAuthenticationToken(
                        "lan",
                        "N/A",
                        AuthorityUtils.createAuthorityList("ROLE_READER"));

        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
    }

    @Test
    void currentUserIsLan() {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");
    }

    @AfterEach
    void clearContext() {
        SecurityContextHolder.clearContext();
    }
}
~~~

In this example, the test manages `SecurityContextHolder` directly and clears that same holder in `@AfterEach`. If you switch to `TestSecurityContextHolder.setAuthentication(...)` or `setContext(...)`, change the cleanup call to `TestSecurityContextHolder.clearContext()`.

Another pattern is setting the context directly inside the test with `try/finally`:

~~~java
@Test
void cleanupRunsEvenWhenAssertionFails() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    "lan", "N/A",
                    AuthorityUtils.createAuthorityList("ROLE_READER"));

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(authentication);

    try {
        SecurityContextHolder.setContext(context);

        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");

        // Other assertions may throw errors.
    } finally {
        SecurityContextHolder.clearContext();
    }
}
~~~

`finally` guarantees cleanup executes even when an assertion or business call throws an exception. This is ideal when the context only needs to exist for a small block of code and you want to bound its scope precisely.

## 5. Using TestSecurityContextHolder Properly

`TestSecurityContextHolder` is designed to support Spring Security tests, especially alongside `MockMvc`. It holds the test's expected context while also updating `SecurityContextHolder` on the current thread. The `testSecurityContext()` request post-processor can use that context to populate a `MockMvc` request.

Example:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.test.context.TestSecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class TestHolderCleanupTest {

    @Test
    void usesTestHolderAndClearsBothHolders() {
        var authentication =
                new UsernamePasswordAuthenticationToken(
                        "lan",
                        "N/A",
                        AuthorityUtils.createAuthorityList("ROLE_READER"));

        try {
            TestSecurityContextHolder.setAuthentication(authentication);

            assertThat(TestSecurityContextHolder.getContext()
                    .getAuthentication().getName()).isEqualTo("lan");
        } finally {
            TestSecurityContextHolder.clearContext();
        }
    }
}
~~~

In this simple example, `finally` makes the context's scope unmistakable. Cleanup can live in `@AfterEach` if the entire class follows the same context setup pattern and every test goes through the JUnit lifecycle.

If using `@WithMockUser`, the security listener creates and clears the context automatically. If a test intentionally calls `TestSecurityContextHolder.setAuthentication(...)` to override the annotation-created user, determine which layer owns the final context and clean up in the right place. Avoid letting both the listener and multiple redundant callbacks clean up unnecessarily, which obscures execution order.

## 6. With @WithMockUser, Manual Cleanup Is Normally Unnecessary

Example:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringExtension;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(SpringExtension.class)
class ListenerManagedCleanupTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void runsWithLan() {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");
    }

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void nextTestHasItsOwnIdentity() {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("mai");
    }

    @AfterEach
    void observeBeforeListenerCleanup() {
        // This callback runs before afterTestMethod.
        // If a test uses @WithMockUser and did not clear manually,
        // the current test's authentication is normally still present here.
    }
}
~~~

For each test, the listener prepares the context according to that method's annotation and clears it after the method. You should not add an `@AfterEach` just to call `SecurityContextHolder.clearContext()` in every annotation-driven test unless the test has a reason to manage or override state manually.

Keep the default Spring TestContext infrastructure intact. If a custom `@TestExecutionListeners` replaces the default listener list, `WithSecurityContextTestExecutionListener` may no longer be invoked. In that case, do not assume `@WithMockUser` cleans up after itself; restore the default listeners via the appropriate merge mode or explicitly declare all required listeners.

## 7. Clearing Context for Servlet HTTP Requests

In Servlet applications, Spring Security manages context per request lifecycle. The filter chain loads the context for the request, allows authentication/authorization filters to use it, and clears the context from the holder when processing finishes.

At a high level:

~~~text
HTTP request begins
    │
    ▼
SecurityContextHolderFilter
    └─ loads SecurityContext for the request
    │
Authentication / Authorization filters
    └─ use or modify the context
    │
Controller / handler
    └─ processes the request
    │
End of filter chain (even on exception)
    └─ SecurityContextHolder is cleared in finally
    │
HTTP response
~~~

This is a different mechanism from the test listener's cleanup. The listener clears the **test method's** context; the security filter chain clears the **HTTP request's** context. Do not expect a request filter to clear state that the test placed directly on the JUnit thread before dispatching the request, especially when the test holder may still retain a context to supply to the next request.

When using `MockMvc`, integrate Spring Security properly:

~~~java
mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
~~~

Or use Spring Boot's `@AutoConfigureMockMvc` with security filters enabled. Then every request passes through the filter chain and its request context is managed by the filter lifecycle. Building `standaloneSetup` without filters means tests may skip both cleanup and HTTP-layer authorization checks.

Example testing distinct users per request:

~~~java
mockMvc.perform(get("/api/reports")
        .with(user("lan").roles("READER")))
        .andExpect(status().isOk());

mockMvc.perform(get("/api/reports")
        .with(anonymous()))
        .andExpect(status().isUnauthorized());
~~~

This snippet assumes the endpoint requires authentication, the HTTP Basic entry point returns `401` for anonymous requests, and `MockMvc` has filters integrated. The second request is explicitly given an anonymous identity and should not rely on leftover state from the first request.

## 8. Thread Pool Boundaries and Asynchronous Tasks

`SecurityContextHolder` defaults to `MODE_THREADLOCAL` on Servlet. Each thread has its own context, yet thread pools reuse worker threads across many tasks. If a task sets a context without clearing it, a later task running on the same worker may read the wrong identity.

An unwrapped task might look like:

~~~java
executor.submit(() -> {
    SecurityContextHolder.setContext(context);
    return service.readReport();
    // Without clearing in finally, the worker may retain the context.
});
~~~

If managing context manually inside a worker, clear it inside the task itself:

~~~java
executor.submit(() -> {
    try {
        SecurityContextHolder.setContext(context);
        return service.readReport();
    } finally {
        SecurityContextHolder.clearContext();
    }
});
~~~

Spring Security provides wrappers such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextCallable`, `DelegatingSecurityContextExecutor`, and `DelegatingSecurityContextExecutorService`. These wrappers set the appropriate context before running the task and clear it when the task finishes, preventing leaks on thread pools.

Example using an executor service in a test with `@WithMockUser`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutorService;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(AsyncSecurityContextTest.Config.class)
class AsyncSecurityContextTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void taskReceivesTheSubmittingUsersContext() throws Exception {
        ExecutorService delegate = Executors.newFixedThreadPool(2);
        ExecutorService secured =
                new DelegatingSecurityContextExecutorService(delegate);

        try {
            Future<String> result = secured.submit(() ->
                    SecurityContextHolder.getContext()
                            .getAuthentication().getName());

            assertThat(result.get(3, TimeUnit.SECONDS)).isEqualTo("lan");
        } finally {
            delegate.shutdownNow();
        }
    }

    @Configuration
    static class Config {
    }
}
~~~

This example assumes the submitting thread currently holds `lan`'s authentication when `submit` is called; the wrapper captures the context according to its mechanism and applies it on the worker during execution. Once the task completes, the wrapper restores/clears the worker's state so it does not taint the next task. In production code, configure an executor suited to the desired context propagation rather than manually copying ThreadLocals.

Do not switch the entire JVM to `MODE_GLOBAL` to mask context bugs; likewise, do not rely on `MODE_INHERITABLETHREADLOCAL` as a general solution for thread pools. Inheritable thread-local copies values only at thread creation time and does not match the lifecycle of individual tasks submitted to reused workers.

## 9. Cleanup in Reactive Differs from ThreadLocal

In WebFlux, Spring Security uses Reactor Context to pass security context per subscriber/pipeline. It is not a ThreadLocal pinned to a single thread. When a subscription completes, the context attached to that subscription does not automatically become the default context of a new subscription.

Even so, you should still avoid:

- Storing `Authentication` or `SecurityContext` in static or global variables.
- Reusing a Reactor Context holding an old identity for a different request.
- Sharing a mutable context object across independent pipelines.
- Assuming that clearing `SecurityContextHolder` on the JUnit thread clears a pipeline's Reactor Context.

For reactive method security tests, `ReactorContextTestExecutionListener` assists in providing the test context. For Reactive HTTP, `WebTestClient` and Spring Security configurers provide per-request identity. Use the APIs built for the Reactive model instead of mechanically applying ThreadLocal cleanup patterns.

Example `WebTestClient` request supplying a user for a single request:

~~~java
webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

When the request finishes, the pipeline/request context is governed by the Reactive lifecycle. If a test manually constructs a context or retains a reference for reuse, make sure that identity is never shared across tests.

## 10. Parallel Tests and SecurityContextHolder Strategy

JUnit or build tools can execute tests in parallel. Default `MODE_THREADLOCAL` gives independent threads separate contexts, yet it does not protect against a test leaving a context behind on a thread that is later reused. Issues commonly arise from:

- Tests storing `Authentication` or `SecurityContext` in static fields.
- Tests switching the `SecurityContextHolder` strategy while other tests are running.
- Async tasks failing to clear context on worker threads.
- A manual test calling `setContext` without cleanup.
- Tests sharing a mutable context across multiple threads.

Never call `SecurityContextHolder.setStrategyName(...)` inside individual test methods. It is a JVM-wide static strategy configuration that can disrupt parallel tests and components that already cached the previous strategy. If an application requires a different strategy, configure it at the application level and test it in isolation rather than toggling it per test.

If a test needs to swap the context temporarily and restore the prior state, capture the current context beforehand and restore it in `finally`. However, for independent tests, the simpler and safer approach is to create a fresh context, use it within the test scope, and call `clearContext()`. Never share a single mutable `SecurityContext` across tests just to save a few lines of setup.

## 11. Common Cleanup Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Anonymous test reads the user from the previous test | Previous test set context manually without clearing | Use `@AfterEach` or `try/finally` |
| Called `SecurityContextHolder.clearContext()` yet the next request still sees the old user | `TestSecurityContextHolder` still holds the context | Call `TestSecurityContextHolder.clearContext()` |
| Test with `@WithMockUser` leaks when running the full suite | Default listener was replaced or test overwrote context manually | Check `WithSecurityContextTestExecutionListener` and cleanup in manual code |
| `@AfterEach` still sees `Authentication` | Listener cleans up in `afterTestMethod`, which runs after `@AfterEach` | That is normal ordering; check at the appropriate callback/test |
| Test passes alone but fails in the suite | Thread or executor was reused with stale state still present | Clear holders and worker tasks; remove static state |
| First request uses the right user, second request uses the wrong user | Test holder or request post-processor unintentionally kept context | Specify identity per request and clear the test holder |
| Worker thread reads user from a previous task | Task set context without clearing it | Use `DelegatingSecurityContext` wrappers or `finally` |
| Reactive test sees stale context | Sharing context/`Authentication` via global state or misusing pipelines | Keep context scoped per subscription/request and avoid mutable global state |
| Added `@DirtiesContext` but the failure persists | Security context lives on holders/threads or workers, not just in `ApplicationContext` | Clear the proper holders and executors |

## 12. Isolation Verification Checklist

When you suspect identity leakage, check each step in order:

1. Locate every call to `SecurityContextHolder.setContext(...)`, `setAuthentication(...)`, or `TestSecurityContextHolder.setContext(...)`.
2. For each manual setup point, verify the matching cleanup API is called.
3. Verify cleanup executes even when an assertion fails or an exception is thrown; prefer `try/finally` or an appropriate cleanup callback.
4. Confirm `@WithMockUser` and the default listeners are still active in Spring TestContext.
5. Inspect executors/task wrappers and ensure worker threads are cleaned up after each task.
6. Check for static variables, mutable singletons, and global holder strategy changes.
7. Run the test standalone and then across the full class/suite; vary test order to uncover hidden dependencies.
8. For `MockMvc`, verify the filter chain is integrated; for `WebTestClient`, inspect context propagation along the Reactor pipeline.

You can write a test checking initial state by asserting `SecurityContextHolder.getContext().getAuthentication()` is `null` before setting a context, though that assertion is only valid if no other listener or extension has already set an identity. Never rely on test execution order to establish preconditions for another test; every test must set up and clean up the state it owns.

## 13. Practice Exercise

Create two independent tests:

- The first test sets `lan`'s `Authentication` directly in `SecurityContextHolder` and verifies a service reads the username.
- The second test mocks an anonymous user and verifies an action requiring `ROLE_READER` is denied.

Try these variations:

1. Omit cleanup in the first test, run both tests, and observe the risk of thread/test-order dependency.
2. Add an `@AfterEach` calling `SecurityContextHolder.clearContext()`; rerun the suite.
3. Change the first test to `TestSecurityContextHolder.setAuthentication(...)`, while temporarily calling only `SecurityContextHolder.clearContext()`. Explain why the test holder can still retain the identity.
4. Switch cleanup to `TestSecurityContextHolder.clearContext()` and verify both holders are cleared.
5. Move setup into a helper using `try/finally`, intentionally force an assertion failure, and observe that cleanup still executes.
6. Submit a task through `DelegatingSecurityContextExecutorService`; verify the worker sees the expected user and does not retain the context after completion.
7. Use `MockMvc` and `WebTestClient` to verify each request receives its own explicitly supplied identity without depending on the previous request.

Desired outcome: every test starts in a known state, uses only the identity requested by that test, and finishes without leaving context outside its ownership boundary. That is essential for authentication, authorization, and HTTP protection test suites to run reliably per test, per class, and across the entire suite.

## References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security API — TestSecurityContextHolder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/TestSecurityContextHolder.html)
- [Spring Security API — WithSecurityContextTestExecutionListener](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html)
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Spring Security — Persisting Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
