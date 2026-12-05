# Distinguishing Reactive Method Security from WebFlux Filters

A `GET /api/reports/r-1` request may pass through the HTTP filter because the user is logged in, yet still be denied when invoking a service requiring the `SCOPE_reports.read` authority. Conversely, a working `@PreAuthorize` on a service method does not prove that the corresponding URL is protected against unauthenticated requests. These two layers enforce security at **two different execution boundaries**.

This lesson belongs to the **Reactive Methods** chapter of the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. The focus is **Spring WebFlux**, `SecurityWebFilterChain`, `@EnableReactiveMethodSecurity`, `@PreAuthorize`, Reactor `SecurityContext`, `WebTestClient`, and `StepVerifier`. `@WithMockUser`, `mockUser()`, `mockJwt()`, and simulated OAuth2/OIDC tools are used strictly within their scope: creating test identities to verify permissions, without verifying tokens or passwords themselves.

## 1. Two Distinct Security Boundaries

| Criterion | WebFlux HTTP Security | Reactive Method Security |
| --- | --- | --- |
| Primary component | `SecurityWebFilterChain` and Spring Security `WebFilter`s | AOP interceptors protecting Spring bean methods |
| Activation | `ServerHttpSecurity.authorizeExchange(...)` configuration | `@EnableReactiveMethodSecurity` and annotations like `@PreAuthorize` |
| Enforcement point | Requests entering the application before controller handling | When a protected method is called through a bean/proxy |
| Decision inputs | Path, HTTP method, Authentication, authorities, request context | Authentication in Reactor Context, method name, parameters, expressions, or policies |
| Scope | HTTP requests passing through the matching security filter chain | Calls to protected methods, including non-HTTP calls if a security context is present |
| Appropriate tests | `WebTestClient` sending GET/POST/DELETE and asserting `200`/`401`/`403` | Tests invoking the Spring service bean and using `StepVerifier` to assert results or `AccessDeniedException` |
| What remains unproven if testing only this layer | Does not confirm method annotations are active | Does not verify URLs, CSRF, HTTP entry points, or the full WebFilterChain |

Do not view these two layers as interchangeable alternatives. The HTTP layer can block unauthorized URLs, while the method layer protects business logic when the service is invoked from multiple entry points: HTTP controllers, other services, internal jobs, or future endpoints.

~~~mermaid
flowchart TD
    A["HTTP GET /api/reports/r-1"] --> B["SecurityWebFilterChain"]
    B --> C{"Are path/HTTP method and Authentication permitted?"}
    C -->|No identity| U["401 when login is required"]
    C -->|Missing HTTP permission| F["403 Forbidden"]
    C -->|Passes HTTP policy| D["ReportController"]
    D --> E["ReportService.read(id)"]
    E --> M{"Does @PreAuthorize pass service permissions?"}
    M -->|No| G["AccessDeniedException -> typical HTTP 403"]
    M -->|Yes| H["Mono/Flux executes business logic"]
    H --> I["HTTP 200 with result"]
    J["Another task calls ReportService.read(id)"] --> E
~~~

The HTTP codes in the diagram represent typical outcomes for APIs using HTTP Basic/Bearer and standard exception handling. Depending on configuration, missing authentication may redirect to login or return another response. Direct service calls have no HTTP status concept: they return a publisher or emit a Reactive error.

## 2. Reactor SecurityContext: Identity Follows the Subscriber

WebFlux processes requests asynchronously and may switch threads during execution. Servlet's thread-local `SecurityContextHolder` is not where Reactive applications should read Authentication. Spring Security stores security info in the **Reactor Context**; `ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>` for non-blocking access.

~~~java
Mono<String> currentPrincipalName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .filter(Authentication::isAuthenticated)
        .map(Authentication::getName);
}
~~~

When there is no security context, the publisher may complete empty. A secure application must never treat this case as a default authorized principal. When writing method security tests, what matters is that **the Reactor Context is present at the time the publisher is subscribed to**, not just when the method creating the `Mono` is invoked.

Example of a small test supplying Authentication to the Reactor Context directly:

~~~java
Authentication alice = UsernamePasswordAuthenticationToken.authenticated(
    "alice",
    "N/A",
    List.of(new SimpleGrantedAuthority("SCOPE_reports.read")));

Mono<String> observedName =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .contextWrite(ReactiveSecurityContextHolder.withAuthentication(alice));

StepVerifier.create(observedName)
    .expectNext("alice")
    .verifyComplete();
~~~

This snippet uses `org.springframework.security.authentication.UsernamePasswordAuthenticationToken`, `org.springframework.security.core.authority.SimpleGrantedAuthority`, and `reactor.test.StepVerifier`. It demonstrates context propagation, **without testing HTTP or annotations yet**.

## 3. Sample Application: One HTTP Policy and Two Method Policies

We build a reports API to highlight the distinction clearly:

- `GET /api/health` is public.
- `GET /api/reports/{id}` requires **authenticated** at the WebFilterChain, then `ReportService.read` additionally requires `SCOPE_reports.read`.
- `DELETE /api/reports/{id}` requires `ROLE_ADMIN` at the WebFilterChain, then `ReportService.delete` additionally requires `ROLE_SUPERVISOR` at method security.
- Other paths are denied.

With Spring Boot WebFlux, illustrative dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("io.projectreactor:reactor-test")
}
~~~

The configuration uses Basic authentication and dedicated lesson users. This allows testing WebFilter/method boundaries without an external authorization server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReportSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports/{id}")
                    .authenticated()
                .pathMatchers(HttpMethod.DELETE, "/api/reports/{id}")
                    .hasRole("ADMIN")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }

    @Bean
    MapReactiveUserDetailsService users() {
        return new MapReactiveUserDetailsService(
            User.withUsername("reader")
                .password("{noop}secret")
                .authorities("ROLE_USER", "SCOPE_reports.read")
                .build(),
            User.withUsername("viewer")
                .password("{noop}secret")
                .authorities("ROLE_USER")
                .build(),
            User.withUsername("admin")
                .password("{noop}secret")
                .authorities("ROLE_ADMIN")
                .build(),
            User.withUsername("superadmin")
                .password("{noop}secret")
                .authorities("ROLE_ADMIN", "ROLE_SUPERVISOR")
                .build()
        );
    }
}
~~~

`{noop}` is only for mock passwords in tests/demos; never store production passwords like this. For real HTTP credential tests, this `MapReactiveUserDetailsService` verifies username/password. Meanwhile `mockUser()` supplies a simulated Authentication to focus on authorization.

In the rules above, `hasRole("ADMIN")` checks the `ROLE_ADMIN` authority by default. `hasAuthority("SCOPE_reports.read")` in the service checks the exact authority string provided. OAuth2 scopes and roles are not automatically equivalent.

### Controller Only Routes and Invokes the Service

~~~java
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api")
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/health")
    Mono<String> health() {
        return Mono.just("ok");
    }

    @GetMapping("/reports/{id}")
    Mono<String> read(@PathVariable String id) {
        return reports.read(id);
    }

    @DeleteMapping("/reports/{id}")
    Mono<String> delete(@PathVariable String id) {
        return reports.delete(id);
    }
}
~~~

### Service Enforces Permissions at the Method Boundary

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> read(String id) {
        return Mono.just("report:" + id);
    }

    @PreAuthorize("hasRole('SUPERVISOR')")
    public Mono<String> delete(String id) {
        return Mono.just("deleted:" + id);
    }
}
~~~

Both methods illustrate behavior; `delete` simply returns a string without actually deleting from a database. When applying this to systems with real data, add owner/tenant rules if business requirements dictate and guard write operations safely.

`@EnableReactiveMethodSecurity` registers the method-security interceptor. `@PreAuthorize` is evaluated when the method is invoked through a **Spring-managed bean/proxy** with a suitable security context. It continues protecting the service even when called from somewhere other than a controller. Having the annotation in source code **is not enough** if the bean is unmanaged by Spring or method security configuration is disabled.

## 4. Matrix Separating HTTP-Layer vs. Method-Layer Errors

| Request | Identity/Authorities | WebFilterChain | Method Security | Typical HTTP Outcome |
| --- | --- | --- | --- | --- |
| GET /api/health | Anonymous | `permitAll` | No annotation | `200` |
| GET /api/reports/r-1 | Anonymous | Blocked because unauthenticated | Does not reach service | `401` |
| GET /api/reports/r-1 | viewer: `ROLE_USER` | Allowed because authenticated | Denied for missing `SCOPE_reports.read` | `403` |
| GET /api/reports/r-1 | reader: `ROLE_USER`, `SCOPE_reports.read` | Allowed | Allowed | `200` |
| DELETE /api/reports/r-1 | reader: `ROLE_USER`, `SCOPE_reports.read` | Denied for missing `ROLE_ADMIN` | Does not reach service | `403` |
| DELETE /api/reports/r-1 | admin: `ROLE_ADMIN` | Allowed | Denied for missing `ROLE_SUPERVISOR` | `403` |
| DELETE /api/reports/r-1 | superadmin: `ROLE_ADMIN`, `ROLE_SUPERVISOR` | Allowed | Allowed | `200` |

Both `DELETE` rows return `403` yet for **two different reasons**. Looking at the status code alone does not reveal which layer blocked the request. To prove the policies are right, you need positive control tests and direct service tests as shown below.

An unauthenticated request to an endpoint requiring only `authenticated()` usually receives `401` with HTTP Basic or Bearer APIs. With form login, it may receive a redirect instead of `401`. A directly denied service method emits `AccessDeniedException` in the Reactive publisher rather than generating an HTTP status by itself.

## 5. WebTestClient: Testing Both Filters and Annotations Over HTTP

`WebTestClient` with `spring-security-test` can create simulated principals and authorities via `mockUser()`, allowing each test to isolate one authorization condition. In Spring Boot WebFlux, an illustrative test setup:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
class ReportHttpSecurityTest {

    @Autowired
    WebTestClient client;

    @Test
    void publicHealthDoesNotRequireAuthentication() {
        client.get().uri("/api/health")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("ok");
    }

    @Test
    void anonymousRequestIsStoppedByHttpSecurity() {
        client.get().uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedViewerIsStoppedByMethodSecurity() {
        client.mutateWith(mockUser("viewer").roles("USER"))
            .get().uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void readerWithScopePassesBothLayers() {
        client.mutateWith(mockUser("reader")
                .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
            .get().uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("report:r-1");
    }

    @Test
    void readerCannotDeleteBecauseHttpLayerRequiresAdmin() {
        client.mutateWith(mockUser("reader")
                .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
            .mutateWith(csrf())
            .delete().uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminPassesHttpRuleButFailsServiceRule() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
            .mutateWith(csrf())
            .delete().uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void superadminPassesBothDeleteRules() {
        client.mutateWith(mockUser("superadmin")
                .roles("ADMIN", "SUPERVISOR"))
            .mutateWith(csrf())
            .delete().uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("deleted:r-1");
    }
}
~~~

Add the import `org.springframework.security.core.authority.SimpleGrantedAuthority` for the test class above. The `readerWithScopePassesBothLayers` test proves both the filter and method allow the request; `readerCannotDelete...` and `adminPassesHttpRuleButFailsServiceRule` isolate the WebFilterChain rule and annotation rule respectively. Both can return `403`, so the failure reason is deduced from the configured policies and positive controls rather than from the status code alone.

`csrf()` is attached to DELETE requests because the sample WebFlux configuration still has CSRF enabled. Without a CSRF token, requests can be blocked with `403` before reaching `hasRole("ADMIN")` or `@PreAuthorize`. A negative test could then pass for the wrong reason. When testing stateless Bearer APIs that intentionally disable CSRF by design, use that API's actual security chain.

`mockUser()` **does not verify passwords** against `MapReactiveUserDetailsService`. It injects an authenticated principal into the test request to isolate authorization conditions. To test authentication and authorization over real HTTP, send Basic or Bearer headers per your application's mechanism.

## 6. StepVerifier: Testing Method Security Independently Without HTTP

When calling the service directly, no `SecurityWebFilterChain` inspects the path. Thus we can prove annotations still enforce rules independently of HTTP:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import reactor.test.StepVerifier;

@SpringBootTest(
    properties = "spring.main.web-application-type=reactive"
)
class ReportReactiveMethodSecurityTest {

    @Autowired
    ReportService reports;

    @Test
    @WithMockUser(username = "reader",
                  authorities = "SCOPE_reports.read")
    void methodAllowsReaderWithExpectedScope() {
        StepVerifier.create(reports.read("r-1"))
            .expectNext("report:r-1")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "viewer", roles = "USER")
    void methodRejectsAuthenticatedUserWithoutScope() {
        StepVerifier.create(reports.read("r-1"))
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    @WithMockUser(username = "supervisor", roles = "SUPERVISOR")
    void methodAllowsDeleteWithoutCheckingHttpAdminRole() {
        StepVerifier.create(reports.delete("r-1"))
            .expectNext("deleted:r-1")
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void methodRejectsAdminWithoutSupervisorRole() {
        StepVerifier.create(reports.delete("r-1"))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

This example uses a **Spring-injected `ReportService` bean**, with `@EnableReactiveMethodSecurity` enabled. Spring Security Test's `@WithMockUser` supplies the security context to the publisher under test; `StepVerifier` subscribes and verifies the emitted value or error.

The `methodAllowsDeleteWithoutCheckingHttpAdminRole` case is crucial evidence: a user holding only `ROLE_SUPERVISOR` calling `reports.delete(...)` directly **succeeds** because the method annotation requires that exact role; if the same user sends an HTTP DELETE, the WebFilterChain additionally requires `ROLE_ADMIN` and denies it. The two policies do not automatically merge everywhere.

Never test method security by calling `reports.read("r-1")` and stopping; a Reactive publisher must be subscribed to in order to execute the full chain. `StepVerifier` makes success, error, and empty-completion outcomes explicit.

If you want every service call protected by both ADMIN and SUPERVISOR conditions, put **both conditions in the method policy** (or a shared policy), instead of assuming it is always called from a protected URL. This matters when the service is reused by scheduled jobs, message consumers, or other services.

### Without HTTP There Are No 401/403 Codes

`AccessDeniedException` in a method test is an exception in the Reactive stream. `401`/`403` only arise when that exception is handled in a web context via Spring Security exception translation or application handlers. If calling a service directly from non-HTTP code, the caller itself decides how to handle the error.

## 7. Sending Real HTTP Basic Credentials to Test the Authentication Path

With `MapReactiveUserDetailsService` from Section 3, sending an `Authorization: Basic ...` header traverses the HTTP authentication filter rather than merely mocking identity:

~~~java
@Test
void basicCredentialsForReaderPassBothLayers() {
    client.get().uri("/api/reports/r-1")
        .headers(h -> h.setBasicAuth("reader", "secret"))
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("report:r-1");
}

@Test
void wrongPasswordFailsBeforeMethodAuthorization() {
    client.get().uri("/api/reports/r-1")
        .headers(h -> h.setBasicAuth("reader", "wrong-secret"))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void correctViewerPasswordStillLacksServiceScope() {
    client.get().uri("/api/reports/r-1")
        .headers(h -> h.setBasicAuth("viewer", "secret"))
        .exchange()
        .expectStatus().isForbidden();
}
~~~

Add these methods to `ReportHttpSecurityTest`. The wrong-password case distinguishes **authentication** failures from the provider vs. **authorization** failures at the method. The viewer case with the right password yet missing scope shows that successful authentication does not automatically grant business permissions.

The example still tests an in-memory user store. LDAP, OAuth2 Login, or JWT Resource Server setups require additional tests exercising real connectors/decoders when the goal is proving the full authentication process.

## 8. Simulated JWT, OAuth2, and OIDC Do Not Replace Security Flows

In a WebFlux Resource Server, `mockJwt()` creates a `JwtAuthenticationToken` for tests:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

// Place this in a test context with JWT Resource Server enabled.
WebTestClient jwtReaderClient = client.mutateWith(
    mockJwt()
        .jwt(jwt -> jwt.subject("reader"))
        .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")));

jwtReaderClient.get().uri("/api/reports/r-1")
    .exchange()
    .expectStatus().isOk();
~~~

Because `mockJwt()` pre-populates authentication, the result proves WebFilter/method policies check the right authorities, but **does not prove** a real signed JWT gets decoded. Never drop this snippet into a test context that only enables HTTP Basic and conclude Resource Server works. To verify signatures, issuer, audience, and `exp`, send a real JWT via `Authorization: Bearer ...` and let `ReactiveJwtDecoder` execute.

Spring Security Test also provides `mockOAuth2Login()` and `mockOidcLogin()` for requests with simulated OAuth2/OIDC identities. They keep focus on method and HTTP authorization, without running authorization code, PKCE, ID token verification, or token exchange with an identity provider. When testing real OAuth2 Client or OIDC Login, write dedicated integration tests with a controlled provider.

By convention, OAuth2 scopes typically map to `SCOPE_reports.read`. They **do not automatically become `ROLE_ADMIN` or `ROLE_SUPERVISOR`**. Mapping JWT/opaque token claims into business roles requires an explicit converter and tests covering that converter.

## 9. Cases Where Method Security Does Not Apply as Expected

### Missing @EnableReactiveMethodSecurity

Having `@PreAuthorize` on a method in source code is not enough to activate protection; `@EnableReactiveMethodSecurity` must be configured in the application/test context. If the annotation is inactive, role checks never run and the service can return normal results even for unauthorized principals.

Having a WebFilterChain test return `401` on an endpoint does not prove method interceptors are enabled. Include at least one test invoking the service directly with an unauthorized `@WithMockUser` expecting `AccessDeniedException`.

### Instantiating Objects with new Instead of a Spring Bean

~~~java
// This is just a plain Java object; it does not go through the method-security proxy.
ReportService direct = new ReportService();

// This call does not automatically enforce @PreAuthorize.
Mono<String> result = direct.read("r-1");
~~~

That object is not Spring-managed, so annotations are not enforced. To test method security, inject `ReportService` from the Spring context or obtain the Spring-proxied bean. Never instantiate a service directly with `new` in a test and claim annotation protection works.

### Self-Invocation Within the Same Bean

Suppose a service has a `getInternalReport()` method calling an annotated `securedRead()` method in the same class. With proxy mechanisms, `this.securedRead()` may bypass the interceptor, failing to enforce `@PreAuthorize` as an external call would. This is a common architectural pitfall with AOP security.

If that boundary needs protection, consider moving the protected method to a separate Spring bean, invoking through the bean/proxy, or enforcing policy checks explicitly inside service logic.

### Lost Reactor Context or Separate Subscriptions

Reactive publishers execute only upon subscription. Creating manual callbacks, ending a pipeline with `subscribe()` elsewhere, or coordinating async mechanisms outside Reactor can prevent the security context from propagating as expected. With standard Reactor operators, context propagates per Reactor rules and is not automatically lost simply by switching schedulers.

When writing tests, use `StepVerifier` directly on the publisher and configure identity properly. If not using `@WithMockUser`, use `contextWrite(ReactiveSecurityContextHolder.withAuthentication(authentication))` in a controlled test as in Section 2.

### Methods Not Returning a Publisher

Reactive method security is designed for Reactive streams and Reactor Context. For WebFlux applications containing imperative or blocking methods, verify how your version/configuration supports method security for those signatures. Never switch a Reactive method to return a synchronous value and assume the interceptor still executes with identical context semantics.

### Bypassing the Spring Security Filter Chain in HTTP Tests

If you build `WebTestClient` bound directly to a controller or handler without Spring Security integration, requests may never execute `SecurityWebFilterChain`. When filters must be tested, use `@SpringBootTest` with `@AutoConfigureWebTestClient` to load the full application, or `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).build()` on a WebFlux application context with security configuration.

A controller-only test may still invoke a `@PreAuthorize` service and return `403`. That proves service method security, yet is insufficient to conclude HTTP matchers, CSRF, or authentication filters are active.

## 10. When Both Layers Have Different Rules, Choosing Where to Place Policies

An API rule generally fits WebFilterChain when it is tightly tied to HTTP, for example:

- Public endpoints vs. requiring login.
- Restricting `GET`, `POST`, `DELETE` per path.
- Bearer/Basic mechanisms, CSRF, CORS, sessions, and authentication entry points.

A rule generally fits method security or domain policies when it must protect **business logic invoked from multiple places**, for example:

- Only employees with approval authority may call `approveInvoice(...)`.
- Only certain scopes may export sensitive data.
- A service method may operate only on resources belonging to the current tenant or owner.

The two layers can complement each other. However, when a business rule must hold even outside an HTTP controller, **never rely solely on WebFilterChain**. For complex ownership logic, a policy/domain service checking the principal and trusted database records can be easier to maintain than stuffing every condition into expressions.

Another difference is **evaluation order**. Requests normally pass WebFilterChain before reaching controllers/services; if blocked at the HTTP layer, method security never runs. Conversely, direct non-HTTP service calls pass only through method-boundary and business-layer checks.

## 11. Test Matrix to Avoid "Green for the Wrong Reason" Tests

| Verification Question | Best Setup | Evidence to Collect |
| --- | --- | --- |
| Does the URL require login? | Send unauthenticated request via WebTestClient | `401`/redirect per contract |
| Is GET permitted on a path while DELETE is blocked? | Same principal, vary HTTP method | Per-method outcomes matching policy |
| Does WebFilterChain require ADMIN? | DELETE with user having only SUPERVISOR and valid CSRF | `403` before entering service |
| Does the method require SUPERVISOR? | Call service bean with `@WithMockUser(roles="ADMIN")` | `AccessDeniedException` |
| Do both layers allow together? | DELETE with ADMIN + SUPERVISOR and valid CSRF | `200`, success body |
| Is method security actually enabled? | Call service bean directly with missing scope | Publisher emits `AccessDeniedException` |
| Does HTTP Basic verify passwords? | Send valid/invalid Basic headers | `200`/`401` per user store data |
| Are JWTs decoded and signatures verified? | Real signed Bearer JWT via decoder in a separate test | Valid token succeeds, bad signature gets `401` |
| Does the service work when not originating from HTTP? | Direct bean test + Reactor Context | Method policy still enforced |
| Is CSRF distorting authorization tests? | Send valid CSRF on state-changing requests | `403` originates from the policy under test |

**Positive controls are just as critical as negative tests.** If all GETs return `403` due to a broken security context, a "viewer is forbidden" test still passes even when the WebFilter or method policy is misconfigured. Always test that `reader` gets `200` with `SCOPE_reports.read` and `superadmin` gets `200` with both roles.

## 12. Practice Exercises

1. **Disable method security in an isolated test context.** Keep the WebFilterChain GET rule at `authenticated()`. Send a logged-in viewer and observe that `@PreAuthorize` no longer blocks when the interceptor is disabled. Restore the config and confirm the test starts returning `403`.
2. **Relax the HTTP rule in an isolated test context.** Permit HTTP DELETE while keeping `@PreAuthorize("hasRole('SUPERVISOR')")`. Send an admin without SUPERVISOR and confirm the service still blocks it.
3. **Swap the two roles.** Use a user with only SUPERVISOR to call HTTP DELETE (blocked by WebFilterChain), then call `ReportService.delete` directly via `StepVerifier` (allowed by method). Explain why the outcomes differ.
4. **Try `new ReportService()`.** Compare with the Spring-injected bean and explain the role of the method interceptor/proxy; never treat a `new` experiment as production security proof.
5. **Check CSRF.** Remove `csrf()` from a DELETE test and observe the outcome. Re-add CSRF and compare negative/positive tests to confirm you are testing the intended layer.
6. **Compare mocks and real Basic.** Test `reader` with `mockUser().authorities(...)` and via a Basic header, then try a wrong password. Explain why mocks do not detect authentication errors.
7. **Switch to JWT Resource Server.** Use `mockJwt()` to check authorities at HTTP and method layers, then send real signed JWTs through `ReactiveJwtDecoder` in another test to verify `401` on invalid signatures/expiration.
8. **Add owner to business policy.** Make `read(id)` return only reports owned by the current principal; use a reactive repository's `Mono<Boolean>` and test `Mono.empty()`, `Mono.error(...)`, and wrong owner.
9. **Test self-invocation.** Add a method calling a `@PreAuthorize` method in the same bean; compare with calling through a separate bean, then adjust design so the policy always applies.
10. **Split test suites by responsibility.** Write a WebTestClient suite for filters + HTTP behavior and a StepVerifier suite for method boundaries. Document what each suite proves and what limitations remain.

### Target Outcomes

After this lesson, learners should be able to explain: **WebFilterChain protects HTTP requests**, while **Reactive method security protects Spring bean calls inside the Reactor security context**. Both layers can block the same request for different reasons. High-quality testing distinguishes `401` from authentication failures, `403` from HTTP or method permission failures, and `AccessDeniedException` in a directly tested publisher. `mockUser()`, `@WithMockUser`, and `mockJwt()` aid authorization testing; when real authentication verification is required, supplement them with HTTP Basic/Bearer requests through the corresponding filter/provider/decoder.

### References

- [Spring Security — Reactive HTTP Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Reactive Testing with Method Security](https://docs.spring.io/spring-security/reference/reactive/test/method.html)
