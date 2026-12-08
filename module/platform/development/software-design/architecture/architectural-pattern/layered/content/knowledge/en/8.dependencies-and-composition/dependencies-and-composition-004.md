# Applying the Dependency Inversion Principle to Protect Business Logic When Necessary

> Chapter: **Dependency Organization and Application Composition**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using layered architecture. This lesson explains how to use the **Dependency Inversion Principle (DIP)** so business logic depends less on concrete technologies such as databases, payment gateways, or external services. The focus is on defining the right contract, placing it on the side that needs the capability, having implementations depend on the contract, and wiring components at the composition root.

DIP is useful when a technical detail is likely to change or needs to be isolated from business logic. Not every call between two classes requires an added interface. Apply this principle at meaningful boundaries where inverting dependency direction reduces the cost of change, testing, or integration.

## 1. The Problem When Business Logic Depends Directly on Technical Details

Suppose a sales application has an order payment use case. If `CheckoutService` directly instantiates the SDK object of a payment provider, it learns how to configure the SDK, format specific requests, handle error codes, and make network calls:

```java
@Service
public class CheckoutService {
    public PaymentReceipt pay(Order order) {
        var client = new AcmePayClient("secret-key");
        var response = client.charge(
            order.getTotal().doubleValue(), "VND");
        return new PaymentReceipt(response.transactionId());
    }
}
```

This is a condensed example to illustrate the dependency. `CheckoutService` depends on the concrete API of `AcmePayClient`. When switching providers, changing SDKs, or wanting to test without making network calls, business orchestration must know and handle those details.

The issue is not using an SDK. The system needs an adapter to communicate with the provider. The issue lies in business logic having to depend directly on that implementation detail. A stable orchestration component becomes hard to change if every underlying technology is imported and used directly.

## 2. What Is the Dependency Inversion Principle?

The **Dependency Inversion Principle (DIP)** is a principle in SOLID stating that:

- High-level modules containing important policies or processes should not depend directly on low-level modules containing implementation details; both should depend on abstractions.
- Abstractions should not depend on details; details should depend on abstractions.

In the payment example:

- `CheckoutService` is the high-level component because it orchestrates the checkout use case.
- `AcmePayClient` is the low-level detail because it represents a specific SDK.
- `PaymentGateway` can be the abstraction describing the capability the use case needs.

When applying DIP, `CheckoutService` only knows `PaymentGateway`. An adapter using the SDK implements that interface. As a result, business code does not need to know which provider is being used.

```mermaid
flowchart TD
    A[CheckoutService<br/>Application] -->|uses| P[PaymentGateway<br/>Port / abstraction]
    I[AcmePaymentAdapter<br/>Infrastructure] -.->|implements| P
    I --> S[AcmePay SDK]
    S --> X[Payment Provider]
```

The dashed arrow shows the adapter implementing the contract. `CheckoutService` calls through the interface; the adapter receives the call at runtime and translates it into SDK operations.

## 3. Placing Abstractions on the Side That Needs the Capability

A common application is having Application define a port describing the capability the use case needs. The interface should use application terminology, without leaking SDK-specific data types.

```java
package com.example.shop.application.port.out;

import java.math.BigDecimal;

public interface PaymentGateway {
    PaymentReceipt charge(PaymentRequest request);
}

public record PaymentRequest(
    String orderReference,
    BigDecimal amount,
    String currency
) {}

public record PaymentReceipt(
    String transactionId,
    PaymentStatus status
) {}

public enum PaymentStatus {
    APPROVED,
    DECLINED
}
```

The contract expresses what Application needs: request payment with an order reference, amount, and currency; receive back a transaction ID and status. It does not contain `AcmePayRequest`, `AcmePayResponse`, or SDK classes.

The application service uses the port:

```java
package com.example.shop.application;

@Service
public class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orders;

    public CheckoutService(PaymentGateway paymentGateway,
                           OrderRepository orders) {
        this.paymentGateway = paymentGateway;
        this.orders = orders;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.ensurePayable();
        PaymentReceipt receipt = paymentGateway.charge(
            new PaymentRequest(
                order.getId().toString(),
                order.getTotal(),
                order.getCurrency()));

        if (receipt.status() == PaymentStatus.APPROVED) {
            order.markPaid(receipt.transactionId());
            orders.save(order);
        }

        return new CheckoutResult(order.getId(), receipt.status());
    }
}
```

`CheckoutService` orchestrates the use case and invokes business behavior such as `ensurePayable()` or `markPaid(...)`. It only knows the `PaymentGateway` contract. The example omits several concerns such as timeout handling, asynchronous payment confirmation, and idempotency; in a real system, these scenarios must be designed around the provider's protocol and business requirements.

The Infrastructure adapter implements the contract using the concrete SDK:

```java
package com.example.shop.infrastructure.payment;

@Component
public class AcmePaymentAdapter implements PaymentGateway {
    private final AcmePayClient client;

    public AcmePaymentAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentReceipt charge(PaymentRequest request) {
        AcmePayResponse response = client.charge(
            request.orderReference(),
            request.amount(),
            request.currency());

        PaymentStatus status = response.approved()
            ? PaymentStatus.APPROVED
            : PaymentStatus.DECLINED;

        return new PaymentReceipt(response.transactionId(), status);
    }
}
```

The adapter converts from contract types to SDK types and back. If the SDK throws proprietary exceptions, the adapter can translate them into integration errors understood by Application, or represent failure results per the chosen contract. Provider-specific exceptions and data types should not propagate deep into Domain.

In this arrangement, Application's source code defines `PaymentGateway`; Infrastructure's source code imports the interface to implement it. Thus, the compile-time dependency points from the adapter inward to the abstraction. At runtime, Application calls the interface and the adapter object performs the actual call.

## 4. Distinguishing Source-Code Dependency Direction from Runtime Call Flow

When first looking at a diagram, one may see Application calling Infrastructure and assume Application still depends on Infrastructure. Two aspects must be distinguished:

| Aspect | In the Payment Example |
|---|---|
| Source-code dependency (compile-time) | `AcmePaymentAdapter` imports and implements `PaymentGateway`; `CheckoutService` only imports `PaymentGateway` |
| Runtime call flow (runtime) | `CheckoutService` calls `PaymentGateway.charge(...)`; the `AcmePaymentAdapter` object receives the call and invokes the SDK |

Execution flow can travel outward from business logic to the adapter, while source-code dependency direction still points inward toward the abstraction. This is the key meaning of inverting dependencies.

If Application imports `AcmePaymentAdapter` or `AcmePayClient`, the boundary is broken even if another interface exists in the code. An interface is only useful when the high-level side genuinely depends on it and does not need to know the concrete implementation class.

## 5. How DIP Differs from Dependency Injection?

The two concepts are related but not synonymous:

- **Dependency Inversion Principle (DIP):** a design principle concerning dependency direction among high-level components, details, and abstractions.
- **Dependency Injection (DI):** a technique for supplying a dependency to an object from outside, rather than having the object instantiate that dependency itself.

For example, constructor injection in Spring is one way of performing DI:

```java
public CheckoutService(PaymentGateway paymentGateway,
                       OrderRepository orders) {
    this.paymentGateway = paymentGateway;
    this.orders = orders;
}
```

Spring finds a bean matching the `PaymentGateway` type and passes it into the constructor when creating `CheckoutService`. This saves the service from calling `new AcmePaymentAdapter(...)` itself.

However, DI does not automatically guarantee DIP. If a constructor accepts `AcmePaymentAdapter` directly, the object is still injected, yet high-level code still depends on the detail. Conversely, an application can apply DIP and wire dependencies manually in code without using a DI framework.

## 6. Wiring Dependencies at the Composition Root

The **composition root** is the place in an application responsible for creating and connecting components. With Spring, the composition root is typically expressed through application configuration, component scanning, and container-managed beans.

If the adapter is annotated `@Component`, the service is annotated `@Service`, and each dependency has a matching bean, Spring can wire them automatically via constructors:

```java
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

When multiple implementations exist or selection by configuration is needed, beans can be declared explicitly:

```java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(AcmePayClient client) {
        return new AcmePaymentAdapter(client);
    }
}
```

If multiple beans simultaneously implement `PaymentGateway`, the choice must be specified via `@Primary`, `@Qualifier`, or appropriate conditional configuration. For example, a sandbox adapter may be used in staging environments and a real adapter in production. Secrets like API keys should be retrieved from secure configuration, not hardcoded in source code.

Centralized wiring prevents `CheckoutService` from needing to know which adapter is chosen. Deployment configuration decides the concrete wiring, while the service relies only on the contract.

## 7. Using Abstractions to Test Business Logic

When Application depends on an interface, tests can supply a fake or mock in place of the real adapter. Consequently, tests do not need to connect to the payment provider or perform network transactions.

Example of a simple fake:

```java
class FakePaymentGateway implements PaymentGateway {
    private PaymentStatus nextStatus = PaymentStatus.APPROVED;

    void setNextStatus(PaymentStatus status) {
        this.nextStatus = status;
    }

    @Override
    public PaymentReceipt charge(PaymentRequest request) {
        return new PaymentReceipt("test-transaction", nextStatus);
    }
}
```

In unit tests, pass the fake into `CheckoutService` and verify:

- When the payment gateway returns `APPROVED`, the order transitions to paid status and is saved.
- When the payment gateway returns `DECLINED`, the order is not marked as paid.
- When the order is not in a payable state, business behavior rejects before calling the payment gateway.

These tests verify how Application coordinates business logic without needing the real SDK. The adapter still needs separate integration tests to verify request/response mapping, authentication, timeouts, and provider error translation.

## 8. Not Every Dependency Needs an Interface

DIP does not mean creating an interface for every class or every method. If a service only uses a stable internal utility class, adding an interface and a single implementation can increase file count, increase configuration, and make code harder for readers to follow without creating a useful boundary.

Consider an abstraction when one or more reasons apply:

- Business logic currently depends on a volatile technology or provider.
- Multiple implementations are needed for different environments or policies.
- You want to test business logic without spinning up real infrastructure.
- There is an explicit contract between modules or deployment boundaries.
- A technical detail can be replaced without changing business goals.

Do not create interfaces merely because "every class must have an interface," or assuming abstractions automatically make code better. If there is no substitutability, no clear boundary, and the detail creates no friction for testing or change, a direct dependency can be simpler and more appropriate.

## 9. Designing Small and Stable Ports

A good port represents the consumer's needs. Avoid exposing the entire SDK API or a generic repository with dozens of methods as the contract for a use case.

For example, `PaymentGateway.charge(...)` is a purposeful contract. If the application also needs refunds, a separate port or operation with clear data types and results can be added:

```java
public interface RefundGateway {
    RefundReceipt refund(RefundRequest request);
}
```

Splitting interfaces by capability ensures adapters and consumers depend only on the relevant part of the contract. However, also avoid splitting so finely that every method has its own interface without practical reason.

Contracts should use application or domain data types, clearly defining currencies, reference identifiers, and possible outcomes. Ambiguous types like `Object`, `Map<String, Object>`, or returning raw SDK responses should be avoided because they cause the abstraction to leak implementation details.

## 10. Where to Apply DIP in Layered Architecture?

Boundaries where inverting dependency direction is often useful include:

| Boundary | Abstraction May Live On | Adapter/Implementation May Live In |
|---|---|---|
| Data access | Application or Domain, depending on repository role | Infrastructure persistence: JPA, JDBC, SQL |
| Sending notifications | Application: `NotificationSender` | Infrastructure: SMTP, SMS provider, message broker |
| Payments | Application: `PaymentGateway` | Infrastructure: provider SDK |
| File storage | Application: `DocumentStorage` | Infrastructure: local disk or object storage |
| Reading system time | Application/Domain: `Clock` or equivalent abstraction | Adapter providing system clock or fake clock for tests |

The exact location of interfaces depends on the project's module structure and conventions. A helpful rule is placing the contract near the component that needs the capability, so the contract expresses the consumer's needs. The adapter depends on the contract and translates it into technical operations.

In traditional layered architecture, upper layers may call lower-layer APIs. When the lower layer is an infrastructure detail that business logic needs to use, DIP allows placing a port on the inside and having the outer adapter implement the port. This approach is commonly used in Hexagonal or Clean Architecture, yet can also be applied partially in a standard layered application.

## 11. Common Mistakes When Applying DIP

- **Creating an interface yet still depending on the implementation:** Application declares fields or constructors with the adapter class rather than the interface type.
- **Letting the abstraction depend on a framework:** a business interface accepts `HttpServletRequest`, `EntityManager`, or SDK response types.
- **Placing the contract on the wrong side:** the business module has to import an Infrastructure package merely to use an interface owned by Infrastructure, leaving the dependency direction uninverted.
- **Putting business rules inside adapters:** adapters should only translate and handle technical communication; decisions about order status or payment eligibility belong in Domain/Application.
- **Using a service locator or calling the container directly:** components looking up beans themselves hide dependencies and are harder to test than constructor injection.
- **Over-abstraction:** too many single-method interfaces increase navigation cost without protecting any meaningful boundary.

When reviewing, trace imports and constructor types to see what high-level components depend on. Then verify whether interfaces describe the caller's real needs, whether adapters depend on interfaces, and which component is responsible for wiring implementations.

## 12. How to Decide Whether to Invert a Dependency

Before adding a port or interface, ask yourself:

1. Which detail does the high-level component currently depend on? Is that detail likely to change or hinder testing?
2. Can the need be described with a small contract using business terminology?
3. Which module needing the capability should own the contract?
4. Which adapter will implement the contract, and who will wire it?
5. Can the high-level component be tested with a fake without using real infrastructure?
6. Are the interface, mapping, and configuration costs worth the benefits of this boundary?

If the answers indicate a boundary genuinely needs protection, DIP helps keep business code more stable when technology changes. If the dependency is already simple, stable, and creates no significant friction, keeping a direct structure may be a reasonable decision.

## Key Takeaways

- DIP requires high-level and low-level components to depend on abstractions; implementation details depend on abstractions.
- Place ports near the side needing the capability, use application-owned data types, and let Infrastructure adapters implement the contract.
- Distinguish source-code dependency direction from runtime call flow: Application calls the interface, and the adapter receives the call via dispatch.
- Dependency Injection is a technique for supplying dependencies; it supports DIP but does not by itself guarantee the design has inverted dependency direction.
- Spring can wire implementations via constructor injection, component scanning, or `@Bean` at the composition root.
- Use abstractions when they protect a meaningful boundary; there is no need to create an interface for every class.
