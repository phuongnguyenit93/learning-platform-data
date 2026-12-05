# SecurityContextHolder and Context Scope Across Test Threads

In Spring Security tests, a method may see the user `lan`, while a task running on another thread sees no user at all. Similarly, placing `@WithMockUser` on a test does not mean every HTTP request sent to the application carries that identity. To verify authentication, authorization, and HTTP protection with `spring-security-test`, you need to understand **where the security context is stored, what scope it applies to, and when it is cleared**.

This lesson belongs to the **Context and Lifecycle** chapter, focusing on `SecurityContextHolder` in **Servlet** applications, how Spring Test allocates/clears the context, and its boundaries when switching threads. At the end of the lesson, we will compare this with **Reactive**, where the context is propagated through Reactor Context. The examples use Java, JUnit Jupiter, AssertJ, and Spring Security Test.

## 1. Three Components: `SecurityContextHolder`, `SecurityContext`, and `Authentication`

Typical access flow on Servlet:

```text
SecurityContextHolder       Static access point to the current thread's context
        │
        ▼
SecurityContext             Container for security state
        │ getAuthentication()
        ▼
Authentication              Principal, authorities, authentication details
```

Reading the current identity:

```java
SecurityContext context = SecurityContextHolder.getContext();
Authentication authentication = context.getAuthentication();

if (authentication != null) {
    String username = authentication.getName();
    Collection<? extends GrantedAuthority> authorities =
            authentication.getAuthorities();
}
```

**Do not equate `SecurityContext` with an authenticated user.** `SecurityContextHolder.getContext()` typically returns an empty context even before any authentication has occurred; at that time, `getAuthentication()` may be `null`. In a request passing through the filter chain, an anonymous user can also be represented by an `AnonymousAuthenticationToken`. Therefore, to verify access rights, check the authorization policy or the HTTP result; merely seeing an `Authentication` object is not enough to conclude that the request was granted access.

`SecurityContextHolder` is a facade class that delegates to a `SecurityContextHolderStrategy`. In standard Servlet applications, the default strategy is **`MODE_THREADLOCAL`**, meaning each thread holds a reference to its own context. This explains both why tests on the same thread can see the same identity and why a newly created thread does not automatically inherit the identity of the thread that spawned it.

## 2. Thread Scope: What Is Inherited and What Is Not?

| Scenario | Result under default `MODE_THREADLOCAL` |
| --- | --- |
| Reading `SecurityContextHolder` multiple times on the same thread without modifying/clearing the context | Sees the current context of that thread |
| Creating `new Thread(...)` and reading inside the child thread | Does not automatically carry over `Authentication` from the test thread |
| Submitting a task to an `ExecutorService` | The task runs on a worker thread; it does not automatically carry the caller thread's context |
| Moving to the next test method | Spring Security Test clears the previous test's context via a listener; you must not rely on the identity persisting |
| Sending a real HTTP request to a running server | The server handles it on a different thread/request; the test thread's context does not automatically travel with the request |
| Flowing through a WebFlux/Reactor pipeline | The security context is propagated via **Reactor Context**, and cannot be inferred from thread-local storage alone |

The following example demonstrates thread boundaries. Assume the project includes `spring-security-test`, Spring Test, and a Spring Boot application that `@SpringBootTest` boots:

```java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class SecurityContextThreadScopeTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void contextKhongTuTruyenSangLuongMoi() throws InterruptedException {
        Authentication onTestThread =
                SecurityContextHolder.getContext().getAuthentication();
        assertThat(onTestThread.getName()).isEqualTo("lan");

        AtomicReference<Authentication> onChildThread = new AtomicReference<>();
        Thread child = new Thread(() -> onChildThread.set(
                SecurityContextHolder.getContext().getAuthentication()));

        child.start();
        child.join();

        assertThat(onChildThread.get()).isNull();
    }
}
```

Note: the `null` observation on the new thread applies to the default `MODE_THREADLOCAL` strategy when no other code has set an identity on that new thread. If the entire process has been switched to a different strategy, the outcome may differ.

Spring Security also provides `MODE_INHERITABLETHREADLOCAL` and `MODE_GLOBAL`, but **you should not call `SecurityContextHolder.setStrategyName(...)` in an ordinary test** to work around context propagation issues: it is a static configuration affecting the entire JVM and can easily impact other tests. `MODE_INHERITABLETHREADLOCAL` only inherits at the moment a child thread is created, which does not properly handle context propagation for tasks on a thread pool; `MODE_GLOBAL` shares state more broadly than is safe for parallel tests.

## 3. Who Sets Up and Clears the Context of `@WithMockUser`?

`@WithMockUser` belongs to `spring-security-test`. When running with the Spring TestContext Framework (for example `@SpringBootTest`, `@WebMvcTest`, or `@ExtendWith(SpringExtension.class)`), **`WithSecurityContextTestExecutionListener`** processes this annotation. The listener creates a `SecurityContext` containing a mocked `UsernamePasswordAuthenticationToken`, attaches it to the test execution thread, and clears it after the test.

With JUnit Jupiter, the default sequence can be read as follows:

```text
WithSecurityContextTestExecutionListener.beforeTestMethod
    └── sets Authentication from @WithMockUser
@BeforeEach
@Test
@AfterEach
WithSecurityContextTestExecutionListener.afterTestMethod
    └── clears the test's SecurityContext
```

Therefore, in the default mode, `@BeforeEach` can read the user set up by `@WithMockUser`. You can change this timing using `setupBefore = TestExecutionEvent.TEST_EXECUTION`: the context will then be set **after `@BeforeEach` but before the `@Test` method runs**.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.test.context.support.TestExecutionEvent;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class SecurityContextLifecycleTest {

    @BeforeEach
    void beforeEach() {
        // This example illustrates the default TEST_METHOD:
        // the listener already set the user before @BeforeEach.
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");
    }

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void docDuocNguoiDungTrongTest() {
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getAuthorities())
                .extracting("authority")
                .contains("ROLE_READER");
    }
}
```

**If you choose `TEST_EXECUTION`, do not reuse the assumption in `@BeforeEach` from the example above**: when `@BeforeEach` runs, the user from the annotation has not been created yet. Controlling this timing is useful when `@BeforeEach` needs to prepare data before building a custom `SecurityContext`; in that case, use:

```java
@Test
@WithMockUser(username = "lan",
              setupBefore = TestExecutionEvent.TEST_EXECUTION)
void taoSecurityContextSauBeforeEach() {
    // Here Authentication for "lan" has already been set.
}
```

A few points to keep in mind:

- `@WithMockUser(roles = "READER")` creates the authority `ROLE_READER`; `authorities = "report:read"` keeps the string as-is without automatically prefixing `ROLE_`.
- This is a **mock identity for tests**: the annotation does not invoke the login flow, nor does it validate real passwords, JWTs, or OAuth2 tokens.
- The annotation can be placed at the class level; an annotation on a method overrides the identity for that specific case. Use `@WithAnonymousUser` for an anonymous case even when the class defines a default user.
- The listener manages the lifecycle of contexts created by annotations. Do not rely on test execution order, and do not hold a `SecurityContext` in a static variable to reuse across tests.

## 4. Creating a Context Manually: Always Own the Cleanup

When not using `@WithMockUser`, plain tests can construct an `Authentication` directly. You should create a new `SecurityContext` and set it on the holder, rather than mutating a context object already in use elsewhere.

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

class ManualSecurityContextTest {

    @Test
    void tuDatVaDonSecurityContext() {
        try {
            Authentication authentication =
                    new UsernamePasswordAuthenticationToken(
                            "lan", "N/A",
                            AuthorityUtils.createAuthorityList("ROLE_READER"));

            SecurityContext context = SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);
            SecurityContextHolder.setContext(context);

            assertThat(SecurityContextHolder.getContext()
                    .getAuthentication().getName()).isEqualTo("lan");
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

`finally` guarantees context cleanup even if an assertion throws an exception. If you intentionally swap the context inside a scope that already holds a framework-managed identity, consider **restoring the previous context** instead of clearing the caller layer's context. In a self-contained test that allocates its own context like the example above, `clearContext()` is the easiest approach to control.

The test library also provides `TestSecurityContextHolder` to help manage the context in test integration scenarios; when using this API, remember that `TestSecurityContextHolder.clearContext()` is designed to clear the associated test state as well. Avoid mixing manual setup approaches with `@WithMockUser` in the same test without a clear reason: whichever value is set later overwrites the earlier one on the current thread.

## 5. Asynchronous Execution: Propagating Context Intentionally

Suppose a method protected by `@PreAuthorize` is invoked inside an `ExecutorService`. When the test thread has `@WithMockUser` but the worker thread has no authentication, the method may be denied even though checks on the test thread show the expected user. The solution is to propagate the context at the **task submission boundary**.

Spring Security provides wrappers such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, and `DelegatingSecurityContextExecutorService`. Example with a pool:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutorService;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class SecurityContextAsyncTest {

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void truyenContextVaoExecutor() throws Exception {
        ExecutorService original = Executors.newSingleThreadExecutor();
        try {
            ExecutorService secured =
                    new DelegatingSecurityContextExecutorService(original);

            Future<String> result = secured.submit(() ->
                    SecurityContextHolder.getContext()
                            .getAuthentication().getName());

            // get() propagates errors from the task to the test thread and verifies the result.
            assertThat(result.get(3, TimeUnit.SECONDS)).isEqualTo("lan");
        } finally {
            original.shutdownNow();
        }
    }
}
```

With the constructor that only accepts `ExecutorService` as above, the wrapper captures the current context when wrapping the submitted task; the wrapper sets the context on the worker thread and clears it after the task finishes. If you use the constructor variant that accepts a fixed `SecurityContext`, all tasks use that supplied context; choose the right approach so you do not accidentally share one identity across multiple submissions.

When the application uses `@Async`, you can configure a security-aware executor (such as `DelegatingSecurityContextAsyncTaskExecutor`). In tests, verify **the exact thread-handoff point used by the application in production**. Never call `SecurityContextHolder.setContext(...)` manually inside a pooled task without a `finally` block: thread pools reuse workers, so leftover context can cause subsequent tests to run under the wrong identity. Likewise, do not share a mutable context across concurrent tasks unless state sharing is properly controlled.

## 6. From the Test Thread to a Servlet HTTP Request with `MockMvc`

Two scopes are commonly confused:

1. **Test method context:** `@WithMockUser` and `SecurityContextHolder` on the JUnit runner thread.
2. **Request context:** used by the Spring Security filter chain when `MockMvc` executes a simulated HTTP request.

With `MockMvc`, Spring Security support must be wired into request processing. In a Spring Boot application with `spring-security-test` and `@AutoConfigureMockMvc`, the test configuration typically integrates the security filters automatically; when building `MockMvc` manually via `webAppContextSetup(...)`, you can apply `.apply(springSecurity())` with the appropriate configuration. If you build `standaloneSetup(...)` without registering security filters, a test returning HTTP 200 **does not prove** that HTTP protection is working.

`@WithMockUser` works well for supplying a default identity across integration tests with `MockMvc`. If you want each request to carry a distinct identity, use the `with(user(...))` request post-processor:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportHttpSecurityTest {

    @Autowired MockMvc mvc;

    // Assume GET /api/reports exists, requires ROLE_ADMIN,
    // and the application configures HTTP Basic so anonymous receives 401.

    @Test
    void chuaDangNhapThiBiTuChoi() throws Exception {
        mvc.perform(get("/api/reports"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void daDangNhapNhungSaiVaiTroThiNhan403() throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("lan").roles("READER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void dungVaiTroThiDuocTruyCap() throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("mai").roles("ADMIN")))
                .andExpect(status().isOk());
    }
}
```

The example assumes the following policy in `SecurityFilterChain`:

```java
http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/reports").hasRole("ADMIN")
        .anyRequest().authenticated())
    .httpBasic(Customizer.withDefaults());
```

Do not assume every system returns `401` for anonymous requests: an application with form login enabled may redirect with `302`, while an application with another entry point may return a different status code. In the example, HTTP Basic is explicitly specified so that `401`/`403` results have a concrete meaning. `with(user(...))` and `@WithMockUser` create a mock authentication, so this test suite verifies **HTTP authorization rules** when the filter chain is active, without proving real password verification or token signature validation.

For Servlet requests, `SecurityContextHolderFilter` or `SecurityContextPersistenceFilter` participates in loading the context from `SecurityContextRepository`; the corresponding filter is responsible for clearing per-request state. The two filters differ in **how they persist**: `SecurityContextHolderFilter` only reads, whereas saving changes must be done explicitly; `SecurityContextPersistenceFilter` performs automatic saving according to its lifecycle. Setting a context on a test thread **does not mean** a logged-in state has been persisted for subsequent HTTP requests or that a user session has been created.

Another distinction: `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an HTTP client calling a real running server communicate over a socket to a server thread. `@WithMockUser` only prepares the test thread; it does not automatically attach credentials to an HTTP request sent over the network. For this kind of test, attach authentication credentials to the request (HTTP Basic, a valid bearer token, a valid session/cookie, etc.) and assert the response.

## 7. Reactive: `ReactiveSecurityContextHolder` via Reactor Context

In WebFlux, a pipeline can switch threads when passing through `publishOn`, `subscribeOn`, or asynchronous operations. Spring Security Reactive uses **Reactor Context**, so you cannot rely on `SecurityContextHolder.getContext()` on an arbitrary thread to determine the user for the whole pipeline.

In Reactive code, you can retrieve the context using:

```java
Mono<String> currentUsername = ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
```

This chain must be **subscribed within a pipeline that has a security context**; otherwise, the `Mono` may not emit a username. It is not equivalent to reading a thread-local variable outside the pipeline.

With a `WebTestClient` configured with Spring Security support (such as the bean configured in `@WebFluxTest`), you can mock an identity at the request scope using `mutateWith(mockUser(...))`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@WebFluxTest
class ReactiveRoleTest {

    @Autowired WebTestClient client;

    // Assume GET /api/admin only allows ROLE_ADMIN.
    @Test
    void nguoiDungReaderBiCam() {
        client.mutateWith(mockUser("lan").roles("READER"))
                .get().uri("/api/admin")
                .exchange()
                .expectStatus().isForbidden();
    }
}
```

Be sure to include the corresponding WebFlux Security configuration and handler/router so the example runs in your project; `@WebFluxTest` limits which components are initialized, so you may need `@Import` for your security configuration. `@WithMockUser` is also supported when `WebTestClient` is integrated with Spring Security, but in that case the framework handles propagating the identity into Reactive request processing; you must not assume a thread-local automatically flows through the Reactor pipeline.

## 8. Choosing the Right Tool for the Scope Under Test

| What you want to prove | Suitable setup | Evidence to verify |
| --- | --- | --- |
| A service protected by method security receives the right user on the test thread | `@WithMockUser`, `@WithUserDetails`, or a manually constructed context | Method call result, `AccessDeniedException`, or expected return value |
| HTTP authorization rules on Servlet | `MockMvc` with security filters, `@WithMockUser`, or `.with(user(...))` | `401`/`403`/`200` matching endpoint configuration |
| Authentication on a server running on a real port | HTTP client carrying real credentials or token | Server response and behavior with invalid credentials |
| Identity inside `ExecutorService`/`@Async` | Wrapper/decorator propagating `SecurityContext` at the right boundary | `Future`/task result and exception checks |
| WebFlux authorization | `WebTestClient` + Spring Security, `mockUser()`, `mockJwt()` as needed | HTTP status or emitted value in the reactive pipeline |

Common failure symptoms when debugging tests:

- **The test thread sees `lan` while a worker thread sees `null`:** check `MODE_THREADLOCAL`, where the executor is invoked, and how the context is passed into the task.
- **The test has `@WithMockUser` but `MockMvc` still does not enforce rules:** check how `MockMvc` is constructed, the Spring Security filter registration, and the endpoint policy.
- **The test returns `200` even though no security filter is configured:** the test may only be invoking the controller directly, without testing HTTP protection.
- **An independent test occasionally picks up the wrong identity from another test:** look for `setContext(...)` without `finally`, static variables storing a context, or global strategy changes on the holder.
- **A test against a real server does not see the user from the annotation:** add authentication credentials to the HTTP request sent over the network.
- **WebFlux reads a thread-local and gets the wrong user:** switch to `ReactiveSecurityContextHolder` or APIs that accept the principal inside the reactive chain.

## 9. Self-Check Practice Exercise

On a sample project with a Servlet endpoint `GET /api/reports` requiring `ROLE_ADMIN`, complete three independent tests:

1. Use `@WithMockUser(username = "lan", roles = "READER")` to verify the username and authority on the test thread; create `new Thread(...)` and confirm that authentication is not automatically propagated.
2. Wrap an `ExecutorService` with `DelegatingSecurityContextExecutorService`, submit a `Callable<String>` that reads the username, and use `Future.get()` to verify that the worker receives `lan`.
3. Send three requests with `MockMvc` configured with security filters: anonymous, `READER`, and `ADMIN`. With HTTP Basic, expect `401`, `403`, and `200` respectively. Then try removing filter integration in a separate test configuration and explain why the result no longer proves authorization.

If you do the WebFlux extension, write a similar test with `WebTestClient.mutateWith(mockUser(...))`; observe that identity preservation follows Reactor Context rather than an assumption that a request always executes on a single thread.

**Key takeaway:** on Servlet, `SecurityContextHolder` binds the context to the current thread by default; `spring-security-test` manages the test context via a listener, while security filters manage the request context. Across thread boundaries or real HTTP calls, credentials or context must be propagated through the proper mechanism. On Reactive, you must rely on Reactor Context. Distinguishing these scopes ensures you test authentication and authorization in the right place while preventing state leakage across tests.

### References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Spring Security — Persisting Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — Reactive Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
