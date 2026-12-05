# Avoiding Verification of Unspecified Call Order

## 1. When a Test Is Syntactically Right Yet Targets the Wrong Thing

In Mockito, `InOrder` lets you assert that calls occur in a particular sequence. For example:

~~~java
InOrder inOrder = inOrder(pricing, customers);
inOrder.verify(pricing).quoteFor(skuId);
inOrder.verify(customers).canPlaceOrder(customerId);
~~~

This code checks that the price quote call happens before the customer eligibility call. Ask yourself, however: **does the business require that order?** If the two operations are independent, and regardless of which runs first the order still gets the right price, the customer is still validated, data is still persisted, and `OrderPlaced` is still published, the test has added a constraint that is not in the contract.

Typical consequences:

- A harmless refactoring — swapping two independent calls — breaks the test.
- Developers must fix tests even though there is no business bug.
- Tests block optimizations, parallel execution, or caching.
- Many calls are verified while final data and events receive few assertions.
- CI suffers false alarms, wasting time and eroding trust in checks that truly matter.

**Principle:** Verify ordering only when **order is an explicitly specified part of the contract**: a business rule, security policy, protocol, or data constraint. If the contract only requires that tasks execute and outcomes are right, verify **the required calls + final state**, without enforcing an accidental implementation order.

This lesson belongs to the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course. The course builds skills in verifying Spring Modulith architectural boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. In this context, ordering between two **cross-module collaborators** and execution order within a module must be distinguished carefully.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **specified order**, **accidental code order**, and **order unguaranteed due to async processing**.
2. Explain how `Mockito.inOrder(...)` and `InOrder.verify(...)` work and their limits.
3. Write `@ApplicationModuleTest(STANDALONE)` using `@MockitoBean` at public boundaries without **over-verifying** independent call order.
4. Combine Mockito interaction checks with JPA state, `PublishedEvents`, and business failure testing.
5. Use `InOrder` only for cases such as **permission checks before side effects** or protocol-mandated step sequences.
6. Understand **partial order** (certain steps must precede another) vs. enforcing **total order** (every step strictly serialized).
7. Avoid using invocation order to claim transaction commits, `AFTER_COMMIT` callbacks, broker ordering, or exactly-once side effects.
8. Add appropriate architecture tests, provider contract tests, integration tests, and CI quality gates.

## 2. Three Kinds of Ordering to Distinguish

| Type | Description | Should you verify with InOrder? |
| --- | --- | --- |
| **Contract-mandated order** | Permission/consent check required before calling a gateway with side effects; protocol mandates `begin → send → ack`. | **Possibly**, at the right boundary; outcomes must still be asserted. |
| **Unspecified implementation order** | Checking customer then fetching price, or fetching price then checking customer, when the two lookups are independent. | **No**. Verify arguments and assert outcomes. |
| **Unguaranteed execution order** | Two async `@ApplicationModuleListener`s reacting to the same event, or multiple workers/retries on a broker. | **Do not infer from InOrder**; design sequencing/ordering explicitly if business requires it. |

Example with the same outcome:

~~~text
Option A:
  pricing.quoteFor(SKU)
  customers.canPlaceOrder(customer)
  orders.save(order)
  publishEvent(OrderPlaced)

Option B:
  customers.canPlaceOrder(customer)
  pricing.quoteFor(SKU)
  orders.save(order)
  publishEvent(OrderPlaced)

Contract (if the two lookups are independent):
  - exact SKU is quoted
  - exact customer is verified
  - only save and publish event when eligible
  - final amount is accurate
  - DOES NOT specify which of the two lookups starts first
~~~

A test mandating Option A can fail against Option B, even though both satisfy every clause of the stated contract.

### 2.1. "Unspecified" Differs from "Anything Goes"

Not verifying the order between **two lookups** does not mean ignoring the rule **only save the order after verifying eligibility**. Genuine causal relationships still matter:

- Do not accept `DENIED` and still save the order.
- Do not emit `OrderPlaced` for a rolled-back transaction when testing post-commit side effects.
- Do not charge before knowing the customer is authorized to pay.

Choose assertions that express that exact relationship. Often, **asserting no row/event exists after failure** is stronger than verifying a sequence of internal helper calls.

## 3. What Does Mockito InOrder Actually Measure?

Mockito allows:

~~~java
InOrder order = inOrder(mockA, mockB);

order.verify(mockA).firstAction();
order.verify(mockB).secondAction();
~~~

It checks **the order of invocations Mockito observed on the passed mocks**, not the entire business flow across all components. Easily overlooked points:

1. `order.verify(...)` only observes **mocks/spies** passed into `InOrder`; it does not automatically observe databases, transactions, brokers, or unspied real services.
2. Mockito supports verifying a **subsequence of invocations**: unless instructed otherwise, additional calls may exist.
3. `order.verifyNoMoreInteractions()` has specific semantics for unverified interactions relative to order; it is not proof that "the whole system has no remaining work."
4. A call succeeding on a mock does not mean a network request succeeded at a broker/provider.
5. If a callback runs on another thread, observed order depends on scheduling; tests can flake even when business logic is right.

### 3.1. Simple Ordering Example

~~~java
Gateway gateway = mock(Gateway.class);
Audit audit = mock(Audit.class);

gateway.prepare();
audit.recordPreparation();
gateway.submit();

InOrder order = inOrder(gateway, audit);
order.verify(gateway).prepare();
order.verify(audit).recordPreparation();
order.verify(gateway).submit();
~~~

This is solely a syntax example; declare `Gateway` and `Audit` appropriately in a unit test. **Do not add `InOrder` to a test just because three methods happen to be written in those three lines.** First have a contract clause explaining why audit must sit between prepare and submit.

## 4. Designing the Spring Modulith Example Along Real Boundaries

Suppose `ShopApplication` is in `com.example.shop`. Two modules provide APIs used by the `orders` module:

- `pricing` provides `PriceQuoteService.quoteFor(skuId)`.
- `customers` provides `CustomerEligibility.canPlaceOrder(customerId)`.
- `orders` uses the results to save orders and publish `OrderPlaced`.

~~~text
com.example.shop
├── ShopApplication.java
├── pricing
│   ├── api
│   │   ├── PriceQuote.java
│   │   ├── PriceQuoteService.java
│   │   └── package-info.java
│   └── internal
│       ├── PriceQuoteServiceImpl.java
│       └── PriceRepository.java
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
    ├── internal
    │   ├── OrderEntity.java
    │   └── OrderRepository.java
    └── events
        ├── OrderPlaced.java
        └── package-info.java
~~~

Desired dependency model:

~~~mermaid
flowchart LR
    O["orders.OrderService"] --> P["pricing.api.PriceQuoteService"]
    O --> C["customers.api.CustomerEligibility"]
    O --> R["orders.internal.OrderRepository"]
    O --> E["ApplicationEventPublisher"]
    T["@ApplicationModuleTest orders"] -.->|"@MockitoBean"| P
    T -.->|"@MockitoBean"| C
    T --> O
    R --> DB[("Test database")]
    E --> EV["PublishedEvents"]
~~~

In `STANDALONE`, `orders` runs for real; implementation beans belonging to `pricing` and `customers` are not bootstrapped, so we replace their **public interfaces** with mocks. That is why module tests maintain isolation without mocking `OrderService` itself, the database, or the publisher.

### 4.1. Defining Public APIs

File `pricing/api/PriceQuote.java`:

~~~java
package com.example.shop.pricing.api;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceQuote(BigDecimal amount, String currency) {
    public PriceQuote {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
~~~

File `pricing/api/PriceQuoteService.java`:

~~~java
package com.example.shop.pricing.api;

import java.util.UUID;

public interface PriceQuoteService {
    PriceQuote quoteFor(UUID skuId);
}
~~~

File `pricing/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.pricing.api;
~~~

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

`orders` imports only the two public APIs; it knows no implementation class names, repositories, or schemas of external modules.

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "pricing :: api",
        "customers :: api"
    }
)
package com.example.shop.orders;
~~~

These names correspond to application modules detected by direct subpackages in this example; in a project using a different detection strategy, check against the actual module model.

## 5. Business Code: Two Independent Lookups, One Final Decision

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;
    private UUID customerId;
    private UUID skuId;

    @Column(precision = 19, scale = 2, nullable = false)
    private BigDecimal total;

    private String currency;

    protected OrderEntity() {}

    public OrderEntity(UUID id, UUID customerId,
                       UUID skuId, BigDecimal total,
                       String currency) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.skuId = Objects.requireNonNull(skuId);
        this.total = Objects.requireNonNull(total);
        this.currency = Objects.requireNonNull(currency);
    }

    public UUID getCustomerId() { return customerId; }
    public UUID getSkuId() { return skuId; }
    public BigDecimal getTotal() { return total; }
    public String getCurrency() { return currency; }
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

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal amount,
        String currency,
        Instant occurredAt
) {}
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

### 5.1. OrderService Implemented in Order A — Quote First, Then Customer Check

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.pricing.api.PriceQuoteService;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final PriceQuoteService pricing;
    private final CustomerEligibility customers;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(PriceQuoteService pricing,
                        CustomerEligibility customers,
                        OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.pricing = pricing;
        this.customers = customers;
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId, UUID skuId, UUID customerId) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(skuId);
        Objects.requireNonNull(customerId);

        // Two lookups whose order can be swapped under the example contract.
        var quote = pricing.quoteFor(skuId);
        boolean eligible = customers.canPlaceOrder(customerId);

        if (!eligible) {
            throw new OrderRejectedException();
        }
        if (quote == null || quote.amount().signum() <= 0) {
            throw new IllegalArgumentException("Invalid price quote");
        }

        orders.save(new OrderEntity(
                orderId, customerId, skuId,
                quote.amount(), quote.currency()));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, customerId,
                quote.amount(), quote.currency(), Instant.now()));
    }
}
~~~

The example intentionally does not mandate **pricing before customers** or vice versa: the two collaborators are independent and incur no billed side effects in this model. The use case contract requires only a valid order when both price and eligibility are valid.

If `PriceQuoteService` charges per call, has quotas, returns time-sensitive prices, or may only be called after consent, **ordering can become part of a real contract**. In that case, document the rule before writing verification. Do not assume from API names that every order is harmless.

### 5.2. Option B — Swapping the Two Lookups While Keeping Behavior Identical

A refactoring might replace the start of the method with:

~~~java
boolean eligible = customers.canPlaceOrder(customerId);
var quote = pricing.quoteFor(skuId);

if (!eligible) {
    throw new OrderRejectedException();
}
if (quote == null || quote.amount().signum() <= 0) {
    throw new IllegalArgumentException("Invalid price quote");
}

// Remaining save + publish stays identical.
~~~

This is a **replacement snippet**, not a second method coexisting in production. When both lookups return valid results, final data and events do not change. A test verifying the right contract must **pass with either option**.

On error paths, changing order can alter how many collaborator calls occur or which exception surfaces first. That can only be treated as equivalent if the contract **makes no promise on ordering/error precedence** and no forbidden side effect occurs. Those factors must be evaluated in use case design rather than ignored casually.

## 6. Bad Test: InOrder Freezing an Implementation Detail

~~~java
@Test
void fragileOrderVerification() {
    UUID skuId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    when(pricing.quoteFor(skuId))
            .thenReturn(new PriceQuote(
                    new BigDecimal("100000.00"), "VND"));
    when(customers.canPlaceOrder(customerId))
            .thenReturn(true);

    service.place(orderId, skuId, customerId);

    InOrder sequence = inOrder(pricing, customers);
    sequence.verify(pricing).quoteFor(skuId);
    sequence.verify(customers).canPlaceOrder(customerId);
}
~~~

In a module test with the corresponding beans/fixtures, this test will **pass with Option A** and **fail with Option B**, even though both satisfy the ordering contract. Without a requirement to check price before eligibility, `sequence.verify(pricing)...` turns an **implementation detail into the test's API**.

### 6.1. Harm During Refactoring

Suppose the team optimizes the system:

- Check customer eligibility first to fail fast.
- Cache prices and skip a lookup call.
- Combine two steps into an application service returning a single result.
- Run lookups in parallel when there is no data dependency.

When these changes do not alter the contract or outcomes, an `InOrder` test blocks valid refactorings. Too many such tests make the suite brittle and encourage editing tests instead of evaluating real correctness.

### 6.2. Why Does Passing InOrder Still Not Suffice?

Even when the current order holds, `InOrder` **does not assert**:

- `OrderEntity` was persisted with the right price.
- The transaction actually committed.
- `OrderPlaced` carries the right `orderId` and amount.
- No extra call went to customer or pricing with the wrong ID if unchecked.
- Real `customers`/`pricing` modules conform to the stubbed contracts.

A test that only counts/orders mocks can pass even if `orders.save` is deleted.

## 7. The Test to Write: Verify Both API Contracts, Assert Real State/Events

Place the test class in `com.example.shop.orders`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.pricing.api.PriceQuote;
import com.example.shop.pricing.api.PriceQuoteService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderModuleBehaviorTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    // Public collaborators belonging to two modules outside orders.
    @MockitoBean PriceQuoteService pricing;
    @MockitoBean CustomerEligibility customers;

    @Test
    void persistsOrderAndPublishesEventWithValidInputs(
            PublishedEvents publishedEvents) {

        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        var amount = new BigDecimal("100000.00");

        when(pricing.quoteFor(skuId))
                .thenReturn(new PriceQuote(amount, "VND"));
        when(customers.canPlaceOrder(customerId))
                .thenReturn(true);

        service.place(orderId, skuId, customerId);

        // Parameter contract: exact SKU, exact customer.
        verify(pricing).quoteFor(skuId);
        verify(customers).canPlaceOrder(customerId);

        // No InOrder: the contract does not specify which lookup runs first.
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(order -> {
                    assertThat(order.getSkuId()).isEqualTo(skuId);
                    assertThat(order.getCustomerId())
                            .isEqualTo(customerId);
                    assertThat(order.getTotal())
                            .isEqualByComparingTo(amount);
                    assertThat(order.getCurrency()).isEqualTo("VND");
                });

        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.customerId()).isEqualTo(customerId);
                    assertThat(event.amount())
                            .isEqualByComparingTo(amount);
                    assertThat(event.currency()).isEqualTo("VND");
                });
    }
}
~~~

**Value:** the test passes under both valid lookup arrangements, yet still catches bugs passing the wrong `skuId` or `customerId`, saving the wrong amount, or forgetting to publish the event.

This example assumes the project has Spring Boot, the Spring Modulith test dependency, JPA, a test datasource, schema, and transaction manager. `@MockitoBean` comes from Spring Framework 6.2+; older Boot versions require compatible annotations. Do not attach an unintended `@Transactional` to the test if you need the service to commit on its own when extending to `AFTER_COMMIT` listeners.

### 7.1. Does Verifying Exact Inputs Differ from Verifying Order?

Yes. If `pricing.quoteFor(otherSkuId)` is a bug, `verify(pricing).quoteFor(skuId)` fails. That is a **data clause** of the contract.

If `pricing.quoteFor(skuId)` running before or after `customers.canPlaceOrder(customerId)` yields identical outcomes, adding `InOrder` adds no confidence — only an unnecessary constraint.

### 7.2. When Invocation Count Is Part of the Contract

If both APIs are specified as **exactly once per command execution**, you can write:

~~~java
verify(pricing, times(1)).quoteFor(skuId);
verify(customers, times(1)).canPlaceOrder(customerId);
~~~

However, `verify(mock).method(x)` is already equivalent to `times(1)` for matching invocations. To ensure the same method was not called again with a different ID, you need a broader check or captor, such as:

~~~java
verify(pricing, times(1)).quoteFor(any(UUID.class));
verify(pricing).quoteFor(skuId);
~~~

Do not arbitrarily enforce "exactly once" if legitimate retries, caching, or retry policies may later change invocation counts. Guaranteeing "exactly one side effect" is a different question from counting method invocations.

## 8. Rejected Branch: What Must Be Verified?

When `customers.canPlaceOrder` returns `false`, the order contract requires **no persistence and no event publication**. It does not necessarily forbid **calling pricing**, because the example contract did not specify an ordering between the two lookups.

In the same `OrderModuleBehaviorTests` class:

~~~java
@Test
void rejectedCustomerDoesNotCreateOrderOrEvent(
        PublishedEvents publishedEvents) {

    UUID orderId = UUID.randomUUID();
    UUID skuId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    // Do not stub pricing: this test does not require pricing to
    // be called or to run before/after the customer check.
    when(customers.canPlaceOrder(customerId))
            .thenReturn(false);

    assertThatThrownBy(() ->
            service.place(orderId, skuId, customerId))
            .isInstanceOf(OrderRejectedException.class);

    verify(customers).canPlaceOrder(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(publishedEvents.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

Add import:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
~~~

**No `InOrder` is needed** between price and eligibility. And **do not** add `verify(pricing, never()).quoteFor(...)` unless it is explicitly specified that a rejected customer **must avoid all price quotes**. Under Implementation A, the price quote call can legitimately occur before receiving `false`.

If pricing calls actually incur fees, or there is a privacy rule "only query pricing after verifying the customer," promote that condition to an **explicit public contract** and update both the implementation and tests accordingly. Do not let hidden test assertions decide policy.

### 8.1. When a Collaborator Must Not Be Called: never or verifyNoInteractions

Another case: a null `orderId` input must be rejected **before any I/O**. There, negative interaction is the requirement:

~~~java
@Test
void nullOrderIdDoesNotCallExternalModules(
        PublishedEvents publishedEvents) {

    UUID skuId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    assertThatThrownBy(() ->
            service.place(null, skuId, customerId))
            .isInstanceOf(NullPointerException.class);

    verifyNoInteractions(pricing, customers);
    assertThat(publishedEvents.ofType(OrderPlaced.class)).isEmpty();
}
~~~

This test assumes data from other tests is isolated and mocks are reset appropriately. `verifyNoInteractions` checks both mocks **at the moment of assertion**; it does not guarantee an async callback will never arrive later. For the synchronous method in this example, it is a clear contract verification.

## 9. When InOrder Is Necessary: Checking Permission Before Side Effects

Avoid the extreme "never use InOrder." Suppose a system has a command **performing an action that cannot be automatically undone**: transferring funds, sending marketing messages, unlocking sensitive resources, or submitting a partner transaction. The contract requires **checking authorization before triggering the side effect**.

Example with two ports:

~~~java
interface AuthorizationPort {
    void requireAllowed(UUID actorId, UUID paymentId);
}

interface CapturePort {
    void capture(UUID paymentId, UUID idempotencyKey);
}

final class PaymentCaptureWorkflow {

    private final AuthorizationPort authorization;
    private final CapturePort captures;

    PaymentCaptureWorkflow(AuthorizationPort authorization,
                           CapturePort captures) {
        this.authorization = authorization;
        this.captures = captures;
    }

    void capture(UUID actorId, UUID paymentId) {
        authorization.requireAllowed(actorId, paymentId);
        captures.capture(paymentId, paymentId);
    }
}
~~~

In this example, **ordering is the contract**: never capture before checking authorization. Unit test:

~~~java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import java.util.UUID;

import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;

class PaymentCaptureWorkflowTests {

    @Test
    void authorizesBeforeCapturing() {
        var authorization = mock(AuthorizationPort.class);
        var capture = mock(CapturePort.class);
        var workflow = new PaymentCaptureWorkflow(
                authorization, capture);

        UUID actorId = UUID.randomUUID();
        UUID paymentId = UUID.randomUUID();

        workflow.capture(actorId, paymentId);

        InOrder sequence = inOrder(authorization, capture);
        sequence.verify(authorization)
                .requireAllowed(actorId, paymentId);
        sequence.verify(capture)
                .capture(paymentId, paymentId);
    }
}
~~~

**Why does this make sense?** Moving `capture(...)` ahead of `requireAllowed(...)` violates a business/security clause even though the code still compiles. `InOrder` catches that exact bug.

### 9.1. Pairing with Permission Failure Tests

A companion test should require that when authorization refuses, the gateway **must not be called**:

~~~java
@Test
void deniedAuthorizationNeverCaptures() {
    var authorization = mock(AuthorizationPort.class);
    var capture = mock(CapturePort.class);
    var workflow = new PaymentCaptureWorkflow(
            authorization, capture);

    UUID actorId = UUID.randomUUID();
    UUID paymentId = UUID.randomUUID();

    doThrow(new SecurityException("Not allowed"))
            .when(authorization)
            .requireAllowed(actorId, paymentId);

    assertThatThrownBy(() ->
            workflow.capture(actorId, paymentId))
            .isInstanceOf(SecurityException.class);

    verify(authorization).requireAllowed(actorId, paymentId);
    verifyNoInteractions(capture);
}
~~~

This snippet sits in the same test class with AssertJ/Mockito imports. This test **does not need InOrder**: confirming authorization ran while capture never occurred is a stronger clause than checking order on the failure path.

**Limitation:** `InOrder` only proves the call sequence across two Java ports in-process. It does not prove the authorization server committed data, or that the payment provider charged only once. Those effects require contract/integration/idempotency tests.

## 10. Partial Order vs. Total Order

A workflow has three steps:

- A: check authorization.
- B: check transaction limits.
- C: execute transaction.

The contract may state **A and B must finish before C**, yet **A does not have to precede B**. This is a **partial order**:

~~~mermaid
flowchart TD
    A["Authorization approved"] --> C["Capture"]
    B["Limit check passed"] --> C
~~~

Do not write:

~~~java
InOrder order = inOrder(authorization, limits, capture);
order.verify(authorization).check(...);
order.verify(limits).check(...);
order.verify(capture).capture(...);
~~~

if the specification does not require `authorization` to come before `limits`. This test enforces a **total order** A → B → C and will fail if the team switches to B → A → C even though C remains safe.

### 10.1. One Way to Check Only the Required Relationships

In a unit workflow with mocked `authorization`, `limits`, `capture`, and matching fixtures, you can verify the two relationships independently:

~~~java
InOrder authBeforeCapture = inOrder(authorization, capture);
authBeforeCapture.verify(authorization).check(actorId);
authBeforeCapture.verify(capture).capture(paymentId);

InOrder limitBeforeCapture = inOrder(limits, capture);
limitBeforeCapture.verify(limits).check(paymentId);
limitBeforeCapture.verify(capture).capture(paymentId);
~~~

Two independent checks enforce only **A before C** and **B before C**, without accidentally imposing **A before B**. This is an illustrative snippet for APIs with the shown signatures; define interfaces and fixtures in actual tests.

### 10.2. Use a State Machine When Ordering Is a Domain Property

When multiple steps can run concurrently, do not inflate `InOrder` chains to simulate an entire scheduler. A sturdier approach is modeling the invariant in domain state:

~~~text
PENDING
  ├── authorization = APPROVED
  ├── limits = PASSED
  └── transition to CAPTURE_REQUESTED only when both hold
~~~

Tests then verify state transitions and actions forbidden when preconditions are missing. This has longer-lasting value than measuring exact call order across threads.

## 11. Why Is Order Between @ApplicationModuleListeners Usually Unguaranteed?

In Spring Modulith, `@ApplicationModuleListener` combines transactional event listener behavior with asynchronous execution and a new transaction per framework configuration/infrastructure. A single `OrderPlaced` event may be dispatched to multiple listeners:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    inventory.reserve(event.orderId());
}
~~~

and:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    notifications.scheduleEmail(event.orderId());
}
~~~

If both listeners belong to different modules and react after commit, you should not assume the `inventory` listener **must finish before** the `notifications` listener. Thread scheduling, separate transactions, I/O latency, and retries can change completion order.

### 11.1. Anti-Pattern: Asserting Sequence Across Async Listeners

~~~java
InOrder order = inOrder(inventoryGateway, notificationGateway);
order.verify(inventoryGateway).reserve(orderId);
order.verify(notificationGateway).scheduleEmail(orderId);
~~~

Do not treat this as a "natural rule" just because the producer published `OrderPlaced` once. Without a contract requiring email to wait on inventory, this test can flake and imposes unnecessary coupling between modules.

### 11.2. Right Test When Two Listeners Are Independent

Check each **final outcome** separately, with a clear deadline:

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(reservationRepository
                    .existsByOrderId(orderId)).isTrue();
            assertThat(notificationRepository
                    .existsByOrderId(orderId)).isTrue();
        });
~~~

This snippet comes from an integration test that already has repositories/transaction manager and Awaitility; it is not a standalone runnable class. The assertions do not care whether the reservation or notification record appears first, only that **both completed successfully**.

Spring Modulith also provides `Scenario` to express triggering an event and awaiting state changes in module tests. For async callbacks, prefer state conditions over `Thread.sleep` and `InOrder` across mocks.

### 11.3. What If One Listener Truly Depends on Another?

If business requires **only sending a notification after inventory successfully reserves stock**, represent the dependency with a subsequent event:

~~~mermaid
sequenceDiagram
    participant Orders
    participant Inventory
    participant Notifications
    Orders->>Inventory: OrderPlaced
    Inventory->>Inventory: Reserve stock + commit
    Inventory-->>Notifications: StockReserved
    Notifications->>Notifications: Schedule email
~~~

Then `StockReserved` is the **business contract** for the next step, rather than an implicit timing expectation between two listeners triggered by the same event. Tests should verify `StockReserved` is published only when reservation succeeds and notifications reacts only to `StockReserved` after commit. Do not use Mockito ordering in place of orchestration design.

## 12. Publish Time Does Not Equal Commit Time

A service may publish an event **inside a transaction**:

~~~java
@Transactional
public void place(UUID id) {
    orders.save(new OrderEntity(/* ... */));
    events.publishEvent(new OrderPlaced(/* ... */));
}
~~~

Milestones to keep separate:

1. **`publishEvent` is called** on the service thread.
2. The source transaction **commits or rolls back**.
3. `@TransactionalEventListener(AFTER_COMMIT)` triggers if committed.
4. Async listeners run on their own executor/transaction.
5. The Event Publication Registry, if configured for persistence, records completion per target.

An `InOrder` between a mock `repository.save` and mock `publisher.publishEvent` **does not prove** commit succeeded or after-commit callbacks ran.

### 12.1. What Does PublishedEvents Observe?

`PublishedEvents` in `@ApplicationModuleTest` observes published events. It can see an event passed to `publishEvent` before a transaction rolls back. Therefore:

- Producer tests: use `PublishedEvents` to verify type, payload, and publish count.
- Transaction integration tests: verify data commit/rollback with a real DB.
- Listener tests: verify after-commit callbacks and side effects using wait conditions.
- Registry tests: check incomplete/completed publications per target when reliability requires it.

Do not equate "event published" with "listener processed" or "external broker received message."

### 12.2. @Transactional on Tests Can Mislead Ordering Expectations

If an entire `@ApplicationModuleTest` class is wrapped in `@Transactional` and rolls back at the end by default, `OrderService.place` may join the outer transaction. Then `AFTER_COMMIT` listeners will not run between assertions; a test checking "listener A before listener B" could fail **not due to ordering**, but because no commit happened.

When testing post-commit callbacks, avoid blindly wrapping tests in a transaction; use `TransactionTemplate` or `TestTransaction` to control commits, then await real callbacks.

## 13. Timeout, after, and the Danger of Clock-Based Verification

Mockito supports:

~~~java
verify(gateway, timeout(2_000)).send(orderId);
~~~

`timeout(2_000)` waits for a matching invocation within the limit and **can finish early** as soon as the condition is satisfied. It does not mean no new calls will happen after two seconds.

Thus:

- `verify(gateway, timeout(2_000).times(1)).send(orderId)` can pass when the first call arrives, while a second call arrives later.
- `verify(gateway, never()).send(orderId)` checks at the current moment, not guaranteeing zero future callbacks.
- `after(2_000)` waits for the full duration yet still cannot guarantee infinity afterward.
- `InOrder` across mocks called from different threads may reflect thread scheduling rather than a guaranteed business sequence.

### 13.1. When Timing Order Is a Real SLA

For example, requiring **acknowledgement within two seconds after commit** should not rely solely on `InOrder`. Measure:

- Timestamps or observations/spans at commit/publish.
- Time when the side effect completed.
- Durable database or registry states.
- Timeout, retry, or stale publication cases.

Test SLAs at the integration level with controlled timing. Do not turn arbitrary wall-clock CI jitter into brittle constraints unrelated to the contract.

## 14. Retries Change Attempt Counts and Order

A downstream timeout can trigger retries. Distinguish:

| Concept | Example | Does Mockito prove this completely? |
| --- | --- | --- |
| **Invocation** | Mock gateway called attempt 1, attempt 2. | `verify(times(2))` counts calls in the test. |
| **Publication attempt** | Listener re-processes an incomplete event. | Needs Registry/observability and recovery tests. |
| **Broker delivery** | Kafka receives two records with the same `eventId`. | Needs broker integration/consumer evidence. |
| **Business effect** | Customer receives one email or is charged once. | Needs idempotency/DB/provider reconciliation. |

When an API allows legitimate retries, a `times(1)` test can produce false failures. Conversely, `atLeastOnce()` can mask unwanted duplicates. Verify invocation counts **only once the scope is explicitly defined**: one method in one execution, one logical command, or one provider call.

### 14.1. Example of Stubbing Failure Then Success

~~~java
when(pricing.quoteFor(skuId))
        .thenThrow(new IllegalStateException("Temporary outage"))
        .thenReturn(new PriceQuote(
                new BigDecimal("100000.00"), "VND"));
~~~

Consecutive stubbing **does not enable retries automatically**. If the current service has no retry policy, the first call throws and stops. For the second call to happen, you must invoke the service again, or test a real Spring Retry/Resilience4j policy configured and proxied.

Do not use `InOrder` to "prove retry works" if the test merely sequences mock invocations without verifying transactions/side effects after recovery.

### 14.2. One Event Does Not Mean One Business Effect

A single `OrderPlaced` event can be processed multiple times after a listener failure. Even when the producer calls `publishEvent` once, the Event Publication Registry can resubmit **publications per target**. Consumers need idempotency based on `eventId`/business keys and constraints or provider mechanisms, not callback order in a single test.

## 15. Is verifyNoMoreInteractions an Alternative to InOrder?

Do not fix over-verification by locking down **every interaction**:

~~~java
verify(pricing).quoteFor(skuId);
verify(customers).canPlaceOrder(customerId);
verifyNoMoreInteractions(pricing, customers);
~~~

The final line asserts no unverified invocations remain on either mock. That can be justified when the contract genuinely **forbids all extra interactions** due to cost, security, or side effects. Yet if the API adds a valid call to read metadata/cache, the test fails even though the outcome remains right.

### 15.1. Choosing Right-Scoped Negative Assertions

| What to protect | Suggested assertion |
| --- | --- |
| Do not call pricing when input is invalid upfront. | `verifyNoInteractions(pricing)`. |
| Do not send charge command if authorization fails. | `verifyNoInteractions(captureGateway)` or `never().capture(...)`. |
| Single quote lookup for exact SKU in a non-retrying command. | `verify(pricing).quoteFor(skuId)`; if needed, add method-wide `times(1)`. |
| Order value persisted and event accurate. | Assert database + `PublishedEvents`, **not** `verifyNoMoreInteractions`. |
| Ensure A before C and B before C. | Check partial order or state-machine invariants. |

Use strict checks only when there is a **reason documented in the test name or contract comment**.

## 16. BDD and Test Names Should Describe Contracts, Not Narrate Code

Compare two test names:

~~~java
void callsPricingThenCustomersThenRepositoryThenPublisher()
~~~

and:

~~~java
void eligibleOrderUsesCorrectPriceAndPublishesOrderPlaced()
~~~

The first locks down implementation details; the second protects business outcomes. When order is unspecified, test names should not imply a fixed order.

### 16.1. Given–When–Then When Order Does Not Matter

~~~java
// Given: collaborators return contract-compliant data.
given(pricing.quoteFor(skuId))
        .willReturn(new PriceQuote(amount, "VND"));
given(customers.canPlaceOrder(customerId))
        .willReturn(true);

// When: execute the real command.
service.place(orderId, skuId, customerId);

// Then: verify arguments and outcomes.
then(pricing).should().quoteFor(skuId);
then(customers).should().canPlaceOrder(customerId);
assertThat(repository.existsById(orderId)).isTrue();
~~~

`BDDMockito`'s `given` and `then` express intent; they **do not automatically increase correctness**. For module tests, `PublishedEvents` and row-value assertions are still required. Do not insert `InOrder` between the two `then(...)` checks unless the contract requires it.

## 17. Do Not Use Spies to Freeze Implementation Order

`@MockitoSpyBean` wraps a **real bean** and allows verifying method invocations. In Spring Framework 6.2+, a spy requires an exact bean to be present; unlike default `@MockitoBean`, which can create a mock for an absent collaborator.

Anti-pattern example:

~~~java
@MockitoSpyBean OrderTotalCalculator calculator;
@MockitoSpyBean OrderFormatter formatter;

// After running the use case:
InOrder sequence = inOrder(calculator, formatter);
sequence.verify(calculator).calculate(...);
sequence.verify(formatter).format(...);
~~~

If the business rule only requires an accurate total and display output, spying on these two implementation details couples tests to internal code without increasing confidence. Assert the total, currency, and output format instead.

### 17.1. When Is a Spy Actually Useful?

A spy can fit observing a callback **executing for real**, when the invocation itself is part of the contract and hard to observe via state. Even then:

- The real bean must be bootstrapped.
- Avoid accidental real-method stubbing: `when(spy.method())` can invoke the real method **during setup**.
- When needed, use `doReturn(...).when(spy).method()` to avoid side effects while stubbing, and account for Spring AOP proxies.
- Never replace outcome/transaction tests with interaction-only assertions.

In `@ApplicationModuleTest(STANDALONE)` for `orders`, `@MockitoSpyBean PriceQuoteService` usually does not apply if the `pricing` module's implementation is unloaded. To test the real API, switch to `DIRECT_DEPENDENCIES` or an integration test rather than treating a spy as a "stronger mock."

## 18. MockitoBean and Bootstrap Modes Define Test Boundaries

| Configuration | Loaded context | Testing approach |
| --- | --- | --- |
| `@ApplicationModuleTest` / `STANDALONE` | Only the module containing the test. | Mock cross-module public APIs; keep module services/repositories/publishers real. |
| `DIRECT_DEPENDENCIES` | Current module and direct dependencies. | Use real implementations when contracts/wiring between two modules is the goal. |
| `ALL_DEPENDENCIES` | Current module and the entire dependency tree. | Deeper coverage, yet larger context and test fixtures. |
| JUnit + `MockitoExtension` | No Spring context. | Use `@Mock`/constructors; does not prove JPA/transactions/event dispatch. |

### 18.1. @MockitoBean Defaults to replace-or-create

~~~java
@MockitoBean PriceQuoteService pricing;
~~~

In `STANDALONE`, Spring Test can create a mock for an unbootstrapped cross-module API. If you use:

~~~java
@MockitoBean(enforceOverride = true)
PriceQuoteService pricing;
~~~

the test requires **a matching bean to already exist for replacement**. When the real `pricing` implementation is excluded from the context, this setting typically causes startup failure.

Do not confuse Mockito's `@Mock` with Spring Test's `@MockitoBean`: `@Mock` does not create a bean for constructor injection into a Spring-managed `OrderService`.

### 18.2. Version Compatibility

`@MockitoBean`/`@MockitoSpyBean` live in Spring Framework 6.2+ (such as Spring Boot 3.4+). Older Boot versions use `@MockBean`/`@SpyBean`; the old annotations were deprecated starting in Boot 3.4 in favor of their Framework equivalents. Check your actual dependencies before changing imports rather than blindly copying an example from a different version.

## 19. Architecture Tests: Mocks Do Not Legalize Invalid Dependencies

An `orders` service importing `pricing.internal.PriceRepository` is a boundary error if `pricing` only exposes `pricing :: api`. Mocking that repository so `@ApplicationModuleTest` starts **does not fix the violation**.

Architecture must be verified independently:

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

`verify()` detects dependency cycles, unexposed API access, and `allowedDependencies` violations under Spring Modulith rules. It does **not** prove `pricing.quoteFor` and `customers.canPlaceOrder` were called, does not run Kafka, and does not inspect event payloads.

### 19.1. No Need to Change Call Order to Pass Architecture Tests

The module dependency graph does not depend on the order in which methods are called inside a use case. If `orders` validly depends on `pricing :: api` and `customers :: api`, swapping those two calls does not create a new cycle.

Only when real modules start **calling back into each other** or accessing internal implementations must structure and APIs be revisited — not patched with `InOrder`.

## 20. When Are Contract/Integration Tests with Real Modules Needed?

In `@ApplicationModuleTest`, the mock returns:

~~~java
when(pricing.quoteFor(skuId))
        .thenReturn(new PriceQuote(
                new BigDecimal("100000.00"), "VND"));
when(customers.canPlaceOrder(customerId))
        .thenReturn(true);
~~~

That is the **test's assumption about the provider contract**, not proof that the real provider behaves properly. You need:

1. `pricing` module tests with real pricing data ensuring amount/currency and errors match the contract.
2. `customers` module tests ensuring `canPlaceOrder` returns true/false accurately by state.
3. `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` or `@SpringBootTest` as appropriate to test real wiring/integration between modules.
4. Adapter tests for HTTP/brokers when external implementations perform I/O, using fake servers/Testcontainers.

Skeleton example:

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealDependenciesTests {

    @Autowired OrderService service;
    @Autowired OrderRepository orders;
    @Autowired PricingFixture pricingFixture;
    @Autowired CustomerFixture customerFixture;

    @Test
    void acceptsOrderUsingRealPriceAndEligibility() {
        UUID skuId = pricingFixture.createPricedSku(
                new BigDecimal("100000.00"), "VND");
        UUID customerId = customerFixture.createEligibleCustomer();
        UUID orderId = UUID.randomUUID();

        service.place(orderId, skuId, customerId);

        assertThat(orders.existsById(orderId)).isTrue();
    }
}
~~~

`PricingFixture` and `CustomerFixture` are **test fixtures you must implement**, not built-in Spring Modulith beans. This integration test **does not mock the public APIs** under verification. Real behavior and wiring are confirmed without imposing an unspecified order on the two lookups.

## 21. CI Quality Gates: Catch Real Bugs, Not Valid Refactorings

| Quality gate | Objective | Appropriate assertion |
| --- | --- | --- |
| **Architecture** | No cycles or illegal internal API access. | `ApplicationModules.of(...).verify()`. |
| **Unit business logic** | Accurate validation and calculations. | State/output assertions; no spies verifying every helper. |
| **`orders` module test** | Accurate data/events, right arguments to public APIs. | `@MockitoBean` boundaries, real repository, `PublishedEvents`. |
| **Negative path** | No save/publish when customer is rejected. | Exception + DB/event assertions; no lookup `InOrder` needed. |
| **Prohibited side effect** | Never charge/send without permission. | `verifyNoInteractions`/`never` on the gateway. |
| **Required sequencing** | Check permission before irreversible actions. | `InOrder` across **contract ports**. |
| **Provider contract** | Real `pricing`/`customers` APIs match stubbed semantics. | Provider-side module tests. |
| **Wiring integration** | Modules collaborate properly with real beans. | `DIRECT_DEPENDENCIES`/integration tests. |
| **Async listener** | Each listener's side effect completes within SLA. | `Scenario`/Awaitility and DB/registry state. |
| **Retry/idempotency** | Replays do not duplicate business effects. | Database unique markers or provider idempotency tests. |
| **External protocol** | Kafka/HTTP payload/ordering contracts if applicable. | Broker/fake server integration tests. |

### 21.1. Metamorphic Test: Swap Order Without Changing Outcomes

One way to evaluate test quality (at the design level, without modifying production just to test) is to ask:

> "If a developer swaps `pricing.quoteFor` and `customers.canPlaceOrder`, keeping all valid outputs unchanged, which tests should still pass?"

State/event tests + argument verification **should pass**. Unjustified `InOrder` tests will fail. This is a self-check for whether the suite protects **business contracts** or freezes implementation details.

When side effects are present, verify independence assumptions first. Never reorder real operations when the contract mandates specific sequencing, access checks, or transaction propagation.

### 21.2. How to Spot Over-Specification in Code Review

Ask:

- Why does the test require A before B? Where is that stated in business requirements or API protocol?
- If A ↔ B is swapped, can a user or external system observe any difference?
- Does the test assert DB state and event payloads, or only `InOrder`?
- Do retries or async execution make order unguaranteed?
- Could state machines, `never()`, or outcome assertions replace full-chain ordering?
- Is the test spying on internal helpers purely to trace how work is done?

If an order cannot be justified by the contract, **remove `InOrder`** and keep meaningful assertions.

## 22. Common Anti-Patterns

### 22.1. InOrder Across Two Independent Lookups

~~~java
InOrder sequence = inOrder(pricing, customers);
sequence.verify(pricing).quoteFor(skuId);
sequence.verify(customers).canPlaceOrder(customerId);
~~~

There is no "pricing must precede customers" clause; the test breaks on order-swapping refactors.

### 22.2. Verifying a Sequence of Internal Helpers

~~~java
sequence.verify(normalizer).normalize(...);
sequence.verify(calculator).applyDiscount(...);
sequence.verify(formatter).format(...);
~~~

These may merely be implementation details; prefer asserting amounts, currency, format, and final results.

### 22.3. Using InOrder Instead of Transaction Tests

~~~java
sequence.verify(repository).save(...);
sequence.verify(publisher).publishEvent(...);
~~~

Proves neither database commit nor after-commit listener execution. Use repository/transaction integration tests and `PublishedEvents`/listener state.

### 22.4. Using InOrder Between Two Async Listeners

~~~java
sequence.verify(inventory).reserve(...);
sequence.verify(notifications).send(...);
~~~

No ordering guarantee exists under thread scheduling; if business truly needs sequencing, change the design to an event chain or explicit coordinator.

### 22.5. Using timeout(times(1)) and Concluding Exactly-Once

The assertion can pass before a late duplicate call arrives; business exactly-once requires idempotency and integration tests.

### 22.6. Using verifyNoMoreInteractions Everywhere

Blocks legitimate auxiliary calls and makes tests brittle; use only when all unlisted interactions are genuinely forbidden.

### 22.7. Mocking Repositories and Publishers in Module Integration Tests

Ends up measuring invocations instead of proving JPA state or real events. In module tests, keep both real when that is the objective.

### 22.8. Mocking Internal Implementations of Another Module

Mockito does not cure `allowedDependencies` violations; replace with public APIs/named interfaces and architecture tests.

### 22.9. Using @MockitoSpyBean When Real Beans Are Not Bootstrapped

Spies need real beans to wrap; in `STANDALONE`, external module implementations are usually absent. Use `@MockitoBean` at public boundaries or widen bootstrap when testing real implementations.

### 22.10. Forgetting Failure Branches and Forbidden-Call Guards

When authorization is denied, assert **no forbidden side effect occurred**; happy-path `InOrder` tests do not protect that branch.

## 23. Case Study Exercise

A Spring Modulith system has a `checkout` module calling:

- `pricing.api.QuoteProvider.quote(cartId)` to compute prices.
- `customers.api.CustomerEligibility.isEligible(customerId)` to evaluate the customer.
- `payments.api.PaymentAuthorization.authorize(request)` to authorize payment.
- `payments.api.PaymentCapture.capture(request)` to execute the side effect with the provider.
- Upon transaction completion, `checkout` publishes `CheckoutCompleted` for `notifications` and `analytics` to process asynchronously.

Stated contract:

1. Pricing and eligibility are independent and may run in any order.
2. Never capture if authorization is denied.
3. Capture may start **only after authorization succeeds**.
4. `notifications` and `analytics` run independently after commit; neither is required to finish first.
5. The provider may perform network retries with the same idempotency key; attempt count is not necessarily one.

### Questions

1. Should you write `InOrder(pricing, eligibility)`? Why or why not?
2. For pricing/eligibility, what should you verify and what database/event outcomes should you assert?
3. If `authorization` is denied, what do `verify(capture, never()).capture(...)` or `verifyNoInteractions(capture)` protect?
4. Which `InOrder` should protect "authorize before capture"?
5. If an independent fraud check is added alongside pricing and both must finish before capture, should you enforce total order or partial order?
6. Should you use `InOrder` between the `notifications` and `analytics` listeners?
7. Does `verify(capture, times(1))` guarantee the provider charges only once if an ack is lost?
8. Does `PublishedEvents` seeing `CheckoutCompleted` prove both listeners completed?
9. When swapping pricing and eligibility breaks an `InOrder` test, should you fix production or the test?
10. All Mockito tests pass yet `checkout` imports `payments.internal.PaymentRepository`: which check catches the error?

### Reference Answers

1. **No**, because the contract confirms the two lookups are independent with no ordering requirement.
2. Verify exact `cartId`/`customerId`, assert final totals, checkout status, and event payload; do not verify internal method chains.
3. Ensures **no forbidden side effect** executes on the authorization-failed path; choose matchers/ports fitting the clause's scope.
4. `InOrder(authorization, capture)` to verify the authorize call precedes capture; add a negative test when authorization refuses.
5. **Partial order**: each precondition must finish before capture, without imposing order among independent preconditions.
6. No. Both listeners run after commit with no ordered-completion contract; await their side effects separately.
7. No. Invocation counts in tests differ from provider side effects; idempotency keys, retry policies, and integration/reconciliation are required.
8. No. It proves the producer published the event; after-commit callbacks, the Registry, and side effects are separate milestones.
9. If the contract has not changed, **fix the over-specified test** using outcome/contract assertions. If a real rule actually requires ordering, clarify the contract first before updating code/tests.
10. `ApplicationModules.of(...).verify()` protects module boundaries and `allowedDependencies`.

## 24. Checklist Before Using InOrder

- [ ] Have a contract clause **explicitly stating A must precede B** or an equivalent causal dependency.
- [ ] Identified independent steps with **no ordering constraint** and kept them out of arbitrary total orders.
- [ ] When only exact arguments matter, use `verify`/captors instead of `InOrder`.
- [ ] When protecting outcomes, assert real **database state, exceptions, and events** instead of just method calls.
- [ ] When forbidding a side effect on an error path, use right-scoped `never`/`verifyNoInteractions`.
- [ ] `verifyNoMoreInteractions` appears only when every extra interaction is genuinely forbidden.
- [ ] Never use spies on internal business helpers just to freeze calculation order.
- [ ] Under `@ApplicationModuleTest(STANDALONE)`, mock only cross-module public APIs or isolated I/O boundaries.
- [ ] `OrderService`, repositories, and `ApplicationEventPublisher` run for real when protecting transactions, DB, and `PublishedEvents`.
- [ ] Tests do not accidentally wrap themselves in an outer transaction that prevents `AFTER_COMMIT` listeners from running.
- [ ] For async listeners, use `Scenario`/Awaitility and side-effect assertions rather than assuming callback order.
- [ ] If one listener depends on another, model the contract via an event chain, coordinator, or state machine.
- [ ] Never treat `timeout(times(1))` or `InOrder` as proof of exactly-once business effects.
- [ ] For retries, enforce idempotency and write integration tests verifying duplicate/recovery handling.
- [ ] Provider modules have separate contract tests, since mocks only assume responses.
- [ ] Have wiring/integration tests without overriding public APIs when verifying real cross-module collaboration.
- [ ] Architecture gate `ApplicationModules.verify()` protects named interfaces/`allowedDependencies`.
- [ ] CI test names describe **desired business behavior**, not a play-by-play of method calls.
- [ ] Code review can answer: if two independent steps are swapped, should the test keep passing?

**Conclusion:** `Mockito.inOrder` is not inherently wrong; **what is wrong is using it to turn an unspecified order into a permanent constraint**. In Spring Modulith, guard the real contracts at module boundaries: call the right APIs with the right data, forbid side effects when preconditions fail, and enforce ordering **only when business rules or protocols genuinely require it**. Verify everything else through database state, `PublishedEvents`, provider contract/integration tests, and `ApplicationModules.verify()`. That lets valid refactorings proceed smoothly while still catching meaningful bugs.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, bootstrap modes, and mocking cross-module dependencies.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module boundaries, named interfaces, and dependency rules.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides, spies, and qualifiers.
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): `InOrder`, `verify`, `times`, `never`, `timeout`, and `verifyNoMoreInteractions`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): listener phases and `AFTER_COMMIT`.

> Application note: examples use Spring Framework 6.2+, Spring Modulith, JUnit 5, Mockito, and Spring Data JPA at compatible versions. Fixtures, schemas, and test infrastructure must be set up per project. This material was authored at STEP_4 and has not yet undergone Gradle execution or specialist Content QA.
