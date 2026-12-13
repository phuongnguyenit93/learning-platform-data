# Spring Security test support

## 1. Purpose in business logic security

Spring Security test support provides tools to establish an authentication context, send requests through the security filter chain, and assert results in Spring tests. In the **Spring Security Integration** chapter, the goal of using these tools is to prove that users can perform only actions consistent with their permissions, target objects, and business state.

An order approval API may require `order:approve`, yet that authority alone is insufficient to decide every case. The approver must also belong to the same tenant, must not be the order creator, and may approve only orders awaiting approval. Two concurrent requests must also never trigger two payout operations. These are business invariants: conditions that must always hold regardless of whether a request arrives from the UI, a direct API call, or another service call path.

After this lesson, you will be able to:

- Choose appropriately among domain-rule tests, method security tests, HTTP security tests, and transaction tests.
- Use `@WithMockUser`, request post-processors, `@WithUserDetails`, and custom principals for their intended purposes.
- Isolate denials caused by CSRF, missing authentication, missing authority, and violated business rules.
- Verify both responses and persisted data state plus side effects.
- Design test scenarios for ID tampering, step skipping, price modification, replay, and concurrent contention.

The examples target a Servlet application using Spring MVC, JUnit Jupiter, and Java 17 or later. They use standard Spring Security 6/7 APIs such as `SecurityFilterChain` and `@EnableMethodSecurity`, without `WebSecurityConfigurerAdapter`. For WebFlux applications, use the corresponding `WebTestClient` and reactive security context utilities rather than applying `MockMvc` verbatim.

## 2. Defining what must be proven before choosing annotations

Consider the action:

```http
POST /orders/101/approve
```

Example rules:

1. The caller is authenticated and holds the `order:approve` authority.
2. The order and the caller belong to the same tenant.
3. The creator cannot self-approve their own order, even if they hold the approval authority.
4. Only transitions from `SUBMITTED` to `APPROVED` are permitted.
5. Rejected requests do not mutate the order or emit an approval event.
6. A production system must ensure a valid state transition does not produce duplicate side effects under retries or concurrency.

A scenario matrix helps surface combinations that purely role-based tests easily miss:

| Caller and condition | Target object / state | Outcome in example contract | Additional checks required |
|---|---|---|---|
| Unauthenticated, valid CSRF | Pending-approval order | `401` | Data and events unchanged |
| Authenticated, missing `order:approve` | Same-tenant order | `403` | Service makes no changes |
| Authorized, different tenant | Pending-approval order | `403` | Order data not disclosed |
| Authorized, is the creator | Pending-approval order | `403` | Separation-of-duties rule holds |
| Authorized, valid relationship | `DRAFT` order | `409` | Submission step cannot be skipped |
| Authorized, valid relationship | `SUBMITTED` order | `204` | Order becomes `APPROVED`, one event |
| Already approved, resent | `APPROVED` order | `409` in minimal example | No second event created |
| Authenticated, missing/invalid CSRF | State-changing request | `403` | Blocked before business logic |
| Two concurrent approvers | Same `SUBMITTED` order | Per concurrency contract | At most one transition succeeds |

The HTTP status codes above are choices for the example. An application may return `404` for resources the caller is not permitted to see, or return the previous result for a retry carrying a valid idempotency key. Test against the application's specific contract; do not assume every system uses identical response codes.

## 3. Complementary testing layers

| Layer | How it is executed | Evidence gained | Remaining aspects to verify elsewhere |
|---|---|---|---|
| Domain rules | JUnit calling domain objects or policies | State transitions, monetary limits, separation of duties | Spring filters and proxies |
| Method security | Calling a Spring-retrieved bean with a test security context | `@PreAuthorize` actually blocks the call | Routing, CSRF, and HTTP mapping |
| HTTP security | `MockMvc` with filter chain and real service | Requests traverse mock auth, authorization checks, and controller | Real token signatures, real DB transactions |
| Data integration | Real service, real database, and real transactions | Rollback, constraints, locks, durable idempotency | External systems and full auth flow |
| Authentication flow integration | Request with real credentials/tokens in a test environment | Decoders, converters, issuer config, and authorities | All domain rules unless covered by matching scenarios |

If you mock the service in a controller test, the result only proves the controller and filters are wired. When proving a rule like “no self-approval”, the service or policy containing that rule must run for real. Mocking a repository to isolate method security is reasonable; mocking the authorization decision itself and concluding object-level authorization works provides insufficient proof.

## 4. Dependencies and integrating MockMvc with security

In a Maven project using Spring Boot dependency management, test dependencies typically include:

```xml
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
```

The application also needs the corresponding web and security dependencies. Let the project's BOM manage versions; when not using Boot, align a compatible set of Spring versions manually. Do not pick a `spring-security-test` version mismatched from the running Spring Security version.

When building `MockMvc` manually from a web application context, apply `springSecurity()` to wire in the security filters and test security context support. [Spring Security MockMvc setup documentation](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html).

```java
mvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
```

In real application tests, the context must load the **application's security configuration**. With Spring Boot, you can load the application with `@SpringBootTest` and build `MockMvc` from the context as above, or use the MockMvc auto-configuration appropriate for your Boot version. When using a test slice like `@WebMvcTest`, verify which configurations, policies, and business beans are actually loaded.

Method security must be enabled explicitly via `@EnableMethodSecurity`. Having the Spring Security dependency or loading Spring Boot does not guarantee annotations on services are active. [Method Security documentation](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

## 5. Running example: approval authority, tenant, and state

The following example is structurally self-contained: beans and helper classes are nested inside the test class for readability. Place the code in `ApprovalSecurityTest.java` under the project's test package. The dependencies above plus the application's web/security dependencies are required to compile.

**Model limitation:** the data store below is in-memory and intended for sequential scenarios. It does not model transactions, data locking, or durable idempotency. Consequently, these tests must not be used as proof against race conditions. Later sections show how to verify those properties against a real database.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringJUnitWebConfig(ApprovalSecurityTest.TestApplication.class)
class ApprovalSecurityTest {

    @Autowired WebApplicationContext context;
    @Autowired OrderStore store;
    @Autowired ApprovalService service;
    MockMvc mvc;

    @BeforeEach
    void prepare() {
        store.reset();
        mvc = MockMvcBuilders.webAppContextSetup(context)
                .apply(springSecurity())
                .build();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:read")
    void methodCallWithoutApproveAuthorityDoesNotWrite() {
        var before = store.snapshot();

        assertThatThrownBy(() -> service.approve(101L))
                .isInstanceOf(AccessDeniedException.class);

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-b", authorities = "order:approve")
    void approverFromAnotherTenantDoesNotWrite() {
        var before = store.snapshot();

        assertThatThrownBy(() -> service.approve(101L))
                .isInstanceOf(AccessDeniedException.class);

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "creator-a", authorities = "order:approve")
    void creatorCannotApproveOwnOrder() {
        var before = store.snapshot();

        assertThatThrownBy(() -> service.approve(101L))
                .isInstanceOf(AccessDeniedException.class);

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:approve")
    void draftCannotSkipSubmission() {
        var before = store.snapshot();

        assertThatThrownBy(() -> service.approve(103L))
                .isInstanceOf(OrderStateConflict.class);

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:approve")
    void repeatedApprovalDoesNotCreateSecondEvent() {
        service.approve(101L);
        var afterFirstApproval = store.snapshot();

        assertThatThrownBy(() -> service.approve(101L))
                .isInstanceOf(OrderStateConflict.class);

        assertThat(store.snapshot()).isEqualTo(afterFirstApproval);
        assertThat(store.require(101L).state()).isEqualTo(State.APPROVED);
        assertThat(store.events()).containsExactly(101L);
    }

    @Test
    void anonymousRequestWithValidCsrfGets401() throws Exception {
        var before = store.snapshot();

        mvc.perform(post("/orders/101/approve").with(csrf()))
                .andExpect(status().isUnauthorized());

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:read")
    void validCsrfDoesNotGrantApproveAuthority() throws Exception {
        var before = store.snapshot();

        mvc.perform(post("/orders/101/approve").with(csrf()))
                .andExpect(status().isForbidden());

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:approve")
    void missingCsrfRejectsEvenAnApprover() throws Exception {
        var before = store.snapshot();

        mvc.perform(post("/orders/101/approve"))
                .andExpect(status().isForbidden());

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:approve")
    void invalidCsrfDoesNotWrite() throws Exception {
        var before = store.snapshot();

        mvc.perform(post("/orders/101/approve")
                    .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    void changingRequestIdentityCannotCrossTenant() throws Exception {
        var before = store.snapshot();

        mvc.perform(post("/orders/101/approve")
                    .with(user("approver-b")
                        .authorities(() -> "order:approve"))
                    .with(csrf()))
                .andExpect(status().isForbidden());

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:approve")
    void draftRequestGetsConflict() throws Exception {
        var before = store.snapshot();

        mvc.perform(post("/orders/103/approve").with(csrf()))
                .andExpect(status().isConflict());

        assertThat(store.snapshot()).isEqualTo(before);
        assertThat(store.events()).isEmpty();
    }

    @Test
    @WithMockUser(username = "approver-a", authorities = "order:approve")
    void eligibleApproverGets204AndExactlyOneEvent() throws Exception {
        var otherOrderBefore = store.require(103L);

        mvc.perform(post("/orders/101/approve").with(csrf()))
                .andExpect(status().isNoContent());

        assertThat(store.require(101L).state()).isEqualTo(State.APPROVED);
        assertThat(store.require(103L)).isEqualTo(otherOrderBefore);
        assertThat(store.events()).containsExactly(101L);
    }

    @Configuration
    @EnableWebMvc
    @EnableWebSecurity
    @EnableMethodSecurity
    static class TestApplication {

        @Bean
        SecurityFilterChain security(HttpSecurity http) throws Exception {
            // Keep default CSRF configuration: enabled.
            // The order:approve authority is checked at the service layer.
            return http
                    .authorizeHttpRequests(requests -> requests
                        .requestMatchers(HttpMethod.POST, "/orders/*/approve")
                            .authenticated()
                        .anyRequest().denyAll())
                    .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(
                            new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)))
                    .build();
        }

        @Bean OrderStore orderStore() { return new OrderStore(); }

        @Bean
        ApprovalService approvalService(OrderStore store) {
            return new ApprovalService(store);
        }

        @Bean
        ApprovalController approvalController(ApprovalService service) {
            return new ApprovalController(service);
        }
    }

    public static class ApprovalService {
        private final OrderStore store;

        public ApprovalService(OrderStore store) {
            this.store = store;
        }

        @PreAuthorize("hasAuthority('order:approve')")
        public void approve(long orderId) {
            var authentication = SecurityContextHolder.getContext()
                    .getAuthentication();
            String subject = authentication.getName();
            String tenant = store.tenantOf(subject);
            Order order = store.require(orderId);

            if (tenant == null || !Objects.equals(tenant, order.tenantId())) {
                throw new AccessDeniedException("Not permitted to operate on order");
            }
            if (Objects.equals(subject, order.createdBy())) {
                throw new AccessDeniedException("Self-approval is not permitted");
            }
            if (order.state() != State.SUBMITTED) {
                throw new OrderStateConflict();
            }

            store.save(new Order(order.id(), order.tenantId(),
                    order.createdBy(), State.APPROVED));
            store.recordApproval(order.id());
        }
    }

    @RestController
    public static class ApprovalController {
        private final ApprovalService service;

        public ApprovalController(ApprovalService service) {
            this.service = service;
        }

        @PostMapping("/orders/{id}/approve")
        @ResponseStatus(HttpStatus.NO_CONTENT)
        public void approve(@PathVariable("id") long id) {
            service.approve(id);
        }
    }

    enum State { DRAFT, SUBMITTED, APPROVED }

    record Order(long id, String tenantId, String createdBy, State state) {}

    @ResponseStatus(HttpStatus.CONFLICT)
    public static class OrderStateConflict extends RuntimeException {}

    public static class OrderStore {
        private final Map<Long, Order> orders = new HashMap<>();
        private final List<Long> approvalEvents = new ArrayList<>();
        private final Map<String, String> tenantBySubject = Map.of(
                "creator-a", "tenant-a",
                "approver-a", "tenant-a",
                "approver-b", "tenant-b");

        void reset() {
            orders.clear();
            approvalEvents.clear();
            save(new Order(101L, "tenant-a", "creator-a", State.SUBMITTED));
            save(new Order(103L, "tenant-a", "creator-a", State.DRAFT));
        }

        String tenantOf(String subject) { return tenantBySubject.get(subject); }

        Order require(long id) {
            Order order = orders.get(id);
            if (order == null) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
            }
            return order;
        }

        void save(Order order) { orders.put(order.id(), order); }
        void recordApproval(long id) { approvalEvents.add(id); }
        Map<Long, Order> snapshot() { return Map.copyOf(orders); }
        List<Long> events() { return List.copyOf(approvalEvents); }
    }
}
```

Notable design points:

- `service` is injected by Spring, so calls go through the method security proxy. Replacing it with `new ApprovalService(store)` prevents annotations from executing.
- Tenant is looked up by subject in the example's server-side data. Requests cannot supply a trusted tenant via a JSON field or arbitrary header.
- The endpoint only requires authentication at the HTTP layer; this makes the missing-authority test genuinely exercise service-level protection.
- Snapshots use immutable records and copied collections. Storing a reference to a mutable entity as the “before” value could allow it to mutate alongside the “after” value and mask bugs.
- `TestApplication` is the configuration for this illustrative app. When moving to a real project, load the real filter chain and services rather than copying a permissive chain just to make tests pass.
- The example assumes sequential execution. If parallel test execution is enabled, isolate the data store per test or use an appropriate fixture mechanism; tests resetting a shared singleton will interfere with one another.

In production, tenant checks typically reside in scoped queries or in policies combined with data access. State rules and change writes must sit within the appropriate transaction boundary. Those choices are not modeled by the `HashMap` in this example.

## 6. Choosing the right mock identity for the test question

### 6.1. `@WithMockUser`: testing post-authentication decisions

`@WithMockUser` establishes an authenticated context for the test; that user does not need to exist in a database. The default principal is Spring Security's `User` type. Thus it fits code relying on username/authorities, but does not substitute for a custom principal carrying `accountId` and `tenantId`. [Testing Method Security documentation](https://docs.spring.io/spring-security/reference/servlet/test/method.html).

Distinguishing roles and authorities:

```java
@WithMockUser(roles = "APPROVER")
// Creates authority ROLE_APPROVER.

@WithMockUser(authorities = "order:approve")
// Creates exact authority order:approve.
```

`roles` automatically prepends `ROLE_`; `authorities` adds no prefix. Choose the form matching `hasRole('APPROVER')` or `hasAuthority('order:approve')` in configuration. Do not configure both custom `roles` and `authorities` on the same annotation. [`WithMockUser` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithMockUser.html).

This annotation does not prove password validity, active account status, valid token signatures, or that permissions are correctly loaded from the database. Those properties require tests exercising the real authentication mechanism.

### 6.2. `user(...)`: varying the caller per request

Request post-processors are useful when a single test involves multiple callers:

```java
mvc.perform(post("/orders/101/approve")
        .with(user("approver-a").authorities(() -> "order:approve"))
        .with(csrf()));
```

`user(...)` can accept a custom `UserDetails`; `authentication(...)` lets you supply an `Authentication` matching the application model. These utilities must be used with a Spring Security-integrated MockMvc. [Running a request as a user documentation](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html).

Prefer explicit identities on each sensitive scenario. A class-wide default user with administrative privileges can cause insufficient-privilege cases to accidentally run with excessive permissions.

### 6.3. `@WithUserDetails`: using an application-loaded principal

If the application has a `UserDetailsService` returning a custom principal, you can use:

```java
@WithUserDetails(
        value = "approver-a",
        userDetailsServiceBeanName = "businessUserDetailsService",
        setupBefore = TestExecutionEvent.TEST_EXECUTION)
```

The user must exist when the security context is built. `TEST_EXECUTION` defers context setup until after `@BeforeEach`, which is useful when user fixtures are created there. Import `WithUserDetails` and `TestExecutionEvent` from `org.springframework.security.test.context.support`. This loads user data yet still skips password verification. [`WithUserDetails` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithUserDetails.html).

## 7. Custom business principals with `@WithSecurityContext`

When controllers or policies accept a tenant-bearing principal directly, construct the exact principal type. The following example provides custom support for an application using `BusinessPrincipal`; it does not alter `ApprovalSecurityTest` above.

```java
import java.security.Principal;

public record BusinessPrincipal(String subject, String tenantId)
        implements Principal {
    @Override
    public String getName() {
        return subject;
    }
}
```

Test annotation:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

import static java.lang.annotation.ElementType.METHOD;
import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Retention(RUNTIME)
@Target({TYPE, METHOD})
@WithSecurityContext(factory = BusinessUserContextFactory.class)
public @interface WithBusinessUser {
    String subject();
    String tenantId();
    String[] authorities() default {};
}
```

Factory:

```java
import java.util.Arrays;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public class BusinessUserContextFactory
        implements WithSecurityContextFactory<WithBusinessUser> {

    @Override
    public SecurityContext createSecurityContext(WithBusinessUser user) {
        var principal = new BusinessPrincipal(user.subject(), user.tenantId());
        var authorities = Arrays.stream(user.authorities())
                .map(SimpleGrantedAuthority::new)
                .toList();
        var authentication = UsernamePasswordAuthenticationToken.authenticated(
                principal, "unused-in-test", authorities);

        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

Then place `@WithBusinessUser(subject = "approver-a", tenantId = "tenant-a", authorities = "order:approve")` on tests supported by Spring TestContext. Each public type in the snippets above belongs in its corresponding Java file in test sources. `@WithSecurityContext` links the custom annotation to the factory that creates the context. [`WithSecurityContext` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/context/support/WithSecurityContext.html).

The factory must allow specifying cross-tenant identities and identities lacking authorities. If the factory always assigns one tenant or automatically injects approval authorities, it loses the ability to express attack scenarios.

An identity created by the factory is an input assumption of the test. Separately test where the application converts tokens or account data into `BusinessPrincipal`, including missing tenant, unmapped subject, and disabled account cases.

## 8. CSRF: ensuring requests are blocked for the right reason

For endpoints under CSRF protection, state-changing requests require a valid token. `csrf()` attaches a test token; `csrf().asHeader()` or `csrf().useInvalidToken()` can be used for corresponding scenarios. [CSRF testing documentation](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html).

A `403` result alone does not tell you whether object-level authorization rules were checked. For example, a test sending a cross-tenant request while forgetting CSRF may pass right at `CsrfFilter`; a service missing its tenant check was never even invoked.

Isolate input conditions so only one primary cause remains:

| Condition under test | Auth / permissions | CSRF | Object / state |
|---|---|---|---|
| Unauthenticated | Anonymous | Valid if chain requires it | Valid object |
| Missing authority | Authenticated, missing exact permission under test | Valid | Same tenant, valid state |
| Wrong tenant | Authenticated, has authority | Valid | Different tenant, valid state |
| Invalid state | Authenticated, has authority and valid relationship | Valid | Disallowed state |
| Missing CSRF | Authenticated, has authority | Absent | Valid object |

Keep a passing scenario with inputs closely matching the rejected ones. It proves the endpoint and fixture can reach the business logic; misconfigurations blocking every request are then less likely to be mistaken for sound security.

Do not disable CSRF solely in test configuration to bypass `403` errors. If production intentionally omits CSRF for an API group, tests must load that same policy with a corresponding architectural rationale. A “stateless” label alone is insufficient to conclude this: examine whether credentials are automatically sent by the browser, such as cookies.

The `csrf()` utility does not prove the frontend fetches and sends tokens properly. For browser/session flows, include an integration test that obtains the token via the actual mechanism and sends the subsequent request with the required session or cookies.

## 9. JWT: distinguishing mocked authorities from real token verification

In resource server tests using a `Jwt` principal, use `jwt()` to build the matching identity. The snippet below belongs to a context that has configured the application's resource server and matching order fixtures, rather than being a JWT setup step for `TestApplication` in Section 5.

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

// Inside a test with Spring Security-integrated MockMvc:
mvc.perform(post("/orders/101/approve")
        .with(jwt()
            .jwt(builder -> builder
                .subject("approver-a")
                .claim("tenant_id", "tenant-a"))
            .authorities(new SimpleGrantedAuthority("order:approve")))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

`jwt()` creates an authentication backed by a mock JWT. Directly assigning authorities suits testing post-authentication business decisions, but does not verify signatures or the real converter mapping claims to authorities. Mocking an expired token this way also does not prove the decoder rejects expired tokens. [OAuth 2.0 and JWT testing documentation](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html#testing-jwt-authentication).

In resource servers, scopes are commonly mapped to `SCOPE_`-prefixed authorities; `order:approve` and `SCOPE_order:approve` are distinct strings. If the application uses a custom converter, test the converter and the configuration wiring it into authentication. [Resource Server JWT documentation](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).

Organize three groups of evidence:

| Group | How identity is supplied | Question answered |
|---|---|---|
| Post-auth permissions | `jwt()` or matching authentication | What are this subject, tenant, and authorities allowed to do? |
| Filter and converter integration | Bearer header, test-controlled decoder, real converter | Does the request traverse the auth path and build the right principal/authorities? |
| Token verification | Bearer header with token signed by test key, real decoder and validator | Are signature, timestamps, issuer, and configured audience checked? |

When testing the real bearer path, do not simultaneously attach `@WithMockUser`, `user(...)`, or `jwt()` to that request. A pre-populated identity can obscure what is actually being tested. Required scenarios include valid token, invalid signature, expired token, wrong issuer, mismatched audience when audience validation is required, and missing mandatory business claims.

A tenant derived from a JWT is only as trustworthy as the designed authentication and authorization policy. If a user can select a tenant via a header, still prove they are a valid member of the selected tenant; do not merely compare two strings both controlled by the client.

## 10. Verifying state and side effects after requests

A business logic security test should have three parts: clear preconditions, a concrete attack action, and observation of aftermath.

For a rejected approval, observe:

- Order state, version, amount, creator, and approver.
- Counts of approval records, limit reservations, or related ledger entries.
- Outbox events, payment commands, and notifications that could trigger external tasks.
- Whether response contents leak another user's data.

Audit logs may record rejected access attempts. Hence, “no business side effects” does not mean forbidding all audit records. Distinguish `APPROVAL_DENIED` for monitoring from `ORDER_APPROVED` which can trigger payouts.

In Section 5's example, `snapshot()` compares all orders and `events()` observes the model's events. When replaced with JPA, re-read data from a source reflecting real persisted state instead of only inspecting entities still residing in the persistence context.

`authenticated()` and `unauthenticated()` help verify the authentication status of MockMvc results. They do not prove the user was authorized to operate on a specific object. [SecurityMockMvcResultMatchers documentation](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html).

Additional check on the valid approval test in Section 5:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;

mvc.perform(post("/orders/101/approve").with(csrf()))
        .andExpect(status().isNoContent())
        .andExpect(authenticated().withUsername("approver-a"));
```

This snippet assumes the user-setup annotation from the original test. Orders and events must still be checked as before. For business errors, assert stable application-defined error codes, such as `ORDER_NOT_SUBMITTED`, rather than only a message string that may change by locale.

## 11. Testing transactions and preventing partial updates

In a real approval system, a transaction may consist of:

```text
Read order with contention control
  -> check tenant and caller relationship
  -> check state and business limits
  -> write APPROVED state
  -> write approval record
  -> write event to outbox
  -> commit
```

Test failures occurring after one write but before the entire transaction completes. For instance, deliberately fail the outbox write and verify that neither the order update nor the approval record commits. This is a scenario where an error response can mask partially persisted changes.

An integration test needs concrete boundaries:

1. Create fixtures and commit them in a setup transaction.
2. Call the real service bean through its proxy or send a request through the real context.
3. Trigger a controlled failure inside the business transaction without replacing the service with a mock.
4. End the business transaction.
5. Open a new read transaction to inspect durable state and row counts.

`@Transactional` on a test can cause the application call to join the test-managed transaction. In that case, you do not observe the same commit point as a real external request. Moreover, test transactions are thread-bound; they do not wrap transactions running on a separate HTTP server thread or worker thread. [Transaction Management in Spring TestContext documentation](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

With JPA, `flush()` pushes SQL and surfaces certain constraint errors, but does not fully substitute for checking commit. When verifying post-transaction outcomes, use explicit transaction management such as `TransactionTemplate` and re-read in an independent transaction. Avoid wrapping the entire commit-observing scenario in a test transaction and relying solely on automatic rollback for cleanup.

For calls to external systems, database rollback does not retract an already-dispatched payment command. Tests should observe the dispatch boundary and the corresponding outbox/idempotency design. If a test only counts invocations on a mock client, it has not proven the recipient will not duplicate-process on retry.

## 12. Idempotency: duplicate requests must not repeat side effects

The test `repeatedApprovalDoesNotCreateSecondEvent` only proves a second approval is rejected by the state machine in a sequential flow. A system supporting idempotency keys may choose to return the prior result instead of `409`.

Example protocol for a payment API:

```http
POST /orders/101/pay
Idempotency-Key: pay-101-attempt-1
Content-Type: application/json

{"paymentMethodId":"pm-01"}
```

For this design, key scope must be clearly defined, such as tenant, subject or account, operation type, and key. Using only a global client-supplied key allows two tenants to collide or read each other's results by mistake.

| Scenario | Outcome to specify in contract | Invariant to observe |
|---|---|---|
| Same key, same content, same scope | Return the same business result | One payment intent and one financial effect |
| Same key, different content | Reject with conflict | Prior content and prior result remain unaltered |
| Identical key, different tenant | Process independently or reject per defined scope | Never leak responses or reuse another tenant's transaction |
| Two concurrent requests with the same key | One request wins processing rights; the other handles per key state | Never create two business tasks |
| First request still in progress | Return pending status or retryable error per contract | Never start a second task |
| Response lost after commit, client retries | Recover recorded result | Never charge again |
| Key expired or reused | Follow published expiration and domain rules | State machine still protects completed operations |

Request fingerprint tests must cover fields that alter business meaning; hashing only part of the payload can cause two distinct commands to be treated as identical. Request canonicalization must also be defined so insignificant representation differences do not accidentally change command identity.

Access permissions must be checked when retrying to retrieve an old result. A valid key does not substitute for permission to view the order or payment result. Include a scenario where the user's permission is revoked between the first call and the replay, and verify behavior against the chosen policy.

Spring Security test support supplies identities and requests for these scenarios. Key uniqueness, processing-lock acquisition, and post-commit data must be tested through real implementations and a database with the corresponding constraints.

## 13. Concurrent contention: protecting invariants across multiple requests

Two sequential calls do not simulate the case where both transactions read `SUBMITTED` before writing. In that situation, statement-wise accurate state checks can still produce two events if synchronization boundaries are wrong.

Available mechanisms include version-based optimistic locking, pessimistic locking, state-conditioned updates, or a business-level unique constraint. An example conditional update must check the affected row count:

```sql
UPDATE orders
SET status = 'APPROVED', version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version;
```

This illustrates one write condition, not the complete authorization mechanism. The non-self-approval rule and other business conditions still belong in the transaction design. A statement updating `0` rows must be handled according to contract, never proceeding to emit an event as if approval succeeded.

To write meaningful concurrency tests:

1. Use the same database type and contention characteristics close enough to deployment.
2. Create a `SUBMITTED` order and commit the fixture.
3. Open two calls with independent transactions and explicit caller contexts.
4. Use latches or barriers at appropriate points to coordinate execution; do not rely on `sleep` to hope a race occurs.
5. Collect outcomes from both calls, including mapped version or contention errors.
6. After both finish, read back in a fresh transaction and verify one state transition and the exact count of events/ledger entries.

Barrier placement must match the locking strategy. If the first call holds a row lock while waiting at a barrier for the second call to pass the same lock, the test can deadlock itself. Synchronize at the start of the calls or at a hook before lock acquisition, depending on the test goal.

The test thread's security context does not automatically become the identity of executor threads. Use separate authenticated requests per call or an appropriately configured context propagation mechanism; if setting context manually inside a worker, clear it in `finally`. Never take an authentication-missing error on a worker thread as proof that business locking worked.

## 14. Logic attack scenarios to expand upon

### 14.1. ID and tenant tampering

Using the same caller with `order:approve`, try their own order, another user's order in the same tenant if policy allows, another tenant's order, and a non-existent ID. Verify both the responses and whether the actual target orders were modified.

Tenant, owner, or status supplied in the body must not overwrite trusted values merely because the client sent them. If an endpoint accepts `X-Tenant-Id`, test tenant membership verification and how the server establishes the active tenant.

### 14.2. Skipping approval steps

Attackers may invoke `approve`, `pay`, or `ship` directly without going through preceding UI steps. Build fixtures in each state and call the final endpoint directly, rather than testing only the happy-path user journey.

Consider post-failure states, cancelled states, and terminal states. A condition like “anything other than `DRAFT` can be approved” could allow approving a `CANCELLED` order; checking inclusion in the valid state set expresses the rule more clearly.

### 14.3. Price tampering and unintended field binding

Extend the order model to include server-calculated prices and totals. Then submit fields such as `unitPrice`, `discount`, `approvedBy`, `ownerId`, or `status` if clients are not allowed to control them. The API must reject or ignore them per contract, and stored data must preserve invariants.

Price tests should verify when price is locked, which price source is authoritative, discount caps, and rounding behavior. Spring Security only decides call permission; server-side total recalculation remains a business responsibility.

### 14.4. Permission revocation and relationship changes

Test scenarios where approval permission or ownership relationships change between two operations. If permissions are embedded in tokens, identify the validity window and revocation mechanisms the system actually supports. Tests must reflect that policy rather than assuming every permission change takes effect instantaneously.

### 14.5. Batch operations

For a batch containing multiple IDs, place an out-of-tenant or invalid-state ID in the middle of the list. Decide upfront whether the whole batch rolls back or partial success is allowed; then check every target object, every side effect, and error response contents. Checking permission only on the first ID does not protect the entire list.

## 15. Mistakes that leave tests green without proof

| Mistake | What is actually tested | How to fix |
|---|---|---|
| Constructing service with `new` and trusting `@PreAuthorize` | Method body, not the proxy | Invoke the bean from the Spring context |
| Disabling MockMvc filters | Controller without that HTTP security layer | Use the real filter chain for security tests |
| Missing CSRF when trying to test authorization | The CSRF rejection branch | Add a valid token and valid business inputs |
| Mocking the service or policy that needs proving | The mock's scripted return value | Run the real decision-making component |
| Only having an admin user | An overly broad privilege set | Add minimally privileged actors and unauthorized actors |
| Using `roles = "ROLE_APPROVER"` | Authority gets an unintended prefix | Use `roles = "APPROVER"` or exact `authorities` |
| Setting JWT authorities directly and concluding the converter works | Decisions based on pre-set authorities | Test the converter and bearer path separately |
| Checking only `403` | Status code from some layer | Keep other conditions valid, inspect state and side effects |
| Reading only managed entities | ORM in-memory state | Read across an appropriate transaction boundary |
| Using an in-memory store to claim race safety | A model lacking DB locking behavior | Use independent transactions and a real database |
| Passing tests depend on prior tests | Data leaking across tests | Build independent fixtures and clean up per scope |

Method security relies on Spring AOP. An internal call like `this.approve(...)` within the same object does not pass through the proxy under standard proxying; annotations on the target method may not execute as the author expects. Test actual call paths and structure bean boundaries appropriately. [Proxying Mechanisms documentation](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).

Do not set `SecurityContextHolder` globally for the whole test suite and leave shared state behind. If manual context setup is necessary, create a fresh context and clear it after each scope; with test annotations, keep standard Spring TestContext support working. When configuring custom test execution listeners, ensure security context support is not accidentally dropped.

If the application has multiple `SecurityFilterChain` beans, add scenarios for each critical URL group to confirm requests match the intended chain. A suite testing only URLs in a strictly protected chain does not prove similar endpoints in another chain are equally protected.

## 16. Workflow for applying this to a real feature

1. State the action and invariants in business terms: who may act, on which object, in which state, and within which limits.
2. List actors and data relationships, including unprivileged users, cross-tenant users, creators, and delegates if applicable.
3. Pick the test layer for each invariant; keep real services/policies where decisions must be proven.
4. Load real security configuration and include a valid scenario to confirm the path works.
5. Add each denial scenario with all other conditions remaining valid.
6. Observe responses, data, and side effects, including non-disclosure of out-of-scope contents.
7. Add retries and concurrency using real transaction boundaries; do not extrapolate from in-memory models.
8. Keep fixtures independent, identities explicit, and test names expressive of the invariant.

Suggested hands-on exercises building on the example:

- Add an HTTP scenario for `creator-a` self-approving and compare it with the direct service-call test.
- Change the cross-tenant hiding policy to `404`, then unify response payloads for non-visible IDs.
- Replace `OrderStore` with a real repository, add versioning and an outbox in the same transaction; verify an outbox write failure leaves no approved order behind.
- Add an idempotency key to a payment action, testing the same key with a different payload and two concurrent requests.
- Add server-determined price fields and test a request trying to alter prices after the order was submitted for approval.

A useful test suite must link every conclusion to corresponding evidence: which identity was simulated, which protection layer ran, and which invariant was observed after the operation finished.
