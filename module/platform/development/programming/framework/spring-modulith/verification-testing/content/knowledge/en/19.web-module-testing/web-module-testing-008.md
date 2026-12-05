# Authentication and Security Context in Tests

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication** (identifying who the caller is), **authorization** (checking permissions), and **SecurityContext** (the request/thread authentication context).
2. Structure `@ApplicationModuleTest` for a web adapter so the Spring Security rules under test are genuinely present in the test context.
3. Use `@WithMockUser`, `@WithAnonymousUser`, and `MockMvcRequestPostProcessors.user(...)` to simulate identities in Spring MVC tests.
4. Test **401**, **403**, **200**, and **201** cases along with CSRF tokens without accidentally bypassing the security filter chain.
5. Pass identity from the controller through the application service, verify `@PreAuthorize` when method security is enabled, and enforce resource ownership.
6. Use `@WithUserDetails` or `@WithSecurityContext` when the application needs a custom principal, rather than assuming `@WithMockUser` always suffices.
7. Distinguish mock security contexts from **real authentication** via HTTP Basic, sessions, JWT, or OAuth2; understand why `RANDOM_PORT` does not inherit the test thread's SecurityContext.
8. Combine security tests, `ApplicationModules.verify()`, event/database tests, and CI quality gates.

This lesson belongs to the **Web module testing** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The track focuses on verifying Spring Modulith application architectural boundaries via `ApplicationModules`, dependency rules, and `@ApplicationModuleTest`, while combining event, database, and integration tests to prevent regressions in CI. In this lesson, what we verify is **the identity and authorities that the web adapter and application service actually receive during a request call**.

> **Example scope:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Security 6.4–6.5, Spring Modulith 1.3–1.4, JUnit 5, Spring MVC. `@AutoConfigureMockMvc` imports and some starters/packages may differ in Spring Boot 4. Examples use the Servlet security context; WebFlux uses a separate reactive security context.

## 1. Authentication, Authorization, and SecurityContext

A request to `GET /orders/order-1` may pass through three distinct steps:

1. **Authentication** — who is calling? E.g., a user with username `alice`.
2. **Authorization** — is that user allowed to access the endpoint and use case? E.g., requires role `CUSTOMER`.
3. **Object-level authorization** — is the user allowed to view **that specific order**? E.g., `alice` cannot view `bob`'s order even though both have role `CUSTOMER`.

In Spring Security, an `Authentication` object typically holds:

| Property | Meaning |
| --- | --- |
| `principal` | Identity representing the user or system |
| `getName()` | Name/ID exposed by the authentication |
| `authorities` | Granted permissions, e.g., `ROLE_CUSTOMER` |
| `credentials` | Authentication credentials, generally never logged or returned in responses |
| `isAuthenticated()` | Authentication status managed by Spring Security |

`SecurityContext` holds the current `Authentication`. In default Servlet applications, Spring Security typically uses `SecurityContextHolder` with a **thread-bound** strategy so components handling the same request can access the identity.

```mermaid
flowchart LR
    H["HTTP request"] --> F["Spring Security<br/>FilterChain"]
    F --> SC["SecurityContext<br/>Authentication"]
    SC --> C["orders.web<br/>OrderController"]
    C --> A["orders.OrderApplication"]
    A --> S["orders.internal<br/>OrderService"]
    S --> R["Data or external module API"]
```

**Key takeaway:** Having an `Authentication` in the test thread does not mean a real network request authenticated. `@WithMockUser` creates a context for the test; it does **not** send a username/password through an authentication provider and does **not** verify access-token signatures.

### Common HTTP Status Codes

| Result | Typical Meaning | Example |
| --- | --- | --- |
| `401 Unauthorized` | Valid credentials not provided for a protected resource | GET without credentials under HTTP Basic |
| `403 Forbidden` | Authenticated but lacks permission; or rejected by CSRF filter | Role `VIEWER` accessing a `CUSTOMER`-only endpoint |
| `200 OK` | Read request permitted and resource exists | `alice` reading her own order |
| `201 Created` | Creation request permitted and succeeded | `alice` creating an order with a valid CSRF token |
| `404 Not Found` | Resource does not exist or app intentionally hides its existence | `bob` requesting `alice`'s order ID |

**Do not infer the entire policy from status alone:** `401/403` also depends on the authentication entry point and filter-chain policy; `404` may be missing data rather than security.

## 2. Security Tests Must Match the Module Scope

Build the sample application:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── catalog/
│   └── StockAvailability.java           <- public API of catalog
└── orders/
    ├── OrderApplication.java            <- orders API
    ├── OrderView.java
    ├── StockUnavailableException.java
    ├── internal/
    │   ├── DefaultOrderApplication.java
    │   └── OrdersSecurityConfiguration.java
    └── web/
        └── OrderController.java

src/test/java/com/acme/shop/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersSecurityModuleTests.java
    ├── OrdersMethodSecurityTests.java
    └── OrdersRealHttpSecurityTests.java
```

With default module detection:

- `orders` and `catalog` are two application modules.
- `orders.internal` and `orders.web` belong to **the same `orders` module**.
- `DefaultOrderApplication` references the public API `catalog.StockAvailability`.
- `@ApplicationModuleTest` placed in `com.acme.shop.orders` bootstraps **`orders` in `STANDALONE` mode**; `catalog`'s implementation does not run.

```mermaid
flowchart TB
    T["OrdersSecurityModuleTests<br/>STANDALONE"] --> W["OrderController"]
    T --> S["OrdersSecurityConfiguration<br/>SecurityFilterChain + method security"]
    W --> A["DefaultOrderApplication<br/>real bean"]
    A --> B["StockAvailability<br/>MockitoBean"]
    T -.->|"not bootstrapped"| X["catalog.internal<br/>implementation"]
```

Placing the security configuration inside `orders.internal` is **only to keep the example self-contained** and ensure the configuration resides in the bootstrapped module. In real projects, security policies may live in a shared infrastructure/module, involve multiple `SecurityFilterChain` beans, or be partially handled by an API gateway; verify that tests **use the right policy** rather than blindly copying the sample layout.

## 3. Required Dependencies

With Gradle Groovy DSL and compatible Spring Boot/Spring Modulith BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

`spring-security-test` provides `@WithMockUser`, `@WithAnonymousUser`, the `user()` and `csrf()` request post-processors, and Spring test security integration utilities.

Adding `spring-security-test` alone does not mean your production security policy is being tested. Tests require **Spring Security runtime dependencies and the matching `SecurityFilterChain`/method-security configuration**, if those belong to the contract under verification.

Spring Boot class in the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

## 4. Application API and External Collaborator

Public API of the `catalog` module:

```java
// src/main/java/com/acme/shop/catalog/StockAvailability.java
package com.acme.shop.catalog;

public interface StockAvailability {
    boolean available(String sku);
}
```

`orders` API:

```java
// src/main/java/com/acme/shop/orders/OrderView.java
package com.acme.shop.orders;

public record OrderView(String id, String sku, String owner) {}
```

```java
// src/main/java/com/acme/shop/orders/OrderApplication.java
package com.acme.shop.orders;

import java.util.Optional;

public interface OrderApplication {

    Optional<OrderView> findVisible(String id, String requester);

    OrderView place(String sku, String requester);
}
```

```java
// src/main/java/com/acme/shop/orders/StockUnavailableException.java
package com.acme.shop.orders;

public class StockUnavailableException extends RuntimeException {

    public StockUnavailableException() {
        super("Requested stock is not available");
    }
}
```

This is a **use-case API**; do not use `HttpServletRequest`, `SecurityContextHolder`, or Spring MVC types directly in the interface. The controller extracts the identity from the request's security context and passes it explicitly as `requester`.

**This is a design choice:** Some systems prefer the service reading the principal from `SecurityContextHolder` directly, while others pass a `CurrentActor` domain abstraction to reduce coupling to Spring Security. In this example, passing `requester` makes *owner* rules clearer and more independent to test.

## 5. Real Service in `orders`: Method Security and Object Ownership

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderApplication.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.StockAvailability;
import com.acme.shop.orders.OrderApplication;
import com.acme.shop.orders.OrderView;
import com.acme.shop.orders.StockUnavailableException;
import java.util.Map;
import java.util.Optional;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final StockAvailability catalog;

    // Immutable fixture to focus on authorization rather than DB.
    private final Map<String, OrderView> orders = Map.of(
            "order-1", new OrderView("order-1", "BK-42", "alice"),
            "order-2", new OrderView("order-2", "BK-99", "bob")
    );

    DefaultOrderApplication(StockAvailability catalog) {
        this.catalog = catalog;
    }

    @Override
    @PreAuthorize("hasRole('CUSTOMER')")
    public Optional<OrderView> findVisible(
            String id, String requester) {

        return Optional.ofNullable(orders.get(id))
                .filter(order -> order.owner().equals(requester));
    }

    @Override
    @PreAuthorize("hasRole('CUSTOMER')")
    public OrderView place(String sku, String requester) {
        if (!catalog.available(sku)) {
            throw new StockUnavailableException();
        }

        return new OrderView("new-" + sku, sku, requester);
    }
}
```

In real applications, `findVisible` usually queries a repository by **both ID and owner** or applies a controlled authorization policy; hardcoded fixture data here simply clarifies the security branches. Do not use this `Map` as production persistence.

Distinguish two authorization layers:

- `@PreAuthorize("hasRole('CUSTOMER')")` checks authority before the service method runs.
- The condition `order.owner().equals(requester)` prevents **one customer from reading another customer's resource**.

If a `VIEWER` user calls the service directly through the Spring proxy, `@PreAuthorize` can still block it even when bypassing HTTP controllers. However, for method annotations to take effect, **method security must be enabled** and the bean must be invoked through its proxy—never instantiate the service with `new` and expect aspects to run.

**Limitation of a `requester` parameter:** When a service is called from a batch job or another API, the caller could pass an arbitrary name. For sensitive data, production designs need a trusted identity/authorization contract (such as a current-actor abstraction or principal check inside the service), rather than trusting an arbitrary caller-supplied string. This lesson uses it to decouple request data from HTTP authorization rules.

## 6. SecurityFilterChain and Method Security Inside the Module

```java
// src/main/java/com/acme/shop/orders/internal/OrdersSecurityConfiguration.java
package com.acme.shop.orders.internal;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration
        .EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurityFilterChain(
            HttpSecurity http) throws Exception {

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/orders/**")
                        .hasRole("CUSTOMER")
                .requestMatchers(HttpMethod.POST, "/orders")
                        .hasRole("CUSTOMER")
                .anyRequest().denyAll());

        http.httpBasic(Customizer.withDefaults());

        // Keep CSRF at default (enabled).
        return http.build();
    }
}
```

**Explanation:**

1. GET `/orders/**` requires `ROLE_CUSTOMER`.
2. POST `/orders` also requires `ROLE_CUSTOMER`.
3. All remaining requests are denied under this illustrative policy.
4. `httpBasic` supplies an HTTP Basic authentication entry point so tests can distinguish an unauthenticated GET (typically **401**) from an authenticated request lacking the role (**403**).
5. Default CSRF stays active for state-changing Servlet requests such as POST.
6. `@EnableMethodSecurity` activates `@PreAuthorize` processing on Spring-managed services.

This is an **illustrative policy**, not a security configuration to copy verbatim to production. If the app needs public health endpoints, OAuth2 Resource Server APIs, multiple filter chains, or other protected endpoints, add matching matchers/chains. In particular, `anyRequest().denyAll()` can affect `/error`, Actuator, or public assets depending on how filter chains are split.

### Why Must Security Config Be Present in Module Tests?

`@ApplicationModuleTest(STANDALONE)` restricts component scanning to the module. If production puts `SecurityConfiguration` in a package/module **outside `orders`**, the test might **not bootstrap that policy**, falling back to Spring Boot's default chain or lacking expected rules.

A test returning 401/403 from a default chain **does not prove** `orders`'s production authorization policy was tested. You can:

- Put module-relevant security configuration within scope if the design permits.
- Intentionally import the matching security configuration with `@Import` in tests, verifying you don't pull in unrelated controllers/modules.
- Create a test configuration **explicitly mirroring** the policy to protect, while keeping a full-context test verifying production configuration.

Do not blindly expand to `ALL_DEPENDENCIES` just so Spring finds a security bean. Know which module owns the policy and why it sits outside the scope.

## 7. Controller Receiving Request Authentication

```java
// src/main/java/com/acme/shop/orders/web/OrderController.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderApplication;
import com.acme.shop.orders.OrderView;
import com.acme.shop.orders.StockUnavailableException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import java.security.Principal;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplication orders;

    public OrderController(OrderApplication orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> read(
            @PathVariable String id,
            Principal principal) {

        return ResponseEntity.of(
                orders.findVisible(id, principal.getName()));
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrder request,
            Principal principal) {

        OrderView placed = orders.place(
                request.sku(), principal.getName());

        return ResponseEntity
                .created(URI.create("/orders/" + placed.id()))
                .body(placed);
    }

    public record CreateOrder(@NotBlank String sku) {}
}
```

This receives the `Principal` supplied by Spring Security/the Servlet request after passing through the filter chain. Under the example policy, anonymous requests are blocked before reaching the controller, so these methods **are invoked only when a valid principal exists** per configuration.

**Do not take a client-supplied username from JSON to decide the owner.** For example, `{"sku":"BK-42","owner":"alice"}` could be forged by user `bob`. The controller takes the ID from the **authenticated context** and passes it to the use case.

If production uses JWT, `Principal.getName()` may be a subject or mapped claim rather than a login username. Standardize the meaning of `getName()` and real principal mapping in both tests and production.

### Advice for Stock Errors

```java
// src/main/java/com/acme/shop/orders/web/OrderErrorAdvice.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.StockUnavailableException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(StockUnavailableException.class)
    public ProblemDetail unavailable(
            StockUnavailableException exception) {

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setTitle("Stock unavailable");
        problem.setProperty("code", "OUT_OF_STOCK");
        return problem;
    }
}
```

HTTP 409 is a **business error occurring after authentication/authorization**, and should not be confused with 401/403 generated by Spring Security before the controller.

## 8. Creating an `@ApplicationModuleTest` with Real Security in Context

Place the test class under the `orders` package:

```java
// src/test/java/com/acme/shop/orders/OrdersSecurityModuleTests.java
package com.acme.shop.orders;

import com.acme.shop.catalog.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersSecurityModuleTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    StockAvailability catalog;

    // Following test methods belong in this class.
}
```

**In this test class:**

- `@ApplicationModuleTest` defaults to `STANDALONE` and `webEnvironment = MOCK`: bootstraps `orders` and needed Spring infrastructure.
- `@AutoConfigureMockMvc` provides `MockMvc` and keeps filters enabled by default (`addFilters = true`).
- `OrdersSecurityConfiguration` in `orders.internal` is scanned and configures the policy.
- `OrderController`, `DefaultOrderApplication`, and method security are real components of the module under test.
- `@MockitoBean StockAvailability` supplies a mock for the external `catalog` API.

`MockMvc` **does not open a real HTTP port**. Still, requests run through MVC and Servlet filters registered on `MockMvc`, including the Spring Security filter chain when properly configured.

If the test cannot inject `MockMvc`, check `@AutoConfigureMockMvc`, web starter, and Servlet stack; if requests behave differently from policy, verify the right `SecurityFilterChain` is in context before changing assertions.

## 9. Testing Anonymous Requests: 401

GET without a user:

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void anonymousUserCannotReadOrders() throws Exception {
    mvc.perform(get("/orders/order-1"))
            .andExpect(status().isUnauthorized());
}
```

With the HTTP Basic policy in section 6, a GET to a resource requiring `CUSTOMER` without credentials triggers the authentication entry point and returns **401**. In apps using form login, resource server, or a different entry point, the response may be a redirect or different JSON; reflect that in the contract.

When you want to represent anonymous access explicitly:

```java
import org.springframework.security.test.context.support.WithAnonymousUser;

@Test
@WithAnonymousUser
void anonymousContextIsRejected() throws Exception {
    mvc.perform(get("/orders/order-1"))
            .andExpect(status().isUnauthorized());
}
```

`@WithAnonymousUser` is useful when a test class has a class-level default user annotation or you want to explicitly state **no class-level identity is used**.

**Do not use 401 as the sole proof that method security is active.** The request may have been stopped by the HTTP filter chain **before the service ran**. Direct `@PreAuthorize` tests in a later section verify method-level protection.

## 10. `@WithMockUser`: User Present in the Test Security Context

Add:

```java
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
```

Test a customer reading their own order:

```java
@Test
@WithMockUser(username = "alice", roles = "CUSTOMER")
void customerCanReadOwnOrder() throws Exception {
    mvc.perform(get("/orders/order-1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("order-1"))
            .andExpect(jsonPath("$.owner").value("alice"));
}
```

`@WithMockUser` uses Spring Security test support to place a mock `Authentication` into the test's `SecurityContextHolder`. With Spring MVC Test configured properly with security, that context is used while the request runs through `MockMvc`.

**You do not need to create user `alice` in a database** or authenticate via `AuthenticationManager` to run this test. This is a **test of authorization and principal propagation**, not a test of passwords, session login, or token verification.

### Testing Same Role, Different Owner

```java
@Test
@WithMockUser(username = "bob", roles = "CUSTOMER")
void customerCannotReadAnotherCustomersOrder()
        throws Exception {

    mvc.perform(get("/orders/order-1"))
            .andExpect(status().isNotFound());
}
```

Here `bob` **has the right role** to access the endpoint, yet the service returns data only when `order.owner().equals(requester)`. Thus the response is **404**, matching the example policy of not leaking the existence of another user's order.

Another system might deliberately return **403** when a resource exists and the user is not the owner. What matters is protecting **the approved resource-access policy**, not assuming every app must choose the same HTTP code.

### Sufficient Role or Not?

```java
@Test
@WithMockUser(username = "alice", roles = "VIEWER")
void wrongRoleCannotReadOrders() throws Exception {
    mvc.perform(get("/orders/order-1"))
            .andExpect(status().isForbidden());
}
```

`VIEWER` is authenticated in the test context yet lacks role `CUSTOMER`; Spring Security blocks it in the filter chain and returns **403** before the service reads any data.

## 11. Roles and Authorities Are Not Identical

Under typical configuration:

```java
@WithMockUser(username = "alice", roles = "CUSTOMER")
```

Spring Security test creates a `GrantedAuthority` named **`ROLE_CUSTOMER`**. Therefore the expression:

```java
@PreAuthorize("hasRole('CUSTOMER')")
```

is satisfied, because `hasRole` applies the standard `ROLE_` prefix.

| User Setup | Generated Authority | Matches |
| --- | --- | --- |
| `roles = "CUSTOMER"` | `ROLE_CUSTOMER` | `hasRole("CUSTOMER")` |
| `authorities = "ROLE_CUSTOMER"` | `ROLE_CUSTOMER` | `hasRole("CUSTOMER")` or `hasAuthority("ROLE_CUSTOMER")` |
| `authorities = "orders:read"` | `orders:read` | `hasAuthority("orders:read")` |
| `authorities = "SCOPE_orders.read"` | `SCOPE_orders.read` | `hasAuthority("SCOPE_orders.read")` |

Do not write `roles = "ROLE_CUSTOMER"` expecting the framework to strip the prefix; with `roles`, provide only **the role name**. Nor should you combine `roles` and `authorities` together in `@WithMockUser` expecting both sets to merge freely; when specifying explicit authorities, respect the annotation's rules.

A passing `@WithMockUser(roles = "CUSTOMER")` test does not guarantee `orders:read` or a JWT scope exists if the real policy checks `hasAuthority` for those permissions.

## 12. `user(...)` per Individual MockMvc Request

You do not always want one identity bound to **the entire test method**. When comparing two callers inside the same test, use a request post-processor:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

@Test
void requestIdentityChangesVisibleOrders() throws Exception {
    mvc.perform(get("/orders/order-1")
            .with(user("alice").roles("CUSTOMER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));

    mvc.perform(get("/orders/order-1")
            .with(user("bob").roles("CUSTOMER")))
            .andExpect(status().isNotFound());
}
```

`.with(user(...))` binds the identity to **the request being processed**. For Spring Security to place this identity into `SecurityContextHolder` during MVC execution, `MockMvc` must have security filters integrated. In our example, `@AutoConfigureMockMvc` with security configuration handles this.

### Comparing Identity Supply Approaches

| Approach | Scope | When to Use |
| --- | --- | --- |
| `@WithMockUser` | Security context of test method/class | Most single-user tests |
| `.with(user("alice").roles("CUSTOMER"))` | One specific MockMvc request | Comparing multiple users/requests in the same test |
| `.with(authentication(...))` | One request with a custom `Authentication` | Needing custom principal/authorities |
| `@WithUserDetails` | Security context from `UserDetailsService` in test context | Needing the system's real principal |
| `@WithSecurityContext` | Security context built by custom factory | Needing specialized domain principals/tokens |

Do not assume `user(...)` tests the login flow. It **sets a mock authentication on the request** without sending passwords through a login filter.

## 13. CSRF: Requests with the Right Role Can Still Return 403

In Servlet applications using sessions/browsers with CSRF enabled, state-changing requests such as **POST** must include a valid token.

Test where user has role `CUSTOMER` yet lacks CSRF:

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import org.springframework.http.MediaType;

@Test
@WithMockUser(username = "alice", roles = "CUSTOMER")
void postWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isForbidden());
}
```

This is a **403 from CSRF protection**, not an indication that `alice` lacks `ROLE_CUSTOMER`.

Add CSRF for a permitted request:

```java
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;

@Test
@WithMockUser(username = "alice", roles = "CUSTOMER")
void customerCanCreateOrderWithCsrf() throws Exception {
    given(catalog.available("BK-42")).willReturn(true);

    mvc.perform(post("/orders")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").value("new-BK-42"))
            .andExpect(jsonPath("$.owner").value("alice"));

    then(catalog).should().available("BK-42");
}
```

This code is an additional test method inside `OrdersSecurityModuleTests`, using the already-declared `catalog` field. `@MockitoBean` is reset by default between tests in Spring Framework test support, preventing interaction leakage from prior cases.

### Valid CSRF Does Not Grant Extra Permissions

```java
@Test
@WithMockUser(username = "alice", roles = "VIEWER")
void csrfDoesNotGrantCustomerPermission() throws Exception {
    mvc.perform(post("/orders")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isForbidden());

    then(catalog).shouldHaveNoInteractions();
}
```

A CSRF token only satisfies one protection layer; it **does not elevate** a user's authorities. Conversely, having the right role cannot substitute for a token when CSRF is enforced.

### Invalid CSRF Token

```java
@Test
@WithMockUser(username = "alice", roles = "CUSTOMER")
void invalidCsrfTokenIsRejected() throws Exception {
    mvc.perform(post("/orders")
            .with(csrf().useInvalidToken())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isForbidden());
}
```

If the app is a **stateless OAuth2 Resource Server** whose policy intentionally disables CSRF for bearer-token APIs, test according to the actual configuration: do not mechanically assert 403 for missing CSRF. What matters is **testing the real security mechanism deployed**, not disabling CSRF in tests just to get requests through.

## 14. Method Security: Is `@PreAuthorize` Actually Applied?

A request going through the filter chain may be stopped before the controller. To verify **method-level security**, call the application service through its Spring proxy bean in context using corresponding test users.

Create another test in the `orders` package:

```java
// src/test/java/com/acme/shop/orders/OrdersMethodSecurityTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.acme.shop.catalog.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersMethodSecurityTests {

    @Autowired
    OrderApplication orders;

    @MockitoBean
    StockAvailability catalog;

    @Test
    @WithMockUser(username = "alice", roles = "CUSTOMER")
    void customerCanInvokeProtectedUseCase() {
        assertThat(orders.findVisible("order-1", "alice"))
                .isPresent();
    }

    @Test
    @WithMockUser(username = "alice", roles = "VIEWER")
    void otherRoleCannotInvokeProtectedUseCase() {
        assertThatThrownBy(() ->
                orders.findVisible("order-1", "alice"))
                .isInstanceOf(AccessDeniedException.class);
    }
}
```

Here `@EnableMethodSecurity` in `OrdersSecurityConfiguration` activates interceptors enforcing `@PreAuthorize` on `DefaultOrderApplication`. The test retrieves the bean from the Spring context—**never instantiating it with `new`**—so calls go through the proxy.

Tests should distinguish:

- **HTTP filter security:** blocks requests based on URL, method, role, CSRF.
- **Method security:** blocks service calls even when the entry point is not HTTP.
- **Object ownership:** inside real methods, filters data per user/tenant.

If method security is accidentally omitted, `otherRoleCannotInvokeProtectedUseCase()` will fail. This matters because an HTTP 403 test can still pass solely via the filter chain, hiding the fact that `@PreAuthorize` isn't active.

### Limits of `SecurityContextHolder` with Async Execution

With synchronous Servlet requests, `SecurityContext` is bound to the handling thread. If a service spawns its own threads or uses `CompletableFuture` or `@Async`, **do not assume `SecurityContext` propagates automatically via shared thread-locals**.

When async tasks genuinely need identity, look into `DelegatingSecurityContext...` mechanisms and design appropriate task executors/correlation contexts. Do not set `MODE_INHERITABLETHREADLOCAL` globally and treat it as a safe default for thread pools.

## 15. Testing `SecurityContext` Directly

In a test with `@WithMockUser`, you can read the context to verify user and authorities:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.security.core.context.SecurityContextHolder;

@Test
@WithMockUser(username = "alice", roles = "CUSTOMER")
void securityContextContainsExpectedIdentity() {
    var authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication).isNotNull();
    assertThat(authentication.getName()).isEqualTo("alice");
    assertThat(authentication.getAuthorities())
            .extracting("authority")
            .contains("ROLE_CUSTOMER");
}
```

This snippet can live in `OrdersMethodSecurityTests` from section 14 or any test with Spring Security's test listener. `@WithMockUser` is handled by `WithSecurityContextTestExecutionListener`; Spring Security test support **clears the SecurityContext after each test** to prevent identity leakage into the next test.

**Do not substitute this test for HTTP authorization tests.** It only proves the security context was populated on the test thread; route/method/security filter chains may still be untested.

### When Authentication Is Absent

`SecurityContextHolder.getContext().getAuthentication()` may be `null` outside security-processed flows, or an **anonymous authentication** inside a request that passed through the filter chain. Never call `getAuthentication().getName()` in places that haven't verified the request was authenticated per policy.

An **authenticated principal** is not always `org.springframework.security.core.userdetails.User`; JWT, OAuth2 Login, or SAML can supply different principals.

## 16. `@WithUserDetails` and Custom Application Principals

`@WithMockUser` creates a default Spring Security `User`. If the application needs a custom principal, e.g.:

```java
public record ShopPrincipal(
        String customerId, String email)
        implements java.security.Principal {

    @Override
    public String getName() {
        return customerId;
    }
}
```

then you cannot assume `@WithMockUser` will construct that type. A controller using `@AuthenticationPrincipal ShopPrincipal principal` needs tests supplying the actual domain principal.

Two approaches:

| Approach | Requirement | When to Use |
| --- | --- | --- |
| `@WithUserDetails("alice")` | Context has a `UserDetailsService` returning the user, possibly custom `UserDetails` | System's real principal comes from `UserDetailsService` |
| `@WithSecurityContext(factory = ...)` | Write a factory creating a `SecurityContext` with matching principal/authorities | System's principal/token is not standard `UserDetails` |

Example `@WithUserDetails`:

```java
import org.springframework.security.test.context.support.WithUserDetails;

@Test
@WithUserDetails("alice")
void testWithUserDetails() {
    // Valid only when Spring context has a UserDetailsService
    // capable of loading account "alice" from test users/database.
}
```

`@WithUserDetails` does not create accounts in a database or a `UserDetailsService`. In `STANDALONE`, if the identity service belongs to a module **outside `orders`** and isn't bootstrapped, this approach can fail. Provide a deliberate test `UserDetailsService` or use `@WithSecurityContext`.

## 17. Creating a Custom Security Context for a Domain Principal

If real code expects a `ShopPrincipal`, create a custom test annotation. The following example contains **test-only** types placed in the project's test sources:

```java
// src/test/java/com/acme/shop/orders/ShopPrincipal.java
package com.acme.shop.orders;

import java.security.Principal;

public record ShopPrincipal(String customerId)
        implements Principal {

    @Override
    public String getName() {
        return customerId;
    }
}
```

```java
// src/test/java/com/acme/shop/orders/WithShopCustomer.java
package com.acme.shop.orders;

import java.lang.annotation.Retention;
import java.lang.annotation.Target;
import static java.lang.annotation.ElementType.METHOD;
import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;
import org.springframework.security.test.context.support
        .WithSecurityContext;

@Target({METHOD, TYPE})
@Retention(RUNTIME)
@WithSecurityContext(factory = ShopCustomerContextFactory.class)
public @interface WithShopCustomer {
    String value() default "alice";
}
```

```java
// src/test/java/com/acme/shop/orders/ShopCustomerContextFactory.java
package com.acme.shop.orders;

import java.util.List;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority
        .SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support
        .WithSecurityContextFactory;

public class ShopCustomerContextFactory
        implements WithSecurityContextFactory<WithShopCustomer> {

    @Override
    public SecurityContext createSecurityContext(
            WithShopCustomer annotation) {

        var principal = new ShopPrincipal(annotation.value());
        var authorities = List.of(
                new SimpleGrantedAuthority("ROLE_CUSTOMER"));
        var authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, "not-used", authorities);

        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

Usage:

```java
@Test
@WithShopCustomer("alice")
void applicationReceivesDomainPrincipal() {
    var authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getPrincipal())
            .isInstanceOf(ShopPrincipal.class);
    assertThat(authentication.getName()).isEqualTo("alice");
}
```

This is a **test-only mock identity helper**, not simulating valid passwords, token signatures, or session logins. Never move `ShopCustomerContextFactory` into production to mint authentications from unverified user strings.

If the real project already defines `ShopPrincipal` in production, **reuse that type** and keep only the factory in test scope; do not create a duplicate test type with the same name causing contract drift.

## 18. When the Application Uses OAuth2 Resource Server / JWT

In a resource server, requests typically send:

```http
GET /orders/order-1
Authorization: Bearer eyJ...
```

Spring Security may then use `JwtAuthenticationToken` and authorities such as `SCOPE_orders.read`, rather than username/password or role `CUSTOMER`.

If production configures a **JWT resource server**, Spring Security Test supplies `jwt()` for MockMvc:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority
        .SimpleGrantedAuthority;

mvc.perform(get("/orders/order-1")
        .with(jwt()
                .jwt(token -> token.subject("alice"))
                .authorities(
                        new SimpleGrantedAuthority("ROLE_CUSTOMER"))))
        .andExpect(status().isOk());
```

This **replaces how authentication is supplied** in a test whose classpath includes Spring Security OAuth2 Resource Server/JWT components and whose policy checks `ROLE_CUSTOMER` as in the example. If the real policy checks `SCOPE_orders.read`, update both the mocked authority **and** the security rule.

**Important:** `.with(jwt())` does not issue real signed JWTs, contact an identity provider, or verify `JwtDecoder` operation. It is convenient for testing **authorization once a `JwtAuthenticationToken` exists**.

To test real bearer-token authentication:

- Include the resource server filter chain and matching decoder/test keys in an integration test.
- Send `Authorization: Bearer ...` with valid and invalid tokens to the server/test context.
- Test missing tokens, expired tokens, invalid signatures, issuer/audience, and claim mapping per production configuration.
- Never log real tokens or commit secrets/private keys into lessons or public test fixtures.

Do not mix both `httpBasic` and JWT configuration into one example treating it as representative of every environment. Choose **one real security mode from your project** and build matching tests.

## 19. `RANDOM_PORT`: Test Context Does Not Travel Across HTTP Requests

`@WithMockUser` and `@WithSecurityContext` populate SecurityContext on the **test thread**. When using:

```java
@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
```

HTTP requests travel over the network to the embedded server and run on a **different server thread**. The client/test thread's SecurityContext **does not appear automatically on the server thread**.

To test real authentication, send credentials/tokens via the HTTP protocol. Variant example with an **HTTP Basic test user**:

```java
// src/test/java/com/acme/shop/orders/OrdersRealHttpSecurityTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.catalog.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(OrdersRealHttpSecurityTests.TestUsers.class)
class OrdersRealHttpSecurityTests {

    @Autowired
    TestRestTemplate http;

    @MockitoBean
    StockAvailability catalog;

    @TestConfiguration(proxyBeanMethods = false)
    static class TestUsers {

        @Bean
        UserDetailsService testUserDetailsService() {
            return new InMemoryUserDetailsManager(
                    User.withUsername("alice")
                            .password("{noop}test-password")
                            .roles("CUSTOMER")
                            .build());
        }
    }

    @Test
    void missingCredentialsAreRejected() {
        var response = http.getForEntity(
                "/orders/order-1", String.class);
        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void realBasicHeaderAuthenticatesRequest() {
        var response = http
                .withBasicAuth("alice", "test-password")
                .getForEntity("/orders/order-1", String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody())
                .contains("order-1");
    }
}
```

`{noop}` is used only in a **test-only in-memory user store** to keep the example concise. Production must use proper password encoding and authentication providers; never put plaintext passwords in real deployment code.

In this variant, `TestRestTemplate.withBasicAuth(...)` sends a real HTTP Basic header on the request so the server filter chain performs authentication. Tests can continue checking wrong passwords, users missing roles, CSRF on HTTP POST, and session policies per real requirements.

**Do not put `@WithMockUser` on a `RANDOM_PORT` test** assuming it replaces the HTTP Basic header. They are completely different mechanisms.

## 20. Spring Security in MVC Slice and Module Tests

| Test | Bootstrapped Infrastructure | Common Identity | What It Protects |
| --- | --- | --- | --- |
| `OrderController` unit test with `new` | No Spring MVC/Security filters | Mock principal passed directly | Data mapping logic inside controller |
| `@WebMvcTest(OrderController.class)` | MVC slice, may include security filters | `@WithMockUser` or `user()` | Mapping, validation, web-layer authorization |
| `@ApplicationModuleTest` + `MockMvc` | Web + application service in module; security config in scope | `@WithMockUser`, `user()`, `csrf()` | Web and service/method security inside the module |
| `@ApplicationModuleTest(RANDOM_PORT)` | Module + embedded HTTP server | Real HTTP Basic, cookie, bearer token on request | Authentication and HTTP exchange over server |
| Full integration/E2E | Modules plus real/simulated external systems | Environment-matching login/token | End-to-end security/integration chain |

With `@WebMvcTest`, the `OrderApplication` service is usually **mocked**, so tests do not execute `@PreAuthorize` on the real `DefaultOrderApplication`. With `@ApplicationModuleTest`, the real module service runs, allowing method security verification when enabled.

### Be Careful with `@AutoConfigureMockMvc(addFilters = false)`

```java
// DANGEROUS CONFIG if the goal is testing security:
@AutoConfigureMockMvc(addFilters = false)
```

This disables Servlet filters on `MockMvc`. Controller tests can return 200/201 even without authentication, authorization, or CSRF. Use it **only when deliberately testing a controller outside security** with a **separate security test suite** guarding the filter chain.

If 403 tests feel "hard to get passing," disabling filters is **not how you fix authorization bugs**. Check roles, authorities, principals, CSRF, and the real `SecurityFilterChain` first.

## 21. Common Pitfalls When Verifying Security Context

### A. Using Only `@WithMockUser` While Production Uses JWT

`@WithMockUser` typically produces `UsernamePasswordAuthenticationToken`. In production, code may expect `JwtAuthenticationToken` with subject/scopes.

**Consequence:** Tests pass yet the controller/service mis-casts the principal or fails to map JWT authorities.

**Resolution:** Test authorization with the production authentication type; use `jwt()` for policy tests, plus decoder/filter integration tests for real tokens.

### B. Security Configuration Lives Outside the Module Under Test

For instance, `SecurityConfiguration` resides in a `platform-security` module while `orders` runs in `STANDALONE`.

**Consequence:** Tests fall back to default chains or incomplete config, diverging from production.

**Resolution:** Check which policy is actually imported/scanned; bring the right configuration into test scope deliberately, or add a full-context security integration test.

### C. Forgetting `@EnableMethodSecurity`

`@PreAuthorize` is placed on the service, yet interceptors aren't enabled.

**Consequence:** HTTP filters may still block wrong roles, but application service calls from jobs/batches lose method-boundary protection.

**Resolution:** Enable method security, test calling the service via Spring proxy with `@WithMockUser(roles="VIEWER")`, and expect `AccessDeniedException`.

### D. 403 from CSRF Mistaken for Missing Role

User has `ROLE_CUSTOMER`, yet POST lacks CSRF.

**Consequence:** Test fails with 403, making the author think `@WithMockUser` didn't work.

**Resolution:** Check request type, CSRF policy, and apply `.with(csrf())` in applicable tests.

### E. Principal Has the Wrong Type or Fields

Controller uses `@AuthenticationPrincipal ShopPrincipal`, while `@WithMockUser` provides Spring Security `User`.

**Consequence:** Principal isn't resolved/cast as expected.

**Resolution:** Use `@WithUserDetails` or custom `@WithSecurityContext` creating the right principal.

### F. Using `@Transactional` Tests to Infer Server Authentication

Test-managed transactions and SecurityContext are **two different mechanisms**. Under `RANDOM_PORT`, neither client-thread transactions nor client-thread security contexts **travel over HTTP requests** to the server thread.

**Resolution:** Send credentials/tokens on HTTP requests, manage database cleanup, and verify commits/rollbacks separately.

## 22. Quick Diagnostic Table

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| Anonymous GET returns 200 | Security filter didn't run, endpoint permitted, or another chain matched | Inspect `SecurityFilterChain` and `addFilters` |
| Anonymous GET returns 403 instead of 401 | Entry point/filter config differs from example | Check exception translation and authentication entry point |
| GET with `@WithMockUser(CUSTOMER)` still returns 403 | Authority/role mapping differs, wrong request/chain config | Compare `ROLE_CUSTOMER` against `hasRole` policy |
| POST with user still returns 403 | Missing or invalid CSRF token | Use `.with(csrf())` when CSRF is enabled |
| `@WithMockUser` passes yet user doesn't exist | Annotation mocks user without calling identity store | Add authentication provider/login integration tests |
| Service `@PreAuthorize` test doesn't block | Method security disabled or call bypasses proxy | Check `@EnableMethodSecurity`, injection, and bean |
| `@WithUserDetails("alice")` fails | Missing `UserDetailsService` or user | Provide test user store in appropriate scope |
| Custom principal cast fails | Test supplies different principal type than production | Build custom SecurityContext or mock Jwt authentication |
| `jwt()` test passes yet bad tokens enter production | Decoder/signature/issuer untested | Add full authentication integration tests |
| `RANDOM_PORT` with `@WithMockUser` still 401 | Test-thread context doesn't cross HTTP | Send HTTP Basic/bearer/cookie on the request |
| JWT scope test lacks permission | Policy uses `SCOPE_...` while mock only sets roles | Declare proper authorities and claim conversion |
| `NoSuchBeanDefinitionException: StockAvailability` | External module excluded in `STANDALONE` | Use `@MockitoBean` at the API boundary |
| Spring Modulith test uses wrong security policy | Security config sits outside module scope | Check bean configs, `@Import`, or full-context tests |
| Another customer's data returns 200 | Missing object ownership/tenant check | Add cross-user tests and fix use-case/repository queries |
| HTTP tests pass while module dependencies are invalid | HTTP behavior doesn't verify static architecture | Run `ApplicationModules.verify()` |

### Ordered Debugging Workflow

1. **Confirm module:** Is the test bootstrapping `orders` or another scope?
2. **Confirm policy:** Which `SecurityFilterChain` is in context, and which request matchers apply?
3. **Confirm identity:** Anonymous, `WithMockUser`, `user()`, custom principal, or JWT?
4. **Confirm authorities:** Does `ROLE_CUSTOMER` match `hasRole("CUSTOMER")`, or does the policy expect `SCOPE_...`?
5. **Confirm CSRF:** Does a state-changing request require a token?
6. **Confirm enforcement layer:** Blocked by filter or rejected by method security? Check matching assertions/logs.
7. **Confirm ownership:** Did you test that a valid user cannot read another user's data?
8. **Confirm boundaries:** Run `verify()` and DB/event/transaction tests if the use case has side effects.

When investigating, you can enable logging **in tests**:

```properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

Never casually enable logs containing credentials, authorization headers, tokens, or sensitive customer data in CI/production.

## 23. CI Quality Gate: Security Is an Independent Verification Layer

A passing security test still does not protect every boundary:

| Test | Question Answered |
| --- | --- |
| `ApplicationModules.verify()` | Does `orders` reference only `catalog`'s public API? |
| `@ApplicationModuleTest` + MockMvc | Do security filters, web adapter, and real module service work together? |
| Anonymous/role/CSRF tests | Do 401/403/200/201 appear per expected policy? |
| Object ownership tests | Are users with the same role blocked from reading others' orders? |
| Method security tests | Does `@PreAuthorize` protect use cases even outside HTTP? |
| Authentication integration tests | Do password providers, sessions, or JWT decoders validate real credentials/tokens? |
| Database/transaction tests | Do side effects commit/roll back properly and stay scoped to the right tenant? |
| Event tests | Do events/listeners preserve authorization policies and behave properly asynchronously? |

Place an independent architecture quality gate:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void boundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Run JUnit via Gradle:

```bash
./gradlew test
```

Or Maven:

```bash
./mvnw test
```

If resource-server, database, or event integration tests live in separate tasks/profiles, CI must run those required groups too. Never let a `SecurityFilterChain` change pass through only unit tests that lack the filter chain.

### Regressions to Block

Suppose a developer accidentally changes:

```java
// Bad policy: exposing sensitive endpoint publicly
// .requestMatchers(HttpMethod.GET, "/orders/**").permitAll()
```

Then `anonymousUserCannotReadOrders()` must fail. If changed to:

```java
// Bad policy: allowing any authenticated user to read orders
// .requestMatchers(HttpMethod.GET, "/orders/**").authenticated()
```

`wrongRoleCannotReadOrders()` must fail. If object ownership is removed, `customerCannotReadAnotherCustomersOrder()` will fail. If method security is disabled, calling the service directly with `VIEWER` must fail.

That is why **negative** security cases are especially valuable: tests checking only that a valid customer gets 200 cannot detect an overly permissive policy.

## 24. Hands-On Exercise

**Scenario:** The `orders` module exposes `GET /orders/{id}` and `POST /orders`. The team wants to ensure requests execute only with matching identity, role, and CSRF, and that one user cannot view another user's orders.

**Tasks:**

1. Create `ShopApplication` and the `orders` and `catalog` modules per section 2.
2. Create `OrderApplication`, `OrderView`, `DefaultOrderApplication`, `OrderController`, and `StockAvailability` as shown. Use fixture data `order-1` owned by `alice` and `order-2` owned by `bob`.
3. Place `OrdersSecurityConfiguration` in `orders`, requiring role `CUSTOMER` for GET/POST, enabling HTTP Basic and `@EnableMethodSecurity`, and keeping CSRF enabled.
4. Create `OrdersSecurityModuleTests` with `@ApplicationModuleTest`, `@AutoConfigureMockMvc`, and `@MockitoBean StockAvailability`.
5. Verify anonymous GET returns **401**, GET as `alice` with `CUSTOMER` returns **200**, and GET as `alice` with only `VIEWER` returns **403**.
6. Verify `bob` with the same role cannot read `alice`'s `order-1`; explain why the test expects **404** under the example policy.
7. Verify POST as `CUSTOMER` without CSRF returns **403**; add `.with(csrf())`, stub inventory, and verify **201**; use an invalid token to verify **403**.
8. Replace `@WithMockUser` with `.with(user("alice").roles("CUSTOMER"))` on a single request; compare method-level vs. per-request identity scope.
9. Write `OrdersMethodSecurityTests` with `@WithMockUser(roles="VIEWER")`, invoke `OrderApplication` via Spring proxy, and assert `AccessDeniedException`. On a practice branch, disable `@EnableMethodSecurity` to see the test catch the regression, then restore it.
10. If the app uses a custom principal, build a `@WithSecurityContext` factory or test `@WithUserDetails` against an appropriate identity store. If using JWT, try `jwt()` and note explicitly that it **does not** test token signatures.
11. Create a `RANDOM_PORT` test using test-only HTTP Basic credentials, confirming `@WithMockUser` does not automatically authenticate requests running on the server thread.
12. Run `ApplicationModules.of(ShopApplication.class).verify()` alongside web security tests. If the module has database, tenant ownership, or event-driven side effects, add integration tests confirming they aren't bypassed by authorization errors.

**Completion criteria:**

- Distinguish `Authentication`, `SecurityContext`, roles/authorities, and object ownership.
- Properly test 401, 403, 200, 201, and CSRF paths without disabling the filter chain.
- Explain differences among `@WithMockUser`, `user()`, `@WithUserDetails`, `@WithSecurityContext`, and JWT test support.
- Verify method security on Spring-managed services, not only HTTP routes.
- Know why test-thread context does not replace HTTP request credentials under `RANDOM_PORT`.
- Maintain CI quality gates for security policy, module boundaries, and business behavior.

## 25. Self-Check Questions

1. What is the difference between authentication, authorization, and object ownership?
2. Which authority does `@WithMockUser(roles = "CUSTOMER")` create? Does it invoke a real authentication provider?
3. Why can a POST with the right role still return 403?
4. How do `.with(user("alice"))` and `@WithMockUser(username = "alice")` differ in application scope?
5. In a `STANDALONE` test, why might security configuration in another module not be bootstrapped?
6. Why is testing HTTP 403 alone insufficient to prove `@PreAuthorize` is active on the application service?
7. Why can user `bob` with `ROLE_CUSTOMER` still not view `alice`'s `order-1`?
8. When should you use `@WithUserDetails` instead of `@WithMockUser`? When is `@WithSecurityContext` needed?
9. Does `jwt()` verify the signature, issuer, and expiration of a real access token?
10. Why doesn't `@WithMockUser` on a `RANDOM_PORT` test automatically pass identity to the HTTP server?
11. What risk does `@AutoConfigureMockMvc(addFilters = false)` pose to security regression tests?
12. Why must `ApplicationModules.verify()`, security tests, and database/event tests still run together?

## Summary

**Authentication and security context in tests** require verifying **identity**, **access permissions**, and **context propagation** between the web adapter and application service. In Spring Modulith, use `@ApplicationModuleTest(STANDALONE)` and `@AutoConfigureMockMvc` to run security filters, controllers, and real module services while mocking other modules' APIs with `@MockitoBean`. Use `@WithMockUser`, `@WithAnonymousUser`, and `.with(user(...))` for 401/403/200 scenarios; use `.with(csrf())` when requests require CSRF; verify `@PreAuthorize` on services via Spring proxies. For custom principals or JWT, build the matching SecurityContext/Authentication and remember that **mocked identities do not validate real credentials**. Under `RANDOM_PORT`, authenticate via **HTTP request** headers/cookies/tokens rather than relying on the test-thread SecurityContext. Combine these tests with `ApplicationModules.verify()`, event tests, database tests, and integration tests in CI to prevent both **invalid architectural dependencies** and **security regressions**.

### References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Running a Test as a User in MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — CSRF Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
- [Spring Security — JWT Testing in MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — `@WithMockUser` API](https://docs.spring.io/spring-security/site/docs/6.4.5/api/org/springframework/security/test/context/support/WithMockUser.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
