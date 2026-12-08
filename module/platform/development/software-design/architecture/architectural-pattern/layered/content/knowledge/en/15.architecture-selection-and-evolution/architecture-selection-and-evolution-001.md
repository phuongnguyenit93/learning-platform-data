# Distinguishing layered architecture from MVC in the presentation layer

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aiming to help learners organize software according to layered architecture. In the **Architecture Selection and Evolution** chapter, we distinguish two concepts that are often mistaken for competing alternatives: layered architecture organizes the responsibilities of the entire application, whereas Model–View–Controller (MVC) is a pattern for organizing interaction and presentation. An application can use layered architecture and implement its presentation layer with MVC at the same time.

## 1. Two concepts solving two different scopes

**Layered architecture** divides a system into groups of responsibilities and defines how they are allowed to depend on and call each other. A common organization includes Presentation, Application, Domain/Business, and Infrastructure/Data Access. The number and names of layers can vary by scale, framework, and needs; what matters is that responsibilities and dependency directions are clearly defined.

**MVC** divides responsibilities within an interaction flow into three roles:

- **Model:** the state and data that the interaction needs to display or modify. In an application, a model can be a domain model, a presentation model, or data prepared specifically for a screen; it is not always a JPA entity by default.
- **View:** how information is represented to the user, such as an HTML page, a template, a desktop UI, or a response representation.
- **Controller:** receives actions or requests, interprets input, coordinates model updates, and selects the appropriate view/response.

MVC primarily answers the question: *how are responsibilities divided among components in a presentation-layer interaction?* Layered architecture answers a broader question: *what responsibilities is the entire application divided into, and how do those parts depend on each other?*

Therefore, comparing them as mutually exclusive architectures leads to the wrong choice. MVC can be the internal organization inside the Presentation Layer of a layered system.

## 2. Visualizing the relationship between the two models

The following diagram illustrates a web application using MVC in the presentation layer and the layers behind it to handle use cases, business rules, and persistence:

```mermaid
flowchart TD
    subgraph L1[Presentation Layer — MVC]
        C[Controller]
        M[Presentation Model / View Data]
        V[View: HTML or JSON]
        C --> M
        M --> V
    end
    subgraph L2[Application Layer]
        U[Use Case / Application Service]
    end
    subgraph L3[Domain / Business Layer]
        D[Entity, Value Object, Domain Policy]
    end
    subgraph L4[Infrastructure / Data Access]
        R[Repository Adapter]
        DB[(Database)]
        R --> DB
    end
    C --> U
    U --> D
    U --> R
    R -. returns data .-> U
    U -. result .-> C
```

In this organization, the Controller belongs to the Presentation Layer. It receives the request, converts input into a command/query, invokes the use case, and transforms the result into a model for the view or a response DTO. The Application Service orchestrates the use case. The Domain protects business rules. The Repository adapter communicates with the database.

MVC does not require the Controller to contain business rules or access the database directly. If a Controller writes SQL itself, checks every policy itself, and mutates entities directly, the application may still carry the name MVC, but it has blurred the boundaries of layered architecture.

## 3. MVC in traditional web applications

In a web application that returns server-rendered HTML, the MVC flow can proceed as follows:

1. The user submits a form or selects an action.
2. The router dispatches the request to the appropriate Controller.
3. The Controller reads and validates input data at the protocol level, then invokes the required operation.
4. The Model is read or updated based on the processing result.
5. The Controller selects a View and supplies the data to display.
6. The View renders HTML to return to the browser.

For example, in Spring MVC, a controller can return a template name and place data into `Model`:

```java
@Controller
@RequestMapping("/orders")
class OrderPageController {
    private final GetOrderDetailsUseCase getOrderDetails;

    OrderPageController(GetOrderDetailsUseCase getOrderDetails) {
        this.getOrderDetails = getOrderDetails;
    }

    @GetMapping("/{id}")
    String detail(@PathVariable String id, Model model) {
        OrderDetails details = getOrderDetails.execute(new OrderId(id));
        model.addAttribute("order", details);
        return "orders/detail";
    }
}
```

In this example, `Model` is a Spring MVC object used to pass data to the view template. It is not synonymous with Domain Model. `OrderDetails` can be a DTO returned by the use case; the `orders/detail` template uses that DTO to render HTML.

The Controller does not need to know whether the query is executed with JPA or SQL. Nor should it decide policies such as whether a shipped order can be canceled. Those decisions belong to the use case or the domain model according to their proper semantics.

## 4. MVC in REST APIs and JSON responses

REST APIs typically do not return a server-rendered HTML template. Instead, the View can be understood as the representation of the resource, usually JSON or XML. The Controller still serves to receive the HTTP request and return a response according to the API contract.

```java
@RestController
@RequestMapping("/api/orders")
class OrderRestController {
    private final GetOrderDetailsUseCase getOrderDetails;

    OrderRestController(GetOrderDetailsUseCase getOrderDetails) {
        this.getOrderDetails = getOrderDetails;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderDetailsResponse> detail(@PathVariable String id) {
        OrderDetails details = getOrderDetails.execute(new OrderId(id));
        return ResponseEntity.ok(OrderDetailsResponse.from(details));
    }
}
```

`OrderDetailsResponse` is a response DTO created for the HTTP contract. It does not necessarily match a domain entity or JPA entity. In Spring MVC, `@RestController` works with the message conversion mechanism to serialize the result into JSON; thus there is no traditional HTML template, yet the responsibility of representing data externally still exists.

Do not infer that every REST API must have a class named `View`. View is the representation role in MVC; in an API, the response DTO and serializer can fulfill that role together. Class names and implementation details depend on the framework.

## 5. A Controller is not an Application Service

These two components may both be described as "orchestrating" in everyday conversation, but they orchestrate at two different scopes.

| Component | Primary responsibility | Examples |
|---|---|---|
| MVC Controller | Protocol/UI interaction: receive request, convert input, choose response or view | Read path variable, validate HTTP data types, return status code |
| Application Service / Use Case | Orchestrate an application action under a protocol-independent contract | Load order, invoke domain behavior, manage transaction, persist changes |
| Domain Model | Protect business rules and invariants | Disallow canceling a shipped order |
| Repository Adapter | Implement data retrieval/persistence using specific technology | Use Spring Data JPA to read and write entities |

A controller may receive requests over HTTP today, whereas tomorrow the same use case may be invoked from a message consumer or a background job. If the business workflow resides in an Application Service, different entry points can reuse it. If the workflow is placed inside the Controller, new entry points are easily forced to duplicate logic or call back into the controller.

The Controller can perform protocol-level input checks, such as required fields, date formats, or converting strings to IDs. The Application Service can validate use-case contract conditions such as authorization or command validity. Business rules such as valid state transitions should be protected in the domain model or the policy that owns the rule.

## 6. Distinguishing the different types of "Model" in MVC

The word *Model* often causes confusion because it can refer to several different kinds of data:

- **Domain Model:** business concepts, behavior, and invariants such as `Order`, `Money`, and `Customer`.
- **Persistence Model:** storage mapping classes, such as a JPA entity with `@Entity`, ORM relationships, and a version field.
- **View Model / Presentation Model:** data prepared for screen needs, such as `OrderDetailsViewModel` containing customer name, status label, and display lines.
- **Spring MVC `Model`:** an attribute container used by a controller to pass data to a view template.
- **Request/Response DTO:** data contracts received from or returned to an API; they can act as a presentation model, but are not automatically a domain model.

These models sometimes share a single class in small applications, but they should not be assumed identical by default. A Domain Model may contain behavior and rules that should not be exposed in JSON. A JPA entity may contain mapping details that should not become a UI contract. A View Model may contain formatted strings or screen-specific labels that the domain does not need to know about.

For example, the domain stores the state `OrderStatus.SHIPPED`. The View Model may provide `statusLabel = "Shipping"` and `canShowCancelButton = false`. The display label and whether to show the button are presentation data. Whether cancellation is actually valid must still be checked on the application/domain side; hiding a button is not a business safeguard.

## 7. Complete processing flow in a layered application using Spring MVC

Suppose a user submits a request to cancel an order. A flow with clear boundaries can look like this:

```mermaid
sequenceDiagram
    participant B as Browser / API Client
    participant C as MVC Controller
    participant A as CancelOrder Use Case
    participant D as Order Domain Model
    participant R as Repository Port / Adapter
    participant DB as Database
    B->>C: POST /api/orders/42/cancel
    C->>C: Parse request and validate protocol
    C->>A: execute(CancelOrderCommand)
    A->>R: findById(42)
    R->>DB: SELECT order
    DB-->>R: Order data
    R-->>A: Order
    A->>D: order.cancel(reason)
    D-->>A: Success or business error
    A->>R: save(order)
    R->>DB: UPDATE order
    DB-->>R: Commit
    R-->>A: Done
    A-->>C: Use case result
    C-->>B: HTTP response / JSON
```

The diagram shows that the MVC Controller is only the entry and exit point of the presentation layer. The use case orchestrates the workflow; the Domain Model decides whether the action is valid; the adapter performs data access. If the request is rejected because the order has already shipped, the business error is translated into an appropriate HTTP response without requiring the Controller to re-check every rule itself.

## 8. Common combinations

| Organization | Characteristics | When it can fit |
|---|---|---|
| Layered + MVC | Layers organize the whole application; MVC organizes Presentation | Web applications with business logic and multiple adapters |
| Layered + server-side MVC | Controller, Model, and View render HTML in Presentation; use cases and domain sit behind | Admin portals, template-rendered web apps |
| Layered + REST Controller | Controller converts JSON requests/responses; View is representation/DTO | Backends serving SPAs or mobile apps |
| Layered + client-side UI MVC | Frontend has its own MVC/MVVM; backend still has server layers | Applications with an independent frontend and backend API |

A system can have MVC on both client and server, but those two MVCs live in two separate applications or scopes. They should not be merged into a single "MVC layer" spanning the entire system.

## 9. Common mistakes when confusing layered architecture with MVC

### Treating MVC as a complete layered architecture

Having only Model, View, and Controller does not specify where use cases are orchestrated, which component owns business rules, which adapter accesses the database, or what dependency direction exists among them. An MVC application still needs decisions on these boundaries once the business logic becomes complex enough.

### Putting all business logic in the Controller

The Controller grows long, with many conditional branches, repository queries, and entity updates. Logic becomes hard to reuse from background jobs or message consumers, and hard to test if an HTTP context must be set up. Move workflows into an Application Service and rules into the appropriate Domain Model/Policy.

### Treating Spring MVC `Model` as the Domain Model

`org.springframework.ui.Model` is only an attribute container for the view. It does not enforce invariants on its own, does not represent an aggregate, and should not be passed down into the Domain Layer.

### Returning JPA entities directly as View Models

The serializer may access lazy associations, causing N+1 queries or `LazyInitializationException`; mapping changes may alter the API contract. Use DTOs/projections tailored to the data that needs to be displayed.

### Creating layers or classes just for pattern names

There is no need to add a `ModelService`, `ViewManager`, or `BaseController` for every screen just to have all three MVC names. Nor is there a need to create four separate physical tiers or four deployment processes. Split responsibilities when doing so solves a real need and defines clear APIs between parts.

## 10. How to test the boundaries

Combining MVC with layered architecture lets you choose the right test type for each responsibility:

- **Controller/API tests:** verify routes, input conversion, protocol validation, HTTP status, and response DTOs. `@WebMvcTest` or an equivalent tool can be used to limit scope to the web slice.
- **Application Service unit tests:** use fake/mock ports to verify that the use case orchestrates properly and handles results/errors.
- **Domain unit tests:** instantiate real entities/value objects to test rules, state transitions, and invariants without Spring.
- **Repository Adapter integration tests:** verify mappings, queries, transactions, and a real or test database.
- **End-to-end tests:** verify a user flow across all layers when full-system integration needs validation.

Do not use a `@SpringBootTest` for every domain rule if a test only needs to create an object and call a method. Conversely, a Controller unit test cannot prove that SQL or transactions work properly. Each test type should verify the contract of its own component.

## 11. When to adjust the combination?

For a small CRUD application, a Controller can call a simple service and the data model can also be used for persistence within a controlled scope. As business logic grows, multiple protocols invoke the same use case, or invariants need protection, separating the Application Service and Domain Model usually brings clearer benefits.

Consider adjusting when:

- Controllers contain long rules and workflows that are hard to read or test in isolation.
- The same action must be invoked from HTTP, a scheduler, and a message consumer.
- Changes to templates or JSON APIs bleed into business rules.
- ORM entities are used as DTOs, leaking lazy loading and the persistence context outward.
- It becomes impossible to determine which layer a dependency is allowed to point to.

There is no mandatory layer count or package layout for every system. You can start with a small structure, then extract modules or adapters as reasons for change and dependency boundaries become clearer. What matters is that MVC does not replace decisions about the overall application architecture.

## 12. Checklist for distinguishing and reviewing

When reading an application that uses MVC, ask:

1. Is MVC being applied on the client, the server, or both?
2. Does the Controller only handle protocol concerns and dispatch to use cases, or does it contain business rules?
3. Is "Model" in the code a Domain Model, Persistence Model, View Model, or Spring MVC `Model`?
4. Is the View rendered as HTML or as a JSON/XML response? Where does the data representation contract live?
5. Do the Application Service and Domain Model have clear responsibility boundaries?
6. Can the Controller or serializer trigger lazy loading or implicit database access?
7. Do dependencies among Presentation, Application, Domain, and Infrastructure follow the chosen direction?
8. Do tests separate Controller, use case, domain rule, and adapter responsibilities?

## 13. Takeaways

Layered architecture organizes the responsibilities and dependency directions of the entire application; MVC organizes the Model, View, and Controller roles within an interaction, typically in the presentation layer. A layered application can perfectly well use Spring MVC for HTML or REST APIs. The Controller receives requests and produces responses/views; the Application Service orchestrates use cases; the Domain Model protects rules; adapters access data. Distinguish between Domain Model, Persistence Model, View Model, and Spring MVC `Model`, because they are not the same object by default. Choose the combination based on actual needs, keep Controllers thin, prevent ORM or business rules from leaking into the presentation layer, and test each boundary with the appropriate test type.
