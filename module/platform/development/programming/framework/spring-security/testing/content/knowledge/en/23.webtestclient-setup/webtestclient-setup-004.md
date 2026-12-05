# `SecurityMockServerConfigurers.springSecurity` to Attach Test Support

In the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module, we need to verify authentication, authorization, and HTTP protection behavior in **Reactive (Spring WebFlux)** applications. The `spring-security-test` toolkit lets us use `WebTestClient` with mock identities, test access permissions, CSRF, OAuth2/JWT/OIDC, and allowed or denied scenarios. For these tests to be meaningful, `WebTestClient` must run through the application's actual Spring Security configuration.

The centerpiece of this lesson is:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Calling `.apply(springSecurity())` integrates Spring Security test support into a `WebTestClient` that is **bound directly to the WebFlux application context**. When combined with post-processors such as `mockUser()`, `mockJwt()`, `mockOpaqueToken()`, or `csrf()`, we can control the identity or test request while still observing the decisions of the security filter chain.

## 1. The Problem `springSecurity()` Solves

Suppose an application has these endpoints:

- `GET /api/public` allows everyone to access.
- `GET /api/reports/{id}` only allows users with the `ANALYST` role.
- `POST /api/reports` only allows users with the `ANALYST` role and must include a valid CSRF token when CSRF is enabled.

If a test only instantiates a controller and invokes the handler, an unauthenticated request can still return `200` because Spring Security was never placed into the processing pipeline. That result proves controller logic, but does not prove the endpoint is protected.

In WebFlux, HTTP security works primarily through `SecurityWebFilterChain` and `WebFilter` instances. Therefore, a proper security test must ensure **these filters run together with the controller**. `SecurityMockServerConfigurers.springSecurity()` is the helper that wires this integration into `WebTestClient` tests.

```mermaid
flowchart LR
    A["WebTestClient"] --> B["springSecurity() integration"]
    B --> C["WebFlux WebFilter chain"]
    C --> D["SecurityWebFilterChain"]
    D --> E{"Authentication and authorization"}
    E -->|Allowed| F["Controller"]
    E -->|Unauthenticated| G["401 Unauthorized"]
    E -->|Missing role / CSRF| H["403 Forbidden"]
```

**Distinction:** `springSecurity()` does not automatically generate accounts, roles, access tokens, or policies. It connects the test mechanism to the existing Spring Security configuration. Identity, authorities, access conditions, and HTTP outcomes must still be set up, controlled, and asserted explicitly.

## 2. Required Libraries and Application Type

In a Spring Boot project using WebFlux and Spring Security, at a minimum the appropriate dependencies are required:

```gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-webflux"
    implementation "org.springframework.boot:spring-boot-starter-security"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
}
```

The example uses Gradle Groovy syntax; dependency versions are managed by the project's Spring Boot BOM. With Maven, use the corresponding dependencies in `test` scope.

| Component | Role |
| --- | --- |
| `WebTestClient` | Sends simulated HTTP requests and verifies status/headers/body reactively |
| `SecurityWebFilterChain` | Defines WebFlux authentication, authorization, and request protection rules |
| `SecurityMockServerConfigurers.springSecurity()` | Attaches Spring Security Test support to a client bound to the WebFlux context |
| `mockUser()`, `mockJwt()`, `mockOpaqueToken()` | Supplies mock identities/tokens for test requests |
| `csrf()` | Supplies a mock CSRF token when testing requests requiring CSRF |
| `@WebFluxTest`, `@SpringBootTest` | Creates a test context scoped to a controller slice or full application integration |

This API belongs to **Reactive Spring Security Test**. For Servlet applications using `MockMvc`, the counterpart is `SecurityMockMvcConfigurers.springSecurity()` or Spring Boot test filter chain support; do not apply `SecurityMockServerConfigurers` to Servlet.

## 3. Minimal Setup: Method Call Order

Suppose the test has a Spring-managed WebFlux `ApplicationContext`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

class ReportSecurityTest {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }
}
```

The steps execute in order:

1. **`bindToApplicationContext(context)`** creates a simulated request environment based on beans and handlers in the WebFlux context.
2. **`apply(springSecurity())`** connects Spring Security testing support to the WebFlux filter chain and enables attaching mock security contexts to requests.
3. **`configureClient()`** transitions to customizing client settings, such as base URL, default headers, and timeouts.
4. **`build()`** builds the client used in HTTP tests.

Example of customizing the client after attaching security support:

```java
client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .baseUrl("/api")
        .responseTimeout(Duration.ofSeconds(5))
        .build();
```

With `baseUrl("/api")`, a `.uri("/reports/42")` request targets `/api/reports/42`; keep base URL and test paths consistent to avoid misdiagnosing a `404` error as a security failure.

## 4. Complete Example with `@WebFluxTest`, Roles, and CSRF

The test suite below demonstrates the same application with a public endpoint, an `ANALYST`-only endpoint, and a write operation requiring CSRF. The test uses JUnit 5 and Spring Security Test post-processors.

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
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@WebFluxTest(
        controllers = WebSecuritySetupTest.ReportsController.class)
@Import(WebSecuritySetupTest.ApiSecurityConfig.class)
class WebSecuritySetupTest {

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
    void publicEndpoint_khongCanDangNhap() {
        client.get()
                .uri("/api/public")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("public");
    }

    @Test
    void reports_khongCoAuthentication_tra401() {
        client.get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void reports_coNguoiDungNhungThieuRole_tra403() {
        client.mutateWith(mockUser("viewer").roles("VIEWER"))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void reports_analystDuocPhep_tra200() {
        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("report:42");
    }

    @Test
    void create_thieuCsrf_tra403() {
        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .post()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void create_duRoleVaCsrf_tra201() {
        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .mutateWith(csrf())
                .post()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isCreated()
                .expectBody(String.class).isEqualTo("created");
    }

    @RestController
    static class ReportsController {

        @GetMapping("/api/public")
        String publicInfo() {
            return "public";
        }

        @GetMapping("/api/reports/{id}")
        String report(@PathVariable String id) {
            return "report:" + id;
        }

        @PostMapping("/api/reports")
        ResponseEntity<String> create() {
            return ResponseEntity
                    .status(HttpStatus.CREATED)
                    .body("created");
        }
    }

    @Configuration
    @EnableWebFluxSecurity
    static class ApiSecurityConfig {

        @Bean
        SecurityWebFilterChain securityWebFilterChain(
                ServerHttpSecurity http) {
            return http
                    .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/api/public").permitAll()
                        .pathMatchers(
                                "/api/reports", "/api/reports/**")
                        .hasRole("ANALYST")
                        .anyExchange().denyAll())
                    .httpBasic(Customizer.withDefaults())
                    .build();
        }
    }
}
```

Here, `@WebFluxTest` creates a **slice** focused on the WebFlux layer; `@Import` brings the example's security config into the context. `httpBasic(...)` provides an authentication mechanism with a default entry point so unauthenticated requests to protected endpoints return `401`. `SecurityWebFilterChain` still enables CSRF by default, so POST must carry a valid CSRF token.

This test **does not** verify the password of user `alice`. `mockUser("alice")` creates a mock authentication for a request; what we are verifying is that the HTTP and CSRF rules work properly for a principal with or without the role.

## 5. Distinguishing `.apply(springSecurity())` and `.mutateWith(...)`

The two calls appear near each other but serve different purposes:

| Syntax | Scope | Meaning |
| --- | --- | --- |
| `.apply(springSecurity())` | Client creation phase | Integrates Spring Security Test with the WebFlux context and WebFilter chain |
| `client.mutateWith(mockUser("alice"))` | On the client for a group of requests/tests | Creates a variant client with a mock authentication |
| `client.mutateWith(mockJwt())` | On the client for JWT tests | Simulates a `JwtAuthenticationToken` for the request |
| `client.mutateWith(csrf())` | On the client for CSRF tests | Attaches appropriate test CSRF data |

You should build a **base client** with `.apply(springSecurity())`, then use `.mutateWith(...)` in each test:

```java
WebTestClient analyst = client.mutateWith(
        mockUser("alice").roles("ANALYST"));

analyst.get()
        .uri("/api/reports/42")
        .exchange()
        .expectStatus().isOk();
```

This keeps tests from accidentally retaining admin permissions across all requests. Avoid mutating a shared client and storing it back into a field across tests, as leftover state can cause misleading "unauthenticated" test results.

## 6. Testing JWT or Opaque Tokens on the Same Foundation

If the WebFlux application acts as an **OAuth2 Resource Server**, you can use `mockJwt()` or `mockOpaqueToken()` once Spring Security Test is integrated. For example, an endpoint requiring authority `SCOPE_reports.read`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

client.mutateWith(mockJwt()
        .jwt(jwt -> jwt
                .subject("user-42")
                .claim("tenantId", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports/42")
    .exchange()
    .expectStatus().isOk();
```

The example above **assumes** the filter chain in the test is configured to accept authentication and allow `SCOPE_reports.read` on that path. If you are using the configuration from section 4 requiring `ROLE_ANALYST`, the request above will still return `403`, because a scope does not automatically become a role. You must update the rule in the test context or supply the authority matching the actual policy.

Similarly, you can test a principal from an opaque token:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOpaqueToken;

client.mutateWith(mockOpaqueToken()
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports/42")
    .exchange()
    .expectStatus().isOk();
```

These post-processors **do not send a real JWT/opaque token via the Bearer header**, do not prove signature verification runs, do not prove tokens are decoded/introspected, do not prove expired tokens are rejected, and do not prove claims are mapped as in production config. To test the real Bearer path, use the header:

```java
client.get()
        .uri("/api/reports/42")
        .headers(headers -> headers.setBearerAuth(signedJwt))
        .exchange()
        .expectStatus().isOk();
```

This snippet requires the WebFlux resource server to have an appropriate `ReactiveJwtDecoder` to decode and verify `signedJwt`. Do not mix `mockJwt()` and a Bearer header in the same test and conclude the decoder was tested.

## 7. Distinguishing 401, 403, 404, and CSRF Errors

In a security test suite, distinguish filter chain errors from failures caused by the controller not being invoked properly:

| Symptom | Common Cause | Check Next |
| --- | --- | --- |
| `401 Unauthorized` | Unauthenticated; entry point requires login/Bearer | Did you attach `mockUser()`/`mockJwt()` in the right test? |
| `403 Forbidden` | Authenticated but missing authority | Do roles/authorities match the policy? |
| `403` on POST/PUT/DELETE | CSRF is enabled but request lacks token | Try `.mutateWith(csrf())` and compare |
| `404 Not Found` | URI does not match a handler or base URL was joined incorrectly | Check `@RequestMapping` and the actual URI |
| `302 Found` or login redirect | Context has form login or another entry point | Confirm the right security configuration |
| `200` when expecting `401/403` | Security filter chain is not connected, or test accidentally uses a default identity | Re-check WebTestClient binding, imported security config, and active rules |

**Do not change the expectation to `403` just because the test currently returns `403`.** When testing "missing role", ensure the request is already authenticated and not blocked early by CSRF. When testing "not logged in", use an HTTP method that does not require CSRF (such as GET) to isolate the cause.

## 8. `bindToApplicationContext` vs. `bindToController` and `bindToServer`

Choosing how to build `WebTestClient` determines which layers you are testing:

| Client Creation Method | Characteristics | Appropriate When |
| --- | --- | --- |
| `bindToApplicationContext(context)` | Simulated requests pass through WebFlux infrastructure from the Spring context; supports `.apply(springSecurity())` | Testing the WebFilter chain and controllers without opening a network port |
| `bindToController(controller)` | Creates minimal infrastructure for one or a few controllers; lacks full production config by default | Testing pure controllers or when required filters are explicitly added |
| `bindToServer()` | Sends real HTTP to a server running on a network port | End-to-end testing; server filters must be configured on the server side |
| Auto-configured Spring Boot WebTestClient | May already integrate the WebFlux context and filters for the test scope | Testing `@SpringBootTest` or `@WebFluxTest` per Boot configuration |

### With `bindToController(...)`

```java
WebTestClient controllerOnly = WebTestClient
        .bindToController(new ReportsController())
        .build();
```

This client does not automatically carry the application's full Spring Security configuration. A test can invoke the handler successfully even when the request is unauthenticated. When the goal is to verify production authorization rules, use a context with the security chain or explicitly attach all required filters appropriately.

### With `bindToServer()`

```java
WebTestClient networkClient = WebTestClient.bindToServer()
        .baseUrl("http://localhost:8080")
        .build();
```

This is real HTTP. The server itself must configure Spring Security, and the test must use valid cookies/sessions or Bearer tokens; **`mockUser()` is not a credential that can be sent over the network to another server**. Do not assume `springSecurity()` on the client changes the security filter chain of an already-running server process.

### With an auto-configured client

In Spring Boot tests, an injected `WebTestClient` may already have the necessary filters attached. Do not assume solely from the presence of a `WebTestClient` bean that every rule and security test post-processor is ready; verify the annotation scope, test slice, filter chain, and a `401/200` pair to confirm. When building manually with `bindToApplicationContext`, `.apply(springSecurity())` is the clearest and easiest way to verify.

## 9. Using `@WithMockUser` with Reactive Tests

`@WithMockUser` is commonly used to set up authentication for a test method:

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "alice", roles = "ANALYST")
void analystCanReadReports() {
    client.get()
            .uri("/api/reports/42")
            .exchange()
            .expectStatus().isOk();
}
```

With the appropriate Spring test context and Security test listeners, this annotation establishes a mock authentication for the duration of the test. However, WebFlux manages security context via Reactor context, so when you want **per-request** identity visibility or multiple identities in the same test, `client.mutateWith(mockUser(...))` is often easier to read and less coupled to test context propagation.

Do not mix `@WithMockUser` and `mutateWith(mockUser(...))` and guess which takes precedence. Choose one clear authentication source per test case; when multiple principals are needed, create separate client variants.

## 10. Testing Multiple Identities and Access Conditions

A basic matrix for an endpoint restricted to `ROLE_ANALYST`:

| Identity / Request | Authority | CSRF on POST | GET Report | POST Create Report |
| --- | --- | --- | --- | --- |
| Anonymous | None | No | `401` | May be `403` due to CSRF blocking first |
| `mockUser("viewer")` | `ROLE_VIEWER` | No | `403` | `403` |
| `mockUser("alice")` | `ROLE_ANALYST` | No | `200` | `403` |
| `mockUser("alice")` | `ROLE_ANALYST` | Yes | `200` | `201` per sample controller |

When you want to prove the role-denial branch, use GET or supply a valid CSRF token on POST before asserting `403`. When you want to prove the CSRF branch, use a principal that already has sufficient permissions to eliminate the role cause.

Test additional conditions depending on the actual policy: tenant from a JWT claim, scope-based authorities, locked authentications, principals with no authorities, and user-scoped data access.

## 11. Common Setup Mistakes

**Forgetting the static import from the right package.** `SecurityMockServerConfigurers.springSecurity` lives in `org.springframework.security.test.web.reactive.server`. Importing `springSecurity()` with the same name from `SecurityMockMvcConfigurers` for Servlet will not work with `WebTestClient`.

**Binding to the wrong context.** `bindToController` creates a narrow handler setup, whereas `bindToApplicationContext` uses beans in the WebFlux context. To test the filter chain, bind to the context containing `SecurityWebFilterChain`.

**Forgetting to include security config in the test slice.** `@WebFluxTest` may not load all application components. If the production policy lives in a separate class not loaded by the slice, use `@Import` or an appropriate integration test, and verify no default chain is substituting for it.

**Testing only the happy path.** A single `200` test with `mockUser()` is not enough to prove an endpoint is protected. Always add an anonymous `401` case and an authenticated insufficient-privilege `403` case when the policy requires them.

**Confusing `ROLE_` and `SCOPE_`.** `.roles("ANALYST")` creates authority `ROLE_ANALYST`. `hasRole("ANALYST")` looks for that authority, whereas `hasAuthority("SCOPE_reports.read")` requires the specific scope. Do not treat them as equivalent.

**POST returning `403` without clear cause.** CSRF may be blocking the request before authorization is checked. Use `csrf()` in the test that needs to isolate the authorization decision.

**Assuming `mockJwt()` verifies JWT signatures.** It supplies a mock authentication to exercise security rules; it does not run the decoder, verify the issuer, or check token expiration. Keep real token tests with Bearer headers separate.

**Attaching a mock identity to a real network client.** `bindToServer` runs HTTP out-of-process; the test's fake Reactor context identity does not automatically become a cookie or Bearer token accepted by the server.

**Using WebTestClient with an MVC app and expecting `SecurityWebFilterChain`.** `SecurityMockServerConfigurers` is for WebFlux. For Servlet apps, use `MockMvc` and Servlet Spring Security Test (or an explicitly designed bridge), avoiding mixing up the two stacks.

## 12. Testing Checklist and Expected Outcomes

- The context loads the right `SecurityWebFilterChain` and the right controllers/WebFlux handlers.
- `WebTestClient` is bound to the WebFlux application context and `.apply(springSecurity())` is called before `.configureClient().build()` when manually building the client.
- Tests cover public endpoints, unauthenticated (`401`), authenticated without permission (`403`), and authorized (`200/201`) cases.
- Tests supply mock principals with `mockUser()` or mock tokens matching the layer being verified; do not assume `@WithMockUser` creates a JWT or OAuth2 client.
- For state-changing requests, CSRF is considered and `csrf()` is used when isolating authorization failures.
- Rules for `ROLE_*`, `SCOPE_*`, tenant claims, and HTTP status codes are asserted according to policy.
- Separate real Bearer token tests exist when the goal is testing decoders, introspection, signatures, issuer/audience, or JWT expiration.
- `bindToApplicationContext`, `bindToController`, and `bindToServer` are clearly distinguished so security is never claimed tested when the filter chain did not actually run.
- Clients mutated with permissions are not shared across test cases in a way that leaks state.

**Key takeaway:** `SecurityMockServerConfigurers.springSecurity()` is the essential integration step when manually building `WebTestClient` from a WebFlux application context. Only after attaching Spring Security do `mockUser()`, `mockJwt()`, or `csrf()` tests allow us to simulate requests with different identities/permissions and inspect the security filter chain's decisions. Each test should accurately prove one allowed or denied branch, with a clear cause.
