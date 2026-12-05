# Normal, Error, and Async Dispatches When an Application Has Separate Policies

## 1. One Request Can Pass Through Multiple Dispatches

In a Servlet application, an HTTP request is not always processed just once by a single servlet mapping. The container can dispatch a request across different stages:

- The initial request from the client.
- An internal forward to another servlet or view.
- Including content from another resource.
- Dispatching to an error page after a failure.
- Re-dispatching once asynchronous processing completes.

Each dispatch can carry a different **DispatcherType**. When an application has separate security policies for normal requests, forwards, errors, or async execution, testing with only a plain GET request is not enough.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test` to verify authentication, authorization, and HTTP protections on Servlet and Reactive using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC principals. This lesson focuses on Servlet dispatches, how Spring Security applies dispatcher-type matchers, how to protect error/forward/async paths, and how to test those flows.

After this lesson, you will be able to:

- Distinguish `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC`.
- Choose policies per dispatcher type without unintentionally widening endpoint access.
- Understand why an error dispatch can be blocked and mask the original failure.
- Verify forwards/includes to internal resources against the appropriate permissions.
- Test async requests with `asyncDispatch` and understand `SecurityContext` propagation.
- Contrast Servlet dispatches with exception handling and reactive pipelines in WebFlux.

## 2. Servlet DispatcherTypes

The Servlet API defines these standard dispatch types:

| DispatcherType | When does it occur? | Example |
| --- | --- | --- |
| `REQUEST` | Initial request sent by the client to the application | `GET /api/orders/42` |
| `FORWARD` | A servlet or controller forwards internally to another resource | Controller forwards to a view or internal servlet |
| `INCLUDE` | A resource includes content from another resource into the current response | JSP includes a fragment/header |
| `ERROR` | Container dispatches to an error page after an exception or error status | Unhandled exception routing to `/error` |
| `ASYNC` | Container re-dispatches when asynchronous processing completes | Servlet async or Spring MVC async result |

A dispatcher type is not an HTTP method. A `GET` request can begin as `REQUEST`, and later undergo a forward or error dispatch. HTTP method, URI, servlet path, and dispatcher type are separate attributes of the same processing flow.

### Visualizing an Error Flow

```mermaid
flowchart TD
    A[Client sends REQUEST] --> B[Security filters]
    B --> C[Controller]
    C --> D{Processing succeeds?}
    D -- Yes --> E[Response]
    D -- No --> F[Container error handling]
    F --> G[ERROR dispatch to error endpoint]
    G --> H[Security filters for ERROR dispatch]
    H --> I[Error response]
```

An error can occur after the initial request has already passed authorization. When the container dispatches to `/error`, Spring Security may evaluate that dispatched request again depending on filter registration and configuration. If the error endpoint is protected like a regular endpoint without a matching Authentication, the original error response may be replaced by `401` or `403`.

## 3. Authorizing by Dispatcher Type

Servlet Spring Security supports dispatcher-type matchers inside `authorizeHttpRequests`:

```java
import jakarta.servlet.DispatcherType;

http.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
    .requestMatchers("/assets/**").permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
);
```

`dispatcherTypeMatchers(DispatcherType.ERROR)` matches only requests whose dispatcher type is `ERROR`. It differs from:

```java
.requestMatchers("/error").permitAll()
```

The `/error` path rule would also permit direct `REQUEST` dispatches to that URL. The dispatcher-type rule permits error dispatches without automatically turning the error URL into a public endpoint for normal requests.

### Ordering Dispatcher Matchers and Path Matchers

Authorization rules still follow first-match-wins. If `ERROR` is permitted, place the dispatcher-type rule before broad URL rules:

```java
.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated())
```

This permits only the **error dispatch** at the authorization layer. It does not bypass the entire filter chain and does not mean administrative endpoints can be called directly by anonymous users. Direct requests with dispatcher type `REQUEST` must still pass their corresponding path rules.

### Do Not Broadly Permit FORWARD or ASYNC Mechanically

Rules such as:

```java
.dispatcherTypeMatchers(DispatcherType.FORWARD).permitAll()
.dispatcherTypeMatchers(DispatcherType.ASYNC).permitAll()
```

can bypass URL-based permission checks during those dispatches. A forward to administrative content or an async re-dispatch of a sensitive endpoint could bypass role/scope rules if only the dispatcher type is evaluated.

Typically:

- Permit `ERROR` under a narrow policy when error dispatches need to render a generic error page.
- Keep `FORWARD`/`INCLUDE` flowing through authorization or permit only well-defined targets.
- For `ASYNC`, ensure the original request's identity and authorities are preserved; never use `permitAll` as a workaround for broken context propagation.

## 4. Error Dispatch: Preventing 403 from Masking the Original Error

A Spring Boot MVC application typically has an error endpoint such as `/error`. When a controller throws an unhandled exception, the container may dispatch to the error-handling path. If the fallback rule requires authentication or a role, the error dispatch itself can be denied.

Example configuration prone to this problem:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll())
```

An authenticated user's `GET /api/orders/42` request can enter the controller. If the controller throws an exception and the container dispatches to `/error`, the error dispatch no longer matches `/api/**`; it hits `denyAll`. The client can receive `403` instead of the expected error response.

A common configuration:

```java
@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

The error dispatch is allowed at the URL authorization step, while direct requests to API endpoints still require login. Keep error responses generic—avoid returning stack traces, SQL, access tokens, or sensitive details to clients.

### Error Dispatch Is Not Permission to Access Original Resources

Permitting `ERROR` does not grant permission to read orders, users, or administrative data. The error handler should return minimal error details; it should not load sensitive resources or build a response containing data the caller is unauthorized to see.

If an error handler must display resource-related information, enforce permissions at the service layer before including that information in the error response.

### Direct Requests to /error

Write two separate tests:

1. `REQUEST /error`: must follow normal URL policy.
2. `ERROR /error`: handled according to the dispatcher-type rule if the application intentionally permits it.

This is why a dispatcher-type rule is generally safer than opening `/error` with `permitAll` regardless of dispatch type.

## 5. FORWARD and INCLUDE: Target Resources May Still Be Sensitive

`FORWARD` and `INCLUDE` commonly appear in applications using JSP, servlets, or view rendering. The initial request may arrive at a public controller and then forward to an internal resource.

Example:

```java
@Controller
class ReportPageController {
    @GetMapping("/reports/preview")
    String preview() {
        return "forward:/WEB-INF/reports/preview.jsp";
    }
}
```

An internal forward may need to be allowed to render a page, yet you should not grant blanket permission to every forward. Distinguish:

- Forwards to internal views/templates serving only requests already validated by a controller.
- Forwards to another servlet or controller holding sensitive data.
- Forwards originating from untrusted inputs or lower-privilege endpoints.

If you configure:

```java
.dispatcherTypeMatchers(DispatcherType.FORWARD).permitAll()
```

then target path rules may no longer be applied to that forward dispatch. Use this only when all forward sources and targets are tightly controlled, or keep path/dispatcher authorization so admin content is not exposed.

For `INCLUDE`, the same applies: included content can contain sensitive fragments. Do not permit every include simply because the application uses JSP; verify include targets and the initial request's permissions.

Example preserving target-path authorization:

```java
@Configuration
class ForwardDispatchSecurityConfig {
    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers("/web/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class ForwardTargetController {
    @GetMapping("/web/reports/preview-target")
    String previewTarget() {
        return "preview";
    }

    @GetMapping("/web/admin/fragment")
    String adminFragment() {
        return "admin-only-fragment";
    }
}
```

Testing targets:

```java
@WebMvcTest(ForwardTargetController.class)
@Import(ForwardDispatchSecurityConfig.class)
class ForwardAuthorizationTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(roles = "USER")
    void authenticatedUserCanForwardToAllowedPreview() throws Exception {
        mvc.perform(forward("/web/reports/preview-target"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void includeDispatchCannotReadAdminFragment() throws Exception {
        mvc.perform(get("/web/admin/fragment")
                .with(dispatchAs(DispatcherType.INCLUDE)))
           .andExpect(status().isForbidden());
    }
}
```

The INCLUDE test here sets the dispatcher type to test target matchers/authorization. It does not fully simulate a real JSP calling `RequestDispatcher.include`; if the application uses real includes, add an integration test with a servlet/view container.

## 6. ASYNC Dispatch and SecurityContext

Spring MVC supports asynchronous processing via `Callable`, `DeferredResult`, and other async return types. The Servlet container can re-dispatch the request when the result is ready; that re-dispatch has `DispatcherType.ASYNC`.

Controller example:

```java
@RestController
class AsyncReportController {
    @GetMapping("/api/reports/async")
    Callable<String> report(Authentication authentication) {
        String subject = authentication.getName();
        return () -> "report for " + subject;
    }
}
```

Spring Security integrates with Spring MVC to propagate `SecurityContext` for `Callable` tasks managed by MVC's async mechanism. However, if the application submits work directly to its own executor, do not assume `SecurityContextHolder` automatically appears on the new thread.

### Custom Executors Must Propagate SecurityContext

Avoid writing:

```java
executor.submit(() -> {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
    // May be null or not the principal of the current request.
});
```

With Servlet's ThreadLocal-backed security context, wrap the executor:

```java
Executor delegate = Executors.newFixedThreadPool(4);
Executor securityAwareExecutor =
    new DelegatingSecurityContextExecutor(delegate);

securityAwareExecutor.execute(() -> {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
    processFor(authentication.getName());
});
```

`DelegatingSecurityContextExecutor` propagates the SecurityContext captured at submission time to the task. Manage the executor lifecycle and ensure tasks do not retain contexts longer than necessary. Never copy an Authentication into a static field or share a mutable SecurityContext across requests.

### DeferredResult and Self-Managed Callbacks

With `DeferredResult`, the application can complete the result from a callback running on another thread. If the callback needs access to Authentication, propagate the context using an executor/delegating wrapper or pass a verified business identifier by design. Never read ThreadLocal from an arbitrary thread and assume it belongs to the user who initiated the request.

If an async task only computes data without needing identity, there is no need to propagate the entire SecurityContext; pass only the minimal required data.

## 7. Testing Async with MockMvc

MockMvc provides `asyncDispatch` to continue verifying the result after an async request completes:

```java
@Configuration
class AsyncApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports/async")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@WebMvcTest(AsyncReportController.class)
@Import(AsyncApiSecurityConfig.class)
class AsyncSecurityMvcTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(username = "alice",
                  authorities = "SCOPE_reports.read")
    void asyncCallableKeepsAuthenticatedPrincipal() throws Exception {
        MvcResult result = mvc.perform(get("/api/reports/async"))
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(result))
            .andExpect(status().isOk())
            .andExpect(content().string("report for alice"));
    }
}
```

The test has two phases:

1. Send the initial request and assert `asyncStarted()`.
2. Use `asyncDispatch(result)` to re-dispatch once the result is ready, then assert the response.

This is an essential test to prove MVC async preserves identity through Spring Security integration. It does not replace tests for custom executors or self-managed application callbacks.

### Verifying Missing Authority Before Async Starts

If an endpoint requires a scope:

```java
@Test
@WithMockUser(username = "alice", authorities = "SCOPE_profile.read")
void missingReportScopeIsDeniedBeforeAsyncStarts() throws Exception {
    mvc.perform(get("/api/reports/async"))
       .andExpect(status().isForbidden());
}
```

Requests lacking authority must be rejected before the async task is launched. You can also verify that the service/executor was never invoked to prove the request produced no side effects.

## 8. Testing ERROR Dispatches and Direct Requests

MockMvc can build requests with a specific dispatcher type using a request post-processor:

```java
private static RequestPostProcessor dispatchAs(DispatcherType type) {
    return request -> {
        request.setDispatcherType(type);
        return request;
    };
}
```

Suppose the configuration is:

```java
http.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll());
```

Tests:

```java
@RestController
class ErrorDispatchFixtureController {
    @RequestMapping("/error")
    String error() {
        return "handled";
    }
}

@WebMvcTest(ErrorDispatchFixtureController.class)
@Import(AsyncApiSecurityConfig.class)
class ErrorDispatchAuthorizationTest {
    @Autowired MockMvc mvc;

    @Test
    void errorDispatchCanReachErrorHandler() throws Exception {
        mvc.perform(get("/error").with(dispatchAs(DispatcherType.ERROR)))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser
    void directRequestToErrorPathIsNotPublic() throws Exception {
        mvc.perform(get("/error").with(dispatchAs(DispatcherType.REQUEST)))
           .andExpect(status().isForbidden());
    }
}
```

The fixture above uses a minimal handler to isolate the dispatcher matcher; if the test context includes Spring Boot's default `BasicErrorController`, use a test setup that does not register a conflicting `/error` controller or test against the application's actual error endpoint. In a real application, the error response may be `4xx`/`5xx` matching the original error; what must be confirmed is that the error dispatch is not rejected by authorization while direct requests still follow normal policy.

**Important limitation:** MockMvc does not automatically reproduce every Servlet container error-dispatch behavior when a controller throws an exception. Calling `get("/error")` with dispatcher type `ERROR` tests matcher/authorization behavior for that dispatcher type. To verify that a real container dispatches automatically on exceptions or error statuses, add an integration test running an embedded server or suitable container.

### Testing FORWARD

MockMvc provides the `forward` request builder to simulate forwarding to a target. The `ForwardAuthorizationTest` example in section 5 checks an authenticated forward to preview and an `INCLUDE` to an admin fragment being denied. If the target has its own permissions, tests should verify the target/dispatcher rules rather than permitting every `FORWARD`. For real servlet/JSP includes, add an integration test running in a container.

## 9. Filter Registration Must Cover Dispatcher Types Needing Protection

Authorization rules run only if the Spring Security filter proxy is invoked for that dispatcher type. In a Servlet container, filter registrations have dispatcher-type mappings. If a filter is registered only for `REQUEST`, error/async/forward dispatches may not pass through the expected filter chain.

Therefore, when testing different dispatch types, verify:

- `DelegatingFilterProxy`/Spring Security filter registration includes the required dispatcher types.
- Servlet container or Spring Boot configuration does not unintentionally exclude `ERROR`/`ASYNC`.
- Custom filters have compatible dispatcher-type mappings.
- MockMvc tests are not treated as sole proof of filter registration on an embedded server.

Spring Boot and containers can provide different default registrations depending on version and configuration. When modifying registrations, test with an embedded server and real requests to confirm filters run on each dispatch.

## 10. WebFlux: No Servlet DispatcherType

WebFlux does not run on `HttpServletRequest`/`DispatcherServlet`. Consequently, Servlet concepts `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC` do not apply directly to Reactive.

In WebFlux:

- Requests pass through `WebFilter` and `SecurityWebFilterChain`.
- Exceptions are handled via `@ExceptionHandler`, `@ControllerAdvice`, or `WebExceptionHandler`.
- Asynchronous execution relies on `Mono`/`Flux` and Reactor pipelines.
- `SecurityContext` flows through the Reactor Context, accessed via `ReactiveSecurityContextHolder`.

Example:

```java
@EnableWebFluxSecurity
@Configuration
class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/reports/async")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class ReactiveReportController {
    @GetMapping("/api/reports/async")
    Mono<String> report() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName)
            .map(name -> "report for " + name);
    }
}
```

Never read ThreadLocal `SecurityContextHolder` inside a reactive pipeline. Thread switching in Reactor does not guarantee ThreadLocal retention; use Reactor Context or supported context propagation mechanisms.

### WebTestClient Testing Async and Exceptions

`WebTestClient` can test responses from a reactive pipeline:

```java
@WebFluxTest(ReactiveReportController.class)
@Import(ReactiveSecurityConfig.class)
class ReactiveReportSecurityTest {
    @Autowired WebTestClient client;

    @Test
    void authenticatedReaderCanGetAsyncReport() {
        client.mutateWith(mockUser("alice").authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")))
              .get().uri("/api/reports/async")
              .exchange()
              .expectStatus().isOk()
              .expectBody(String.class)
              .isEqualTo("report for alice");
    }

    @Test
    void missingScopeIsForbidden() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .get().uri("/api/reports/async")
              .exchange()
              .expectStatus().isForbidden();
    }
}
```

In Reactive, you do not call `asyncDispatch` like MockMvc. `WebTestClient` awaits publisher completion and inspects the response. If a test uses `mockJwt()` or `mockUser()`, it tests authorization with a simulated principal; real JWT decoders require separate integration tests.

## 11. Test Matrix by Dispatcher Type

For a Servlet application with per-dispatch policies, build a matrix:

| Dispatcher type | Principal | Target | Expectation | What to prove |
| --- | --- | --- | --- | --- |
| `REQUEST` | Anonymous | `/api/reports` | `401`/redirect | Initial request requires authentication |
| `REQUEST` | Reader | `/api/reports` | `200` | Has read scope |
| `REQUEST` | Regular user | `/admin/audit` | `403` | Missing admin role |
| `ERROR` | Anonymous/in-error | `/error` | Error handler runs | Error dispatch is not unintentionally blocked |
| `REQUEST` | Anonymous | `/error` | Per normal URL rules | Error path is not directly open |
| `FORWARD` | Authenticated user | Internal view | Per target policy | Not all forwards are permitted |
| `INCLUDE` | Authorized user | Fragment | Per include policy | Sensitive fragments are not exposed |
| `ASYNC` | Reader | Async endpoint | Successful response | SecurityContext propagates properly |
| `ASYNC` | User missing scope | Async endpoint | Denied | Task does not run when authority is missing |

This matrix is a template; applications not using JSP/includes or async endpoints can omit those rows. You do not need custom rules for every dispatcher type if existing path-based policies already satisfy requirements. What matters is knowing which dispatches the container uses and testing the flows your application actually relies on.

## 12. Common Bugs and How to Diagnose Them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Original exception happens yet client receives `403` | `ERROR` dispatch hits authorization fallback | Check `dispatcherTypeMatchers(ERROR)` and test error handler |
| Anonymous calling `/error` directly is also allowed | Opened `/error` path with `permitAll` | Separate tests for `REQUEST` and `ERROR` dispatchers |
| Forward to admin page succeeds without role | Permitted all `FORWARD` dispatches | Inspect targets and remove blanket permit rule |
| Async callable sees no Authentication | Task runs outside MVC async integration or on a custom executor | Use `DelegatingSecurityContextExecutor`/proper context propagation |
| Async test checks only the initial request | Missing `asyncDispatch` call | Assert response after async completes |
| MockMvc does not reproduce container error dispatch | MockMvc resolves exceptions via resolvers instead of real container dispatch | Add embedded-server integration test |
| WebFlux test uses ThreadLocal context | Mixing Servlet model with Reactor | Use `ReactiveSecurityContextHolder` |
| Dispatcher-type rule has no effect | Security filter proxy is not invoked for that dispatcher | Inspect filter registration and dispatcher-type mappings |

When investigating, record dispatcher type, method, URI, context path, principal, selected chain, and matching authorization rule. Never fix issues by applying `permitAll` to all error/forward/async dispatches before identifying which layer produced the response.

## 13. Practice: Protect Request, Error, and Async Flows

A reporting application has:

- `GET /api/reports/{id}`: requires `SCOPE_reports.read`.
- `GET /api/reports/async`: returns a result via `Callable`.
- Error page `/error`: permitted only for error dispatches.
- Preview page `/web/reports/preview`: forwards to an internal view.
- `/web/admin/**`: requires `ROLE_ADMIN`.

Complete these tasks:

1. Write authorization rules for normal requests, placing the `ERROR` dispatcher matcher before the fallback without broadly permitting `FORWARD`/`INCLUDE`/`ASYNC`.
2. Write anonymous and reader tests for the report endpoint.
3. Create an async controller returning `Callable`; verify `asyncStarted()` and `asyncDispatch(result)`, confirming the right principal is preserved.
4. Write an `ERROR` dispatch test to the error handler and a direct `REQUEST` test to `/error` to prove the two flows differ.
5. Test forwarding to the view; verify that an unprivileged user cannot use forward to read admin content.
6. If using a custom executor or `DeferredResult` callback, write a test proving context is intentionally propagated or the work does not rely on ThreadLocal.
7. Run an additional integration test on an embedded server to verify filter registration for `ERROR` and `ASYNC`.
8. If using WebFlux, write equivalent tests for `Mono`/`Flux`, exception handlers, and `ReactiveSecurityContextHolder`; never use Servlet `DispatcherType` in Reactive configuration.

**Completion criteria:** normal requests remain governed by method/path policies; error dispatches are not blocked to mask root errors, yet the error URL does not become public; forward/include never expose out-of-scope content; async preserves the right `SecurityContext`; filter registration is verified on a real server; and Reactive is tested via Reactor Context.
