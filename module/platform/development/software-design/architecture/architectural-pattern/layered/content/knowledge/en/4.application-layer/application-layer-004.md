# Determining Which Layer Calls Repositories and External Systems by Chosen Contract

In layered architecture, the application layer is typically where a use case is orchestrated: fetching necessary data, invoking the business model, requesting persistence of results, and coordinating with capabilities provided by other systems. Therefore, an application service is commonly where data-access contracts (repository ports) and external communication contracts (outbound ports) are called. The infrastructure layer provides adapters that implement those contracts using JPA, JDBC, HTTP clients, SDKs, or concrete technologies.

The decision point is not merely "which class calls which class," but also **who owns the contract** and **who implements the contract**. A contract should sit on the side that needs that capability and be expressed in the stable language of the application. Adapters on the infrastructure side depend on the contract to implement it. Exact organization can differ across projects; what matters is keeping dependency directions intentional and preventing business rules from depending on storage details or external vendors.

## Application Layer Orchestrates, Adapters Perform I/O

Consider the create-order feature. The application needs to look up products, fetch a shipping quote from a partner service, create the order, and save the order. Different parts have different responsibilities:

- The controller receives the HTTP request, validates data at the communication boundary, and invokes the use case.
- The application service orchestrates the steps of the use case, deciding when to read, write, or call an external capability.
- The domain model protects invariants and executes business rules such as valid quantities, order status, and policy-based total calculation.
- The repository adapter executes queries and persists data using the chosen storage technology.
- The external integration adapter sends requests to the shipping service and translates the vendor's response into data types the application understands.

The application service calls through contract interfaces. At runtime, Spring's dependency injection supplies the appropriate adapters. As a result, the application service knows it **needs** to look up products, save orders, or fetch quotes, without needing to know whether data lives in PostgreSQL or whether the shipping service uses REST, SOAP, or a particular SDK.

```mermaid
flowchart TB
    C[Presentation<br/>Controller] --> A[Application<br/>Use case service]
    A --> D[Domain model<br/>Business rules]
    A --> RP[OrderRepository<br/>Persistence contract]
    A --> SP[ShippingQuotePort<br/>External service contract]
    RA[JpaOrderRepositoryAdapter] -. implements .-> RP
    SA[HttpShippingQuoteAdapter] -. implements .-> SP
    RA --> DB[(PostgreSQL)]
    SA --> EXT[Shipping partner API]
```

Dashed arrows represent contract implementation relationships in source code. At runtime, the application service calls methods on the interface; the adapter instance injected by Spring receives the call and performs I/O. Thus, the runtime call flow can go from application to adapter, while application source code depends only on the interface.

## Deciding Which Layer Calls Repositories

A repository is a contract providing the ability to find and save objects or data that a use case needs. An application service usually calls repositories because it orchestrates fetching initial state and persisting state after business processing. Controllers should not call repositories directly because then the interface orchestrates business logic itself and easily skips shared steps. Domain entities also should not call repositories themselves to load or save themselves: the business model should operate on state passed into it rather than performing I/O itself.

Example repository contracts needed by the create-order use case:

```java
public interface ProductRepository {
    Optional<Product> findSellableById(ProductId id);
}

public interface OrderRepository {
    void save(Order order);
}
```

In this example, the interfaces are placed in the core area used by the use case, such as `application.port.out`. The application service calls them:

```java
@Service
class CreateOrderService implements CreateOrderUseCase {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final ShippingQuotePort shippingQuotes;

    CreateOrderService(
            ProductRepository products,
            OrderRepository orders,
            ShippingQuotePort shippingQuotes) {
        this.products = products;
        this.orders = orders;
        this.shippingQuotes = shippingQuotes;
    }

    @Override
    public CreateOrderResult handle(CreateOrderCommand command) {
        var product = products.findSellableById(command.productId())
                .orElseThrow(ProductNotAvailableException::new);

        var shipping = shippingQuotes.quote(
                command.destination(), command.quantity());

        var order = Order.create(
                command.customerId(), product, command.quantity(), shipping.amount());
        orders.save(order);

        return CreateOrderResult.from(order);
    }
}
```

This is a condensed example; exact data types and rules depend on the problem. The application service controls the sequence: find a sellable product, fetch a quote, ask the domain to create the order, and save the result. `Order.create(...)` is responsible for protecting the order's invariants; the service does not need to re-implement all those rules itself.

### Where Should Repository Contracts Live?

There is no single right location for every repository. Look at what the contract expresses and which part owns that meaning:

| Contract Type | Commonly Suitable Location | Reason |
|---|---|---|
| Repository saving and loading aggregates in business domain terms | Domain, if domain owns that repository concept | The contract expresses the lifecycle and boundary of the aggregate |
| Read data port serving a specific use case or report | Application | The result shape and query are driven by the use case's needs |
| Simple persistence interface in a layered application | Application or domain per design convention | Pick one consistent convention and avoid making domain depend back on application |

For example, `OrderRepository` can belong to the domain if it expresses how the `Order` aggregate is saved and loaded in business terms. `OrderSummaryQuery` can belong to application if it returns a projection serving only the order summary screen. Both can still be implemented by infrastructure adapters against the same database.

What to avoid is placing an interface in a higher layer and forcing a lower layer to depend backward on that layer in a way that breaks dependency rules. Domain should not import an application service just to call a repository. If domain owns a repository contract, application can use that contract because application depends on domain. If application owns a dedicated query port, an infrastructure adapter can depend on the application port to implement it.

A repository also does not have to be a generic CRUD interface for every table. For aggregates, methods should reflect meaningful operations such as `findById` or `save`. For complex read queries, a query port returning a projection suited to the use case can be clearer and more efficient than loading the entire aggregate and converting it repeatedly.

## Deciding Which Layer Calls External Systems

External systems may include payment gateways, shipping services, identity providers, email services, tax engines, file stores, or partner APIs. An application service usually calls an outbound port when a use case requires that capability. The infrastructure adapter executes the network call, protocol conversion, and SDK details.

Example contract for fetching a shipping quote:

```java
public interface ShippingQuotePort {
    ShippingQuote quote(Destination destination, int quantity);
}

public record ShippingQuote(Money amount, String serviceCode) {}
```

The contract uses application data types (`Destination`, `Money`, `ShippingQuote`), without exposing `WebClient`, `ResponseEntity`, or vendor-specific DTOs. The adapter translates between the stable contract and the concrete protocol:

```java
@Component
class HttpShippingQuoteAdapter implements ShippingQuotePort {
    private final WebClient webClient;

    HttpShippingQuoteAdapter(WebClient shippingWebClient) {
        this.webClient = shippingWebClient;
    }

    @Override
    public ShippingQuote quote(Destination destination, int quantity) {
        var response = webClient.post()
                .uri("/quotes")
                .bodyValue(new PartnerQuoteRequest(
                        destination.postalCode(), quantity))
                .retrieve()
                .bodyToMono(PartnerQuoteResponse.class)
                .block();

        return new ShippingQuote(
                Money.of(response.amount(), response.currency()),
                response.serviceCode());
    }
}
```

The snippet illustrates translation and omits timeout configuration, authentication, response validation, and error handling. Those details belong in the adapter because they are tied to the protocol and vendor. If the partner changes its JSON structure, the adapter can be updated without forcing the domain model to know the new structure.

### Why Doesn't the Domain Call APIs Directly?

The domain model should focus on business decisions and rules. For instance, the domain can determine whether an order qualifies for free shipping based on total amount and provided policy. The domain should not construct HTTP requests itself to query a shipping partner. The application service can call `ShippingQuotePort`, receive the result, and pass the necessary data into the domain so the domain decides or constructs appropriate state.

In some designs, the domain may define an interface for a policy or capability that domain rules need to use. That does not mean an entity opens network connections itself. Application still orchestrates when it is called; the adapter still performs I/O. The exact boundary depends on whether the contract represents a domain concept or an orchestration step of the use case.

## Choosing Contracts by Meaning, Not by Technology

A good contract describes the capability the caller needs, with names and data types aligned to the application's language. Before creating an interface, determine:

1. What does the use case need to do: load an aggregate, persist changes, fetch a quote, or send a notification?
2. Who owns the meaning of the operation: domain or application?
3. Which input and output data are stable and independent of JPA or vendors?
4. Which errors are meaningful to the use case: not found, business rejection, temporary unavailability, or technical failure?
5. Who is responsible for timeouts, retries, connection authentication, DTO conversion, and operational observability?

Do not put `JpaRepository`, `EntityManager`, `WebClient`, `HttpResponse`, or partner SDK classes into port signatures if the application does not truly need to depend on them. Those types couple the contract to a single technology and make swapping adapters harder. Similarly, do not return a JPA entity directly through a controller; the adapter or application layer should convert it to a data type suited to the respective boundary.

Do not create an interface just to rename a call if it does not represent a meaningful boundary, does not need replacement, or does not aid testing. Conversely, when a use case needs two different providers or needs to be tested without connecting to a real system, a clear port creates a useful seam for substitution.

## Handling Transactions When Both Repositories and External Systems Are Involved

A database transaction can ensure a group of persistence operations succeed or roll back together per configuration. It does not automatically turn an HTTP call to a partner into an atomic part of that transaction. If an application service holds a transaction open while waiting on an external API, connection and lock hold times can stretch; if the external API succeeds while the database transaction rolls back, the two systems may end up in inconsistent states.

For a read call like fetching a quote, the external call can be made first and a short transaction opened afterward to persist the result, once required input data has been verified. For operations with side effects such as charging money, sending emails, or creating shipments, explicit state and recovery capabilities must be designed. A common pattern is saving a pending state in the database, calling the partner with an idempotency key, and recording the result in a subsequent transaction. When guaranteed event emission after data persistence is needed, a transactional outbox writes the business change and the message to send in the same transaction; a separate process forwards the message and can retry.

Not every integration needs a saga or outbox. Choose the mechanism based on the consequences when a step fails, consistency requirements, and the partner's retry support. For any network call, consider finite timeouts, retry limits, backoff, explicit error handling, and idempotency when operations may be sent repeatedly. Adapters usually implement most technical policies; application decides the business meaning of the outcome, such as continuing, rejecting, or putting the use case in a pending state.

## Testing Contracts and Boundaries

Separating contracts from adapters enables testing each part independently:

| Test Level | How It Tests | Example |
|---|---|---|
| Application unit test | Replace ports with fakes or mocks | When product does not exist, service does not call quote port and does not save order |
| Domain unit test | Test rules without I/O dependencies | Order rejects invalid quantities |
| Repository adapter integration test | Use a test database | JPA adapter saves and loads aggregate accurately |
| Outbound adapter integration/contract test | Use mock HTTP server or vendor test environment | Adapter maps partner API requests, responses, and errors accurately |
| End-to-end test | Run flow from interface through integrated components | Create order and verify final state |

Application service unit tests can verify interaction order and handling branches without starting Spring or making real connections. Integration tests verify that adapters are compatible with the database or API. End-to-end tests are useful for verifying overall integration wiring, though they are usually slower and harder to diagnose, so they do not need to cover every rule.

## Example Choices in a Use Case

For the create-order feature, trace the needs:

| Need | Orchestrating or Handling Component | Contract / Implementation |
|---|---|---|
| Receive data from browser | Controller | HTTP request DTO and use case input |
| Find a sellable product | Application service calls repository | `ProductRepository`; JPA or JDBC adapter |
| Validate valid order | Domain model | Aggregate creation/update methods and invariants |
| Fetch shipping quote | Application service calls outbound port | `ShippingQuotePort`; HTTP adapter to partner |
| Save order | Application service calls repository | `OrderRepository`; persistence adapter |
| Return result to client | Controller | Response DTO and HTTP status code |

If requirements change — such as switching from partner A's shipping API to partner B's — the part that typically changes is the adapter and connection configuration, provided the contract still satisfies the same semantics. If shipping fee calculation rules change, the domain or application part owning that policy needs adjustment per design. If changing how aggregates are stored, the repository adapter can switch from JPA to JDBC while the use case continues using the same contract.

When organizing a new feature, identify what capabilities the use case needs, place contracts on the side owning the need, let the application service orchestrate, and let infrastructure adapters perform I/O. This approach keeps processing flows easy to trace, enables testing without real external systems, and allows changing technology without pulling implementation details into business rules.
