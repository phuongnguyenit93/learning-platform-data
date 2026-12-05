# Spy Beans and the Risk of Unintended Real Logic Execution

## 1. A Spy Is Not a "Smarter" Mock

In Mockito, both **mocks** and **spies** let you check calls with `verify(...)`, yet their default behaviors differ:

- A **Mock** normally does not run the method's real implementation; when unstubbed, it returns a default value for its return type.
- A **Spy** wraps a real object and **normally calls real methods** when unstubbed. That applies even when the method writes to a database, makes HTTP calls, sends emails, or throws exceptions.

In Spring Framework, `@MockitoBean` uses the **REPLACE_OR_CREATE** bean override strategy, whereas `@MockitoSpyBean` uses **WRAP**: Spring takes the real bean instance and creates a Mockito spy around it. A spy is therefore **not a tool for eliminating side effects**. In particular, a very familiar stubbing style:

~~~java
when(auditService.record(orderId)).thenReturn("STUBBED");
~~~

can invoke the **real `auditService.record(orderId)` while setting up the stub**. If that method writes to an audit table, the row may appear **before calling the system under test (SUT)**. If the method calls a payment provider, an HTTP request may already be sent during the Given step of the test.

Conversely:

~~~java
doReturn("STUBBED").when(auditService).record(orderId);
~~~

on a normal spy avoids calling the real method at **stub configuration time**. Yet that approach carries another risk: it prevents the real method from **running when the SUT calls it later**, potentially causing the test to miss a side effect that ought to be verified.

> **Core principle:** Spy only when you **intentionally want real logic to run** and need to observe or selectively replace part of it. If the goal is isolating external systems, mock the right **module/API/I/O boundary**; if the goal is verifying module business logic, keep the implementation real and assert outcomes.

This lesson belongs to the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course, where we verify architectural boundaries with `ApplicationModules`, practice `@ApplicationModuleTest`, test events/databases/integrations, and design CI quality gates against invalid dependencies and regressions. This topic is especially important because a spy in a module test can cause a test to **execute unexpected real work** even when the author assumes all dependencies are "simulated."

### Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between `@Mock`, `@Spy`, `@MockitoBean`, and `@MockitoSpyBean`.
2. Identify **when real logic runs**: during bean creation, `when` setup, SUT invocation, async callbacks, or AOP advice.
3. Recognize the harm of `when(spy.method()).thenReturn(...)` to databases, networks, caches, and transactions.
4. Use `doReturn`, `doThrow`, and `doAnswer` thoughtfully and understand limits when Spring AOP proxies wrap a spy.
5. Choose `@MockitoBean` for cross-module public collaborators rather than `@MockitoSpyBean` on beans unbootstrapped in `STANDALONE`.
6. Write module tests keeping repositories/event publishers real, observing spy side effects, and distinguishing them from state assertions.
7. Test failures, retries, async listeners, idempotency, and test isolation without over-concluding from `verify(spy)`.
8. Combine `ApplicationModules.verify()`, provider contracts, integration tests, and CI quality gates.

## 2. Mock, Spy, Bean Override: Comparing Real Behavior

| Tool | Bean in Spring context? | Does the real method run? | Best suited for |
| --- | --- | --- | --- |
| `Mockito.mock(Foo.class)` or `@Mock` | Does not register a Spring bean. | No, unless configured with `CALLS_REAL_METHODS` or a custom Answer. | Unit tests without starting Spring. |
| `Mockito.spy(realObject)` or `@Spy` | Does not replace context beans. | **Yes** when unstubbed. | Unit tests needing to observe a real object. |
| `@MockitoBean Foo foo` | Yes; Spring Test replaces or creates a bean. | Typically no. | Module tests isolating public API/I/O boundaries. |
| `@MockitoSpyBean Foo foo` | Yes; Spring Test wraps an **existing bean**. | **Yes**, by default. | Integration tests needing to observe a real bean. |
| Legacy Spring Boot `@MockBean` / `@SpyBean` | Yes, via Boot test mechanism. | Corresponding mock/spy behavior. | Projects not yet migrated to Framework annotations. |

**Do not equate a spy with a fake.** A fake is a simplified working implementation controlled by the test (such as an in-memory repository). A spy holds **real production code** inside, so production side effects can still happen.

### 2.1. Choosing by Test Objective

| Objective | Start with | Why? |
| --- | --- | --- |
| `orders` calls public `customers` API and the test only needs true/false. | `@MockitoBean CustomerEligibility`. | Isolates the external module without running `customers`'s database. |
| Test verifies `OrderAuditService` **actually writes to the database**. | Real bean, no mock. | Querying the database is more trustworthy evidence than `verify(record)` alone. |
| Test must observe a real callback while letting the method run. | `@MockitoSpyBean`, conditionally. | Verifies the call while accepting real behavior. |
| Test must prevent sending emails/payments to real environments. | Fake/mock the **gateway port** or use a test server. | Spying on a real gateway risks unintended live requests. |
| Test pure logic of `DiscountPolicy`. | Instantiate the real object, assert output. | No Spring/Mockito/spy needed. |
| Test real HTTP communication, serialization, and retries. | Integration test with mock HTTP server/Testcontainers. | Mockito spies do not verify wire contracts. |

## 3. Four Moments a Spy Can Trigger Side Effects

~~~mermaid
flowchart TD
    A["Spring creates real bean"] --> B["Constructor / @PostConstruct / init"]
    B --> C["@MockitoSpyBean creates spy (WRAP)"]
    C --> D["Test configures stubbing"]
    D --> E["SUT calls method"]
    E --> F["Listener / retry / async callback"]
    B -. "May hit DB/HTTP" .-> X["SIDE EFFECT"]
    D -. "when(spy.method()) calls real method" .-> X
    E -. "Unstubbed => calls real method" .-> X
    F -. "May run after assertions" .-> X
~~~

Points to remember:

1. **Bean initialization:** constructors, `@PostConstruct`, `InitializingBean`, startup listeners, or factory logic may execute before the test method begins. A spy cannot prevent the real bean from being instantiated.
2. **Stub setup:** `when(spy.realMethod())` usually executes the real method as the argument expression is evaluated.
3. **SUT invocation:** if that method is unstubbed, the spy executes real code and its dependencies.
4. **Other callbacks:** event listeners, scheduled tasks, retries, or executors may continue calling the spy outside the window the test observes.

With Spring AOP (`@Transactional`, `@Cacheable`, `@Retryable`), you must also distinguish **proxy**, **spy target**, and real method. Some advice may run or cache data even when Mockito blocks the real method execution.

## 4. @ApplicationModuleTest Determines Which Beans Exist

Spring Modulith provides:

| Bootstrap mode | Loaded scope | Consequence for spies |
| --- | --- | --- |
| `STANDALONE` (default) | Only the module containing the test class. | Can spy beans **inside the module**; cross-module implementations generally do not exist to spy. |
| `DIRECT_DEPENDENCIES` | Current module and direct dependencies. | Can spy real beans of dependent modules, while activating their dependencies/side effects. |
| `ALL_DEPENDENCIES` | Current module and entire dependency tree. | More real beans created; cost and side-effect risk rise. |

With `@MockitoBean`, Spring Test can normally **create** a mock when the bean is absent (`REPLACE_OR_CREATE`). With `@MockitoSpyBean`, Spring Test requires **an exact existing bean** to wrap (`WRAP`). A spy cannot turn an unimplemented interface into a new implementation.

~~~java
@ApplicationModuleTest
class OrdersIsolatedTests {

    // Public API of another module: can create a fake bean.
    @MockitoBean CustomerEligibility customers;

    // Real bean inside orders: can be wrapped with a spy.
    @MockitoSpyBean OrderAuditService audits;
}
~~~

Conversely, if all `CustomerEligibility` implementations live in `customers` and are excluded by `STANDALONE`:

~~~java
@ApplicationModuleTest
class IncorrectSpyOnMissingBean {

    @MockitoSpyBean CustomerEligibility customers;
    // Context may fail to start: no real bean to wrap.
}
~~~

**Do not work around this by switching every test to `ALL_DEPENDENCIES`.** If the test only needs a preset response from a public collaborator, `@MockitoBean` is the cleaner boundary and avoids initializing an implementation tree with databases, HTTP clients, or scheduled tasks.

## 5. Running Example: orders, customers, and Internal Auditing

Suppose a Spring Modulith application has root package `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── customers
│   ├── api
│   │   ├── CustomerEligibility.java
│   │   └── package-info.java
│   └── internal
│       ├── CustomerEligibilityService.java
│       └── CustomerRepository.java
└── orders
    ├── OrderService.java
    ├── OrderRejectedException.java
    ├── package-info.java
    ├── events
    │   ├── OrderPlaced.java
    │   └── package-info.java
    └── internal
        ├── OrderEntity.java
        ├── OrderRepository.java
        ├── OrderAuditEntry.java
        ├── OrderAuditRepository.java
        └── OrderAuditService.java
~~~

Use case `orders.place(orderId, customerId)`:

1. Ask the public API of `customers` whether the customer may place an order.
2. If rejected, throw a business exception.
3. If allowed, save `OrderEntity`.
4. Write an audit entry to the database **via `OrderAuditService` inside `orders`**.
5. Publish `OrderPlaced` via Spring `ApplicationEventPublisher`.

Two collaborators require different treatment:

~~~mermaid
flowchart LR
    T["@ApplicationModuleTest(orders)"] --> S["OrderService (real)"]
    S --> C["CustomerEligibility (mock)"]
    S --> A["OrderAuditService (real or spy)"]
    S --> R["OrderRepository (real)"]
    S --> E["ApplicationEventPublisher (real)"]
    A --> AR["OrderAuditRepository (real)"]
    R --> DB[("Test DB")]
    AR --> DB
    E --> P["PublishedEvents"]
~~~

**`CustomerEligibility` is the mocked boundary. `OrderAuditService` is internal logic; if you spy on it, you are still running code that can write to the database.**

### 5.1. Exposing the Right customers API

File `customers/api/CustomerEligibility.java`:

~~~java
package com.example.shop.customers.api;

import java.util.UUID;

public interface CustomerEligibility {
    boolean canPlaceOrder(UUID customerId);
}
~~~

File `customers/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.customers.api;
~~~

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customers :: api"
)
package com.example.shop.orders;
~~~

The implementation `CustomerEligibilityService` in `customers.internal` is a detail of the external module. The `orders` module must not import `customers.internal.CustomerRepository` just to give tests something "easy to spy."

## 6. Entities and Repositories Used to Observe Real Side Effects

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.Objects;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;
    private UUID customerId;

    protected OrderEntity() {}

    public OrderEntity(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }

    public UUID getCustomerId() { return customerId; }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

The audit entry uses **`orderId` as its primary key** to illustrate a one-order ↔ one-audit-entry relationship. This is not a full production audit history model; systems with multiple audit actions typically need a dedicated `auditId` and corresponding constraints.

File `orders/internal/OrderAuditEntry.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Entity
public class OrderAuditEntry {

    @Id
    private UUID orderId;
    private Instant recordedAt;

    protected OrderAuditEntry() {}

    public OrderAuditEntry(UUID orderId, Instant recordedAt) {
        this.orderId = Objects.requireNonNull(orderId);
        this.recordedAt = Objects.requireNonNull(recordedAt);
    }
}
~~~

File `orders/internal/OrderAuditRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderAuditRepository
        extends JpaRepository<OrderAuditEntry, UUID> {}
~~~

### 6.1. Real Bean with an Immediate Side Effect Inside the Method

File `orders/internal/OrderAuditService.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Service;
import java.time.Instant;
import java.util.UUID;

@Service
public class OrderAuditService {

    private final OrderAuditRepository entries;

    public OrderAuditService(OrderAuditRepository entries) {
        this.entries = entries;
    }

    public String record(UUID orderId) {
        // Real side effect: real JPA, not a stub.
        entries.saveAndFlush(
                new OrderAuditEntry(orderId, Instant.now()));
        return "RECORDED";
    }
}
~~~

`saveAndFlush` in Spring Data JPA performs a write/flush within the repository's transaction or an enclosing transaction. If the method is called before the SUT in a test with no enclosing transaction, the row may commit **while you are merely configuring Mockito**.

This class is kept simple to highlight the timing risk. In production code, auditing might use an outbox/transactional event depending on invariant requirements, while this lesson focuses on **when a spy's real execution happens**.

### 6.2. Source Event and Service

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/OrderRejectedException.java`:

~~~java
package com.example.shop.orders;

public class OrderRejectedException extends RuntimeException {
    public OrderRejectedException() {
        super("Customer is not eligible");
    }
}
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderAuditService;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final CustomerEligibility customers;
    private final OrderRepository orders;
    private final OrderAuditService audits;
    private final ApplicationEventPublisher events;

    public OrderService(CustomerEligibility customers,
                        OrderRepository orders,
                        OrderAuditService audits,
                        ApplicationEventPublisher events) {
        this.customers = customers;
        this.orders = orders;
        this.audits = audits;
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId, UUID customerId) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);

        if (!customers.canPlaceOrder(customerId)) {
            throw new OrderRejectedException();
        }

        orders.save(new OrderEntity(orderId, customerId));
        audits.record(orderId);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId,
                customerId, Instant.now()));
    }
}
~~~

`OrderService` is the **system under test**. Module tests must let it run for real; `CustomerEligibility` is mocked at the module boundary, while `OrderAuditService` is a real bean you can optionally spy on **only when observation is needed**.

## 7. Intentionally Safe Spy: Observing Real Behavior Without Stubbing

The first scenario intentionally uses `@MockitoSpyBean` to verify the invocation while still **allowing the real method to write the audit record**. This is a meaningful spy use case if calling `record` is a requirement you need to observe.

Test file `orders/OrderAuditSpyBehaviorTests.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderAuditRepository;
import com.example.shop.orders.internal.OrderAuditService;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderAuditSpyBehaviorTests {

    @Autowired OrderService service;
    @Autowired OrderRepository orders;
    @Autowired OrderAuditRepository auditEntries;

    @MockitoBean CustomerEligibility customers;
    @MockitoSpyBean OrderAuditService audits;

    @Test
    void realAuditRunsWhenServiceCallsSpy(
            PublishedEvents publishedEvents) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        when(customers.canPlaceOrder(customerId))
                .thenReturn(true);

        service.place(orderId, customerId);

        // Spy interaction: the SUT called audit.
        verify(audits).record(orderId);

        // Real state: real record() WROTE TO THE DATABASE.
        assertThat(orders.existsById(orderId)).isTrue();
        assertThat(auditEntries.existsById(orderId)).isTrue();

        // Real publisher: event appeared at the application layer.
        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event ->
                        assertThat(event.customerId())
                                .isEqualTo(customerId));
    }
}
~~~

Here `verify(audits).record(orderId)` is **not what creates the row**. The row is written because `service.place` invoked the real method through the spy. The database assertion confirms the write outcome.

Execution requirements: Spring Data JPA, a datasource and schema for both entities, a transaction manager, and appropriate test starter and module test dependencies. Do not add an outer `@Transactional` if you want service calls to commit on their own and check post-commit state.

### 7.1. Is a Spy Really Necessary?

If the objective is simply:

> "A valid order must have an audit row saved in the database."

you can **omit `@MockitoSpyBean`** and still assert `auditEntries.existsById(orderId)`. The test becomes less coupled to the `record` method: if the team later switches to an `append` method, an in-module event handler, or JPA auditing, as long as the final contract holds, the state test continues to pass.

A spy is justified when **calling a specific bean** is itself part of the contract to verify, not merely to peek at every implementation step.

## 8. Danger: when(spy.method()) Can Write to the Database in the Given Step

Look at a test **demonstrating dangerous behavior**, not a recommended stubbing pattern:

~~~java
@Test
void whenStubbingExecutesRealMethodDuringSetup() {
    UUID orderId = UUID.randomUUID();

    assertThat(auditEntries.existsById(orderId)).isFalse();

    // DANGER: Java must evaluate audits.record(orderId)
    // before Mockito receives the when(...) call.
    when(audits.record(orderId))
            .thenReturn("STUBBED");

    // OrderService.place(...) has not been called, yet the row already exists!
    assertThat(auditEntries.existsById(orderId)).isTrue();

    // Subsequent call returns the fake value without writing again.
    assertThat(audits.record(orderId)).isEqualTo("STUBBED");
}
~~~

This snippet sits in the test class from Section 7. It **intentionally shows something you should not do in normal tests**. Because `OrderAuditService.record` writes to the real database and was not stubbed beforehand, calling it while setting up `when` hit the repository.

In real systems, consequences can be far worse than a stray test row:

- An HTTP request sent out to a provider during test setup.
- Emails sent to real recipients if the test environment is misconfigured.
- Unexpected transactions or locks opened.
- Caches populated before the SUT executes.
- Exceptions thrown on the `when(...)` line, misleading developers into blaming Mockito.
- Audits/events leaking from one test into another if fixtures are not isolated.

### 8.1. Why Does when() Execute the Real Method?

In Java, call arguments are evaluated before the outer method is invoked:

~~~java
when( spy.realMethod(argument) ).thenReturn(value);
~~~

Because `spy.realMethod(argument)` is an **argument expression**, the Mockito spy can execute real code to compute the value passed into `when`. Only afterward does Mockito record the stubbing. This is the core difference from a normal mock, where unstubbed calls do not run real implementations.

A test with `@BeforeEach` or shared setup:

~~~java
@BeforeEach
void stubAudit() {
    when(audits.record(fixedOrderId)).thenReturn("OK");
}
~~~

can accidentally write a row **before every test method**, or collide on a unique constraint on the next run. Avoid shared setups like this on spies with side effects.

## 9. doReturn Avoids the Real Call During Stubbing, Yet Has a Cost

On a normal spy **not intercepted by AOP advice**, the following avoids running the real `record` at configuration time:

~~~java
doReturn("STUBBED")
        .when(audits)
        .record(orderId);
~~~

Example verifying the difference:

~~~java
@Test
void doReturnDoesNotRecordAuditDuringSetup() {
    UUID orderId = UUID.randomUUID();

    assertThat(auditEntries.existsById(orderId)).isFalse();

    doReturn("STUBBED").when(audits).record(orderId);

    assertThat(auditEntries.existsById(orderId)).isFalse();
    assertThat(audits.record(orderId)).isEqualTo("STUBBED");

    // Real record() ran neither during setup nor on the stubbed call.
    assertThat(auditEntries.existsById(orderId)).isFalse();
}
~~~

Requires static import:

~~~java
import static org.mockito.Mockito.doReturn;
~~~

This is not a test that "audit service works." It only demonstrates **how stubbing suppresses the real side effect**. If you write an `OrderService` test and use `doReturn` to block `audits.record`, the test may observe the order and `OrderPlaced` yet **have no audit entry**. If the audit entry is a business invariant, that test has become too permissive.

### 9.1. Intentionally Testing Audit Failure

`doThrow` can also stub a value-returning method on a spy without running the real method during configuration:

~~~java
@Test
void auditFailureRollsBackOrder(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(customers.canPlaceOrder(customerId))
            .thenReturn(true);

    doThrow(new IllegalStateException("Audit storage unavailable"))
            .when(audits).record(orderId);

    assertThatThrownBy(() ->
            service.place(orderId, customerId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Audit storage unavailable");

    // OrderService is @Transactional and the exception happens before
    // publishEvent, so neither order nor event is recorded.
    assertThat(orders.existsById(orderId)).isFalse();
    assertThat(auditEntries.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

This snippet belongs in the Section 7 class and requires:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.doThrow;
~~~

It is useful for fault injection when verifying rollback, **but** if the audit service is a critical internal component, another database test must run the real audit implementation. A cleaner design for failure injection can be extracting a **persistence port** for the audit service and mocking that port, keeping the domain/application service real to verify its reaction.

### 9.2. doNothing Is Only for Void Methods

On a spy with a `void notify(UUID)` method:

~~~java
doNothing().when(notificationSpy).notify(orderId);
~~~

prevents the real method from running when the SUT calls it. Yet if that method sends emails, suppressing it **produces no proof that an email would be sent**. It is usually safer to mock an `EmailGateway` port with `@MockitoBean` and test the email-sending adapter separately.

## 10. Risks from Bean Creation: @PostConstruct and Constructors

Not all side effects come from `when(spy...)`. To spy on a bean, Spring must have a **real bean**. For example:

~~~java
@Service
class ExternalCatalogWarmup {

    private final CatalogHttpClient client;

    ExternalCatalogWarmup(CatalogHttpClient client) {
        this.client = client;
    }

    @PostConstruct
    void initialize() {
        client.preloadCatalog(); // Real I/O during bean initialization.
    }

    String status() {
        return "READY";
    }
}
~~~

If you declare:

~~~java
@MockitoSpyBean ExternalCatalogWarmup warmup;
~~~

creating the real bean may already have called `preloadCatalog()` **before the test gets a chance to stub `warmup.status()`**. Writing:

~~~java
doReturn("TEST").when(warmup).status();
~~~

cannot undo the network call that already happened at initialization.

### 10.1. How to Isolate Startup I/O

- Avoid unnecessary I/O in constructors or `@PostConstruct` when a cleaner lifecycle design is possible.
- Put I/O behind a **port/gateway** and use `@MockitoBean` for that gateway in tests before the context creates dependent beans.
- Use `@Profile` or purposeful test configuration to avoid running startup jobs unrelated to the test goal.
- If you want to test actual startup behavior, use a fake server/Testcontainers and assert real requests/side effects; do not rely on spies to block it.
- Do not open `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` just to spy on an external bean only to discover all initializers of its dependencies run too.

**Note:** Mocking a dependency bean via Spring Test can intercept calls to that dependency if wiring uses the mock. However, if network I/O happens **inside the constructor or static initializer of the spied bean itself**, no post-bootstrap spy stubbing can stop it.

## 11. @MockitoSpyBean and Spring AOP Proxies: The Second Trap

Spring commonly applies proxies to beans with `@Transactional`, `@Cacheable`, `@Retryable`, or method security. With `@MockitoSpyBean`, Spring Framework uses `WRAP`: creating a spy on the target while **AOP proxies can still wrap the spy**.

~~~text
Test injects a bean:

  Spring AOP proxy
        │
        ▼
    Mockito spy
        │
        ▼
    Real target logic

@MockitoBean replaces the bean:

  Bare Mockito mock (does not automatically carry original AOP advice)
~~~

**Verification** via `verify(spyBean).method(...)` normally works through the proxy under Spring Test's mechanism, yet **stubbing** through a proxy introduces extra hazards:

- `when(proxy.method())` may run both AOP advice and the real method.
- `doReturn(...).when(proxy).method()` skips executing the **real method** in Mockito, yet advice like `@Cacheable` can still intercept the call used to configure the stub.
- When advice caches an "empty" value during stub setup, later calls may unexpectedly receive the cached value instead of the stub.
- `@Retryable` or transaction advice can alter the timing/count of invocations the test observes.

### 11.1. Cache Proxy Example and Unwrapping

Suppose a real bean:

~~~java
@Service
public class ExchangeRateService {

    private final RateProvider provider;

    public ExchangeRateService(RateProvider provider) {
        this.provider = provider;
    }

    @Cacheable("exchangeRates")
    public BigDecimal rateFor(String currency) {
        return provider.fetchRate(currency);
    }
}
~~~

This is a standalone infrastructure example requiring `RateProvider`, Spring Cache enabled, and a cache manager configured. In a test with `@MockitoSpyBean ExchangeRateService rates`, Spring may inject the **AOP proxy** rather than the Mockito target directly.

Per Spring Framework guidance, when stubbing a spy wrapped in proxy advice, you can obtain the target:

~~~java
import org.springframework.test.util.AopTestUtils;

import static org.mockito.Mockito.doReturn;

ExchangeRateService spyTarget =
        AopTestUtils.getUltimateTargetObject(rates);

doReturn(new BigDecimal("25000"))
        .when(spyTarget)
        .rateFor("VND");
~~~

Unwrapping prevents **the stub-configuration call from passing through the AOP proxy**. When production or test code calls `rates.rateFor("VND")` through the proxy, caching advice still participates normally. You still need to reset/clear caches properly, ensure a valid spied target exists, and test cache semantics separately.

**Do not apply unwrapping as a magic incantation in every test.** If the goal is testing `@Cacheable` behavior, stubbing the target can mask the very logic under test. If the goal is avoiding calls to the remote rate provider, prefer mocking the `RateProvider` port instead of spying on all of `ExchangeRateService`.

### 11.2. AOP Also Makes Transaction Assertions Easy to Misread

In a test using `@MockitoSpyBean` on a transactional service, calls through the Spring proxy go through advice, whereas grabbing the target and calling it directly can **bypass advice**. Never do:

~~~java
spyTarget.placeOrder(...);
~~~

to prove transaction propagation. Call the **Spring-managed proxy of the service** and assert database/commit/rollback outcomes. Unwrap only when configuring the Mockito target in situations where proxy effects are well understood.

## 12. Spying on Cross-Module Beans: The Context May Fail to Start

A common mistake in `@ApplicationModuleTest(STANDALONE)`:

~~~java
@MockitoSpyBean CustomerEligibility customers;
~~~

If the real `CustomerEligibilityService` belongs only to `customers`, it is absent from `orders`'s Spring test context. `@MockitoSpyBean` cannot synthesize an implementation from an interface; Spring may fail reporting **no bean found to wrap**.

When you only need to control the response:

~~~java
@MockitoBean CustomerEligibility customers;

when(customers.canPlaceOrder(customerId))
        .thenReturn(true);
~~~

When the goal is genuinely testing the `customers` public API and implementation:

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealCustomersTests {

    @Autowired OrderService orders;
    @MockitoSpyBean CustomerEligibility customers;

    // Valid only if an exact matching real bean exists.
    // The test needs customers fixtures and real dependencies.
}
~~~

Yet before spying on a real bean in an integration test, ask: **Do we even need a spy, or should we just call the real API and assert DB results?** Loading the real `customers` module may also initialize JPA, caches, HTTP adapters, and listeners.

### 12.1. Multiple Beans Implementing the Same Interface

If multiple `CustomerEligibility` implementations exist, an `@MockitoSpyBean` by type alone can be ambiguous. Use the right name/qualifier:

~~~java
@MockitoSpyBean(name = "retailCustomerEligibility")
CustomerEligibility customers;
~~~

The name must match a bean **actually present** in the context; a spy will not create one if the name is missing. Also check the SUT's injection point to ensure it uses that exact bean. Calling `verify(spy)` on a different bean than the one injected into the SUT causes `Wanted but not invoked`.

### 12.2. Bean Scopes and FactoryBean

Support for overriding `prototype`, scoped proxies, or beans created by `FactoryBean` follows specific rules and varies by Spring Framework version. Do not assume every scope can be spied like a regular singleton:

- Check the reference docs/Javadoc for your project's **exact version**.
- Confirm the right target bean is selected and test lifecycles/scopes are not accidentally altered.
- With `FactoryBean`, clarify whether you are spying the **object produced by the factory** or the factory itself.
- Avoid inferring correctness of request/session-scoped production beans from singleton spy state.

## 13. Pure Mockito @Spy vs. @MockitoSpyBean in a Spring Context

A unit test without Spring can do:

~~~java
@ExtendWith(MockitoExtension.class)
class AuditUnitTests {

    @Mock OrderAuditRepository repository;
    private OrderAuditService audits;

    @BeforeEach
    void prepareSpy() {
        // @Mock is already initialized by MockitoExtension before @BeforeEach.
        audits = spy(new OrderAuditService(repository));
    }

    @Test
    void recordsUsingRealMethod() {
        UUID orderId = UUID.randomUUID();

        audits.record(orderId);

        verify(repository).saveAndFlush(any(OrderAuditEntry.class));
    }
}
~~~

This test needs `org.junit.jupiter.api.BeforeEach` and static imports `Mockito.spy`, `Mockito.verify`, and `Mockito.any`. Initialize the spy in `@BeforeEach` **after `MockitoExtension` initializes `@Mock repository`**; do not pass an uninitialized mock field into the constructor in a field initializer. Because `repository` is a mock, this is a **unit test** and does not prove JPA row commits. `@Spy` or `Mockito.spy(...)` applies to objects in unit tests; they **do not override beans** injected by Spring into an `OrderService` in `@ApplicationModuleTest`.

Conversely:

~~~java
@ApplicationModuleTest
class OrderAuditIntegrationTests {
    @MockitoSpyBean OrderAuditService audits;
}
~~~

places the spy inside the Spring test context. Other beans are injected by Spring through the bean override mechanism. This is the core distinction between pure Mockito tests and module integration tests.

### 13.1. Mockito.spy(real) and Object References

With `Mockito.spy(existingObject)`, do not assume the spy and the original object are **the same reference** or that external state mutations automatically reflect simplistically. Mockito creates a spy from the existing object; be explicit about whether you are calling/verifying **the spy** or the original object. In Spring, using `@MockitoSpyBean` in the right context avoids situations where you verify a manually created spy while the SUT still calls the unspied bean.

## 14. Spies in Event Listeners: Do Not Turn Testing into Fake Side Effects

Suppose the `notifications` module has a listener:

~~~java
@Component
class OrderNotificationListener {

    private final EmailGateway gateway;

    OrderNotificationListener(EmailGateway gateway) {
        this.gateway = gateway;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        gateway.sendConfirmation(
                event.orderId(), event.eventId());
    }
}
~~~

If a test spies on the **real listener** and invokes it directly:

~~~java
listener.on(event);
verify(listener).on(event);
~~~

the real listener code runs and may send an email. At the same time, that test **does not prove** Spring's event infrastructure triggered the post-commit callback or that the Event Publication Registry completed.

### 14.1. Testing Listeners at the Right Scope

Instead of spying on a real email-sending gateway:

~~~java
@ApplicationModuleTest
class NotificationModuleTests {

    @MockitoBean EmailGateway email;

    // Use Scenario/real transactions to trigger and await the listener.
    // Then verify email received the exact orderId/eventId,
    // and assert registry/state per the test objective.
}
~~~

`EmailGateway` must be a port validly exposed/injected in the test context; the listener and event infrastructure should run for real when testing the event flow. This is a **skeleton**, lacking fixtures and transaction setup.

With `@ApplicationModuleListener`, callbacks usually run **after commit**, asynchronously, and in a new transaction. Tests must await outcomes conditionally using `Scenario` or Awaitility; never call `listener.on(event)` directly and claim annotations/transactions were verified.

### 14.2. PublishedEvents Does Not Prove Listener Completion

`PublishedEvents` records events the application **published** within test scope; it does not fully verify:

- The source transaction committed.
- Async listeners finished running.
- The email provider received the message.
- The Registry marked the publication completed.
- The consumer is idempotent on event replay.

Even `verify(spyListener).on(event)` only reports that an invocation hit the spy. Side effects and transactions must be tested separately in the receiving module/integration suite.

## 15. Spy + Transactions: Rollback Can Still Miss Non-DB Side Effects

In our `OrderService.place` example, `OrderAuditService.record` writes to the database **inside the source transaction** when called by the service. If an unchecked exception occurs before commit and the transaction rolls back, DB records can be rolled back. However:

- A real method invoked **during stubbing** outside the service transaction may already have committed a row earlier.
- An HTTP/email/payment call executed in a real method **is not undone by a DB rollback**.
- An event passed to `publishEvent` before throwing an exception may still be observed by `PublishedEvents`, even though `@TransactionalEventListener(AFTER_COMMIT)` does not run.
- An async listener may execute after the test method returns if the test does not await it properly.

### 15.1. Do Not Blindly Wrap Entire Tests in @Transactional

If a test has:

~~~java
@ApplicationModuleTest
@Transactional
class OrderTests {
    // ...
}
~~~

Spring Test typically creates an outer transaction around the test and rolls it back at the end. When `OrderService` joins the test transaction, after-commit listeners may **not run during the test**. That can mask the fact that a spy's real method wrote to the persistence context, while making results depend on transaction isolation.

When the goal is commit/after-commit behavior:

- Omit an outer `@Transactional` if unnecessary.
- Or use `TransactionTemplate` / `TestTransaction` to control commits explicitly.
- Assert the database through an appropriate transaction.
- Await async callbacks conditionally.

### 15.2. Do Not Use a Spy to "Prove Transactions Are Active"

If `@MockitoSpyBean` wraps an `@Transactional` bean, `verify(spy).method()` does not tell you whether a transaction was active, isolation was right, or commit happened. To verify transactions, assert state/rollback outcomes or write an integration test with a real transaction manager.

## 16. When to Use doThrow, doAnswer, and doCallRealMethod?

### 16.1. doThrow

~~~java
doThrow(new IllegalStateException("Simulated"))
        .when(audits).record(orderId);
~~~

Effect: calling `record(orderId)` after stubbing throws the test-chosen exception **instead of running the real method** (assuming no proxy advice interferes). Useful for intentional fault injection; does not prove the real database throws the same exception.

### 16.2. doAnswer

~~~java
doAnswer(invocation -> {
    UUID actual = invocation.getArgument(0);
    if (!actual.equals(orderId)) {
        throw new IllegalArgumentException(
                "Unexpected order ID");
    }
    return "SIMULATED";
}).when(audits).record(any(UUID.class));
~~~

`doAnswer` helps simulate argument-dependent logic; yet turning a spy into a complex fake with internal state can be harder to understand than creating a clean test double for a public port.

### 16.3. doCallRealMethod

If a method was stubbed yet you want the real implementation for a specific invocation, Mockito offers:

~~~java
doCallRealMethod().when(audits).record(orderId);
~~~

This is **unsafe** unless you accept the side effects of the real `record`. On a spy, the real method is already the default behavior when unstubbed; do not add `doCallRealMethod` just "to be sure."

### 16.4. Avoid Mid-Test Reset to "Clean Up" Side Effects

`Mockito.reset(audits)` only clears Mockito stubbings/interactions; it **does not delete database rows, unsend emails, or clear caches**. With `@MockitoSpyBean`, framework resets at the end of a test likewise cannot undo business side effects. Design proper infrastructure isolation and teardown.

## 17. Test Isolation: A Spy Can Contaminate Multiple Tests

Spring Test caches `ApplicationContext` instances for speed. `@MockitoSpyBean` has configurable reset mechanics between test methods, yet **state outside Mockito** can linger:

- Database rows written during setup outside the test transaction.
- Cache entries populated by `@Cacheable` advice.
- Static counters or state inside real singleton beans.
- Messages sitting in a broker or tasks queued on an executor.
- HTTP calls already sent to a fake/external server.
- Connection locks or scheduled jobs triggered when the bean initialized.

### 17.1. Use Unique Data, Not Test Execution Order

In the audit example, use `UUID.randomUUID()` per test and assert rows by unique ID. For tests that must reuse IDs or schemas:

- Use deliberate transaction/DB cleanup.
- Use `@Sql`/fixtures or teardown row deletions per project strategy.
- Never expect Mockito reset to clean the DB.
- If caching is active, clear/evict per test lifecycle; if using a broker, isolate topics/consumer offsets.
- If async callbacks exist, wait for completion before ending the test/resetting the spy.

### 17.2. Parallel Test Execution

Two tests sharing a singleton spy can stub or reset concurrently, altering how the real bean handles callbacks from the other test. Do not run tests in parallel unless contexts, mocks, and fixtures are designed to be thread-safe and isolated. When true parallelism is needed, split contexts or apply proper synchronization/independent data.

### 17.3. Prefer Fake Integration Boundaries Over High-Side-Effect Spies

If a bean performs HTTP/network I/O, use `@MockitoBean` at the **port** or WireMock/MockWebServer to prevent live environment connections. For Kafka/AMQP, use a test broker container and isolated test topics. Spying directly on a real producer/gateway risks sending messages to unintended infrastructure if test config drifts.

## 18. Diagnosing Common Spy Failures

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Database row appears **before calling the SUT**. | `when(spy.record(...))` executed the real method. | Use `doReturn` if stubbing is truly needed; better yet, revisit test goal. |
| HTTP/email fires during `@BeforeEach`. | Spy stubbing called the real method, or bean init had side effects. | Fake the gateway before bootstrap; remove I/O from init if possible. |
| `@MockitoSpyBean` fails context with "no bean found." | `STANDALONE` does not load cross-module implementations. | `@MockitoBean` for the boundary, or widen bootstrap when real beans are needed. |
| Context fails due to multiple candidates. | Spying by type is ambiguous. | Exact `@Qualifier` or `name`; check the injection point. |
| `doReturn` stubbed, yet callers see `null`/stale cache values. | `@Cacheable` AOP proxy intercepted stubbing. | Unwrap Mockito spy target with `AopTestUtils.getUltimateTargetObject`; clear cache properly. |
| `verify(spy)` passes, yet database lacks row. | Method was stubbed out, transaction rolled back, or wrong DB checked. | Keep real method when testing DB; assert state/commit. |
| Spy reports more invocations than expected. | Retries, async callbacks, initializers, or unisolated tests. | Clarify contract counts and measure full lifecycle; do not loosen `times` blindly. |
| Test passes locally, flakes in CI. | Scheduling/cache/context reuse/unisolated DB state. | Awaitility/Scenario, unique IDs, cleanup, concurrency controls. |
| Mockito verify on manually created spy throws "wanted but not invoked." | SUT calls the original Spring bean instead of your `Mockito.spy(...)` instance. | Use `@MockitoSpyBean` to wrap the bean inside the Spring context. |
| Unit tests pass, yet production `@Transactional` fails. | Instantiating bean with `new`/spying outside proxy skips Spring AOP. | Integration test through the Spring-managed proxy and real DB. |

When debugging, **a passing `verify` only tells you the spy received a call**. It is not proof of no side effects, committed transactions, durable delivery, or idempotency.

## 19. When Should You Avoid Spies Completely?

Consider **not spying** when:

1. The dependency is a **cross-module public collaborator** and the test only needs stubbed responses.
2. The bean charges payments, sends emails, or calls external APIs the test does not intend to exercise for real.
3. The test only needs to assert outputs/DB state without locking down specific method calls.
4. The bean has `@PostConstruct` or scheduled logic tied to hard-to-isolate real I/O.
5. AOP proxies/caching make stubbing error-prone and risk hiding the behavior under test.
6. The bean holds shared mutable state, async tasks, or hard-to-control scopes/lifecycles.
7. The test aims to verify transaction commits, listener completion, broker delivery, or external contracts — things `verify(spy)` cannot prove.

**A spy is not a badge of a "more real" integration test.** A test using a real `OrderAuditService` **without spying** and querying the real row is usually stronger than a spy test that merely verifies `record(...)`.

## 20. Protecting Architectural Boundaries with ApplicationModules

Mockito can let a Spring context start even when `orders` accesses `customers`'s internal implementation. An `@MockitoSpyBean CustomerRepository` or `@MockitoBean CustomerRepository` **does not make an invalid dependency legal**.

Architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks Spring Modulith rules on module dependencies, public/named interfaces, cycles, and `allowedDependencies`. It **does not automatically catch spy side effects** or validate schemas/databases/events. Thus, architecture gates must run **alongside** module behavior tests.

### 20.1. Efferent Dependencies and Module Coupling

If `orders` depends on too many external services and every test must spy on multiple real implementations, that is a sign to review module coupling. You can:

- Use narrow public APIs via named interfaces.
- Mock cross-module collaborators at the contract level when testing `orders` in isolation.
- Move post-commit side effects to domain events and receiving-module listeners when business permits.
- Write dedicated integration tests to protect contracts across real modules.

Do not solve coupling by spying on every bean and testing the whole application at once.

## 21. Contract and Integration Tests: What Spies Do Not Prove

In `@ApplicationModuleTest(STANDALONE)`, using:

~~~java
@MockitoBean CustomerEligibility customers;
when(customers.canPlaceOrder(customerId)).thenReturn(true);
~~~

to test `orders` is sensible. Yet it does not prove the real `customers` implementation returns `true` per contract. Similarly, spying on a service making real HTTP calls does not prove serialization, timeouts, or authentication.

You need layered coverage:

| Test type | Real code running | Simulated/isolated | What to assert |
| --- | --- | --- | --- |
| **Unit audit** | Real `OrderAuditService` method. | `@Mock OrderAuditRepository`. | Method calls repository properly; does not prove JPA. |
| **`orders` module** | `OrderService`, audit service, JPA, publisher. | Cross-module `@MockitoBean CustomerEligibility`. | Order/audit rows and `PublishedEvents`. |
| **Spy behavior demo** | Real `OrderAuditService` via spy. | With or without per-method stubbing. | Distinguish DB side effects before/after SUT. |
| **Provider module test** | Real `CustomerEligibilityService`. | External gateway if needed. | Active/blocked customers match contract. |
| **Direct dependencies test** | Real `orders` + `customers`. | Do not mock the API under verification. | Wiring, logic, and cross-module JPA. |
| **HTTP adapter test** | Real HTTP client/serialization. | WireMock/MockWebServer. | Requests, statuses, headers, retries. |
| **Event listener test** | Listener + transaction/event registry. | Fake email/gateway port. | AFTER_COMMIT, persistence, recovery/idempotency. |
| **Architecture test** | Static module model. | No Mockito. | `ApplicationModules.verify()`. |

### 21.1. Integration Test with the Real customers Implementation

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersAndCustomersIntegrationTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;
    @Autowired CustomerFixture customerFixture;

    @Test
    void realEligibleCustomerCanPlaceOrder() {
        UUID customerId = customerFixture.createEligibleCustomer();
        UUID orderId = UUID.randomUUID();

        orders.place(orderId, customerId);

        assertThat(repository.existsById(orderId)).isTrue();
    }
}
~~~

`CustomerFixture` is a **hypothetical test fixture you must implement**; the snippet is not a standalone runnable project. The point to remember is **do not use `@MockitoBean CustomerEligibility` in this test**, because the goal is verifying real beans and the module contract.

## 22. CI Quality Gates for Spies and Side Effects

| Quality gate | Scenario | Bugs it catches |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(...).verify()`. | Internal API access/cycles/bad `allowedDependencies`. |
| **Unit tests** | Pure business methods unspied; audit methods with mocked repository. | Logic, arguments, exception branches. |
| **Module behavior** | `@ApplicationModuleTest` keeping audit/DB/events real. | Missing audits, wrong saved orders, wrong events. |
| **Spy setup hazard test** | Comparing `when(spy.method())` vs. `doReturn` in an isolated setup. | Real method running during stub setup. |
| **Bean lifecycle test** | Bootstrapping beans with init logic. | Unexpected HTTP/DB work in constructors/`@PostConstruct`. |
| **AOP test** | Spying beans with `@Cacheable`/`@Transactional`. | Broken proxy stubbing/cached empty values/bypassed advice. |
| **Negative/failure test** | Audit persistence failing mid-transaction. | Order failing to roll back, event emitted at wrong time. |
| **Provider contract** | Real `customers` under active/blocked states. | Mock responses drifting from implementation. |
| **Async listener** | Post-commit events, completion state. | Late side effects, incomplete registry entries, callback errors. |
| **External protocol** | Fake HTTP/broker tests instead of spying real gateways. | Wrong headers/payloads, timeout/retry bugs. |
| **Test isolation** | Repeated runs, shuffled order, controlled parallelism. | Database/cache/async leakage between tests. |

When building CI:

- Run unit, architecture, and module integration tests on every pull request when cost permits.
- Run integration tests with real databases/brokers or Testcontainers in a dedicated stage for relevant changes.
- Never allow tests using spies to reach production endpoints; enforce environment/test profiles.
- For hard-to-reproduce async errors, await state via `Scenario`/Awaitility instead of fixed `Thread.sleep`.
- Any test intentionally using `when(spy.sideEffectMethod())` to demonstrate hazards must run on isolated fixtures; **never reuse credentials or targets with external write access**.

## 23. Characteristic Anti-Patterns

### 23.1. Spying a Real Gateway "To Avoid Mocking"

~~~java
@MockitoSpyBean PaymentGateway gateway;
~~~

If the SUT calls `gateway.capture(...)` while unstubbed, **real payment calls may happen**. Mock/fake the payment port and test the adapter against a valid sandbox/provider.

### 23.2. Stubbing a Real Side-Effect Method with when

~~~java
when(audits.record(orderId)).thenReturn("OK");
~~~

Can write to the DB before the SUT runs. Use `doReturn` if you truly must block the call, while evaluating whether blocking it strips the test of value.

### 23.3. Assuming doReturn Prevents All Side Effects

~~~java
doReturn("OK").when(cacheProxySpy).value();
~~~

Mockito skips calling the real spy method during setup, yet **proxy advice may still participate**; with `@Cacheable`, consider unwrapping the target and clearing caches.

### 23.4. Spying an Absent Bean in STANDALONE

~~~java
@MockitoSpyBean CustomerEligibility customers;
~~~

If `customers` is not loaded, there is no bean to wrap; use `@MockitoBean` at the public boundary.

### 23.5. Spying Business Helpers and Verifying Every Internal Method

~~~java
verify(policy).calculateDiscount(...);
verify(policy).roundPrice(...);
~~~

Couples tests to implementation details. If the goal is the final amount, assert the total on the DTO/entity.

### 23.6. Letting a Spy Make Real HTTP Calls in @BeforeEach

Stubbing `when(spy.fetchRemote())` can hit the remote endpoint during setup. Switch to a fake port or fake server and avoid unintended init I/O.

### 23.7. Verifying a Spy and Concluding Database Commit

~~~java
verify(audits).record(orderId);
~~~

Proves only an invocation; the transaction may roll back or a stubbed method may write nothing. Assert database state/commits separately.

### 23.8. Using Mockito.reset to Fix State Contamination

Reset clears Mockito invocations/stubs, not DB rows, sent emails, broker messages, or cache entries. Real cleanup/isolation is required.

### 23.9. Using a Spy to Prove Post-Commit Event Listeners

Calling a listener directly and verifying the method proves neither `AFTER_COMMIT`, registry lifecycle, nor retries. Use module/integration tests through Spring's event infrastructure.

### 23.10. Running Parallel Tests with Unisolated Singleton Spies

One test resetting/stubbing a spy while another uses it causes flaky results. Manage context reuse, mock resets, and async lifecycles intentionally.

## 24. Practical Exercise

A Spring Modulith application has:

- `checkout` module calling public API `payments.api.PaymentAuthorization`.
- `checkout` module containing `CheckoutAuditService.record(checkoutId)` which writes to the database.
- Upon transaction success, `checkout` publishes `CheckoutCompleted`.
- `notifications` module has an `@ApplicationModuleListener` sending emails through `EmailGateway`.

You see in a test:

~~~java
@ApplicationModuleTest
class CheckoutTests {

    @MockitoSpyBean PaymentAuthorization payments;
    @MockitoSpyBean CheckoutAuditService audits;

    @BeforeEach
    void setup() {
        when(audits.record(fixedCheckoutId))
                .thenReturn("RECORDED");
    }
}
~~~

### Questions

1. Why can `@MockitoSpyBean PaymentAuthorization` make a `STANDALONE` context fail?
2. In a test checking only `checkout` logic, which annotation should replace it for `payments`?
3. What side effects can `when(audits.record(fixedCheckoutId))` cause before the test calls `CheckoutService`?
4. What hazard does `doReturn(...).when(audits).record(id)` avoid, and what can it **hide**?
5. If `CheckoutAuditService` has a `@PostConstruct` calling a REST API, does `doReturn` inside the test method prevent the REST call at init?
6. If the audit service uses `@Cacheable` via a proxy, what must you watch out for when stubbing the spy?
7. If `verify(audits).record(id)` passes yet the DB has no audit row, what are the possible causes?
8. If a test wants to confirm `CheckoutCompleted` was published, should you mock `ApplicationEventPublisher` or use `PublishedEvents`?
9. To confirm the notification listener ran after commit and sent an email, is `verify(spyListener).on(event)` enough?
10. If `checkout` imports `payments.internal.PaymentRepository`, does a Mockito spy legalize the dependency?

### Reference Answers

1. `@MockitoSpyBean` requires **a real bean**; `STANDALONE` does not load `payments` implementations.
2. `@MockitoBean PaymentAuthorization` to stub approved/declined/error outcomes at the **public module boundary**.
3. Real `record` may write to the DB, open a transaction, or throw an exception while configuring `when`; shared fixtures easily get polluted.
4. `doReturn` normally avoids running the real method during setup on a plain spy, yet also **prevents real audit logic from running when the stubbed call occurs**, so it does not prove audit persistence.
5. **No**. The real bean is instantiated before the test method stubs the spy; isolate dependencies or redesign lifecycle initialization.
6. `doReturn` through an AOP proxy can be intercepted by caching/proxy advice; consider `AopTestUtils.getUltimateTargetObject`, clearing caches, and testing proxy semantics separately.
7. The method may have been stubbed out, the transaction rolled back, the wrong datasource checked, or callbacks unfinished; assert DB state through an appropriate transaction.
8. Keep the publisher real and use `PublishedEvents` filtered by checkout ID and payload.
9. **No**. Trigger the event in a committing transaction, await the async listener, and verify side effects and publication state as required.
10. No. Fix the dependency to use a public/named interface and run `ApplicationModules.verify()`.

## 25. Checklist Before Declaring @MockitoSpyBean

- [ ] Clearly identified **why a spy is needed**, not just wanting `verify` without writing a mock.
- [ ] Confirmed the target is a **real bean in the `ApplicationContext`**, not a public collaborator excluded in `STANDALONE`.
- [ ] Checked candidate count/qualifiers/names to select the exact bean the SUT uses.
- [ ] Distinguished Mockito's `@Spy` from Spring Test's `@MockitoSpyBean`.
- [ ] Understood that any **unstubbed real method** can run and produce side effects.
- [ ] Checked constructors, `@PostConstruct`, and init callbacks before spying.
- [ ] Never use `when(spy.sideEffectMethod())` if it can write to a DB, make HTTP calls, or throw exceptions.
- [ ] When using `doReturn`/`doThrow`, understood it can **mask the business logic** under verification.
- [ ] For beans with `@Cacheable`/`@Transactional`/`@Retryable`, reviewed how Spring AOP wraps the spy.
- [ ] If stubbing through a proxy misbehaves, considered controlled Mockito target unwrapping; never call the target directly to infer transactions.
- [ ] Evaluated bean scopes, `FactoryBean`, and limitations for your exact Spring version.
- [ ] If only isolating network/payment/email, mock an **I/O port** or use a fake server instead of spying on a real gateway.
- [ ] In module tests, keep services, JPA repositories, and publishers real when verifying state/events.
- [ ] Use `PublishedEvents` solely to observe event publication, not to replace listener completion/integration tests.
- [ ] For async callbacks, use `Scenario`/Awaitility and clear deadlines; not `verify(timeout())` alone.
- [ ] For transaction rollbacks, assert DB state; do not infer commits from `verify(spy)`.
- [ ] Never rely on resetting spies to clean up database/cache/broker state.
- [ ] Isolate test data, mock resets, context reuse, and parallel execution.
- [ ] External module APIs have real provider contract tests, not just stubs in consumer tests.
- [ ] Have integration tests without overriding public collaborators when verifying real wiring.
- [ ] `ApplicationModules.verify()` protects named interfaces and `allowedDependencies`.
- [ ] CI covers module state, startup side effects, AOP, async execution, security, and integration.

**Conclusion:** `@MockitoSpyBean` lets you observe a **real bean** in the Spring Test context, carrying the responsibility of accepting **real behavior**. Hazards arise not only at SUT invocation: constructors/`@PostConstruct`, `when(spy.method())`, AOP proxies, and async callbacks can all produce unintended side effects. In Spring Modulith, mock cross-module public collaborators with `@MockitoBean` when isolation is needed; keep internal logic real and assert database/`PublishedEvents` when proving behavior; spy only with an explicit contract reason. Pair this with `ApplicationModules.verify()`, transaction tests, and integration/CI gates so tests remain both safe and capable of catching real regressions.

### References

- [Spring Framework — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): WRAP vs REPLACE_OR_CREATE, `doReturn`, and AOP proxy/caching caveats.
- [Spring Framework — Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html): bean override strategies and Spring AOP lifecycle.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and mocking efferent dependencies.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): public module APIs, named interfaces, and dependency rules.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, registry, and test behavior.
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): spies, `when`, `doReturn`, `doThrow`, `verify`.

> Compatibility note: examples illustrate Spring Framework 6.2+, Spring Modulith, Mockito, JUnit 5, and Spring Data JPA. Details for overriding non-singletons, scoped proxies, or `FactoryBean` must be checked against your exact framework version. Entities, schemas, Spring Cache/AOP configurations, database fixtures, and external gateways must be added per project. Per the STEP_4 workflow, Gradle execution and specialist Content QA have not yet been run.
