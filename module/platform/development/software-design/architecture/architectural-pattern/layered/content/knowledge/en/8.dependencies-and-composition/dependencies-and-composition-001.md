# Distinguishing Source-Code Dependencies, Runtime Calls, and Data Flow

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning Software Organization with Layered Architecture**, in the chapter **Dependency Organization and Application Composition**. When analyzing a layered application, three questions must be separated: which source code needs to know about which source code to compile; at runtime, which component calls which component; and where data travels during processing. These three directions are related, yet not identical. Drawing them as separate diagrams helps avoid confusion when designing layers, dependency injection, and processing flows.

## 1. Three Directions Answer Three Different Questions

### Source-Code Dependency

A **source-code dependency** is the relationship between modules, packages, or types that source code needs to know about in order to compile. A class depends on types used in fields, constructor parameters, method signatures, import statements, superclasses, or interfaces that it implements. If a service declares a field of type **OrderRepository**, the service source code needs to know the definition of **OrderRepository**.

Arrows in a dependency graph typically point from the consumer to the used element: **A → B** means source code A needs B. This direction can be verified through imports, type declarations, module descriptors, and build configurations.

### Runtime Call

The **runtime call direction** describes the control flow when the program executes a scenario. Arrows go from caller to callee: the controller calls the use case, the service calls the repository, and the adapter calls the persistence library. Call stacks, breakpoints, traces, and sequence diagrams help observe this direction.

When a call is made through an interface or abstract class, the reference type in source code may differ from the actual class receiving the call. Java's polymorphism mechanism dispatches the method to the object's implementation at runtime.

### Data Flow

**Data flow** describes where values are created, handed off, transformed, or stored. Input data may go from an HTTP request into a request DTO, be mapped into a command, and then into domain objects and persistence entities. Results may travel in the opposite direction: from domain/application back to a response. Data may also be emitted via messages or events without a direct synchronous call between producer and consumer.

Data flow arrows should be understood as **values moving from source to destination**, not method calls. The type of data should be labeled clearly on arrows so readers know whether it is a command, entity, event, response, or storage record.

| Perspective | Question | Arrow Direction | Evidence |
|---|---|---|---|
| Source-code dependency | Which types or modules does A need to know? | Type consumer → type definition | Imports, fields, parameters, implements, module dependencies |
| Runtime call | Who calls whom during an execution? | Caller → actual callee | Call stack, trace, breakpoints, sequence diagram |
| Data flow | Where do values travel from and to? | Data source → receiver or store | DTO mapping, parameters, return values, messages, persistence mapping |

Do not use a single unlabeled diagram to represent all three arrow types. The same pair of components may have different call directions and data directions, or there may be no direct source-code dependency on the running implementation.

## 2. Running Example: Creating an Order in Spring

Suppose an application receives a request to create an order. One way to organize it may include:

- **Presentation:** **OrderController** receives the HTTP request, validates the input structure, and converts the request DTO into a command.
- **Application:** **CreateOrderService** orchestrates the use case, loads required data, invokes domain behavior, and persists the result.
- **Domain:** **Order** and related types enforce rules such as positive quantities and valid order states.
- **Infrastructure / Data access:** **JpaOrderRepository** implements the persistence contract using Spring Data JPA.

This is an illustrative division of responsibilities, not a rule that every application must have exactly four layers or must use DDD. A small system may combine packages or classes; what must be preserved is that boundaries and dependency rules remain easy to understand.

### Dependency Graph: Which Types Must Source Code Know?

Application defines the use case and repository contracts it needs:

~~~java
public interface CreateOrderUseCase {
    CreateOrderResult handle(CreateOrderCommand command);
}

public interface OrderRepository {
    OrderId save(Order order);
}

public record CreateOrderCommand(
        String customerId,
        List<CreateOrderLine> lines
) {}

public record CreateOrderLine(String productId, int quantity) {}

public record CreateOrderResult(String orderId) {}
~~~

The service implements the use case and uses the repository through its interface:

~~~java
public class CreateOrderService implements CreateOrderUseCase {
    private final OrderRepository orders;

    public CreateOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public CreateOrderResult handle(CreateOrderCommand command) {
        CustomerId customerId = new CustomerId(command.customerId());
        List<OrderLine> lines = command.lines().stream()
                .map(line -> OrderLine.of(
                        new ProductId(line.productId()), line.quantity()))
                .toList();
        Order order = Order.place(customerId, lines);
        OrderId id = orders.save(order);
        return new CreateOrderResult(id.value());
    }
}
~~~

In the example, **CreateOrderCommand** is an application input type, while **OrderLine** and **ProductId** are domain types. The **OrderLine.of** and **Order.place** methods are assumed to enforce their respective invariants. Through this mapping step, raw request data does not become the storage model or domain rules.

The persistence adapter implements the contract:

~~~java
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepository(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public OrderId save(Order order) {
        OrderEntity entity = OrderEntity.from(order);
        OrderEntity saved = jpa.save(entity);
        return new OrderId(saved.getId());
    }
}
~~~

The source-code dependency direction can be depicted as follows:

~~~mermaid
flowchart TD
    C[OrderController] -->|uses| U[CreateOrderUseCase]
    S[CreateOrderService] -->|implements| U
    S -->|uses| R[OrderRepository]
    A[JpaOrderRepository] -->|implements| R
    A -->|uses| J[SpringDataOrderJpaRepository]
    J --> L[Spring Data JPA]
~~~

An arrow means the source code at the tail needs to know the contract or API at the head. **JpaOrderRepository** must know **OrderRepository** to implement that interface. **CreateOrderService** only needs to know the **OrderRepository** interface; it does not need to import **JpaOrderRepository**. This is one way of applying dependency inversion: application defines abstractions according to use case needs, and infrastructure provides implementations.

### Runtime Call Flow: Which Object Actually Receives the Call?

When the application runs, Spring creates beans and injects appropriate implementations. The control flow of a request may be:

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as OrderController
    participant S as CreateOrderService
    participant A as JpaOrderRepository
    participant J as Spring Data JPA
    participant DB as Database

    User->>C: POST /orders
    C->>S: handle(command)
    S->>A: save(order)
    A->>J: save(entity)
    J->>DB: INSERT or UPDATE
    DB-->>J: Save result
    J-->>A: Saved entity
    A-->>S: OrderId
    S-->>C: CreateOrderResult
    C-->>User: HTTP 201 Created
~~~

At runtime, **CreateOrderService** calls the **JpaOrderRepository** object through a reference of type **OrderRepository**. Therefore:

- The service's source-code dependency points toward the **OrderRepository** interface.
- The runtime call from the service is dispatched to the **JpaOrderRepository** object.
- The adapter then calls the Spring Data JPA API.

The first two arrows describe two different relationships. One cannot look at a dependency graph and conclude the exact runtime implementation without knowing the bean configuration. Conversely, inspecting a call stack tells which object received a call in a particular run, but does not by itself describe the module's complete source-code dependency rules.

## 3. Data Flow: How Values Move and Transform

In the same use case, input data and results may follow these steps:

~~~mermaid
flowchart TD
    H[HTTP JSON request] -->|deserialize| DTO[CreateOrderRequest]
    DTO -->|map| CMD[CreateOrderCommand]
    CMD -->|input values| S[CreateOrderService]
    S -->|create| D[Order domain object]
    D -->|map| E[OrderEntity]
    E -->|persist| DB[(Database row)]
    DB -->|generated identifier| A[JpaOrderRepository]
    A -->|OrderId| S
    S -->|CreateOrderResult| C[OrderController]
    C -->|serialize| R[HTTP response]
~~~

Here, the arrows show data being transferred or transformed:

1. JSON is deserialized by the framework into **CreateOrderRequest**.
2. The controller maps the request DTO into **CreateOrderCommand**, which is the use case input data.
3. Application uses the command to ask the domain to create an **Order**.
4. The adapter converts **Order** into **OrderEntity** suitable for the persistence model.
5. The database persists the entity and may generate an identifier.
6. The identifier is passed back through the repository and application as **CreateOrderResult**.
7. The controller maps the result into an HTTP response.

At the call step **orders.save(order)**, control flow goes from service to adapter; simultaneously, the **order** value is passed from service to adapter. When the adapter returns **OrderId**, the call finishes and the result data travels back. These two flows often appear together in synchronous calls, yet remain two separate concepts.

Not all data needs to pass through every layer. The controller does not necessarily pass the raw HTTP request into application; the adapter should not pass JPA entities into domain; the response does not have to be a copy of the entity. Each boundary should have data types suited to its responsibility.

## 4. Application Composition: Where Dependencies Are Wired to Implementations?

**Composition** is the act of creating and wiring required objects into a runnable object graph. The **composition root** is the place where that graph is configured or instantiated. In a Spring application, the container usually serves this role: it creates beans, manages lifecycles, and injects dependencies via constructors.

Example of explicit configuration:

~~~java
@Configuration
public class OrderPersistenceConfiguration {
    @Bean
    OrderRepository orderRepository(SpringDataOrderJpaRepository jpa) {
        return new JpaOrderRepository(jpa);
    }
}
~~~

The service receives the interface via its constructor:

~~~java
@Service
public class CreateOrderService implements CreateOrderUseCase {
    private final OrderRepository orders;

    public CreateOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    // handle(...) as in the example above
}
~~~

At startup, Spring finds the **OrderRepository** bean, invokes the factory method to create **JpaOrderRepository**, and passes that object into the service's constructor. The composition root is the place that knows both the interface and the concrete implementation. The service still only needs to know the interface.

Constructor injection makes a class's dependencies explicit, facilitates testing with fakes or mocks, and prevents objects from existing in a state missing dependencies. Dependency injection does not eliminate dependencies; it ensures that supplying dependencies is managed at the composition site. If multiple implementations match, one must be selected explicitly via **@Qualifier**, **@Primary**, profiles, or conditional configuration. Configuration must guarantee each use case receives the right implementation for the running environment.

In projects using component scanning, **@Component**, **@Repository**, and **@Service** can reduce the amount of explicit configuration. Whichever approach is used, the team still needs to know which beans are created, which dependencies are injected, and which configuration selects implementations. For non-Spring applications, the composition root may be the initialization code in **main**, a factory, or a bootstrap module.

## 5. When the Three Directions Differ

Consider a service declaring:

~~~java
private final OrderRepository orders;
~~~

and calling:

~~~java
orders.save(order);
~~~

Here we can identify:

- **Source-code dependency:** **CreateOrderService** needs the **OrderRepository** type.
- **Runtime call:** the actual referenced object may be **JpaOrderRepository**.
- **Data flow:** the **Order** object travels from service to adapter; **OrderId** travels from adapter back to service.

If the JPA adapter is replaced with another storage adapter, the service's source-code dependency does not need to change as long as the interface and contract remain unchanged. The object receiving the runtime call will change according to composition. Data is still passed according to the **save** contract, even though how the adapter transforms and stores the data may differ.

In an asynchronous flow, the three directions are even easier to distinguish. For instance, a service writes an event to an outbox; a worker reads the event and sends a message to a broker; a consumer receives the message later. The event publisher does not necessarily call the consumer directly. A source-code dependency between the two applications may not exist, nor is there a direct runtime call between them, yet event data still moves through the broker. In that case, the event schema and message contract are the data boundaries that must be managed.

## 6. How to Inspect Each Direction in a Project

### Inspecting Source-Code Dependencies

1. Check imports, fields, constructor parameters, method signatures, **extends**, and **implements**.
2. Check which build modules declare dependencies on which modules.
3. Compare those relationships against layer rules. For example, does domain import Spring Data or web frameworks; does application import concrete adapters?
4. ArchUnit or build rules can be used to automatically verify that packages/modules do not depend in the wrong direction.

### Inspecting Runtime Calls

1. Start from an entry point such as a controller, message listener, or scheduled job.
2. Use breakpoints, call stacks, or distributed traces to follow control flow.
3. When a call goes through an interface, inspect the actual class of the receiving object.
4. Also look at framework proxies, transaction interceptors, and asynchronous calls if they appear in the flow.

### Inspecting Data Flow

1. Identify data sources: requests, databases, caches, messages, or external systems.
2. Trace deserialization, mapping, validation, unit conversions, and persistence steps.
3. Note data types crossing each boundary: DTO, command, domain object, persistence entity, event, or response.
4. Check sensitive data, stale data, and metadata that must be preserved for tracing.

These three checks complement one another. An architecture test can detect wrong-layer imports but does not prove the runtime flow selects the right bean. An integration test can prove Spring wires beans and persistence works, but does not by itself prove data is transformed with the right semantics. Choose evidence corresponding to the question.

## 7. Common Misconceptions

- **Using one arrow for all three diagram types.** Name diagrams and label arrows as **depends on**, **calls**, or **data**.
- **Assuming an interface is the executing object.** An interface is the type the caller knows; the runtime object is an instance of the supplied implementation.
- **Assuming dependency injection removes dependencies.** A class still depends on the types in its constructor; the container only handles supplying the objects.
- **Assuming data always moves in the same direction as calls.** Parameters usually flow from caller to callee and results usually return to the caller; events can travel via a broker without a direct call.
- **Putting every data shape into a single model.** HTTP DTOs, domain objects, and JPA entities have different lifecycles, purposes, and constraints.
- **Inferring the runtime graph solely from the source graph.** You must examine composition and environment configuration to know which implementation is actually wired.
- **Mechanically inverting every dependency.** Dependency direction should follow system boundaries and change goals; an abstraction is only useful when it expresses a meaningful contract.

## 8. Design and Review Checklist

When reviewing a processing flow, ask yourself:

- Which types or modules do each layer's source-code dependencies point toward?
- Which abstraction does the caller invoke through, and where is the runtime implementation chosen?
- At which boundaries are input data, domain data, persistence models, and responses transformed?
- Are any framework adapters or DTOs leaking into layers that should not know about them?
- Does the composition root wire all necessary and correct dependencies for the current environment?
- Is there a way to independently verify the dependency graph, runtime call flow, and data flow?
- If an external implementation or protocol changes, which parts of the application need to change?

A layered design is easy to understand when the three directions are described and verified separately. The dependency graph tells what source code needs to know; the runtime call flow tells which components the program actually calls; data flow tells where values are transformed and stored. The composition root wires implementations so the system can run. Clearly distinguishing these three perspectives helps the team swap adapters, control layer boundaries, and trace data without confusing one relationship with another.
