# Stubbing Failure and Success Outcomes

## 1. Why Must We Test Both Success and Failure?

In a Spring Modulith application, the `orders` module may ask the `customers` module whether a customer is permitted to place an order. When receiving an **approved** result, `orders` persists the order and publishes `OrderPlaced`. When receiving a **rejected** result, the module must not create the order. When the collaborator suffers a **technical failure** — for example, the customer service or database is unavailable — the module must likewise not silently treat it as a valid check.

When writing tests, we often need to control the collaborator's response. **Stubbing** is configuring a test double to return a value or throw an exception when invoked with given data. With Mockito, the two most familiar forms are:

~~~java
when(customers.check(customerId))
        .thenReturn(EligibilityDecision.APPROVED);

when(customers.check(customerId))
        .thenThrow(new CustomerEligibilityUnavailableException());
~~~

Yet those two lines are only **test setup**, not test verification. What matters is verifying that the module under test reacted properly: which data was committed or rolled back, which events were published, which exception escaped, and whether any unwanted calls occurred.

In the **SPRING_MODULITH_VERIFICATION_TESTING** course, this topic belongs to the **Mocks and Spies** chapter. The overall objective is to build skill in verifying architectural boundaries with `ApplicationModules`, testing `@ApplicationModuleTest`, events, databases, and integrations, and placing these checks into CI quality gates to prevent invalid dependencies and regressions.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **success results**, **business rejections**, and **technical failures** before stubbing.
2. Use `thenReturn`, `thenThrow`, `doThrow`, `doReturn`, `thenAnswer`, and BDD APIs according to the right goal.
3. Write `STANDALONE` module tests that mock **cross-module public collaborators** while keeping real services, JPA repositories, and event publishers.
4. Test success paths, rejections, exceptions, contract data errors, and retry invocations.
5. Distinguish simulated Mockito outcomes from real transactions, post-commit callbacks, and real provider behavior.
6. Avoid stubbing the wrong parameters, un-injected mocks, strict stubbing pitfalls, spies calling real methods, and false-green tests.
7. Combine unit, module, contract, integration, and architecture tests in CI.

## 2. Three Kinds of Outcomes That Must Not Be Equated

A `CustomerEligibility.check(customerId)` method can lead to three groups of outcomes:

| Case | Example | Semantics | Expectation in the `orders` module |
| --- | --- | --- | --- |
| **Success** | Returns `APPROVED`. | The customer is eligible to proceed with business logic. | Save order, publish one `OrderPlaced`. |
| **Business rejection** | Returns `DENIED`. | The system checked successfully, but business rules disallow placing an order. | Do not save order, do not publish `OrderPlaced`, return an appropriate business error. |
| **Technical failure** | Throws `CustomerEligibilityUnavailableException`. | Eligibility could not be determined because the dependency failed. | Do not create order or confirmation event; let caller/retry policy handle properly. |

**`DENIED` is not equivalent to service unavailable.** If the `orders` module converts a timeout into `DENIED`, users receive a false business rejection. If it converts `DENIED` into a retryable exception, the system may pointlessly retry an already definitive refusal.

Another system might model technical failures with a `Result.Failure` type instead of throwing an exception. In that case, stub **the exact real contract**. This lesson chooses an `enum` for business decisions and an unchecked exception for technical errors for clear illustration.

### 2.1. Observable Behavior Matters More Than the Stub Line

~~~mermaid
flowchart TD
    A["orders.place(orderId, customerId)"] --> B["customers.check(customerId)"]
    B --> C{"Stub result"}
    C -->|"APPROVED"| D["Save order"]
    D --> E["publishEvent(OrderPlaced)"]
    C -->|"DENIED"| F["OrderRejectedException"]
    F --> G["No save, no publish"]
    C -->|"Throw technical exception"| H["Report dependency failure"]
    H --> G
~~~

The diagram assumes the code checks customer eligibility **before saving/publishing**. If in reality an error occurs after `publishEvent`, a `PublishedEvents` test may still record the publish call even though the transaction rolls back; after-commit and persistence behavior must be tested separately.

## 3. Designing the Example Along Valid Module Boundaries

Suppose the application root is `com.example.shop`. Under Spring Modulith's default module detection, direct subpackages are application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── customers
│   ├── api
│   │   ├── EligibilityDecision.java
│   │   ├── CustomerEligibility.java
│   │   ├── CustomerEligibilityUnavailableException.java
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
        └── OrderRepository.java
~~~

**Test boundary:** `orders` runs for real in `@ApplicationModuleTest(STANDALONE)`, while the `customers.api.CustomerEligibility` API is replaced with a mock. The test does not need to know how `customers.internal.CustomerRepository` or the `customers` module's database works.

~~~mermaid
flowchart LR
    T["@ApplicationModuleTest(orders)"] --> O["orders.OrderService REAL"]
    O --> C["customers.api.CustomerEligibility MOCK"]
    O --> R["orders.OrderRepository REAL"]
    O --> P["ApplicationEventPublisher REAL"]
    R --> DB[("Test database")]
    P --> EV["PublishedEvents"]
    X["customers.internal.CustomerEligibilityService"] -. "Not bootstrapped in STANDALONE" .-> C
~~~

### 3.1. Publishing the customers Module API

File `customers/api/EligibilityDecision.java`:

~~~java
package com.example.shop.customers.api;

public enum EligibilityDecision {
    APPROVED,
    DENIED
}
~~~

File `customers/api/CustomerEligibility.java`:

~~~java
package com.example.shop.customers.api;

import java.util.UUID;

public interface CustomerEligibility {
    EligibilityDecision check(UUID customerId);
}
~~~

File `customers/api/CustomerEligibilityUnavailableException.java`:

~~~java
package com.example.shop.customers.api;

public class CustomerEligibilityUnavailableException
        extends RuntimeException {

    public CustomerEligibilityUnavailableException(String message) {
        super(message);
    }
}
~~~

File `customers/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.customers.api;
~~~

In this example, `DENIED` is a normal contract outcome, whereas `CustomerEligibilityUnavailableException` expresses a system failure preventing verification. The `customers` module is responsible for implementing the interface in its `internal` package; the `orders` module does **not** access that repository or internal implementation.

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customers :: api"
)
package com.example.shop.orders;
~~~

The `allowedDependencies` rule permits `orders` to import the public API of `customers` and forbids importing `customers.internal.*`. **Mockito cannot fix violations of this boundary**; an independent `ApplicationModules.verify()` architecture test is required.

### 3.2. Repository and Event of the orders Module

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

    protected OrderEntity() {} // JPA constructor.

    public OrderEntity(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }

    public UUID getCustomerId() {
        return customerId;
    }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
~~~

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

These types are intentionally minimal to focus on success/failure paths. Production systems need aggregate lifecycles, unique constraints, transaction/concurrency handling, and proper event idempotency. The repository is an implementation belonging to **the `orders` module itself**, so it stays real in module integration tests.

### 3.3. Real Service Distinguishing approved, denied, and unavailable

File `orders/OrderRejectedException.java`:

~~~java
package com.example.shop.orders;

import java.util.UUID;

public class OrderRejectedException extends RuntimeException {

    public OrderRejectedException(UUID customerId) {
        super("Order rejected for customer " + customerId);
    }
}
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.customers.api.EligibilityDecision;
import com.example.shop.orders.events.OrderPlaced;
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
    private final ApplicationEventPublisher publisher;

    public OrderService(CustomerEligibility customers,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.customers = customers;
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId, UUID customerId) {
        var decision = Objects.requireNonNull(
                customers.check(customerId),
                "Customer eligibility response must not be null");

        if (decision == EligibilityDecision.DENIED) {
            throw new OrderRejectedException(customerId);
        }

        orders.save(new OrderEntity(orderId, customerId));
        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, customerId, Instant.now()));
    }
}
~~~

Service behavior per the contract:

- `APPROVED`: saves the order and publishes the event.
- `DENIED`: throws `OrderRejectedException`, **no save/no publish**.
- Collaborator throws `CustomerEligibilityUnavailableException`: the error propagates out of the service; because nothing was saved or published yet, no order is created.
- Collaborator returns `null` violating the contract: `Objects.requireNonNull` reports a configuration/data error instead of defaulting to approved or denied.

`@Transactional` takes effect when calls go through a Spring proxy. If you mock `OrderService` instead of mocking the `customers` collaborator, these branches **never execute for real**.

## 4. Choosing the Right Test Scope and Annotations

Spring Modulith supports `@ApplicationModuleTest` with these modes:

| BootstrapMode | Loaded context | Impact on mocking |
| --- | --- | --- |
| `STANDALONE` (default) | Module containing the test class. | Cross-module implementations are not loaded; `@MockitoBean` creates needed public API mocks. |
| `DIRECT_DEPENDENCIES` | Module under test and direct dependency modules. | Can use real `CustomerEligibility` to verify connections across modules. |
| `ALL_DEPENDENCIES` | Module under test and the entire dependency tree. | Broader test; should not be used just to dodge missing-bean errors. |

In Spring Framework 6.2+ (such as Spring Boot 3.4+):

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean CustomerEligibility customers;
~~~

`@MockitoBean` registers a mock **in the Spring Test `ApplicationContext`**, using the default `REPLACE_OR_CREATE` strategy. With `STANDALONE`, the `customers` implementation is absent from the context; Spring creates a new mock bean for the public interface to inject into the real `OrderService`.

**Do not use `@MockitoBean(enforceOverride = true)` in this scenario**, because that option requires a real bean to already be present to replace; when the external module is excluded from the context, the test may fail to start.

### 4.1. @Mock vs. @MockitoBean

~~~java
@Mock CustomerEligibility customers;       // Mockito unit test object.
@MockitoBean CustomerEligibility customers; // Spring context bean override.
~~~

`@Mock` in plain tests uses `MockitoExtension`/Mockito initialization; it does not put the mock into a Spring context. `@MockitoBean` is meant for tests with a Spring `ApplicationContext`, such as `@ApplicationModuleTest`.

In older Spring Boot versions without `@MockitoBean`, projects can use Spring Boot's version-appropriate `@MockBean`. Boot's `@MockBean`/`@SpyBean` were deprecated in 3.4 in favor of the Framework annotations; **do not swap imports without checking dependencies**.

## 5. Stubbing a Success Result

Basic pattern:

~~~java
when(customers.check(customerId))
        .thenReturn(EligibilityDecision.APPROVED);
~~~

It has two parts:

1. `when(customers.check(customerId))`: specifies the call to stub with the **exact customer ID**.
2. `thenReturn(APPROVED)`: supplies the result the `orders` module will receive in the test.

If `orders` accidentally calls `check(otherId)`, the specific stub will not match; with a Mockito mock returning an enum, the default is `null`, and the service code reports a contract violation rather than silently creating an order.

### 5.1. Complete Module Integration Test: Approved Branch

Place the test in `com.example.shop.orders`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.customers.api.EligibilityDecision;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderPlacementModuleTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    // Replace only the public collaborator of the customers module.
    @MockitoBean CustomerEligibility customers;

    @Test
    void approvedCustomerCreatesOrderAndOneEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        when(customers.check(customerId))
                .thenReturn(EligibilityDecision.APPROVED);

        service.place(orderId, customerId);

        verify(customers, times(1)).check(customerId);
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(order ->
                        assertThat(order.getCustomerId())
                                .isEqualTo(customerId));

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.customerId()).isEqualTo(customerId);
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.occurredAt()).isNotNull();
                });
    }
}
~~~

**Evidence gained:**

- **Interaction:** `orders` queried the exact `customerId` via the public API once.
- **Persistence:** the real `OrderRepository` observes the order saved by the real `OrderService`.
- **Publication:** the real Spring event publisher emitted exactly one `OrderPlaced` for that order.

The test requires Spring Data JPA, a test datasource/transaction manager, schema, and corresponding test dependencies. Do not attach an outer `@Transactional` if your broader goal is to observe the service transaction's commit or `AFTER_COMMIT` listeners.

### 5.2. Why Not Stop at verify(mock)?

~~~java
verify(customers).check(customerId);
~~~

This assertion is **not enough**: the service could query the right customer and then fail to save the order, save the wrong customer, or forget to publish the event. That is why the approved test combines **interaction**, **state**, and **event** assertions.

In module tests, do not mock `OrderRepository` or `ApplicationEventPublisher` if what you need to prove is DB persistence and Spring event publication.

## 6. Stubbing a Valid Business Rejection

This is a normal outcome of the interface, not a failed call:

~~~java
when(customers.check(customerId))
        .thenReturn(EligibilityDecision.DENIED);
~~~

Because the service defines `DENIED` as an explicit decision, the test must assert **no order and no event**.

In the same `OrderPlacementModuleTests`, add:

~~~java
@Test
void deniedCustomerDoesNotPersistOrPublish(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(customers.check(customerId))
            .thenReturn(EligibilityDecision.DENIED);

    assertThatThrownBy(() -> service.place(orderId, customerId))
            .isInstanceOf(OrderRejectedException.class)
            .hasMessageContaining(customerId.toString());

    verify(customers).check(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

Add the import when integrating into the test class:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
~~~

Avoid calling `thenThrow(...)` just to test a rejection if the real contract returns `DENIED`. If the test only stubs an exception, the production `if (decision == DENIED)` branch will **never run**, and regressions in that branch will go undetected.

### 6.1. Why Is "No Event" Valid in This Case?

In `OrderService.place`, the eligibility check runs **before** `orders.save` and `publisher.publishEvent`. Thus, on `DENIED`, execution never reaches the publish call.

Do not generalize a rule that "whenever a transaction rolls back, `PublishedEvents` is empty." When code calls `publishEvent` and rolls back afterward, the `PublishedEvents` observer may still see the call; whether an `AFTER_COMMIT` callback runs is a separate question.

## 7. Stubbing Exceptions: Technical Failures Are Not Business Rejections

Mockito lets a mock throw an exception:

~~~java
when(customers.check(customerId))
        .thenThrow(new CustomerEligibilityUnavailableException(
                "Customer service timed out"));
~~~

Tests of the `orders` module must prove the error is neither swallowed nor turned into an approved outcome:

~~~java
@Test
void unavailableCustomerServiceDoesNotPersistOrPublish(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    var failure = new CustomerEligibilityUnavailableException(
            "Customer service timed out");

    when(customers.check(customerId)).thenThrow(failure);

    assertThatThrownBy(() -> service.place(orderId, customerId))
            .isSameAs(failure);

    verify(customers).check(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

This test snippet belongs to the class in Section 5 and requires importing:

~~~java
import com.example.shop.customers.api.CustomerEligibilityUnavailableException;
~~~

Because the exception is raised **before writing data**, the test proves the service does not persist or publish. For a service that writes data **before** calling a collaborator that fails, the test must use a real transaction to check rollback and confirm the row was not committed.

### 7.1. thenThrow(instance) vs. thenThrow(Class)

Mockito supports two common forms:

~~~java
when(customers.check(customerId))
        .thenThrow(new CustomerEligibilityUnavailableException(
                "Unavailable"));

when(customers.check(customerId))
        .thenThrow(IllegalStateException.class);
~~~

With an **exception instance**, the test controls the message, cause, and object identity; this fits error-mapping tests. With an **exception class**, Mockito instantiates the exception using its supported mechanism; this fits when you only need to confirm the type and the class has a suitable constructor.

**Do not assert exact stack trace text.** Stack trace details are not a business contract and can change across runtimes or Mockito versions.

### 7.2. Mockito Disallows Throwing Arbitrary Checked Exceptions

If `CustomerEligibility.check(UUID)` **does not declare** `throws IOException`, stubbing:

~~~java
when(customers.check(customerId))
        .thenThrow(new IOException("timeout"));
~~~

may be rejected by Mockito with `MockitoException: Checked exception is invalid for this method!`. That comes from Java's checked-exception contract, not Spring Modulith.

The right approaches:

- Use **unchecked exceptions** defined by the public API for technical errors, such as `CustomerEligibilityUnavailableException`.
- If the interface truly declares checked exceptions, tests may stub a valid checked exception.
- Do not alter production signatures just to serve an artificial test; match the collaborator's real failure modes.

## 8. When to Use doThrow, doNothing, and doAnswer?

`when(...).thenThrow(...)` fits methods **with a return value**. For `void` methods, you cannot write `when(port.send(...))` because a `void` expression has no value to pass into `when`.

Suppose a cross-module port:

~~~java
public interface NotificationGateway {
    void sendOrderConfirmation(UUID orderId);
}
~~~

### 8.1. Failing Void Method

~~~java
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(notificationGateway)
        .sendOrderConfirmation(orderId);
~~~

`doThrow` is the right choice for `void` methods. The test then invokes the class executing the use case and asserts the exception or recovery policy, **not just the mock call count**.

### 8.2. Succeeding Void Method

Mockito mocks **do nothing** by default when a `void` method is called. If you want to state it explicitly:

~~~java
doNothing().when(notificationGateway)
        .sendOrderConfirmation(orderId);
~~~

`doNothing` is useful when highlighting a success branch or configuring chained behaviors. Normally, however, it is **unnecessary** for `void` methods on mocks; adding unused stubbings can also trigger warnings under strict stubbing.

### 8.3. doAnswer to Control Parameter-Dependent Responses

~~~java
doAnswer(invocation -> {
    UUID actualOrderId = invocation.getArgument(0);
    if (!actualOrderId.equals(orderId)) {
        throw new IllegalArgumentException("Unexpected order ID");
    }
    return null; // Void method.
}).when(notificationGateway)
  .sendOrderConfirmation(any(UUID.class));
~~~

`doAnswer` is helpful when the test double's behavior depends on inputs, attempt counts, or simulating callbacks. However, do not turn a mock into an **overly complex fake system** full of state, locks, and timers; a dedicated fake implementation with its own contract tests is usually easier to maintain.

### 8.4. Do Not Use doThrow to Mask a Real Side Effect That Already Happened

If a service calls `notificationGateway` **after the order commits**, throwing an exception from the mock only simulates the notification failing; it does not prove whether an email was or was not sent or whether the Event Publication Registry updated properly.

To test an `@ApplicationModuleListener` flow, you need a module/integration test with a committed transaction, the real listener loaded, and a mock/fake gateway at the receiving module's **I/O boundary**.

## 9. Success, Business Rejection, and Technical Failure in the Same Suite

A test suite should cover at least the following matrix:

| Scenario | Stub `check(customerId)` | `orders` DB | `OrderPlaced` | Expected exception |
| --- | --- | --- | --- | --- |
| Eligible customer | `APPROVED` | One order present. | Exactly one event. | None. |
| Rejected customer | `DENIED` | No new order. | None. | `OrderRejectedException`. |
| Customers service failure | `thenThrow(CustomerEligibilityUnavailableException)` | No new order. | None. | Technical exception. |
| Contract-violating null return | `thenReturn(null)` | None. | None. | `NullPointerException` from guard. |
| Wrong customer ID passed | Stub exact ID; service passes wrong ID. | Order must not be created. | None. | Contract guard/interaction assertion catches it. |
| Transient failure then retry | `thenThrow(...).thenReturn(APPROVED)` | Order exists only after successful attempt. | One matching event. | First attempt throws. |

**The matrix must match the production contract.** In a system using a typed `Result<Approved, Rejected, Unavailable>`, a failure may be a return value rather than an exception. Do not force every module to use the exact enum/exception of this example.

### 9.1. Testing Null to Catch Contract Violations

~~~java
@Test
void nullEligibilityResponseFailsClosed(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(customers.check(customerId)).thenReturn(null);

    assertThatThrownBy(() -> service.place(orderId, customerId))
            .isInstanceOf(NullPointerException.class)
            .hasMessageContaining("eligibility");

    verify(customers).check(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

An unstubbed mock typically returns `null` for enum/object return types. **Do not rely on default answers as an official business scenario**; when testing contract violations, stub `null` explicitly and assert the guard. If the system defines a clear business fallback, tests should reflect that policy instead of always throwing `NullPointerException`.

## 10. Stubbing Consecutive Outcomes: Fail First, Succeed Next

Mockito supports **consecutive stubbing** when a mock method is called multiple times with matching arguments:

~~~java
when(customers.check(customerId))
        .thenThrow(new CustomerEligibilityUnavailableException(
                "Temporary outage"))
        .thenReturn(EligibilityDecision.APPROVED);
~~~

The first call throws; the second call returns `APPROVED`. In the current `OrderService.place`, there is **no automatic retry inside the service**. Therefore, the test must explicitly call the service twice to simulate a caller retrying after failure:

~~~java
@Test
void explicitSecondAttemptSucceedsAfterTemporaryFailure(
        PublishedEvents events) {

    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    when(customers.check(customerId))
            .thenThrow(new CustomerEligibilityUnavailableException(
                    "Temporary outage"))
            .thenReturn(EligibilityDecision.APPROVED);

    assertThatThrownBy(() -> service.place(orderId, customerId))
            .isInstanceOf(CustomerEligibilityUnavailableException.class);

    assertThat(repository.existsById(orderId)).isFalse();

    // Explicit caller retry; this is NOT automatic retry.
    service.place(orderId, customerId);

    verify(customers, times(2)).check(customerId);
    assertThat(repository.existsById(orderId)).isTrue();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
}
~~~

This is an intentional scenario: the first attempt throws **before saving/publishing**, and the second records the order. In practice, retrying the same command requires idempotency/unique constraints; if the first attempt **already committed** while the caller failed to receive a response, retrying the entire use case could emit a duplicate event. Do not infer retry safety across all scenarios from this test alone.

### 10.1. If the Service Uses @Retryable or a Custom Retry Policy

Suppose production has `@Retryable` or Resilience4j retry at the boundary. Then a **single** call to `service.place(...)` may call the collaborator multiple times before returning.

A sound test should:

1. Load the **real bean via Spring proxy**, not instantiate the service with `new`, when testing AOP retry.
2. Configure the retry policy on the exact boundary used in production.
3. Stub the failure → success sequence matching the allowed attempts.
4. Assert the **final** DB/event outcome and collaborator invocation count.
5. Include a test exhausting the retry limit, verifying the right exception/fallback.

Do not add `@Retryable` to a service just to illustrate stubbing; retry must be a design choice accounting for idempotency, transactions, delay, jitter, and failure classification.

### 10.2. Behavior When a Stubbing Chain Ends

If you configure:

~~~java
when(customers.check(customerId))
        .thenReturn(EligibilityDecision.DENIED)
        .thenReturn(EligibilityDecision.APPROVED);
~~~

the first call returns `DENIED`, and the next call returns `APPROVED`; once the declared behaviors are exhausted, Mockito continues returning the last configured behavior for subsequent calls unless reconfigured. Do not write tests dependent on an arbitrary number of async callback or cache hits; explicitly determine the attempt count you want to verify.

## 11. BDDMockito: Same Idea, Given–When–Then Expression

Mockito provides a Behavior-Driven Development style API:

~~~java
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willThrow;

// Given: eligible decision.
given(customers.check(customerId))
        .willReturn(EligibilityDecision.APPROVED);

// When: execute real business logic.
service.place(orderId, customerId);

// Then: verify interaction contract and DB/event outcomes.
then(customers).should().check(customerId);
~~~

The result and semantics match `when(...).thenReturn(...)` + `verify(...)`. **BDDMockito does not by itself give higher coverage**; quality comes from assertions and choosing what to mock.

To stub an exception on a value-returning method:

~~~java
given(customers.check(customerId))
        .willThrow(new CustomerEligibilityUnavailableException(
                "Customer service down"));
~~~

For `void` methods, use BDD syntax like:

~~~java
willThrow(new IllegalStateException("SMTP down"))
        .given(notificationGateway)
        .sendOrderConfirmation(orderId);
~~~

**Note:** In `BDDMockito`, `willThrow` used with `given(...)` and `willThrow(...).given(mock).voidMethod()` have different overloads. Choose the syntax matching the method signature.

## 12. Stubbing by Parameters: A Common Bug Behind False-Green Tests

Compare the two styles:

~~~java
// Strict: decision applies only to the exact customer.
when(customers.check(customerId))
        .thenReturn(EligibilityDecision.APPROVED);

// Broad: any valid UUID is allowed.
when(customers.check(any(UUID.class)))
        .thenReturn(EligibilityDecision.APPROVED);
~~~

If `OrderService` has a bug and passes the wrong `customerId`, the second style still returns `APPROVED`; the test could unknowingly save an order for the wrong customer. Therefore:

- Stub exact inputs when **identity** is part of the contract.
- Use `eq(customerId)`, `argThat`, or `ArgumentCaptor` when describing complex conditions.
- If a method has multiple parameters and you use a matcher for one parameter, the remaining parameters must also be matchers in that same stub/verify call.
- Do not use `any()` merely to avoid clarifying fixture data.

### 12.1. Stubbing Multiple Customers with Different Results

~~~java
UUID approvedId = UUID.randomUUID();
UUID deniedId = UUID.randomUUID();

when(customers.check(approvedId))
        .thenReturn(EligibilityDecision.APPROVED);
when(customers.check(deniedId))
        .thenReturn(EligibilityDecision.DENIED);
~~~

When the same test performs two independent requests, you can verify the approved customer's order is created while the denied customer's order is rejected. If production passes the wrong ID, interaction checks or default results help catch the bug.

### 12.2. thenAnswer When Output Depends on Input

~~~java
Set<UUID> approvedCustomers = Set.of(approvedId);

when(customers.check(any(UUID.class)))
        .thenAnswer(invocation -> {
            UUID customerId = invocation.getArgument(0);
            return approvedCustomers.contains(customerId)
                    ? EligibilityDecision.APPROVED
                    : EligibilityDecision.DENIED;
        });
~~~

`thenAnswer` makes sense for multiple inputs following a simple rule. However, if an `Answer` accumulates dozens of branches, network timers, and hard-to-control state, a **fake collaborator** implementing the public interface with its own unit tests may be easier to maintain. Do not rewrite all of `customers`'s logic in a fake and assume it proves the real implementation.

## 13. Do Not Stub Failures by Mocking Implementation Details

Suppose instead of mocking `customers.api.CustomerEligibility`, a test mocks `customers.internal.CustomerRepository`:

~~~java
@MockitoBean
CustomerRepository customerRepository;
~~~

This is the **wrong boundary** if the `orders` module is importing an internal repository from `customers`: a mock may allow the context to boot, yet it still violates the boundary. The right design is for `orders` to call the public API while `customers` manages its own repository.

Likewise, in `orders` module tests, if you mock `OrderService`, `OrderRepository`, or `ApplicationEventPublisher` and only verify method calls, the tests no longer prove real transactions, DB persistence, and events.

| When testing `orders` | Should it be mocked/faked? | Reason |
| --- | --- | --- |
| `customers.api.CustomerEligibility` | **Yes**, if the goal is isolating `orders`. | Public collaborator owned by another module. |
| `orders.OrderService` | **No**. | This is the system under test. |
| `orders.internal.OrderRepository` | No in DB module integration tests. | Real JPA/persistence is needed for verification. |
| `ApplicationEventPublisher` | No when testing `PublishedEvents`. | Real event pipeline is needed. |
| External HTTP client inside `customers` | Can be faked in `customers` tests. | I/O boundary, needing separate adapter/contract tests. |

### 13.1. A Mocked Success Does Not Prove the Real Provider Succeeds

`when(customers.check(id)).thenReturn(APPROVED)` only establishes an **assumed precondition**. It does not prove the real `CustomerEligibilityService` returns `APPROVED` for valid data, that database queries are right, or that external credentials remain valid.

Therefore you need:

- Provider module tests for `customers` with active/blocked customer data.
- Contract tests for the public API and error mapping.
- Integration tests loading real `orders` + `customers` when confirming wiring.

A mocked failure also does not prove the real provider always throws that exact exception: tests must rely on a **documented and verified public contract**.

## 14. Mock or Spy When Simulating Failures?

A **Mock** does not invoke real implementations unless configured to do so. A **Spy** normally calls real methods when unstubbed.

In Spring Framework 6.2+:

~~~java
@MockitoBean
CustomerEligibility customers; // Create/replace bean with a mock.

@MockitoSpyBean
SomeRealComponent component;    // Wrap a real bean.
~~~

`@MockitoSpyBean` requires **an exact real bean**. In `@ApplicationModuleTest(STANDALONE)` for `orders`, the `customers` implementation is not loaded; `@MockitoSpyBean CustomerEligibility` therefore cannot be used to fix missing-bean errors.

### 14.1. Pitfall of Stubbing a Spy with when(...)

~~~java
when(spy.expensiveOperation())
        .thenReturn(result);
~~~

With a spy, `expensiveOperation()` can execute **during setup**, causing HTTP/DB side effects or exceptions before the test even reaches its `When` phase. When you want to stub a spy **without calling the real method during stubbing**, use:

~~~java
doReturn(result).when(spy).expensiveOperation();
doThrow(new IllegalStateException("Simulated"))
        .when(spy).expensiveOperation();
~~~

These snippets illustrate syntax and require real `spy`, `result`, and method definitions. If the spied bean has Spring AOP such as `@Cacheable`, `@Transactional`, or `@Retryable`, stubbing through a proxy may behave differently from stubbing the spy target directly. Spring Framework documentation points to `AopTestUtils.getUltimateTargetObject(...)` when you need to unwrap proxies before stubbing.

**Do not pick a spy merely to simulate an exception.** For cross-module collaborators with no real bean present, `@MockitoBean` + `thenThrow` is simpler and avoids unintended side effects.

## 15. Strict Stubbing, Resets, and Test Isolation

### 15.1. Unused Stubbings

For example:

~~~java
when(customers.check(approvedId))
        .thenReturn(EligibilityDecision.APPROVED);

// Yet the test calls the service with a different customerId.
service.place(orderId, otherCustomerId);
~~~

Depending on Mockito/test-runner strictness, the test may fail with `PotentialStubbingProblem` or `UnnecessaryStubbingException`, or the service may receive `null` due to mismatched input. Do not fix this by turning every stub into `lenient()`:

~~~java
lenient().when(customers.check(any(UUID.class)))
        .thenReturn(EligibilityDecision.APPROVED);
~~~

That hides wrong-parameter bugs and dead stubbings. Use `lenient()` only with an **explicit reason**, such as shared setup across tests where some tests legitimately skip the collaborator; even better is usually **moving each stub into the test that needs it**.

### 15.2. Resetting Mocks Is Not Cleaning the Database

`@MockitoBean` in Spring Framework supports resetting mocks between test methods; by default it resets `AFTER`. However:

- JPA records may persist if tests do not roll back or clean fixtures.
- The Event Publication Registry may hold publications from prior tests.
- Async callbacks may keep running after mocks reset.
- Tests sharing a Spring context can contend on the same mock if run in parallel without care.

Use distinct `UUID.randomUUID()` values, isolated database fixtures, conditional waits for async work, and avoid test execution-order dependencies. Do not call `Mockito.reset(mock)` mid-test if you still need existing stubbings or interactions.

### 15.3. Multiple Beans Sharing the Same Interface

If the context has two `CustomerEligibility` beans, mocking by type can be ambiguous. Use a qualifier or name:

~~~java
@MockitoBean(name = "retailCustomerEligibility")
CustomerEligibility customers;
~~~

Also ensure `OrderService`'s constructor injection uses the matching bean name/qualifier. When multiple tests override the same bean, consistent field naming helps Spring reuse the cached test context instead of creating extra contexts.

## 16. Transactions: Stubbing a Failure Does Not Automatically Prove Rollback

A test like:

~~~java
when(customers.check(customerId))
        .thenThrow(new CustomerEligibilityUnavailableException(
                "Unavailable"));

assertThatThrownBy(() -> service.place(orderId, customerId))
        .isInstanceOf(CustomerEligibilityUnavailableException.class);
~~~

only proves the exception escaped. To prove data **did not commit**, you must assert against the real repository/datasource.

### 16.1. Failing Before Writing Data vs. Failing After Writing Data

In our example service, the collaborator is called **before** `orders.save` and `publishEvent`. When the stub throws, the service aborts prior to side effects; empty DB/event state follows naturally from that code path.

Another service might do:

~~~java
@Transactional
public void place(UUID orderId, UUID customerId) {
    orders.save(new OrderEntity(orderId, customerId));
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(), orderId, customerId, Instant.now()));
    customers.check(customerId); // Exception after save + publish.
}
~~~

When mocking `customers.check` to throw an unchecked exception, the source transaction can roll back so the row is not persisted. However, **the `publishEvent` call already happened**; a `PublishedEvents` observer may still count that event even though `AFTER_COMMIT` callbacks do not run.

**Do not apply `assertThat(PublishedEvents).isEmpty()` to that late-failure branch.** You must separate three checks:

1. Was the publisher called?
2. Did the source transaction commit?
3. Did `AFTER_COMMIT` listeners or the publication registry complete/persist properly?

### 16.2. Class-Level @Transactional on Tests Can Distort Commit Timing

With `@ApplicationModuleTest`, adding `@Transactional` on the test class causes Spring Test to open an outer transaction and roll it back at the end. Service calls then join the test transaction, so after-commit callbacks do not run between assertions.

When tests need explicit commit/rollback behavior:

- Prefer tests **without an outer transaction**, calling the service through a Spring proxy.
- Or control boundaries via `TransactionTemplate` or `TestTransaction`.
- For async `@ApplicationModuleListener`, use `Scenario` or Awaitility and check real side effects.

Stubbing an error accurately is not enough if the test's transaction setup fails to reflect production.

## 17. When Errors Occur in Listeners or I/O Adapters

If `orders` only publishes `OrderPlaced`, the `notifications` module may listen via:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    notificationGateway.sendOrderConfirmation(event.orderId());
}
~~~

In the producer module test for `orders`, **there is no need to mock `notifications`'s listener** because external listeners are normally not loaded in `STANDALONE`. Use `PublishedEvents` to verify the producer.

When testing the receiving module:

1. Place `@ApplicationModuleTest` in `notifications` or an integration test loading the listener.
2. Keep the listener real; mock/fake **`NotificationGateway` at the I/O boundary**.
3. For success, stub the void method (usually `doNothing` is unneeded) and assert module completion/side effects.
4. For failure, `doThrow(...)` so the callback fails and the publication stays incomplete in the registry.
5. Publish the event inside a **really committed** transaction; await the async callback via `Scenario`/Awaitility.
6. For retries, prove side effects are not duplicated using idempotency keys/durable markers.

**A `verify(notificationGateway).sendOrderConfirmation(id)` does not prove the real email provider received the request**, nor does it prove the Event Publication Registry marked the publication completed. Dedicated integration/contract tests are needed for the adapter and storage.

## 18. Separating Module Tests from Contract/Integration Tests

A mock is a conditional promise: "if `CustomerEligibility` returns `APPROVED` or throws this exception, `OrderService` reacts properly." It **does not prove the real provider obeys that assumption**.

For example, the real provider might:

- Return `DENIED` for locked customers.
- Throw `CustomerEligibilityUnavailableException` when the database is down.
- Return `null` due to serialization or mapping bugs.
- Stall, time out, or return inconsistent results under concurrent updates.

To prevent consumer tests from inventing an imaginary contract:

| Test | Real beans running | Meaning |
| --- | --- | --- |
| `orders` module test with `@MockitoBean CustomerEligibility` | `OrderService`, JPA, publisher. | Reaction to stubbed approved/denied/error cases. |
| `customers` module test | `CustomerEligibilityService`, `customers` repository/provider. | Real implementation conforms to the public contract. |
| `orders` + `customers` `DIRECT_DEPENDENCIES` | Public API and real implementations of both modules. | Real wiring and interaction unmasked by mocks. |
| Architecture test | Module dependency model. | No illegal imports or cycles. |
| External adapter integration | Real HTTP/DB/broker client in a test harness. | Protocol, serialization, timeouts/retries are right. |

### 18.1. Wiring Test Without Mocking the Public API Under Verification

~~~java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealCustomersTests {

    @Autowired OrderService service;
    @Autowired OrderRepository orders;
    @Autowired CustomerFixture customersFixture;

    @Test
    void realActiveCustomerCanPlaceOrder() {
        UUID customerId = customersFixture.createActiveCustomer();
        UUID orderId = UUID.randomUUID();

        service.place(orderId, customerId);

        assertThat(orders.existsById(orderId)).isTrue();
    }
}
~~~

`CustomerFixture` here is a **test fixture you must implement** and expose properly in the test context, not a built-in Spring Modulith class. When testing wiring, do not declare `@MockitoBean CustomerEligibility`, as that replaces the very real bean you want to verify.

## 19. Verifying Architecture with ApplicationModules

Stubbing does not permit accessing another module's internal implementation. Each module should call only validly exposed APIs; here, `customers :: api`.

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

`verify()` checks module dependency rules, unexposed APIs, and module cycles per Spring Modulith. It does not invoke `CustomerEligibility.check`, knows nothing about Mockito stubs, and does not prove the source transaction committed.

**Both architecture tests and behavior tests are required in CI**: a test mocking success/failure can pass even if `orders` accidentally imports `customers.internal.CustomerRepository`; `ApplicationModules.verify()` guards that boundary.

## 20. CI Quality Gate Matrix

| Quality gate | Scenario | What must be proven |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(...).verify()`. | No invalid named-interface dependencies or cycles. |
| **Unit logic** | Validation and approved/denied branches in a single class. | Logic is right without a Spring context. |
| **Module happy path** | `@MockitoBean` returns `APPROVED`. | DB persists properly, exactly one `OrderPlaced`. |
| **Module business rejection** | `thenReturn(DENIED)`. | `OrderRejectedException`, no save/no publish. |
| **Module technical failure** | `thenThrow(UnavailableException)`. | Proper technical exception, no save/no publish if failure precedes side effects. |
| **Contract violation** | `thenReturn(null)` or unmatched inputs. | Does not accept false success; fails closed properly. |
| **Explicit retry** | `thenThrow(...).thenReturn(APPROVED)`. | Second attempt succeeds, no duplicate event/order. |
| **Provider module test** | Real `customers` returns decisions from DB. | Provider matches the stubbed contract. |
| **Wiring integration** | Loads real `orders` + `customers`. | Bean resolution/transactions/semantics are right. |
| **Listener/registry** | Post-commit listener fails then recovers. | Target-based publication, idempotency. |
| **Adapter contract** | Real DB/HTTP/broker client handles errors. | Timeouts, status mapping, serialization are right. |

Fast tests (unit, architecture, module) can run on every pull request. Database/adapter/broker tests should run in an appropriate integration stage and serve as mandatory gates for contract or transaction changes.

**CI should not merely count tests containing `thenReturn` and `thenThrow`.** Quality comes from distinguishing outcomes, asserting final data, testing error paths, verifying provider contracts, and enforcing dependency boundaries.

## 21. Common Anti-Patterns

### 21.1. Using thenThrow for Every Non-Success Case

~~~java
when(customers.check(customerId))
        .thenThrow(new IllegalStateException("Rejected"));
~~~

If the public contract returns `DENIED`, this mock simulates the **wrong business branch**. Change it to `thenReturn(DENIED)` and assert `OrderRejectedException`.

### 21.2. Using thenReturn(false) for Infrastructure Errors

For boolean-returning interfaces, `false` usually means ineligible; do not use it in place of a timeout if business rules disallow that. Design a typed result or exception clarifying **unknown outcome** vs. **determined ineligible**.

### 21.3. Mocking the Service Under Test Itself

~~~java
@MockitoBean OrderService service;
~~~

Then `service.place(...)` runs no real logic, and the test may only verify stubs on the `OrderService` mock itself.

### 21.4. Mocking the Repository in Tests Claiming to Verify the Database

~~~java
@MockitoBean OrderRepository repository;
~~~

`verify(repository).save(...)` does not prove JPA mappings, schemas, transactions, or committed rows. Use a real repository/datasource in `@ApplicationModuleTest` if that is the goal.

### 21.5. Mocking the Publisher and Expecting PublishedEvents to See Events

~~~java
@MockitoBean ApplicationEventPublisher publisher;
~~~

This replaces the real event infrastructure, preventing `PublishedEvents` from observing the actual publish flow under verification.

### 21.6. Stubbing the Wrong Parameter and Switching to any() to Turn Tests Green

The bug may be production passing the wrong ID. Inspect fixtures and interactions before relaxing matchers.

### 21.7. Using a Mockito Spy as a Mock Without a Real Bean

`@MockitoSpyBean` requires an existing bean; in `STANDALONE`, cross-module collaborators are typically excluded from the context.

### 21.8. Calling when(spy.realMethod()) and Accidentally Running I/O

Use `doReturn`/`doThrow` when stubbing a spy without invoking the real method during setup, or switch to mocking a public port if the goal is simply isolating an external dependency.

### 21.9. Asserting an Exception Without Checking State/Events

A service may have already persisted data or published events before failing. `assertThatThrownBy` alone does not prove rollback, non-duplication, or absence of side effects.

### 21.10. Treating a thenThrow-thenReturn Chain as Proof of Automatic Retry

Chained stubs only vary results across invocations. Automatic retries must be configured and tested separately; a test calling the service twice is a **manual retry**, not a Spring Retry test.

## 22. Practical Exercise

The `checkout` module in a Spring Modulith app calls the public API `payments.api.PaymentAuthorization.authorize(orderId, amount)` before confirming a transaction. The API has these outcomes:

- `AuthorizationResult.APPROVED`: payment authorized.
- `AuthorizationResult.DECLINED`: provider returned a business decline.
- `PaymentProviderUnavailableException`: provider unreachable; whether payment succeeded is unknown.

`CheckoutService` saves `CheckoutEntity` and publishes `CheckoutCompleted` **only if approved**.

### Questions

1. For an approved customer, what do you stub and what do you assert?
2. For `DECLINED`, why is `thenReturn(DECLINED)` more accurate than `thenThrow(...)` when the API returns an enum?
3. If the provider times out, why shouldn't `PaymentProviderUnavailableException` be converted into `DECLINED`?
4. If `authorize` were a `void` method, which Mockito syntax would you use to simulate an error?
5. If you want the first call to time out and the second to return `APPROVED`, how should you stub? Does that prove automatic retry?
6. Why shouldn't `CheckoutRepository` and `ApplicationEventPublisher` be mocked in an `@ApplicationModuleTest` verifying DB/events?
7. If `checkout` imports `payments.internal.PaymentRepository`, does mocking the repository make the dependency valid?
8. If real `PaymentAuthorization` can return `DECLINED` yet all consumer tests stub `APPROVED`, what additional tests are needed?

### Suggested Answers

1. `when(paymentAuthorization.authorize(...)).thenReturn(APPROVED)`; assert the checkout is persisted properly and exactly one `CheckoutCompleted` is published, and verify the exact order/amount.
2. `DECLINED` is a **successfully processed business refusal**, not an infrastructure exception.
3. A timeout represents an **indeterminate status** requiring reconciliation/idempotency; mapping it to `DECLINED` can corrupt business state and hide faults.
4. `doThrow(exception).when(mock).voidMethod(...)`.
5. `when(...).thenThrow(...).thenReturn(APPROVED)`; code or the test must execute a real second invocation, and you must account for the possibility that the provider already charged on the first attempt.
6. Because real JPA and the real event publisher are needed to verify persistence, transactions, and publication; mocks only prove method calls.
7. No. Call the public API/named interface of `payments` and run `ApplicationModules.verify()`.
8. Provider module/contract tests for `payments` and real `checkout` + `payments` integration tests covering approved/declined/unavailable.

## 23. Checklist Before Writing Stubs

- [ ] Distinguished **success**, **business rejection**, and **technical failure** in the contract.
- [ ] Know which module is the system under test and which module owns the collaborator's public API.
- [ ] Never mock internal implementations or repositories of another module to mask boundary violations.
- [ ] Use `@MockitoBean` for beans in a Spring context; `@Mock` for pure unit tests per supported version.
- [ ] Never use `@MockitoSpyBean` without a real bean to wrap.
- [ ] Use `thenReturn` for success values and contract-defined business rejections.
- [ ] Use `thenThrow` for valid exceptions the collaborator can throw.
- [ ] Use `doThrow` for `void` methods; avoid `when(voidCall)`.
- [ ] Checked exceptions in stubs match the Java method signature.
- [ ] Stub parameters specifically enough to catch the service passing the wrong ID.
- [ ] Cover happy paths, rejections, technical exceptions, and invalid contract data.
- [ ] When using sequential stubbing, account for invocation counts and do not confuse it with automatic retries.
- [ ] Assert database, event, and exception outcomes instead of stopping at `verify(mock)`.
- [ ] Do not mock repositories/publishers when real JPA or `PublishedEvents` is the target.
- [ ] If failures occur after `publishEvent`, distinguish publishing from `AFTER_COMMIT` callbacks.
- [ ] Have explicit transaction commit/rollback tests without accidentally wrapping the whole test in a rollback transaction.
- [ ] For async listeners, wait conditionally and verify side effects/Registry separately.
- [ ] Have provider module tests and at least one wiring/integration test without overriding the mocked public API.
- [ ] Run `ApplicationModules.verify()` to protect `allowedDependencies` and public named interfaces.
- [ ] Manage test isolation, mock resets, database fixtures, and CI quality gates independently.

**Conclusion:** Stubbing simulates **the output of a collaborator at a test boundary**, rather than being the goal of the test itself. With Spring Modulith, use `@MockitoBean` to control valid, rejected, and technical failure outcomes from another module's public API; keep services, repositories, and event publishers real when verifying a module. Combining assertions on **state, exceptions, and publication**, then adding contract/integration tests alongside `ApplicationModules.verify()`, protects both business behavior and architectural boundaries.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, mocking efferent dependencies, and `Scenario`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, publication registry, and retries.
- [Spring Framework — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): replace-or-create, qualifiers, AOP proxies, and stubbing spies.
- [Mockito API — Mockito](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): `when`, `thenReturn`, `thenThrow`, `doThrow`, `doAnswer`, consecutive stubbing, and verification.

> Note: Illustrative code assumes Spring Framework 6.2+, Spring Modulith, Spring Data JPA, and a compatible test database environment. This lesson was authored at STEP_4 and has not yet undergone Gradle execution or specialist Content QA. When applying it, double-check your project's dependencies, schema, transaction manager, and actual retry policies.
