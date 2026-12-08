# Organizing Abstraction Levels, Public Contracts, and Internal Details

In the **Layer Boundaries and Rules** chapter, this lesson focuses on how a layer exposes its capabilities for other layers to use. For the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is to organize software using layered architecture: each layer handles one kind of responsibility, provides an intentional surface for callers, and keeps implementation decisions inside its own boundary.

An architecture with many packages or many Java classes does not necessarily have good boundaries. Boundaries become clear only when callers know what they are allowed to ask for, understand the results and guarantees provided, yet do not have to know how the called layer stores data, which algorithms it chooses, or how it decomposes internal work. That is the relationship among **abstraction level**, **public contract**, and **internal details**.

After this lesson, you will be able to:

- Recognize when an API exposes the right level of abstraction or leaks details from a lower layer.
- Determine what belongs in the contract between two layers and what should be encapsulated internally.
- Design a processing flow example in a Java/Spring application so layers communicate through meaningful data types and operations.
- Evaluate contract changes, boundary testing strategies, and the cost of introducing too many abstraction layers.

## 1. What Is an Abstraction Level?

An abstraction level describes a component by **its purpose and responsibility**, rather than by the detailed technical steps used to fulfill that purpose. In a layered application, the same request is expressed differently across layers:

| Position | Question the Layer Must Answer | Example Expression |
|---|---|---|
| Presentation | How do users or external systems send requests? | Receive HTTP `POST /orders`, read JSON, and return HTTP 201. |
| Application orchestration | What work does the use case need to coordinate? | Place an order, check conditions, save the order, and return the result. |
| Domain/Business | Which rules determine valid state? | An order can only be confirmed when ordering conditions are met. |
| Data access | Through what mechanism is data read and written? | Convert objects into records and perform database operations. |

These are common roles, not a rule that every system must have exactly four layers or put each role in a separate process. A small application may combine some responsibilities within the same module; a large system may split them further. What matters is that each boundary has a clear purpose and does not force the calling layer to understand how the called layer is implemented.

A method in the application layer should describe the use case, such as `placeOrder(command)`. If that method forces the presentation layer to open a JDBC connection itself, pick tables, build SQL statements, and invoke each business step manually, the abstraction level has been dragged too low. Conversely, a data access adapter should not receive an HTTP request or decide HTTP status codes; those are presentation-layer concepts.

### Maintaining a Consistent Abstraction Level

Within the same API, operations should speak about the same kind of intent. For example, an ordering interface might provide `execute(PlaceOrderCommand)`. If the same interface also exposes `openEntityManager()`, `buildInsertSql()`, or `setHttpStatus()`, it mixes use case intent with storage mechanics and presentation protocol.

Abstraction level does not mean every method must be huge or contain only a single statement. It means callers work with concepts suited to their own responsibility. A layer can use many classes and internal helper functions to fulfill a simple external contract.

## 2. A Layer's Public Contract

A public contract is the surface that a component deliberately exposes for other components to use. A contract answers at least four questions:

1. **What can be requested?** Operation names, purpose, and input preconditions.
2. **What must be provided?** Data types, required fields, validation rules, and the meaning of values.
3. **What is returned?** Success results, failure outcomes, or errors the caller can handle.
4. **What guarantees come with it?** Side effects, atomicity, consistency, time limits, or compatibility rules if relevant to the caller.

A good contract describes observable behavior. Writing a method signature alone is not enough if callers still have to guess whether the operation persists data, whether it can return null, which errors can occur, or whether calling it twice creates two orders.

For example, the application layer might publish an order-placement use case:

~~~java
import java.math.BigDecimal;
import java.util.List;

public interface PlaceOrder {
    OrderReceipt execute(PlaceOrderCommand command);
}

public record PlaceOrderCommand(
        String customerId,
        List<OrderLine> lines
) {
    public record OrderLine(String productId, int quantity) {}
}

public record OrderReceipt(
        String orderId,
        BigDecimal total
) {}
~~~

In this design, the caller knows it must supply order information and will receive an order ID and total amount. A real-world contract should also specify business conditions, error representations, and guarantees associated with creating the order. The types above are illustrative examples; a project may use DTO classes, result types, or another error mechanism fitting its conventions.

A contract does not have to be a Java `interface`. It can be a REST API, a `public` class permitted by a module, an event, or a documented set of operations. Interfaces are helpful when you need to decouple callers from implementation classes or swap implementations in tests. However, creating an interface for every single class without a boundary need increases the number of types to read and maintain.

### Architectural Contracts Are Not Synonymous with the `public` Keyword

In Java, `public` is a language-level access rule. An architectural contract is a decision about which components are allowed to depend on which parts and what is committed to be maintained. A `public` class might simply be an internal detail governed by package conventions, modules, or project documentation. Conversely, an HTTP API or event message can be a public contract between systems without any Java interface at all.

Therefore, when defining the public surface, consider package/module structure, exported packages if using the Java Platform Module System, source-code access rules, API documentation, and how other modules are permitted to reference types. Do not assume that every syntactically accessible member is a stable API.

## 3. Internal Details That Should Be Encapsulated

Internal details are decisions that can change without forcing callers to change how they use the contract. Depending on the layer, they may include:

- How a use case is broken into smaller steps, private methods, and helper classes.
- Algorithms, temporary data structures, caches, and performance optimizations.
- SQL queries, table/column names, ORM mappings, persistence entities, and connection configuration.
- Specific libraries, retry logic, logging, and transaction implementation details.
- How internal models are converted to and from DTOs or published data types.

Encapsulation does not mean hiding everything. Callers still need to know things that affect their behavior. For instance, if an operation can fail due to insufficient stock, that failure must be expressed through the contract so the presentation layer or a higher orchestration layer can respond appropriately. However, the caller does not need to know which SQL query checks inventory or which table holds the data.

### Avoiding Exposing the Storage Model

Suppose a controller returns a JPA entity object directly. Table structures, lazy/eager relationships, technical fields, and mapping rules can inadvertently become part of the HTTP API. A database change could break clients even when the business meaning has not changed. Moreover, serialization might trigger unexpected queries or expose fields not meant for users.

Boundaries can be preserved by converting data at the appropriate layer:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrder placeOrder;

    OrderController(PlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @RequestBody CreateOrderRequest request) {
        var command = new PlaceOrderCommand(
                request.customerId(), request.lines());
        var receipt = placeOrder.execute(command);
        var response = new OrderResponse(
                receipt.orderId(), receipt.total());
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
~~~

The controller understands HTTP requests/responses and translates them into the use case contract. The controller does not need to know whether the application service uses JPA, JDBC, or another storage system. `CreateOrderRequest` and `OrderResponse` are types for the presentation API; they can differ from the application layer's `PlaceOrderCommand` and `OrderReceipt` when the needs of the two boundaries diverge.

On the storage side, a contract can describe operations in the application's language:

~~~java
public interface OrderStore {
    void save(Order order);
}

@Repository
class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;

    JpaOrderStore(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(Order order) {
        repository.save(OrderEntity.from(order));
    }
}
~~~

This example illustrates an adapter converting the model used by the application into an entity managed by the ORM. The layer calling `OrderStore` does not need to know table names or the Spring Data repository. In a concrete design, the storage contract might belong to the application/domain module while the JPA adapter implements it; exact placement depends on the system's dependency rules. There is no need to force a single DDD model or one interface placement style across every project.

## 4. Communication Flow Through Contracts

An order placement flow in a Spring application can be organized as follows:

~~~mermaid
flowchart TD
    A[HTTP client] --> B[OrderController]
    B -->|PlaceOrderCommand| C[PlaceOrder contract]
    C --> D[DefaultPlaceOrder]
    D -->|OrderStore| H[OrderStore contract]
    H --> E[JpaOrderStore]
    E --> F[Spring Data / JPA]
    F --> G[(Database)]
    D -->|OrderReceipt| C
    C -->|OrderReceipt| B
    B -->|OrderResponse / HTTP 201| A
~~~

Each communication step should use the language of its corresponding boundary:

- The controller translates the HTTP protocol into a use case request and translates the result into an HTTP response.
- The application service coordinates the use case and invokes the necessary contracts.
- Domain components enforce business rules using concepts tailored to the problem domain.
- Data adapters convert between the application model and a specific storage mechanism.

In a classic layered application, an upper layer typically calls the published surface of a lower layer. When applying dependency inversion, the contract for a high-level policy can be placed in the higher-level module while a lower-level adapter implements it. These two organizations differ in where interfaces are declared, but both require clarity on who owns the contract, who is allowed to depend on it, and which details stay hidden inside.

A useful rule is **do not reach across another layer's boundary to manipulate internal details directly**. For example, a controller should not grab an `EntityManager` to update an order, or access a JPA repository directly just because it needs one field. If the use case needs that information, add an appropriate operation to the contract the controller uses, and let the owning layer perform it.

## 5. Practical Rules for Maintaining Boundaries

### Publish Intent, Not Mechanism

Operation names and data types should reflect what the caller wants to achieve. `findActiveOrders(customerId)` expresses an application-level need much better than `selectFromOrderWhereStatusEquals(...)`. The SQL query is a mechanism of the persistence adapter; it can change without changing the meaning of the use case.

### Keep Data Types at Their Proper Boundary

Do not put types that only make sense within one framework or layer into a broader contract if callers do not need them. For example, avoid returning `JpaRepository`, `EntityManager`, `HttpServletRequest`, or JPA entities across an application-layer contract. Use commands, results, DTOs, or domain types with more stable meaning. Nor is it necessary to create a brand-new DTO for every method if an existing type already expresses the contract accurately without leaking details.

### Define Results and Errors Clearly

Callers need to know which errors can occur and how to react. You can use semantically meaningful business exceptions, status-carrying result types, or another convention. The presentation layer can map business errors to HTTP 4xx; infrastructure errors can be handled according to system error policy. Do not force controllers to parse SQL error messages or ORM-specific exception names.

### Avoid Circular Dependencies

If layer A needs to call B and B also needs to call A directly, contracts and responsibilities may be misplaced. Revisit the orchestration flow, extract a shared policy into a proper location, or change how data is exchanged. Circular dependencies make testing, initialization, and independent layer changes harder.

### Do Not Expose Internal Details via Side Effects

An API may have a clean signature yet still leak details by mutating a mutable object the caller holds a reference to, depending on call ordering, requiring a transaction to already be open, or returning a stream tied to a closed connection. Conditions that affect the caller must be eliminated or documented explicitly in the contract.

### Change Contracts Deliberately

When modifying input types, return types, error semantics, or operation behavior, check all callers. Adding a required field, changing currency units, altering pagination, or changing the meaning of null can all be breaking changes even if the signature looks largely unchanged. For external APIs, consider versioning or transition periods; for internal modules, update consumers and contract tests together.

## 6. Testing Boundaries and Contracts

Tests should verify observable behavior across contracts. There is no need to test every private helper or force tests to know the internal class structure of implementations.

| Test Target | What to Verify | Example |
|---|---|---|
| Controller | Correct protocol and data mapping | Valid request creates the right command; use case result becomes the expected response and HTTP status. |
| Application service | Use case orchestration and rules | Valid order placement saves the order and returns a receipt; rule violations return errors per contract. |
| Data adapter | Contract is fulfilled accurately with storage technology | Saving and reading data back via JPA on a test database. |
| Integration test | Boundaries work together properly in the application | Request passes through controller, service, and adapter, producing the right result and persisted data. |

In unit tests for the application service, `OrderStore` can be replaced with a fake or mock to verify behavior without starting a database. In integration tests for `JpaOrderStore`, use an appropriate test database to verify mappings and queries. If multiple implementations must adhere to the same contract, a shared contract test suite can be run against each implementation.

A sign of good boundaries is being able to change storage mechanisms or refactor internal classes while most consumer tests remain intact. If renaming a column causes a large number of controller tests to fail, the presentation layer may be depending too deeply on storage details.

## 7. Examples of Abstraction Leaks and How to Fix Them

| Leaky Design | Consequence | How to Reorganize |
|---|---|---|
| Controller calls `JpaRepository` directly to complete a use case. | Rules and orchestration scatter; controller knows storage technology. | Controller calls a use case contract; application service coordinates data operations. |
| Application layer returns JPA entities to clients. | Storage schema and ORM relationships become part of the API. | Convert results into stable response types at the presentation boundary. |
| Contract requires callers to pass `HttpServletRequest` down to the business layer. | Business layer becomes tied to HTTP and hard to use in background jobs or other UIs. | Translate needed info into a protocol-independent command or data type. |
| Data adapter returns raw SQL errors to the controller. | Controller must understand database details. | Map errors in the layer owning their semantics and publish contract-level results/errors. |
| Every internal class gets an interface even with one consumer and no swap need. | Type count grows without making boundaries clearer. | Create contracts only where there are consumers, testing/substitution needs, or real module boundaries. |

Note that one class calling another class directly is not automatically wrong. The issue arises when a call crosses defined responsibilities, causing consumers to depend on volatile details or preventing the boundary from being expressed as a clear contract.

## 8. Balancing Encapsulation and Abstraction Cost

Separating contracts from implementations brings internal modifiability, independent testing, and limited blast radius. In return, the system may acquire extra interfaces, DTOs, mappers, adapters, and data conversion steps. If every simple call must travel through many classes just to forward parameters, the architecture becomes hard to follow.

Invest in a separate contract when there is at least one concrete reason: multiple consumers need the shared capability; the implementation layer is likely to change; a module boundary needs protection; adapters must be swapped in tests; or the contract has more stable semantics than implementation details. If a helper is only used inside one class, a private method may be good enough. If a module has a stable API with only one implementation, a clear contract can still be worthwhile; the number of implementations is not the sole criterion.

Do not equate logical layers with deployment tiers. Presentation, application, domain, and data layers can be packages/modules running inside a single Spring application. A system can also deploy multiple layers on separate servers, yet splitting processes does not automatically yield good contracts. Contracts should be designed at the architectural level before deciding deployment boundaries.

## 9. Design Self-Review

When reviewing a boundary between two layers, try answering these questions:

1. Does the consumer express its need using concepts from its own responsibility or details of the called layer?
2. Does the contract describe inputs, outputs, errors, and key guarantees clearly enough for consumers to use without reading implementation code?
3. If JPA is replaced with JDBC, a SQL query changes, or an internal algorithm is swapped, do consumers have to change? If so, is that dependency truly necessary?
4. Do exchanged data types carry framework, protocol, or storage structures the consumer does not need to know?
5. Are there calls skipping across a layer, circular dependencies, or direct accesses to internal details?
6. Does the contract deliver enough value to justify the extra interfaces, DTOs, and mappers?
7. Can behavior be tested through the contract without locking tests to internal class structure?

If the answers reveal that consumers must understand another layer's mechanics, revisit the contract and responsibility placement. If a contract is too broad, mixes unrelated operations, or forces consumers to depend on parts they do not use, split the public surface along real responsibility groups.

## Conclusion

A well-organized layer gives consumers a contract that expresses intent at the right level of abstraction while keeping implementation decisions inside its boundary. Make contractual behavior explicit, use data types suited to each boundary, prevent consumers from reaching across layers, and add abstraction layers only when they solve a real need. These rules keep layered software understandable, testable, and changeable piece by piece without dragging unrelated layers along.
