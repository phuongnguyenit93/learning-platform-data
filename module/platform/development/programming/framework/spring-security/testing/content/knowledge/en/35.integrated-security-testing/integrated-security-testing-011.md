# Verifying Identity Across an Async Task or Reactive Pipeline

In a secured application, authenticating an incoming request **does not automatically guarantee** that asynchronous work spawned by that request sees the right identity. An `@Async` service may execute on a different thread and lose `SecurityContext`; a WebFlux pipeline may mistakenly read ThreadLocal `SecurityContextHolder`; or a publisher may never be subscribed, meaning the test never actually executes the logic under test.

The lesson **"Verifying Identity Across an Async Task or Reactive Pipeline"** belongs to the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module. It brings together `spring-security-test` skills: `MockMvc`/`WebTestClient`, `@WithMockUser`, `SecurityContext` management, mock JWT/OAuth2/OIDC identities for authorization checks, and real HTTP authentication tests where required. The focus here is **preserving the right identity, authorities, and tenant across async boundaries**, not merely asserting a `200` status.

After this lesson, you will be able to write tests proving Alice is never swapped with Bob, anonymous callers never inherit a prior user, unauthorized requests are rejected **before side effects**, and **thread-context** bugs in Servlet can be distinguished from **subscription/Reactor Context** bugs in Reactive.

## 1. Identifying the Boundaries Under Verification

A request can travel through two distinct execution models:

```mermaid
flowchart TD
    A["Alice's HTTP request"] --> B{"Application stack"}
    B -->|"Servlet"| C["SecurityFilterChain: authenticates on request thread"]
    C --> D["Controller calls @Async service"]
    D --> E["Executor / worker thread"]
    E --> F["Worker's SecurityContextHolder"]
    F --> G{"Matches Alice and authorities?"}
    B -->|"Reactive"| H["SecurityWebFilterChain: authenticates request"]
    H --> I["Reactor subscription + Context"]
    I --> J["publishOn / flatMap / scheduler"]
    J --> K["ReactiveSecurityContextHolder"]
    K --> L{"Matches Alice and authorities?"}
    G -->|"Yes"| M["Business operation allowed"]
    L -->|"Yes"| M
    G -->|"Wrong / missing"| N["Test detects lost identity"]
    L -->|"Wrong / missing"| N
```

| Characteristic | Servlet with `@Async` | WebFlux with Reactor |
| --- | --- | --- |
| Where Spring Security typically stores auth | `SecurityContextHolder` with configured strategy, thread-based by default | `ReactiveSecurityContextHolder` in Reactor Context |
| Across thread switches | ThreadLocals do not propagate automatically to arbitrary workers | Reactor Context follows the **subscription** across properly composed operators |
| Recommended propagation mechanism | `DelegatingSecurityContextAsyncTaskExecutor` or passing verified identity data | Stay within the same publisher chain; `contextWrite(withAuthentication(...))` in unit tests |
| Primary risks | Worker lacks auth, retains stale auth, or captures context at the wrong time | Detached `subscribe()`, shared cached identity, reading ThreadLocals |
| HTTP-layer testing | `MockMvc` + `asyncDispatch`; or HTTP client to `RANDOM_PORT` | `WebTestClient` + `mockUser()` or raw HTTP credentials |
| Standalone publisher testing | `CompletableFuture` with a controlled executor | `StepVerifier` with Reactor Context |
| What **must not** be inferred from helpers | `@WithMockUser` does not check real passwords | `mockJwt()` does not check real signatures or token decoders |

**Security principle:** any work executed under a user identity must have a **clear contract**. For long-running jobs, consider using a service identity or passing an immutable snapshot of verified subject/tenant/authorities rather than assuming an HTTP security context lives forever.

## 2. First, Define What Must Be Asserted

An "identity across async" test suite should not stop at `isOk()`. For a sample job/report read API, define:

- **Identity:** returns the exact `username`/`subject` of the authenticated request; never picks up a previous request's username.
- **Permissions:** requires `SCOPE_jobs.read` on the read path; authenticated callers lacking the authority receive `403`.
- **Anonymous:** missing valid authentication is blocked per entry point (with HTTP Basic / Resource Server APIs, typically `401`).
- **Side effects:** rejected requests must never invoke unintended tasks, repositories, or downstream calls.
- **Thread/subscription:** tests genuinely traverse a worker thread or Reactor scheduler as intended rather than silently executing synchronously.
- **Test boundary:** `@WithMockUser`/`mockUser()` simulate authentication only; real passwords/Bearer/OIDC belong to another layer.
- **State:** Alice, Bob, and anonymous requests remain independent of execution order.

A minimal matrix:

| Case | Credential or Principal | Authority | Expected |
| --- | --- | --- | --- |
| S-01 | Alice | `SCOPE_jobs.read` | `200`; response contains Alice |
| S-02 | Bob | `SCOPE_jobs.read` | `200`; response contains Bob |
| S-03 | Alice after Bob's request | `SCOPE_jobs.read` | Still Alice, zero leakage |
| S-04 | Anonymous | None | `401`; worker is not spawned |
| S-05 | Bob | `SCOPE_inventory.read` | `403`; worker is not spawned |
| S-06 | Missing Reactor Context in unit test | None | Publisher carries no identity or fails clearly |
| S-07 | Worker lacking SecurityContext propagation | None | Test must fail or report missing authentication |
| S-08 | Real HTTP Basic/Bearer | Authorities from real credentials | Server authenticates and returns right identity |

Note that `401/403` depend on the configured entry point and exception handling. Form-login applications may redirect to a login page; do not force every system into fixed statuses.

## 3. Dependencies and Separating Examples by Stack

Servlet examples use Java 17+, Spring Boot 3.4+ (or equivalent), Spring Security 6.x, JUnit 5, and Spring Security Test:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Reactive examples use a **separate application/test context**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Snippets omit `package` declarations and most `import` lines. With Spring Boot 3.4+ (Spring Framework 6.2+), mock test beans can use `@MockitoBean`. Older Boot projects can use the compatible `@MockBean`. On Boot 4, some test slice/starter packages change; import per your runtime version's BOM and Javadoc and **never mix two generations**.

Never place `HttpSecurity` (Servlet) and `ServerHttpSecurity` (Reactive) into the same test context expecting both to guard the same controller. They are **two independent mechanisms**, presented side by side for comparison.

## 4. Servlet: Why Can @Async Lose SecurityContext?

By default, the common `SecurityContextHolder` strategy on Servlet is `MODE_THREADLOCAL`. When Alice's HTTP request runs on thread A, Alice's authentication does not automatically appear on worker thread B spawned by `@Async` or `CompletableFuture.supplyAsync(...)`.

An unsafe example:

```java
@Service
class UnsafeBackgroundJob {

    @Async
    public CompletableFuture<String> whoAmI() {
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        return CompletableFuture.completedFuture(
            auth == null ? "MISSING_AUTH" : auth.getName()
        );
    }
}
```

If a test checks only that `CompletableFuture` completed without asserting the username, it can pass even when returning `MISSING_AUTH`. Never "fix" this by flipping `SecurityContextHolder` globally to `MODE_INHERITABLETHREADLOCAL` and assuming thread pools are safe: pooled threads created and reused at arbitrary times can hold stale contexts mismatched with the active request.

### 4.1. Servlet MVC Callable Has a Dedicated Integration Path

Spring Security includes `WebAsyncManagerIntegrationFilter` to propagate `SecurityContext` across Spring MVC-managed `Callable` handling. Thus:

```java
@GetMapping("/api/async-callable")
Callable<String> callable() {
    return () -> SecurityContextHolder
        .getContext()
        .getAuthentication()
        .getName();
}
```

can read the right identity when routed through Spring MVC / Spring Security integration. **Do not generalize** this to arbitrary `@Async`, `CompletableFuture.supplyAsync(...)`, `DeferredResult` completed from an arbitrary thread, or custom executors. Those have distinct context boundaries and require dedicated tests.

In the `@Async` practice below, we **explicitly wrap the executor** instead of relying on MVC automatic propagation.

## 5. Servlet: Configuring an Executor That Propagates Authentication at Submit Time

Use Spring Security's `DelegatingSecurityContextAsyncTaskExecutor`. When constructed **without a fixed SecurityContext**, it wraps each task with the current security context **at the moment the task is submitted**.

```java
@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncIdentityExecutorConfig {

    @Bean("rawIdentityExecutor")
    ThreadPoolTaskExecutor rawIdentityExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("identity-worker-");
        return executor;
    }

    @Bean("securityAwareExecutor")
    AsyncTaskExecutor securityAwareExecutor(
            @Qualifier("rawIdentityExecutor")
            ThreadPoolTaskExecutor rawExecutor) {

        return new DelegatingSecurityContextAsyncTaskExecutor(
            rawExecutor
        );
    }
}
```

**Never do the following on a singleton bean** when per-request context is intended:

```java
// Risky: captures a SecurityContext at bean configuration time,
// then reuses it for every task/request.
SecurityContext fixed =
    SecurityContextHolder.getContext();

return new DelegatingSecurityContextAsyncTaskExecutor(
    rawExecutor, fixed
);
```

The constructor taking a fixed `SecurityContext` is for jobs meant to run under an **explicitly chosen identity**, not for automatically inheriting per-request Alice/Bob contexts. Capturing an empty startup context or one user's context and reusing it assigns the wrong identity to jobs.

The per-task wrapper sets up and restores/clears the context around execution, reducing the risk of a prior task's auth lingering on a pooled thread. Still, write Alice → Bob → Alice and anonymous tests to verify real integration behavior.

### 5.1. @Async Must Traverse a Spring Proxy

Simply annotating a method with `@Async` does not guarantee async execution:

- `@EnableAsync` must be active in the relevant context.
- The service must be a Spring-managed bean.
- Invoke the method through the bean proxy, not `new Service()`.
- **Self-invocation** like `this.asyncMethod()` inside the same bean can bypass the proxy.
- The method must target the intended executor (e.g., `@Async("securityAwareExecutor")`).
- When observing results or errors, return `CompletableFuture<T>` rather than `void`.

To prove a worker thread actually ran, the tests below inspect the task's thread name; in production, exposing internal thread names in APIs is not necessary.

## 6. Servlet: Sample Service and Controller Preserving Identity

Create a response model solely for this practice:

```java
record AsyncIdentityView(
    String username,
    String workerThread,
    List<String> authorities
) {}

@Service
class AsyncIdentityService {

    @Async("securityAwareExecutor")
    public CompletableFuture<AsyncIdentityView> inspectIdentity() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null ||
                !authentication.isAuthenticated()) {
            throw new IllegalStateException(
                "Authentication was not propagated to worker"
            );
        }

        List<String> authorities =
            authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList();

        return CompletableFuture.completedFuture(
            new AsyncIdentityView(
                authentication.getName(),
                Thread.currentThread().getName(),
                authorities
            )
        );
    }
}

@RestController
class AsyncIdentityController {

    private final AsyncIdentityService service;

    AsyncIdentityController(AsyncIdentityService service) {
        this.service = service;
    }

    @GetMapping("/api/jobs/identity")
    CompletableFuture<AsyncIdentityView> identity() {
        return service.inspectIdentity();
    }
}
```

Here Spring MVC receives `CompletableFuture<AsyncIdentityView>`, starts async request processing, and dispatches the response once the worker completes. If authentication fails to propagate to the worker, the service throws explicitly so tests never pass with a dummy username like `anonymousUser` or `MISSING_AUTH`.

**Scope note:** having an authenticated context does not replace business authorization checks. HTTP-chain authorization must still enforce access **before the controller calls the service**.

HTTP security configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class AsyncIdentityHttpSecurity {

    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    HttpMethod.GET, "/api/jobs/identity"
                ).hasAuthority("SCOPE_jobs.read")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

`httpBasic()` clarifies the entry point: for this endpoint, anonymous typically receives `401`, while authenticated callers lacking `SCOPE_jobs.read` receive `403`. The tests in the next section attach mock users in `MockMvc` to isolate **context propagation and policy** without testing passwords.

## 7. MockMvc: Using asyncDispatch to Verify Worker Identity

With `@SpringBootTest` and `@AutoConfigureMockMvc`, requests traverse the application's `SecurityFilterChain`, controller, and real service. The example assumes the classes from sections 5–6 are component-scanned into the test context.

```java
@SpringBootTest
@AutoConfigureMockMvc
class AsyncIdentityMvcIT {

    @Autowired
    MockMvc mvc;

    private ResultActions getAs(String username) throws Exception {
        MvcResult initial = mvc.perform(
                get("/api/jobs/identity")
                    .with(user(username).authorities(
                        new SimpleGrantedAuthority("SCOPE_jobs.read")
                    ))
            )
            .andExpect(request().asyncStarted())
            .andReturn();

        return mvc.perform(asyncDispatch(initial));
    }

    @Test
    void aliceIdentitySurvivesAsyncExecutor() throws Exception {
        getAs("alice")
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"))
            .andExpect(jsonPath("$.authorities[0]")
                .value("SCOPE_jobs.read"))
            .andExpect(jsonPath("$.workerThread")
                .value(startsWith("identity-worker-")));
    }

    @Test
    void aliceAndBobDoNotLeakAcrossRequests() throws Exception {
        getAs("alice")
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"));

        getAs("bob")
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("bob"));

        getAs("alice")
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"));
    }

    @Test
    void anonymousCannotStartAsyncWork() throws Exception {
        mvc.perform(get("/api/jobs/identity"))
            .andExpect(status().isUnauthorized())
            .andExpect(request().asyncNotStarted());
    }

    @Test
    void authenticatedWithoutAuthorityGets403() throws Exception {
        mvc.perform(get("/api/jobs/identity")
                .with(user("bob").authorities(
                    new SimpleGrantedAuthority("SCOPE_inventory.read")
                ))
            )
            .andExpect(status().isForbidden())
            .andExpect(request().asyncNotStarted());
    }
}
```

Static imports in this example include `get`/`asyncDispatch` (MockMvc request builders), `user` (`SecurityMockMvcRequestPostProcessors`), `request`/`status`/`jsonPath` (MockMvc matchers), and `startsWith` (Hamcrest).

### 7.1. What Is Proven?

- `asyncStarted()`: the request entered Spring MVC async processing rather than executing synchronously and returning immediately.
- `asyncDispatch(initial)`: the test performs the async dispatch to inspect the final response instead of stopping before async completion.
- `workerThread` starting with `identity-worker-`: execution ran on the dedicated executor, reducing the risk of a test passing falsely when `@Async` silently runs synchronously.
- `username` and `authorities`: the worker saw each request's exact authentication.
- `401/403` cases with `asyncNotStarted()`: requests were blocked before the controller spawned async work.

This proves **HTTP authorization with mock users**. `user("alice")` neither checks passwords nor constructs a real HTTP Basic header. To prove server-side authentication, add integration tests sending real Basic/Bearer credentials as in section 14.

### 7.2. Why Is `isOk()` Alone Insufficient?

If the filter chain accidentally became `permitAll()`, or the worker always returned a hardcoded Alice identity, a test checking only `200` would still pass. The suite above checks the **exact principal**, **exact authority**, **real worker thread**, and **both deny branches**. For sensitive services with side effects, also confirm denied requests perform no DB writes or event emissions.

### 7.3. Sequential Cases Do Not Prove All Concurrency Conditions

The Alice → Bob → Alice sequence catches many bugs where context is stored in static fields or leaked across pooled threads. Yet it remains **sequential**. When real apps handle concurrent traffic, add tests using a **controlled barrier/latch or CompletableFuture** so two workers overlap and interleave results. Never rely on `Thread.sleep` to force a race condition.

## 8. Distinguishing Three Async Patterns in Servlet

| Pattern | Who Executes the Task? | Auto-Propagates SecurityContext? | How to Test |
| --- | --- | --- | --- |
| Spring MVC `Callable<T>` | MVC async infrastructure | Spring Security provides `WebAsyncManagerIntegrationFilter` for Callables | `MockMvc` + `asyncDispatch` |
| Spring `@Async` | `@Async` executor | Not guaranteed with plain executors; configure `DelegatingSecurityContextAsyncTaskExecutor` | MockMvc async endpoint + assert worker identity |
| `CompletableFuture.supplyAsync(...)` | Chosen executor or common pool | Does not auto-propagate Servlet ThreadLocal | Wrap/pass context explicitly or pass identity snapshot; assert outcome |
| `DeferredResult` set from arbitrary thread | App-managed task | Worker has no context by default | Test custom task boundary and async dispatch |
| Spring `@Scheduled` | Scheduler/background worker | No originating HTTP request to inherit | Use explicit service identity or validated job metadata |
| Out-of-process queue/consumer | Worker/consumer | ThreadLocal cannot cross process boundaries | Pass identity envelope; enforce permissions at consumer |

**Never use `MODE_INHERITABLETHREADLOCAL` as a blanket fix for thread pools.** It is tied to thread creation time, whereas pools reuse long-lived threads across many requests. Scoped executor wrappers or immutable identity data are far easier to reason about.

### 8.1. When Should Identity Be Passed as Data?

For jobs queued and executed minutes later, the token or authority present at enqueue time may have expired or been revoked. Capturing an entire `Authentication` and replaying it indefinitely can violate security requirements.

A cleaner design:

```java
record JobRequestContext(
    String subjectId,
    String tenantId,
    String initiatedBy,
    String jobId
) {}

record GenerateReportCommand(
    JobRequestContext requester,
    String reportId
) {}
```

Construct this context strictly from the verified boundary identity—never copy caller-supplied `subjectId`/`tenantId` from the request payload. Consumers should re-check **permissions at execution time** when required by policy, or document approved delegated authorization/service identities. Never place raw access tokens, refresh tokens, or session cookies onto message queues without a dedicated security design.

## 9. Reactive: Reactor Context Bound to Each Subscription

In WebFlux, Spring Security uses `ReactiveSecurityContextHolder` backed by the **Reactor Context**. When a publisher is subscribed, the security context travels with that subscription across properly composed Reactor operators rather than relying on a single thread.

Example reading identity after switching schedulers:

```java
record ReactiveIdentityView(
    String username,
    String workerThread,
    List<String> authorities
) {}

@Service
class ReactiveIdentityService {

    Mono<ReactiveIdentityView> inspectIdentity() {
        return Mono.just("work")
            .publishOn(Schedulers.boundedElastic())
            .flatMap(ignored ->
                ReactiveSecurityContextHolder.getContext()
            )
            .map(SecurityContext::getAuthentication)
            .map(authentication -> new ReactiveIdentityView(
                authentication.getName(),
                Thread.currentThread().getName(),
                authentication.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .sorted()
                    .toList()
            ));
    }
}
```

`publishOn` moves downstream execution onto another Reactor scheduler; `ReactiveSecurityContextHolder.getContext()` reads authentication **across the scheduler boundary**. When the pipeline is properly composed and the subscription carries authentication, the username remains the request's user.

Here `boundedElastic()` merely illustrates a worker switch. Do not move every WebFlux step onto `boundedElastic` by default; switch schedulers only for sound technical reasons (such as isolating blocking I/O), and keep I/O fully non-blocking whenever possible.

### 9.1. Controller and SecurityWebFilterChain

```java
@RestController
class ReactiveIdentityController {

    private final ReactiveIdentityService service;

    ReactiveIdentityController(ReactiveIdentityService service) {
        this.service = service;
    }

    @GetMapping("/api/reactive/identity")
    Mono<ReactiveIdentityView> identity() {
        return service.inspectIdentity();
    }
}

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveIdentitySecurity {

    @Bean
    SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(
                    HttpMethod.GET, "/api/reactive/identity"
                ).hasAuthority("SCOPE_jobs.read")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

This is a WebFlux application independent of Servlet's `AsyncIdentityController`. Never call `SecurityContextHolder.getContext()` inside `ReactiveIdentityService` in place of `ReactiveSecurityContextHolder`.

### 9.2. Why Must Mono Be Subscribed?

Constructing `Mono<ReactiveIdentityView> result = service.inspectIdentity()` **does not prove** the service read the identity or switched schedulers. Reactive operators describe work that executes only upon subscription. Over WebFlux HTTP, the framework subscribes when serving the request; in unit tests, use `StepVerifier.verify...()`.

Never stop at `assertThat(result).isNotNull()`. Notably, a publisher can complete empty when Reactor Context is absent; `StepVerifier.create(result).verifyComplete()` would still pass without verifying a username.

## 10. WebTestClient: Alice/Bob/Anonymous on the Same Base Client

`@WebFluxTest` loads controllers and web infrastructure as a slice. Include the real security config and service via `@Import` so tests do not accidentally verify default security behavior.

```java
@WebFluxTest(controllers = ReactiveIdentityController.class)
@Import({
    ReactiveIdentitySecurity.class,
    ReactiveIdentityService.class
})
class ReactiveIdentityWebTestClientTest {

    @Autowired
    WebTestClient baseClient;

    private WebTestClient asReader(String username) {
        return baseClient.mutateWith(
            mockUser(username).authorities(
                new SimpleGrantedAuthority("SCOPE_jobs.read")
            )
        );
    }

    @Test
    void identitySurvivesSchedulerSwitch() {
        asReader("alice")
            .get()
            .uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice")
            .jsonPath("$.authorities[0]")
                .isEqualTo("SCOPE_jobs.read");
    }

    @Test
    void aliceBobAliceRemainIndependent() {
        WebTestClient alice = asReader("alice");
        WebTestClient bob = asReader("bob");

        alice.get().uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice");

        bob.get().uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("bob");

        alice.get().uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice");

        baseClient.get().uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedWithoutScopeGets403() {
        baseClient.mutateWith(
                mockUser("bob").authorities(
                    new SimpleGrantedAuthority("SCOPE_inventory.read")
                )
            )
            .get()
            .uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

`mockUser()` lives in `spring-security-test`'s `SecurityMockServerConfigurers`. `mutateWith(...)` returns a client variant scoped to that user; never overwrite `baseClient` with Alice's client and reuse it for Bob.

**Key verifications:**

- Authorized user receives `200` with the **actual username in the body**.
- Authenticated user with wrong scope receives `403`.
- Base client without mock authentication receives `401`.
- After Bob, Alice remains Alice; no identity leaks across request ordering.
- `ReactiveIdentityService` reads context **after `publishOn`**, proving context follows the subscription rather than the initial thread.

In properly auto-configured Boot WebFlux tests, `@Autowired WebTestClient` is typically already wired to the context. When building manually, use:

```java
WebTestClient manuallyBound = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

Never use `bindToController(controller)` and assume the production chain ran. With `bindToServer()`, the in-process `mockUser()` helper **is not an HTTP credential** sent to the server.

## 11. StepVerifier: Proving Independent Contexts for Two Subscriptions

The HTTP tests in section 10 verify the WebFlux chain. To isolate Reactor Context mechanics from HTTP, use `StepVerifier` with two distinct mock authentications.

```java
@Test
void twoSubscriptionsReadDifferentIdentities() {
    ReactiveIdentityService service = new ReactiveIdentityService();

    Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
            "alice",
            "unused",
            List.of(new SimpleGrantedAuthority("SCOPE_jobs.read"))
        );

    Authentication bob =
        UsernamePasswordAuthenticationToken.authenticated(
            "bob",
            "unused",
            List.of(new SimpleGrantedAuthority("SCOPE_jobs.read"))
        );

    Mono<ReactiveIdentityView> source =
        service.inspectIdentity();

    Mono<ReactiveIdentityView> forAlice = source.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)
    );

    Mono<ReactiveIdentityView> forBob = source.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(bob)
    );

    StepVerifier.create(Mono.zip(forAlice, forBob))
        .assertNext(pair -> {
            assertThat(pair.getT1().username()).isEqualTo("alice");
            assertThat(pair.getT2().username()).isEqualTo("bob");
        })
        .verifyComplete();
}
```

`StepVerifier.create(...)` only builds the verifier; `verifyComplete()` actually subscribes and awaits completion. `Mono.zip(...)` subscribes to both branches, each carrying its own context via `contextWrite(withAuthentication(...))`.

This is a **Reactor unit test** that runs no HTTP security filters, password decoders, or JWT signature validation. It proves scheduler hops preserve identity **once authentication is provided**.

### 11.1. Negative Case: Publisher Missing Context

```java
@Test
void missingContextMustNotBeMistakenForAlice() {
    ReactiveIdentityService service = new ReactiveIdentityService();

    StepVerifier.create(service.inspectIdentity())
        .verifyComplete(); // No onNext because SecurityContext is absent.
}
```

This illustrates the symptom at the service layer; at the HTTP layer, protected endpoints must reject anonymous callers **before invoking the service**. If business logic requires an identity, emit an explicit domain/security error when context is missing rather than silently returning `Mono.empty()`. Never allow a request to return `200` with an empty body and mistake it for preserved identity.

### 11.2. @WithMockUser and Reactive Method Security

When policies live in `@PreAuthorize` instead of the HTTP chain, test through a **Spring-proxied bean**:

```java
@Service
class ReactiveJobsCommandService {

    @PreAuthorize("hasAuthority('SCOPE_jobs.execute')")
    public Mono<String> submitJob() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(auth -> "submitted-by-" + auth.getName());
    }
}

@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodConfig {

    @Bean
    ReactiveJobsCommandService jobsCommandService() {
        return new ReactiveJobsCommandService();
    }
}
```

Test:

```java
@SpringJUnitConfig(ReactiveMethodConfig.class)
class ReactiveJobsMethodSecurityTest {

    @Autowired ReactiveJobsCommandService service;

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "SCOPE_jobs.execute"
    )
    void aliceMayExecute() {
        StepVerifier.create(service.submitJob())
            .expectNext("submitted-by-alice")
            .verifyComplete();
    }

    @Test
    @WithMockUser(
        username = "bob",
        authorities = "SCOPE_jobs.read"
    )
    void bobCannotExecute() {
        StepVerifier.create(service.submitJob())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

`@WithMockUser` requires Spring Security Test listeners, including context propagation to Reactor for reactive tests. If a project overrides default `@TestExecutionListeners`, verify `ReactorContextTestExecutionListener` and merge listeners properly.

**Do not mock `ReactiveJobsCommandService` in this test.** If the service is replaced by Mockito or instantiated with `new` outside the Spring context, `@PreAuthorize` may not run; a passing test then proves nothing about method security.

## 12. Two Anti-Patterns That Leak Identity in Pipelines

### 12.1. Manual `subscribe()` Detaches Work from the Request

```java
// Anti-pattern: spawns a separate subscription inside doOnNext.
Mono<Void> process() {
    return Mono.just("start")
        .doOnNext(value ->
            identityService.inspectIdentity()
                .subscribe(view -> sendAudit(view))
        )
        .then();
}
```

`subscribe()` creates an independent subscription that does not share lifecycle, cancellation, errors, or full context with the originating request. Whether context propagates depends on how the new publisher was built and active propagation hooks; **never rely on that** for audit identities.

Proper composition:

```java
Mono<Void> process() {
    return identityService.inspectIdentity()
        .flatMap(view -> sendAuditReactive(view))
        .then();
}
```

Assume `sendAuditReactive(view)` returns an appropriate publisher. Composing inside one chain keeps context and errors tied to the same subscription, making it easier to test and verify denied requests perform no unintended work.

### 12.2. Caching the First Subscription's Identity in a Singleton

```java
@Service
class UnsafeCachedIdentityService {

    private final Mono<String> cachedIdentity =
        ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .cache();

    Mono<String> username() {
        return cachedIdentity;
    }
}
```

If Alice subscribes first, `cache()` stores `"alice"` and replays it to Bob. This is a bug from **caching a per-request value without keying by user**, not a thread-mixing bug in Reactor Context.

Replace with a publisher reading context **per subscription**:

```java
Mono<String> username() {
    return ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());
}
```

If business data truly needs caching, cache keys must include tenant/subject and any permission-affecting attributes, paired with invalidation upon revocation. The Alice → Bob → Alice test reliably catches this class of caching bug.

## 13. With JWT/OAuth2/OIDC, Verification Boundaries Stay the Same

`spring-security-test` helpers build **mock authentication**:

| Helper | Where Used | What Is Proven | What Is Not Proven |
| --- | --- | --- | --- |
| `@WithMockUser` | Spring TestContext | Post-auth logic with mock user | Real passwords/sessions/tokens |
| `user(...)` in `MockMvc` | In-process Servlet | Authorization and request context | Real HTTP Basic |
| `mockUser(...)` | In-process WebTestClient | Reactor Context and policy | Login transport |
| `jwt()` | MockMvc Resource Server | `JwtAuthenticationToken` data / authorization | JWT signature/expiry validation |
| `mockJwt()` | WebTestClient Resource Server | Mock Reactive JWT principal and scope | `ReactiveJwtDecoder` verifying token |
| `opaqueToken()/mockOpaqueToken()` | Servlet/Reactive | Mock opaque principal | HTTP introspection |
| `oauth2Login()/mockOAuth2Login()` | Servlet/Reactive | Pre-populated OAuth2 principal | Redirect, state, code exchange |
| `oidcLogin()/mockOidcLogin()` | Servlet/Reactive | Pre-populated OIDC principal | ID token signature, nonce, and callback |

If you write:

```java
client.mutateWith(
        mockJwt().jwt(jwt -> jwt.claim("sub", "alice"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_jobs.read")
            )
    )
    .get()
    .uri("/api/reactive/identity")
    .exchange()
    .expectStatus().isOk();
```

this applies only when the endpoint is wired in a **JWT Resource Server test** and `mockJwt()` supplies the authority to the security chain. It is not a drop-in substitute for the `httpBasic()` chain in section 9 across arbitrary configs, and **does not verify compact JWS signatures**.

To prove a real JWT was verified and its identity survived an async boundary:

1. Start an HTTP server with a real Resource Server and decoder.
2. Send `Authorization: Bearer <signed-test-jwt>` from an HTTP client.
3. Use a trusted test key pair and matching issuer/audience/expiry validators.
4. Verify the right identity emerges after the worker/scheduler; invalid tokens return `401`.
5. Verify valid tokens lacking `SCOPE_jobs.read` return `403`.
6. For outbound APIs, verify downstream authorization per policy rather than only checking header presence.

For OAuth2/OIDC login, test real cookies/sessions, `state`/`nonce`, and token exchanges when testing the protocol. A passing `mockOidcLogin()` only shows code handles a mock principal cleanly.

## 14. Testing a Live HTTP Server: Never Send @WithMockUser Over the Wire

`@SpringBootTest(webEnvironment = RANDOM_PORT)` starts a real embedded HTTP server. On Servlet with `TestRestTemplate` and a **test-only** `InMemoryUserDetailsManager`, send Basic credentials as follows:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(AsyncIdentityBasicUsers.class)
class AsyncIdentityRealHttpIT {

    @Autowired TestRestTemplate rest;

    @Test
    void authenticatedHttpRequestKeepsIdentityInWorker() {
        ResponseEntity<AsyncIdentityView> response =
            rest.withBasicAuth("alice", "alice-test-secret")
                .getForEntity(
                    "/api/jobs/identity",
                    AsyncIdentityView.class
                );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody().username())
            .isEqualTo("alice");
    }
}
```

Test-only users:

```java
@TestConfiguration(proxyBeanMethods = false)
class AsyncIdentityBasicUsers {

    @Bean
    PasswordEncoder testPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUserDetails(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
            .password(encoder.encode("alice-test-secret"))
            .authorities("SCOPE_jobs.read")
            .build();

        UserDetails bob = User.withUsername("bob")
            .password(encoder.encode("bob-test-secret"))
            .authorities("SCOPE_inventory.read")
            .build();

        return new InMemoryUserDetailsManager(alice, bob);
    }
}
```

This example assumes the test app has no competing `AuthenticationProvider` and that the test beans drive HTTP Basic authentication. When a system defines custom providers, structure test profiles or bean overrides explicitly rather than assuming importing a user store replaces production providers.

Here, **HTTP Basic credentials are genuinely verified by the server**. `@WithMockUser` on a JUnit method **does not generate headers** and does not carry identity over TCP to the server thread. Similarly, `WebTestClient.bindToServer()` on a Reactive app requires real Basic/Bearer credentials.

An HTTP integration test backed by an in-memory user store still does not prove external IdPs, distributed queues, or production databases work. Always state the exact boundary verified.

## 15. Async Testing Mistakes That Produce False Greens

### 15.1. Asserting Only That a Future Completed

```java
assertThat(service.inspectIdentity()).isNotNull();
```

Proves neither that the task ran, nor the right identity, nor authorization checks. With `CompletableFuture`, await with a bounded timeout and assert the **payload**; with MVC async use `asyncDispatch`; with Reactor use `StepVerifier`.

### 15.2. Using Thread.sleep to "Wait for the Worker"

```java
Thread.sleep(1000); // Flaky and slow.
```

Never sleep to wait for async tasks or provoke concurrency. Use `CompletableFuture.get(timeout, ...)`, `MockMvc request().asyncStarted()`, `asyncDispatch`, `StepVerifier`, or controlled barriers/latches.

### 15.3. Instantiating an @Async Service with new

```java
AsyncIdentityService service = new AsyncIdentityService();
service.inspectIdentity();
```

Created via `new`, `@Async` bypasses the proxy and can execute immediately on the calling thread. A test asserting only the username would pass even though the executor was never used. That is why section 7 also asserts the worker thread prefix.

### 15.4. Using MODE_INHERITABLETHREADLOCAL with Shared Thread Pools

This mode does not propagate context per task submission. Long-lived pooled threads can carry stale identities or lack identity depending on thread creation timing. Wrap executors per task and test interleaved requests rather than flipping the global strategy.

### 15.5. Storing Authentication in a Singleton Field

```java
@Service
class BadUserHolder {
    private Authentication lastUser;
}
```

If worker A writes `lastUser=alice` and worker B writes `lastUser=bob`, all requests can read the wrong user. Never store request authentication in `static` variables, mutable singleton fields, or single-slot caches.

### 15.6. @WithMockUser Only on the Test Thread While Using HTTP RANDOM_PORT

Mock security contexts do not become HTTP headers or cookies. In live HTTP tests, supply valid credentials and let the server authenticate them. Likewise, `jwt()`/`mockJwt()` are authorization helpers, not compact signed tokens.

### 15.7. Unsubscribed Reactor Pipelines

`Mono<Identity> mono = service.identity()` is not enough. Calling `StepVerifier.create(mono)` without `verify()`/`verifyComplete()` never runs verification either. A publisher can complete as `Mono.empty()` and still pass `verifyComplete()`; assert `expectNext` or `assertNext` with the exact identity.

### 15.8. Blaming Context When Authority Is Missing

`ROLE_USER` differs from `SCOPE_jobs.read`. A pipeline can carry the exact identity yet still be rejected by `AuthorizationFilter`/`AuthorizationWebFilter` due to a wrong scope. Inspect both username and authorities, and distinguish `401`, `403`, and CSRF errors.

### 15.9. @PostAuthorize Denying After Side Effects Already Ran

If a task writes to a database or emits an event **before checking permissions**, a `403` response does not prove no side effects occurred. Enforce permissions before sensitive work and assert repositories/queues/downstream clients received zero calls on denied requests.

### 15.10. Long-Running Jobs Using Revoked Permissions

Context captured at task submission reflects authentication at that moment. If roles or tokens are revoked afterward, queued jobs do not update automatically. Define authorization policies at enqueue vs. execution time; sensitive jobs should re-verify permissions or use controlled service delegation.

## 16. Tips for Controlled Concurrency Tests

If you suspect identity leakage between concurrent tasks, sequential Alice → Bob runs are insufficient. An advanced test can:

1. Create a test executor with at least two workers.
2. Place a `CountDownLatch` or `CyclicBarrier` inside a fake operation so **both tasks meet at a synchronization point**.
3. Submit two requests with Alice and Bob principals and wait for both workers to hit the barrier.
4. Release the barrier and assert each result matches its **exact originating request**.
5. Bound timeouts and shut down executors/barriers in `finally` so CI never hangs.
6. Re-run with reversed order, and always include an anonymous request to catch stale contexts.

In Reactive tests, creating two publishers with distinct `contextWrite` blocks and combining via `Mono.zip`/`Flux.merge` checks subscription independence; add controlled schedulers if interleaving needs testing. **Never use shared global/cached mock authentications** to simplify fixtures, as that creates the very bug you are testing for.

## 17. Handoff Checklist for Testing Identity in Async Pipelines

| Question | Required Evidence |
| --- | --- |
| Was the incoming request authenticated properly? | Mock principal for policy tests or real HTTP credentials for authentication tests |
| Were permissions checked before starting async work? | `401/403` and zero tasks/side effects on denial |
| Did the worker / Reactive publisher actually execute? | `asyncStarted/asyncDispatch`, thread marker, `StepVerifier.verify...` |
| Is the worker's username/subject accurate? | Value assertions, not status alone |
| Were authorities preserved? | Scope/role assertions or worker-level policy checks |
| Is there leakage between Alice and Bob? | A → B → A, plus anonymous after an authenticated request |
| Does the executor capture context per request? | Proper `DelegatingSecurityContextAsyncTaskExecutor` constructor and negative regression |
| Does the service pass through `@Async`/`@PreAuthorize` proxies? | Real Spring beans plus tests catching proxy bypass |
| Does the Reactive publisher use the right Context? | `ReactiveSecurityContextHolder` read post-scheduler and unit `contextWrite` |
| Are there detached `subscribe()` calls or shared identity caches? | Code review and negative tests |
| Could jobs run after token/permission expiry? | Enqueue vs. execute policy and re-authorization where needed |
| What do test helpers skip? | Explicitly note `@WithMockUser/mockJwt` differ from real decoders/logins |
| Does CI execute these tests? | JUnit/Gradle tasks and real `200/401/403` reports |

## 18. Integrated Hands-On Exercise

1. Create `AsyncIdentityExecutorConfig` with `ThreadPoolTaskExecutor` and `DelegatingSecurityContextAsyncTaskExecutor` as in section 5. Avoid capturing a fixed context at bean creation.
2. Create `AsyncIdentityService` with `@Async("securityAwareExecutor")`, reading `SecurityContextHolder` and returning username, authorities, and worker thread. Inject it as a Spring bean, never `new`.
3. Create `GET /api/jobs/identity` returning `CompletableFuture`. Use `MockMvc` and `asyncDispatch` for Alice with `SCOPE_jobs.read`: expect `200`, Alice in the body, and the worker thread prefix.
4. Run Alice → Bob → Alice, followed by anonymous and a user lacking the scope. Confirm `200/401/403` and that denied requests never spawn workers.
5. On a practice branch, temporarily swap the propagating executor for a raw executor and watch the positive test fail due to missing worker authentication; restore the proper configuration.
6. In a separate WebFlux application, build `ReactiveIdentityService.inspectIdentity()` reading `ReactiveSecurityContextHolder` **after `publishOn`**, with a security chain requiring `SCOPE_jobs.read`.
7. Use `WebTestClient.mutateWith(mockUser(...))` to test Alice, Bob, anonymous, and missing scope. Assert username, authorities, and HTTP status, not just `200`.
8. Write the `StepVerifier.create(Mono.zip(forAlice, forBob))` unit test using `contextWrite(withAuthentication(...))` per branch; try removing `contextWrite` and explain why the publisher completes empty.
9. If your app uses `@PreAuthorize` on a reactive service, load the real bean with `@EnableReactiveMethodSecurity` and test allow/deny using `@WithMockUser` and `StepVerifier`.
10. Add an HTTP integration test using real Basic or Bearer credentials. State clearly what is genuinely verified versus what remains a test fixture.
11. For tasks emitting events or writing data, add **no-side-effect** assertions when callers lack permissions or belong to another tenant.

**Completion criteria:** you have proven that the exact identity and authorities survive across a **Servlet worker or Reactor subscription**, caught context loss, prevented cross-user leakage across interleaved requests, and accurately distinguished **mock authentication** from **genuinely verified credentials**. Tests must cover both allow and deny paths rather than just a single `200` or an unsubscribed `Mono`.

## References

- [Spring Security — Concurrency Support (Servlet)](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, and managing SecurityContext across threads.
- [Spring Security — Servlet Spring MVC Async Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): `Callable` and `WebAsyncManagerIntegrationFilter`.
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): integrating the security filter chain with `MockMvc`.
- [Spring Framework — Async Requests with MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html): `Callable`, `DeferredResult`, `CompletionStage`, and async dispatch.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, executors, and proxies.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` and reactive test configurers.
- [Spring Security — Reactive WebTestClient Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and `@WithMockUser`.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): Reactor Context and `@EnableReactiveMethodSecurity`.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): subscription context and `contextWrite`.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and publishers.
