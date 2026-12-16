# Composition Root Replaced by a Service Locator or Global Singleton

The composition root is the centralized place that instantiates objects and wires the application's concrete dependencies together. In Clean Architecture, it sits at the outermost edge, typically in the bootstrap or framework layer. If a use case looks up dependencies via a service locator or calls a global singleton, dependencies become hidden: constructor signatures no longer reveal what the use case needs, tests become hard to isolate, and wiring details leak into the core.

Not every singleton-scoped object is wrong. A DI container may create a single shared instance for a stateless service, provided its lifecycle is configured at the composition root and dependencies are passed explicitly. The problem lies in business code reaching out to global state or a global registry to fetch services.

## 1. Identifying Signs of Violations

Common signs:

- Use cases call `ServiceLocator.get(...)`, `ApplicationContext.getBean(...)`, or a static registry to obtain repositories, gateways, or clocks.
- Domain or application code calls `SomeManager.getInstance()` to retrieve a database, HTTP client, or configuration.
- Tests must mutate static variables, reset singletons, or run in a fixed order to avoid interfering with one another.
- Instantiating a use case requires booting a container or loading application-wide configuration even when testing only business rules.
- A class's actual dependencies cannot be determined from its constructor and method parameters.

A service locator hides dependencies behind a generic lookup API. Global singletons can also hold shared mutable state, causing requests or tests to affect one another. Both weaken the boundary between business policy and infrastructure initialization mechanics.

## 2. Problematic Approach

Example of a static locator holding services in a registry:

```java
public final class ServiceLocator {
    private static final Map<Class<?>, Object> services = new HashMap<>();

    private ServiceLocator() {}

    public static <T> void register(Class<T> type, T service) {
        services.put(type, service);
    }

    public static <T> T get(Class<T> type) {
        return type.cast(services.get(type));
    }
}
```

A use case pulls repositories out of the registry itself:

```java
final class CapturePayment {
    void execute(OrderId id) {
        OrderRepository orders = ServiceLocator.get(OrderRepository.class);
        PaymentPort payments = ServiceLocator.get(PaymentPort.class);

        Order order = orders.findById(id).orElseThrow();
        payments.capture(order.total());
        order.markPaid();
        orders.save(order);
    }
}
```

Looking at the constructor, it is impossible to tell that `CapturePayment` needs `OrderRepository` and `PaymentPort`. Tests must also register services into static state before calling the use case. If one test alters the registry without restoring it properly, subsequent tests can accidentally use the wrong fake or adapter. Swapping implementations also depends on registration order and when the locator is initialized.

A similar variant is `Database.getInstance()` or `PaymentGateway.instance()`. Even though the API name differs, the use case still depends on a global access point instead of receiving required contracts through its boundary.

## 3. Moving Wiring Back to the Composition Root

Declare dependencies directly in the constructor. The use case knows only about inner ports:

```java
import java.math.BigDecimal;
import java.util.Optional;

record OrderId(String value) {}
record Money(BigDecimal amount) {}
record Order(OrderId id, Money total, boolean paid) {
    Order markPaid() { return new Order(id, total, true); }
}
record PaymentResult(String reference) {}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

interface PaymentPort {
    PaymentResult capture(Money amount);
}

final class CapturePayment {
    private final OrderRepository orders;
    private final PaymentPort payments;

    CapturePayment(OrderRepository orders, PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    PaymentResult execute(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        PaymentResult result = payments.capture(order.total());
        orders.save(order.markPaid());
        return result;
    }
}
```

The composition root instantiates concrete adapters and passes them into the use case:

```java
final class ApplicationComposition {
    static CapturePayment createCapturePayment(
        DataSource dataSource,
        HttpClient httpClient,
        URI paymentEndpoint
    ) {
        OrderRepository orders = new SqlOrderRepository(dataSource);
        PaymentPort payments = new HttpPaymentAdapter(httpClient, paymentEndpoint);
        return new CapturePayment(orders, payments);
    }
}
```

`DataSource`, `HttpClient`, `SqlOrderRepository`, and `HttpPaymentAdapter` belong to the outer layer. The bootstrap code may use Spring, Guice, or another DI container; its job is to construct the object graph and hand entry points to inbound adapters. The use case does not need to know which container created it.

```mermaid
flowchart TB
    A[Composition root / Bootstrap] --> B[CapturePayment]
    A --> C[SqlOrderRepository]
    A --> D[HttpPaymentAdapter]
    B --> E[OrderRepository port]
    B --> F[PaymentPort]
    C -. implements .-> E
    D -. implements .-> F
```

Dependencies passed via constructors can be read directly, swapped in tests, and verified at application startup. The composition root should be concentrated in one easy-to-find location; avoid turning it into a service locator accessible to every class.

## 4. Distinguishing Singleton Scope from Global Singletons

| Usage | Evaluation | Rationale |
| --- | --- | --- |
| DI container creates a shared stateless `Clock` or mapper and injects it via constructor | Usually appropriate | Scope is managed in bootstrap; dependency remains explicit |
| `CapturePayment` calls `GlobalServices.paymentPort()` | Boundary violation | Use case looks up global dependencies itself |
| `Database.getInstance()` returns a connection pool managed by bootstrap | Review access mechanism | The pool may be singleton in lifecycle, but the core should not pull it itself |
| A mutable singleton stores current user or request context | High risk | State can leak across requests and cause race conditions |

A stateless service created once by a container is not synonymous with the singleton anti-pattern. Look at who owns the lifecycle and how the dependency is supplied. If a business class must know a registry name or invoke a static method to fetch a service, that is a sign to refactor.

## 5. Testing Use Cases Without a Registry

Constructor injection makes it easy to create simple fakes and test behavior independently:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CapturePaymentTest {
    static class FakeOrders implements OrderRepository {
        final Map<OrderId, Order> data = new HashMap<>();

        public Optional<Order> findById(OrderId id) {
            return Optional.ofNullable(data.get(id));
        }

        public void save(Order order) { data.put(order.id(), order); }
    }

    static class FakePayments implements PaymentPort {
        Money captured;

        public PaymentResult capture(Money amount) {
            captured = amount;
            return new PaymentResult("payment-42");
        }
    }

    @Test
    void captures_payment_and_saves_paid_order() {
        var id = new OrderId("order-1");
        var orders = new FakeOrders();
        orders.data.put(id, new Order(id, new Money(new BigDecimal("125.00")), false));
        var payments = new FakePayments();
        var useCase = new CapturePayment(orders, payments);

        var result = useCase.execute(id);

        assertEquals("payment-42", result.reference());
        assertEquals(new BigDecimal("125.00"), payments.captured.amount());
        assertTrue(orders.findById(id).orElseThrow().paid());
    }

    @Test
    void missing_order_does_not_call_payment_port() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        var useCase = new CapturePayment(orders, payments);

        assertThrows(java.util.NoSuchElementException.class,
            () -> useCase.execute(new OrderId("missing")));

        assertNull(payments.captured);
    }
}
```

Each test creates its own fakes and use case, so there is no need to clean static state or depend on execution order. You can even instantiate two instances of the same use case with two different fakes inside a single test to confirm dependencies are isolated. Real adapters are verified separately via integration tests.

## 6. Detecting Service Locators with Architecture Tests

If package conventions place the composition root in `com.acme.bootstrap`, ArchUnit can prevent `domain` and `application` from depending back on `bootstrap`:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class DependencyDirectionTest {
    @ArchTest
    static final ArchRule core_must_not_depend_on_bootstrap =
        noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.acme.bootstrap..");
}
```

This rule does not replace reviewing every global singleton. If a locator lives in another package, add that package to the rule or write a rule forbidding dependencies on that exact locator class. Keep rule scopes aligned with your project's real structure and run tests across all production bytecode you want to govern.

## 7. Review Checklist

- Use cases declare every required dependency via constructor or method parameters.
- Domain and application never call `ServiceLocator`, `ApplicationContext`, or `getInstance()` to retrieve adapters.
- The composition root is where adapters, use cases, and inbound adapters are constructed.
- Singleton scope is used only for objects with an appropriate lifecycle; avoid mutable state shared across requests.
- Unit tests instantiate use cases with fakes without booting a container.
- Architecture tests prevent dependencies from the core back to bootstrap or registries.

When the composition root retains responsibility for building the object graph and passing dependencies into the core, the application can swap adapters, test use cases independently, and control lifecycles clearly. A service locator or global singleton inside the core hides those relationships and makes change harder to predict.
