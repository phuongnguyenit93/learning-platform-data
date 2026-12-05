# Verifying Calls When They Are Part of the Contract

## 1. Verify Is Not Just for Proving "a Method Ran"

When testing with Mockito, `verify(mock).method(...)` confirms that a simulated object received a matching call. This technique is useful, yet easy to misuse: a test can accumulate dozens of `verify` calls for every internal method, only to break when developers refactor while business behavior remains completely intact.

In a Spring Modulith application, ask one question before verifying:

> **Is this call an obligation of the module toward a collaborator or another system, or is it merely an internal implementation step?**

**A call is part of the contract** when calling the right recipient, with the right parameters, under the right conditions, within a call count limit, or in the right order is a requirement the module committed to with a partner. For example:

- The `orders` module **must** query the `compliance` module's risk assessment API with the exact `orderId`, `customerId`, `amount`, and `tenantId` before accepting an order.
- If order data is invalid, the module **must not** call the paid risk assessment service.
- A marketing workflow **must** verify consent before enqueueing a message.
- An event-consuming module calls a notification gateway with the **exact idempotency key** to support safe duplicate processing.

**A call is merely an implementation detail** if a method can be renamed, split/merged, or replaced with another algorithm without altering the published result/contract. For example, whether `OrderTotalCalculator.applyDiscount()` is called twice or collapsed into one expression is not something to verify in a module integration test when the goal is checking the **final price**.

This lesson belongs to the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course. The course emphasizes verifying architectural boundaries with `ApplicationModules`, testing `@ApplicationModuleTest`, events, databases, and integrations, and setting up CI quality gates to prevent invalid dependencies and regressions.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize when `verify` expresses an **interaction contract** rather than coupling to implementation details.
2. Verify the right **target, parameters, non-invocation conditions, invocation counts, and ordering** with Mockito.
3. Use `@MockitoBean` at cross-module APIs in `@ApplicationModuleTest(STANDALONE)` while keeping real databases and event publishers running.
4. Combine interaction assertions with state/exception/`PublishedEvents` assertions.
5. Use `ArgumentCaptor`, `argThat`, `eq`, `never`, `times`, `InOrder`, and other verification modes accurately.
6. Explain the limits of `verify(timeout(...))` for async event listeners, retries, and idempotency.
7. Choose contract tests, integration tests, and `ApplicationModules.verify()` to verify what mocks do not cover.

## 2. Distinguishing Interaction Contracts from Implementation Details

| Situation | Should you `verify`? | Reason |
| --- | --- | --- |
| Calling `RiskAssessment.assess(request)` with the right `tenantId` and `orderId`. | **Yes**. | Arguments crossing the module boundary are part of the security/business contract. |
| Not calling `RiskAssessment` when `amount` is invalid. | **Yes**. | Protects a **negative interaction contract** and external call costs. |
| Not calling the email gateway without consent. | **Yes**. | Prevents unlawful side effects. |
| `OrderPricingPolicy.calculate()` called twice. | Usually **no**. | Internal calculation steps are not a business output. |
| `OrderRepository.save()` called in a test claiming to prove an order committed. | Insufficient. | `verify(save)` does not prove JPA transactions/database writes; query real data. |
| `ApplicationEventPublisher.publishEvent()` called in a pure unit test. | Acceptable. | Unit tests only prove the call, not listeners or commits. |
| `OrderPlaced` published in `@ApplicationModuleTest`. | Prefer `PublishedEvents`. | Verifies event payloads through the real Spring publisher without mocking it. |
| External HTTP client called with right headers/idempotency key. | Yes in adapter unit tests; **also add wire tests**. | Mocks check Java invocations, not actual bytes/protocol. |

A good test does not necessarily have many `verify` calls. It picks **interactions with contract value**, while verifying business outcomes directly.

### 2.1. The Contract Must Specify "How Many Times" Before Asserting times(1)

Suppose the risk assessment API charges per call. The business team may require:

> For a single valid order command without automatic retries enabled, `orders` performs **one risk assessment** using the right request identity.

Then `verify(risk, times(1)).assess(request)` checks a real constraint. However, if the API permits controlled timeout retries, "exactly once" may be the **wrong** requirement: one valid command execution could produce multiple network attempts. You must clearly define whether you are counting **method invocations, attempts, logical commands, or business side effects**.

## 3. Architectural Example: orders Calls compliance's Public API

Suppose `ShopApplication` resides in `com.example.shop`; direct subpackages are detected as application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── compliance
│   ├── api
│   │   ├── RiskAssessment.java
│   │   ├── RiskRequest.java
│   │   ├── RiskDecision.java
│   │   ├── RiskUnavailableException.java
│   │   └── package-info.java
│   └── internal
│       ├── RiskAssessmentService.java
│       └── RiskRuleRepository.java
└── orders
    ├── OrderService.java
    ├── OrderDeniedException.java
    ├── package-info.java
    ├── internal
    │   ├── OrderEntity.java
    │   └── OrderRepository.java
    └── events
        ├── OrderPlaced.java
        └── package-info.java
~~~

The contract between the two modules in this example:

1. The `orders` module calls the **public API** `compliance.api.RiskAssessment`, without accessing `compliance`'s internal repository.
2. Call the API only after `orderId`, `customerId`, `total`, and `tenantId` pass validation.
3. The payload sent to `compliance` must carry the exact order ID, total amount, and tenant.
4. If the decision is `APPROVED`, the module persists the order and publishes `OrderPlaced`.
5. If `DENIED` or the API throws a technical error, the module does not create an accepted order.

~~~mermaid
flowchart LR
    T["@ApplicationModuleTest orders"] --> O["orders.OrderService REAL"]
    O -->|"assess(request)"| C["compliance.api.RiskAssessment MOCK"]
    O --> R["orders.internal.OrderRepository REAL"]
    O --> P["ApplicationEventPublisher REAL"]
    R --> DB[("Test database")]
    P --> E["PublishedEvents"]
    S["compliance.internal.RiskAssessmentService"] -.->|"Not loaded in STANDALONE"| C
~~~

In `STANDALONE`, replacing the public collaborator `RiskAssessment` with a mock makes sense; `orders`'s service, repository, and event infrastructure must run for real to verify outcomes.

### 3.1. Defining the Public Contract

File `compliance/api/RiskDecision.java`:

~~~java
package com.example.shop.compliance.api;

public enum RiskDecision {
    APPROVED,
    DENIED
}
~~~

File `compliance/api/RiskRequest.java`:

~~~java
package com.example.shop.compliance.api;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

public record RiskRequest(
        UUID orderId,
        UUID customerId,
        BigDecimal total,
        String tenantId,
        UUID idempotencyKey
) {
    public RiskRequest {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(total);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(idempotencyKey);
    }
}
~~~

File `compliance/api/RiskAssessment.java`:

~~~java
package com.example.shop.compliance.api;

public interface RiskAssessment {
    RiskDecision assess(RiskRequest request);
}
~~~

File `compliance/api/RiskUnavailableException.java`:

~~~java
package com.example.shop.compliance.api;

public class RiskUnavailableException extends RuntimeException {
    public RiskUnavailableException(String message) {
        super(message);
    }
}
~~~

File `compliance/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.compliance.api;
~~~

**Why pass `RiskRequest` instead of five separate parameters?** An immutable record clearly states the contract and works naturally with `equals`/captors. `tenantId` is data-partitioning information that must stay accurate. `idempotencyKey` is chosen as `orderId` in this example so it remains stable for the same order; it **does not by itself make the provider idempotent**, but gives the other side's implementation a key to enforce policy if supported.

### 3.2. Configuring Module Dependencies

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "compliance :: api"
)
package com.example.shop.orders;
~~~

`orders` is allowed to import APIs exposed via the `compliance :: api` named interface, and **forbidden** from importing `compliance.internal.RiskRuleRepository`. Mocks cannot legitimize illegal dependencies; this is protected by `ApplicationModules.verify()`.

## 4. The orders Module with Real Logic and Persistence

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

    @Column(precision = 19, scale = 2, nullable = false)
    private BigDecimal total;

    private String tenantId;

    protected OrderEntity() {}

    public OrderEntity(UUID id, UUID customerId,
                       BigDecimal total, String tenantId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.total = Objects.requireNonNull(total);
        this.tenantId = Objects.requireNonNull(tenantId);
    }

    public UUID getCustomerId() { return customerId; }
    public BigDecimal getTotal() { return total; }
    public String getTenantId() { return tenantId; }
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
        BigDecimal total,
        Instant occurredAt
) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/OrderDeniedException.java`:

~~~java
package com.example.shop.orders;

public class OrderDeniedException extends RuntimeException {
    public OrderDeniedException() {
        super("Risk assessment denied order");
    }
}
~~~

### 4.1. OrderService Communicates Only Through the Public API

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.compliance.api.RiskAssessment;
import com.example.shop.compliance.api.RiskDecision;
import com.example.shop.compliance.api.RiskRequest;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final RiskAssessment risk;
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(RiskAssessment risk,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.risk = risk;
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId, UUID customerId,
                      BigDecimal total, String tenantId) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(total, "total");
        Objects.requireNonNull(tenantId, "tenantId");

        if (total.signum() <= 0 || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid order input");
        }

        var request = new RiskRequest(
                orderId, customerId, total, tenantId, orderId);

        var decision = Objects.requireNonNull(
                risk.assess(request),
                "Risk decision must not be null");

        if (decision == RiskDecision.DENIED) {
            throw new OrderDeniedException();
        }

        orders.save(new OrderEntity(
                orderId, customerId, total, tenantId));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, customerId,
                total, Instant.now()));
    }
}
~~~

The example places **validation before the risk call**, and only then persists and publishes the event. `OrderService` does not know whether the real `RiskAssessmentService` uses a database or an external API. This sets up verification of both **the exact request** and **no call when invalid**.

**Business scope limits:** this simplified model does not implement full idempotency for `place()`, does not handle races between two commands with the same `orderId`, and does not simulate a payment gateway with financial side effects. In production, determine transaction boundaries, locking/unique constraints, and retry policies per real contracts.

## 5. @ApplicationModuleTest: Mock Cross-Module Collaborators, Keep Core Real

With `@ApplicationModuleTest`, `STANDALONE` is the default bootstrap mode: only the module containing the test is loaded. Because the bean implementing `RiskAssessment` belongs to `compliance`, its implementation is usually not loaded. Spring Framework 6.2+ provides `@MockitoBean` to create/replace beans in the `ApplicationContext`.

~~~java
package com.example.shop.orders;

import com.example.shop.compliance.api.RiskAssessment;
import com.example.shop.compliance.api.RiskDecision;
import com.example.shop.compliance.api.RiskRequest;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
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
class OrderRiskContractTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    // Mock only the public API of the compliance module.
    @MockitoBean RiskAssessment risk;

    @Test
    void sendsExactRiskRequestBeforeAcceptingOrder(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        var amount = new BigDecimal("129900.00");
        String tenantId = "tenant-a";

        var expected = new RiskRequest(
                orderId, customerId, amount, tenantId, orderId);

        when(risk.assess(expected))
                .thenReturn(RiskDecision.APPROVED);

        service.place(orderId, customerId, amount, tenantId);

        // EXTERNAL contract: right type, right identity, right payload.
        verify(risk).assess(expected);

        // INTERNAL behavior: repository and publisher run for real.
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(saved -> {
                    assertThat(saved.getCustomerId())
                            .isEqualTo(customerId);
                    assertThat(saved.getTotal())
                            .isEqualByComparingTo(amount);
                    assertThat(saved.getTenantId())
                            .isEqualTo(tenantId);
                });

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.customerId()).isEqualTo(customerId);
                    assertThat(event.total())
                            .isEqualByComparingTo(amount);
                });
    }
}
~~~

**Value of the test:** if the service passes the wrong `tenantId`, `orderId`, amount, or idempotency key, `verify(risk).assess(expected)` catches the drift at the module boundary. If the service queries risk properly yet fails to persist or publishes the wrong event, database and `PublishedEvents` assertions catch that failure.

Execution requirements: the project needs Spring Boot, the Spring Modulith test starter, JPA, a datasource, schema, and a suitable transaction manager. Place the test in the `orders` package; do not add class-level `@Transactional` if you need to observe the real service transaction commit.

### 5.1. Does Verify Default to times(1)?

Yes. With Mockito:

~~~java
verify(risk).assess(expected);
~~~

is equivalent to:

~~~java
verify(risk, times(1)).assess(expected);
~~~

for **calls matching the method/arguments**. However, it **does not forbid all other calls** on the mock. For instance, calling `assess(otherRequest)` in addition to one `assess(expected)` may not be caught by the assertion above unless you check all interactions or add a specific check.

If the contract genuinely states "only one assessment for the entire command," you can verify the total invocations of that method:

~~~java
verify(risk, times(1)).assess(any(RiskRequest.class));
verify(risk).assess(expected);
~~~

This combination confirms **only one `assess` call with any `RiskRequest`** occurred and that call carried the exact expected data. Stricter counting should only be used when the call limit is part of the contract, not simply to make every test as tight as possible.

## 6. When Calls Are Forbidden: never() and verifyNoInteractions()

A negative interaction can be more important than a successful call. If an order has total `0`, the service must stop **before** interacting with the compliance module.

Add a test to `OrderRiskContractTests`:

~~~java
@Test
void invalidAmountNeverCallsRiskAssessment(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    assertThatThrownBy(() -> service.place(
                orderId, customerId,
                BigDecimal.ZERO, "tenant-a"))
            .isInstanceOf(IllegalArgumentException.class);

    // No interactions whatsoever with the mock.
    verifyNoInteractions(risk);

    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

This snippet uses additional static imports:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;
~~~

Comparing the APIs:

| Call | Exact assertion |
| --- | --- |
| `verify(risk, never()).assess(request)` | No `assess` call with a **matching request**. Calls like `assess(other)` might still occur. |
| `verify(risk, never()).assess(any(RiskRequest.class))` | No `assess` call with any non-null request matching the matcher. |
| `verifyNoInteractions(risk)` | **No interactions at all** on the mock up to the point of verification. |
| `verifyNoMoreInteractions(risk)` | No **unverified** interactions remain; does not mean "no calls." |

**Note on `any(RiskRequest.class)`:** typed matchers typically do not match `null`. If you want to forbid every call to `assess`, including `null`, adjust the matcher or use `verifyNoInteractions` when the contract forbids all interactions.

### 6.1. Do Not Verify Negative Interactions Before Async Work Finishes

If a callback may be enqueued a few milliseconds later, `verifyNoInteractions(mock)` checks **only at the current instant**. It does not guarantee a call will not arrive afterward. For async behavior, wait for the appropriate lifecycle/completion signal before checking, or write transaction/broker tests at the proper layer.

## 7. Business Rejection and Technical Failure: Interaction Occurred, Nothing Persisted

Both paths **must call** the compliance public API (with a valid request), yet must not create an order:

~~~java
@Test
void deniedRiskIsCheckedButDoesNotCreateOrder(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    var total = new BigDecimal("129900.00");
    var request = new RiskRequest(
            orderId, customerId, total, "tenant-a", orderId);

    when(risk.assess(request)).thenReturn(RiskDecision.DENIED);

    assertThatThrownBy(() -> service.place(
                orderId, customerId, total, "tenant-a"))
            .isInstanceOf(OrderDeniedException.class);

    verify(risk).assess(request);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}

@Test
void riskTechnicalFailureIsNotMistakenForApproval(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    var total = new BigDecimal("129900.00");
    var request = new RiskRequest(
            orderId, customerId, total, "tenant-a", orderId);

    when(risk.assess(request))
            .thenThrow(new RiskUnavailableException(
                    "Risk provider unavailable"));

    assertThatThrownBy(() -> service.place(
                orderId, customerId, total, "tenant-a"))
            .isInstanceOf(RiskUnavailableException.class);

    verify(risk).assess(request);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

These snippets belong to the test class in Section 5 and need static imports `when`, `verify`, `assertThatThrownBy`, plus importing `RiskUnavailableException`.

**Key insight:** `verify` can pass **even when business logic rejects the request** — because the contract still requires the risk assessment call to happen. Afterward, you must assert **no side effects**. Conversely, `verify(risk).assess(request)` alone does not prove whether the order was accepted or rejected.

## 8. ArgumentCaptor: Inspecting the Payload the Module Actually Sent

When `RiskRequest` has many fields, record `equals` enables direct comparison against an expected request. Sometimes, however, requests contain dynamically generated fields (correlation IDs, timestamps, metadata) or tests need diagnostics pointing out which exact field is wrong.

`ArgumentCaptor` captures the argument **from the actual invocation** for assertions:

~~~java
@Test
void capturesActualBoundaryRequest(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("129900.00");
    String tenantId = "tenant-a";

    when(risk.assess(any(RiskRequest.class)))
            .thenReturn(RiskDecision.APPROVED);

    service.place(orderId, customerId, amount, tenantId);

    ArgumentCaptor<RiskRequest> captor =
            ArgumentCaptor.forClass(RiskRequest.class);
    verify(risk).assess(captor.capture());

    RiskRequest sent = captor.getValue();
    assertThat(sent.orderId()).isEqualTo(orderId);
    assertThat(sent.customerId()).isEqualTo(customerId);
    assertThat(sent.total()).isEqualByComparingTo(amount);
    assertThat(sent.tenantId()).isEqualTo(tenantId);
    assertThat(sent.idempotencyKey()).isEqualTo(orderId);

    assertThat(repository.existsById(orderId)).isTrue();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
}
~~~

Add:

~~~java
import org.mockito.ArgumentCaptor;
import static org.mockito.ArgumentMatchers.any;
~~~

Here, stubbing with `any` is compensated by **strict assertions on the captor**. If you only stub `any`, call the service, and assert success, the test could miss passing the wrong `customerId` or `tenantId`.

### 8.1. Do Not Replace Every Matcher with a Captor

If the contract is simple:

~~~java
verify(risk).assess(new RiskRequest(
        orderId, customerId, amount, tenantId, orderId));
~~~

is clear enough without a captor. Use a captor when you need to:

- Check multiple fields with detailed failure messages.
- Inspect dynamically generated `eventId`/correlation IDs.
- Capture multiple requests to verify list contents or logical ordering.
- Assert that payloads omit sensitive data.

`ArgumentCaptor` fits **verification** best. Avoid overusing it to build complicated stubbings when `eq` or `argThat` is expressive enough.

### 8.2. Inspecting Multiple Invocations

~~~java
ArgumentCaptor<RiskRequest> requests =
        ArgumentCaptor.forClass(RiskRequest.class);

verify(risk, times(2)).assess(requests.capture());

assertThat(requests.getAllValues())
        .extracting(RiskRequest::orderId)
        .containsExactly(firstOrderId, secondOrderId);
~~~

This snippet illustrates a **test intentionally executing two assessments** with variables already set up. Do not apply `times(2)` just to exercise capture, especially when the contract requires a single call.

## 9. ArgumentMatchers and Bugs Hidden by any()

A common mistake:

~~~java
when(risk.assess(any(RiskRequest.class)))
        .thenReturn(RiskDecision.APPROVED);

service.place(orderId, customerId, amount, tenantId);

assertThat(repository.existsById(orderId)).isTrue();
~~~

The test can pass even if the service sends the wrong `tenantId` belonging to another tenant. Because the mock returns `APPROVED` for **any `RiskRequest`**, it fails to guard the most critical part of the contract.

Alternative:

~~~java
verify(risk).assess(argThat(req ->
        req.orderId().equals(orderId)
        && req.customerId().equals(customerId)
        && req.total().compareTo(amount) == 0
        && req.tenantId().equals(tenantId)
        && req.idempotencyKey().equals(orderId)));
~~~

When every field is part of the contract, verifying directly with an expected record may be simpler. When some fields are irrelevant or dynamically generated, `argThat` focuses on the specific invariants.

### 9.1. eq() When a Method Has Multiple Parameters

For example, a gateway with:

~~~java
void send(UUID orderId, String tenantId, String payload);
~~~

Mockito:

~~~java
verify(gateway).send(
        eq(orderId),
        eq(tenantId),
        argThat(payload -> payload.contains("\"schemaVersion\":1")));
~~~

If you use a matcher for one parameter, the other parameters in the same invocation must also be expressed with appropriate matchers (`eq`, `any`, `argThat`, ...); do not mix matchers and raw literals in violation of Mockito rules.

**Note:** the JSON string check is illustrative. To verify wire contracts thoroughly, deserialize the JSON and compare structure/schema rather than relying on `contains`, as spacing, escaping, and serialization can vary.

## 10. Mockito Verification Modes: Matching Strictness to the Contract

| Mockito API | What it checks | Use only when |
| --- | --- | --- |
| `verify(mock)` | Exactly once for matching method/arguments. | The contract requires one specific invocation. |
| `times(n)` | Exactly `n` matching invocations. | Call count is explicitly specified with no hidden retries. |
| `never()` | Zero matching invocations. | Must not be called on invalid/denied branches. |
| `atLeastOnce()` / `atLeast(n)` | Minimum invocation count. | Retries may repeat calls, only a minimum threshold matters. |
| `atMostOnce()` / `atMost(n)` | No more than the specified invocations. | Capping external fees/impact. |
| `only()` | One exact call and no other interactions on the mock. | The contract truly forbids all other interactions. |
| `verifyNoInteractions(mock)` | Mock has received zero invocations so far. | The branch must not touch the dependency. |
| `verifyNoMoreInteractions(mock)` | No unverified invocations remain. | Every interaction on the mock is contract-scoped and controlled. |
| `InOrder` | Order of selected calls. | Ordering is a specified obligation, not merely code layout. |

### 10.1. verifyNoMoreInteractions Is Not "Stricter Is Always Better"

~~~java
verify(risk).assess(expected);
verifyNoMoreInteractions(risk);
~~~

This snippet can make sense when the contract specifies only that single assessment is allowed. However, putting `verifyNoMoreInteractions(...)` into **every test** makes tests brittle when a collaborator adds a valid call such as `isHealthy()` without changing business semantics.

According to Mockito documentation, verifying every interaction is a form of overspecification. Prefer asserting **what is genuinely forbidden** via `never()`, or bounding counts per specific API.

### 10.2. atLeastOnce Can Hide Duplicate Side Effects

~~~java
verify(gateway, atLeastOnce()).send(orderId);
~~~

This passes whether sent once, twice, or ten times. If the gateway sends emails or charges cards, multiplicity can be a business requirement. Separate:

- **Invocation count** of a callback in tests.
- **Delivery attempts** caused by retries.
- **Business side effects** executed in reality.

A test checking only `atLeastOnce` **does not prove a business effect happened exactly once**.

## 11. InOrder: Verifying Order When Ordering Is a Business Rule

Do not verify "call A before B" merely because source code currently reads that way. Yet there are cases where ordering is part of the contract, such as **enqueuing a marketing message only after verifying consent**.

A standalone unit test requiring no Spring context:

~~~java
interface ConsentGateway {
    void requireConsent(UUID customerId);
}

interface MarketingGateway {
    void enqueueOffer(UUID customerId);
}

final class CampaignWorkflow {

    private final ConsentGateway consent;
    private final MarketingGateway marketing;

    CampaignWorkflow(ConsentGateway consent,
                     MarketingGateway marketing) {
        this.consent = consent;
        this.marketing = marketing;
    }

    void sendOffer(UUID customerId) {
        consent.requireConsent(customerId);
        marketing.enqueueOffer(customerId);
    }
}
~~~

Test:

~~~java
@Test
void verifiesConsentBeforeSending() {
    ConsentGateway consent = mock(ConsentGateway.class);
    MarketingGateway marketing = mock(MarketingGateway.class);
    UUID customerId = UUID.randomUUID();

    var workflow = new CampaignWorkflow(consent, marketing);
    workflow.sendOffer(customerId);

    InOrder sequence = inOrder(consent, marketing);
    sequence.verify(consent).requireConsent(customerId);
    sequence.verify(marketing).enqueueOffer(customerId);
}
~~~

These illustrative snippets belong in test source with `org.mockito.InOrder`, `org.junit.jupiter.api.Test`, `java.util.UUID`, and static `Mockito.mock`/`Mockito.inOrder` imports.

**Why is `InOrder` valuable here?** Moving the marketing call ahead of the consent check violates a security/business rule. Ordering is the contract.

### 11.1. Do Not InOrder Every Internal Step

Avoid verifying sequences like:

~~~java
order.verify(calculator).round(...);
order.verify(calculator).applyDiscount(...);
order.verify(formatter).formatTotal(...);
~~~

if they are merely internal computation steps. Assert the final price and business constraints instead. Conversely, if a protocol mandates `beginTransaction → send → acknowledge` per adapter contract, `InOrder` can fit **adapter tests**.

### 11.2. InOrder Does Not Prove Transaction Commits or Cross-Broker Ordering

Even when Mockito confirms `consent` was called before `marketing` on the same thread, that does not prove:

- Consent data was committed before the message.
- The broker received records in that order.
- Another consumer processed them in the right order.
- Another instance did not concurrently send a duplicate message.

Those fall under integration/transaction/broker tests and distributed architecture, not Mockito alone.

## 12. Testing Failures: The Right Interaction Happened, Yet Continuation Must Be Blocked

A contract case to verify: if `RiskAssessment` reports `DENIED`, `orders` must stop after assessment — no save, no event. Section 7's tests already cover both sides.

If a service has two **external ports**, e.g., `RiskAssessment` and `OrderSubmissionGateway`, then when risk is denied:

~~~java
verify(risk).assess(expected);
verify(submissionGateway, never()).submit(any());
~~~

This is an **illustrative** snippet in a test with `submissionGateway` and a real service; it makes sense when `submit` is a forbidden side effect upon rejection. Do not add a fake gateway to production just to have something for tests to verify.

### 12.1. Void Methods Use doThrow When Stubbing Failures

Suppose an external port:

~~~java
public interface AuditGateway {
    void recordAttempt(UUID orderId);
}
~~~

To simulate a failure:

~~~java
doThrow(new IllegalStateException("Audit unavailable"))
        .when(auditGateway)
        .recordAttempt(orderId);
~~~

For value-returning methods:

~~~java
when(risk.assess(expected))
        .thenThrow(new RiskUnavailableException("Provider timeout"));
~~~

**The syntax differs because `void` cannot be passed into `when(...)`**, not because of Spring Modulith.

### 12.2. When an External Side Effect Already Ran Before Rollback

A mock `AuditGateway` throwing an exception inside an `@Transactional` service can roll back the database. However, if a real gateway already sent an HTTP request or email **before** the exception, the source DB transaction cannot undo that side effect.

Interaction verification must therefore accompany a **sound transactional model**: after-commit listeners, transactional event publication, outbox/dispatcher, or compensation where business requires. Never treat `verify(gateway, times(1))` as proof that a distributed system synchronized successfully.

## 13. Verifying Events with PublishedEvents Instead of Mocking the Event Bus

In the `orders` module, `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))` is the mechanism announcing an event occurred. Under `@ApplicationModuleTest`, `PublishedEvents` lets you query events published by the use case:

~~~java
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, orderId))
        .singleElement()
        .satisfies(event ->
                assertThat(event.total())
                        .isEqualByComparingTo(amount));
~~~

If instead you declare:

~~~java
@MockitoBean ApplicationEventPublisher publisher;
~~~

event calls may go only to a Mockito mock instead of Spring's event infrastructure, leaving the test unable to properly verify event publication. `verify(publisher).publishEvent(...)` has a place in **pure unit tests**, yet does not replace `PublishedEvents` in module integration tests.

### 13.1. "Event Published" Does Not Mean "Listener Processed"

With `@ApplicationModuleListener`, listeners in the receiving module can run **after commit**, asynchronously, and in a new transaction. `PublishedEvents` in the producer test proves event publication, **not** that a listener in another module was bootstrapped, executed, completed, or created side effects.

Real listener tests belong in the receiving module or integration tests loading the necessary modules. They must verify transactions and durable state, not just `verify(mockListener).on(event)`.

## 14. Async Verification: timeout() Signals Invocation, Not Business Completion

Mockito supports verifying async interactions:

~~~java
verify(notificationGateway, timeout(2_000))
        .sendConfirmation(orderId);
~~~

`timeout(2_000)` polls within the time bound and **returns as soon as the condition is met**. To expect two calls:

~~~java
verify(notificationGateway, timeout(2_000).times(2))
        .sendConfirmation(orderId);
~~~

Understand clearly:

- It confirms the method **was invoked**, not that the external gateway received/processed it.
- `times(1)` can pass when the first call arrives, while a second call happens **after the assertion finishes**.
- Verifying `never()` immediately after an async trigger does not prevent a callback from arriving later.
- Timing-based tests can flake when executors/CI are busy or brokers/networks are unstable.

### 14.1. Awaitility or Scenario for Real State

When testing `@ApplicationModuleListener`, prefer waiting on **business conditions**:

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(deliveryRepository
                        .existsByOrderId(orderId))
                        .isTrue());
~~~

This is an assertion snippet from an integration test that already has `deliveryRepository` and imports for `await`, `Duration`, and AssertJ; not a complete test class.

Spring Modulith also provides `Scenario` to express event publication and wait for state changes where appropriate. A final assertion on the database/registry is **stronger** than an interaction-only assertion when the goal is knowing the listener finished processing.

### 14.2. Mockito after(...) Is Not the Default Solution

Mockito offers `after(milliseconds)` to evaluate a condition after a full delay, unlike `timeout` which can exit early. Even so, it remains a **time-based interaction check** and does not guarantee no call will occur at any future point.

Instead of stretching arbitrary `sleep` and `after` delays, rely on observable completion state, transaction commits, listener completion/registry status, or proper test synchronization mechanisms.

## 15. Retries, Idempotency, and the Limits of times(1)

Suppose an email-sending listener:

1. Calls `EmailGateway.sendConfirmation(orderId, eventId)`.
2. The provider sends successfully, yet the app loses connection before recording completion.
3. The Event Publication Registry still holds an incomplete publication.
4. Recovery resubmits the event, and the listener calls the gateway again.

A test asserting `verify(gateway, times(1)).sendConfirmation(...)` on the **first callback** does not prove the system will send only once in real life.

Distinguish four quantities:

| Quantity | Example | How to observe |
| --- | --- | --- |
| **Method invocation** | How many times `gateway.send(...)` was called on a mock. | Mockito `verify(..., times(n))`. |
| **Publication attempt** | How many times a listener attempted event delivery. | Registry lifecycle, logs, metrics, integration instrumentation. |
| **Broker/network delivery** | How many times the provider received a record/request. | Broker/HTTP integration logs and protocol acks. |
| **Business effect** | How many emails the customer received, or reservations/charges created. | DB state/provider idempotency/reconciliation. |

When you must guarantee a **single business effect**, use idempotency keys, constraints, transactions, or provider mechanisms, then test the **final side effect** with DB/integration assertions.

### 15.1. Why Does eventId Differ from publicationId?

One `OrderPlaced` event can be delivered to multiple listener targets. The business event ID remains stable across retries; a publication ID identifies a single registry delivery to a specific target. Do not carelessly use publication IDs as cross-consumer business idempotency keys.

### 15.2. Testing Fail-Once Differs from Testing Exactly-Once

A test can stub:

~~~java
when(risk.assess(expected))
        .thenThrow(new RiskUnavailableException("Timeout"))
        .thenReturn(RiskDecision.APPROVED);
~~~

Yet this stub chain **does not create a retry by itself**. If the service has no retry logic, the first call throws and finishes; you must explicitly call again or enable a real Spring Retry/Resilience4j policy through a proxy.

Even when a test sees two invocations, check what is being retried and whether side effects before the failure already committed. Do not blindly add `times(1)` to a workflow with legitimate retries.

## 16. Unit Tests with @Mock vs. Module Tests with @MockitoBean

In a **pure unit test**, mock collaborators and construct the service directly:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTests {

    @Mock RiskAssessment risk;
    @Mock OrderRepository repository;
    @Mock ApplicationEventPublisher publisher;

    @Test
    void sendsOneRequestWithCorrectIdentity() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        var total = new BigDecimal("129900.00");
        var request = new RiskRequest(
                orderId, customerId, total, "tenant-a", orderId);

        when(risk.assess(request))
                .thenReturn(RiskDecision.APPROVED);

        var service = new OrderService(
                risk, repository, publisher);
        service.place(orderId, customerId, total, "tenant-a");

        verify(risk).assess(request);
        verify(repository).save(any(OrderEntity.class));
        verify(publisher).publishEvent(any(OrderPlaced.class));
    }
}
~~~

This snippet belongs in `com.example.shop.orders` with appropriate `JUnit`, `MockitoExtension`, sample classes, Mockito, and AssertJ imports. `OrderEntity` in `orders.internal` is public in this example. Because `OrderService` is created with `new`, `@Transactional` **has no Spring AOP proxy**, and both repository and publisher are mocks.

**Limitation:** it only confirms method calls, not DB commits, event listeners, or the Event Publication Registry. Therefore, when the goal is verifying the `orders` module, the `@ApplicationModuleTest` in Section 5 provides essential complementary coverage.

### 16.1. If a Test Does Not Truly Need Interaction Verification, Skip Mocking

A pure domain class like `DiscountPolicy` can be tested with `new DiscountPolicy()` and monetary assertions. Creating a spy just to `verify(policy).calculate()` only couples the test to execution details.

## 17. @MockitoSpyBean: Observing Real Beans Without Replacing Contract Tests

Spring Framework's `@MockitoBean` uses the **REPLACE_OR_CREATE** strategy in the test `ApplicationContext`. With `STANDALONE`, an unloaded cross-module bean can have a fresh mock created.

`@MockitoSpyBean` uses the **WRAP** strategy and requires an exact real bean. To spy on a real listener or service in a receiving module, you must bootstrap the module owning that bean. In `STANDALONE` for `orders`, spying on `compliance`'s `RiskAssessment` will not work because there is no implementation to wrap.

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealComplianceTests {

    @MockitoSpyBean RiskAssessment risk;

    // Valid only if a real RiskAssessment bean exists
    // in the context; requires matching compliance data and fixtures.
}
~~~

When a spy has a Spring AOP proxy, `verify` on the proxy generally works, yet **stubbing** requires caution with cache/retry/transaction advice. If the real method has side effects, `when(spy.method()).thenReturn(...)` can invoke the real method during setup; prefer `doReturn(...).when(spy).method()` when stubbing is genuinely needed, and consult `AopTestUtils.getUltimateTargetObject(...)` documentation when advice interferes.

**A spy showing expected method invocations still does not prove the public API obeys its data contract**, and spying on every internal method makes tests brittle.

### 17.1. enforceOverride=true: Use Only When the Bean Must Exist

~~~java
@MockitoBean(enforceOverride = true)
RiskAssessment risk;
~~~

This option requires a matching bean to **already be in the context**. It usually does not fit `STANDALONE` for `orders` when `compliance`'s implementation is excluded from bootstrap. Use default `@MockitoBean` when standing up a fake cross-module collaborator, and keep another integration test without overrides to prove real wiring.

### 17.2. Older Spring Boot Versions

Spring Boot projects prior to 3.4 can use `@MockBean` and `@SpyBean` from the Boot test package. Starting in Spring Boot 3.4, those annotations are deprecated in favor of Spring Framework 6.2+'s `@MockitoBean`/`@MockitoSpyBean`. Do not swap imports mechanically if dependencies do not yet support them.

## 18. Verifying Through Proxies or Multiple Beans: Checking the Right Object

When multiple `RiskAssessment` implementations exist, mocking by type can be ambiguous. Spring Test supports selecting by `@Qualifier` or `name`:

~~~java
@MockitoBean(name = "retailRiskAssessment")
RiskAssessment risk;
~~~

The test must also ensure `OrderService` actually injects the bean named `retailRiskAssessment`. If module scanning is restricted or another fallback bean exists, the test might verify **a mock that the SUT never used**.

Useful debugging signals:

- `Wanted but not invoked`: the service did not call the expected mock, called another bean, skipped the branch, or inputs did not match.
- `TooManyActualInvocations`: the same method/arguments matched more times than expected; check for retries, duplicate events, or double-call logic.
- `ArgumentsAreDifferent`: the method ran, yet the payload did not match the contract.
- Spring context fails to start: annotations/qualifiers may be wrong or the module test boundary may be misconfigured.

Do not paper over every verify failure with `atLeastOnce()` or `any()`. Confirm the **real contract** and execution flow before loosening constraints.

## 19. Provider Contract and Integration Tests: What Mockito Does Not Prove

In the `orders` test, the statement:

~~~java
when(risk.assess(expected)).thenReturn(RiskDecision.APPROVED);
~~~

only simulates the scenario "`compliance` returns `APPROVED`." It **does not prove** the real `compliance` implementation returns that result for such inputs, maps tenants properly, or actually honors the idempotency key.

You also need:

1. **Provider module tests** inside `compliance`: real implementation produces `APPROVED`, `DENIED`, and technical errors per contract.
2. **Wiring integration tests** with `DIRECT_DEPENDENCIES`: no override of public `RiskAssessment`, booting both `orders` and `compliance`.
3. **Adapter tests** if `compliance` calls external HTTP/DB: test requests/headers/timeouts and error mapping with a fake server or Testcontainers.
4. **Security tests**: never send the wrong tenant, never leak sensitive data in logs or messages.

### 19.1. Real Integration Test Skeleton

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersAndComplianceIntegrationTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;
    @Autowired ComplianceFixture complianceFixture;

    @Test
    void approvedRiskFromRealProviderCreatesOrder() {
        UUID customerId = complianceFixture.createApprovedCustomer();
        UUID orderId = UUID.randomUUID();

        orders.place(orderId, customerId,
                new BigDecimal("129900.00"), "tenant-a");

        assertThat(repository.existsById(orderId)).isTrue();
    }
}
~~~

`ComplianceFixture` is a **hypothetical test fixture**, not a class provided automatically by Spring Modulith. You must define appropriate data/beans; this test's purpose is **not mocking `RiskAssessment`** so wiring and the real implementation are exercised.

### 19.2. Do Not Replace Contract Tests with Call Counts

If the `RiskAssessment` API switches from `BigDecimal` to minor currency units or changes tenant semantics, a unit test can still verify the exact arguments that test itself just stubbed. Contract compatibility must be tested **on both sides**. Mocks reflect consumer assumptions; contract/provider integration tests prove those assumptions hold in reality.

## 20. Test Quality: Avoiding Oververification

### 20.1. Bad Example: Verifying Every Implementation Step

~~~java
verify(validator).checkId(orderId);
verify(validator).checkAmount(amount);
verify(calculator).normalize(amount);
verify(factory).newOrder(...);
verify(repository).save(...);
verify(eventFactory).build(...);
verify(publisher).publishEvent(...);
~~~

This is a chain of calls that **may simply be implementation details**. Refactoring to merge validators, swap an object factory, or optimize calculations will break the test even when results are right.

### 20.2. Better Example: One Contract Interaction + Observable Outcomes

~~~java
verify(risk).assess(expected);
assertThat(repository.findById(orderId)).isPresent();
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, orderId))
        .hasSize(1);
~~~

It verifies only the **cross-boundary call**, while DB data and events are asserted via real infrastructure.

### 20.3. When Does verifyNoMoreInteractions Have Value?

If the contract of a **billed gateway** states a single command may send **only one specific request type**, `verifyNoMoreInteractions(gateway)` after your verifications can guard that policy. Yet if the gateway adds valid methods like health checks or tracing metadata, this assertion easily becomes overly strict. Leave a comment stating **why any additional interaction is a violation**.

### 20.4. Mutations Help Assess Protection Strength

Try imagining buggy changes:

| Production mutation | Which test catches it? |
| --- | --- |
| Wrong `tenantId` passed | `verify(risk).assess(expected)` or `ArgumentCaptor`. |
| Calling `assess` twice | `verify(times(1))` if the call limit is contractual. |
| Calling compliance even when amount is zero | `verifyNoInteractions(risk)` on the invalid branch. |
| `RiskDecision.DENIED` still saves the order | DB/event assertions on the denied branch. |
| Not publishing `OrderPlaced` after approval | `PublishedEvents` assertion. |
| `OrderEntity` persists wrong customer | Query database and assert fields. |
| Importing `compliance.internal.RiskRuleRepository` | `ApplicationModules.verify()`. |
| Real compliance implementation returns wrong decision | Provider contract/integration tests, **not** guaranteed by mocks. |

A test packed with `verify` lines is not necessarily better protection than a test with a few targeted assertions aimed squarely at the contract.

## 21. CI Quality Gates: Combining Four Kinds of Evidence

| Gate | Objective | Tool/assertion |
| --- | --- | --- |
| **Architecture** | Ensure `orders` uses only `compliance :: api`. | `ApplicationModules.verify()`. |
| **Contract interaction** | Right request/tenant/idempotency; no call on invalid input. | `@ApplicationModuleTest`, `@MockitoBean`, `verify`, `never`/captor. |
| **Business state** | Approved saves order; denied/unavailable does not. | Real repository, exception assertions. |
| **Event publication** | Approved publishes accurate `OrderPlaced`. | `PublishedEvents`, no mocked publisher. |
| **Provider contract** | Real `compliance` understands requests and responds accurately. | Provider module tests. |
| **Wiring** | Both modules interact for real. | `DIRECT_DEPENDENCIES`/integration tests without API overrides. |
| **Transaction** | Proper rollback/commit; after-commit listeners do not fire early. | `TransactionTemplate`, database, and listener tests. |
| **Async/retry** | Failed publications recover without multiplying business effects. | `Scenario`/Awaitility, Registry, idempotency markers. |
| **External protocol** | HTTP/broker wire contract is accurate. | Fake server/Testcontainers, schema/header assertions. |

### 21.1. Architecture Test Independent of Mockito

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

`verify()` detects dependency/named-interface violations and structural constraints of Spring Modulith. It **does not check runtime call counts of `risk.assess`**, so it must run alongside interaction tests.

### 21.2. Test Isolation and Limitations

- `@MockitoBean` resets between test methods, yet resetting mocks **does not clean the database**.
- Scope test data with unique UUIDs; clean publication/broker fixtures when running event integration tests.
- Under parallel execution, avoid sharing mocks or contexts that are not managed in a thread-safe way.
- Never use fixed `Thread.sleep` to await async events; prefer bounded conditional waits.
- Do not wrap tests needing after-commit behavior in rollback-by-default test transactions.
- Never conclude "system-wide exactly-once" from a single in-process Mockito `verify`.

## 22. Case Study Exercise

A Spring Modulith application has:

- `checkout`: accepts order confirmation commands and publishes `CheckoutCompleted`.
- `payments`: public API `PaymentAuthorization.authorize(AuthorizationRequest)`.
- `marketing`: external subscriber needing to receive events after commit.

The `payments` contract specifies requests carry `checkoutId`, `customerId`, `amount`, `currency`, and `idempotencyKey`. One valid checkout performs one authorize call per **logical command**, while the provider may perform network retries with the same idempotency key.

### Questions

1. In `@ApplicationModuleTest(STANDALONE)` for `checkout`, which object should be mocked?
2. When total is `0`, should you use `verifyNoInteractions` or some form of `verify(...)` to state "payment must not be called"?
3. When approved, which fields of `AuthorizationRequest` should be verified?
4. Why doesn't `verify(payments).authorize(request)` prove checkout data committed?
5. If payment is `DECLINED`, what should you assert besides `verify`?
6. Why doesn't `verify(..., times(1))` guarantee the payment provider charged only once across timeouts/retries?
7. When is `InOrder` valuable in a checkout workflow?
8. What is the risk of putting `verifyNoMoreInteractions(payments)` in every test?
9. Does `PublishedEvents` seeing `CheckoutCompleted` prove the `marketing` listener completed?
10. If `checkout` imports `payments.internal.PaymentRepository` and mocks it, which test catches the architectural violation?

### Reference Answers

1. Mock the **public API** `payments.api.PaymentAuthorization` if the test only guards `checkout`; do not mock the current module's service/repository/publisher when verifying DB and events.
2. `verifyNoInteractions(payments)` forbids any call whatsoever; or `verify(payments, never()).authorize(...)` if only that action is forbidden and the chosen arguments/matchers cover the contract.
3. Exact checkout/customer, amount and currency, tenant if present, and **stable idempotency key**; use an expected record or `ArgumentCaptor`.
4. Mockito only observes method invocations; you must query the real repository/verify transactions.
5. No completed status saved, no `CheckoutCompleted` published, and the right business error/exception returned.
6. A mock in a test only counts invocations observed during that test; network retries, lost acks, and provider side effects require separate idempotency/reconciliation.
7. When the contract mandates a validation/consent check occur **before** an irreversible action; do not use it solely to lock down internal method order.
8. High overspecification risk: adding a valid auxiliary interaction breaks tests even while the core contract holds.
9. No. It only observes publication; you need after-commit/async listener tests, side-effect checks, and registry verification as appropriate.
10. `ApplicationModules.of(...).verify()` checks module boundaries; Mockito does not legalize illicit imports.

## 23. Checklist Before Writing verify(...)

- [ ] Written down in words the **contract clause** the `verify` statement protects.
- [ ] Confirmed the collaborator is another module's public API or an I/O boundary, not an implementation detail.
- [ ] Distinguished method invocation, logical command, retry attempt, and business effect.
- [ ] If verifying exactly once, **invocation count** is explicitly specified; legitimate retries are not mistakenly banned.
- [ ] Verify the right **target bean**, type/qualifier, arguments, and critical tenant/IDs.
- [ ] Use record equality, `ArgumentCaptor`, or `argThat` based on complexity; avoid overly broad `any()`.
- [ ] Invalid/denied branch tests include `never` or `verifyNoInteractions` when calls are truly forbidden.
- [ ] Do not use `verifyNoMoreInteractions` merely to feel "strict"; have an explicit contract reason.
- [ ] Use `InOrder` only when sequence is a business or protocol obligation.
- [ ] Pair interaction checks with **state, exception, and event** assertions rather than stopping at call counts.
- [ ] Keep `OrderService`, repositories, and publishers real in module tests verifying DB and `PublishedEvents`.
- [ ] Use `@MockitoBean` in Spring contexts on supported versions; `@Mock` in pure unit tests.
- [ ] Use `@MockitoSpyBean` only when a real bean exists and there is a reason to observe real behavior.
- [ ] Do not use `enforceOverride=true` when `STANDALONE` needs a mock created for an excluded cross-module bean.
- [ ] For async behavior, never treat `timeout(times(1))` as proof no further calls arrive later.
- [ ] For retries/brokers, enforce idempotency markers or provider keys and write integration tests checking side effects.
- [ ] Provider modules have contract tests independent of consumer mock assumptions.
- [ ] Have integration/wiring tests that do not override the public API under verification.
- [ ] Run `ApplicationModules.verify()` to protect named interfaces and `allowedDependencies`.
- [ ] CI covers interaction contracts, DB/event state, transactions/async, and architecture.

**Conclusion:** In Spring Modulith, `verify` is valuable when it proves **an interaction obligation at a module boundary or I/O boundary**: right recipient, right payload, no call when forbidden, or contract-mandated count/order. Do not verify every internal implementation step. Mock cross-module public collaborators with `@MockitoBean`, keep business logic, databases, and publishers real in `@ApplicationModuleTest`, and combine `PublishedEvents`, contract/integration tests, and `ApplicationModules.verify()` to protect both behavior and architecture.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and `@MockitoBean` for cross-module dependencies.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `PublishedEvents`, transactional listeners, and `Scenario`.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides, AOP, qualifiers, and spies.
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): `verify`, `times`, `never`, `InOrder`, `timeout`, and `verifyNoMoreInteractions`.

> Application note: examples assume Spring Framework 6.2+, Spring Modulith, and Spring Data JPA configured appropriately. Entities, datasources, test fixtures, bean implementations, and broker infrastructure beyond these examples must be completed per project. This lesson belongs to authoring step STEP_4 and has not yet undergone specialist Content QA or Gradle test execution.
