# ExceptionTranslationFilter and the scope of translating errors to responses

In Spring Security Servlet, `ExceptionTranslationFilter` bridges **security exceptions** and **HTTP responses**. When a component *placed after it in the security filter chain* throws `AuthenticationException` or `AccessDeniedException`, this filter can delegate handling to `AuthenticationEntryPoint` or `AccessDeniedHandler`. However, it is **not a handler for every application exception**: `NullPointerException`, database errors, validation failures, exceptions already resolved by Spring MVC, errors thrown in filters running before it, or errors occurring after the response has committed all have different handling boundaries.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, using `spring-security-test` to verify authentication, authorization, and HTTP protection. The focus is **Servlet + MockMvc** applications, covering how to distinguish `401`, `403`, and business errors; how to position custom filters properly; and how to write tests that genuinely prove which component converted an exception into an HTTP response. The end of the lesson contrasts this with `ExceptionTranslationWebFilter` in Spring Security Reactive and `WebTestClient`.

## 1. The actual role of ExceptionTranslationFilter

In a typical Servlet security chain, the order relevant to this lesson can be pictured as:

```mermaid
flowchart TD
    A["HTTP Request"] --> B["SecurityFilterChain / authentication filters"]
    B --> C["AnonymousAuthenticationFilter"]
    C --> D["ExceptionTranslationFilter"]
    D --> E["Custom filter after ETF"]
    E --> F["AuthorizationFilter"]
    F --> G["DispatcherServlet / Controller"]
    G --> H["Response"]
    F -. "AccessDeniedException" .-> D
    E -. "AuthenticationException / AccessDeniedException" .-> D
    D --> I{"Which exception type?"}
    I -->|"AuthenticationException"| J["AuthenticationEntryPoint"]
    I -->|"AccessDeniedException, anonymous / remember-me"| J
    I -->|"AccessDeniedException, fully authenticated"| K["AccessDeniedHandler"]
    J --> L["Usually 401 or login redirect"]
    K --> M["Usually 403"]
```

The diagram depicts the **exception-handling path downstream of `ExceptionTranslationFilter`**; it does not mean every `401` in an application comes from this filter. For instance, `BasicAuthenticationFilter` or `BearerTokenAuthenticationFilter` can handle authentication errors directly inside the filter itself using its own entry point or failure handler. If the exception is handled there, it never reaches `ExceptionTranslationFilter`.

Two primary exception categories:

- `AuthenticationException`: indicates an **authentication** failure or a need for re-authentication; `ExceptionTranslationFilter` calls `AuthenticationEntryPoint.commence(...)` when receiving an exception within its catch scope.
- `AccessDeniedException`: indicates access is **not permitted**. If the request is anonymous or the trust resolver considers authentication insufficient, the filter can initiate authentication via `AuthenticationEntryPoint`. If the caller is fully authenticated yet lacks permissions, it calls `AccessDeniedHandler.handle(...)`.

**Important:** an `AccessDeniedException` does not mean HTTP `403` in every case. An **unauthenticated** user accessing a resource requiring login usually receives `401` (or a redirect) via the entry point; an **authenticated user lacking permission** usually receives `403` via the access denied handler.

### 1.1. Three components, three responsibilities

| Component | Responsibility | Example outcome |
| --- | --- | --- |
| `ExceptionTranslationFilter` | Catches security exceptions in the filter chain segment it wraps; selects the handling path | Delegates exception to entry point or denied handler |
| `AuthenticationEntryPoint` | Starts or requests an authentication flow when authentication is insufficient | `401` + `WWW-Authenticate`, or `302` to login page |
| `AccessDeniedHandler` | Handles cases where an authenticated caller is denied access | `403`, JSON error payload, or access-denied page |
| `HandlerExceptionResolver` / `@ControllerAdvice` | Handles exceptions at the Spring MVC layer | Business error JSON, validation error, appropriate `4xx/5xx` |
| Authentication filter before ETF | Can handle authentication errors itself without propagating to ETF | `401` from Bearer/Basic authentication entry point |

`ExceptionTranslationFilter` does not check passwords, verify JWT signatures, or decide whether business roles match. Those responsibilities belong to authentication providers, authorization managers, and other Spring Security components.

## 2. Exception scope: when can the filter catch it?

Consider a conceptual snippet:

```java
try {
    // Continue the filter chain downstream of ExceptionTranslationFilter.
    filterChain.doFilter(request, response);
} catch (Exception ex) {
    // Locate an appropriate AuthenticationException/AccessDeniedException
    // in the exception/cause chain and delegate to the matching handler.
}
```

This is only a **behavioral model**, not Spring Security's full source code. The filter analyzes the exception cause chain, checks response committed status, and coordinates with collaborators. The key takeaway is that **its scope is `filterChain.doFilter(...)` downstream of ETF**, not the entire HTTP pipeline.

### 2.1. When can it delegate to the entry point / denied handler?

| Scenario | Can ETF handle it? | Reason |
| --- | --- | --- |
| `AuthorizationFilter` after ETF throws `AccessDeniedException` | Yes | Exception unwinds back through ETF |
| Custom filter **after** ETF throws `BadCredentialsException` | Yes | `BadCredentialsException` is an `AuthenticationException` |
| Custom filter **after** ETF throws `AccessDeniedException` | Yes | Matching exception type and inside scope |
| Custom filter **before** ETF throws an exception | Not via that chain's ETF | ETF has not been entered to wrap that filter |
| `BasicAuthenticationFilter` before ETF handles login error itself | Does not need ETF | Authentication filter has its own entry point / failure path |
| Controller throws business exception handled by `@ControllerAdvice` | Normally no | MVC converts the exception into a response before returning to filters |
| Controller throws `AccessDeniedException` unhandled by MVC | Possibly | If the exception propagates back out to the filter chain and response is uncommitted |
| Controller throws unhandled `IllegalStateException` | Not translated by ETF | Not one of the two target security exception types |
| Exception occurs after response is committed | Cannot safely replace response | Headers/status/body may already have been sent to client |
| Exception in async work detached from the request | Not guaranteed | No longer inside the invocation/filter chain wrapped by ETF |

**Do not infer from exception class name alone.** Where `AccessDeniedException` is thrown, whether an `@ExceptionHandler` intercepts it first, and whether the response is committed all determine the handling path.

### 2.2. AccessDeniedException in controllers or method security

With `@PreAuthorize` on a service, an `AccessDeniedException` may be thrown during a controller call. In a Servlet application, if that exception is not caught by Spring MVC or another exception resolver and continues unwinding through the filter chain, `ExceptionTranslationFilter` can catch it. However, a `@RestControllerAdvice` or `HandlerExceptionResolver` might handle the exception first.

Therefore, do not claim that **every** `@PreAuthorize` failure is translated to `403` by ETF. Write HTTP tests against the real configuration, checking both body/headers and where the response was produced.

### 2.3. Committed responses

If the application has already called `flushBuffer()`, written body/headers to the client, or begun streaming a response, changing the response to `401/403` may no longer be possible. `ExceptionTranslationFilter` checks this and may rethrow instead of calling the entry point or denied handler to overwrite the response.

Hence, custom filters and controllers must never write part of a response and then throw `AccessDeniedException` expecting the framework to "roll back" and emit a `403` JSON body. Perform authentication and authorization **before writing output** and before irreversible side effects.

## 3. Building a Servlet app to observe which component handles errors

The example uses Java 17+, Spring Boot, Spring MVC, Spring Security, and `spring-security-test`. Snippets omit `package` and `import` statements to keep the design clear. The classes below belong to a package scanned by Spring Boot.

Basic Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Minimal controller definition:

```java
@RestController
class ApiController {

    @GetMapping("/api/protected")
    Map<String, String> protectedResource() {
        return Map.of("result", "visible");
    }

    @GetMapping("/api/business-error")
    Map<String, String> businessError() {
        throw new IllegalStateException("Report service unavailable");
    }
}
```

The first endpoint will be protected by Spring Security with authority `SCOPE_reports.read`. The second illustrates a **business exception** handled by Spring MVC rather than authentication/authorization error handling.

### 3.1. Custom filter intentionally throwing errors

Create a filter simulating a custom security mechanism. When the request carries `X-Demo-Reject: auth`, the filter throws `BadCredentialsException`; with `X-Demo-Reject: access`, it throws `AccessDeniedException`:

```java
final class DemoRejectingFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String requestPath = request.getRequestURI()
            .substring(request.getContextPath().length());

        if (!"/api/protected".equals(requestPath)) {
            chain.doFilter(request, response);
            return;
        }

        String kind = request.getHeader("X-Demo-Reject");

        if ("auth".equals(kind)) {
            throw new BadCredentialsException("Simulated auth rejection");
        }

        if ("access".equals(kind)) {
            throw new AccessDeniedException("Simulated access rejection");
        }

        if ("other".equals(kind)) {
            throw new IllegalStateException("Not a security exception");
        }

        chain.doFilter(request, response);
    }
}
```

This filter is strictly for **observing ETF behavior in tests**, not a recommended pattern for production authentication. A real authentication filter typically uses an `AuthenticationManager`, credential parsing, success/failure handlers, and Spring Security's standard filter order.

### 3.2. SecurityFilterChain with distinct entry point and denied handler

Choose two distinct responses and tag them with an `X-Handled-By` header so tests prove the exact handling branch.

```java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/protected")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().authenticated()
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((request, response, ex) ->
                    writeError(
                        response,
                        HttpServletResponse.SC_UNAUTHORIZED,
                        "authentication_required",
                        "entry-point"
                    )
                )
                .accessDeniedHandler((request, response, ex) ->
                    writeError(
                        response,
                        HttpServletResponse.SC_FORBIDDEN,
                        "access_denied",
                        "access-denied-handler"
                    )
                )
            )
            // Demo API does not save unauthenticated requests in session.
            .requestCache(cache ->
                cache.requestCache(new NullRequestCache())
            )
            // Place after ETF so ETF wraps this filter's doFilter call.
            .addFilterAfter(
                new DemoRejectingFilter(),
                ExceptionTranslationFilter.class
            )
            .build();
    }

    private static void writeError(
            HttpServletResponse response,
            int status,
            String error,
            String handledBy) throws IOException {

        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setHeader("X-Handled-By", handledBy);
        response.getWriter().write("{\"error\":\"" + error + "\"}");
    }
}
```

The configuration above uses a custom JSON entry point and handler for illustration. In a production API, pick an entry point matching your real authentication mechanism (such as `BearerTokenAuthenticationEntryPoint` or an HTTP Basic entry point), return protocol-appropriate `WWW-Authenticate` challenges, and avoid leaking internal exception details. Do not treat this JSON demo as a complete template for every authentication style.

**Why `addFilterAfter(..., ExceptionTranslationFilter.class)`?** The simulated filter must run *after* ETF to let exceptions unwind back into ETF. In Spring Security's default order, `AuthorizationFilter` also sits after ETF. When building real custom filters, order also depends on responsibility: do not arbitrarily move a login or token-reading filter after ETF just to make a test pass.

**Do not register `DemoRejectingFilter` as a global Servlet `@Component`/`@Bean Filter`** at the same time as `http.addFilterAfter(...)`. Spring Boot can auto-register Servlet filter beans on the container, causing it to execute twice or run **outside** `springSecurityFilterChain`, leading to false conclusions about filter position.

### 3.3. Separating MVC errors with @RestControllerAdvice

An `IllegalStateException` from a controller can be handled by MVC **without going through the entry point or denied handler**:

```java
@RestControllerAdvice
class ApiErrorAdvice {

    @ExceptionHandler(IllegalStateException.class)
    ResponseEntity<Map<String, String>> businessFailure(
            IllegalStateException ex) {

        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(Map.of("error", "business_unavailable"));
    }
}
```

This example intentionally maps the simulated business failure to HTTP `503`. A real application must design exception mappings around its domain; do not mechanically turn every `IllegalStateException` into `503`.

## 4. Testing 401/403 through the right handling path with MockMvc

The test setup boots the full Spring Security filter chain:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ExceptionTranslationMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousUserIsSentToAuthenticationEntryPoint() throws Exception {
        mvc.perform(get("/api/protected"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "X-Handled-By", "entry-point"
            ))
            .andExpect(jsonPath("$.error")
                .value("authentication_required"));
    }

    @Test
    @WithMockUser(authorities = "SCOPE_other.read")
    void authenticatedUserWithoutAuthorityGets403() throws Exception {
        mvc.perform(get("/api/protected"))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                "X-Handled-By", "access-denied-handler"
            ))
            .andExpect(jsonPath("$.error")
                .value("access_denied"));
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void userWithAuthorityCanProceed() throws Exception {
        mvc.perform(get("/api/protected"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.result").value("visible"))
            .andExpect(header().doesNotExist("X-Handled-By"));
    }
}
```

In this example, `@WithMockUser` comes from `org.springframework.security.test.context.support.WithMockUser`. It supplies a mocked `Authentication` for tests; the goal is testing **authorization and exception mapping**, not verifying real passwords. A real `UserDetailsService` is not needed to run these three cases.

Together, these three tests provide stronger evidence than a standalone `status().isForbidden()` assertion:

- Without authentication, `AuthorizationFilter` denies and ETF routes to the **entry point**.
- With authentication but the wrong authority, ETF routes to the **access denied handler**.
- With authentication and the right authority, the request reaches the controller without entering error handlers.

### 4.1. Custom filter after ETF throws AuthenticationException

Add a test:

```java
@Test
@WithMockUser(authorities = "SCOPE_reports.read")
void downstreamAuthenticationExceptionUsesEntryPoint() throws Exception {
    mvc.perform(get("/api/protected")
            .header("X-Demo-Reject", "auth"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "X-Handled-By", "entry-point"
        ))
        .andExpect(jsonPath("$.error")
            .value("authentication_required"));
}
```

This test is necessary not only to prove normal `AuthorizationFilter` handling works, but also to verify that **the custom filter is placed properly after ETF** and its exception reaches the entry point.

Note that even though `@WithMockUser` authenticated Alice, an `AuthenticationException` raised after ETF still signals an error requiring authentication; thus the entry point can return `401`. Never assume that once "a user exists", every exception turns into `403`.

### 4.2. Custom filter after ETF throws AccessDeniedException

```java
@Test
@WithMockUser(authorities = "SCOPE_reports.read")
void downstreamAccessDeniedExceptionUsesHandler() throws Exception {
    mvc.perform(get("/api/protected")
            .header("X-Demo-Reject", "access"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "X-Handled-By", "access-denied-handler"
        ))
        .andExpect(jsonPath("$.error")
            .value("access_denied"));
}
```

The caller satisfies `AuthorizationFilter` yet the custom filter intentionally denies access. Because authentication is full, ETF selects the denied handler. This test proves **access errors from a custom filter after ETF** are handled, not just `hasAuthority(...)` rules.

To test the `AccessDeniedException` branch **when the caller is anonymous**, add:

```java
@Test
void anonymousAccessDeniedExceptionStartsAuthentication()
        throws Exception {

    mvc.perform(get("/api/protected")
            .header("X-Demo-Reject", "access"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string("X-Handled-By", "entry-point"));
}
```

This case highlights `AuthenticationTrustResolver` logic: the exact same `AccessDeniedException` leads to different responses depending on authentication state.

### 4.3. Business error handled by MVC rather than ETF

```java
@Test
@WithMockUser(authorities = "SCOPE_reports.read")
void businessExceptionIsHandledByMvcAdvice() throws Exception {
    mvc.perform(get("/api/business-error"))
        .andExpect(status().isServiceUnavailable())
        .andExpect(jsonPath("$.error")
            .value("business_unavailable"))
        .andExpect(header().doesNotExist("X-Handled-By"));
}
```

If the test returns `503` from `ApiErrorAdvice` with no entry-point/handler header, that is evidence the business exception was handled along MVC's own path. Without an `@ExceptionHandler`, the exception may propagate to the container/test harness or another error mechanism; do **not** assume ETF produces a standard `500` JSON response.

## 5. Custom filter placement determines who sees exceptions

A common mistake is registering a token-processing filter like this:

```java
http.addFilterBefore(
    new CustomAuthenticationFilter(),
    UsernamePasswordAuthenticationFilter.class
);
```

A position before `UsernamePasswordAuthenticationFilter` typically also sits **before** `ExceptionTranslationFilter` in the default order. If `CustomAuthenticationFilter` throws `BadCredentialsException` without catching it, ETF cannot handle an exception thrown by an earlier filter, because ETF has not even been entered yet.

**Appropriate designs** depend on the mechanism:

1. Let authentication filters **handle failures themselves** via an appropriate `AuthenticationFailureHandler` or `AuthenticationEntryPoint`, then terminate the response.
2. Use built-in filters/framework components such as `BearerTokenAuthenticationFilter`, `BasicAuthenticationFilter`, or `AuthenticationFilter` along with Spring Security's extension points.
3. When building a filter *strictly for authorization checks* placed after ETF, it can throw `AccessDeniedException` for ETF to handle—provided the response has not committed and the filter genuinely sits inside the chain wrapped by ETF.

Do not blindly move a custom authentication filter after ETF just to "turn a 500 into a 401", because doing so can alter authentication ordering, anonymous handling, request caching, and authorization. Understand the **filter's role** before choosing its placement.

### 5.1. Global filters outside the Spring Security chain

Spring Boot can register a `Filter` bean as a Servlet container filter. That filter may execute *outside* the `FilterChainProxy` managed by Spring Security. If it throws an exception before calling `springSecurityFilterChain`, ETF cannot wrap it.

To verify:

- Register the filter only once and decide whether it belongs to the **Servlet container** or the **Spring Security chain**.
- For filters participating in Spring Security, add them to `HttpSecurity` at the desired position.
- When injecting a Filter bean into the security chain without letting Boot auto-register it in the container, configure a `FilterRegistrationBean` to disable container-level registration.
- Write a test causing the filter to throw `AuthenticationException` or `AccessDeniedException`, verifying whether the entry point / handler is invoked. A status assertion alone is insufficient.

A `500` error from a filter positioned before ETF does not prove Spring Security ignores security exceptions; it may simply reflect a **wrong assumption about exception-catching scope**.

### 5.2. Multiple SecurityFilterChains coexisting

Spring Security allows multiple `SecurityFilterChain` beans selected by request matcher and priority order. If you add `DemoRejectingFilter` to the `/api/**` chain while a request actually matches another chain, the custom filter will not run. Tests should use URLs matching the target matcher and, where needed, verify the other chain's behavior.

In our example, `securityMatcher("/api/**")` restricts the chain. Requests outside `/api/**` cannot be used to conclude whether the filter was installed properly.

## 6. RequestCache, entry points, and login redirects

When ETF decides to initiate authentication, it can save the original request via `RequestCache` before calling `AuthenticationEntryPoint`. With form login, saving the request lets users return to their intended URL after logging in; the entry point may return a **redirect** rather than `401`.

In stateless APIs, accidentally creating an HTTP session just to cache a request is usually undesirable. The Section 3 example uses:

```java
.requestCache(cache ->
    cache.requestCache(new NullRequestCache())
)
```

This disables saving requests for the authentication entry point in the demo chain. Do not assume ETF always creates a session; behavior depends on the configured request cache and session policy.

### 6.1. 401 is not always identical

| Authentication mechanism | Typical `AuthenticationEntryPoint` | Response format |
| --- | --- | --- |
| HTTP Basic | `BasicAuthenticationEntryPoint` | `401` and `WWW-Authenticate: Basic ...` |
| OAuth2 Resource Server Bearer | `BearerTokenAuthenticationEntryPoint` | `401` with appropriate Bearer challenge |
| Form login | `LoginUrlAuthenticationEntryPoint` | Redirect to login page |
| Custom API | Application-defined entry point | `401`/JSON body per contract and appropriate challenge |
| Denied handler for authenticated caller | `AccessDeniedHandler` | Typically `403`, without restarting login |

Do not hardcode `401` assertions for a form-login app if the real design returns `302`. Conversely, do not expect an HTML login page as the default behavior of a REST API accepting only Bearer tokens. Choose assertions based on the **configured entry point**.

### 6.2. Keep security internals out of response bodies

A custom `AuthenticationEntryPoint` can inspect `authException.getMessage()`, yet it must not return messages containing tokens, internal user lookup details, or stack traces to clients. The sample JSON in this lesson returns only a stable error code:

```json
{"error":"authentication_required"}
```

Similarly, a denied handler may log details internally for security analysis, while the response sent to the caller should contain only what is necessary to communicate denied access.

## 7. Exceptions in Spring MVC vs. exceptions in the filter chain

Spring MVC has its own exception handling via `HandlerExceptionResolver` and `@ControllerAdvice`. A controller exception can be converted into a response by a resolver before unwinding to the filters.

Example:

```java
@RestControllerAdvice
class ValidationAdvice {

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<Map<String, String>> invalidInput(
            IllegalArgumentException ex) {

        return ResponseEntity
            .badRequest()
            .body(Map.of("error", "invalid_input"));
    }
}
```

If a controller throws `IllegalArgumentException` and this advice handles it, MVC produces `400`. ETF does not turn it into `401` or `403`, because it is not a security exception under ETF's responsibility.

For `AccessDeniedException` thrown by a service beneath a controller, note one caveat: if a custom controller advice catches overly broadly such as `@ExceptionHandler(Exception.class)` and returns `500`, it can **swallow** security exceptions instead of letting Spring Security handle them as intended. When designing global exception handlers, ensure security exceptions are resolved by the proper mechanism rather than turning authorization denials into service errors.

Do not use `@RestControllerAdvice` to arbitrarily "patch" errors thrown by a custom filter running before ETF. Exceptions thrown in filters **before `DispatcherServlet`** do not pass through MVC's exception handlers the way controller exceptions do; filters must handle errors properly at the filter layer or via an appropriate entry point.

## 8. Writing stronger tests than status-only assertions

When testing a custom filter mechanism, observe multiple signals:

| Assertion | What it proves |
| --- | --- |
| `status().isUnauthorized()` | HTTP response is `401` |
| Header `X-Handled-By=entry-point` in the example | The test-configured entry point was invoked |
| Header `X-Handled-By=access-denied-handler` | The denied handler was invoked |
| JSON body `$.error` | Error message contract is preserved |
| Mock controller/service with `verifyNoInteractions(...)` | Request was rejected before business execution |
| Valid request `200` and service invoked | Chain does not block authorized users by mistake |
| Request to another chain does not trigger demo filter | Matchers/ordering behave as designed |
| Filter throws `IllegalStateException` without ETF producing security JSON | ETF does not catch every exception type |

You can use `@MockitoBean` to mock a real service inside a controller test and verify the service is never called on rejection. However, if your goal includes testing method security on the service itself, do not mock away the `@PreAuthorize` target; in that case load the real proxied service or write a matching integration test.

### 8.1. Distinguishing authentication helpers from real authentication paths

`@WithMockUser`, `user("alice")`, `jwt()`, and `opaqueToken()` from `spring-security-test` create fake authentications to test authorization. That fits our ETF lesson: we choose anonymous vs. authenticated context and verify which handler runs.

However, those helpers **do not prove** real Basic passwords, JWT signatures, or opaque token introspection. To verify that Spring Security actually rejects an invalid Bearer token, send `Authorization: Bearer ...` and use a real decoder/introspector or a mock strictly at the verification boundary.

In particular, `BearerTokenAuthenticationFilter` and `BasicAuthenticationFilter` can handle authentication errors themselves. A `401` test from an invalid token **does not automatically prove** ETF called the entry point; verify the actual execution path rather than attributing responsibility to ETF from status alone.

### 8.2. When constructing MockMvc manually

`@SpringBootTest` + `@AutoConfigureMockMvc` in the example loads Spring Security filters per configuration. When building manually from `WebApplicationContext`, include:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Do not use `@AutoConfigureMockMvc(addFilters = false)` when verifying ETF: doing so disables the very filter chain you need to observe. `MockMvcBuilders.standaloneSetup(controller)` also does not automatically include the full production security chain.

## 9. Subtle scenarios worth verifying further

### 9.1. AccessDeniedException in the cause chain

A security exception may be wrapped inside another exception by a downstream component. ETF inspects the cause chain to find relevant security exceptions to handle. Still, do not assume it unwraps every arbitrary wrapper, especially when output has been written or another resolver intercepts first.

If your application has a custom filter wrapping `AccessDeniedException`, send requests in tests against the real filter chain and exception handlers instead of unit testing only the wrapper class.

### 9.2. Streaming responses and writing body before authorization

With Servlet async, streaming, or Server-Sent Events, errors occurring after the response begins may no longer be convertible into `401/403`. Tests should explicitly verify that authentication and authorization occur **before** emitting sensitive data. When using `StreamingResponseBody`, async dispatches, or background tasks, add integration tests over real transport; basic MockMvc tests may not reflect commit timing.

### 9.3. Custom access denied responses missing expected details

An API may require `ProblemDetail`/RFC 9457 payloads or a shared JSON schema. Handlers must stay consistent across `status`, `Content-Type`, `WWW-Authenticate` (when required by an auth challenge), and other headers. ETF only selects the handler; **response content is the handler/entry point's responsibility**.

The sample JSON body in this lesson does not follow Problem Details; in production, consider a unified error format and keep stack traces hidden from clients.

### 9.4. Do not use AccessDeniedException for business errors

A service reporting "out of stock", "report not ready", or "resource does not exist" should not throw `AccessDeniedException` just to obtain a `403` status. Classify business errors and use `@ControllerAdvice` or an appropriate exception resolver. `AccessDeniedException` represents a security decision, not a generic bad request.

### 9.5. Do not let entry points/handlers throw after writing the response

If a custom handler writes error JSON and then throws another exception, the client may receive a partial response or a container-generated error. Tests should assert a complete body, `Content-Type`, and no unhandled exception in the test runner. Keep handlers simple, idempotent within their invocation scope, and free of leaked tokens or passwords.

## 10. Reactive counterpart: ExceptionTranslationWebFilter

**WebFlux does not use Servlet `ExceptionTranslationFilter`.** Its counterpart is `ExceptionTranslationWebFilter` in Spring Security Reactive's web filter chain. It works with `Mono<Void>`, `ServerAuthenticationEntryPoint`, and `ServerAccessDeniedHandler`.

An illustrative configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveApiSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/reactive-protected")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((exchange, ex) -> {
                    exchange.getResponse()
                        .setStatusCode(HttpStatus.UNAUTHORIZED);
                    return exchange.getResponse().setComplete();
                })
                .accessDeniedHandler((exchange, ex) -> {
                    exchange.getResponse()
                        .setStatusCode(HttpStatus.FORBIDDEN);
                    return exchange.getResponse().setComplete();
                })
            )
            .build();
    }
}

@RestController
class ReactiveApiController {

    @GetMapping("/api/reactive-protected")
    Mono<String> secured() {
        return Mono.just("reactive-visible");
    }
}
```

With `WebTestClient` wired to Spring Security:

```java
@WebFluxTest(controllers = ReactiveApiController.class)
@Import(ReactiveApiSecurityConfig.class)
class ReactiveExceptionMappingTest {

    @Autowired WebTestClient client;

    @Test
    void anonymousGets401() {
        client.get()
            .uri("/api/reactive-protected")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedWithoutScopeGets403() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("SCOPE_inventory.read")
            ))
            .get()
            .uri("/api/reactive-protected")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void authorizedUserGets200() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            ))
            .get()
            .uri("/api/reactive-protected")
            .exchange()
            .expectStatus().isOk();
    }
}
```

If a project constructs `WebTestClient.bindToApplicationContext(context)` manually, apply `.apply(springSecurity())` so security test mutators work. `mockUser()` simulates an identity in Reactor Context; it does not verify real Basic/JWT/opaque tokens.

**Key thing to remember:** Reactor error signals, filter ordering, and response commit timing also govern exception translation in WebFlux. An exception inside a publisher caught by `onErrorResume` or `@ExceptionHandler` before reaching the security handler will no longer be resolved by `ExceptionTranslationWebFilter`. Never import Servlet's `ExceptionTranslationFilter` into WebFlux configuration.

## 11. Checklist for diagnosing an unexpected 401/403

When someone asks "why did Spring Security return 401/403?", check in order:

1. Which **`SecurityFilterChain`** matched the request? Did a `securityMatcher` or `@Order` pick a different chain?
2. Did the failure originate in **authentication** or **authorization**? Is the exception `AuthenticationException`, `AccessDeniedException`, or something else?
3. Does the throwing filter sit **before or after `ExceptionTranslationFilter`**? Does it catch errors itself or invoke a failure handler?
4. If `AccessDeniedException`, is the caller anonymous, remember-me, or fully authenticated per `AuthenticationTrustResolver`?
5. Was the response produced by **`AuthenticationEntryPoint`**, **`AccessDeniedHandler`**, an authentication filter, or **`HandlerExceptionResolver`**?
6. Was the response already **committed** before the exception was thrown?
7. Did `@WithMockUser` or `jwt()` in the test bypass the real authentication mechanism you meant to verify?
8. Did request cache, session, challenge headers, or redirects behave unexpectedly?
9. Did the test assert **status, headers, body, and that controllers/services did not run**?
10. When switching to WebFlux, did you properly switch to `ExceptionTranslationWebFilter` and `SecurityWebFilterChain`?

These questions separate configuration errors, wrong filter placement, valid authentication lacking permissions, and business exceptions outside ETF's scope.

## 12. Practice exercises

1. Create `ApiController`, `ApiSecurityConfig`, `DemoRejectingFilter`, and `ApiErrorAdvice` as in Section 3.
2. Write an anonymous test calling `/api/protected`, expecting `401` with header `X-Handled-By: entry-point`.
3. Use `@WithMockUser(authorities="SCOPE_other.read")`, expecting `403` with header `X-Handled-By: access-denied-handler`.
4. Use `@WithMockUser(authorities="SCOPE_reports.read")`, expecting `200` and JSON `result=visible`.
5. With an authorized user, send `X-Demo-Reject: auth` and `X-Demo-Reject: access`, confirming the entry point and denied handler run respectively. Add an anonymous + `access` case to see how the same exception can lead to the entry point.
6. Call `/api/business-error` with a valid user, confirming `503` from `@RestControllerAdvice` with no `X-Handled-By` header.
7. Temporarily move the demo filter **before** ETF on a test branch, observe the difference, and explain why ETF cannot automatically be expected to catch that exception. Restore configuration afterward.
8. Write a WebFlux variant using `ExceptionTranslationWebFilter`/`WebTestClient`; test the three `200/401/403` cases.

Summary matrix:

| Caller | Exception or cause | Handled where in sample config | Outcome |
| --- | --- | --- | --- |
| Anonymous | Missing authentication for protected resource | ETF → Entry point | `401` |
| Authenticated, wrong scope | `AccessDeniedException` from authorization | ETF → Denied handler | `403` |
| Authenticated, right scope | No error | Controller | `200` |
| Authenticated, custom filter throws `BadCredentialsException` after ETF | `AuthenticationException` | ETF → Entry point | `401` |
| Authenticated, custom filter throws `AccessDeniedException` after ETF | `AccessDeniedException` | ETF → Denied handler | `403` |
| Anonymous, custom filter throws `AccessDeniedException` after ETF | `AccessDeniedException` + trust resolver | ETF → Entry point | `401` |
| Authenticated, controller throws `IllegalStateException` | Business error with MVC advice | `@RestControllerAdvice` | `503` |
| Custom filter before ETF throws exception | Outside ETF's catch scope | Filter/container/other error handling | Cannot assume `401/403` |

**Completion criteria:** you can explain why `ExceptionTranslationFilter` turns certain exceptions into authentication/authorization responses yet **not every application exception**. In tests, you can prove the right entry point or denied handler executed rather than relying on HTTP status codes alone, while recognizing the differences between Spring Security Servlet and Reactive.

## References

- [Spring Security — ExceptionTranslationFilter](https://docs.spring.io/spring-security/reference/servlet/architecture.html#servlet-exceptiontranslationfilter): filter role and authentication/authorization exception logic.
- [Spring Security — Architecture (Servlet)](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, filter ordering, and multiple security chains.
- [Spring Security — Handling Security Exceptions](https://docs.spring.io/spring-security/reference/servlet/architecture.html#servlet-exceptiontranslationfilter): `AuthenticationEntryPoint`, `AccessDeniedHandler`, and request cache.
- [Spring Security — MockMvc Security Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): `springSecurity()`, `@WithMockUser`, and request post-processors.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and `ServerHttpSecurity`.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
