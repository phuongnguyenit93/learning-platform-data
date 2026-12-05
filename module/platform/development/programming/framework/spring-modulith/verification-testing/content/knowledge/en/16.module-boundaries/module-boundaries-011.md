# Differences Between Module Dependencies and Bean Dependencies

An important question when verifying Spring Modulith applications is: **"If module `orders` has no dependency on `payments`, why does Spring inject a bean from `payments` into a bean inside `orders`?"**

This can be **completely valid**. There are two distinct graphs:

- **Module dependency graph:** how modules depend on one another through **types/references in compiled source code**, modeled and verified by Spring Modulith.
- **Bean dependency graph:** which beans Spring **actually wires together inside a specific `ApplicationContext`** via constructors, injection points, factory methods, or matching configuration mechanisms.

The two graphs can point in the same direction, opposite directions, appear on only one side, or have a cycle on one side while the other remains acyclic. Therefore **a passing `ApplicationModules.verify()` does not prove context bootstrapping succeeds**, and **a green `@SpringBootTest` does not prove the module graph has no dependency cycles**.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is distinguishing, reasoning about, and accurately verifying both graphs; Java/JUnit examples, `@ApplicationModuleTest`, events, and CI are used solely to solve that problem directly.

## 1. Two Definitions to Remember

### 1.1. Module Dependency: A Static Relationship Between Modules

Let `owner(T)` denote the application module owning type `T` in the Spring Modulith model.

If code in a type belonging to module A **references** a type belonging to module B, the architectural model records the edge:

```text
A --> B
```

Examples of references creating type relationships to check:

- Fields or constructor parameters typed with another module's type.
- Classes implementing an interface exposed by another module.
- Method parameters/return types, supertypes, annotations, or types referenced inside code.
- Listeners consuming an event record owned by another module.
- Classes calling methods/constructors or accessing members of another module's types.

Exact detection depends on the version and configuration of the class analyzer, yet **it does not require referenced types to be Spring beans**.

### 1.2. Bean Dependency: A Relationship When Building and Using a Context

Inside an `ApplicationContext`, bean X may require bean Y:

```text
Bean X --(constructor/injection)--> Bean Y
```

Example:

```java
@Service
class CheckoutService {

    CheckoutService(PaymentGateway paymentGateway) {
        // Spring must locate a bean matching this injection point.
    }
}
```

Which bean gets chosen depends on the **actual beans present** in that context, `@Primary`, `@Qualifier`, profiles, conditional configuration, test overrides, and other autowiring rules.

Importantly: the constructor names only **type `PaymentGateway`**, without prescribing which module Bean Y must live in. Spring finding an implementation in another module is the result of **runtime wiring**.

### 1.3. Distinction Formula

```text
Module graph:
  G_module = (application modules, static inter-module type dependencies)

Bean graph:
  G_bean(context) = (beans present in that context, runtime wiring relations)
```

`G_module` depends primarily on application code/model. `G_bean(context)` depends on whichever context is bootstrapped. Changing profiles or `@ApplicationModuleTest` modes can alter the **bean graph** while the **module graph stays unchanged**.

## 2. Comparison Table by Evidence Type

| Question | Module Dependency | Bean Dependency |
|---|---|---|
| Graph unit | Application module | Spring bean |
| What creates an edge? | Type/reference from source module to module owning target type | Source bean wired to target bean in context |
| Requires `@Component` or `@Bean`? | No | Requires matching bean definitions |
| Needs Spring context bootstrap? | No for standard static architecture analysis | Yes, or configuration/wiring analysis instead |
| Depends on active profiles? | Usually no when code/model is constant | Can vary dramatically |
| Core test | `ApplicationModules.of(...).verify()` | `@ApplicationModuleTest`, `@SpringBootTest`, context assertions |
| Typical errors | Module cycles, using another module's `internal`, violating `allowedDependencies` | Missing bean, multiple candidates, circular constructor injection |
| Proves business correctness? | No | Context bootstrap alone is also insufficient |
| Event relationship | Consumer importing event type creates type dependency | Not necessarily bean injection producer → consumer |

**Warning:** bean dependencies are not limited to direct constructor injection; some are resolved through `@Bean` methods, collection/provider injection, or dynamic configuration. When diagnosing, separate **bean definitions**, **candidate resolution**, and **bean instantiation timing** rather than merely counting constructor parameters.

## 3. Four Scenarios Showing the Two Graphs Differ

| Scenario | Module Graph | Bean Graph | Example |
|---|---|---|---|
| **A. Same direction** | `orders → payments` | `OrderService → PaymentService bean` | Orders injects a public interface owned by payments |
| **B. Module edge without bean edge** | `reporting → orders` | No injection between the two modules | Reporting references record `OrderSubmitted` |
| **C. Runtime direction opposite type direction** | `payments → orders` | `OrderService → PaymentAdapter bean` | Orders owns `PaymentGateway` port; payments implements it |
| **D. Bean edge without inter-module edge** | No edge between two modules | Bean A → Bean B inside same module | Two internal services in orders inject each other |

Another frequent scenario is **a producer emitting an event and a consumer listening**. Runtime events flow from producer to consumer, while type dependencies may go **consumer → module exposing the event**; that is **not constructor injection from producer to consumer**.

Read each graph using **its own edge-creation rules**, rather than guessing from business flow.

## 4. Scenario A: Module and Bean Dependencies in the Same Direction

Suppose the payment interface is **owned by the payments module**:

File `payments/PaymentProcessor.java`:

```java
package com.acme.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;

public interface PaymentProcessor {
    boolean authorize(UUID orderId, BigDecimal amount);
}
```

File `orders/internal/CheckoutService.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.payments.PaymentProcessor;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final PaymentProcessor payments;

    CheckoutService(PaymentProcessor payments) {
        this.payments = payments;
    }

    boolean submit(UUID orderId, BigDecimal amount) {
        return payments.authorize(orderId, amount);
    }
}
```

If payments supplies a bean implementing `PaymentProcessor`, both relationships point the same way:

```mermaid
flowchart LR
    subgraph Modules["Module graph"]
        O["orders"] --> P["payments"]
    end
    subgraph Beans["Bean graph in full context"]
        C["CheckoutService"] --> B["PaymentProcessor implementation"]
    end
```

Why:

- `orders.internal.CheckoutService` holds a type reference to `payments.PaymentProcessor`: **orders → payments**.
- Spring injects the implementing bean into `CheckoutService`: **checkout bean → payment bean**.

`@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` on orders can load payments because **payments is a direct dependency module of orders**. Still, for the test to run, payments's bean must construct cleanly with its own dependencies and configuration.

**Scenarios A and C below are alternative architectural choices**, not layers meant to be mixed into the same sample app.

## 5. Scenario B: Module Dependency Without Bean Injection

Suppose `reporting` uses only an **event DTO** published by `orders`:

```java
package com.acme.shop.reporting;

import com.acme.shop.orders.events.OrderSubmitted;

// Pure Java data model; not a Spring bean.
public record ReportEntry(
    OrderSubmitted sourceEvent,
    String category
) {}
```

`reporting.ReportEntry` references `orders.events.OrderSubmitted`, creating **reporting → orders::events** in the module graph.

Yet the snippet **defines no `@Component` or injection point**. Hence there is no basis to conclude a corresponding bean dependency exists.

Similarly:

- An enum/value object from another module used as a field.
- A static utility type invoked from code.
- A method using another module's DTO in its signature.
- An interface implemented by a non-Spring-bean class.

**Never omit a module edge from your diagram simply because "there is no `@Autowired`."** `ApplicationModules.verify()` tracks type relationships, including those outside Spring DI.

## 6. Scenario C: Dependency Inversion Reverses the Two Graphs

This is the most important case in this lesson.

We choose this model:

- `orders` **owns the `PaymentGateway` port** needed by the ordering use case.
- `payments` **implements** that port with an adapter.
- Spring's full context wires orders's bean to payments's adapter.
- Type dependency is **payments → orders**, not orders → payments.

### 6.1. The Graph Must Be Read by Two Different Rules

```mermaid
flowchart LR
    subgraph Static["Type/module graph"]
        Payments["payments"] -->|"implements orders.PaymentGateway"| Orders["orders"]
    end
    subgraph Runtime["Bean wiring in full application"]
        Handler["orders.DefaultPlaceOrder"] -->|"PaymentGateway injection"| Adapter["payments.DemoPaymentAdapter"]
    end
```

**Why is there no contradiction?** At compile time, `DefaultPlaceOrder` knows only `orders.PaymentGateway` **owned by orders itself**. It is payments's adapter that must import orders's interface to implement it. At runtime, however, Spring selects the adapter bean and injects it into the handler.

### 6.2. Package Layout Under the Port–Adapter Model

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── PlaceOrder.java
│   ├── PaymentGateway.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── DefaultPlaceOrder.java
├── payments
│   ├── package-info.java
│   └── internal
│       └── DemoPaymentAdapter.java
└── audit
    ├── package-info.java
    ├── AuditQueries.java
    └── internal
        ├── AuditProjection.java
        └── OnOrderSubmitted.java
```

This is the sample application used throughout **the sections below**. The in-memory adapter is purely instructional; it is not a production payment integration.

## 7. Complete Code for the Port Owned by orders

File `orders/PaymentGateway.java`:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public interface PaymentGateway {

    boolean authorize(UUID orderId, BigDecimal amount);
}
```

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public interface PlaceOrder {

    UUID submit(BigDecimal amount);
}
```

Event contract at `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    BigDecimal amount
) {}
```

The event interface sits in a subpackage, exposed via `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

### 7.1. Orders Implementation Depends Only on Types Owned by orders

File `orders/internal/DefaultPlaceOrder.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.PaymentGateway;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final PaymentGateway payments;
    private final ApplicationEventPublisher events;

    DefaultPlaceOrder(
            PaymentGateway payments,
            ApplicationEventPublisher events) {
        this.payments = payments;
        this.events = events;
    }

    @Override
    public UUID submit(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }

        UUID orderId = UUID.randomUUID();

        if (!payments.authorize(orderId, amount)) {
            throw new IllegalStateException("Payment rejected");
        }

        events.publishEvent(new OrderSubmitted(orderId, amount));
        return orderId;
    }
}
```

List `DefaultPlaceOrder`'s imports:

- `orders.PaymentGateway`: **within the same application module**.
- `orders.PlaceOrder`: public API of the same module.
- `orders.events.OrderSubmitted`: event contract of the same module.
- JDK and Spring Framework APIs.
- **No** `payments.*`.

Thus **no static type dependency orders → payments** is created by this class.

### 7.2. Payments Adapter Implements orders's Interface

File `payments/internal/DemoPaymentAdapter.java`:

```java
package com.acme.shop.payments.internal;

import com.acme.shop.orders.PaymentGateway;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoPaymentAdapter implements PaymentGateway {

    @Override
    public boolean authorize(UUID orderId, BigDecimal amount) {
        // Demo: always approves transactions with a valid amount.
        return orderId != null
            && amount != null
            && amount.signum() > 0;
    }
}
```

File `payments/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.payments;
```

`payments` imports `orders.PaymentGateway` and implements it, creating type dependency **payments → orders**. This direction is allowed because `PaymentGateway` sits in orders's root public API.

This adapter **runs in the Spring context** when the full app scans packages. It calls no payment provider, writes no database, and proves no real transaction authorization.

### 7.3. Spring Boot Application Root

```java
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

With standard component scanning, Spring discovers `DefaultPlaceOrder` and `DemoPaymentAdapter`, creates a bean matching `PaymentGateway`, and injects it into the handler.

**Wiring outcome** is a bean-graph relationship. It **does not change** the type dependency direction already present in Java code.

## 8. Reasoning Precisely Line by Line

Consider two statements:

```java
// orders/internal/DefaultPlaceOrder.java
private final PaymentGateway payments;
```

```java
// payments/internal/DemoPaymentAdapter.java
class DemoPaymentAdapter implements PaymentGateway { /* ... */ }
```

Accurate interpretation:

| Observation | Conclusion |
|---|---|
| `PaymentGateway` belongs to `orders` | Orders's handler uses only a type in its own module |
| `DemoPaymentAdapter implements PaymentGateway` | Payments has a type dependency on orders |
| Spring picks `DemoPaymentAdapter` for the injection point | Orders's bean needs payments's bean in the full context |
| Swapping the adapter to another provider keeping the port | Module graph stays unchanged |
| Switching active profiles so no adapter remains | Bean graph/context fails while `verify()` still passes |

### 8.1. Dependency Inversion Does Not Make Modules Totally Independent

The payments module still knows and obeys orders's **port contract**. Changing `PaymentGateway.authorize(...)`'s signature can force adapters to change.

What improves is that **the use-case module references no adapter implementation**, so payment technology can change without touching `DefaultPlaceOrder` as long as the contract holds.

### 8.2. Decoupled Static Wiring Does Not Remove Runtime Business Coupling

Even though no `orders → payments` type dependency exists, `submit(...)` still **waits** for `payments.authorize(...)` to return through the port, because it is a synchronous call.

If the payment provider is slow or fails, ordering requests are still affected. **Dependency Inversion changes source-code dependency direction; it does not turn synchronous calls into asynchronous ones.**

## 9. Architecture Test: Verifying the Static Graph Without Booting Spring Context

In `src/test/java/com/acme/shop/ModuleArchitectureTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesTypeDependenciesBetweenModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With the structure in Sections 6–7, expectations are:

- `payments → orders` is allowed because payments implements orders's public port.
- No `orders → payments` edge comes from the example handler.
- No dependency cycle exists between orders and payments.
- No imports reach into another module's implementation package.
- If audit consumes `orders::events`, audit's dependencies also obey metadata.

`ApplicationModules.verify()` normally checks **no cycles**, **encapsulation/internal API**, and **`allowedDependencies`** under the Spring Modulith model. It **never** runs `PaymentGateway.authorize(...)` or performs constructor injection in a Spring context.

### 9.1. Confirm the Model Contains All Expected Modules

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversTheExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("payments")).isPresent();
        assertThat(modules.getModuleByName("audit")).isPresent();
    }
}
```

If you only implemented orders/payments without creating audit yet, omit the audit assertion. With custom module detection/naming, align the test with your actual model.

**A green `verify()` on a model missing modules meant to be checked is incomplete boundary evidence.**

## 10. @ApplicationModuleTest STANDALONE: Valid Module, Missing Bean Possible

Place the test in `com.acme.shop.orders`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.acme.shop.orders.events.OrderSubmitted;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired PlaceOrder orders;

    @MockitoBean PaymentGateway paymentGateway;

    @Test
    void publishesEventAfterAuthorization(
            PublishedEvents events) {

        BigDecimal amount = new BigDecimal("20.00");

        when(paymentGateway.authorize(
            any(UUID.class), eq(amount)
        )).thenReturn(true);

        UUID orderId = orders.submit(amount);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.amount())
                    .isEqualByComparingTo(amount);
            });

        verify(paymentGateway).authorize(
            eq(orderId), eq(amount)
        );
    }

    @Test
    void rejectedPaymentDoesNotPublish(
            PublishedEvents events) {

        BigDecimal amount = new BigDecimal("5.00");

        when(paymentGateway.authorize(
            any(UUID.class), eq(amount)
        )).thenReturn(false);

        assertThatThrownBy(() -> orders.submit(amount))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Payment rejected");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }

    @Test
    void invalidAmountDoesNotCallPayment(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.submit(BigDecimal.ZERO)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid amount");

        org.mockito.Mockito.verifyNoInteractions(paymentGateway);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

### 10.1. Why Is @MockitoBean Needed Despite Having No orders → payments Module Edge?

`@ApplicationModuleTest` in `STANDALONE` includes only **the orders module** in test scope per Spring Modulith Test. `DemoPaymentAdapter` belongs to **payments**, so it is not loaded merely because it implements orders's `PaymentGateway` interface.

Inside orders there is a `PaymentGateway` injection point, yet **no implementation bean** exists within that scope. `@MockitoBean` supplies a mock Spring bean for the port:

- Satisfies `DefaultPlaceOrder`'s bean requirement.
- Keeps the test focused on orders's behavior.
- Avoids importing `payments.internal.DemoPaymentAdapter`.
- Introduces no static `orders → payments` dependency.
- Makes no claim that the real production adapter works.

If you omit the mock without a replacement bean or test config, **the module test fails at context creation** even though `ApplicationModules.verify()` passed. There is no contradiction here.

### 10.2. Mock Annotation Version Note

`@MockitoBean` from `org.springframework.test.context.bean.override.mockito` is supported from Spring Framework 6.2. Older Spring Boot versions may use `@MockBean`. Pick based on your project's dependency version and **never** register both on one bean just to fix import errors.

Plain Mockito `@Mock` does not auto-register a Spring bean in `@ApplicationModuleTest`.

### 10.3. Right Conclusion from This Test

The test proves: given simulated port responses, orders's use case validates inputs, calls the port, and emits or suppresses events per assertions.

It **does not** prove:

- `payments.DemoPaymentAdapter` is wired by Spring in the full app.
- Real payments happen.
- Databases committed.
- Downstream consumers processed `OrderSubmitted`.
- The module graph is valid unless architecture tests ran independently.

## 11. DIRECT_DEPENDENCIES Does Not Mean "Load Every Injected Implementation"

This misconception is especially critical under Dependency Inversion.

`@ApplicationModuleTest` has three main bootstrap modes:

| Mode | Modules in Context | Key Watchpoint |
|---|---|---|
| `STANDALONE` | Module under test | Often needs mocks/fakes for ports implemented outside the module |
| `DIRECT_DEPENDENCIES` | Module under test and modules it **directly depends on** | Does not automatically include modules that only have edges pointing *into* the tested module |
| `ALL_DEPENDENCIES` | Module under test and transitive dependencies | Does not automatically load every module consuming the tested module's API |

In our port–adapter example:

```text
Static module graph:
  payments -> orders

Runtime bean wiring in full application:
  DefaultPlaceOrder -> DemoPaymentAdapter
```

Because `orders` **has no outgoing module dependency to payments**, widening `OrdersModuleTests` to `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` **does not turn payments into a dependency of orders**.

### 11.1. Example of Picking the Wrong Mode to Fix Missing Beans

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

// No @MockitoBean or fake PaymentGateway.
// Under this port-adapter structure, the test may fail with a missing bean.
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersDependencyModeDemoTests {
    // ...
}
```

Selecting this mode does not turn an **incoming dependency `payments → orders`** into an **outgoing dependency `orders → payments`**.

How to handle it:

1. For isolated behavioral tests, use `@MockitoBean PaymentGateway` or a test-only fake.
2. For real adapter integration tests, use a **full application context** or an intentional test configuration/import aligned with access rights and scope.
3. Never add a static import of `payments.internal.DemoPaymentAdapter` in production orders just so `DIRECT_DEPENDENCIES` loads the adapter.
4. Choosing `orders → payments` instead of Dependency Inversion is a **different architectural decision**, not a quick fix for a test.

### 11.2. When Does DIRECT_DEPENDENCIES Help?

In Scenario A, orders injects `payments.PaymentProcessor` owned by payments. There a real static edge `orders → payments` exists, giving `DIRECT_DEPENDENCIES` on orders a reason to load payments.

**Rule:** Bootstrap modes follow the module dependency model, not **"which module might supply a bean at runtime."**

## 12. Full-Context Test: Proving Spring Wires Ports to Real Adapters

Once the architecture test passes, add a runtime check if the contract requires the adapter to exist in the live application.

File `src/test/java/com/acme/shop/RealWiringTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.PaymentGateway;
import com.acme.shop.orders.PlaceOrder;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class RealWiringTests {

    @Autowired ApplicationContext context;
    @Autowired PlaceOrder orders;

    @Test
    void resolvesOnePaymentGatewayAndCallsIt() {
        assertThat(context.getBeansOfType(PaymentGateway.class))
            .hasSize(1);

        var orderId = orders.submit(new BigDecimal("9.99"));

        assertThat(orderId).isNotNull();
    }
}
```

With Section 7's demo adapter:

- Full context instantiates `DemoPaymentAdapter`.
- Spring finds one `PaymentGateway` candidate and injects it into `DefaultPlaceOrder`.
- `submit(...)` runs against the demo adapter.
- Module dependency **payments → orders** stays intact.

### 12.1. Limits of the Wiring Test

This test performs no real payment transaction. It does not prove behavior under other profiles, credentials, network failures, databases, or timeouts. To verify a real provider, replace the demo adapter with integration tests fitting production ports and dependencies.

### 12.2. When Multiple PaymentGateway Adapters Exist

If a project registers `StripePaymentAdapter` and `MockPaymentAdapter` simultaneously, Spring may find multiple candidates for one injection point.

Runtime resolutions include `@Primary`, `@Qualifier`, profiles, or conditional bean registration—yet **none of those alters module type dependency direction**.

Every adapter must still obey Spring Modulith public APIs and dependency policies.

## 13. Events: Runtime Communication Is Not Bean Injection from Producer to Consumer

Add an `audit` module recording `OrderSubmitted` events.

File `audit/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.audit;
```

File `audit/AuditQueries.java`:

```java
package com.acme.shop.audit;

import java.util.UUID;

public interface AuditQueries {
    boolean hasSeen(UUID orderId);
}
```

In-memory implementation at `audit/internal/AuditProjection.java`:

```java
package com.acme.shop.audit.internal;

import com.acme.shop.audit.AuditQueries;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class AuditProjection implements AuditQueries {

    private final Set<UUID> seenIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        seenIds.add(orderId);
    }

    @Override
    public boolean hasSeen(UUID orderId) {
        return seenIds.contains(orderId);
    }
}
```

Listener at `audit/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.audit.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final AuditProjection projection;

    OnOrderSubmitted(AuditProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

### 13.1. Classifying Both Edges in the audit Example

1. `audit.internal.OnOrderSubmitted` takes `orders.events.OrderSubmitted` in its signature, so the type graph has edge **audit → orders::events**.
2. `OnOrderSubmitted` injects `AuditProjection`, creating an **internal bean dependency inside audit**.
3. Orders's `DefaultPlaceOrder` emits `OrderSubmitted` via `ApplicationEventPublisher`, yet **injects no audit listener bean**.
4. In the full Spring context, events dispatch from orders to audit's listener per Spring Events configuration. That is **runtime event delivery**, not an `orders → audit` constructor injection edge.

```mermaid
flowchart LR
    subgraph Type["Module/type dependency"]
        Audit["audit"] --> EventAPI["orders::events"]
    end
    subgraph Spring["Runtime Spring event flow"]
        Producer["orders.DefaultPlaceOrder"] -.->|"publish OrderSubmitted"| Listener["audit.OnOrderSubmitted"]
        Listener --> Projection["audit.AuditProjection"]
    end
```

Never equate runtime event arrows with module dependency arrows.

### 13.2. Consumer Module Tests Need No Producer Bean

```java
package com.acme.shop.audit;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class AuditModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired AuditQueries audit;

    @Test
    void handlesPublishedContract() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            orderId, new BigDecimal("9.99")
        ));

        assertThat(audit.hasSeen(orderId)).isTrue();
    }
}
```

In this example using `@EventListener` and Spring's default synchronous multicaster, tests can inspect the projection immediately after `publishEvent`.

This test proves **consumer behavior** for incoming events, not that real payments executed, orders committed, or an audit database persisted durably.

## 14. A Module Cycle Can Exist Without a Bean Cycle

Take an example **independent** of the port–adapter app above. Two modules hold plain Java records.

```java
// orders/OrderKey.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderKey(UUID id) {}
```

```java
// billing/PaymentReceipt.java
package com.acme.shop.billing;

import com.acme.shop.orders.OrderKey;

public record PaymentReceipt(OrderKey orderKey, boolean paid) {}
```

```java
// orders/internal/ReceiptView.java
package com.acme.shop.orders.internal;

import com.acme.shop.billing.PaymentReceipt;

record ReceiptView(PaymentReceipt receipt) {}
```

Relationships:

- `billing.PaymentReceipt` uses `orders.OrderKey`: **billing → orders**.
- `orders.internal.ReceiptView` uses `billing.PaymentReceipt`: **orders → billing**.

```mermaid
flowchart LR
    Orders["orders"] --> Billing["billing"]
    Billing --> Orders
```

**None of these three classes need be Spring beans.** Yet `ApplicationModules.verify()` must catch a module dependency cycle if default detection recognizes both modules and analyzes references.

An `@SpringBootTest` can boot cleanly because these three records create zero circular constructor injection.

**Lesson:** Never conclude "there are no module cycles" just because context loading is green. And making all referenced types `public` does not legalize a module cycle.

## 15. A Bean Cycle Can Exist While the Module Graph Is Acyclic

Returning to orders's `PaymentGateway` port model, suppose we add a **public query port** owned by orders:

```java
package com.acme.shop.orders;

public interface OrderStatus {
    boolean ready();
}
```

A new bean in orders needs `PaymentGateway`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderStatus;
import com.acme.shop.orders.PaymentGateway;
import org.springframework.stereotype.Service;

@Service
class StatusService implements OrderStatus {

    private final PaymentGateway gateway;

    StatusService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    public boolean ready() {
        return gateway != null;
    }
}
```

Suppose we **replace** `DemoPaymentAdapter` with a new payments adapter:

```java
package com.acme.shop.payments.internal;

import com.acme.shop.orders.OrderStatus;
import com.acme.shop.orders.PaymentGateway;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class CircularPaymentAdapter implements PaymentGateway {

    private final OrderStatus orderStatus;

    CircularPaymentAdapter(OrderStatus orderStatus) {
        this.orderStatus = orderStatus;
    }

    @Override
    public boolean authorize(UUID orderId, BigDecimal amount) {
        return orderStatus.ready();
    }
}
```

**This is a fault-injection experiment; do not keep both adapters active together.** With `CircularPaymentAdapter` as the sole `PaymentGateway` candidate, a constructor injection cycle arises:

```text
StatusService bean
    -> PaymentGateway bean (CircularPaymentAdapter)
        -> OrderStatus bean (StatusService)
```

Spring Boot may fail to create the context due to a circular bean reference in the constructor chain. Yet the static type graph has only:

```text
payments -> orders

# StatusService uses PaymentGateway and OrderStatus,
# both interfaces belong to orders.
# No static type reference orders -> payments exists.
```

Thus **the module graph has no `orders ↔ payments` cycle**, and `ApplicationModules.verify()` can pass while `@SpringBootTest` fails from the bean cycle.

### 15.1. Why Not Use @Lazy and Pretend Architecture Is Fixed?

`@Lazy` or provider injection can defer bean instantiation in some cases, yet neither eliminates runtime call loops nor produces a clean design. If `authorize(...)` calls `ready()` and `ready()` calls `authorize(...)`, the app still risks infinite runtime recursion.

Revisit port/provider responsibilities, eliminate genuine cyclic dependencies, and test the execution flow.

### 15.2. Never Add a Module Edge to Solve a Bean Cycle

Adding `orders → payments` by making orders import an adapter implementation is the wrong fix: it raises type coupling and risks creating a new **module cycle**, while leaving constructor-injection cycles unresolved.

**Fix the bean graph at its own layer** rather than breaking the module graph to mask context errors.

## 16. The Two Graphs Change for Different Reasons

| Change | Can Module Graph Change? | Can Bean Graph Change? |
|---|---|---|
| Import/type reference to a new module in production | Yes | Not necessarily |
| Switching `implements` from port A to port B in another module | Yes | Potentially |
| Toggling `@Profile` on an existing adapter | Usually no | Yes |
| Adding `@Primary` to a bean | Usually no | Yes, changes selected candidate |
| Adding `@Qualifier` at injection point | May add type/annotation reference, does not alter module ownership | Yes, changes resolution |
| Swapping `@MockitoBean` in a test | Leaves production graph unchanged | Yes, inside test context |
| Switching test from STANDALONE to DIRECT_DEPENDENCIES | No | Yes, changes loaded bean set |
| Replacing synchronous method call with another module's event type | Can flip type dependency direction | Changes runtime interaction without necessarily adding injection |
| Swapping adapter implementation while keeping port | Stays unchanged if ownership/type references stay fixed | Changes wired bean/provider |
| Adding a Spring `@Bean` in auto-configuration | Depends on code type references added | Usually yes if conditions match |

**Conclusion:** a change strictly in bean configuration can break runtime while architecture tests pass. A new DTO reference can introduce a module edge/cycle while Spring wiring stays green.

## 17. Bean Wiring Cases: Missing Candidates or Too Many Candidates

When a test fails, classify the error before editing code.

### 17.1. Missing PaymentGateway Bean

In `STANDALONE` `OrdersModuleTests`:

```text
DefaultPlaceOrder needs PaymentGateway
PaymentGateway is an interface in orders
Real implementation lives in payments, which is not loaded
=> Spring lacks a candidate bean
```

**Right fix:** `@MockitoBean PaymentGateway` or `@TestConfiguration` supplying a fake matching the test goal. Never add `payments.internal` imports to production orders.

### 17.2. Multiple PaymentGateway Beans

In a full context:

```text
StripeAdapter implements PaymentGateway
SandboxAdapter implements PaymentGateway
=> Multiple candidates for one injection point
```

**Fix:** disambiguate beans explicitly via profiles, conditions, qualifiers, or intentional `@Primary`, and test under real profiles. Never widen `allowedDependencies` since this is not a module policy error.

### 17.3. Constructor Dependency Cycle

Spring typically names the beans in the constructor injection cycle. Draw **bean X → bean Y** edges from each constructor and check whether splitting responsibilities eliminates the loop.

Do not assume **the module graph** also has a cycle. Run architecture tests independently and analyze both.

### 17.4. Module API Violation

If `ApplicationModules.verify()` reports `orders` references `payments.internal.*`, that is an **architectural error**, even when `@SpringBootTest` boots and injects cleanly.

Fix: use public APIs, invert dependencies with ports, or redesign ownership; never add mocks to cover static dependencies.

## 18. ObjectProvider, @Lazy, and Events Do Not Erase Dependencies

These three techniques easily invite overbroad conclusions.

### 18.1. ObjectProvider<T>

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.PaymentGateway;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;

@Service
class DeferredPaymentLookup {

    private final ObjectProvider<PaymentGateway> gateways;

    DeferredPaymentLookup(
            ObjectProvider<PaymentGateway> gateways) {
        this.gateways = gateways;
    }

    boolean hasGateway() {
        return gateways.getIfAvailable() != null;
    }
}
```

This code still holds a **type dependency on `PaymentGateway`**, yet that type belongs to orders, so no `orders → payments` edge forms. At runtime, the provider defers bean lookup until `getIfAvailable()`. Thus never treat "constructor takes `ObjectProvider`" as proof that a target bean exists at bootstrap.

If `PaymentGateway` belonged to payments in another design, `ObjectProvider<PaymentGateway>` **would still create a static type reference** `orders → payments`. It does not erase module dependencies.

### 18.2. @Lazy

`@Lazy` affects when beans/proxies instantiate, not whether the compiler sees the type at the injection point. It is not a way to bypass dependency policies.

### 18.3. ApplicationEventPublisher

`ApplicationEventPublisher` lets producers publish events without injecting consumer beans directly. Yet listeners in other modules typically **reference the producer's event type**, so a module dependency still exists in the direction **consumer → event owner**.

Separate **static dependencies**, **wiring**, and **event dispatch** before labeling a relationship "loose coupling."

## 19. Testing Both Graphs with Distinct Negative Tests

A trustworthy test suite proves each check catches **the right class of bug**.

### 19.1. Architecture Negative Test

On a test branch, add a production field to orders:

```java
// INTENTIONAL VIOLATION — test branch only.
private com.acme.shop.payments.internal.SomePaymentRepository repo;
```

Assume `SomePaymentRepository` is a Java `public` interface in payments internal so it compiles. This is a genuine type reference to another module's implementation.

Expectations:

1. Java compiles.
2. `ApplicationModules.verify()` reports a public/internal boundary violation.
3. `@SpringBootTest` may still succeed if the field isn't injected or causes no bean failure.
4. Remove the field, use `orders.PaymentGateway`, and verify the architecture test passes.

**Do not add only an unused import**, as it may leave no bytecode dependency for the analyzer. Keep intentional violations off the main branch.

### 19.2. Runtime Wiring Negative Test

On a test branch:

1. Exclude `DemoPaymentAdapter` from Spring component scanning or restrict it to a profile inactive in tests.
2. Leave port–adapter sources and module metadata unchanged.
3. Run `ModuleArchitectureTests`: still passes.
4. Run `RealWiringTests`: context fails without a `PaymentGateway` candidate.
5. Restore valid provider config and re-run.

This proves **architecture verification does not replace Spring bean wiring verification**.

### 19.3. Bean Cycle Negative Test

Swap the demo adapter for `CircularPaymentAdapter` and add `StatusService` from Section 15:

- `verify()` passes because only module edge `payments → orders` exists.
- Full-context bootstrap fails due to circular constructor injection.
- Remove the bean DI cycle without widening module dependencies.

### 19.4. Module Cycle Without Bean Cycle Negative Test

Use the records from Section 14 to create `orders ↔ billing`:

- Architecture test must fail.
- Context test does not necessarily fail, since there is no bean cycle.
- Fix type ownership/dependencies rather than tweaking Spring `@Lazy` or `@Primary`.

## 20. Minimal Verification Matrix

| Verification | Test / Tool | Catches | Does Not Prove |
|---|---|---|---|
| Module discovery | `ApplicationModules.getModuleByName(...)` | Expected modules detected | Right bean wiring |
| Module graph | `ApplicationModules.verify()` | Cycles/type deps/internal APIs/`allowedDependencies` per model | Active-profile bean creation |
| Orders isolated behavior | `@ApplicationModuleTest` + `@MockitoBean PaymentGateway` | Orders logic with mocked port | Real payments adapter instantiated |
| Full app wiring | `@SpringBootTest` | Port bean resolves in checked context | All profiles or external payments work |
| Bean constructor cycle | Context bootstrap test | Context fails on circular references | Module graph necessarily has a cycle |
| Event producer | `PublishedEvents` | Type/count/payload of orders events | Audit handled it |
| Event consumer | `AuditModuleTests` | Audit listener handles input event in test context | Database committed |
| Database/transaction | Integration test with real DB/Testcontainers | Post-commit reads/writes, constraints, idempotency | Untested execution paths |
| End-to-end | System/API tests | App flow in test environment | Dependency rules if verify didn't run |

**No single row** represents "the module is completely verified." Each check answers a separate structural, wiring, or behavioral question.

## 21. Databases and Transactions Do Not Change the Definitions of the Two Graphs

A module can hold JPA repository beans and a `DataSource` in the Spring context. Those create runtime/infrastructure dependencies without automatically creating static dependencies on application modules owning other tables.

Examples:

- `orders` injects `OrderRepository` within orders itself: internal bean dependency.
- `payments` runs raw SQL against a table owned by orders: **data coupling**, even without a Java type reference to orders.
- `audit` receives `OrderSubmitted` via `@EventListener`: module type dependency `audit → orders::events`, without orders injecting an audit bean.

### 21.1. When Using After-Commit Listeners

Default synchronous `@EventListener` normally runs immediately on publish; `@TransactionalEventListener(AFTER_COMMIT)` and `@ApplicationModuleListener` follow after-commit/async semantics per configuration.

Therefore:

- Producer `PublishedEvents` tests prove only **published**.
- Consumer tests prove **input handled** under the tested listener mode.
- Database integration tests prove **post-commit state**.

Changing a listener annotation can alter the **runtime behavior/transaction graph** without adding any new module type dependency. That reinforces why `verify()` must never stand in for full runtime verification.

### 21.2. Risks Visible Only at Runtime

- Producer rolls back after publishing.
- Async listener hasn't finished when test assertions execute.
- Consumer fails and retries/replays the event.
- Duplicate events cause double side effects.
- DataSource lacks migrations, unique constraints, or transaction isolation.
- HTTP/payment providers time out, reject, or return malformed data.

Use database integration tests such as Testcontainers when warranted. **A clean container startup does not automatically prove commits and idempotency.**

## 22. Ordered Diagnostic Workflow When Tests Turn Red

```mermaid
flowchart TD
    F["Error or test failure"] --> Q{"Failure from verify()?"}
    Q -->|Yes| M["Draw module type graph; check API/allowedDependencies/cycles"]
    Q -->|No| S{"Context bootstrap failed?"}
    S -->|Yes| B["Check injection points, beans, profiles, qualifiers, constructor cycles"]
    S -->|No| H["Check behavior/event/data assertions"]
    M --> FIXM["Fix dependencies and public contract ownership"]
    B --> FIXB["Fix config/port adapter or bean graph"]
    H --> FIXH["Fix use case, listener, transaction, or test fixture"]
    FIXM --> RETEST["Re-run architecture + wiring + behavior"]
    FIXB --> RETEST
    FIXH --> RETEST
```

### 22.1. Practical Checklist

1. **Record the first real error**: architecture violation, NoSuchBeanDefinition/NoUniqueBeanDefinition, circular dependency, or assertion failure?
2. **Identify type owner** in the module graph: which module holds the interface/record/implementation?
3. **Draw module edges** from production references, not merely active beans.
4. **Draw injection points** in the test's bean context: whose constructor requires which type?
5. **Identify candidates** by `@Component`/`@Bean`, profiles, conditions, qualifiers, and test overrides.
6. **Check bootstrap mode**: `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`?
7. **Check direction**: port in A implemented in B normally yields type edge B → A.
8. **Run the right test**: verify for structure; module tests for isolated behavior; full-context tests for real wiring.
9. **For events**: separate producer published, consumer handled, and database committed.
10. **Check CI**: did mandatory tests run, or were any skipped or mocked past their purpose?

### 22.2. Two Questions Preventing Fixes at the Wrong Layer

When hitting Missing Bean, ask: **"Is this a bean needed in the current context, or a module dependency that belongs in code?"** Missing beans rarely justify adding a static type dependency.

When hitting a `verify()` violation, ask: **"Which Java reference crosses a boundary?"** Adding mock beans never removes static references.

## 23. CI Quality Gate: Keeping Both Verifications Independent

CI organization should reflect the difference between the two graphs.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Architecture JUnit: ApplicationModules.verify()"]
    PR --> UNIT["Orders @ApplicationModuleTest (mocked port)"]
    ARCH --> CHECK{"Architecture PASS?"}
    CHECK -->|No| FIX["Block merge: fix type/module graph"]
    CHECK -->|Yes| WIRING["Full-context wiring tests"]
    UNIT --> GATE{"All required checks pass?"}
    WIRING --> GATE
    GATE -->|Yes| INT["Event/DB integration for related changes"]
    GATE -->|No| FIX
    INT --> FINAL{"Required checks pass?"}
    FINAL -->|Yes| REVIEW["Eligible for review/merge"]
    FINAL -->|No| FIX
```

Jobs can run in parallel when appropriate. What matters is not JUnit method order, but that **all required checks run and pass on the merge-candidate commit**.

### 23.1. Maven or Gradle Example Check Steps

```bash
# Maven: dedicated architecture test (when Surefire/JUnit configured accordingly)
./mvnw -Dtest=ModuleArchitectureTests test

# Maven: lifecycle through verify per configured plugins/profiles
./mvnw verify

# Gradle: dedicated architecture test
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Gradle: tests belonging to the test task
./gradlew test
```

Never conclude these commands ran the full integration suite; projects may split Maven Failsafe, profiles, or a Gradle `integrationTest` task.

### 23.2. A Common CI Pitfall

If CI runs only `OrdersModuleTests` with `@MockitoBean PaymentGateway`:

- Tests stay green **even when** payments's real implementation is not scanned by Spring.
- Tests also stay green **even when** another production file adds an illegal boundary dependency.
- You cannot substitute those results for both `ModuleArchitectureTests` and `RealWiringTests`.

Conversely, running only full-context tests:

- Can construct every bean while the module graph already contains a cycle through DTO/value references.
- Cannot treat clean Spring context startup as proof that `allowedDependencies` held.

### 23.3. Evidence to Archive

- Commit/revision tested.
- List of modules detected by `ApplicationModules`.
- Architecture violations or PASS confirmation.
- Names and counts of actually executed module tests/full-context tests.
- Active profiles, mock/fake overrides, and key bean candidates.
- Skipped tests, database infrastructure, and event listener conditions.
- Unproven limits: e.g., real payment provider not called or rollback not exercised.

## 24. Red–Green Exercise: Proving the Two Graphs Differ

**Goal:** on the same demo app, introduce controlled changes showing architecture tests and bean tests can diverge.

### Part A — Port Owned by orders

1. Create `PaymentGateway` and `PlaceOrder` in `orders`'s root package.
2. Create `DefaultPlaceOrder` in `orders.internal` injecting `PaymentGateway`.
3. Create `DemoPaymentAdapter` in `payments.internal` implementing the port.
4. Set `allowedDependencies = "orders"` on `payments`.
5. Draw the module edge: **payments → orders**.
6. Draw the full-context bean edge: **DefaultPlaceOrder → DemoPaymentAdapter**.
7. Explain why the two arrows point in opposite directions.

### Part B — Architecture Verification

1. Write `ApplicationModules.of(ShopApplication.class).verify()`.
2. Confirm `orders` and `payments` are detected.
3. Run verify on the valid port–adapter layout.
4. Add a production reference from orders to `payments.internal.*` and observe architecture failure.
5. Remove the reference; do not add a mock to "fix" this error.

### Part C — Spring Wiring Verification

1. Write a `STANDALONE` `@ApplicationModuleTest` for orders.
2. Remove `@MockitoBean PaymentGateway` and observe the Missing Bean failure.
3. Restore `@MockitoBean` and assert business behavior with `PublishedEvents`.
4. Try `DIRECT_DEPENDENCIES` and explain why it does not automatically load payments when the graph has only **payments → orders**.
5. Write `@SpringBootTest` asserting one `PaymentGateway` provider exists in the full context.
6. Restrict bean registration to an inactive profile and confirm the full-context test fails while `verify()` still passes.

### Part D — Two Kinds of Cycles

1. Create a cyclic module graph with pure Java records like `orders.OrderKey` and `billing.PaymentReceipt`.
2. Confirm the architecture test fails even though Spring can boot.
3. Remove the experimental cyclic records/edges.
4. Replace the adapter with `CircularPaymentAdapter` and add `StatusService` as in Section 15.
5. Confirm Spring bootstrap fails due to the bean cycle even though the module graph is acyclic.
6. Restore the valid adapter.

### Part E — Events and CI

1. Create `orders::events` with `OrderSubmitted` and `@NamedInterface`.
2. Create an `audit` consumer with `allowedDependencies = "orders::events"`.
3. Write separate producer tests with `PublishedEvents` and consumer `@ApplicationModuleTest` cases.
4. Document that this is **event delivery**, not constructor injection `orders → audit`.
5. Make architecture tests, isolated module tests, and full-context wiring tests required checks.
6. Inject an architecture fault and a bean fault on separate test branches and verify the matching gates fail.
7. If adding DB/after-commit listeners, add integration tests covering commits, rollbacks, and idempotency.

**Completion criteria:** learners can label each edge with **type owner**, **bean owner**, and **context**; know which test detects which failure class; and never fix missing beans with illegal static dependencies or mask module violations with mocks.

## 25. Review Questions with Short Explanations

**1. `orders` injects `orders.PaymentGateway`, and payments implements that interface. Which way does the module dependency point?**

In this port–adapter model, `payments → orders`, because payments imports and implements orders's interface. Orders references only types inside itself.

**2. Which way does the bean dependency point in the full context?**

Bean `DefaultPlaceOrder` uses bean `DemoPaymentAdapter` selected by Spring for the `PaymentGateway` injection point—i.e., orders bean → payments bean.

**3. Does `ApplicationModules.verify()` know which beans are active per profile?**

That is not the purpose of standard static verification. Bean resolution requires a matching test context or configuration check.

**4. Can using an event DTO from module B create a module dependency without injecting any bean?**

Yes. Static type references across modules do not depend on whether the type is a Spring bean.

**5. Does a green `@SpringBootTest` rule out module cycles?**

No. A module cycle can arise purely from DTO/interface references without causing constructor bean cycles.

**6. Does a green `verify()` rule out constructor bean cycles?**

No. The bean dependency graph can be cyclic while the module type graph is a DAG.

**7. Why does STANDALONE orders lack a `PaymentGateway` implementation?**

Because the port lives in orders while the implementation bean lives in payments. Module tests load only orders; they do not automatically pull in every inbound implementor.

**8. Why doesn't DIRECT_DEPENDENCIES load payments automatically in the port–adapter example?**

Because the module graph has edge `payments → orders`, not `orders → payments`. Modes follow outgoing dependencies from the module under test.

**9. When should you use `@MockitoBean PaymentGateway`?**

When testing orders in isolation against simulated port responses, without verifying the real payments adapter.

**10. When should you use `@SpringBootTest`?**

When verifying the full application context resolves ports to the right provider beans under active configuration and profiles.

**11. Does `@Primary` fix a module-level dependency cycle?**

No. It affects Spring candidate selection, without removing compiled type references causing the module cycle.

**12. Does `@Lazy` eliminate a module dependency?**

No. It alters bean/proxy creation timing in certain cases without removing compiled type references.

**13. Do events emitted by orders for audit create an `orders → audit` bean injection edge?**

Not necessarily. Orders publishes via Spring's publisher; audit's listener references `orders::events`, yet orders injects no listener bean.

**14. Does testing a producer with `PublishedEvents` prove audit committed to the database?**

No. Published, handled, and committed are three distinct pieces of evidence requiring dedicated consumer and integration tests.

**15. Why can a module dependency and a bean dependency point in opposite directions?**

Because adapter code implements **a port owned by the consumer**, creating a static dependency adapter module → port owner; at runtime, Spring injects the adapter bean back into the consumer bean.

## Conclusion

**Module dependencies are architectural type relationships between application modules; bean dependencies are runtime wiring relationships between beans in a specific Spring context.** They can point the same way, opposite ways, or exist independently. When `orders.PaymentGateway` is implemented by `payments.DemoPaymentAdapter`, this contrast is clear: **type graph `payments → orders`**, yet **runtime bean graph orders service → payments adapter**.

To verify accurately, use **`ApplicationModules.verify()`** and module discovery for structure, **`@ApplicationModuleTest`** with mocked/fake ports for isolated behavior, **`@SpringBootTest`** for real bean wiring, producer/consumer tests for events, and database/transaction integration tests when durable state is involved. CI must keep these checks **independent and mandatory**: one graph passing never guarantees the other is sound, and both graphs passing still do not replace business verification.
