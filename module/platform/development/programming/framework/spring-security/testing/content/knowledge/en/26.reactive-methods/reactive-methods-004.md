# Testing Reactive Methods with `@WithMockUser` and Required Authorities

## 1. Why Test Security at the Method Layer?

A Spring WebFlux API can be protected at the `SecurityWebFilterChain`, such as requiring an authenticated user to access `GET /api/reports`. However, many critical rules are placed **directly on business methods** using `@PreAuthorize`, `@PostAuthorize`, or other method security mechanisms. These rules still need verification when a method is invoked from a controller, job, event, or another Reactor flow.

For example, the following method only allows users with the `SCOPE_reports.read` authority:

~~~java
@PreAuthorize("hasAuthority('SCOPE_reports.read')")
public Mono<String> readReport() {
    return Mono.just("confidential-report");
}
~~~

In the `SPRING_SECURITY_TESTING` module, we need to verify **actual authentication, authorization, and HTTP protection** across Servlet and Reactive stacks. This lesson focuses on **Reactive method security**: using `@WithMockUser` to supply a mock authentication for a test, then verifying that the method returns a result when authorized and emits an error when lacking permission.

`@WithMockUser` is the right tool when the goal is **authorization rules once authentication is established**. It does not verify real passwords, validate JWT signatures, run OAuth2/OIDC login, or prove that the HTTP filter chain is properly configured. Those boundaries require separate integration tests.

After this lesson, learners will be able to:

1. Enable `@EnableReactiveMethodSecurity` and ensure invocations go through a Spring proxy.
2. Use `@WithMockUser(roles = ...)` and `@WithMockUser(authorities = ...)` with the exact authorities required by the expression.
3. Use `StepVerifier` to test allowed and denied `Mono` and `Flux` streams.
4. Distinguish the `ROLE_ADMIN` authority, the `SCOPE_reports.read` authority, and the JWT `scope` claim.
5. Access authentication with `ReactiveSecurityContextHolder` inside a Reactive pipeline.
6. Write control cases for missing permissions, missing authentication, and HTTP tests using `WebTestClient` when needed.

## 2. Three Security Layers to Distinguish

A request to a WebFlux application can pass through three related layers:

~~~mermaid
flowchart TD
    A["HTTP request / service call"] --> B{"Originates from HTTP?"}
    B -- "Yes" --> C["SecurityWebFilterChain"]
    B -- "No" --> E["Service's Spring proxy"]
    C --> D["Authentication and HTTP authorization"]
    D --> E
    E --> F["@PreAuthorize / Reactive method security"]
    F --> G{"Sufficient GrantedAuthority?"}
    G -- "Yes" --> H["Business Mono / Flux"]
    G -- "No" --> I["AccessDeniedException"]
    J["@WithMockUser in test"] -. "Sets mock SecurityContext" .-> F
~~~

- **Authentication** establishes who is considered the caller, e.g., `learner`. In WebFlux, `SecurityContext` is carried along the Reactor Context.
- **Authorization** decides whether that identity is allowed to call the method, based on `GrantedAuthority` values and security expressions.
- **HTTP security** can block a request before a controller even calls the service. A direct unit/integration test of a service does not prove that HTTP routes, CSRF, or authentication entry points are working.

`@WithMockUser` participates in the authentication layer of a test by creating a mock principal with the requested authorities. For Reactive tests, Spring Security Test provides a mechanism that places the test's security context into the Reactor Context so protected methods can read it.

| Object/API | Role in This Lesson |
| --- | --- |
| `@EnableReactiveMethodSecurity` | Enables authorization checks on Reactive methods |
| `@PreAuthorize` | Checks permissions before running protected logic |
| `@PostAuthorize` | Checks permissions after a result is produced as supported |
| `@WithMockUser` | Attaches a mock username/roles/authorities to a test |
| `ReactiveSecurityContextHolder` | Accesses `SecurityContext` in the Reactor Context |
| `StepVerifier` | Subscribes and asserts `onNext`, `onError`, and `onComplete` signals |
| `AccessDeniedException` | Common error type when authenticated but lacking permission |
| `WebTestClient` | Tests HTTP/WebFlux endpoints if the method is exposed via web |

## 3. Understanding `roles` and `authorities` in `@WithMockUser` Accurately

Spring Security checks permissions based on `GrantedAuthority` values. Two common ways to configure the annotation:

~~~java
@WithMockUser(username = "learner", roles = "USER")
~~~

Typically creates the authority **`ROLE_USER`**.

~~~java
@WithMockUser(
    username = "learner",
    authorities = "SCOPE_reports.read")
~~~

Creates the exact authority **`SCOPE_reports.read`**. There is no automatic step fetching an access token to decode a `scope` claim in this case.

| Method Security Expression | Required Authority | Correct Test Configuration |
| --- | --- | --- |
| `hasRole('USER')` | `ROLE_USER` | `@WithMockUser(roles = "USER")` |
| `hasRole('ADMIN')` | `ROLE_ADMIN` | `@WithMockUser(roles = "ADMIN")` |
| `hasAuthority('ROLE_ADMIN')` | `ROLE_ADMIN` | `@WithMockUser(authorities = "ROLE_ADMIN")` |
| `hasAuthority('SCOPE_reports.read')` | `SCOPE_reports.read` | `@WithMockUser(authorities = "SCOPE_reports.read")` |
| `hasAuthority('REPORT_EXPORT')` | `REPORT_EXPORT` | `@WithMockUser(authorities = "REPORT_EXPORT")` |
| `hasRole('ADMIN') and hasAuthority('SCOPE_reports.write')` | Both `ROLE_ADMIN` and `SCOPE_reports.write` | `@WithMockUser(authorities = {"ROLE_ADMIN", "SCOPE_reports.write"})` |

**Do not write `roles = "ROLE_ADMIN"`** and assume the framework treats it like `ADMIN`. By default in Spring Security Test, the `roles` attribute accepts role names **without** the `ROLE_` prefix and prepends that prefix automatically. With `authorities`, you must provide **the exact string** used in `hasAuthority(...)`.

### 3.1. Default Values Can Make Tests Pass Unexpectedly

`@WithMockUser` with no parameters creates a mock principal with username `user` and role `USER` by default. Thus:

~~~java
@Test
@WithMockUser
void test() {
    // The default principal has the ROLE_USER authority.
}
~~~

If your goal is to test a user **without permission**, do not let the default annotation accidentally grant `ROLE_USER`. Specify `authorities` or `roles` explicitly for each test and always include at least one denied case.

### 3.2. `roles` and `authorities` Do Not Stack as Many Expect

When a test needs both a role and a scope simultaneously, list both values inside `authorities`:

~~~java
@WithMockUser(
    username = "manager",
    authorities = {"ROLE_ADMIN", "SCOPE_reports.write"})
~~~

Avoid expecting `roles` and `authorities` on the same annotation to automatically combine into your desired list. The clearest approach is to express the **final `GrantedAuthority` list** via `authorities` and assert both sufficient and missing-each-permission branches.

## 4. Setting Up a Reactive Service with Method Security

The running example uses three methods:

- `readReport()` only for `SCOPE_reports.read`.
- `auditEvents()` only for `ROLE_ADMIN`.
- `publishReport()` requiring **both** `ROLE_ADMIN` and `SCOPE_reports.write`.

### 4.1. Enabling Method Security

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration
        .EnableReactiveMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfiguration {

    @Bean
    ProtectedReportService protectedReportService() {
        return new ProtectedReportService();
    }
}
~~~

`@EnableReactiveMethodSecurity` registers method security infrastructure and appropriate proxies for protected Spring beans. In real applications, the service may be registered via `@Service`; the example uses an explicit `@Bean` so the snippet is self-contained without relying on component scanning.

You do not need to start an HTTP server just to test `@PreAuthorize` on a service. Therefore, testing the Spring bean directly with `@SpringJUnitConfig` is faster and more focused than a full-application `@SpringBootTest` when the target is solely method security.

### 4.2. The Service to Protect

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ProtectedReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> readReport() {
        return ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication())
                .map(Authentication::getName)
                .map(username -> "report-for-" + username);
    }

    @PreAuthorize("hasRole('ADMIN')")
    public Flux<String> auditEvents() {
        return Flux.just("created", "reviewed", "exported");
    }

    @PreAuthorize(
        "hasRole('ADMIN') and hasAuthority('SCOPE_reports.write')")
    public Mono<String> publishReport() {
        return Mono.just("published");
    }
}
~~~

Here, `readReport()` reads authentication from `ReactiveSecurityContextHolder` inside the pipeline. As a result, the test checks both the permission condition and verifies that the mock principal's username matches the supplied value.

The `auditEvents()` method returns a multi-element `Flux`; `publishReport()` returns a single-element `Mono`. `@PreAuthorize` is applied by Spring's proxy before the publisher's logic is allowed to emit data to the caller.

**Note on asynchronicity:** for Reactive method security, use supported return types like `Mono` or `Flux`. Do not call `block()` inside a service to turn a pipeline into a synchronous call just to make tests easier to write; doing so can disrupt Reactor Context propagation.

## 5. Test Setup: `@SpringJUnitConfig` + `@WithMockUser` + `StepVerifier`

For method security tests on a Spring bean, a compact configuration:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

`reactor-test` provides `StepVerifier`, used to actually **subscribe** to a `Mono`/`Flux` and assert signals. Merely calling the method and checking that the publisher is non-`null` is not enough to prove the permission check executed in the Reactive chain.

Example direct service test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import reactor.test.StepVerifier;

@SpringJUnitConfig(classes = ReactiveMethodSecurityConfiguration.class)
class ProtectedReportServiceTests {

    @Autowired
    ProtectedReportService reports;

    @Test
    @WithMockUser(
        username = "learner",
        authorities = "SCOPE_reports.read")
    void requiredScopeCanReadReport() {
        StepVerifier.create(reports.readReport())
                .expectNext("report-for-learner")
                .verifyComplete();
    }

    @Test
    @WithMockUser(
        username = "learner",
        authorities = "SCOPE_profile")
    void missingScopeCannotReadReport() {
        StepVerifier.create(reports.readReport())
                .expectError(AccessDeniedException.class)
                .verify();
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void adminCanReadAuditEvents() {
        StepVerifier.create(reports.auditEvents())
                .expectNext("created", "reviewed", "exported")
                .verifyComplete();
    }

    @Test
    @WithMockUser(username = "learner", roles = "USER")
    void normalUserCannotReadAuditEvents() {
        StepVerifier.create(reports.auditEvents())
                .expectError(AccessDeniedException.class)
                .verify();
    }
}
~~~

This snippet tests a **real Spring bean** (proxied) rather than calling `new ProtectedReportService()`. `@SpringJUnitConfig` activates Spring TestContext with JUnit Jupiter; `@WithMockUser` works with Spring Security Test listeners to set up the mock authentication for the test and Reactor Context.

### 5.1. How to Read Each Assertion

| Test | Granted Authorities | Required Expression | Expectation |
| --- | --- | --- | --- |
| `requiredScopeCanReadReport` | `SCOPE_reports.read` | `hasAuthority('SCOPE_reports.read')` | `onNext("report-for-learner")` then `onComplete` |
| `missingScopeCannotReadReport` | `SCOPE_profile` | `hasAuthority('SCOPE_reports.read')` | `onError(AccessDeniedException)` |
| `adminCanReadAuditEvents` | `ROLE_ADMIN` | `hasRole('ADMIN')` | Three events then `onComplete` |
| `normalUserCannotReadAuditEvents` | `ROLE_USER` | `hasRole('ADMIN')` | `onError(AccessDeniedException)` |

`StepVerifier.create(...)` creates a subscriber for the publisher under test. `expectNext(...)` proves values flow through the stream; `verifyComplete()` proves the stream completes successfully. `expectError(AccessDeniedException.class)` proves a security error signal (or matching subclass) occurred instead of emitting protected data.

In many modern Reactive method security configurations, an **authenticated user lacking permission** is rejected with `AccessDeniedException` or a subclass. Cases with **no authentication at all** may be handled differently depending on version and configuration; check your actual policy and error type rather than forcing one exception class onto all unauthenticated contexts.

## 6. Testing Rules Requiring Multiple Authorities

The expression:

~~~java
@PreAuthorize(
    "hasRole('ADMIN') and hasAuthority('SCOPE_reports.write')")
public Mono<String> publishReport() {
    return Mono.just("published");
}
~~~

requires **both** `ROLE_ADMIN` and `SCOPE_reports.write` simultaneously. Tests should include a case with both authorities as well as cases missing each one individually:

~~~java
@Test
@WithMockUser(
    username = "manager",
    authorities = {"ROLE_ADMIN", "SCOPE_reports.write"})
void managerWithBothAuthoritiesCanPublish() {
    StepVerifier.create(reports.publishReport())
            .expectNext("published")
            .verifyComplete();
}

@Test
@WithMockUser(
    username = "manager",
    authorities = "ROLE_ADMIN")
void adminWithoutWriteScopeCannotPublish() {
    StepVerifier.create(reports.publishReport())
            .expectError(AccessDeniedException.class)
            .verify();
}

@Test
@WithMockUser(
    username = "editor",
    authorities = "SCOPE_reports.write")
void writerWithoutAdminRoleCannotPublish() {
    StepVerifier.create(reports.publishReport())
            .expectError(AccessDeniedException.class)
            .verify();
}
~~~

This example confirms both sides of the `and` clause are enforced. If you only test "having both permissions works", a bug that drops either `hasRole` or `hasAuthority` from the expression could go undetected.

### 6.1. Do Not Confuse JWT Claims with Authorities

In an OAuth2 Resource Server, a JWT containing `scope: "reports.write"` is usually mapped by the default converter into the `SCOPE_reports.write` authority. However, `@WithMockUser(authorities = "SCOPE_reports.write")` **supplies the authority directly**; it does not create a JWT with claims and does not run `ReactiveJwtDecoder` or any converter.

When you want to specifically test mapping scopes to authorities, write a converter test with a suitable `Jwt` or run a real Bearer token through the resource server. When you only want to test `@PreAuthorize` rules, providing the authority directly via `@WithMockUser` is sufficient and faster.

## 7. Why Do Some Tests Fail to Verify `@PreAuthorize`?

Common setup mistakes:

1. **Forgetting `@EnableReactiveMethodSecurity`.** The annotation remains on the service, yet the method security interceptor is not registered.
2. **Creating the service with `new` or Mockito instead of a Spring bean.** Calls bypass the proxy, so method security is never applied.
3. **Calling an internal method within the same instance.** With proxy-based method security, self-invocation can jump directly to the method instead of going through the proxy.
4. **Only asserting the publisher is non-`null`.** Reactive rules execute on publisher subscription, requiring `StepVerifier` or a real subscriber.
5. **Accidentally mocking the protected service itself.** If `@MockBean` or Mockito replaces the entire bean bearing `@PreAuthorize`, the test may only be calling the mock.
6. **HTTP security blocks earlier.** If a test endpoint is rejected beforehand by `SecurityWebFilterChain`, you have not proven the method ever reached its interceptor.

### 7.1. A Control Case to Verify the Proxy Is Active

When `ProtectedReportService` is managed by Spring and method security is enabled, a principal lacking the scope must be rejected:

~~~java
@Test
@WithMockUser(authorities = "SCOPE_profile")
void protectedBeanMustRejectWrongAuthority() {
    StepVerifier.create(reports.readReport())
            .expectError(AccessDeniedException.class)
            .verify();
}
~~~

If this test suddenly returns `report-for-user`, check whether the bean goes through a security proxy, whether the annotation is enabled, whether the expression changed, and whether the test calls the right method. This is an essential control case: a positive-only test can stay green even when method security is completely disabled.

### 7.2. Self-Invocation Within the Same Bean

A common scenario:

~~~java
public Mono<String> publicEntry() {
    // Calling within the same instance may bypass the proxy.
    return readReport();
}

@PreAuthorize("hasAuthority('SCOPE_reports.read')")
public Mono<String> readReport() {
    return Mono.just("report");
}
~~~

If `publicEntry()` is called from outside, the internal `this.readReport()` call does not necessarily pass through `readReport()`'s proxy interceptor. Place the method security boundary on the method invoked via a bean proxy, or extract the protected logic into another injected Spring bean. Then test the actual entry point used by the application.

## 8. Verifying Reactor Context Inside the Service

Reactive method security does not merely treat "roles" as a static array. Authentication resides in the Reactor Context's `SecurityContext`, and downstream logic can access it:

~~~java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentUser() {
    return ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName());
}
~~~

When `@WithMockUser(username = "learner")` sets the context properly, `StepVerifier` can observe the username inside the publisher.

If you want to test **without relying on annotations**, you can place authentication into the Reactor Context explicitly:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

@Test
void explicitAuthenticationInReactorContextWorks() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    "direct-user",
                    "N/A",
                    List.of(new SimpleGrantedAuthority(
                            "SCOPE_reports.read")));

    StepVerifier.create(
            reports.readReport()
                    .contextWrite(ReactiveSecurityContextHolder
                            .withAuthentication(authentication)))
            .expectNext("report-for-direct-user")
            .verifyComplete();
}
~~~

This is a useful option when one test needs to verify multiple identities across independent publishers, or when you prefer not to apply `@WithMockUser` to the entire test method.

**Limitation:** the three-argument `UsernamePasswordAuthenticationToken` constructor marks the authentication as already established; it does not validate passwords. This test verifies **Reactor Context and service authorization**, not login.

### 8.1. Do Not Rely on Servlet ThreadLocal

In WebFlux, scheduler switches or `Mono`/`Flux` composition can cause the chain to run on a different thread. `ReactiveSecurityContextHolder` works via the Reactor Context, so you should not read `SecurityContextHolder.getContext()` on the JUnit thread after `verifyComplete()` and infer the identity used inside the Reactive method.

If the application bridges to a non-Reactor library, calls `subscribe()` independently, or processes work on a separate thread pool, check the appropriate context propagation mechanism. A simple `@WithMockUser` test does not prove every asynchronous boundary in the application preserves identity.

## 9. Testing Method Security with Business Parameters

Access permissions can depend on both authorities and the requested target object. For example, a user may only view their own report:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_reports.read') and #owner == authentication.name")
public Mono<String> readOwnedReport(@P("owner") String owner) {
    return Mono.just("owned-report-" + owner);
}
~~~

Here `@P` from `org.springframework.security.access.method.P` supplies the parameter name for the method security expression. In projects compiled with the `-parameters` compiler option, Spring can also read parameter names directly; using `@P("owner")` makes the binding explicit.

Two test cases:

~~~java
@Test
@WithMockUser(
    username = "alice",
    authorities = "SCOPE_reports.read")
void ownerCanReadOwnReport() {
    StepVerifier.create(reports.readOwnedReport("alice"))
            .expectNext("owned-report-alice")
            .verifyComplete();
}

@Test
@WithMockUser(
    username = "alice",
    authorities = "SCOPE_reports.read")
void ownerCannotReadAnotherPersonsReport() {
    StepVerifier.create(reports.readOwnedReport("bob"))
            .expectError(AccessDeniedException.class)
            .verify();
}
~~~

When adding this snippet to `ProtectedReportService`, remember to import `@P` and keep the method public and invoked through the Spring bean proxy. This tests **ownership rules** based on a mock username. In real systems with multi-tenancy or sensitive data, use stable identity IDs and proper authorization logic rather than relying arbitrarily on display names.

### 9.1. Method Security Does Not Replace Data Checks

A passing `@PreAuthorize` test only proves the policy is satisfied in the tested scenario. It does not automatically prove database queries are tenant-scoped, that the actual resource belongs to the user, or that no other endpoint path bypasses the service. Therefore, data access policies should have integration tests covering real application call paths.

## 10. Moving from Service Tests to HTTP Tests with `WebTestClient`

Direct service tests confirm the `@PreAuthorize` interceptor, but do not verify HTTP filters, routers, or endpoint mappings. When you also need to test the HTTP path of a WebFlux application, create a controller calling the service:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReportController {
    private final ProtectedReportService reports;

    ReportController(ProtectedReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/api/reports/me")
    Mono<String> readMine() {
        return reports.readReport();
    }
}
~~~

Configure WebFlux security requiring an authenticated user:

~~~java
@Bean
SecurityWebFilterChain httpSecurity(ServerHttpSecurity http) {
    return http
            .authorizeExchange(ex -> ex
                    .pathMatchers("/api/reports/me").authenticated()
                    .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
}
~~~

If you only need to test the policy with a mock principal, bind `WebTestClient` to the WebFlux application context and ensure `springSecurity()` is applied:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();

client.mutateWith(mockUser("alice")
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_reports.read")))
      .get()
      .uri("/api/reports/me")
      .exchange()
      .expectStatus().isOk()
      .expectBody(String.class).isEqualTo("report-for-alice");

client.mutateWith(mockUser("alice").roles("USER"))
      .get()
      .uri("/api/reports/me")
      .exchange()
      .expectStatus().isForbidden();
~~~

In a Spring Boot WebFlux application, you can use `@SpringBootTest(webEnvironment = MOCK)` with a full context; to use `spring-security-test` mutators, check how the client is bound as shown above. When a test context contains only a few beans, you must import `ReportController`, the service proxy, `@EnableReactiveMethodSecurity`, and the necessary web security chain. **HTTP authorization and method authorization are two independent layers**, so tests must traverse both to conclude an endpoint is properly protected.

### 10.1. Distinguishing Errors from the HTTP Layer vs. Method Layer

| Request | Web Security | Method Security | Typical Outcome |
| --- | --- | --- | --- |
| No authentication | `authenticated()` not satisfied | Not reached | `401` when using HTTP Basic |
| Mock USER lacking scope | Authenticated, passes web filter | `@PreAuthorize` denies | `403` |
| Mock USER with scope | Authenticated | `@PreAuthorize` allows | `200` |
| Method security disabled | Authenticated | Scope not checked | Risk of unexpected `200` |

In direct service tests, missing permission typically surfaces as `AccessDeniedException` in `Mono`/`Flux`. When invoked over HTTP, Spring Security typically translates an authenticated-but-unauthorized failure into **403 Forbidden**. HTTP status codes can differ depending on custom exception handling and the application's authentication entry point.

**Note when using mock HTTP tests:** `mockUser()` also skips real password checking. To confirm login/HTTP Basic flows work, send credentials through the authentication mechanism; to test real JWTs, send a Bearer token through `ReactiveJwtDecoder`.

## 11. `@WithMockUser` and JWT/OAuth2/OIDC: Testing Boundaries

`@WithMockUser` typically creates a test username/password-style principal with specified authorities. It does not create a `JwtAuthenticationToken` with claims and does not create an `OidcUser`. Choose the right test support when code depends on the **principal type**:

| Goal | Suitable Tool | What Is Not Automatically Tested |
| --- | --- | --- |
| `@PreAuthorize("hasRole('ADMIN')")` | `@WithMockUser(roles = "ADMIN")` | Passwords, HTTP login |
| `@PreAuthorize("hasAuthority('SCOPE_reports.read')")` | `@WithMockUser(authorities = "SCOPE_reports.read")` | JWT signature, scope converter |
| Service using `JwtAuthenticationToken`/JWT claims | Test with mock JWT authentication or `mockJwt()` in WebFlux HTTP tests | Decoder and token signature |
| Service using `OidcUser`/ID token claims | `mockOidcLogin()` or custom `SecurityContext` in the right context | OIDC code flow and ID token verification |
| Need to test real OAuth2 login | Authorization server/IdP integration test | Cannot be inferred from mock principals |
| Need to test resources over HTTP | `WebTestClient` with security chain | If still using a mock principal, login mechanism is not tested |

For example, a service method using `((JwtAuthenticationToken) authentication).getToken()` should not be tested solely with `@WithMockUser` because the authentication type does not match and may throw `ClassCastException`. When you genuinely need to inspect claims, construct the matching principal/authentication, and add decoder integration tests if the goal includes token validity.

### 11.1. Do Not Mistake `authorities` for External Permission Provisioning Policies

An `@WithMockUser(authorities = "ROLE_ADMIN")` will be allowed to call an admin method regardless of whether real-world database role mapping, JWT converters, or LDAP group mapping work. This test proves **how the policy handles already-granted authorities**; proving that authorities are correctly derived from real data requires testing mappings/providers/converters at another integration level.

## 12. Common Pitfalls and How to Spot Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `@WithMockUser(roles = "SCOPE_reports.read")` | Spring Security Test creates `ROLE_SCOPE_reports.read`, not matching `SCOPE_reports.read` | Use `authorities = "SCOPE_reports.read"` |
| Using `@WithMockUser(authorities = "ADMIN")` with `hasRole('ADMIN')` | Missing `ROLE_ADMIN` | Use `roles = "ADMIN"` or `authorities = "ROLE_ADMIN"` |
| Only having positive-permission tests | Tests may still pass even with method security disabled | Add denied cases expecting `AccessDeniedException` |
| Creating service with `new` | No Spring proxy to intercept the method | Inject the bean in the Spring test context |
| Calling method internally within the same bean | May bypass the proxy | Move protected method to an appropriate bean/proxy boundary |
| Not subscribing to `Mono`/`Flux` | Reactive authorization/errors go unobserved | Use `StepVerifier` and `verify...` |
| Using `@WithMockUser` while calling a real HTTP server | Test principal does not cross the network automatically | Send real credentials/cookies/Bearer tokens over HTTP |
| Using `SecurityContextHolder` on JUnit thread to read Reactive identity | Data does not reflect Reactor Context | Use `ReactiveSecurityContextHolder` inside the publisher |
| Using `@WithMockUser` to confirm expired JWT rejection | No JWT decoder/validator involved | Send real tokens through the resource server |
| Catching all errors as `AccessDeniedException` | Missing authentication may emit a different error | Distinguish missing-permission from unauthenticated cases |
| Testing `@PreAuthorize` over web but blocked earlier by CSRF | Method may not have been reached | Use appropriate GET requests or provide valid CSRF, testing both layers |
| Replacing entire service with a Mockito mock | Annotations on the real service are not tested | Test the proxied bean, mocking downstream dependencies when needed |
| Setting authorities that do not reflect policy | Tests pass too easily with overly broad rights | Grant only required authorities and test missing each one |

## 13. Suggested Test Matrix

A maintainable method security test suite should partition cases along conditions that truly matter:

| Method | Test Identity | Permissions | Expectation |
| --- | --- | --- | --- |
| `readReport()` | `learner` | `SCOPE_reports.read` | Returns `report-for-learner` |
| `readReport()` | `learner` | `SCOPE_profile` | `AccessDeniedException` |
| `auditEvents()` | `admin` | `ROLE_ADMIN` | Emits 3 Flux elements |
| `auditEvents()` | `learner` | `ROLE_USER` | `AccessDeniedException` |
| `publishReport()` | `manager` | `ROLE_ADMIN` + `SCOPE_reports.write` | `published` |
| `publishReport()` | `manager` | Only `ROLE_ADMIN` | `AccessDeniedException` |
| `publishReport()` | `editor` | Only `SCOPE_reports.write` | `AccessDeniedException` |
| `readOwnedReport("alice")` | `alice` | `SCOPE_reports.read` | Succeeds |
| `readOwnedReport("bob")` | `alice` | `SCOPE_reports.read` | Denied |
| `GET /api/reports/me` | Mock principal with scope | `SCOPE_reports.read` | HTTP `200` |
| `GET /api/reports/me` | Mock principal missing scope | `ROLE_USER` | HTTP `403` |
| `GET /api/reports/me` | Guest, HTTP Basic entry point | None | HTTP `401` |

For systems with many custom authorities, parameterized tests can reduce duplication, while keeping enough concrete cases illustrating each policy branch. Never write tests that merely iterate over a list of permissions without testing denied behavior.

## 14. Practice Exercises

### Exercise 1: Roles Are Not Scopes

Write a `@PreAuthorize("hasAuthority('SCOPE_orders.read')")` method returning `Mono<String>`. Use `@WithMockUser(roles = "USER")` to confirm the method is denied, then use `@WithMockUser(authorities = "SCOPE_orders.read")` to confirm the method allows access. Explain why `ROLE_USER` is not equivalent to `SCOPE_orders.read`.

### Exercise 2: Two Required Authorities

Create a method with the expression `hasRole('ADMIN') and hasAuthority('SCOPE_orders.write')`. Write three tests with `StepVerifier`: both permissions, role only, scope only. The case with both must succeed; the other two must emit `AccessDeniedException`.

### Exercise 3: Resource Ownership

Use `@PreAuthorize("#owner == authentication.name")` on a `Mono<String>` method taking an owner parameter. Set username `alice` with `@WithMockUser`; verify `owner="alice"` succeeds and `owner="bob"` is denied. Ensure the method is called through a Spring bean proxy and Spring resolves the parameter name.

### Exercise 4: Proving Method Security Is Actually Enabled

Temporarily remove `@EnableReactiveMethodSecurity` on an isolated practice branch and observe that missing-permission cases may no longer be denied. Restore the annotation and confirm negative cases work. Do not leave this change in production configuration.

### Exercise 5: From Service Tests to WebTestClient

Write a WebFlux controller calling a `@PreAuthorize`-annotated service. Test with `WebTestClient` mock context for a USER with scope, a USER without scope, and a guest. Verify `200`/`403`/`401` for an HTTP Basic demo; analyze which requests are rejected at the web filter and which at the method interceptor.

### Exercise 6: Distinguishing Mock JWT from Real JWT

Use `@WithMockUser(authorities = "SCOPE_reports.read")` to test the service. Then write a Resource Server integration test sending valid, expired, and wrongly signed Bearer JWS tokens through a real `ReactiveJwtDecoder`. Explain the independent conclusions of each test group.

## 15. Lesson Completion Criteria

A Reactive method security test suite is valuable when:

- Methods are invoked through a Spring bean equipped with a security proxy.
- `@EnableReactiveMethodSecurity` is enabled and negative tests prove the interceptor genuinely rejects insufficient permissions.
- Each test uses `roles` or `authorities` matching the `hasRole`/`hasAuthority` expressions.
- `Mono`/`Flux` streams are subscribed to with `StepVerifier`, asserting `onNext`, `onComplete`, or `onError` explicitly.
- Reactor Context is propagated properly; Reactive identity is never inferred from a test's ThreadLocal.
- When scope expands to HTTP, authentication providers, or JWT/OIDC, additional integration tests exercise the real components.

`@WithMockUser` helps verify **authorization at method boundaries** effectively. It supplies a hypothetical authenticated identity, so results must always be interpreted within that boundary: a passing `@PreAuthorize` test does not mean passwords, JWT signatures, or OAuth2/OIDC flows have been verified.

## 16. References

- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity`, `@PreAuthorize`, and method authorization in Reactive.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser` and test security contexts.
- [Spring Security — Reactive Method Security Testing](https://docs.spring.io/spring-security/reference/reactive/test/method.html): using `@WithMockUser` with publishers and `StepVerifier`.
- [Spring Security — Reactive Web Testing Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): integrating `WebTestClient` with `springSecurity()`.
- [Spring Security — Reactive Authentication Tests](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): testing mock authentication in WebFlux.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, signal types, and testing publishers.
