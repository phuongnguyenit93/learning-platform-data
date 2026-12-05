# Filters executing per dispatcher or multiple times on one request

In the **Custom Filters and Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module, an easily missed test scenario is **a filter executing multiple times while processing a single HTTP request**. On Servlet, a request can undergo multiple *dispatches* such as `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, and `INCLUDE`. In addition, the exact same filter can accidentally be registered in **two places**: both as a container servlet filter and added to Spring Security's `SecurityFilterChain`. A test that merely checks whether an endpoint returns `200 OK` is not enough to determine how many times the filter ran, on which dispatcher, or whether it caused unintended side effects.

This lesson shows how to observe and verify filter execution counts using `spring-security-test`, `MockMvc`, and allowed/denied HTTP cases. The final section distinguishes Servlet `Filter` from Reactive `WebFilter`/`WebTestClient`, aligned with **SPRING_SECURITY_TESTING**'s goal: verifying real HTTP protection on Servlet and Reactive with `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC identities.

## 1. Distinguishing request, dispatch, and filter invocation

In Servlet applications, **a single client HTTP request** can cause multiple servlet-container *dispatches* into the application. Each pass has a `DispatcherType`. A filter only participates in a pass if its registration permits the corresponding dispatcher and all mapping conditions match.

| `DispatcherType` | When it happens | What to verify |
| --- | --- | --- |
| `REQUEST` | Initial HTTP pass from the client | Authentication and authorization apply before the controller runs |
| `ASYNC` | Request begins asynchronous processing and is re-dispatched to complete | Is the filter re-invoked or intentionally skipped? Is security context preserved properly? |
| `ERROR` | Container dispatches to error handling per Servlet config | Does the filter run on error paths? Could it cause loops or double audit writes? |
| `FORWARD` | Server internally forwards the request to another resource | Does the filter participate on forward passes if dispatcher mapping allows? |
| `INCLUDE` | Server includes content from another resource | Does the filter participate on include passes if dispatcher mapping allows? |

Sequence diagram for an HTTP request returning a `Callable` and completing via `ASYNC`:

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Container as Servlet container
    participant Filter as Servlet/Security Filter
    participant MVC as Spring MVC
    Client->>Container: GET /api/reports/slow
    Container->>Filter: REQUEST dispatch
    Filter->>MVC: doFilter -> controller returns Callable
    MVC-->>Container: Start async processing
    Note over Container,MVC: Callable runs and produces result
    Container->>Filter: ASYNC dispatch (if mapping permits)
    Filter->>MVC: Complete async processing
    MVC-->>Client: HTTP response
```

A filter configured to participate in `REQUEST` and `ASYNC` **can be invoked on both passes**, even though the client sent only **one** request. Yet a `Filter.doFilter(...)` call and running the body of `OncePerRequestFilter.doFilterInternal(...)` are also **two distinct events**: `OncePerRequestFilter` may receive a call and intentionally skip its internal processing.

When investigating "filter ran twice", record at minimum: filter/bean name, dispatcher type, URI, entry/exit timestamps for `doFilterInternal`, `shouldNotFilter` branch, and whether the controller ran. Never log raw access tokens, cookies, passwords, or `Authorization` headers in test logs.

## 2. Two filter registration layers: Servlet container and Spring Security

In a Servlet app using Spring Security, requests typically traverse:

```text
HTTP request
    |
    v
Servlet container filter chain
    |
    +--> Container-registered Filters (if mapping matches)
    |
    +--> DelegatingFilterProxy("springSecurityFilterChain")
              |
              v
         FilterChainProxy
              |
              +--> Selects matching SecurityFilterChain for the request
              +--> Authentication / authorization filters
              +--> Custom filters added via addFilterBefore/After/At
    |
    v
DispatcherServlet --> Controller
```

`DelegatingFilterProxy` bridges the container's servlet filter chain to the `springSecurityFilterChain` bean. `FilterChainProxy` selects **one matching security chain** according to matchers and configured order. A filter inside `SecurityFilterChain` is not equivalent to a separate filter registered directly with the container.

Here is a common source of **duplicate registration**:

```java
@Component
class RequestAuditFilter extends OncePerRequestFilter {
    // ...
}

@Bean
SecurityFilterChain security(HttpSecurity http, RequestAuditFilter audit)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .addFilterBefore(audit, AuthorizationFilter.class)
        .build();
}
```

With Spring Boot's auto-registration of `Filter` beans, `RequestAuditFilter` **can be registered as a container servlet filter** while the exact same instance is also placed inside `SecurityFilterChain`. Depending on registration, dispatchers, filter name, and the already-filtered marker, consequences can include duplicated logic, wrong ordering, or confusion because `doFilter` runs twice while `doFilterInternal` runs once. **Do not automatically conclude there are always two internal runs** just from seeing two registration paths; inspect the real configuration and behavior.

If a filter belongs exclusively to Spring Security, disable direct servlet-container registration with `FilterRegistrationBean`:

```java
@Bean
RequestAuditFilter requestAuditFilter() {
    return new RequestAuditFilter();
}

@Bean
FilterRegistrationBean<RequestAuditFilter> auditFilterRegistration(
        RequestAuditFilter filter) {
    FilterRegistrationBean<RequestAuditFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http, RequestAuditFilter filter)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().permitAll())
        .httpBasic(Customizer.withDefaults())
        .addFilterBefore(filter, AuthorizationFilter.class)
        .build();
}
```

In this example, `RequestAuditFilter` is placed **inside the security chain**; `FilterRegistrationBean` with `setEnabled(false)` stops Spring Boot from registering the same filter directly in the container. `AuthorizationFilter` here is `org.springframework.security.web.access.intercept.AuthorizationFilter`. If you intentionally need a servlet filter outside Spring Security, configure its **container registration** rather than adding it again to `SecurityFilterChain`.

**Order is also part of behavior:** `addFilterBefore`, `addFilterAfter`, and `addFilterAt` determine position inside Spring Security, whereas `@Order`/`FilterRegistrationBean#setOrder` control container registration. Changing `@Order` on a `@Component` is no substitute for specifying its exact position inside `SecurityFilterChain`.

## 3. What does `OncePerRequestFilter` guarantee?

`OncePerRequestFilter` is Spring Framework's base class for Servlet filters that want to avoid repeating their internal logic **within a single request dispatch**. It uses a request attribute marking *already filtered* and applies skip rules by dispatcher type. Understand the exact scope of this guarantee:

- It does not guarantee your code executes strictly **once across the entire HTTP request lifecycle**, regardless of dispatches and threads.
- Different dispatchers can trigger **separate executions**. Specifically, `ASYNC` can run on another thread and `ERROR` can have its own dispatch pass.
- By default, `OncePerRequestFilter`'s `shouldNotFilterAsyncDispatch()` and `shouldNotFilterErrorDispatch()` return `true`: the filter normally **skips** internal processing on `ASYNC` and `ERROR` dispatches.
- You can override those two methods to participate in those dispatches. However, the servlet container/`DelegatingFilterProxy` must still be **mapped** for the corresponding dispatcher; overriding does not expand container mappings automatically.
- When an `ERROR` dispatch occurs **nested inside** a request currently being filtered, the *already filtered* marker may still be present; `doFilterNestedErrorDispatch(...)` is a hook to consider for filters relying on request/response wrappers. Do not assume all error dispatches look identical.

Example filter observing internal executions:

```java
final class RequestAuditFilter extends OncePerRequestFilter {

    private final AtomicInteger calls = new AtomicInteger();

    @Override
    protected void doFilterInternal(HttpServletRequest request,
            HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        calls.incrementAndGet();
        response.setHeader("X-Test-Filter-Dispatcher",
            request.getDispatcherType().name());
        chain.doFilter(request, response);
    }

    int internalCallCount() {
        return calls.get();
    }
}
```

`AtomicInteger` is solely an observation probe in the test fixture. The `X-Test-Filter-Dispatcher` header helps identify which dispatch passed through `doFilterInternal` **on the observed response**; if multiple dispatches set the header, the last one overwrites earlier values. Therefore, never use that header alone to deduce execution count. In tests, use counters or per-dispatch records to verify.

### When wanting to handle `ASYNC` dispatches too

```java
class AsyncAwareAuditFilter extends OncePerRequestFilter {

    private final AtomicInteger calls = new AtomicInteger();

    @Override
    protected boolean shouldNotFilterAsyncDispatch() {
        return false; // Allow doFilterInternal on ASYNC dispatch.
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request,
            HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        calls.incrementAndGet();
        chain.doFilter(request, response);
    }

    int count() {
        return calls.get();
    }
}
```

If the container maps the chain to both `REQUEST` and `ASYNC`, this filter can increment its counter **twice for one HTTP request with an async redispatch**. That can be right when a filter must initialize context per thread/dispatch. However, **writing a payment record, sending an email, or emitting an audit event only once** cannot rely on the name `OncePerRequestFilter` alone: design idempotency per request/business event and test side effects separately.

### When wanting to handle `ERROR` dispatches

```java
@Override
protected boolean shouldNotFilterErrorDispatch() {
    return false;
}
```

This override only states that the filter class **does not actively opt out** of error dispatches; whether the container dispatches `ERROR` to the filter still depends on dispatcher mappings. When an error occurs nested inside `REQUEST`, Spring Framework provides `doFilterNestedErrorDispatch(...)`; if wrapping requests/responses during error dispatches, inspect that hook for your version and filter goals.

## 4. Dispatcher mapping and re-execution behavior

Container-registered servlet filters carry a set of `DispatcherType` values. With `FilterRegistrationBean` for a **pure container filter**, you can configure explicitly:

```java
@Bean
FilterRegistrationBean<TracingServletFilter> tracingRegistration(
        TracingServletFilter filter) {
    FilterRegistrationBean<TracingServletFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.addUrlPatterns("/api/*");
    registration.setDispatcherTypes(
        DispatcherType.REQUEST, DispatcherType.ASYNC, DispatcherType.ERROR);
    registration.setAsyncSupported(true);
    return registration;
}
```

This example is for a `TracingServletFilter` **not simultaneously added to the security chain**. `setDispatcherTypes` tells the container which dispatchers invoke the filter; `setAsyncSupported` declares async participation for the filter registration and must align with other filters/servlets in the chain. It does not force `OncePerRequestFilter` to run `doFilterInternal` if that class still skips `ASYNC` by default.

For filters added inside the **Spring Security chain**, the crucial dispatcher mapping is that of **`DelegatingFilterProxy`** backing `springSecurityFilterChain`. In Spring Boot applications, a commonly used configuration property is:

```properties
# Example for tests that need to verify REQUEST, ASYNC, and ERROR dispatches:
spring.security.filter.dispatcher-types=request,async,error
```

Only configure properties according to actual requirements and your Spring Boot version. Defaults and mappings can vary by security filter registration or container, so tests should verify **both the applied configuration and actual request behavior**. Even when the container maps `ASYNC`, `OncePerRequestFilter` still skips internal handling if `shouldNotFilterAsyncDispatch()` returns `true`.

Do not blindly broaden dispatcher types or grant `permitAll` to every `ERROR`/`FORWARD` just to make tests pass. If an application needs error pages to render after authorization errors, configure `dispatcherTypeMatchers(...)` for the exact endpoint/dispatcher while still protecting the initial `REQUEST`.

## 5. Testing ordinary requests with `MockMvc`

With `MockMvc`, use `@SpringBootTest` with `@AutoConfigureMockMvc` or a `@WebMvcTest` **importing the real `SecurityFilterChain`**. Filters must actually be wired into the client. When building with `MockMvcBuilders`, apply `.apply(springSecurity())` per Spring Security Test's contract. A test invoking a controller directly cannot prove the filter ran.

Illustrative endpoints:

```java
@RestController
class ReportController {

    @GetMapping("/api/admin/report")
    String adminReport() {
        return "admin-report";
    }

    @GetMapping("/api/reports/slow")
    Callable<String> slowReport() {
        return () -> "async-report";
    }
}
```

The `apiSecurity(...)` config from Section 2 requires `ROLE_ADMIN` for `/api/admin/**` and authentication for `/api/**`. It uses the same `RequestAuditFilter` bean loaded in the context. An illustrative test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RequestAuditSecurityTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    RequestAuditFilter audit;

    @Test
    void anonymousIsRejectedAndFilterIsSeen() throws Exception {
        int before = audit.internalCallCount();

        mvc.perform(get("/api/admin/report"))
            .andExpect(status().isUnauthorized());

        assertEquals(before + 1, audit.internalCallCount());
    }

    @Test
    void authenticatedUserWithoutRoleIsForbidden() throws Exception {
        int before = audit.internalCallCount();

        mvc.perform(get("/api/admin/report")
                .with(user("fixture-reader").roles("USER")))
            .andExpect(status().isForbidden());

        assertEquals(before + 1, audit.internalCallCount());
    }

    @Test
    void adminCanReadAndFilterRunsOnceForRequest() throws Exception {
        int before = audit.internalCallCount();

        mvc.perform(get("/api/admin/report")
                .with(user("fixture-admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-report"));

        assertEquals(before + 1, audit.internalCallCount());
    }
}
```

These snippets assume the `RequestAuditFilter` bean is registered only in the security chain as in Section 2 and HTTP Basic generates a 401 challenge. Static-import `user` from `SecurityMockMvcRequestPostProcessors`, `get` from `MockMvcRequestBuilders`, `status`/`content` from `MockMvcResultMatchers`, and `assertEquals` from JUnit. When using an authentication mechanism other than HTTP Basic, anonymous requests may receive a redirect or another status; adjust expectations to **real policy**.

Assertions counting invocations are meaningful only when tests are isolated without parallel requests sharing the same `AtomicInteger`. For parallel test suites, use **per-request-ID** counters or correlated spies rather than deltas on a global counter.

A single 200 case does not prove the filter ran. Combining 401/403 tests with invocation counts catches cases where `MockMvc` lacks the security chain or rules were bypassed. Still, counting `doFilterInternal` alone does not prove container filters ran properly across all dispatchers; follow-up cases are needed.

## 6. `MockMvc` with asynchronous processing and `asyncDispatch()`

Spring MVC handles asynchronous execution when controllers return `Callable`, `DeferredResult`, `WebAsyncTask`, or other supported async types. `MockMvc` provides `asyncDispatch(MvcResult)` to simulate the redispatch completing the result:

```java
@Test
void asyncRequestCompletesThroughRedispatch() throws Exception {
    MvcResult started = mvc.perform(get("/api/reports/slow")
            .with(user("fixture-reader").roles("USER")))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isOk())
        .andExpect(content().string("async-report"));
}
```

`asyncDispatch` comes from `MockMvcRequestBuilders`, and `request().asyncStarted()` comes from `MockMvcResultMatchers`. The test verifies that the endpoint runs asynchronously and completes cleanly. To verify **filter** execution counts, combine mapping configuration with counters:

- With `RequestAuditFilter` keeping default `shouldNotFilterAsyncDispatch() == true`, `doFilterInternal` normally runs only on `REQUEST`, even when the test performs `asyncDispatch`.
- With `AsyncAwareAuditFilter` overriding `shouldNotFilterAsyncDispatch()` to `false`, if security/container filters apply to both `REQUEST` and `ASYNC` and the marker does not carry across passes, `doFilterInternal` can run twice.
- If the count stays 1 when expecting 2, check **filter mapping** first, then `shouldNotFilterAsyncDispatch()`, and how `MockMvc`/container simulates redispatch.
- If the count exceeds 2, check for duplicate filter registration, extra dispatches, or parallel test execution.

Do not hardcode "the filter must run twice" for every application. **Expectations depend on the filter's purpose**. A filter setting a correlation ID once may only need `REQUEST`; a filter binding thread-local context for async completion may need `ASYNC` as well.

### Dedicated tests for side effects allowed only once

Suppose a filter emits one audit event per business request. Even if `doFilterInternal` runs across multiple dispatches, emitting the event must be idempotent:

```java
static final String AUDIT_EVENT_WRITTEN =
    RequestAuditFilter.class.getName() + ".AUDIT_EVENT_WRITTEN";

void writeAuditOnce(HttpServletRequest request, AuditSink sink) {
    if (request.getAttribute(AUDIT_EVENT_WRITTEN) == null) {
        request.setAttribute(AUDIT_EVENT_WRITTEN, Boolean.TRUE);
        sink.record("request-observed");
    }
}
```

This is an **illustration of marking on the same request**, insufficient by itself for concurrent multi-thread access. If concurrent dispatches or threads access request attributes, design appropriate synchronization and atomicity; if idempotency is required across multiple HTTP requests or retries, store a business key/idempotency key in durable state. Testing that a filter runs once is no substitute for testing that the event is written only once.

## 7. Testing `ERROR`, `FORWARD`, and `INCLUDE` at the right layer

For `ERROR` dispatches, distinguish **a controller reporting an error** from **the container generating an `ERROR` dispatch**. `MockMvc` primarily simulates Spring MVC and does not automatically execute full servlet-container error page dispatching when you call `sendError()` or throw an exception. Therefore:

| Goal | Appropriate testing approach |
| --- | --- |
| Whether a filter opts out of `DispatcherType.ERROR` itself | Filter unit test with `MockHttpServletRequest`, setting dispatcher type and `MockFilterChain` |
| Whether security chain/registration runs on container error dispatches | Integration test with embedded servlet container via `@SpringBootTest(webEnvironment = RANDOM_PORT)` |
| Whether `FORWARD`/`INCLUDE` are registered on dispatcher mappings | Real container test with a servlet/controller performing forward/include, recording dispatcher type |
| Whether HTTP protection policy returns the right status and error view | End-to-end HTTP test with positive/negative requests, not just filter call counts |

Example unit test verifying a `OncePerRequestFilter` **that overrides `ERROR` dispatch handling**:

```java
@Test
void errorDispatchCanBeObservedWhenEnabled() throws Exception {
    AsyncAwareAuditFilter filter = new AsyncAwareAuditFilter() {
        @Override
        protected boolean shouldNotFilterErrorDispatch() {
            return false;
        }
    };

    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/example");
    request.setDispatcherType(DispatcherType.ERROR);
    MockHttpServletResponse response = new MockHttpServletResponse();

    filter.doFilter(request, response, new MockFilterChain());

    assertEquals(1, filter.count());
}
```

This snippet tests only **logic inside the filter when receiving `DispatcherType.ERROR`**. It does not prove the container registered the filter for `ERROR` and does not test real error pages. You can similarly test `FORWARD` or `INCLUDE` by changing `request.setDispatcherType(...)`, yet real mapping tests must still run through a servlet container.

With Spring Security, authorization configuration may need to handle `DispatcherType.ERROR` and `FORWARD` so error pages or forwards render properly. Illustrative example when an app intentionally permits these dispatches:

```java
http.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(DispatcherType.ERROR, DispatcherType.FORWARD)
        .permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated());
```

This is a **policy choice** requiring separate evaluation: permitting `ERROR`/`FORWARD` does not mean the initial `REQUEST` gains access to protected APIs. At the same time, do not use dispatcher `permitAll` to mask misconfigured initial routes or create a bypass around sensitive endpoints. Test permissions on `REQUEST` and error-page/forward behavior as two distinct goals.

## 8. Filters can run multiple times due to different security configurations

Not every repeated call comes from `ASYNC` or `ERROR`. Common causes include:

1. **Duplicate registration:** a `Filter` bean is auto-registered by the container and also added to `SecurityFilterChain`.
2. **Two distinct instances:** two filters with the same logic but different bean/marker names; the first instance's `OncePerRequestFilter` marker does not block the second instance.
3. **Different dispatchers:** Servlet container fires `ASYNC`, `ERROR`, `FORWARD`, or `INCLUDE`, and mappings allow the filter to be invoked again.
4. **Multiple real requests:** browser/client retries, redirects, or polling issue new HTTP requests; this is not "one request running twice".
5. **Test wiring differing from production:** `MockMvcBuilders.standaloneSetup(...)` adds filters manually or omits Spring Security; `@WebMvcTest` loads only a partial context, differing from a real container.
6. **Order-dependent filters:** a filter running before or after authentication/authorization makes a branch occur multiple times or differently than expected; identical response statuses do not prove identical pipelines.

When investigating, proceed step by step: determine whether you are counting **`doFilter` or `doFilterInternal`**, record `DispatcherType`, inspect container/security registrations, identify filter instances and bean names, check async/error mappings, and compare against real request tests. Never "fix" it by adding an application-wide `static boolean` "already ran" flag: that would let other users' requests skip the filter and introduce severe security flaws.

## 9. Verifying authentication and authorization still hold

Multi-pass filter behavior is inseparable from HTTP protection. Whenever changing filter mappings or order, re-run the authentication and authorization matrix:

| Scenario | Fixture | Expected with Section 2 HTTP Basic config |
| --- | --- | --- |
| Anonymous to `/api/admin/report` | No principal | 401; protected controller never runs |
| Authenticated user lacking role | `user("fixture-reader").roles("USER")` | 403; no admin content exposed |
| User with `ADMIN` role | `user("fixture-admin").roles("ADMIN")` | 200 and expected body |
| Valid async request | Authorized user, endpoint returns `Callable` | `asyncStarted`, redispatch finishes 2xx; filter count matches policy |
| `ERROR` dispatch | Error endpoint / container test | No loop, no sensitive route opened, status matches handler |
| Duplicate-registered filter | Intentionally duplicated test config | Test observes unexpected execution counts/milestones |

`@WithMockUser` and `.with(user(...))` supply a fake `SecurityContext` to test authorization; they **do not verify real HTTP Basic/password mechanisms, JWT decoders, or OAuth2/OIDC logins**. If a custom filter parses headers, tokens, or API keys itself, include tests sending **real fixture HTTP headers** via MockMvc or a test server, because mocked principals can bypass the parser/filter path you want to test.

For instance, if a filter reads `X-Api-Key`, a test with `@WithMockUser` does not make that header exist. Test missing keys, invalid keys, and valid fixture keys; if the filter creates an `Authentication`, verify it is placed into `SecurityContext` at the right time and permissions are enforced on the request. Never accept arbitrary header values as a trusted user simply because the test already used `@WithMockUser`.

## 10. Key differences with Reactive `WebFilter`

**WebFlux does not use Servlet `DispatcherType`.** An `org.springframework.web.server.WebFilter` participates in Spring WebFlux's **WebFilter chain**, while Spring Security Reactive uses `SecurityWebFilterChain`/`WebFilterChainProxy`. Thus `OncePerRequestFilter` hooks like `shouldNotFilterAsyncDispatch()` and `doFilterNestedErrorDispatch(...)` **do not apply** to Reactive WebFilters.

In Reactive, verify that requests pass through the right WebFilter chain and check whether publishers are re-*subscribed* or retried into new requests. A `WebFilter` may re-execute depending on pipeline construction, yet that is not a Servlet `ASYNC` dispatch. Example simple filter counting invocations:

```java
@Component
class ReactiveTraceWebFilter implements WebFilter {

    private final AtomicInteger invocations = new AtomicInteger();

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        return Mono.defer(() -> {
            invocations.incrementAndGet();
            return chain.filter(exchange);
        });
    }

    int invocationCount() {
        return invocations.get();
    }
}
```

In WebFlux tests integrated with Spring Security, `WebTestClient` can send anonymous, unauthorized, and authorized requests to verify security WebFilters:

```java
webTestClient.get().uri("/api/admin/report")
    .exchange()
    .expectStatus().isUnauthorized();

webTestClient.mutateWith(mockUser("fixture-user").roles("USER"))
    .get().uri("/api/admin/report")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("fixture-admin").roles("ADMIN"))
    .get().uri("/api/admin/report")
    .exchange()
    .expectStatus().isOk();
```

This snippet assumes the **corresponding WebFlux app** has a `SecurityWebFilterChain` with HTTP Basic and a rule requiring `ROLE_ADMIN`. For clients bound to an application context, apply `.apply(springSecurity())` and load the right chain. When using `bindToServer()` over real HTTP, client-side `mockUser()` does not establish authentication on the server; send login/token fixtures over HTTP. In Reactor, avoid sensitive side effects per subscription if a publisher can be retried or resubscribed.

From the **SPRING_SECURITY_TESTING** perspective, the two toolsets complement each other: **MockMvc** helps uncover Servlet dispatcher and filter-registration bugs, whereas **WebTestClient** verifies Reactive `WebFilter`/security pipelines and authorized HTTP requests. Do not apply Servlet `DispatcherType` assumptions to WebFlux.

## 11. Practice exercise: finding why a filter ran twice

Given a Spring MVC app with `RequestAuditFilter`, a `GET /api/admin/report` endpoint, a `GET /api/reports/slow` endpoint returning `Callable`, and security config requiring `ROLE_ADMIN` for admin paths, divide testing into rounds:

1. **Baseline:** wire the filter once in `SecurityFilterChain` and disable direct servlet registration. For a normal GET request, observe `DispatcherType.REQUEST`, verify `doFilterInternal` runs exactly once, then test anonymous 401, missing role 403, and ADMIN 200.
2. **Duplicate registration:** intentionally configure the filter in both the container and security chain in an isolated test fixture. Observe differences between `doFilter` calls, `doFilterInternal` runs, dispatcher types, and execution order; explain when the *already filtered* marker hides the second internal run.
3. **Default async:** call `/api/reports/slow`, using `request().asyncStarted()` and `asyncDispatch(...)`. With default `OncePerRequestFilter`, verify that `ASYNC` processing is skipped.
4. **Intentional async:** change the test filter to `shouldNotFilterAsyncDispatch() == false` and configure matching dispatcher mappings. Verify the filter can handle `REQUEST` and `ASYNC` separately while the business audit event emits only once.
5. **Error dispatch:** build an error endpoint in an embedded servlet container, toggling `shouldNotFilterErrorDispatch` and `ERROR` mappings. Verify the filter and error page follow policy without looping or bypassing authorization.
6. **Forward/include:** if the app performs internal dispatches, inspect corresponding container dispatcher mappings and record whether the filter runs on those passes.
7. **Reactive comparison:** write a WebFlux `WebFilter` with a counter and three `WebTestClient` cases (anonymous/USER/ADMIN). Explain why subscription counts and retries differ completely from Servlet `ASYNC` dispatches.

### Completion criteria

| Criterion | Required evidence |
| --- | --- |
| Understand dispatch types | Can explain `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, `INCLUDE` and their link to filter mappings |
| Distinguish the two registration paths | Verified whether the filter lives in the container or Spring Security without accidental duplication |
| Understand `OncePerRequestFilter` limits | Has tests for `shouldNotFilterAsyncDispatch`, `shouldNotFilterErrorDispatch`, and distinguishes `doFilter` from `doFilterInternal` |
| No unauthorized duplicate side effects | Assertions prove audit/event/data writes happen once per business policy |
| HTTP security remains intact | 401/403/200 and response bodies match permissions, without missing filters causing false passes |
| Separate Servlet and Reactive | Does not assume `DispatcherType` for WebFlux; tests `WebFilter` with `WebTestClient` and real security chains |

## Takeaways

A Servlet HTTP request can go through multiple `DispatcherType` passes, and a filter can be invoked multiple times by container mappings or registered in both the container and `SecurityFilterChain`. **`OncePerRequestFilter` does not guarantee strictly one execution across the entire request lifecycle**: understand its *already filtered* marker and how it handles `ASYNC`/`ERROR`. With `MockMvc`, test both filter execution counts and HTTP 401/403/200; use tests with a real servlet container when verifying container mappings or error dispatches. With WebFlux, use `WebTestClient` and `WebFilter` according to the Reactive model. The ultimate goal is proving HTTP protection holds and business code produces no unintended duplicate side effects.
