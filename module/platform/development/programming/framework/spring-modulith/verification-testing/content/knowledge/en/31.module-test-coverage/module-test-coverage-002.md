# Measuring Which Public APIs Are Tested

**“The `orders` module has tests” does not answer “which public APIs of `orders` have been tested.”** An `@ApplicationModuleTest` may only call `PlaceOrder.place(...)`, leaving `CancelOrder.cancel(...)`, query APIs, or named event contracts with no test proving their behavior. Therefore, the unit of measurement must change: from **application module** to **public contract operation**, tracing each operation to its test case and execution result.

For **SPRING_MODULITH_VERIFICATION_TESTING**, a useful measurement pipeline is:

```text
ApplicationModules discovery
    -> Public module API / named interfaces
    -> List of contract operations to protect
    -> JUnit test case actually asserting that contract
    -> JUnit execution results from the current CI run
    -> Gap: missing test / not executed / failed / insufficient negative-integration evidence
```

This lesson belongs to the **Module Coverage** chapter. The focus is on methods to accurately answer **“Measuring which public APIs are tested”**, complete with Java/JUnit examples, traceability tables, and quality gates. Coverage must not be inferred solely from file existence, an annotation, or JaCoCo line coverage.

## 1. Define the Right Units of Measurement: API Surface, Operation, and Scenario

A Spring Modulith application module can expose multiple API parts:

- **Default public API** in the module's root package, such as `com.acme.shop.orders.PlaceOrder`.
- **Named interface** deliberately exposed in a subpackage, such as `orders::events` via `@NamedInterface("events")`.
- **Event/value type contracts** used by consumers, not necessarily Spring beans.
- Query APIs, commands, integration ports, or other types exposed by architectural policy.

Conversely, a Java `public` class inside `orders.internal` **does not automatically become a public application-module API** just because the Java compiler allows importing it.

### 1.1. Two Aggregation Levels Must Be Kept Separate

| Level | Unit | Example | Question |
|---|---|---|---|
| **API surface** | Exposed interface/record/named interface | `orders.PlaceOrder`, `orders::events` | Is there verification evidence for this contract? |
| **API operation** | Method or behavior belonging to the contract | `PlaceOrder.place(UUID,int)` | Which specific operation does the test invoke/observe? |
| **Scenario** | Behavioral branch/condition of an operation | Successful place; nonexistent product; invalid quantity | Which risky branches has the test covered? |

One API operation can have **multiple scenarios**. If only a single happy-path test exists, the operation may be marked “has a test,” but it must **not** be declared “sufficiently evidenced.”

### 1.2. Use Stable Operation Identifiers

For methods, an easily traceable identifier is:

```text
<fully-qualified-public-type>#<method>(<parameter-types>)
```

For example:

```text
com.acme.shop.catalog.ProductLookup#exists(UUID)
com.acme.shop.orders.PlaceOrder#place(UUID,int)
com.acme.shop.shipping.ShippingStatus#received(UUID)
```

For event records, add the surface name to avoid confusion with implementations:

```text
surface = orders::events
contract = com.acme.shop.orders.events.OrderSubmitted
observable fields = orderId(), productId(), quantity()
```

Overloaded methods must be distinguished by parameter types; do not lump all `place(...)` overloads into one row when their behaviors differ. For REST endpoints or message consumers, route/method, message type/version, or use-case IDs can be used instead of Java signatures, **as long as the tracking identifier is stable and has an owner**.

### 1.3. Do Not Use Arbitrary Java Methods as the Denominator

Exclude from public API coverage:

- Private/package-private implementations.
- Unexposed `internal` packages.
- Getters/setters of internal persistence entities.
- Methods inherited from `Object` such as `toString()` unless they are an explicit contract requiring dedicated testing.
- Compiler-generated, bridge, and synthetic methods without business contracts.
- Test-only fixtures or fakes.

Conversely, a public contract that is **not a Spring bean** must still be tracked: `OrderSubmitted` may be a record, yet changing an event field breaks consumers.

**Rule:** The denominator is **the operations belonging to public module contracts selected by architecture**, not every method carrying the Java `public` modifier.

## 2. Inventory Public APIs from the Module Model and Contract Ledger

Start with `ApplicationModules` to know exactly which modules exist. Then build a **contract ledger** comprising public root interfaces, named interfaces, and their corresponding operations/scenarios.

### 2.1. Verify the Module List Before Counting APIs

With an application containing `catalog`, `orders`, and `shipping`, place `ShopApplication` in root `com.acme.shop`. An architecture test:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversTheModulesWhoseApisWeMeasure() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

This is a **scope guard**, not an automatic inventory of all public methods. If a `billing` module is added, the coverage process must inspect billing's new surface instead of only measuring the three known names.

### 2.2. Sample Contract Ledger

| Surface | Public Type | Operation/Contract | Owner | Minimum Evidence |
|---|---|---|---|---|
| `catalog` | `ProductLookup` | `exists(UUID)` | catalog | Valid and nonexistent |
| `orders` | `PlaceOrder` | `place(UUID,int)` | orders | Success, invalid input, nonexistent product |
| `orders::events` | `OrderSubmitted` | `orderId()` | orders | Producer asserts ID; consumer uses ID |
| `orders::events` | `OrderSubmitted` | `productId()` | orders | Producer asserts product data |
| `orders::events` | `OrderSubmitted` | `quantity()` | orders | Producer asserts quantity; contract evolution |
| `shipping` | `ShippingStatus` | `received(UUID)` | shipping | Consumer receives matching ID |

This ledger **focuses on public contracts**. If public API `orders.CancelOrder` appears, its **surface/operation and evidence must be added** rather than letting the stale ledger keep reporting 100%.

### 2.3. Named Interfaces Differ from Java Package Visibility

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

`shipping` is allowed to reference the event contract under the illustrated configuration, **not** `orders.internal.DefaultPlaceOrder`. When building the ledger, do not expose every class in `orders` as an API usable by `shipping`.

### 2.4. Avoiding the “Self-Defining Ledger” Trap

A manual manifest is easy to maintain, but **cannot prove on its own that every new public type has been listed**. There should be two layers:

1. **Module discovery + architecture verification** confirming modules and dependency policy.
2. **API inventory review/automation** detecting new public root/named-interface types and comparing exposed operations against the ledger.

The Spring Modulith model and/or ArchUnit can be used to determine the surface depending on version/configuration. If full-surface enumeration is not yet automated, state clearly **“the ledger covers registered public types”**; do not claim completeness just because every ledger row has a test.

## 3. Measure by Contract/Scenario Instead of Just Counting Test Methods

An operation `PlaceOrder.place(UUID,int)` can have distinct requirements:

| Scenario ID | Operation | Preconditions | Required Assertion |
|---|---|---|---|
| ORD-PLACE-01 | `place(...)` | Product exists, positive quantity | Returns order ID and publishes exact `OrderSubmitted` |
| ORD-PLACE-02 | `place(...)` | Product does not exist | Throws business error, **publishes no event** |
| ORD-PLACE-03 | `place(...)` | Quantity equals 0 | Rejects before calling catalog; publishes nothing |
| EVT-001 | `OrderSubmitted` | Producer succeeds | `orderId`, `productId`, `quantity` match |
| EVT-002 | `OrderSubmitted` | Consumer receives event | Shipping processes matching `orderId` |
| SHIP-Q-01 | `received(UUID)` | Event received | Query returns true for corresponding order |

One JUnit method may verify multiple operations/scenarios, but reporting must state **which operation IDs and scenario IDs are asserted**. Ten tests calling the same happy path still do not replace one negative-path test.

### 3.1. Four Evidence States to Display

| State | Question | Source of Evidence |
|---|---|---|
| **Mapped** | Is the contract linked to a designated test case? | Ledger/traceability |
| **Executed** | Did that test case actually run in the current CI run? | JUnit execution report |
| **Passed** | Did the testcase pass without policy-violating failures/errors/skips? | JUnit result |
| **Qualified** | Do the assertions prove the true meaning of the contract and cover risky scenarios? | Test review + integration evidence |

An operation can be **Mapped=yes, Executed=no** if the test is excluded. It can be **Passed=yes, Qualified=no** when the test only calls the method and asserts “not null” while the real contract concerns transaction commit or event handling.

### 3.2. Measuring Public APIs Does Not Equal JaCoCo

JaCoCo line/branch coverage is useful to see which branches ran. However:

- A public method with 100% line coverage may still lack assertions on side effects or the contract itself.
- A method replaced by a mock can make tests green while the real implementation never runs.
- Event record accessors may be invoked repeatedly without proving consumer compatibility.
- Passing `@ApplicationModuleTest` does not guarantee every public operation of the module was invoked.

**Do not combine JaCoCo and public API coverage into a single percentage.** Display them side by side: operation mapping, execution pass, scenario/risk evidence, and line/branch coverage.

## 4. Cohesive Example: Four Public Contracts Across Three Modules

To have verifiable code, let us build a sample application. The implementation uses in-memory state and a synchronous event listener, so it does **not** claim database commits were verified.

### 4.1. Root Package and Module Dependencies

File `com/acme/shop/ShopApplication.java`:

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

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

File `orders/events/package-info.java` is `@NamedInterface("events")` as in section 2, and `shipping/package-info.java` restricts dependencies to `orders::events`.

### 4.2. Catalog Public API and Demo Adapter

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `catalog/internal/DemoProductLookup.java`:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductLookup;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoProductLookup implements ProductLookup {

    private static final UUID KNOWN = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Override
    public boolean exists(UUID productId) {
        return KNOWN.equals(productId);
    }
}
```

This adapter is a **production component of the demo application**, not a real database provider. It exists to illustrate that `catalog.ProductLookup#exists(UUID)` has testable behavior.

### 4.3. Orders Public Use Case and Event Contract

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID place(UUID productId, int quantity);
}
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

File `orders/internal/DefaultPlaceOrder.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher events;

    DefaultPlaceOrder(
            ProductLookup products,
            ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    @Override
    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

`DefaultPlaceOrder` resides in the internal package and is package-private. It only uses the `catalog.ProductLookup` public API without importing catalog's internal adapter.

### 4.4. Shipping Public Query and Consumer

File `shipping/ShippingStatus.java`:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

File `shipping/internal/ShippingProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShippingProjection implements ShippingStatus {

    private final Set<UUID> receivedOrderIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        receivedOrderIds.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return receivedOrderIds.contains(orderId);
    }
}
```

File `shipping/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ShippingProjection projection;

    OnOrderSubmitted(ShippingProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

**Boundary:** `shipping` depends on the **event API** of `orders`; `orders` does not inject any `shipping` bean. Producer and consumer tests must measure two separate contracts.

## 5. JUnit Tests Producing Evidence per Public Operation

All test classes below carry `@ApplicationModuleTest` and are placed in the root package of the module under test. To qualify for **Qualified**, they assert outcomes, errors, and events rather than just `contextLoads()`.

### 5.1. Catalog: Operation exists(UUID)

```java
package com.acme.shop.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CatalogModuleTests {

    @Autowired ProductLookup products;

    @Test
    void findsKnownProduct() {
        UUID known = UUID.fromString(
            "00000000-0000-0000-0000-000000000001"
        );
        assertThat(products.exists(known)).isTrue();
    }

    @Test
    void rejectsMissingProduct() {
        assertThat(products.exists(UUID.randomUUID())).isFalse();
    }
}
```

Both test methods map to **one operation** `ProductLookup#exists(UUID)`, while protecting two different scenarios. If the coverage formula simply counts tested operations, the numerator increments by **one operation**, not two.

### 5.2. Orders: Operation place(UUID,int) and Event Accessors

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired PlaceOrder orders;

    @MockitoBean ProductLookup products;

    @Test
    void publishesSubmittedEvent(PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
        verify(products).exists(productId);
    }

    @Test
    void rejectsUnknownProduct(PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(false);

        assertThatThrownBy(() -> orders.place(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
        verify(products).exists(productId);
    }

    @Test
    void rejectsBadQuantity(PublishedEvents events) {
        assertThatThrownBy(() ->
            orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        verifyNoInteractions(products);
        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

`@MockitoBean` supplies the Spring mock bean for external `ProductLookup` when running `@ApplicationModuleTest` in `STANDALONE` mode. The import shown is for Spring Framework 6.2+; some older Spring Boot combinations require `@MockBean` instead. Do not use plain `@Mock` if Spring must inject the bean.

**What is proven:**

- Public operation `place(...)` is invoked on the real `orders` bean.
- The success path publishes exactly one event with asserted payload fields.
- Unknown products and invalid quantities emit no event.
- Invalid quantities do not invoke the `catalog` collaborator.

**Not yet proven:** the real catalog database adapter, transaction commit, shipping consumer handling, or asynchronous delivery. These must not be automatically marked covered based solely on `PublishedEvents`.

### 5.3. Shipping: Operation received(UUID) and Consumer Contract

```java
package com.acme.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ShippingModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ShippingStatus status;

    @Test
    void handlesSubmittedEvent() {
        UUID orderId = UUID.randomUUID();

        assertThat(status.received(orderId)).isFalse();

        publisher.publishEvent(new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        ));

        assertThat(status.received(orderId)).isTrue();
    }
}
```

The `shipping` test only imports `orders.events.OrderSubmitted` from the named interface. With the default synchronous `@EventListener` and in-memory projection, it tests **consumer effect**; there is no need to call `orders.internal.DefaultPlaceOrder`.

### 5.4. How to Read Evidence by Public API

| Public Operation | Present Test Cases | What Is Actually Asserted | Missing Evidence |
|---|---|---|---|
| `ProductLookup.exists` | `findsKnownProduct`, `rejectsMissingProduct` | True/false for ID | Real DB lookup |
| `PlaceOrder.place` | `publishesSubmittedEvent` + 2 negative tests | Result, validation, no-event on failure | Order persistence/commit |
| `OrderSubmitted.orderId` | `publishesSubmittedEvent`; consumer `handlesSubmittedEvent` | Producer and consumer ID | After-commit delivery |
| `OrderSubmitted.productId` | `publishesSubmittedEvent` | Product ID preserved | Serialization/version compatibility |
| `OrderSubmitted.quantity` | `publishesSubmittedEvent` | Quantity matches | Consumer reaction to varying quantities |
| `ShippingStatus.received` | `handlesSubmittedEvent` | False before, true after publish | Shipment database |

One test can provide evidence for **multiple operations** if its assertions genuinely verify them. However, the coverage ratio must never be multiplied by assertion count or test method count.

## 6. Java/JUnit Contract Inventory Gate: Mappings Must Exist and Not Miss New Operations

**Purpose:** detect registered public operations lacking test mappings, methods whose signatures changed, vanished test classes/methods, or test packages with the wrong owner. A static gate can verify these points **without re-running the target test methods themselves**.

Important limitation: the gate only ensures **the mapping is structurally valid**. It does not run the tests, inspect assertion bodies, or prove all new public types have been discovered. Actual execution evidence is covered in section 7.

### 6.1. Contract Manifest Verified via Reflection

File `src/test/java/com/acme/shop/PublicApiCoverageInventoryTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import com.acme.shop.shipping.ShippingStatus;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

class PublicApiCoverageInventoryTests {

    private record Evidence(
        String ownerModule,
        String surface,
        Class<?> apiType,
        String operation,
        List<Class<?>> apiArgs,
        String testModule,
        String testClass,
        String testMethod,
        List<Class<?>> testArgs
    ) {
        String operationId() {
            return signature(apiType, operation, apiArgs);
        }
    }

    private static final List<Evidence> EVIDENCE = List.of(
        new Evidence(
            "catalog", "catalog",
            ProductLookup.class, "exists", List.of(java.util.UUID.class),
            "catalog", "com.acme.shop.catalog.CatalogModuleTests",
            "findsKnownProduct", List.of()
        ),
        new Evidence(
            "orders", "orders",
            PlaceOrder.class, "place",
            List.of(java.util.UUID.class, int.class),
            "orders", "com.acme.shop.orders.OrdersModuleTests",
            "publishesSubmittedEvent", List.of(PublishedEvents.class)
        ),
        new Evidence(
            "orders", "orders::events",
            OrderSubmitted.class, "orderId", List.of(),
            "orders", "com.acme.shop.orders.OrdersModuleTests",
            "publishesSubmittedEvent", List.of(PublishedEvents.class)
        ),
        new Evidence(
            "orders", "orders::events",
            OrderSubmitted.class, "productId", List.of(),
            "orders", "com.acme.shop.orders.OrdersModuleTests",
            "publishesSubmittedEvent", List.of(PublishedEvents.class)
        ),
        new Evidence(
            "orders", "orders::events",
            OrderSubmitted.class, "quantity", List.of(),
            "orders", "com.acme.shop.orders.OrdersModuleTests",
            "publishesSubmittedEvent", List.of(PublishedEvents.class)
        ),
        new Evidence(
            "shipping", "shipping",
            ShippingStatus.class, "received",
            List.of(java.util.UUID.class),
            "shipping", "com.acme.shop.shipping.ShippingModuleTests",
            "handlesSubmittedEvent", List.of()
        )
    );

    private static String signature(
            Class<?> type,
            String operation,
            List<Class<?>> parameters) {

        String args = parameters.stream()
            .map(Class::getSimpleName)
            .collect(Collectors.joining(","));

        return type.getName() + "#" + operation + "(" + args + ")";
    }

    @Test
    void everyDeclaredContractHasResolvableTestMapping()
            throws Exception {

        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        for (Evidence row : EVIDENCE) {
            assertThat(modules.getModuleByName(row.ownerModule()))
                .as("Owner module: %s", row.ownerModule())
                .isPresent();

            assertThat(modules.getModuleByName(row.testModule()))
                .as("Module under test: %s", row.testModule())
                .isPresent();

            // In the sample app, only the named interface orders::events exists.
            String expectedPackage =
                row.surface().equals("orders::events")
                    ? "com.acme.shop.orders.events"
                    : "com.acme.shop." + row.ownerModule();

            assertThat(row.apiType().getPackageName())
                .isEqualTo(expectedPackage);

            assertThat(Modifier.isPublic(
                row.apiType().getModifiers())).isTrue();

            Method operation = row.apiType().getMethod(
                row.operation(),
                row.apiArgs().toArray(Class<?>[]::new)
            );

            assertThat(Modifier.isPublic(
                operation.getModifiers())).isTrue();

            Class<?> testClass = Class.forName(
                row.testClass(),
                false,
                getClass().getClassLoader()
            );

            assertThat(testClass.getPackageName())
                .isEqualTo("com.acme.shop." + row.testModule());

            assertThat(testClass.isAnnotationPresent(
                ApplicationModuleTest.class)).isTrue();

            Method testMethod = testClass.getDeclaredMethod(
                row.testMethod(),
                row.testArgs().toArray(Class<?>[]::new)
            );

            assertThat(testMethod.isAnnotationPresent(Test.class))
                .as("Evidence requires @Test: %s#%s",
                    row.testClass(), row.testMethod())
                .isTrue();
        }
    }

    @Test
    void allPublicOperationsOfTrackedTypesAppearInTheLedger() {
        // Does not automatically discover every new public TYPE in the project.
        // Only verifies all methods belonging to the four public types in the registry.
        List<Class<?>> trackedTypes = List.of(
            ProductLookup.class,
            PlaceOrder.class,
            OrderSubmitted.class,
            ShippingStatus.class
        );

        for (Class<?> type : trackedTypes) {
            Set<String> declared = Arrays.stream(type.getDeclaredMethods())
                .filter(method -> Modifier.isPublic(
                    method.getModifiers()))
                .filter(method ->
                    !method.isSynthetic() && !method.isBridge())
                .filter(method -> !type.isRecord()
                    || !Set.of("equals", "hashCode", "toString")
                        .contains(method.getName()))
                .map(method -> signature(
                    type,
                    method.getName(),
                    Arrays.asList(method.getParameterTypes())
                ))
                .collect(Collectors.toSet());

            Set<String> mapped = EVIDENCE.stream()
                .filter(row -> row.apiType().equals(type))
                .map(Evidence::operationId)
                .collect(Collectors.toSet());

            assertThat(mapped)
                .as("Public operations of %s", type.getName())
                .containsExactlyInAnyOrderElementsOf(declared);
        }
    }
}
```

### 6.2. Practical Guarantees of the Gate

- Changing `PlaceOrder.place(UUID,int)` to another signature without updating the ledger causes method lookup to fail.
- Renaming `OrdersModuleTests.publishesSubmittedEvent` causes reflection to fail finding the test method.
- Moving a test class to a package violating convention triggers a gate failure.
- Adding a public method to **one of the four tracked types** without adding a ledger row triggers a failure when comparing declared vs. mapped operations.
- Adding a **new public type** under `orders`'s API package without declaring it in `trackedTypes` **might go unnoticed**. To cover the entire API surface, add an inventory/discovery layer over public packages + named interfaces and review the type list.
- Because the code checks only for direct `@Test`, `@ParameterizedTest`, `@TestFactory`, or meta-annotations require extending the policy and verification logic; do not silently treat them as missing tests.

### 6.3. Do Not Turn Reflection into an “Architectural Shortcut”

Reflection in this gate only **checks metadata of declared API/test types**. It never executes internal production implementations of other modules. Behavior tests still go through `@ApplicationModuleTest` via public APIs. Never use reflection to invoke `orders.internal.*` from a `shipping` test to inflate coverage.

## 7. Execution Evidence: Linking the API Ledger to CI JUnit Reports

The gate in section 6 only states **“operation A points to an existing test method T”**. To state **“operation A was verified in this revision”**, test method T must be matched against **actual execution results**.

### 7.1. Data Sources to Retain

- Contract ledger: `operation ID → test class/method → scenario IDs`.
- Test execution reports from the **current CI run**.
- Build commit SHA/revision.
- Test task/profile and filters/exclusions.
- Counts of tests executed/passed/failed/skipped.
- When applicable, integration test reports and environment details (DB/container/event mode).

Common JUnit XML paths:

```text
Maven Surefire: target/surefire-reports/TEST-*.xml
Maven Failsafe: target/failsafe-reports/TEST-*.xml
Gradle Test:    build/test-results/test/TEST-*.xml
Gradle custom integrationTest:
                build/test-results/integrationTest/TEST-*.xml
```

These are conventions, not guaranteed files if the build is configured differently.

### 7.2. XML Example and Join Key

```xml
<testsuite tests="3" failures="0" errors="0" skipped="0">
  <testcase
      classname="com.acme.shop.orders.OrdersModuleTests"
      name="publishesSubmittedEvent"/>
  <testcase
      classname="com.acme.shop.orders.OrdersModuleTests"
      name="rejectsUnknownProduct"/>
  <testcase
      classname="com.acme.shop.orders.OrdersModuleTests"
      name="rejectsBadQuantity"/>
</testsuite>
```

Traceability established:

```text
public API: orders.PlaceOrder#place(UUID,int)
    -> com.acme.shop.orders.OrdersModuleTests#publishesSubmittedEvent
    -> XML testcase present, non-skipped, no failure/error
    -> Executed=YES, Passed=YES

event API: orders::events.OrderSubmitted#quantity()
    -> same JUnit testcase
    -> test source asserts quantity accurately
    -> qualified status depends on checklist, not XML alone
```

With JUnit Jupiter parameterized/dynamic tests, XML `name` may contain the invocation display name or engine-specific formatting. Correlation must be **tested against real reports**; if an organization needs stable IDs, mappings can be built from JUnit Platform test identifiers or controlled naming/annotation conventions. Never loosely assign a similarly named testcase to a contract.

### 7.3. Report Verification Algorithm

```text
contracts = public API operation inventory
evidence = contract -> required test case(s), scenario IDs
reports = JUnit XML from the CURRENT commit/run

for each contract:
    requiredCases = evidence[contract]

    if requiredCases empty:
        status = UNMAPPED
        continue

    caseResults = join(requiredCases, reports)

    if any required case missing:
        status = NOT_EXECUTED
    else if any required case skipped:
        status = SKIPPED
    else if any required case failure/error:
        status = FAILED
    else:
        status = PASSED

    qualified = review of assertions + risk scenarios;
    qualified must not be inferred from PASSED alone

fail merge if a REQUIRED contract is:
    UNMAPPED, NOT_EXECUTED, SKIPPED, FAILED,
    or missing required qualified scenarios
```

This is pseudocode for a CI report verifier, **not an executed script**.

### 7.4. Measurement Errors to Prevent

- Using XML from a stale build or dirty workspace.
- Reading only Surefire while module tests run in a separate task.
- Failing to distinguish `@Disabled`/excluded tests from passing tests.
- Attaching a single end-to-end test to every API operation without asserting each contract.
- Double-counting an API operation because two test classes map to it.
- Placing a module test in the right package while mocking the **subject** instead of collaborators.
- Marking a public event covered when only a producer test exists without considering consumer risk.
- Reporting 100% from a manifest without checking newly added API surfaces.

## 8. Ratios and Result Matrix: Conditional Coverage, Not Decorative Green

Let:

- `C`: set of **eligible** API operations in the public contract inventory.
- `M`: operations with valid test mappings.
- `X`: operations whose required testcases were executed in the current CI run.
- `P`: operations whose required testcases executed and passed.
- `Q`: operations with sufficient critical assertions/scenarios per policy.

When `|C| > 0`:

\[
\text{Mapped API coverage}=\frac{|C\cap M|}{|C|}\times100\%
\]

\[
\text{Executed API coverage}=\frac{|C\cap X|}{|C|}\times100\%
\]

\[
\text{Passed API coverage}=\frac{|C\cap P|}{|C|}\times100\%
\]

Do not define “Qualified coverage” by total test method count; it is an **evaluation against the scenario matrix** with an owner, requirements, and traceability. If no eligible API operations exist, report **N/A** rather than defaulting to 100%.

### 8.1. Reporting Table by API Operation

| Contract ID | Mapped | Executed | Passed | Qualified | Gap |
|---|---|---|---|---|---|
| `catalog.ProductLookup#exists` | Yes | Yes | Yes | Partial | In-memory demo, no DB yet |
| `orders.PlaceOrder#place` | Yes | Yes | Yes | Yes for simple logic | No persistence/commit yet |
| `orders::events.OrderSubmitted#orderId` | Yes | Yes | Yes | Yes for demo payload | No after-commit delivery yet |
| `orders::events.OrderSubmitted#productId` | Yes | Yes | Yes | Yes for demo payload | No schema compatibility yet |
| `orders::events.OrderSubmitted#quantity` | Yes | Yes | Yes | Partial | Consumer does not use quantity yet |
| `shipping.ShippingStatus#received` | Yes | No | No data | No | Test excluded from CI |

This table is an **illustrative scenario**, not measured output from this repository. With six operations in the ledger, when the `shipping` test does not run, do not display “6/6 executed.” Depending on required mappings, at minimum `ShippingStatus#received` lacks execution proof, and event operation `orderId` may lack consumer evidence if policy requires both producer and consumer.

### 8.2. Why Public Event Contracts Must Be Distinguished?

`OrderSubmitted` is a public API even though it is not injected as a Spring bean. There are three distinct evidence levels:

| Evidence | Test | Accurate Conclusion |
|---|---|---|
| **Published** | Orders `PublishedEvents` | Producer created the event with the right payload |
| **Handled** | Shipping module test | Consumer handles an incoming event |
| **Committed** | DB/transaction integration | State is durable after commit when a DB is used |

If the listener switches to `@ApplicationModuleListener`, `@TransactionalEventListener(AFTER_COMMIT)`, or async dispatch, the synchronous/in-memory test in section 5 is **no longer sufficient**. Transaction setup, waiting for observable state, and testing event replay/idempotency are needed when applicable.

### 8.3. For Databases, Define Additional Integration Evidence

If `catalog.ProductLookup` uses PostgreSQL in production, Testcontainers can test the real lookup along with migrations and constraints. Yet **starting Testcontainers does not mean the API operation is tested**: you must call the public API, assert the result, and when needed prove transaction/commit behavior.

For `orders.PlaceOrder` with real persistence, tests must check post-commit state and rollback branches. For `shipping` needing idempotency, a boolean `received(orderId)` does not prove there were no duplicate side effects; count records/final effects and examine unique constraints/concurrency.

Keep this evidence in an **integration column** rather than collapsing everything into “public API is tested.”

## 9. CI Quality Gate and Negative Tests for Public API Reporting

The gate's goal is to **fail when a public contract is added, changed, or loses evidence**. A practical flow:

```mermaid
flowchart TD
    PR["PR / commit"] --> DISC["ApplicationModules discovery + verify()"]
    PR --> SURFACE["Inventory public/named API surfaces"]
    DISC --> LEDGER["Contract ledger + reflection JUnit gate"]
    SURFACE --> LEDGER
    LEDGER --> REG{"Do public operations have valid mappings?"}
    REG -->|No| FIX["Block merge: fix API ledger/test"]
    REG -->|Yes| RUN["Run module tests + required integration suites"]
    RUN --> XML["JUnit XML from current CI run"]
    XML --> JOIN["Join contract -> test method -> testcase result"]
    JOIN --> E{"Required cases executed & passed?"}
    E -->|No| FIX
    E -->|Yes| RISK["Review scenario/DB/event risk evidence"]
    RISK --> FINAL{"Required checks pass?"}
    FINAL -->|Yes| REVIEW["Ready for review/merge"]
    FINAL -->|No| FIX
```

### 9.1. Independent Verification Checks

**Architecture verification:**

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

It protects the dependency graph and boundary rules; it does **not** ensure every public method has a test.

**API inventory gate:** `PublicApiCoverageInventoryTests` checks method signatures, test class/method mappings, and annotation presence.

**Execution gate:** the JUnit XML correlator proves ledger test methods actually ran and passed.

**Behavior/risk gate:** module tests and integration tests verify public behavior, events, transactions, or databases at the required depth.

### 9.2. Illustrative Build Commands

```bash
# Maven; CI must ensure the relevant plugins/profiles are enabled.
./mvnw -B clean verify

# Gradle; if a custom integrationTest task exists, invoke it as well.
./gradlew clean test
```

Do not assume Maven `verify` or Gradle `test` always runs every integration suite. The report verifier needs to know the project's exact required test tasks/profiles and the source revision/commit each artifact belongs to.

### 9.3. Negative Testing the Coverage Gate

On a test branch, each fault must turn the **exact corresponding gate** red:

1. **Change the signature** of `PlaceOrder.place(UUID,int)` without updating the ledger → reflection gate fails.
2. **Add a public operation** `PlaceOrder.cancel(UUID)` to a tracked type without a ledger row → declared-operation gate fails.
3. **Add a new public API type** `orders.CancelOrder` → API surface inventory/review gate must catch it; reflection over four tracked types alone is not enough.
4. **Rename test method** `publishesSubmittedEvent` → evidence mapping fails.
5. **Add `@Disabled`** to `ShippingModuleTests` → report/execution gate reports skipped/not executed, even though the ledger still lists it.
6. **Mutate payload quantity** in `DefaultPlaceOrder` → `PublishedEvents` test turns red.
7. **Remove `OnOrderSubmitted` listener** → shipping consumer test turns red.
8. **Make `orders` use `catalog.internal`** → `ApplicationModules.verify()` turns red.
9. **Make a duplicate event create two DB rows** in a persistent app → DB/idempotency integration gate turns red.

After each experiment, restore valid code and confirm **all required checks PASS on the commit to be merged**. Do not leave intentional violations on the main branch.

### 9.4. Metadata to Emit Alongside Ratios

- Commit SHA, CI run ID, and execution timestamp.
- Spring Boot/Spring Modulith/JUnit versions and build task/profile.
- Discovered application modules and named interfaces.
- Eligible public operations and exceptions with reasons/owners.
- Mapping `operation ID → JUnit test class/method → scenario ID`.
- Executed/passed/failed/skipped/missing evidence per operation.
- Qualified status and unresolved coverage gaps.
- Status of `ApplicationModules.verify()` and event/DB integration when applicable.

A coverage number **not bound to a specific revision or artifact** is insufficient as a quality gate.

## 10. Implementation Checklist and Red–Green Exercise

### 10.1. Checklist for Verifying Each Public API

| # | Question | Expected Evidence |
|---|---|---|
| 1 | Are application modules discovered accurately? | `ApplicationModules` discovery report |
| 2 | Are public default APIs and named interfaces inventoried? | API surface inventory, `package-info.java` |
| 3 | Are `internal` types excluded from the denominator? | Surface/module ownership review |
| 4 | Are new public types or operations caught? | Type/method diff + inventory gate |
| 5 | Are overloaded signatures distinguished? | Operation IDs with parameter types |
| 6 | Does every eligible operation have a test mapping? | Ledger rows |
| 7 | Does the test class belong to the right module and use `@ApplicationModuleTest`? | Package/annotation checks |
| 8 | Does the test method exist and get discovered by JUnit? | Reflection + JUnit execution report |
| 9 | Is the subject a real module bean, not mocked? | Test source/code review |
| 10 | Are outputs, states, or event payloads asserted properly? | Test code and assertions |
| 11 | Are negative paths/invalid inputs tested where critical? | Scenario matrix |
| 12 | Do public events have separate producer and consumer evidence? | `PublishedEvents`/consumer tests |
| 13 | Are skipped/excluded tests flagged as gaps? | JUnit XML of the CI run |
| 14 | Is separate DB/transaction/after-commit evidence required? | Integration report |
| 15 | Does `ApplicationModules.verify()` run independently? | Architecture gate |
| 16 | Are metrics bound to commit and exceptions/owners? | CI artifact/report |
| 17 | Have negative tests proven the gate turns red? | Red–green log |

### 10.2. Hands-On Exercise

**Scenario:** the project has `catalog`, `orders`, and `shipping`; the team reports “100% module test coverage” because all three modules have at least one test class.

**Part A — Inventory contracts.** Use `ApplicationModules.of(ShopApplication.class)` to confirm the three modules. List public types in root packages and `orders::events`. Create a ledger following section 2, counting unique operation IDs rather than test method counts.

**Part B — Link to evidence.** Write `CatalogModuleTests`, `OrdersModuleTests`, and `ShippingModuleTests` in their respective root packages. Specify which operation/scenario each test method verifies. Separate `orders` published events from `shipping` consumer behavior.

**Part C — Create the inventory gate.** Use `PublicApiCoverageInventoryTests` to verify public signatures, class/method mappings, and module owners. Add a process to detect **new public types** since the reflection gate only inspects tracked types.

**Part D — Measure execution.** Run actual CI test tasks, collect JUnit XML with the commit SHA, join `classname/testcase` with the ledger, and distinguish missing, skipped, failed, and passed. Do not use stale reports.

**Part E — Negative testing.** Add `PlaceOrder.cancel(UUID)` without updating the ledger → gate must turn red. Restore and disable the `shipping` test → execution gate must turn red. Break payload quantity → producer test turns red. Then restore and re-run the suite.

**Part F — Accurate conclusion.** Output a table per operation, including registered/mapped, executed, passed, and qualified. Explicitly note missing DB/after-commit/idempotency evidence if the real app needs it. Only claim “100%” with a **clearly defined denominator and coverage type**.

### 10.3. Review Questions

**1. Module `orders` has `@ApplicationModuleTest`; can we conclude all public operations of `orders` are tested?** No. Each operation in the public API inventory must be cross-checked against test cases and assertions.

**2. Does a Java `public` class in `orders.internal` automatically count as a public module API?** No. Java visibility differs from Spring Modulith public module APIs.

**3. Why should record `OrderSubmitted` be measured even though it is not a Spring bean?** Because it is an event contract exposed to consumers; payload/schema drift can break integration.

**4. A single test method asserts three event fields—how many operations does it count as?** It can provide evidence for three accessors/contract obligations, provided mappings and assertions are explicit; do not multiply test counts to calculate coverage.

**5. Does the reflection inventory gate prove tests actually ran?** No. It only proves mappings and signatures exist. A JUnit execution report from the current CI run is required.

**6. The API inventory has four types; if a fifth public type is added, will the gate catch it automatically?** Not if it only scans the four tracked types. Surface-level discovery/diffing must be added.

**7. Does a passing `PublishedEvents` test prove `shipping` saved to the DB?** No. Published, handled, and committed are three distinct evidence layers.

**8. Does a `@Disabled` test count as passed if the annotation is present?** No. The mapping may remain, but execution/pass must report a gap.

**9. Can 95% JaCoCo line coverage replace public API coverage?** No. The denominator differs, and executing code does not mean the contract was asserted.

**10. When should Testcontainers be used in evaluating public APIs?** When verifying databases, migrations, constraints, and post-commit state of a real provider; a running container alone does not prove the operation is correct.

## Conclusion

To **measure which public APIs are tested**, maintain an **explicit list of application modules and named interfaces**, identify each operation, and trace **operation → scenario → JUnit test → current execution result**. Having a tested module, an annotated test class, or a high JaCoCo percentage does **not replace** that cross-check.

In **SPRING_MODULITH_VERIFICATION_TESTING**, `ApplicationModules.verify()` guards dependency boundaries; `@ApplicationModuleTest` verifies public contract behavior; `PublishedEvents`, consumer tests, and DB/transaction integration supply event/persistence evidence. Combining an **API inventory gate**, a **JUnit execution report verifier**, and a **CI quality gate** exposes omitted public operations, skipped tests, broken mappings, or unverified new contracts—instead of reporting an unsubstantiated “100% coverage” figure.
