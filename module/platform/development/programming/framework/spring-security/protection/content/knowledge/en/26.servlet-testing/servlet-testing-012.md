# Testing Firewall Rules and Pre-Controller Rejection Behavior

## 1. Objectives and Scope

In a Spring MVC application using **Spring Security HTTP Protection**, an anomalous request can be rejected right at the **HTTP firewall** layer before Spring MVC selects a handler or invokes any controller. This lesson in the **Servlet Testing** chapter demonstrates how to prove that boundary with unit tests and `MockMvc`, rather than merely seeing an HTTP error code and assuming the system is secure.

After this lesson, you will be able to:

- Explain the positions of `HttpFirewall`, `FilterChainProxy`, `SecurityFilterChain`, and `DispatcherServlet` along the Servlet request path.
- Configure `StrictHttpFirewall` with a deterministic `RequestRejectedHandler` for testing.
- Test requests with suspicious URLs, HTTP methods, or inputs alongside **positive valid-request controls**.
- Prove that requests were blocked **before reaching the controller** via controller invocation counts and dispatch traces.
- Distinguish firewall rejections from 401/403 authentication/authorization/CSRF failures and from 404/405/400 errors produced by Spring MVC or the Servlet container.
- Know when `MockMvc` is reliable and when real HTTP tests through the container, reverse proxy, or gateway are needed.

Examples use **Java 17+, Spring Boot 3.x, Spring Security 6.x, Spring MVC Servlet** (importing `jakarta.servlet.*`); the firewall APIs shown here also exist in Spring Security 7.x, though exact dependencies should be verified when upgrading. This lesson **does not apply directly to WebFlux**, which uses a different reactive processing pipeline.

## 2. Where Does the Firewall Sit in the Request Lifecycle?

Normally, `DelegatingFilterProxy` hands requests from the Servlet filter chain into Spring Security's `FilterChainProxy`. `FilterChainProxy` uses `HttpFirewall` to inspect/wrap the request before selecting a matching `SecurityFilterChain`. With `StrictHttpFirewall`, invalid URLs or methods throw `RequestRejectedException`, and `RequestRejectedHandler` decides how to write the error response.

```mermaid
sequenceDiagram
    participant Client as Client
    participant Container as Servlet container
    participant Security as FilterChainProxy
    participant Firewall as StrictHttpFirewall
    participant Reject as RequestRejectedHandler
    participant Chain as SecurityFilterChain
    participant MVC as DispatcherServlet
    participant Controller as Controller
    Client->>Container: HTTP request
    Container->>Security: Request reaches Spring Security
    Security->>Firewall: getFirewalledRequest(request)
    alt Request rejected by firewall
        Firewall--xSecurity: RequestRejectedException
        Security->>Reject: handle(request, response, exception)
        Reject-->>Client: HTTP 400 in example config
        Note over MVC,Controller: Never invoked
    else Valid request
        Firewall-->>Security: FirewalledRequest
        Security->>Chain: Select chain and run security filters
        Chain->>MVC: Request allowed to proceed
        MVC->>Controller: Invoke mapped handler
        Controller-->>Client: Application response
    end
```

**Two important limitations of this diagram:**

1. The Servlet container, reverse proxy, or another filter registered **before** Spring Security may already have handled or blocked the request. Thus not every HTTP 400 originates from `StrictHttpFirewall`.
2. "Before the controller" does not mean "no filter ever ran": filters registered ahead of `springSecurityFilterChain` may still execute. What must be verified is that the request never entered a Spring MVC handler.

The firewall is a syntactic and structural HTTP safeguard against discrepancies in URL normalization, path matching, or input interpretation. It **does not replace** authentication, authorization, CSRF, CORS, security headers, controller validation, or service-layer security.

### Cases to Include in the Test Matrix

| Input | Expected when reaching default `StrictHttpFirewall` | What to verify |
| --- | --- | --- |
| `GET /probe` | Passes firewall | Controller is invoked |
| `GET /probe;v=1` | Rejects semicolon `;` in path | Controller is not invoked |
| `GET /probe%2Fhidden` | Rejects slash `/` encoded as `%2F` | Preserve encoded URI when sending request |
| `GET /a/../probe`, `//`, or unnormalized paths | Rejected **if** the raw form reaches the firewall | Container/proxy may normalize or reject beforehand |
| `TRACE /probe` | Rejected because method is outside default allowlist | Distinguish from container/MVC 405/501 |
| Header or parameter names/values containing control characters | May be rejected per firewall predicates | Some characters cannot pass through HTTP clients/containers |
| Valid `POST` missing CSRF token | Passes firewall; security filter may return 403 | This is **not** a firewall rejection |

By default, `StrictHttpFirewall` allows `DELETE`, `GET`, `HEAD`, `OPTIONS`, `PATCH`, `POST`, and `PUT`. Its rules also cover unnormalized URLs, disallowed characters, semicolons, encoded slashes/backslashes/percents, and invalid header/parameter names and values. Never assume all application-layer attack payloads (such as SQL injection strings inside a valid query parameter) are caught by the HTTP firewall.

## 3. Configuring the Firewall and Testable Error Responses

To make tests assert HTTP 400 deterministically, configure `HttpStatusRequestRejectedHandler` instead of relying on how a given version handles exceptions by default. In an app that already has a `SecurityFilterChain`, simply add the matching `WebSecurityCustomizer`; the full example below uses `permitAll()` **strictly for demonstration purposes** so results are unaffected by login or authorization rules.

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration(proxyBeanMethods = false)
public class FirewallDemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize ->
            authorize.anyRequest().permitAll()
        );
        return http.build();
    }

    @Bean
    WebSecurityCustomizer webSecurityCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();
            web.httpFirewall(firewall);
            web.requestRejectedHandler(
                new HttpStatusRequestRejectedHandler(
                    HttpServletResponse.SC_BAD_REQUEST
                )
            );
        };
    }
}
```

Key takeaways:

- `web.httpFirewall(firewall)` attaches the firewall to `FilterChainProxy`. `StrictHttpFirewall` is Spring Security's default, though declaring it explicitly decouples tests from other project customizations.
- `web.requestRejectedHandler(...)` handles `RequestRejectedException` and sends status 400 in this setup. If replaced with a handler that rethrows the exception or a custom handler, HTTP observations will differ; update expected statuses to match the **actual contract**.
- This setting belongs to **Servlet `WebSecurity`**, not `HttpSecurity.exceptionHandling()`. `AuthenticationEntryPoint` and `AccessDeniedHandler` handle different failure types.
- Normal `@ControllerAdvice` / `@ExceptionHandler` beans are not invoked for requests rejected by the firewall before `DispatcherServlet`.

If the project already defines a `WebSecurityCustomizer`, merge the rule into the existing bean or combine customizers carefully so you do not accidentally alter approved security-bypass or firewall settings.

## 4. Unit Testing: Verifying StrictHttpFirewall Policy Directly

Testing `getFirewalledRequest` directly answers: **does the firewall itself reject this request?** This avoids MVC, Servlet container, and HTTP status noise, making it useful for diagnosing why an integration test failed.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class StrictHttpFirewallPolicyTest {
    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    @Test
    void acceptsNormalGet() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/probe");
        request.setServletPath("/probe");

        assertDoesNotThrow(() -> firewall.getFirewalledRequest(request));
    }

    @Test
    void rejectsTraceMethod() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("TRACE", "/probe");
        request.setServletPath("/probe");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }

    @Test
    void rejectsEncodedSlash() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/probe%2Fhidden");
        request.setServletPath("/probe%2Fhidden");

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request));
    }
}
```

**Caution:** When instantiating `MockHttpServletRequest` manually, specify an explicit method (like `GET`). An empty method is also rejected by `StrictHttpFirewall`, which can make "valid request" tests fail due to a faulty fixture. Setting `servletPath` keeps simulated request fields consistent with the tested URL.

The unit test above verifies firewall policy, **not** that the controller went uncalled, because `DispatcherServlet` is absent here. That requires the Servlet integration test below.

## 5. MockMvc Testing: Proving the Controller Was Never Reached

`MockMvc` must run with Spring Security filters active. For a Spring Boot MVC slice, use `@WebMvcTest` with `@AutoConfigureMockMvc(addFilters = true)`; when setting up manually from `WebApplicationContext`, use `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()` with `spring-security-test`.

The following example is a self-contained test class for **Spring Boot 3.x / Spring Security 6.x**. It explicitly configures a 400 response, permits all requests *past the firewall*, and uses an invocation counter to verify whether the controller ran.

```java
import java.net.URI;
import java.util.concurrent.atomic.AtomicInteger;

import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;
import org.springframework.security.web.firewall.StrictHttpFirewall;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = FirewallMvcTest.ProbeController.class)
@AutoConfigureMockMvc(addFilters = true)
@Import(FirewallMvcTest.TestSecurityConfig.class)
class FirewallMvcTest {

    @Autowired MockMvc mvc;
    @Autowired ProbeController controller;

    @BeforeEach
    void resetInvocations() {
        controller.invocations.set(0);
    }

    @Test
    void validRequestReachesController() throws Exception {
        mvc.perform(get("/probe"))
            .andExpect(status().isOk())
            .andExpect(content().string("reached"));

        assertEquals(1, controller.invocations.get());
    }

    @Test
    void semicolonIsRejectedBeforeController() throws Exception {
        mvc.perform(get(URI.create("/probe;v=1")))
            .andExpect(status().isBadRequest())
            .andExpect(result -> assertNull(result.getHandler()));

        assertEquals(0, controller.invocations.get());
    }

    @Test
    void encodedSlashIsRejectedBeforeController() throws Exception {
        // Use URI directly to preserve "%2F" in the raw path.
        mvc.perform(get(URI.create("/probe%2Fhidden")))
            .andExpect(status().isBadRequest())
            .andExpect(result -> assertNull(result.getHandler()));

        assertEquals(0, controller.invocations.get());
    }

    @Test
    void traceIsRejectedBeforeController() throws Exception {
        mvc.perform(request(HttpMethod.TRACE, URI.create("/probe")))
            .andExpect(status().isBadRequest())
            .andExpect(result -> assertNull(result.getHandler()));

        assertEquals(0, controller.invocations.get());
    }

    @RestController
    static class ProbeController {
        final AtomicInteger invocations = new AtomicInteger();

        @GetMapping("/probe")
        String probe() {
            invocations.incrementAndGet();
            return "reached";
        }
    }

    @Configuration(proxyBeanMethods = false)
    static class TestSecurityConfig {
        @Bean
        SecurityFilterChain testChain(HttpSecurity http) throws Exception {
            return http.authorizeHttpRequests(
                authorize -> authorize.anyRequest().permitAll()
            ).build();
        }

        @Bean
        WebSecurityCustomizer webSecurityCustomizer() {
            return web -> {
                web.httpFirewall(new StrictHttpFirewall());
                web.requestRejectedHandler(
                    new HttpStatusRequestRejectedHandler(
                        HttpServletResponse.SC_BAD_REQUEST
                    )
                );
            };
        }
    }
}
```

In this example, `@WebMvcTest` supplies the needed MVC setup; `@Import` adds the test-specific security chain and firewall. The application requires `spring-boot-starter-security`; tests require `spring-boot-starter-test` in test scope. Add `spring-security-test` in test scope when using `springSecurity()`, `with(user())`, `csrf()`, or other security test utilities.

Breaking down each assertion:

1. **Positive control:** `GET /probe` must return 200 and increment the counter to 1. Without this control, a test asserting 400 could "pass" even if requests never routed to the controller at all.
2. **Response assertion:** `status().isBadRequest()` matches our explicit `HttpStatusRequestRejectedHandler(400)`. Status code alone is never enough to prove firewall interception.
3. **No MVC handler:** `assertNull(result.getHandler())` adds proof that `DispatcherServlet` neither selected nor executed a handler; `invocations == 0` proves the controller method did not run.
4. **Preserve raw URI:** use `URI.create(...)` with `%2F`. Some helpers, HTTP clients, servers, or gateways re-encode or normalize URLs; if the request mutates before hitting the firewall, the test no longer checks the intended input.
5. **Do not conflate mechanisms:** `TRACE` is rejected by the firewall because the method is disallowed; a valid `POST` missing a CSRF token is blocked by the CSRF filter for a completely different reason.

In real projects, you can replace the counter with Mockito `verify(controller, never()).handle(...)` or `verifyNoInteractions(service)` if the controller/service is an injected mock—ensure the mock is the exact instance Spring MVC uses. Checking only "service was never called" is weaker evidence if the controller itself could run and return early without calling the service.

### When Tests Give Misleading Results

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| URL with `;` returns 200 | Security filters missing in `MockMvc`, or firewall allows semicolons | Check `addFilters`, `springSecurity()`, and `WebSecurityCustomizer` |
| Test expects 400 but throws `RequestRejectedException` | Handler rethrows exception instead of returning an HTTP status | Inspect `WebSecurity.requestRejectedHandler` in the test context |
| Suspicious request returns 404/405 | Reached MVC or request was transformed before the firewall | Inspect `MvcResult.getHandler()`, raw URL, and method |
| Request returns 403 | Rejected by CSRF/authorization or another filter | Review security config, HTTP method, and filter trace |
| Valid request test is rejected | Fixture has empty method, altered path, or invalid characters | Build request with explicit method/URI; check with firewall unit test |
| Unit test rejects but live HTTP returns different error | Servlet container or proxy blocked/normalized beforehand | Compare incoming request just past ingress and inspect layer logs |

## 6. Integration Testing Over Real HTTP

`MockMvc` runs Servlet/MVC in a simulated environment and does not replicate how Tomcat/Jetty/Undertow or a reverse proxy decodes and normalizes URLs. For rules depending on raw paths, add `@SpringBootTest(webEnvironment = RANDOM_PORT)` tests using an HTTP client that preserves raw paths, or run manual checks:

```bash
# Send raw path without curl stripping "../" segments.
curl --path-as-is -i 'http://localhost:8080/a/../probe'

# Preserve encoded slash; exact response depends on ingress/container.
curl --path-as-is -i 'http://localhost:8080/probe%2Fhidden'

# Positive control.
curl -i 'http://localhost:8080/probe'
```

These commands illustrate a local environment where `/probe` exists. In real systems, test through the same ingress, domain, TLS, context path, and container configuration used in deployment; never infer "the firewall returned 400" solely from an external HTTP 400. Attributing a rejection to Spring Security requires reliable `RequestRejectedHandler` telemetry or direct firewall tests, alongside proof the endpoint never ran.

In systems with a proxy/WAF, inspect at least three states: **input before the proxy**, **request actually received by the app**, and **final response** (where visibility permits); never log full headers containing tokens or cookies. Log only the rejection reason category, request ID, and suitable counters/metrics to prevent leaking sensitive data or bloating logs.

## 7. Distinguishing Rejection Causes to Avoid False Passes

The HTTP statuses below **do not map one-to-one** to internal components:

| Symptom | Possible origin | Evidence needed |
| --- | --- | --- |
| 400 from configured `RequestRejectedHandler` | `FilterChainProxy` / `HttpFirewall` | Reproduce exception in unit test, handler ran, controller = 0 |
| 400 from invalid body/parameters | MVC binding/validation or container | Controller/handler mapping and `BindingResult` or container error |
| 401 / 403 from authentication/authorization | Security filters and exception handling | Retry with valid principal/role rather than firewall-blocked URL |
| 403 from CSRF | `CsrfFilter` in security chain | Unsafe method request with vs. without CSRF token |
| 404 | MVC found no mapping or ingress rewrote path | Inspect raw URI, servlet path, and handler mapping |
| 405 | MVC matched URL but controller doesn't support HTTP method | Distinguish from methods blocked upfront by the firewall |

Another common pitfall: `web.ignoring().requestMatchers(...)` creates an empty security filter list for matching paths, yet `HttpFirewall` still runs **if the request goes through `FilterChainProxy`**. If the proxy filter is bypassed completely for a URL or blocked earlier, results differ. To allow public endpoints while keeping shared security protections, `permitAll()` inside the security chain is normally preferred.

### When Business Requirements Force Relaxing the Firewall

For example, Spring MVC matrix variables require `;` in paths:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowSemicolon(true);
web.httpFirewall(firewall);
```

This decision alters global `FilterChainProxy` policy. Before enabling it, evaluate interactions with path matchers, URL encoding, container/proxy normalization, and equivalent path forms; then rewrite both **allowed** and **rejected** tests. Avoid `setUnsafeAllowAnyHttpMethod(true)` or `DefaultHttpFirewall` just to turn a red test green. For unnormalized paths, `StrictHttpFirewall` intentionally offers no toggle to disable normalization checks.

## 8. Acceptance Checklist

- [ ] `MockMvc` actually registers `springSecurityFilterChain`; tests never use `addFilters = false`.
- [ ] A baseline valid request returns 200 and proves the controller executed.
- [ ] At least one path/method payload is proven rejected by `StrictHttpFirewall` in a unit test.
- [ ] Integration tests simultaneously prove **the configured error status** and **zero controller execution**.
- [ ] HTTP 400 is never assumed to come from `RequestRejectedException` without checking the failure source.
- [ ] Real HTTP/container raw-URL tests cover encoded paths, dot segments, double slashes, or critical ingress rewrites.
- [ ] Every firewall relaxation has a documented business rationale, path evaluation, and regression tests.

**Applied exercise:** add an endpoint `GET /public/items` and compare three cases: `GET /public/items`, `GET /public/items;v=2`, and `TRACE /public/items`. Record status codes, controller execution counts, and rejection reasons. Then try `setAllowSemicolon(true)` in a **separate test configuration**, and explain why the HTTP 200/404 result of the second case also depends on MVC mapping.

## References

- [Spring Security – HttpFirewall (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security – Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [JavaDoc – StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [JavaDoc – WebSecurity / requestRejectedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/builders/WebSecurity.html)
