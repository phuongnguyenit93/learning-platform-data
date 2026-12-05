# Verifying single chain invocation or conditional short-circuiting

A custom filter might inspect the right header or token yet still cause the system to behave incorrectly: **forgetting to call the chain on allowed requests**, **calling the chain twice**, or **returning an error while still letting downstream execute**. These bugs are more dangerous than a wrong HTTP status alone, because downstream controllers, transactions, or write operations could execute repeatedly.

In the **Custom Filters and Mechanisms** chapter of **SPRING_SECURITY_TESTING**, we verify real authentication, authorization, and HTTP protection using `spring-security-test` on **Servlet** and **Reactive**. You use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC to isolate allowed and denied branches. This lesson focuses on **measuring evidence of forwarding vs. stopping the chain** rather than checking status codes alone.

## 1. Three-branch contract of a filter

| Branch | Condition | Behavior | Next chain call count |
|---|---|---|---:|
| Continue | Request matches scope and is valid | Forward request to next filter/handler | **1** |
| Stop | Request matches scope but violates condition | Write error response and terminate | **0** |
| Out of scope | Filter does not apply to this request | Skip custom logic but still forward | **1** |

Here, **1 time** means the number of times **the current filter calls the next chain method during a single invocation**. It does not mean the whole application has only one filter, or that a single HTTP request cannot go through multiple dispatches.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Custom filter"]
    B --> C{"In filter scope?"}
    C -->|"No"| F["Call chain exactly once"]
    C -->|"Yes"| D{"Valid condition?"}
    D -->|"Yes"| F
    D -->|"No"| E["Write error and terminate"]
    E --> G["Chain calls = 0"]
    F --> H["Downstream Security filters / Controller"]
```

Running example: endpoint `GET /api/critical` requires a non-blank `X-Request-Id` header. Endpoint `/api/public` does not require this header. When the header is missing on the critical path, the filter returns `400 Bad Request`. This is **request data validation**, not an identity verification mechanism: a client can set `X-Request-Id` arbitrarily, so **never use this header in place of authentication/authorization**.

### Differences between Servlet and WebFlux

| Criterion | Servlet | Reactive WebFlux |
|---|---|---|
| Interface | `Filter`/`OncePerRequestFilter` | `WebFilter` |
| Continuation method | `FilterChain.doFilter(request, response)` | `WebFilterChain.filter(exchange)` |
| Return type | `void`, continues on the Servlet call stack | `Mono<Void>`, representing asynchronous completion |
| Stop | Write error, `return`, do not call `doFilter` | Return publisher completing the response, do not call `chain.filter` |
| Unit testing | `MockHttpServletRequest` + Mockito | `MockServerWebExchange` + `StepVerifier` + Mockito |
| HTTP testing | `MockMvc` | `WebTestClient` |
| Specific pitfalls | Async/error dispatches; duplicate filter registration | Single method call but downstream publisher subscribed multiple times |

## 2. Servlet: a filter with two clear branches

With Spring Security on Servlet, you can extend `OncePerRequestFilter`. Example:

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.util.StringUtils;
import org.springframework.web.filter.OncePerRequestFilter;

final class RequiredRequestIdFilter extends OncePerRequestFilter {

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String uri = request.getRequestURI();
        String contextPath = request.getContextPath();
        String path = uri.substring(contextPath.length());
        return !"/api/critical".equals(path);
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String requestId = request.getHeader("X-Request-Id");
        if (!StringUtils.hasText(requestId)) {
            response.sendError(
                HttpServletResponse.SC_BAD_REQUEST,
                "X-Request-Id is required");
            return; // Do not let downstream execute.
        }

        filterChain.doFilter(request, response); // Exactly once.
    }
}
```

`shouldNotFilter` is the hook for selecting filter scope. When a request does not match `/api/critical`, Spring skips `doFilterInternal` while still letting the request proceed. Computing the path from `contextPath` suits this illustration; in real applications, account for Servlet mappings, URL encoding, and request matchers if policies are complex.

Points to remember:

1. **Missing or blank header:** call `sendError(...)` and `return` immediately, without calling `doFilter`.
2. **Valid header:** exactly one call to `filterChain.doFilter(...)`.
3. **Unmatched path:** the filter skips header checks and lets the request continue.
4. **Downstream error:** do not call `doFilter` again; let the appropriate exception-handling mechanism act.

## 3. Servlet unit tests: counting doFilter calls

Do not assert only 200/400 responses. A 200 response can come from the filter itself without the controller running, and a 400 response can be written **after the controller has already been invoked**.

Create unit tests with Spring Mock Servlet and Mockito:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;

class RequiredRequestIdFilterTest {

    private final RequiredRequestIdFilter filter =
            new RequiredRequestIdFilter();

    private static MockHttpServletRequest criticalRequest() {
        return new MockHttpServletRequest("GET", "/api/critical");
    }

    @Test
    void validRequestContinuesExactlyOnce() throws Exception {
        var request = criticalRequest();
        request.addHeader("X-Request-Id", "req-1");
        var response = new MockHttpServletResponse();
        FilterChain chain = mock(FilterChain.class);

        filter.doFilter(request, response, chain);

        verify(chain, times(1))
                .doFilter(same(request), same(response));
        verifyNoMoreInteractions(chain);
        assertThat(response.getStatus()).isEqualTo(200);
    }

    @Test
    void missingHeaderStopsWithoutCallingChain() throws Exception {
        var request = criticalRequest();
        var response = new MockHttpServletResponse();
        FilterChain chain = mock(FilterChain.class);

        filter.doFilter(request, response, chain);

        assertThat(response.getStatus()).isEqualTo(400);
        verifyNoInteractions(chain);
    }

    @Test
    void whitespaceOnlyHeaderAlsoStops() throws Exception {
        var request = criticalRequest();
        request.addHeader("X-Request-Id", "  ");
        var response = new MockHttpServletResponse();
        FilterChain chain = mock(FilterChain.class);

        filter.doFilter(request, response, chain);

        assertThat(response.getStatus()).isEqualTo(400);
        verifyNoInteractions(chain);
    }

    @Test
    void outsideScopeContinuesWithoutHeader() throws Exception {
        var request = new MockHttpServletRequest(
                "GET", "/api/public");
        var response = new MockHttpServletResponse();
        FilterChain chain = mock(FilterChain.class);

        filter.doFilter(request, response, chain);

        verify(chain, times(1))
                .doFilter(same(request), same(response));
        verifyNoMoreInteractions(chain);
    }
}
```

These independent assertions verify:

- `verify(chain, times(1)).doFilter(...)`: forwarded **exactly once**.
- `verifyNoMoreInteractions(chain)`: no other calls made to the mock chain.
- `verifyNoInteractions(chain)`: stopped **before all downstream filters**.
- `response.getStatus()`: HTTP outcome matches policy.

`same(request)`/`same(response)` works when the filter does not wrap the request/response. If a legitimate filter uses a wrapper to transform bodies or headers, capture arguments with `ArgumentCaptor` and inspect the wrapper's contents instead of requiring identical object references.

### When the chain throws an error

If downstream throws an exception, the filter must let the error be handled properly instead of silently retrying:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;

@Test
void downstreamErrorDoesNotRetryChain() throws Exception {
    var request = criticalRequest();
    request.addHeader("X-Request-Id", "req-2");
    var response = new MockHttpServletResponse();
    FilterChain chain = mock(FilterChain.class);

    doThrow(new ServletException("downstream failed"))
            .when(chain)
            .doFilter(same(request), same(response));

    assertThrows(ServletException.class,
        () -> filter.doFilter(request, response, chain));

    verify(chain, times(1))
            .doFilter(same(request), same(response));
}
```

This is a method **added to the test class above**, reusing the `criticalRequest()` helper. It does not assert that the whole HTTP app returns 500; mapping exceptions to HTTP responses depends on integration-level error handling.

## 4. Common Servlet mistakes even when using OncePerRequestFilter

Example of calling the chain twice:

```java
// WRONG: valid request is forwarded twice.
if (valid) {
    filterChain.doFilter(request, response);
}
filterChain.doFilter(request, response);
```

Example of failing to stop after sending an error:

```java
// WRONG: 400 response is created yet downstream still executes.
if (!valid) {
    response.sendError(400);
}
filterChain.doFilter(request, response);
```

And a subtler anti-pattern: calling `doFilter` inside `try` and calling it again upon catching an exception. The request may have already caused side effects or committed the response on the first pass; a second call is not a safe retry mechanism.

The clearest pattern:

```java
if (!valid) {
    response.sendError(400);
    return;
}
filterChain.doFilter(request, response);
```

### OncePerRequestFilter does not mean "once for every dispatch"

`OncePerRequestFilter` helps avoid re-running internal logic during certain reentry/dispatch scenarios; however, it **does not automatically guarantee** that your `doFilterInternal` implementation calls `filterChain.doFilter` only once. Furthermore, Servlet defines dispatcher types such as `REQUEST`, `ASYNC`, and `ERROR`. The class provides `shouldNotFilterAsyncDispatch()` and `shouldNotFilterErrorDispatch()` hooks to decide appropriate handling.

When testing async/error dispatches, reproduce the exact dispatch scenario and state clearly which scope "once" is being measured over. Two sequential `filter.doFilter(...)` calls in a test are not necessarily the same dispatch; the internal marker may have been cleared after the first call.

## 5. MockMvc integration: checking that the controller runs 0 or 1 time

Mock-chain unit tests should still be complemented by tests with a real handler:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CriticalController {

    final AtomicInteger calls = new AtomicInteger();

    @GetMapping("/api/critical")
    String critical() {
        return "processed-" + calls.incrementAndGet();
    }
}
```

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void mockMvcConfirmsStopAndContinue() throws Exception {
    CriticalController controller = new CriticalController();
    MockMvc mvc = MockMvcBuilders
            .standaloneSetup(controller)
            .addFilters(new RequiredRequestIdFilter())
            .build();

    mvc.perform(get("/api/critical"))
            .andExpect(status().isBadRequest());
    assertThat(controller.calls.get()).isZero();

    mvc.perform(get("/api/critical")
            .header("X-Request-Id", "req-3"))
            .andExpect(status().isOk())
            .andExpect(content().string("processed-1"));
    assertThat(controller.calls.get()).isEqualTo(1);
}
```

When the header is missing, **the controller must not be invoked**; when valid, the counter increments exactly once. However, `MockMvcBuilders.standaloneSetup(...)` with `addFilters(...)` only tests the filter and controller wired in the test; **it does not prove Spring Security's FilterChainProxy is present**.

When full application HTTP protection must be tested, use `@SpringBootTest` + `@AutoConfigureMockMvc(addFilters = true)` with a real `SecurityFilterChain`. You can place the filter at an explicit position:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/critical").authenticated()
            .anyRequest().permitAll());
    http.httpBasic(Customizer.withDefaults());
    http.addFilterBefore(
            new RequiredRequestIdFilter(),
            AuthorizationFilter.class);
    return http.build();
}
```

The snippet above is **Servlet** configuration. If you register the same filter as a bean auto-registered by the Servlet container **and** insert it into the Spring Security chain, check for double-execution risks across both layers or misplacement. When a filter bean should only run inside the security chain, you may need to disable container registration via an appropriate `FilterRegistrationBean`.

## 6. Interpreting HTTP status codes and filter order accurately

Missing `X-Request-Id` in this illustration yields **400**, not an authentication error. Other independent causes include:

| Cause | Typical response | Responsible layer |
|---|---|---|
| Required business header invalid | 400 | Custom validation filter |
| Unauthenticated | 401 or redirect depending on entry point | Authentication |
| Authenticated but lacking permission | 403 | Authorization |
| No matching route | 404 if request reaches routing | Handler mapping |
| Downstream throws unhandled error | 500 or custom error mapping | Exception handling |
| Rate limit exceeded | 429 if policy defines it | Rate limiter |

Filter order decides which branch is observed first. A request missing both the header and authentication can be blocked by the **custom filter** or the **authentication filter**, depending on how the chain is wired. Therefore, when testing 401/403 mechanisms, supply a valid header; when testing header validation errors, supply an authenticated principal if the chain requires one.

Do not assume that throwing `AuthenticationException` or `AccessDeniedException` from **any position** in a custom filter will automatically be translated by Spring Security into 401/403. `ExceptionTranslationFilter` only handles exceptions within the chain segment it wraps; filter placement relative to the entry point, access-denied handler, and exception translation matters. Prefer Spring Security's dedicated extension points for authentication and authorization.

## 7. Reactive WebFilter: returning the downstream publisher

In WebFlux, filters implement `WebFilter` and return `Mono<Void>`. There is no Servlet `FilterChain.doFilter`; instead, `WebFilterChain.filter(exchange)` returns a publisher representing downstream processing:

```java
import org.springframework.http.HttpStatus;
import org.springframework.util.StringUtils;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

final class RequiredRequestIdWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String path = exchange.getRequest()
                .getPath()
                .pathWithinApplication()
                .value();

        if (!"/api/critical".equals(path)) {
            return chain.filter(exchange);
        }

        String requestId = exchange.getRequest()
                .getHeaders()
                .getFirst("X-Request-Id");

        if (!StringUtils.hasText(requestId)) {
            exchange.getResponse().setStatusCode(HttpStatus.BAD_REQUEST);
            return exchange.getResponse().setComplete();
        }

        return chain.filter(exchange);
    }
}
```

On the valid branch, **return the chain's publisher itself** so WebFlux subscribes, handles errors, and awaits completion properly. On the stop branch, `setComplete()` signals that the response should complete; do not call `chain.filter(exchange)`.

Distinguish these two patterns:

```java
// CORRECT: return the publisher for WebFlux to drive.
return chain.filter(exchange);

// WRONG: creates a subscription detached from the HTTP request lifecycle.
// Errors, cancellation, and completion no longer follow the returned chain.
chain.filter(exchange).subscribe();
return Mono.empty();
```

A `WebFilter` can add logging via `doOnError(...)`/`doFinally(...)` on the chain publisher without manually subscribing. However, once `setComplete()` is called to reject, never invoke the chain on another branch.

## 8. Unit testing WebFilter with Mockito and StepVerifier

Example creating a mock exchange without booting the entire WebFlux application:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

class RequiredRequestIdWebFilterTest {
    private final RequiredRequestIdWebFilter filter =
            new RequiredRequestIdWebFilter();

    @Test
    void validRequestCallsChainOnce() {
        var request = MockServerHttpRequest
                .get("/api/critical")
                .header("X-Request-Id", "req-11")
                .build();
        var exchange = MockServerWebExchange.from(request);
        WebFilterChain chain = mock(WebFilterChain.class);
        when(chain.filter(same(exchange))).thenReturn(Mono.empty());

        StepVerifier.create(filter.filter(exchange, chain))
                .verifyComplete();

        verify(chain, times(1)).filter(same(exchange));
        verifyNoMoreInteractions(chain);
    }

    @Test
    void missingHeaderCompletesWithoutCallingChain() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/critical").build());
        WebFilterChain chain = mock(WebFilterChain.class);

        StepVerifier.create(filter.filter(exchange, chain))
                .verifyComplete();

        assertThat(exchange.getResponse().getStatusCode())
                .isEqualTo(HttpStatus.BAD_REQUEST);
        verifyNoInteractions(chain);
    }

    @Test
    void unrelatedPathContinuesExactlyOnce() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/public").build());
        WebFilterChain chain = mock(WebFilterChain.class);
        when(chain.filter(same(exchange))).thenReturn(Mono.empty());

        StepVerifier.create(filter.filter(exchange, chain))
                .verifyComplete();

        verify(chain, times(1)).filter(same(exchange));
    }
}
```

In the allowed-branch test, the mock chain returns `Mono.empty()`. There is no real handler, so the test must focus on **method invocation count** and completion; you cannot conclude a controller returned 200 based on this mock alone.

### When downstream returns an error

Add a method in the same class:

```java
@Test
void downstreamErrorPropagatesWithoutRetrying() {
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/api/critical")
            .header("X-Request-Id", "req-12")
            .build());
    WebFilterChain chain = mock(WebFilterChain.class);
    when(chain.filter(same(exchange)))
            .thenReturn(Mono.error(
                new IllegalStateException("downstream failure")));

    StepVerifier.create(filter.filter(exchange, chain))
            .expectError(IllegalStateException.class)
            .verify();

    verify(chain, times(1)).filter(same(exchange));
}
```

If the filter catches the error and calls the chain again, the call count assertion or behavior will fail. Do not swallow downstream exceptions to turn them into a "success" response without an explicit error-handling contract.

## 9. Reactive: a single method call can still subscribe twice

In Reactor, there is a critical difference between **calling a method** and **subscribing to a publisher**. A buggy implementation might look like this:

```java
@Override
public Mono<Void> filter(
        ServerWebExchange exchange,
        WebFilterChain chain) {
    Mono<Void> downstream = chain.filter(exchange);
    return downstream.then(downstream); // WRONG.
}
```

Here `chain.filter(exchange)` is called **once**, so Mockito `verify(chain, times(1))` can still pass. Yet the `downstream` publisher is placed into two stages of the pipeline; with a cold publisher, it can be **subscribed to twice**. A handler with side effects could run repeatedly.

Another mistake:

```java
// WRONG: Mono<Void> completes without emitting onNext, even on success.
return chain.filter(exchange)
        .switchIfEmpty(chain.filter(exchange));
```

`Mono<Void>` completes empty by design. Therefore, `switchIfEmpty` cannot be used to infer "downstream did not run"; the fallback branch can make the chain run again.

### Testing both method call count and subscription count

```java
import java.util.concurrent.atomic.AtomicInteger;

@Test
void downstreamPublisherIsSubscribedExactlyOnce() {
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/api/critical")
            .header("X-Request-Id", "req-13")
            .build());
    WebFilterChain chain = mock(WebFilterChain.class);
    AtomicInteger subscriptions = new AtomicInteger();

    when(chain.filter(same(exchange))).thenReturn(
        Mono.defer(() -> {
            subscriptions.incrementAndGet();
            return Mono.empty();
        }));

    StepVerifier.create(filter.filter(exchange, chain))
            .verifyComplete();

    verify(chain, times(1)).filter(same(exchange));
    assertThat(subscriptions.get()).isEqualTo(1);
}
```

These two measurements check **two different properties**:

- **Method count:** the filter calls `WebFilterChain.filter(exchange)` exactly once.
- **Subscription count:** downstream actually executes once during the tested invocation.

For the test to be meaningful, create only **one subscription** to the result in this case. If the test itself subscribes twice to the same cold publisher or intentionally uses `retry`/`repeat`, downstream executions can increase even when the filter is fine. When applying `retry` to an HTTP request with side effects, design idempotency and an explicit error policy.

### Do not re-run downstream from an error handler

```java
// RISKY: downstream already ran partially before signaling an error.
return chain.filter(exchange)
        .onErrorResume(error -> chain.filter(exchange));
```

This is not a safe default retry. If downstream already wrote to a database, emitted an event, or committed a response, re-subscribing can produce duplicate side effects. Only retry operations explicitly designed to be retryable; never re-invoke the entire `WebFilterChain` as a generic error handler.

## 10. WebTestClient integration: observing the handler

Unit tests counting methods/subscriptions should be complemented by tests verifying the handler **does not run** when the filter stops the request.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCriticalController {
    final AtomicInteger calls = new AtomicInteger();

    @GetMapping("/api/critical")
    Mono<String> critical() {
        return Mono.fromSupplier(
            () -> "processed-" + calls.incrementAndGet());
    }
}
```

```java
@Test
void webTestClientConfirmsStopAndContinue() {
    ReactiveCriticalController controller =
            new ReactiveCriticalController();

    WebTestClient client = WebTestClient
            .bindToController(controller)
            .webFilter(new RequiredRequestIdWebFilter())
            .build();

    client.get().uri("/api/critical")
            .exchange()
            .expectStatus().isBadRequest();
    assertThat(controller.calls.get()).isZero();

    client.get().uri("/api/critical")
            .header("X-Request-Id", "req-14")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("processed-1");
    assertThat(controller.calls.get()).isEqualTo(1);
}
```

`bindToController(...).webFilter(...)` tests the controller with the custom filter in a mock environment, **not** yet a full integration test with Spring Security's `WebFilterChain`. If the goal is checking that the filter is positioned properly relative to authentication/authorization, bind `WebTestClient` to an application context that includes security:

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
```

`springSecurity()` here is the **Reactive WebTestClient** configurer, not MockMvc's configurer. When Spring Boot already auto-configures a security-enabled `WebTestClient`, there is no need to build another client if it covers your test scope.

### Adding the filter to SecurityWebFilterChain

Illustrative configuration for a WebFlux application:

```java
@Bean
SecurityWebFilterChain security(ServerHttpSecurity http) {
    http.authorizeExchange(ex -> ex
            .pathMatchers("/api/critical").authenticated()
            .anyExchange().permitAll());
    http.httpBasic(Customizer.withDefaults());
    http.addFilterBefore(
            new RequiredRequestIdWebFilter(),
            SecurityWebFiltersOrder.AUTHORIZATION);
    return http.build();
}
```

If the same filter is already a **global WebFilter** and is also inserted into the Spring Security chain, it can affect requests at two layers. Do not annotate the filter with `@Component` by default while also adding the same instance in multiple places without checking registration and ordering.

## 11. Separating filter testing from authentication testing

Suppose production requires login and authority `SCOPE_critical.read` for `/api/critical`. When testing a header-checking filter, isolate it from requests being rejected at the authentication filter before the custom filter runs.

**Servlet / MockMvc** can mock a user:

```java
mockMvc.perform(get("/api/critical")
        .with(user("alice"))
        .header("X-Request-Id", "req-15"))
    .andExpect(status().isOk());
```

**Reactive / WebTestClient**:

```java
webTestClient
    .mutateWith(mockUser("alice"))
    .get()
    .uri("/api/critical")
    .header("X-Request-Id", "req-16")
    .exchange()
    .expectStatus().isOk();
```

Both examples assume the corresponding security chain is applied and the route exists. If the rule requires `SCOPE_critical.read`, `mockUser("alice")` by default **does not necessarily carry that authority**: grant the matching authority or use a mocked JWT:

```java
webTestClient
    .mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_critical.read")))
    .get()
    .uri("/api/critical")
    .header("X-Request-Id", "req-17")
    .exchange()
    .expectStatus().isOk();
```

`mockJwt()` only prepares a fake `Authentication`. It does not verify the signature/JWKS/issuer of a real Bearer JWT. Similarly, `oauth2Login()` and `mockOidcLogin()` do not run an authorization-code flow or validate a real ID token.

### Matrix for testing both conditions

| Authentication | Header | Expected evidence |
|---|---|---|
| Valid, sufficient permissions | Present | Filter continues once; controller runs |
| Valid, sufficient permissions | Missing | Filter stops; controller does not run |
| Unauthenticated | Present | Authentication/authorization rejects per entry point |
| Authenticated, insufficient permissions | Present | Authorization rejects; no sensitive data leaked |
| Unauthenticated | Missing | Outcome depends on filter order; verify exact cause |

If you test both authentication and the filter in one case without controlling inputs, the final HTTP status only reveals the **first observed failure**, without proving the filter's own stop condition.

## 12. Repeat-execution types that are not the same bug

When seeing a filter log appear twice, distinguish between:

| Scenario | Why multiple occurrences? | What to check |
|---|---|---|
| `doFilterInternal` calls `doFilter` twice | Bug in Servlet branching logic | Mockito verify call count |
| Servlet has `ASYNC`/`ERROR` dispatch | One HTTP lifecycle can undergo different dispatches | `DispatcherType` and `OncePerRequestFilter` hooks |
| Filter registered in both container and Spring Security | Same logic resides in multiple chains/positions | Filter registrations, order, and URL patterns |
| Reactive uses `downstream.then(downstream)` | One method call but two subscriptions | Counter inside `Mono.defer` |
| Reactive uses `retry/repeat` | May resubscribe per policy | Subscription count, idempotent side effects |
| Test runs two requests / subscribes twice | Two independent executions | Fresh fixtures / reset counter per test |
| Request retried by external reverse proxies | Server actually receives multiple HTTP requests | Request IDs, proxy logs, and idempotency |

Therefore, before declaring "the filter ran twice", ask: are we counting **requests, dispatches, method calls, subscriptions, or handler executions**? Those counts can differ while each remains accurate in its own unit.

## 13. Checklist for diagnosing a failing test

1. **Check the path:** does the filter actually apply to this URL/method? Did `shouldNotFilter` or a reactive path matcher skip it?
2. **Check stop conditions:** what header/token/permission is missing; is the condition evaluated before or after other filters?
3. **Check control flow:** `return` right after `sendError`; valid branches must not contain two `doFilter` calls.
4. **Check the response:** do status, headers, and body match the contract; is the filter writing after the response was committed?
5. **Check chain count:** Mockito `times(1)` or `verifyNoInteractions`, not just `status=200/400`.
6. **Check Reactive subscriptions:** use `Mono.defer` to count actual subscriptions; never call `subscribe()` inside a `WebFilter`.
7. **Check integration:** controller counter increments only when allowed; missing header produces zero side effects.
8. **Check filter registration:** container filters, Spring Security filters, global `WebFilter` beans, multiple security chains, and ordering.
9. **Check identity independently:** `@WithMockUser`/`mockJwt()` test policy; real JWT/OIDC verification requires separate decoder/login flow tests.
10. **Check async/retry:** determine whether there is a new dispatch, a new subscription, or a new request; do not blame every case on duplicate chain calls.

A good bug report should clearly record:

```text
Path / method       : GET /api/critical
Input condition     : X-Request-Id missing
Authentication      : authenticated test principal
Expected chain calls: 0
Actual chain calls  : 0 / 1 / 2 (from Mockito)
HTTP response       : 400
Controller calls    : 0
Reactive subscriptions (if applicable): 0
Filter registration : security chain / container / global web filter
```

The values above are a debugging template; never fill in "actual" numbers from guesses. Never log real Bearer tokens, client secrets, or full `SecurityContext` dumps.

## 14. Practice exercises

A profile management application has two routes: `GET /api/critical` requires `X-Request-Id` and authority `SCOPE_critical.read`; `GET /api/public` does not require the header. The filter handles only the header condition, while Spring Security handles authentication and authorization.

1. Write a `OncePerRequestFilter` handling both stop and continue branches cleanly. Use Mockito to assert `doFilter` is called **1** time with a valid header and **0** times with a missing/blank header.
2. Verify `/api/public` is not blocked accidentally and still forwards **once**.
3. Make the downstream `FilterChain` throw `ServletException`; prove there is no second call.
4. Build a MockMvc controller with an `AtomicInteger`; rejected requests do not increment the counter, and valid requests increment it by exactly one.
5. Write an equivalent `WebFilter` and test all three branches with `StepVerifier` + Mockito.
6. Attach `Mono.defer(...)` to the mock `WebFilterChain`; measure **subscription count**. Intentionally write `downstream.then(downstream)` to observe method count = 1 while subscription count = 2.
7. Integrate with a real security chain. Supply a principal with sufficient permissions, first without and then with the header; confirm handler call counts. Then keep the valid header and test a principal lacking the authority to verify 403.
8. Verify the filter is not registered twice across Servlet container / Spring Security or global `WebFilter` / `SecurityWebFilterChain`.
9. Test an unauthenticated `/api/critical` request missing the header; explain why the final status depends on **filter order**, and design tests isolating the two causes.
10. If using JWT, distinguish a `mockJwt()` test verifying authorities from a real signed Bearer token HTTP test verifying the decoder.

**Completion criteria:** Each branch has evidence for **condition, chain count, HTTP status, and downstream effect**. In Servlet, verify `doFilter`; in Reactive, verify both `WebFilterChain.filter` and **subscription count**. Never rely on HTTP 200/400 alone to conclude that a filter continued or stopped properly.
