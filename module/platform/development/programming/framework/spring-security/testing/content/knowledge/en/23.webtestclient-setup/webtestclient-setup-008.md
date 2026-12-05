# Do Not Use Servlet Post-Processors for WebFlux Requests

In Spring Security, both `MockMvc` and `WebTestClient` can test HTTP endpoints with mock users, CSRF tokens, JWTs, or OAuth2/OIDC sessions. However, **the two toolkits attach security state to requests using different mechanisms**. A `RequestPostProcessor` built for Servlet's `MockHttpServletRequest` cannot be attached directly to a `WebTestClient` Reactive request.

This lesson belongs to the **WebTestClient Setup** chapter in the `SPRING_SECURITY_TESTING` module. The goal is to choose the right `spring-security-test` tools to verify authentication, authorization, and HTTP protection in **Spring WebFlux**: configuring `WebTestClient` with `springSecurity()`, mocking principals with `mockUser()`, supplying CSRF with `csrf()`, testing JWTs with `mockJwt()`, and distinguishing mock OAuth2/OIDC logins. Each example clarifies when a request is permitted, when it returns 401/403, and why tests can fail or mislead when mixing Servlet and Reactive APIs.

## 1. Two HTTP Models, Two Post-Processor Families

`MockMvc` is built on Spring MVC, `DispatcherServlet`, and `MockHttpServletRequest`. `WebTestClient` is built on WebFlux, `WebHandler`, and `ServerWebExchange`. Although both follow a "send request then assert response" style, the functions that populate SecurityContext in tests do not share the same types.

| Purpose | Servlet: MockMvc | Reactive: WebTestClient |
|---|---|---|
| Spring Security integration | `MockMvcBuilders...apply(SecurityMockMvcConfigurers.springSecurity())` | `WebTestClient.bindToApplicationContext(context).apply(SecurityMockServerConfigurers.springSecurity())` |
| Mock user | `.with(user("lan"))` | `.mutateWith(mockUser("lan"))` |
| CSRF token | `.with(csrf())` from `SecurityMockMvcRequestPostProcessors` | `.mutateWith(csrf())` from `SecurityMockServerConfigurers` |
| Mock JWT | `.with(jwt())` | `.mutateWith(mockJwt())` |
| Mock OAuth2 login | `.with(oauth2Login())` | `.mutateWith(mockOAuth2Login())` |
| Mock OIDC login | `.with(oidcLogin())` | `.mutateWith(mockOidcLogin())` |
| HTTP/Context object | Servlet request and `SecurityContextHolder` | `ServerWebExchange` and Reactive `SecurityContext` in Reactor context |

Method names like `csrf()` appear on both sides, but **their static imports belong to different classes**. Mixing imports easily leads to immediate compile-time type errors or uses a mocking mechanism unsuitable for the layer under test.

```mermaid
flowchart TD
    A[Want to test an endpoint with Spring Security] --> B{Which web stack does the app use?}
    B -- Spring MVC / Servlet --> C[MockMvc]
    B -- Spring WebFlux --> D[WebTestClient]
    C --> E[SecurityMockMvcRequestPostProcessors]
    D --> F[SecurityMockServerConfigurers]
    E --> G[MockHttpServletRequest and Servlet filters]
    F --> H[ServerWebExchange and WebFilter chain]
    G --> I[Verify status and business behavior]
    H --> I
```

**Do not infer the web stack solely from the `spring-security-test` dependency.** An application can pull both MVC and WebFlux libraries onto the test classpath. Determine which controller/server is actually running and which security chain is created: `SecurityFilterChain` for Servlet, `SecurityWebFilterChain` for Reactive.

## 2. Wrong Example: Bringing a Servlet Post-Processor to WebTestClient

The following illustrates a common mistake when copying from a `MockMvc` test:

```java
// WRONG: user() here belongs to SecurityMockMvcRequestPostProcessors.
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

// WebTestClient does not have a .with(user(...)) method for this request.
webTestClient.get()
        .uri("/api/orders/42")
        .with(user("lan")) // Incompatible with the WebFlux API
        .exchange();
```

Similarly, `SecurityMockMvcRequestPostProcessors.jwt()` and `csrf()` are **Servlet RequestPostProcessors**. They are designed for `MockMvc.perform(...)`, not `WebTestClient`. Casting or constructing a Servlet mock request will not turn them into a mechanism that populates `ReactiveSecurityContextHolder`.

Another misplaced variant is creating a `UsernamePasswordAuthenticationToken`, calling `SecurityContextHolder.getContext().setAuthentication(...)` on the test thread, and expecting the WebFlux server to see that user. With Reactor, execution can switch threads and relies on Reactor context; Servlet's ThreadLocal `SecurityContextHolder` **is not a reliable way to pass authentication to a WebFlux request**.

Use the test configurers designed for Reactor/WebFlux:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient
        .mutateWith(mockUser("lan"))
        .get()
        .uri("/api/orders/42")
        .exchange()
        .expectStatus().isOk(); // Only passes when the endpoint permits the default USER.
```

`mockUser("lan")` supplies an authenticated mock user but **does not automatically grant all permissions**. By default, the utility grants the standard role corresponding to `ROLE_USER`; if the endpoint requires a custom authority such as `ORDER_READ`, you must pass that authority explicitly.

## 3. Connecting WebTestClient with Spring Security WebFlux

In tests that do not run an external HTTP server, the key setup is binding `WebTestClient` to an **ApplicationContext** containing `SecurityWebFilterChain` and applying the `springSecurity()` test configurer:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

class ReactiveSecurityTestSupport {
    @Autowired
    ApplicationContext context;

    WebTestClient webTestClient;

    @BeforeEach
    void configureClient() {
        webTestClient = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }
}
```

This is **setup inside a Spring test class**, not a standalone complete test: it requires `@SpringBootTest` or `@WebFluxTest` with the appropriate beans and security chain. `springSecurity()` ensures security mock tests use Spring Security's Reactive mechanism when executing requests.

With `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)` for a WebFlux application, you can use the setup above. With `@WebFluxTest(controllers = ...)`, you must `@Import` the appropriate security configuration if the slice does not load the security chain to be verified. A test checking only a controller that accidentally omits the filter chain can report 200 even when production would return 403.

### Distinguishing bind-to-context and bind-to-server

| WebTestClient Type | Where Does the Request Run? | Is `mutateWith(mockUser())` Appropriate? |
|---|---|---|
| `bindToApplicationContext(context)` + `apply(springSecurity())` | WebFlux handler/filter chain in the same test environment | **Yes**; this is the typical setup. |
| `bindToController(controller)` | Directly bound controller, not necessarily with the production security chain | Only if the required security filters/test configurers are explicitly configured; do not infer from defaults. |
| `bindToServer().baseUrl(...)` or client over a real HTTP port | Network request to an independent server | **Do not use in-process mock principals to assume the server authenticated the request**; send cookies, Basic/Bearer tokens, or perform actual login. |

On a bind-to-server client, mutating a client object in the test process **does not inject an Authentication into the server-side Reactor context**. To test real authentication from the outside, send actual HTTP credentials/tokens. To use `mockUser()` for in-process integration testing of HTTP protection, choose bind-to-context and install `springSecurity()`.

## 4. Sample Reactive Application: URL Authorization and CSRF

The example below uses Spring Boot WebFlux with `spring-boot-starter-webflux`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`. It focuses on authorization in `SecurityWebFilterChain` so the business service can be mocked in tests.

**Security configuration:**

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class DemoReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers(HttpMethod.GET, "/api/orders/**")
                        .hasAuthority("ORDER_READ")
                        .pathMatchers(HttpMethod.POST, "/api/orders/**")
                        .hasAuthority("ORDER_WRITE")
                        .anyExchange().authenticated())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

Here `httpBasic()` provides a default entry point for unauthenticated requests (typically **401**). `hasAuthority("ORDER_READ")` and `hasAuthority("ORDER_WRITE")` compare the exact authority string without automatically adding `ROLE_`. `ServerHttpSecurity` still enables CSRF by default; `POST` requests must carry a valid CSRF token to distinguish CSRF errors from permission errors.

**Reactive controller and service:**

```java
import reactor.core.publisher.Mono;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

interface OrderService {
    Mono<String> read(String id);
    Mono<Void> confirm(String id);
}

@Service
class DefaultOrderService implements OrderService {
    public Mono<String> read(String id) {
        return Mono.just("order-" + id);
    }

    public Mono<Void> confirm(String id) {
        return Mono.empty();
    }
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<String> read(@PathVariable String id) {
        return service.read(id);
    }

    @PostMapping("/{id}/confirm")
    Mono<ResponseEntity<Void>> confirm(@PathVariable String id) {
        return service.confirm(id)
                .thenReturn(ResponseEntity.noContent().<Void>build());
    }
}
```

The example simplifies business logic to highlight authorization. When using Mockito to mock `OrderService`, you must stub the returned publisher (such as `Mono.just(...)` or `Mono.empty()`). A Mockito mock returning `null` instead of a `Mono` will cause the request to fail in the Reactive pipeline, obscuring the security test's purpose.

## 5. WebTestClient Test Suite for Allow, Deny, and CSRF

The example uses Spring Framework 6.2+/Spring Boot 3.4+ for `@MockitoBean`. For earlier versions, replace with the matching mock bean mechanism. The test keeps the real `SecurityWebFilterChain` and replaces the service because **the authorization rules live at the HTTP layer**, not on the service.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class OrderWebFluxSecurityTest {
    @Autowired
    ApplicationContext context;

    @MockitoBean
    OrderService orderService;

    WebTestClient webTestClient;

    @BeforeEach
    void setUp() {
        webTestClient = WebTestClient
                .bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void anonymousGet_isUnauthorized() {
        webTestClient.get()
                .uri("/api/orders/42")
                .exchange()
                .expectStatus().isUnauthorized();

        verifyNoInteractions(orderService);
    }

    @Test
    void readerWithCorrectAuthority_isAllowed() {
        when(orderService.read("42"))
                .thenReturn(Mono.just("order-42"));

        webTestClient
                .mutateWith(mockUser("lan").authorities(
                        new SimpleGrantedAuthority("ORDER_READ")))
                .get()
                .uri("/api/orders/42")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .isEqualTo("order-42");

        verify(orderService).read("42");
    }

    @Test
    void loggedInButMissingAuthority_isForbidden() {
        webTestClient
                .mutateWith(mockUser("lan").authorities(
                        new SimpleGrantedAuthority("ORDER_WRITE")))
                .get()
                .uri("/api/orders/42")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(orderService);
    }

    @Test
    void writerWithCsrf_canConfirm() {
        when(orderService.confirm("42"))
                .thenReturn(Mono.empty());

        webTestClient
                .mutateWith(mockUser("editor").authorities(
                        new SimpleGrantedAuthority("ORDER_WRITE")))
                .mutateWith(csrf())
                .post()
                .uri("/api/orders/42/confirm")
                .exchange()
                .expectStatus().isNoContent();

        verify(orderService).confirm("42");
    }

    @Test
    void writerWithoutCsrf_isForbidden() {
        webTestClient
                .mutateWith(mockUser("editor").authorities(
                        new SimpleGrantedAuthority("ORDER_WRITE")))
                .post()
                .uri("/api/orders/42/confirm")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(orderService);
    }

    @Test
    void readerCannotConfirm_evenWithCsrf() {
        webTestClient
                .mutateWith(mockUser("reader").authorities(
                        new SimpleGrantedAuthority("ORDER_READ")))
                .mutateWith(csrf())
                .post()
                .uri("/api/orders/42/confirm")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(orderService);
    }
}
```

These expectations hold specifically for the lesson's `DemoReactiveSecurityConfig`. If a project disables CSRF for Bearer APIs or uses a custom authentication entry point, the status for missing CSRF or unauthenticated access may differ. Test authors must prove **the cause of rejection**, not merely assert an arbitrary HTTP status.

| Case | Authentication | CSRF | Expected HTTP | Service |
|---|---|---|---|---|
| Unauthenticated GET | None | Not needed | 401 | Not called |
| Authorized GET | `ORDER_READ` | Not needed | 200 | Calls `read("42")` |
| Unauthorized GET | `ORDER_WRITE` | Not needed | 403 | Not called |
| Authorized POST | `ORDER_WRITE` | Present | 204 | Calls `confirm("42")` |
| Authorized POST missing CSRF | `ORDER_WRITE` | Absent | 403 | Not called |
| Unauthorized POST with CSRF | `ORDER_READ` | Present | 403 | Not called |

The authorized POST **with** CSRF succeeding is a necessary control case: if all POSTs return 403 due to broken CSRF configuration, testing only the rejection branches could still pass without actually verifying authorization.

## 6. Static Imports on the Right Side and Organizing Tests

With `WebTestClient`, import helpers from **the same Reactive class**:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;
```

Meanwhile, `MockMvc` uses this class:

```java
// For Servlet / MockMvc only:
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
```

Do not keep both `csrf` static imports in the same test file without a clear reason: calling it without enough context easily causes confusion. If a project needs to test both Servlet and Reactive, split them into separate test classes with their corresponding builders, configurers, security chains, and imports.

**API distinction:** `MockMvcRequestBuilders`'s `.with(...)` takes a Servlet `RequestPostProcessor`; `WebTestClient`'s `.mutateWith(...)` takes a WebFlux-compatible `WebTestClientConfigurer`. The fact that both can "attach a user to a request" does not make the two types compatible.

## 7. Mock JWT: Use mockJwt, Do Not Bring Servlet's jwt() Over

If the application is a Reactive OAuth2 Resource Server, `mockJwt()` attaches a mock `JwtAuthenticationToken` to the in-process request:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

webTestClient
        .mutateWith(mockJwt()
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read")))
        .get()
        .uri("/api/orders/42")
        .exchange()
        .expectStatus().isOk();
```

This snippet assumes the **Resource Server**'s Reactive SecurityWebFilterChain requires authority `SCOPE_orders.read` for the endpoint. It does not use the `ORDER_READ` configuration from the previous section; if run as-is against section 4's config, the request will return 403. This is crucial when reusing snippets: tests must match the **actual authorization expression** of the security chain they run against.

Like Servlet's `jwt()`, `mockJwt()` **does not verify the JWT signature, issuer, audience, or JWKS connectivity**. If you call `.authorities(...)`, the test also directly supplies the converted authorities, so it does not prove that the production `ReactiveJwtAuthenticationConverter` works properly. To test a real Resource Server, send a genuinely signed Bearer JWT via `WebTestClient` bind-to-server or bind-to-context with a real decoder and a controlled test JWKS server.

### JWT claims are not synonymous with authorities

A JWT with claim `scope: "orders.read"` does not guarantee the application will produce `SCOPE_orders.read` if a custom converter alters how claims are mapped. When you want to test the converter, write a unit test for the real converter and an integration test running through the real `ReactiveJwtDecoder`/authentication converter. `mockJwt()` is only suitable for proving HTTP/method authorization **after** Authentication is already established.

## 8. Mock OAuth2 and OIDC Login in WebFlux

For a WebFlux application with browser login, use `mockOAuth2Login()` or `mockOidcLogin()` to simulate an **already logged-in** user, then test protected endpoints:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

webTestClient
        .mutateWith(mockOidcLogin()
                .authorities(new SimpleGrantedAuthority(
                        "REPORT_READ")))
        .get()
        .uri("/reports/quarter-4")
        .exchange()
        .expectStatus().isOk();
```

The example requires a WebFlux `/reports/quarter-4` endpoint configured to accept `REPORT_READ`. For an OAuth2 user without OIDC:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;

webTestClient
        .mutateWith(mockOAuth2Login()
                .authorities(new SimpleGrantedAuthority(
                        "REPORT_READ")))
        .get()
        .uri("/reports/quarter-4")
        .exchange()
        .expectStatus().isOk();
```

These two test configurers only mock the principal/Authentication to test **post-login** behavior. They do not traverse authorization redirects, callbacks, `state`/`nonce`, token exchanges, ID Token signature validation, or real WebSessions. When the goal is the login protocol itself, use a test IdP server, send real requests through Reactive OAuth2 Login filters, and preserve cookies/WebSession across steps.

## 9. Method Security and Reactor Context

WebFlux can protect methods with `@EnableReactiveMethodSecurity` and `@PreAuthorize`. When a method returns `Mono`/`Flux`, Spring Security uses the Authentication in the Reactive context to make authorization decisions. Do not instantiate a service manually with `new` or call `this.protectedMethod()` internally and expect the interceptor to always apply: method security requires calls to pass through a Spring-managed proxy.

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReactiveApprovalService {
    private final ApprovalGateway gateway;

    ReactiveApprovalService(ApprovalGateway gateway) {
        this.gateway = gateway;
    }

    @PreAuthorize("hasAuthority('APPROVE_ORDER')")
    public Mono<Void> approve(String orderId) {
        return Mono.defer(() -> gateway.approve(orderId));
    }
}

interface ApprovalGateway {
    Mono<Void> approve(String orderId);
}
```

A proper test case keeps `ReactiveApprovalService` as a **real bean**, mocks `ApprovalGateway`, and sends a request through a WebFlux controller to that bean:

```java
webTestClient
        .mutateWith(mockUser("reader").authorities(
                new SimpleGrantedAuthority("ORDER_READ")))
        .mutateWith(csrf())
        .post()
        .uri("/api/approve/42")
        .exchange()
        .expectStatus().isForbidden();

verifyNoInteractions(approvalGateway);
```

The example assumes the controller maps `POST /api/approve/{id}` calling `ReactiveApprovalService.approve(id)`, and `SecurityWebFilterChain` allows the request to reach the method-security interceptor; if URL authorization blocked the request earlier, a 403 result does not prove `@PreAuthorize` took effect. An authorized case must also execute the publisher successfully and confirm the gateway was called.

`Mono.defer` defers invoking the dependency until subscription time. This makes asserting "no side effects" easier to reason about. If a method performs side effects **eagerly** while building the Mono, re-evaluate when side effects occur and where the proxy boundary sits. Tests mocking a dependency only measure interactions with that mock and do not replace real state checks if the system has other data-writing paths.

## 10. Troubleshooting When Mixing Servlet and WebFlux

| Symptom | Common Cause | How to Verify / Fix |
|---|---|---|
| `WebTestClient` lacks `.with(user(...))` | Copying a MockMvc `RequestPostProcessor`. | Switch to `.mutateWith(mockUser(...))` and Reactive imports. |
| Java reports a type mismatch for `csrf()` or `jwt()` | Static import from `SecurityMockMvcRequestPostProcessors`. | Use `SecurityMockServerConfigurers.csrf()/mockJwt()`. |
| Used `mockUser()` but still getting 401 | Client has not bound/applied the security test configurer, or is calling a real HTTP server. | For in-process use `bindToApplicationContext(...).apply(springSecurity())`; for a real server send credentials. |
| Authenticated but getting 403 | Wrong authority, missing CSRF, or method security denial. | Test GET for auth issues, add CSRF for mutations, verify exact authority strings. |
| Test returns 200 when production must return 403 | `SecurityWebFilterChain` not loaded in slice test. | Import security config or use the right application context; test rejection branches too. |
| JWT test passes even though production converter is broken | `mockJwt().authorities(...)` grants permissions directly. | Test the converter separately plus a bearer/JWKS integration test. |
| `@PreAuthorize` test always lets requests through | Service is mocked or call bypasses proxy. | Keep the real service, mock dependencies, ensure controller calls the Spring bean. |
| `Mono` throws `NullPointerException` | Mockito mock of a Reactive method returns `null`. | Stub `Mono.just(...)`, `Mono.empty()`, or `Mono.error(...)` appropriately. |
| `@WithMockUser` in test does not apply to request as expected | Missing listener/context configuration or request runs in a different server context. | Prefer `mockUser()` on in-process `WebTestClient` and check test configuration. |

A quick check is to write **two contrasting cases for the same endpoint**: insufficient permissions must be denied, sufficient permissions must be allowed. Only then add CSRF, JWT/OAuth2, and side-effect checks. Do not infer from a single 403 that every security layer is functioning properly.

## 11. Project Adoption Checklist

- [ ] Confirmed whether the app runs Servlet MVC or WebFlux, and whether the security chain under test is `SecurityFilterChain` or `SecurityWebFilterChain`.
- [ ] WebFlux tests use `WebTestClient` with `SecurityMockServerConfigurers`; `SecurityMockMvcRequestPostProcessors` is not imported.
- [ ] In-process `WebTestClient` is bound to an `ApplicationContext` containing the real chain and `apply(springSecurity())`.
- [ ] When binding to a server over HTTP, real login/credentials/tokens are used instead of simulating the Reactor context.
- [ ] `mockUser()` supplies the exact authorities; tests include both allowed and denied branches.
- [ ] For mutating requests, `csrf()` comes from the Reactive package and is applied according to the active CSRF policy.
- [ ] `mockJwt()`/`mockOAuth2Login()`/`mockOidcLogin()` are used only to simulate Authentication at the appropriate layer; they are not treated as proof of real authentication protocols.
- [ ] When testing `@PreAuthorize`, the protected service is a real bean and side effects are verified on downstream dependencies.
- [ ] Reactive dependencies used in tests return valid publishers, and denied cases verify business logic did not execute.

**Remember:** `MockMvc` and `WebTestClient` share similar HTTP testing goals but have **different security integration mechanisms**. For WebFlux, use `SecurityMockServerConfigurers`, configure `springSecurity()` properly, and verify both allowed and denied permissions. Servlet post-processors cannot substitute for a WebFlux request's Reactive SecurityContext.
