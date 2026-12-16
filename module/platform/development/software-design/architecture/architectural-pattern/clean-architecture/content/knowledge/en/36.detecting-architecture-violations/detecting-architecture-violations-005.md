# Mappers Containing Business Decisions and Adapters Cross-Calling Each Other Bypassing Use Cases

## Learning Objectives

After this lesson, you will be able to:

- Recognize when a mapper has stepped beyond data conversion and is making business decisions.
- Distinguish structural data checks in adapters from invariants and policies belonging to the domain/application.
- Detect inbound or outbound adapters directly calling other adapters, causing flows to bypass use cases.
- Refactor using input ports, output ports, and domain policies to restore the proper dependency direction.
- Write unit tests for policies/use cases and architecture tests to prevent violations from returning.

In Clean Architecture, mappers and adapters are details at the edge. Mappers convert data representations between two models; adapters translate protocols or technologies into ports that the application understands. Decisions such as whether a discount applies, whether credit is sufficient, or whether an order is confirmed belong to the domain/application. When a mapper decides state on its own or an adapter cross-calls another adapter, policies become scattered and the use case loses its orchestration role.

## 1. What Should a Mapper Do?

A mapper converts data from one representation to another. For example:

- A request DTO into a use case command.
- A persistence entity into a domain object and vice versa.
- A provider response into an application data type.
- Enums, timestamps, currencies, or IDs from external formats into internal types.

A mapper may perform mechanical transformations, normalize formats, and reject data that cannot be represented under the contract. A mapper should not decide business outcomes based on user roles, credit limits, order status, inventory, pricing rules, or promotional conditions.

Distinguish two categories of checks:

| Check type | Example | Appropriate place |
|---|---|---|
| Structural/protocol | Missing required field, malformed date, unrecognized provider enum | Inbound/outbound adapter and mapper |
| Value invariants | Quantity must be positive, money non-negative, ID non-empty | Domain value object/entity |
| Business policy | Whether customer gets a discount, whether order qualifies for confirmation, whether credit is sufficient | Domain policy or use case |
| Orchestration | Reserve stock only after checking the order; capture payment only when reservation succeeds | Use case |

A mapper may invoke a value object constructor to produce a valid type. That does not turn the mapper into the policy owner. Invariants remain defined and enforced by domain types.

## 2. Signs That a Mapper Contains Business Logic

Example of a flawed mapper: while converting a request to an entity, the mapper decides discounts and order status on its own:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.Money;
import java.util.Set;

final class OrderMapper {
    Order toDomain(CreateOrderRequest request, Set<String> roles) {
        var order = Order.create(request.customerId(), request.lines());

        if (roles.contains("VIP")) {
            order.applyDiscount(Money.vnd(100_000));
        }

        if (order.subtotal().isGreaterThan(Money.vnd(1_000_000))) {
            order.markApproved();
        }

        return order;
    }
}
~~~

This mapper is deciding:

- Whether the `VIP` role receives a discount.
- Which monetary threshold makes an order approved.
- Which status gets assigned to the aggregate.

If the VIP policy changes by segment, time window, or campaign, the team has to hunt down the mapper to edit it. If orders are created from messages, batch imports, or a CLI, other adapters may skip this mapper and apply different policies. Mapper unit tests also inadvertently become the place testing business policies.

A proper mapper only converts the request into a command:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderLine;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.ProductId;

final class PlaceOrderRequestMapper {
    PlaceOrderCommand toCommand(CreateOrderRequest request) {
        return new PlaceOrderCommand(
            new CustomerId(request.customerId()),
            request.lines().stream()
                .map(line -> new PlaceOrderLine(
                    new ProductId(line.productId()),
                    line.quantity()
                ))
                .toList()
        );
    }
}
~~~

Here the mapper only converts structure and data types. `CustomerId`, `ProductId`, and `PlaceOrderLine` protect their own invariants, such as non-empty IDs and positive quantities. If the request is missing a field or has invalid syntax, the inbound adapter can return HTTP 400 before calling the use case.

The use case receives the command and applies policies:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.DiscountPolicy;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Order;
import com.acme.shop.shared.application.context.ActorContext;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final DiscountPolicy discounts;
    private final OrderRepository orders;

    public PlaceOrderService(
        DiscountPolicy discounts,
        OrderRepository orders
    ) {
        this.discounts = discounts;
        this.orders = orders;
    }

    @Override
    public OrderId execute(PlaceOrderCommand command, ActorContext actor) {
        Order order = Order.create(command.customerId(), command.lines());

        var discount = discounts.discountFor(
            actor.actorId(), actor.tenantId(), order.subtotal()
        );
        order.applyDiscount(discount);

        orders.save(order);
        return order.id();
    }
}
~~~

In this example, `DiscountPolicy` is an output port if the policy needs to look up data or is externally configured; if the rule is purely domain-level, it can be a domain service without a port. Either way, the decision to apply a discount must be explicitly invoked by the use case/domain, not hidden inside a mapper.

Minimal application contracts used in the example:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Money;
import com.acme.shop.shared.domain.ActorId;
import com.acme.shop.shared.domain.TenantId;

public interface DiscountPolicy {
    Money discountFor(ActorId actorId, TenantId tenantId, Money subtotal);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findPending(OrderId orderId);
}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.application.context.ActorContext;

public interface PlaceOrderUseCase {
    OrderId execute(PlaceOrderCommand command, ActorContext actor);
}
~~~

Commands and line items are application types, not HTTP request DTOs:

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.CustomerId;
import java.util.List;

public record PlaceOrderCommand(
    CustomerId customerId,
    List<PlaceOrderLine> lines
) {}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.ProductId;

public record PlaceOrderLine(ProductId productId, int quantity) {
    public PlaceOrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.ChargeOrderCommand;

public interface ChargeOrderUseCase {
    void execute(ChargeOrderCommand command);
}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.OrderId;

public record ChargeOrderCommand(OrderId orderId) {}
~~~

## 3. Persistence Mappers Must Not Decide State Either

Violations do not happen only in request mappers. Persistence mappers can also turn data into decisions:

~~~java
// Avoid: status is inferred using business rules inside the mapper.
Order toDomain(OrderRow row) {
    Order order = Order.restore(row.id(), row.lines());

    if (row.paymentStatus().equals("CAPTURED")
            && row.stockReserved()) {
        order.confirm();
    }

    return order;
}
~~~

The mapper is deciding that captured payment plus reserved stock qualifies an order for confirmation. That is a state-transition policy; it may bypass other conditions such as fraud review, cancellation, or aggregate versioning.

The mapper should only map the stored status to the domain type:

~~~java
OrderStatus toDomainStatus(String storedStatus) {
    try {
        return OrderStatus.valueOf(storedStatus);
    } catch (IllegalArgumentException exception) {
        throw new PersistenceMappingException(
            "Unknown persisted order status", exception
        );
    }
}
~~~

Then the repository restores the aggregate with its persisted status. The rule for transitioning from `PENDING_PAYMENT` to `CONFIRMED` belongs to the corresponding domain transition method or use case. If the persisted status is invalid, the adapter reports a mapping error instead of picking another business status on its own.

## 4. What Is Cross-Calling Between Adapters and Why Is It Dangerous?

An adapter bridges a boundary and external technology:

- Inbound adapters receive HTTP, message, CLI, or UI input and call an input port.
- Outbound adapters implement an output port using a database, HTTP client, filesystem, or message broker.

An adapter should not orchestrate business workflows by directly calling another adapter. Flawed example:

~~~java
package com.acme.shop.order.adapter.out.payment;

import com.acme.shop.order.adapter.out.customer.CustomerJpaAdapter;
import com.acme.shop.order.application.CreditLimitExceeded;
import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.vendor.payment.VendorPaymentClient;

final class HttpPaymentAdapter implements PaymentPort {
    private final CustomerJpaAdapter customers;
    private final VendorPaymentClient paymentClient;

    HttpPaymentAdapter(
        CustomerJpaAdapter customers,
        VendorPaymentClient paymentClient
    ) {
        this.customers = customers;
        this.paymentClient = paymentClient;
    }

    @Override
    public void charge(OrderId orderId, CustomerId customerId, Money amount) {
        Money available = customers.availableCredit(customerId);
        if (amount.isGreaterThan(available)) {
            throw new CreditLimitExceeded();
        }

        paymentClient.charge(
            orderId.value(), customerId.value(), amount.amount()
        );
    }
}
~~~

`HttpPaymentAdapter` is calling `CustomerJpaAdapter` directly. This creates several problems:

- The payment adapter knows how customers are fetched via JPA and depends on a concrete adapter.
- The credit limit rule lives inside the payment adapter, making it hard to reuse in other flows.
- The use case no longer makes the steps of reading credit and charging payment explicit.
- Testing the payment adapter requires setting up the persistence adapter, making tests slow and brittle.
- Changing the database or credit-check flow can force changes in the payment adapter.

Another variant is a controller directly calling `OrderJpaAdapter.save()` and `HttpPaymentAdapter.charge()` instead of calling `PlaceOrderUseCase`. When that happens, the controller orchestrates business logic itself and may skip validation, transaction boundaries, or use case policies.

## 5. Returning Orchestration to the Use Case

The use case should depend on the required output ports and coordinate the call order:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;

public interface CustomerCreditPort {
    Money availableCredit(CustomerId customerId);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;

public interface PaymentPort {
    void charge(OrderId orderId, CustomerId customerId, Money amount);
}
~~~

The use case enforces the policy and then calls the payment port:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.ChargeOrderCommand;
import com.acme.shop.order.application.CreditLimitExceeded;
import com.acme.shop.order.application.OrderNotFound;
import com.acme.shop.order.application.port.out.CustomerCreditPort;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.application.port.in.ChargeOrderUseCase;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.Order;

public final class ChargeOrderService implements ChargeOrderUseCase {
    private final CustomerCreditPort credit;
    private final PaymentPort payments;
    private final OrderRepository orders;

    public ChargeOrderService(
        CustomerCreditPort credit,
        PaymentPort payments,
        OrderRepository orders
    ) {
        this.credit = credit;
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    public void execute(ChargeOrderCommand command) {
        Order order = orders.findPending(command.orderId())
            .orElseThrow(OrderNotFound::new);

        Money available = credit.availableCredit(order.customerId());
        if (order.total().isGreaterThan(available)) {
            throw new CreditLimitExceeded();
        }

        payments.charge(order.id(), order.customerId(), order.total());
        order.markPaid();
        orders.save(order);
    }
}
~~~

Each adapter implements only its own port:

~~~java
package com.acme.shop.order.adapter.out.customer;

import com.acme.shop.order.application.port.out.CustomerCreditPort;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;
import java.util.Currency;

public final class CustomerJpaAdapter implements CustomerCreditPort {
    private final CustomerJpaRepository repository;

    public CustomerJpaAdapter(CustomerJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public Money availableCredit(CustomerId customerId) {
        CustomerRow row = repository.findById(customerId.value())
            .orElseThrow(CustomerRecordNotFound::new);
        return new Money(
            row.availableCredit(), Currency.getInstance("VND")
        );
    }
}
~~~

~~~java
package com.acme.shop.order.adapter.out.payment;

import com.acme.shop.order.application.port.out.PaymentPort;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.vendor.payment.VendorPaymentClient;

final class HttpPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    HttpPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public void charge(OrderId orderId, CustomerId customerId, Money amount) {
        client.charge(orderId.value(), customerId.value(), amount.amount());
    }
}
~~~

The inbound controller calls only the input port:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.ChargeOrderCommand;
import com.acme.shop.order.application.port.in.ChargeOrderUseCase;
import com.acme.shop.order.domain.OrderId;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class ChargeOrderController {
    private final ChargeOrderUseCase chargeOrder;

    ChargeOrderController(ChargeOrderUseCase chargeOrder) {
        this.chargeOrder = chargeOrder;
    }

@PostMapping("/orders/{id}/charge")
void charge(@PathVariable String id) {
    chargeOrder.execute(new ChargeOrderCommand(new OrderId(id)));
}
}
~~~

Dependencies point from adapters toward application ports. The use case orchestrates the ports; adapters do not need to know any other adapter exists. If a flow has multiple side effects or requires compensation, a use case/saga orchestrates them and defines recovery states.

The use case example above focuses on dependencies and orchestration order. In real payment capture flows, succeeding at charging and then failing to save to the database requires idempotency, compensation, or a durable workflow; a local transaction cannot automatically roll back the payment provider's side effect.

## 6. When May Code Be Shared Between Adapters?

Not every shared dependency is adapter cross-calling. It is acceptable to share:

- A commonly configured HTTP client, serializer, or clock.
- Purely technical DTO/primitive helpers in a shared `infrastructure` package.
- Logging, telemetry, retry policies, or credential providers with clear boundaries.
- Shared SDK libraries configured by the composition root.

The distinguishing line is that a shared technical component must not invoke another use case or own business decisions. Avoid placing one adapter inside another adapter's package and using it like an internal service. If two adapters need the same business capability, have the use case call an appropriate output port or extract a shared domain/application service.

## 7. Testing Mappers and Policies Separately

Mapper tests verify conversion, not discount policies:

~~~java
@Test
void mapsRequestFieldsToCommandWithoutApplyingDiscount() {
    var request = new CreateOrderRequest(
        "customer-7",
        List.of(new CreateOrderLineRequest("product-3", 2))
    );

    var command = mapper.toCommand(request);

    assertEquals(new CustomerId("customer-7"), command.customerId());
    assertEquals(new ProductId("product-3"),
        command.lines().get(0).productId());
    assertEquals(2, command.lines().get(0).quantity());
}
~~~

Policy tests verify discount rules in domain/application:

~~~java
@Test
void vipDiscountIsCalculatedByPolicy() {
    var actorId = new ActorId("user-42");
    var subtotal = Money.vnd(1_000_000);

    var discount = policy.discountFor(
        actorId, new TenantId("tenant-7"), subtotal
    );

    assertEquals(Money.vnd(100_000), discount);
}
~~~

Use case tests verify payment is not called when credit is insufficient:

~~~java
@Test
void rejectsChargeBeforeCallingPaymentWhenCreditIsInsufficient() {
    when(orders.findPending(ORDER_ID)).thenReturn(Optional.of(order));
    when(credit.availableCredit(order.customerId()))
        .thenReturn(Money.vnd(50_000));

    assertThrows(
        CreditLimitExceeded.class,
        () -> service.execute(new ChargeOrderCommand(ORDER_ID))
    );

    verifyNoInteractions(payments);
    verify(orders, never()).save(any());
}
~~~

The test methods below are excerpts from test classes. Fixtures construct valid requests/orders; mappers, policies, and services are instantiated in test setup; use case tests use mocks for repositories and ports.

Adapter tests verify that each adapter maps only its port contract correctly; there is no need to pull other adapters into the test. If an adapter uses a shared HTTP client, fake or mock that client at the technical boundary.

## 8. Using Architecture Tests to Prevent Improper Dependencies

Unit tests prove behavior; architecture tests verify package dependency rules across the entire codebase. With ArchUnit, you can forbid inbound adapters from depending on outbound adapters and forbid outbound adapters from directly depending on each other:

~~~java
package com.acme.shop.architecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

class AdapterBoundaryTest {
    private final JavaClasses classes = new ClassFileImporter()
        .importPackages("com.acme.shop");

    @Test
    void inboundAdaptersMustNotCallOutboundAdapters() {
        ArchRule rule = noClasses()
            .that().resideInAPackage("..adapter.in..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter.out..");

        rule.check(classes);
    }

    @Test
    void outboundAdaptersMustNotDependOnOtherOutboundAdapters() {
        slices()
            .matching("com.acme.shop.order.adapter.out.(*)..")
            .should().notDependOnEachOther()
            .check(classes);
    }

    @Test
    void applicationMustNotDependOnAdapters() {
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..")
            .check(classes);
    }
}
~~~

The slice rule assumes each adapter has its own subpackage directly under `adapter.out`. One adapter must not depend on another adapter; shared technical helpers should live in a separate `infrastructure` package outside `adapter.out` or be intentionally excluded from the rule.

For mappers, class names alone cannot determine whether business logic is present. Use code reviews and unit tests to verify that mappers do not call repositories, gateways, clocks, or policies. If enforcement is needed, place mappers in an `adapter.mapping` package and use ArchUnit to forbid mappers from depending on services/port implementations; mappers may only reference the DTOs and models being converted.

## 9. Signs to Investigate During Code Review

| Sign | Risk | Solution |
|---|---|---|
| Mapper calls a repository or gateway | Mapping is accessing state and making business decisions | Move queries to an output port, decisions to use case/domain |
| Mapper assigns `APPROVED`/`CONFIRMED` status directly | State transition rules are hidden | Call domain methods/policies from the use case |
| Mapper checks roles to apply discounts | Policies scatter per adapter | Move actor and policy into application/domain |
| Controller calls JPA/HTTP adapters directly | Bypasses input ports and use cases | Controller calls only input ports |
| Outbound adapter calls another database adapter | Coupling between technologies and hidden orchestration | Use case calls both output ports |
| Testing one adapter requires mocking another adapter | Boundary has been breached | Mock the SDK/client or port at the proper boundary |
| Same policy is duplicated across multiple mappers | Each flow can yield different results | Create one policy with a clear owner |

## 10. Review Checklist

- [ ] Mappers only convert structure, data types, and representation.
- [ ] Mappers do not query databases/gateways or invoke policies.
- [ ] Invariants reside in domain value objects/entities.
- [ ] Business decisions reside in domain policies or use cases.
- [ ] Inbound adapters call input ports and never call outbound adapters directly.
- [ ] Outbound adapters only implement ports and translate protocols.
- [ ] Adapters do not depend on other concrete adapters to orchestrate business logic.
- [ ] Use cases orchestrate multiple output ports in a clear order.
- [ ] Mappers, policies, and use cases have separate tests matching their responsibilities.
- [ ] Architecture tests protect dependency rules at the package level.

## 11. Practice Exercise

An order creation system has `OrderMapper` automatically applying a discount for VIP customers and marking orders `APPROVED` when the total exceeds a threshold. `PaymentHttpAdapter` calls `CustomerJpaAdapter` to read the credit limit before charging. The REST controller calls `PaymentHttpAdapter` and `OrderJpaAdapter` directly.

Refactor this according to Clean Architecture.

In your solution:

1. List the business decisions misplaced inside mappers and adapters.
2. Rewrite the mapper so it only converts the request DTO into a command.
3. Move the VIP discount and order approval condition into a domain policy/use case.
4. Design `CustomerCreditPort`, `PaymentPort`, and the use case orchestrating them.
5. Write mapper tests, policy tests, and a use case test for insufficient credit.
6. Write ArchUnit rules forbidding inbound adapters from calling outbound adapters and forbidding outbound adapters from directly depending on each other.

A sound design ensures the exact same policy is applied whether requests arrive from REST, messages, or batch jobs; adapters only translate protocols and use cases retain business orchestration.
