# Determining contract ownership to avoid reverse dependencies

In a layered architecture, layers need to exchange data and invoke one another's capabilities through clear contracts. A contract can be an interface, data type, command, query, event, or API schema. The key question is which layer has the authority to define and change that contract.

A useful rule is to place the contract at the boundary of the part that gives it meaning and is responsible for using it. For a port that Application needs to call outward, Application typically owns the port's interface and data types; Infrastructure provides the implementation. For HTTP data, Presentation owns the protocol's request/response DTOs. This placement makes the implementation layer depend on a stable contract, rather than forcing the business layer to depend inversely on technical details.

In the module **Learning how to organize software using layered architecture**, determining contract ownership helps control dependency direction across Presentation, Application, Domain, and Data Access/Infrastructure. There is no single universal location for every interface; you must examine whose semantics the contract expresses and who has the authority to decide how it changes.

## 1. What is a contract and why does ownership matter?

A contract is an agreement on how two components collaborate. It specifies one or more of the following:

- Operations that the caller can request.
- Input and output data, along with the meaning of each field.
- Validity conditions, possible outcomes, and how errors are represented.
- Guarantees regarding ordering, consistency, transactions, idempotency, or response timeouts.
- Compatibility rules when one side changes.

For example, `PaymentGateway` may specify that Application can request payment authorization using an amount and transaction ID, then receive an approved or rejected outcome. This contract expresses what the payment use case needs. It should not require Application to know the provider's HTTP endpoint, authentication header names, or partner-specific JSON structure.

If a contract sits in the wrong layer, dependencies can point against the architectural direction. For instance, a business service imports `JpaRepository` just to save an order. In that case, Application code has to know about Spring Data JPA. If the storage mechanism changes later, business code must also change to follow technical details.

Contract ownership is not just about where the interface file is placed. It defines who has the authority to determine semantics, who needs to be notified when the contract changes, and who is responsible for maintaining compatibility.

## 2. Distinguishing runtime call flow from compile-time dependency direction

These two directions can differ. In an architecture centered on abstractions, a higher layer calls an interface, while the concrete implementation resides in a lower layer.

~~~mermaid
flowchart TB
    P[Presentation]
    A[Application: use cases and ports]
    D[Domain: business rules]
    I[Infrastructure: adapters and frameworks]
    P -->|depends on| A
    A -->|depends on| D
    I -->|implements ports of| A
    I -->|uses technical details| DB[(Database / External API)]
~~~

The arrows represent compile-time dependency direction: code at the tail of an arrow knows about and uses the contract at the head. Infrastructure depends on the Application port in order to implement the interface. Application does not need to import the adapter class.

At runtime, the flow can travel in the opposite direction across the interface boundary:

~~~mermaid
sequenceDiagram
    participant C as OrderController
    participant U as PlaceOrderUseCase
    participant S as PlaceOrderService
    participant R as OrderRepository port
    participant A as JpaOrderRepositoryAdapter
    participant DB as Database
    C->>U: execute(command)
    U->>S: invokes use case implementation
    S->>R: save(order)
    Note over R,A: Spring injects adapter implementing the port
    R->>A: interface call is dispatched
    A->>DB: writes data
    DB-->>A: result
    A-->>S: completes
    S-->>C: use case result
~~~

Dependency injection connects the interface to its implementation at startup. The fact that Application calls an interface method does not mean Application must depend on the concrete class executing that method.

Distinguishing these two directions prevents confusion when reading diagrams: control flow describes which component calls which at runtime; dependency direction (source/code dependency) describes which definitions source code needs to know to compile. Layered architecture pays special attention to dependency direction so that changes in technical details rarely propagate upward into business layers.

## 3. Rules for determining ownership: who needs the contract and what is it about?

When placing a contract, answer in order:

1. **Who is the consumer?** Which component needs to invoke this operation or read this data type?
2. **Whose semantics does the contract express?** Does it describe a use case, a domain rule, an HTTP protocol, or how a technology is accessed?
3. **Who needs the authority to change it?** Which side best understands the requirements and is responsible for keeping callers working?
4. **Who implements it?** Which component can provide the implementation without leaking its details through the contract?

For an outbound port needed by Application, Application typically owns the contract because Application defines the purpose and desired outcome. Infrastructure owns the concrete adapter. For a public API provided by a service to many clients, the API provider is responsible for publishing and maintaining a compatible schema; clients are consumers. Therefore, do not turn "consumer owns the contract" into a rigid rule for every type of communication. Examine the boundary and who controls the semantics.

A practical rule of thumb:

| Contract type | Typical owner | Reason |
|---|---|---|
| Use case input/output and application ports | Application | Describes what the use case needs and provides |
| Rules, value objects, or interfaces tightly bound to the domain model | Domain | Part of the domain's language and policies |
| HTTP request/response DTOs, view models | Presentation | Reflects protocol or display needs |
| JPA entities, Spring Data repositories, SQL row mappings | Infrastructure | Reflects storage technology and schema |
| Public API schema published by a service | Service providing the API | The service is responsible for client-compatible contracts |
| Cross-organization message/event schema | Agreed capability owner or event contract governance team | Needs a single point of accountability for versioning and producer/consumer compatibility |

## 4. Example: Application owns outbound port, Infrastructure implements it

Suppose an order placement use case needs to charge a payment. Application needs a business capability at the level of "authorize payment," without needing to know whether the provider uses REST, an SDK, or a mock system.

Place the port and the data types it understands in Application:

~~~java
package com.example.shop.application.port;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentRequest(
        UUID orderId,
        BigDecimal amount,
        String currency
) {}

public record PaymentAuthorization(
        String transactionId,
        boolean approved
) {}

public interface PaymentGateway {
    PaymentAuthorization authorize(PaymentRequest request);
}
~~~

The use case depends on the port:

~~~java
package com.example.shop.application;

import com.example.shop.application.port.PaymentGateway;
import com.example.shop.application.port.PaymentRequest;

public class ConfirmOrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orders;

    public ConfirmOrderService(
            PaymentGateway paymentGateway,
            OrderRepository orders) {
        this.paymentGateway = paymentGateway;
        this.orders = orders;
    }

    public void confirm(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        var authorization = paymentGateway.authorize(
                new PaymentRequest(
                        order.getId().value(),
                        order.total(),
                        order.currency()
                )
        );

        if (!authorization.approved()) {
            throw new PaymentRejectedException();
        }

        order.confirm(authorization.transactionId());
        orders.save(order);
    }
}
~~~

Infrastructure implements the port using a specific provider:

~~~java
package com.example.shop.infrastructure.payment;

@Component
public class HttpPaymentGatewayAdapter implements PaymentGateway {
    private final PaymentProviderClient client;

    public HttpPaymentGatewayAdapter(PaymentProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentAuthorization authorize(PaymentRequest request) {
        ProviderChargeRequest providerRequest =
                new ProviderChargeRequest(
                        request.orderId().toString(),
                        request.amount(),
                        request.currency()
                );

        ProviderChargeResponse response =
                client.charge(providerRequest);

        return new PaymentAuthorization(
                response.transactionReference(),
                response.isSuccessful()
        );
    }
}
~~~

Types like `ProviderChargeRequest`, `ProviderChargeResponse`, and `PaymentProviderClient` belong to the Infrastructure adapter. They reflect the provider's API and should not appear in the Application contract. When changing providers, the adapter can change its mapping without forcing the use case to import partner SDKs or data types.

This example omits network error handling, timeouts, retries, and idempotency. In a real system, those behaviors must be explicitly defined in Application/Infrastructure contracts and policies. The example also does not imply that payment and saving the order can always sit within the same database transaction; external payment integration requires dedicated state and recovery design.

## 5. Should repository contracts sit in Domain or Application?

The answer depends on the meaning of the interface.

If the repository is part of how Domain works with aggregates and speaks the domain language, the interface can be placed in Domain:

~~~java
package com.example.shop.domain.order;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Domain or Application can use that contract, while Infrastructure implements it with JPA. This is appropriate when the contract is closely tied to aggregate lifecycles, domain identifiers, and saving/restoring domain objects.

If a port serves only an Application use case—for example, querying a report with multiple filters and returning a projection tailored for a screen—placing the interface in Application is usually more natural:

~~~java
package com.example.shop.application.orderhistory;

public interface SearchOrderHistory {
    OrderHistoryPage search(OrderHistoryFilter filter);
}
~~~

`OrderHistoryPage` and `OrderHistoryFilter` are then data types belonging to the use case contract. Infrastructure can use SQL or Spring Data projections to supply the results.

Do not move all repositories into Domain or all into Application by mechanical rule. Place the interface close to the semantics it serves while keeping Domain free of dependencies on Application, Infrastructure, or frameworks.

## 6. Data contracts at each boundary: don't use one DTO for every layer

A common mistake is creating an `OrderDto` class used from the controller through application, domain, and persistence. At first it seems to save mapping effort, but layers have different needs:

- Presentation needs protocol formatting, JSON field names, validation, and response structure.
- Application needs commands/queries expressing use case intent and outputs serving callers.
- Domain needs entities, value objects, and rules with business meaning.
- Infrastructure needs persistence entities, projections, and data types required by technical libraries.

For example, an HTTP request might contain `productId` and `quantity`. The application command might also need `customerId` obtained from the authenticated principal. The domain might represent `ProductId`, `Quantity`, and `Money` using value objects. The JPA entity might use `UUID`, decimals, and relational columns. These types do not have to look identical.

~~~mermaid
flowchart LR
    H[HTTP JSON]
    P[Presentation DTO]
    A[Application Command / Result]
    D[Domain Model]
    I[Persistence Entity]
    H -->|parse and validate| P
    P -->|map| A
    A -->|execute rules| D
    D -->|adapter mapping| I
~~~

Converting data at boundaries has a cost, but it clarifies who is responsible for each structure. You do not need a separate mapper for a simple single-use conversion; what matters is not letting one layer's type accidentally become a mandatory contract for every other layer.

For instance, Presentation defines a request DTO:

~~~java
package com.example.shop.presentation.http;

public record PlaceOrderRequest(
        UUID productId,
        int quantity
) {}
~~~

Application defines a command:

~~~java
package com.example.shop.application.order;

public record PlaceOrderCommand(
        CustomerId customerId,
        ProductId productId,
        Quantity quantity
) {}
~~~

The controller converts the DTO into a command:

~~~java
@PostMapping("/orders")
public ResponseEntity<OrderResponse> place(
        @Valid @RequestBody PlaceOrderRequest request,
        @AuthenticationPrincipal AppPrincipal principal) {

    var command = new PlaceOrderCommand(
            new CustomerId(principal.customerId()),
            new ProductId(request.productId()),
            new Quantity(request.quantity())
    );

    var result = placeOrder.execute(command);
    return ResponseEntity.created(
            URI.create("/orders/" + result.orderId())
    ).body(OrderResponse.from(result));
}
~~~

Application does not need to import `PlaceOrderRequest`, `ResponseEntity`, or `AppPrincipal`. If the protocol changes from REST to a message consumer, the new input adapter can construct the exact same command to invoke the use case.

## 7. Avoiding reverse dependencies through packages and modules

Package structure should help readers recognize which layer owns a contract:

~~~text
com.example.shop
├── presentation
│   └── http
│       ├── OrderController.java
│       ├── PlaceOrderRequest.java
│       └── OrderResponse.java
├── application
│   ├── order
│   │   ├── PlaceOrderCommand.java
│   │   ├── PlaceOrderUseCase.java
│   │   └── PlaceOrderService.java
│   └── port
│       └── PaymentGateway.java
├── domain
│   └── order
│       ├── Order.java
│       ├── OrderId.java
│       └── OrderRepository.java
└── infrastructure
    ├── persistence
    │   └── JpaOrderRepositoryAdapter.java
    └── payment
        └── HttpPaymentGatewayAdapter.java
~~~

Dependency direction can be enforced through package conventions, Java modules, or architecture testing tools. If split into separate build modules, relationships can be configured as follows:

- `presentation` depends on `application` to invoke use cases.
- `application` depends on `domain` and contract types owned by Application.
- `infrastructure` depends on `application`/`domain` to implement ports.
- `domain` depends on neither `presentation`, `application`, nor `infrastructure`.

A project does not have to split into multiple Gradle/Maven modules from the start. Packages and review conventions can also establish sufficiently clear boundaries. As the system grows or multiple teams collaborate, separate build modules and automated dependency checks help prevent violations earlier.

Avoid creating a `common` or `shared` package containing every DTO, entity, enum, and interface simply because multiple layers need to import them. A shared module without clear ownership often becomes a dependency magnet, where small changes force updates across many components. Share a type only when parties genuinely agree on the same semantics and have a change management mechanism.

## 8. When does a contract belong to the provider instead of the consumer?

For internal outbound ports within an application, the consumer typically defines the abstraction because it decides what capability it needs. However, at certain boundaries, the contract is published by the provider.

For instance, a customer management service publishes a REST API `GET /customers/{id}`. That service owns the public API schema and is responsible for notifying, versioning, and maintaining compatibility with clients. Clients should not unilaterally alter the service's schema. Instead, a client can create its own adapter or client interface to map the public API into the model needed by internal use cases.

For events emitted by a system, the producer typically publishes the event schema and meaning. However, if an event is shared across multiple domains or teams, a capability/schema registry owner and versioning rules must be agreed upon. Do not let a `shared-events` library grow uncontrolled without an accountable owning team.

We can distinguish:

| Situation | Who defines the contract? | Who adapts? |
|---|---|---|
| Application calls external payment gateway | Application defines the port based on use case needs | Infrastructure adapter maps to provider API |
| Controller receives REST requests exposed by the app | Application's Presentation/API defines the public request schema | External clients adapt to the API |
| App calls an existing partner service API | Partner owns the public API | App-side adapter maps partner API to internal port |
| Systems exchange events | Agreed event/capability owner | Producers and consumers follow the published schema/version |

The rule is not "always put interfaces on the caller side" or "always put interfaces on the provider side." The rule is to identify who holds authority and responsibility for the contract's semantics, then place the abstraction at the appropriate boundary so implementation details do not leak across layers.

## 9. Changing contracts and maintaining compatibility

When a contract is used by multiple components, modifying it can impact many places. Before changing it, determine:

- Does the change break existing callers?
- Can fields or methods be added in a backward-compatible way?
- What are the default values and meaning when fields are missing?
- Which adapters and tests must be updated together?
- If it is a public API/event, is a new version, transition period, or deprecation deadline needed?

For internal interfaces, adding an abstract method can break all implementations. You can update adapters synchronously in the same change, or design a new interface if two caller groups have different needs. Do not add default methods just to mask unclear semantics.

For external APIs, greater caution is needed. Removing fields, changing data types, or changing status meanings can break deployed clients. You can add optional fields, publish a new version, or support both side-by-side during a transition period. For events, schema changes must also consider older consumers processing previously emitted messages.

A stable contract does not mean one that never changes. It means changes are intentional, owned by someone accountable, and managed for impact.

## 10. Testing to detect misdirected dependencies

Several checks help verify contract ownership:

- **Application unit tests:** replace adapters with fakes/mocks to verify the use case depends only on ports.
- **Adapter integration tests:** verify the implementation honors the contract when connecting to a database or external API.
- **Contract tests:** run a shared test suite against multiple implementations of the same port, or verify client compatibility with an API/event schema.
- **Architecture tests:** verify packages/modules do not import forbidden layers—for example, Domain does not depend on Spring, JPA, or Presentation.

Example checking package rules with ArchUnit:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule domainMustNotDependOnPresentation =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..presentation..");
}
~~~

Rules ensuring Application does not depend on Infrastructure or Presentation can also be added depending on module structure. These tests do not prove the entire architecture is right, but they detect imports that invert dependency direction early.

## 11. Checklist for determining contract ownership

Before adding a new interface or DTO, check:

1. Does the contract express the semantics of a use case, business domain, protocol, or technology?
2. Which component needs it, and which component has the authority to decide how it changes?
3. Does the interface expose frameworks, database schemas, or partner-specific APIs?
4. Does the data type belong to the right boundary, or is it being shared solely to avoid mapping?
5. Can the implementation depend on the interface without making higher layers import concrete classes?
6. If the contract changes, who needs to be notified and how is compatibility maintained?
7. Can dependency direction be verified using module boundaries or architecture tests?

Identifying the right contract owner enables each layer to speak in a language suited to its responsibilities. Presentation owns communication contracts, Application owns ports serving use cases, Domain holds the domain model and rules, and Infrastructure provides implementations and technical mappings. When dependency direction is kept clear, changes in frameworks, databases, or external protocols rarely force business layers to change along with them.
