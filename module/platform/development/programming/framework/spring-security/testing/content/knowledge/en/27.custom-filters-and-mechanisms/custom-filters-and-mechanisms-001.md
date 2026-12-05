# Unit testing a filter with controlled request, response, and filter chain

## 1. Why test a filter in isolation?

A Servlet filter sits between the incoming client request and downstream processing. A filter can read headers, normalize data, create an `Authentication`, write a response, or decide whether the request is forwarded to the next filter. Bugs in a filter can cause requests to be blocked incorrectly, skip authentication, retain the `SecurityContext` from a previous request, or write an incorrect response.

Testing a filter directly verifies its behavior under a controlled request and response. We can construct a `MockHttpServletRequest`, a `MockHttpServletResponse`, and a fake `FilterChain` to observe whether the filter proceeds or terminates early. This approach runs fast, avoids booting the full Spring context, and helps isolate bugs within the filter's own logic.

This lesson belongs to the **Custom Filters and Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and HTTP protection on Servlet and Reactive applications using `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC. This lesson focuses on unit testing Servlet filters with controlled requests, responses, and chains; testing through `FilterChainProxy`/`MockMvc` will be used at the integration level when verifying ordering and real configuration.

After this lesson, you can:

- Distinguish calling a filter directly from sending a request through the full security filter chain.
- Use mock request/response objects to verify headers, status, body, and request attributes.
- Use a fake `FilterChain` or `MockFilterChain` to verify that a request is forwarded.
- Test continue, reject, skip, and exception-handling branches.
- Verify that `SecurityContext` is set during processing and cleared after the request.
- Test filters extending `OncePerRequestFilter`, including `shouldNotFilter(...)`.
- Recognize scenarios that require integration tests with `MockMvc`.

## 2. Boundaries of filter unit tests

A filter unit test typically calls `filter.doFilter(request, response, chain)` directly. It verifies the internal logic of the filter and how the filter interacts with the passed-in chain.

~~~mermaid
flowchart TD
    A["MockHttpServletRequest"] --> B["Custom Filter"]
    B --> C{"Processing branch"}
    C -- "Allow to continue" --> D["Controlled FilterChain"]
    D --> E["Observe state inside chain"]
    C -- "Reject" --> F["Response / AuthenticationEntryPoint"]
    E --> G["Assert request, response, and SecurityContext"]
    F --> G
~~~

Direct unit tests can verify that:

- The filter reads headers, parameters, HTTP methods, or paths properly.
- The filter constructs the right data/token to pass to the next component.
- The filter invokes `FilterChain.doFilter(...)` on the expected branch.
- The filter produces the right status/headers/body when terminating the request itself.
- The filter handles `AuthenticationException` according to the chosen policy.
- The filter leaves no `SecurityContext` or thread-local state behind after completion.

Direct unit tests do **not** automatically prove that:

- The filter is registered in the `SecurityFilterChain`.
- The filter is positioned properly relative to `SecurityContextHolderFilter`, `AnonymousAuthenticationFilter`, `ExceptionTranslationFilter`, or `AuthorizationFilter`.
- `FilterChainProxy` selects the right chain for a given URL.
- CSRF, CORS, session management, and other filters cooperate properly.
- The filter behaves properly in an actual Spring Boot application.

That is why filter unit tests should be combined with at least one suitable integration test whenever security configuration changes.

## 3. Running example: a per-request API key authentication filter

Suppose an application supports a custom API key mechanism. A request with an `X-API-Key` header is converted into an unauthenticated token and passed to `AuthenticationManager`. A provider registered with the manager is responsible for verifying the key and returning an authenticated `Authentication`.

The filter in this example only illustrates orchestration:

1. If there is no API key, the request continues so another authentication mechanism or authorization rule can handle it.
2. If an API key is present, the filter builds an unauthenticated token and calls `AuthenticationManager`.
3. If the manager succeeds, the filter places the result into `SecurityContext` for the scope of the request and then invokes the chain.
4. If the manager throws `AuthenticationException`, the filter invokes `AuthenticationEntryPoint` and terminates the request.
5. After the chain completes, the filter clears the request-local context so identity does not leak to another request.

**Design note:** An API key must not be treated as valid simply because the header exists. Key comparison must be performed by the provider/manager against a trusted data source. The example below uses `AuthenticationManager` to keep the authentication boundary clear. For standard protocols, prefer Spring Security's built-in filters; only write a custom filter when the protocol or request flow genuinely requires one.

### Unauthenticated input token

~~~java
import java.util.List;

import org.springframework.security.authentication.AbstractAuthenticationToken;

final class ApiKeyAuthenticationToken extends AbstractAuthenticationToken {

    private final String apiKey;

    ApiKeyAuthenticationToken(String apiKey) {
        super(List.of());
        this.apiKey = apiKey;
        setAuthenticated(false);
    }

    @Override
    public Object getPrincipal() {
        return null;
    }

    @Override
    public Object getCredentials() {
        return this.apiKey;
    }
}
~~~

The token holds the API key in credentials and starts in an unauthenticated state. The filter does not call `setAuthenticated(true)` on the input token. A trusted provider must verify the key and return a separate authenticated token containing the principal and authorities.

### Filter under test

~~~java
import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.util.StringUtils;
import org.springframework.web.filter.OncePerRequestFilter;

final class ApiKeyAuthenticationFilter extends OncePerRequestFilter {

    private final AuthenticationManager authenticationManager;
    private final AuthenticationEntryPoint authenticationEntryPoint;

    ApiKeyAuthenticationFilter(
            AuthenticationManager authenticationManager,
            AuthenticationEntryPoint authenticationEntryPoint) {
        this.authenticationManager = authenticationManager;
        this.authenticationEntryPoint = authenticationEntryPoint;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return request.getServletPath().startsWith("/public/");
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String apiKey = request.getHeader("X-API-Key");
        if (!StringUtils.hasText(apiKey)) {
            filterChain.doFilter(request, response);
            return;
        }

        Authentication authenticated;
        try {
            authenticated = authenticationManager.authenticate(
                    new ApiKeyAuthenticationToken(apiKey));
        } catch (AuthenticationException exception) {
            SecurityContextHolder.clearContext();
            authenticationEntryPoint.commence(
                    request, response, exception);
            return;
        }

        if (authenticated == null || !authenticated.isAuthenticated()) {
            SecurityContextHolder.clearContext();
            authenticationEntryPoint.commence(
                    request,
                    response,
                    new BadCredentialsException("API key was not authenticated"));
            return;
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);

        try {
            filterChain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

This filter demonstrates a stateless mechanism: the client sends the API key on every request, and the filter does not store `SecurityContext` in an HTTP session. Therefore, tests need to prove that the context only exists while the chain is executing. In a session-based application, storing the context must follow `SecurityContextRepository` and Spring Security's lifecycle; do not copy this stateless pattern verbatim into an application that needs session persistence.

In Servlet configuration, the filter can be placed after context loading and before anonymous authentication/authorization, for example using `addFilterBefore(apiKeyFilter, AnonymousAuthenticationFilter.class)`. The unit tests below do not verify registration position; that belongs to integration tests.

## 4. Creating controlled request, response, and FilterChain instances

Spring Test's mock classes let us create Servlet objects without a container:

| Component | Purpose |
| --- | --- |
| `MockHttpServletRequest` | Configure method, URI, headers, parameters, session, servlet path, and request attributes |
| `MockHttpServletResponse` | Observe status, headers, redirects, content type, and body |
| `MockHttpSession` | Inspect session attributes and invalidation state |
| Fake `FilterChain` | Observe whether the filter calls through; inspect context while the chain runs |
| `MockFilterChain` | Run a mock servlet at the end of the chain and capture the received request/response |

A `FilterChain` can be created using a lambda because it has only one method:

~~~java
FilterChain chain = (request, response) -> {
    // Code executed after the filter.
};
~~~

This is usually the simplest option when you need to observe what happens inside the chain. You can use an `AtomicBoolean`, `AtomicReference`, or assertions directly inside the lambda.

Example of creating a request:

~~~java
MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/reports");
request.setServletPath("/api/reports");
request.addHeader("X-API-Key", "test-key");

MockHttpServletResponse response = new MockHttpServletResponse();
~~~

When testing `shouldNotFilter(...)`, set `servletPath` explicitly so the matcher branch does not depend on how the mock request infers the path.

## 5. Unit testing the missing API key branch

By the filter's design, a request without an `X-API-Key` header passes through. The filter does not call the manager because another authentication filter may handle the request.

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;

import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class ApiKeyAuthenticationFilterTest {

    private final AuthenticationManager manager =
            mock(AuthenticationManager.class);
    private final AuthenticationEntryPoint entryPoint =
            mock(AuthenticationEntryPoint.class);
    private final ApiKeyAuthenticationFilter filter =
            new ApiKeyAuthenticationFilter(manager, entryPoint);

    @AfterEach
    void clearSecurityContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void continuesChainWhenApiKeyHeaderIsMissing() throws Exception {
        var request = new MockHttpServletRequest("GET", "/api/reports");
        request.setServletPath("/api/reports");
        var response = new MockHttpServletResponse();
        AtomicBoolean chainCalled = new AtomicBoolean(false);

        filter.doFilter(request, response, (req, res) -> {
            chainCalled.set(true);
            ((MockHttpServletResponse) res).setStatus(202);
        });

        assertThat(chainCalled).isTrue();
        assertThat(response.getStatus()).isEqualTo(202);
        verifyNoInteractions(manager, entryPoint);
    }
}
~~~

This test proves that the filter does not authenticate on its own when the API key is missing and that the request is forwarded. It does not prove that an anonymous request will be allowed to access the endpoint; downstream authorization filters still have to decide that.

## 6. Unit testing the successful authentication branch

In this test, the manager stubs a trusted authentication result. The chain inspects `SecurityContext` during processing and writes a status so we can confirm the request proceeds.

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ApiKeyAuthenticationSuccessTest {

    @Test
    void authenticatesApiKeyAndExposesPrincipalToDownstreamChain()
            throws Exception {
        AuthenticationManager manager = mock(AuthenticationManager.class);
        AuthenticationEntryPoint entryPoint =
                mock(AuthenticationEntryPoint.class);
        Authentication authenticated =
                UsernamePasswordAuthenticationToken.authenticated(
                        "report-client",
                        null,
                        AuthorityUtils.createAuthorityList("REPORT_READ"));
        when(manager.authenticate(any(ApiKeyAuthenticationToken.class)))
                .thenReturn(authenticated);

        var filter = new ApiKeyAuthenticationFilter(manager, entryPoint);
        var request = new MockHttpServletRequest("GET", "/api/reports");
        request.setServletPath("/api/reports");
        request.addHeader("X-API-Key", "test-key");
        var response = new MockHttpServletResponse();
        AtomicReference<Authentication> observed =
                new AtomicReference<>();

        filter.doFilter(request, response, (req, res) -> {
            observed.set(
                    SecurityContextHolder.getContext().getAuthentication());
            ((MockHttpServletResponse) res).setStatus(204);
        });

        assertThat(observed.get()).isSameAs(authenticated);
        assertThat(observed.get().getName()).isEqualTo("report-client");
        assertThat(response.getStatus()).isEqualTo(204);
        assertThat(SecurityContextHolder.getContext().getAuthentication())
                .isNull();
        verify(manager).authenticate(any(ApiKeyAuthenticationToken.class));
    }
}
~~~

This test makes three important assertions:

1. The manager receives the API key token and returns an authenticated `Authentication`.
2. The downstream chain sees the principal along with its authorities in `SecurityContext`.
3. After the chain finishes, the context has been cleared from the current thread.

Mocking `AuthenticationManager` is intentional: a filter unit test does not need to verify how the provider compares keys. Write a separate component test for the provider and an integration test to verify that the real filter and provider are wired into the security chain.

## 7. Unit testing authentication failure and short-circuiting

When the manager throws `AuthenticationException`, the filter invokes the entry point and does not invoke the chain. This guarantees that a request with invalid credentials cannot continue to the controller as an authenticated request.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.http.HttpStatus;

import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ApiKeyAuthenticationFailureTest {

    @Test
    void rejectsInvalidKeyAndDoesNotInvokeDownstreamChain()
            throws Exception {
        AuthenticationManager manager = mock(AuthenticationManager.class);
        when(manager.authenticate(any(ApiKeyAuthenticationToken.class)))
                .thenThrow(new BadCredentialsException("Invalid API key"));
        AuthenticationEntryPoint entryPoint =
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);
        var filter = new ApiKeyAuthenticationFilter(manager, entryPoint);

        var request = new MockHttpServletRequest("GET", "/api/reports");
        request.setServletPath("/api/reports");
        request.addHeader("X-API-Key", "wrong-key");
        var response = new MockHttpServletResponse();
        AtomicBoolean chainCalled = new AtomicBoolean(false);

        filter.doFilter(request, response, (req, res) ->
                chainCalled.set(true));

        assertThat(response.getStatus()).isEqualTo(401);
        assertThat(chainCalled).isFalse();
        assertThat(SecurityContextHolder.getContext().getAuthentication())
                .isNull();
    }
}
~~~

`HttpStatusEntryPoint` is used to make the response easy to observe in a unit test. If the application requires `WWW-Authenticate`, a JSON error body, or an OAuth2 challenge, test the application's specific entry point. The filter unit test only needs to prove that it delegates the exception to the right entry point and terminates the chain.

## 8. Testing that the filter skips public URLs

`OncePerRequestFilter` provides `shouldNotFilter(HttpServletRequest)` to skip requests outside the filter's scope. In the example, URLs starting with `/public/` do not use the API key filter.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.web.AuthenticationEntryPoint;

import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class ApiKeyAuthenticationFilterMatcherTest {

    @Test
    void skipsPublicPathAndContinuesChain() throws Exception {
        AuthenticationManager manager = mock(AuthenticationManager.class);
        AuthenticationEntryPoint entryPoint =
                mock(AuthenticationEntryPoint.class);
        var filter = new ApiKeyAuthenticationFilter(manager, entryPoint);
        var request = new MockHttpServletRequest("GET", "/public/status");
        request.setServletPath("/public/status");
        request.addHeader("X-API-Key", "ignored-key");
        var response = new MockHttpServletResponse();
        AtomicBoolean chainCalled = new AtomicBoolean(false);

        filter.doFilter(request, response, (req, res) ->
                chainCalled.set(true));

        assertThat(chainCalled).isTrue();
        verifyNoInteractions(manager, entryPoint);
    }
}
~~~

This test verifies the filter's matcher policy. If the application uses a different context path or servlet mapping, create the request with the matching `contextPath` and `servletPath`. Avoid checking paths against raw `requestURI` strings arbitrarily when URLs have a context path.

## 9. Testing exceptions thrown from the filter chain

The filter should only catch `AuthenticationException` raised during the authentication step it manages. Exceptions from controllers or downstream filters must continue propagating per Servlet/Spring Security mechanics, rather than being turned into API key errors.

~~~java
import jakarta.servlet.ServletException;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.http.HttpStatus;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ApiKeyAuthenticationChainExceptionTest {

    @Test
    void propagatesDownstreamServletException() {
        AuthenticationManager manager = mock(AuthenticationManager.class);
        when(manager.authenticate(any(ApiKeyAuthenticationToken.class)))
                .thenReturn(UsernamePasswordAuthenticationToken.authenticated(
                        "report-client", null,
                        AuthorityUtils.createAuthorityList("REPORT_READ")));
        AuthenticationEntryPoint entryPoint =
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);
        var filter = new ApiKeyAuthenticationFilter(manager, entryPoint);
        var request = new MockHttpServletRequest("GET", "/api/reports");
        request.setServletPath("/api/reports");
        request.addHeader("X-API-Key", "valid-key");
        var response = new MockHttpServletResponse();

        assertThatThrownBy(() -> filter.doFilter(
                request,
                response,
                (req, res) -> {
                    throw new ServletException("downstream failed");
                }))
                .isInstanceOf(ServletException.class)
                .hasMessage("downstream failed");
    }
}
~~~

The example filter uses `finally` to clear `SecurityContext`, so a downstream exception also does not leave the context on the thread. You can add an assertion that `SecurityContextHolder.getContext().getAuthentication()` is null after `assertThatThrownBy(...)` if you want to verify cleanup in the same test.

## 10. MockFilterChain and when to use it

`MockFilterChain` is useful when you want to execute a terminal servlet at the end of the chain instead of only using a lambda. For example:

~~~java
import java.io.IOException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.mock.web.MockFilterChain;

var terminalServlet = new HttpServlet() {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setStatus(202);
    }
};

MockFilterChain chain = new MockFilterChain(terminalServlet);
filter.doFilter(request, response, chain);

assertThat(response.getStatus()).isEqualTo(202);
assertThat(chain.getRequest()).isSameAs(request);
~~~

This verifies that the filter forwards the request to the terminal servlet. `MockFilterChain` normally runs only once; create a new instance for each test or request. When you need to observe `SecurityContext` while the chain is running, a lambda `FilterChain` is usually easier to use because you can place assertions directly inside the callback.

## 11. Specific notes for OncePerRequestFilter

`OncePerRequestFilter` manages a request attribute to avoid repeated execution within the same request dispatch under its default policy. When writing tests:

- Call `filter.doFilter(...)` so it goes through the marker and attribute cleanup logic; do not call `doFilterInternal(...)` directly.
- Set method, URI, and servlet path to match the conditions the filter uses.
- If overriding `shouldNotFilterAsyncDispatch()` or `shouldNotFilterErrorDispatch()`, write dedicated tests for those dispatches.
- Do not assume a filter invocation across two distinct requests shares the marker; the marker is managed per request lifecycle.

For example, by default a filter does not run again on an async dispatch unless overridden. For filters that write audit logs or establish context that needs to run on an async thread, define the semantics explicitly and test with the corresponding request dispatch. Unit testing a synchronous request is usually not enough to prove the full container async lifecycle.

## 12. Filter unit tests vs. MockMvc integration tests

Direct unit tests do not invoke `FilterChainProxy`. If the filter is registered with Spring Security, an integration test is needed to verify that the real filter is in the chain and runs in the right order.

Configuration example:

~~~java
http.addFilterBefore(
        apiKeyAuthenticationFilter,
        AnonymousAuthenticationFilter.class);
~~~

An integration test can boot the Spring context and send requests with `MockMvc`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ApiKeyFilterIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validApiKeyCanReachProtectedEndpoint() throws Exception {
        mockMvc.perform(get("/api/reports")
                        .header("X-API-Key", "valid-test-key"))
                .andExpect(status().isOk());
    }

    @Test
    void invalidApiKeyIsRejectedByConfiguredEntryPoint()
            throws Exception {
        mockMvc.perform(get("/api/reports")
                        .header("X-API-Key", "invalid-test-key"))
                .andExpect(status().isUnauthorized());
    }
}
~~~

This is an integration test skeleton; the application must have a real provider/manager or configured test fixture, a real endpoint, and the registered filter. If `AuthenticationManager` is mocked in the context, the test still verifies filter placement and HTTP routing, but it does not verify real API key verification. State clearly which dependencies are real and which are substituted.

Integration tests should also verify:

- Whether the filter runs before the authorization rules that depend on it.
- Whether requests missing an API key are handled by another mechanism or rejected according to policy.
- Whether requests to `/public/**` actually skip the filter.
- Whether `SecurityContext` is stored/cleared properly with a stateless or session-based repository.
- Whether CSRF/CORS/exception translation alters the response unexpectedly.

## 13. Common pitfalls

**Calling only doFilterInternal(...) in tests.** This bypasses the `OncePerRequestFilter` lifecycle, including the marker and skip branch. Call the public `doFilter(...)` method.

**Not checking whether the chain was invoked.** A test that only checks the response can miss a bug where the request still reaches the controller after invalid credentials. Use a flag or fake chain to confirm short-circuiting.

**Catching downstream exceptions too broadly.** Only handle `AuthenticationException` from the authentication step; let exceptions from downstream filters or controllers propagate.

**Not clearing SecurityContext.** Thread-locals can cause subsequent tests to see a stale principal. Clear the context in `finally` and use `@AfterEach` to isolate tests.

**Marking the input token as authenticated.** Header data is untrusted. The provider must verify credentials and return an authenticated result.

**Treating the presence of an API key as successful authentication.** The header can contain a fake key. Always pass the token to a trusted manager/provider.

**Confusing unit tests with filter ordering tests.** Calling a filter directly does not prove registration position. Use `MockMvc` through `FilterChainProxy` to test wiring and order.

**Reusing MockFilterChain across multiple consecutive requests.** The mock chain is stateful and normally executes only once. Create a fresh chain per call.

**Ignoring async/error dispatches.** `OncePerRequestFilter` has separate dispatch policies. If the filter needs to handle async/error dispatches, write tests for them.

**Checking the wrong path property in shouldNotFilter.** `requestURI`, `contextPath`, and `servletPath` differ. Create mock requests with matching mappings and assert against the exact property the filter inspects.

## 14. Practice exercises

1. Write a `OncePerRequestFilter` that reads the `X-Trace-Id` header, stores the value in a request attribute, and calls the chain. Test with the header present/absent and verify that public request paths are skipped.
2. Write the API key filter following the pattern above. Use a fake `AuthenticationManager` returning a successful `Authentication`; verify that the chain sees the principal and authority.
3. Make the manager throw `BadCredentialsException`. Verify that the entry point returns 401 and the chain is not called.
4. Make the downstream chain throw `ServletException`. Verify that the exception propagates out and `SecurityContext` is cleared.
5. Use `MockFilterChain` with a terminal servlet to verify the request is actually forwarded.
6. Register the filter with `addFilterBefore(...)`. Write a `MockMvc` integration test to verify the filter runs in the right position and authorization receives the expected `Authentication`.
7. If the filter overrides async/error dispatch handling, write separate tests for each dispatch policy and explain why synchronous request unit tests are insufficient.

A good filter unit test verifies **inputs, responses, forwarding decisions, and security state throughout the request lifecycle**. Combining direct tests with targeted `MockMvc` tests helps separate filter logic bugs from registration or ordering bugs in the security filter chain.
