# SecurityContext Leaked Across Tests, Threads, or Tasks

## 1. Symptom: Previous Case's User Appears in the Next Case

A Spring Security suite has two independent tests:

- **Case A:** mocks user `alice` with `ROLE_ADMIN` and verifies Alice can access administrative resources.
- **Case B:** sends an unauthenticated request; the admin endpoint must require login.

When run alone, Case B returns `401 Unauthorized`. Yet after Case A, Case B sometimes receives `200 OK`, or a service reads the `alice` principal. In a Reactive system, Bob's publisher might receive data computed under Alice's identity. In a background task executor, the next task's log might carry the previous task's username.

These symptoms matter because **`SecurityContext` is part of the authorization boundary**. A wrong identity does not merely make tests flaky—it can cause cross-user, cross-tenant, or cross-request data leaks if the bug actually exists in the application.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP security using `spring-security-test` on Servlet/MockMvc and Reactive/WebTestClient. We will distinguish three leak patterns—**across tests**, **across execution threads**, and **across tasks/subscriptions**—while separating mocked contexts from real JWT/OAuth2/OIDC and real sessions.

After this lesson, you will be able to:

1. Explain where `SecurityContext` is stored in Servlet, Spring Security Test, and Reactor.
2. Identify which test listener, request/session, thread pool, executor, or reactive pipeline retains `Authentication` beyond its intended scope.
3. Write negative tests that catch residual users independently of test execution order.
4. Use `SecurityContextHolder.clearContext()`, `TestSecurityContextHolder.clearContext()`, and executor wrappers in the right places.
5. Isolate sessions/MockMvc/WebTestClient per test and avoid holding users in shared fixtures.
6. Distinguish SecurityContext leaks from role matcher, CSRF, HTTP entry point, and token cache bugs.
7. Build an evidence-based investigation workflow for bugs that appear only across full suites or in CI.

## 2. Three Context Mechanisms Not to Equate

Spring Security has multiple ways to represent and carry `SecurityContext`. Tests must know the **source of Authentication** and its **lifetime scope**.

| Component | Typical location/lifecycle | Failure when misused |
| --- | --- | --- |
| `SecurityContextHolder` | Usually uses `MODE_THREADLOCAL` strategy for Servlet and synchronous code | Forgetting to clear ThreadLocal on a reused thread |
| `TestSecurityContextHolder` | Supports Spring Security Test and request post-processors | Setting fixtures manually without cleanup; confusing test-body context with request context |
| `HttpSessionSecurityContextRepository` | Stores/loads `SecurityContext` per Servlet session when chosen by app | Two tests sharing the same `MockHttpSession` or cookie/session ID |
| `ReactiveSecurityContextHolder` | Stores `SecurityContext` in **Reactor Context** per subscription | Sharing a cached publisher across identities or spawning detached subscriptions |
| Other `SecurityContextRepository` | Per-request, session, or custom implementation | Assuming a stateless app has sessions, or vice versa |
| `OAuth2AuthorizedClientService`/token cache | OAuth2 Client state keyed by registration/principal | Mixing user A's token/authorized client with user B; **not necessarily** a SecurityContext leak |

In Servlet apps, `SecurityContextHolder.getContext()` is not a "global JVM-wide store" under default settings; it typically accesses the context bound to the **current thread**. The danger arises when pooled threads are reused for other tasks.

In WebFlux, `ReactiveSecurityContextHolder.getContext()` returns a `Mono<SecurityContext>` backed by **Reactor Context**. This is not the same ThreadLocal that Servlet uses. Therefore, calling `SecurityContextHolder.clearContext()` on the test thread will not automatically clear every Reactive subscriber or cache.

### 2.1. Boundary Diagram

```mermaid
flowchart TD
    T["JUnit test A/B"] --> L["Spring TestContext + security listeners"]
    L --> S["TestSecurityContextHolder / SecurityContextHolder"]
    S --> M["MockMvc + Servlet FilterChain"]
    M --> H["Session/Request SecurityContextRepository"]
    S --> E["Executor / Thread pool"]
    E --> R{"Was ThreadLocal cleared?"}
    R -- "No" --> X["Next task may see stale user"]
    R -- "Yes" --> Y["Next task does not inherit unauthorized identity"]
    L --> RC["ReactorContextTestExecutionListener"]
    RC --> W["Per-subscription Reactor Context"]
    W --> Z["Mono/Flux + method security"]
    H --> C["HTTP Controller"]
```

Not every arrow applies in every test type. Pinpoint the exact path taken by the request/task before concluding the context leaked.

## 3. Real Leak or Just Broken Test Setup?

An unexpected HTTP 200 is **not enough** to conclude `SecurityContext` leaked. The endpoint might be `permitAll()`, tests might disable filters, the application context might load a different security chain, or the client might intentionally carry a cookie.

| Symptom | Hypothesis | Differentiating check |
| --- | --- | --- |
| Anonymous test gets 200 | Shared session/user, `permitAll`, or bypassed filters | Inspect security chain, cookies/sessions, test anonymous on a real protected endpoint |
| Test B gets principal Alice | Residual ThreadLocal or reused session A | Probe test thread and separate request/session; find where principal is read |
| B's `@WithMockUser` has no effect | Listener didn't run, another principal overrides, wrong chain | Probe Authentication in test body and HTTP request |
| Reader gets 403 when expecting 200 | Wrong authority, CSRF, or method security | Compare authorities, request method, and CSRF test |
| Background task sees Alice | Executor reuses thread with context or wrapper captures fixed context | Run an independent unauthenticated task on same executor |
| Reactive task sees Alice | Shared publisher/cache or context bound to wrong subscription | Supply Authentication per-subscription; test Alice/Bob/anonymous |
| Fails only in CI or parallel runs | Shared fixture/static bean, data store, or pooled threads | Check test isolation, per-task logging, run solo vs. suite |

Classify before fixing: **where is the context coming from?** From a Spring Test annotation, request post-processor, session cookie, bearer token, custom filter, executor, or cached object?

## 4. Spring Security Test Lifecycle and Listener Responsibilities

`@WithMockUser` creates a mock Authentication via `WithSecurityContextTestExecutionListener` when the test runs inside Spring TestContext. The listener prepares the context before the test according to `setupBefore` and clears it once the test finishes. For Reactive method tests, `ReactorContextTestExecutionListener` bridges Authentication from the test context into Reactor Context.

```java
@SpringBootTest
class SecurityContextLifecycleTest {

    @Test
    @WithMockUser(username = "alice", roles = "ADMIN")
    void aliceHasExpectedContext() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication.getName()).isEqualTo("alice");
        assertThat(authentication.getAuthorities())
            .extracting("authority")
            .contains("ROLE_ADMIN");
    }

    @Test
    void methodWithoutFixtureStartsUnauthenticated() {
        assertThat(SecurityContextHolder.getContext()
            .getAuthentication()).isNull();
    }
}
```

Import JUnit 5, Spring Boot Test, `@WithMockUser`, `Authentication`, `SecurityContextHolder`, and AssertJ. This is a **test-thread probe**: without a user fixture, the second test method must start without Authentication from the previous case. Do not put `@WithMockUser` at the class level if you want the second case to genuinely lack a fixture.

Both tests are **order-independent**: the second must pass even when run right after the first. If it fails, check for replaced listeners, manual `SecurityContextHolder.setContext(...)` calls, custom extensions, or synchronous helpers writing context onto the test thread.

### 4.1. When Tests Declare Custom @TestExecutionListeners

```java
@SpringJUnitConfig(classes = TestSecurityConfig.class)
@TestExecutionListeners(
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    },
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class ReactiveMethodTest {
    // Illustrates how to register listeners explicitly when needed.
}
```

`MERGE_WITH_DEFAULTS` preserves other essential listeners. Replacing everything with `REPLACE_DEFAULTS` and accidentally dropping security listeners stops `@WithMockUser` from working. **Do not register duplicate listeners if Spring Test already registers them**; only declare explicitly when fixing a special test setup.

### 4.2. setupBefore Timing

```java
@Test
@WithMockUser(
    username = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void authenticationIsSetJustBeforeTestBody() {
    // With TEST_EXECUTION, @BeforeEach runs before
    // the fixture Authentication is set for the test body.
}
```

If `@BeforeEach` reads null while the test body reads Alice, that can be **intended configured lifecycle**, not a leak. By default, `@WithMockUser` prepares context before `@BeforeEach`; change `setupBefore` only when explicitly required.

## 5. Sources of Shared State Causing Cross-Test Leaks

Non-isolated test suites frequently contain one or more of these patterns:

```java
// Patterns to avoid when used as mutable global fixtures:
static MockHttpSession sharedSession;
static SecurityContext sharedContext;
static WebTestClient aliceClient;
static String sessionCookieFromPreviousTest;
static Map<String, OAuth2AuthorizedClient> authorizedClients;
```

Even when JUnit creates a fresh test class instance per method, Spring TestContext can still **cache the same ApplicationContext** across many tests. Singleton beans, `InMemoryUserDetailsManager`, in-memory repositories, Redis session stores, `SecurityContextRepository`, or thread pool beans are not recreated after each `@Test`.

### 5.1. Four Principles to Prevent State Mixing

1. **Per-test fixtures:** create sessions, cookie jars, principals, JWTs, request IDs, oauth2 `state`/`nonce`, and token cache keys inside `@Test` or `@BeforeEach`, never reusing from another test.
2. **Immutable data:** sharing immutable security policy configs or RSA public key fixtures can make sense; never share a mutable `SecurityContext` object and swap Authentications inside it.
3. **Clean up where state lives:** clear `ThreadLocal` on the **executing thread**, invalidate sessions in the store, delete authorized clients for that principal, and shut down executors/containers as needed. Cleaning Spring TestContext does not automatically purge out-of-process Redis/databases.
4. **No order dependence:** write "login → call API → logout" within **one** test with a clear lifecycle rather than splitting across three `@Test` methods sharing a cookie.

## 6. Servlet Example to Detect Misused Context

Example MVC app with one endpoint reading the authenticated username and one admin-only endpoint:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {

    @GetMapping("/api/me")
    Map<String, String> current(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/api/admin")
    String adminOnly() {
        return "admin";
    }
}
```

Security policy:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class IsolationSecurityConfig {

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

With this config, anonymous requests to `/api/me` get **401 via the Basic entry point**; authenticated users lacking `ROLE_ADMIN` hitting `/api/admin` get **403**. Both rules use GET to avoid CSRF interference while diagnosing context.

### 6.1. HTTP Tests Without Shared Authentication

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class IdentityIsolationHttpTest {

    @Autowired MockMvc mvc;

    @Test
    void twoUsersStaySeparateWithinRequests() throws Exception {
        mvc.perform(get("/api/me")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"));

        mvc.perform(get("/api/me")
                .with(user("bob").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("bob"));
    }

    @Test
    void anonymousRequestHasNoOldIdentity() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void nonAdminCannotUseResidualAdminIdentity()
            throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("bob").roles("USER")))
            .andExpect(status().isForbidden());
    }
}
```

To execute this test, the app must load `IdentityController` and `IsolationSecurityConfig` in a Spring Boot MVC context using `spring-security-test` and JUnit Jupiter. `@AutoConfigureMockMvc` must keep filters active; `addFilters = false` skips security filters and invalidates HTTP status inferences.

**Limitation:** `with(user(...))` creates a mock Authentication **per request**. It does not verify HTTP Basic passwords, perform real logins, or create session cookies. Still, it is very effective for catching controllers or policies that fail to isolate users properly.

## 7. @WithMockUser and with(user(...)) Have Different Scopes

| Identity method | Typical scope | Risk if misused |
| --- | --- | --- |
| Method-level `@WithMockUser` | Test method via Spring Test listener | Missing listener; bad context setup; wrong principal type |
| Class-level `@WithMockUser` | Every test method in annotation scope | "Anonymous" case actually still carries a mock user |
| `with(user("alice"))` | One specific MockMvc request | Next test lacking post-processor may run as anonymous |
| `with(jwt())` | Mock JWT Authentication for request | Does not verify signature/issuer/expiry; roles/claims mocked |
| `mockUser()`/`mockJwt()` | Mutated WebTestClient for mock Reactive | Mutated client accidentally reused elsewhere |
| Real Bearer header | One HTTP request | Alice's token reused on a client fixture meant for Bob |

An error-prone pattern:

```java
@WithMockUser(username = "alice")
class MisleadingTests {
    @Test
    void expectsAnonymous() {
        // This case is NOT anonymous: the class-level annotation
        // still applies.
    }
}
```

To include an anonymous control inside a class with a default annotation, use `@WithAnonymousUser` on the method to override the fixture properly, or move the mock user down to individual methods. Note that depending on the app, anonymous Authentication may carry `ROLE_ANONYMOUS`; it does **not** universally mean `Authentication == null`.

## 8. Servlet Sessions: Which Policy Persists Context Across Requests?

A bug often mislabeled as a "ThreadLocal leak": test B is sending **test A's session**. That is session reuse, not necessarily an uncleared `SecurityContextHolder`.

If the app uses `HttpSessionSecurityContextRepository` and session-backed security context persistence, `SPRING_SECURITY_CONTEXT` may be stored as a session attribute. When two requests share the same `MockHttpSession`, seeing the same Authentication **may be the designed behavior**.

Example creating explicit per-user test sessions:

```java
import java.util.List;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication
    .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;

final class SessionFixtures {
    private SessionFixtures() {}

    static MockHttpSession forUser(String username) {
        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(
            new UsernamePasswordAuthenticationToken(
                username,
                "unused",
                List.of(new SimpleGrantedAuthority("ROLE_USER"))));

        MockHttpSession session = new MockHttpSession();
        session.setAttribute(
            HttpSessionSecurityContextRepository
                .SPRING_SECURITY_CONTEXT_KEY,
            context);
        return session;
    }
}
```

Test:

```java
@Test
void sessionAAndSessionBHaveDistinctIdentities()
        throws Exception {
    MockHttpSession sessionA = SessionFixtures.forUser("alice");
    MockHttpSession sessionB = SessionFixtures.forUser("bob");

    assertThat(sessionA.getId()).isNotEqualTo(sessionB.getId());

    mvc.perform(get("/api/me").session(sessionA))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));

    mvc.perform(get("/api/me").session(sessionB))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("bob"));
}
```

This tests the **session context repository**, not login/password authentication. Under `SessionCreationPolicy.STATELESS` or a repository that does not read from sessions, those requests will not become authenticated automatically. In stateless architectures, use Bearer/Basic request fixtures instead of forcing sessions onto a stateless system.

### 8.1. Do Not Use a Static MockHttpSession or Cookie Jar

```java
// Anti-pattern:
static MockHttpSession session;

@BeforeAll
static void signInOnceForEntireSuite() {
    // First test's session and identity are implicitly shared.
}
```

When testing multi-request logins, keep **login → call API → logout** inside a single test, using the session/cookie issued by that flow, then destroy state per policy. Other tests perform their own login or use separate fixtures.

## 9. Spring Security 6: Context Load/Save and Cleanup Limits

In modern versions, `SecurityContextHolderFilter` loads/scopes the context for the request and clears it when the request completes, while **saving** `SecurityContext` may require explicit handling depending on configuration and authentication mechanism. Older configs or apps may use `SecurityContextPersistenceFilter` with different persistence behavior.

Therefore, distinguish:

1. **Clearing thread-local:** `SecurityContextHolder.clearContext()` on the processing thread.
2. **Clearing test context:** Spring Security test listeners manage fixtures across the test lifecycle.
3. **Destroying session:** invalidating the session or deleting its record from the session repository; step 1 does not do this automatically.
4. **Deleting persisted tokens:** logout/revocation or separate repository cleanup; unrelated directly to ThreadLocal.

A new request passing through the right filter chain and context repository **must never silently pick up Authentication from another request**. If a stale identity appears, check whether the request reused a session/cookie or a custom filter cached context inside a singleton bean.

Do not call `SecurityContextHolder.clearContext()` at the end of a test and conclude logout works. Real logout must invalidate the session/credentials per policy and then **send a new request** with the old cookie/session to prove access is denied.

## 10. When Setting SecurityContextHolder Manually, Cleanup Is Your Responsibility

In a unit test without Spring Security Test listeners, you can set Authentication manually:

```java
import java.util.List;
import org.springframework.security.authentication
    .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

SecurityContext context =
    SecurityContextHolder.createEmptyContext();
context.setAuthentication(
    new UsernamePasswordAuthenticationToken(
        "alice", "unused",
        List.of(new SimpleGrantedAuthority("ROLE_USER"))));

try {
    SecurityContextHolder.setContext(context);
    // Call synchronous logic needing Authentication.
} finally {
    SecurityContextHolder.clearContext();
}
```

**Always use `finally`** right where you mutate the ThreadLocal. Calling `clearContext()` on the test thread clears only the **current thread**, not other worker threads.

### 10.1. Do Not Reuse One Mutable SecurityContext Across Users

```java
// Anti-pattern: the same context object is shared.
static final SecurityContext SHARED =
    SecurityContextHolder.createEmptyContext();

// Test A:
SHARED.setAuthentication(alice);

// Test B:
SHARED.setAuthentication(bob);
```

`SecurityContext` is a mutable holder of Authentication. Even if attached to two different ThreadLocals, both threads still see mutations on the **same reference**. Create a fresh `SecurityContextHolder.createEmptyContext()` for each request/task whenever changing context.

Do not share `Authentication` objects or principals with mutable fields and alter authorities/tenants across parallel tests.

## 11. Thread Pools: Classic Cause of Cross-Task Leaks

Suppose an executor reuses a worker thread. Task A manually sets `SecurityContextHolder` and forgets to clean up:

```java
// INTENTIONALLY BROKEN example, for analysis only:
executor.execute(() -> {
    SecurityContext ctx =
        SecurityContextHolder.createEmptyContext();
    ctx.setAuthentication(authenticationOfAlice);
    SecurityContextHolder.setContext(ctx);

    auditService.writeAudit();
    // Missing finally { SecurityContextHolder.clearContext(); }
});
```

When Task B is scheduled onto that same worker thread, code in B can read `alice` even though B's caller was never authenticated. This is **ThreadLocal reuse**, not proof that `@WithMockUser` is inherently broken.

### 11.1. Controlled Reproduction Without Sleep

```java
@Test
void diagnosticDemonstratesWhyUnclearedPoolContextIsUnsafe()
        throws Exception {
    ExecutorService pool = Executors.newSingleThreadExecutor();
    try {
        Future<String> first = pool.submit(() -> {
            SecurityContext context =
                SecurityContextHolder.createEmptyContext();
            context.setAuthentication(
                new UsernamePasswordAuthenticationToken(
                    "alice", "unused",
                    AuthorityUtils.createAuthorityList("ROLE_USER")));
            SecurityContextHolder.setContext(context);
            return SecurityContextHolder.getContext()
                .getAuthentication().getName();
            // Intentionally omit clear in this task.
        });
        assertThat(first.get()).isEqualTo("alice");

        Future<String> second = pool.submit(() -> {
            Authentication auth = SecurityContextHolder
                .getContext().getAuthentication();
            return auth == null ? "<none>" : auth.getName();
        });
        // This is leak evidence; NOT desired behavior.
        assertThat(second.get()).isEqualTo("alice");
    } finally {
        // Clean up THE WORKER THREAD itself before ending the test.
        pool.submit(SecurityContextHolder::clearContext).get();
        pool.shutdownNow();
    }
}
```

`newSingleThreadExecutor()` forces both tasks to run sequentially on the same worker thread; `Future.get()` waits deterministically without `Thread.sleep()`. This example **intentionally creates a leak for diagnosis inside a dedicated executor**; never keep broken configuration in production or everyday suites.

Key point: calling `SecurityContextHolder.clearContext()` on the **JUnit thread** does not clean worker threads inside the pool. Clean up inside the task or use a security-aware wrapper with proper lifecycle handling.

## 12. The Safe Way: DelegatingSecurityContextRunnable/Executor

Spring Security provides task wrappers that attach `SecurityContext` at the right moment and clear it when the task completes, such as:

- `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextCallable`.
- `DelegatingSecurityContextExecutor`.
- `DelegatingSecurityContextAsyncTaskExecutor` when integrating `@Async`/Spring `AsyncTaskExecutor`.

Example with `DelegatingSecurityContextExecutor`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.security.concurrent
    .DelegatingSecurityContextExecutor;

@Test
void securityAwareExecutorDoesNotLeakUserToNextTask()
        throws Exception {
    ExecutorService delegate = Executors.newSingleThreadExecutor();
    DelegatingSecurityContextExecutor executor =
        new DelegatingSecurityContextExecutor(delegate);

    try {
        SecurityContext aliceContext =
            SecurityContextHolder.createEmptyContext();
        aliceContext.setAuthentication(
            new UsernamePasswordAuthenticationToken(
                "alice", "unused",
                AuthorityUtils.createAuthorityList("ROLE_USER")));

        SecurityContextHolder.setContext(aliceContext);

        CompletableFuture<String> first = new CompletableFuture<>();
        executor.execute(() -> first.complete(
            SecurityContextHolder.getContext()
                .getAuthentication().getName()));
        assertThat(first.get()).isEqualTo("alice");

        // Caller clears identity before submitting the next task.
        SecurityContextHolder.clearContext();

        CompletableFuture<String> second = new CompletableFuture<>();
        executor.execute(() -> {
            Authentication auth = SecurityContextHolder
                .getContext().getAuthentication();
            second.complete(auth == null ? "<none>" : auth.getName());
        });
        assertThat(second.get()).isEqualTo("<none>");
    } finally {
        SecurityContextHolder.clearContext();
        delegate.shutdownNow();
    }
}
```

`DelegatingSecurityContextExecutor` without a fixed context wraps each task with the caller's context **at submission time** per Spring Security's contract, then executes and cleans up on the worker. Constructing the wrapper with a **fixed context** and reusing it across principals intentionally forces the same identity onto every task—rarely what you want in a multi-user app.

### 12.1. Rules for Wrappers

1. Capture/attach context at the right boundary **after authentication** and before submitting the task.
2. Never share one mutable context and swap Authentications while tasks are running.
3. Let the wrapper clear the worker thread after the task; still clear the caller's context if the caller set it manually.
4. Do not assume every `CompletableFuture.supplyAsync(...)` uses a security-aware executor: without an explicit executor, it runs on the common pool with no propagation.
5. Tests must include an **unauthenticated Task B** as a negative control; Task A "reading Alice properly" alone does not prove there is no leak.

## 13. @Async: Proxy, Executor, and Context Propagation

In Spring, `@Async` runs a method on an executor when invoked through the appropriate proxy. ThreadLocal-based `SecurityContext` does **not automatically** follow the caller onto another thread.

Example configuring a Spring Security–wrapped executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.security.task
    .DelegatingSecurityContextAsyncTaskExecutor;

@Configuration
@EnableAsync
class AsyncSecurityConfig {

    @Bean
    ThreadPoolTaskExecutor basePool() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(2);
        pool.setMaxPoolSize(4);
        pool.setThreadNamePrefix("audit-");
        pool.initialize();
        return pool;
    }

    @Bean("securityAwarePool")
    AsyncTaskExecutor securityAwarePool(
            ThreadPoolTaskExecutor basePool) {
        return new DelegatingSecurityContextAsyncTaskExecutor(
            basePool);
    }
}
```

Service:

```java
@Service
class AsyncAuditService {

    @Async("securityAwarePool")
    public CompletableFuture<String> currentPrincipal() {
        Authentication auth = SecurityContextHolder
            .getContext().getAuthentication();
        return CompletableFuture.completedFuture(
            auth == null ? "<none>" : auth.getName());
    }
}
```

To test, call through the **Spring-managed bean**, not `new AsyncAuditService()` and not from another method inside the same class. Test with both caller Alice and an anonymous caller, checking `Future.get()` for the exact identity and zero residual users.

Note: the base pool and wrapper configuration are illustrative; when integrating into an app with multiple `TaskExecutor`s, name and select executors explicitly. Avoid wrapping the same executor multiple times or unconditionally replacing the global executor.

### 13.1. Context Propagation Does Not Replace Authorization

A worker receiving Alice's Authentication does not automatically earn access to every resource. Services still need `@PreAuthorize` rules or owner/tenant checks; propagation only preserves **who** is calling, not **what they are permitted to do**.

For scheduled tasks (`@Scheduled`) unrelated to HTTP requests, never copy the last request's user into the scheduled job. Define a dedicated least-privilege service identity or design the task independently of user context.

## 14. MODE_INHERITABLETHREADLOCAL and MODE_GLOBAL Are Not Leak Fixes

Spring Security supports `SecurityContextHolder` strategies such as `MODE_THREADLOCAL`, `MODE_INHERITABLETHREADLOCAL`, and `MODE_GLOBAL`. They have distinct scopes:

| Strategy | Meaning | Risk in servers/tests |
| --- | --- | --- |
| `MODE_THREADLOCAL` | Context per current thread (standard) | Must clear when threads are reused |
| `MODE_INHERITABLETHREADLOCAL` | Child threads can inherit parent context at thread creation time | Thread pools create threads once and retain initial context; easily becomes stale identity |
| `MODE_GLOBAL` | Single shared context JVM-wide | Unsuitable for multi-user servers; leaks across requests/tests |

**Never switch to `MODE_GLOBAL` just so `@Async` or another test thread "sees" Authentication.** That turns a context-propagation bug into a system-wide identity-sharing vulnerability.

`MODE_INHERITABLETHREADLOCAL` is unreliable for thread pools because workers are typically created once and reused independently of individual requests. Use executor wrappers or official propagation mechanisms instead.

### 14.1. Do Not Arbitrarily Mutate SecurityContextHolderStrategy in Individual Tests

`SecurityContextHolder.setStrategyName(...)` changes JVM-wide behavior and can affect other tests, especially in parallel runs. If you must test a specific strategy, isolate the process/test fixture appropriately and restore the strategy afterward; avoid changing the global strategy in normal security suites.

## 15. Servlet Async and Error Dispatches: Do Not Mistake Them for Leaks

Servlet defines `REQUEST`, `ASYNC`, and `ERROR` dispatches. An async request can trigger an additional dispatch beyond the initial request; filter/security integration must handle dispatcher types and policies properly.

With MockMvc, a controller returning an async result typically requires:

```java
MvcResult initial = mvc.perform(get("/api/async-report")
        .with(user("alice").roles("READER")))
    .andExpect(request().asyncStarted())
    .andReturn();

mvc.perform(asyncDispatch(initial))
    .andExpect(status().isOk());
```

This is a **pattern**: it requires a real endpoint handling Servlet async and properly applied Spring Security filters. Asserting status alone does not prove context propagation across every executor; add assertions verifying the principal read by the async task and that a second anonymous request is denied.

When custom filters extend `OncePerRequestFilter`, inspect `shouldNotFilterAsyncDispatch()`, `shouldNotFilterErrorDispatch()`, and dispatcher registration. A filter running on an extra dispatch is not automatically a "SecurityContext leak"; correlate request IDs, sessions, and worker threads.

## 16. Reactive: SecurityContext Belongs to the Subscriber, Not the Worker Thread

In WebFlux, a publisher can switch schedulers while preserving Reactor Context when built with compatible operators. You neither need nor want to set `SecurityContextHolder` ThreadLocal to "hold the user" for `Mono`/`Flux`.

Creating isolated Authentications:

```java
import org.springframework.security.authentication
    .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context
    .ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Authentication alice =
    new UsernamePasswordAuthenticationToken(
        "alice", "unused",
        AuthorityUtils.createAuthorityList("ROLE_USER"));

Authentication bob =
    new UsernamePasswordAuthenticationToken(
        "bob", "unused",
        AuthorityUtils.createAuthorityList("ROLE_USER"));

Mono<String> currentName =
    ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName())
        .switchIfEmpty(Mono.just("<none>"));

StepVerifier.create(currentName.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();

StepVerifier.create(currentName.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(bob)))
    .expectNext("bob")
    .verifyComplete();

StepVerifier.create(currentName)
    .expectNext("<none>")
    .verifyComplete();
```

Here **the same logic-describing publisher** is subscribed to three times, each with its own Reactor Context. `contextWrite(...)` supplies context to its corresponding upstream operators; subscribers never inherit the previous subscriber's Authentication.

### 16.1. Switching Schedulers Does Not Clear Reactor Context

```java
Mono<String> switched = ReactiveSecurityContextHolder
    .getContext()
    .map(ctx -> ctx.getAuthentication().getName())
    .publishOn(Schedulers.parallel());

StepVerifier.create(switched.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();
```

`publishOn` managed by Reactor preserves the subscription's context. However, if code calls `subscribe()` manually elsewhere, uses a callback API without context propagation, or caches a signal computed for Alice and reuses it for Bob, leak-like bugs can appear.

### 16.2. Anti-Pattern: Caching Identity-Dependent Data on a Shared Publisher

```java
// Anti-pattern: cachedResult is a singleton shared across all users.
Mono<String> cachedResult =
    reportService.currentUserSensitiveResult().cache();
```

If a publisher produces principal-dependent data, the first subscription can cache the result and serve it to a subsequent subscription for a different user. That is a **cross-user data caching bug**, not Reactor Context leaking on its own.

**Proper fix:** do not cache user-dependent data at application-wide scope, or include user/tenant identity and required authorization attributes in the cache key with proper invalidation. In tests, subscribe as Alice then Bob and assert **user-specific** responses, not just status 200.

## 17. WebTestClient: Mutated Clients and Cookies Must Have Explicit Lifecycles

Spring Security Test for WebFlux can attach `SecurityWebFilterChain` to the client:

```java
WebTestClient baseClient = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

Assuming the app exposes `GET /api/whoami` returning the username from `ReactiveSecurityContextHolder` with an HTTP Basic chain:

```java
@Test
void webTestClientDoesNotReusePreviousPrincipal() {
    baseClient.mutateWith(SecurityMockServerConfigurers
            .mockUser("alice").roles("READER"))
        .get().uri("/api/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    baseClient.mutateWith(SecurityMockServerConfigurers
            .mockUser("bob").roles("READER"))
        .get().uri("/api/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("bob");

    baseClient.get().uri("/api/whoami")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

`mutateWith(mockUser(...))` returns a customized client; it does not write Alice's Authentication back onto **`baseClient`**. Still, if a test stores a mutated `aliceClient` as a singleton/static and reuses it for Bob, subsequent requests will carry Alice's fixture. Always start from an unauthenticated base client or build a fresh client per case.

### 17.1. Cookies/WebSession Differ from mockUser

A WebFlux app using `WebSession` may persist Authentication via a session cookie (named per `WebSessionIdResolver`). When a test sends the same cookie jar/session ID across two requests, that can be **intended session reuse**, not publisher A's Reactor Context leaking into B.

To test session isolation, create separate login/session flows for Alice and Bob without sharing a cookie jar, and test cross-access. For stateless bearer JWT APIs, do not add `WebSession` to tests just to "clear context."

## 18. @WithMockUser in Reactive Method Tests: Add the Reactor Listener When Needed

For services returning `Mono`/`Flux` with `@PreAuthorize`, Spring method security must receive Authentication inside **Reactor Context**. Spring Security Test supplies `ReactorContextTestExecutionListener` to bridge fixtures from `@WithMockUser`.

Service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context
    .ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

class ReactiveReportService {
    @PreAuthorize("hasRole('READER')")
    public Mono<String> currentUser() {
        return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName());
    }
}
```

Configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodConfig {
    @Bean
    ReactiveReportService reportService() {
        return new ReactiveReportService();
    }
}
```

Test:

```java
@SpringJUnitConfig(classes = ReactiveMethodConfig.class)
@TestExecutionListeners(
    listeners = {
        WithSecurityContextTestExecutionListener.class,
        ReactorContextTestExecutionListener.class
    },
    mergeMode = TestExecutionListeners.MergeMode.MERGE_WITH_DEFAULTS)
class ReactiveMethodContextIsolationTest {

    @Autowired ReactiveReportService service;

    @Test
    @WithMockUser(username = "alice", roles = "READER")
    void aliceContextIsVisible() {
        StepVerifier.create(service.currentUser())
            .expectNext("alice")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "bob", roles = "READER")
    void bobDoesNotInheritAlice() {
        StepVerifier.create(service.currentUser())
            .expectNext("bob")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "guest", roles = "GUEST")
    void insufficientRoleIsRejected() {
        StepVerifier.create(service.currentUser())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

The test class must use the Spring-created bean and `@EnableReactiveMethodSecurity`. Calling `new ReactiveReportService()` directly bypasses `@PreAuthorize` proxy interception. `StepVerifier` executes the subscription; asserting `Mono != null` alone does not prove policy execution.

**Do not confuse listener bugs with leaks:** if Bob's test lacks context, inspect listeners/setup first. If Bob sees Alice, check shared publishers/caches/contexts or static fixtures; if Bob sees Bob with wrong permissions, check authorities and method-security policy.

## 19. Async, Cancellation, and Late Context Cleanup

A test finishing does not mean every task it spawned has finished. Common mistakes:

- Creating a `CompletableFuture` without calling `get()/join()` or awaiting completion.
- Calling `subscribe()` on a publisher and letting the JUnit test return immediately.
- Using a shared scheduler/executor without shutting it down or cleaning state.
- Cancellation ending a flow before custom ThreadLocal cleanup callbacks run.
- A listener clearing the test thread's context while a worker task keeps running with its own context.

**Fix:** use a structured test lifecycle: await `Future.get()`/`StepVerifier.verifyComplete()`, set appropriate timeouts, clean up in `finally`, and use task wrappers that clean up even when code throws exceptions.

Never use `Thread.sleep` to guess whether a task finished. Sleep makes tests slow and flaky and proves nothing about cleanup on the right worker thread.

### 19.1. MDC and SecurityContext Are Separate Concerns

Logging MDC is typically a separate ThreadLocal owned by the logging library. A task can have the exact right `SecurityContext` yet still log the previous task's correlation ID if MDC wasn't cleared. Conversely, logs showing Alice's name from MDC do not prove `SecurityContextHolder` holds Alice.

When diagnosing, log **together** a non-sensitive request/task ID, thread name, principal name read from `SecurityContext`, and MDC correlation ID. Never print JWTs, cookies, access tokens, passwords, or private keys.

## 20. CI and Parallel Execution: Context Caching Is Not Test Isolation

Spring TestContext typically caches `ApplicationContext` by configuration to avoid rebooting the app repeatedly. This speeds up runs, yet means singleton beans, in-memory stores, and executors are shared across multiple test classes.

| Resource | Suggested isolation | Pitfall to avoid |
| --- | --- | --- |
| `SecurityContextHolder` | Let listeners manage; if set manually, clear in `finally` on same thread | Static holder, missing cleanup |
| `MockHttpSession` / cookie | Create per-test or within a single multi-step flow | Sharing across Alice/Bob |
| `OAuth2AuthorizedClientService` | Distinct principal/registration keys; clean store | Reusing same principal with implicit token cache |
| JWT fixture | Per-test claims/JTI; test trust root per context when needed | Production tokens or keys mismatched with decoder |
| Executor | Security-aware wrapper; clean tasks; shut down pools per lifecycle | Reusing ThreadLocal identity from prior task |
| Reactive publisher | Per-subscription context; never cache cross-user sensitive data | Singleton `Mono.cache()` depending on user |
| Database/Redis | Separate namespace/schema/container, explicit cleanup | Assuming `@Transactional` rolls back Redis/async work |
| Test application context | Immutable or reset state; `@DirtiesContext` only when genuinely needed | Overusing `@DirtiesContext` as a "wipe everything" hammer |

If JUnit parallel execution is enabled, ensure all shared mutable fixtures are concurrency-safe. You can use `@ResourceLock` to guard a shared resource **inside tests**, yet that is test synchronization—**not a fix** for an application leak. Prefer per-test isolation and avoid global strategies like `MODE_GLOBAL`.

### 20.1. Stability Verification Scenario

A test suite should:

1. Run each method independently.
2. Run the whole test class in varied order.
3. Run the test class alongside other classes sharing the cached context.
4. Run repeatedly and in parallel where infrastructure supports it.
5. Assert the actual principal in responses, not just status `200`.
6. Include anonymous/under-privileged negative controls.
7. Prove Task B does not receive Task A's identity on the same thread pool.

If a test passes only when run after another test, treat that as a **state-dependence bug** and trace its source rather than masking it with `@TestMethodOrder`.

## 21. Step-by-Step Diagnostic Workflow

### Step 1 — Record the Failing Boundary

Did the error occur on the JUnit test thread, MockMvc request, Servlet async worker, `@Async` executor, WebTestClient, or Reactor subscription? Record the request ID, task ID, thread name, and sanitized principal name.

### Step 2 — Identify the Authentication Source

Did it come from `@WithMockUser`, `with(user())`, HTTP Basic/Bearer, session cookie, remember-me filter, custom filter, `ReactiveSecurityContextHolder.withAuthentication(...)`, or a cache/token store? Never assume everything is "the default context."

### Step 3 — Probe Where Context Is Read

For synchronous Servlet:

```java
Authentication auth =
    SecurityContextHolder.getContext().getAuthentication();
String principal = auth == null ? "<none>" : auth.getName();
```

For Reactive:

```java
Mono<String> principal = ReactiveSecurityContextHolder
    .getContext()
    .map(ctx -> ctx.getAuthentication().getName())
    .switchIfEmpty(Mono.just("<none>"));
```

### Step 4 — Check Test Listeners and Filter Chains

For annotations, tests must run under Spring TestContext with `WithSecurityContextTestExecutionListener`. Manual MockMvc setups must apply `springSecurity()`, or use `@AutoConfigureMockMvc` with filters enabled. WebTestClient needs `bindToApplicationContext(...).apply(springSecurity())` when testing mock security.

### Step 5 — Check Sessions, Cookies, and HTTP Clients

If the stale identity only appears when sending `JSESSIONID` or a similar cookie, inspect the session repository and login/logout flow. Do not rush to add `clearContext()` inside controllers—that is rarely the root cause.

### Step 6 — Check Thread Pools and Lifecycles

Find where `setContext` is called, whether `finally clearContext` or an executor wrapper exists, whether a fixed context is used, and whether tasks genuinely finish before the next test starts.

### Step 7 — Check Reactor Subscriptions and Caches

For WebFlux, search for `contextWrite`, manual `subscribe()`, hot/shared publishers, `cache()`, and external callback boundaries. Test Alice/Bob/anonymous with separate subscribers or requests.

### Step 8 — Check Authorization Config Before Concluding

A 403 may be a missing role or CSRF; a 401 may be missing credentials; a 302 may be form login; a 200 may be `permitAll`. Use protected endpoints and assert status/body/principal/authorities against the real policy.

### Step 9 — Write a Negative Regression Test

The fix test must prove the leak no longer occurs under the exact prior scenario—e.g., submitting Alice then an identity-less Task B to the **same single-thread executor**, or sending Bob/anonymous requests after Alice with distinct clients/sessions.

```mermaid
flowchart TD
    A["Wrong principal or unexpected status detected"] --> B{"Where is the fault?"}
    B -- "JUnit test thread" --> C["Spring Test listener and ThreadLocal cleanup"]
    B -- "MockMvc request" --> D["Session/cookie, SecurityFilterChain, request post-processor"]
    B -- "Executor/@Async" --> E["Thread reuse + task wrapper + finally cleanup"]
    B -- "Reactor/WebFlux" --> F["Subscriber context + cache + WebTestClient setup"]
    C --> G["Control tests: Alice, Bob, anonymous"]
    D --> G
    E --> G
    F --> G
    G --> H{"Correct identity and permissions across all runs?"}
    H -- "No" --> I["Inspect remaining residual state sources"]
    H -- "Yes" --> J["Keep regression test and monitor CI"]
```

## 22. Regression Test Matrix and Expected Outcomes

| Case | Fixture / stimulus | What must be proven |
| --- | --- | --- |
| Listener test A | `@WithMockUser("alice")` | Test body sees Alice |
| Listener test B | No user annotation | Does not inherit Authentication from A |
| Servlet request Alice | `with(user("alice"))` | `/api/me` returns Alice |
| Servlet request Bob | `with(user("bob"))` | `/api/me` returns Bob |
| Servlet anonymous | Fresh request without credentials/session | 401 per Basic API policy |
| Admin/reader | Different roles | Authorized 200; under-privileged 403 |
| Session A/B | Two separate `MockHttpSession`s | Identities do not mix |
| Broken ThreadPool | Task A sets context without clearing; B same worker | Reproduces stale context in a diagnostic test with cleanup |
| Proper ThreadPool | `DelegatingSecurityContextExecutor` or `finally` | Task B does not see Alice |
| `@Async` | Callers A/B and security-aware executor | Worker sees right identity per task |
| Reactor subscriber A | `contextWrite(withAuthentication(alice))` | `onNext("alice")` |
| Reactor subscriber B | `contextWrite(withAuthentication(bob))` | `onNext("bob")`, not Alice |
| Reactor anonymous | No security context | Does not receive prior subscriber's identity |
| Reactive method auth | `@WithMockUser` + Reactor listener | Authorized succeeds; under-privileged errors |
| Base WebTestClient | Fresh mutated client per request | Alice/Bob/anonymous isolated |
| Cached reactive result | No cross-user cache, or per-user cache key | Never serves Alice's data to Bob |
| Parallel CI | Per-test fixtures, no static mutable context | Order- and concurrency-independent |

Cases expecting 401/403 apply only when the corresponding security policy/entry point is configured as in this lesson. With form login, anonymous requests may redirect instead of returning 401; with POST, CSRF may return 403 before authorization runs.

## 23. Lab Exercises

### Exercise 1 — Separating Listener Leaks from HTTP Leaks

Create a Spring Test using `@WithMockUser` on one method and an anonymous method. Probe `SecurityContextHolder` in the test thread. Then send MockMvc to `/api/me` and assert the username. If the probe passes while HTTP fails, inspect MockMvc security setup or shared sessions.

### Exercise 2 — Two Servlet Sessions

Create separate Alice/Bob sessions, store `SecurityContext` via `HttpSessionSecurityContextRepository` per the lesson's fixture, and send GET to the username endpoint. Try reusing session A for Bob's request and explain why that is improper session reuse rather than an automatic ThreadLocal leak.

### Exercise 3 — Controlled Thread Pool Leak

Use `newSingleThreadExecutor()` as in section 11: Task A sets Authentication without clearing, Task B reads it. Prove B sees Alice, then clean the worker thread in `finally`. Never use this un-wrapped pattern in real apps.

### Exercise 4 — Fixing Propagation with a Wrapper

Switch the tasks to `DelegatingSecurityContextExecutor`. In the first check, Alice propagates to the worker; in the second, with no Authentication, the worker does not see Alice. Assert via `Future.get()` or `CompletableFuture` without sleep.

### Exercise 5 — @Async and Method Security

Create an `@Async("securityAwarePool")` bean returning the username. Configure the executor with `DelegatingSecurityContextAsyncTaskExecutor`, invoke through the Spring proxy, and test two callers with distinct identities plus an anonymous case.

### Exercise 6 — MODE_INHERITABLETHREADLOCAL Is Not the Answer

Explain why a pooled worker thread created before the caller changed Authentication does not automatically receive the new identity. Do not change the global strategy in regular suites; use a theoretical walkthrough or isolated test.

### Exercise 7 — Per-Subscriber Reactor Context

Create a `Mono<String>` reading `ReactiveSecurityContextHolder`. Subscribe three times: Alice, Bob, and contextless. Assert three distinct results; add `publishOn` and verify the context stays bound to the subscription.

### Exercise 8 — Reactive Method Security Listeners

Create a Reactive service with `@PreAuthorize`, using `@SpringJUnitConfig`, `WithSecurityContextTestExecutionListener`, and `ReactorContextTestExecutionListener`. Write authorized, unauthorized, and `contextWrite(withAuthentication(...))` control tests.

### Exercise 9 — WebTestClient and Sensitive Caches

Test `mockUser("alice")` and `mockUser("bob")` from the same base client. Then inspect a `Mono.cache()` sharing user-dependent output: demonstrate the data-sharing bug, then fix with a fresh publisher or properly user/tenant-scoped cache.

### Exercise 10 — CI Isolation

Run tests individually, as a full suite, and in parallel if supported. Remove shared `MockHttpSession`/static Authentication/executor caches; ensure negative tests stay stable regardless of execution order.

**Completion criteria:** Learners can pinpoint *where `SecurityContext` is stored*, *what created the Authentication*, *which thread/subscription/session owns it*, *how context is cleared or propagated*, and *negative proof after fixing*. One test letting Alice succeed is never enough to prove zero leaks; Bob/anonymous controls and independent tasks are mandatory.

## 24. References

- [Spring Security — SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): Authentication, SecurityContext, thread-local strategy, and context lifecycle.
- [Spring Security — SecurityContext Persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html): `SecurityContextHolderFilter`, repositories, and request lifecycle.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `WithSecurityContextTestExecutionListener`.
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): security test request post-processors and MockMvc integration.
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): `DelegatingSecurityContextRunnable`/`Executor` and worker context cleanup.
- [Spring Security — Testing Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/test/method.html): `ReactorContextTestExecutionListener` and `StepVerifier`.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `ReactiveSecurityContextHolder`, `@EnableReactiveMethodSecurity`.
- [Spring Security — Testing WebFlux Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` + `springSecurity()`.
- [Spring Security — Reactive Authentication Test](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and WebTestClient.
- [Spring Framework — TestContext Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): ApplicationContext caching and test lifecycle.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, `TaskExecutor`, and proxy invocation.
- [Project Reactor — Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): per-subscription Reactor Context, `contextWrite`, and limits.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` for observing publisher signals.
