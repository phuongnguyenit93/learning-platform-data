# Enabling Method Security Using the Target Version's Mechanism

## 1. Objectives and Scope

In a Spring application, URL protection configuration only decides who can pass through the HTTP layer. A business operation can also be called from another controller, a message consumer, a scheduler, or an internal bean. **Method security** places access policies directly on methods of Spring-managed beans, so invocations are checked before or after execution according to the declared policy.

This lesson belongs to the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module. The focus is on enabling the right method security mechanism for the Spring Security generation in use, understanding how enforcement works, and verifying it with `spring-security-test` on Servlet or Reactive applications. After this lesson, you will be able to:

- Choose `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity` appropriate to your stack and version, rather than copying legacy configurations out of habit.
- Distinguish policies on `SecurityFilterChain`/`SecurityWebFilterChain` from policies on methods, and understand why both need to be tested.
- Write and test `@PreAuthorize`, and understand the semantics of `@PostAuthorize`, `@Secured`, `@RolesAllowed`, and actual authorities in `SecurityContext`.
- Use `@WithMockUser`, MockMvc, WebTestClient, and mock authentication objects to prove allowed, denied, and unauthenticated cases.
- Diagnose cases where an annotation is present but has no effect, especially beans bypassing Spring proxies and self-invocation.

> **Version Selection Rule:** The actual *Spring Security* version in the dependency graph determines which annotations and mechanisms are available. Spring Boot usually manages versions via a BOM, but the Boot version is not the name of the annotation. The main Java examples focus on the modern Spring Security 6.x API; the same selection principles apply to the 7.x line. When using Boot 4.x/Security 7.x, check the imports for test auto-configuration against your project's Boot version.

## 2. What Problem Does Method Security Solve?

Suppose the API `GET /invoices/42` is permitted for logged-in users. That is only the URL access condition. The business policy might require the `invoice:read` authority, or allow only the invoice owner to read its contents.

```text
Client / test
     |
     v
Spring Security HTTP filter chain
     |  Check authentication, URL, CSRF, ...
     v
Controller  ---> InvoiceService (Spring bean via proxy)
                       |
                       v
                 Method interceptor
                 @PreAuthorize(...)
                       |
             +---------+---------+
             |                   |
           Allow                Deny
             |                   |
             v                   v
        Business method     AccessDeniedException
```

HTTP policies and method security are **two distinct layers of control**. A URL may pass the HTTP check and then be blocked at the service layer. Conversely, if only the URL is protected and the service has no policy of its own, calls outside the HTTP flow may not be checked according to business requirements.

`@PreAuthorize` checks **before** the method body runs. `@PostAuthorize` checks **after** a result is returned, which is suitable for certain policies that depend on the returned data; because the method body has already executed, `@PostAuthorize` should not be used alone to protect operations with side effects such as transferring money, deleting data, or sending notifications.

## 3. Choosing Annotations by Version and Stack

| Environment | Method security enablement mechanism | Notes |
|---|---|---|
| Servlet, Spring Security 6.x (typically with Boot 3.x) | `@EnableMethodSecurity` | Modern mechanism based on `AuthorizationManager`; `@PreAuthorize`/`@PostAuthorize` are enabled by default. |
| Servlet, Spring Security 7.x (typically with Boot 4.x) | `@EnableMethodSecurity` | Retains the modern method security model; verify library and import compatibility when upgrading Boot. |
| Reactive WebFlux, Spring Security 6.x/7.x | `@EnableReactiveMethodSecurity` | Method security operates with the reactive security context on Reactor; protected methods typically return `Mono`/`Flux`. |
| Legacy projects using Spring Security 5.x | May encounter `@EnableGlobalMethodSecurity(prePostEnabled = true)` | Legacy configuration. `@EnableMethodSecurity` appeared in Spring Security 5.6 and is the migration path for projects on supported versions. |

Example migrating from the legacy configuration:

```java
// Legacy approach in some Spring Security 5.x projects:
@Configuration
@EnableGlobalMethodSecurity(prePostEnabled = true)
class LegacyMethodSecurityConfig { }

// Usage in modern Spring Security:
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig { }
```

An easily overlooked difference: `@EnableMethodSecurity` enables pre/post annotations by default, so `prePostEnabled = true` is not needed. However, **`@Secured` and JSR-250 `@RolesAllowed` are not enabled by default**; if you need these annotations, configure them explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity(securedEnabled = true, jsr250Enabled = true)
public class MethodSecurityConfig {
}
```

With Spring Security 6+/Spring Boot 3+, `@RolesAllowed` uses the `jakarta.annotation.security.RolesAllowed` package. Very old examples using `javax.annotation.security` may need their imports updated when upgrading to the Jakarta generation.

**Do not mix the legacy and modern configuration mechanisms in the same application.** Check the resolved Spring Security version, choose the corresponding mechanism, and maintain a single intentional source of method security configuration. Annotations on a service will not take effect merely because `spring-boot-starter-security` was added: the application must actually enable method security.

## 4. Preparing Dependencies and Servlet Configuration

In a Spring Boot project using Maven, the main and test dependencies are typically:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Equivalent Gradle Kotlin DSL:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-security")
testImplementation("org.springframework.boot:spring-boot-starter-test")
testImplementation("org.springframework.security:spring-security-test")
```

In a Boot project whose dependencies are managed by a BOM, you typically **do not declare a separate version** for `spring-security-test`; let the BOM select the version matching the other Spring Security modules. If you do not use a BOM, you must align module versions according to the project's dependency management.

Enable method security with a class that is component-scanned or imported via `@Import` into the application context:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

This annotation registers the interceptors for method authorization. At runtime, Spring AOP typically creates a proxy for the bean to be protected; calls going **through the proxy** are checked by the interceptor. You do not need to write a `MethodSecurityInterceptor` manually just to use standard `@PreAuthorize`.

Example service enforcing both a specific authority and an admin role:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    @PreAuthorize("hasAuthority('invoice:read')")
    public String read(String invoiceId) {
        // Illustration; a real project would read data from a repository.
        return "INV-" + invoiceId;
    }

    @PreAuthorize("hasRole('ADMIN')")
    public String approve(String invoiceId) {
        // Illustration; a real project would perform approval business logic.
        return "APPROVED-" + invoiceId;
    }
}
```

`hasAuthority('invoice:read')` matches the granted authority **literally**. `hasRole('ADMIN')` checks for the `ROLE_ADMIN` authority by default. Therefore `@WithMockUser(roles = "ADMIN")` matches `hasRole('ADMIN')`, while `@WithMockUser(authorities = "invoice:read")` matches `hasAuthority('invoice:read')`. Do not manually add the `ROLE_` prefix to the `roles` argument of `@WithMockUser`.

If the system grants permissions via an OAuth2 access token, the default JWT resource server converter typically maps a scope like `invoices.read` to the authority `SCOPE_invoices.read`. In that case the expression must match the actual convention, such as `hasAuthority('SCOPE_invoices.read')`; do not assume `invoice:read`, `ROLE_ADMIN`, and `SCOPE_invoices.read` are equivalent permissions.

## 5. Why Test Both HTTP and Method Layers?

Add a controller to provide an HTTP path to the service:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/invoices")
public class InvoiceController {
    private final InvoiceService service;

    public InvoiceController(InvoiceService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public String read(@PathVariable String id) {
        return service.read(id);
    }
}
```

To isolate the effect of method security in this example, configure HTTP to allow requests to reach the controller and enable HTTP Basic for a clear response when unauthenticated:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

`permitAll()` here is designed **for testing illustration only**: requests are forwarded to the service, yet `@PreAuthorize` still requires the principal to have `invoice:read`. In production, define an appropriate HTTP policy rather than applying `permitAll()` application-wide. For the GET example, CSRF is not an interfering condition; when adding POST/PUT/DELETE, tests must handle CSRF and the corresponding HTTP policies.

On the Servlet stack, the expected outcomes when calling `GET /invoices/42` through the filter chain are as follows:

| Caller | Authority | Expected outcome | Decision source |
|---|---|---|---|
| Unauthenticated | None | **401 Unauthorized** with the HTTP Basic configuration above | No authentication accepted by the method; the HTTP Basic entry point returns 401. |
| Authenticated | `invoice:write` | **403 Forbidden** | Authentication is valid, but `@PreAuthorize` denies access. |
| Authenticated | `invoice:read` | **200 OK**, body `INV-42` | The method interceptor allows the service call. |

**Note:** 401 and 403 are response codes at the **HTTP layer**, not the direct result of a Java call to a service. In pure service tests, expect the corresponding exception (such as `AccessDeniedException`), not an HTTP status code.

## 6. Testing Method Security Directly with `@WithMockUser`

This is a concise way to prove that the interceptor is registered and active. The test must initialize a Spring context to obtain the proxied bean; instantiating `new InvoiceService()` yourself bypasses method security.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class InvoiceServiceSecurityTest {

    @Autowired
    InvoiceService service;

    @Test
    @WithMockUser(authorities = "invoice:read")
    void userWithReadAuthorityCanRead() {
        assertEquals("INV-42", service.read("42"));
    }

    @Test
    @WithMockUser(authorities = "invoice:write")
    void userWithoutReadAuthorityIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> service.read("42"));
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanApprove() {
        assertEquals("APPROVED-42", service.approve("42"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void ordinaryUserCannotApprove() {
        assertThrows(AccessDeniedException.class,
            () -> service.approve("42"));
    }
}
```

`@WithMockUser` creates a test `Authentication` in `SecurityContext` without querying a user database and without proving that a real password, OAuth2 token, or JWT signature was verified. This service test answers the question: **given an authentication with a certain set of authorities, does the method security annotation allow or block the call?**

You can add a `@WithAnonymousUser` case or omit the annotation to test unauthenticated calls. The specific exception at the method layer may vary depending on the security context state, but the principle to prove is that callers cannot execute business logic when the policy requires permissions they lack.

A good test suite should include both **allowed and denied cases**. Checking only `200 OK` or only successful service calls is not enough to detect a forgotten `@EnableMethodSecurity`: when the interceptor is not enabled, unauthorized calls can also succeed.

## 7. End-to-End Verification on HTTP Servlet with MockMvc

To also verify the HTTP chain, use `@SpringBootTest`, `@AutoConfigureMockMvc`, and `spring-security-test`. In Spring Boot 3.x, the import for `@AutoConfigureMockMvc` is `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`; test auto-configuration packages in Boot 4.x are reorganized, so use the import matching your running version.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InvoiceHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCallerGets401() throws Exception {
        mvc.perform(get("/invoices/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(authorities = "invoice:write")
    void wrongAuthorityGets403() throws Exception {
        mvc.perform(get("/invoices/42"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "invoice:read")
    void correctAuthorityGets200() throws Exception {
        mvc.perform(get("/invoices/42"))
            .andExpect(status().isOk())
            .andExpect(content().string("INV-42"));
    }
}
```

The 401/403/200 expectations above depend on **the exact HTTP Basic configuration shown in section 5** and the `@PreAuthorize` service in section 4. If replaced by form login, a custom exception handler, a resource server, or a different URL policy, the HTTP result may differ. Always verify against the actual configuration rather than assuming every application must return the same status.

When building `MockMvcBuilders.webAppContextSetup(context)` manually, you must integrate Spring Security test, such as `.apply(springSecurity())`, so the filter chain and request post-processors work as expected. `@AutoConfigureMockMvc` in a Boot application with Spring Security usually handles this integration.

When testing a resource server using JWT, you can synthesize a mock authentication on the request:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// In a MockMvc test, when the service requires SCOPE_invoices.read:
mvc.perform(get("/invoices/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_invoices.read"))))
    .andExpect(status().isOk());
```

The JWT snippet above **is only valid if the service's policy also uses** `hasAuthority('SCOPE_invoices.read')`; the example service in section 4 requires `invoice:read`, so you need to update the expression or grant the matching authority before running the test. `jwt()` mocks the authentication result to test authorization; it does not verify token signatures, issuer, audience, or network calls to an identity provider. For OAuth2 Login/OIDC on Servlet, `oauth2Login()` and `oidcLogin()` similarly provide mock authentication state suited to tests for those flows.

## 8. Enabling Method Security on WebFlux/Reactive

Reactive WebFlux uses its own enablement mechanism; **do not use Servlet's `@EnableMethodSecurity`** and expect it to protect reactive flows. Minimal configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
public class ReactiveMethodSecurityConfig {
}
```

A service returning reactive types and declaring a policy:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveInvoiceService {

    @PreAuthorize("hasAuthority('invoice:read')")
    public Mono<String> read(String invoiceId) {
        return Mono.just("INV-" + invoiceId);
    }
}
```

In the reactive stack, the security context is propagated via **Reactor Context** rather than relying solely on servlet `ThreadLocal`. Do not call `block()` inside a reactive method to try to retrieve authentication. The policy is evaluated when the publisher is subscribed to within the corresponding context; a test that only creates a `Mono` without subscribing will not verify the outcome.

If a WebFlux endpoint already calls `ReactiveInvoiceService.read()`, you can verify it with WebTestClient and the security mock configurer:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

// webTestClient is created from the Spring WebFlux application context:
WebTestClient webTestClient = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();

webTestClient.mutateWith(mockUser("lan").authorities(
        new SimpleGrantedAuthority("invoice:read")))
    .get().uri("/invoices/42")
    .exchange()
    .expectStatus().isOk();

webTestClient.mutateWith(mockUser("lan").authorities(
        new SimpleGrantedAuthority("invoice:write")))
    .get().uri("/invoices/42")
    .exchange()
    .expectStatus().isForbidden();
```

This is a **test snippet pattern**: `applicationContext` must be injected into the test, the application needs a reactive controller/route `/invoices/{id}` calling that service, and HTTP security must let the request reach the service to check the method policy. WebTestClient executes the request and subscribes automatically; when testing `Mono`/`Flux` directly, use `StepVerifier` to assert completion or error signals. When mocking JWT/OIDC with WebTestClient, `mockJwt()`/`mockOidcLogin()` belong to the *reactive server test configurer* group, distinct from the `jwt()`/`oidcLogin()` APIs used for Servlet MockMvc.

## 9. Common Pitfalls When Enabling Annotations

| Symptom | Common cause | How to check/fix |
|---|---|---|
| `@PreAuthorize` is present, yet a user with the wrong authority still succeeds | Missing appropriate `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity` | Verify the enablement annotation is in the Spring context and write a **denied** test calling the real bean. |
| Test creates `new InvoiceService()` and the annotation does not block | Instance is not managed by Spring | Inject the bean from the Spring test context. |
| Direct call from another method in the same bean is not checked | **Self-invocation** bypasses the AOP proxy in standard proxy configurations | Move the protected method to a separate bean and call it through the injected bean. |
| Certain methods are not intercepted | Method is `private`/`final` or the object/proxy cannot be advised properly | Place security boundaries on public methods of Spring beans and check the proxy mechanism. |
| `@Secured`/`@RolesAllowed` have no effect | `securedEnabled`/`jsr250Enabled` not enabled | Explicitly declare those flags on `@EnableMethodSecurity`. |
| `@WithMockUser(roles = "ADMIN")` fails `hasAuthority('ADMIN')` | Roles have the default `ROLE_` prefix, whereas authorities are checked verbatim | Align the expression with the real authority; distinguish `hasRole` and `hasAuthority`. |
| MockMvc test receives 302 instead of 401 | The application uses form login or an entry point other than HTTP Basic | Inspect `SecurityFilterChain` and exception handling instead of arbitrarily changing assertions. |
| `@WebMvcTest` reports the service does not enforce policies | The real service was replaced by a mock or not loaded into the slice test | Use a test context that loads the real service bean for method security tests. |
| Reactive test does not show an authorization error | Publisher was not subscribed to, or security context did not enter Reactor Context | Use WebTestClient integrated with `springSecurity()`/`mockUser()`, or StepVerifier with a reactive context. |

Example of self-invocation to recognize:

```java
@Service
class InvoiceBatchService {

    public void runBatch() {
        approveInternal();  // "this" call within the same bean: easily bypasses the proxy.
    }

    @PreAuthorize("hasRole('ADMIN')")
    public void approveInternal() {
        // Task to be protected.
    }
}
```

In default proxy mode, calling `runBatch()` from outside through the proxy does not mean the internal call `approveInternal()` also goes through the proxy. The clean approach is to place `approveInternal()` on a separate business bean, inject that bean into the batch service, and write an unauthorized test along the actual call path.

If the policy depends on record ownership, checking `hasRole('USER')` alone is not enough. You can place the policy on a dedicated resource-checking bean, such as `@PreAuthorize("@invoicePolicy.canRead(authentication, #invoiceId)")`, and then test **right user/right invoice**, **right role but another user's invoice**, and **unauthorized**. With SpEL referencing parameter names like `#invoiceId`, ensure parameter names are preserved in bytecode (`-parameters`) or use a parameter-naming mechanism supported by Spring Security.

## 10. Minimum Testing Matrix

When finishing configuration for a sensitive method, verify against the following layers:

| Test case | Service test with `@WithMockUser` | HTTP test with MockMvc/WebTestClient | What does it guarantee? |
|---|---|---|---|
| Principal with the right authority | Call succeeds | 200 when HTTP allows | Configuration and expression accept the right authority. |
| Principal lacking the authority | `AccessDeniedException` or corresponding authorization error | 403 when authenticated | Interceptor is genuinely active. |
| Unauthenticated | Business logic is not executed | Typically 401 with HTTP Basic/Bearer, or configured entry point behavior | No path bypasses authentication requirements. |
| Has role but lacks resource ownership | Denied by object policy | 403 per actual handler | Prevents cross-user data exposure. |
| Internal / non-controller call path | Denied on real bean | Not necessarily an HTTP test | Policy does not rely solely on URLs. |

For state-changing requests, add Servlet CSRF checks where applicable, assert response content, and verify that business logic **was not executed** when denied (e.g., repository data did not change). With JWT/OAuth2/OIDC, clearly separate mock-authentication tests for authorization from integration tests that validate real tokens.

## 11. Self-Check Practice

1. In a Servlet application using Spring Security 6.x, add `@EnableMethodSecurity` and a service with `@PreAuthorize("hasAuthority('invoice:read')")`. Use `@WithMockUser` to prove one allowed test and one denied test. Temporarily remove the enablement annotation to observe why the denied test fails, then restore the configuration.
2. Add a controller calling the service and write MockMvc tests for the three cases `401`, `403`, and `200` with the HTTP Basic configuration shown above. Switch to your project's form login or JWT configuration and explain why the status or entry point may differ.
3. Try `@Secured("ROLE_ADMIN")`: verify the annotation only works after enabling `securedEnabled = true`. Compare with `@PreAuthorize("hasRole('ADMIN')")`.
4. Try calling a protected method from another method in the same bean, then extract it into a separate bean. Write a test following the real business call path to demonstrate the difference.
5. With WebFlux, use `@EnableReactiveMethodSecurity`, `Mono<String>`, and WebTestClient with `springSecurity()`. Prove that `mockUser` with `invoice:read` is allowed while `invoice:write` is denied; explain the role of Reactor Context.

**Completion criteria:** A sensitive method must block callers with insufficient permissions when accessed through the real Spring bean, and HTTP tests must reflect the actual configured filter chain and entry point. If an unauthorized test still passes, check the enablement annotation, bean/proxy, and call path first; that is usually a method security configuration error rather than a mock data issue.
