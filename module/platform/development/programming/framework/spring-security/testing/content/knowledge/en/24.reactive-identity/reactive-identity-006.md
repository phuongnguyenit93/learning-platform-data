# Anonymous, Missing-Identity, and Insufficient-Permission Cases Under Application Policy

In the **Reactive Identity** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. With `WebTestClient`, `SecurityWebFilterChain`, and `ReactiveSecurityContextHolder`, we must distinguish three situations that are easily conflated: **anonymous requests**, **Reactor context without an identity**, and **authenticated requests lacking permissions**. They can lead to different security decisions and require separate tests.

For example, a reporting API has a policy: public path for everyone; private reports only for users with `ROLE_ANALYST`; write operations also require a CSRF token if the application enables CSRF. A test proving only that a mocked user accesses an endpoint successfully is not enough. Denied cases are required to ensure resources are not exposed to unauthenticated users or logged-in users lacking permissions.

This lesson focuses on **Spring WebFlux**, illustrating HTTP tests with `WebTestClient` and testing logic depending on `ReactiveSecurityContextHolder` with `StepVerifier`. Mocked JWT/OAuth2/OIDC examples, `@WithMockUser`, and `MockMvc` are placed in their proper roles so the two security stacks are not confused.

## 1. Three Situations to Distinguish

| Situation | What Is Happening | Sign in Testing | Typical Expectation for a Protected Endpoint |
| --- | --- | --- | --- |
| **Anonymous** | Unauthenticated request; Spring Security infrastructure may represent it with anonymous authentication | Send HTTP without authentication info | Usually `401` when login is required; `200` on `permitAll` endpoints |
| **No identity in Reactor context** | No `SecurityContext` or `Authentication` found in the processing flow under test | Call a service directly without attaching `ReactiveSecurityContextHolder` | Logic requiring a user must stop or error per contract |
| **Authenticated but lacking permission** | Valid authentication exists, but authorities do not satisfy the rule | Attach `mockUser()` with an unsuitable role | Usually `403 Forbidden` |

**Anonymous and empty context are not completely synonymous terms.** A request carrying no credentials may be represented by Spring Security as an `AnonymousAuthenticationToken` when traversing the filter chain. Conversely, a `Mono` executed standalone in a unit test may have no `SecurityContext` at all in Reactor context. Neither qualifies to pass a policy requiring an authenticated user.

Additionally, `AnonymousAuthenticationToken` can have `isAuthenticated() == true` as a technical property of the authentication object. Therefore, **never check only `isAuthenticated()` to conclude that a real user has logged in**. Use Spring Security's `authenticated()` policy or a proper anonymous detection mechanism such as `AuthenticationTrustResolver`.

## 2. Building a Transparent HTTP Policy

Suppose the application has the following endpoints:

- `GET /api/public`: public.
- `GET /api/reports/42`: only `ROLE_ANALYST` may view.
- `POST /api/reports`: only `ROLE_ANALYST` may create; CSRF is enabled.
- `GET /api/account`: any **authenticated** user may enter, with no specific role required.

The decision flow can be described as follows:

```mermaid
flowchart TD
    A["WebTestClient sends request"] --> B["SecurityWebFilterChain"]
    B --> C{"Path is permitAll?"}
    C -->|Yes| D["Allow into handler"]
    C -->|No| E{"Has authenticated identity?"}
    E -->|No| F["Authentication entry point, usually 401"]
    E -->|Yes| G{"Sufficient role / authority?"}
    G -->|No| H["Access denied, usually 403"]
    G -->|Yes| I{"Write request has valid CSRF?"}
    I -->|No| J["CSRF denied, usually 403"]
    I -->|Yes or CSRF not required| D
```

HTTP status codes only have meaning when tied to the real configuration:

| Spring Security Rule | Meaning | What to Test |
| --- | --- | --- |
| `permitAll()` | Endpoint allows anonymous access as well | Sending no credentials still returns public data |
| `authenticated()` | Requires an authenticated identity | Anonymous is blocked; authenticated users pass if no other rule blocks them |
| `hasRole("ANALYST")` | Requires authority `ROLE_ANALYST` | `ROLE_VIEWER` is denied, `ROLE_ANALYST` is accepted |
| `hasAuthority("SCOPE_reports.read")` | Requires exact OAuth2 scope authority | Do not substitute `ROLE_ANALYST` unless policy allows it |
| CSRF on write requests | Requires CSRF token when CSRF protection is active | Sufficient role without CSRF is still blocked |

In the example, only **HTTP Basic** is enabled as the interactive authentication mechanism and form login is disabled so unauthenticated GET cases clearly return `401`. A system with form login may return `302` to a login page; custom authentication entry points/access-denied handlers may also change the status or body. Do not force every application to always return the same code if the HTTP contract differs.

## 3. Sample WebFlux Configuration and Controller

Here is a self-contained example to place alongside tests. Define `SecurityWebFilterChain` using `authorizeExchange`; CSRF remains enabled by default, HTTP Basic is configured, and form login is disabled:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {
    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/api/account")
    String account() {
        return "account";
    }

    @GetMapping("/api/reports/{id}")
    String report(@PathVariable String id) {
        return "report:" + id;
    }

    @PostMapping("/api/reports")
    ResponseEntity<String> createReport() {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body("created");
    }
}

@Configuration
@EnableWebFluxSecurity
class ReportSecurityConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                    .pathMatchers("/api/public").permitAll()
                    .pathMatchers("/api/account").authenticated()
                    .pathMatchers("/api/reports", "/api/reports/**")
                        .hasRole("ANALYST")
                    .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .build();
    }
}
```

Key points to note:

- `hasRole("ANALYST")` automatically applies the `ROLE_` prefix by default; `mockUser("alice").roles("ANALYST")` generates the authority matching the policy.
- `GET /api/account` requires only authentication: a user with `ROLE_VIEWER` can still access it, while anonymous must be blocked.
- HTTP rules evaluate the request before reaching the handler; an endpoint may also enforce method security in a service or tenant-based data filtering.
- For `POST /api/reports`, the CSRF filter can deny the request **before** the permission rule is evaluated. To isolate role testing, send a valid CSRF token.

In a real environment, use your application's own security configuration. The snippet above only defines an illustrative contract and does not replace testing production security beans.

## 4. Setting Up `WebTestClient` with Spring Security

For tests to run through the actual WebFilters in the application context, create the client with `bindToApplicationContext(...)` and apply `SecurityMockServerConfigurers.springSecurity()`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Here `context` is the `ApplicationContext` containing WebFlux controllers, routers, and `SecurityWebFilterChain`. When using `@WebFluxTest`, ensure the test slice loads the right security configuration; you can use `@Import(ReportSecurityConfig.class)`. When using `@SpringBootTest`, confirm that WebFlux is genuinely the application stack under test.

`springSecurity()` hooks mocked security context support into the reactive pipeline. It **does not create policies by itself**. If a test accidentally binds a standalone controller without running security WebFilters, a `200` result does not prove the endpoint is protected.

## 5. HTTP Test Suite: Anonymous, Insufficient Permission, and Sufficient Permission

The example below uses `@WebFluxTest` with JUnit 5. Assume `ReportController` and `ReportSecurityConfig` from section 3 can be imported from the test package:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(controllers = ReportController.class)
@Import(ReportSecurityConfig.class)
class ReactiveIdentityHttpTest {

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
    void anonymous_duocXemTaiNguyenCongKhai() {
        client.get()
                .uri("/api/public")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("public");
    }

    @Test
    void anonymous_khongDuocXemBaoCao() {
        client.get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void anonymous_khongDuocVaoAccount() {
        client.get()
                .uri("/api/account")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void viewer_daDangNhap_duocVaoAccount() {
        client.mutateWith(mockUser("bob").roles("VIEWER"))
                .get()
                .uri("/api/account")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    void viewer_daDangNhap_nhungThieuQuyenXemBaoCao() {
        client.mutateWith(mockUser("bob").roles("VIEWER"))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void analyst_duocXemBaoCao() {
        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("report:42");
    }

    @Test
    void analyst_thieuCsrf_khongDuocTaoBaoCao() {
        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .post()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void viewer_coCsrf_nhungThieuRole_vanBiTuChoi() {
        client.mutateWith(mockUser("bob").roles("VIEWER"))
                .mutateWith(csrf())
                .post()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void analyst_duRoleVaCsrf_duocTaoBaoCao() {
        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .mutateWith(csrf())
                .post()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isCreated()
                .expectBody(String.class).isEqualTo("created");
    }
}
```

Here the base `client` carries no mocked authentication. Each case needing permissions creates a mutated client via `mutateWith(mockUser(...))`; this prevents anonymous tests from accidentally inheriting roles from other tests.

With the HTTP Basic and form login configuration described above, `401` is the result of an unauthenticated request hitting a protected endpoint; `403` is the result of an authenticated user lacking permission or a request rejected by CSRF. If the project has multiple `SecurityWebFilterChain`s, tests must ensure the URL traverses the intended chain.

## 6. When Do You Need to Test "No Identity" Separately?

An HTTP test sending no `Authorization` header or cookie proves **behavior for unauthenticated requests**, but does not prove `ReactiveSecurityContextHolder.getContext()` always returns `Mono.empty()` everywhere. The filter chain may represent that request with anonymous authentication.

When testing **a service class that directly reads the reactive security context**, clearly define the contract for both an absent context and a context containing anonymous authentication. For example, a service accepting only a real user identity and rejecting anonymous:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

final class CurrentIdentity {

    private final AuthenticationTrustResolver trustResolver =
            new AuthenticationTrustResolverImpl();

    Mono<String> requiredUsername() {
        return ReactiveSecurityContextHolder.getContext()
                .flatMap(context -> Mono.justOrEmpty(
                        context.getAuthentication()))
                .filter(this::isRealUser)
                .switchIfEmpty(Mono.error(
                        new AccessDeniedException("Authentication required")))
                .map(Authentication::getName);
    }

    private boolean isRealUser(Authentication authentication) {
        return authentication != null
                && authentication.isAuthenticated()
                && !trustResolver.isAnonymous(authentication);
    }
}
```

Under this policy, both `null`/missing context and `AnonymousAuthenticationToken` are rejected. `AuthenticationTrustResolver` is the tool for detecting anonymous authentication; relying solely on `isAuthenticated()` can cause confusion with this authentication type. The method above illustrates identity validation; authorization problems also require matching authorities, scopes, or resource conditions.

## 7. Using `StepVerifier` to Test Each Reactor Context State

In Reactor, the security context follows **subscription context**, rather than being stored in a thread-local by default for all processing segments. Unit tests can attach or clear the context directly on the publisher under test:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContextImpl;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CurrentIdentityTest {
    private final CurrentIdentity service = new CurrentIdentity();

    @Test
    void contextTrong_biTuChoi() {
        StepVerifier.create(service.requiredUsername()
                .contextWrite(ReactiveSecurityContextHolder.clearContext()))
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    void coSecurityContextNhungKhongCoAuthentication_biTuChoi() {
        StepVerifier.create(service.requiredUsername()
                .contextWrite(
                        ReactiveSecurityContextHolder.withSecurityContext(
                                Mono.just(new SecurityContextImpl()))))
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    void anonymousAuthentication_biTuChoi() {
        Authentication anonymous = new AnonymousAuthenticationToken(
                "test-key",
                "anonymousUser",
                List.of(new SimpleGrantedAuthority("ROLE_ANONYMOUS")));

        StepVerifier.create(service.requiredUsername()
                .contextWrite(
                        ReactiveSecurityContextHolder.withAuthentication(
                                anonymous)))
            .expectError(AccessDeniedException.class)
            .verify();
    }

    @Test
    void coAuthenticationHopLe_traTenNguoiDung() {
        Authentication alice = new UsernamePasswordAuthenticationToken(
                "alice",
                "unused",
                List.of(new SimpleGrantedAuthority("ROLE_ANALYST")));

        StepVerifier.create(service.requiredUsername()
                .contextWrite(
                        ReactiveSecurityContextHolder.withAuthentication(
                                alice)))
            .expectNext("alice")
            .verifyComplete();
    }
}
```

The `reactor-test` dependency (usually brought into test scope by a WebFlux/Spring Boot project) provides `StepVerifier`; if absent, add the corresponding test dependency.

The four independent tests prove:

1. `clearContext()` prevents the publisher from finding a security context: the service errors per contract.
2. `SecurityContext` exists yet `getAuthentication()` returns `null`: the service also errors, without throwing a mapping error on `null`.
3. `AnonymousAuthenticationToken` exists yet is still not a real user: the service errors.
4. Valid non-anonymous authentication exists: the service returns the username.

These are unit tests of **reactive context logic**, not proof of HTTP status `401` or `403`. Translating `AccessDeniedException` into an HTTP response depends on the filter chain, entry point, and how exceptions travel through the HTTP pipeline. To assert status codes, write `WebTestClient` tests as in the previous section.

## 8. Insufficient Permission Differs from Missing Identity

A user can log in successfully yet lack the authority to access a resource. With an API restricted to `ROLE_ANALYST`:

```java
client.mutateWith(mockUser("bob").roles("VIEWER"))
        .get()
        .uri("/api/reports/42")
        .exchange()
        .expectStatus().isForbidden();
```

This is a `403` case because authentication `bob` exists and has `ROLE_VIEWER`, but not `ROLE_ANALYST`. If a test used `mockUser("bob").roles("ANALYST")` and still expected `403`, another business condition (such as tenant) would be required, or the expectation must be fixed to match policy.

In Spring Security, two APIs are easy to confuse:

```java
// Creates ROLE_ANALYST, matching hasRole("ANALYST")
mockUser("alice").roles("ANALYST");

// Creates literal authority "ANALYST", not equivalent to ROLE_ANALYST
mockUser("alice").authorities(
        new SimpleGrantedAuthority("ANALYST"));
```

With an OAuth2 JWT resource server, the application may check `SCOPE_reports.read`. Use `mockJwt()` and appropriate authorities instead of assuming `ROLE_ANALYST` and `SCOPE_reports.read` mean the same thing:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt()
        .jwt(jwt -> jwt
                .subject("alice")
                .claim("tenantId", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports/42")
    .exchange()
    .expectStatus().isOk();
```

The `200` assertion in the last example **only holds when** the test context's rule requires the corresponding scope; with `ReportSecurityConfig` in section 3, this request still returns `403` because the rule demands `ROLE_ANALYST`. `mockJwt()` provides a mocked authentication; it does not verify a real token's signature, `exp`, `aud`, or `iss`.

## 9. Testing Matrix for Application Policy

With the HTTP Basic filter chain and endpoints from section 3:

| Request | Simulated Identity | Expectation | Goal |
| --- | --- | --- | --- |
| `GET /api/public` | No credentials | `200` | `permitAll` works |
| `GET /api/account` | No credentials | `401` | `authenticated` rejects unauthenticated requests |
| `GET /api/account` | `ROLE_VIEWER` | `200` | Logged-in user satisfies `authenticated` |
| `GET /api/reports/42` | No credentials | `401` | Report is not public |
| `GET /api/reports/42` | `ROLE_VIEWER` | `403` | Authenticated but missing role |
| `GET /api/reports/42` | `ROLE_ANALYST` | `200` | Matching role is allowed |
| `POST /api/reports` | `ROLE_ANALYST`, missing CSRF | `403` | CSRF protection on write requests |
| `POST /api/reports` | `ROLE_VIEWER`, with CSRF | `403` | Denied due to role, isolating CSRF error |
| `POST /api/reports` | `ROLE_ANALYST`, with CSRF | `201` | Both role and CSRF satisfied |

If an anonymous GET test returns `302` or `403` instead of `401`, check the entry point, form login, multiple filter chains, and custom handlers. If an anonymous POST without CSRF returns `403`, you cannot yet conclude whether the authorization rule is right or wrong: CSRF may have blocked the request before authentication was checked. When testing authorization on POST, supply a valid CSRF token in the test.

## 10. Be Careful with Context and Test Independence

In WebFlux, `ReactiveSecurityContextHolder` uses Reactor context. Several patterns easily cause bugs or lose identity:

- Reading `SecurityContextHolder.getContext()` as a thread-local inside a Reactive sequence and assuming it is the current request's principal.
- Calling `subscribe()` manually, detaching from the pipeline with the attached context, losing propagation of the intended security context.
- Capturing authentication at one point and storing it in a singleton/service field shared across multiple requests.
- Reusing a `WebTestClient` mutated with admin privileges for anonymous tests.
- Combining `@WithMockUser` and `mutateWith(mockUser(...))` simultaneously without clarifying which authentication source takes effect.

Prefer reading identity **at subscription time** from `ReactiveSecurityContextHolder`, passing the same publisher through Reactor transformations, and setting identity per test. In HTTP integration tests, using `WebTestClient` with `SecurityWebFilterChain` verifies permissions at the request boundary; in service logic, use `StepVerifier` and `contextWrite` to test behavior with and without identity in context.

## 11. Advanced Cases to Add When Specific Policies Exist

**Tenant or owner-based authorization:** even `ROLE_ANALYST` might only be allowed to view resources in `tenant-a`. Add a case with the right role but wrong tenant that must be blocked, and verify the service/repository does not return another tenant's data.

**Method-level authorization:** when using `@PreAuthorize` on Reactive services, the application must enable `@EnableReactiveMethodSecurity` and methods must run through a Spring proxy. Service tests bypassing the proxy can skip the rule even while HTTP tests run.

**Mocked tokens and real tokens:** `mockJwt()`, `mockOpaqueToken()`, and `mockOAuth2Login()` simulate identities to test permissions. To verify decoder, introspection, issuer, audience, or token expiry, send a Bearer token over HTTP and configure an appropriate `ReactiveJwtDecoder`/`ReactiveOpaqueTokenIntrospector`.

**Anonymous with explicit policies:** if the application intentionally allows anonymous access to certain endpoints or checks `anonymous()`, test both unauthenticated users and logged-in users. Do not infer that `permitAll()` and `anonymous()` are identical: `permitAll()` allows both groups, whereas `anonymous()` specifically matches anonymous users per the policy.

**Anonymous authentication and manual checks:** because `AnonymousAuthenticationToken` can report `isAuthenticated()` as `true`, custom services need `AuthenticationTrustResolver` or an equivalent policy. Do not assume `principal.getName()` equal to `"anonymousUser"` is always a reliable indicator; the name can be configured differently.

**HTTP results depend on configuration:** `401`/`403` in this lesson are expectations for the sample security chain. Authentication entry points, CSRF, form login, exception handling, and multiple chains can alter error responses. Tests should assert the concrete policy of the running application.

## 12. Common Testing Mistakes

**Testing only `200` for users with the role.** Does not prove anonymous or underprivileged users are blocked. Need full allowed/denied pairs.

**Confusing missing permissions with unauthenticated.** A `ROLE_VIEWER` user getting `403` differs from a request without credentials typically getting `401`. Assertions and test setup must reflect this difference.

**Assuming omitting a Bearer token means Reactor context is empty.** Security filters may put anonymous authentication into the context. Test an empty context with a separate unit test.

**Checking only `isAuthenticated()` in a service.** With anonymous authentication, that value is insufficient. Use a trust resolver or the intended Spring Security policy.

**Forgetting CSRF in POST tests.** You may receive `403` due to CSRF and mistake it for the role policy denying access. Use `csrf()` when isolating role errors.

**Misconfiguring Spring Security on WebTestClient.** `bindToController(...)` does not automatically bring the full security chain. To test policy, use a WebFlux context with `SecurityWebFilterChain` and `.apply(springSecurity())` or an equivalently configured integration test.

**Using `MockMvc` for WebFlux logic thinking it is equivalent.** `MockMvc` is a Servlet testing tool. For Reactive `SecurityWebFilterChain` and Reactor context, use `WebTestClient`. Servlet applications need their own filter chain and `spring-security-test` post-processors.

**Confusing role with scope.** `hasRole("ANALYST")` requires `ROLE_ANALYST`; `hasAuthority("SCOPE_reports.read")` requires the exact scope authority. Tests must follow the actual rule.

## 13. Completion Checklist

- Clear policies exist for `permitAll`, `authenticated`, roles/authorities, and write requests requiring CSRF.
- The test suite executes through WebFlux's `SecurityWebFilterChain`; `WebTestClient` is configured properly.
- Cases exist for anonymous accessing public endpoints and being blocked on protected endpoints.
- Cases exist for authenticated users **lacking a role** and **having the role** with corresponding `403`/`200` assertions.
- POST tests separate CSRF failures from authorization failures.
- Service tests use `ReactiveSecurityContextHolder` when verifying **empty context**, **anonymous authentication**, and **valid authentication**.
- Never rely solely on `isAuthenticated()` to distinguish anonymous from authenticated users.
- Identities and authorities are set individually per test without accidentally leaking across requests.
- Mocked JWT/OAuth2/OIDC tests are used for authorization; real tokens are used when verifying decoders/introspection.
- HTTP status and response bodies are checked against the application's specific contract, including custom entry points and exception handlers if customized.

**Expected outcome:** a Reactive test suite capable of proving public resources remain accessible to anonymous users, protected resources reject unauthenticated requests, and users with an identity but insufficient permissions are still blocked. Combining `WebTestClient` with `StepVerifier` verifies both Spring Security's HTTP behavior and identity-consuming logic in Reactor context without conflating anonymous with an empty context.
