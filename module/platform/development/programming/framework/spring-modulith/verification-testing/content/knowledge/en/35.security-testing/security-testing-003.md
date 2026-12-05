# Security Context in Web or Event Tests

## 1. Identify the boundaries to verify

In Spring Modulith, an authenticated HTTP call may pass through a controller, invoke a public module API, and then publish an `ApplicationEvent` to another listener. **The security context of an HTTP request** and **the execution context of an event listener** are not inherently the same thing, especially when events are processed asynchronously, after transaction commit, or via a broker.

This lesson belongs to the **Security testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module's goal is to verify boundaries with `ApplicationModules.verify()` and module dependency rules; and to practice `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. Here the focus is specifically on: **who is the principal when calling a module API and when handling an event, and which tests prove it?**

Three invariants to protect:

1. **HTTP → public module API:** only a principal with sufficient authority may trigger the command; without permission, no business event is emitted.
2. **Module API → synchronous event:** the event records `actorId` obtained from the identity **authenticated at the command boundary**, never trusting caller-supplied fields.
3. **Async/event/broker:** listeners must not treat `SecurityContextHolder` as proof that the original user is still present; when crossing trust boundaries, explicit identity and authorization policies are required.

```mermaid
flowchart LR
    HTTP["HTTP request<br/>Authentication"] --> FILTER["Spring Security filter chain"]
    FILTER --> API["orders.OrderCommands"]
    API --> METHOD["@PreAuthorize"]
    METHOD --> EVENT["OrderPlaced(orderId, actorId)"]
    EVENT --> LISTENER["@EventListener audit"]
    LISTENER --> SINK["Audit sink"]
    ASYNC["Async / broker listener"] -.->|"Does not keep HTTP context by default"| LISTENER
```

**Distinguishing evidence:** `@WithMockUser` or MockMvc `user()` tests policy with a test authentication, **not** real JWT signatures or credentials. `@ApplicationModuleTest` tests Spring events and beans within a module, **without automatically running the HTTP filter chain**. `ApplicationModules.verify()` checks package dependencies, **without reading principals**.

## 2. Where is SecurityContext established and what is its scope?

`SecurityContextHolder.getContext().getAuthentication()` is how Spring Security code reads the current thread's authentication. With the default strategy, the holder uses a **ThreadLocal**: context is bound to the thread and is not automatically copied safely across executors, brokers, or JVMs.

| Execution path | Where does context come from? | What tests must clarify |
| --- | --- | --- |
| HTTP request via Spring Security | Filter chain authenticates/sets authentication and manages lifecycle | Status, authority, principal in controller and service |
| Service unit test using `new` | No Spring Test context creating authentication | Must set mock context manually if code depends on it; does not test AOP |
| `@ApplicationModuleTest` with `@WithMockUser` | Spring Security Test creates test authentication | Method security and event behavior via Spring beans |
| Synchronous `@EventListener` | Usually runs on publisher thread under default sync multicaster | Context may be readable **at that point**; do not treat as a transport contract |
| `@Async` / executor thread | Does not reliably inherit context by default | Needs **intentional** propagation or trusted actor metadata in the event |
| `@TransactionalEventListener(AFTER_COMMIT)` | Depends on callback timing, transaction, and executor | Do not assume context remains, nor that the listener runs if tests roll back |
| Kafka/RabbitMQ consumer | Message-processing thread/process, not the original HTTP request | Verify message/service identity and enforce separate authorization |

A common mistake is calling `SecurityContextHolder.getContext()` inside a background listener and **treating null as a fully privileged internal user**. That is fail-open. Conversely, a synchronous listener seeing Alice in a test does not prove the same listener will see Alice once switched to `@Async`.

**Design goal:** enforce permission checks before publishing events; attach minimal audit metadata to the event taken from a **trusted source**, without turning `actorId` in the payload into a fresh execution privilege.

## 3. Architecture for the end-to-end example: web → module API → event

We use an illustrative application with an `orders` module:

```text
com.example.shop
├── ShopApplication.java
└── orders
    ├── OrderCommands.java             # Public module API
    ├── OrderPlaced.java               # Published event
    └── internal
        ├── OrderCommandService.java
        ├── OrderHttpController.java
        ├── OrdersSecurityConfiguration.java
        ├── OrderAuditListener.java
        ├── OrderAuditSink.java
        └── LoggingOrderAuditSink.java
```

**Business rule for this lesson:** only principals with the `orders:write` authority may invoke `place(orderId)`. The service **does not accept actorId from the HTTP body**; it reads the principal established by Spring Security, then publishes `OrderPlaced(orderId, actorId)`. The listener handles the event and forwards it to an audit sink.

```mermaid
sequenceDiagram
    participant Test as MockMvc test
    participant Filter as Security filter chain
    participant Controller as OrderHttpController
    participant Api as OrderCommands proxy
    participant Bus as Spring event bus
    participant Listener as OrderAuditListener
    participant Audit as OrderAuditSink
    Test->>Filter: POST /api/orders/{id}/place + test principal
    Filter->>Controller: SecurityContext=alice
    Controller->>Api: place(orderId)
    Api->>Api: @PreAuthorize orders:write
    Api->>Bus: OrderPlaced(orderId, actorId=alice)
    Bus->>Listener: synchronous @EventListener
    Listener->>Audit: append(orderId, alice)
    Controller-->>Test: 202 Accepted
```

The example uses a **synchronous listener** so the test has a deterministic completion point. The audit sink is replaced with Mockito in the integration test: the test proves the **HTTP filter → module API → event listener → audit port** path, not that a database audit record committed. If persistence is needed, use a dedicated database integration test.

### Public API and event

```java
// src/main/java/com/example/shop/orders/OrderCommands.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    void place(UUID orderId);
}
```

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String actorId
) {
}
```

`actorId` here serves solely for **audit attribution**, not as a bearer token, password, or proof allowing an external consumer to grant itself permissions. In a real application, the event might also carry an `eventId`, timestamp, and correlation ID as appropriate.

## 4. Implementation: reading the trusted principal at the command boundary

Service implementing the public module API:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderCommandService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
class OrderCommandService implements OrderCommands {

    private final ApplicationEventPublisher events;

    OrderCommandService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Override
    @PreAuthorize(
        "isAuthenticated() and hasAuthority('orders:write')"
    )
    public void place(UUID orderId) {
        if (orderId == null) {
            throw new IllegalArgumentException("orderId required");
        }

        Authentication authentication =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        String actorId = authentication.getName();

        events.publishEvent(new OrderPlaced(orderId, actorId));
    }
}
```

**Why put `@PreAuthorize` on the service API?** HTTP requests go through the filter chain first, yet other modules can also invoke `OrderCommands` via dependency injection. Method security protects the shared Java boundary rather than just a single controller.

**Key verification points:**

- You must call the **Spring-managed `OrderCommands` bean/proxy**, not instantiate the service with `new`; otherwise method-security AOP will not run.
- `@EnableMethodSecurity` must actually be present in both test and production contexts.
- `authentication.getName()` is only read after a policy requiring proper authentication; never use a client-supplied actor ID.
- If the application requires deduplication, ownership, or tenant restrictions, enforce those business/DB policies at the command boundary as well. This lesson focuses on **context identity and write authority**.

### HTTP controller and method-security configuration

```java
// src/main/java/com/example/shop/orders/internal/
// OrderHttpController.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderHttpController {

    private final OrderCommands commands;

    OrderHttpController(OrderCommands commands) {
        this.commands = commands;
    }

    @PostMapping("/{orderId}/place")
    public ResponseEntity<Void> place(@PathVariable UUID orderId) {
        commands.place(orderId);
        return ResponseEntity.accepted().build();
    }
}
```

```java
// src/main/java/com/example/shop/orders/internal/
// OrdersSecurityConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method
        .configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

This is an **illustrative configuration** for the sample app: HTTP Basic provides an entry point so tests distinguish anonymous (401) from authenticated without authority (403); tests do not send real passwords. For a production OAuth2 resource server/JWT setup, configure the filter chain and `JwtAuthenticationConverter` per the real design and **separately test** claim mapping, signature, issuer, audience, and expiry.

Because HTTP `POST` is subject to CSRF protection in configurations like the one above, the MockMvc test below always includes `csrf()`. If production is a stateless bearer API with a different CSRF policy, test according to the real policy instead of copying this configuration verbatim.

## 5. Event listener and audit port: do not re-authenticate from events

Internal audit port:

```java
// src/main/java/com/example/shop/orders/internal/OrderAuditSink.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface OrderAuditSink {
    void append(UUID orderId, String actorId);
}
```

Synchronous listener:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderAuditListener.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    private final OrderAuditSink audit;

    OrderAuditListener(OrderAuditSink audit) {
        this.audit = audit;
    }

    @EventListener
    public void on(OrderPlaced event) {
        audit.append(event.orderId(), event.actorId());
    }
}
```

A minimal adapter for the sample environment:

```java
// src/main/java/com/example/shop/orders/internal/
// LoggingOrderAuditSink.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
class LoggingOrderAuditSink implements OrderAuditSink {

    private static final Logger LOG =
            LoggerFactory.getLogger(LoggingOrderAuditSink.class);

    @Override
    public void append(UUID orderId, String actorId) {
        LOG.info("Order audit: orderId={} actorId={}",
                orderId, actorId);
    }
}
```

In production, an audit sink might write to a database and require transactions, retention, and access controls; logging in this example **is not durable audit evidence**. The test will replace the sink with `@MockitoBean` to observe inputs without opening external connections.

**Trust boundary:** `OrderAuditListener` uses `actorId` as metadata to record an action **already authorized at the command boundary**. If anyone can directly call `ApplicationEventPublisher.publishEvent(new OrderPlaced(..., "admin"))`, the listener still receives the event; therefore **never treat `actorId` inside an event as authentication or authorization to pay/act**. Subscribers mutating critical state must enforce independent trust and authorization policies.

## 6. End-to-end example: MockMvc → public API → event listener

This is an integration test spanning the in-process path from sections 3–5. It runs the Spring Boot context, Spring Security filters, method-security interceptor, event bus, and real listener; only the **audit sink** is mocked.

```java
// src/test/java/com/example/shop/orders/internal/
// OrderWebEventSecurityIT.java
package com.example.shop.orders.internal;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderWebEventSecurityIT {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderAuditSink audit;

    @Test
    void authenticatedWriterPublishesEventWithTrustedActor()
            throws Exception {
        UUID orderId = UUID.randomUUID();

        mvc.perform(
                post("/api/orders/{orderId}/place", orderId)
                        .with(user("alice").authorities(
                                new SimpleGrantedAuthority(
                                        "orders:write"
                                )))
                        .with(csrf())
        ).andExpect(status().isAccepted());

        verify(audit).append(orderId, "alice");
    }

    @Test
    void authenticatedReaderDoesNotPublishEvent()
            throws Exception {
        UUID orderId = UUID.randomUUID();

        mvc.perform(
                post("/api/orders/{orderId}/place", orderId)
                        .with(user("bob").authorities(
                                new SimpleGrantedAuthority(
                                        "orders:read"
                                )))
                        .with(csrf())
        ).andExpect(status().isForbidden());

        verifyNoInteractions(audit);
    }

    @Test
    void anonymousRequestCannotReachBusinessCommand()
            throws Exception {
        UUID orderId = UUID.randomUUID();

        mvc.perform(
                post("/api/orders/{orderId}/place", orderId)
                        .with(anonymous())
                        .with(csrf())
        ).andExpect(status().isUnauthorized());

        verifyNoInteractions(audit);
    }
}
```

**Prerequisites for the example to run:**

- Java/Spring Boot with Spring Security, `spring-security-test`, Spring Modulith dependencies, and Spring Framework 6.2+ Mockito Test Bean Override.
- `ShopApplication` uses `@SpringBootApplication` in `com.example.shop` with package scanning covering `orders.internal`; `OrdersSecurityConfiguration` is registered.
- `OrderCommandService` is injected through a Spring proxy. `OrderAuditListener` executes synchronously under the default multicaster; `@Async` is not enabled.
- `OrderAuditSink` has the production implementation `LoggingOrderAuditSink` and is replaced with a mock for tests. `@MockitoBean` resets mocks between test methods by default; if you customize the reset policy, manage state explicitly.
- This lesson requires no DB or Kafka broker; **end-to-end here means the full HTTP → application event → audit port path within a single process**, not end-to-end to a database or external provider.

**Three independent pieces of evidence:**

| Case | HTTP | Event side effect | Conclusion |
| --- | --- | --- | --- |
| Alice has `orders:write` | 202 | Audit receives exact `actorId=alice` | Context is attached to command; event carries trusted actor |
| Bob only has `orders:read` | 403 | Audit is **not called** | Method security denies and emits no event |
| Anonymous | 401 | Audit is **not called** | Filter chain blocks before business command |

Do not assert only HTTP status: an implementation could return 403 **after** already publishing an event if the policy is misplaced. `verifyNoInteractions(audit)` catches unwanted side effects on synchronous listeners.

**Limitation:** Spring Security Test's `user(...)` **does not validate HTTP Basic passwords or real JWT signatures**. It attaches a test principal to the MockMvc request to verify security rules and wiring.

## 7. Module event test: `@WithMockUser` + `@ApplicationModuleTest` + `Scenario`

When you only need to test the public module API and event behavior, without the HTTP controller or filter chain, module tests can be leaner.

```java
// src/test/java/com/example/shop/orders/internal/
// OrderModuleSecurityTests.java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@Import(OrdersSecurityConfiguration.class)
class OrderModuleSecurityTests {

    @Autowired
    OrderCommands commands;

    @MockitoBean
    OrderAuditSink audit;

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "orders:write"
    )
    void commandEmitsEventAttributedToCurrentPrincipal(
            Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> commands.place(orderId))
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event ->
                        event.orderId().equals(orderId)
                                && event.actorId().equals("alice"))
                .toArrive();

        verify(audit).append(orderId, "alice");
    }

    @Test
    @WithMockUser(
        username = "bob",
        authorities = "orders:read"
    )
    void unauthorizedCommandDoesNotReachListener() {
        UUID orderId = UUID.randomUUID();

        assertThrows(AccessDeniedException.class,
                () -> commands.place(orderId));

        verifyNoInteractions(audit);
    }
}
```

**Meaning:**

- `@ApplicationModuleTest` bootstraps only the relevant module scope; `@Import` ensures the example's method security config is included in the test context when needed.
- `@WithMockUser` establishes a test authentication for the test flow, requiring no valid password or token.
- `Scenario.stimulate(...)` **calls the real public API**, then waits for an `OrderPlaced` **emitted by the use case**; it does not manually publish `OrderPlaced` and "re-observe the test's own input."
- `verify(audit)` proves the listener is registered and receives the exact actor ID in the synchronous configuration.
- Bob's test protects method-security enforcement. If `@EnableMethodSecurity` or `@PreAuthorize` is removed, the deny test must fail.

**Difference from web tests:** this test does not check HTTP authentication filters, 401/403 status codes, or CSRF. Conversely, the HTTP test in section 6 tests the real controller and filter chain without pulling external modules into the test.

## 8. Async events and brokers: do not borrow the HTTP SecurityContext

A seemingly minor change can break assumptions:

```java
@Async
@EventListener
public void on(OrderPlaced event) {
    Authentication current = SecurityContextHolder
            .getContext().getAuthentication();

    // current is NOT guaranteed to be Alice on the worker thread.
}
```

With `@Async` (when the application has enabled `@EnableAsync` and the listener actually runs on an executor), the listener typically runs on a different thread pool. `SecurityContextHolder` is ThreadLocal by default, so HTTP authentication **is not automatically guaranteed** on worker threads. Without `@EnableAsync` or matching proxy configuration, adding the annotation alone might not even make the call asynchronous; tests must verify the real execution path.

If the listener **only needs attribution for auditing**, use `event.actorId()` created by the command from trusted authentication as in section 4; no context propagation is needed.

If an async task **truly must act on behalf of a user**, design intentional context transfer—for example using `DelegatingSecurityContextAsyncTaskExecutor` for the specific executor—and test cleanup. However:

- Do not assume an executor wrapper automatically applies to every `@Async` unless the exact executor in use is configured.
- Do not use propagation to bypass the task's permission checks; permissions may have changed since the event was sent.
- Never store a `SecurityContext` or bearer token in persistent events or send it over Kafka just so a listener has permissions.
- Across Kafka/RabbitMQ or separate processes, a message **is not authentication**. Define a separate trust boundary (service identity, signed/trusted message metadata, permissions/ownership lookups).

```mermaid
flowchart TD
    HTTP["HTTP thread: Alice SecurityContext"] --> API["OrderCommands.place"]
    API --> EVENT["OrderPlaced(actorId=alice)"]
    EVENT --> SYNC["Synchronous @EventListener"]
    EVENT --> ASYNC["@Async worker / broker consumer"]
    SYNC -->|"Same thread under default config"| CTX["May see Alice at handling time"]
    ASYNC -->|"Different thread/process"| NOCTX["No Alice SecurityContext by default"]
    NOCTX --> POLICY["Separate trusted identity / policy"]
```

### Testing properly when refactoring from sync to async

If switching `OrderAuditListener` to `@Async`, **do not keep an immediate `verify(audit).append(...)` assertion** and patch it with `Thread.sleep(...)`. Use `verify(audit, timeout(...))`, Awaitility, or `Scenario` with a bounded deadline, and if business rules require thread context guarantees, test them explicitly with a real executor.

**Special trap:** `actorId` in an event is **metadata**, not proof that the event sender had permission. A test calling `events.publishEvent(new OrderPlaced(..., "admin"))` and seeing audit receive "admin" **is not an authorization test**. Authorization tests must call **`OrderCommands.place(...)` under a specific principal**, as in sections 6–7.

## 9. Security context lifecycle, transactions, and test data

### Context must not leak between tests

`@WithMockUser` is managed by Spring Security Test within the test lifecycle, and `SecurityContext` is cleared by the framework's listener. Whenever a test sets context manually, cleanup is mandatory:

```java
import org.springframework.security.core.context.SecurityContextHolder;

try {
    // If a test genuinely needs to set Authentication manually:
    // SecurityContextHolder.getContext().setAuthentication(testAuth);
    // Trigger the code under test.
} finally {
    SecurityContextHolder.clearContext();
}
```

`testAuth` is a test-created authentication, not a production credential. Prefer Spring Security Test's `@WithMockUser`, `user()`, or `jwt()` to avoid manual context lifecycles when unnecessary.

With MockMvc requests, **do not inspect the principal by reading `SecurityContextHolder` on the test thread after the request completes**: the filter chain may have properly cleared the request context by design. Assert data recorded at the boundary during the request/event or use a controlled test-specific probe.

### `@TransactionalEventListener` changes observation timing

If a listener switches from `@EventListener` to `@TransactionalEventListener(phase = AFTER_COMMIT)`, a `@Transactional` test that rolls back may **never trigger the AFTER_COMMIT listener**. In that case:

1. Use a real service that runs a transaction and commits according to policy.
2. Wait for a completion signal with a bounded timeout.
3. Do not assume callbacks preserve user context when dispatched to another executor/callback.
4. Verify no event side effects occur when a DB transaction rolls back, if that is a business invariant.
5. Never use direct event publishing in tests merely as a substitute for verifying transactions.

Distinguish **event tests**, **transaction tests**, and **broker integration tests**. A synchronous listener may pass while after-commit publication or Kafka consumers operate under a different context.

### Data and identity must be isolated

Generate a fresh `orderId` per test and reset mocks between tests. When a DB is needed, use an appropriate test database, schema, or transaction; query by the exact `orderId`. Never accidentally observe another test's audit records or share one global principal across the entire test suite.

## 10. Verification matrix and common pitfalls

| Scenario | How to trigger | Expectations to assert | Common pitfall |
| --- | --- | --- | --- |
| Valid writer | MockMvc `user("alice")` + `orders:write` | 202; audit event with actor Alice | Asserting only status, not the event |
| Missing authority | MockMvc `user("bob")` + `orders:read` | 403; no audit | Method security disabled so event still fires |
| Anonymous | MockMvc `anonymous()` | 401; no audit | Test skips the filter chain |
| Valid module command | `@WithMockUser` + `Scenario.stimulate(...)` | Event has matching orderId/actorId | Test publishes the input event itself |
| Blocked module command | `@WithMockUser` missing authority | `AccessDeniedException`; no event | Instantiating bean with `new`, bypassing AOP |
| Synchronous listener | Default event bus | Audit receives actor from event | Treating SecurityContext as a durable contract |
| `@Async` listener | Real executor | Accurate actor metadata or intentional propagation | Assuming ThreadLocal is preserved |
| Kafka/RabbitMQ consumer | Message broker fixture | Separate identity/trust policy | Trusting payload `actorId` as a principal |
| AFTER_COMMIT transaction | Real commit | Side effect appears after commit | Test rolls back and waits forever |
| HTTP JWT | Matching filter/decoder test | Claim mapping, signature/issuer/expiry pass | Mistaking `jwt()` test principal for crypto verification |
| Test isolation | Fresh principal and ID | No state reused from prior tests | Leaked SecurityContext or mock interactions |
| Architecture | `ApplicationModules.verify()` | No forbidden dependencies | Assuming `verify()` checks authentication |

### Key anti-patterns to block

**1. Testing only the listener with `publishEvent` and claiming auth is tested.**

```java
events.publishEvent(
        new OrderPlaced(orderId, "admin")
);
```

This is test-fabricated data that bypasses `OrderCommands.place` and `@PreAuthorize`. It can only help test the listener contract; **it does not prove the event source was authorized**.

**2. Using `@WithMockUser(roles = "ADMIN")` for `hasAuthority('orders:write')` and expecting allow.**

`roles` generates authorities with a `ROLE_` prefix by default; for an `orders:write` policy, use `authorities = "orders:write"` or design an explicit mapping.

**3. Using `new OrderCommandService(...)` to test `@PreAuthorize`.**

The test bypasses the Spring proxy, so the annotation may not be enforced. Use `@Autowired OrderCommands` from the test context.

**4. Async listeners relying on the old request context.**

ThreadLocal propagation across thread pools cannot be assumed; put attribution into the event and test the specific task's policy when needed.

**5. Claiming `@WithMockUser` or `jwt()` tested JWT signatures.**

Both construct test authentications; to test JWT cryptography, use a `JwtDecoder`/JWKS fixture with test keys, never real signing keys.

## 11. Pre-merge checklist and quality gates

A quality gate for this lesson's scope should include:

- **Security filter chain:** web tests run through `MockMvc` with security filters enabled; distinguishing 202/403/401 per policy.
- **Method security:** `@EnableMethodSecurity` is present; `OrderCommands` bean is invoked through the Spring proxy, never `new` for annotation checks.
- **Test principals:** use `spring-security-test`'s `user()`/`@WithMockUser`/`jwt()`; never use real credentials.
- **Identity capture:** `actorId` is captured at the command boundary from verified authentication, never read from request bodies.
- **Event behavior:** `@ApplicationModuleTest` + `Scenario.stimulate(...)` proves the real command emits the expected event; never re-observe a manually published event and call it a security test.
- **Negative effects:** unauthorized and anonymous calls emit no events, write no audits, and create no business state.
- **Async boundary:** when moving to `@Async`/brokers, never rely on ThreadLocal; define explicit context propagation or service identity policies.
- **Transactions:** if using AFTER_COMMIT listeners, tests trigger real commits and verify callback timing.
- **Lifecycle:** no `SecurityContext` or mock call leakage between tests; isolated data and correlation IDs.
- **Architecture:** `ApplicationModules.verify()` runs independently to catch bad dependencies; do not mistake it for an auth test.
- **CI:** both module tests and web security tests **actually execute in the runner**; test reports include allowed, denied, and anonymous cases.
- **Required checks:** authorization, event, or transaction failures fail the job; no `@Disabled` or `continue-on-error: true` on mandatory gates.

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check fails"]
    ARCH -->|"Pass"| MODULE["@ApplicationModuleTest + Scenario"]
    MODULE -->|"Fail"| BLOCK
    MODULE -->|"Pass"| WEB["MockMvc authentication/authorization + event"]
    WEB -->|"Fail"| BLOCK
    WEB -->|"Pass"| ASYNC["Async/transaction tests if applicable"]
    ASYNC -->|"Fail"| BLOCK
    ASYNC -->|"Pass"| OK["Checks pass"]
```

Example build commands depending on project setup:

```bash
# Maven unit/module tests discovered by Surefire
./mvnw test

# Maven integration tests if Failsafe is configured
./mvnw verify

# Gradle verification tasks wired by the project
./gradlew test
./gradlew check
```

**Do not assume** classes named `*IT` are executed by Maven Surefire during the `test` phase. If `OrderWebEventSecurityIT` belongs to integration tests, configure Failsafe or a Gradle task and have CI report the tests actually executed. Likewise, `./gradlew check` only runs verification tasks that have been linked.

**Conclusion:** Treat `SecurityContext` as **security context bound to an execution point**, not a default part of a message. In web tests, verify the principal, filter chain, and method API; in module event tests, invoke the use case through the Spring proxy under `@WithMockUser`; when events move to async or brokers, switch to an explicit identity policy and never grant privileges from `actorId`. Combine these tests with `ApplicationModules.verify()`, transaction tests when needed, and CI required checks to maintain both **architectural boundaries** and **security boundaries**.
