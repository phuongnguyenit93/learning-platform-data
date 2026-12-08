# Distinguishing Dependency Injection from Dependency Inversion

When organizing software with layered architecture, an important question is: where does the application layer obtain collaborating objects such as repositories, notification gateways, or pricing services? If it instantiates concrete implementation classes itself, the application layer easily becomes tightly coupled to underlying technology. If an external component supplies dependencies through constructors or another composition mechanism, the application layer can focus on use cases.

Two concepts frequently arise in this situation: **dependency injection (DI)** and the **dependency inversion principle (DIP)**. They are related, yet solve two different questions. DI is a technique for supplying an object a component needs from outside. DIP is a design principle governing the dependency direction between high-level policies and low-level details. A system can use DI while still violating DIP; conversely, one can follow DIP without needing a DI container like Spring.

In the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED module, the goal is learning to organize software with layered architecture. This lesson places DI and DIP in the context of presentation, application, domain, and infrastructure layers, and explains how to wire objects so boundaries remain meaningful.

## 1. What Is a Dependency?

A class has a dependency when it needs another class, interface, or service to fulfill its responsibility. For example, an order placement service needs the ability to persist orders:

~~~java
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void place(Order order) {
        orders.save(order);
    }
}
~~~

PlaceOrderService depends on OrderRepository. It cannot complete the save operation without an object fulfilling that contract. This relationship can be viewed at two levels:

- **Source-code dependency:** the class must reference the OrderRepository type to compile. This is the relationship shown in package or module graphs.
- **Runtime dependency:** a concrete object is passed into the constructor and receives the save call. That object may be a JPA adapter, a JDBC adapter, or a fake used in tests.

Do not confuse dependencies with method call ordering. PlaceOrderService may call OrderRepository at runtime, yet source-code dependency direction also depends on the type the service references. If fields and constructors use JpaOrderRepository, the service depends directly on the JPA adapter. If they use the OrderRepository interface, the service depends only on the contract.

## 2. Dependency Injection: Supplying Dependencies from Outside

**Dependency injection** is a technique for passing dependencies into an object rather than having that object locate or instantiate dependencies itself. The component receiving dependencies is not responsible for deciding how concrete implementations are created.

For example, PlaceOrderService receives OrderRepository via constructor:

~~~java
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void place(Order order) {
        orders.save(order);
    }
}
~~~

The caller creates the repository and passes it in:

~~~java
OrderRepository repository = new JpaOrderRepository(entityManager);
PlaceOrderService service = new PlaceOrderService(repository);
~~~

The dependency has been injected into the service. This example does not require Spring, Guice, or any other container. A factory or composition root can instantiate objects manually and pass them via constructors.

DI can take several forms:

| Form | How It Works | When Appropriate |
|---|---|---|
| Constructor injection | Dependencies are passed when constructing the object | Required dependencies; usually the default choice |
| Setter injection | Dependencies are assigned after the object is constructed | Optional or reconfigurable dependencies |
| Method injection | Dependencies are passed into a specific method | Needed only for one operation, or wanting explicit usage scope |
| Field injection | Container assigns directly to fields | Seen in frameworks, yet makes objects harder to instantiate independently and harder to test |

Constructor injection makes required dependencies explicit, allows fields to be declared final, and prevents objects from existing in a state missing dependencies. Setter injection can make sense for genuinely optional dependencies; do not use setters merely to dodge long constructors without revisiting the class's responsibilities. Field injection relies on a container to complete initialization, making object instantiation in unit tests or outside Spring more difficult.

DI speaks only to how dependencies are supplied. It does not say whether that dependency is an appropriate abstraction. If a constructor accepts a concrete infrastructure class, injecting it is still DI, yet the design may still violate the dependency inversion principle.

## 3. Dependency Inversion Principle: Inverting Design Dependency Direction

The **dependency inversion principle (DIP)** is a design principle with two main tenets:

1. High-level policy should not depend directly on low-level details. Both should depend on abstractions.
2. Abstractions should not depend on details; details should depend on abstractions.

In the ordering example, the application layer holds use case orchestration policy. JPA, JDBC, or a specific storage service are technical details. If PlaceOrderService imports JpaOrderRepository, changing persistence technology can force changes in the application layer.

Source-code dependency direction can be inverted by having the application layer define an interface describing the capability it needs:

~~~java
// application/port/OrderRepository.java
public interface OrderRepository {
    void save(Order order);
}

// application/PlaceOrderService.java
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void place(Order order) {
        orders.save(order);
    }
}

// infrastructure/persistence/JpaOrderRepository.java
public class JpaOrderRepository implements OrderRepository {
    private final EntityManager entityManager;

    public JpaOrderRepository(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    public void save(Order order) {
        entityManager.persist(OrderEntity.from(order));
    }
}
~~~

PlaceOrderService knows only OrderRepository. JpaOrderRepository depends on the interface to implement the contract. Source-code dependency direction has changed:

~~~mermaid
flowchart TB
    subgraph App["Application layer"]
        S["PlaceOrderService"]
        P["OrderRepository<br/>(abstraction / port)"]
        S --> P
    end
    subgraph Infra["Infrastructure layer"]
        J["JpaOrderRepository<br/>(implementation / adapter)"]
        DB["JPA / Database"]
        J --> DB
    end
    J -. "implements" .-> P
~~~

In the diagram, solid arrows represent usage references in source code; dashed lines represent interface implementation relationships. The application layer owns the contract because it defines the capability required to execute the use case. The infrastructure adapter depends on that contract to supply the capability with a concrete technology.

This is a common way to apply DIP in layered architecture or ports-and-adapters architecture. There is no rule that every interface must reside in the application layer. Abstraction ownership should follow responsibility: the side needing a capability and defining its semantics is usually best suited to own the contract. For a shared integration contract or another module boundary, placement may differ.

## 4. Why DI and DIP Are Not the Same Concept?

Consider two examples:

**Example A — Has DI but does not follow DIP**

~~~java
public class PlaceOrderService {
    private final JpaOrderRepository orders;

    public PlaceOrderService(JpaOrderRepository orders) {
        this.orders = orders;
    }
}
~~~

A JpaOrderRepository object is passed from outside via constructor, so the dependency is injected. However, the application layer still references the concrete JPA class directly. Instantiation uses DI, yet source-code dependency direction has not been inverted.

**Example B — Has DIP and uses DI**

~~~java
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }
}
~~~

The service depends on the OrderRepository abstraction and receives an implementation from outside. This example uses DI to supply the dependency and uses DIP to keep dependency direction pointing toward the abstraction.

The differences can be summarized as follows:

| Question | Dependency injection | Dependency inversion principle |
|---|---|---|
| What does it solve? | How does an object receive its dependencies? | Which direction should components depend on one another? |
| Focus | How objects are created and connected | Source-code dependency structure and abstraction ownership |
| Mandatory tooling | None; can pass manually or use a container | None; it is a design principle |
| Signs | Constructor, setter, method, or container supplies dependencies | High-level policy references abstractions; details implement abstractions |
| Can be used alone? | Yes, even when injecting concrete classes | Yes, does not strictly require a DI container |

A system can inject via constructors while still depending on concrete classes. Conversely, a system can place interfaces on the right side and keep proper dependency direction while creating implementations manually at the composition root. DI usually makes implementing DIP more convenient, yet DI by itself does not guarantee DIP.

## 5. Wiring Objects with Spring

In a Spring application, the container creates beans, manages lifecycles, and injects dependencies. The application layer does not need to call the container to look up repositories; it simply declares dependencies in constructors.

Example:

~~~java
public interface OrderRepository {
    void save(Order order);
}

@Service
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void place(Order order) {
        orders.save(order);
    }
}

@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepository(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public void save(Order order) {
        jpa.save(OrderEntity.from(order));
    }
}
~~~

When component scanning finds the beans, Spring instantiates JpaOrderRepository, instantiates PlaceOrderService, and passes the matching bean into the constructor. Choosing an implementation can rely on a single bean, qualifiers, or explicit configuration. If multiple beans implement OrderRepository without a selection rule, the application may fail to start due to an unresolved dependency.

For explicit configuration, `@Configuration` and `@Bean` can be used:

~~~java
@Configuration
public class OrderConfiguration {

    @Bean
    OrderRepository orderRepository(
            SpringDataOrderJpaRepository jpaRepository) {
        return new JpaOrderRepository(jpaRepository);
    }

    @Bean
    PlaceOrderService placeOrderService(OrderRepository orders) {
        return new PlaceOrderService(orders);
    }
}
~~~

This example illustrates composition via configuration. In a real application, choose component scanning or explicit bean declarations per project conventions; avoid declaring the same bean twice using both methods.

## 6. Composition Root: Where Wiring Decisions Are Made

The **composition root** is the point in the application responsible for creating and connecting components. This is typically near the application entry point or container configuration, such as Spring configuration classes and the main method. It knows the concrete implementations needed in the current environment.

A simple view:

~~~mermaid
flowchart TD
    MAIN["Application entry point / Spring configuration"]
    APP["PlaceOrderService"]
    PORT["OrderRepository abstraction"]
    ADAPTER["JpaOrderRepository"]
    TECH["EntityManager / Database"]
    MAIN -->|"wires beans"| APP
    MAIN -->|"selects implementation"| ADAPTER
    APP --> PORT
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> TECH
~~~

The composition root knows both abstractions and implementations because its job is connecting them. Business policy does not need to know how adapters are selected. When switching from JPA to JDBC, wiring or bean configuration can be changed without editing PlaceOrderService, provided the new implementation fulfills the contract.

In Spring, the container handles most wiring. Avoid having every service call ApplicationContext.getBean or inject ApplicationContext to look up beans by name. That pattern is often called a service locator: dependencies are hidden inside method bodies, making it harder for readers to see what a class needs and forcing unit tests to spin up a container or mock the lookup mechanism.

## 7. Dependency Direction and Runtime Call Flow

A common point of confusion is that source-code dependency direction can differ from runtime call direction.

In the repository example:

- At compile time, PlaceOrderService references the OrderRepository interface.
- JpaOrderRepository references and implements the OrderRepository interface.
- At runtime, PlaceOrderService invokes save on the injected object; the actual object may be JpaOrderRepository.

Thus, runtime calls can travel from the application layer to the infrastructure adapter, while the adapter's source-code dependency points toward the abstraction belonging to the application layer. This is the point of inverting dependencies in design. Do not use a runtime call diagram to immediately conclude that application-layer source code must import infrastructure classes.

~~~mermaid
sequenceDiagram
    participant C as OrderController
    participant A as PlaceOrderService
    participant J as JpaOrderRepository
    participant DB as Database
    C->>A: place(command)
    Note over A,J: Compile-time reference type is OrderRepository; runtime object is JpaOrderRepository
    A->>J: save(order) via OrderRepository interface
    J->>DB: Persist entity
    DB-->>J: Result
    J-->>A: Done
    A-->>C: Use case result
~~~

Sequence diagrams describe runtime calls. Package/module diagrams show which classes must reference which classes to compile. These two views complement each other but cannot replace one another.

## 8. How Does DI Help Independent Testing?

When a service receives dependencies through its constructor, tests can pass a fake or mock without creating a database or starting Spring:

~~~java
class InMemoryOrderRepository implements OrderRepository {
    private final Map<UUID, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    Optional<Order> findById(UUID id) {
        return Optional.ofNullable(stored.get(id));
    }
}

class PlaceOrderServiceTest {
    @Test
    void savesOrderThroughRepositoryContract() {
        var repository = new InMemoryOrderRepository();
        var service = new PlaceOrderService(repository);
        var order = Order.sample();

        service.place(order);

        assertTrue(repository.findById(order.id()).isPresent());
    }
}
~~~

The example uses a fake repository to illustrate swapping implementations. This unit test verifies the service uses the contract; it does not prove the JPA adapter writes data properly. Separate persistence integration tests are needed to verify mappings and database behavior.

DI also makes required dependencies explicit. If a service needs a repository, clock, and notification gateway, the constructor exposes those requirements. If the dependency list grows too large, that may signal the class is taking on too many responsibilities or needs a better abstraction. Avoid bundling all dependencies into a ServiceContext or ApplicationContext just to shorten constructors; that hides relationships rather than resolving them.

## 9. Common Mistakes When Applying DI and DIP

- **Injecting concrete implementations:** constructor injection is present, yet the application layer still references JpaOrderRepository. Identify the contract the use case needs and depend on an appropriate abstraction.
- **Creating interfaces for every class:** interfaces do not automatically improve design. Create abstractions only when they express boundaries, substitutability, contracts, or policies needing stability.
- **Placing abstractions on the wrong side:** if an interface merely reflects a framework API or database schema, the application layer remains governed by low-level details. Let contracts express the consumer's needs.
- **Using a service locator:** looking up dependencies inside methods hides dependencies. Prefer explicit dependency declaration through constructors.
- **Field injection for required dependencies:** objects can exist before fields are injected and are hard to construct standalone. Constructor injection is generally preferable.
- **Having multiple implementations without configuring selection:** Spring cannot tell which bean to inject. Use qualifiers, primary markers, or explicit context-based configuration.
- **Dependency cycles:** A needing B and B needing A in constructors can prevent the container from creating beans. Revisit responsibilities, split contracts, or adjust collaboration flow instead of merely masking cycles with dynamic lookups.
- **Confusing DI with DIP:** having a container does not mean the architecture has inverted dependencies. Inspect imported types and the module graph.

## 10. Weighing Adoption Level

DI is a useful technique when a component must collaborate with other objects and creating implementations belongs to the composer. DIP is useful when high-level policy must stay stable against changes in low-level details. Both concepts support each other, yet neither requires every class to have an interface or every application to use a container.

For a small program, dependencies can be passed manually in main or a factory. For a Spring application, the container helps manage bean creation and wire implementations. For a system with multiple adapters or needing independent technology changes, abstractions at the right boundaries keep dependency directions clear. The cost of interfaces, configuration, and mapping must also be weighed; add them only when they protect a meaningful contract or boundary.

When examining a class in a layered system, ask yourself: which capability does this class need, where are dependencies supplied, are referenced types abstractions or concrete details, who is responsible for wiring implementations, and can implementations be swapped in tests without altering business policy? Answering these questions helps clearly distinguish the DI technique from the DIP principle and apply them in the right places.
