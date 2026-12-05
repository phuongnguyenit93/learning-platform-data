# Exceptions When Authentication Is Missing or Permissions Are Insufficient

## 1. Distinguishing Authentication and Authorization

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. A service may reject a call because no `Authentication` was found, because the caller is anonymous, or because the caller is logged in but lacks the required authority. These situations are not synonymous and can lead to different exceptions or HTTP responses.

Two questions must be kept separate:

- **Authentication:** Has the system identified who the caller is?
- **Authorization:** Is the caller permitted to perform this action?

For example, a service allows only the `invoice:approve` authority to invoke `approve`. There are four common states:

1. `SecurityContext` contains no `Authentication`.
2. It contains an `AnonymousAuthenticationToken`, meaning the request is unauthenticated, yet the anonymous mechanism placed a placeholder principal.
3. A valid `Authentication` is present, but it lacks `invoice:approve`.
4. `Authentication` is present and holds `invoice:approve`.

States 1 and 2 both represent an unauthenticated user, yet they differ technically. State 3 is authenticated but lacks permission. Therefore, do not return a generic "login failed" message for every situation, and do not assume every authorization failure produces 401.

After this lesson, you will be able to:

- Distinguish `AuthenticationException`, `AuthenticationCredentialsNotFoundException`, and `AccessDeniedException`.
- Understand the roles of `AnonymousAuthenticationToken`, `AuthenticationTrustResolver`, and `AuthorizationDeniedException` in modern versions.
- Explain how `ExceptionTranslationFilter` translates errors into 401 or 403 in Servlet applications.
- Configure `AuthenticationEntryPoint` and `AccessDeniedHandler` to return consistent responses.
- Test missing `Authentication`, anonymous, missing authority, and authorized cases with `@WithMockUser`, `@WithAnonymousUser`, and `MockMvc`.
- Test WebFlux with `WebTestClient`, understanding Reactive `SecurityContext` and the corresponding handlers.
- Avoid catching overly broad exceptions, losing security context, or leaking internal messages to clients.

> **Version scope:** The main examples use Spring Security 6.x, Spring Boot 3.x, and JUnit 5. Spring Security 7.x continues to use the modern authorization manager model. Specific exception classes or internal details can differ between interceptor generations; in application code, prefer catching a stable superclass such as `AccessDeniedException` when handling authorization denials. HTTP statuses also depend on the configured entry point, filter chain, and exception handlers.

## 2. States and Exception Types

| State | Meaning | Possible exceptions | How it is handled at the HTTP layer |
|---|---|---|---|
| No `Authentication` in `SecurityContext` | No authentication object exists to evaluate the current principal. | Some older interceptors/mechanisms may throw `AuthenticationCredentialsNotFoundException`; with modern authorization managers, the expression is not granted and may raise `AccessDeniedException` or `AuthorizationDeniedException`. | If the error passes through the Spring Security filter chain, it is typically forwarded to `AuthenticationEntryPoint`. |
| `AnonymousAuthenticationToken` | Request carries an anonymous principal, not a logged-in user. | Method security denial typically raises `AccessDeniedException` or a subclass. | `ExceptionTranslationFilter` recognizes anonymous status and delegates to `AuthenticationEntryPoint`. |
| Authenticated but missing authority | Principal is valid, yet lacks the required permission. | `AccessDeniedException`; on versions with `AuthorizationDeniedException`, it is a subclass carrying `AuthorizationResult`. | Typically 403 Forbidden via `AccessDeniedHandler`. |
| Authenticated and authorized | Authorization policy grants the call. | No exception from that authorization decision. | Request proceeds and the controller returns normally, e.g., 200 OK. |
| Authentication failure | Credentials/token invalid, expired, or failing the authentication mechanism. | `AuthenticationException` subclasses such as `BadCredentialsException` or `InsufficientAuthenticationException`. | `AuthenticationEntryPoint` handles the challenge/401 or redirect per configuration. |

### 2.1. `AuthenticationException`

`AuthenticationException` is the base class for authentication failures. Examples:

- `BadCredentialsException`: invalid credentials.
- `InsufficientAuthenticationException`: the current authentication level is insufficient for the request.
- `AuthenticationCredentialsNotFoundException`: no required `Authentication` was found in `SecurityContext` in mechanisms that require one.

These exceptions indicate authentication or credentials failed to satisfy requirements. They are not equivalent to a logged-in user lacking a business authority.

### 2.2. `AccessDeniedException` and `AuthorizationDeniedException`

`AccessDeniedException` indicates the caller is not permitted to perform an action. Method security may throw this exception when a `@PreAuthorize` expression evaluates to `false`.

Modern Spring Security releases include `AuthorizationDeniedException`, which extends `AccessDeniedException` and carries the authorization result. When writing handlers compatible across versions, handling `AccessDeniedException` covers its subclasses as well.

Example:

~~~java
@PreAuthorize("hasAuthority('invoice:approve')")
public String approve(String invoiceId) {
    return "APPROVED-" + invoiceId;
}
~~~

If `Authentication` holds `invoice:read` but not `invoice:approve`, the caller is authenticated yet lacks permission. This is an authorization denial, typically represented by `AccessDeniedException` at the method layer.

### 2.3. `AuthenticationCredentialsNotFoundException` Is Not Another Name for 403

`AuthenticationCredentialsNotFoundException` belongs to the `AuthenticationException` hierarchy. It typically appears when a security component requires `Authentication` to exist and `SecurityContext` is empty, particularly in legacy interceptors or configurations.

With modern authorization managers and method security expressions, an absent `Authentication` can also simply cause the expression to deny access and raise `AccessDeniedException` or `AuthorizationDeniedException`. Therefore, do not assert that every `@PreAuthorize` invocation on an empty `SecurityContext` must throw `AuthenticationCredentialsNotFoundException`. Verify the exception thrown by the exact version and interceptor your application uses.

In a web request, `AnonymousAuthenticationFilter` normally places an `AnonymousAuthenticationToken` when no `Authentication` exists yet. Consequently, "not logged in" over HTTP usually flows through the anonymous branch rather than reaching the controller with an empty `SecurityContext`.

## 3. Anonymous vs. `SecurityContext` Without `Authentication`

Spring Security can populate a representative `Authentication` for anonymous callers so downstream components observe a consistent security state.

~~~mermaid
flowchart TD
    A["Request enters security filter chain"] --> B{"Authentication present?"}
    B -- "Yes" --> C["Use authenticated principal"]
    B -- "No" --> D["AnonymousAuthenticationFilter"]
    D --> E["AnonymousAuthenticationToken"]
    C --> F["Method-security interceptor"]
    E --> F
    F --> G{"Authorization granted?"}
    G -- "Yes" --> H["Execute business logic"]
    G -- "No" --> I{"Anonymous caller / insufficient trust?"}
    I -- "Yes" --> J["AuthenticationEntryPoint"]
    I -- "No" --> K["AccessDeniedHandler"]
~~~

Key points to remember:

- `AnonymousAuthenticationToken` is an `Authentication` object, but it does not mean the user is logged in.
- `AuthenticationTrustResolver` is used by Spring Security to detect anonymous or remember-me status during denial handling.
- In expressions, `isAnonymous()` and `isAuthenticated()` express principal state; an anonymous token is not considered an authenticated user under these expressions.
- An empty `SecurityContext` when calling a service directly outside a web request differs from an HTTP request that passed through `AnonymousAuthenticationFilter`.

If an application invokes a service from a scheduler, message listener, or plain non-web test, do not assume an anonymous token is always present. Explicitly populate `SecurityContext` if the task runs under a service account, or design the method not to require a user context when intended.

## 4. Method Security Configuration and Sample Service

Enable method security in the Spring context:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

Create a service with a method requiring a specific authority:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    @PreAuthorize("hasAuthority('invoice:approve')")
    public String approve(String invoiceId) {
        return "APPROVED-" + invoiceId;
    }

    @PreAuthorize("hasAuthority('invoice:read')")
    public String read(String invoiceId) {
        return "INVOICE-" + invoiceId;
    }
}
~~~

In real applications, you can include `isAuthenticated()` to make the intent even clearer:

~~~java
@PreAuthorize(
    "isAuthenticated() and hasAuthority('invoice:approve')"
)
public String approve(String invoiceId) {
    // ...
}
~~~

`hasAuthority` already denies anonymous callers unless they hold that authority. Adding `isAuthenticated()` helps readers understand the login requirement, though it does not replace the authority check. Never grant `invoice:approve` to an anonymous principal.

**Condition for annotations to run:** `InvoiceService` must be a Spring bean and calls must pass through the method-security proxy. Do not use `new InvoiceService()` in tests to verify `@PreAuthorize`; inject the bean from the Spring application context.

## 5. When Do Method Security Errors Become 401 or 403?

A Java exception from a service does not carry an HTTP status on its own. Mapping occurs when the exception passes through the appropriate web handling layer.

### 5.1. Servlet: `ExceptionTranslationFilter`

In Spring Security Servlet, `ExceptionTranslationFilter` translates `AuthenticationException` and `AccessDeniedException` into HTTP behavior:

- `AuthenticationException` is delegated to `AuthenticationEntryPoint`.
- `AccessDeniedException` from an anonymous or insufficiently trusted caller is typically delegated to `AuthenticationEntryPoint` to initiate authentication.
- `AccessDeniedException` from a fully authenticated principal is typically delegated to `AccessDeniedHandler`.

~~~mermaid
flowchart TD
    A["Exception from controller/service/filter"] --> B{"AuthenticationException?"}
    B -- "Yes" --> C["AuthenticationEntryPoint"]
    B -- "No" --> D{"AccessDeniedException?"}
    D -- "No" --> E["Other exception handler"]
    D -- "Yes" --> F{"Anonymous / insufficient trust?"}
    F -- "Yes" --> C
    F -- "No" --> G["AccessDeniedHandler"]
    C --> H["401 or redirect/challenge per config"]
    G --> I["403 Forbidden"]
~~~

Typical outcomes with HTTP Basic:

| Caller | Method decision | Typical response |
|---|---|---|
| Unauthenticated / anonymous | Method requires `invoice:approve` | 401 Unauthorized via `AuthenticationEntryPoint`; challenge or redirect per configuration |
| Logged in, only has `invoice:read` | Method requires `invoice:approve` | 403 Forbidden |
| Logged in, has `invoice:approve` | Allowed | 200 OK if controller returns normally |

**401 and 403 are not decided by the annotation alone.** The entry point, authentication type, trust level, URL authorization, and application handlers all shape the response. With form login, the entry point may redirect to a login page instead of returning JSON 401. With bearer token APIs, the challenge is typically 401 and may include `WWW-Authenticate`.

### 5.2. Direct Method Calls Have No HTTP Status

In tests invoking `InvoiceService.approve()` directly, expect a return value or a Java exception. Do not assert 401/403 because there is no servlet response. Service tests should assert `AccessDeniedException` or the appropriate subclass; `MockMvc` tests assert HTTP statuses.

Similarly, if a scheduler invokes a service without a web request, `ExceptionTranslationFilter` is not involved. Background jobs must handle exceptions at the scheduler/job boundary or establish a service identity by design.

## 6. Configuring `AuthenticationEntryPoint` and `AccessDeniedHandler`

For APIs, standardize responses for unauthenticated callers and authenticated callers lacking permissions. Servlet example using HTTP Basic and returning consistent statuses:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .exceptionHandling(exceptions -> exceptions
                .authenticationEntryPoint((request, response, exception) -> {
                    response.setStatus(HttpStatus.UNAUTHORIZED.value());
                    response.setContentType("application/json");
                    response.setHeader("Cache-Control", "no-store");
                })
                .accessDeniedHandler((request, response, exception) -> {
                    response.setStatus(HttpStatus.FORBIDDEN.value());
                    response.setContentType("application/json");
                }))
            .build();
    }
}
~~~

`anyRequest().permitAll()` here is solely to let requests reach the controller and isolate method security in this exercise. Do not use it as the default policy in real applications. In production, configure URL authorization per requirements, such as `authenticated()` for protected APIs, and declare public routes intentionally.

Handlers should return generic messages without exposing stack traces, SQL, internal class names, policy expressions, or sensitive data in the response. You can log exceptions server-side with a request ID/correlation ID and sufficient diagnostic context, while never logging access tokens, passwords, or credentials.

If your application requires a standardized JSON error body, use `ObjectMapper` or `ProblemDetail` to serialize a stable structure. Keep the 401 and 403 branches distinct so clients know whether authentication or different permissions are required.

### Do Not Catch Overly Broad Exceptions

Never write a handler catching `RuntimeException` and turning every failure into 403. That masks programming bugs, database errors, timeouts, or business errors as "insufficient permissions." Handle `AuthenticationException` and `AccessDeniedException` at the security boundary; handle business errors like missing resources with dedicated exceptions/handlers.

## 7. Testing Method Security Directly with `@WithMockUser`

Service tests verify policies independently of the filter chain. Use `@SpringBootTest` to load the real bean:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class InvoiceMethodSecurityTest {

    @Autowired
    InvoiceService invoices;

    @Test
    @WithMockUser(username = "lan", authorities = "invoice:approve")
    void callerWithApproveAuthorityCanApprove() {
        assertEquals("APPROVED-INV-42", invoices.approve("INV-42"));
    }

    @Test
    @WithMockUser(username = "lan", authorities = "invoice:read")
    void authenticatedCallerWithoutApproveAuthorityIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> invoices.approve("INV-42"));
    }

    @Test
    @WithAnonymousUser
    void anonymousCallerIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> invoices.approve("INV-42"));
    }

    @Test
    void noAuthenticationInSecurityContextIsDenied() {
        org.springframework.security.core.context.SecurityContextHolder
            .clearContext();

        assertThrows(AccessDeniedException.class,
            () -> invoices.approve("INV-42"));
    }

    @Test
    @WithMockUser(username = "lan", authorities = "invoice:approve")
    void callerWithApproveAuthorityCanRead() {
        assertEquals("INVOICE-INV-42", invoices.read("INV-42"));
    }
}
~~~

Essential cases to cover:

- Right authority: method executes.
- Authenticated with wrong authority: method is denied.
- Anonymous: method is denied.
- No `Authentication` in `SecurityContext`: method is denied under modern policies.

Depending on the interceptor and version, an absent `Authentication` may throw `AuthenticationCredentialsNotFoundException` instead of `AccessDeniedException`. If your codebase includes legacy components or custom interceptors, assert the exact exception type your configuration produces; do not assume every stack throws the same class.

`@WithMockUser` creates a user with role `USER` by default if no roles/authorities are specified. Thus, if a method requires `invoice:approve`, declare `authorities` explicitly. `@WithAnonymousUser` sets an anonymous authentication to test the anonymous branch explicitly.

### Checking `AuthenticationCredentialsNotFoundException`

If a specific security component in your application requires `Authentication` to exist and throws `AuthenticationCredentialsNotFoundException` when `SecurityContext` is empty, write a dedicated test for that component. That is a contract of that specific interceptor/configuration, not a universal assertion for every modern `@PreAuthorize`.

## 8. HTTP Servlet Testing with `MockMvc`

To verify exception-to-HTTP mapping, the controller invokes the real service:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/invoices")
public class InvoiceController {

    private final InvoiceService invoices;

    public InvoiceController(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @GetMapping("/{id}/approve")
    public String approve(@PathVariable String id) {
        return invoices.approve(id);
    }
}
~~~

`MockMvc` test with Spring Boot 3.x:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InvoiceHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void unauthenticatedRequestGets401() throws Exception {
        mvc.perform(get("/invoices/INV-42/approve"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedCallerWithoutAuthorityGets403() throws Exception {
        mvc.perform(get("/invoices/INV-42/approve")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("invoice:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void callerWithAuthorityGets200() throws Exception {
        mvc.perform(get("/invoices/INV-42/approve")
                .with(user("lan").authorities(
                    new SimpleGrantedAuthority("invoice:approve"))))
            .andExpect(status().isOk())
            .andExpect(content().string("APPROVED-INV-42"));
    }
}
~~~

These expectations depend on `ApiSecurityConfig` with the HTTP Basic entry point, access denied handler, controller, and real service. Requests without a user go through anonymous authentication and are denied by method security; `ExceptionTranslationFilter` sends the anonymous branch to the entry point. Requests with a user lacking the authority are sent to `AccessDeniedHandler`.

If the application uses form login, the anonymous test may receive a redirect instead of 401. If the request is blocked by URL authorization before reaching the controller, a 403 test may never hit method security. In this exercise, `permitAll()` intentionally isolates the method layer; real applications must have appropriate URL policies.

### Using `@WithMockUser` on `MockMvc` Tests

You can also place `@WithMockUser` on a test method/class to populate `SecurityContext` for requests. However, when testing multiple permission sets in the same class, the `.with(user(...))` request post-processor makes each request's principal explicit. Do not mix both approaches arbitrarily and lose track of which authentication a request actually uses.

### Mock JWT, OAuth2, and OIDC

For a resource server, use `jwt()` from Spring Security Test to synthesize a mock `JwtAuthenticationToken` with matching authorities:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mvc.perform(get("/invoices/INV-42/approve")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("invoice:approve"))))
    .andExpect(status().isOk());
~~~

OAuth2 Login/OIDC Login have dedicated helpers such as `oauth2Login()` and `oidcLogin()`. These helpers test authorization using a test-built `Authentication`; they do not verify JWT signatures, issuer, audience, token expiration, or authorization code exchange with a real identity provider. To test token validation, write separate integration tests for the decoder/converter and resource server configuration.

## 9. WebFlux: `AuthenticationEntryPoint` and `ServerAccessDeniedHandler`

Reactive web uses its own handler interfaces:

- `ServerAuthenticationEntryPoint` handles unauthenticated or insufficiently authenticated requests.
- `ServerAccessDeniedHandler` handles authenticated callers lacking permissions.

WebFlux configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .exceptionHandling(exceptions -> exceptions
                .authenticationEntryPoint((exchange, exception) -> {
                    exchange.getResponse().setStatusCode(
                        HttpStatus.UNAUTHORIZED
                    );
                    return exchange.getResponse().setComplete();
                })
                .accessDeniedHandler((exchange, exception) -> {
                    exchange.getResponse().setStatusCode(
                        HttpStatus.FORBIDDEN
                    );
                    return exchange.getResponse().setComplete();
                }))
            .build();
    }
}
~~~

`permitAll()` here is only for this exercise so requests reach the controller and method security decides. HTTP Basic is enabled so the configuration has an authentication entry point; in real applications, replace it with the appropriate policy and authentication mechanism.

Reactive service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveInvoiceService {

    @PreAuthorize("hasAuthority('invoice:approve')")
    public Mono<String> approve(String id) {
        return Mono.just("APPROVED-" + id);
    }
}
~~~

Controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/reactive/invoices")
public class ReactiveInvoiceController {

    private final ReactiveInvoiceService invoices;

    public ReactiveInvoiceController(ReactiveInvoiceService invoices) {
        this.invoices = invoices;
    }

    @GetMapping("/{id}/approve")
    public Mono<String> approve(@PathVariable String id) {
        return invoices.approve(id);
    }
}
~~~

`WebTestClient` test:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveInvoiceSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousCallerGets401() {
        client.get().uri("/reactive/invoices/INV-42/approve")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedCallerWithoutAuthorityGets403() {
        client.mutateWith(mockUser("lan").authorities(
                new SimpleGrantedAuthority("invoice:read")))
            .get().uri("/reactive/invoices/INV-42/approve")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void authorizedCallerGets200() {
        client.mutateWith(mockUser("lan").authorities(
                new SimpleGrantedAuthority("invoice:approve")))
            .get().uri("/reactive/invoices/INV-42/approve")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("APPROVED-INV-42");
    }
}
~~~

These tests assume the application genuinely runs WebFlux and loads `ReactiveSecurityConfig`, `ReactiveInvoiceController`, and `ReactiveInvoiceService`. Reactive `SecurityContext` propagates in Reactor Context; do not read `SecurityContextHolder` as if it were a Servlet `ThreadLocal` flow. `WebTestClient` sends the request and subscribes to the `Mono`, allowing the method security decision to be observed.

When testing a `Mono`-returning service directly, subscribe using `StepVerifier` or a subscriber with Reactor Context. Merely calling `approve("INV-42")` to obtain a publisher without subscribing does not prove method authorization ran.

### JWT/OAuth2/OIDC on WebFlux

Spring Security Test provides corresponding Reactive helpers such as `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()`. They build mock authentication for authorization testing. Supply the exact authority required by the method; for instance, `invoice:approve` is not automatically equivalent to `SCOPE_invoice.approve`. To test scope converters, use the authority generated by the converter or test the converter separately.

## 10. Separating Authorization Errors from Business Errors

Not every exception from a service is a security error:

| Error category | Example | Appropriate handling |
|---|---|---|
| Unauthenticated | Missing credentials or invalid token | `AuthenticationEntryPoint` / authentication mechanism; usually 401 or redirect. |
| Insufficient permissions | Principal exists but lacks `invoice:approve` | `AccessDeniedHandler`; usually 403. |
| Resource not found | Invoice ID does not exist | Business exception / 404 per API contract. |
| Invalid state/data | Invoice status does not allow approval | Validation or business exception; may be 400/409 per contract. |
| Infrastructure failure | Database timeout, downstream dependency error | Operational error handling; do not convert into 403. |

If a user is not allowed to know whether a resource exists, an API may intentionally return the same response for "not found" and "forbidden" to avoid information disclosure. That is an explicit anti-enumeration design choice that should be applied consistently, not a rule that every `AccessDeniedException` must become 404.

For exceptions thrown by method security after the controller has begun handling a request, ensure they reach security exception translation or a handler tailored for that error type. Avoid an `@ExceptionHandler(RuntimeException.class)` that arbitrarily returns 200/500 and accidentally swallows `AccessDeniedException`.

## 11. Common Testing Mistakes

| Symptom | Cause | How to fix |
|---|---|---|
| Service test expects 401 but gets an exception. | Direct Java calls have no HTTP response. | Assert exceptions in service tests; assert statuses in `MockMvc`/`WebTestClient`. |
| No `Authentication` present, yet `AuthenticationCredentialsNotFoundException` is not thrown. | Modern `AuthorizationManager` can signal denial via `AccessDeniedException`/`AuthorizationDeniedException`. | Assert per your interceptor/version contract; do not assume a single exception across all setups. |
| Anonymous and wrong-authority user return the same status. | Test fails to distinguish anonymous principal from authenticated principal. | Use `@WithAnonymousUser` or credential-less requests for 401; use `user(...)` with wrong authority for 403. |
| `MockMvc` anonymous test returns 302. | Form login entry point redirects to the login page. | Inspect the HTTP entry point; only assert 401 if the API is configured to return 401. |
| `MockMvc` returns 403 even when the service policy allows. | URL authorization or CSRF blocks the request before reaching the service. | Inspect the filter chain; combine service tests and HTTP tests. |
| User lacking permission can still call the service. | Method security not enabled, bean not proxied, or test instantiated service manually. | Enable `@EnableMethodSecurity` and inject the real bean. |
| Test has `@WithMockUser`, yet request uses a different authentication. | A request post-processor or test setup overrides `SecurityContext`. | Pick one clear way to establish the principal per test. |
| WebFlux loses `Authentication` inside the policy. | Reading `SecurityContext` from `ThreadLocal` or test failed to populate Reactor Context. | Use reactive security configurers and `ReactiveSecurityContextHolder` where needed. |
| Handler leaks exception details to clients. | Returning `exception.getMessage()` or stack trace in response body. | Return generic error codes and log details server-side safely. |
| All `RuntimeException` errors turn into 403. | Overly broad handler masks business/infrastructure failures. | Handle only `AuthenticationException` and `AccessDeniedException` at the security boundary. |
| Mock JWT is treated as real token validation. | Test helper only builds a mock `Authentication`. | Separate authorization tests from token decoder/issuer/signature integration tests. |

## 12. Practice Exercises and Completion Criteria

1. Create `InvoiceService` with `@PreAuthorize("hasAuthority('invoice:approve')")`, enable `@EnableMethodSecurity`, and inject the real bean into tests.
2. Use `@WithMockUser(authorities = "invoice:approve")` to prove the call succeeds; use `invoice:read` to prove an authenticated caller lacking permission is denied.
3. Use `@WithAnonymousUser` to test anonymous access; write a test without setting `Authentication` to observe behavior when `SecurityContext` is empty in your version.
4. Record the actual exceptions thrown in both cases above. Explain when `AuthenticationCredentialsNotFoundException` can occur and why `AuthorizationDeniedException`/`AccessDeniedException` can result from a modern authorization manager.
5. Configure `AuthenticationEntryPoint` and `AccessDeniedHandler`; use `MockMvc` to verify 401, 403, and 200 with HTTP Basic.
6. Swap the entry point to form login or another setup and observe why anonymous callers may receive a redirect instead of 401.
7. On WebFlux, enable `@EnableReactiveMethodSecurity`, configure `ServerAuthenticationEntryPoint` and `ServerAccessDeniedHandler`, and use `WebTestClient` to test anonymous, missing authority, and sufficient authority.
8. Try JWT/OAuth2/OIDC helpers to create mock `Authentication`. Distinguish authorization results from genuine token validation.
9. Create a business exception such as `InvoiceNotFoundException` and ensure the security handler does not convert it into 403.
10. Review error responses to ensure stack traces, credentials, or internal policy details are never exposed.

**Completion criteria:** Learners distinguish missing `Authentication`, anonymous, and authenticated-but-unauthorized states; understand Java exceptions at the method layer versus HTTP responses at the web layer; and test both allowed and denied cases using real Spring beans, `MockMvc`, and `WebTestClient`. Handler configurations must return appropriate responses without blurring authentication errors, authorization errors, and business errors.

## References

- [Spring Security 6.5 — Exception Translation](https://docs.spring.io/spring-security/reference/6.5/servlet/architecture.html)
- [Spring Security 6.5 — Authentication Architecture](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/architecture.html)
- [Spring Security 6.5 — Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5 — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
- [Spring Security 6.5 — Reactive Exception Handling](https://docs.spring.io/spring-security/reference/6.5/reactive/configuration/webflux.html)
