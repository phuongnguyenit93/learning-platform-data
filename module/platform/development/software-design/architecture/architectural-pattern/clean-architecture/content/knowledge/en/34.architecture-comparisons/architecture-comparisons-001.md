# Comparing Clean Architecture with Traditional Layered Architecture by Dependency Direction

Both Clean Architecture and traditional layered architecture divide a system into parts with distinct responsibilities. The key difference lies in **source code dependency direction and abstraction ownership**. In the common layered style, presentation calls business/service, and business directly calls data access. In Clean Architecture, application and domain keep policy on the inside; outer adapters depend on ports owned by the inside.

Two kinds of arrows must be distinguished:

- **Compile-time dependency:** which class/package references types of which class/package.
- **Runtime call flow:** which components a request passes through when the program executes.

In Clean Architecture, an adapter can be called at runtime through an interface, while the adapter's source code depends on an interface on the inside. This is the core point of the Dependency Rule.

This lesson belongs to the **Architecture Comparisons** chapter of the Clean Architecture module. The goal is to compare the two organizational approaches by dependency direction, recognize trade-offs, read diagrams and code, assess the impact when replacing a database/framework, test the architecture, and choose an appropriate approach. Layered architecture has many variants; this article compares against the common style where business/service depends down on the repository/data layer, while also pointing out the case where layered architecture has already inverted dependencies using abstractions.

## 1. Traditional Layered Architecture

A layered application is typically divided into:

- **Presentation:** receives HTTP requests, performs basic input validation, and returns responses.
- **Business/service:** orchestrates workflows and executes application rules.
- **Data access:** queries and writes data.
- **Database/external systems:** storage or external services.

```mermaid
flowchart TB
    P["Presentation / Controller"]
    S["Business / Service"]
    R["Repository / Data Access"]
    DB[("Database")]
    P --> S
    S --> R
    R --> DB
```

In the common variant, the controller calls the service; the service calls the repository; the repository knows SQL/ORM. Layers are usually allowed to call down into lower layers. This structure is easy to understand and fits many small- or medium-sized CRUD applications.

Example of a service directly depending on a persistence implementation:

```java
package com.example.orders.service;

import com.example.orders.persistence.JpaOrderRepository;
import com.example.orders.persistence.OrderRow;

public final class OrderService {
    private final JpaOrderRepository orders;

    public OrderService(JpaOrderRepository orders) {
        this.orders = orders;
    }

    public String placeOrder(String customerId) {
        var row = new OrderRow(customerId);
        return orders.insert(row);
    }
}
```

Business/service knows the concrete class JpaOrderRepository and the persistence type OrderRow. Replacing JPA with JDBC or another storage service can force changes to the service. Unit testing the service also requires mocking the concrete persistence class or spinning up supporting infrastructure.

This is not an inherent flaw of every layered architecture. A layered design can place the repository interface in the business layer and have an adapter implement it. In that case, the dependency has been inverted at the persistence boundary. You need to inspect actual packages and types rather than drawing conclusions from the name "layered" alone.

## 2. Clean Architecture Organizes Around Policy and Boundaries

Clean Architecture can still have presentation, application, domain, and persistence. The difference is that important policy sits in the inner rings and does not depend on external technical details.

- **Domain:** entities, value objects, and business rules.
- **Application:** use cases, commands/results, and the input/output ports that use cases need.
- **Interface adapters:** controllers, presenters, repository adapters, mappers, and gateway adapters.
- **Frameworks/infrastructure:** web framework, ORM, database driver, message broker, and SDKs.
- **Composition root:** the place that creates and wires concrete implementations.

Source code dependency diagram:

```mermaid
flowchart BT
    D["Domain"]
    A["Application + ports"]
    I["Interface adapters"]
    F["Frameworks / infrastructure"]
    B["Composition root"]
    A --> D
    I --> A
    I --> D
    I --> F
    B --> I
    B --> F
    B --> A
```

This diagram represents source-level dependencies: application depends on domain; adapters depend on inner ports/models; the composition root knows implementations in order to wire them. Domain knows nothing about application, adapters, or frameworks.

The runtime call flow might be:

```mermaid
flowchart LR
    C["HTTP controller"]
    U["PlaceOrder use case"]
    PORT["OrderRepository port"]
    AD["JpaOrderRepository adapter"]
    DB[("Database")]
    C --> U
    U --> PORT
    PORT -. "dispatches to implementation" .-> AD
    AD --> DB
```

The controller calls the use case. The use case calls a method on the port interface. Runtime dispatch routes the call to the injected adapter. Even though runtime calls the adapter, the use case's source code only needs to know the port; it is the adapter that depends on the port to implement it.

**Do not confuse the two diagrams:** runtime call arrows do not necessarily point in the same direction as source code dependencies.

## 3. Direct Comparison by Dependency Direction

| Aspect | Common Layered | Clean Architecture |
| --- | --- | --- |
| Division style | Presentation, service/business, data access | Domain, application, adapters, infrastructure |
| Typical dependency | Upper layers reference lower layers | Adapters reference inner ports |
| Repository contract | May reside in the data layer or business layer | Usually owned by application if serving a use case |
| Domain model | May carry ORM/serialization annotations | Independent of frameworks and persistence |
| Database replacement | May ripple into service if service uses concrete implementations/DTOs | Replace the adapter if the port and semantics remain unchanged |
| Use case testing | May require mocking concrete data layer or infrastructure | Inject fakes through output ports |
| Wiring | May live inside framework/service configuration | Centralized in an outer composition root |
| Initial complexity | Often fewer abstractions | Requires explicit ports, adapters, and mapping |
| Best fit | Simple CRUD, rarely changing requirements | Important policy, many integrations, or need to swap infrastructure |

Clean Architecture does not mean having more modules or packages. A small application can keep few packages while still protecting dependency direction. Conversely, a project with folders named domain and application is not necessarily Clean Architecture if those two folders directly import an ORM and adapters.

## 4. The Same Use Case in Two Approaches

Suppose an order placement application. When creating an order, the system must validate the order, save it, and return the order ID.

### 4.1. Service Depending on Implementation

```java
public final class PlaceOrderService {
    private final JpaOrderRepository repository;

    public PlaceOrderService(JpaOrderRepository repository) {
        this.repository = repository;
    }

    public String execute(String customerId, List<String> productIds) {
        var row = OrderRow.from(customerId, productIds);
        return repository.save(row);
    }
}
```

Coupling points:

- The service depends on a concrete JPA class.
- The service constructs or uses a persistence row.
- Order creation rules risk being mixed with storage mapping.
- Testing the service requires knowing how to construct or mock the persistence implementation.

This approach can be acceptable in a simple application if the cost of change is low. Problems arise when business policy becomes increasingly important or there are multiple adapters that need to be swapped.

### 4.2. Application Owning the Port

Application defines contracts according to the use case's needs:

```java
package com.example.orders.application.port.out;

import com.example.orders.domain.Order;
import java.util.UUID;

public interface OrderRepository {
    void save(Order order);
}
```

Another port can supply order IDs:

```java
package com.example.orders.application.port.out;

import java.util.UUID;

public interface OrderIdGenerator {
    UUID nextId();
}
```

An illustrative domain model can be a plain object without ORM annotations:

```java
package com.example.orders.domain;

import java.util.List;
import java.util.UUID;

public record Order(
        UUID id, String customerId, List<String> productIds) {
    public Order {
        if (id == null || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        productIds = List.copyOf(productIds);
        if (productIds.isEmpty()) {
            throw new IllegalArgumentException("ORDER_REQUIRES_ITEMS");
        }
    }

    public static Order create(
            UUID id, String customerId, List<String> productIds) {
        return new Order(id, customerId, productIds);
    }
}
```

The use case depends only on ports:

```java
package com.example.orders.application;

import com.example.orders.application.port.out.OrderRepository;
import com.example.orders.application.port.out.OrderIdGenerator;
import com.example.orders.domain.Order;

import java.util.List;
import java.util.UUID;

public final class PlaceOrder {
    private final OrderRepository orders;
    private final OrderIdGenerator ids;

    public PlaceOrder(OrderRepository orders, OrderIdGenerator ids) {
        this.orders = orders;
        this.ids = ids;
    }

    public UUID execute(String customerId, List<String> productIds) {
        if (productIds == null || productIds.isEmpty()) {
            throw new IllegalArgumentException("ORDER_REQUIRES_ITEMS");
        }

        var order = Order.create(
                ids.nextId(), customerId, productIds);
        orders.save(order);
        return order.id();
    }
}
```

The ID generator is also an output port owned by application. Tests can inject an implementation returning a fixed UUID; production can use a UUID generator in the outer ring. As a result, the use case does not depend on system randomness.

Persistence adapter implementing the port:

```java
package com.example.orders.adapters.persistence;

import com.example.orders.application.port.out.OrderRepository;
import com.example.orders.domain.Order;

public final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository repository,
            OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
```

The adapter depends on the application port and the persistence framework. Application does not need to know SpringDataOrderRepository, JPA entities, or SQL.

The production ID generator can also be a simple adapter:

```java
package com.example.orders.adapters.ids;

import com.example.orders.application.port.out.OrderIdGenerator;
import java.util.UUID;

public final class UuidOrderIdGenerator implements OrderIdGenerator {
    @Override
    public UUID nextId() {
        return UUID.randomUUID();
    }
}
```

### 4.3. Composition Root Wiring Implementations

An outer configuration creates the use case with its adapters:

```java
package com.example.orders.bootstrap;

import com.example.orders.application.PlaceOrder;
import com.example.orders.adapters.persistence.JpaOrderRepositoryAdapter;
import com.example.orders.adapters.ids.UuidOrderIdGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderConfiguration {
    @Bean
    PlaceOrder placeOrder(
            JpaOrderRepositoryAdapter adapter,
            UuidOrderIdGenerator ids) {
        return new PlaceOrder(adapter, ids);
    }
}
```

In a Spring project, the configuration class belongs to bootstrap/infrastructure. If you want to keep the composition root purer, you can construct the object graph in the entry point. Either way, choosing the concrete adapters lives in the outer ring.

## 5. What Happens When Replacing the Database or Framework?

Suppose the team migrates from JPA to JDBC.

**In a service depending on implementation:** if the service takes JpaOrderRepository or uses OrderRow, you may have to modify the constructor, mapping, and tests. Persistence dependencies have leaked into the business layer.

**In Clean Architecture:** create JdbcOrderRepositoryAdapter implementing the same OrderRepository. The composition root swaps the injected implementation. The use case needs no changes if the contract and semantics remain intact.

```mermaid
flowchart TD
    PORT["OrderRepository port"]
    JPA["JpaOrderRepositoryAdapter"]
    JDBC["JdbcOrderRepositoryAdapter"]
    DB1[("JPA / relational DB")]
    DB2[("JDBC / relational DB")]
    PORT -. "implemented by" .-> JPA
    PORT -. "implemented by" .-> JDBC
    JPA --> DB1
    JDBC --> DB2
```

Substitutability is not achieved automatically just by having an interface. Both adapters must adhere to the same semantics: how not-found cases, transactions, optimistic locking, write errors, and data ordering are handled. If the new adapter behaves differently, the use case may still require adjustments.

Similarly, switching from Spring MVC to another HTTP framework mainly affects the input adapter and composition root if application does not depend on Spring annotations or request/response types.

## 6. Impact on Testing

The difference in dependency direction shows up clearly in how tests are written.

### 6.1. Testing a Layered Service Depending on a Concrete Repository

If the service uses a concrete JPA class, tests may need to mock the implementation or spin up a persistence context. If the repository class is tied to Spring Data, unit tests become heavier.

```java
package com.example.orders.service;

import static org.mockito.Mockito.verify;
import static org.mockito.ArgumentMatchers.any;

import com.example.orders.persistence.JpaOrderRepository;
import com.example.orders.persistence.OrderRow;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock
    JpaOrderRepository repository;

    @Test
    void savesOrder() {
        var service = new OrderService(repository);

        service.placeOrder("customer-1");

        verify(repository).insert(any(OrderRow.class));
    }
}
```

This test verifies that the service calls the repository, but it does not check mapping or database behavior. Mocking a concrete class also ties the test to the implementation.

### 6.2. Testing a Use Case with a Fake Port

```java
package com.example.orders.application;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.orders.application.port.out.OrderIdGenerator;
import com.example.orders.application.port.out.OrderRepository;
import com.example.orders.domain.Order;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PlaceOrderTest {
    private static final class InMemoryOrderRepository
            implements OrderRepository {
        private Order saved;

        @Override
        public void save(Order order) {
            saved = order;
        }

        Order savedOrder() {
            return saved;
        }
    }

    @Test
    void placeOrderStoresDomainOrder() {
        var repository = new InMemoryOrderRepository();
        var expectedId = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        OrderIdGenerator ids = () -> expectedId;
        var useCase = new PlaceOrder(repository, ids);

        var orderId = useCase.execute(
                "customer-1", List.of("product-1"));

        assertEquals(expectedId, orderId);
        assertEquals(expectedId, repository.savedOrder().id());
        assertEquals("customer-1", repository.savedOrder().customerId());
    }
}
```

This test verifies the use case through its contract. To make tests completely deterministic, inject an ID generator instead of calling `UUID.randomUUID()` as in a naive production example; test fixtures can use a generator returning a fixed UUID.

### 6.3. Testing Adapters Separately

A fake repository does not prove that the JPA adapter saves correctly. The adapter needs its own integration test to verify the mapper, queries, transactions, and constraints against a suitable database. Clean Architecture does not eliminate integration tests; it clarifies which tests verify policy and which verify technical details.

### 6.4. Architecture Tests Protecting Dependency Direction

You can use ArchUnit to prevent application from importing adapters/frameworks:

```java
package com.example.orders.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.orders",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureTest {
    @ArchTest
    static final ArchRule domain_does_not_depend_on_outer_layers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..application..",
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence.."
                    );

    @ArchTest
    static final ArchRule application_does_not_depend_on_adapters =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence.."
                    );
}
```

The rules need to adjust root packages and framework namespaces to match the project. They check static dependencies from bytecode; context tests are still needed to verify runtime wiring.

## 7. Is Layered Architecture Always Wrong?

No. Layering is a useful way to organize code and can be good enough when:

- The application is small CRUD with simple business rules.
- The database/framework is unlikely to change.
- The team is small and needs fast delivery.
- Module boundaries do not yet need to be separated.
- The cost of abstractions and mapping outweighs the expected benefits.

A layered architecture can invert dependencies by placing interfaces in the business layer and having the data layer implement them. At that point, it has already applied part of the Dependency Inversion idea and can achieve many benefits of Clean Architecture without overhauling the entire structure.

Clean Architecture is usually worth considering when:

- Domain policy is complex and must be protected from frameworks.
- There are multiple data sources or external providers.
- Adapters must be swapped by tenant, deployment, or environment.
- Use cases need fast unit tests without booting infrastructure.
- The system has a long lifespan and multiple development teams.
- You want to enforce inter-module dependencies with automated rules.

Do not add a port for every class just to "achieve Clean Architecture." An abstraction should protect a meaningful boundary. A simple adapter that rarely changes and holds no policy may not need multiple layers of indirection.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Clean Architecture is just many circles/packages | The core is keeping policy inside and dependencies pointing inward |
| Layered architecture always depends down on the database | That is one common variant; layered can use interfaces owned by business |
| If an adapter is called at runtime, the use case depends on the adapter | Runtime dispatch differs from source dependency; the use case references only the port |
| Having an interface means dependency is already inverted | The interface must belong to the layer that needs it; outer implementations depend on it |
| Clean Architecture makes the app run faster | It primarily improves modifiability and testability; runtime performance does not automatically increase |
| Clean Architecture needs no integration tests | Adapters/databases/frameworks still require integration and context tests |
| Every layer must be split into a separate deployable service | Layers/packages/modules are not synonymous with processes or microservices |
| Domain cannot use any libraries at all | Pure libraries can be used as long as they do not pull frameworks/infrastructure into policy |

## 9. Migrating Incrementally from Layered to Clean Architecture

There is no need to rewrite the entire system. Pick a use case that changes frequently or currently depends directly on persistence:

1. **Identify policy:** separate business rules from controllers, ORM entities, and repository implementations.
2. **Define the use case:** create input/output models suited to the application action.
3. **Place ports inside:** application owns interfaces for capabilities needed from the outside.
4. **Create adapters:** convert domain/application data to DTO/ORM/provider models and vice versa.
5. **Move wiring:** the composition root constructs the use case with concrete adapters.
6. **Write tests:** domain tests, use case tests with fakes, and adapter integration tests.
7. **Add architecture rules:** prevent application/domain from referencing adapters/frameworks.
8. **Iterate per use case:** expand only where the benefit is clear, maintaining compatibility with the rest during migration.

For example, you can migrate PlaceOrderService first: create the OrderRepository port in application, have the JPA adapter implement it, and update wiring. Other services can remain in the old structure until selected for migration.

## 10. Criteria for Choosing an Architecture

| Question | If the answer is "yes" |
| --- | --- |
| Is business policy complex or frequently changing? | Prioritize keeping domain/application independent |
| Are there multiple adapters for the same capability? | Define stable ports and contract tests |
| Do frameworks/databases change frequently? | Invert dependencies at appropriate boundaries |
| Is the app mostly simple, rarely changing CRUD? | Simple layering may suffice |
| Does the team disagree on port ownership? | Clarify what the use case needs before creating interfaces |
| Are there many duplicate abstractions that are hard to follow? | Simplify; keep ports where policy uses them |

The decision should not be based on architecture names or package counts. Look at the system's most frequent changes: if changing the database forces edits to domain/use cases, dependencies reach too far inward; if adding abstractions makes code harder to read without protecting any boundary, the design is overengineered.

## 11. Practice Exercises

**Exercise A — Draw two kinds of arrows:** Given a controller, use case, repository port, JPA adapter, and database, draw source dependencies and runtime call flow. Explain why the two diagrams differ.

**Exercise B — Identify coupling:** Given a service importing JpaOrderRepository and OrderEntity, identify which types belong to frameworks/adapters and which changes could ripple into the service.

**Exercise C — Invert dependencies:** Define OrderRepository in application, have JpaOrderRepositoryAdapter implement it, and move wiring to the composition root.

**Exercise D — Compare tests:** Write a service test mocking a concrete repository, then write a use case test using a fake port. Compare the dependencies and assertion scope of the two tests.

**Exercise E — Evaluate layered architecture:** Pick a small CRUD app. Determine whether separate ports are needed; state the benefits and costs of inverting dependencies.

**Exercise F — Migration:** Pick a frequently changing use case. Lay out the order for separating policy, ports, adapters, wiring, tests, and architecture rules without rewriting the whole system.

### Self-Check Questions

1. What is the main difference between Clean Architecture and common layered architecture?
2. How does compile-time dependency differ from runtime call flow?
3. Why should a port belong to application when it serves a use case?
4. Should domain import JPA annotations? Why or why not?
5. Can a layered architecture apply Dependency Inversion?
6. When replacing JPA with JDBC, which components should change in Clean Architecture?
7. Why is having an interface not enough to guarantee dependencies point in the right direction?
8. How does Clean Architecture affect unit tests and integration tests?
9. When is traditional layering a reasonable choice?
10. When do abstractions become overengineering?
11. What is the responsibility of the composition root?
12. What can architecture tests protect, and what can they not protect?
13. Why does Clean Architecture not automatically make runtime faster?
14. Is it necessary to split each layer into a separate service?
15. How can a system be migrated one use case at a time?

## 12. Conclusion

**Comparing Clean Architecture with traditional layered architecture by dependency direction** shows that the difference does not lie merely in the number of layers. In the common layered style, business/service typically calls down to a repository implementation. Clean Architecture places ports on the side of the policy that needs them and makes outer adapters depend on those ports; the composition root wires implementations at runtime.

Layered architecture remains appropriate for many simple applications and can also invert dependencies with well-placed interfaces. Clean Architecture pays off when you need to shield domain/application from frameworks, swap adapters, and test use cases independently. Evaluate actual dependencies, rate of change, and abstraction cost instead of choosing an architecture by its name.
