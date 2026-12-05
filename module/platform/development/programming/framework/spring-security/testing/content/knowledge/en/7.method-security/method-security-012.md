# Verifying Business Logic Was Not Executed When Pre-Checks Deny Access

In a Spring Security application, a **403 Forbidden** response shows the request was denied, yet it is not enough to prove the business operation was prevented before running. For sensitive operations such as confirming an order, charging a payment, or emitting an event, tests need to confirm two things simultaneously: the user lacking permission receives a denied response, and **calls causing side effects never occur**.

This lesson focuses on `@PreAuthorize` in **method security** and how to verify it with `spring-security-test`, `MockMvc`, `@WithMockUser`, and Mockito. At the end, we show how to apply the same principle to `WebTestClient` in a Reactive application.

## 1. Why Checking Only the HTTP Status Code Is Not Enough

Suppose an order confirmation API calls a payment gateway and then updates the status in a database. The business rule is that only callers with the `ORDER_CONFIRM` authority may perform this action.

A test like the following only verifies the **HTTP result**:

```java
mockMvc.perform(post("/api/orders/42/confirm").with(csrf()))
        .andExpect(status().isForbidden());
```

It does not prove that `paymentGateway.capture("42")` or `orderRepository.markConfirmed("42")` was never invoked. In fact, a 403 response could originate from another mechanism—such as a missing CSRF token, URL authorization, or a custom filter—without the test ever reaching `@PreAuthorize`.

With **pre-authorization** (`@PreAuthorize`), what must be proven is that authorization is evaluated before executing the protected method body. If denied, the method body does not run, so calls contained entirely within that method body do not run either.

```mermaid
flowchart TD
    A[POST /api/orders/42/confirm] --> B[Security filter chain]
    B --> C{Authenticated and valid CSRF?}
    C -- No --> D[Denied at HTTP layer]
    C -- Yes --> E[Controller calls OrderService Spring proxy]
    E --> F{"@PreAuthorize: has ORDER_CONFIRM?"}
    F -- No --> G[403 Forbidden]
    F -- Yes --> H[Run confirm body]
    H --> I[Capture payment]
    I --> J[Update order status]
```

> Key distinction: With blocking at **method security**, the controller may already have begun handling the request and invoked the method through its proxy. What is prevented is **the method body protected by `@PreAuthorize`**, not necessarily all prior HTTP handling.

## 2. Setting Up a Clear Test Scenario

The example uses a Spring Boot Servlet application with `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test` in test dependencies. To use `@MockitoBean` in the example, Spring Framework **6.2+** (typically paired with Spring Boot **3.4+**) is required. On older versions, substitute your project's equivalent mock-bean mechanism.

**Security configuration:** all calls to `/api/orders/**` must be authenticated at the HTTP layer; the `ORDER_CONFIRM` authority is checked **solely on the business method**. This separation lets the test isolate `@PreAuthorize` as the cause of denial.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/orders/**").authenticated()
                        .anyRequest().permitAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

`@EnableMethodSecurity` enables `@PreAuthorize` processing. The default configuration here keeps CSRF enabled for state-changing requests, so `POST` tests must submit a valid mock CSRF token via `.with(csrf())`.

**Business service and collaborators:**

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

interface PaymentGateway {
    void capture(String orderId);
}

interface OrderRepository {
    void markConfirmed(String orderId);
}

@Service
class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    OrderService(PaymentGateway paymentGateway,
                 OrderRepository orderRepository) {
        this.paymentGateway = paymentGateway;
        this.orderRepository = orderRepository;
    }

    @PreAuthorize("hasAuthority('ORDER_CONFIRM')")
    public void confirm(String orderId) {
        paymentGateway.capture(orderId);
        orderRepository.markConfirmed(orderId);
    }
}
```

The two interfaces represent gateways to external systems and the database. In the test, they are replaced by Mockito mocks; `OrderService` must remain a **real Spring-managed bean** so the method-security interceptor has a chance to run.

**HTTP controller:**

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping("/{id}/confirm")
    ResponseEntity<Void> confirm(@PathVariable String id) {
        orderService.confirm(id);
        return ResponseEntity.noContent().build();
    }
}
```

When the authority is missing, Spring Security blocks at the `OrderService` proxy and raises `AccessDeniedException`, which the HTTP layer maps to 403 under this configuration. When authorized, both business actions execute and the endpoint returns **204 No Content**.

## 3. Testing 403 Alongside Verifying Zero Side Effects

Integration tests with `@SpringBootTest` and `@AutoConfigureMockMvc` keep the real wiring of the controller, filter chain, service, and method security intact. We mock **only the dependencies that produce side effects**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMethodSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    PaymentGateway paymentGateway;

    @MockitoBean
    OrderRepository orderRepository;

    @Test
    @WithMockUser(username = "reader", authorities = "ORDER_READ")
    void deniedBeforeMethodBody_doesNotPerformBusiness() throws Exception {
        mockMvc.perform(post("/api/orders/{id}/confirm", "42")
                        .with(csrf()))
                .andExpect(status().isForbidden());

        verifyNoInteractions(paymentGateway, orderRepository);
    }

    @Test
    @WithMockUser(username = "operator", authorities = "ORDER_CONFIRM")
    void allowed_executesBusinessExactlyOnce() throws Exception {
        mockMvc.perform(post("/api/orders/{id}/confirm", "42")
                        .with(csrf()))
                .andExpect(status().isNoContent());

        InOrder calls = inOrder(paymentGateway, orderRepository);
        calls.verify(paymentGateway).capture("42");
        calls.verify(orderRepository).markConfirmed("42");
        verifyNoMoreInteractions(paymentGateway, orderRepository);
    }

    @Test
    void unauthenticated_isRejectedBeforeBusiness() throws Exception {
        mockMvc.perform(post("/api/orders/{id}/confirm", "42")
                        .with(csrf()))
                .andExpect(status().isUnauthorized());

        verifyNoInteractions(paymentGateway, orderRepository);
    }
}
```

Each assertion serves a distinct purpose:

| Assertion | What is proven |
|---|---|
| `status().isForbidden()` | Logged-in user lacking `ORDER_CONFIRM` is denied. |
| `verifyNoInteractions(paymentGateway, orderRepository)` | Neither side-effect dependency receives any call in the denied case. |
| `status().isNoContent()` | Qualified user reaches the success branch. |
| `InOrder.verify(...)` | Expected business calls actually execute in the expected order. |
| `status().isUnauthorized()` | Unauthenticated caller receives 401 with the example's HTTP Basic entry point. |

Running **both the denied branch and the allowed branch** is essential: if the service were accidentally never called in either branch, a test checking only `verifyNoInteractions` could give a false sense of security. The success branch proves the `HTTP → controller → service` wiring works.

Do not mock `OrderService` in this test. Using `@MockitoBean OrderService` replaces the bean carrying `@PreAuthorize`, so the test no longer represents real method security.

## 4. Distinguishing 401, 403, and Denial Causes

Different security layers can produce similar status codes while proving different facts:

| Situation | Expectation in example | Why the method body did or did not run |
|---|---|---|
| Unauthenticated, valid CSRF | `401` | Blocked by `.authenticated()` and the HTTP Basic entry point. |
| Authenticated, missing `ORDER_CONFIRM`, valid CSRF | `403` | Passed HTTP checks, denied by `@PreAuthorize` before `confirm` body. |
| Authenticated, has `ORDER_CONFIRM`, valid CSRF | `204` | Entered method body and executed business logic. |
| Authenticated, has permission, missing CSRF token | `403` | Likely blocked by the CSRF filter before reaching the controller and `@PreAuthorize`. |

In applications with different entry points, exception handlers, or authentication setups, exact HTTP codes may differ. What decisively proves **method security** is having tests satisfy filter-layer preconditions (authentication and CSRF) while varying **only the caller's authorities**.

`@WithMockUser(authorities = "ORDER_CONFIRM")` grants the exact authority string. `@WithMockUser(roles = "ADMIN")` normally generates `ROLE_ADMIN`; it does not automatically become `ORDER_CONFIRM`. Write tests matching the exact expression in `@PreAuthorize` (`hasRole` vs. `hasAuthority`) instead of guessing equivalence.

## 5. Testing the Service Layer Directly to Isolate Failures

`MockMvc` verifies the full HTTP flow. When diagnosing method security on its own, inject the **real service bean from `ApplicationContext`** and verify both the exception and interactions:

```java
@Autowired
OrderService orderService; // Spring-managed bean via method-security proxy

@Test
@WithMockUser(authorities = "ORDER_READ")
void directServiceCall_isDeniedBeforeSideEffects() {
    assertThatThrownBy(() -> orderService.confirm("42"))
            .isInstanceOf(AccessDeniedException.class);

    verifyNoInteractions(paymentGateway, orderRepository);
}
```

This snippet uses AssertJ's `assertThatThrownBy` and Spring Security's `AccessDeniedException`. It is an **additional test method** inside a class sharing the same mocks and context above, not a replacement for HTTP testing. Directly calling `new OrderService(...)` bypasses the Spring proxy; `@PreAuthorize` is not applied and the test proves the wrong thing.

## 6. Applying to JWT/OAuth2 and Reactive

In an OAuth2 Resource Server application, the principle remains **mocking an `Authentication` lacking the required authority**, sending the request through the security chain, and verifying business logic does not execute. On Servlet, `spring-security-test` provides `.with(jwt())`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(post("/api/orders/{id}/confirm", "42")
                .with(jwt().authorities(
                        new SimpleGrantedAuthority("ORDER_READ")))
                .with(csrf()))
        .andExpect(status().isForbidden());

verifyNoInteractions(paymentGateway, orderRepository);
```

Here `jwt()` builds a mock authentication for the test; it **does not prove** real JWT decoding, signature verification, issuer, audience, or production claims mapping. If the permission expression requires `SCOPE_orders.confirm`, the test must grant or withhold that exact authority; to test scope mapping, write separate tests for the converter or real resource server flow.

With **WebFlux**, configuration typically uses `@EnableReactiveMethodSecurity` and `WebTestClient`. The business method body should return a `Mono`/`Flux` so side effects occur only when the publisher is subscribed:

```java
@Service
class ReactiveOrderService {
    private final ReactivePaymentGateway paymentGateway;
    private final ReactiveOrderRepository orderRepository;

    ReactiveOrderService(ReactivePaymentGateway paymentGateway,
                         ReactiveOrderRepository orderRepository) {
        this.paymentGateway = paymentGateway;
        this.orderRepository = orderRepository;
    }

    @PreAuthorize("hasAuthority('ORDER_CONFIRM')")
    public Mono<Void> confirm(String id) {
        return Mono.defer(() -> paymentGateway.capture(id))
                .then(Mono.defer(() -> orderRepository.markConfirmed(id)));
    }
}

interface ReactivePaymentGateway {
    Mono<Void> capture(String id);
}

interface ReactiveOrderRepository {
    Mono<Void> markConfirmed(String id);
}
```

The example above assumes `@EnableReactiveMethodSecurity` is enabled, the service is called via a Spring proxy, and a WebFlux endpoint returns the publisher from `confirm`. In a `WebTestClient` test bound with Spring Security, you can verify:

```java
webTestClient
        .mutateWith(mockUser("reader").authorities(
                new SimpleGrantedAuthority("ORDER_READ")))
        .mutateWith(csrf())
        .post()
        .uri("/api/orders/42/confirm")
        .exchange()
        .expectStatus().isForbidden();

verifyNoInteractions(paymentGateway, orderRepository);
```

In this WebFlux snippet, `mockUser` and `csrf` come from `SecurityMockServerConfigurers`, and `paymentGateway` and `orderRepository` are reactive mocks. When testing the allowed branch, stub mock methods to return `Mono.empty()` and verify they were called; leaving mocks returning `null` can cause tests to fail due to an invalid publisher rather than authorization.

Specifically in Reactive code, avoid placing **eager** side effects outside `Mono.defer(...)` or equivalent and assuming method security always guarantees they did not happen. The publisher structure and execution timing are part of what must be verified.

## 7. Mistakes That Make Tests Green Without Proving the Requirement

1. **Asserting only 403:** The error could come from CSRF, URL rules, or an exception handler. Ensure tests pass prior layers and `verifyNoInteractions` on the right dependencies.
2. **Mocking the protected service itself:** The test bypasses the method-security proxy. Keep the real service and mock only external gateways.
3. **Calling `new OrderService(...)` or self-invocation `this.confirm(...)`:** Both skip the Spring proxy. Call from a controller/another bean through the injected bean.
4. **Testing only the denied branch:** Always include a valid branch proving the business logic actually executes along the same flow.
5. **Testing `@PostAuthorize` by mistake:** Post-authorization (`@PostAuthorize`) runs after the method executes; you cannot infer that business logic did not run from a post-check denial.
6. **Confusing zero mock interactions with zero state change:** Mockito tracks interactions only on mocks it manages. When code writes directly to a database, sends async messages, or emits events elsewhere, add integration tests checking real state, events/outbox, and transaction boundaries.
7. **Failing to separate permission checks from side effects during evaluation:** A `@PreAuthorize` expression may invoke a permission evaluator or lookup bean to decide access. In that case, do not `verifyNoInteractions` on a dependency used for *evaluating permissions*; assert `never()` specifically on the *write/capture/publish* calls that must be prevented.

### Choosing the Right Assertion

If a dependency is used both to **read policy data** and to **write data**, avoid asserting zero interactions across the whole mock. Instead, target the exact action:

```java
verify(orderRepository, never()).markConfirmed("42");
verify(paymentGateway, never()).capture("42");
```

`never()` explicitly asserts zero calls for that operation. You can pair it with `verifyNoMoreInteractions` after verifying legitimate reads. For real-state testing, seed initial state, send a request as a user lacking permission, and then query order status and side-effect records again. Do not rely solely on a test transaction rolling back automatically, because rollback does not prove the method body never ran.

## 8. Test Completion Checklist

- [ ] `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity` is active; the endpoint calls the service through a Spring-managed proxy.
- [ ] For the denied method security case, the user is authenticated and CSRF is valid; only the authority required by `@PreAuthorize` is missing.
- [ ] The HTTP status is 403 (under the configuration being tested) and side-effect dependencies are verified with Mockito.
- [ ] The authorized branch returns success and genuinely performs the expected business calls.
- [ ] Missing authentication, missing permission, missing CSRF, and other filter conditions are clearly distinguished.
- [ ] If databases, message brokers, events, or async jobs exist outside mocks, assertions verify actual persisted/emitted state as well.

**Remember:** For pre-checks, the invariant to protect is **"when a caller lacks permission, the business method body never executes."** A strong test pairs observing the security response with proof that no unintended business calls or state mutations occurred.
