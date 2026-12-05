# Comparing the HTTP Layer, Method Layer, and Individual Security Components

## Learning Objectives

A Spring Security application typically has multiple decision layers: filters handling HTTP requests, Java method protection mechanisms, and small components such as JWT-to-authority converters, password verifiers, or resource ownership rules. If you only test one layer, bugs in other layers can slip through.

After this lesson, you will be able to:

- Accurately distinguish **HTTP-layer testing**, **method-layer testing**, and **individual security component testing**.
- Choose `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, or unit tests depending on the mechanism you need to prove.
- Write **allowed** and **denied** cases at each layer, while recognizing when a test is inadvertently blocked by a different mechanism.
- Explain the limits of mock JWT/OAuth2/OIDC: having a mock identity is different from proving credential/token verification.
- Combine testing layers into a practical coverage strategy for Servlet and Reactive applications.

This is an overview lesson in the **SPRING_SECURITY_TESTING** module. The overarching goal is verifying authentication, authorization, and HTTP protection using `spring-security-test`, focusing on test evidence at the exact processing layer.

## 1. Why Does a Single Security Requirement Need Multiple Testing Layers?

Consider this business requirement:

> Only employees with the `orders:approve` authority may approve orders. Regular users cannot approve them, even when logged in.

An application might implement this requirement in multiple places:

1. **At the HTTP layer:** `SecurityFilterChain` protects `POST /api/orders/approve`.
2. **At the method layer:** `@PreAuthorize("hasAuthority('orders:approve')")` is placed on `ApprovalService.approve()`.
3. **At individual components:** `ApprovalPolicy` checks order status, owner, approver, or company permission data; other components map JWT scopes to `GrantedAuthority`.

A test that only calls `ApprovalPolicy.canApprove(...)` can prove the **business rule**, but it does not prove that requests pass through Spring Security. A `MockMvc` test can prove the API blocks unauthorized callers, yet if a request is blocked due to **a missing CSRF token**, you have not tested the approval rule at all.

The three layers must be understood as **different observation scopes**.

### 1.1. The Processing Picture

~~~mermaid
flowchart TD
    T["Test Case"] --> H["HTTP: MockMvc / WebTestClient"]
    H --> F["Servlet SecurityFilterChain / Reactive SecurityWebFilterChain"]
    F --> C["Controller / Handler"]
    C --> M["Method security: @PreAuthorize / interceptor"]
    M --> P["Individual components: converter, policy, validator"]
    P --> D["Data / business logic"]
    T --> MT["Test calling Spring bean"]
    MT --> M
    T --> UT["Plain Java unit test"]
    UT --> P
~~~

This diagram illustrates three **test paths**:

- HTTP tests travel from the request through the web security chain and can continue into method security, policies, and business logic.
- Method tests directly call a **Spring-managed bean**, letting you observe interceptors/proxies without going through URLs, CORS, CSRF, or HTTP filters.
- Component unit tests directly invoke an isolated class/function, allowing you to isolate rules and test many data combinations.

Do not assume components always run in one fixed order across every architecture. An application might not use method security, might define multiple filter chains, or might use different security components depending on the endpoint.

## 2. Comparison Table of the Three Layers

| Criterion | HTTP Layer | Method Layer | Individual Components |
| --- | --- | --- | --- |
| **What is observed** | Request/response through Spring MVC or WebFlux. | Method invocation with security interceptor or proxy. | Specific function, converter, validator, policy, or manager. |
| **Typical tools** | `MockMvc`, `WebTestClient`, `spring-security-test`. | Spring test context, `@WithMockUser`, `SecurityContext`, `StepVerifier` in Reactive. | JUnit, AssertJ, Mockito when dependencies need mocking. |
| **Common mocks** | Users, roles, JWT, OAuth2/OIDC principals; CSRF tokens. | Principals/authorities; service dependencies. | `Jwt` objects, `Authentication`, policy data, or fake repositories. |
| **Good at catching** | Wrong request matchers, filters, entry points, CSRF, HTTP status codes, response headers. | Wrong `@PreAuthorize`/`@PostAuthorize`, wrong service conditions, missing method security config. | Wrong claim → authority conversion, wrong ownership comparisons, wrong data rules. |
| **Does not prove alone** | That mock tokens passed signature verification; that methods called outside HTTP are safe. | That HTTP filters/CSRF/CORS ran; that real credentials were verified. | That Spring proxies/filters are wired; full HTTP behavior. |
| **Relative cost** | Medium to high depending on test context and infrastructure. | Medium if a Spring context is needed; can be lower than full HTTP tests. | Low and fast when classes have few dependencies. |
| **Typical assertions** | `200`/`201`, `401`, `403`, body, headers, data side effects. | Return value or `AccessDeniedException`/reactive error. | True/false values, authority sets, exceptions, or state. |

No layer is "superior" in absolute value. Each layer answers a different question, and choosing the wrong layer leads to unsupported security conclusions.

## 3. Setting Up a Consistent Security Contract

Let us use an illustrative Spring MVC application with three paths:

| Path | Policy |
| --- | --- |
| `GET /api/me` | Authenticated users only. |
| `GET /api/admin/audit` | Only users with `ROLE_ADMIN`. |
| `POST /api/orders/approve` | Request must be authenticated and carry a valid CSRF token; the service executes only when the caller has the `orders:approve` authority. |

The following examples assume **Spring Boot 3.x and Spring Security 6.x**, with Spring MVC, Spring Security, Spring Security Test, JUnit 5, and the corresponding Spring Boot test libraries. Other versions may differ in packages or configuration APIs.

Spring Security configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class DemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
        // CSRF is kept in default mode.
    }
}
~~~

Service protected at the method layer:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ApprovalService {

    @PreAuthorize("hasAuthority('orders:approve')")
    public String approve() {
        return "approved";
    }
}
~~~

Controller receiving requests and calling the service:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
class DemoController {

    private final ApprovalService approvalService;

    DemoController(ApprovalService approvalService) {
        this.approvalService = approvalService;
    }

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin/audit")
    String audit() {
        return "audit-ok";
    }

    @PostMapping("/api/orders/approve")
    String approve() {
        return approvalService.approve();
    }
}
~~~

To test with `MockMvc`, include the test dependencies:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

This is an illustrative contract to explain **which layer protects what**. In real projects, HTTP policies and method policies should align in business meaning; not every application needs the exact same condition duplicated at both layers.

## 4. HTTP Layer: Proving Requests Pass Through Web Protection

### 4.1. What HTTP Tests Actually Observe

In Servlet apps, `MockMvc` can send requests through the application's filters within the test context without opening a network port. When using `@SpringBootTest` with `@AutoConfigureMockMvc`, the application usually loads the real security configuration and registers its filters in `MockMvc`.

HTTP tests can catch:

- Wrong `requestMatchers` configuration, such as forgetting to protect `/api/admin/**`.
- Anonymous requests routed to the wrong entry point.
- Authenticated users lacking an authority still reaching a sensitive route.
- CSRF bypassed or misconfigured on state-changing HTTP methods.
- Security headers or response bodies not matching policy.
- Errors arising from the wiring between filters, controllers, and method security during a request.

**Key point to keep clear:** if you attach `user()`, `@WithMockUser`, or `jwt()` in a test, Spring Security Test pre-populates an authenticated state. That test can verify **HTTP authorization** but does not check passwords or JWT signatures.

### 4.2. MockMvc Example with Allowed and Denied Cases

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class HttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotOpenProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void regularUserCannotOpenAudit() throws Exception {
        mvc.perform(get("/api/admin/audit")
                .with(user("linh").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanOpenAudit() throws Exception {
        mvc.perform(get("/api/admin/audit")
                .with(user("mai").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("audit-ok"));
    }

    @Test
    void requestWithApprovalAuthorityAndCsrfSucceeds()
            throws Exception {
        mvc.perform(post("/api/orders/approve")
                .with(user("mai").authorities(
                    new SimpleGrantedAuthority("orders:approve")))
                .with(csrf()))
            .andExpect(status().isOk())
            .andExpect(content().string("approved"));
    }

    @Test
    void requestWithNoApprovalAuthorityIsForbidden()
            throws Exception {
        mvc.perform(post("/api/orders/approve")
                .with(user("linh").authorities(
                    new SimpleGrantedAuthority("orders:read")))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
~~~

Explaining the outcomes:

- `GET /api/me` from an unauthenticated caller returns `401` because the example configures HTTP Basic. With form login, the result could be a `302` redirect instead of `401`.
- `GET /api/admin/audit` from `ROLE_USER` returns `403` due to the `hasRole("ADMIN")` rule at the **HTTP layer**.
- Both `POST /api/orders/approve` tests include `csrf()` so they are not blocked for missing CSRF. In this example, the POST route only requires **authenticated** at the HTTP layer, while the `orders:approve` condition comes from **method security** on the service.
- A caller with the `orders:approve` authority gets `200` and the success body; a caller with `orders:read` but without `orders:approve` gets `403`.

The last pair of tests illustrates **a test starting at HTTP that catches a rule at the method layer**. When diagnosing failures, you need to know which layers a test traversed so you do not wrongly credit an HTTP matcher.

### 4.3. Do Not Let CSRF Mask Authorization Bugs

If you write:

~~~java
mvc.perform(post("/api/orders/approve")
        .with(user("linh").authorities(
            new SimpleGrantedAuthority("orders:read"))))
    .andExpect(status().isForbidden());
~~~

the test can still **pass even if you delete** `@PreAuthorize`. The reason is that the request lacks a CSRF token, so `CsrfFilter` blocks it before it ever reaches the service.

When testing authorization on a POST endpoint, keep a valid CSRF token in both the allowed and denied cases. When testing CSRF, keep the identity/authorities constant and test missing, invalid, and valid tokens in turn.

### 4.4. Verifying the Security Configuration MockMvc Actually Uses

If you build the client manually via `MockMvcBuilders.webAppContextSetup(context)`, apply `springSecurity()`:

~~~java
MockMvc mvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

When using `@WebMvcTest`, a sliced test context may not load all of the application's security configuration and services. In that situation, `403`/`200` may come from a configuration different from production. Make clear which chain is loaded; use `@SpringBootTest` if your goal is to test full integration between web security and application beans.

The HTTP layer can also test real credentials: for example, `httpBasic("linh", "wrong")` through the configured filter and `AuthenticationProvider`. However, that is different from `.with(user(...))`, which pre-populates an identity.

## 5. Method Layer: Proving Spring Enforces Policies on Beans

### 5.1. Core Difference

A service can be invoked from a controller, scheduled job, message consumer, or another service. If permissions are placed only on URLs, call paths outside HTTP may not be protected by that policy.

Method security enforces conditions at method invocation time, for example:

~~~java
@PreAuthorize("hasAuthority('orders:approve')")
public String approve() {
    return "approved";
}
~~~

In Spring Security 6.x, method security must be enabled, typically with `@EnableMethodSecurity` for Servlet apps or the corresponding imperative setup. Spring uses an interceptor/proxy to enforce the condition. Therefore, a meaningful test must call **the protected Spring bean**, not an object manually created via `new ApprovalService()`.

### 5.2. Testing the Service Bean Directly

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest
class MethodSecurityTest {

    @Autowired
    ApprovalService approvalService;

    @Test
    @WithMockUser(authorities = "orders:approve")
    void approverCanApprove() {
        assertThat(approvalService.approve()).isEqualTo("approved");
    }

    @Test
    @WithMockUser(authorities = "orders:read")
    void readerCannotApprove() {
        assertThatThrownBy(() -> approvalService.approve())
            .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

Here, the test **sends no HTTP request**. There is no `POST`, no CSRF token needed, and no `403` status code. The expected outcome at this layer is **the method returning its expected value or throwing an authorization exception**.

What method tests prove:

- The `@PreAuthorize` condition is genuinely enforced by Spring when calling the bean.
- The same service yields different outcomes when `SecurityContext` holds different authorities.
- If someone accidentally removes the annotation or alters the condition, the denial test will fail.

What these tests do not prove:

- Whether HTTP filters protect the right paths.
- Whether CORS/CSRF/HTTP security headers are correct.
- Whether the user was authenticated via real credentials or tokens.
- Whether manually instantiated objects, internal `this.approve()` calls, or other paths go through the proxy.

**Note on self-invocation within the same bean:** if a method in a service calls another protected method on itself via `this.method()`, the internal call can bypass the proxy and therefore bypass the interceptor. Verify the application's actual call paths; do not see an annotation and assume every call path is safe.

### 5.3. SecurityContext and @WithMockUser at the Method Layer

`@WithMockUser` is a concise way for Spring Security Test to prepare a mock `Authentication`. In Servlet applications, `SecurityContextHolder.getContext().getAuthentication()` typically retrieves the current principal.

If you need a principal with custom fields, use `@WithUserDetails` or `@WithSecurityContext` with a custom factory. What matters is that **the test subject and authorities** accurately reflect what method security reads.

For example, `hasRole("ADMIN")` normally requires `ROLE_ADMIN`, whereas `hasAuthority("orders:approve")` requires the exact string `orders:approve`. These two conditions are not equivalent.

### 5.4. Be Careful with Object-Level Permissions

For example, a method that only allows the order owner to view it:

~~~java
@PreAuthorize("@orderAccess.canView(authentication.name, #orderId)")
public OrderDetail getOrder(long orderId) {
    return repository.getDetail(orderId);
}
~~~

This is an illustrative snippet: the application must have the `orderAccess` bean, repository, and `OrderDetail` type.

Tests should prepare **at least two orders with different owners** and verify:

- `linh` can view an order owned by `linh`.
- `linh` is denied when viewing `mai`'s order, even though both share `ROLE_USER`.
- Non-existent IDs and special resource states are handled per contract.
- If it is a write operation, a denied caller produces no data changes.

These tests belong to the method layer when calling the protected Spring bean. Meanwhile, the correctness of `orderAccess.canView(...)` itself can be tested more thoroughly at the individual component layer.

## 6. Individual Components: Isolating Rules to Test Many Cases

"Individual security components" does not mean booting all of Spring Security and sending HTTP requests. You directly test a single unit with clear inputs and outputs, such as:

- `JwtGrantedAuthoritiesConverter` or a custom converter: mapping claims to a list of authorities.
- `PasswordEncoder`: checking encoding and password-matching consistency within the chosen algorithm's scope.
- An `OrderAccessPolicy`: deciding whether a user may read an order.
- Helper functions checking account status, ownership, or business conditions affecting permissions.
- A custom `AuthorizationManager` if the application builds authorization decisions in that object.

This layer is ideal for testing many input combinations, boundary conditions, and changing rules. Unit tests here are usually fast, readable, and pinpoint the cause of failures.

### 6.1. Example: Testing a JWT Scope Converter

In a resource server, JWT scopes are typically mapped to authorities prefixed with `SCOPE_`. You can test the converter directly without starting a web server:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication
    .JwtGrantedAuthoritiesConverter;

import static org.assertj.core.api.Assertions.assertThat;

class JwtAuthoritiesConverterTest {

    private final JwtGrantedAuthoritiesConverter converter =
        new JwtGrantedAuthoritiesConverter();

    @Test
    void scopesBecomePrefixedAuthorities() {
        Jwt jwt = Jwt.withTokenValue("fake-token")
            .header("alg", "RS256")
            .claim("scope", "reports.read orders.approve")
            .build();

        assertThat(converter.convert(jwt))
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder(
                "SCOPE_reports.read", "SCOPE_orders.approve");
    }

    @Test
    void absentScopeProducesNoScopeAuthority() {
        Jwt jwt = Jwt.withTokenValue("fake-token")
            .header("alg", "RS256")
            .claim("sub", "linh")
            .build();

        assertThat(converter.convert(jwt)).isEmpty();
    }
}
~~~

**Important point:** the `Jwt` object here is constructed directly in memory; its signature is not verified even though the header names an algorithm. The test proves **claim → authority conversion**, not that a real bearer token is valid.

If the application uses a custom claim name, or rules combining roles from multiple claims, you can write a custom converter and build a test matrix for empty strings, missing claims, wrong data types, duplicate authorities, and invalid permissions per contract.

### 6.2. Example: Testing a Plain Java Order Ownership Policy

~~~java
record Order(long id, String ownerUsername) {}

final class OrderAccessPolicy {

    boolean canView(String requester, Order order) {
        return requester != null
            && order != null
            && requester.equals(order.ownerUsername());
    }
}
~~~

Unit test:

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderAccessPolicyTest {

    private final OrderAccessPolicy policy = new OrderAccessPolicy();
    private final Order order = new Order(42L, "linh");

    @Test
    void ownerCanView() {
        assertThat(policy.canView("linh", order)).isTrue();
    }

    @Test
    void otherUserCannotView() {
        assertThat(policy.canView("mai", order)).isFalse();
    }

    @Test
    void missingPrincipalCannotView() {
        assertThat(policy.canView(null, order)).isFalse();
    }

    @Test
    void missingOrderCannotBeViewed() {
        assertThat(policy.canView("linh", null)).isFalse();
    }
}
~~~

These four tests are fast and target one rule. However, they **do not prove** that the controller or service actually calls `OrderAccessPolicy` where required. Thus, at least one method security or HTTP test is needed to prove the policy is **wired into the execution flow** and blocks unauthorized callers.

### 6.3. Unit Tests Do Not Replace Converter Integration Tests

For instance, suppose you verified that the converter outputs `SCOPE_reports.read`, but the application configures `hasAuthority("ROLE_reports.read")`. The converter works as designed on its own, yet **the integration path is still broken**.

An HTTP or method security test must verify that the mapped authority is actually used to make decisions. Additional test paths can verify JWTs with invalid signatures, wrong issuers, expired timestamps, or wrong audiences against a real `JwtDecoder` and validator.

## 7. Servlet vs. Reactive: Same Three Layers, Different Context Propagation

### 7.1. Comparing Security Contexts

| Aspect | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| HTTP protection | `SecurityFilterChain` with Servlet filters. | `SecurityWebFilterChain` with WebFilters. |
| HTTP testing | `MockMvc` and security request post-processors. | `WebTestClient` bound to application context and `SecurityMockServerConfigurers`. |
| Mock user | `user()`, `@WithMockUser`. | `mockUser()`, or compatible annotations with an appropriate test context. |
| Mock JWT | `jwt()`. | `mockJwt()`. |
| Mock OAuth2/OIDC | `oauth2Login()`, `oidcLogin()`. | `mockOAuth2Login()`, `mockOidcLogin()`. |
| In-app context | Usually accessed via `SecurityContextHolder`. | Accessed via Reactor context through `ReactiveSecurityContextHolder`. |
| Method security | `@EnableMethodSecurity`. | `@EnableReactiveMethodSecurity`. |

Do not rely on Servlet's `ThreadLocal` as a mechanism for passing authentication across asynchronous steps in WebFlux. In Reactive flows, context travels with the subscription, so tests must observe publisher execution rather than merely constructing a `Mono`/`Flux` object.

### 7.2. WebFlux HTTP Example: WebTestClient

In a **separate WebFlux application** with a `GET /api/admin/audit` endpoint and a `SecurityWebFilterChain` requiring `ROLE_ADMIN` for `/api/admin/**`:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.*;

@SpringBootTest
class ReactiveHttpSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void init() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void userCannotReadAdminAudit() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get().uri("/api/admin/audit")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminCanReadAdminAudit() {
        client.mutateWith(mockUser("mai").roles("ADMIN"))
            .get().uri("/api/admin/audit")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

This example tests the **Reactive HTTP layer** with mock principals. You can extend it to test `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`, and `csrf()` according to the configured policy.

**Scope reminder:** `mutateWith(mockUser(...))` and `mutateWith(mockJwt())` apply to a client bound to the mock server/application context in the test process. If `WebTestClient` sends HTTP requests to a server running on a real port, the mock principal in the test process does not appear on the server automatically; credentials or tokens must be sent in the request.

### 7.3. Reactive Method Security Must Execute the Publisher

With WebFlux, a service can return `Mono<String>`:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReactiveApprovalService {

    @PreAuthorize("hasAuthority('orders:approve')")
    public Mono<String> approve() {
        return Mono.just("approved");
    }
}
~~~

The application must enable `@EnableReactiveMethodSecurity` and inject the **Spring bean** into the test. You can pass authentication via the Reactor context:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication
    .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

import java.util.List;

@SpringBootTest
class ReactiveMethodSecurityTest {

    @Autowired
    ReactiveApprovalService service;

    @Test
    void reactiveApproverCanApprove() {
        Authentication auth = UsernamePasswordAuthenticationToken
            .authenticated("mai", "n/a", List.of(
                new SimpleGrantedAuthority("orders:approve")));

        StepVerifier.create(service.approve().contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(auth)))
            .expectNext("approved")
            .verifyComplete();
    }

    @Test
    void reactiveReaderIsDenied() {
        Authentication auth = UsernamePasswordAuthenticationToken
            .authenticated("linh", "n/a", List.of(
                new SimpleGrantedAuthority("orders:read")));

        StepVerifier.create(service.approve().contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(auth)))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

This is **Reactive method-layer testing**; `StepVerifier` subscribes so the security logic runs. If you only call `service.approve()` and discard the publisher, important security checks may never trigger.

The Reactive examples in this section belong to a separate WebFlux application and should not be mixed verbatim with the Servlet configuration in section 3. WebFlux and Servlet classes have different context/filter mechanics, even when testing the same "permit if authorized" policy.

## 8. Placing JWT, OAuth2, and OIDC at the Right Testing Layer

Three groups of evidence are often conflated when writing tests:

| Scenario | Appropriate Layer | How to Interpret the Result |
| --- | --- | --- |
| Converter maps `scope` to `SCOPE_*` | Individual component | Claim → authority mapping is correct. |
| `@PreAuthorize` with authority from mock user | Method | Bean blocks or permits properly by authority. |
| `MockMvc` with `jwt()` on a scope-protected URL | HTTP | URL and downstream policies enforce the mock JWT's authority. |
| `WebTestClient` with `mockJwt()` | Reactive HTTP | WebFilterChain and handler accept/reject mock principal properly. |
| `oauth2Login()` / `oidcLogin()` or equivalent mocks | HTTP / post-login logic | Application uses principal, claims, and post-login roles properly. |
| JWT with bad signature, invalid issuer, expired token | HTTP integration via real auth | Decoder/validator rejects token per policy. |
| OAuth2 authorization code callback, state/nonce, session | Integration or end-to-end | Real login flow and related checks execute. |

Distinguish two claims:

- **"Someone with this authority can view the resource."** Tests using mock JWT/OIDC can prove the authorization policy if web/method configuration is right.
- **"The server properly verifies identity proof."** You must test the actual mechanism that receives and validates credentials/tokens. Pre-building a `JwtAuthenticationToken` does not test signature verification.

For applications using multiple identity sources, also test the mapping between issuer, scope, group, or custom claims and internal authorities. A converter bug can cause both HTTP and method security to make wrong decisions even when authorization expressions look right.

## 9. Three Ways to Catch the Same Bug: Approval Rule Example

Suppose a teammate accidentally changes a requirement from `orders:approve` to `orders:read`.

### 9.1. At the Component Layer

If a policy or converter grants approval rights, a unit test can detect that someone with only read permission is marked as able to approve. The test usually points to **the exact function returning the wrong value**.

### 9.2. At the Method Layer

A test with `@WithMockUser(authorities = "orders:read")` calling `ApprovalService.approve()` must throw `AccessDeniedException`. If the annotation is deleted or mis-edited, this test fails even if the HTTP route did not change.

### 9.3. At the HTTP Layer

A test sends `POST /api/orders/approve` as a user with read permission, **with a valid CSRF token**, and expects `403`. It detects the broken API contract and verifies the combined behavior along the request path. If the test lacked a CSRF token, `403` could come from the CSRF filter and fail to catch the method security change.

Cause isolation table:

| Failing Test | Primary Suspect | How to Narrow Down |
| --- | --- | --- |
| Policy/converter unit test fails | Wrong data rule or mapping. | Check inputs, expected outputs, and claim/authority boundaries. |
| Unit passes, method test fails | Wrong annotation, proxy, method security config, or SecurityContext. | Call Spring bean, verify `@EnableMethodSecurity` and actual authorities. |
| Method passes, HTTP test fails | Request matcher, filter, entry point, CSRF, controller wiring. | Hold other conditions constant and check which chain is actually loaded. |
| Mock HTTP passes, real token fails | Decoder/validator, issuer/audience, resource server config. | Send bearer token through real authentication in an integration test. |
| Internal tests pass, browser fails | CORS, cookies, HSTS, reverse proxy, redirects, deployment env. | Inspect real requests and response headers/sessions. |

This is also why a **test suite with several complementary layers** usually provides stronger evidence than a huge suite sending only one kind of mock request.

## 10. Building a Test Matrix by "Responsible Layer"

Example of a minimal test plan for the order-approval application:

| Policy / Risk | Individual Component | Method | HTTP |
| --- | --- | --- | --- |
| Distinguish `orders:read` vs. `orders:approve` | Converter/policy outputs exact authorities. | Reader denied; approver allowed. | `POST` pair with valid CSRF, varying authority. |
| Only admin views audit | Can unit-test role mapping. | Test method if audit service has annotation. | `ROLE_USER` gets `403`; `ROLE_ADMIN` gets `200`. |
| Anonymous cannot view profile | Not necessarily unit-tested. | Optional depending on method protection. | Anonymous receives `401` or redirect per entry point. |
| CSRF blocks invalid POST | Test token generation/parsing if customized. | Not the service's responsibility. | Missing/wrong token denied, valid token processed. |
| Cannot view others' orders | Ownership policy with edge cases. | Service bean rejects non-owner. | Endpoint leaks no data or unauthorized writes. |
| JWT scope → authority | Unit-test `JwtGrantedAuthoritiesConverter` or custom converter. | Test permissions on service. | Mock JWT with/without scope, plus real-token test when needed. |
| Response security headers | Test config if custom policy exists. | Not the service's responsibility. | Assert headers per real configuration. |

This matrix avoids repeating every data combination across the entire application context. For instance, testing 50 variations of an ownership policy in unit tests is efficient, while using representative cases at the method and HTTP layers confirms the policy is genuinely enforced in the processing pipeline.

## 11. Warning Signs That a Test Is Checking the Wrong Layer

### 11.1. "I tested method security by calling new Service()"

If you instantiate the service manually, `@PreAuthorize` may not work because Spring's interceptor/proxy is bypassed. Obtain the bean from the Spring context and enable method security.

### 11.2. "I tested POST permissions without sending CSRF"

A `403` result may come from CSRF. Supply `csrf()` when testing roles/authorities; omit the token only in tests **specifically testing CSRF**.

### 11.3. "I used jwt(), so I proved JWT handling is secure"

`jwt()` and `mockJwt()` build mock authentication. To test signatures, expiration, and issuer, pass through the decoder/validator or an appropriate integration test.

### 11.4. "Policy unit tests pass, so the endpoint is protected"

A correct policy function does not protect the API if the controller forgets to call it, a method annotation is missing, or the filter chain is wrong. Integration tests at the method or HTTP layer are needed.

### 11.5. "I tested WebTestClient on RANDOM_PORT with mockUser()"

Mock security applies to test clients bound to an in-process mock server. Calling a server over the network requires real credentials/tokens; mock principals do not travel over HTTP automatically.

### 11.6. "I only tested that admin gets 200"

An API could be publicly open and the admin test would still pass. Add denial tests for unauthorized callers; those tests must fail if protection rules are removed.

### 11.7. "Every permission failure must return 403"

Status codes depend on authentication state and entry point/handler configuration. Anonymous requests in an HTTP Basic app may return `401`; form login apps may return `302`; resource-hiding policies may return `404`. Tests must express **the specific contract**.

## 12. Hands-On Exercise

Work through these steps on the illustrative Servlet application, then pick one part to port to WebFlux:

1. **HTTP layer:** using `MockMvc`, write cases where anonymous is rejected on `GET /api/me`, `ROLE_USER` is rejected on `/api/admin/audit`, and `ROLE_ADMIN` is allowed.
2. **Method layer:** call the `ApprovalService` bean with `@WithMockUser(authorities = "orders:approve")` and then with `orders:read`. Assert the return value and `AccessDeniedException`.
3. **Cause isolation:** write `POST /api/orders/approve` without a CSRF token. Temporarily remove `@PreAuthorize` in your practice environment and check whether the no-CSRF test still returns `403`. Then add valid CSRF to prove the authorization test catches the bug.
4. **Component layer:** write JWT converter unit tests covering a valid scope, missing scope, and expected authority names. Explain why this test does not verify signatures.
5. **Ownership policy:** add an `OrderAccessPolicy` covering owner, non-owner, and null principal; integrate the policy into a protected service and verify with tests.
6. **Reactive:** build an equivalent small WebFlux application, use `WebTestClient` bound to the application context to verify a `mockUser()` allowed/denied pair; if using reactive method security, verify the publisher with `StepVerifier`.
7. **Real verification:** add a test sending invalid credentials or an invalid bearer token over real HTTP in the test context. Compare the evidence collected against mock principal tests.

**Completion criteria:** for each test, you can answer four questions: *which component executed, which input was varied, which condition produced the outcome, and what remains unverified?*

## 13. Key Takeaways

Effective security testing relies on coordination across three layers:

- **HTTP** verifies requests traverse filters/WebFilters, URL rules, CSRF, and web protections.
- **Method** verifies proxies/interceptors protect service calls given an appropriate `SecurityContext`.
- **Individual components** verify converters, policies, and data/permission transformations work across diverse cases.

In Servlet apps, `MockMvc` is central for HTTP; in WebFlux, `WebTestClient` is paired with Reactive security config. `@WithMockUser`, `jwt()`, `mockJwt()`, and OAuth2/OIDC utilities construct mock identities to test allow or deny decisions. When the goal is to test credential/token verification itself, requests must flow through the real authentication mechanism.

A valuable test suite does not merely show "the request was denied," it identifies **which layer denied it, under which rule, and how strong that evidence is**.
