# MVC at the Boundary of a Service

MVC is often introduced as a way to organize a web application: Model represents data and rules, View presents, and Controller receives interaction. When viewed at the system architecture level, MVC plays an even more important role: it forms a communication boundary between the outside world and a service. The Controller receives an HTTP request, translates external data into a command the application understands, invokes a use case, and transforms the result into HTML or an API response.

This boundary helps a service retain control over its data and rules. Clients only know the published HTTP contract; they do not need to know about Entities, Repositories, package structures, or how the service stores data. Internally, application services orchestrate use cases, the domain model protects invariants, and infrastructure adapters access databases or other services.

It is important to distinguish two uses of the word "service": a service can be an independently deployed application (e.g., Order Service), whereas an application service is an internal component inside an application executing a use case. MVC sits at the communication boundary of the application; the Controller does not replace the application service nor determine the entire deployment architecture.

## 1. MVC at the UI level and at the architectural level

At the UI level, MVC helps separate presentation responsibilities:

- **Model:** the data and state a screen needs.
- **View:** the HTML or UI generated from that data.
- **Controller:** receives actions, invokes processing, and selects the appropriate View.

At the service architecture level, MVC can be seen as an inbound adapter and an outbound presentation mechanism:

- The Controller is the entry point receiving external requests.
- Request DTOs are the inbound data contract.
- Application services execute use cases.
- Response DTOs or ViewModels are the outbound data contract.
- Views or message converters produce the representation sent back to the client.

Therefore, the Controller belongs to the communication layer (delivery/web adapter). It should not become the place holding all business rules or directly accessing every infrastructure detail.

### 1.1. MVC does not equate to microservices architecture

MVC is a pattern for organizing communication and presentation. Microservices is a deployment architecture choice in which a service has its own responsibility boundaries and deployment lifecycle.

A monolithic application can use MVC. A microservice can also use MVC to expose an HTTP API or an admin interface. Conversely, a background service that only consumes messages might have no web View or MVC Controller in the web sense.

What matters is defining the service boundary first, then using MVC as an appropriate adapter to expose an HTTP interface for that boundary.

### 1.2. Boundaries to distinguish

| Boundary | Key question | Typical responsibilities |
|---|---|---|
| HTTP/web | Which requests are accepted and what shape do responses have? | Routing, binding, authentication, HTTP status, serialization |
| Application | Which use case is executed? | Orchestration, transactions, invoking domain and ports |
| Domain | Which rules must always hold? | Entities, value objects, invariants, domain services |
| Infrastructure | How are external data and services accessed? | Repository adapters, databases, message brokers, HTTP clients |
| Deployment/service | Which component can be deployed and operated independently? | Public API, owned data, configuration, scaling, observability |

Do not collapse all these boundaries into one Controller class or a package named `service`. Each boundary handles a different axis of change.

## 2. Request flow across a service boundary

Suppose an Order Service exposes an order creation endpoint. A client sends an HTTP request; the application needs to authenticate the caller, validate input data, execute order creation rules, persist data, and return the result.

~~~mermaid
sequenceDiagram
    actor Client
    participant HTTP as MVC / HTTP Adapter
    participant App as Application Service
    participant Domain as Domain Model
    participant Port as Repository Port
    participant DB as Database Adapter

    Client->>HTTP: POST /api/orders
    HTTP->>HTTP: Authenticate, bind, and validate request
    HTTP->>App: CreateOrderCommand
    App->>Domain: Create and validate Order
    Domain-->>App: Valid Order
    App->>Port: Save order
    Port->>DB: INSERT / transaction
    DB-->>Port: Save result
    Port-->>App: Saved Order
    App-->>HTTP: OrderResult
    HTTP->>HTTP: Map response and HTTP status
    HTTP-->>Client: 201 Created + JSON
~~~

The flow above shows a common organization. Some applications place authorization checks in the application service, security filters, or policies; what matters is that requests cannot bypass access control. Transactions are typically coordinated at the application boundary to cover changes requiring atomicity.

### 2.1. Controller is an adapter, not where the whole use case executes

The Controller should perform protocol-adjacent tasks:

- Declare routes and HTTP methods.
- Bind path variables, query parameters, headers, and request bodies.
- Trigger input-level validation.
- Extract the authenticated identity from the security context.
- Convert Request DTOs into commands/queries.
- Invoke the application service.
- Convert the result into a View, response DTO, redirect, and status code.

The Controller should not:

- Write SQL queries or manipulate `EntityManager` directly.
- Contain multi-step business workflows.
- Decide domain invariants itself.
- Call multiple external systems directly and coordinate transactions itself.
- Return internal Entities as an API contract.
- Build technical error messages containing stack traces for the client.

When the Controller is thin, the same use case can be invoked from another HTTP endpoint, a message handler, or a background job without duplicating business logic.

### 2.2. Application service owns the use case

An application service orchestrates an action the system provides, such as creating an order, cancelling an order, or viewing details. It can check use-case-level permissions, load domain objects via repository ports, invoke domain behaviors, and save changes.

An application service does not have to be a Spring class annotated with `@Service`. The annotation is just a wiring mechanism. What matters is that the use case contract and responsibility are independent of HTTP.

Example:

~~~java
public interface CreateOrderUseCase {
    OrderResult handle(CreateOrderCommand command);
}
~~~

The command is the input data of the use case, not a request object coupled to HTTP:

~~~java
public record CreateOrderCommand(
    UserId actorId,
    CustomerId customerId,
    List<OrderLineCommand> lines
) {}

public record OrderLineCommand(
    ProductId productId,
    int quantity
) {}
~~~

If a message handler later needs to create an order, it can translate the message into the same command and invoke the use case. The domain does not need to know whether the original request came from a browser or a message broker.

## 3. Designing contracts at the HTTP boundary

An HTTP API is a contract between a service and its clients. The contract must clearly describe input data, output data, errors, authentication, pagination, and compatibility rules.

### 3.1. Request DTO is the external contract

Example order creation request:

~~~java
public record CreateOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
    @NotNull UUID productId,
    @Min(1) int quantity
) {}
~~~

The Request DTO reflects the data the client is allowed to send. It should not be a JPA Entity or domain object because the client must not be allowed to dictate every internal field.

For instance, the client should not send:

- The final order status.
- The trusted creator.
- A client-computed total amount.
- Approval timestamps.
- Flags to bypass inventory checks.
- Internal version fields if the API does not publish that mechanism.

The server must determine authoritative data such as the current user, applicable prices, initial status, and permissions.

### 3.2. Response DTO does not leak the internal model

Example:

~~~java
public record OrderResponse(
    UUID id,
    String orderNumber,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

The response exposes only fields needed by the client. When an Entity changes structure, the external contract can remain unchanged through a mapper.

Never return an Entity directly from a Controller. Doing so can expose internal fields, pull in lazy relationships, cause serialization cycles, or couple clients to persistence structures.

### 3.3. Mapper placed at the boundary

A mapper converts a Request DTO into a command and an application result into a Response DTO:

~~~java
@Component
public class OrderHttpMapper {

    public CreateOrderCommand toCommand(
            CreateOrderRequest request,
            UserId actorId) {

        List<OrderLineCommand> lines = request.lines().stream()
            .map(line -> new OrderLineCommand(
                new ProductId(line.productId()),
                line.quantity()
            ))
            .toList();

        return new CreateOrderCommand(
            actorId,
            new CustomerId(request.customerId()),
            lines
        );
    }

    public OrderResponse toResponse(OrderResult result) {
        return new OrderResponse(
            result.orderId().value(),
            result.orderNumber(),
            result.status().name(),
            result.total().amount(),
            result.total().currency().getCurrencyCode()
        );
    }
}
~~~

A mapper should not contain rules such as "whether the customer is allowed to buy this product" or "whether the order can transition to confirmed". Those belong to application/domain. The mapper only converts structures and data types across boundaries.

## 4. Example Controller at the boundary of Order Service

The Controller receives the HTTP request, uses the authenticated principal to identify the actor, converts the request into a command, and returns a response.

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final CreateOrderUseCase createOrder;
    private final OrderHttpMapper mapper;
    private final CurrentUserProvider currentUser;

    public OrderController(
            CreateOrderUseCase createOrder,
            OrderHttpMapper mapper,
            CurrentUserProvider currentUser) {
        this.createOrder = createOrder;
        this.mapper = mapper;
        this.currentUser = currentUser;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        UserId actorId = currentUser.requireUserId();
        CreateOrderCommand command =
            mapper.toCommand(request, actorId);

        OrderResult result = createOrder.handle(command);
        OrderResponse response = mapper.toResponse(result);

        URI location = URI.create("/api/orders/" + response.id());

        return ResponseEntity.created(location).body(response);
    }
}
~~~

The example focuses on the happy path. In a real application, the use case may return a `Result` or throw exceptions following error-handling conventions; `ControllerAdvice` or an error mapper at the HTTP boundary translates that outcome into a status code and error body.

Importantly, the Controller does not pass the `Authentication` object into the domain. It extracts the authenticated identity and converts it to `UserId` or an application identifier type. The domain does not need to depend on Spring Security.

### 4.1. Data path

| Data | Where created/converted | Purpose |
|---|---|---|
| HTTP body | Client | External payload sent in |
| `CreateOrderRequest` | Web adapter | Bind and validate payload |
| `CreateOrderCommand` | Mapper | Use case contract |
| `Order` / value objects | Domain | State and business rules |
| `OrderResult` | Application | Use case outcome |
| `OrderResponse` | Web adapter | Outbound HTTP contract |

Each type has a reason to exist. Do not create extra intermediate types if they do not protect a boundary or express a distinct meaning.

## 5. A service can have multiple inbound adapters

A service can receive requests from multiple types of clients:

- Browsers via an MVC HTML Controller.
- Mobile apps via a REST Controller.
- Other services via an HTTP API.
- Message brokers via a message listener.
- Admin tasks via command line or job scheduler.

These adapters have different protocols and contracts but can share the same application use case when the business meaning is identical.

~~~mermaid
flowchart LR
    Browser[Browser] --> HTML[HTML Controller]
    Mobile[Mobile App] --> REST[REST Controller]
    Partner[Partner Service] --> API[API Adapter]
    Broker[Message Broker] --> Listener[Message Listener]

    HTML --> UseCase[Application Use Cases]
    REST --> UseCase
    API --> UseCase
    Listener --> UseCase

    UseCase --> Domain[Domain Model]
    UseCase --> Ports[Outbound Ports]
    Ports --> DB[Database Adapter]
    Ports --> External[External Service Adapter]
~~~

### 5.1. HTML Controller and REST Controller

An HTML Controller can return a View name and put a ViewModel into `Model`. A REST Controller typically returns a DTO for the framework to serialize into JSON.

~~~java
@Controller
@RequestMapping("/orders")
public class OrderPageController {

    private final GetOrderDetailUseCase getOrderDetail;
    private final OrderViewMapper viewMapper;

    @GetMapping("/{id}")
    public String detail(
            @PathVariable UUID id,
            Model model) {

        OrderDetail result = getOrderDetail.handle(new OrderId(id));
        model.addAttribute("order", viewMapper.toView(result));

        return "orders/detail";
    }
}
~~~

A REST Controller can call the same use case while returning a different representation:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderQueryController {

    private final GetOrderDetailUseCase getOrderDetail;
    private final OrderApiMapper apiMapper;

    @GetMapping("/{id}")
    public OrderDetailResponse detail(@PathVariable UUID id) {
        OrderDetail result = getOrderDetail.handle(new OrderId(id));
        return apiMapper.toResponse(result);
    }
}
~~~

Two adapters can share the same application service because both request detail data. However, the HTML ViewModel and the API response do not have to be identical. An HTML page may need localized labels and button-visibility flags; an API may need stable status codes and integration-friendly data types.

### 5.2. Do not duplicate use cases inside each Controller

If both the HTML Controller and the REST Controller perform their own permission checks, state updates, and repository writes, business rules are duplicated. When policies change, the adapters may behave differently.

Put rules into application/domain so adapters only translate protocols. If two flows truly have different business semantics, model them as two separate use cases instead of forcing them into one shared method with too many parameters.

## 6. One service does not mean everything goes into one Controller

An application can have multiple Controllers organized by resource or use case group:

- `OrderQueryController` for read operations.
- `OrderCommandController` for mutating operations.
- `OrderPageController` for HTML.
- `AdminOrderController` for administrative features.

Splitting Controllers by responsibility keeps routes and contracts clear. However, you do not need one Controller per Service method. The split should reflect endpoint groups and clients, not mechanically mirror internal class structure.

Controllers can be organized by bounded context or business module. If a service has multiple internal modules, keep adapters close to the modules they serve and control dependencies across modules.

## 7. MVC and Ports and Adapters architecture

In Hexagonal Architecture (Ports and Adapters), the application has an inner core and outer adapters:

- Inbound adapters translate external requests into application commands/queries.
- Application ports describe use cases that adapters can invoke.
- Outbound ports describe capabilities the application needs from the outside.
- Outbound adapters implement ports using databases, message brokers, or HTTP clients.

An MVC web Controller is an inbound adapter. The View or response mapper is the presentation part of that adapter. A repository interface can be an outbound port; the JPA implementation is an outbound adapter.

~~~mermaid
flowchart TB
    subgraph Outside[Outside World]
        Browser[Browser / API Client]
        Database[(Database)]
        Payment[Payment Provider]
    end

    subgraph Service[Order Service]
        subgraph Adapters[Adapters]
            MVC[MVC Controller + View/API Mapper]
            Jpa[JPA Repository Adapter]
            Http[Payment HTTP Adapter]
        end

        subgraph Core[Application Core]
            UseCases[Application Use Cases]
            Domain[Domain Model]
            InPort[Inbound Use Case Port]
            OutPort[Repository / Payment Ports]
        end

        MVC --> InPort
        InPort --> UseCases
        UseCases --> Domain
        UseCases --> OutPort
        Jpa --> OutPort
        Http --> OutPort
    end

    Browser --> MVC
    Jpa --> Database
    Http --> Payment
~~~

The diagram highlights the crucial dependency direction: the application core defines what it needs; external adapters implement those contracts. Controllers may depend on application ports, while the domain should not depend on Spring MVC, Servlet API, or template engines.

### 7.1. MVC is not the entire architecture

MVC answers how requests are handled and results presented. It does not by itself decide:

- Whether the service owns its own database.
- Whether modules are deployed independently.
- Whether inter-service communication uses HTTP or messaging.
- How distributed transactions are coordinated.
- How the domain is partitioned into bounded contexts.
- How the system is observed and scaled.

These questions belong to application and system architecture. MVC needs to be positioned properly within the larger picture.

## 8. Service boundaries and data ownership

If an application is divided into multiple services, each service needs clear responsibilities and data ownership. A service's Controller should only expose operations published via its contract.

For example, Order Service may own:

- Orders and order lines.
- Order status.
- Rules for confirming or cancelling orders.
- Totals under applied pricing policies.
- Status change history.

Inventory Service may own stock counts and reservation rules. Order Service should not directly query Inventory Service's internal tables merely because both services use the same database engine.

### 8.1. Calling another service through a contract

An application service can depend on a port:

~~~java
public interface InventoryReservationPort {
    ReservationResult reserve(ReservationRequest request);
}
~~~

An adapter implements the port using an HTTP client or messaging. Domain/application does not need to know endpoint URLs, auth headers, or the specific HTTP library.

When calling another service, design explicitly for:

- Timeouts and retry limits.
- Handling unavailability errors.
- Idempotency for retryable operations.
- Correlation IDs for tracing.
- Contract versioning.
- Handling partial results or compensation.

Do not hold Order Service's database transaction open while waiting on a long-running HTTP request unnecessarily. Local transactions do not automatically span another service's transaction. Cross-service workflows may require sagas or intermediate states.

### 8.2. Do not let HTTP contracts leak internal models

Do not expose table names, Entity classes, or repository structures as the API contract. Those details can change with storage optimizations without forcing clients to change alongside them.

A good API publishes business semantics: create order, view order, cancel order, list orders. It does not require clients to know how many tables the system uses to store an `Order` or which ORM it uses.

## 9. Validation, authentication, and authorization at the boundary

The HTTP boundary is where untrusted data enters the system. MVC needs to coordinate validation and security across multiple layers.

### 9.1. Validation at the adapter

The Controller can use Bean Validation to check input structure and bounds:

- Required fields.
- UUID/email formatting.
- Positive quantities.
- Non-empty lists.
- Payload sizes and string lengths.

Adapter validation rejects malformed requests early. It does not replace domain rules. For example, quantity > 0 does not prove the product is in stock or the buyer is permitted to order that quantity.

### 9.2. Authentication and authorization

Authentication identifies who is calling. Authorization determines whether that caller is allowed to perform an action on a specific resource.

Route-level permissions can be configured with Spring Security, while object-level permissions and business rules typically need to be checked in the application service or policy. Do not trust user IDs, tenant IDs, or roles sent by the client in the request body if they must come from the authenticated identity.

### 9.3. CSRF, CORS, and cookies

If MVC uses session cookies, state-changing requests require CSRF protection. CORS controls whether browsers allow JavaScript from another origin to read responses; it is not an authentication or authorization mechanism.

For APIs using bearer tokens, tokens must be protected, scopes restricted, and issuer/audience/expiry verified according to the authentication mechanism. Protection measures depend on the authentication scheme, not merely whether the Controller returns JSON or HTML.

## 10. Errors at the service boundary

Application/domain can represent errors via `Result` objects or exceptions. The HTTP adapter is responsible for translating those errors into appropriate status codes and response structures.

Example conventions:

| Outcome type | Common HTTP status | Meaning |
|---|---:|---|
| Resource created | 201 | New resource created, optionally with `Location` |
| Invalid request | 400/422 | Payload or data violates contract |
| Unauthenticated | 401 | Authentication required |
| Forbidden | 403 | Authenticated but denied |
| Not found | 404 | Resource does not exist or is hidden by policy |
| State conflict | 409 | Current state does not permit the operation |
| Precondition failed | 412 | ETag/version condition mismatch |
| Transient failure | 503 | Service currently unavailable |
| Unexpected error | 500 | Server error |

Use a stable error code in responses so clients can handle errors without depending on localized messages. Never return stack traces, SQL, or internal details over HTTP.

### 10.1. Centralized error handling

In Spring MVC, `ControllerAdvice` can map known exceptions to API responses or HTML error pages. Maintain a consistent convention across the service while allowing modules to provide specialized handling when needed.

Do not catch every `Exception` in a Controller and return `400`. Database errors, timeouts, and bugs are not client input errors. Keep logs/causes on the server side and return only safe information.

## 11. Contracts, versioning, and compatibility

A service can have multiple clients on different release cycles. Changing a response can break older clients even if the service code still compiles and runs.

Key principles:

- Preserve the semantics of published fields.
- Add optional fields in ways older clients can ignore.
- Do not change units, timezones, or enum meanings without a plan.
- Specify nullability, absent fields, and default values clearly.
- Version when making breaking changes.
- Document error codes, pagination, and retry rules.
- Do not use internal classes as public schemas.

Schemas can be managed with OpenAPI or an equivalent contract format. Contracts should be reviewed alongside code because they directly affect API consumers.

### 11.1. Consumer contract testing

When a service is used by many clients, contract tests can verify that the provider still satisfies the published expectations of consumers. Such tests are useful for field names, status codes, headers, and error structures.

Contract tests do not replace database integration tests or business logic tests. They verify compatibility between provider and consumer at the communication boundary.

## 12. Transactions and consistency at the service level

The application service is typically where the local transaction for a use case is coordinated. The Controller should not keep a long-running transaction open across the entire request without a clear reason.

For example, order creation may need to save the order and order lines in the same transaction. If an error occurs before commit, data rolls back according to policy. However, if Inventory Service or Payment Service must be called, a local database transaction cannot automatically roll back changes already committed by another service.

For multi-step workflows:

1. Identify the workflow state.
2. Record the command or event to process.
3. Call other services with appropriate timeouts and idempotency.
4. Persist step outcomes.
5. On failure, perform controlled retries or run compensating actions.
6. Provide a consistent status to the client.

This may be implemented as a saga. Do not assume synchronous HTTP requests share a single ACID transaction across multiple services.

## 13. Testing MVC at the service boundary

Both the HTTP adapter and application use cases need testing. Each test layer verifies a different contract.

| Test layer | Scope | Tools / approach |
|---|---|---|
| Controller unit/standalone | Routes, binding, View/status, mappers | MockMvc standalone, Mockito |
| Application service | Orchestration rules, permissions, transaction intent | JUnit, fake ports |
| Domain | Invariants and state transitions | Unit tests |
| MVC integration | Filters, security, resolvers, serialization | `SpringBootTest` + `MockMvc` |
| Persistence integration | Repositories, transactions, locking | Testcontainers or database tests |
| API contract | Schema, status, headers, compatibility | OpenAPI/contract tests |
| End-to-end | Client journey through the service | Browser/API E2E |

### 13.1. Testing Controllers without a database

Mock application ports to verify that the Controller translates requests into commands and responds with the right statuses. These tests should focus on the adapter without booting the entire infrastructure.

### 13.2. Testing application services without HTTP

Call use cases directly with fake repositories or fake outbound ports. This confirms business logic does not depend on Servlet requests, HTTP statuses, or template engines.

### 13.3. Integration testing at the real boundary

Use `MockMvc` with `ApplicationContext` to verify filters, authentication, exception mapping, and serialization. If the service serves HTML, verify `ViewResolver` and template engines. If the service serves JSON, verify schemas and `Content-Type`.

### 13.4. Testing failure when other services are unavailable

For outbound adapters, verify timeouts, retries, circuit breakers if present, and error mapping back to application outcomes. Do not let HTTP client library exceptions leak directly through public APIs.

## 14. Observability and operations at the boundary

The service boundary is an ideal place to attach end-to-end observability information across a request:

- Request ID or correlation ID.
- HTTP method, route template, and status.
- Total processing duration.
- Use case outcome as a stable code.
- Trace context when calling other services.
- Authentication info at an appropriate identifier level, without logging credentials.

Do not log session IDs, access tokens, passwords, or full sensitive request bodies. Avoid logging personal data beyond what is necessary.

Metrics should use route templates rather than URLs containing concrete IDs to avoid excessive cardinality. Traces help follow requests across services, but should not place sensitive data in span attributes.

## 15. Signs that MVC and service boundaries are mixed

Common symptoms include:

- Controllers containing hundreds of lines of business rules.
- Controllers calling Repositories directly for every operation.
- JPA Entities returned directly to clients.
- Domain importing Spring MVC or Servlet APIs.
- Application services accepting `HttpServletRequest` or `ResponseEntity`.
- Clients needing to know internal table names or persistence states.
- Multiple Controllers duplicating the same permission and state-transition rules.
- Service A accessing Service B's internal database.
- Technical errors turned into `400` or generic messages with no error codes.
- An internal change forcing all clients to change simultaneously.

When you see these signs, identify what belongs to protocol, what belongs to use cases, what belongs to domain, and what belongs to infrastructure. Move responsibilities back to their proper boundaries and keep contracts between them small and explicit.

## 16. Workflow for designing an MVC adapter for a service

1. Identify which business capabilities and data the service owns.
2. Identify the clients and protocols the service must support.
3. Define request/response DTOs and error contracts.
4. Create the Controller as an inbound adapter handling only HTTP and mapping.
5. Define application use cases independent of the web framework.
6. Place rules and invariants in the domain model or domain services.
7. Define outbound ports for databases and external services.
8. Implement infrastructure adapters according to the ports.
9. Place authentication, authorization, and validation at the proper boundaries.
10. Define transaction behavior and behavior when dependent services are unavailable.
11. Test each layer and test HTTP contracts.
12. Monitor requests using safe logs, metrics, and traces.

You do not need to apply every layer for a small CRUD service. However, when a service has multiple clients, many rules, or multiple integrations, clear boundaries let you change parts independently without spreading dependencies.

## Conclusion

MVC at the boundary of a service is a way to organize the HTTP adapter so external requests are translated into application commands/queries and results are converted into HTML or API responses. Controllers handle protocol and presentation; application services orchestrate use cases; domain models protect rules; outbound adapters connect databases and external systems. MVC does not mean microservices and does not replace overall architecture. When HTTP contracts are stable, internal data is not leaked, and dependencies point inward toward the application core, a service can serve multiple client types while preserving business ownership and independent evolvability.
