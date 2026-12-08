# Distinguishing Abstract Interfaces and Concrete Components

In the **MODEL_VIEW_CONTROLLER** module, MVC organizes a web application into Model, View, and Controller responsibilities: managing state and business logic, presenting information, and receiving interactions. When these responsibilities collaborate, they need clear exchange boundaries. One side can describe what it needs through an **abstract interface**; the other side supplies a **concrete component** that fulfills that contract.

Distinguishing these two concepts helps us design parts with minimal coupling to implementation details. A Controller can call a use case without knowing whether data is stored via JPA or another database management system. A View can receive a stable data contract without knowing where the Model fetched the data from. Consequently, teams can more easily swap technologies, replace components, and test parts independently.

## 1. What Is an Abstract Interface?

An abstract interface describes **what capability a component provides and under what data-exchange conditions**, without forcing the consumer to know how that capability is implemented. It serves as a contract between the requester and the provider.

In Java, the **interface** keyword is the common way to express a contract at the type level:

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
~~~

The contract above tells the caller it can save an order and find an order by ID. It does not say whether data is stored in PostgreSQL, MongoDB, memory, or an external service. The caller only relies on the published operations.

The concept of abstraction is broader than the Java **interface** keyword. A contract can be expressed by:

- An interface or abstract class in source code.
- Input and output data types such as request DTO, command, response DTO, or view model.
- An HTTP API with specified endpoints, methods, request/response structures, and error codes.
- Structured events or messages exchanged between components.
- A protocol or calling convention between two components.

Not every DTO is a Java interface. A DTO is a data contract: it specifies the information transmitted. A Java interface typically describes operations an object can provide. These two forms can complement each other.

A good contract clearly states the meaning of operations, input data, results, possible errors, and preconditions/guarantees the consumer may rely on. Merely declaring method names without defining semantics is not enough for safe collaboration.

## 2. What Is a Concrete Component?

A concrete component is the code or service that actually performs the work. It delivers behavior according to a defined contract while using technical details such as databases, frameworks, template engines, file systems, or HTTP clients.

For example, a class can implement the order persistence contract:

~~~java
public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository dataRepository;

    public JpaOrderRepository(SpringDataOrderRepository dataRepository) {
        this.dataRepository = dataRepository;
    }

    @Override
    public void save(Order order) {
        dataRepository.save(OrderEntity.from(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return dataRepository.findById(id.value())
                .map(OrderEntity::toDomain);
    }
}
~~~

**JpaOrderRepository** is a concrete implementation. It converts domain objects into persistence entities and uses a Spring Data repository. Callers interacting through **OrderRepository** do not need to know those details.

One contract can have one or more concrete implementations. For instance, an application might use **JpaOrderRepository** in production and **InMemoryOrderRepository** in tests. Implementations can differ technologically yet must preserve the same contract semantics.

## 3. Comparing the Two Concepts

| Aspect | Abstract interface | Concrete component |
| --- | --- | --- |
| Answers the question | What capability needs to be provided? | How is that capability carried out? |
| Content | Contract, operations, data types, semantics | Algorithms, queries, framework calls, actual execution |
| Dependencies | Strives to remain stable against implementation changes | May depend on technologies or infrastructure |
| Changes | Changes when requirements or contracts change | Changes when implementation details or technologies change |
| Examples | OrderRepository, PlaceOrderUseCase, OrderPageData | JpaOrderRepository, PlaceOrderService, Thymeleaf template |

These two concepts are not mutually exclusive kinds of components. A concrete class can provide multiple interfaces; an interface can be implemented by multiple classes. A class can also be a concrete MVC component while depending on other abstract contracts.

## 4. Distinguishing Them in Each Part of MVC

Model, View, and Controller are first and foremost **architectural roles**, not mandatory names of three Java interfaces. When designing an application, we identify contracts at boundaries requiring isolation and select concrete components to fulfill them.

### Model and Business Contracts

The Model holds data and rules with business meaning. Domain classes such as **Order** or **Product** are usually concrete classes expressing state and behavior. When business logic must be decoupled from storage, we define a repository or use-case contract.

- The **OrderRepository** contract describes operations to save and retrieve orders.
- The **JpaOrderRepository** implementation uses JPA to access the database.
- The **InMemoryOrderRepository** implementation keeps data in memory for testing or suitable scenarios.
- The **PlaceOrderUseCase** contract describes the order placement action.
- The **PlaceOrderService** implementation coordinates the rules and operations needed to place an order.

Do not confuse the Model with an interface. A domain object can be a concrete class because it directly holds state and rules. Creating an interface for every entity does not automatically make a business model better.

### Controller and Use-Case Contracts

The Controller is where HTTP requests are received. A Controller is typically a concrete class tied to a web framework, routes, and HTTP methods. To avoid coupling to a specific business service implementation, the Controller can invoke through a use-case contract.

For example, the Controller only needs to know that it can call **PlaceOrderUseCase** with an order command and receive an order ID back. It does not need to know whether the service uses JPA, sends messages, or calls an external system.

### View and Presentation Contracts

The View is the data presentation role. The contract at this boundary is usually a view model or response DTO specifying the exact fields to display. A Thymeleaf template, JSP, or client-side UI component is a concrete presentation implementation.

For example, **OrderPageData** can provide the order number, status label, and formatted total. The template receives those fields to render HTML. The template does not need to know where the total was computed or which table stores the data.

A template does not necessarily implement a Java interface. In many frameworks, the presentation contract is expressed via view names, model attributes, or JSON structures. Consider each framework's specific mechanism instead of forcing the same interface form onto every View.

## 5. Example: Controller Depends on Contract, Service Executes Business Logic

Suppose the application has an order creation feature. We define the use-case contract:

~~~java
public interface PlaceOrderUseCase {
    OrderId execute(PlaceOrderCommand command);
}
~~~

The input command is a data contract:

~~~java
public record PlaceOrderCommand(
        CustomerId customerId,
        List<OrderLineCommand> lines
) {}
~~~

A concrete service implements the contract and uses the Model and repository:

~~~java
public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public OrderId execute(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());
        order.validateForPlacement();
        orders.save(order);
        return order.id();
    }
}
~~~

The Controller receives the form, converts data into a command, and calls the contract:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public String create(@Valid @ModelAttribute OrderForm form,
                         BindingResult errors) {
        if (errors.hasErrors()) {
            return "orders/new";
        }

        OrderId id = placeOrder.execute(form.toCommand());
        return "redirect:/orders/" + id.value();
    }
}
~~~

In this example:

- **PlaceOrderUseCase** is the abstract contract that the Controller requires.
- **PlaceOrderService** is the concrete implementation executing the use case.
- **OrderRepository** is the storage contract required by the service.
- **JpaOrderRepository** can be a concrete implementation using JPA.
- **OrderForm** is data received from the form; it is converted to a command before entering the use case.
- **OrderController** is a concrete web component; it receives HTTP requests and selects a redirect response.

The key point is that the Controller does not call a JPA class directly or execute order creation rules itself. The contract clarifies what the Controller needs; the concrete service handles executing the business logic.

## 6. Dependency Relationships and Execution Flow

When reading architecture diagrams, distinguish **source-code dependency direction** from **runtime call flow**. The Controller compiles against the **PlaceOrderUseCase** type. When the application starts, the dependency injector can provide a **PlaceOrderService** instance to the Controller. When a user sends a request, the Controller invokes the method on that concrete instance.

~~~mermaid
classDiagram
    class OrderController {
        -PlaceOrderUseCase placeOrder
        +create(OrderForm form) String
    }
    class PlaceOrderUseCase {
        <<interface>>
        +execute(PlaceOrderCommand) OrderId
    }
    class PlaceOrderService {
        -OrderRepository orders
        +execute(PlaceOrderCommand) OrderId
    }
    class OrderRepository {
        <<interface>>
        +save(Order order)
    }
    class JpaOrderRepository {
        +save(Order order)
    }
    OrderController --> PlaceOrderUseCase : depends on
    PlaceOrderService ..|> PlaceOrderUseCase : implements
    PlaceOrderService --> OrderRepository : depends on
    JpaOrderRepository ..|> OrderRepository : implements
~~~

In the class diagram, dashed arrows with hollow triangles denote interface implementation. Dependency arrows show which contract a class uses. At runtime, calls travel through the configured concrete objects:

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as OrderController
    participant U as PlaceOrderService
    participant R as JpaOrderRepository
    participant DB as Database
    User->>C: POST /orders
    C->>U: execute(command)
    U->>U: Create and validate Order
    U->>R: save(order)
    R->>DB: INSERT / UPDATE
    DB-->>R: Save result
    R-->>U: Done
    U-->>C: OrderId
    C-->>User: Redirect to order page
~~~

The sequence diagram describes one concrete execution. If the JPA repository is swapped for an in-memory repository, the Controller and use-case contract do not need to change, provided the new implementation satisfies the contract.

## 7. How Are Concrete Components Selected?

The application needs a mechanism to bind contracts to implementations. The common way is **dependency injection**: the consuming component declares the contract type in its constructor; application configuration or the framework supplies the appropriate implementation object.

With Spring, an implementation class can be registered as a bean:

~~~java
@Service
public final class PlaceOrderService implements PlaceOrderUseCase {
    // Constructor and business logic
}
~~~

If only one matching bean exists, Spring can inject that bean into the Controller's constructor. When multiple implementations exist, configuration must explicitly identify which bean is selected, for instance via qualifiers or conditional configuration. Do not rely on implicit selection when multiple implementations carry different meanings.

Dependency injection can also be performed manually in the application's composition root:

~~~java
OrderRepository repository = new JpaOrderRepository(dataRepository);
PlaceOrderUseCase useCase = new PlaceOrderService(repository);
OrderController controller = new OrderController(useCase);
~~~

This example shows that the application startup site knows the concrete classes and wires them together. Business classes can still depend solely on contracts.

## 8. Benefits and Limitations

Using abstract contracts at appropriate boundaries provides several benefits:

- **Reduced coupling to technology.** The Controller does not need to know details of JPA, SQL, or service providers.
- **Easier implementation replacement.** Different adapters can be used when switching databases, API integrations, or runtime environments.
- **Easier testing.** Real dependencies can be replaced with fakes or stubs to verify the behavior of the component under test.
- **Clearer responsibilities.** Contracts state what a component requires and provides, making code easier to read and work easier to divide.
- **Preserved data boundaries.** DTOs and view models restrict information crossing each boundary, reducing the risk of exposing internal structure.

However, every interface also introduces another contract to maintain. If a class has only one stable implementation, no boundary needing protection, and no requirement for swapping or isolated testing, creating a separate interface may merely lengthen the codebase. Premature abstraction easily produces pass-through layers, generic names, and contracts that do not reflect real needs.

Do not create an interface solely because a class has a **Service**, **Controller**, or **Repository** suffix. Create a contract when there is a meaningful boundary: the consumer needs a stable capability, while the way that capability is provided may change or needs isolation.

## 9. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Controller depends directly on concrete persistence class | Changing storage technology can force Controller edits | Place a contract at the appropriate boundary and have a concrete adapter implement it |
| Interface exposes framework or ORM types | Contract is locked to a single technology | Use meaningful types at the boundary and convert inside the adapter |
| Creating interfaces for every class without needing separation | Increases type count and maintenance overhead | Only abstract boundaries that have a clear justification |
| Multiple implementations without selection rules | Application may inject the wrong component or fail startup | Explicitly configure beans, qualifiers, or factories |
| Implementations of the same interface have conflicting semantics | Callers cannot rely on the contract | Specify semantics, errors, and conditions; test every implementation against the same contract |
| Putting business rules into technical adapters | Business logic may be bypassed when call paths change | Place rules in Model or use case; keep adapters focused on translation and communication |

An interface is only useful when implementations are substitutable according to caller expectations. If one implementation silently ignores a save operation, returns results violating convention, or uses semantically different error handling, it fails to fulfill the contract even if it compiles cleanly.

## 10. Testing Contracts and Implementations

Tests can be written at multiple levels:

- **Testing consumers of a contract:** pass a fake or mock into the Controller/use case to verify calls, data, and responses are handled properly.
- **Testing concrete implementations:** verify the JPA adapter saves and reads data accurately, maps entities to domain objects correctly, and handles not-found cases.
- **Shared contract tests:** run the same suite of scenarios across implementations of an interface. For example, both an in-memory repository and a JPA repository must uphold the same conventions for saving, finding, and returning results.
- **Integration tests:** initialize real configuration to verify the framework wires Controller, use case, repository, and View correctly.

Example of a simple fake repository:

~~~java
public final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }
}
~~~

This fake supports testing use cases without starting a database. When used in tests, it must still adhere to the same **OrderRepository** semantics that the real implementation must satisfy.

## 11. How to Decide Whether an Abstract Interface Is Needed

Before creating an interface or adapter class, answer these questions:

1. What capability does the consuming component need? Write the contract in business or use-case language.
2. Are there technical details that must be kept outside the consuming component? If yes, place a boundary where those details begin.
3. Is there a likelihood of needing multiple implementations, changing technologies, or swapping in tests? If yes, an abstract contract can add value.
4. Can all implementations adhere to the same semantics and conditions? If not, they may actually represent different contracts.
5. Is the contract leaking framework, ORM, or storage types? If yes, consider converting data at the adapter.
6. Is the cost of maintaining the interface proportionate to the benefit of the boundary? If not, a concrete class with a clear constructor may suffice.

In MVC, you can start by identifying where the Controller communicates with use cases, where use cases communicate with storage or external services, and where data is handed to Views. Then create contracts only for boundaries likely to change or needing independent testing.

## Conclusion

An abstract interface describes a contract that consumers can rely on; a concrete component supplies the implementation of that contract. In MVC, the Controller can invoke use cases via interfaces, the Model can use repository contracts to decouple business logic from storage, and the View receives presentation data via DTOs or view models. When abstractions sit at the right boundaries and every implementation honors the same semantics, the application becomes easier to evolve, test, and grow piece by piece.
