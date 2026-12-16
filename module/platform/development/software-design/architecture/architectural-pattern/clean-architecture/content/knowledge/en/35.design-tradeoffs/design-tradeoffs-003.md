# Evaluating the Benefits of Ports vs. the Cost of Interfaces and Indirection Layers

A port is a contract defined by an inner layer to request a capability from the outside or to expose a behavior for an adapter to call in. An adapter implements that contract using a specific database, HTTP client, message broker, or SDK. A port is commonly represented as an interface in Java, yet **merely creating an interface does not create a useful port**: its value lies in the boundary it protects.

Every port carries a cost: extra data types, mapping, implementations, Composition Root configuration, contract tests, and an extra step of indirection when reading code. Creating a port for every class adds more layers to the system without improving changeability. Conversely, lacking a port at a volatile boundary can cause business policies to depend directly on frameworks or vendors.

This lesson belongs to the **Design Trade-offs** chapter of the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE module, aimed at separating business policies from the UI, database, and frameworks according to the Dependency Rule. The focus is **"Evaluating the Benefits of Ports vs. the Cost of Interfaces and Indirection Layers"**.

## 1. How a Port Differs from a Regular Interface in Architectural Purpose

A port is a contract owned by the inside of a boundary:

- An input port describes how an actor or adapter asks Application to execute a Use Case.
- An output port describes a capability Application needs from an external system, such as saving an order, sending a payment, or publishing a message.
- Adapters in the outer ring translate that contract to specific APIs, schemas, and protocols.

~~~mermaid
flowchart LR
    WEB["HTTP adapter"] --> IN["Input port"]
    IN --> UC["Use Case"]
    UC --> OUT["Output port"]
    OUT --> DB["Persistence adapter"]
    OUT --> PAY["Payment adapter"]
    DB --> STORE["Database"]
    PAY --> PROVIDER["Payment provider"]
~~~

Source code dependencies point inward: Application defines the output port; adapters depend on the port to implement it. At runtime, the Composition Root wires the concrete implementations.

An interface is merely a language mechanism. If an interface is created only to rename a class, creates no boundary, isolates no dependency, and has no reason to swap implementations, it may just be unnecessary indirection.

## 2. Evaluate Benefits and Costs Before Creating a Port

A port is worthwhile when it reduces change risk or clarifies an important boundary. Consider the following questions:

| Criterion | High port value when... | Low port value when... |
| --- | --- | --- |
| Substitutability | Multiple providers exist or swapping technology is realistic | The implementation is stable and owned by the same module |
| Dependency risk | External APIs change, frameworks have their own lifecycles | The class only uses simple internal data types |
| Testing | Need to fake a side effect or slow/unstable dependency | A fake would just duplicate the real class's logic |
| Ownership | The contract expresses a business capability Application needs | The interface merely mirrors the vendor's API |
| Lifecycle | The boundary has distinct retry, timeout, transaction, or failure semantics | The call is pure, synchronous, and has no meaningful boundary |
| Complexity | Mapping creates clear and meaningful isolation | Mapping only renames fields without protecting a contract |

A useful mental model is to compare **the cost of creating and maintaining the abstraction** against **the cost of change under direct dependency**. There is no need to compute pseudo-precise scores; state concrete risks instead: will changing providers force Use Case edits, will tests need to boot a real database, where are timeout errors classified, or will transactions leak across the boundary?

## 3. When a Port Adds Value: Payment Integration

A payment Use Case that depends on a specific provider's API gets locked into its SDK:

~~~java
// ANTI-PATTERN: Application depends on the vendor's SDK and response types.
public final class CheckoutInteractor {
    private final AcmePayClient client;

    public CheckoutInteractor(AcmePayClient client) {
        this.client = client;
    }

    public AcmePayResponse checkout(AcmePayRequest request) {
        return client.charge(request);
    }
}
~~~

If the provider changes, Application must change its request/response types, exceptions, retry semantics, and status handling. Tests must also understand that specific client.

Replace it with a port expressed as a business capability:

~~~java
// application/port/out/PaymentAuthorizationPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.PaymentRequest;
import com.acme.learning.application.model.PaymentResult;

public interface PaymentAuthorizationPort {
    PaymentResult authorize(PaymentRequest request);
}
~~~

Application models contain no SDK types:

~~~java
// application/model/PaymentRequest.java
package com.acme.learning.application.model;

public record PaymentRequest(
        String orderId,
        long amountMinor,
        String currency,
        String idempotencyKey) {}
~~~

~~~java
// application/model/PaymentResult.java
package com.acme.learning.application.model;

public sealed interface PaymentResult
        permits PaymentResult.Authorized,
                PaymentResult.Declined,
                PaymentResult.OutcomeUnknown {
    record Authorized(String authorizationId) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record OutcomeUnknown() implements PaymentResult {}
}
~~~

The port does not mirror endpoints like `createChargeV2` or `reserveFundsForCard`. It states that Application needs to authorize an amount and distinguish among approved, declined, and unknown outcomes.

## 4. Use Case Uses the Port to Enforce Policy

Simple example: only an unpaid order can be authorized; if payment succeeds, mark the order as paid; if the provider declines, keep the unpaid status.

~~~java
// domain/order/Order.java
package com.acme.learning.domain.order;

public final class Order {
    private final String id;
    private final long totalMinor;
    private final String currency;
    private String authorizationId;

    public Order(String id, long totalMinor, String currency) {
        if (totalMinor <= 0) throw new IllegalArgumentException("INVALID_TOTAL");
        this.id = id;
        this.totalMinor = totalMinor;
        this.currency = currency;
    }

    public boolean isPaid() {
        return authorizationId != null;
    }

    public void markPaid(String authorizationId) {
        if (isPaid()) throw new IllegalStateException("ORDER_ALREADY_PAID");
        if (authorizationId == null || authorizationId.isBlank()) {
            throw new IllegalArgumentException("AUTHORIZATION_REQUIRED");
        }
        this.authorizationId = authorizationId;
    }

    public String id() { return id; }
    public long totalMinor() { return totalMinor; }
    public String currency() { return currency; }
}
~~~

~~~java
// application/port/out/OrderRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.order.Order;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(String orderId);
    void save(Order order);
}
~~~

~~~java
// application/model/CheckoutCommand.java
package com.acme.learning.application.model;

public record CheckoutCommand(String orderId, String idempotencyKey) {}
~~~

~~~java
// application/model/CheckoutResult.java
package com.acme.learning.application.model;

public sealed interface CheckoutResult
        permits CheckoutResult.OrderNotFound,
                CheckoutResult.AlreadyPaid,
                CheckoutResult.Paid,
                CheckoutResult.PaymentDeclined,
                CheckoutResult.PendingConfirmation {
    record OrderNotFound() implements CheckoutResult {}
    record AlreadyPaid() implements CheckoutResult {}
    record Paid(String authorizationId) implements CheckoutResult {}
    record PaymentDeclined(String reasonCode) implements CheckoutResult {}
    record PendingConfirmation() implements CheckoutResult {}
}
~~~

~~~java
// application/usecase/CheckoutInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.order.Order;

public final class CheckoutInteractor {
    private final OrderRepository orders;
    private final PaymentAuthorizationPort payments;

    public CheckoutInteractor(
            OrderRepository orders,
            PaymentAuthorizationPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    public CheckoutResult execute(CheckoutCommand command) {
        Order order = orders.findById(command.orderId()).orElse(null);
        if (order == null) return new CheckoutResult.OrderNotFound();
        if (order.isPaid()) return new CheckoutResult.AlreadyPaid();

        var request = new PaymentRequest(
                order.id(), order.totalMinor(), order.currency(),
                command.idempotencyKey());

        PaymentResult payment = payments.authorize(request);
        if (payment instanceof PaymentResult.Declined declined) {
            return new CheckoutResult.PaymentDeclined(declined.reasonCode());
        }
        if (payment instanceof PaymentResult.OutcomeUnknown) {
            return new CheckoutResult.PendingConfirmation();
        }

        var authorized = (PaymentResult.Authorized) payment;
        order.markPaid(authorized.authorizationId());
        orders.save(order);
        return new CheckoutResult.Paid(authorized.authorizationId());
    }
}
~~~

The Use Case depends on Application's capabilities and contracts, unaware of whether the provider uses REST, an SDK, or another protocol. Distinguishing `OutcomeUnknown` also prevents the Use Case from treating a timeout as a decline and creating a duplicate transaction with a different idempotency key.

This condensed example does not address distributed transactions between the provider and the order store. A real system needs stable idempotency, persisting a pending payment state, and reconciliation when external outcomes remain unknown.

## 5. Adapters and Composition Root Own Volatile Parts

The adapter translates inner models to the provider API:

~~~java
// adapter/out/payment/AcmePayAdapter.java
package com.acme.learning.adapter.out.payment;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.PaymentAuthorizationPort;

public final class AcmePayAdapter implements PaymentAuthorizationPort {
    private final AcmePayClient client;

    public AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        try {
            var response = client.authorize(
                    request.amountMinor(),
                    request.currency(),
                    request.orderId(),
                    request.idempotencyKey());

            return switch (response.status()) {
                case APPROVED ->
                        new PaymentResult.Authorized(response.reference());
                case DECLINED ->
                        new PaymentResult.Declined(mapReason(response.code()));
                default -> new PaymentResult.OutcomeUnknown();
            };
        } catch (AcmePayTimeoutException ex) {
            return new PaymentResult.OutcomeUnknown();
        }
    }

    private String mapReason(String providerCode) {
        return switch (providerCode) {
            case "FUNDS_LOW" -> "INSUFFICIENT_FUNDS";
            case "CARD_INVALID" -> "PAYMENT_METHOD_INVALID";
            default -> "OTHER";
        };
    }
}
~~~

The `AcmePay` class and response names are illustrative examples for an external SDK. The adapter keeps mapping, provider exceptions, and protocols in the outer ring. In a production system, connection failures before sending a request may be classified differently from timeouts after the provider has received the request.

The Composition Root selects the implementation:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentAuthorizationPort paymentAuthorizationPort(AcmePayClient client) {
        return new AcmePayAdapter(client);
    }
}
~~~

When switching providers, you can add a new adapter and swap the wiring in the Composition Root. If Application must change for the new provider, the port is leaking vendor details or the contract does not accurately describe the required capability.

## 6. Test the Use Case Through Fake Ports Without Mocking the SDK

A port provides a seam to verify policies without making network calls or booting an SDK. A fake should simulate the contract, not the provider's entire implementation.

~~~java
final class FakePaymentAuthorization implements PaymentAuthorizationPort {
    PaymentResult nextResult = new PaymentResult.Authorized("auth-1");
    PaymentRequest lastRequest;
    int calls;

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        calls++;
        lastRequest = request;
        return nextResult;
    }
}
~~~

~~~java
import com.acme.learning.application.port.out.OrderRepository;
import com.acme.learning.domain.order.Order;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    InMemoryOrderRepository(Order... initialOrders) {
        for (Order order : initialOrders) orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String orderId) {
        return Optional.ofNullable(orders.get(orderId));
    }

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }
}
~~~

~~~java
import com.acme.learning.application.model.CheckoutCommand;
import com.acme.learning.application.model.CheckoutResult;
import com.acme.learning.application.model.PaymentResult;
import com.acme.learning.application.port.out.OrderRepository;
import com.acme.learning.application.port.out.PaymentAuthorizationPort;
import com.acme.learning.application.usecase.CheckoutInteractor;
import com.acme.learning.domain.order.Order;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CheckoutInteractorTest {
    @Test
    void successfulAuthorizationMarksOrderPaid() {
        var order = new Order("order-1", 2500, "VND");
        var orders = new InMemoryOrderRepository(order);
        var payments = new FakePaymentAuthorization();
        var useCase = new CheckoutInteractor(orders, payments);

        var result = useCase.execute(
                new CheckoutCommand("order-1", "checkout-order-1"));

        assertEquals(new CheckoutResult.Paid("auth-1"), result);
        assertTrue(order.isPaid());
        assertEquals(1, payments.calls);
        assertEquals(2500, payments.lastRequest.amountMinor());
        assertEquals("checkout-order-1", payments.lastRequest.idempotencyKey());
    }

    @Test
    void declinedPaymentDoesNotMarkOrderPaid() {
        var order = new Order("order-2", 2500, "VND");
        var orders = new InMemoryOrderRepository(order);
        var payments = new FakePaymentAuthorization();
        payments.nextResult =
                new PaymentResult.Declined("INSUFFICIENT_FUNDS");

        var result = new CheckoutInteractor(orders, payments).execute(
                new CheckoutCommand("order-2", "checkout-order-2"));

        assertEquals(
                new CheckoutResult.PaymentDeclined("INSUFFICIENT_FUNDS"), result);
        assertFalse(order.isPaid());
    }

    @Test
    void alreadyPaidOrderDoesNotCallPaymentPortAgain() {
        var order = new Order("order-3", 2500, "VND");
        order.markPaid("auth-existing");
        var payments = new FakePaymentAuthorization();

        var result = new CheckoutInteractor(
                new InMemoryOrderRepository(order), payments).execute(
                new CheckoutCommand("order-3", "checkout-order-3"));

        assertInstanceOf(CheckoutResult.AlreadyPaid.class, result);
        assertEquals(0, payments.calls);
    }
}
~~~

`InMemoryOrderRepository` is a fake repository holding `Order` by ID; in real tests you can use a map and return the same aggregate reference. The tests focus on outcomes, order state, and not calling the payment port when an order is already paid. There is no need to verify which private helper the Use Case called.

## 7. Ports Have Costs Too: Test Adapters Separately

Fake ports help test Use Cases, but they do not prove that an adapter maps the provider API correctly. Each adapter needs its own tests for:

- Mapping amount, currency, and idempotency key.
- Mapping provider statuses to neutral results.
- Mapping decline codes according to the contract.
- Ensuring post-send timeouts are not misinterpreted as declines.
- Preventing SDK responses or exceptions from escaping the adapter.

You can use a shared contract test for adapters:

~~~java
import com.acme.learning.application.model.PaymentRequest;
import com.acme.learning.application.model.PaymentResult;
import com.acme.learning.application.port.out.PaymentAuthorizationPort;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

abstract class PaymentAuthorizationContractTest {
    protected abstract PaymentAuthorizationPort gateway();
    protected abstract int successfulAuthorizationsFor(String idempotencyKey);

    @Test
    void mapsApprovedPaymentToAuthorized() {
        var result = gateway().authorize(
                new PaymentRequest("order-1", 2500, "VND", "key-1"));

        assertInstanceOf(PaymentResult.Authorized.class, result);
    }

    @Test
    void repeatedRequestUsesSameIdempotencyIdentity() {
        var request = new PaymentRequest(
                "order-1", 2500, "VND", "stable-key-1");

        var first = gateway().authorize(request);
        var second = gateway().authorize(request);

        assertEquals(first, second);
        assertEquals(1, successfulAuthorizationsFor("stable-key-1"));
    }
}
~~~

Each adapter supplies its own fixture or provider sandbox. Contract tests run with a fake SDK to verify mapping and can be supplemented with sandbox integration tests to verify real semantics. Fakes do not prove that the real provider behaves identically to the simulation.

This is part of the cost of a port: when multiple implementations exist, contract tests and compatible mappings must be maintained. The benefit is that every adapter is verified against the same behavior Application expects.

## 8. Cases Where Adding a Port Is Unnecessary

Not every class needs an interface. For example, a pure, stable policy used only inside Domain that does not represent an external boundary:

~~~java
// domain/pricing/StandardTaxCalculator.java
package com.acme.learning.domain.pricing;

import java.math.BigDecimal;

public final class StandardTaxCalculator {
    public BigDecimal calculate(BigDecimal net, BigDecimal rate) {
        return net.multiply(rate);
    }
}
~~~

If there is only one stable tax calculation rule, no need to swap implementations, no infrastructure dependency, and it can be tested directly, adding a `TaxCalculator` interface with `DefaultTaxCalculator` may just add a layer of indirection.

When tax policies vary by country, tenant, or contract, an abstraction can become useful. In that case, name the contract after the business capability, such as `TaxPolicy`, and select implementations via configuration or appropriate Domain composition. Do not create an abstraction just because "we might need it later".

## 9. Signs a Port Is Too Small, Too Large, or Has Wrong Ownership

| Design | Sign | Adjustment |
| --- | --- | --- |
| Interface per internal class | One stable implementation, no boundary | Use the class directly |
| Port mirroring an SDK | Methods/DTOs/exceptions carry vendor names | Redesign around business capabilities |
| Overly broad generic port | `Repository<T>` with dozens of methods for every aggregate | Create specific ports per Use Case need |
| Port too granular | Every field becomes a separate method call, many round trips | Group into meaningful operations |
| Port too large | One interface combines payment, refund, reporting, customer | Split by interface segregation/capability |
| Adapter with no mapping | Interface forwards the external API verbatim | Re-examine whether a boundary is truly needed |
| Port placed in infrastructure package | Application must import adapter to use the contract | Move port inside to the owning layer |

A port does not need to cover every provider feature. Only include capabilities the current Use Case needs. When new needs arise, expand intentionally or add a separate port; avoid turning one interface into a facade for an entire external system.

## 10. Lifecycle Cost Evaluation

The cost does not stop at writing an interface. Account for:

- **Contract design:** naming capabilities, models, error semantics, and compatibility.
- **Mapping:** converting requests/responses, enums, money, pagination, or identities.
- **Wiring:** configuring implementations in the Composition Root.
- **Testing:** fakes for Use Cases, contract tests for adapters, and integration tests for providers.
- **Debugging:** tracing calls across an extra layer of indirection.
- **Maintenance:** updating the contract when Use Cases genuinely need new capabilities.

Corresponding benefits include vendor/framework isolation, fast policy tests, swapping implementations at one boundary, controlling timeout/retry/error mapping, and keeping Domain/Application stable. If benefits are unclear or based on vague assumptions, starting with a concrete class may be more reasonable. You can extract a port when an actual reason to change emerges.

## 11. Decision Process for Whether to Create a Port

1. Identify which capability the Use Case needs; do not start from the framework's API.
2. Identify which external boundary the dependency crosses: database, provider, broker, filesystem, or actor interface.
3. Estimate the impact of replacing the dependency: how many core classes change, which tests require real infrastructure, which failure semantics get duplicated.
4. Define the smallest contract sufficient for the current Use Case.
5. Place the port in the inner layer that owns the need.
6. Place mapping and implementation in the adapter; wiring in the Composition Root.
7. Write Use Case tests with fakes and adapter tests with contract/integration tests.
8. Re-evaluate if an interface only forwards calls and no longer creates a useful boundary.

A port should have a reason for existing that can be stated in one sentence: "Application needs to authorize payments without depending on a specific provider"; or "The Use Case needs to save an `Order` without knowing about the ORM". Saying only "to make the code cleaner" is not concrete enough.

## 12. Review Checklist

- [ ] The port expresses a capability the inside actually needs.
- [ ] The port is defined in the inner layer that owns the contract.
- [ ] No SDK, HTTP, ORM, broker, or vendor exceptions leak through.
- [ ] Models and error semantics are small and clear.
- [ ] The adapter performs mapping and handles failure modes.
- [ ] The Composition Root is responsible for selecting implementations.
- [ ] Use Cases can be tested with fakes without starting infrastructure.
- [ ] Adapters have corresponding contract/integration tests.
- [ ] Interfaces are not created merely to wrap a single stable class.
- [ ] Generic ports or overly broad abstractions are not created prematurely.
- [ ] Mapping, wiring, testing, and debugging costs are weighed alongside substitutability benefits.

## 13. Summary

A port is worth creating when it protects a meaningful boundary: a volatile dependency, a side effect to isolate, a contract that needs stability, or tests that need to substitute infrastructure. It does not automatically make a design better merely because the code has more interfaces.

- Place ports on the inside that owns the need; adapters on the outside to implement them.
- Design around business capabilities, not by copying vendor APIs.
- Use fakes to test Use Case policies and contract tests to test adapters.
- Factor in mapping, wiring, maintenance, and indirection costs.
- For stable internal classes with no boundary, using the class directly is usually simpler.
- Create abstractions when there is a concrete reason; expand when real needs appear.

Final review question: **"If we removed this interface, would a provider/framework change leak dependencies into Domain/Application or force tests to boot real infrastructure?"** If not, the port may not yet deliver enough value for the cost it adds.
