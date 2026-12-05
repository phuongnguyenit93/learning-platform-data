# DelegatingSecurityContextExecutor and Protected Executors

## 1. The Problem: Asynchronous Work Needs to Know Who Launched It

A Servlet API receives a request from a logged-in user. The controller offloads work to a thread pool to generate a report or write logs:

```java
@GetMapping("/api/async/whoami")
CompletableFuture<String> whoAmI() {
    return CompletableFuture.supplyAsync(() -> {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
        return authentication.getName();
    }, workerExecutor);
}
```

If `workerExecutor` is just a regular `Executors.newFixedThreadPool(...)`, the `SecurityContextHolder` on the HTTP processing thread **does not automatically** propagate authentication to the pool's thread. The result can be `null`, a `NullPointerException`, or wrong user data if the application manages thread-locals incorrectly.

This is a core topic of the **Asynchronous Execution and Context** chapter in the **SPRING_SECURITY_TESTING** module. The learning objective is to verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks; in this lesson, we focus on preserving `SecurityContext` when offloading work to an `Executor`, while contrasting it with `WebTestClient`, `@WithMockUser`, mocked JWT/OAuth2/OIDC, and WebFlux's Reactor Context.

Spring Security provides `DelegatingSecurityContextExecutor` to wrap another `Executor`. Every `Runnable` is turned by the wrapper into a task responsible for:

1. Setting the appropriate `SecurityContext` in `SecurityContextHolder` before running business code.
2. Executing the `Runnable` on the underlying executor.
3. Restoring/clearing the thread's context in `finally`, even if the task throws an exception.

As a result, work can run in a thread pool while still seeing the right identity, **provided the context is captured at the right time and within the right scope**.

After this lesson, you will be able to:

- Distinguish the `ThreadLocal` and `SecurityContext` mechanism in Servlet flows from WebFlux's Reactor Context.
- Understand the two ways to construct `DelegatingSecurityContextExecutor` and the difference between a **fixed context** and **the caller's context at `execute(...)` time**.
- Configure a protected executor for `CompletableFuture` and `@Async`.
- Test identity propagation, switching between two users on the same thread pool, exception handling, and preventing authentication leakage.
- Use `MockMvc`, `@WithMockUser`, and `asyncDispatch(...)` to verify HTTP outcomes.
- Know when `DelegatingSecurityContextExecutorService` is needed, when to pass business data instead of the entire security context, and why this wrapper does not replace `ReactiveSecurityContextHolder`.

## 2. SecurityContextHolder and the Problem When Switching Threads

Under the default strategy in a Servlet application, `SecurityContextHolder` uses `ThreadLocal`. Spring Security establishes a `SecurityContext` for the request-handling thread, which typically holds an `Authentication` (principal, authorities, authentication state).

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

This snippet works on the HTTP-handling thread. However, when you create a task and submit it to a thread pool, the task runs on **another thread**. By default, that thread does not have the caller's `SecurityContext`.

```mermaid
flowchart TD
    A["HTTP request: Alice"] --> B["Servlet thread: SecurityContext(Alice)"]
    B --> C{"Dispatch Runnable"}
    C --> D["Regular Executor"]
    C --> E["DelegatingSecurityContextExecutor"]
    D --> F["Worker thread: may have no Authentication"]
    E --> G["Get caller's SecurityContext or specified context"]
    G --> H["Set context on worker thread"]
    H --> I["Run Runnable with Authentication"]
    I --> J["Restore context in finally"]
```

**Do not fix this out of habit with `MODE_INHERITABLETHREADLOCAL`.** Thread pools typically reuse threads created before the current request began; thread-local inheritance at thread creation time is not equivalent to propagating context **per task**. Accidental inheritance also risks exposing user data on threads that do not belong to the request.

### 2.1. SecurityContext Differs from Authentication

| Object | Meaning |
|---|---|
| `SecurityContext` | Container holding the current `Authentication` |
| `Authentication` | Authenticated user/principal, credentials, authorities, and details |
| `SecurityContextHolder` | API to access the context for the current thread/strategy |
| `Executor` | Accepts a `Runnable` via `execute(...)`; does not understand security by default |
| `DelegatingSecurityContextExecutor` | `Executor` decorator that applies the appropriate context to tasks |
| `DelegatingSecurityContextRunnable` | `Runnable` wrapper that sets and restores security context |
| `DelegatingSecurityContextExecutorService` | `ExecutorService` decorator for `Future`-returning tasks and corresponding lifecycle |

Do not check only `Authentication.getName()` and ignore permissions. A task might see the name `alice` yet lack a `GrantedAuthority` required by business logic; or worse, see `ROLE_ADMIN` due to a leaked context from another request.

### 2.2. When the Context Is "Captured" Matters More Than the Thread Name

There are three distinct moments:

1. When the `DelegatingSecurityContextExecutor` bean is created.
2. When a thread calls `executor.execute(runnable)` or when `CompletableFuture` dispatches the task.
3. When the thread pool actually runs `runnable.run()`.

The wrapper's two constructors determine where the context comes from. Simply "creating the executor at startup" does not give it a user's context automatically, nor does each task find authentication on the worker thread on its own.

## 3. Two Ways to Create DelegatingSecurityContextExecutor

### 3.1. Without Passing SecurityContext: Using the Caller's Context at Dispatch Time

This is usually the right choice for work initiated by the current request:

```java
Executor rawExecutor = Executors.newFixedThreadPool(4);

Executor securedExecutor =
    new DelegatingSecurityContextExecutor(rawExecutor);
```

With the constructor taking only the delegate, the wrapper reads `SecurityContextHolder` **at the moment `execute(...)` is called** to wrap the work.

```java
// This runs on Alice's request thread.
securedExecutor.execute(() -> {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
    audit("requested-by-" + auth.getName());
});
```

Expected semantics: Alice's work runs with Alice's context; when Bob calls `execute(...)`, Bob's work runs with Bob's context. The wrapper is not a global user pinned at bean creation time.

**Precondition:** the `execute(...)` call must happen within a scope that holds the required security context. If the task is dispatched from another callback that has already lost context, the wrapper captures whatever context that callback holds (possibly empty). The wrapper does not hunt for the original request elsewhere.

### 3.2. Passing SecurityContext Explicitly: The Same Context for All Tasks

The other constructor takes an explicit context:

```java
SecurityContext serviceContext =
    SecurityContextHolder.createEmptyContext();

Authentication serviceAuth =
    new UsernamePasswordAuthenticationToken(
        "internal-service",
        "N/A",
        List.of(
            new SimpleGrantedAuthority("ROLE_SYSTEM")
        )
    );

serviceContext.setAuthentication(serviceAuth);

Executor serviceExecutor =
    new DelegatingSecurityContextExecutor(
        rawExecutor,
        serviceContext
    );
```

All tasks routed through `serviceExecutor` run with the **passed-in context**. This is useful for a controlled system job with an appropriate service identity; **do not** use it as a shared executor for multi-user requests, because every task could end up receiving `ROLE_SYSTEM` or the first initiator's context.

### 3.3. Comparing the Two Constructors

| Construction | Where is context taken from? | Appropriate scenario | Risk to control |
|---|---|---|---|
| `new DelegatingSecurityContextExecutor(delegate)` | Current context at the `execute(...)` call | Tasks initiated by a user request | Caller has already lost context before dispatching |
| `new DelegatingSecurityContextExecutor(delegate, context)` | Context supplied when creating the wrapper | Well-scoped service account tasks | All tasks share privileges, risking privilege escalation |
| `delegate.execute(runnable)` directly | No propagation by Spring Security wrapper | Security-unrelated tasks | Tasks needing a principal get null or an unintended context |

**Note on mutability:** the passed/captured context is a `SecurityContext` object, not necessarily a deep immutable copy of the authentication. Avoid calling `setAuthentication(...)` on the **same context object** after dispatching a task and assuming the task definitely retains the old snapshot. When creating separate contexts per principal, use `SecurityContextHolder.createEmptyContext()` and an authentication object that is not reused to alter permissions across requests.

## 4. How Does a Protected Executor Work?

The mechanism can be understood as equivalent to the following (pseudocode omitting implementation details):

```java
class ConceptualSecurityAwareRunnable implements Runnable {
    private final Runnable delegate;
    private final SecurityContext taskContext;

    @Override
    public void run() {
        SecurityContext previous =
            SecurityContextHolder.getContext();
        try {
            SecurityContextHolder.setContext(taskContext);
            delegate.run();
        } finally {
            // Restore/clear context before
            // returning the thread to the thread pool.
            SecurityContextHolder.setContext(previous);
        }
    }
}
```

This is **pseudocode to explain the mechanism**, not a copy of Spring Security's source code; the framework has specific handling for empty contexts and strategies. When the thread previously had no context, the wrapper may clear the context rather than keeping an empty one.

Two properties must be verified:

- **Correctness:** inside the task, the right `Authentication` and authorities are visible.
- **Cleanup:** after the task, the thread pool does not retain the user's authentication for subsequent work dispatched **without the wrapper**.

Cleanup must happen even when the `Runnable` fails. You cannot rely solely on "the task returned Alice's name" to conclude the wrapper is safe under thread pool reuse.

### 4.1. Should You Write setContext/clearContext Yourself?

Instead of writing manually:

```java
SecurityContextHolder.setContext(captured);
try {
    work.run();
} finally {
    SecurityContextHolder.clearContext();
}
```

prefer Spring Security's decorators. Writing propagation manually makes it easy to forget `finally`, overwrite a context already present on the worker thread, or misuse the configured `SecurityContextHolderStrategy`. If business logic truly requires custom propagation, test both **restoring the previous context** and **clearing the new context**, not just the happy path.

## 5. Configuring the Executor in Spring Boot Servlet

The lesson examples use Java 17+, Spring Boot 3, and Spring Security 6. Classes and imports must match the project's actual Spring Security version.

```kotlin
// build.gradle.kts (illustrative)
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 5.1. Lifecycle-Managed Raw Executor Bean and Protected Bean

```java
@Configuration
@EnableAsync
class WorkerExecutorConfig {

    @Bean(destroyMethod = "shutdown")
    ExecutorService rawWorkerPool() {
        return Executors.newFixedThreadPool(2);
    }

    @Bean("securityAwareExecutor")
    Executor securityAwareExecutor(
            @Qualifier("rawWorkerPool") ExecutorService rawWorkerPool) {
        return new DelegatingSecurityContextExecutor(
            rawWorkerPool
        );
    }
}
```

`@EnableAsync` is only needed for `@Async`; `CompletableFuture.supplyAsync(..., executor)` can use the executor bean right away. `@Bean(destroyMethod = "shutdown")` shuts down the thread pool when the Spring context closes; in production, use an executor configured with appropriate pool size, queue capacity, timeouts, and monitoring.

**Important:** The `securityAwareExecutor` bean is created once at application startup, yet its constructor **does not pass a context**, so it does not pin the startup thread's authentication. Context is captured when a **request/service calls `execute(...)`**.

Key imports:

```java
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;
```

### 5.2. Illustrative Controller Using CompletableFuture

```java
@RestController
class AsyncIdentityController {

    private final Executor securedExecutor;

    AsyncIdentityController(
            @Qualifier("securityAwareExecutor")
            Executor securedExecutor) {
        this.securedExecutor = securedExecutor;
    }

    @GetMapping("/api/async/whoami")
    CompletableFuture<String> whoAmI() {
        return CompletableFuture.supplyAsync(() -> {
            Authentication authentication =
                SecurityContextHolder.getContext()
                    .getAuthentication();

            if (authentication == null) {
                throw new IllegalStateException(
                    "Missing delegated authentication");
            }

            return authentication.getName();
        }, securedExecutor);
    }
}
```

The controller above does not need `Authentication` injected as a parameter. The Spring Security filter has already authenticated the request; the controller dispatches the task while still on the request thread; `DelegatingSecurityContextExecutor` carries the context to the worker.

If the `CompletableFuture` fails, Spring MVC handles the error according to the application's exception handling configuration. Do not mask exceptions by returning a default username or granting system privileges.

### 5.3. HTTP SecurityFilterChain Configuration

```java
@Configuration
@EnableWebSecurity
class AsyncHttpSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/async/**")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

With the Basic entry point, an anonymous caller hitting the endpoint receives **401**. If the application enables form/OAuth2 login, an unauthenticated response may be **302**. In this example, HTTP access only requires authentication; you can add `hasAuthority(...)` if you need to distinguish 403 from 200.

## 6. Testing Async HTTP with MockMvc and asyncDispatch

With Spring MVC, a controller returning `CompletableFuture` is an **asynchronous request** flow. `MockMvc` needs to test two phases:

1. The initial request runs through the security chain and begins asynchronous processing.
2. `asyncDispatch` feeds the completed result back into the MVC pipeline to assert status/body.

```java
@SpringBootTest
@AutoConfigureMockMvc
class AsyncIdentityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void aliceIsAvailableInsideExecutorWorker() throws Exception {
        MvcResult started = mvc.perform(
                get("/api/async/whoami")
                    .with(user("alice").roles("USER"))
            )
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(started))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void bobDoesNotInheritAliceIdentity() throws Exception {
        MvcResult started = mvc.perform(
                get("/api/async/whoami")
                    .with(user("bob").roles("USER"))
            )
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(started))
            .andExpect(status().isOk())
            .andExpect(content().string("bob"));
    }

    @Test
    void anonymousRequestIsRejectedBeforeWorkerTask() throws Exception {
        mvc.perform(get("/api/async/whoami"))
            .andExpect(status().isUnauthorized());
    }
}
```

Use `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Autowired`, `@Test`, `MockMvc`, `MvcResult`; static imports from `MockMvcRequestBuilders.get/asyncDispatch`, `MockMvcResultMatchers.request/status/content`, and `SecurityMockMvcRequestPostProcessors.user`. The test assumes the context loads `AsyncIdentityController`, `WorkerExecutorConfig`, and `AsyncHttpSecurity`.

**What the test proves:** `user("alice")` and `user("bob")` are Spring Security Test post-processors for Servlet. They establish the request's security context; the controller then dispatches work to the protected executor. Returning each respective username in the body proves the full path HTTP → SecurityContext → worker executor → CompletableFuture → MVC async response.

### 6.1. Why Is asyncDispatch Needed?

The following test style is generally insufficient for a controller returning `CompletableFuture`:

```java
mvc.perform(get("/api/async/whoami")
        .with(user("alice")))
    .andExpect(status().isOk());
```

The request may still be in the async phase, so assertions on the final status/body must go through `asyncDispatch(...)`. Tests should not assume `CompletableFuture` always completes synchronously before `MockMvc.perform` returns.

### 6.2. Using @WithMockUser Instead of a Request Post-Processor

A single-identity test case can use:

```java
@Test
@WithMockUser(username = "carol", roles = "USER")
void annotationIdentityIsDelegated() throws Exception {
    MvcResult started = mvc.perform(
            get("/api/async/whoami"))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isOk())
        .andExpect(content().string("carol"));
}
```

`@WithMockUser` is populated into the test `SecurityContext` by `spring-security-test`. When the controller dispatches the task through the executor wrapper, the caller context is propagated to the worker. Carol's password or calling a real login endpoint is not needed.

If a test switches across multiple identities, per-request `with(user(...))` usually expresses intent more clearly than a class-level `@WithMockUser`.

### 6.3. Distinguishing Authentication and Authorization Failures

Change the HTTP rule to:

```java
.requestMatchers("/api/async/whoami")
    .hasAuthority("SCOPE_audit:read")
```

Expected results then become:

| Request | Authentication | Authority | Result |
|---|---|---|---|
| Anonymous | None | None | 401 (with Basic entry point) |
| Alice | Present | `SCOPE_audit:read` | 200, body `alice` |
| Bob | Present | Only `ROLE_USER` | 403 |
| Carol | Present | `SCOPE_audit:read` | 200, body `carol` |

To test propagating security context through the executor, the request must first have sufficient authorization to reach the controller; if Bob's test fails with 403 before reaching the controller, it only proves authorization, not that any async task received context.

## 7. Unit Test: Same Pool, Tasks with Different Identities

HTTP testing is useful, yet to confirm the wrapper does not leak authentication when worker threads are reused, you must test the `Executor` directly.

### 7.1. Context Fixture per User

```java
private static SecurityContext contextFor(String username) {
    SecurityContext context =
        SecurityContextHolder.createEmptyContext();

    Authentication authentication =
        new UsernamePasswordAuthenticationToken(
            username,
            "N/A",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    context.setAuthentication(authentication);
    return context;
}
```

Here each call creates a **new SecurityContext object**, avoiding having Alice and Bob reference the same mutable context and overwrite its authentication.

### 7.2. Testing Dispatch-Time Capture and Cleanup

```java
class DelegatingExecutorTest {

    private final ExecutorService raw =
        Executors.newSingleThreadExecutor();

    private final Executor secured =
        new DelegatingSecurityContextExecutor(raw);

    @AfterEach
    void cleanup() {
        SecurityContextHolder.clearContext();
        raw.shutdownNow();
    }

    @Test
    void propagatesTwoUsersAndDoesNotLeakToRawWorker()
            throws Exception {

        SecurityContextHolder.setContext(contextFor("alice"));
        CompletableFuture<String> alice =
            CompletableFuture.supplyAsync(
                this::currentUserName,
                secured
            );

        assertThat(alice.get(3, TimeUnit.SECONDS))
            .isEqualTo("alice");

        // Submit next task from the same caller thread, new context.
        SecurityContextHolder.setContext(contextFor("bob"));
        CompletableFuture<String> bob =
            CompletableFuture.supplyAsync(
                this::currentUserName,
                secured
            );

        assertThat(bob.get(3, TimeUnit.SECONDS))
            .isEqualTo("bob");

        // Raw task runs afterward on the same single-thread pool, without
        // the wrapper. It must not see Bob.
        Future<Authentication> workerAuthentication =
            raw.submit(() ->
                SecurityContextHolder.getContext()
                    .getAuthentication()
            );

        assertThat(workerAuthentication.get(3, TimeUnit.SECONDS))
            .isNull();
    }

    private String currentUserName() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        return authentication == null
            ? "NO_AUTH"
            : authentication.getName();
    }

    // Place contextFor(...) from section 7.1 in the same class.
}
```

Key imports: `@Test`, `@AfterEach`, `Executor`, `ExecutorService`, `Executors`, `CompletableFuture`, `Future`, `TimeUnit`, `Authentication`, `SecurityContext`, `SecurityContextHolder`, `DelegatingSecurityContextExecutor`, `SimpleGrantedAuthority`, `UsernamePasswordAuthenticationToken`, and `assertThat`.

The test uses a single worker thread to explicitly test **thread pool reuse**:

1. Alice dispatches a task via `secured`; the task sees Alice.
2. Bob dispatches a task via the same `secured`; the task sees Bob.
3. A raw task then runs on the same worker thread and sees no authentication left behind by the previous two tasks.

**Do not conclude that a raw executor is safe for running code that depends on security context.** The raw task here is only used to observe cleanup; business work requiring authentication must go through a wrapper or receive principal info as an explicit argument.

### 7.3. Testing Context Restoration Even When a Task Fails

```java
@Test
void clearsWorkerContextAfterTaskFailure() throws Exception {
    SecurityContextHolder.setContext(contextFor("alice"));

    CompletableFuture<Void> failed =
        CompletableFuture.runAsync(
            () -> {
                assertThat(
                    SecurityContextHolder.getContext()
                        .getAuthentication().getName()
                ).isEqualTo("alice");

                throw new IllegalStateException("planned failure");
            },
            secured
        );

    assertThatThrownBy(
        () -> failed.get(3, TimeUnit.SECONDS)
    ).isInstanceOf(ExecutionException.class);

    Future<Authentication> leftover = raw.submit(
        () -> SecurityContextHolder.getContext()
            .getAuthentication()
    );
    assertThat(leftover.get(3, TimeUnit.SECONDS))
        .isNull();
}
```

Place this test in the same class as section 7.2. `CompletableFuture` wraps the task's exception inside an `ExecutionException` when calling `get()`. The test verifies `finally` cleanup after task failure; if using `join()`, the wrapper exception type differs.

What to avoid: a failing task must never leave `ROLE_ADMIN` in the worker's `SecurityContextHolder` for the next task.

### 7.4. Testing an Intentionally Fixed Context

```java
@Test
void explicitContextIsForSystemTaskOnly()
        throws Exception {
    SecurityContext system = contextFor("service-account");

    Executor fixed = new DelegatingSecurityContextExecutor(
        raw, system
    );

    SecurityContextHolder.setContext(contextFor("alice"));

    String observed = CompletableFuture
        .supplyAsync(this::currentUserName, fixed)
        .get(3, TimeUnit.SECONDS);

    assertThat(observed).isEqualTo("service-account");
}
```

This is the expected behavior **given the constructor choice**, yet it would be a serious security bug if `fixed` were used to execute user work inside an endpoint. Permissions of a system account must therefore be tested and reviewed separately.

## 8. @Async and a Security-Context-Aware Executor

Applications often annotate service methods with `@Async` rather than calling `CompletableFuture.supplyAsync(...)` directly. If `@Async` uses a regular executor, the security context from the request does not automatically propagate to the task. You can use the `securityAwareExecutor` bean from section 5.

```java
@Service
class AsyncAuditService {

    @Async("securityAwareExecutor")
    public CompletableFuture<String> auditWhoRequested() {
        Authentication authentication =
            SecurityContextHolder.getContext()
                .getAuthentication();

        if (authentication == null) {
            return CompletableFuture.failedFuture(
                new IllegalStateException("No authentication"));
        }

        return CompletableFuture.completedFuture(
            "audit-by-" + authentication.getName());
    }
}
```

With `@EnableAsync`, when **another** Spring bean calls `auditWhoRequested()` through the proxy, the interceptor delegates execution to the specified executor. The wrapper captures the caller's security context when the task is submitted, and the worker sees the same identity.

An illustrative test:

```java
@SpringBootTest
class AsyncAuditServiceTest {

    @Autowired
    AsyncAuditService service;

    @Test
    @WithMockUser(username = "alice")
    void propagatesTestIdentity() throws Exception {
        String result = service.auditWhoRequested()
            .get(3, TimeUnit.SECONDS);

        assertThat(result).isEqualTo("audit-by-alice");
    }
}
```

Notes:

- Do not call `new AsyncAuditService()` because that bypasses the Spring proxy.
- Do not expect self-invocation `this.auditWhoRequested()` inside the same class to trigger `@Async` via the normal proxy mechanism.
- Do not configure `@Async` to use a different executor if you want `DelegatingSecurityContextExecutor` applied.
- The `@WithMockUser` test above works because Spring Security Test populates the context on the test thread before calling the service.
- `@Async` and `DelegatingSecurityContextExecutor` handle transferring the **task**; they do not replace method security annotations like `@PreAuthorize`. If the method has `@PreAuthorize` or internal permission checks, test permissions properly at the actual execution layer.

### 8.1. Protected @Async Is Not Automatically Safe for a "System Context"

A service may run multiple kinds of work: user-scoped tasks and system tasks. Do not route everything through one executor pinned to a privileged account's `SecurityContext` merely to avoid empty-authentication errors. Separate boundaries by API, least privilege, and appropriate executor/identity. If a task must run after the request has ended or will be processed by an out-of-process queue, pass an **explicit job identity** and re-authenticate/re-authorize during processing rather than assuming thread-locals last forever.

## 9. Executor and ExecutorService: Choosing the Wrapper by the API Used

`DelegatingSecurityContextExecutor` implements the `Executor` interface, making it suitable for:

```java
securedExecutor.execute(runnable);
CompletableFuture.supplyAsync(supplier, securedExecutor);
```

If the application works directly with `ExecutorService` and `submit(...)`, `invokeAll(...)`, and `Future`, the right choice is `DelegatingSecurityContextExecutorService`:

```java
ExecutorService rawPool =
    Executors.newFixedThreadPool(2);

ExecutorService securePool =
    new DelegatingSecurityContextExecutorService(rawPool);

try {
    Future<String> future = securePool.submit(() ->
        SecurityContextHolder.getContext()
            .getAuthentication()
            .getName()
    );
    String user = future.get();
} finally {
    securePool.shutdown();
}
```

The code above assumes **the thread calling `securePool.submit(...)` already holds authentication**; otherwise, the task may not see the desired user. This example illustrates the API; in a real application, the pool should be managed as a Spring bean with proper lifecycle handling to avoid unbounded thread creation.

Do not cast `(ExecutorService) new DelegatingSecurityContextExecutor(...)` because that wrapper is defined as an `Executor` and does not promise to implement `ExecutorService`. Similarly, if periodic scheduling is required, check the wrapper suitable for `ScheduledExecutorService` and decide when the job's context is established, since a job running hours after a request should not blindly depend on an ended request's authentication.

## 10. Distinguishing from Spring MVC's Built-In Async Support

Spring Security integrates with **Servlet async** processing; for instance, flows returning `Callable` are assisted by Spring MVC/Spring Security via `WebAsyncManagerIntegrationFilter` to propagate security context.

Therefore, you should not claim that **every** `Callable` controller must additionally wrap `DelegatingSecurityContextExecutor`. The focus of this lesson is testing **tasks manually dispatched to custom executors** or `@Async` executors, where you must explicitly design the propagation mechanism.

Comparison table:

| Async execution approach | Who manages context propagation? | What tests should focus on |
|---|---|---|
| Controller returning `Callable` under default MVC/Security integration | Framework's Servlet async mechanism | Verify authentication inside `Callable` via MockMvc |
| `CompletableFuture.supplyAsync(..., rawExecutor)` | No built-in security wrapper | Reproduce context loss; avoid reading unpropagated thread-locals |
| `CompletableFuture.supplyAsync(..., securedExecutor)` | `DelegatingSecurityContextExecutor` | Task sees the right user and cleans up after completion |
| `@Async("securityAwareExecutor")` | Spring async proxy + protected executor | Called via bean/proxy, captures caller context properly |
| `ExecutorService.submit(...)` | `DelegatingSecurityContextExecutorService` if wrapped | Future, exceptions, and cleanup |
| Work sent over message queue / another worker process | Not the same JVM/thread pool | Pass trusted job metadata and evaluate permissions in the worker |

For HTTP tests, use `asyncDispatch(...)` when MVC processing is marked async, regardless of whether propagation comes from the framework or a custom executor. Do not treat an `"asyncStarted"` assertion as proof that security context was preserved: assert the user outcome or check permissions **inside the task itself**.

## 11. Why DelegatingSecurityContextExecutor Is Not a General Solution for WebFlux

In WebFlux, Spring Security stores authentication in **Reactor Context**, accessed through `ReactiveSecurityContextHolder`. Reactor Context is bound to the subscription and does not rely on Servlet-style thread-local `SecurityContextHolder`.

```java
Mono<String> currentUser() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
}
```

When switching schedulers **within the same Reactor pipeline** using `publishOn(...)` or `subscribeOn(...)`, Reactor Context is normally preserved. There is no need to introduce `DelegatingSecurityContextExecutor` into WebFlux just because of a scheduler hop; doing so can confuse developers between `ThreadLocal` and Reactor Context.

```java
Mono<String> userAfterSchedulerHop() {
    return Mono.just("work")
        .publishOn(Schedulers.parallel())
        .flatMap(ignored ->
            ReactiveSecurityContextHolder.getContext())
        .map(context ->
            context.getAuthentication().getName());
}
```

A Reactive-layer test:

```java
@Test
void reactiveSubscriberKeepsIdentity() {
    Authentication alice =
        new UsernamePasswordAuthenticationToken(
            "alice", "N/A",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    Mono<String> publisher = userAfterSchedulerHop()
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                alice
            )
        );

    StepVerifier.create(publisher)
        .expectNext("alice")
        .verifyComplete();
}
```

This snippet assumes `userAfterSchedulerHop()` is defined in the test class or service; `StepVerifier` from `reactor-test`, `Schedulers`, and the corresponding security types are imported. The test verifies **Reactor Context**, not an `Executor` wrapper.

For WebFlux HTTP tests, `WebTestClient.mutateWith(mockUser(...))`, `mockJwt()`, `mockOAuth2Login()`, or `mockOidcLogin()` can establish a principal to test authorization. However, mocks do not verify JWT signatures or OAuth2/OIDC protocols by themselves. If an application calls a blocking library outside Reactor, pass the verified username/subject/permissions explicitly as arguments, or design and test a dedicated context bridge; do not assume Reactor automatically populates `SecurityContextHolder` on worker threads.

## 12. JWT, OAuth2, and OIDC: Right Test Scope When Dispatching Work to an Executor

`DelegatingSecurityContextExecutor` transfers an **existing `SecurityContext`** to the worker. It does not validate new credentials and does not alter the principal type.

| Authentication source on the request | Appropriate test | Does the wrapper verify the protocol itself? |
|---|---|---|
| `@WithMockUser` or `with(user(...))` | MockMvc Servlet unit/integration authorization | No; mock principal created by test |
| `with(jwt())` | Servlet Resource Server with mocked `JwtAuthenticationToken` | Does not verify JWT signature/claims via decoder |
| `with(oauth2Login())` | Mocked OAuth2 login principal | Does not run authorization-code flow |
| `with(oidcLogin())` | Mocked OIDC principal, ID Token/UserInfo test fixture | Does not verify ID Token or call UserInfo |
| Real signed Bearer JWT over HTTP | Servlet/Reactive Resource Server decoder test | Verification happens in filter/decoder **before task dispatch** |
| `WebTestClient.mutateWith(mockJwt())` | Reactive authorization test | Based on Reactor security context, not Servlet thread-local |

If a test uses `with(jwt())` and the task sees `JwtAuthenticationToken`, the proper conclusion is that the wrapper carried the **constructed authentication** to the worker. Do not infer that the token's signature was verified; to test that, add real bearer token tests over HTTP with `JwtDecoder` or `ReactiveJwtDecoder`.

### 12.1. Authorization at Task Execution Time

Having permission when a request starts does not mean deferred work running later should retain unlimited privilege. When work involves sensitive operations, consider:

- Checking permissions at the HTTP/service boundary **before dispatching the task**.
- Passing validated input data along with the required subject instead of keeping a full-privilege principal alive too long.
- If the job is queued and executes much later, re-checking current permissions at processing time according to business requirements.
- Never copying one request's authentication and reusing it for another request.
- Never storing full bearer tokens or sensitive principal data in a job payload just for reuse convenience.

The `SecurityContext` propagated by the wrapper is an **in-process propagation mechanism**, not fresh proof that the user is still authorized at any arbitrary later time.

## 13. Common Errors and Diagnostic Guide

| Symptom | Possible cause | Verification / fix |
|---|---|---|
| Task reads `Authentication == null` | Dispatched via raw executor, or caller had no context at submit time | Check where `execute` is called; use the right wrapper |
| Bob's task sees Alice | Context was pinned for the entire executor, or a shared mutable context was mutated | Use the non-context constructor for request-scoped tasks; separate contexts |
| Subsequent task retains admin privileges | Missing cleanup/restoration or incorrect manual ThreadLocal handling | Test a raw task after the secured task completes |
| Failing task leaves context on the pool | Missing `finally` in a custom wrapper | Use Spring Security's wrapper and test failure paths |
| `@Async` has no effect | Self-invocation or bean not managed by Spring | Call through proxy; enable `@EnableAsync` |
| `@Async` runs but context is empty | `@Async`'s executor is not the secured executor | Specify `@Async("securityAwareExecutor")` |
| Servlet async test only asserts initial response | Forgot `asyncDispatch(...)` | Verify `asyncStarted` then dispatch the result |
| Anonymous test returns 302 instead of 401 | Form/OAuth2 entry point | Assert per actual filter chain, do not assume 401 |
| Authenticated yet returns 403 | Missing authority or method security | Check `GrantedAuthority` and security rules |
| `@WithMockUser` test passes, real token fails | Mock bypasses token verification | Add tests with real bearer credentials |
| WebFlux `publishOn` loses principal | Used `SecurityContextHolder` instead of Reactor API | Read `ReactiveSecurityContextHolder` |
| Background job running after request loses user | Task was dispatched after context was lost or in another process | Pass explicit job identity; re-authenticate when needed |
| Pool does not stop after tests | Executor not shut down | Manage bean lifecycle and shut down test fixtures |

### 13.1. Inspection Order When a Task Does Not See Authentication

Check each boundary in order:

1. **HTTP:** Did the request pass through the Spring Security filter chain and obtain an authentication?
2. **Caller:** Right before `securedExecutor.execute(...)`, does `SecurityContextHolder.getContext()` hold the expected value?
3. **Wrapper:** Does the code use `DelegatingSecurityContextExecutor` / `DelegatingSecurityContextExecutorService`?
4. **Constructor:** Does the wrapper capture context per task dispatch or use a fixed context?
5. **Worker:** Does the task read via `SecurityContextHolder` appropriately in an imperative Servlet flow?
6. **Cleanup:** After the task finishes, does the worker still retain an old context?
7. **Test:** Does the test bypass the security chain or supply the wrong mock principal type?

Do not "fix" this by adding `Thread.sleep(...)`, changing pool size, or forcing all tasks onto the same thread. Those measures do not address the context boundary and often mask bugs under concurrent requests.

## 14. Hands-On Exercise: Verifying Protected Executors

Use the `WorkerExecutorConfig` and `AsyncIdentityController` setup from this lesson. Write at least the following test cases:

1. **Anonymous:** `GET /api/async/whoami` with no authentication → 401 with the HTTP Basic entry point.
2. **Alice:** `with(user("alice"))` → async request starts; `asyncDispatch` returns body `alice`.
3. **Bob:** separate request with `with(user("bob"))` → returns `bob`, with no leakage from Alice.
4. **@WithMockUser:** `@WithMockUser(username="carol")` → async body is `carol`.
5. **Without wrapper:** run a raw task and observe `Authentication == null` on a clean test thread pool.
6. **With wrapper:** run the same task through `DelegatingSecurityContextExecutor` → sees the caller's authentication at dispatch time.
7. **Cleanup:** after Alice's task, dispatch a raw task on the same single-thread pool → no authentication remains.
8. **Exception:** a wrapper-protected task throws an exception; a subsequent raw task still sees no old context.
9. **Fixed system context:** create a wrapper with a service account's `SecurityContext`; verify it **does not** pick up Alice's identity, and explain why it is unsuitable for a request-scoped executor.
10. **ExecutorService:** use `DelegatingSecurityContextExecutorService.submit(...)` and verify the `Future` sees the right identity.
11. **@Async:** call a method annotated with `@Async("securityAwareExecutor")` through the Spring proxy and verify identity.
12. **Reactive comparison:** use `StepVerifier`, `ReactiveSecurityContextHolder.withAuthentication(...)`, and `publishOn(...)` to explain how propagation differs in WebFlux.

### Quick Expectation Table

| Execution context | Principal inside task | Reason |
|---|---|---|
| Raw executor from Alice's request | Not guaranteed to have Alice | ThreadLocal does not travel with tasks automatically |
| Delegating executor, executed by Alice | Alice | Captures caller context at task dispatch time |
| Delegating executor, executed by Bob | Bob | Separate context per task |
| Fixed executor with system context | System account | Constructor takes explicit context |
| Raw task after secured task on same pool | No leftover context | Wrapper cleanup/restoration |
| Reactor `publishOn` within same subscription | Subscriber's principal | Reactor Context follows subscription |

**Completion criteria:** You must demonstrate that `DelegatingSecurityContextExecutor` preserves **the exact security context of the task dispatcher** in Servlet async tasks, rather than generic "thread inheritance". Tests must distinguish the dispatch-time constructor from the fixed-context constructor, confirm **no authentication leakage** across thread pool reuse and task exceptions, and verify HTTP behavior with `MockMvc.asyncDispatch`. You should also explain the difference from **Reactor Context in WebFlux** and the limitations of `@WithMockUser` and JWT/OAuth2/OIDC mocks when testing real authentication.
